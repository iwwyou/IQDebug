import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
p = pathlib.Path("evaluation/CALLEE_PATH_KEY_DESIGN.md"); t = p.read_bytes().decode("utf-8")
a = "시험 초안: `runlogs/I-2026-12-14-172/test_cond_calls.draft.py`(여덟 경우, 실행한 적 없음).\n"
assert t.count(a) == 1
t = t.replace(a, a + "\n**합격 기준(검증 세션, 2026-12-17):** 고친 뒤 비교에서 대상 함수의 값이 달라진 함수는 모두 정적 상한 16 안에 들어야 한다(`runlogs/I-2026-12-14-170/cond_rows.json` 의 cond_write).\n"
  "callee 기록과 종료 양상이 달라지는 것은 I49 의 범위(375)와 조건식 안 호출(736)로 따로 본다.\n")
p.write_bytes(t.encode("utf-8"))
P = ["evaluation/measure/run_iq.py", "evaluation/measure/TIME_DESIGN.md", "evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/reviews/runlogs/I-2026-12-14-171/check_time.py"]
txt = """
## I-2026-12-14-173 — 시간 창을 프로세스 시작부터, start_s 에 엔진 불러오기 포함 (2026-12-17, 엔진 실행 0, 고정 코드 변경 0)

I-172 는 검증 통과. 검증 세션 요청으로 run_iq.py 의 60 초 창을 프로세스 시작부터 세게 했다.
1. 빠진 시간을 찾아 고쳤다: 예전 start_s 는 파이썬 시작만이라 start_s + t_tgt_s 에 엔진 불러오기(import)가 들지 않았다. 우리 도구에 유리한 빠뜨림이다. 이제 start_s = 프로세스 시작 + 엔진 불러오기이고, 합을 t_total_s 로 바로 남긴다. 크기는 이 기계에서 약 0.1 초였다(모듈을 불러오기만 3 번, 해석 없음, 측정 조건 아님).
2. 창도 같은 기준이다. 하네스가 케이스를 찾는 시간(inputs)은 어느 쪽에도 넣지 않고 따로 남긴다.
3. 점검: check_time.py 10/10(새 두 경우 포함), 가짜 세션.
4. 안 3' 의 합격 기준을 설계에 적었다: 대상 함수의 값이 달라진 함수는 모두 정적 상한 16 안에 들어야 한다.
5. 본문 값을 시작을 넣은 합으로 하는 안은 사용자 확인 대기다.
파일: FILES
""".replace("FILES", ", ".join("%s %s" % (x.replace("evaluation/reviews/", ""), sha(x)) for x in P))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for x in P + ["evaluation/reviews/LOG_impl.md"]: print(sha(x), x)
