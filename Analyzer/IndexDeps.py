"""(2026-12-02) 규칙 A 의 대상 — mapping 키 값에 영향을 주는 진입 이름(인덱스 변수) 분석.

`evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.5 §3.1. 진입 이름 v(파라미터·상태변수·전역) 가 footprint 안 어떤 **mapping 접근의 키 값**에
  · 데이터 의존 — 지역변수 대입·callee 반환값·상태변수 경유
  · 키 값을 바꾸는 제어 의존 — 대입·return 이 분기에 제어 의존(post-dominator 기반, 조기 반환·루프 포함).
    정상적으로 끝나지 않는 경로(revert·require 실패 → ERROR 노드)는 빼고 계산한다. 접근 여부만 정하는 조건은 넣지 않는다
    (키 접근 자체의 제어 의존은 보지 않고, 키 식의 지역변수가 대입될 때의 제어 의존만 본다).
    "정상 종료 경로만" 은 제어 의존에만 적용한다 — 데이터 의존은 모든 노드를 본다(막는 쪽 과대 근사).
으로 영향을 주면 인덱스 변수다. 배열 index 는 대상이 아니다(§3.1 — 배열 입력은 위치). IReturn(외부 호출 반환값)은 출처가 아니다.

설계(2026-12-02 사용자 승인): **함수 단위 요약** — 호출자와 무관한 요약(반환값 의존·키 의존·상태변수 쓰기·참조 파라미터 쓰기)을
함수마다 만들고, 호출 지점에서 callee 파라미터를 인자 식의 의존으로 번역해 조합한다. 요약은 (함수, 컨트랙트 문맥) 으로 캐시한다 —
컨트랙트 문맥이 키에 들어가는 이유는 가상 호출(`_msgSender()` 등 override)이 타깃 컨트랙트에서 정해지기 때문이다.
흐름 무관한 과대 근사 — 막는 쪽으로만 틀린다(`i = x; i = 5; m[i]` 에서도 x).

(2026-12-02, 검토 라운드 11 — 놓침 수정)
  · 번역된 상태변수 이름은 호출자가 그 경로에 쓴 값의 의존으로 푼다(`key = x; g()` 의 g 가 `m[key]` → x). modifier 도 같다.
  · modifier 효과는 본문 고정점 안에서 합친다(modifier 가 쓴 값을 본문이 키로, 본문이 쓴 값을 modifier 가 `_;` 뒤에서 키로).
  · storage 참조·참조 파라미터의 멤버 쓰기는 가리키는 저장소 경로에도 쓴다(별칭). 참조 파라미터 쓰기는 요약(`pwrites`)으로 호출자에 전달.
  · callee 의 쓰기에는 호출 지점의 제어 의존을 더한다(`if (flag) setKey();`).
  · `delete` 는 대입. 식 안 부수효과(`flag && (++i > 0)`)는 엔진의 `SideEffects` 로 풀어 조건부 효과로 처리.
  · 고정점은 수렴할 때까지(예산을 넘으면 unknown). 재귀는 호출 그래프 SCC 단위 고정점(`_solve`·`_solve_scc`).
  · Yul builtin 은 인자 합집합. 저장소·메모리를 직접 쓰는 builtin(sstore·mstore …)·미지원 Yul 은 unknown(따라가지 못함).
  unknown = "이 함수에서 규칙 A 분류가 완전하다고 말할 수 없다" — 엔진이 diagnostics·`_index_unknown` 으로 드러낸다.

이름 표기: ("p", 파라미터) · ("s", 상태변수) · ("g", "msg.sender" 같은 전역).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import networkx as nx

from Domain.IR import Expression


def dispatch_overloads(ev, ccf, name, super_of=None, cur_fn=None) -> list:
    """(2026-12-16 결함 수정, LOG_impl I-164 — tv9 Asset.markAsRedeemed, 진단 I-163) 이름 호출 `f(…)`·`this.f(…)`·`super.f(…)` 의 callee 후보를
    해석기 디스패치(Evaluation._dispatch, 이름 호출은 allow_abstract)와 같게 고른다: 대상 ccf 의 C3 선형화에서 시그니처마다 **본문 있는 첫 함수**,
    본문이 하나도 없으면 첫 선언(D2-37 미구현 요약이 받는다). 오버로드는 시그니처별로 모두 후보다(인자로 하나를 고르지 않는 과대 근사 — 예전과 같다).
    super_of = True 면 `super.f()` — 선형화에서 cur_fn 의 소유 컨트랙트 **다음**부터(Evaluation 0-1 super 갈래). 소유 컨트랙트를 모르거나
    선형화에 없으면 대상 자신만 뺀 전체(과대 근사, 빠지는 후보가 없게).
    예전 칸 도출·규칙 A 는 Evaluation.find_function_overloads_in_hierarchy(대상, 그다음 부모를 선언 순서로 깊이 우선 내려가 그 이름을 처음 가진
    컨트랙트의 집합 — 본문 없는 interface 선언이라도)를 써서, 첫 부모 쪽에 interface 선언이 있으면 실제로 실행되는 본문을 걷지 않았다
    (Asset `ownerOf` → IERC721 선언, `_owners[tokenId]` 칸 없음). super 는 대상의 직속 부모마다의 합집합이라 부모 함수 안의 super 가
    자기 자신으로 가 실제 대상을 놓쳤다(ERC721Enumerable 안 `super._beforeTokenTransfer` → ERC721 본문 빠짐, I-163 정적 걸음 14 함수)."""
    if ev is None or ccf is None:
        return []
    L = ev.linearize(ccf)
    if super_of:
        names = [ev._cfg_name(c) for c in L]
        fn = getattr(cur_fn, "_live_origin", cur_fn)
        own = getattr(fn, "owner_contract", None)
        L = L[names.index(own) + 1:] if own in names else L[1:]
    out = []
    for _sig, fs in ev._functions_named(L, name).items():
        out.append(next((f for f in fs if getattr(f, "has_body", False)), fs[0]))
    return out

_GLOBAL_ROOTS = ("msg", "block", "tx")
_ELEM = re.compile(r"^(u?int\d*|bytes\d*|address|bool|string|bytes|payable)$")
_BUILTIN_FN = {"keccak256", "sha256", "ripemd160", "ecrecover", "addmod", "mulmod", "blockhash", "gasleft",
               "require", "assert", "type"}
# 저장소·메모리를 직접 쓰거나 슬롯 번호로 읽는 Yul builtin — 의존을 따라가지 못한다(unknown)
_YUL_UNTRACKED = {"sstore", "sload", "tstore", "tload", "mstore", "mstore8", "mcopy", "calldatacopy", "codecopy",
                  "returndatacopy", "extcodecopy", "call", "callcode", "delegatecall", "staticcall"}
_FIXPOINT_BUDGET = 1000          # 함수 안 고정점 반복 — 이름 공간이 유한해 끝나지만, 넘으면 unknown
_RECURSION_BUDGET = 50           # 재귀 SCC 고정점 반복 횟수


@dataclass
class Summary:
    ret: set = field(default_factory=set)                 # 반환값이 의존하는 이름
    keys: set = field(default_factory=set)                # mapping 키 값이 의존하는 이름
    writes: dict = field(default_factory=dict)            # 상태변수 경로 → 그 함수가 쓴 값의 의존(자기 자신 포함)
    pwrites: dict = field(default_factory=dict)           # 참조 파라미터 경로(`p.key`) → 쓴 값의 의존 — 호출자 저장소로 번역

    def same(self, o) -> bool:
        return (self.ret == o.ret and self.keys == o.keys and self.writes == o.writes and self.pwrites == o.pwrites)


_MAX_SEG = 4


def _cap(path: str) -> str:
    """경로를 멤버 _MAX_SEG 단계로 자른다 — 접두는 더 많은 필드를 덮으므로 막는 쪽 과대 근사. 이름 공간이 유한해져 고정점이 끝난다."""
    if path.count(".") <= _MAX_SEG:
        return path
    return ".".join(path.split(".")[:_MAX_SEG + 1])


def _extend(names, suffix, container=None):
    """저장소·파라미터 경로 이름에 멤버 경로를 이어 붙인다(전역은 그대로). 길이는 _cap.
    container(이름) 가 주어지면 그 이름이 컨테이너(struct·배열·mapping)를 가리킬 때만 잇고, 아니면 이름을 그대로 둔다(2026-12-03) —
    값(스칼라) 이름에 멤버를 이으면 `_operationBalances.amount.currentBlock.currentBlock…` 같은 뜻 없는 이름이 조합으로 불어나
    VotingEscrow 에서 이름 4,126 개·165 초였다. 그대로 둔 이름은 close() 가 그 아래 경로까지 풀므로 막는 쪽이다."""
    if not suffix:
        return set(names)
    return {(k, _cap(p + suffix)) if k in ("s", "p") and (container is None or container((k, p + suffix))) else (k, p)
            for k, p in names}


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


def _node_items(n):
    """노드의 문장들 → [(문장, 추가 조건식들)]. 식 안 부수효과는 엔진의 SideEffects 로 풀어 효과 문장으로 앞에 둔다
    (`flag && (++i > 0)` → (`++i`, [flag])). 풀 수 없으면(미지원 부수효과 — 해석 때 오류) 원래 문장만."""
    from Interpreter.Semantics.SideEffects import purify_statement, purify_expr
    items = []

    def flat(effs, conds):
        for x in effs:
            if getattr(x, "statement_type", None) == "guarded":
                flat(x.effects, conds + (x.cond,))
            else:
                items.append((x, conds))
    ce = getattr(n, "condition_expr", None)
    if ce is not None:
        try:
            flat(purify_expr(ce)[1], ())
        except Exception:                   # noqa: BLE001
            pass
    for st in getattr(n, "statements", []) or []:
        try:
            effs, pure = purify_statement(st)
        except Exception:                   # noqa: BLE001
            effs, pure = [], st
        flat(effs, ())
        items.append((pure, ()))
    return items


class IndexDepAnalyzer:
    def __init__(self, ccf, contract_cfgs, libs, evaluator, statevars: dict, find_modifier=None,
                 cache: dict | None = None, follow_locals=True, with_control=True):
        self.ccf, self.contract_cfgs, self.libs, self.ev = ccf, contract_cfgs or {}, libs or {}, evaluator
        self.statevars = statevars or {}
        self.find_modifier = find_modifier
        self.cache = cache if cache is not None else {}
        self.follow_locals, self.with_control = follow_locals, with_control
        self._active: list = []            # 풀고 있는 SCC 들(바깥 → 안) — 각각 {함수 id: 지금까지 요약}
        self._leaky: list = []             # 같은 깊이 — 바깥 SCC 의 미완성 요약에 기댔는가(그러면 캐시하지 않는다)
        self._calls_memo: dict = {}        # 함수 id → (함수, 내부 callee 후보 목록)
        self.unknown: set = set()          # 흐름을 따라가지 못한 곳(dependency_unknown) — "함수: 사유"

    # ───────────────────────── 공개 ─────────────────────────
    def index_vars(self, fcfg) -> set:
        """타깃 함수(fcfg)의 인덱스 변수 — 진입 이름 집합. 타깃의 파라미터는 그대로 진입 이름이다."""
        return set(self.summary(fcfg).keys)

    def _unk(self, f, why):
        self.unknown.add(f"{getattr(f, 'function_name', '?')}: {why}")

    def _key(self, f):
        return (id(f), id(self.ccf), self.follow_locals, self.with_control)

    def _cached(self, f):
        hit = self.cache.get(self._key(f))
        if hit is not None and hit[0] is f and hit[1] is self.ccf:     # id 재사용 방지 — 객체 동일성까지 확인
            return hit[2]
        return None

    def summary(self, f) -> Summary:
        """(2026-12-02, 검토 라운드 11) 재귀는 호출 그래프의 SCC 단위 고정점으로 — 묶음의 모든 함수를 함께, 요약이 바뀌지 않을 때까지.
        진행 중 요약을 빈 것으로 보던 방식은 재귀를 통한 의존을 놓쳤고, 함수별로 다시 분석하는 방식은 오버로드 묶음(`mul_`)에서 지수적이었다."""
        c = self._cached(f)
        if c is not None:
            return c
        fid = id(f)
        for lvl in range(len(self._active) - 1, -1, -1):
            if fid in self._active[lvl]:
                for j in range(lvl + 1, len(self._active)):
                    self._leaky[j] = True       # 호출 그래프가 못 본 간선으로 바깥 묶음에 기댐 — 안쪽 결과는 캐시하지 않는다
                return self._active[lvl][fid]
        return self._solve(f)[fid]

    def _calls_of(self, f) -> list:
        """함수의 내부 callee 후보(`_callees` 와 같은 해석) + modifier — 호출 그래프의 간선."""
        m = self._calls_memo.get(id(f))
        if m is not None and m[0] is f:
            return m[1]
        env_objs = dict(getattr(f, "related_variables", {}) or {})
        _, ltypes = self._locals_info(f)
        lib = self._lib_of(f)
        outs, seen = [], set()

        def add(g):
            if g is not None and getattr(g, "graph", None) is not None and id(g) not in seen:
                seen.add(id(g))
                outs.append(g)

        def walk(x, depth=0):
            if depth > 200:
                return
            if isinstance(x, Expression):
                if _is_call(x):
                    try:
                        for g, _r in self._callees(x, lib, env_objs, ltypes, cur=f):
                            add(g)
                    except Exception:           # noqa: BLE001
                        pass
                for ch in _children(x):
                    walk(ch, depth + 1)
            elif isinstance(x, (list, tuple)):
                for y in x:
                    walk(y, depth + 1)
        for n in f.graph.nodes():
            walk(getattr(n, "condition_expr", None))
            for st in getattr(n, "statements", []) or []:
                for v in (getattr(st, "__dict__", None) or {}).values():
                    walk(v)
        for name, margs in (getattr(f, "modifier_invocations", None) or []):
            add(self.find_modifier(name) if self.find_modifier else None)
            walk(list(margs or []))
        self._calls_memo[id(f)] = (f, outs)
        return outs

    def _solve(self, f) -> dict:
        """f 에서 닿는 아직 캐시 안 된 함수들의 SCC 를 Tarjan 으로 구해 callee 쪽부터 푼다. → {함수 id: 요약}(f 포함)."""
        active = set().union(*[set(a) for a in self._active]) if self._active else set()

        def succ(v):
            return [g for g in self._calls_of(v) if id(g) not in active and self._cached(g) is None]
        index, low, on, st, sccs = {}, {}, set(), [], []
        counter = [0]
        work = [(f, iter(succ(f)))]
        index[id(f)] = low[id(f)] = 0
        counter[0] = 1
        st.append(f)
        on.add(id(f))
        while work:
            v, it = work[-1]
            adv = False
            for w in it:
                if id(w) not in index:
                    index[id(w)] = low[id(w)] = counter[0]
                    counter[0] += 1
                    st.append(w)
                    on.add(id(w))
                    work.append((w, iter(succ(w))))
                    adv = True
                    break
                if id(w) in on:
                    low[id(v)] = min(low[id(v)], index[id(w)])
            if adv:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[id(u)] = min(low[id(u)], low[id(v)])
            if low[id(v)] == index[id(v)]:
                comp = []
                while True:
                    w = st.pop()
                    on.discard(id(w))
                    comp.append(w)
                    if w is v:
                        break
                sccs.append(comp)
        res = {}
        for comp in sccs:                       # Tarjan 은 callee 쪽 SCC 부터 낸다
            res.update(self._solve_scc(comp))
        return res

    def _solve_scc(self, comp) -> dict:
        rec = len(comp) > 1 or any(g is comp[0] for g in self._calls_of(comp[0]))
        part = {id(m): Summary() for m in comp}
        self._active.append(part if rec else {})
        self._leaky.append(False)
        try:
            if not rec:
                part[id(comp[0])] = self._analyze(comp[0])
            else:
                for _ in range(_RECURSION_BUDGET):
                    changed = False
                    for m in comp:
                        s = self._analyze(m)
                        if not part[id(m)].same(s):
                            part[id(m)] = s
                            changed = True
                    if not changed:
                        break
                else:
                    for m in comp:
                        self._unk(m, "재귀 요약이 수렴하지 않음")
        finally:
            self._active.pop()
            leaky = self._leaky.pop()
        if not leaky:
            for m in comp:
                self.cache[self._key(m)] = (m, self.ccf, part[id(m)])
        return part

    @staticmethod
    def _locals_info(f):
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
        return locals_, ltypes

    # ───────────────────────── 함수 하나 ─────────────────────────
    def _analyze(self, f) -> Summary:
        params = list(getattr(f, "parameters", []) or [])
        env_objs = dict(getattr(f, "related_variables", {}) or {})
        locals_, ltypes = self._locals_info(f)
        rets = [getattr(v, "identifier", None) for v in (getattr(f, "return_vars", None) or [])]
        locals_ |= {r for r in rets if r}
        dep: dict = {p: {("p", p)} for p in params}
        for l in locals_:
            dep.setdefault(l, set())
        out = Summary()
        cd = self._control_deps(f) if self.with_control else {}
        lib = self._lib_of(f)
        cur_c = [set()]                     # 지금 처리 중인 문장의 제어 의존 — callee 쓰기에 더한다
        callmemo: dict = {}                 # (호출 식, callee) → (요약, 인자 의존 크기, 번역된 반환값 의존)
        # (2026-12-02) 참조·복사본이 가리키는 저장소/파라미터 경로(별칭). 값 의존(dep)과 분리한다 — 섞으면 `borrowState = compBorrowState[cToken]`
        #   의 index 의존 cToken 까지 "가리키는 곳" 으로 보아 `cToken.block` 같은 거짓 경로에 쓰고 키 cToken 으로 닫혔다(ComptrollerG7).
        alias: dict = {p: {("p", p)} for p in params}

        def root_type(kind, root):
            if kind == "s":
                return getattr(self.statevars.get(root), "typeInfo", None)
            t = getattr(env_objs.get(root), "typeInfo", None)
            return t if t is not None else ltypes.get(root)

        def is_ref(kind, path):
            """경로 뿌리가 참조형(struct·array·mapping)인가 — 별칭 쓰기 대상. 모르면 True(막는 쪽)."""
            t = root_type(kind, path.split(".")[0])
            if t is None:
                return True
            return getattr(t, "typeCategory", None) in ("struct", "array", "mapping")

        def path_type(k, q):
            """이름(종류, 경로) → 그 경로의 타입(index 는 mapping·배열을 건너 struct 까지 내려가 멤버를 찾는다). 모르면 None."""
            parts = q.split(".")
            t = root_type(k, parts[0])
            for m in parts[1:]:
                for _ in range(8):
                    cat = getattr(t, "typeCategory", None)
                    if cat == "mapping":
                        t = getattr(t, "mappingValueType", None)
                    elif cat == "array":
                        t = getattr(t, "arrayBaseType", None)
                    else:
                        break
                d = getattr(t, "structDef", None) if getattr(t, "typeCategory", None) == "struct" else None
                if d is None:
                    return None
                mt = d.members.get(m)
                t = getattr(mt, "typeInfo", mt)
            return t

        def container(nm):
            """이어 붙인 경로가 실제 타입으로 풀리는가(멤버가 그 struct 에 있다) — 아니면 잇지 않는다."""
            return nm[0] in ("s", "p") and path_type(nm[0], nm[1]) is not None

        def local_is_ref(v):
            t = ltypes.get(v)
            if t is None:
                t = getattr(env_objs.get(v), "typeInfo", None)
            return getattr(t, "typeCategory", None) in ("struct", "array", "mapping")

        def loc_of(e):
            """식이 가리키는 저장소/파라미터 경로 이름들(접근 사슬·식별자, index 무시). 모르면 None."""
            mems = []
            cur = e
            while isinstance(cur, Expression) and not _is_call(cur) and (_is_index(cur) or _is_member(cur)):
                if _is_index(cur):
                    cur = cur.base
                else:
                    mems.insert(0, cur.member)
                    cur = _member_base(cur)
            if not isinstance(cur, Expression) or _is_call(cur) or getattr(cur, "base", None) is not None:
                return None
            nm = getattr(cur, "identifier", None)
            if nm is None or nm in _GLOBAL_ROOTS:
                return None
            if nm in alias:
                base = alias[nm]
            elif nm in self.statevars and nm not in locals_ and nm not in params:
                base = {("s", nm)}
            else:
                return None
            return _extend(base, "".join("." + m for m in mems))

        def idx_of(e):
            """접근 사슬의 index 식 의존(키 기록 포함) — 참조가 어느 칸을 가리키는지를 정하는 값."""
            r = set()
            cur = e
            while isinstance(cur, Expression) and not _is_call(cur) and (_is_index(cur) or _is_member(cur)):
                if _is_index(cur):
                    ki = E(cur.index)
                    if self._is_mapping_base(cur.base, env_objs, ltypes):
                        out.keys |= ki
                    r |= ki
                    cur = cur.base
                else:
                    cur = _member_base(cur)
            return r

        ver = [0]                           # dep 이 바뀔 때마다 +1 — 이름별 resolve 결과 재사용
        kids: dict = {}                     # 경로 → 그 경로를 접두로 갖는 dep 키들(전체 훑기 대신)
        rcache: dict = {}
        shadow = locals_ | set(params)

        def _register(pk):
            parts = pk.split(".")
            for i in range(1, len(parts)):
                kids.setdefault(".".join(parts[:i]), set()).add(pk)

        for _k in list(dep):
            _register(_k)

        def _contrib(nm):
            c = rcache.get(nm)
            if c is not None and c[0] == ver[0]:
                return c[1]
            k, q = nm
            r = set()
            if not (k == "s" and q.split(".")[0] in shadow):      # 같은 이름 지역변수가 가림
                parts = q.split(".")
                for i in range(1, len(parts) + 1):
                    # 자기 경로의 접두 이름(파라미터 `p` 의 초기 의존 ("p","p") 등)은 더 거친 같은 이름이라 뺀다 — 경로 정밀도 유지
                    for x in dep.get(".".join(parts[:i]), ()):
                        if not (x[0] == k and (q == x[1] or q.startswith(x[1] + "."))):
                            r.add(x)
                for kk in kids.get(q, ()):
                    r |= dep[kk]
            rcache[nm] = (ver[0], r)
            return r

        def close(names):
            """경로 이름 → 이 함수가 그 경로(앞부분·뒷부분)에 쓴 값의 의존까지, 추이적으로(흐름 무관 — 막는 쪽).
            (2026-12-02) 고정점 안에서는 번역된 경로 이름을 풀지 않고 들고 다니다가 끝난 뒤 한 번 푼다 — 고정점마다 풀면
            ComptrollerG7 에서 함수 하나 40 초. 호출자는 callee 의 쓰기를 자기 dep 에 합치므로 타깃에서 닫으면 빠짐이 없다."""
            seen = set(names)
            work = [nm for nm in seen if nm[0] in ("s", "p")]
            while work:
                for x in _contrib(work.pop()):
                    if x not in seen:
                        seen.add(x)
                        if x[0] in ("s", "p"):
                            work.append(x)
            return seen

        def write_path(pk, d):
            cur = dep.get(pk)
            if cur is None:
                cur = dep[pk] = set()
                _register(pk)
                ver[0] += 1
            n = len(cur)
            cur |= d
            if len(cur) != n:
                ver[0] += 1

        def read_path(name, mems):
            """(2026-12-02, 경로 단위) 뿌리 name 의 멤버 경로 mems(index 는 무시) 를 읽은 값의 의존.
            지역변수·파라미터: 통째 대입 의존(담은 저장소·파라미터 경로에 멤버를 이어 붙여 그 경로에 쓴 값까지) ∪ 경로 앞부분·뒷부분 대입 의존.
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
                if is_local and name in alias:
                    # 가리키는 경로에 멤버를 이어 붙인다(그 경로에 별칭으로 쓴 값은 끝에서 close 가 푼다) ∪ 어느 칸인지 정한 값의 의존
                    r |= (dep[name] - alias[name]) | _extend(alias[name], suffix)
                elif suffix and is_local:
                    r |= _extend(dep[name], suffix, container)   # 별칭을 모르는 참조(호출이 돌려준 storage 참조 등) — 컨테이너 이름에만 잇는다
                else:
                    r |= set(dep[name])
            pfx = name
            for m in mems:
                pfx = _cap(pfx + "." + m)
                r |= dep.get(pfx, set())
            for k in kids.get(full, ()):
                r |= dep[k]
            if name in self.statevars and not is_local:
                r.add(("s", full))
            return r

        def E(e):
            """식의 값이 의존하는 이름. 부수: mapping 키 기록·callee 의 상태변수 쓰기 반영."""
            if not isinstance(e, Expression):
                return set()
            ctx = getattr(e, "context", None)
            if ctx is not None and ctx.startswith("Yul"):
                if ctx == "YulUnsupportedStatement":
                    self._unk(f, f"미지원 Yul `{getattr(e, 'identifier', '')}`")
                    return set()
                if ctx == "YulBuiltinContext":
                    if getattr(e, "identifier", None) in _YUL_UNTRACKED:
                        self._unk(f, f"Yul `{e.identifier}`")
                    r = set()
                    for a in (getattr(e, "arguments", None) or []):
                        r |= E(a)
                    return r
                if ctx in ("YulAssignValue", "YulWordContext"):
                    return E(getattr(e, "expression", None))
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
                root = getattr(cur, "identifier", None) if isinstance(cur, Expression) and not _is_call(cur) \
                    and getattr(cur, "base", None) is None else None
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
            arg_locs = [loc_of(a) for a in args]
            named_locs = {k: loc_of(v) for k, v in named.items()}
            cands = self._callees(e, lib, env_objs, ltypes, cur=f)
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
            c = set(cur_c[0])
            for g, recv in cands:
                s = self.summary(g)
                gp = list(getattr(g, "parameters", []) or [])
                bind, bloc = {}, {}
                rd = E(recv) if recv is not None else None
                ps = gp
                if recv is not None and len(gp) == len(args) + 1:
                    bind[gp[0]] = rd
                    bloc[gp[0]] = loc_of(recv)
                    ps = gp[1:]
                for p, d, l in zip(ps, arg_deps, arg_locs):
                    bind[p] = d
                    bloc[p] = l
                for k, d in named_deps.items():
                    bind[k] = d
                    bloc[k] = named_locs.get(k)
                # (2026-12-02) 같은 호출 지점·같은 요약·같은 인자 의존이면(의존은 커지기만 하므로 크기가 같으면 같다) 지난 반복의 번역을
                #   재사용한다 — 키·쓰기는 이미 합쳐져 있다. 매 반복 callee 쓰기 전체를 다시 번역하면 ComptrollerG7 에서 함수당 수 초.
                sig = (tuple((k, -1 if v is None else len(v)) for k, v in sorted(bind.items())), len(c),
                       tuple((k, -1 if v is None else len(v)) for k, v in sorted(bloc.items())))
                memo = callmemo.get((id(e), id(g)))
                if memo is not None and memo[0] is s and memo[1] == sig:
                    res |= memo[2]
                    continue
                tmemo: dict = {}
                tr = lambda names: self._translate(names, bind, tmemo, container)
                r_ret = tr(s.ret)
                res |= r_ret
                out.keys |= tr(s.keys)
                for sv, d in s.writes.items():
                    write_path(sv, tr(d) | c)
                apply_pwrites(s.pwrites, bind, bloc, tr, c)
                callmemo[(id(e), id(g))] = (s, sig, r_ret)
            return res

        def apply_pwrites(pwrites, bind, bloc, tr, c):
            """callee 의 참조 파라미터 쓰기(`p.key`) → 인자가 가리키는 호출자 저장소·파라미터 경로에 쓴다.
            인자 위치를 모르면(호출 결과 등) 인자 의존 중 참조형 상태변수 경로에(막는 쪽)."""
            for pk, d in pwrites.items():
                root, _, rest = pk.partition(".")
                dd = tr(d) | c
                tgt = bloc.get(root)
                if tgt is None:
                    tgt = {x for x in (bind.get(root, set()) or set()) if x[0] == "s" and is_ref("s", x[1])}
                for k, q in tgt:
                    if k in ("s", "p"):
                        write_path(_cap(q + ("." + rest if rest else "")), dd)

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
            suffix = "".join("." + m for m in mems)
            if r in locals_ or r in params:
                pk = _cap(r + suffix)           # 지역 struct 는 필드 단위(경로 단위, index 무시)
                write_path(pk, d | idx)
                if lhs is not cur:
                    # (2026-12-02, 별칭) 참조(storage 참조·참조 파라미터·memory 복사본)의 원소·멤버 쓰기는 가리키는 경로에도 쓴다.
                    #   memory 복사본이면 과대 근사일 뿐이다. 값 타입 경로(index 식의 의존)는 건너뛴다.
                    if r in alias:
                        tgt = alias[r] - {("p", r)}     # 참조 파라미터 자신은 요약의 pwrites 로 호출자에 전달
                    else:                               # 별칭을 모르는 참조 — 의존 중 참조형 상태변수 경로(막는 쪽)
                        tgt = {x for x in dep.get(r, ()) if x[0] == "s" and is_ref("s", x[1])}
                    for k, q in list(tgt):
                        write_path(_cap(q + suffix), d | idx)
            elif r in self.statevars:
                pk = _cap(r + suffix)           # 상태변수 쓰기도 경로 단위(AOC_BEP userInfo.balance ≠ .level)
                write_path(pk, d | idx)

        def ctrl(n):
            r = set()
            for a in cd.get(n, ()):
                r |= E(getattr(a, "condition_expr", None))
            return r

        def do_stmt(st, c):
            t = getattr(st, "statement_type", None)
            if t == "variableDeclaration":
                vs = st.var_name if isinstance(st.var_name, (list, tuple)) else [st.var_name]
                L = loc_of(st.init_expr) if len(vs) == 1 and local_is_ref(vs[0]) else None
                if L is not None:
                    # 참조·복사본 선언 — 가리키는 경로는 별칭으로, 값 의존은 어느 칸인지 정한 index 의존만
                    alias.setdefault(vs[0], set()).update(L)
                    write_path(vs[0], idx_of(st.init_expr) | c)
                    return
                d = E(st.init_expr) | c
                for v in vs:
                    write_path(v, d)
            elif t == "assignment":
                lhs = st.left
                r0 = getattr(lhs, "identifier", None) if getattr(lhs, "base", None) is None and not _is_member(lhs) else None
                if r0 is not None and r0 in locals_ and getattr(st, "operator", "=") == "=" and local_is_ref(r0):
                    L = loc_of(st.right)
                    if L is not None:
                        alias.setdefault(r0, set()).update(L)
                        write_path(r0, idx_of(st.right) | c)
                        return
                assign_to(st.left, E(st.right) | c)
            elif t == "unary":
                E(st.operand)
                if st.operator in ("++", "--", "delete"):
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

        mods = []
        for name, margs in (getattr(f, "modifier_invocations", None) or []):
            mod = self.find_modifier(name) if self.find_modifier else None
            if mod is None or getattr(mod, "graph", None) is None:
                if self.find_modifier is not None and name not in self.contract_cfgs:   # 부모 생성자 호출은 modifier 가 아니다
                    self._unk(f, f"modifier `{name}` 를 찾지 못함")
                continue
            mods.append((mod, list(margs or [])))

        nodes = list(f.graph.nodes())
        items = {n: _node_items(n) for n in nodes}
        for _it in range(_FIXPOINT_BUDGET):
            before = (sum(len(v) for v in dep.values()), len(dep), len(out.keys), len(out.ret), sum(len(v) for v in alias.values()))
            for n in nodes:
                c = ctrl(n) if self.with_control else set()
                cur_c[0] = c
                ce = getattr(n, "condition_expr", None)
                if ce is not None:
                    E(ce)
                for st, conds in items[n]:
                    cc = c
                    if conds and self.with_control:     # 조건부 효과(`flag && (++i > 0)`)의 조건 = 제어 의존
                        cc = set(c)
                        for x in conds:
                            cc |= E(x)
                        cur_c[0] = cc
                    do_stmt(st, cc)
                    cur_c[0] = c
            cur_c[0] = set()
            # modifier — 인자로 번역한 키 의존·상태변수·참조 파라미터 쓰기. 본문과 같은 고정점 안에서 합친다
            for mod, margs in mods:
                s = self.summary(mod)
                mps = list(getattr(mod, "parameters", []) or [])
                bind = {p: E(a) for p, a in zip(mps, margs)}
                bloc = {p: loc_of(a) for p, a in zip(mps, margs)}
                tr = lambda names, bind=bind: self._translate(names, bind, None, container)
                out.keys |= tr(s.keys)
                for sv, d in s.writes.items():
                    write_path(sv, tr(d))
                apply_pwrites(s.pwrites, bind, bloc, tr, set())
            for r in rets:
                if r:
                    out.ret |= dep.get(r, set())
            if (sum(len(v) for v in dep.values()), len(dep), len(out.keys), len(out.ret), sum(len(v) for v in alias.values())) == before:
                break
        else:
            self._unk(f, "고정점 반복 예산 초과")

        out.keys = close(out.keys)
        out.ret = close(out.ret)

        def root_of(k):
            return k.split(".")[0]
        out.writes = {k: set(v) for k, v in dep.items()
                      if root_of(k) in self.statevars and root_of(k) not in locals_ and root_of(k) not in params}
        out.pwrites = {k: set(v) for k, v in dep.items()
                       if "." in k and root_of(k) in params and is_ref("p", k)}
        # 통째로 다시 가리키지 않는 참조 파라미터 원소 쓰기(`p[i] = v`)도 — 경로가 뿌리 그대로인 경우
        for p in params:
            if is_ref("p", p) and dep.get(p, set()) - {("p", p)}:
                out.pwrites.setdefault(p, set()).update(dep[p] - {("p", p)})
        # 요약 밖으로 나가는 이름은 진입 이름만(파라미터·상태변수·전역)
        return out

    # ───────────────────────── 도우미 ─────────────────────────
    @staticmethod
    def _translate(names, bind, memo=None, container=None):
        """callee 이름 → 호출자 이름. 파라미터 경로(`p.f`)는 인자의 의존에 `.f` 를 이어 붙인다(경로 단위, 2026-12-02).
        memo: 한 호출 지점 안에서 이름별 번역 재사용(같은 이름이 쓰기 항목마다 되풀이된다)."""
        r = set()
        for nm in names:
            if nm[0] == "p":
                t = memo.get(nm) if memo is not None else None
                if t is None:
                    root, _, rest = nm[1].partition(".")
                    d = bind.get(root, set()) or set()
                    t = _extend(d, "." + rest, container) if rest else d
                    if memo is not None:
                        memo[nm] = t
                r |= t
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

    def _callees(self, e, lib, env=None, ltypes=None, cur=None):
        """(callee FunctionCFG, 수신자 식 | None) — 내부 호출 후보 전부(오버로드 합집합, 과대 근사). cur = 호출이 든 함수(super 의 기준).
        (2026-12-16, LOG_impl I-164) 이름·this·super 호출은 해석기 디스패치와 같은 후보(dispatch_overloads) — 칸 도출(engine_api.candidates)과 같다."""
        fn = e.function
        out = []
        if getattr(fn, "identifier", None) is not None and getattr(fn, "base", None) is None and not _is_member(fn):
            name = fn.identifier
            if lib is not None and name in (getattr(lib, "functions", {}) or {}):
                out += [(g, None) for g in lib.functions[name].values()]
            elif self.ccf is not None:
                out += [(g, None) for g in dispatch_overloads(self.ev, self.ccf, name)]
        elif _is_member(fn):
            base, member = _member_base(fn), fn.member
            bname = getattr(base, "identifier", None) if getattr(base, "base", None) is None else None
            if bname == "super" and self.ccf is not None:
                out += [(g, None) for g in dispatch_overloads(self.ev, self.ccf, member, super_of=True, cur_fn=cur)]
            elif bname == "this" and self.ccf is not None:
                out += [(g, None) for g in dispatch_overloads(self.ev, self.ccf, member)]
            elif bname in self.libs:
                out += [(g, None) for g in (self.libs[bname].functions.get(member) or {}).values()]
            elif self.ccf is not None:
                # (2026-12-12, LOG_impl I-68) using-for 범위 = 실행 중인 함수의 소속 — 라이브러리 본문이면 그 라이브러리의 using
                #   (해석기 `Evaluation._executing_contract_cfg`, 칸 도출 engine_api.candidates 와 같은 규칙)
                scope = lib if lib is not None else self.ccf
                using = [l for ls in (getattr(scope, "using_libraries", {}) or {}).values() for l in ls]
                using += list(getattr(scope, "using_all_libraries", []) or [])
                if lib is not None:
                    using.append(lib)
                seen = set()
                rt = self._type_name_of(base, env, ltypes)
                # (2026-12-03) 타입 이름은 한정자를 떼고 비교한다 — `EnumerableMap.UintToAddressMap` 과 라이브러리 파라미터의
                #   `UintToAddressMap` 이 달라 진짜 후보가 빠졌고 `_tokenOwners.get(tokenId)` 의 tokenId 를 놓쳤다(ERC721, 외부 검토 라운드 11 Q7).
                from Utils.TypeKey import canonical_type as short       # (2026-12-03) 엔진 공통 표준 형태
                named = []
                for l in using:
                    if id(l) in seen:
                        continue
                    seen.add(id(l))
                    for g in (getattr(l, "functions", {}).get(member) or {}).values():
                        named.append(g)
                        # (2026-12-02) 받는 쪽 타입과 첫 파라미터 타입이 다르면 후보가 아니다 — 이름만 보면 `apy.add(x)`(SafeMath)에
                        #   EnumerableSet.add 까지 붙어 `_indexes[value]` 가 키로 잡혔다(BSB). 모르면 후보로 둔다(막는 쪽).
                        if rt is not None:
                            ps = list(getattr(g, "parameters", []) or [])
                            pt = getattr((getattr(g, "related_variables", {}) or {}).get(ps[0]), "typeInfo", None) if ps else None
                            pn = self._tname(pt) if pt is not None else None
                            if pn is not None and short(pn) != short(rt):
                                continue
                        out.append((g, base))
                if named and not any(r is base for _g, r in out):
                    # 이름이 맞는 후보가 있는데 타입 비교로 전부 빠졌다 — 타입 이름 표기 차이일 수 있으니 전부 둔다(막는 쪽)
                    out += [(g, base) for g in named]
        out = [(g, r) for g, r in out if getattr(g, "graph", None) is not None]
        # (2026-12-02) 오버로드는 인자 개수로 거른다(수신자 = using-for 첫 파라미터). 맞는 후보가 없으면 전부 둔다(막는 쪽).
        #   안 거르면 `mul_(Exp, Exp)` 가 모든 `mul_` 에 붙어 오버로드끼리 거짓 재귀 묶음이 된다(ComptrollerG7).
        n = len(getattr(e, "arguments", None) or []) + len(getattr(e, "named_arguments", None) or {})
        fit = [(g, r) for g, r in out
               if len(getattr(g, "parameters", []) or []) == n + (1 if r is not None else 0)]
        return fit or out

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
            self._unk(f, "post-dominator 계산 실패")
            return {}
        cd: dict = {}
        for a in H.nodes():
            if a is V or H.out_degree(a) < 2:
                continue
            stop = ipdom.get(a)
            for b in H.successors(a):
                runner = b
                guard = 0
                while runner is not None and runner is not stop and runner is not V:
                    if guard >= 10000:
                        self._unk(f, "제어 의존 걷기 상한")
                        break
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
