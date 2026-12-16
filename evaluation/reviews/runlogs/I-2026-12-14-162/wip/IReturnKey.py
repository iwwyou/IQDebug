"""@IReturn 키 규칙 (2026-11-27 사용자 결정) — 슬롯 도출(engine_api)·입력 파싱(visitor)·실행 조회(Evaluation)가 같은 함수를 쓴다.

입력의 뜻 = "키에 맞는 외부 view 호출들의 반환값이 이 범위". 외부 코드가 없으므로 **인자는 키에 넣지 않는다**.

키 = <수신자>.<f>()<반환값 접근>
  * 수신자 원문에 메서드 호출이 없으면(식별자·멤버·index·그 캐스트) → **호출 지점 원문 그대로**
      `token.balanceOf()`, `s.token.f()`, `pools[pid].f()`, `IERC20(addr).f()`, `IERC20(s.addr).f()`
    (원문 = 호출 지점의 이름 — callee 안이면 callee 의 이름. 타깃 이름으로 옮기지 않는다)
  * 수신자에 메서드 호출이 섞여 있으면(`IFace(x.g()).f()`, `getPool().f()`, `pools[id()].f()`) → `IFace()`
      — 그 인터페이스의 f 호출 중 원문 키로 이름 붙지 않는 것 **전부**에 적용된다.
  * 반환값 접근: `.m`(struct 멤버) · `[k]`(튜플 원소) · `.g()`(이어지는 호출)
키 문자열에는 공백이 없다(입력 파서의 getText 와 같은 모양).
"""
from __future__ import annotations

import re

from Domain.IR import Expression

_ELEMENTARY = re.compile(r"address|payable|bool|string|bytes\d*|u?int\d*")


def _is_index(e):  return getattr(e, "context", None) == "IndexAccessContext"
def _is_member(e): return getattr(e, "context", None) == "MemberAccessContext"
def _is_call(e):   return getattr(e, "function", None) is not None
def _member_base(e): return getattr(e, "base", None)


def _is_type_name(name, type_names) -> bool:
    return isinstance(name, str) and (name in type_names or bool(_ELEMENTARY.fullmatch(name)))


def is_cast(e, type_names) -> bool:
    """`T(x)` — 형변환(TypeConversion, 또는 선언 전에 파싱돼 함수 호출 모양이 된 `T(x)`)."""
    if getattr(e, "context", None) == "TypeConversion":
        return True
    fn = getattr(e, "function", None)
    return (fn is not None and getattr(fn, "context", None) == "IdentifierExpContext"
            and _is_type_name(getattr(fn, "identifier", None), type_names))


def has_method_call(e, type_names) -> bool:
    """식 안에 형변환이 아닌 호출이 있는가."""
    if not isinstance(e, Expression):
        return False
    if _is_call(e) and not is_cast(e, type_names):
        return True
    for a in ("base", "index", "expression", "function", "left", "right", "operand"):
        c = getattr(e, a, None)
        if isinstance(c, Expression) and has_method_call(c, type_names):
            return True
    for c in (getattr(e, "arguments", None) or []):
        if has_method_call(c, type_names):
            return True
    return False


def label(e) -> str:
    """원문 키(공백 없음). 메서드 호출은 인자를 버리고 `f()`, 캐스트는 인자를 둔다 `T(x)`."""
    if not isinstance(e, Expression):
        return re.sub(r"\s+", "", str(e))
    if _is_index(e):
        return f"{label(e.base)}[{label(e.index)}]"
    if _is_member(e):
        return f"{label(_member_base(e))}.{e.member}"
    if getattr(e, "context", None) == "TypeConversion":
        return f"{e.typeName}({label(e.expression) if getattr(e, 'expression', None) is not None else ''})"
    if _is_call(e):
        fn = e.function
        if _is_member(fn):
            return f"{label(fn)}()"
        args = ",".join(label(a) for a in (getattr(e, "arguments", None) or []))
        return f"{label(fn)}({args})"
    if getattr(e, "identifier", None) is not None:
        return str(e.identifier)
    if getattr(e, "literal", None) is not None:
        return re.sub(r"\s+", "", str(e.literal))
    return re.sub(r"\s+", "", str(e))


def receiver_key(receiver, iface: str, type_names) -> str:
    """수신자 → 키의 수신자 부분."""
    if has_method_call(receiver, type_names):
        return f"{iface}()"
    return label(receiver)


def self_cast_receiver(e, type_names) -> bool:
    """자기 캐스트 수신자인가 — self_cast_type 이 이름을 내면 참."""
    return self_cast_type(e, type_names) is not None


