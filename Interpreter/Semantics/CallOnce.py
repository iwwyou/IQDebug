"""(2026-12-17 사용자 승인, DECISIONS C-43·C-44, 설계 evaluation/CALL_ORDER_DESIGN.md — KNOWN_ISSUES I53–I56) 한 문장 안의 호출은
정해진 순서로 한 번 실행하고, 그 뒤에 문장을 해석한다.

    exec(e):  표(ORDER)의 순서로 자식마다 exec → 그다음 e 자신(잎 = 읽기, 호출 = 실행, 대입식·++ = 쓰기)
              &&·||·삼항은 앞의 값이 허락하는 자식으로만 간다

순서를 정하는 곳은 이 파일의 ORDER·STATEMENTS 하나다. 문장 실행(Engine._dispatch_statement → settle_statement), 조건식 실행(CondExec),
Step Into·Continue 의 순서(callee 기록이 들어가는 순서)가 모두 이것을 쓴다. 모두 forge 실측이다(via_ir 끔, LOG_impl I-179·I-180).

문장 실행 하나가 Scope 하나를 갖는다(callee 의 문장은 자기 것을 새로 연다).
  done   호출식·대입식·단락·삼항 → (결과, ⊥ 가 됐나). 다시 평가하면 실행하지 않고 결과를 쓴다
  held   뒤에 실행할 것이 남은 식 → 그때 읽은 값. 그 뒤의 쓰기가 그 식이 읽는 것을 바꿨을 때(moved)만 쓴다 — 쓰기 기록(_write_log)으로 안다
식은 고쳐 쓰지 않고 식 객체의 번호(`_pid`)로 찾는다. storage 참조를 펼친 사본은 같은 번호를 물려받는다. 그래서 호출 순번·외부 반환 칸의
이름·기록의 식 글이 그대로다. 환경 안의 객체는 붙이지 않는다(참조는 참조, 복사한 struct·배열은 사본).
"""
from __future__ import annotations

import contextlib
import itertools

from Domain.IR import Expression, Statement
from Domain.Variable import ArrayVariable, MappingVariable, StorageRef, StructVariable

_ids = itertools.count(1)
_PATH = ("MemberAccessContext", "IndexAccessContext", "IndexRangeAccessContext")
_BASE_CTX = ("MemberAccessContext", "IndexAccessContext", "functionCallContext")      # 값이 아니라 칸을 달라는 평가
_COMPOSITE = (ArrayVariable, MappingVariable, StructVariable)


# ── 순서 표 ─────────────────────────────────────────────────────────
#   값 = 자식 목록을 실행 순서대로: (역할, 식). 역할은 뒤에 실행할 것이 남았을 때 무엇을 떠 두는가다.
#     value  값 타입은 그때 읽은 값. struct·배열은 위치(index)만 — 내용은 쓰거나 묶을 때 읽는다(튜플·return·storage 끼리의 대입)
#     copy   struct·배열도 그때 복사한다(memory 파라미터의 인자, 생성자 인자, memory 칸에 하는 대입)
#     place  쓸 자리 — 읽지 않는다. index 만
def _v(*xs):
    return [("value", x) for x in xs if isinstance(x, Expression)]


def _c(*xs):
    return [("copy", x) for x in xs if isinstance(x, Expression)]


def _none(ev, e, env):
    return []


def _right_left(ev, e, env):                        # 이항 연산 — 오른쪽이 먼저
    return _v(e.right, e.left)


def _unary(ev, e, env):
    x = e.expression if isinstance(e.expression, Expression) else e.right
    return [("place", x)] if e.operator in ("++", "--", "delete") else _v(x)


def _args(ev, e, env):
    return _c(*(e.arguments or []))


def _call(ev, e, env):
    """호출식. 이름 붙인 인자는 선언한 순서, 값에 붙인 라이브러리 함수는 인자 → 받는 쪽, 외부 호출은 받는 쪽 → 옵션 → 인자."""
    fn, opts = e.function, []
    if getattr(fn, "context", None) == "FunctionCallOptionContext":
        opts, fn = _v(*(fn.options or {}).values()), fn.function
    ctx = getattr(fn, "context", None)
    args = _c(*(e.arguments or []))
    if e.named_arguments:
        args += _c(*(e.named_arguments[n] for n in ev.declared_order(fn, e.named_arguments)))
    if ctx == "NewExpContext":
        return opts + args
    if ctx == "IdentifierExpContext" or ctx is None:
        return args[::-1] if getattr(fn, "identifier", None) in ("addmod", "mulmod") else args
    if ctx == "MemberAccessContext":
        if fn.member == "push":
            return [("place", fn.base)] + args
        if args and (active(fn.base) or any(active(x) for _r, x in args)) and ev.bound_to_library(fn, env):
            return args + _c(fn.base)
        return _v(fn.base) + opts + args
    return _v(fn) + opts + args


