# -*- coding: utf-8 -*-
"""(v23 IReturn, SLOT_START_NAME_DESIGN §3-6 — 2026-12-23) 외부 반환 행의 인자·받는 쪽 식 나무 `expr` 와 기준점 값.

z3_ast.Tr(typed=True)의 나무(lit·neg·not·bnot·bin·cond·cast·ref·opaque, 마디마다 AST 타입 ty·이항·단항 unchecked unc)를 §3-6 꼴로 바꾼다:
  {"slot": 칸 열쇠} · {"const": 값 글, "type": 타입} · {"cast": 타입, "arg": 마디[, "as": 이름][, "enum_size": n]} ·
  {"op": 연산자, "l": 마디, "r": 마디, "type": 결과 타입, "unchecked": bool} · {"un": "-"|"!"|"~", "arg": 마디, "type": 타입[, "unchecked": bool]} ·
  {"cond": 마디, "then": 마디, "else": 마디} · {"len": 배열 칸 열쇠}.
(B-2026-12-15-361, DESIGN_GAP A4 (a)) 삼항·단항 ~·정수 → enum 형변환(바탕 타입 uint8 + enum_size)·비트 연산(& | ^ << >>)을 적는다.
적지 못하는 마디(opaque — 해시·저수준 결과·지역 등, 칸이 아닌 이름)는 Unresolved(까닭) 로 멈춘다 → 행의 expr 는 null + why.
값 계산은 Solidity 0.8 규칙(checked 넘침·0 으로 나눔 = 그 돌림은 되돌림 → 값 없음, unchecked = 감김)."""
from __future__ import annotations

import re


class Unresolved(Exception):
    """식 나무를 §3-6 꼴로 적지 못함 — args 는 그 자리 expr null, why = 까닭."""


def norm_type(ts):
    """AST 타입 글 → (정규 타입 글 | None, 원래 이름 | None). None = 잎 타입이 아님(리터럴 타입 int_const 는 문맥으로)."""
    ts = str(ts or "").strip()
    if ts.startswith("int_const") or ts.startswith("rational_const") or ts.startswith("literal_string"):
        return None, None
    if ts in ("address payable", "address"):
        return "address", None
    if ts.startswith("contract "):
        return "address", ts.split(" ", 1)[1]
    if ts == "bool":
        return "bool", None
    m = re.fullmatch(r"(u?int)(\d*)", ts)
    if m:
        return "%s%s" % (m.group(1), m.group(2) or "256"), None
    if re.fullmatch(r"bytes\d+", ts) or ts == "byte":
        return ("bytes1" if ts == "byte" else ts), None
    if ts.startswith("string"):
        return "string", None
    if ts.startswith("bytes"):
        return "bytes", None
    return None, None


def arg_abi_type(ts):
    """(B-2026-12-15-353 (c), DESIGN_GAP A4) 외부 호출 인자 파라미터의 AST 타입 글 → 행 `args[].type` 에 적을 ABI 잎 타입 | None.
    norm_type 과 같되 enum 은 그 ABI 타입 `uint8` 이다(solc 는 enum 을 uint8 로 인코딩한다 — 멤버는 최대 256). 하네스 ext_calldata 는 잎 타입
    (`u?int\\d*|address|bool|bytes\\d*|string`)만 받으므로 "enum E" 나 None 을 적으면 cg2_arg_type 으로 멈춘다(B-349 2 주의).
    형변환 마디의 타입에는 쓰지 않는다 — 정수 → enum 형변환은 범위 검사가 있어 cast 마디에 enum_size 를 따로 단다."""
    t = norm_type(ts)[0]
    if t is None and str(ts or "").strip().startswith("enum "):
        return "uint8"
    return t


_ARR_SUFFIX = re.compile(r"\[(\d*)\](?: (?:storage|memory|calldata)(?: pointer| ref| slice)?)?$")
ARG_LEAF = re.compile(r"(u?int\d*|address|bool|bytes\d*|string)")    # 하네스 case_v2.ARG_LEAF 와 같은 글 — 잎 타입만 expr 의 문맥 타입으로 쓴다


def param_abi_type(p, nodes):
    """(B-2026-12-15-363, DESIGN_GAP A4·B-349 2) 외부 호출 대상 파라미터 선언 마디 p(VariableDeclaration) → 행 `args[].type` 의 ABI 타입 글 | None.
    글은 solc 가 함수 서명(selector 의 keccak 입력)에 쓰는 꼴이다: 잎은 arg_abi_type 과 같고(enum → uint8, contract → address),
    struct → `(멤버 타입,…)`, 배열 → `T[]`·`T[n]`, 사용자 정의 값 타입(UDVT) → 바탕 타입, 외부 함수 타입 → `function`.
    nodes = solc AST 마디 표(id → 마디). 잎이 아닌 글은 하네스가 받지 않으므로(cg2_arg_type) 그 행은 여전히 명시 실패이지만, 까닭에 실제 타입이 남는다.
    풀지 못하면 None(예전 판과 같은 값)."""
    return _abi_of((p or {}).get("typeName"), nodes or {}, 0)


