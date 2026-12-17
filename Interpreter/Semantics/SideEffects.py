"""(2026-11-30) 식 안의 부수효과 — `x++`·`--x`·`(x = e)`·`(x op= e)` 를 식으로 쓴 경우.

해석기는 식을 **값만 내는 것**으로 다룬다(조건식은 한 노드에서 정제·가능성 검사·루프 간선마다 여러 번 평가된다). 그래서 부수효과를
평가 중에 적용하지 않고, 문장(또는 조건 노드)을 해석하기 **직전에** 효과를 평가 순서대로 먼저 실행하고 식을 부수효과 없는 식으로 바꾼다.

    purify(e) = (e′, effects)     effects = 합성 문장 목록(`unary` ++/--, `assignment`), e′ 는 부수효과 없는 식

치환 규칙 (효과가 적용된 뒤의 상태에서 e′ 를 평가한다):
  ++x · --x · (x = e) · (x op= e)  →  x            (식의 값 = 바뀐 뒤의 x — 조건 정제가 x 를 그대로 좁힐 수 있다)
  x++                              →  x - 1        (checked 에서 x 새 값 = 옛 값 + 1 이 정확하다. unchecked 의 wrap 도 대칭)
  x--                              →  x + 1

조건부 효과 — `&&`·`||` 의 오른쪽, 삼항식의 갈래 안(`require(y == 0 || (z = x * y) / y == x)`, DSMath·SafeMath):
  효과를 Guarded(조건, 실행 극성, 효과들)로 묶는다. 엔진은 "조건이 실행 극성인 상태에서 효과를 적용한 env" 와 "효과 없는 env" 를
  합친다(건전 — 효과가 실행됐을 수도, 안 됐을 수도 있다).

명시적으로 거부하는 것(조용히 틀리지 않게):
  · 부수효과의 대상(같은 식 텍스트)이 같은 식의 다른 곳에서 읽히거나 두 번 바뀌는 경우 — 평가 순서에 따라 값이 달라진다
"""
from __future__ import annotations

import copy as _copy

from Domain.IR import Expression, Statement

_UNARY_CTX = ("UnaryPrefixOpContext", "UnarySuffixOpContext")
_PLACE_CTX = ("IdentifierExpContext", "MemberAccessContext", "IndexAccessContext")
# 자식 식이 들어 있는 필드 (Expression 하나 / 목록 / dict)
_SINGLE = ("left", "right", "function", "base", "index", "start_index", "end_index", "expression",
           "condition", "true_expr", "false_expr")
_MULTI = ("arguments", "elements")
_DICTS = ("named_arguments", "options")


class SideEffectUnsupported(ValueError):
    pass


class Guarded:
    """조건부 효과: `cond` 가 `when`(True/False) 인 경로에서만 `effects` 가 실행된다."""
    statement_type = "guarded"

    def __init__(self, cond, when, effects):
        self.cond, self.when, self.effects = cond, when, effects


def _is_effect(e) -> bool:
    if not isinstance(e, Expression):
        return False
    if e.context == "AssignmentOpContext":
        return True
    return e.context in _UNARY_CTX and e.operator in ("++", "--")


def has_side_effect(e) -> bool:
    if not isinstance(e, Expression):
        return False
    if _is_effect(e):
        return True
    for f in _SINGLE:
        if has_side_effect(getattr(e, f, None)):
            return True
    for f in _MULTI:
        for x in (getattr(e, f, None) or []):
            if has_side_effect(x):
                return True
    for f in _DICTS:
        d = getattr(e, f, None)
        if isinstance(d, dict) and any(has_side_effect(x) for x in d.values()):
            return True
    return False


def _one() -> Expression:
    return Expression(literal="1", context="LiteralExpContext", expr_type="uint", type_length=256)


