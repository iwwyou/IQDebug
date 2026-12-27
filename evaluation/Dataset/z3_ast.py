# -*- coding: utf-8 -*-
"""(2026-12-13 사용자 결정 "z3 단계 넣자 제안한 대로 진행해줘", DECISIONS 27-55 — LOG_impl I-106) 경계 중심 기준점(B0) 뒤의 z3 단계.

조건은 엔진이 아니라 solc AST(ast_conds.Walk)에서 뽑는다 — 27-15·27-16(값은 AST·EVM 만). 엔진 조건 트리(collect_conditions)는 쓰지 않는다.
  · 부드러운 제약(순회 순서 = Walk.seq): 검사 통과 쪽(require·assert 참, if-revert·if-return 회피 — 입력끼리 비교·산술식 포함)과
    0.8 checked 산술의 암묵 검사(뺄셈 ≥ 0, 덧셈·곱셈 ≤ 타입 최대, 나눗셈·나머지 분모 ≠ 0 — unchecked 밖, 피연산자가 모두 진입 칸으로 풀리는 식만).
  · 식 번역: Walk 의 render·지역 값 별칭(검사 시점 스냅숏)·callee 파라미터 치환·직선 callee 반환식(펼친 getter·SafeMath 류)을
    z3_plan(27-10)의 식 트리로 옮기고, z3_plan.Z3Plan 의 충분 조건 번역(곁조건 포함)을 그대로 쓴다.
  · 번역 못 하는 잎은 사유를 단 opaque — 그 검사 전체가 번역되지 않으면 untranslated[{why, where}] 로 남긴다(조용히 버리지 않는다).
  · (d2-b.13, 27-55 (다) 예외) `&&`·`||` 안의 opaque 잎이 생성기가 비운 저장 칸(아래 zero_roots)을 읽으면 떼지 않고 0(bool false·주소 0)으로 번역한다.
  · 변수: 기준점이 정할 수 있는 진입 칸(정수 = 타입 범위, bool, 주소 = 별칭 유한 정의역). 폭 0 고정 칸(반복 상한·배열 index·정수 mapping 키,
    d2-b.9 의 index·enum 칸)·문맥 전역·msg.sender 는 지금 값으로 묶는다(키 펼치기·배열 길이가 그 값에 기대므로).
  · 선호값 = d2-b.9 규칙이 고른 값. 목표는 사전식: (1) 부드러운 제약을 순회 순서로 하나씩 — 앞의 것과 함께 만족할 수 있으면 받는다
    (2) 쓰인 칸을 키 순서로 선호값에 묶을 수 있으면 묶는다 (3) 바뀐 칸은 선호값에 가장 가까운 값(같으면 작은 값).
  · 결정성: z3-solver 5.5.0, random_seed 0, 호출마다 rlimit 고정(RLIMIT), 함수당 호출 수 상한(CALLS_MAX) — 닿으면 선호값 그대로
    status unknown(unknown_reason rlimit | calls). 벽시계는 결과에 쓰지 않는다(기계 부하에 묶이지 않게 — VERIFY 정정 (사)).
기록: base_point.z3 = {status kept|changed|partial|unknown, soft_total, soft_sat, changed[{slot, from, to}], untranslated[{why, kind, where}],
  unsat[{kind, where}], arith{total, unresolved, signed}, …}. 걸린 시간(ms)은 케이스 파일 바이트 재현(27-50) 때문에 케이스에 두지 않고
  gen_cases 가 manifest 함수 행 time_s.z3 에 싣는다.
"""
import contextlib
import json
import os
import re

import z3

import make_cases as MC
import z3_plan as ZP
from ast_conds import _int_bits, _type_string

RLIMIT = 20_000_000          # 호출(check·optimize) 하나의 z3 자원 한도 — 결정적. 2,653 함수 정적 집계에서 27-10 의 5e6 은 2 함수가 닿았고
                             #   2e7 이면 1 함수(StakingRewardsDualV2 24866:891:8 — 1e9 에서도 못 풂)만 남는다(LOG_impl I-106)
CALLS_MAX = 4000             # 함수당 solver 호출 수 상한 — 결정적. 닿거나 rlimit 에 닿으면 선호값 그대로 status unknown
MEMORY_MAX_MB = 2048         # z3 전역 메모리 상한(set_param memory_max_size) — z3 자체 할당 기준이라 같은 입력·같은 판이면 같다(결정적).
                             #   넘치면 unknown(memory). I-106 정적 집계가 시스템 메모리 부족으로 중단된 뒤 둔다(검증 세션 권고)
z3.set_param("memory_max_size", MEMORY_MAX_MB)
SOFT_MAX = 400               # 함수당 부드러운 제약 상한(순회 순서 앞에서) — 넘으면 soft_capped 로 남긴다
CTX = {"block.timestamp", "block.number", "now"}
def _raw_of(n):
    """(B-521) 이름 식의 소스 글(빈칸 뺌) — Identifier·MemberAccess·IndexAccess 만."""
    t = (n or {}).get("nodeType")
    if t == "Identifier":
        return n.get("name")
    if t == "MemberAccess":
        b = _raw_of(n.get("expression") or {})
        return None if b is None else "%s.%s" % (b, n.get("memberName"))
    if t == "IndexAccess":
        b, i = _raw_of(n.get("baseExpression") or {}), _raw_of(n.get("indexExpression") or {})
        return None if b is None or i is None else "%s[%s]" % (b, i)
    return None


def _mentions(e, raw):
    """(B-521) 식 e 안에 소스 글이 raw 인 이름 식이 있는가 — 자기 재대입 꼴(`vars.s = f(…, vars.s)`) 가르기."""
    if raw is None:
        return False
    st = [e]
    while st:
        x = st.pop()
        if isinstance(x, dict):
            if x.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess") and _raw_of(x) == raw:
                return True
            st.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            st.extend(x)
    return False


_DYN = re.compile(r"(bytes|string)( calldata| memory| storage ref| storage pointer)?")   # (B-516 (가)) 동적 bytes·string 타입 글
_SKIP_BUILTIN = {"keccak256": "hash", "sha256": "hash", "ripemd160": "hash", "ecrecover": "ecrecover", "blockhash": "blockhash",
                 "gasleft": "gasleft"}


def _root(key):
    return re.split(r"[\[.(]", key, 1)[0]


def _lit(n):
    if n < 0:
        return {"t": "neg", "a": {"t": "lit", "v": str(-n)}}
    return {"t": "lit", "v": str(n)}


_IDX = re.compile(r"\[([^\[\]]+)\]")