def _abi_of(tn, nodes, depth):
    if not isinstance(tn, dict) or depth > 16:
        return None
    k = tn.get("nodeType")
    ts = str((tn.get("typeDescriptions") or {}).get("typeString") or "")
    if k == "ElementaryTypeName":
        return norm_type(ts)[0]
    if k == "ArrayTypeName":
        b = _abi_of(tn.get("baseType"), nodes, depth + 1)
        m = _ARR_SUFFIX.search(ts)
        return None if b is None or m is None else "%s[%s]" % (b, m.group(1))
    if k == "FunctionTypeName":
        return "function" if tn.get("visibility") == "external" else None
    if k in ("UserDefinedTypeName", "IdentifierPath"):
        d = nodes.get(tn.get("referencedDeclaration"))
        kd = (d or {}).get("nodeType")
        if kd == "EnumDefinition":
            return "uint8"
        if kd == "ContractDefinition":
            return "address"
        if kd == "UserDefinedValueTypeDefinition":
            return _abi_of(d.get("underlyingType"), nodes, depth + 1)
        if kd == "StructDefinition":
            ms = [_abi_of(m.get("typeName"), nodes, depth + 1) for m in d.get("members") or []]
            return None if not ms or None in ms else "(%s)" % ",".join(ms)
    return None


def call_selector(d):
    """(B-2026-12-15-353 (b), 설계 §3-6·DESIGN_GAP A4) 외부 호출 자리가 가리키는 선언(solc AST referencedDeclaration 의 마디 d) → (selector "0x…" | None, 까닭 | None).
    FunctionDefinition(external·public)과 public 상태변수 getter(VariableDeclaration)는 AST 에 functionSelector 를 갖는다 — 오버로드여도
    호출 자리가 고른 선언 하나의 selector 다. 없으면 None 과 까닭(no_function_selector:<마디 종류>)."""
    d = d or {}
    fs = d.get("functionSelector")
    if fs:
        return "0x" + str(fs).lower(), None
    return None, "no_function_selector:%s" % (d.get("nodeType") or "no_declaration")


def _bits(t):
    m = re.fullmatch(r"(u?)int(\d+)", t or "")
    return (m.group(1) != "u", int(m.group(2))) if m else None


