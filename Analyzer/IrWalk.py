"""식과 문장에서 자식 식을 꺼내는 자리 하나 (2026-12-19, KNOWN_ISSUES I93, 설계 runlogs/I-2026-12-19-195/DESIGN_SLOTS.md 2절).

칸 도출(engine_api)과 키 분석(IndexDeps)은 코드의 식을 빠짐없이 훑어야 한다. 예전에는 자식이 든 속성의 목록을 자리마다 따로 적어, 나중에 생긴
문장 종류(`expression`)와 호출 옵션(`options`)이 빠졌고 그 안에서 읽는 것이 조용히 사라졌다. 이제 이 파일의 목록만 쓴다.
목록에 없는 속성에 식이 들어 있으면 오류다 — 새 속성을 더하고 여기에 적지 않으면 바로 드러난다(시험 temp/test_slot_walk.py 가 문법의 갈래마다 본다).

호출 옵션 `f{value: v}(x)` 는 "호출(함수 = 옵션식(함수 = f))" 로 만들어진다. 부르는 함수를 볼 때는 `callee_expr`, 옵션 값은 `call_options` 를 쓴다."""
from __future__ import annotations

import copy

from Domain.IR import Expression

# 순서는 예전 목록의 순서 그대로다(칸이 나오는 순서가 이것을 따른다). 예전에 없던 것은 뒤에 붙인다.
_SINGLE = ("left", "right", "base", "index", "function", "expression", "condition", "true_expr", "false_expr", "start_index", "end_index")
_LISTS = ("arguments", "elements")
_DICTS = ("named_arguments", "options")
_LEAF = frozenset({"operator", "identifier", "literal", "var_type", "access", "member", "typeName", "is_postfix", "expr_type", "type_length",
                   "context"})                  # 식이 아닌 속성(typeName 은 타입)
_KNOWN = frozenset(_SINGLE) | frozenset(_LISTS) | frozenset(_DICTS) | _LEAF
_ST_SINGLE = ("init_expr", "left", "right", "operand", "function_expr", "return_expr", "expression")
_ST_LISTS = ("arguments",)
_ST_LEAF = frozenset({"statement_type", "src_line", "type_obj", "var_name", "operator", "identifier", "event_name",
                      "string_literal"})        # string_literal = revert 의 문구 — require 의 문구와 같이 훑지 않는다(message_exprs)
_ST_KNOWN = frozenset(_ST_SINGLE) | frozenset(_ST_LISTS) | _ST_LEAF
OPTION = "FunctionCallOptionContext"


def _holds_expr(v) -> bool:
    if isinstance(v, (list, tuple)):
        return any(_holds_expr(x) for x in v)
    if isinstance(v, dict):
        return any(_holds_expr(x) for x in v.values())
    return isinstance(v, Expression)


def _check(x, known) -> None:
    extra = x.__dict__.keys() - known
    if extra:
        for a in extra:
            if not a.startswith("_") and _holds_expr(x.__dict__[a]):
                raise TypeError(f"IrWalk: {type(x).__name__} 의 속성 `{a}` 에 식이 있는데 목록에 없다 — Analyzer/IrWalk.py 에 적는다")


def _pick(x, single, lists, dicts=()):
    for a in single:
        v = getattr(x, a, None)
        if isinstance(v, Expression):
            yield v
    for a in lists:
        for v in getattr(x, a, None) or ():
            if isinstance(v, Expression):
                yield v
            elif isinstance(v, dict):           # 이름 붙인 인자 묶음(`emit E({a: x})`)
                yield from (w for w in v.values() if isinstance(w, Expression))
    for a in dicts:
        for v in (getattr(x, a, None) or {}).values():
            if isinstance(v, Expression):
                yield v


def children(e):
    """식 e 의 바로 아래 식들."""
    _check(e, _KNOWN)
    return _pick(e, _SINGLE, _LISTS, _DICTS)


def statement_exprs(st):
    """문장 st 에 바로 든 식들(revert 의 문구는 뺀다)."""
    _check(st, _ST_KNOWN)
    return _pick(st, _ST_SINGLE, _ST_LISTS)


def node_exprs(n):
    """그래프 노드 하나의 식들 — 문장의 식, 다음에 조건식."""
    for st in getattr(n, "statements", None) or []:
        yield from statement_exprs(st)
    ce = getattr(n, "condition_expr", None)
    if ce is not None:
        yield ce


def has_body(fn) -> bool:
    """(3 차 묶음 B1, 2026-12-24 — 검증 47·57 절, LOG_impl 이어서 87) callee 의 본문을 따라갈지(걸을지)의 판정 하나 — 그래프가 있고 본문이 있다.
    본문 없는 함수(abstract virtual·interface 선언 — has_body False)는 그래프(빈 본문)가 있어도 따라가지 않는다. 해석기는 그 호출을 요약한다
    (Evaluation _unimplemented_call_summary — 비-view 면 상태 전체 모름). 예전엔 자리마다 graph 유무로 갈라 빈 본문을 걸었다(StartFlow·옛 스캔·
    IndexDeps·감사). callee 를 따라갈지 정하는 자리는 모두 이 함수를 쓴다."""
    return getattr(fn, "graph", None) is not None and getattr(fn, "has_body", True) is not False