def concrete_key(k, val_of, names, ok):
    """(2026-12-14, LOG_impl I-115 (마), VERIFY t1b Borrowable.closeCreditLineInternal) 칸 키 k 가 칸이 아니면, index 자리의 묶인 칸 이름
    (names — 값이 미리 정해져 바뀌지 않는 칸)을 그 값으로 바꾼 키(`creditLines[loanId].isClosed` → `creditLines[0].isClosed`, 동적 배열 원소 칸)가
    칸이면 그 키. 아니면 k 그대로."""
    if k is None or ok(k):
        return k
    hit = []

    def rep(m):
        x = m.group(1)
        if x in names:
            v = val_of(x)
            if isinstance(v, int) and not isinstance(v, bool):
                hit.append(x)
                return "[%d]" % v
        return m.group(0)
    k2 = _IDX.sub(rep, k)
    return k2 if hit and ok(k2) else k


class Tr:
    """식 → z3_plan 식 트리. is_var(key) = 변수(또는 묶인 칸)로 쓸 칸 키인가. fixed = 고정 라벨 집합(문맥 전역·msg.sender·this·배열 길이).
    concrete(key) = 칸이 아닌 키의 index 를 묶인 칸 값으로 바꾼 키(I-115 (마))."""

    def __init__(self, walk, is_var, fixed, concrete=None, zero_roots=None, typed=False, slot_why=None):
        self.w, self.is_var, self.fixed = walk, is_var, fixed
        self.slot_why = slot_why         # (B-516 (다)) 칸이지만 z3 변수가 아닌 까닭(k → 사유 | None) — 없으면 예전처럼 not_slot
        self._alias_visit = set()        # (B-521) 별칭·투영 내려가기 중인 (마디, 치환) — 다시 들어오면 alias_self_reassign | alias_cycle
        self.typed = typed               # (v23 IReturn §3-6, 2026-12-23) 켜면 마디마다 AST 타입 ty·이항식 unchecked unc 를 단다(외부 반환 행의 expr) — z3 단계는 끔
        self.concrete = concrete or (lambda k: k)
        self.zero_roots = zero_roots or set()   # (I-116) 기본값 0 으로 볼 수 있는 상태 변수 이름(zero_roots(b))
        self.types = {}                  # 칸 키 → AST 타입 문자열(정적 집계가 칸 집합 없이 변수 종류를 정할 때 쓴다)
        self._top = None                 # (B-2026-12-15-532) 지금 번역하는 검사 식(산술 자리는 두 피연산자) — 식 안 쓰기의 읽기 순서 판정(_order_clash)

    def tree(self, n, sub, snap, written, whys, depth=0):
        d = self._tree(n, sub, snap, written, whys, depth)
        if self.typed and isinstance(d, dict) and isinstance(n, dict) and "ty" not in d:
            d["ty"] = _type_string(n)
            if n.get("nodeType") in ("BinaryOperation", "UnaryOperation"):    # (B-2026-12-15-361) 단항 - 도 unchecked 면 감긴다
                d["unc"] = self.w.ast.in_unchecked(n)
        return d

    def _tree(self, n, sub, snap, written, whys, depth=0):
        w = self.w

        def op(why):
            whys.append(why)
            return {"t": "opaque", "why": why}

        # (baseline B-2026-12-15-521, 검증 회신) 번역 깊이 상한 48 — 예전 24 는 결정 글 없는 상수였고, 걸린 꼴은 재귀가 아니라 같은 라이브러리 함수를
        #   인자 자리에 겹겹이 부른 깊은 식(mul(mul(a,b),c))이었다. 2,653 함수의 검사·산술 자리 실제 최대 깊이 27(probe_maxdepth, 되돌기 막음
        #   _alias_visit 을 둔 판; 26 이 62 자리) — 48 은 그 약 1.8 배 여유. 되도는 별칭은 깊이가 아니라 _alias_visit 이 막는다(alias_self_reassign).
        if not isinstance(n, dict) or depth > 48:
            return op("depth")
        t = n.get("nodeType")
        if t == "TupleExpression" and len(n.get("components") or []) == 1:
            return self.tree(n["components"][0], sub, snap, written, whys, depth + 1)
        c = w.const(n, sub)
        if c is not None:
            if c[0] == "bool":
                return {"t": "lit", "v": "true" if c[1] else "false"}
            if c[0] == "addr":
                return {"t": "lit", "v": "0x%040x" % c[1]}
            return _lit(c[1])
        if t in ("Identifier", "MemberAccess", "IndexAccess"):
            tg = self._alias_target(n, sub, snap)
            if tg is not None:
                # (B-516 (나)) 지역 값 별칭·멤버 투영으로 닿는 식은 구조대로 — render 글 하나("uint32(block.timestamp)")를 칸 이름으로 받지 않는다
                vk = (id(n), id(sub))
                if vk in self._alias_visit:
                    # (B-521) 같은 (마디, 치환)으로 다시 들어옴 — 끝없이 돌지 않게 멈추고 꼴을 사유로 남긴다
                    return op("alias_self_reassign" if _mentions(tg[0], _raw_of(n)) else "alias_cycle")
                self._alias_visit.add(vk)
                try:
                    return self.tree(tg[0], tg[1], snap, written, whys, depth + 1)
                finally:
                    self._alias_visit.discard(vk)
            if t == "MemberAccess" and n.get("memberName") == "length" and _DYN.fullmatch(_type_string(n.get("expression") or {})) \
                    and (n.get("expression") or {}).get("memberName") != "code":      # `addr.code.length` 는 실행 환경 값(env_code_length, _ref)
                kk = w.render(n, sub)
                if kk is None or not self.is_var(kk):
                    return op("dynamic_length")         # (B-516 (가)) 동적 bytes·string 길이 — 입력 형식이 없는 값
            k = w.render(n, sub)
            if k is not None:
                self.types.setdefault(k, _type_string(n))
                return self._zero_mark(self._ref(k, snap, written, whys), n, snap, written)
            if t == "Identifier":
                d = w.ast.nodes.get(n.get("referencedDeclaration"))
                if d is not None and d["id"] in sub:            # callee 파라미터 — render 가 못 푼 인자(지역 등)를 호출 쪽에서
                    a, s2 = sub[d["id"]]
                    return self.tree(a, s2, snap, written, whys, depth + 1)
                d = w._local_decl(n)
                if d is None:
                    return op("not_slot:%s" % n.get("name"))
                if d.get("storageLocation") == "storage":
                    return op("storage_pointer")
                if d["id"] in snap["local_written"]:
                    return op("local_written")
                if d.get("name") in snap["loops"]:
                    return op("loop_varying")
                if d["id"] in w._val_branchy:
                    return op("branchy_call")
                if d["id"] not in w._val_alias:
                    return op("local_no_init")
                init, s2 = w.alias_of(d["id"], sub)                # (v23, 2026-12-23) 같은 callee 를 여러 번 걸은 지역은 이 자리의 치환으로
                return self.tree(init, s2, snap, written, whys, depth + 1)
            k = w._local_value(n, sub, set(snap["loops"]), 0)     # 멤버·index 식 — 지역 별칭(struct 생성식·storage 포인터)·base/index 따로
            if k is not None:
                self.types.setdefault(k, _type_string(n))
                return self._zero_mark(self._ref(k, snap, written, whys), n, snap, written)
            return self._zero_mark(op("path_unresolved"), n, snap, written)
        if t == "FunctionCall":
            kind = n.get("kind")
            args = n.get("arguments") or []
            if kind == "typeConversion" and len(args) == 1:
                ts = _type_string(n)
                a = self.tree(args[0], sub, snap, written, whys, depth + 1)
                if _int_bits(ts):
                    return {"t": "cast", "type": ts, "a": a}
                if ts.startswith("address") or ts.startswith("contract ") or ts.startswith("type(contract "):
                    return {"t": "cast", "type": "address", "a": a}
                if ts.startswith("enum "):
                    # (B-2026-12-15-361, 설계 §3-6 "cast 의 타입 글", DESIGN_GAP A4) 정수 → enum: 범위 밖이면 되돌림(Panic 0x21) — 멤버 수를 단다.
                    #   (B-2026-12-15-532, 사용자 결정 '라·다-작음') z3 단계도 같은 마디 — StrictPlan.term 이 값 = 순번, 곁조건 0 ≤ a < 멤버 수로 옮긴다
                    #   (예전 z3 단계는 opaque cast:enum)
                    sz = _enum_size(w, n.get("expression") or {})
                    if sz is None:
                        return op("enum_size_unknown")
                    return {"t": "cast", "type": ts, "a": a, "enum_size": sz}
                mb = re.fullmatch(r"bytes(\d+)", ts)
                if mb and not self.typed:
                    # (B-532) bytesN ← bytesM(작으면 오른쪽 0 채움 = 왼쪽으로 8(N−M) 비트, 크면 높은 쪽 N 바이트 = 오른쪽으로 버림)·uint(8N)(같은 비트).
                    #   Solidity 0.8 은 uint ↔ bytesN 을 같은 크기끼리만 허락한다. 외부 반환 행(typed)은 예전대로 opaque
                    fs = _type_string(args[0])
                    fb, ib = re.fullmatch(r"bytes(\d+)", fs), _int_bits(fs)
                    if fb or (ib and not ib[0] and ib[1] == 8 * int(mb.group(1))):
                        return {"t": "cast", "type": ts, "a": a, "from": fs}
                return op("cast:%s" % ts.split(" ")[0])
            if kind not in (None, "functionCall"):
                return op("call_kind:%s" % kind)
            e = n.get("expression") or {}
            if e.get("nodeType") == "Identifier" and e.get("name") in _SKIP_BUILTIN:
                return op(_SKIP_BUILTIN[e["name"]])
            ret = w.call_ret(n, sub)                              # (d2-b.14 (A)) 이 자리의 치환으로 다시 묶은 callee 반환식
            if ret is not None:
                if id(n) not in w._call_straight:
                    return op("branchy_call")
                return self.tree(ret[0], ret[1], snap, written, whys, depth + 1)
            k = w.render(n, sub)
            if k is not None:                                     # 외부 view 반환 칸(IReturn)
                self.types.setdefault(k, _type_string(n))
                return self._ref(k, snap, written, whys)
            # (baseline B-2026-12-15-509) 엔진 이름을 짓지 못한 외부 조회는 그 사유(ireturn_engine_unmatched | ireturn_engine_ambiguous) — 다른 호출과 가른다
            return op((getattr(w, "call_why", None) or (lambda *_a: None))(n, sub) or "call")
        if t == "UnaryOperation":
            o = n.get("operator")
            if o == "-":
                return {"t": "neg", "a": self.tree(n.get("subExpression"), sub, snap, written, whys, depth + 1)}
            if o == "!":
                return {"t": "not", "a": self.tree(n.get("subExpression"), sub, snap, written, whys, depth + 1)}
            if o == "~" and self.typed:                               # (B-2026-12-15-361) 외부 반환 행만 — z3 단계는 예전처럼 opaque
                return {"t": "bnot", "a": self.tree(n.get("subExpression"), sub, snap, written, whys, depth + 1)}
            if o in ("++", "--") and not self.typed and not self._order_clash(n, n.get("subExpression")):
                # (B-532) 식 안 증감: 값 = 앞(prefix)은 바뀐 값, 뒤(postfix)는 읽은 값 · 곁조건 = checked 증감이 되돌리지 않음(타입 최대·0)
                return {"t": "incdec", "op": o, "prefix": bool(n.get("prefix")), "bits": list(_int_bits(_type_string(n)) or (False, 256)),
                        "a": self.tree(n.get("subExpression"), sub, snap, written, whys, depth + 1)}
            return op("side_effect:%s" % o)
        if t == "BinaryOperation":
            o = n.get("operator")
            if o in ("+", "-", "*", "/", "%", "**", "==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return {"t": "bin", "op": o, "l": self.tree(n.get("leftExpression"), sub, snap, written, whys, depth + 1),
                        "r": self.tree(n.get("rightExpression"), sub, snap, written, whys, depth + 1)}
            if self.typed and o in ("&", "|", "^", "<<", ">>"):       # (B-2026-12-15-361) 외부 반환 행만 — z3 단계는 예전처럼 opaque
                return {"t": "bin", "op": o, "l": self.tree(n.get("leftExpression"), sub, snap, written, whys, depth + 1),
                        "r": self.tree(n.get("rightExpression"), sub, snap, written, whys, depth + 1)}
            return op("bitop:%s" % o)
        if t == "Conditional":
            # (B-2026-12-15-361) 외부 반환 행 — (B-2026-12-15-532) z3 단계도 같은 마디(StrictPlan.term: If, 고르지 않은 쪽 곁조건은 그쪽을 고를 때만).
            #   예전 z3 단계의 사유 ternary 는 이제 조건·갈래 가운데 번역되지 않는 쪽의 사유로 옮겨 간다
            return {"t": "cond", "c": self.tree(n.get("condition"), sub, snap, written, whys, depth + 1),
                    "a": self.tree(n.get("trueExpression"), sub, snap, written, whys, depth + 1),
                    "b": self.tree(n.get("falseExpression"), sub, snap, written, whys, depth + 1)}
        if t == "Assignment":
            o = n.get("operator")
            if not self.typed and o in ("=", "+=", "-=", "*=", "/=", "%=") and not self._order_clash(n, n.get("leftHandSide")):
                # (B-532) 대입식의 값 = 대입한 값(`=` 는 오른쪽, `op=` 는 왼쪽 op 오른쪽 — checked 곁조건은 bin 과 같다).
                #   같은 검사 식이 대상을 다른 자리에서도 읽으면 읽기 순서(D2-35·D2-40·I53–I58)에 매이므로 opaque 그대로(_order_clash)
                r = self.tree(n.get("rightHandSide"), sub, snap, written, whys, depth + 1)
                if o == "=":
                    return r
                return {"t": "bin", "op": o[0], "l": self.tree(n.get("leftHandSide"), sub, snap, written, whys, depth + 1), "r": r}
            return op("assign_in_expr")
        if t == "Literal":
            return op("literal:%s" % n.get("kind"))
        return op("node:%s" % t)

    def _order_clash(self, n, target):
        """(B-2026-12-15-532) 식 안 쓰기 n(대입·++·--)의 대상 target 이 지금 번역하는 검사 식(self._top)의 다른 자리에서도 읽히는가 —
        그러면 값이 읽기 순서에 매여(D2-35·D2-40·I53–I58) 이 번역(대상은 진입 값으로 읽음)과 어긋날 수 있으므로 번역하지 않는다.
        대상이 이름 식이 아니면 겹침으로 본다. n 이 검사 식 밖(별칭으로 닿은 앞 문장의 대입)이면 그 쓰기는 이미 끝났으므로 겹침이 아니다.
        같은 뿌리 이름(`a[i]` 와 `a[j]`)도 같은 칸일 수 있어 겹침으로 본다."""
        raw = _raw_of(target)
        if raw is None:
            return True
        top = self._top
        if top is None or not _contains(top, n):
            return False
        root = _root(raw)
        st = [top]
        while st:
            x = st.pop()
            if isinstance(x, dict):
                if x is target:
                    continue
                if x.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess"):
                    rx = _raw_of(x)
                    if rx is not None and _root(rx) == root:
                        return True
                st.extend(v for v in x.values() if isinstance(v, (dict, list)))
            elif isinstance(x, list):
                st.extend(x)
        return False

    def _alias_target(self, n, sub, snap):
        """(B-516 (나)) ast_conds 도우미와 같은 길 — 지역 값 별칭(_local_alias_target) 또는 struct 생성식·필드 별칭 투영(_member_target)의 (식, 치환) | None.
        반복 안에서 바뀌는 지역(snap loops 의 이름)을 거치면 None(예전 _local_value 의 lw 와 같은 조건)."""
        w, t = self.w, n.get("nodeType")
        if not hasattr(w, "_member_target"):
            return None
        loops = set(snap.get("loops") or ())
        if t == "Identifier":
            d = w.ast.nodes.get(n.get("referencedDeclaration"))
            if d is None or d.get("nodeType") != "VariableDeclaration" or d.get("stateVariable") or d["id"] in w.target_params \
                    or (sub is not None and d["id"] in sub) or d.get("name") in loops:
                return None
            return w._local_alias_target(n, d, sub)
        if t == "MemberAccess":
            b = n.get("expression") or {}
            while b.get("nodeType") in ("MemberAccess", "IndexAccess"):
                b = (b.get("expression") if b.get("nodeType") == "MemberAccess" else b.get("baseExpression")) or {}
            if b.get("nodeType") == "Identifier" and b.get("name") in loops and w._local_decl(b) is not None:
                return None
            mt = w._member_target(n, sub)
            if mt[0] == "field" and mt[1] is not None:
                return mt[1], mt[2]
        return None

    def _ref(self, k, snap, written, whys):
        if k in CTX or k in self.fixed:
            return {"t": "ref", "label": k}
        k = self.concrete(k)
        r = _root(k)
        # (④, 검증 63 절 — LOG_impl I-218 이어서 95) 열쇠 안 이름(`ids[count]` 의 count — 점 뒤 멤버 이름은 빼고)이 이 자리 전에 쓰였어도 진입 값의 열쇠가
        #   아니다 — written_before(DECISIONS 59 의 셈). 예전엔 뿌리만 보아 not_slot 으로 떨어졌다
        if r not in written and "[" in k and any(nm in written for nm in re.findall(r"(?<![\w$.])[A-Za-z_$][\w$]*", k[k.index("["):])):
            r = next(nm for nm in re.findall(r"(?<![\w$.])[A-Za-z_$][\w$]*", k[k.index("["):]) if nm in written)
        if r in written:
            # 함수가 이 자리 전에 쓴 이름 — 진입 값이 아니다. (v23, 검증 2026-12-23) 칸 여부보다 먼저 본다: v23 은 앞에서 쓴 뒤 읽는 자리를
            #   입력으로 보지 않아(3층) 칸이 없으므로, 칸 검사가 먼저면 사유가 not_slot 으로 바뀌어 27-57 (다)의 기록(written_before)과 끊긴다
            whys.append("written_before")
            return {"t": "opaque", "why": "written_before"}
        if not self.is_var(k):
            # (baseline B-2026-12-15-513 (라)) 엔진에 칸이 없는 실행 환경 값은 뜻이 드러나는 사유로(not_slot 과 가른다)
            why = ("env_code_length" if k.endswith(".code.length") else "env_codehash" if k.endswith(".codehash")
                   else "env_code" if k.endswith(".code") else (self.slot_why(k) if self.slot_why else None) or "not_slot")
            whys.append(why)
            return {"t": "opaque", "why": why}
        if r in snap["loops"]:
            whys.append("loop_varying")
            return {"t": "opaque", "why": "loop_varying"}
        return {"t": "ref", "label": k}

    def _zero_mark(self, r, n, snap, written):
        """(2026-12-14 사용자 결정 "A: 빈 저장 칸을 0으로 보고 맞춤 (Recommended)", LOG_impl I-116 (가), DECISIONS 27-55 (다) 예외)
        opaque(not_slot·path_unresolved) 잎 r 이 생성기가 비운 저장 칸을 읽으면 0 값 대안 `zero`(bool false·주소 0·정수 0)를 붙인다.
        쓰는 곳은 `&&`·`||` 안뿐이다(zero_logic). 조건: 경로 뿌리가 zero_roots 의 상태 변수(storage, constant·immutable 아님)이고 이 자리 전에
        함수가 쓰지 않았고(왼쪽이 render 되지 않는 쓰기·뿌리 모르는 storage 쓰기 포함, Walk._written_any) 둘러싼 반복 안에서도 쓰이지 않으며(I-118 부터 뿌리 수준 Walk._loop_any — storage 포인터·호출 결과·callee·sstore 쓰기 포함, "*" 면 모두 제외. I-117, VERIFY_I-2026-12-14-116 보정 — 다음 회차에서는 반복 뒤쪽 쓰기가 "전"이다.
        not_slot 은 _ref 의 loops 검사보다 먼저 돌아오고 path_unresolved 는 _ref 를 거치지 않아 여기서 따로 막는다), 경로가 mapping index·정적 배열 index·struct 멤버만 지난다(동적 배열 원소는 길이 0 이라 읽으면 revert — 0 이 아니다)."""
        if r.get("t") != "opaque" or r.get("why") not in ("not_slot", "path_unresolved") or not self.zero_roots:
            return r
        root = _state_root(self.w, n)
        wa = snap.get("written_any") or ()                 # (I-117) 왼쪽이 render 되지 않는 쓰기까지(`m[f(i)] = x`), "*" = 뿌리 모르는 storage 쓰기
        la = snap.get("loops_any") or ()                   # (I-118) 둘러싼 반복 안 쓰기(뿌리 수준 — storage 포인터·호출 결과·callee·sstore 포함)
        if root is None or root not in self.zero_roots or root in written or root in snap["loops"] or root in wa or "*" in wa \
                or root in la or "*" in la:
            return r
        ts = _type_string(n)
        if ts == "bool":
            z = {"t": "lit", "v": "false"}
        elif ts.startswith("address") or ts.startswith("contract "):
            z = {"t": "lit", "v": "0x" + "0" * 40}
        elif _int_bits(ts):
            z = _lit(0)
        else:
            return r
        return {**r, "zero": z, "zroot": root}


