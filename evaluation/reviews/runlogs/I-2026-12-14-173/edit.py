import pathlib
def edit(path, pairs):
    p = pathlib.Path(path); t = p.read_bytes().decode("utf-8"); assert "\r\n" not in t, path
    for a, b in pairs:
        assert t.count(a) == 1, (path, a[:80], t.count(a)); t = t.replace(a, b)
    p.write_bytes(t.encode("utf-8"))
edit("evaluation/measure/run_iq.py", [
 ("""                       start_s=round(T_ENTER - float(os.environ["IQ_SPAWNED"]), 6))
""", """                       start_s=round(T_ENTER - float(os.environ["IQ_SPAWNED"]) + laps["import"], 6))   # 프로세스 시작 + 엔진 불러오기
"""),
 ("            def lap_time(name):                       # 창은 준비물을 읽기 직전(inputs 뒤)에 연다\n",
  "            def lap_time(name):                       # 창은 프로세스 시작부터 센다(네 도구 공통). 하네스가 케이스를 찾는 시간(inputs)은 뺀다\n"),
 ("guard = threading.Timer(WINDOW_S, censor)", "guard = threading.Timer(max(0.0, WINDOW_S - row[\"start_s\"]), censor)"),
 ("""                    row["t_tgt_s"] = round(sum(laps[k] for k in M.TGT_LAPS), 6)
""", """                    row["t_tgt_s"] = round(sum(laps[k] for k in M.TGT_LAPS), 6)
                    row["t_total_s"] = round(row["start_s"] + row["t_tgt_s"], 6)
"""),
])
edit("evaluation/measure/TIME_DESIGN.md", [
 ("- **시작:** 의존성 pkl 을 읽기 직전. 파이썬 시작(`start_s`)·엔진 import·케이스 읽기는 따로 남기고 `t_tgt_s` 에 넣지 않는다.\n  도구의 시작 시간을 넣는 기준으로도 나중에 계산할 수 있게 하려는 것이다(EXPERIMENT_PLAN E).\n",
  "- **시작:** 프로세스를 띄운 때. 두 값을 따로 남긴다.\n"
  "  - `start_s` = 프로세스 시작 + 엔진 불러오기(import). `t_tgt_s` = 의존성 pkl 을 읽기 직전부터 끝까지. `t_total_s` 는 둘의 합이다.\n"
  "  - 본문 값은 네 도구 모두 시작을 넣은 합, 곧 `t_total_s` 로 하자는 안이다(baseline TIMING_HARNESS_DESIGN §2, 검증 세션 동의, **사용자 확인 대기**).\n"
  "    forge·cast·node 는 시작 시간을 떼어 낼 수 없기 때문이다.\n"
  "  - 하네스가 케이스와 소스를 찾는 시간(`inputs`)은 도구의 일이 아니라서 어느 쪽에도 넣지 않고 따로 남긴다.\n"),
 ("- 창 60 초는 시작에서 연다.", "- 창 60 초는 프로세스 시작부터 센다. `t_total_s` 와 같은 기준이다."),
 ("`tool, case_id, file, w, rep, status, t_tgt_s, laps{…}, start_s,", "`tool, case_id, file, w, rep, status, t_total_s, t_tgt_s, start_s, laps{…},"),
])
edit("evaluation/reviews/runlogs/I-2026-12-14-171/check_time.py", [
 ("M.open_session, engine_api.to_analysis_result, Q.WINDOW_S = opened, lambda *a: None, 1.0", "M.open_session, engine_api.to_analysis_result, Q.WINDOW_S = opened, lambda *a: None, float(os.environ[\"FAKE_WINDOW\"])"),
 ("    def run(nap):\n", "    def run(nap, window=20.0, before=0.0):\n"),
 ("\"IQ_SPAWNED\": repr(time.time()), \"PYTHONIOENCODING\"", "\"IQ_SPAWNED\": repr(time.time() - before), \"FAKE_WINDOW\": repr(window), \"PYTHONIOENCODING\""),
 ("    r, n = run(5)\n", "    check(\"t_total = start + t_tgt, start 에 엔진 불러오기가 든다\", abs(r[\"t_total_s\"] - r[\"start_s\"] - r[\"t_tgt_s\"]) < 1e-5 and r[\"start_s\"] > r[\"laps\"][\"import\"] > 0, r)\n"
  "    r, n = run(1.0, window=20.0, before=19.0)\n"
  "    check(\"창은 프로세스 시작부터 — 시작이 19 초 걸렸으면 1 초 일에서 끊긴다\", n == 1 and r[\"status\"] == \"censored\", r)\n"
  "    r, n = run(5, window=2.0)\n"),
])