class _Purifier:
    def __init__(self, line):
        self.line = line
        self.effects: list[Statement] = []
        self.targets: list[str] = []          # 바뀌는 자리(식 텍스트)
        self.reads: list[str] = []            # 그 밖에 읽히는 자리

    def place(self, e):
        """좌변 자리 — 자리 자체는 두고 안쪽(index·base)만 정리한다."""
        if not isinstance(e, Expression):
            return e
        if e.context == "IndexAccessContext":
            out = _derive(e)
            out.base = self.place(e.base)
            out.index = self.expr(e.index)
            return out
        if e.context == "MemberAccessContext":
            out = _derive(e)
            out.base = self.place(e.base)
            return out
        if e.context == "TupleExpressionContext":
            out = _derive(e)
            out.elements = [self.place(x) if x is not None else None for x in (e.elements or [])]
            return out
        return e

    def expr(self, e):
        if not isinstance(e, Expression):
            return e
        if not has_side_effect(e):
            if e.context in _PLACE_CTX:
                self.reads.append(str(e))
            self._collect_reads(e)
            return e
        ctx = e.context
        if ctx in _UNARY_CTX and e.operator in ("++", "--"):
            tgt = self.place(e.expression)
            self.targets.append(str(tgt))
            self.effects.append(Statement("unary", operator=e.operator, operand=tgt, src_line=self.line))
            if ctx == "UnaryPrefixOpContext":
                return tgt
            back = "-" if e.operator == "++" else "+"
            return Expression(left=tgt, operator=back, right=_one(), context="AdditiveOpContext")
        if ctx == "AssignmentOpContext":
            n0 = len(self.reads)
            rhs = self.expr(e.right)
            tgt = self.place(e.left)
            # (2026-12-04 사용자 승인) 이 대입의 **오른쪽 안에서** 같은 자리를 읽는 것은 그 쓰기보다 먼저다(오른쪽을 다 평가한 뒤
            #   저장 — `x = x + 1` 과 같다). 평가 순서와 무관하므로 겹침 검사에서 뺀다. 같은 식의 다른 곳에서 읽는 것
            #   (`b = (x = 3) + x`)과 두 번 바꾸는 것은 계속 거부한다. 예전엔 Aave `uint256 unbacked = reserve.unbacked =
            #   reserve.unbacked + x;` 를 거부했다(KNOWN_ISSUES I30-3).
            self.reads[n0:] = [r for r in self.reads[n0:] if r != str(tgt)]
            self.targets.append(str(tgt))
            self.effects.append(Statement("assignment", left=tgt, operator=e.operator, right=rhs, src_line=self.line))
            return tgt
        if e.operator in ("&&", "||") and has_side_effect(e.right):
            out = _derive(e)
            out.left = self.expr(e.left)
            out.right, effs = self._sub(e.right)
            self.effects.append(Guarded(out.left, e.operator == "&&", effs))
            return out
        if ctx == "ConditionalExpContext" and (has_side_effect(e.true_expr) or has_side_effect(e.false_expr)):
            out = _derive(e)
            out.condition = self.expr(e.condition)
            out.true_expr, t_effs = self._sub(e.true_expr)
            out.false_expr, f_effs = self._sub(e.false_expr)
            if t_effs:
                self.effects.append(Guarded(out.condition, True, t_effs))
            if f_effs:
                self.effects.append(Guarded(out.condition, False, f_effs))
            return out
        out = _derive(e)
        # 평가 순서 = 필드 순서(left → right, function → arguments, base → index)
        for f in _SINGLE:
            v = getattr(e, f, None)
            if isinstance(v, Expression):
                setattr(out, f, self.expr(v))
        for f in _MULTI:
            v = getattr(e, f, None)
            if v:
                setattr(out, f, [self.expr(x) if isinstance(x, Expression) else x for x in v])
        for f in _DICTS:
            v = getattr(e, f, None)
            if isinstance(v, dict):
                setattr(out, f, {k: self.expr(x) if isinstance(x, Expression) else x for k, x in v.items()})
        return out

    def _sub(self, e):
        """조건부로 평가되는 부분식 — 효과를 따로 모은다(대상·읽기 목록은 공유해 겹침 검사를 같이 한다)."""
        saved, self.effects = self.effects, []
        try:
            out = self.expr(e)
            return out, self.effects
        finally:
            self.effects = saved

    def _collect_reads(self, e):
        for f in _SINGLE:
            v = getattr(e, f, None)
            if isinstance(v, Expression):
                if v.context in _PLACE_CTX:
                    self.reads.append(str(v))
                self._collect_reads(v)
        for f in _MULTI:
            for v in (getattr(e, f, None) or []):
                if isinstance(v, Expression):
                    if v.context in _PLACE_CTX:
                        self.reads.append(str(v))
                    self._collect_reads(v)

    def check(self, where):
        seen = set()
        for t in self.targets:
            if t in seen:
                raise SideEffectUnsupported(f"미지원: 한 {where} 안에서 `{t}` 를 두 번 바꾼다(평가 순서에 따라 값이 다르다)")
            seen.add(t)
            if t in self.reads:
                raise SideEffectUnsupported(f"미지원: 한 {where} 안에서 `{t}` 를 바꾸고 다른 곳에서 읽는다(평가 순서에 따라 값이 다르다)")


