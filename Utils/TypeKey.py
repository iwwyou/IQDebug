"""(2026-12-03 사용자 승인) 타입 이름의 표준 형태 — 타입 이름 문자열을 서로 비교하는 모든 곳(using-for 등록·조회, 라이브러리
첫 파라미터 대조, 타깃 오버로드 시그니처 대조)이 이 함수 하나를 쓴다.

예전엔 비교마다 정규화가 따로 있었고 서로 달랐다:
  · using-for 등록 키는 소스 글자 그대로(`mapping(address=>Margin.Data)`), 조회 키는 `"mapping"` 뿐 → PrimitiveEngine `.withdraw` 미해결
  · `uint`↔`uint256` 별칭은 조회의 한 단계에서만, `Lib.S`↔`S` 한정자는 다른 단계에서만, 타깃 시그니처는 또 다른 함수(`_norm_type`)
  · 규칙 A(IndexDeps)는 한정자만 떼는 람다

표준 형태 규칙(Solidity 타입 동일성 기준 — 같은 타입의 다른 표기를 같게 만든다):
  1. 데이터 위치(`memory`·`storage`·`calldata`)와 `payable` 을 지운다 — 위치는 타입 동일성과 무관하고, `address payable` 은 `address`
     로 암묵 변환되므로 using-for 부착 판단에서 같은 키다(컴파일되는 코드만 받는다).
  2. solc AST 표기 접두어(`struct X`·`enum X`·`contract X`)와 하네스 접두어 `user:` 를 지운다.
  3. 공백을 지운다.
  4. 한정자를 뗀다 — `Lib.S`·`A.B.S` → `S`(사용자 타입은 맨 이름으로 비교한다. 엔진의 SolType 도 맨 이름을 들고 있다).
  5. 별칭을 표준 이름으로 — `uint`→`uint256`, `int`→`int256`, `byte`→`bytes1`(mapping 키·값, 배열 원소 안까지 전부).
"""
from __future__ import annotations

import re

_LOC = re.compile(r"(?<![\w$])(?:memory|storage|calldata|payable)(?![\w$])")
_PREFIX = re.compile(r"(?<![\w$])(?:struct|enum|contract)\s+")
_QUAL = re.compile(r"(?<![\w$.])(?:[A-Za-z_$][\w$]*\.)+([A-Za-z_$][\w$]*)")
_ALIAS = {"uint": "uint256", "int": "int256", "byte": "bytes1"}
_ALIAS_RE = re.compile(r"(?<![\w$])(uint|int|byte)(?![\w$])")


def canonical_type(t) -> str | None:
    """타입 이름 문자열 → 표준 형태. None 은 None."""
    if t is None:
        return None
    s = str(t).replace("user:", "")
    s = _LOC.sub(" ", s)
    s = _PREFIX.sub("", s)
    s = re.sub(r"\s+", "", s)
    s = _QUAL.sub(lambda m: m.group(1), s)
    s = _ALIAS_RE.sub(lambda m: _ALIAS[m.group(1)], s)
    return s


def same_type(a, b) -> bool:
    """두 타입 이름이 같은 타입인가(표준 형태 비교). 한쪽이라도 None 이면 False."""
    ca, cb = canonical_type(a), canonical_type(b)
    return ca is not None and ca == cb


def type_str(t) -> str | None:
    """(2026-12-04 사용자 승인, B2) SolType → 선언 타입 문자열 — 함수 시그니처(오버로드 등록 키)에 쓴다. 배열·mapping 은 원소·키·값
    타입까지, 컨트랙트·인터페이스 타입은 그 이름이다. 예전 등록 키는 `array`·`mapping`·`address` 처럼 거칠어 `f(uint256[])` 와
    `f(address[])` 가 같은 키로 겹쳐 하나가 조용히 사라질 수 있었고, 하네스 표기와 맞지 않아 타깃 지정이 인자 개수로 대신 골랐다."""
    if t is None:
        return None
    cat = getattr(t, "typeCategory", None)
    if cat in ("interface", "contract") and getattr(t, "interfaceName", None):
        return t.interfaceName
    if cat == "elementary":
        return getattr(t, "elementaryTypeName", None)
    if cat == "struct":
        return getattr(t, "structTypeName", None)
    if cat == "enum":
        return getattr(t, "enumTypeName", None)
    if cat == "array":
        base = type_str(getattr(t, "arrayBaseType", None))
        if base is None:
            return None
        n = getattr(t, "arrayLength", None)
        return f"{base}[{n}]" if not getattr(t, "isDynamicArray", True) and n is not None else f"{base}[]"
    if cat == "mapping":
        k, v = type_str(getattr(t, "mappingKeyType", None)), type_str(getattr(t, "mappingValueType", None))
        return f"mapping({k}=>{v})" if k and v else None
    return cat                                  # 함수 타입 등 — 범주 이름(예전과 같다)


def same_signature(a, b) -> bool:
    """두 파라미터 타입 목록이 같은 시그니처인가(표준 형태 비교)."""
    return a is not None and b is not None and len(a) == len(b) and all(same_type(x, y) for x, y in zip(a, b))