def _contains(e, n):
    """(B-532) 식 e 안에 마디 n(같은 객체)이 있는가."""
    st = [e]
    while st:
        x = st.pop()
        if x is n:
            return True
        if isinstance(x, dict):
            st.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            st.extend(x)
    return False


_STATIC = re.compile(r"\[\d+\]( storage.*)?$")


def _enum_size(walk, e):
    """(B-2026-12-15-361) 형변환 식의 타입 이름 마디(Identifier·MemberAccess `C.E`·IdentifierPath) → 그 EnumDefinition 의 멤버 수 | None."""
    d = walk.ast.nodes.get(e.get("referencedDeclaration")) if isinstance(e, dict) else None
    if not isinstance(d, dict) or d.get("nodeType") != "EnumDefinition":
        return None
    return len(d.get("members") or []) or None


def _state_root(walk, n):
    """경로 식 n → 뿌리 상태 변수 이름 | None. mapping index·정적 배열 index·struct 멤버만 지난다."""
    depth = 0
    while isinstance(n, dict) and depth < 32:
        depth += 1
        t = n.get("nodeType")
        if t == "IndexAccess":
            b = n.get("baseExpression") or {}
            bt = _type_string(b)
            if not (bt.startswith("mapping(") or _STATIC.search(bt)):
                return None
            n = b
        elif t == "MemberAccess":
            b = n.get("expression") or {}
            if not _type_string(b).startswith("struct "):
                return None
            n = b
        elif t == "Identifier":
            d = walk.ast.nodes.get(n.get("referencedDeclaration"))
            if d is None or d.get("nodeType") != "VariableDeclaration" or not d.get("stateVariable") \
                    or d.get("constant") or d.get("mutability") in ("immutable", "constant"):
                return None
            return d.get("name")
        else:
            return None
    return None


