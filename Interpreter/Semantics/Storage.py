"""인덱스 저장소(mapping / array) 의미론 — 2026-10-23.

디버그 입력은 소스의 접근식(`m[a]`, `arr[i]`) 에 값을 준다. 그 의미는 "이 실행에서 선택자 a 가 고르는 위치의 진입 값" 이다
(∀σ ⊨ D: σ(m)[σ(a)] ∈ v). 이 모듈은 그 이름 기반 입력을 유지하면서 read / write / alias 를 sound 하게 처리한다.

  키 해석 resolve()  : 선택자 식 → Concrete(구체 키) · Symbolic(순수한 선택자 식) · Range(부수효과 있는 식) · Bottom
  선택 select()      : Concrete → 구체 셀(summary 에서 구체화) · Symbolic → 이 프레임의 선택자 셀(없으면 겹칠 수 있는 셀들과
                       summary 의 join 으로 만든다) · Range → 저장하지 않는 가상 셀(같은 join)
  쓰기               : 선택한 위치는 strong update(update_left_var 가 함), 끝난 뒤 propagate() 가
                       겹칠 수 있는 **다른** 셀에 weak update, 선택자가 미확정이면 summary 에도 weak update
  진입 제약 assume   : 슬롯이 고르는 셀에 값을 놓는다(쓰기 아님 — 서로 weak update 하지 않는다). 선택자 셀이면 summary 에도 join
  무효화             : 선택자가 읽는 변수에 대입하면 그 셀을 버린다(바인딩만 — 쓰기 효과는 이미 다른 셀·summary 에 있다).
                       callee 진입/복귀 때 그 함수 프레임의 셀도 버린다.

불변식: 구체화하지 않은 모든 위치의 실제 값 ∈ summary. 그래서 선택자 셀을 버려도, 새 셀을 summary 에서 만들어도 sound 하다.

호출 대응(2026-10-23): callee 파라미터가 호출자의 순수한 선택자 식을 그대로 받았으면(`_mint(foreignAsset)` → `asset`),
callee 안의 `m[asset]` 은 호출자 프레임의 `m[foreignAsset]` 과 **같은 셀**이다(파라미터를 다시 대입하기 전까지 must-alias).
그래서 타깃 진입 이름으로 준 디버그 입력이 callee 접근에도 그대로 쓰인다(engine_api 슬롯 도출이 같은 번역을 한다).
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from Analyzer.ContractAnalyzer import ContractAnalyzer

from Domain.Interval import IntegerInterval, UnsignedIntegerInterval, BoolInterval
from Domain.AddressSet import AddressSet
from Domain.BytesSet import BytesSet
from Domain.Variable import hit_rest, Variables, ArrayVariable, MappingVariable, StructVariable, StorageRef, rename_tree
from Domain.IR import Expression
from Utils.Helper import VariableEnv
from Interpreter.Semantics import Removed

_INTERVALS = (IntegerInterval, UnsignedIntegerInterval, BoolInterval)
_ADDR_KEY = re.compile(r"AddressSet\(\{([\d, ]*)\}\)")
_BYTES_KEY = re.compile(r"BytesSet\(\{([0-9a-fA-Fx, ]*)\}, size=(\d+)\)")
_BYTESN = re.compile(r"bytes(\d+)")
# 형 변환처럼 쓰는 호출 — 순수하다
_CAST_FUNCS = re.compile(r"(address|payable|bool|string|bytes\d*|u?int\d*)$")
_IMPURE_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "<<=", ">>=", "++", "--", "delete"}
# 디버그 입력(intentUnit) 의 접근식 문맥 → 프로그램 식 문맥 (같은 평가기를 쓰기 위해)
_DEBUG_CTX = {"IntentIndexAccess": "IndexAccessContext", "IntentMemberAccess": "MemberAccessContext",
              "VarRefIndexAccess": "IndexAccessContext", "VarRefMemberAccess": "MemberAccessContext",
              "VarRefBase": "IdentifierExpContext"}


class KeyRes:
    __slots__ = ("kind", "key", "vals", "deps", "scope", "bound")

    def __init__(self, kind, key=None, vals=None, deps=frozenset(), scope=None):
        self.kind = kind      # "concrete" | "symbolic" | "range" | "bottom"
        self.key = key        # concrete: 셀 키 문자열(배열은 십진 인덱스) · symbolic: 선택자 식 텍스트
        self.vals = vals      # 키의 추상값 (alias 판정)
        self.deps = deps      # symbolic: 선택자 식이 읽는 변수 이름들
        self.scope = scope    # symbolic: 선택자가 속한 프레임(함수) — 호출 대응이면 호출자 프레임
        self.bound = False    # 묶인 참조의 index 이고 길이 밖일 수 있다 — 길이를 검사하지 않는다(Removed.py)


def is_composite(v):
    return isinstance(v, (StructVariable, ArrayVariable, MappingVariable))


class Storage:

    def __init__(self, an: "ContractAnalyzer"):
        self.an = an
        self._filling = []                  # (I59) 기본 원소를 만들고 있는 struct 타입 — 자기를 담는 타입을 알아본다
        self.dep_names: set[str] = set()     # 어떤 선택자 셀이든 의존한 적 있는 이름 (무효화 빠른 경로)
        self._assume_pending: list = []      # assume 로 고른 선택자 셀 — 값이 놓인 뒤 summary 에 join
        # 호출 프레임 스택: (함수 이름, {파라미터: (호출자 프레임의 선택자 텍스트, 그 프레임, 의존 변수)})
        self.frames: list = []
        self.open_params: dict = {}             # 대상 함수의 묶이지 않은 storage 인자 {이름: 타입} — loosen
        # (2026-12-01, I24-4-4) 참조의 숨은 index 변수 → 묶을 때의 index 선택자 (텍스트, 프레임, 의존 변수).
        #   `D storage d = s[x]` 의 `d␞k0` 는 x 를 다시 대입하기 전까지 x 와 같은 값이다 — 그동안 `d.v` 와 `s[x].v` 는 같은 선택자 칸.
        #   호출 대응(`frames`)과 같은 must-alias 이고, 같은 무효화로 끊는다(x·참조 재대입, 프레임 전환).
        self.ref_alias: dict = {}
        self._frozen_aliases: dict = {}
        self._tick, self._assigned = 0, {}      # 대입의 순번과 이름마다 마지막 대입(돌려준 참조의 선택자가 아직 맞는지 — _live_aliases)

    @property
    def ev(self):
        return self.an.evaluator

    def _scope(self):
        return self.an.current_target_function

    # ───────────────────────────── 호출 대응 ─────────────────────────────
    def _aliases(self):
        if self.frames and self.frames[-1][0] == self._scope():
            return self.frames[-1][1]
        return {}

    def _alias_of(self, arg):
        """호출 인자 식 → 호출자 프레임 기준 선택자 (텍스트, 프레임, 의존 변수). 순수하지 않으면 None."""
        if not isinstance(arg, Expression):
            return None
        al = self._aliases()
        if arg.identifier is not None and arg.base is None and arg.function is None and arg.identifier in al:
            return al[arg.identifier]
        deps = _pure_deps(arg)
        if deps is None or deps & al.keys():
            return None                         # 대응을 이어 받을 수 없는 혼합식 — 대응 없음(sound, 비정밀)
        return (str(arg), self._scope(), deps)

    @staticmethod
    def arg_exprs(fcfg, call_expr, kind):
        """파라미터 순서대로 호출 인자 식(모르면 None). using-for 수신자 `x.f(...)` 는 첫 파라미터."""
        params = list(getattr(fcfg, "parameters", []) or [])
        if call_expr is None or not params:
            return [None] * len(params)
        args = list(getattr(call_expr, "arguments", None) or [])
        named = dict(getattr(call_expr, "named_arguments", None) or {})
        exprs = [None] * len(params)
        off = 0
        if kind == "library" and len(params) == len(args) + len(named) + 1:
            fn = call_expr.function                # using-for 수신자 `x.f(...)` → 첫 파라미터
            exprs[0] = getattr(fn, "base", None) if fn is not None else None
            off = 1
        for i, a in enumerate(args):
            if off + i < len(exprs):
                exprs[off + i] = a
        for name, a in named.items():
            if name in params:
                exprs[params.index(name)] = a
        return exprs

    def callee_aliases(self, fcfg, call_expr, kind):
        """invoke_callee 가 부른다(호출자 프레임에서) — 파라미터마다 호출자 선택자 대응."""
        params = list(getattr(fcfg, "parameters", []) or [])
        if call_expr is None or not params:
            return {}
        out = {}
        for p, a in zip(params, self.arg_exprs(fcfg, call_expr, kind)):
            t = self._alias_of(a)
            if t is not None:
                out[p] = t
        return out

    def push_frame(self, fn_name, aliases):
        self.frames.append((fn_name, dict(aliases or {})))

    def pop_frame(self):
        self.frames.pop()

    # ───────────────────────────── storage 참조 (2026-11-26) ─────────────────────────────
    REF_SEP = "\x1e"        # 숨은 index 변수 이름 구분자 (`d␞k0`). Engine.SHADOW_SEP(\x1f) 와 다르다 — 그쪽은 블록 종료 때 복원된다.

    def bind_ref(self, variables, name, init_expr, type_info=None):
        """storage 참조 name 을 init_expr 가 가리키는 위치에 묶는다. index 는 지금 값으로 고정한다(숨은 변수).
        다시 묶을 때(`d = s[y]`)도 같은 경로로 — 숨은 변수에 새 값을 넣고, 그 변수를 읽던 선택자 셀을 버린다."""
        # (2026-12-25, KNOWN_ISSUES I134) type_info 가 있으면 그것 — 가리는 선언은 새 참조를 넣기 전에(variables[name] 은 바깥 이름) 묶는다
        ref, hidden = self.freeze_ref(name, type_info if type_info is not None else getattr(variables.get(name), "typeInfo", None),
                                      init_expr, variables)
        aliases, self._frozen_aliases = self._frozen_aliases, {}
        for hk, hv in hidden.items():
            variables[hk] = hv
            self.on_assign(variables, hk)
        variables[name] = ref
        self.on_assign(variables, name)
        # 숨은 index 변수 = 묶은 index 식의 지금 값 → 그 식을 다시 대입하기 전까지 같은 선택자 칸 (on_assign 뒤에 둔다 — 앞의 무효화가 지우지 않게)
        self.ref_alias.update(aliases)

    def place_root(self, expr, variables):
        """(2026-12-17 사용자 승인, KNOWN_ISSUES I66) 쓰는 자리의 뿌리가 변수가 아니라 호출·삼항식이면(`ptr(2).n = 7`, `(c ? s : t).n += 1`) 그 결과가
        가리키는 위치로 바꾼 식 — `P storage d = ptr(2); d.n = 7;` 과 같다. 호출은 순서 표가 이미 한 번 실행했고 여기서는 그 결과를 쓴다(C-43)."""
        path, r = [], expr
        while isinstance(r, Expression) and r.base is not None and r.context in ("MemberAccessContext", "IndexAccessContext"):
            path.append(r)
            r = r.base
        while getattr(r, "context", None) == "TupleExpressionContext" and len(r.elements or []) == 1:
            r = r.elements[0]
        if not path or getattr(r, "context", None) not in ("FunctionCallContext", "ConditionalExpContext"):
            return expr
        ref = self.ev.memory_pointer(r, variables)
        if ref is None and r.context == "FunctionCallContext":
            v = self.ev.evaluate_ref_call(r, variables)
            ref = v if self.is_memory_ref(v) else None
        if ref is None:
            ref, hidden = self.freeze_ref(f"{self.HEAP}{self.REF_SEP}w{id(r):x}", None, r, variables, site_expr=r)
            aliases, self._frozen_aliases = self._frozen_aliases, {}
            for hk, hv in hidden.items():           # bind_ref 와 같은 순서 — 숨은 index 는 그 식을 다시 대입하기 전까지 같은 선택자 칸이다
                variables[hk] = hv
                self.on_assign(variables, hk)
            self.ref_alias.update(aliases)
            if ref.is_bottom():
                self.an.engine._set_bottom_env(variables)
        elif getattr(ref, "hidden", None):
            variables.update(ref.hidden)
        if self.ev.engine._is_bottom_env(variables) or ref.target is None:
            return expr
        import copy as _copy
        out = ref.target
        for p in reversed(path):
            p = _copy.copy(p)
            p.base, out = out, p
        return out

    def returned_ref(self, expr, type_info, variables):
        """`return 경로;` (storage 반환) — 위치와 그 숨은 index 값을 함께 내보낸다."""
        ref, hidden = self.freeze_ref("@ret", type_info, expr, variables)
        ref.hidden = hidden
        ref.aliases = {hk: (al, self._tick) for hk, al in self._frozen_aliases.items()}
        return ref

    def _live_aliases(self, ref) -> dict:
        """돌려준 참조의 숨은 index → 선택자. 돌려준 뒤 그 선택자가 읽는 변수에 대입이 있었으면 뺀다."""
        return {hk: al for hk, (al, t) in (getattr(ref, "aliases", None) or {}).items() if all(self._assigned.get(d, 0) <= t for d in al[2])}

    def receive(self, ref, variables) -> None:
        """호출이 돌려준 storage 참조를 이 자리에서 읽는다. (2026-12-17, KNOWN_ISSUES I70) 숨은 index 의 이름은 **return 자리**마다 하나라, 같은 함수를
        다른 인자로 다시 부르면 같은 이름이 다른 칸을 뜻한다 — 새로 대입한 것과 같으므로 앞의 호출이 남긴 선택자 칸을 버린다."""
        for hk in ref.hidden:
            self.on_assign(variables, hk)
        self.ref_alias.update(self._live_aliases(ref))

    def export_ref(self, ref, variables):
        """환경의 참조(named return 등)를 함수 밖으로 — 숨은 index 값을 함께 담은 사본."""
        if not isinstance(ref, StorageRef) or not ref.targets:
            raise ValueError(f"storage 반환 '{getattr(ref, 'identifier', '?')}' 가 묶이지 않았다")
        out = StorageRef(identifier=ref.identifier, typeInfo=ref.typeInfo, targets=ref.targets)
        out.hidden = {k: VariableEnv.copy_single_variable(v) for k, v in variables.items()
                      if k.startswith(ref.identifier + self.REF_SEP)}
        out.aliases = {hk: (self.ref_alias[hk], self._tick) for hk in out.hidden if hk in self.ref_alias}
        out.memory = getattr(ref, "memory", False)
        return out

    @staticmethod
    def join_refs(a, b):
        """두 참조의 join = 후보 위치의 합집합(같은 경로는 하나로). 숨은 index 는 이름이 묶은 자리마다 달라 그대로 합친다.
        ⊥ 참조(도달 불가 경로)는 항등원이다(2026-12-03)."""
        if a is None or a.is_bottom():
            return VariableEnv.copy_single_variable(b) if b is not None else a
        if b is None or b.is_bottom():
            return VariableEnv.copy_single_variable(a)
        seen, targets = set(), []
        for t in list(a.targets) + list(b.targets):
            if str(t) not in seen:
                seen.add(str(t))
                targets.append(t)
        out = StorageRef(identifier=a.identifier, typeInfo=a.typeInfo, targets=targets, scope=a.scope)
        hidden = dict(a.hidden)
        for k, v in b.hidden.items():
            hidden[k] = VariableEnv._merge_values(hidden[k], v, "join") if k in hidden else v
        out.hidden = hidden
        pa, pb = getattr(a, "aliases", None) or {}, getattr(b, "aliases", None) or {}
        out.aliases = {k: v for k, v in {**pa, **pb}.items() if (k not in a.hidden or pa.get(k) == v) and (k not in b.hidden or pb.get(k) == v)}
        out.memory = getattr(a, "memory", False) or getattr(b, "memory", False)
        return out

    # ───────────────────────────── memory 객체 (2026-11-27, 4단계) ─────────────────────────────
    #   memory struct·배열 = 할당 지점마다 하나인 **heap 객체**(숨은 변수 `@heap␞<지점>`). memory 변수는 그 객체를 가리키는
    #   참조(StorageRef, memory=True)다 — 대입·인자·반환은 같은 객체를 가리키고(별칭), 쓰기는 객체에 간다.
    #   같은 지점에서 다시 할당하면(루프) 이전 객체와 합친다(weak) — ROADMAP 결정 7.
    HEAP = "@heap"

    def heap_name(self, site) -> str:
        key = site if isinstance(site, str) else f"{id(site):x}"      # (2026-12-05) 자르지 않는다 — 24 비트면 서로 다른 지점이 겹친다(D2-42(b))
        return f"{self.HEAP}{self.REF_SEP}{key}"

    # (2026-12-03 사용자 승인) memory 객체 표현의 통일 —
    #   1. memory 객체 안의 복합 멤버·원소(struct·배열)는 **항상** 다른 heap 객체를 가리키는 포인터다(Solidity 의 memory 배치와 같다).
    #      예전엔 할당 경로에 따라 값(인라인)이기도 포인터이기도 해서 둘이 만나면 표현이 어긋났다(`res[i] = P(..)` 가 `new P[](n)` 원소와
    #      합쳐질 때 문자열 symbolicJoin — CompoundLens·Seaport, 원소 다시 묶기 c23 오답, 중첩 멤버 c19·c21 ⊥).
    #   2. 실제 객체 여러 개를 대표하는 heap 객체(**다중 객체**) — 배열 요약 원소(구체화되지 않은 원소 전부)의 중첩 객체, 같은 지점에서
    #      다시 할당된 객체(루프) — 에 쓰기는 weak(옛 값 ⊔ 새 값). 하나만 대표하는 객체에만 strong. 표시 = 환경의 숨은 칸 `<heap 키>␞multi`
    #      (환경과 함께 복사·합류된다).
    MULTI = "multi"

    def heap_object(self, v) -> bool:
        return str(getattr(v, "identifier", None) or "").startswith(self.HEAP + self.REF_SEP)

    def multi_key(self, hk) -> str:
        return f"{hk}{self.REF_SEP}{self.MULTI}"

    # (2026-12-17, KNOWN_ISSUES I59) 복합 원소를 가진 memory 배열의 요약 원소(구체화하지 않은 원소 모두)도 **늘 참조**다 — 가리키는 것은
    #   그 배열의 기본 원소 객체 `<배열 키>[*]`. 요약이 없는(None) 것은 길이가 0 인 배열뿐이고, 그런 배열에는 원소가 없다(합류에서
    #   아무것도 보태지 않는다, VariableEnv). 예전엔 요약이 None 이면 없는 원소를 읽을 때 struct 본체가 만들어져 참조와 만나면 멈췄다.
    #   정해진 칸을 처음 고르면 기본 원소의 내용으로 그 칸 자신의 객체를 만든다(_own_cell). 단 기본 원소를 가리키는 참조가 이미 나갔으면
    #   (정해지지 않은 index 로 읽음 — 표시 = 숨은 칸 `<키>␞shared`) 어느 칸인지 모르는 별칭이 있으므로 나누지 않는다.
    SHARED = "shared"

    def shared_key(self, hk) -> str:
        return f"{hk}{self.REF_SEP}{self.SHARED}"

    @staticmethod
    def composite_elements(c) -> bool:
        return isinstance(c, ArrayVariable) and getattr(c.typeInfo.arrayBaseType, "typeCategory", None) in ("struct", "array")

    def missing(self, c):
        """배열 c 에 **없는** 원소의 값(요약이 None 인 memory 배열 = 길이 0, 길이 밖의 칸, ⊥ index) — 복합 원소를 가진 memory 객체면 ⊥ 참조
        (원소는 늘 참조이고 ⊥ 참조는 합류의 항등원이다), 그 밖의 배열은 None(부른 쪽이 본체를 만든다)."""
        if not (str(getattr(c, "identifier", None) or "").startswith(self.HEAP + self.REF_SEP) and self.composite_elements(c)):
            return None
        return self.bottom_ref(f"{c.identifier}[⊥]", c.typeInfo.arrayBaseType)

    def bottom_ref(self, name, type_info):
        """도달하지 않는 경로의 memory 참조 — 합류의 항등원."""
        ref = StorageRef(identifier=name, typeInfo=type_info)
        ref.memory = True
        self.an.engine._make_bottom(ref)
        return ref

    def _own_default(self, c, variables):
        """c 의 요약이 자기 기본 원소 객체 하나를 가리키면 그 객체의 키."""
        s = c.summary if isinstance(c, ArrayVariable) else None
        if variables is None or not self.is_memory_ref(s) or len(s.targets or []) != 1:
            return None
        hk = getattr(s.targets[0], "identifier", None)
        return hk if hk == f"{c.identifier}[*]" and hk in variables and variables.get(c.identifier) is c else None

    def _own_cell(self, c, idx, variables) -> bool:
        hk = self._own_default(c, variables)
        if hk is None or self.shared_key(hk) in variables:
            return False
        head = len(self.HEAP) + len(self.REF_SEP)
        merged = self.an.engine._alloc_merged
        ptr = self.alloc(variables, f"{c.identifier[head:]}[{idx}]", self.materialize(c.summary, variables), c.summary.typeInfo,
                         multi=self.is_multi(variables, c.identifier))
        self.an.engine._alloc_merged = merged           # 읽기가 칸을 구체화한 것 — 새 할당이 아니다
        ptr.identifier = f"{c.identifier}[{idx}]"
        c.elements[idx] = ptr
        return True

    def _share_default(self, c, variables):
        """요약의 참조가 밖으로 나간다 — 가리키는 기본 원소 객체마다 표시한다(후보를 합친 임시 배열의 요약은 남의 기본 원소를 가리킨다)."""
        if variables is None or not self.is_memory_ref(c.summary):
            return
        for t in c.summary.targets or []:
            for e in (getattr(t, "elements", None) or [t]):
                hk = getattr(e, "identifier", None)
                if hk in variables and self.shared_key(hk) not in variables:
                    k = self.shared_key(hk)
                    variables[k] = Variables(identifier=k, value=BoolInterval(1, 1), scope="local")

    def refill(self, variables, v):
        """제자리에서 다시 채운 memory 객체(havoc·delete) — 인라인으로 들어간 복합 칸을 다시 객체로."""
        hk = getattr(v, "identifier", None) or ""
        head = self.HEAP + self.REF_SEP
        if str(hk).startswith(head) and variables is not None and variables.get(hk) is v:
            self._heapify(variables, v, hk[len(head):], self.is_multi(variables, hk))

    def is_multi(self, variables, hk) -> bool:
        return self.multi_key(hk) in variables

    @staticmethod
    def _max_length(c):
        from Domain.Variable import array_length
        n = array_length(c)
        return 0 if n.is_bottom() else n.max_value

    def _heapify(self, variables, obj, key, multi):
        """obj(heap 객체 본체) 안의 인라인 복합 멤버·원소를 각자의 heap 객체로 옮기고 포인터로 바꾼다(제자리). 요약 원소는 다중 객체."""
        def child(v, site, many):
            if self.is_memory_ref(v) or isinstance(v, StorageRef) or not isinstance(v, (StructVariable, ArrayVariable)):
                return v
            ptr = self.alloc(variables, site, v, getattr(v, "typeInfo", None), getattr(v, "identifier", None) or site,
                             multi=many)
            ptr.identifier = getattr(v, "identifier", None)
            return ptr
        if isinstance(obj, StructVariable):
            for m, mv in list(obj.members.items()):
                obj.members[m] = child(mv, f"{key}.{m}", multi)
        elif isinstance(obj, ArrayVariable):
            for k, ev_ in list(obj.elements.items()):
                obj.elements[k] = child(ev_, f"{key}[{k}]", multi)
            if getattr(obj, "summary", None) is None and self.composite_elements(obj) and self._max_length(obj) > 0:
                t = obj.typeInfo.arrayBaseType
                kind = (getattr(t, "structTypeName", None), tuple(getattr(obj.fresh_default(), "members", None) or ()))
                if kind[0] is not None and kind in self._filling:
                    raise ValueError(f"memory struct `{kind[0]}` 는 자기 자신의 배열을 담는다 — 지원하지 않는다")
                self._filling.append(kind)
                try:
                    obj.summary = child(obj.fresh_default(), f"{key}[*]", True)
                finally:
                    self._filling.pop()
            elif getattr(obj, "summary", None) is not None:
                obj.summary = child(obj.summary, f"{key}[*]", True)
            for k, ev_ in list((getattr(obj, "sym_cells", None) or {}).items()):
                obj.sym_cells[k] = child(ev_, f"{key}[?{k}]", True)

    def alloc(self, variables, site, obj, type_info, name="@mem", multi=False):
        """obj 의 사본을 지점 site 의 heap 객체로 두고 그것을 가리키는 참조를 돌려준다. 안쪽 복합 멤버·원소도 각자의 heap 객체가 된다
        (_heapify). 같은 지점에 이미 객체가 있으면(루프·같은 호출 지점 반복) 합치고 다중 객체로 표시한다."""
        hk = self.heap_name(site)
        key = hk[len(self.HEAP) + len(self.REF_SEP):]
        new = VariableEnv.copy_single_variable(obj)
        Removed.forget(new)
        new.identifier = hk
        if getattr(new, "typeInfo", None) is not None and getattr(type_info, "typeCategory", None) == new.typeInfo.typeCategory:
            import copy as _copy
            new.typeInfo = _copy.copy(new.typeInfo)
            new.typeInfo.dataLocation = "memory"
        old = variables.get(hk)
        many = multi or old is not None or self.is_multi(variables, hk)
        self._heapify(variables, new, key, many)
        if old is not None:
            self.an.engine._alloc_merged = True
        if many:
            variables[self.multi_key(hk)] = Variables(identifier=self.multi_key(hk), value=BoolInterval(1, 1), scope="local")
        variables[hk] = VariableEnv._merge_values(old, new, "join") if old is not None else new
        ref = StorageRef(identifier=name, typeInfo=type_info,
                         targets=[Expression(identifier=hk, context="IdentifierExpContext")])
        ref.memory = True
        return ref

    def to_memory(self, expr, variables, site, type_info, name):
        """(2026-12-03 사용자 승인) memory 자리(변수 선언·반환값·memory 객체의 복합 멤버)에 식 expr 의 값을 넣을 때의 참조 —
        Solidity 의 데이터 위치 규칙을 한 곳에서: 이미 있는 memory 객체를 가리키는 식이면 그 객체(별칭), memory 참조를 돌려주는
        호출이면 그 참조, **storage 위치**(storage 를 반환하는 내부 호출 `getStakeReport(i)` 등)면 그 위치의 값을 **복사**한 새 객체,
        그 밖의 struct·배열 값(storage·calldata 에서 읽은 값, 생성자, new)도 새 객체. 예전엔 이 규칙이 세 곳에 따로 있었고 셋 다
        storage 참조를 값으로 풀지 않아 `D memory d = get(i);` 가 예외였다(Oracle.softenQuorum)."""
        ptr = self.ev.memory_pointer(expr, variables)
        if ptr is not None:
            return ptr
        v = (self.ev.evaluate_ref_call(expr, variables) if getattr(expr, "context", None) == "FunctionCallContext"
             else self.ev.evaluate_expression(expr, variables, None, None))
        if self.is_memory_ref(v):
            return v
        if isinstance(v, StorageRef):
            v = self.value_at(v, variables)              # storage → memory = 복사
        if not isinstance(v, (StructVariable, ArrayVariable)):
            raise ValueError(f"memory '{name}' = `{expr}`: 값이 struct·배열이 아니다({type(v).__name__})")
        return self.alloc(variables, site, v, type_info, name)

    @staticmethod
    def is_memory_ref(v) -> bool:
        return isinstance(v, StorageRef) and getattr(v, "memory", False)

    def deref(self, v, variables):
        """(M3b) 값이 memory 포인터면 가리키는 객체(후보가 여럿이면 합친 값), 아니면 그대로."""
        if not self.is_memory_ref(v):
            return v
        return self.value_at(v, variables)

    def value_at(self, v, variables):
        """참조(storage·memory)가 가리키는 위치의 값 — 후보 위치가 여럿이면 그 값들의 join. 숨은 index 는 참조가 들고 온 값.
        ⊥ 참조의 값은 그 타입의 ⊥(2026-12-03)."""
        if v.is_bottom():
            out = VariableEnv.top_from_soltype(v.typeInfo, self.heap_name("⊥") if self.is_memory_ref(v) else v.identifier)
            if self.is_memory_ref(v) and isinstance(out, StructVariable):      # (2026-12-17, I59) memory 객체의 복합 멤버는 ⊥ 도 참조다
                for m, mv in out.members.items():
                    if isinstance(mv, (StructVariable, ArrayVariable)):
                        out.members[m] = self.bottom_ref(m, mv.typeInfo)
            self.an.engine._make_bottom(out)
            return out
        if not v.targets:
            raise ValueError(f"참조 '{v.identifier}' 가 가리키는 위치가 없다")
        env = {**variables, **(getattr(v, "hidden", None) or {})}
        objs = [self.ev.evaluate_expression(t, env, None, None) for t in v.targets]
        out = objs[0]
        for o in objs[1:]:
            out = VariableEnv._merge_values(out, o, "join")
        return out

    def expand_pointers(self, e, variables):
        """(M3b) 접근 경로 안의 접두사가 memory 포인터 값이면 그 대상 경로로 바꾼다(`@h.arr[0]` → `@h2[0]`). 후보가 여럿이면
        후보 모음(RefChoice) — 쓰기는 후보마다 weak."""
        ctx = getattr(e, "context", None)
        if ctx not in ("MemberAccessContext", "IndexAccessContext") or e.base is None:
            return e
        base = self.expand_pointers(e.base, variables)
        if base is not e.base:
            import copy as _copy
            e = _copy.copy(e)
            e.base = base
        try:
            raw = self.ev.evaluate_expression(base, variables, None, None) if getattr(base, "context", None) in \
                ("MemberAccessContext", "IndexAccessContext") else None
        except Exception:                       # noqa: BLE001 — 평가 못 하면 그대로(이후 단계가 오류를 낸다)
            raw = None
        if self.is_memory_ref(raw) and raw.targets:
            tgt = raw.targets[0] if len(raw.targets) == 1 else \
                Expression(elements=list(raw.targets), context="RefChoiceContext")
            import copy as _copy
            e = _copy.copy(e)
            e.base = tgt
        return e

    def materialize(self, v, variables, depth=0):
        """(M3b) memory 객체 안의 포인터를 실제 값으로 푼 깊은 사본 — memory 값을 storage 등 다른 위치로 **복사**할 때."""
        v = self.deref(v, variables)
        out = VariableEnv.copy_single_variable(v)
        if depth > 6:
            return out
        if isinstance(out, StructVariable):
            for m, mv in list(out.members.items()):
                if self.is_memory_ref(mv) or isinstance(mv, (StructVariable, ArrayVariable)):
                    nv = self.materialize(mv, variables, depth + 1)
                    nv.identifier = getattr(mv, "identifier", m)
                    out.members[m] = nv
        elif isinstance(out, ArrayVariable):
            for k, ev_ in list(out.elements.items()):
                if self.is_memory_ref(ev_) or isinstance(ev_, (StructVariable, ArrayVariable)):
                    nv = self.materialize(ev_, variables, depth + 1)
                    nv.identifier = getattr(ev_, "identifier", None)
                    out.elements[k] = nv
            if self.is_memory_ref(out.summary):
                nv = self.materialize(out.summary, variables, depth + 1)
                rename_tree(nv, f"{out.identifier}[*]")
                out.summary = None if VariableEnv._single_equal(nv, out.fresh_default_of()) else nv
        return out

    def has_pointer(self, v, depth=0) -> bool:
        if self.is_memory_ref(v):
            return True
        if depth > 6:
            return False
        if isinstance(v, StructVariable):
            return any(self.has_pointer(m, depth + 1) for m in v.members.values())
        if isinstance(v, ArrayVariable):
            return any(self.has_pointer(x, depth + 1) for x in v.elements.values())
        return False

    def loosen(self, v, expr) -> None:
        """v 안의 배열(expr 의 자리)에서 칸이 빠졌다 — 대상 함수의 storage 인자가 그 칸을 가리킬 수 있으면 길이 밖의 칸을 모름으로 둔다. open_params 에는
        대상 함수가 쓰지 않는 storage 인자만 남는다(쓰는 인자는 DECISIONS 27-73 으로 해석 전에 멈추고, 위치 입력 묶기는 지웠다 — 2026-12-26). 그런 인자는
        어느 칸인지 알 수 없어 타입으로 본다. (2026-12-19, KNOWN_ISSUES I88)"""
        if not self.open_params:
            return
        root = expr
        while getattr(root, "base", None) is not None:
            root = root.base
        own = not getattr(root, "_state_root", False) and getattr(root, "identifier", None) in self.open_params
        for c in list(Removed.arrays(v)):
            if c.shrunk and (own or any(_holds_type(c.typeInfo.arrayBaseType, t) for t in self.open_params.values())):
                c.gone, c.out, c.loose = {}, {}, True

    def ref_roots(self, expr, variables):
        """식이 가리키는 위치들의 뿌리 변수 이름(참조를 펼친 뒤). 위치 식(이름·멤버·index·후보)이 아니면 None."""
        def roots(e):
            ctx = getattr(e, "context", None)
            if ctx == "IdentifierExpContext" and getattr(e, "_state_root", False):
                return [state_root_key(e, variables)]
            if ctx == "RefChoiceContext":
                out = [roots(x) for x in e.elements]
                return None if any(r is None for r in out) else [r for rs in out for r in rs]
            if ctx == "TupleExpressionContext" and len(e.elements or []) == 1:
                return roots(e.elements[0])
            if ctx in ("MemberAccessContext", "IndexAccessContext") and e.base is not None:
                return roots(e.base)
            if ctx == "IdentifierExpContext":
                return [e.identifier]
            return None
        return roots(expand_refs(expr, variables))

    def freeze_ref(self, name, type_info, init_expr, variables, site_expr=None):
        """(StorageRef, {숨은 변수 이름: 값 칸}) — 경로의 index 를 variables 에서 지금 값으로 고정한다. 환경은 바꾸지 않는다
        (callee 파라미터는 호출자 환경에서 고정하고 callee 환경에 넣는다).
        숨은 변수 이름은 묶는 자리(식)마다 다르다(`d␞<자리>.k0`) — 분기마다 다른 곳에 묶은 참조가 합류해도 서로의 index 가 섞이지 않고,
        루프에서 같은 자리를 다시 묶으면 같은 이름이라 index 가 정수처럼 join·widening 된다.
        (2026-12-05 사용자 승인) `<자리>` 는 `site_expr`(없으면 init_expr) — **CFG 문장에 붙어 해석 내내 같은 원래 식 객체**여야 한다.
        계산용 init_expr 가 참조를 펼친 사본이면(memory_pointer) 해석할 때마다 새 객체라 반복마다 새 숨은 변수가 생겨 환경이 계속
        커졌고, fixpoint 가 수렴하지 못해 실행마다 시간이 달랐다(해제된 주소가 우연히 재사용될 때만 멈춤 — KNOWN_ISSUES I31).
        주소는 자르지 않는다 — 24 비트로 자르면 서로 다른 자리의 이름이 겹쳐 숨은 index 가 덮어써질 수 있다(DECISIONS D2-42)."""
        counter = [0]
        hidden = {}
        aliases = {}
        received = {}                                   # 호출이 돌려준 참조의 숨은 index(이 환경의 변수가 아니다) → 선택자 | None
        site = f"{id(site_expr if site_expr is not None else init_expr):x}"

        #   묶을 때는 길이를 검사한다. 다만 자리를 계산한 뒤에 같은 문장의 다른 호출이 배열을 줄였으면(`f(ls[i], popIt())`) 지금 길이로 말할 수 없다
        late = self.ev.place_moved(init_expr)

        gone = []                                       # 길이 밖이라 빠진 후보가 있는가

        def outside(container, value, index_expr) -> bool:
            """(2026-12-19, KNOWN_ISSUES I107) 이 자리는 어느 값이어도 길이 밖인가 — 묶는 순간 되돌린다. 이미 묶인 참조의 index 이거나(길이를 다시 검사하지
            않는다) 자리를 계산한 뒤에 배열이 바뀌었으면 말할 수 없다."""
            if late or _BOUND.search(getattr(index_expr, "identifier", None) or "") or not isinstance(container, ArrayVariable):
                return False
            return isinstance(value, _INTERVALS) and not value.is_bottom() and value.min_value >= Removed.bounds(container)[1]

        def hidden_key(container, value, index_expr=None, base=None):
            old = getattr(index_expr, "identifier", None) or ""
            old = old if _BOUND.search(old) else "" if late else None       # None = 지금 길이를 검사했다
            if isinstance(container, ArrayVariable) and container.shrunk and isinstance(value, _INTERVALS) and not value.is_bottom() and old is None:
                top = Removed.bounds(container)[1] - 1          # 묶을 때는 길이를 검사한다 — 그 뒤로는 길이 안이던 index 다(I90)
                if value.min_value <= top < min(value.max_value, 2 ** 256 - 2):       # 길이를 모르면 자를 것이 없다(표시만 달라진다)
                    value = type(value)(value.min_value, top, value.type_length)
            hk = f"{name}{self.REF_SEP}{site}.k{counter[0]}"
            counter[0] += 1
            if isinstance(container, ArrayVariable) and container.shrunk:
                self._note_bound(variables, base, hk, old)
            kt = (container.typeInfo.mappingKeyType if isinstance(container, MappingVariable)
                  else _UINT256)
            hidden[hk] = Variables(identifier=hk, value=VariableEnv._copy_value(value), scope="local", typeInfo=kt)
            src = getattr(index_expr, "identifier", None)
            #   (2026-12-17, I70) 예전엔 돌려준 참조의 숨은 이름을 그대로 선택자로 삼아, `d = ptr(i); e = ptr(j);` 의 두 위치가 같은 칸이 됐다
            al = received[src] if src in received else self._index_alias(index_expr)
            if al is not None:
                aliases[hk] = al
            return Expression(identifier=hk, context="IdentifierExpContext")

        def freeze(e, variables=variables):
            """위치 식 → 고정한 위치 식 목록(후보)."""
            ctx = getattr(e, "context", None)
            if ctx == "TupleExpressionContext" and len(e.elements or []) == 1:
                return freeze(e.elements[0], variables)
            if ctx == "RefChoiceContext":
                return [t for x in e.elements for t in freeze(x, variables)]
            if ctx == "ConditionalExpContext":
                # `c ? a : b` — 조건을 평가해 한쪽만 가능하면 그쪽, 모르면 두 후보
                c = self.ev.evaluate_expression(e.condition, variables, None, None)
                lo, hi = getattr(c, "min_value", 0), getattr(c, "max_value", 1)
                return (freeze(e.true_expr, variables) if lo == 1 else []) + \
                       (freeze(e.false_expr, variables) if hi == 0 else []) if (lo == hi == 1 or lo == hi == 0) else \
                       freeze(e.true_expr, variables) + freeze(e.false_expr, variables)
            if ctx == "FunctionCallContext":
                # storage 를 반환하는 호출 — callee 가 반환한 경로를 이 이름의 숨은 변수로 다시 고정한다
                #   이미 실행했고 늘 되돌려진 호출이면 이 후보만 빠진다(`c ? at(5) : at(0)`) — 결과를 다시 읽으면 환경 전체가 ⊥ 이 된다(Evaluation._again)
                s = self.ev._scope
                hit = s.done.get(e.__dict__.get("_pid")) if s is not None else None
                v = None if hit is not None and hit[1] else self.ev.evaluate_ref_call(e, variables)
                if (hit is not None and hit[1]) or (isinstance(v, StorageRef) and v.is_bottom()):
                    gone.append(e)
                    return []
                if not isinstance(v, StorageRef) or not v.targets:
                    # (DECISIONS 58, LOG_impl I-218 이어서 96) 해석기가 이 호출식을 들어가지 않은 호출로 적었으면(재귀·본문 없음·함수 변수, C-45) 까닭 있는
                    #   미지원 — 전용 예외. 그 밖은 예전대로 엔진 결손(ValueError)
                    from Utils.Errors import SkippedCallStorageRef
                    sk = getattr(getattr(self.ev, "engine", None), "_skipped_call", None)
                    if sk is not None and sk[1] in SkippedCallStorageRef.WHYS and (sk[0] is e or str(sk[0]) == str(e)):
                        raise SkippedCallStorageRef(sk[1], str(sk[2]), name, str(e))
                    raise ValueError(f"storage 참조 '{name}' = `{e}`: 호출이 storage 위치를 반환하지 않았다")
                env = {**variables, **v.hidden}
                live = self._live_aliases(v)
                received.update({hk: live.get(hk) for hk in v.hidden})
                for hk in v.hidden:
                    self.on_assign(variables, hk)
                return [t for x in v.targets for t in freeze(x, env)]
            if ctx == "IdentifierExpContext":
                key = state_root_key(e, variables)
                if key not in variables:
                    raise ValueError(f"storage 참조 '{name}': '{e.identifier}' 를 찾지 못했다")
                if getattr(variables[key], "scope", None) == "state":
                    # (2026-12-03 사용자 승인) 위치의 뿌리 = 상태변수 — 이름이 아니라 "상태변수 X" 로 표시한다. 위치는 여기(묶는 쪽 스코프)에서
                    #   정해지고, 뒤에 다른 스코프(callee)에서 같은 이름의 지역·파라미터가 그 이름을 가려도 같은 상태변수로 풀린다.
                    #   예전엔 이름 `ms` 만 적어 두어 라이브러리 `take(mapping(..) storage ms)` 안에서 `ms` 가 파라미터 자신으로 풀렸다(무한 재귀).
                    root = _copy_expr(e)
                    root.identifier = e.identifier
                    root._state_root = True
                    return [root]
                return [e]
            if ctx == "MemberAccessContext" and e.base is not None:
                return [Expression(base=b, member=e.member, context="MemberAccessContext") for b in freeze(e.base, variables)]
            if ctx == "IndexAccessContext" and e.base is not None and e.index is not None:
                out = []
                for base in freeze(e.base, variables):
                    # 앞 단계에서 고정한 숨은 index 변수도 보여야 한다(`m[a][b]` 의 m[a] 를 평가할 때)
                    container = self.ev.evaluate_expression(base, {**variables, **hidden}, None, None)
                    if not isinstance(container, (MappingVariable, ArrayVariable)):
                        raise ValueError(f"storage 참조 '{name}': `{base}` 는 mapping·배열이 아니다")
                    key = self.ev.evaluate_expression(e.index, variables, None, None)
                    if isinstance(key, Variables) and not is_composite(key):
                        key = key.value
                    key = self._coerce_key(container, key)
                    if outside(container, key, e.index):
                        gone.append(e)                          # 이 후보만 빠진다 — 다른 후보를 고른 실행은 이어진다(`c ? ps[5] : ps[0]`)
                        continue
                    out.append(Expression(base=base, index=hidden_key(container, key, e.index, base), context="IndexAccessContext"))
                return out
            raise ValueError(f"storage 참조 '{name}' = `{e}`: 이 형태의 위치는 지원하지 않는다")

        targets = freeze(expand_refs(init_expr, variables))
        if not targets and gone:                        # 갈 수 있는 후보가 하나도 없다 — 도달하지 않는 참조
            ref = StorageRef(identifier=name, typeInfo=type_info)
            self.an.engine._make_bottom(ref)
            self._frozen_aliases = {}
            return ref, {}
        if not targets:
            raise ValueError(f"storage 참조 '{name}' = `{init_expr}`: 가능한 위치가 없다")
        self._frozen_aliases = aliases          # bind_ref 만 쓴다(callee 파라미터·반환은 프레임이 달라 대응을 두지 않는다)
        return StorageRef(identifier=name, typeInfo=type_info, targets=targets), hidden

    @staticmethod
    def _note_bound(variables, base, hk, old):
        """참조의 index hk 를 묶었다 — 그 배열이 짧아진 적이 있으면 hk 가 길이 안임을 적는다(Removed.py 의 inside). old = 이미 묶인 다른 참조의 index
        (그 참조가 안이면 이것도 안이다), None = 지금 길이를 검사했다, "" = 알 수 없다. 앞서 같은 이름으로 묶었던 것은 지운다."""
        root = base
        while getattr(root, "base", None) is not None:
            root = root.base
        key = state_root_key(root, variables)
        if key not in variables:
            return

        def put(names):
            return names | {hk} if old is None or old in names else names - {hk}
        for c in _containers({key: variables[key]}):
            if isinstance(c, ArrayVariable) and c.shrunk:
                c.inside = put(c.inside)
            if c.wild is not None:
                c.wild = put(c.wild)

    def _index_alias(self, index_expr):
        """참조를 묶는 index 식 → (선택자 텍스트, 프레임, 의존 변수). 이미 다른 참조의 숨은 변수면 그 대응을 잇는다(`e = d`).
        순수하지 않은 식이면 None(대응 없음 — 숨은 변수 자신의 선택자, sound·비정밀)."""
        if index_expr is None:
            return None
        hk = getattr(index_expr, "identifier", None)
        if self.ev.moved(index_expr) is not None:
            return None                                 # (C-43) index 를 읽은 뒤 호출이 그 값을 바꿨다 — 글이 같다고 같은 자리가 아니다
        if hk is not None and index_expr.base is None and index_expr.function is None and hk in self.ref_alias:
            al = self.ref_alias[hk]
            return al if al[1] == self._scope() else None
        return self._alias_of(index_expr)

    # ───────────────────────────── 키 해석 ─────────────────────────────
    def resolve(self, c, index_expr: Expression, variables, *, debug=False) -> KeyRes:
        res = self._resolve(c, index_expr, variables, debug=debug)
        if isinstance(c, ArrayVariable) and c.shrunk and res.kind != "bottom":
            hk = getattr(index_expr, "identifier", None) or ""
            #   확실히 길이 안이면 보통의 접근이다 — 마지막으로 짧아진 뒤에 묶었거나, 길이로 알 수 있거나
            if _BOUND.search(hk) and hk not in c.inside and self._span(res)[1] >= Removed.bounds(c)[0]:
                res.bound = True
        return res

    def _resolve(self, c, index_expr: Expression, variables, *, debug=False) -> KeyRes:
        expr = _program_expr(index_expr) if debug else index_expr
        # storage 참조는 그 위치로 펼친다 — `m[d.v]` 와 `m[g.v]` 는 같은 선택자, 의존 변수도 g 다
        expr = index_expr = expand_refs(expr, variables)
        # (2026-11-20) 디버그 입력: 대입·증감·delete 가 든 선택자(`heap[--heapSize]`)는 진입 시점 값이 정의되지 않는다 →
        #   **평가하기 전에** Range 로 거부한다(예전엔 먼저 평가해 그 부수효과가 진입 상태에 적용된 뒤에 거부했다).
        #   함수 호출은 여기서 거르지 않는다 — `_msgSender()` 처럼 평가해 구체 키가 되는 경우를 지금 지원하고 있다.
        if debug and _has_mutation(expr):
            return KeyRes("range")
        v = self.ev.evaluate_expression(expr, variables, None, None)
        if isinstance(v, Variables) and not is_composite(v):
            v = v.value
        v = self._coerce_key(c, v)
        if _is_bottom(v):
            return KeyRes("bottom", vals=v)
        key = _concrete_key(v)
        if key is not None:
            return KeyRes("concrete", key=key, vals=_point(v))
        deps = _pure_deps(expr)
        if deps is None or self.ev.moved(expr) is not None:     # (C-43) 읽은 뒤에 바뀐 index — 글을 선택자로 쓰지 않는다
            return KeyRes("range", vals=v)
        if expr.identifier is not None and expr.base is None and expr.function is None:
            al = self._aliases().get(expr.identifier)
            if al is not None:                    # 호출자 선택자와 같은 위치 (호출 대응)
                return KeyRes("symbolic", key=al[0], vals=v, deps=al[2], scope=al[1])
            al = self.ref_alias.get(expr.identifier)
            if al is not None and al[1] == self._scope():
                # (2026-12-01) 참조의 숨은 index 변수 — 묶은 index 식을 다시 대입하기 전까지 그 식과 같은 선택자 칸
                return KeyRes("symbolic", key=al[0], vals=v, deps=al[2], scope=al[1])
        return KeyRes("symbolic", key=str(index_expr), vals=v, deps=deps, scope=self._scope())

    @staticmethod
    def _coerce_key(c, v):
        """키 타입으로 맞춘다 — address 키 매핑에 정수(리터럴) → 주소 집합 (DebugInitializer._resolve_mapping_key 와 같은 규칙)."""
        if isinstance(c, MappingVariable):
            kt = c.typeInfo.mappingKeyType
            if getattr(kt, "elementaryTypeName", None) == "address":
                if isinstance(v, int) and not isinstance(v, bool):
                    return AddressSet(ids={v})
                if isinstance(v, _INTERVALS):
                    if v.is_bottom():
                        return AddressSet(ids=set())
                    if v.min_value == v.max_value:
                        return AddressSet(ids={v.min_value})
                    return AddressSet.top()
            # (2026-12-10) bytesN 키 매핑에 정수(리터럴 `m[0x22…]`·디버그 입력 키) → 그 크기의 BytesSet — 값으로 찾는 키
            #   (`_concrete_key(BytesSet)`)와 같은 문자열이 되게 한다. 예전엔 정수 키 문자열(10진)이 되어 같은 칸이 다른 칸이 됐다
            #   (bytes32 구체 키 입력이 무시됨, evaluation/KEY_REWRITE_DESIGN.md §3, KNOWN_ISSUES I34).
            m = _BYTESN.fullmatch(getattr(kt, "elementaryTypeName", None) or "")
            if m:
                n = int(m.group(1))
                if isinstance(v, str):
                    # (DECISIONS 57) 문자열 리터럴 열쇠 → bytesN 값(왼쪽 정렬) — `a["P"]` 와 상수 `P = 'P'` 가 같은 칸
                    from Utils.StringLit import to_bytes_n as _lit_bn
                    iv = _lit_bn(v, n)
                    if iv is not None:
                        return BytesSet(values={iv}, byte_size=n)
                if isinstance(v, int) and not isinstance(v, bool):
                    return BytesSet(values={v}, byte_size=n) if 0 <= v < 1 << (8 * n) else v
                if isinstance(v, _INTERVALS):
                    if v.is_bottom():
                        return BytesSet.bot(n)
                    if v.min_value == v.max_value and 0 <= v.min_value < 1 << (8 * n):
                        return BytesSet(values={v.min_value}, byte_size=n)
                    return BytesSet.top(n)
        return v

    # ───────────────────────────── 셀 열거 · alias ─────────────────────────────
    @staticmethod
    def cells(c):
        """(kind, key, obj, vals) — 구체 셀과 선택자 셀 전부."""
        out = []
        if isinstance(c, MappingVariable):
            for k, obj in c.mapping.items():
                meta = c.sym.get(k)
                out.append(("sym", k, obj, meta["vals"]) if meta else ("con", k, obj, _key_point(k)))
        else:
            for i, obj in sorted(c.elements.items()):
                out.append(("con", str(i), obj, i))
            for k, obj in c.sym_cells.items():
                out.append(("sym", k, obj, c.sym[k]["vals"]))
        return out

    @staticmethod
    def _has_unmaterialized(c, res: KeyRes) -> bool:
        """res 가 고를 수 있는 위치 중 구체 셀이 없는 위치가 있는가 (없으면 summary 를 join 할 필요가 없다)."""
        if isinstance(c, ArrayVariable):
            # (2026-10-23, 희소 배열) 정적 배열도 구체화되지 않은 원소가 있다 — res 범위 안 위치 수 > 구체 셀 수 이면 True
            hi = _hi(res.vals)
            n = c.static_length()
            if n is None and c.length is not None:        # (2026-11-26) 길이를 아는 동적 배열 — 길이 밖 위치는 revert 라 고를 수 없다
                n = Storage._max_length(c)
            if n is not None:
                hi = n - 1 if hi is None else min(hi, n - 1)
            if hi is None:
                return True
            lo = max(0, getattr(res.vals, "min_value", 0) if isinstance(res.vals, _INTERVALS) else 0)
            if hi < lo:
                return False
            have = sum(1 for k in c.elements if lo <= k <= hi)
            return have < hi - lo + 1
        v = res.vals
        if isinstance(v, _INTERVALS) and v.max_value - v.min_value < 64:
            have = {k for k in c.mapping if k not in c.sym}
            return any(str(n) not in have for n in range(v.min_value, v.max_value + 1))
        if isinstance(v, AddressSet) and not v.is_top:
            have = {k for k in c.mapping if k not in c.sym}
            return any(str(AddressSet(ids={n})) not in have for n in v.ids)
        return True

    def _joined(self, c, res: KeyRes, label):
        """res 가 고를 수 있는 모든 위치 값의 join — 겹칠 수 있는 셀들 + (구체화 안 된 위치가 있으면) summary."""
        parts = [obj for _k, _key, obj, vals in self.cells(c) if _may_equal(res.vals, vals)]
        if not parts or self._has_unmaterialized(c, res):
            parts.append(c.summary if c.summary is not None else self.missing(c) or c.fresh_default())
        out = VariableEnv.copy_single_variable(parts[0])
        for p in parts[1:]:
            out = VariableEnv._merge_values(out, p, "join")
            out = VariableEnv.copy_single_variable(out)
        rename_tree(out, f"{c.identifier}[{label}]")
        return out

    # ───────────────────────────── 선택 ─────────────────────────────
    def select(self, c, res: KeyRes, variables=None, *, create=True):
        """res 가 고르는 셀 객체. Range/Bottom 이면 저장하지 않는 가상 셀. variables 는 memory 배열의 원소 객체를 둘 환경."""
        if res.bound:
            return self._slot(c, res, variables, create)
        if isinstance(c, ArrayVariable) and c.summary is not None:
            if res.kind == "concrete" and int(res.key) >= 0 and int(res.key) not in c.elements and c.in_static_range(int(res.key)):
                if not self._own_cell(c, int(res.key), variables):
                    self._share_default(c, variables)
            elif res.kind in ("symbolic", "range") and self._has_unmaterialized(c, res):
                self._share_default(c, variables)
        if res.kind == "bottom":
            return c.fresh_entry("⊥") if isinstance(c, MappingVariable) else self.missing(c) or c.fresh_element("⊥")
        if res.kind == "concrete":
            if isinstance(c, MappingVariable):
                return c.get_or_create(res.key)
            idx = int(res.key)
            if idx < 0:
                raise IndexError(f"negative index {idx} for array '{c.identifier}'")
            if not c.in_static_range(idx):
                # 정적 배열 범위 밖 = 이 상태에선 revert(Panic 0x32). 경로 차단은 Phase 5 — 지금은 저장하지 않는 ⊤ 셀.
                return c._create_new_array_element(idx)
            return c.get_or_create_element(idx)
        if res.kind == "symbolic":
            store = c.mapping if isinstance(c, MappingVariable) else c.sym_cells
            meta = c.sym.get(res.key)
            if meta is not None and res.key in store:
                if meta["scope"] == res.scope and meta["deps"] == res.deps:
                    return store[res.key]
                # 같은 텍스트지만 다른 프레임(callee 의 같은 이름 파라미터 등) — 같은 위치라는 근거가 없다
                return self._joined(c, res, res.key)
            obj = self._joined(c, res, res.key)
            if create:
                store[res.key] = obj
                c.sym[res.key] = {"scope": res.scope, "deps": res.deps, "vals": res.vals}
                self.dep_names |= res.deps
            return obj
        return self._joined(c, res, "?")

    @staticmethod
    def _span(res) -> tuple:
        if res.kind == "concrete":
            return int(res.key), int(res.key)
        v = res.vals
        return (max(v.min_value, 0), v.max_value) if isinstance(v, _INTERVALS) else (0, 2 ** 256 - 1)

    def undecided(self, c, res) -> bool:
        """묶인 index 가 고르는 칸이 하나로 정해지지 않는가(어느 칸인지, 또는 길이 안인지 밖인지 모른다)."""
        if not res.bound:
            return False
        a, b = Removed.bounds(c)
        return res.kind != "concrete" or a <= int(res.key) < b

    @staticmethod
    def _plain(res):
        """길이 안일 때의 같은 선택."""
        return KeyRes(res.kind, key=res.key, vals=res.vals, deps=res.deps, scope=res.scope)

    def _slot(self, c, res, variables, create):
        """묶인 참조가 고르는, 길이 밖일 수 있는 칸. 길이 안일 때의 칸과 밖일 때의 칸 가운데 하나만 있을 수 있으면 그 칸, 둘 다면 둘의 합(저장하지 않는
        사본 — 쓴 값은 _spread 가 나눠 준다). create=False 는 읽기 — 길이 밖의 칸을 만들어 두지 않는다."""
        a, b = Removed.bounds(c)
        lo, hi = self._span(res)
        inner = self.select(c, self._plain(res), variables) if lo < b else None
        outer = self._outer(c, res, create) if hi >= a else None
        if inner is None or outer is None:
            return inner if outer is None else outer
        return self._blend([inner, outer], c)

    def _outer(self, c, res, create):
        """묶인 참조가 고르는 칸이 길이 밖일 때의 그 칸. 칸이 하나로 정해졌거나 선택자 칸이면 저장된 것, 아니면 있을 수 있는 칸의 합(사본)."""
        if res.kind == "concrete":
            k = int(res.key)
            v = Removed.outside(c, k)
            if create:
                c.gone[k] = v
            return v
        own = self._own_sym(c, res)
        if own and res.key in c.out:
            return c.out[res.key]
        a, _b = Removed.bounds(c)
        lo, hi = self._span(res)
        keys = [k for k in c.gone if max(lo, a) <= k <= hi]
        v = self._blend([c.gone[k] for k in keys] + ([Removed.outside(c, "*")] if hi - max(lo, a) + 1 > len(keys) else []), c)
        if create and own:
            c.out[res.key] = v
        return v

    @staticmethod
    def _own_sym(c, res) -> bool:
        """res 의 선택자 칸이 c 에 있고 같은 바인딩인가."""
        m = c.sym.get(res.key) if res.kind == "symbolic" else None
        return m is not None and res.key in c.sym_cells and m["scope"] == res.scope and m["deps"] == res.deps

    @staticmethod
    def _blend(parts, c):
        out = VariableEnv.copy_single_variable(parts[0])
        for p in parts[1:]:
            out = VariableEnv.copy_single_variable(VariableEnv._merge_values(out, p, "join"))
        rename_tree(out, f"{c.identifier}[?]")
        return out

    # ───────────────────────────── 길이 밖 접근 (2026-11-26) ─────────────────────────────
    @staticmethod
    def out_of_bounds(c, res) -> bool:
        """배열 c 에서 res 가 고르는 위치가 **모두** 길이 밖인가(그 실행은 revert, Panic 0x32). 길이를 모르면 False."""
        if not isinstance(c, ArrayVariable) or res.kind == "bottom" or res.bound:
            return False
        n = c.static_length()
        if n is None:
            if c.length is None:
                return False
            n = Storage._max_length(c)
        if res.kind == "concrete":
            return int(res.key) >= n
        lo = getattr(res.vals, "min_value", None) if isinstance(res.vals, _INTERVALS) else None
        return lo is not None and lo >= n

    def bottom_cell(self, c, body=False):
        """도달하지 않는 접근의 값 — ⊥ (그 값을 쓰는 경로가 도달 불가가 된다). body=True 는 쓰기 경로의 중간 단계: 그 아래 멤버·원소로 계속
        내려가므로 참조가 아니라 어디에도 매이지 않은 ⊥ 본체를 준다(쓴 값은 버려진다)."""
        ref = self.missing(c)
        if ref is not None and not body:
            return ref
        cell = c.fresh_default() if ref is not None else c.fresh_element("⊥") if isinstance(c, ArrayVariable) else c.fresh_entry("⊥")
        if ref is not None:
            rename_tree(cell, "⊥")                      # memory 객체가 아니다 — 안쪽의 복합 칸도 모두 본체
        self.an.engine._make_bottom(cell)
        for a in Removed.arrays(cell):
            a.length = UnsignedIntegerInterval.bottom()         # `nest[5].length` 도 되돌린다(2026-12-19, I107)
        return cell

    # ───────────────────────────── 읽기 ─────────────────────────────
    def read(self, c, index_expr, variables):
        res = self.resolve(c, index_expr, variables)
        if res.kind == "bottom" or self.out_of_bounds(c, res):      # (2026-12-18, I84) index 를 계산하다 늘 되돌려지면 읽은 값도 ⊥
            return self.bottom_cell(c)
        return self.select(c, res, variables, create=not res.bound)

    # ───────────────────────────── 쓰기 후 전파 ─────────────────────────────
    def propagate(self, c, res: KeyRes, obj, path, variables, change=None, strong=False, written=None):
        """선택한 셀 obj 아래 `path` 위치에 쓰기가 끝난 뒤: 겹칠 수 있는 다른 셀의 **같은 path 위치** ⊔= 쓴 값,
        미확정 선택자면 summary 의 같은 위치에도. (다른 셀 C 와 같은 위치인 실행에선 C 의 그 위치 = 쓴 값, 아닌 실행에선 그대로
        → join 이 정확한 합집합이다. path 밖의 필드는 이 대입이 쓰지 않았으므로 건드리지 않는다.)
        change = 값이 아니라 그 자리를 바꾸는 동작(push·pop). 다른 셀에는 그 셀 자신의 값을 바꾼 것을 합친다 — 고른 셀의 값을 통째로 합치면 바뀌지 않은
        원소까지 섞인다.
        strong = 고른 칸에 틀림없이 쓴 것인가(대입한 자리 자신). 길이 밖일 수 있는 칸에만 쓰인다(_spread)."""
        if res.kind == "bottom":
            return
        if written is None:
            written = change or self._follow(obj, path, variables)
        if res.bound:
            self._spread(c, res, obj, path, written, variables, strong)
            return
        if strong and isinstance(c, ArrayVariable) and self._own_sym(c, res):
            c.sym[res.key]["in"] = True                     # 방금 썼으므로 index 가 길이 안이다(Removed.py)
        for kind, _key, cell, vals in self.cells(c):
            if cell is obj:
                continue
            if res.kind == "concrete" and kind == "con":
                continue                                  # 서로 다른 구체 키는 겹치지 않는다
            if _may_equal(res.vals, vals):
                self._weak_write(cell, path, written, variables)
        if res.kind in ("symbolic", "range") and self._has_unmaterialized(c, res):
            fresh = c.summary is None
            if fresh:
                c.summary = c.fresh_default()
            self._weak_write(c.summary, path, written, variables)
            if fresh and change and VariableEnv._single_equal(c.summary, c.fresh_default()):
                c.summary = None                                # 모름에 무엇을 합쳐도 모름이다 — 선언 기본값으로 두고, 건드린 것은 따로 적는다
                hit_rest(c, res.key if res.kind == "symbolic" and res.key in c.sym and c.sym[res.key]["scope"] == res.scope
                         and c.sym[res.key]["deps"] == res.deps else None)

    def _spread(self, c, res, obj, path, written, variables, strong) -> None:
        """길이 밖일 수 있는 칸에 쓴 것을 나눠 준다. 안일 때의 칸과 밖일 때의 칸은 서로 다른 경우의 값이고 어느 쪽이든 그 칸에 쓴 것이므로, 칸이 하나로
        정해지면(값 하나인 index, 선택자 칸) 둘 다 새 값으로 바꾼다. 그 밖의 겹칠 수 있는 칸에는 합친다. obj 가 그 칸 자신이면 이미 썼다."""
        a, b = Removed.bounds(c)
        lo, hi = self._span(res)
        again = written if callable(written) else None

        def store(cell, own):
            if cell is not obj and own:
                (self._put if strong else self._weak_write)(cell, path, written, variables)
        if lo < b:
            plain = self._plain(res)
            inner = self.select(c, plain, variables)
            store(inner, res.kind == "concrete" or self._own_sym(c, res))
            self.propagate(c, plain, inner, path, variables, again, written=written)
        if hi >= a:
            outer = self._outer(c, res, True)
            store(outer, res.kind == "concrete" or c.out.get(res.key) is outer)
            if res.kind != "concrete":
                if not c.loose and hi - max(lo, a) < 16:        # 몇 칸뿐이면 칸마다 — 길이 밖 전체를 모름으로 만들지 않는다
                    for k in range(max(lo, a), hi + 1):
                        c.gone.setdefault(k, Removed.outside(c, k))
                keys = [k for k in c.gone if max(lo, a) <= k <= hi]
                for k in keys:
                    self._weak_write(c.gone[k], path, written, variables)
                c.loose = c.loose or hi - max(lo, a) + 1 > len(keys)
            for k, cell in c.out.items():
                if cell is not outer and _may_equal(res.vals, c.sym[k]["vals"]):
                    self._weak_write(cell, path, written, variables)

    def _leaf(self, obj, path, variables):
        """obj 아래 path 위치의 값 칸. 중간 index 가 정해지지 않았거나 그 자리가 없으면 None."""
        for kind, x in path:
            if kind == "member":
                obj = obj.members.get(x) if isinstance(obj, StructVariable) else None
            else:
                res = self.resolve(obj, x, variables)
                if res.bound or res.kind not in ("concrete", "symbolic") or self.out_of_bounds(obj, res):
                    return None
                obj = self.select(obj, res, variables)
            if obj is None:
                return None
        return None if is_composite(obj) else obj

    def narrow(self, c, res, obj, path, variables) -> None:
        """조건이 길이 밖일 수 있는 참조의 값을 좁혔다(obj = 두 경우의 합을 좁힌 사본). 어느 경우든 그 칸의 값이 좁혀진 것이므로 두 칸을 각각 좁힌다.
        한쪽에서만 있을 수 없는 값이 되면 그 경우가 아니라는 뜻이다 — 그 칸은 쓰이지 않으므로(어떤 값이어도 맞다) 좁힌 값을 둔다. 두 쪽 모두면 도달 불가다."""
        want = self._leaf(obj, path, variables)
        if want is None:
            return
        if _is_bottom(want.value):
            self.an.engine._set_bottom_env(variables)
            return
        a, b = Removed.bounds(c)
        lo, hi = self._span(res)
        cells = []
        if lo < b:
            inner = self.select(c, self._plain(res), variables)
            cells += [inner] if res.kind == "concrete" or self._own_sym(c, res) else []
        if hi >= a:
            outer = self._outer(c, res, True)
            cells += [outer] if res.kind == "concrete" or c.out.get(res.key) is outer else []
        leaves = [self._leaf(cell, path, variables) for cell in cells]
        if any(v is None or type(v.value) is not type(want.value) or not hasattr(v.value, "meet") for v in leaves):
            return
        met = [v.value.meet(want.value) for v in leaves]
        if len(cells) == (lo < b) + (hi >= a) and all(_is_bottom(m) for m in met):
            self.an.engine._set_bottom_env(variables)       # 안이어도 밖이어도 있을 수 없다
            return
        for v, m in zip(leaves, met):
            v.value = VariableEnv._copy_value(want.value) if _is_bottom(m) else m

    def _put(self, cell, path, written, variables) -> None:
        """cell 아래 path 위치 := written(또는 그 자리를 바꾸는 동작). 중간 index 가 정해지지 않으면 그 안에서는 합친다."""
        if not path:
            if callable(written):
                written(cell)
            elif is_composite(cell):
                ident = cell.identifier
                cell.__dict__.update(VariableEnv.copy_single_variable(written).__dict__)
                rename_tree(cell, ident)
            else:
                cell.value = VariableEnv._copy_value(written.value)
            return
        kind, x = path[0]
        if kind == "member":
            self._put(cell.members[x], path[1:], written, variables)
            return
        res = self.resolve(cell, x, variables)
        if res.kind == "bottom" or self.out_of_bounds(cell, res):
            return                                              # 이 경우라면 되돌려졌다
        again = written if callable(written) else None
        if res.bound:
            self.propagate(cell, res, None, path[1:], variables, again, True, written)
            return
        sub = self.select(cell, res, variables)
        (self._weak_write if res.kind == "range" else self._put)(sub, path[1:], written, variables)
        self.propagate(cell, res, sub, path[1:], variables, again, written=written)

    def _follow(self, obj, path, variables):
        for kind, x in path:
            if kind == "member":
                obj = obj.members[x]
            else:
                obj = self.select(obj, self.resolve(obj, x, variables), variables)
        return obj

    def _weak_write(self, cell, path, written, variables):
        """cell 아래 path 위치 ⊔= written. 중간 인덱스 단계는 그 컨테이너 안에서도 겹치는 셀·summary 로 전파한다."""
        if not path:
            if callable(written):
                new = VariableEnv.copy_single_variable(cell)
                written(new)
                written = new
            _join_into(cell, written)
            return
        kind, x = path[0]
        if kind == "member":
            self._weak_write(cell.members[x], path[1:], written, variables)
            return
        res = self.resolve(cell, x, variables)
        if res.bound:
            self.propagate(cell, res, None, path[1:], variables, written if callable(written) else None, written=written)
            return
        sub = self.select(cell, res, variables)
        self._weak_write(sub, path[1:], written, variables)
        self.propagate(cell, res, sub, path[1:], variables, written if callable(written) else None)

    # ───────────────────────────── push · pop ─────────────────────────────
    def resize(self, base, variables, op, val=None, given=False):
        """`base.push(val)`·`base.push()`(given=False)·`base.pop()`. 배열 base 에 대한 **쓰기**다 — 칸을 찾고 바꾼 뒤 전파하는 길이 delete 와 같다.
        (2026-12-19 사용자 승인, KNOWN_ISSUES I91) 예전엔 고른 배열 하나만 제자리에서 바꿔, 같은 칸일 수도 있는 다른 칸에 반영되지 않았다:
        `nest[i].push(9)` 뒤의 `nest[0].length`, `m[x].pop()` 뒤의 `m[1].length`, 읽어 둔 `arr[i]`."""
        up, engine = self.an.updater, self.an.engine
        #   바탕이 호출이나 삼항식이면(`ptr().push(1)`) 그 결과가 가리키는 자리다 — place_root 는 경로의 뿌리를 바꾸므로 한 단계를 붙였다 뗀다
        place = self.place_root(Expression(base=base, member="length", context="MemberAccessContext"), variables).base
        expr = expand_refs(place, variables)
        alts = split_choice(expr)
        if alts is not None:                                    # 후보가 여럿인 참조 — 후보마다 바꾼 환경의 합(update_left_var 와 같다)
            from Interpreter.Semantics.CondExec import replace_env
            acc = None
            for alt in alts:
                env = VariableEnv.copy_variables(variables)
                self.resize(alt, env, op, val, given)
                acc = VariableEnv._merge_by_mode(acc, env, "join")
            replace_env(variables, acc)
            return
        if is_composite(val) and self.has_pointer(val):
            val = self.materialize(val, variables)              # memory → storage 는 포인터를 푼 값의 복사
        arr = up.resolve_lhs_expr(expr, variables)
        if engine._is_bottom_env(variables):
            return
        if not isinstance(arr, ArrayVariable):
            raise ValueError(f"`{base}.{op}`: 배열이 아니다")
        if _length(arr).is_bottom() or (op == "pop" and _length(arr).max_value == 0):   # 닿지 않는 배열 · 빈 배열 pop → revert
            engine._set_bottom_env(variables)
            return

        def change(a):
            if _length(a).is_bottom():
                return
            if op == "push":
                self._push(a, val, given, variables)
            elif _length(a).max_value > 0:                      # 빈 배열이면 pop 한 배열이 아니다
                self._pop(a, variables)
                self.loosen(a, expr)
        change(arr)
        up.flush_resolved_write(change)

    def _push(self, arr, val, given, variables):
        """새 원소의 자리 = 지금 길이. 길이를 알면 그 칸에 strong, 모르면(미지 길이·widening) 그 자리일 수 있는 칸과 summary 에 weak."""
        widening = bool(getattr(self.an.engine, "_in_widening_mode", False))
        n = _length(arr)
        lo, hi, mx = n.min_value, n.max_value, 2 ** 256 - 1
        exact = lo == hi and not widening

        def incoming(k, src=None):
            """길이 밖이던 칸 k 가 원소가 될 때의 값 — 남아 있던 값이거나(push()), 그 자리에 val 을 대입한 것."""
            if given and not is_composite(val):
                cell = arr._create_new_array_element(k)
                cell.value = VariableEnv._copy_value(val)
                return cell
            cell = VariableEnv.copy_single_variable(Removed.outside(arr, k) if src is None else src)
            if given:
                self.an.updater.assign_stored(cell, val)
            return cell
        news = {k: incoming(k) for k in ([lo] if exact else [*(k for k in {*arr.gone, *arr.elements} if lo <= k <= hi), "*"])}
        if exact:
            arr.gone.pop(lo, None)
            rename_tree(news[lo], f"{arr.identifier}[{lo}]")
            arr.elements[lo] = news[lo]
            arr.length = UnsignedIntegerInterval(lo + 1, lo + 1, 256)
        else:
            for i, e in arr.elements.items():
                if lo <= i <= hi:
                    _join_into(e, news[i])
            if arr.summary is None:
                arr.summary = arr.fresh_default()
            for k, new in news.items():
                if k not in arr.elements:
                    _join_into(arr.summary, new)
            arr.length = UnsignedIntegerInterval.top(256) if widening else UnsignedIntegerInterval(min(lo + 1, mx), min(hi + 1, mx), 256)
        at = UnsignedIntegerInterval(lo, hi, 256)
        for k, cell in arr.sym_cells.items():                   # 읽어 둔 `arr[i]` 가 새 원소일 수 있다
            if arr.sym[k].get("in"):
                continue                                        # 이미 길이 안이던 칸이다
            if k in arr.out:                                    # 그 칸이 길이 밖이었을 때의 값을 안다
                if _may_equal(at, arr.sym[k]["vals"]):
                    _join_into(cell, incoming(k, arr.out[k]))
                continue
            for i, new in news.items():
                if _may_equal(at if i == "*" else i, arr.sym[k]["vals"]):
                    _join_into(cell, new)

    def _pop(self, arr, variables):
        n = _length(arr)
        Removed.popped(arr)

    # ───────────────────────────── 진입 제약 (디버그 입력) ─────────────────────────────
    def assume_select(self, c, index_expr, variables, label):
        from Interpreter.Semantics.InputVerdict import DebugInputError
        res = self.resolve(c, index_expr, variables, debug=True)
        if res.kind == "range":
            raise DebugInputError("malformed", f"디버그 입력 `{label}`: 인덱스 `{index_expr}` 는 부수효과가 있는 식이라 위치를 정할 수 없다")
        if res.kind == "bottom":
            raise DebugInputError("malformed", f"디버그 입력 `{label}`: 인덱스 `{index_expr}` 의 값이 ⊥ 이다")
        if res.kind == "symbolic":
            # (2026-12-01, 규칙 B — INPUT_KEY_MODEL_DESIGN §3.1) 사용자 키는 진입 시점의 **구체 칸 하나**여야 한다.
            #   예전엔 선택자 칸(같을 수도 있는 칸)으로 받아들였다. 값이 ⊤ 이면 위치를 정할 입력이 아직 없다(missing_dependency),
            #   ⊤ 가 아닌데 값이 여럿이면 인덱스 변수가 범위다(index_var_range).
            if _is_top_value(res.vals):
                raise DebugInputError("missing_dependency",
                                      f"디버그 입력 `{label}`: 인덱스 `{index_expr}` 의 진입 값이 정해지지 않았다 — 그 값을 먼저 입력")
            raise DebugInputError("index_var_range",
                                  f"디버그 입력 `{label}`: 인덱스 `{index_expr}` 가 값 하나로 정해지지 않는다({res.vals}) — "
                                  f"인덱스 변수는 값 하나로 입력하거나 구체 키를 쓴다")
        # (2026-10-23) 정적 배열의 **존재하지 않는 위치**에 놓은 입력 = 잘못된 디버깅 입력(그런 진입 상태가 없다).
        #   예전엔 저장하지 않는 가상 셀에 써서 입력이 조용히 사라졌다. 인덱스 값 일부만 범위 밖인 경우는 미결정이라 그대로 둔다.
        if isinstance(c, ArrayVariable) and not c.typeInfo.isDynamicArray:
            n = c.static_length()
            lo = (int(res.key) if res.kind == "concrete"
                  else getattr(res.vals, "min_value", None) if isinstance(res.vals, _INTERVALS) else None)
            if lo is not None and lo >= n:
                raise DebugInputError("type_path", f"잘못된 디버깅 입력 `{label}`: 인덱스 `{index_expr}` 가 길이 {n} 인 정적 배열 "
                                                   f"`{c.identifier}` 의 범위 밖이다 (그런 위치가 없다)")
        obj = self.select(c, res, variables)
        if res.kind == "symbolic":
            self._assume_pending.append((c, res, obj))
        return obj

    def after_assume(self):
        """값을 놓은 뒤: 선택자 셀의 값을 summary 에도 join — '구체화 안 된 위치 ∈ summary' 불변식(선택자가 구체화 안 된 위치를
        고를 수 있으므로). summary 가 ⊤(D5)이면 아무것도 바뀌지 않는다."""
        pend, self._assume_pending = self._assume_pending, []
        for c, res, obj in pend:
            if self._has_unmaterialized(c, res):
                if c.summary is None:
                    c.summary = c.fresh_default()
                _join_into(c.summary, obj)

    # ───────────────────────────── 무효화 ─────────────────────────────
    def on_assign(self, variables, name):
        """변수 name 에 대입 — name 을 읽는 선택자 셀의 바인딩을 버린다 (모든 프레임; 과하게 버리는 것은 sound).
        호출 대응도 끊는다: 현재 프레임의 파라미터 name 을 다시 대입했거나, 대응이 name 에 의존하면."""
        self._tick += 1
        self._assigned[name] = self._tick
        if self.frames:
            top = self._aliases()
            top.pop(name, None)
            for _fn, al in self.frames:
                for p in [p for p, t in al.items() if name in t[2]]:
                    del al[p]
        # 참조의 숨은 index 대응: 숨은 변수를 다시 묶었거나(참조 재바인딩) 묶은 index 식이 읽는 변수를 바꿨으면 끊는다
        for hk in [hk for hk, t in self.ref_alias.items() if hk == name or name in t[2]]:
            del self.ref_alias[hk]
        if name not in self.dep_names:
            return
        for c in _containers(variables):
            for k in [k for k, m in c.sym.items() if name in m["deps"]]:
                _drop_cell(c, k)

    def purge_scope(self, variables, scope):
        """callee 진입/복귀 — 그 함수 프레임에서 만든 선택자 셀을 버린다(같은 이름의 다음 호출이 낡은 셀을 잡지 않게)."""
        for hk in [hk for hk, t in self.ref_alias.items() if t[1] == scope]:
            del self.ref_alias[hk]
        for c in _containers(variables):
            for k in [k for k, m in c.sym.items() if m["scope"] == scope]:
                _drop_cell(c, k)


# ═════════════════════════════ 헬퍼 ═════════════════════════════
_BOUND = re.compile(r"\x1e[0-9a-f]+\.k\d+$")      # 참조를 묶을 때 고정한 index 의 숨은 이름(freeze_ref)


def _interval(lo, hi):
    return UnsignedIntegerInterval(lo, hi, 256)


def _length(arr):
    from Domain.Variable import array_length
    return array_length(arr)


def _uint256():
    from Domain.Type import SolType
    t = SolType()
    t.typeCategory, t.elementaryTypeName, t.intTypeLength = "elementary", "uint256", 256
    return t


_UINT256 = _uint256()


STATE_SHADOW = "state"      # callee 에서 파라미터·지역 이름에 가려진 상태변수의 보관 키 접미어(Engine.SHADOW_SEP + "state")


def _copy_expr(e):
    import copy
    return copy.copy(e)


def state_root_key(e, variables):
    """(2026-12-03 사용자 승인) 식별자 e 가 가리키는 환경 키. 상태변수 뿌리(`_state_root`)면 **상태변수** 쪽 — 같은 이름이 지역·파라미터로
    가려졌으면 보관 키(`이름␟state`·블록 shadowing 의 `이름␟shadow@..`) 중 상태변수인 것. 표시 없는 식별자는 이름 그대로."""
    name = getattr(e, "identifier", None)
    if not getattr(e, "_state_root", False) or not variables:
        return name
    for k, x in variables.items():              # (2026-12-18, I78) 보관 키가 있으면 그것이 상태변수다 — 이름 그대로의 칸은 라이브러리 자신의 상수일 수 있다
        if k.startswith(name + "") and getattr(x, "scope", None) == "state":
            return k
    v = variables.get(name)
    if v is not None and getattr(v, "scope", None) == "state":
        return name
    raise ValueError(f"storage 위치의 뿌리 상태변수 '{name}' 를 이 환경에서 찾지 못했다")


def _holds_type(t, part, seen=()) -> bool:
    """타입 t 의 값 안(자신 포함)에 타입 part 의 칸이 있는가. mapping 안은 보지 않는다(원소와 함께 지워지지 않는다)."""
    from Utils.TypeKey import same_type, type_str
    cat = getattr(t, "typeCategory", None)
    if cat not in ("array", "struct"):
        return False
    if same_type(type_str(t), type_str(part)):
        return True
    if cat == "array":
        return _holds_type(t.arrayBaseType, part, seen)
    d = t.structDef
    return d is None or (id(d) not in seen and any(_holds_type(m, part, (*seen, id(d))) for m in d.members.values()))


def expand_refs(e, variables):
    """식 안의 storage 참조 식별자를 그 고정 경로로 바꾼 사본. 참조가 없으면 e 그대로(복사하지 않는다)."""
    if not isinstance(e, Expression) or not variables:
        return e
    if e.context == "IdentifierExpContext" and getattr(e, "_state_root", False):
        return e                                  # 이미 위치(상태변수 뿌리) — 같은 이름의 참조로 펼치지 않는다
    if e.context == "IdentifierExpContext" and e.base is None:
        v = variables.get(e.identifier)
        if isinstance(v, StorageRef):
            if v.target is None:
                raise ValueError(f"storage 참조 '{e.identifier}' 를 묶기 전에 썼다")
            return v.target
        return e
    out = None
    for f in ("left", "right", "base", "index", "expression", "function", "condition", "true_expr", "false_expr"):
        x = getattr(e, f)
        y = expand_refs(x, variables)
        if y is not x:
            if out is None:
                import copy
                out = copy.copy(e)
            setattr(out, f, y)
    if e.context == "RefChoiceContext":
        return e
    for f in ("arguments", "elements"):
        xs = getattr(e, f)
        if xs:
            ys = [expand_refs(x, variables) for x in xs]
            if any(y is not x for x, y in zip(xs, ys)):
                if out is None:
                    import copy
                    out = copy.copy(e)
                setattr(out, f, ys)
    return e if out is None else out


def _drop_cell(c, k):
    c.sym.pop(k, None)
    if isinstance(c, MappingVariable):
        c.mapping.pop(k, None)
    else:
        c.sym_cells.pop(k, None)
        c.out.pop(k, None)


def _containers(variables):
    seen, out = set(), []

    def walk(v):
        if id(v) in seen:
            return
        seen.add(id(v))
        if isinstance(v, MappingVariable):
            out.append(v)
            for e in list(v.mapping.values()):
                walk(e)
            if v.summary is not None:
                walk(v.summary)
        elif isinstance(v, ArrayVariable):
            out.append(v)
            for e in list(v.elements.values()):
                walk(e)
            for e in list(v.sym_cells.values()):
                walk(e)
            for e in [*v.gone.values(), *v.out.values()]:
                walk(e)
            if v.summary is not None:
                walk(v.summary)
        elif isinstance(v, StructVariable):
            for e in v.members.values():
                walk(e)

    for v in (variables or {}).values():
        walk(v)
    return out


def split_choice(e):
    """식 안의 첫 후보 위치(`RefChoiceContext`)를 후보마다 하나씩 바꾼 식 목록. 후보가 없으면 None."""
    if not isinstance(e, Expression):
        return None
    if e.context == "RefChoiceContext":
        return list(e.elements)
    import copy
    for f in ("left", "right", "base", "index", "expression", "function", "condition", "true_expr", "false_expr"):
        alts = split_choice(getattr(e, f))
        if alts is not None:
            out = []
            for a in alts:
                n = copy.copy(e)
                setattr(n, f, a)
                out.append(n)
            return out
    for f in ("arguments", "elements"):
        xs = getattr(e, f) or []
        for i, x in enumerate(xs):
            alts = split_choice(x)
            if alts is not None:
                out = []
                for a in alts:
                    n = copy.copy(e)
                    setattr(n, f, xs[:i] + [a] + xs[i + 1:])
                    out.append(n)
                return out
    return None


def _join_into(cell, obj):
    """cell ⊔= obj (제자리 — cell 을 참조하는 쪽이 그대로 새 값을 본다). 식별자는 cell 것을 유지."""
    if isinstance(cell, ArrayVariable) and cell.typeInfo.isDynamicArray and cell.length is None and cell.summary is None \
            and not cell.elements and not cell.sym_cells:
        Removed.merge(cell, obj, cell, "join")                  # 아무것도 모르는 배열 — 합쳐도 원소는 그대로다(모름인 원소를 만들지 않는다)
        return
    if is_composite(cell):
        merged = VariableEnv._merge_values(cell, obj, "join")
        merged = VariableEnv.copy_single_variable(merged)
        ident = cell.identifier
        cell.__dict__.update(merged.__dict__)
        rename_tree(cell, ident)
    else:
        cell.value = VariableEnv._merge_values(cell.value, getattr(obj, "value", obj), "join")


def _program_expr(e):
    """디버그 입력(intentUnit) 식을 프로그램 식 문맥으로 바꾼 사본."""
    if not isinstance(e, Expression):
        return e
    import copy
    n = copy.copy(e)
    n.context = _DEBUG_CTX.get(e.context, e.context)
    for f in ("left", "right", "base", "index", "expression", "function", "condition", "true_expr", "false_expr"):
        setattr(n, f, _program_expr(getattr(e, f)))
    if e.arguments:
        n.arguments = [_program_expr(a) for a in e.arguments]
    if e.elements:
        n.elements = [_program_expr(a) for a in e.elements]
    return n


def _has_mutation(e, _seen=None) -> bool:
    """식 안에 대입·증감·delete 연산이 있는가 (평가 없이 구문만 본다)."""
    if _seen is None:
        _seen = set()
    if isinstance(e, (list, tuple)):
        return any(_has_mutation(x, _seen) for x in e)
    if isinstance(e, dict):
        return any(_has_mutation(x, _seen) for x in e.values())
    if not isinstance(e, Expression) or id(e) in _seen:
        return False
    _seen.add(id(e))
    if e.operator in _IMPURE_OPS:
        return True
    return any(_has_mutation(v, _seen) for v in vars(e).values() if isinstance(v, (Expression, list, tuple, dict)))


def _pure_deps(e):
    """선택자 식이 순수하면 그것이 읽는 변수 이름들, 아니면 None (Range 로 처리)."""
    if e is None:
        return frozenset()
    if not isinstance(e, Expression):
        return frozenset()
    if e.operator in _IMPURE_OPS:
        return None
    if e.literal is not None:
        return frozenset()
    if e.identifier is not None and e.base is None and e.function is None:
        return frozenset({e.identifier})
    if e.function is not None:
        if not (e.function.identifier and _CAST_FUNCS.match(e.function.identifier)):
            return None
        parts = [_pure_deps(a) for a in (e.arguments or [])]
    elif e.member is not None and e.base is not None:
        if VariableEnv.is_global_expr(e):
            return frozenset()                      # msg.sender 등 — 한 프레임 안에서 바뀌지 않는다
        parts = [_pure_deps(e.base)]
    else:
        parts = [_pure_deps(getattr(e, f)) for f in ("left", "right", "base", "index", "expression",
                                                     "condition", "true_expr", "false_expr")
                 if getattr(e, f) is not None]
        parts += [_pure_deps(a) for a in (e.elements or [])]
        if not parts:
            return None                             # 모르는 형태 — 순수하다고 가정하지 않는다
    if any(p is None for p in parts):
        return None
    return frozenset().union(*parts)


def _is_top_value(v):
    """(2026-12-01) 키 값이 ⊤ 인가 — 정해지지 않은 진입 값(미입력)에서 왔다는 표시. 판정 사유 구분에만 쓴다."""
    if v is None:
        return True
    if isinstance(v, AddressSet):
        return bool(v.is_top)
    f = getattr(v, "is_top", None)
    try:
        return bool(f()) if callable(f) else bool(f)
    except Exception:                       # noqa: BLE001 — 판정 보조, 실패하면 ⊤ 아님으로
        return False


def _is_bottom(v):
    if isinstance(v, _INTERVALS):
        return v.is_bottom()
    if isinstance(v, AddressSet):
        return not v.is_top and not v.ids
    if isinstance(v, BytesSet):
        return not v.is_top and not v.values
    return v is None


def _concrete_key(v):
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, int):
        return str(v)
    if isinstance(v, _INTERVALS):
        return str(v.min_value) if v.min_value == v.max_value else None
    if isinstance(v, AddressSet):
        return str(v) if v.is_singleton() else None
    if isinstance(v, BytesSet):
        return str(v) if v.is_singleton() else None
    if isinstance(v, str) and not v.startswith("symbol"):
        return v                                    # 문자열 리터럴 키
    return None


def _point(v):
    """구체 키의 추상값 (alias 판정용)."""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, _INTERVALS):
        return v.min_value
    return v


def _key_point(k):
    """기존 구체 키 문자열 → alias 판정용 값. 모르는 형태는 None(= 겹칠 수 있다고 본다)."""
    if re.fullmatch(r"-?\d+", k):
        return int(k)
    m = _ADDR_KEY.fullmatch(k)
    if m:
        ids = {int(x) for x in m.group(1).replace(" ", "").split(",") if x}
        return AddressSet(ids=ids)
    m = _BYTES_KEY.fullmatch(k)
    if m:                                           # (2026-12-10) bytesN 구체 키 — `str(BytesSet)` 형식(작은 값 10진·큰 값 hex)
        vals = {int(x, 0) for x in m.group(1).replace(" ", "").split(",") if x}
        return BytesSet(values=vals, byte_size=int(m.group(2)))
    return None


def _hi(v):
    if isinstance(v, int):
        return v
    if isinstance(v, _INTERVALS):
        return v.max_value
    return None


def _may_equal(a, b):
    """두 키 추상값이 같은 구체 키를 가리킬 수 있는가. 판정 못 하면 True(sound)."""
    if a is None or b is None:
        return True
    if isinstance(a, int) and not isinstance(a, bool):
        a = UnsignedIntegerInterval(a, a, 256) if a >= 0 else IntegerInterval(a, a, 256)
    if isinstance(b, int) and not isinstance(b, bool):
        b = UnsignedIntegerInterval(b, b, 256) if b >= 0 else IntegerInterval(b, b, 256)
    if isinstance(a, _INTERVALS) and isinstance(b, _INTERVALS):
        if a.is_bottom() or b.is_bottom():
            return False
        return not (a.max_value < b.min_value or b.max_value < a.min_value)
    if isinstance(a, AddressSet) and isinstance(b, AddressSet):
        if a.is_top or b.is_top:
            return True
        return bool(a.ids & b.ids)
    if isinstance(a, BytesSet) and isinstance(b, BytesSet):
        if a.is_top or b.is_top:
            return True
        return bool(set(a.values) & set(b.values))
    if isinstance(a, str) and isinstance(b, str) and not a.startswith("symbol") and not b.startswith("symbol"):
        return a == b
    return True
