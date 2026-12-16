txt = """
## I-2026-12-14-165 상태 — 검증 통과 (2026-12-16, 문서만)

검증 세션 회신: 통과. DECISIONS a0d42c2f17a6·LOG_impl ce7ef14542ec 재계산 일치, diff +4 -2, C-38·C-39 원문·출처가 사용자 결정과 같음. 전달값으로 적은 하네스 case_v2 해시 5fc09049b65e 도 검증 세션이 다시 계산해 같았다. 확인 묶음 실행은 사용자 요청 때 baseline 세션이 한다. 구현 세션은 고정 동안 엔진·생성기 코드를 바꾸지 않는다.
"""
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
print("ok")
