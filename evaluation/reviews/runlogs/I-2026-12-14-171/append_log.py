import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
P = ["evaluation/DECISIONS.md", "evaluation/measure/TIME_DESIGN.md", "evaluation/measure/run_iq.py", "evaluation/measure/common.py",
     "evaluation/reviews/runlogs/I-2026-12-14-171/check_time.py", "evaluation/reviews/runlogs/I-2026-12-14-171/edit.py"]
txt = """
## I-2026-12-14-171 — DECISIONS C-20 변경·C-41(첫 관찰), 시간 실행기를 새 조건으로 (2026-12-17, 엔진 실행 0, 고정 코드 변경 0)

1. 사용자 결정 기록(검증 세션 전달, 원문 포함)
   - C-20: 전체 2,653 을 한 바퀴씩 세 번, 원값 모두 기록, 대푯값과 추가 실험은 결과를 본 뒤. 30 s 판정의 대푯값은 미정. 60 s 창과 측정 범위는 그대로.
   - C-41: RQ2 시간의 첫 관찰. 세부 정의는 세션 합의(FIRST_OBSERVATION_OPTIONS.md)라고 구분해 적었다.
2. 시간 실행기: 바퀴 단위로 세 번, 감싸지 않음, 원값 전부, 60 s 창. 끝 = 관찰 지점 노드에서 볼 변수의 값을 읽은 때. 엔진 결과를 받은 때도 단계별 값으로 계산할 수 있다. 다른 하네스가 부를 time-one 을 더했다. 설계는 evaluation/measure/TIME_DESIGN.md.
3. 시험(엔진 없음): check_time.py 8/8. 저장된 실제 결과 223 건의 착지 줄 1,733 곳에서 읽은 값이 그 노드의 IN 값과 같았다(도달 가능 1,382, 불가 351). 단계 합·60 s 검열·바퀴 순서는 가짜 세션으로 봤다. check_wraps.py 도 다시 통과. 실제 엔진으로는 돌려 보지 않았다.
4. 미정(묻거나 맞출 것): 준비 회, 27-36 의 "최소 5 회 반복" 에도 미치는지, 관찰이 안 되는 함수를 시간 비교에서 세는 법, baseline 하네스와의 파일 형식.
파일: FILES
바꾸기 전 사본: runlogs/I-2026-12-14-171/before/ (DECISIONS bab5c831ea63, run_iq f56d2e0a6427, common 19b42eea61a9).
""".replace("FILES", ", ".join("%s %s" % (p.replace("evaluation/reviews/", ""), sha(p)) for p in P))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for p in P: print(sha(p), p)
print("LOG", sha("evaluation/reviews/LOG_impl.md"))