def self_cast_type(e, type_names):
    """(2026-12-16 사용자 결정 "엔진 고침", LOG_impl I-157, evaluation/SELF_CAST_CALL_DESIGN.md) 수신자 식이 형변환(한 인자, 기본 타입·
    interface·contract)과 괄호를 벗기면 식별자 `this` 인가 — `I(address(this))`·`I(payable(address(this)))`. 형변환이 하나 이상 있어야 한다
    (맨 `this` 는 this.f() 갈래가 따로 다룬다). 이런 호출은 같은 인스턴스의 메시지 호출이라 this.f() 와 같게 해석한다(IReturn 칸 없음).
    값으로 this 를 담은 변수·상태 변수는 정적 꼴이 아니므로 보지 않는다.
    (2026-12-16 tv8 회귀 수정, 사용자 결정 "엔진 고침 (추천)", LOG_impl I-161) **바깥(첫) 형변환이 interface·contract 타입(type_names)일 때만** 참이다.
    `address(this)`·`payable(address(this))` 의 주소 내장 멤버(call·staticcall·delegatecall·transfer·send·balance)와 using-for 라이브러리 함수는
    예전 저수준 길로 간다 — I-157 판은 바깥이 기본 타입 형변환이어도 참이라 `address(this).staticcall(…)` 을 this.f() 길로 보내 엔진 오류가 났다
    (tv8 CErc20Delegator.delegateToViewImplementation, SELF_CAST_CALL_DESIGN §1 의 "주소 내장 멤버는 대상 밖" 과 어긋남)."""
    cast, outer, e = _strip_casts(e, type_names)
    return outer if cast and outer in type_names and getattr(e, "identifier", None) == "this" else None


def self_address_receiver(e, type_names) -> bool:
    """(2026-12-16 사용자 결정 "엔진 고침", LOG_impl I-162, DECISIONS D2-48) 수신자 식이 주소 형변환 `address(this)`·`payable(address(this))`
    (괄호 포함) 인가 — self_cast_type 의 반대쪽: 형변환이 하나 이상 있고 바깥(첫) 형변환이 interface·contract 타입이 **아니며** 벗기면 식별자
    `this`. 이런 수신자의 저수준 call·delegatecall·transfer·send 는 자기 코드(함수·receive·fallback)를 부르므로 호출 뒤 자기 상태가 바뀔 수 있다.
    값으로 this 를 담은 변수는 정적 꼴이 아니므로 보지 않는다(self_cast_type 과 같은 한계)."""
    cast, outer, e = _strip_casts(e, type_names)
    return cast and outer not in type_names and getattr(e, "identifier", None) == "this"


def _strip_casts(e, type_names):
    """형변환(한 인자 — TypeConversion·호출 모양 캐스트·`payable(x)`)과 한 원소 괄호를 벗긴다 → (형변환이 있었나, 바깥 형변환 이름, 남은 식)."""
    cast, outer = False, None
    while True:
        while getattr(e, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext") \
                and len(getattr(e, "elements", None) or []) == 1 and getattr(e, "base", None) is None:
            e = e.elements[0]
        if getattr(e, "context", None) == "TypeConversion" and getattr(e, "expression", None) is not None:
            if outer is None:
                outer = getattr(e, "typeName", None)
            e, cast = e.expression, True
            continue
        if (is_cast(e, type_names) or getattr(e, "context", None) == "PayableFunctionCallContext") \
                and len(getattr(e, "arguments", None) or []) == 1:
            if outer is None:
                outer = getattr(getattr(e, "function", None), "identifier", None)
            e, cast = e.arguments[0], True              # `payable(x)` 는 visitor 가 PayableFunctionCallContext 호출 모양으로 만든다
            continue
        break
    return cast, outer, e


def call_key(call_expr, iface: str, type_names) -> str:
    """외부 호출 `recv.f(...)` → `<수신자>.f()`."""
    fn = call_expr.function
    return f"{receiver_key(_member_base(fn), iface, type_names)}.{fn.member}()"


def split_key(key: str):
    """키 문자열 → (수신자, f, 반환값 접근 텍스트). 괄호 균형으로 수신자 끝의 `.f()` 를 찾는다. 못 읽으면 None."""
    k = re.sub(r"\s+", "", key or "")
    depth, i = 0, 0
    # 수신자 = 첫 `.이름(` 가 나오기 전까지(괄호·대괄호 밖에서)
    while i < len(k):
        c = k[i]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "." and depth == 0:
            m = re.match(r"\.([A-Za-z_$][\w$]*)\(\)", k[i:])
            if m:
                return k[:i], m.group(1), k[i + m.end():]
        i += 1
    return None
