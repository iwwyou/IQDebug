import sys
sys.path.insert(0, "C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit

P = "evaluation/DECISIONS.md"
A_OLD = "확인 묶음 절차 자체(이 (라)의 나머지)는 사용자 확인 중이라 그대로 둔다.)"
A_NEW = ("확인 묶음 절차 자체(이 (라)의 나머지)는 사용자 확인 중이라 그대로 둔다.)"
         " (→ **C-38 로 확정**, 2026-12-16 — 확인 묶음 절차를 둔다. 고정 판·고정 규칙은 C-38.)")
B_OLD = "확인 묶음 절차 자체를 둘지는 검증 세션이 사용자에게 다시 묻는 중이라 27-45 (라)의 나머지는 바꾸지 않았다."
B_NEW = (B_OLD + " [2026-12-16 갱신: 확인 묶음 절차를 두기로 확정 — C-38. 논문에 튜닝·확인 묶음 수치를 넣지 않는다는 이 항목은 그대로.]")
C_OLD = "\n\n---\n\n## D. 연산(operation) 의미론"
C38 = ("38. **27-45 (라)의 확인 묶음 절차를 둔다 — 도구를 고정하고 봉인된 확인 묶음 150 을 튜닝과 같은 깊이로 돌린다. 새 결함이 없으면 전체 실험으로 가고, 결함이 나오면 그 묶음은 튜닝으로 돌리고 새로 뽑는다.** "
       "계기: 튜닝 묶음 tv11·tv12·tv13 이 세 묶음 연속 새 결함 종류 0 이라 27-45 (다)의 멈출 기준을 채웠다(검증 VERIFY_B-2026-12-15-66·69·72). "
       "**고정 판:** 생성기 d2-b.20(`base_point.VERSION`; `gen_cases.VERSION` d2-a.17) · 하네스 case_v2 5fc09049b65e · 엔진 지문 f1edb4b7d4a1(deps 빌드가 갖는 `Dependencies.registry.engine_fingerprint()` 앞 12 자리) · 도구 기준 커밋 b231041. "
       "**고정 규칙:** 고정 동안 생성기·엔진·하네스 코드를 바꾸지 않는다 — 바꾸면 확인 묶음과 튜닝 연속(27-45 (다))이 무효가 된다. 문서·작업 로그는 바꿀 수 있다. "
       "확인 묶음 목록은 구현 세션이 보지 않는다(27-45 (사)). 실행 시점은 사용자가 요청할 때다. "
       "이것으로 C-35 가 남겨 둔 \"27-45 (라) 확인 묶음 절차를 둘지\" 를 정한다(논문에 튜닝·확인 묶음 수치를 넣지 않는다는 C-35 는 그대로). "
       "— 사용자 결정 2026-12-16(다음 단계 \"확인 묶음 먼저 (추천)\", 시점 \"내가 요청할게 몇시가 될지 모르겠어서. 더 빠를수도 있고 아닐수도 있어\"), 검증 세션 전달(LOG_impl I-165)")
C39 = ("39. **가스 소진 표시는 한계로 기록한다.** 하네스는 가스 소진을 revert 와 따로 표시하지 않는다 — exit kind revert·return 0x·revert_location 없음·cause unknown 으로 남는다. "
       "손 판정은 증거(대상 opcode 집계에 REVERT·INVALID 가 없음·n_steps·마지막 문장)로 원인을 적는다. "
       "규모: 지금까지 실행 기록의 revert 1,607 행 중 cause unknown 1 행(tv13 ConsiderationInternalView._getOrderHash, 배열 끝 너머 memory 를 포인터로 읽다 가스 소진). "
       "상세: baseline `EXPERIMENT_PLAN.md` 부록 A.1 공통 한계(B-2026-12-15-74). "
       "— 사용자 결정 2026-12-16(\"한계로 기록 (추천)\"), 검증 세션 전달(LOG_impl I-165)")
C_NEW = "\n" + C38 + "\n" + C39 + C_OLD
edit(P, [(A_OLD, A_NEW), (B_OLD, B_NEW), (C_OLD, C_NEW)])
print("ok")