def zero_roots(b):
    """(I-116) Builder b → 기본값 0 으로 볼 상태 변수 이름 집합: 그 뿌리 아래 생성기가 비운 저장 칸 행이 있고(by generator, 외부 반환 행 제외),
    도구가 비운 행·케이스에 놓인 칸이 하나도 없는 뿌리. 하네스는 케이스 밖 storage 를 쓰지 않으므로(생성자 건너뛰기, CASE_SCHEMA §1-2) 그 뿌리 아래는
    모두 EVM 기본값 0 이다. 지금 칸 집합 = 기준점 단계까지의 빈 칸 행(b.unfilled) — emit 이 나중에 더하는 행(concrete_key_needed 등)은 들지 않는다."""
    st = {_root(s.key) for s in b.slots if s.kind == "StateVar"}
    placed = {_root(k) for _s, k, _v in b.placed}
    gen, tool = set(), set()
    for u in b.unfilled:
        k = str(u.get("slot") or "").replace(" ", "")
        # 외부 반환·호출 행(`oracle.price()`)은 뺀다 — `(` 는 괄호 [] 밖에서만 본다. index 안 호출(`depositedTokens[holders.at(i)]`,
        #   local_index·call_index 행)은 저장 칸이다(첫 구현이 이것까지 빼 BSB getRewardsLeft 의 뿌리가 빠졌다, I-116 진단)
        if not k or "(" in _outside_brackets(k):
            continue
        r = _root(k)
        if r not in st:
            continue
        code, by = MC.classify_unfilled(u.get("reason"))
        if by == "generator" and code != "receiver_unresolved":
            gen.add(r)
        else:
            tool.add(r)
    return gen - tool - placed