def _derive(e):
    """(2026-12-03 사용자 승인) 정리한 식의 사본 — 원본 식을 `_se_orig` 로 기억한다. 엔진은 사본을 평가하지만 호출 지점 대응
    (Engine._call_ordinal: 노드의 원래 문장에서 몇 번째 호출인가)은 원래 식 객체 기준이다. 예전엔 `init(p = i, v)` 를
    `init(p, v)` 사본으로 바꾼 뒤 원래 식에서 그 사본을 찾다 실패했다(ProxyFactory). 사본의 사본도 맨 처음 원본을 가리킨다."""
    out = _copy.copy(e)
    out._se_orig = getattr(e, "_se_orig", e)
    for k in ("_pid", "_numbered", "_active"):  # (C-43) 고쳐 만들 식이다 — 원래 식에 붙인 결과·성질을 물려받지 않는다
        out.__dict__.pop(k, None)
    return out


def origin_of(e):
    """정리 전 원래 식(정리되지 않았으면 e 자신)."""
    return getattr(e, "_se_orig", e)


def purify_expr(e, line=None):
    """조건식 등 식 하나 → (부수효과 없는 식, 효과 문장 목록). 부수효과가 없으면 (e, [])."""
    if not has_side_effect(e):
        return e, []
    p = _Purifier(line)
    out = p.expr(e)
    p.check("식")
    return out, p.effects


def purify_statement(st):
    """문장 → (효과 문장 목록, 부수효과 없는 문장). 부수효과가 없으면 ([], st)."""
    t = getattr(st, "statement_type", None)
    line = getattr(st, "src_line", None)
    fields_expr = {"variableDeclaration": ("init_expr",), "assignment": ("right",), "functionCall": ("function_expr",),
                   "return": ("return_expr",), "expression": ("expression",)}.get(t, ())
    fields_list = {"revert": ("arguments",), "emit": ("arguments",)}.get(t, ())
    place_fields = {"assignment": ("left",), "unary": ("operand",)}.get(t, ())
    if not (any(has_side_effect(getattr(st, f, None)) for f in fields_expr + place_fields)
            or any(has_side_effect(x) for f in fields_list for x in (getattr(st, f, None) or []))):
        return [], st
    p = _Purifier(line)
    out = _copy.copy(st)
    for f in fields_expr:
        setattr(out, f, p.expr(getattr(st, f, None)))
    for f in fields_list:
        setattr(out, f, [p.expr(x) for x in (getattr(st, f, None) or [])])
    for f in place_fields:
        tgt = p.place(getattr(st, f, None))
        setattr(out, f, tgt)
        if t == "assignment" or (t == "unary" and st.operator in ("++", "--")):
            p.reads.append(str(tgt))           # 문장 자체가 바꾸는 자리 — 효과 대상과 겹치면 거부
    p.check("문장")
    return p.effects, out