BINARY = ("AdditiveOpContext", "MultiplicativeOpContext", "ExponentiationContext", "ShiftOpContext", "BitAndOpContext",
          "BitXorOpContext", "BitOrOpContext", "RelationalOpContext", "EqualityOpContext")
ORDER = {
    **{k: _none for k in ("IdentifierExpContext", "LiteralExpContext", "LiteralSubDenomination", "MetaTypeContext", "TypeNameExprContext")},
    **{k: _right_left for k in BINARY},
    # 앞의 자식만 — 뒤의 자식은 값이 허락할 때 해석기(Evaluation)가 실행한다
    "AndOperationOpContext": lambda ev, e, env: _v(e.left),
    "OrOperationContext": lambda ev, e, env: _v(e.left),
    "ConditionalExpContext": lambda ev, e, env: _v(e.condition),
    "UnaryPrefixOpContext": _unary, "UnarySuffixOpContext": _unary,
    "TupleExpressionContext": lambda ev, e, env: _v(*(e.elements or [])),
    "InlineArrayExpressionContext": lambda ev, e, env: _c(*(e.elements or [])),
    "TypeConversion": lambda ev, e, env: _v(e.expression, *(e.arguments or [])),
    "PayableFunctionCallContext": _args, "TypeWrapUnwrapContext": _args, "NewExpContext": _args,
    "MemberAccessContext": lambda ev, e, env: _v(e.base),
    "IndexAccessContext": lambda ev, e, env: _v(e.base, e.index),
    "IndexRangeAccessContext": lambda ev, e, env: _v(e.base, e.start_index, e.end_index),
    "FunctionCallContext": _call,
    "FunctionCallOptionContext": lambda ev, e, env: _v(e.function, *(e.options or {}).values()),
    "AssignmentOpContext": lambda ev, e, env: ev.assign_order(e.left, e.right, env),
}
GUARDED = ("AndOperationOpContext", "OrOperationContext", "ConditionalExpContext")
#   문장. try 의 호출식은 functionCall 문장으로 들어온다(ContractAnalyzer.process_try_statement). require·assert 는 조건 노드다 —
#   조건식(CondExec) 다음에 글(message_expr)이고, 글은 조건이 참이어도 평가된다(Engine._execute_cond).
STATEMENTS = {
    "variableDeclaration": lambda ev, s, env: _v(s.init_expr),
    "assignment": lambda ev, s, env: ev.assign_order(s.left, s.right, env),
    "unary": lambda ev, s, env: [("place", s.operand)],
    "functionCall": lambda ev, s, env: _v(s.function_expr),
    "expression": lambda ev, s, env: _v(s.expression),
    "return": lambda ev, s, env: _v(s.return_expr),
    "emit": lambda ev, s, env: _v(*ev.emit_order(s)),
    "revert": lambda ev, s, env: _v(s.string_literal, *(s.arguments or [])),
    "break": lambda ev, s, env: [], "continue": lambda ev, s, env: [],
}


# ── 식의 성질 ───────────────────────────────────────────────────────
def effect(e) -> bool:
    """값을 내면서 쓰는 식인가(`x++`, `(x = e)`)."""
    return isinstance(e, Expression) and (e.context == "AssignmentOpContext" or
                                          e.context in ("UnaryPrefixOpContext", "UnarySuffixOpContext") and e.operator in ("++", "--"))


def active(e) -> bool:
    """실행할 것(호출·쓰는 식)이 들어 있는가."""
    if not isinstance(e, Expression):
        return False
    a = e.__dict__.get("_active")
    if a is None:
        from Interpreter.Semantics.CondExec import has_call
        from Interpreter.Semantics.SideEffects import has_side_effect
        a = e.__dict__["_active"] = has_call(e) or has_side_effect(e)
    return a


def pid(e) -> int:
    """식 객체의 번호 — 처음 물을 때 붙인다. 사본(copy)은 물려받고, 고쳐 만든 식(SideEffects._derive)은 물려받지 않는다."""
    p = e.__dict__.get("_pid")
    if p is None:
        p = e.__dict__["_pid"] = next(_ids)
    return p