def _outside_brackets(k):
    """`a[b(c)].d` → `a[].d` — 대괄호 안을 지운 꼴."""
    out, depth = [], 0
    for ch in k:
        if ch == "[":
            if depth == 0:
                out.append("[")
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                out.append("]")
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def zero_logic(t, inside=False, used=None):
    """(I-116) 식 트리 → (바꾼 트리, 0 으로 바꾼 뿌리 집합). `&&`·`||` 아래의 zero 붙은 opaque 만 0 리터럴로 바꾸고, 그 밖의 opaque 에서는
    zero 표지를 뗀다 — 바꾸지 않은 트리가 d2-b.12 와 같은 꼴이어야 soft_list 의 같은 제약 묶기(트리 JSON)가 예전과 같다
    (표지가 남아 있으면 호출 지점만 다른 같은 검사가 둘로 갈려 untranslated 행이 겹쳤다 — BSB getRewardsLeft, I-116 실측)."""
    used = set() if used is None else used
    if isinstance(t, list):
        return [zero_logic(v, inside, used)[0] for v in t], used
    if not isinstance(t, dict):
        return t, used
    if t.get("t") == "opaque":
        if inside and "zero" in t:
            used.add(t["zroot"])
            return t["zero"], used
        return {k: v for k, v in t.items() if k not in ("zero", "zroot")}, used
    ins = inside or (t.get("t") == "bin" and t.get("op") in ("&&", "||"))
    return {k: (zero_logic(v, ins, used)[0] if isinstance(v, (dict, list)) else v) for k, v in t.items()}, used


