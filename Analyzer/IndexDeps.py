"""(2026-12-02) 규칙 A 의 대상 — mapping 키 값에 영향을 주는 진입 이름(인덱스 변수) 분석.

`evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.5 §3.1. 진입 이름 v(파라미터·상태변수·전역) 가 footprint 안 어떤 **mapping 접근의 키 값**에
  · 데이터 의존 — 지역변수 대입·callee 반환값·상태변수 경유
  · 키 값을 바꾸는 제어 의존 — 대입·return 이 분기에 제어 의존(post-dominator 기반, 조기 반환·루프 포함).
    정상적으로 끝나지 않는 경로(revert·require 실패 → ERROR 노드)는 빼고 계산한다. 접근 여부만 정하는 조건은 넣지 않는다
    (키 접근 자체의 제어 의존은 보지 않고, 키 식의 지역변수가 대입될 때의 제어 의존만 본다).
으로 영향을 주면 인덱스 변수다. 배열 index 는 대상이 아니다(§3.1 — 배열 입력은 위치). IReturn(외부 호출 반환값)은 출처가 아니다.

설계(2026-12-02 사용자 승인): **함수 단위 요약** — 호출자와 무관한 요약(반환값 의존·키 의존·상태변수 쓰기)을 함수마다 만들고, 호출 지점에서
callee 파라미터를 인자 식의 의존으로 번역해 조합한다. 요약은 (함수, 컨트랙트 문맥) 으로 캐시한다 — 컨트랙트 문맥이 키에 들어가는 이유는
가상 호출(`_msgSender()` 등 override)이 타깃 컨트랙트에서 정해지기 때문이다.
흐름 무관한 과대 근사 — 막는 쪽으로만 틀린다(`i = x; i = 5; m[i]` 에서도 x). 재귀 호출은 진행 중 요약을 빈 것으로 본다(과소 가능 — 드묾).

이름 표기: ("p", 파라미터) · ("s", 상태변수) · ("g", "msg.sender" 같은 전역).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import networkx as nx

from Domain.IR import Expression

_GLOBAL_ROOTS = ("msg", "block", "tx")
_ELEM = re.compile(r"^(u?int\d*|bytes\d*|address|bool|string|bytes|payable)$")
_BUILTIN_FN = {"keccak256", "sha256", "ripemd160", "ecrecover", "addmod", "mulmod", "blockhash", "gasleft",
               "require", "assert", "type"}


@dataclass
class Summary:
    ret: set = field(default_factory=set)                 # 반환값이 의존하는 이름
    keys: set = field(default_factory=set)                # mapping 키 값이 의존하는 이름
    writes: dict = field(default_factory=dict)            # 상태변수 → 그 함수가 쓴 값의 의존(자기 자신 포함)


_MAX_SEG = 4


def _cap(path: str) -> str:
    """경로를 멤버 _MAX_SEG 단계로 자른다 — 접두는 더 많은 필드를 덮으므로 막는 쪽 과대 근사. 이름 공간이 유한해져 고정점이 끝난다."""
    parts = path.split(".")
    return path if len(parts) <= _MAX_SEG + 1 else ".".join(parts[:_MAX_SEG + 1])


def _extend(names, suffix):
    """저장소·파라미터 경로 이름에 멤버 경로를 이어 붙인다(전역은 그대로). 길이는 _cap."""
    if not suffix:
        return set(names)
    return {(k, _cap(p + suffix)) if k in ("s", "p") else (k, p) for k, p in names}


def _member_base(e):
    b = getattr(e, "base", None)
    return b if b is not None else getattr(e, "expression", None)


def _is_index(e):
    return getattr(e, "base", None) is not None and getattr(e, "index", None) is not None


def _is_member(e):
    return getattr(e, "member", None) is not None and _member_base(e) is not None


def _is_call(e):
    return getattr(e, "function", None) is not None


def _children(e):
    for a in ("left", "right", "base", "index", "function", "expression",
              "condition", "true_expr", "false_expr", "start_index", "end_index"):
        v = getattr(e, a, None)
        if isinstance(v, Expression):
            yield v
    for a in ("arguments", "elements"):
        for x in (getattr(e, a, None) or []):
            if isinstance(x, Expression):
                yield x
    for x in (getattr(e, "named_arguments", None) or {}).values():
        if isinstance(x, Expression):
            yield x


def _root_ident(e):
    """대입 좌변의 뿌리 식별자(`a.b[i].c` → a). 튜플이면 None."""
    cur = e
    while isinstance(cur, Expression):
        if _is_index(cur):
            cur = cur.base
        elif _is_member(cur):
            cur = _member_base(cur)
        elif getattr(cur, "identifier", None) is not None:
            return cur.identifier
        else:
            return None
    return None


def _type_at(t, accs):
    for k in accs:
        if t is None:
            return None
        cat = getattr(t, "typeCategory", None)
        if k[0] == "index":
            t = t.mappingValueType if cat == "mapping" else (t.arrayBaseType if cat == "array" else None)
        else:
            d = getattr(t, "structDef", None) if cat == "struct" else None
            t = d.members.get(k[1]) if d is not None else None
            t = getattr(t, "typeInfo", t)
    return t


class IndexDepAnalyzer:
    def __init__(self, ccf, contract_cfgs, libs, evaluator, statevars: dict, find_modifier=None,
                 cache: dict | None = None, follow_locals=True, with_control=True):
        self.ccf, self.contract_cfgs, self.libs, self.ev = ccf, contract_cfgs or {}, libs or {}, evaluator
        self.statevars = statevars or {}
        self.find_modifier = find_modifier
        self.cache = cache if cache is not None else {}
        self.follow_locals, self.with_control = follow_locals, with_control
        self._busy: set = set()
        self.unknown: set = set()          # 흐름을 모르는 구문(dependency_unknown) — 함수 이름

    # ───────────────────────── 공개 ─────────────────────────
    def index_vars(self, fcfg) -> set:
        """타깃 함수(fcfg)의 인덱스 변수 — 진입 이름 집합. 타깃의 파라미터는 그대로 진입 이름이다."""
        return set(self.summary(fcfg).keys)

    def summary(self, f) -> Summary:
        key = (id(f), id(self.ccf), self.follow_locals, self.with_control)
        hit = self.cache.get(key)
        if hit is not None and hit[0] is f and hit[1] is self.ccf:     # id 재사용 방지 — 객체 동일성까지 확인
            return hit[2]
        if id(f) in self._busy:
            return Summary()                # 재귀 — 진행 중 요약은 빈 것
        self._busy.add(id(f))
        try:
            s = self._analyze(f)
        finally:
            self._busy.discard(id(f))
        self.cache[key] = (f, self.ccf, s)
        return s

    # ───────────────────────── 함수 하나 ─────────────────────────
    def _analyze(self, f) -> Summary:
        params = list(getattr(f, "parameters", []) or [])
        env_objs = dict(getattr(f, "related_variables", {}) or {})
        locals_ = set()
        ltypes: dict = {}                   # 지역변수 → 선언 타입(SolType) — related_variables 에 없는 지역변수의 타입
        for n in f.graph.nodes():
            for st in getattr(n, "statements", []) or []:
                if getattr(st, "statement_type", None) == "variableDeclaration":
                    names = st.var_name if isinstance(st.var_name, (list, tuple)) else [st.var_name]
                    tys = st.type_obj if isinstance(getattr(st, "type_obj", None), (list, tuple)) else [getattr(st, "type_obj", None)] * len(names)
                    for v, ty in zip(names, tys):
                        locals_.add(v)
                        if ty is not None:
                            ltypes[v] = ty
        rets = [getattr(v, "identifier", None) for v in (getattr(f, "return_vars", None) or [])]
        locals_ |= {r for r in rets if r}
        dep: dict = {p: {("p", p)} for p in params}
        for l in locals_:
            dep.setdefault(l, set())
        out = Summary()
        cd = self._control_deps(f) if self.with_control else {}
        lib = self._lib_of(f)

        def read_path(name, mems):
            """(2026-12-02, 경로 단위) 뿌리 name 의 멤버 경로 mems(index 는 무시) 를 읽은 값의 의존.
            지역변수·파라미터: 통째 대입 의존(담은 저장소·파라미터 경로에 멤버를 이어 붙임) ∪ 경로 앞부분·뒷부분 대입 의존.
            상태변수: ("s", "뿌리.멤버…") ∪ 함수 안에서 그 경로의 앞부분·뒷부분에 쓴 값의 의존(필드 구분 — 쓰기도 경로 단위)."""
            full = _cap(name + "".join("." + m for m in mems))
            is_local = name in locals_ or name in params
            if name in locals_ and not self.follow_locals:
                return set()
            r = set()
            if name in dep:
                # 이어 붙이기는 지역변수·파라미터(참조·복사본)에만 — 상태변수에 하면 `s[c] = S({i: s[c].i, …})` 가 반복마다 경로를
                #   늘려 지수적으로 폭주한다(2026-12-02, ComptrollerG7 에서 9GB). 길이는 _cap.
                suffix = "".join("." + m for m in mems)
                r |= _extend(dep[name], suffix) if (suffix and is_local) else set(dep[name])
            pfx = name
            for m in mems:
                pfx = _cap(pfx + "." + m)
                r |= dep.get(pfx, set())
            for k, v in dep.items():
                if k.startswith(full + "."):
                    r |= v
            if name in self.statevars and not is_local:
                r.add(("s", full))
            return r

        def E(e):
            """식의 값이 의존하는 이름. 부수: mapping 키 기록·callee 의 상태변수 쓰기 반영."""
            if not isinstance(e, Expression):
                return set()
            ident = getattr(e, "identifier", None)
            if ident is not None and getattr(e, "base", None) is None and not _is_call(e):
                return read_path(ident, [])
            if _is_member(e) and not _is_call(e):
                b = _member_base(e)
                if getattr(b, "identifier", None) in _GLOBAL_ROOTS and getattr(b, "base", None) is None:
                    return {("g", f"{b.identifier}.{e.member}")}
            if (_is_member(e) or _is_index(e)) and not _is_call(e):
                # 접근 사슬 — 뿌리 식별자까지 내려가며 멤버 경로·index 를 모은다
                cur, mems, r = e, [], set()
                while isinstance(cur, Expression) and not _is_call(cur) and (_is_index(cur) or _is_member(cur)):
                    if _is_index(cur):
                        ki = E(cur.index)
                        if self._is_mapping_base(cur.base, env_objs, ltypes):
                            out.keys |= ki
                        r |= ki
                        cur = cur.base
                    else:
                        mems.insert(0, cur.member)
                        cur = _member_base(cur)
                root = getattr(cur, "identifier", None) if isinstance(cur, Expression) and not _is_call(cur)                     and getattr(cur, "base", None) is None else None
                if root is not None:
                    if root in _GLOBAL_ROOTS and mems:
                        return r | {("g", f"{root}.{mems[0]}")}
                    return r | read_path(root, mems)
                return r | E(cur)               # 호출 결과 등 — 그 식의 의존
            if _is_call(e):
                return call(e)
            r = set()
            for c in _children(e):
                r |= E(c)
            return r

        def call(e):
            args = [a for a in (getattr(e, "arguments", None) or [])]
            named = dict(getattr(e, "named_arguments", None) or {})
            arg_deps = [E(a) for a in args]
            named_deps = {k: E(v) for k, v in named.items()}
            cands = self._callees(e, lib, env_objs, ltypes)
            if not cands:
                fn = e.function
                name = getattr(fn, "identifier", None) if getattr(fn, "base", None) is None else None
                if name is None and _is_member(fn):
                    b = _member_base(fn)
                    if getattr(b, "identifier", None) == "abi" or fn.member in ("encode", "encodePacked", "decode",
                                                                                   "encodeWithSelector", "encodeWithSignature"):
                        return set().union(*arg_deps, *named_deps.values()) if (arg_deps or named_deps) else set()
                    E(b)                       # 수신자 안의 키 기록
                    return set()               # 외부 호출 반환 — IReturn, 규칙 A 출처가 아니다
                if name is not None and (name in _BUILTIN_FN or _ELEM.match(name) or name in self.contract_cfgs
                                         or name[:1].isupper()):
                    return set().union(*arg_deps, *named_deps.values()) if (arg_deps or named_deps) else set()
                if getattr(fn, "typeName", None) is not None or getattr(e, "typeName", None) is not None:
                    return set().union(*arg_deps) if arg_deps else set()
                return set().union(*arg_deps, *named_deps.values()) if (arg_deps or named_deps) else set()
            res = set()
            for g, recv in cands:
                s = self.summary(g)
                gp = list(getattr(g, "parameters", []) or [])
                bind = {}
                rd = E(recv) if recv is not None else None
                ps = gp
                if recv is not None and len(gp) == len(args) + 1:
                    bind[gp[0]] = rd
                    ps = gp[1:]
                for p, d in zip(ps, arg_deps):
                    bind[p] = d
                for k, d in named_deps.items():
                    bind[k] = d
                tr = lambda names: self._translate(names, bind)
                res |= tr(s.ret)
                out.keys |= tr(s.keys)
                for sv, d in s.writes.items():
                    dep.setdefault(sv, set())
                    dep[sv] |= tr(d)
            return res

        def assign_to(lhs, d):
            if isinstance(lhs, Expression) and getattr(lhs, "elements", None) and getattr(lhs, "identifier", None) is None \
                    and getattr(lhs, "base", None) is None:
                for el in lhs.elements:
                    if el is not None:
                        assign_to(el, d)
                return
            E(lhs)                              # 좌변의 mapping 키(쓰기도 접근이다)
            r = _root_ident(lhs)
            if r is None:
                return
            idx = set()
            mems = []
            cur = lhs
            while isinstance(cur, Expression) and (_is_index(cur) or _is_member(cur)):
                if _is_index(cur):
                    idx |= E(cur.index)
                    cur = cur.base
                else:
                    mems.insert(0, cur.member)
                    cur = _member_base(cur)
            if r in locals_ or r in params:
                pk = _cap(r + "".join("." + m for m in mems))   # 지역 struct 는 필드 단위(경로 단위, index 무시)
                dep.setdefault(pk, set())
                dep[pk] |= d | idx
            elif r in self.statevars:
                pk = _cap(r + "".join("." + m for m in mems))   # 상태변수 쓰기도 경로 단위(AOC_BEP userInfo.balance ≠ .level)
                dep.setdefault(pk, set())
                dep[pk] |= d | idx

        def ctrl(n):
            r = set()
            for a in cd.get(n, ()):
                r |= E(getattr(a, "condition_expr", None))
            return r

        nodes = list(f.graph.nodes())
        for _it in range(60):
            before = (sum(len(v) for v in dep.values()), len(out.keys), len(out.ret))
            for n in nodes:
                c = ctrl(n) if self.with_control else set()
                ce = getattr(n, "condition_expr", None)
                if ce is not None:
                    E(ce)
                for st in getattr(n, "statements", []) or []:
                    t = getattr(st, "statement_type", None)
                    if t == "variableDeclaration":
                        d = E(st.init_expr) | c
                        for v in (st.var_name if isinstance(st.var_name, (list, tuple)) else [st.var_name]):
                            dep.setdefault(v, set())
                            dep[v] |= d
                    elif t == "assignment":
                        assign_to(st.left, E(st.right) | c)
                    elif t == "unary":
                        E(st.operand)
                        if st.operator in ("++", "--"):
                            assign_to(st.operand, c)
                    elif t == "return":
                        out.ret |= E(st.return_expr) | c
                    elif t == "functionCall":
                        E(st.function_expr)
                    elif t == "expression":
                        E(st.expression)
                    elif t in ("emit", "revert"):
                        for a in (getattr(st, "arguments", None) or []):
                            E(a)
            for r in rets:
                if r:
                    out.ret |= dep.get(r, set())
            if (sum(len(v) for v in dep.values()), len(out.keys), len(out.ret)) == before:
                break
        # modifier — 인자로 번역한 키 의존·상태변수 쓰기
        for name, margs in (getattr(f, "modifier_invocations", None) or []):
            mod = self.find_modifier(name) if self.find_modifier else None
            if mod is None or getattr(mod, "graph", None) is None:
                continue
            s = self.summary(mod)
            bind = {p: E(a) for p, a in zip(list(getattr(mod, "parameters", []) or []), list(margs or []))}
            out.keys |= self._translate(s.keys, bind)
            for sv, d in s.writes.items():
                dep.setdefault(sv, set())
                dep[sv] |= self._translate(d, bind)
        out.writes = {k: set(v) for k, v in dep.items()
                      if k.split(".")[0] in self.statevars and k.split(".")[0] not in locals_ and k.split(".")[0] not in params}
        # 요약 밖으로 나가는 이름은 진입 이름만(파라미터·상태변수·전역)
        return out

    # ───────────────────────── 도우미 ─────────────────────────
    @staticmethod
    def _translate(names, bind):
        """callee 이름 → 호출자 이름. 파라미터 경로(`p.f`)는 인자의 의존에 `.f` 를 이어 붙인다(경로 단위, 2026-12-02)."""
        r = set()
        for nm in names:
            if nm[0] == "p":
                root, _, rest = nm[1].partition(".")
                d = bind.get(root, set()) or set()
                r |= _extend(d, "." + rest) if rest else d
            else:
                r.add(nm)
        return r

    def _is_mapping_base(self, base, env_objs, ltypes) -> bool:
        """index 의 바탕이 mapping 인가. 모르면 True(막는 쪽 과대 근사)."""
        accs = []
        cur = base
        while isinstance(cur, Expression):
            if _is_index(cur):
                accs.append(("index",))
                cur = cur.base
            elif _is_member(cur) and not _is_call(cur):
                accs.append(("member", cur.member))
                cur = _member_base(cur)
            else:
                break
        nm = getattr(cur, "identifier", None) if isinstance(cur, Expression) else None
        obj = env_objs.get(nm) if nm is not None else None
        if obj is None and nm is not None:
            obj = self.statevars.get(nm)
        t = getattr(obj, "typeInfo", None)
        if t is None and nm is not None:
            t = ltypes.get(nm)              # 지역변수 — 선언 타입
        if t is None:
            return True
        t = _type_at(t, list(reversed(accs)))
        if t is None:
            return True
        return getattr(t, "typeCategory", None) == "mapping"

    def _lib_of(self, f):
        for lib in self.libs.values():
            try:
                if any(g is f for _, g in lib.iter_all_functions()):
                    return lib
            except Exception:               # noqa: BLE001
                continue
        return None

    def _callees(self, e, lib, env=None, ltypes=None):
        """(callee FunctionCFG, 수신자 식 | None) — 내부 호출 후보 전부(오버로드 합집합, 과대 근사)."""
        fn = e.function
        out = []
        hier = getattr(self.ev, "find_function_overloads_in_hierarchy", None)
        if getattr(fn, "identifier", None) is not None and getattr(fn, "base", None) is None and not _is_member(fn):
            name = fn.identifier
            if lib is not None and name in (getattr(lib, "functions", {}) or {}):
                out += [(g, None) for g in lib.functions[name].values()]
            elif hier is not None and self.ccf is not None:
                out += [(g, None) for g in (hier(self.ccf, name) or {}).values()]
        elif _is_member(fn):
            base, member = _member_base(fn), fn.member
            bname = getattr(base, "identifier", None) if getattr(base, "base", None) is None else None
            if bname == "super" and self.ccf is not None and hier is not None:
                for pn in getattr(self.ccf, "parent_contracts", []) or []:
                    pc = (getattr(self.ccf, "parent_cfgs", {}) or {}).get(pn) or self.contract_cfgs.get(pn)
                    if pc is not None:
                        out += [(g, None) for g in (hier(pc, member) or {}).values()]
            elif bname == "this" and self.ccf is not None and hier is not None:
                out += [(g, None) for g in (hier(self.ccf, member) or {}).values()]
            elif bname in self.libs:
                out += [(g, None) for g in (self.libs[bname].functions.get(member) or {}).values()]
            elif self.ccf is not None:
                using = [l for ls in (getattr(self.ccf, "using_libraries", {}) or {}).values() for l in ls]
                using += list(getattr(self.ccf, "using_all_libraries", []) or [])
                if lib is not None:
                    using.append(lib)
                seen = set()
                rt = self._type_name_of(base, env, ltypes)
                for l in using:
                    if id(l) in seen:
                        continue
                    seen.add(id(l))
                    for g in (getattr(l, "functions", {}).get(member) or {}).values():
                        # (2026-12-02) 받는 쪽 타입과 첫 파라미터 타입이 다르면 후보가 아니다 — 이름만 보면 `apy.add(x)`(SafeMath)에
                        #   EnumerableSet.add 까지 붙어 `_indexes[value]` 가 키로 잡혔다(BSB). 모르면 후보로 둔다(막는 쪽).
                        if rt is not None:
                            ps = list(getattr(g, "parameters", []) or [])
                            pt = getattr((getattr(g, "related_variables", {}) or {}).get(ps[0]), "typeInfo", None) if ps else None
                            pn = self._tname(pt) if pt is not None else None
                            if pn is not None and pn != rt:
                                continue
                        out.append((g, base))
        return [(g, r) for g, r in out if getattr(g, "graph", None) is not None]

    def _tname(self, t):
        try:
            return self.ev._type_name(t) if self.ev is not None and t is not None else None
        except Exception:                   # noqa: BLE001
            return None

    def _type_name_of(self, base, env, ltypes=None):
        """using-for 수신자 식의 정적 타입 이름(모르면 None). 지역변수는 선언 타입."""
        if self.ev is None:
            return None
        nm = getattr(base, "identifier", None) if getattr(base, "base", None) is None else None
        if nm is not None and nm not in (env or {}) and nm in (ltypes or {}):
            return self._tname(ltypes[nm])
        try:
            t = self.ev._static_type_of(base, dict(env or {}))
        except Exception:                   # noqa: BLE001
            return None
        return self._tname(t)

    def _control_deps(self, f) -> dict:
        """노드 → 그 노드가 제어 의존하는 분기 노드들. 정상 종료(EXIT·RETURN)에 닿지 않는 노드·ERROR 는 뺀다."""
        G = f.graph
        err = getattr(f, "error_exit", None)
        sinks = [x for x in (getattr(f, "exit_node", None), getattr(f, "return_exit", None)) if x is not None and x in G]
        if not sinks:
            return {}
        H = G.copy()
        if err is not None and err in H:
            H.remove_node(err)
        alive = set()
        for s in sinks:
            alive |= nx.ancestors(H, s) | {s}
        H = H.subgraph(alive).copy()
        V = object()
        H.add_node(V)
        for s in sinks:
            H.add_edge(s, V)
        try:
            ipdom = nx.immediate_dominators(H.reverse(copy=True), V)
        except Exception:                   # noqa: BLE001
            self.unknown.add(getattr(f, "function_name", "?"))
            return {}
        cd: dict = {}
        for a in H.nodes():
            if a is V or H.out_degree(a) < 2:
                continue
            stop = ipdom.get(a)
            for b in H.successors(a):
                runner = b
                guard = 0
                while runner is not None and runner is not stop and runner is not V and guard < 10000:
                    cd.setdefault(runner, set()).add(a)
                    nxt = ipdom.get(runner)
                    if nxt is runner:
                        break
                    runner = nxt
                    guard += 1
        return cd


def entry_name(nm) -> str:
    """("p", x) → x, ("s", x) → x, ("g", "msg.sender") → "msg.sender"."""
    return nm[1]
