"""I-147: engine_api address input — accept text ids (0x hex up to 40 digits / decimal), range-check 160 bits, blank = no input.
Integer ids (generator/harness path) produce exactly the same annotation text as before."""
import sys
sys.path.insert(0, "C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit

HELPER = '''

_ADDR_LIMIT = 1 << 160
_HEXDIGITS = frozenset("0123456789abcdefABCDEF")


def _parse_address_id(raw):
    """(2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 입력 id → (정수 | None, 오류 | None).
    (None, None) = 미입력(⊤). 정수는 그대로(생성기·하네스 길 — 엔진 입력 글이 예전과 같다), 글은 화면 규칙과 같다
    (frontend/src/debug/address.ts): `0x` 뒤 16진수 1–40 자리(대소문자 무관, 체크섬 검사 없음) 또는 앞자리 0 없는 십진수.
    2^160 이상·음수·그 밖의 글은 오류 — 예전엔 화면이 0(address(0))으로 바꿔 보냈다."""
    if raw is None:
        return None, None
    if isinstance(raw, bool):
        return None, f"주소 id 가 정수나 글이 아니다({raw!r})"
    if isinstance(raw, int):
        if raw < 0 or raw >= _ADDR_LIMIT:
            return None, f"주소는 160 비트다 — {raw} 는 범위 밖"
        return raw, None
    if not isinstance(raw, str):
        return None, f"주소 id 가 정수나 글이 아니다({raw!r})"
    t = raw.strip()
    if t == "":
        return None, None
    if t[:2] in ("0x", "0X") and len(t) > 2 and all(c in _HEXDIGITS for c in t[2:]):
        if len(t) - 2 > 40:
            return None, f"주소는 160 비트(16진수 40 자리)다 — '{t}'"
        n = int(t[2:], 16)
    elif t.isascii() and t.isdigit() and (t == "0" or t[0] != "0"):
        n = int(t)
    else:
        return None, f"주소로 읽을 수 없다 — '{t}' (0x 뒤 16진수 40 자리까지, 또는 앞자리 0 없는 십진수)"
    if n >= _ADDR_LIMIT:
        return None, f"주소는 160 비트다 — '{t}' 는 2^160 이상"
    return n, None
'''

edit("engine_api.py", [
    ("""class AddressValue(TypedDict):
    t: Literal["address"]
    id: int  # symbolicAddress N
""",
     """class AddressValue(TypedDict):
    t: Literal["address"]
    # (2026-12-15, I-147) 정수 id(생성기·하네스) 또는 화면에서 친 글(`0xA1`·`161`·20 바이트 주소). '' = 미입력(⊤). `_parse_address_id`
    id: Union[int, str]
"""),
    ("""_KIND_KW = {"StateVar": "@StateVar", "Param": "@Param",
            "GlobalVar": "@GlobalVar", "IReturn": "@IReturn"}
""",
     """_KIND_KW = {"StateVar": "@StateVar", "Param": "@Param",
            "GlobalVar": "@GlobalVar", "IReturn": "@IReturn"}
""" + HELPER),
    ("""    if t == "address":
        return f'symbolicAddress {v["id"]}'
    if t == "enum":
        # (2026-11-27) 멤버 이름 하나(`B` 또는 `S.B`). 비우면 미입력(= 모름)""",
     """    if t == "address":
        # (2026-12-15, I-147) 빈 글 = 미입력(None). 읽을 수 없는 값은 None 이 아니라 글을 돌려준다 — 빈칸으로 건너뛰지 않고
        #   `_debug_value_text` 가 오류로 알리게(evaluate 의 "빈 칸 = 입력 안 함" 분기가 이 함수의 None 을 본다).
        n, err = _parse_address_id(v.get("id"))
        if err is not None:
            return f'symbolicAddress {v.get("id")}'
        return None if n is None else f"symbolicAddress {n}"
    if t == "enum":
        # (2026-11-27) 멤버 이름 하나(`B` 또는 `S.B`). 비우면 미입력(= 모름)"""),
    ("""    if t == "address":
        return f'symbolicAddress {v.get("id", 0)}', None
""",
     """    if t == "address":
        # (2026-12-15, I-147) 예전엔 id 를 검사 없이 이어 붙였고, id 가 없으면 0(address(0))이었다. 이제 없으면 미입력,
        #   읽을 수 없거나 160 비트를 넘으면 오류. 정수 id 의 글은 예전과 같다(십진).
        n, err = _parse_address_id(v.get("id"))
        if err is not None:
            return None, err
        return (None, None) if n is None else (f"symbolicAddress {n}", None)
"""),
])
print("ok")