class StrictPlan(ZP.Z3Plan):
    """z3_plan 의 번역(충분 조건)을 그대로 쓰되 `&&`·`||` 는 **양쪽이 모두 번역될 때만** 옮긴다. z3_plan(27-10)은 반드시 지킬 조건이라
    `A || opaque` 를 A 로 줄여도 안전했지만(충분 조건), 선호값을 바꾸는 부드러운 제약에서는 이미 만족하는 값을 바꾸게 만든다 —
    SafeMath.mul `assert(a == 0 || c / a == b)` 가 `a == 0` 이 되어 기준점이 1 로 정한 칸을 0 으로 바꿨다(cases_b10 첫 생성, BSB 두 함수)."""

    def formula(self, t, want):
        k = t.get("t")
        if k == "not":
            return self.formula(t["a"], not want)
        if k == "bin" and t["op"] in ("&&", "||"):
            l, r = self.formula(t["l"], want), self.formula(t["r"], want)
            if l is None or r is None:
                return None
            return z3.And(l, r) if (t["op"] == "&&") == want else z3.Or(l, r)
        return super().formula(t, want)

    # ── (B-2026-12-15-532, 사용자 결정 '라·다-작음') z3_plan(27-10 도 씀)은 그대로 두고 여기서만 받는 항 ──
    def exact(self, t):
        """bool 식 → (z3 Bool, 곁조건) — 충분 조건이 아니라 값 그대로(삼항의 조건은 양쪽 갈래를 고르므로 값이 정확해야 한다).
        `&&`·`||` 오른쪽의 곁조건은 오른쪽을 계산할 때만(단락)."""
        k = t.get("t")
        if k == "not":
            e, s_ = self.exact(t["a"])
            return z3.Not(e), s_
        if k == "bin" and t["op"] in ("&&", "||"):
            l, sl = self.exact(t["l"])
            r, sr = self.exact(t["r"])
            if t["op"] == "&&":
                return z3.And(l, r), sl + ([z3.Implies(l, z3.And(*sr))] if sr else [])
            return z3.Or(l, r), sl + ([z3.Implies(z3.Not(l), z3.And(*sr))] if sr else [])
        if k == "bin" and t["op"] in ZP._CMP:
            a, ka, sa = self.term(t["l"])
            b, kb, sb = self.term(t["r"])
            if ka != kb or (ka in ("bool", "addr") and t["op"] not in ("==", "!=")):
                raise ZP._No
            return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[t["op"]], sa + sb
        v, kv, sv = self.term(t)
        if kv != "bool":
            raise ZP._No
        return v, sv

    def _branch(self, t):
        if t.get("t") == "not" or (t.get("t") == "bin" and (t["op"] in ("&&", "||") or t["op"] in ZP._CMP)):
            e, s_ = self.exact(t)
            return e, "bool", s_
        return self.term(t)

    def term(self, t):
        k = t.get("t")
        if k == "cond":
            # 삼항 = If(c, a, b) — 고르지 않은 쪽은 계산하지 않으므로 그쪽 곁조건은 그 쪽을 고를 때만
            cx, sc = self.exact(t["c"])
            a, ka, sa = self._branch(t["a"])
            b, kb, sb = self._branch(t["b"])
            if ka != kb:
                raise ZP._No
            side = list(sc) + ([z3.Implies(cx, z3.And(*sa))] if sa else []) + ([z3.Implies(z3.Not(cx), z3.And(*sb))] if sb else [])
            return z3.If(cx, a, b), ka, side
        if k == "incdec":
            a, ka, sa = self.term(t["a"])
            signed, nb = t.get("bits") or (False, 256)
            if ka != "int" or signed:
                raise ZP._No
            if t["op"] == "++":
                return (a + 1 if t["prefix"] else a), "int", sa + [a + 1 <= (1 << nb) - 1]
            return (a - 1 if t["prefix"] else a), "int", sa + [a - 1 >= 0]
        if k == "cast" and str(t.get("type", "")).startswith("enum "):
            a, ka, sa = self.term(t["a"])
            if ka != "int" or not t.get("enum_size"):
                raise ZP._No
            return a, "int", sa + [a >= 0, a < int(t["enum_size"])]          # 순번 n 이상 → Panic 0x21
        m = re.fullmatch(r"bytes(\d+)", str(t.get("type", ""))) if k == "cast" else None
        if m and t.get("from"):
            a, ka, sa = self.term(t["a"])
            if ka != "int":
                raise ZP._No
            fb = re.fullmatch(r"bytes(\d+)", t["from"])
            if fb is None:
                return a, "int", sa                                            # uint(8N) → bytesN: 같은 비트
            nt, nf = int(m.group(1)), int(fb.group(1))
            if nt >= nf:
                return a * (1 << (8 * (nt - nf))), "int", sa                   # 오른쪽 0 채움
            return a / (1 << (8 * (nf - nt))), "int", sa + [a >= 0]            # 높은 쪽 nt 바이트
        return super().term(t)

    def _domain(self):
        out = super()._domain()
        for k, v in sorted(self.vars.items()):
            x = self.z[k]
            if v.get("kind") == "int" and "lo" in v:
                out += [x >= v["lo"], x <= v["hi"]]                             # enum 순번 0..n−1
            g = v.get("ge")
            if g is not None:                                                   # 대상 잔고 ≥ msg.value(실행 중 잔고에 이미 들어 있다, C7)
                if g in self.z:
                    out.append(x >= self.z[g])
                elif isinstance(self.fixed.get(g), int):
                    out.append(x >= self.fixed[g])
        return out


def _has_opaque(t):
    if isinstance(t, dict):
        return t.get("t") == "opaque" or any(_has_opaque(v) for v in t.values() if isinstance(v, (dict, list)))
    if isinstance(t, list):
        return any(_has_opaque(v) for v in t)
    return False


def _arith_tree(a, tr):
    """산술 자리 → (조건 트리 | None, 사유). 피연산자가 모두 번역되는 식만."""
    whys = []
    bits = _int_bits(a["ts"])
    signed, nb = bits
    if signed:
        return None, "signed"
    mx = (1 << nb) - 1
    tr._top = {"l": a["l"], "r": a["r"]}                                # (B-532) 읽기 순서 판정의 꼭대기 = 이 자리의 두 피연산자
    try:
        l = tr.tree(a["l"], a["subst"], a["snap"], a["written"], whys)
        r = tr.tree(a["r"], a["subst"], a["snap"], a["written"], whys) if a["r"] is not None else _lit(1)
    finally:
        tr._top = None
    if _has_opaque(l) or _has_opaque(r):
        return None, "unresolved"
    o = a["op"]
    if o in ("-", "--"):
        return {"t": "bin", "op": ">=", "l": l, "r": r}, None
    if o in ("+", "++", "*"):
        return {"t": "bin", "op": "<=", "l": {"t": "bin", "op": "*" if o == "*" else "+", "l": l, "r": r}, "r": _lit(mx)}, None
    return {"t": "bin", "op": "!=", "l": r, "r": _lit(0)}, None          # / %


@contextlib.contextmanager
def _at(walk, snap):
    """(2026-12-14, LOG_impl I-110 (다)) 번역 동안 Walk 의 필드·포인터 별칭과 지역 쓰기 집합을 그 검사·산술 자리 시점의 것으로 바꿔 둔다 —
    걸음 끝 상태를 쓰면 나중 쓰기(`l.f = x`)가 그보다 앞 읽기에 끼어 잘못된 식이 된다(VotingEscrow.withdraw, 정적 124 함수)."""
    keep = (walk._field_alias, walk._ptr_alias, walk._local_written)
    walk._field_alias = snap.get("field_alias", walk._field_alias)
    walk._ptr_alias = snap.get("ptr_alias", walk._ptr_alias)
    walk._local_written = set(snap["local_written"])
    try:
        yield
    finally:
        walk._field_alias, walk._ptr_alias, walk._local_written = keep


