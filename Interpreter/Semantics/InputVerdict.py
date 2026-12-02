"""(2026-12-01) 디버그 입력 판정 — `evaluation/INPUT_KEY_MODEL_DESIGN.md` §3.4.

판정 결과(verdict): Contradictory · Unsupported · Invalid (받아들이면 예외 없음 = Accepted).
Invalid 사유(reason): missing_dependency(유효한 키인데 위치를 정할 입력이 아직 없다) · index_var_range(인덱스 변수가 값 하나가 아니다 — 규칙 A)
· malformed(진입 시점에 평가할 수 없는 식) · type_path(타입·경로·범위가 맞지 않는다).
Contradictory 의 reason 은 "contradictory", Unsupported 는 "unsupported".

입력 하나(키 하나)의 거부다 — DebugBatchManager 가 그 키만 빼고 나머지 입력으로 다시 적용한다(키 단위·트랜잭션식).
ValueError 의 하위 클래스라 예전 호출자(ValueError 를 잡던 곳)는 그대로 동작한다.
"""

VERDICT_OF = {
    "contradictory": "Contradictory",
    "unsupported": "Unsupported",
    "missing_dependency": "Invalid",
    "index_var_range": "Invalid",
    "malformed": "Invalid",
    "type_path": "Invalid",
}


class DebugInputError(ValueError):
    def __init__(self, reason: str, message: str, others=()):
        super().__init__(message)
        if reason not in VERDICT_OF:
            raise AssertionError(f"unknown input reason {reason!r}")
        self.reason = reason
        self.verdict = VERDICT_OF[reason]
        self.others = tuple(others)        # 함께 거부할 다른 입력(배치 안 줄 번호) — Contradictory 의 상대 입력
