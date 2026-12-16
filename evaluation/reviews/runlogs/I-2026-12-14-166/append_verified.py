txt = """
## I-2026-12-14-166 상태 — 검증 통과 (2026-12-17, 문서만)

검증 세션 회신: 통과. ROADMAP 31713d886220 은 248행, DECISIONS b9a24424b887 은 279행 한 줄씩만 바뀌었고 옛 문장·원문·출처가 맞다. ROADMAP 155행(verdict 문단)은 논문 세션 답이 올 때까지 고치지 않는다. 스택 리셋 7 곳은 검증 세션이 논문 세션에 전하고, ROADMAP 247행·DECISIONS D-9 는 구현 서술로 그대로 둔다. 확인 묶음은 생성 중이며 끝났다는 알림 전까지 엔진을 쓰지 않는다.
"""
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
print("ok")