def soft_list(walk, tr):
    """→ (부드러운 제약 [(seq, kind, 트리, want, where, whys)], 산술 집계). 순회 순서, 같은 자리·같은 뜻은 하나."""
    out, seen = [], set()
    ar = {"total": 0, "unresolved": 0, "signed": 0}
    for ch in walk.checks:
        want = {"check": True, "revert": False, "return": False}.get(ch["branch"])
        if want is None:
            continue                                                  # plain if·반복 조건은 검사가 아니다
        whys = []
        tr._top = ch["cond"]                                                 # (B-532) 읽기 순서 판정의 꼭대기
        try:
            with _at(walk, ch["snap"]):
                t = tr.tree(ch["cond"], ch["subst"], ch["snap"], ch["written"], whys)
        finally:
            tr._top = None
        # 같은 자리라도 호출 지점(치환)이 다르면 다른 제약. (I-116) 묶기는 0 대안을 적용한 뒤의 트리로 — 번역되는 식이 같으면 하나
        key = ("c", ch["where"]["src"], want, json.dumps(zero_logic(t)[0], sort_keys=True))
        if key in seen:
            continue
        seen.add(key)
        out.append((ch["seq"], ch["kind"], t, want, ch["where"], whys))
    for a in walk.arith:
        with _at(walk, a["snap"]):
            t, why = _arith_tree(a, tr)
        key = ("a", a["where"]["src"], a["op"], json.dumps(t, sort_keys=True) if t is not None else why)
        if key in seen:
            continue
        seen.add(key)
        ar["total"] += 1
        if t is None:
            ar[why] += 1
            continue
        out.append((a["seq"], "arith" + a["op"], t, True, a["where"], []))
    out.sort(key=lambda x: x[0])
    return out, ar


def solve(zp, forms, vars_, pinned):
    """부드러운 제약 풀기 — 결정적(seed 0, 호출마다 rlimit RLIMIT, 함수당 호출 CALLS_MAX). 벽시계는 쓰지 않는다(27-10 결정성, VERIFY 정정 (사)).
    → (바뀐 값 {키: 값}, 정보 {status kept|changed|partial|unknown, soft_sat, unsat[], calls, unknown_reason})."""
    info = {"soft_sat": 0, "unsat": [], "calls": 0}
    pin = sorted(k for k in vars_ if k in pinned)
    keys = sorted(k for k in zp.used if k not in pinned)
    s = z3.Solver()
    s.set("random_seed", 0)
    s.set("rlimit", RLIMIT)
    s.add(*zp._domain())
    s.add(*[zp._pref_eq(k) for k in pin])

    def chk(solver=None):
        info["calls"] += 1
        if info["calls"] > CALLS_MAX:
            raise _Budget("calls")
        try:
            r = (solver or s).check()
        except z3.Z3Exception as e:                               # 메모리 상한 등 z3 가 예외로 멈춘 경우
            raise _Budget("memory" if "memory" in str(e).lower() else "z3_exception")
        if r == z3.unknown:
            why = (solver or s).reason_unknown()
            raise _Budget("rlimit" if ("resource" in why or why == "canceled") else ("memory" if "memory" in why else why))
        return r

    try:
        if not forms:
            return {}, {**info, "status": "kept"}
        s.push()
        s.add(*[f for f, _k, _w in forms], *[zp._pref_eq(k) for k in keys])
        r = chk()
        s.pop()
        if r == z3.sat:
            return {}, {**info, "status": "kept", "soft_sat": len(forms)}
        for f, kind, where in forms:                              # (1) 순회 순서로 — 앞의 것과 함께 만족하면 받는다
            s.push()
            s.add(f)
            r = chk()
            s.pop()
            if r == z3.sat:
                s.add(f)
                info["soft_sat"] += 1
            else:
                info["unsat"].append({"kind": kind, "where": where})
        changed = []
        for k in keys:                                            # (2) 선호값 유지(키 순서)
            s.push()
            s.add(zp._pref_eq(k))
            r = chk()
            s.pop()
            if r == z3.sat:
                s.add(zp._pref_eq(k))
            else:
                changed.append(k)
        out = {}
        for k in changed:                                         # (3) 가장 가까운 값(같으면 작은 값)
            v, x = vars_[k], zp.z[k]
            if v["kind"] == "bool":
                val = not bool(v["pref"])
            elif v["kind"] == "addr":
                val = None
                for a in zp.addr_values:                          # 정해진 순서(0·기존 id 오름차순·리터럴·새 별칭)
                    if a == v["pref"]:
                        continue
                    s.push()
                    s.add(x == a)
                    r = chk()
                    s.pop()
                    if r == z3.sat:
                        val = a
                        break
                if val is None:
                    raise _Budget("no_addr_value")
            else:
                o = z3.Optimize()
                o.set("random_seed", 0)
                o.set("rlimit", RLIMIT)
                o.add(*s.assertions())
                p = int(v["pref"])
                d = z3.Int("d|" + k)
                o.add(d >= x - p, d >= p - x)
                o.minimize(d)
                o.minimize(x)
                if chk(o) != z3.sat:
                    raise _Budget("optimize_unsat")
                val = o.model().eval(x, model_completion=True).as_long()
            s.add(x == (z3.BoolVal(val) if v["kind"] == "bool" else val))
            out[k] = val
    except _Budget as e:
        return {}, {"status": "unknown", "unknown_reason": str(e), "soft_sat": 0, "unsat": [], "calls": info["calls"]}
    st = "partial" if info["unsat"] else ("changed" if out else "kept")
    return out, {**info, "status": st}


class _Budget(Exception):
    """결정적 상한(호출마다 rlimit·함수당 호출 수)에 닿음 — 선호값 그대로 unknown."""