class Conv:
    """is_slot(label) = 케이스의 칸 열쇠(또는 대상 파라미터·문맥 이름)인가, arrays = 동적 배열 칸 열쇠(길이 마디), addr_lit(n) = 주소 리터럴 → 케이스 별칭."""

    def __init__(self, is_slot, arrays=(), addr_lit=None):
        self.is_slot, self.arrays, self.addr_lit = is_slot, set(arrays), addr_lit

    def node(self, t, want=None):
        k = t.get("t") if isinstance(t, dict) else None
        if k == "opaque":
            raise Unresolved(t.get("why") or "opaque")
        ty, as_ = norm_type(t.get("ty"))
        if k == "lit":
            v = t.get("v")
            if v in ("true", "false"):
                return {"const": v, "type": "bool"}
            if v.startswith("0x") and len(v) == 42:
                return {"const": self.addr_lit(int(v, 16)) if self.addr_lit else v, "type": "address"}
            typ = ty or want
            if typ is None:
                raise Unresolved("literal_type")
            return {"const": str(int(v, 0)), "type": typ}
        if k == "neg":
            typ = ty or want
            a = self.node(t["a"], typ)
            if "const" in a and typ is not None:           # 음의 상수 — solc 처럼 상수로(리터럴끼리는 접힌다)
                return {"const": str(-int(a["const"])), "type": typ}
            return {"un": "-", "arg": a, "type": typ or a.get("type"), "unchecked": bool(t.get("unc"))}
        if k == "not":
            return {"un": "!", "arg": self.node(t["a"], "bool"), "type": "bool"}
        if k == "bnot":                                           # (B-361) 단항 ~ — 타입은 그 식의 타입(리터럴이면 문맥)
            typ = ty or want
            a = self.node(t["a"], typ)
            return {"un": "~", "arg": a, "type": typ or a.get("type")}
        if k == "cond":                                           # (B-361) 삼항 — 갈래의 리터럴은 삼항식의 타입으로
            typ = ty or want
            return {"cond": self.node(t["c"], "bool"), "then": self.node(t["a"], typ), "else": self.node(t["b"], typ)}
        if k == "bin":
            op = t["op"]
            cmp_ = op in ("==", "!=", "<", "<=", ">", ">=", "&&", "||")
            inner = None if cmp_ else (ty or want)
            if cmp_ and op not in ("&&", "||"):
                # 비교: 피연산자 타입은 다른 쪽에서(리터럴 쪽은 반대편 타입으로)
                lt, rt = norm_type(t["l"].get("ty"))[0], norm_type(t["r"].get("ty"))[0]
                l, r = self.node(t["l"], lt or rt), self.node(t["r"], rt or lt)
            elif op in ("<<", ">>"):                              # (B-361) 시프트: 오른쪽 피연산자는 제 타입(리터럴이면 uint256) — 결과 타입과 다를 수 있다
                l, r = self.node(t["l"], inner), self.node(t["r"], norm_type(t["r"].get("ty"))[0] or "uint256")
            else:
                l, r = self.node(t["l"], "bool" if op in ("&&", "||") else inner), self.node(t["r"], "bool" if op in ("&&", "||") else inner)
            typ = "bool" if cmp_ else (ty or want or l.get("type") or r.get("type"))
            return {"op": op, "l": l, "r": r, "type": typ, "unchecked": bool(t.get("unc"))}
        if k == "cast" and t.get("enum_size") is not None:      # (B-361, 설계 §3-6) 정수 → enum: 바탕 타입 uint8 + 멤버 수
            return {"cast": "uint8", "arg": self.node(t["a"], "uint256"), "enum_size": int(t["enum_size"])}
        if k == "cast":
            ct = t.get("type")
            nt, nm = norm_type(ct)
            out = {"cast": nt or ct, "arg": self.node(t["a"], None)}
            if as_ or nm:
                out["as"] = as_ or nm
            return out
        if k == "ref":
            lb = t.get("label")
            if lb.endswith(".length") and lb[:-len(".length")] in self.arrays:
                return {"len": lb[:-len(".length")]}
            if self.is_slot(lb):
                return {"slot": lb}
            raise Unresolved("not_slot")
        raise Unresolved("node:%s" % k)