def number(root) -> None:
    """문장·식 안의 실행할 마디에 번호를 붙인다(한 번) — 참조를 펼친 사본이 실행 전에 만들어져도 같은 식으로 알아보게."""
    if root is None or root.__dict__.get("_numbered"):
        return
    todo = [root]
    while todo:
        v = todo.pop()
        if isinstance(v, (list, tuple)):
            todo.extend(v)
        elif isinstance(v, dict):
            todo.extend(v.values())
        elif v is root or isinstance(v, Expression):
            if isinstance(v, Expression) and (v.context == "FunctionCallContext" or v.context in GUARDED or effect(v)):
                pid(v)
            todo.extend(x for k, x in v.__dict__.items() if k != "_se_orig" and isinstance(x, (Expression, list, tuple, dict)))
    root.__dict__["_numbered"] = True


def root_name(e):
    """자리 식의 뿌리 이름."""
    while getattr(e, "context", None) in _PATH and e.base is not None:
        e = e.base
    return getattr(e, "identifier", None)


class Scope:
    __slots__ = ("done", "held", "placed", "line")

    def __init__(self, line=None):
        self.done, self.held, self.placed, self.line = {}, {}, {}, line


class Held:
    __slots__ = ("value", "names", "loose", "moved")

    def __init__(self, value, names, loose):
        self.value, self.names, self.loose, self.moved = value, names, loose, False