def run(b, walk, pinned, int_range):
    """Builder b(기준점까지 넣은 값) → (바꿀 값 {키: (값, iq)}, 기록). pinned = 지금 값으로 묶을 칸."""
    rec = {"status": "kept", "soft_total": 0, "soft_sat": 0, "changed": [], "untranslated": []}
    if walk is None:
        rec["status"] = "no_walk"
        return {}, rec
    slots = {k: s for s, k, _v in b.placed}
    payable = walk.fn.get("stateMutability") == "payable"
    fixed = {k: v for k, v in MC.CONTEXT.items() if isinstance(v, int)}
    if payable:
        fixed.pop("msg.value", None)                              # payable 이면 msg.value 는 입력 칸(기준점이 정하는 값)
    snd = b.env.get("msg.sender", "sender")
    fixed["msg.sender"] = b.addresses.get(snd, b.addresses["sender"])["id"] if isinstance(snd, str) else MC.SENDER_ID
    fixed["tx.origin"] = MC.SENDER_ID
    fixed["this"] = MC.SELF_ID
    for _s, cont, n in b.array_lengths:
        fixed[str(cont).replace(" ", "") + ".length"] = max(fixed.get(str(cont).replace(" ", "") + ".length", 0), int(n))
    vars_ = {}
    for k, s in slots.items():
        # (B-2026-12-15-532, 라) 대상 잔고 address(this).balance 도 변수 — 하네스가 케이스 context 값 B 를 두고 호출 전 잔고를 B − msg.value 로 놓는다
        #   (harness case_v2 머리말, DECISIONS C7 · make_cases context 27-40 (사)) · 곁조건 B ≥ msg.value(아니면 H2 target_balance_below_value)
        if k in fixed or s.kind == "GlobalVar" and not (k == "msg.value" and payable) and k != "address(this).balance":
            continue
        v = b.env.get(k)
        if s.valueKind == "interval" and isinstance(v, int) and not isinstance(v, bool):
            lo, hi = int_range(s)
            vars_[k] = {"kind": "int", "signed": lo < 0, "bits": (hi - lo + 1).bit_length() - 1, "pref": v}
            if k == "address(this).balance":
                vars_[k]["ge"] = "msg.value"
        elif s.valueKind == "bool" and isinstance(v, bool):
            vars_[k] = {"kind": "bool", "pref": v}
        elif s.valueKind == "address" and isinstance(v, str) and v in b.addresses:
            vars_[k] = {"kind": "addr", "pref": b.addresses[v]["id"]}
        elif s.valueKind == "enum" and isinstance(v, str) and v in (s.enumMembers or []):
            # (B-532, 라) enum = 선언 차례 순번 0..n−1(케이스 값은 멤버 이름 — 되돌릴 때 이름으로)
            ms = list(s.enumMembers)
            vars_[k] = {"kind": "int", "signed": False, "bits": 256, "lo": 0, "hi": len(ms) - 1, "pref": ms.index(v), "enum": ms}
        elif s.valueKind == "bytes" and s.bits and isinstance(v, str) and re.fullmatch(r"0x[0-9a-fA-F]+", v) and len(v) - 2 == s.bits // 4:
            # (B-532, 라) bytesN = 8N 비트 부호 없는 정수(hex 글은 왼쪽 정렬 — 글 그대로 읽은 값)
            vars_[k] = {"kind": "int", "signed": False, "bits": s.bits, "pref": int(v, 16), "bytes": s.bits // 8}
    _pin_vals = {k: b.env.get(k) for k in pinned}
    def _slot_why(k):
        s_ = slots.get(k)
        if s_ is None or k in fixed:
            return None
        if s_.kind == "GlobalVar":
            return "z3_kind_globalvar"
        if s_.valueKind not in ("interval", "bool", "address"):
            return "z3_kind_%s" % s_.valueKind
        return "z3_value_not_concrete"
    tr = Tr(walk, lambda k: k in vars_, set(fixed),
            concrete=lambda k: concrete_key(k, _pin_vals.get, _pin_vals, lambda x: x in vars_), zero_roots=zero_roots(b),
            slot_why=_slot_why)
    zp, forms = build(walk, tr, vars_, fixed, sorted({a["id"] for a in b.addresses.values()}), rec)
    if os.environ.get("IQDEBUG_Z3_DEBUG"):                       # 진단용 — 부드러운 제약 목록을 파일에 덧붙인다(기본 꺼짐)
        with open(os.environ["IQDEBUG_Z3_DEBUG"], "a", encoding="utf-8") as fdbg:
            fdbg.write(json.dumps({"fn": walk.fn.get("name"), "vars": {k: v["pref"] for k, v in vars_.items()},
                                   "pinned": sorted(k for k in vars_ if k in pinned),
                                   "soft": [{"kind": k_, "where": w_["src"], "f": str(f_)} for f_, k_, w_ in forms]},
                                  ensure_ascii=False, default=str) + "\n")
    out, info = solve(zp, forms, vars_, pinned)
    rec.update(info)
    res = {}
    for k in sorted(out):
        val, v = out[k], vars_[k]
        if v["kind"] == "int" and "enum" in v:                         # (B-532) 순번 → 멤버 이름
            frm, val = v["enum"][v["pref"]], v["enum"][val]
            res[k] = (val, {"t": "enum", "v": val})
        elif v["kind"] == "int" and "bytes" in v:                      # (B-532) 값 → 왼쪽 정렬 hex 글(2N 자리)
            frm, val = b.env.get(k), "0x%0*x" % (2 * v["bytes"], val)
            res[k] = (val, {"t": "bytes", "hex": val})
        elif v["kind"] == "int":
            res[k] = (val, {"t": "interval", "lo": str(val), "hi": str(val)})
            frm = v["pref"]
        elif v["kind"] == "bool":
            res[k] = (val, {"t": "bool", "v": "true" if val else "false"})
            frm = v["pref"]
        else:
            if val < 0:
                alias = b._new_alias()                            # 새 별칭 표지(키 순서로 만든다 — 결정적)
            elif val == 0:
                alias = "zero"
            else:
                alias = b.id_alias.get(val) or b._literal_alias(val)
            res[k] = (alias, {"t": "address", "id": b.addresses[alias]["id"]})
            frm, val = b.env.get(k), alias
        rec["changed"].append({"slot": k, "from": frm, "to": val})
    return res, rec


def build(walk, tr, vars_, fixed, addr_domain, rec):
    """부드러운 제약 목록 → (StrictPlan, [(z3 식, kind, where)]). rec 에 arith·untranslated·soft_total·soft_capped 를 적는다."""
    softs, ar = soft_list(walk, tr)
    rec["arith"] = ar
    if len(softs) > SOFT_MAX:
        rec["soft_capped"] = len(softs)
        softs = softs[:SOFT_MAX]
    # 함수마다 새 z3 문맥 — 같은 프로세스에서 앞서 푼 함수의 문맥 상태가 결과(rlimit 소진·탐색)에 끼지 않게(결정성: 결과는 이 함수만의 것).
    #   정적 집계에서 한 함수가 프로세스 안 순서에 따라 unknown(canceled)·changed 로 갈렸다(I-106).
    z3.z3._main_ctx = None
    zp = StrictPlan(vars_, fixed, {}, addr_domain=addr_domain)
    forms = []
    for seq, kind, t, want, where, whys in softs:
        t, zused = zero_logic(t)                                     # (I-116) `&&`·`||` 안 생성기가 비운 저장 칸 = 0
        f = zp.formula(t, want)
        if f is None:
            rec["untranslated"].append({"why": sorted(set(whys)) or ["z3_kind"], "kind": kind, "where": where})
            continue
        if zused:                                                    # 있을 때만 적는다(다른 함수의 기록이 바뀌지 않게)
            rec.setdefault("unfilled_zero", []).append({"roots": sorted(zused), "kind": kind, "where": where})
        if not _uses(t, vars_):
            continue                                                 # 변수가 없는 식(상수·고정값만) — 값으로 바꿀 것이 없다
        forms.append((f, kind, where))
    rec["soft_total"] = len(forms)
    return zp, forms


def _uses(t, vars_):
    if isinstance(t, dict):
        if t.get("t") == "ref" and t.get("label") in vars_:
            return True
        return any(_uses(v, vars_) for v in t.values() if isinstance(v, (dict, list)))
    if isinstance(t, list):
        return any(_uses(v, vars_) for v in t)
    return False
