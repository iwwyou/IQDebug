# -*- coding: utf-8 -*-
"""(2026-12-05, d1-c.7 2 단계 — DECISIONS B-27-10) 입력 생성기의 z3 계획기.

경계 계획(`make_cases.BoundaryPlan`)이 정한 값을 **선호값**으로 두고, 진입 조건 가운데 정상 출구로 가려면 지켜야 하는 것
(require·assert, "반드시 revert" 갈래를 피하는 if)을 z3 로 함께 푼다. 선호값이 이미 모두 지키면 아무것도 바꾸지 않는다
(이미 정상 종료하는 케이스의 값은 그대로).

번역 — 엔진이 넘긴 조건 트리(`engine_api` collect_conditions 의 `expr`, 타깃 진입 이름):
  ref   = 슬롯(정수 Int + 타입 범위, bool Bool, 주소 Int — 유한 정의역) · 문맥 전역(고정값) · 상수 이름(엔진이 정한 값)
  lit   = 정수(10 진·16 진·지수·단위), true/false, 40 자리 hex 주소
  cast  = 정수 형변환(값이 그 타입 범위 안이어야 한다는 조건을 붙여 항등) · address/payable/컨트랙트·인터페이스 형변환(항등)
  bin   = 비교 · && · || · + − × ÷ % · ** (리터럴 지수)
  opaque·그 밖 = 번역하지 않는다.
번역 규칙은 **충분 조건**이다 — 번역한 식 F 가 참이면 원래 조건이 원하는 값이 된다(못 옮기는 부분은 빼되, 빼서 약해지는 쪽으로는
빼지 않는다: `A && opaque` 를 참으로 = 번역 불가, 거짓으로 = ¬A). 나눗셈·나머지는 제수 ≠ 0·피연산자 ≥ 0 을 붙인다.

결정성 — z3 버전 고정(Z3_VERSION), random_seed 0, rlimit 고정. 목표는 사전식: (1) 선호값 유지(키 정렬 순서로 앞 키일수록 큰
가중치 — 유지 집합이 하나로 정해진다) (2) 바뀐 칸마다 키 순서대로 |v − 선호값| 최소 → v 최소.

알려진 근사(예전 경계 계획과 같다): 갈래 안·내부 호출 안의 require 도 항상 지켜야 하는 것으로 본다. 함수가 조건 전에 쓴 상태변수도
진입 값으로 본다. 매핑 칸 `m[a]`·`m[b]` 는 서로 다른 칸으로 본다(주소가 같아지면 같은 칸 — 검증 단계가 잡는다).
"""
import re

import z3