def evaluate(e, val_of, addr=None):
    """§3-6 마디 → 값(int | bool | 주소 별칭 글) | None(그 돌림은 되돌림 — checked 넘침·0 으로 나눔). val_of(slot) 은 케이스 값(없으면 KeyError).
    계산할 수 없는 꼴은 Unresolved. addr = 주소 별칭 표(to_int(별칭) → 정수 | Unresolved, of_int(정수) → 별칭) — 주소 ↔ 정수 형변환에 쓴다."""
    if "slot" in e:
        v = val_of(e["slot"])
        if v is None:
            raise Unresolved("slot_unfilled")
        return v
    if "const" in e:
        if e["type"] == "bool":
            return e["const"] == "true"
        if e["type"] == "address":
            return e["const"]
        return int(e["const"])
    if "len" in e:
        v = val_of(e["len"] + ".length")
        if not isinstance(v, int):
            raise Unresolved("len_unknown")
        return v
    if "cond" in e:                                           # (B-361) 삼항 — 고른 갈래만 계산한다(안 고른 갈래의 되돌림은 없다)
        c = evaluate(e["cond"], val_of, addr)
        if c is None:
            return None
        return evaluate(e["then"] if c else e["else"], val_of, addr)
    if "cast" in e:
        a = evaluate(e["arg"], val_of, addr)
        if a is None:
            return None
        if e.get("enum_size") is not None:                    # (B-361) 정수 → enum: 범위 밖이면 되돌림(Panic 0x21) — 자르기 전에 본다
            if isinstance(a, bool) or not isinstance(a, int):
                raise Unresolved("cast_value")
            return a if 0 <= a < int(e["enum_size"]) else None
        bs = _bits(e["cast"])
        if bs is not None and isinstance(a, int) and not isinstance(a, bool):
            signed, n = bs
            a %= 1 << n
            return a - (1 << n) if signed and a >= 1 << (n - 1) else a
        if e["cast"] == "address" and isinstance(a, str):
            return a
        # (2026-12-23, test_gen_ireturn exprArg) 주소 ↔ 정수 형변환 — 엔진 규칙(Evaluation: 정수 n → id n 인 주소, 주소 → 그 id)과 같게.
        #   주소 값은 케이스 별칭 글이라 addr(케이스의 별칭 표)로 푼다. addr 가 없으면 계산하지 않는다.
        if e["cast"] == "address" and isinstance(a, int) and not isinstance(a, bool):
            if addr is None:
                raise Unresolved("cast_value")
            return addr.of_int(a % (1 << 160))
        if bs is not None and isinstance(a, str):
            if addr is None:
                raise Unresolved("cast_value")
            signed, n = bs
            v = addr.to_int(a) % (1 << n)
            return v - (1 << n) if signed and v >= 1 << (n - 1) else v
        raise Unresolved("cast_value")
    if "un" in e:
        a = evaluate(e["arg"], val_of, addr)
        if a is None:
            return None
        if e["un"] == "!":
            return not a
        bs = _bits(e.get("type"))
        if e["un"] == "~":                                    # (B-361) 비트 뒤집기 — 넘침 없음(bytesN 은 계산하지 않는다)
            if bs is None or isinstance(a, bool) or not isinstance(a, int):
                raise Unresolved("bnot_type")
            return ~a if bs[0] else ((1 << bs[1]) - 1) ^ a
        if bs is None or not bs[0]:
            raise Unresolved("neg_type")
        if a == -(1 << (bs[1] - 1)):
            return a if e.get("unchecked") else None          # checked 단항 - 의 부호 있는 최솟값 = 되돌림, unchecked 면 감겨 그대로(B-361)
        return -a
    if "op" in e:
        op = e["op"]
        if op in ("&&", "||"):
            l = evaluate(e["l"], val_of, addr)
            if l is None:
                return None
            if (op == "&&" and not l) or (op == "||" and l):
                return l
            return evaluate(e["r"], val_of, addr)
        l, r = evaluate(e["l"], val_of, addr), evaluate(e["r"], val_of, addr)
        if l is None or r is None:
            return None
        if op in ("==", "!="):
            return (l == r) == (op == "==")
        if op in ("<", "<=", ">", ">="):
            return {"<": l < r, "<=": l <= r, ">": l > r, ">=": l >= r}[op]
        bs = _bits(e.get("type"))
        if bs is None or not all(isinstance(x, int) and not isinstance(x, bool) for x in (l, r)):
            raise Unresolved("op_type")
        signed, n = bs
        lo, hi = (-(1 << (n - 1)), (1 << (n - 1)) - 1) if signed else (0, (1 << n) - 1)
        if op in ("/", "%") and r == 0:
            return None
        if op == "+":
            v = l + r
        elif op == "-":
            v = l - r
        elif op == "*":
            v = l * r
        elif op == "/":
            v = abs(l) // abs(r) * (1 if (l < 0) == (r < 0) else -1)    # 0 쪽으로 자름
        elif op == "%":
            v = abs(l) % abs(r) * (1 if l >= 0 else -1)
        elif op == "**":
            if r < 0:
                raise Unresolved("pow_neg")
            # (B-2026-12-15-364, VERIFY_B §19) 하네스와 같은 규칙 — 지수 크기가 계산 크기를 정하지 않게:
            #   unchecked = 2^n 을 법으로 한 거듭제곱(감김), checked 에서 |밑| ≥ 2 이고 지수 > n 이면 넘침(되돌림). 예전엔 지수 ≥ 4096 이면 Unresolved(pow_big).
            if e.get("unchecked"):
                v = pow(l % (1 << n), r, 1 << n)
                return v - (1 << n) if signed and v > hi else v
            if abs(l) >= 2 and r > n:
                return None
            v = l ** r
        elif op in ("&", "|", "^"):
            v = {"&": l & r, "|": l | r, "^": l ^ r}[op]
        elif op in ("<<", ">>"):
            if r < 0:
                raise Unresolved("negative_shift")
            # (B-2026-12-15-364, VERIFY_B §19) 시프트 수가 비트 수 이상이면 << 는 0, >> 는 부호를 채움(음수 -1, 아니면 0) — 하네스와 같다.
            #   예전엔 `l << r` 을 그대로 계산해 r = 2^255 면 OverflowError(생성기가 멈춤), r = 2^33 꼴이면 r 비트 정수를 만들어 메모리를 크게 잡았다.
            if r >= n:
                return 0 if op == "<<" or l >= 0 else -1
            v = (l << r) if op == "<<" else (l >> r)
            return ((v + (1 << (n - 1))) % (1 << n)) - (1 << (n - 1)) if signed else v % (1 << n)    # 시프트는 감김
        else:
            raise Unresolved("op:%s" % op)
        if lo <= v <= hi:
            return v
        if e.get("unchecked"):
            v %= 1 << n
            return v - (1 << n) if signed and v > hi else v
        if signed and op == "/" and l == lo and r == -1:
            return None
        return None                                           # checked 넘침 = 되돌림
    raise Unresolved("expr_kind")