class CallOnce:
    """Evaluation 이 섞어 쓰는 부분."""
    _scope = None

    @contextlib.contextmanager
    def call_scope(self, line=None, fresh=False):
        """fresh 가 아니면 열린 것을 함께 쓴다(없으면 연다). 예외로 나가도 되돌린다."""
        saved = self._scope
        if fresh or saved is None:
            self._scope = Scope(line)
        try:
            yield
        finally:
            self._scope = saved

    # ── 실행 ──
    def settle_statement(self, st, env) -> bool:
        """문장의 자식을 순서대로 실행한다. False = 늘 되돌려진다(문장을 실행하지 않는다)."""
        steps = STATEMENTS.get(st.statement_type)
        if steps is None:
            raise ValueError(f"실행 순서 표에 없는 문장: {st.statement_type}")
        old, self.engine._in_message = self.engine._in_message, st.statement_type == "revert"
        try:
            return self._settle_all(steps(self, st, env), env, False)
        finally:
            self.engine._in_message = old

    def _settle_all(self, steps, env, later) -> bool:
        for i, (role, c) in enumerate(steps):
            self.settle(c, env, later or any(active(x) for _r, x in steps[i + 1:]), role)
            if self.engine._is_bottom_env(env):
                return False
        return True

    def settle(self, e, env, later=False, role="value") -> None:
        """식 하나를 순서대로 실행해 결과를 붙인다. later = 이 식을 읽은 뒤에 실행할 것이 남았다(값을 떠 둔다)."""
        if not active(e):
            if later:
                self._hold(e, env, role)
            return
        order = ORDER.get(e.context)
        if order is None:
            raise ValueError(f"실행 순서 표에 없는 식: {e.context} `{e}`")
        steps = order(self, e, env)
        # 경로 식의 index 는 이 식이 다시 읽힐 때까지, 다른 식의 자식은 이 마디를 처리할 때까지 값이 지켜져야 한다
        if not self._settle_all(steps, env, e.context in GUARDED or (later and e.context in _PATH + ("TupleExpressionContext",))):
            return
        if e.context == "FunctionCallContext":
            heap = self.an.storage.HEAP + self.an.storage.REF_SEP
            had = {k for k in env if k.startswith(heap)} if later and role == "copy" else None
            self.engine._note_try_call(e, env)          # (I76) 인자까지 실행했고 아직 부르지 않았다
            v = self.evaluate_function_call_context(e, env)
            if had is not None and not self.engine._is_bottom_env(env):
                self._hold_fresh(e, v, env, had)
        elif effect(e):
            self._finish(e, env, lambda: self._run_effect(e, env))
        elif e.context in GUARDED:
            self._finish(e, env, lambda: self.evaluate_expression(e, env))
            if later:
                self._scope.placed[pid(e)] = Held(None, set(), True)
        elif later:
            self._hold(e, env, role)

    def run(self, e, env, caller=None, ctx=None):
        """순서대로 실행하고 값을 낸다(단락·삼항의 갈래, 조건식의 단위)."""
        with self.call_scope():
            if active(e):
                number(e)
                self.settle(e, env)
                if self.engine._is_bottom_env(env):
                    return None
            return self.evaluate_expression(e, env, caller, ctx)

    def _finish(self, e, env, run):
        """마디 하나를 실행하고 결과를 붙인다. 이 실행이 쓴 것을 읽는 떠 둔 값에 표시한다."""
        from Interpreter.Semantics.CondExec import detached, track
        s = self._scope
        before, self.engine._alloc_merged = self.engine._alloc_merged, False
        v, bottom, wrote = track(self.engine, env, run)
        self.wrote(wrote)
        if self.engine._alloc_merged:               # 먼저 읽은 memory 값은 합쳐지기 전의 것이 정확하다 — 떠 둔 값을 쓴다
            for x in s.held.values():
                x.moved = x.moved or x.loose        # memory 를 거쳐 읽은 것만
        self.engine._alloc_merged = self.engine._alloc_merged or before
        s.done[pid(e)] = (detached(v), bottom)
        if e.context == "FunctionCallContext":
            self.engine._trace_call(e, env)
        return v

    def wrote(self, names) -> None:
        """names 에 썼다 — 그것을 읽는 떠 둔 값은 이제 그때 값을 쓴다."""
        if names and self._scope is not None and (self._scope.held or self._scope.placed):
            heap = self.an.storage.HEAP + self.an.storage.REF_SEP
            wide = "*" in names or any(n.startswith(heap) for n in names)
            for h in [*self._scope.held.values(), *self._scope.placed.values()]:
                h.moved = h.moved or wide or h.loose or bool(h.names & names)

    def _run_effect(self, e, env):
        """`x++`·`(x = e)` 를 지금 쓰고 식의 값을 낸다 — 대입·전위는 쓴 뒤의 값, 후위는 쓰기 전의 값."""
        assign = e.context == "AssignmentOpContext"
        place = e.left if assign else (e.expression if isinstance(e.expression, Expression) else e.right)
        before = self.evaluate_expression(place, env) if e.context == "UnarySuffixOpContext" else None
        line = self._scope.line
        st = Statement("assignment", left=place, operator=e.operator or "=", right=e.right, src_line=line) if assign else \
            Statement("unary", operator=e.operator, operand=place, src_line=line)
        self.engine._dispatch_by_type(st, env)
        if self.engine._write_log is not None:      # 지역변수 쓰기도 — 갈래를 합치거나 떠 둔 값을 고르는 데 쓴다
            from Interpreter.Semantics.CondExec import LOCAL
            for x in (place.elements if place.context == "TupleExpressionContext" else [place]):
                n = root_name(x) if x is not None else None
                if n is not None and getattr(env.get(n), "scope", None) == "local":
                    self.engine._write_log.add(LOCAL + n)
        if before is not None:
            return before
        v = self.evaluate_expression(place, env)
        # 참조형 칸이면 값은 참조다(`a = b = f()` 의 a 와 b 는 같은 memory 객체). 값 타입 칸에 참조를 넣으면 안 된다 — 그 칸은 값이 아니라 위치 객체를
        #   담게 되고, 사본끼리 같다고 판정되지 않아 뒤의 고정점도 끝나지 않는다(BorrowLogic, LOG_impl I-183)
        ptr = self.memory_pointer(place, env) if isinstance(v, _COMPOSITE) else None
        return ptr if ptr is not None else v

    # ── 먼저 읽은 값 ──
    def _hold(self, e, env, role) -> None:
        """뒤에 실행할 것이 남은 식을 지금 읽어 둔다(역할은 순서 표의 설명)."""
        from Interpreter.Semantics.CondExec import _reads, detached
        if not isinstance(e, Expression):
            return
        ctx = e.context
        if ctx == "TupleExpressionContext":
            for x in e.elements or []:
                self._hold(x, env, role)
            return
        if ctx in _PATH:
            self._hold(e.base, env, "place")
            for x in (e.index, e.start_index, e.end_index):
                self._hold(x, env, "value")
        if role == "place":
            return
        names = set()
        loose = _reads(e, names)
        seen = [env[n] for n in names if n in env]
        if not loose and not any(isinstance(v, _COMPOSITE + (StorageRef,)) or getattr(v, "scope", None) in ("state", "local") for v in seen):
            return                                  # 상수·형 이름·전역 — 바뀌지 않는다
        v = self.evaluate_expression(e, env)
        if isinstance(v, _COMPOSITE):
            if ctx == "IdentifierExpContext" and self.an.storage.is_memory_ref(env.get(e.identifier)):
                return                              # memory 변수 — 같은 객체를 나중에 본다
            ptr = self.memory_pointer(e, env) if ctx in _PATH else None
            if ptr is None:                         # 자리를 정할 때 길이를 검사했다 — 그 뒤에 배열이 짧아질 수 있다(Storage.freeze_ref)
                self._scope.placed[pid(e)] = Held(None, names, loose or any(isinstance(x, StorageRef) for x in seen))
            if ptr is None and role != "copy":
                return                              # storage 의 struct·배열 — 위치만 정해졌고 내용은 나중에 읽는다
            v = ptr if ptr is not None else v       # memory 안의 참조형 칸 = 지금 들어 있는 참조
        self._scope.held[pid(e)] = Held(detached(v), names, loose or any(isinstance(x, StorageRef) for x in seen))

    def _hold_fresh(self, e, v, env, had) -> None:
        """인자로 넘길 호출이 **새로 만든** memory 객체를 돌려줬고 뒤에 실행할 것이 남았으면 지금 내용을 복사해 둔다. 두지 않으면 같은 함수를 다시
        부를 때 같은 할당 지점의 객체와 합쳐져 값이 넓어진다(`f(_one(a), _one(b))`). 이 식 말고는 그 객체를 아는 것이 없을 때만이다 — 부른 함수가
        다른 객체에도 넣어 뒀으면(`q.a = o; return o;`) 복사본에 쓴 것이 거기서 보이지 않아 틀린다. 그때는 참조 그대로 둔다(넓을 뿐이다)."""
        from Interpreter.Semantics.CondExec import detached
        if not self.an.storage.is_memory_ref(v) or not v.targets or any(root_name(t) in had for t in v.targets):
            return
        heap = self.an.storage.HEAP + self.an.storage.REF_SEP
        others = [x for k, x in env.items() if k in had or not k.startswith(heap)]
        if {root_name(t) for t in v.targets} & self.engine._heap_live_keys(others, env):
            return
        h = Held(detached(self.an.storage.deref(v, env)), set(), False)
        h.moved = True
        self._scope.held[pid(e)] = h

    def moved(self, e):
        """e 를 읽은 뒤의 쓰기가 e 가 읽는 것을 바꿨으면 그때 읽어 둔 값(Held), 아니면 None."""
        s = self._scope
        if s is None or not s.held or not isinstance(e, Expression):
            return None
        h = s.held.get(e.__dict__.get("_pid"))
        return h if h is not None and h.moved else None

    def place_moved(self, e) -> bool:
        """자리 식 e 를 계산한 뒤에 실행한 것이 그 자리의 배열을 줄였을 수 있는가."""
        while getattr(e, "context", None) == "TupleExpressionContext" and len(e.elements or []) == 1:
            e = e.elements[0]
        h = self._scope.placed.get(e.__dict__.get("_pid")) if self._scope is not None and isinstance(e, Expression) else None
        return h is not None and h.moved

    def live_place(self, e, env):
        """storage 참조로 넘기는 인자 — 복사한 값이 아니라 지금 환경의 칸(index 는 먼저 읽은 것)."""
        h = self.moved(e)
        if h is None:
            return self.evaluate_expression(e, env)
        h.moved = False
        try:
            return self.evaluate_expression(e, env)
        finally:
            h.moved = True

    def external_label(self, e, env):
        """본문이 없어 들어갈 수 없는 외부 호출이면 그 이름(`token.transfer`), 아니면 None. 형 변환·내장 함수·emit·require 는 호출 목록에 넣지 않는다."""
        fn = e.function
        if getattr(fn, "context", None) == "FunctionCallOptionContext":
            fn = fn.function
        if getattr(fn, "context", None) != "MemberAccessContext":
            return None
        b = fn.base
        while getattr(b, "context", None) == "TupleExpressionContext" and len(b.elements or []) == 1:
            b = b.elements[0]
        known = set(getattr(self.an, "interface_names", None) or ()) | set(self.an.contract_cfgs or {})
        if getattr(b, "context", None) == "TypeConversion" and str(b.typeName) in known:
            return f"{b}.{fn.member}"
        try:
            t = self._static_type_of(b, env)
        except Exception:                           # noqa: BLE001 — 이름(라이브러리·타입)이 바탕이면 값의 타입이 없다
            return None
        low = fn.member in ("call", "staticcall", "delegatecall", "transfer", "send") and getattr(t, "elementaryTypeName", None) in ("address", "addresspayable", "address payable")
        if low or getattr(t, "typeCategory", None) == "interface":
            return None if self.bound_to_library(fn, env) else f"{b}.{fn.member}"
        return None

    # ── 표가 묻는 것 ──
    def assign_order(self, left, right, env) -> list:
        """대입 = 오른쪽 → 왼쪽 자리. memory 칸·변수에 하는 대입이면 오른쪽의 struct·배열은 왼쪽 index 보다 먼저 복사된다."""
        to_memory = getattr(left, "context", None) in _PATH and self.an.storage.is_memory_ref(env.get(root_name(left)))
        return (_c if to_memory else _v)(right) + [("place", left)]

    def bound_to_library(self, fn, env) -> bool:
        """`r.f(..)` 가 using-for 로 붙은 라이브러리 함수인가."""
        try:
            t = self._using_type_key(self._static_type_of(fn.base, env))
        except Exception:                           # noqa: BLE001 — 타입 이름·라이브러리 이름 등 값이 아닌 바탕
            return False
        c = self._executing_contract_cfg()
        return bool(t and c is not None and c.find_library_function(t, fn.member))

    def declared_order(self, fn, named) -> list:
        """이름 붙인 인자의 이름들을 선언한 순서로. 선언은 가까운 곳부터: struct → 앞에 적은 이름(`L.f`) → 이 컨트랙트와 조상 → 그 밖."""
        names = list(named)
        if len(names) < 2 or not any(active(x) for x in named.values()):
            return names
        member = getattr(fn, "context", None) == "MemberAccessContext"
        nm, scope = (fn.member, getattr(fn.base, "identifier", None)) if member else (fn.identifier, None)
        here, cfgs, libs = self._executing_contract_cfg(), self.an.contract_cfgs or {}, self.an.library_cfgs or {}

        def decls(c):
            d = (getattr(c, "structDefs", None) or {}).get(nm)
            fs = (getattr(c, "functions", None) or {}).get(nm) or {}
            return ([list(d.members)] if d is not None else []) + [list(getattr(f, "parameters", None) or []) for f in fs.values()]
        sd = self._find_struct_def(nm) if not member else None
        for group in ([list(sd.members)] if sd is not None else [],
                      [p for c in (libs.get(scope), cfgs.get(scope)) if c is not None for p in decls(c)],
                      [p for c in self._chain(here) for p in decls(c)],
                      [p for c in list(libs.values()) + list(cfgs.values()) for p in decls(c)]):
            orders = {tuple(p for p in ps if p in named) for ps in group if set(names) <= set(ps)}
            if len(orders) == 1:
                return list(orders.pop())
            if orders:
                break
        self._order_unknown(fn)
        return names

    def _chain(self, cfg):
        try:
            return self.linearize(cfg)
        except Exception:                           # noqa: BLE001 — 라이브러리는 선형화가 없다
            return [cfg]

    def emit_order(self, st) -> list:
        """emit 인자 — indexed 를 뒤에서부터, 그다음 나머지를 앞에서부터."""
        args = list(st.arguments or [])
        if len(args) < 2 or not any(active(a) for a in args):
            return args
        name = str(st.event_name or "").split(".")[-1]
        for c in self._chain(self._executing_contract_cfg()) + list((self.an.library_cfgs or {}).values()) + list((self.an.contract_cfgs or {}).values()):
            ps = (getattr(c, "events", None) or {}).get(name)               # [(타입, 이름, indexed 인가), …]
            if ps is not None and len(ps) == len(args):
                return [a for a, p in reversed(list(zip(args, ps))) if p[2]] + [a for a, p in zip(args, ps) if not p[2]]
        self._order_unknown(name)
        return args

    def _order_unknown(self, what) -> None:
        """선언을 찾지 못해 적은 순서로 실행한 자리 — 측정에서 0 인지 본다(common.capture_facts)."""
        s = getattr(self.an, "_order_unknown", None)
        if s is None:
            s = self.an._order_unknown = set()
        s.add((getattr(self.an, "current_target_function", None), str(what)))