Z3_VERSION = "5.5.0"
RLIMIT = 5_000_000
_UNITS = {"wei": 1, "gwei": 10 ** 9, "szabo": 10 ** 12, "finney": 10 ** 15, "ether": 10 ** 18,
          "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800, "years": 31536000}
_INT_T = re.compile(r"(u?)int(\d*)$")
_CMP = {"==", "!=", "<", "<=", ">", ">="}
_ADDR_CASTS = {"address", "payable"}
_U256 = (1 << 256) - 1


def check_version():
    v = z3.get_version_string()
    if v != Z3_VERSION:
        raise RuntimeError("z3 %s 이 아니다(%s) — 재현성 조건(DECISIONS B-27-10). requirements.txt 의 z3-solver 를 맞출 것" % (Z3_VERSION, v))


class _No(Exception):
    """번역 불가."""


def ref_roots(t) -> set:
    """(2026-12-06, B-27-12) 조건 트리 안 ref 라벨의 뿌리 이름들(`balances[msg.sender]` → balances). guard 의 곁조건·값 포함."""
    out = set()
    if isinstance(t, dict):
        if t.get("t") == "ref":
            m = re.match(r"[A-Za-z_$][\w$]*", t.get("label") or "")
            if m:
                out.add(m.group(0))
        for v in t.values():
            if isinstance(v, (dict, list)):
                out |= ref_roots(v)
    elif isinstance(t, list):
        for v in t:
            out |= ref_roots(v)
    return out


def _int_range(signed, bits):
    bits = bits or 256
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if signed else (0, (1 << bits) - 1)


def parse_literal(v):
    """리터럴 문자열 → ('int', n) | ('bool', b) | None."""
    t = str(v).strip().replace("_", "")
    if t in ("true", "false"):
        return "bool", t == "true"
    m = re.fullmatch(r"(0x[0-9a-fA-F]+|\d+(?:\.\d+)?(?:e\d+)?)\s*([a-z]+)?", t)
    if not m:
        return None
    num, unit = m.group(1), m.group(2)
    if unit is not None and unit not in _UNITS:
        return None
    if num.startswith("0x"):
        n = int(num, 16)
    elif "e" in num or "." in num:
        mant, _, ex = num.partition("e")
        ip, _, fp = mant.partition(".")
        scale = int(ex or 0) - len(fp)
        n = int(ip + fp)
        if scale < 0:
            if n % (10 ** -scale):
                return None
            n //= 10 ** -scale
        else:
            n *= 10 ** scale
    else:
        n = int(num)
    return "int", n * _UNITS.get(unit or "wei", 1)


class Z3Plan:
    """vars: 키 → {"kind": "int"|"bool"|"addr", "signed", "bits", "pref"} (addr pref = id).
    fixed: 라벨 → 정수(문맥 전역·msg.sender·this). constants: 이름 → 정수. addr_domain: 주소 칸이 가질 수 있는 기존 id 들.
    type_names: 컨트랙트·인터페이스 이름(형변환)."""

    def __init__(self, vars_, fixed, constants, addr_domain=(), type_names=()):
        check_version()
        self.vars, self.fixed, self.constants = vars_, dict(fixed), dict(constants)
        self.type_names = set(type_names)
        self.z = {}
        for k in sorted(vars_):
            v = vars_[k]
            self.z[k] = z3.Bool("b|" + k) if v["kind"] == "bool" else z3.Int("i|" + k)
        # 주소 정의역 — 0 · 고정 주소(msg.sender·this) · 기존 별칭 id · 칸마다 새 별칭 하나(음수 표지: −1, −2, …)
        base = sorted({0, *[x for x in self.fixed.values()], *addr_domain})
        self.fresh = {}
        for i, k in enumerate(sorted(k for k, v in vars_.items() if v["kind"] == "addr")):
            self.fresh[k] = -(i + 1)
        self._base = base
        self.addr_literals = set()          # (2026-12-07) 조건에 나온 주소 리터럴(40 자리 hex) — 주소 칸이 가질 수 있는 값에 더한다
        self.addr_values = base + sorted(self.fresh.values())
        self.used = set()

    def _add_addr_literal(self, n):
        if n not in self.addr_literals and n not in self._base:
            self.addr_literals.add(n)
            # 정해진 순서: 0·기존 id 오름차순 · 리터럴 주소 오름차순 · 새 별칭
            self.addr_values = self._base + sorted(self.addr_literals) + sorted(self.fresh.values())

    # ── 번역 ─────────────────────────────────────────────────────────
    def term(self, t):
        """→ (z3 식, 종류 'int'|'bool'|'addr', 곁조건 목록)."""
        k = t.get("t")
        if k == "lit":
            # (2026-12-07) 40 자리 hex = 주소 리터럴(Solidity 주소 리터럴, 엔진 D2-38 과 같은 규칙) — 정수 파싱보다 먼저 본다.
            #   예전엔 parse_literal 이 정수로 먼저 잡아 주소 칸과의 비교가 종류 불일치로 번역에서 빠졌다
            if re.fullmatch(r"0x[0-9a-fA-F]{40}", str(t.get("v")).strip()):
                n = int(str(t["v"]).strip(), 16)
                self._add_addr_literal(n)
                return z3.IntVal(n), "addr", []
            p = parse_literal(t.get("v"))
            if p is None:
                raise _No
            return (z3.BoolVal(p[1]), "bool", []) if p[0] == "bool" else (z3.IntVal(p[1]), "int", [])
        if k == "ref":
            lb = t["label"].replace(" ", "")
            if lb == "now":
                lb = "block.timestamp"
            if lb in self.z:
                v = self.vars[lb]
                self.used.add(lb)
                return self.z[lb], v["kind"], []
            if lb in self.fixed:
                return z3.IntVal(self.fixed[lb]), ("addr" if lb in ("msg.sender", "tx.origin", "this") else "int"), []
            if lb in self.constants and isinstance(self.constants[lb], int):   # bytesN 상수(hex 문자열)는 번역하지 않는다
                return z3.IntVal(self.constants[lb]), "int", []
            raise _No
        if k == "neg":
            a, ka, sa = self.term(t["a"])
            if ka != "int":
                raise _No
            return -a, "int", sa
        if k == "cast":
            ty = t.get("type", "")
            if ty in _ADDR_CASTS or ty in self.type_names or ty[:1].isupper():   # 엔진은 컨트랙트·인터페이스 이름만 cast 로 넘긴다
                a, ka, sa = self.term(t["a"])
                if ka == "int" and ty in _ADDR_CASTS:
                    return a, "addr", sa + [a >= 0, a < (1 << 160)]
                if ka != "addr":
                    raise _No
                return a, "addr", sa
            m = _INT_T.fullmatch(ty)
            if m:
                a, ka, sa = self.term(t["a"])
                if ka != "int":
                    raise _No
                lo, hi = _int_range(not m.group(1), int(m.group(2) or 256))
                return a, "int", sa + [a >= lo, a <= hi]
            raise _No
        if k == "bin" and t["op"] in ("+", "-", "*", "/", "%", "**"):
            op = t["op"]
            a, ka, sa = self.term(t["l"])
            if op == "**":
                p = parse_literal(t["r"].get("v")) if t["r"].get("t") == "lit" else None
                if ka != "int" or p is None or p[0] != "int" or p[1] > 256:
                    raise _No
                return (a ** p[1] if p[1] else z3.IntVal(1)), "int", sa
            b, kb, sb = self.term(t["r"])
            if ka != "int" or kb != "int":
                raise _No
            side = sa + sb
            # (2026-12-06) 결과가 0 ≤ · < 2^256 이어야 한다 — 0.8 은 넘으면 revert, 그 전 판은 감싸기라 정수 의미와 다르다. 식의 타입을
            #   모르므로 부호 없는 256 비트로 본다: 충분 조건은 그대로(부호 있는 식에서 음수 결과 해를 잃을 뿐).
            if op == "+":
                return a + b, "int", side + [a + b <= _U256]
            if op == "-":
                return a - b, "int", side + [a - b >= 0]
            if op == "*":
                return a * b, "int", side + [a * b <= _U256]
            side = side + [b != 0, a >= 0, b > 0]
            return (a / b if op == "/" else a % b), "int", side
        if k == "guard":
            # (2026-12-06) 펼친 callee 본문 — 값 = return 식, 곁조건 = 본문 require/assert 가 모두 참(callee 가 revert 하지 않는다)
            v, kv, sv = self.term(t["v"])
            for c in t.get("conds") or []:
                f = self.formula(c, True)
                if f is None:
                    raise _No
                sv = sv + [f]
            return v, kv, sv
        if k in ("bin", "not"):
            f = self.formula(t, True)
            if f is None:
                raise _No
            return f, "bool", []
        raise _No

    def atom(self, t):
        """비교·bool 잎 → z3 Bool (곁조건 포함) | 번역 불가 _No."""
        if t.get("t") == "bin" and t["op"] in _CMP:
            a, ka, sa = self.term(t["l"])
            b, kb, sb = self.term(t["r"])
            if ka != kb:
                raise _No
            op = t["op"]
            if ka == "bool" and op not in ("==", "!="):
                raise _No
            if ka == "addr" and op not in ("==", "!="):
                raise _No
            r = {"==": lambda: a == b, "!=": lambda: a != b, "<": lambda: a < b, "<=": lambda: a <= b,
                 ">": lambda: a > b, ">=": lambda: a >= b}[op]()
            return z3.And(r, *(sa + sb)) if (sa or sb) else r
        a, ka, sa = self.term(t)
        if ka != "bool":
            raise _No
        return z3.And(a, *sa) if sa else a

    def formula(self, t, want):
        """충분 조건 F(⇒ 조건 = want) | None."""
        k = t.get("t")
        if k == "not":
            return self.formula(t["a"], not want)
        if k == "bin" and t["op"] in ("&&", "||"):
            l, r = self.formula(t["l"], want), self.formula(t["r"], want)
            conj = (t["op"] == "&&") == want      # 둘 다 필요(&& 참·|| 거짓) / 하나면 충분(&& 거짓·|| 참)
            if conj:
                return None if l is None or r is None else z3.And(l, r)
            xs = [x for x in (l, r) if x is not None]
            return None if not xs else (xs[0] if len(xs) == 1 else z3.Or(*xs))
        try:
            a = self.atom(t)
        except _No:
            return None
        if want:
            return a
        # 거짓으로: 비교면 부정 비교(곁조건 유지), 그 밖은 Not
        if k == "bin" and t["op"] in _CMP:
            neg = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}[t["op"]]
            return self.atom({**t, "op": neg})
        # (2026-12-06) 그 밖(bool 값·펼친 bool callee)은 값만 부정하고 곁조건은 그대로 — Not(And(값, 곁)) 은 곁조건이 거짓이어도
        #   참이 돼 충분 조건이 아니다
        v, _kv, sv = self.term(t)
        return z3.And(z3.Not(v), *sv) if sv else z3.Not(v)

    # ── 풀기 ─────────────────────────────────────────────────────────
    def _domain(self):
        out = []
        for k, v in self.vars.items():
            x = self.z[k]
            if v["kind"] == "int":
                lo, hi = _int_range(v.get("signed"), v.get("bits"))
                out += [x >= lo, x <= hi]
            elif v["kind"] == "addr":
                out.append(z3.Or(*[x == a for a in self.addr_values]))
        return out

    def _pref_eq(self, k):
        v = self.vars[k]
        return self.z[k] == (z3.BoolVal(bool(v["pref"])) if v["kind"] == "bool" else z3.IntVal(int(v["pref"])))

    def solve(self, hard):
        """hard: [(z3 식, 출처 텍스트)]. → {"status": "kept"|"changed"|"unsat"|"unknown", "changed": {키: 값}}.
        주소 값이 음수면 새 별칭 표지(호출 쪽이 새 별칭을 만든다)."""
        if not hard:
            return {"status": "kept", "changed": {}}
        keys = sorted(self.used)
        dom = self._domain()
        s = z3.Solver()
        s.set("random_seed", 0)
        s.set("rlimit", RLIMIT)
        s.add(*dom)
        s.add(*[h for h, _t in hard])
        s.push()
        s.add(*[self._pref_eq(k) for k in keys])
        r = s.check()
        s.pop()
        if r == z3.sat:
            return {"status": "kept", "changed": {}}
        r0 = s.check()
        if r0 == z3.unsat:
            return {"status": "unsat", "changed": {}}
        if r0 != z3.sat:
            return {"status": "unknown", "changed": {}}
        # (1) 선호값 유지 — 키 순서로 하나씩: 유지할 수 있으면 고정(사전식, 유지 집합이 하나로 정해진다)
        changed = []
        for k in keys:
            s.push()
            s.add(self._pref_eq(k))
            rk = s.check()
            s.pop()
            if rk == z3.sat:
                s.add(self._pref_eq(k))
            elif rk == z3.unsat:
                changed.append(k)
            else:
                return {"status": "unknown", "changed": {}}
        # (2) 바뀐 칸 — 키 순서로 선호값에 가장 가까운 값(같으면 작은 값)으로 고정
        out = {}
        for k in changed:
            v, x = self.vars[k], self.z[k]
            if v["kind"] == "bool":
                val = not bool(v["pref"])
                s.add(x == z3.BoolVal(val))
                out[k] = val
                continue
            if v["kind"] == "addr":
                val = None
                for a in self.addr_values:          # 정해진 순서(0·기존 id 오름차순·새 별칭)
                    if a == v["pref"]:
                        continue
                    s.push()
                    s.add(x == a)
                    ra = s.check()
                    s.pop()
                    if ra == z3.sat:
                        val = a
                        break
                if val is None:
                    return {"status": "unknown", "changed": {}}
                s.add(x == val)
                out[k] = val
                continue
            o = z3.Optimize()
            o.set("random_seed", 0)
            o.set("rlimit", RLIMIT)
            o.add(*s.assertions())
            p = int(v["pref"])
            d = z3.Int("d|" + k)
            o.add(d >= x - p, d >= p - x)
            o.minimize(d)
            o.minimize(x)
            if o.check() != z3.sat:
                return {"status": "unknown", "changed": {}}
            val = o.model().eval(x, model_completion=True).as_long()
            s.add(x == val)
            out[k] = val
        return {"status": "changed", "changed": out}
