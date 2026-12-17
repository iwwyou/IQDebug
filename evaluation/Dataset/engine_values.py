"""(2026-12-17, KNOWN_ISSUES I46, LOG_impl I-184) 케이스의 IQDebug 입력을 이 엔진의 번호로 옮긴다. 케이스 파일은 address(this) 를 번호 1(addresses.self)로 적는다 — 2,653 케이스에서
번호 1 인 별칭은 self 하나뿐이다. 엔진은 이제 this 에 실제 주소와 겹치지 않는 상수(Domain.AddressSet.THIS_ADDRESS)를 쓰고 1 은 실제 주소 0x…01 이다.
값(`{"t": "address", "id": 1}`)과 칸 이름 속의 구체 주소(`balances[address(1)]`, make_cases._iq_value_key 가 만든다)를 함께 옮긴다. 상수가 없는 예전 엔진에서는 그대로다."""
import re

SELF_ID = 1
_KEY = re.compile(r"(?<![\w$.])address\(1\)")


def this_id() -> int:
    """지금 불러온 엔진에서 address(this) 의 번호."""
    from Domain import AddressSet as A
    return getattr(A, "THIS_ADDRESS", SELF_ID)


def for_engine(values: dict) -> dict:
    """케이스의 iqdebug 사전 → 엔진에 줄 사전(새 사전, 순서는 그대로)."""
    n = this_id()
    if n == SELF_ID:
        return dict(values)

    def conv(v):
        if isinstance(v, list):
            return [conv(x) for x in v]
        if not isinstance(v, dict):
            return v
        if v.get("t") == "address":
            return {**v, "id": n} if v.get("id") == SELF_ID and not isinstance(v.get("id"), bool) else v
        return {k: conv(x) for k, x in v.items()}       # 배열·struct 의 안쪽 값
    out = {}
    for k, v in values.items():
        v = conv(v)
        k2 = _KEY.sub("address(%d)" % n, k)
        if k2 in out:
            raise ValueError("칸 이름이 겹친다: %s" % k2)
        out[k2] = v
    return out


def case_key(key: str) -> str:
    """엔진이 돌려준 칸 이름 → 케이스의 이름(for_engine 의 반대)."""
    return key.replace("address(%d)" % this_id(), "address(%d)" % SELF_ID)
