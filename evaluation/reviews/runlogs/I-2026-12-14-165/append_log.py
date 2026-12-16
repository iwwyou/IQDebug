txt = """
## I-2026-12-14-165 — DECISIONS C-38 확인 묶음 절차·도구 고정 판, C-39 가스 소진 표시 한계 (2026-12-16, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-16). 튜닝 tv11·tv12·tv13 세 묶음 연속 새 결함 종류 0 으로 27-45 (다) 충족(VERIFY_B-2026-12-15-66·69·72). 사용자 결정 원문: 다음 단계 "확인 묶음 먼저 (추천)", 시점 "내가 요청할게 몇시가 될지 모르겠어서. 더 빠를수도 있고 아닐수도 있어", 별건 가스 소진 표시 "한계로 기록 (추천)".

바꾼 것 — `evaluation/DECISIONS.md` cfff708e80e0 → a0d42c2f17a6 (CRLF 유지 391/391, before/ 에 원본):
1. C-38 새 항목: 27-45 (라) 확인 묶음 절차를 둔다(봉인 150, 튜닝과 같은 깊이, 결함이 나오면 그 묶음은 튜닝으로·새로 뽑기). 고정 판 = 생성기 d2-b.20(gen_cases d2-a.17)·하네스 case_v2 5fc09049b65e·엔진 지문 f1edb4b7d4a1·도구 기준 커밋 b231041. 고정 동안 생성기·엔진·하네스 코드 변경 금지(바꾸면 확인 묶음과 튜닝 연속 무효), 문서·로그는 허용. 목록은 구현 세션이 보지 않음(27-45 (사)). 실행 시점 = 사용자 요청 때.
2. C-39 새 항목: 가스 소진 표시는 한계(하네스가 revert 와 따로 표시하지 않음, 손 판정은 증거로 원인 기록). 규모·상세는 baseline EXPERIMENT_PLAN 부록 A.1 공통 한계(B-2026-12-15-74)에서 옮김: revert 1,607 행 중 cause unknown 1 행.
3. 27-45 (라) 의 "그대로 둔다" 괄호 뒤에 "(→ C-38 로 확정, 2026-12-16 …)" 덧말.
4. C-35 끝에 "[2026-12-16 갱신: 확인 묶음 절차를 두기로 확정 — C-38. 논문에 수치를 넣지 않는다는 이 항목은 그대로.]" 덧말.

고정 판 대조(이 세션이 확인한 것):
- `base_point.VERSION` = d2-b.20, `gen_cases.VERSION` = d2-a.17.
- `Dependencies.registry.engine_fingerprint()` 앞 12 자리 = f1edb4b7d4a1 (지금 작업 트리에서 계산).
- `git diff --stat b231041 -- Parser Analyzer Interpreter Domain Utils Dependencies engine_api.py evaluation/Dataset` 비어 있음, HEAD 대비도 비어 있음 — 엔진·생성기 코드는 b231041 과 같다.
- 하네스 case_v2 해시 5fc09049b65e 는 evaluation/baselines 쪽이라 이 세션이 대조하지 않았다(전달값 그대로).
- C-39 출처로 EXPERIMENT_PLAN.md 의 "가스 소진" 줄(455·457 행)만 읽었다.

재현: `runlogs/I-2026-12-14-165/edit_decisions.py` 58a760961837 (ed104a_lib.edit, 유일 일치 단언), before/DECISIONS.md cfff708e80e0.
앞으로: 고정 동안 엔진·생성기 코드는 손대지 않는다. 확인 묶음 실행은 사용자 요청 때 검증 세션이 조율.
"""
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
print("ok")