def is_call(e) -> bool:
    """호출식인가. 옵션만 붙은 식(`f{value: v}`)은 호출이 아니다 — 그 바깥이 호출이다."""
    return getattr(e, "function", None) is not None and getattr(e, "context", None) != OPTION


def callee_expr(e):
    """호출식의 함수 부분 — 옵션을 벗긴다(`t.f{gas: g}(x)` → `t.f`)."""
    fn = e.function
    while getattr(fn, "context", None) == OPTION:
        fn = fn.function
    return fn


def call_options(e):
    """호출식에 붙은 옵션 값 식들."""
    fn = e.function
    while getattr(fn, "context", None) == OPTION:
        yield from (v for v in (fn.options or {}).values() if isinstance(v, Expression))
        fn = fn.function


def plain(e):
    """옵션을 모두 벗긴 식 — 글(외부 반환의 키)을 만들 때 쓴다. 옵션이 없으면 e 그대로다."""
    if not isinstance(e, Expression):
        return e
    if getattr(e, "context", None) == OPTION:
        return plain(e.function)
    new = {}
    for a in _SINGLE:
        v = getattr(e, a, None)
        if isinstance(v, Expression):
            w = plain(v)
            if w is not v:
                new[a] = w
    for a in _LISTS:
        v = getattr(e, a, None)
        if v:
            w = [plain(x) for x in v]
            if any(x is not y for x, y in zip(v, w)):
                new[a] = w
    if not new:
        return e
    c = copy.copy(e)
    c.__dict__.update(new)
    return c


# ── 식을 글로 옮길 때의 괄호 ────────────────────────────────────────────
#   키는 글이다(`m[(a + b) * c]`). 이름을 다른 식으로 바꿔 넣거나 괄호를 벗긴 뒤에도 같은 값이 되려면 우선순위가 필요로 하는 곳에 괄호를 넣어야 한다.
#   꼭 필요한 곳에만 넣는다 — `n[x] - 1` 같은 키는 예전 글 그대로다. (KNOWN_ISSUES I94)
PREC = {"**": 13, "*": 12, "/": 12, "%": 12, "+": 11, "-": 11, "<<": 10, ">>": 10, ">>>": 10, "&": 9, "^": 8, "|": 7, "<": 6, ">": 6, "<=": 6, ">=": 6,
        "==": 5, "!=": 5, "&&": 4, "||": 3, "?": 2, ":": 2, "=": 1, "|=": 1, "^=": 1, "&=": 1, "<<=": 1, ">>=": 1, ">>>=": 1, "+=": 1, "-=": 1, "*=": 1,
        "/=": 1, "%=": 1}
UNARY, ATOM = 14, 99


def _level(text: str) -> str:
    """괄호·대괄호·따옴표 안을 지운 글(맨 바깥 연산자만 남는다)."""
    out, depth, q = [], 0, None
    i = 0
    while i < len(text):
        ch = text[i]
        if q:
            if ch == chr(92):
                i += 1
            elif ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            if not depth:
                out.append("_")
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if not depth:
                out.append("_")
        elif not depth:
            out.append(ch)
        i += 1
    return "".join(out)


def precedence(text: str) -> int:
    """글의 맨 바깥 연산자의 우선순위(클수록 먼저 묶임). 이항 연산자는 양쪽에 빈칸이 있다(칸 도출이 그렇게 적는다)."""
    s = _level(str(text)).strip()
    ps = [PREC[w] for w in s.split() if w in PREC]
    if ps:
        return min(ps)
    if s[:1] in ("-", "!", "~") or s[:2] in ("++", "--") or s[-2:] in ("++", "--") or s.startswith("delete "):
        return UNARY
    return ATOM


def operand(text: str, op: str, right: bool) -> str:
    """이항식 `왼쪽 op 오른쪽` 의 피연산자로 쓸 글."""
    p, q = precedence(text), PREC[op]
    same = right if op not in ("**",) and q > 2 else not right          # `**`·삼항·대입은 오른쪽부터 묶인다
    return f"({text})" if p < q or (p == q and same) else text


def atom(text: str, least: int = ATOM) -> str:
    """index·멤버의 앞, 단항 연산자의 뒤에 쓸 글."""
    return f"({text})" if precedence(text) < least else text


def put(text: str, start: int, end: int, new: str) -> str:
    """글 text[start:end] 의 이름 자리에 글 new 를 넣을 때 필요하면 괄호를 씌운 new."""
    p = precedence(new)
    if p == ATOM:
        return new
    before, after = text[:start], text[end:]
    b, a = before.rstrip(), after.lstrip()
    if a[:1] in (".", "[") or (b and b[-1] in "-!~" and not before.endswith(" ")) or a[:2] in ("++", "--"):
        return f"({new})"
    lw, rw = (b.split() or [""])[-1] if before.endswith(" ") else "", (a.split() or [""])[0] if after.startswith(" ") else ""
    if lw in PREC and operand(new, lw, True) != new:
        return f"({new})"
    if rw in PREC and operand(new, rw, False) != new:
        return f"({new})"
    return new
