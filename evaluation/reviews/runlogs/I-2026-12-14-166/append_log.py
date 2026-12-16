txt = """
## I-2026-12-14-166 — O11 변경 기록: Next/Prev Intent 를 논문 3장 연산 목록에서 일단 뺀다 (2026-12-17, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-17). 사용자 결정 2026-12-16, 논문 세션 창. 물음 "intent 이동 연산(Next/Prev Intent)을 3장에서 뺄지", 답 "3. 나도 일단 빼는걸로 생각하긴 했어. 추후 필요하면 넣고". 원문은 paper/LOG_paper.md P-2026-12-16-128 1항에서 이 세션이 직접 대조했다(같음).

바꾼 것(옛 문장은 그대로 두고 뒤에 덧붙임, 파일마다 한 줄):
1. `evaluation/ROADMAP.md` 248행 A-O11: 960c7357fb6e → 31713d886220 (LF 유지).
2. `evaluation/DECISIONS.md` 279행 D-13: a0d42c2f17a6 → b9a24424b887 (CRLF 유지).
범위는 "논문 3장의 연산 목록에서 일단 뺀다, 나중에 필요하면 넣는다" 까지다. 프론트의 Next/Prev Intent 코드는 그대로 둔다.

고치지 않고 알리는 곳: `evaluation/ROADMAP.md` 155행(본문 구성 메모)이 아직 "intent 는 별도 절 없이 위치 지정 연산(Next/Prev Intent) + verdict 를 같은 지점에 겹쳐 보인다는 한 문단" 이라고 적는다. 연산 쪽은 O11 변경과 어긋나지만 verdict 문단을 남길지는 이번 결정에 없어서 손대지 않았다.
스택 리셋 지점 7 곳에 Next/Prev Intent 를 적은 줄(ROADMAP 247행, DECISIONS D-9)은 구현 서술로는 여전히 맞아 그대로 두었다. 논문 본문에 리셋 지점을 셀 때는 빠진 연산을 고려해야 한다.

확인 묶음(confirm_v1) 실행 중: 검증 세션이 끝났다고 알릴 때까지 엔진·anvil·의존성 빌드를 돌리지 않고 동결 코드를 고치지 않는다.

재현: `runlogs/I-2026-12-14-166/edit_o11.py` 39147ce75400, before/ 에 두 파일 원본.
"""
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
print("ok")
