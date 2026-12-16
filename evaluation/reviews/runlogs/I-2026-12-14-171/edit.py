import pathlib
def edit(path, pairs, crlf):
    p = pathlib.Path(path); t = p.read_bytes().decode("utf-8")
    assert t.count("\r\n") == (t.count("\n") if crlf else 0), path
    t = t.replace("\r\n", "\n")
    for a, b in pairs:
        assert t.count(a) == 1, (path, a[:80], t.count(a)); t = t.replace(a, b)
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))

Q = "\"1번은 제안한대로 하고, 2번은 측정결과 나오는걸 보고 가운데값을 쓸지, 평균을 할지, 추가실험을 할지 정해보자. 다 기록은 하는게 낫지 않을까?\""
C20 = (" · **변경(2026-12-17, 사용자 결정): 횟수는 전체 2,653 개를 한 바퀴씩 세 번으로 하고, 원값은 모두 기록한다. 대푯값(중앙값·평균)과 추가 실험은 측정 결과를 본 뒤 정한다.** "
       "그래서 위의 \"반복 5 회 + 준비 1 회\" 는 대체되고, 30 s 성공 판정에 쓸 대푯값은 **미정**이다. 60 s 측정 창과 IQDebug 측정 범위(deps 만들기 제외 등)는 그대로다. "
       "물음: \"전체 2,653개를 한 바퀴씩 세 번 재고, 가운데 값을 쓴다. 약 50시간이 걸린다.\" 준비 회를 따로 둘지는 물음에 없었다. "
       "— 사용자 결정 2026-12-17(" + Q + " 의 2번), 검증 세션 전달(LOG_impl I-171)")
C41 = ("41. **RQ2 시간의 \"첫 관찰\" = 디버거를 열어, 함수에서 마지막으로 실행된 볼 변수가 있는 줄에 멈춰, 그 줄을 실행하기 직전의 값을 읽을 때까지.** 루프 안의 줄은 뺀다. "
       "함수가 끝난 뒤의 값은 시간이 아니라 값 맞음(RQ3)과 성공률에 쓴다. "
       "세부 정의(볼 변수 = 그 문장이 읽거나 쓰는 파라미터·지역변수·상태변수 가운데 직전에 이미 값이 있는 것, if 조건식, callee 제외)는 사용자 결정이 아니라 세션 합의이고 "
       "`evaluation/baselines/FIRST_OBSERVATION_OPTIONS.md`(LOG_baseline B-2026-12-15-87, LOG_paper P-2026-12-17-131)에 있다. C-20 의 \"첫 관찰 가능 시점\" 을 구체화한다. "
       "— 사용자 결정 2026-12-17(" + Q + " 의 1번, 물음 \"시간은 디버거를 열어, 함수에서 마지막으로 실행된 볼 변수가 있는 줄에 멈춰, 그 줄을 실행하기 직전의 값을 읽을 때까지 잰다.\"), 검증 세션 전달(LOG_impl I-171)")
t = pathlib.Path("evaluation/DECISIONS.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
c20 = next(l for l in t.split("\n") if l.startswith("20. **시간 측정(모든 도구 같은 값):**"))
edit("evaluation/DECISIONS.md", [(c20, c20 + C20), ("\n\n---\n\n## D. 연산(operation) 의미론", "\n" + C41 + "\n\n---\n\n## D. 연산(operation) 의미론")], True)

edit("evaluation/measure/run_iq.py", [
 ("  run_iq.py time      --out DIR CASES...   감싸지 않은 시간. 준비 1 + 반복 5 (DECISIONS C-20), 원시값 전부\n",
  "  run_iq.py time      --out DIR --points FILE CASES...   감싸지 않은 시간. 전체를 한 바퀴씩 --reps 번(기본 3, DECISIONS C-20 변경·C-41), 원값 전부\n"
  "  run_iq.py time-one  --points FILE --rep N CASE         한 번만 재고 결과 한 줄을 표준 출력에 낸다(다른 하네스가 부르는 자리)\n"),
 ("import argparse, dataclasses, gzip, json, os, pathlib, subprocess, sys, time\n",
  "import argparse, dataclasses, gzip, json, os, pathlib, subprocess, sys, threading, time\n\nT_ENTER = time.time()                                 # 이 프로세스가 파이썬 코드를 시작한 때\n"),
 ("HARD_LIMIT = {\"time\": 120, ", "WINDOW_S = 60.0                                       # 측정 창(C-20)\nHARD_LIMIT = {\"time\": 150, "),
 ("""    except Exception as e:                            # noqa: BLE001 — 함수 하나의 실패는 그 행에 남긴다
        row.update(""", """    except Exception as e:                            # noqa: BLE001 — 함수 하나의 실패는 그 행에 남긴다
        if guard is not None:
            guard.cancel()
        row.update("""),
 ("""    laps, last = {}, [time.perf_counter()]
""", """    laps, last, guard = {}, [time.perf_counter()], None
"""),
 ("""                if mode == "time":
                    engine_api.to_analysis_result(st, ev, [], [])
                    lap("first_obs")
                    s.evaluate(vals, contract=f["contract"], func=f["name"])
                    lap("reevaluate")
        row["diagnostics"]""", """                if mode == "time":
                    obs = M.observe(ev.cfg, point)
                    lap("observe")
                    guard.cancel()
                    row["observation"] = obs
                    row["t_tgt_s"] = round(sum(laps[k] for k in M.TGT_LAPS), 6)
                    engine_api.to_analysis_result(st, ev, [], [])   # 화면으로 보낼 모양 — T_tgt 밖, 따로 남긴다
                    lap("to_view")
        row["diagnostics"]"""),
 ("""        vals = M.values(case, w)
""", """        vals = M.values(case, w)
        if mode == "time":
            point = json.loads(os.environ["IQ_POINT"])
            row.update(tool="iqdebug", rep=int(os.environ["IQ_REP"]), point=point,
                       start_s=round(T_ENTER - float(os.environ["IQ_SPAWNED"]), 6))
            M.warm_observe()                          # 관찰 코드의 import 를 창 밖에서 끝낸다

            def censor():
                row.update(status="censored", window_s=WINDOW_S, laps=dict(laps))
                os.write(1, ("ROW " + json.dumps(row, ensure_ascii=False) + chr(10)).encode("utf-8"))
                os._exit(0)

            def lap_time(name):                       # 창은 준비물을 읽기 직전(inputs 뒤)에 연다
                nonlocal guard
                lap(name)
                if name == "inputs":
                    guard = threading.Timer(WINDOW_S, censor)
                    guard.daemon = True
                    guard.start()
                    last[0] = time.perf_counter()
"""),
 ("s, f, st = M.open_session(case, lap)", "s, f, st = M.open_session(case, lap_time if mode == \"time\" else lap)"),
 ("def _spawn(mode, path, w, out, timeout):\n    t0 = time.perf_counter()\n", "def _spawn(mode, path, w, out, timeout, extra=None):\n    t0 = time.perf_counter()\n"),
 ("env={**os.environ, \"PYTHONIOENCODING\": \"utf-8\"})", "env={**os.environ, \"PYTHONIOENCODING\": \"utf-8\", \"IQ_SPAWNED\": repr(time.time()), **(extra or {})})"),
 ("    ap.add_argument(\"mode\", choices=(\"record\", \"count\", \"time\", \"selfcheck\"))", "    ap.add_argument(\"mode\", choices=(\"record\", \"count\", \"time\", \"time-one\", \"selfcheck\"))"),
 ("    ap.add_argument(\"--out\", required=True)\n", "    ap.add_argument(\"--out\")\n    ap.add_argument(\"--points\")\n    ap.add_argument(\"--rep\", type=int, default=1)\n"),
 ("    ap.add_argument(\"--reps\", type=int, default=5)", "    ap.add_argument(\"--reps\", type=int, default=3)"),
 ("""    a = ap.parse_args()
    out = pathlib.Path(a.out)
""", """    a = ap.parse_args()
    if a.mode in ("time", "time-one") and not a.points:
        ap.error("시간 실행에는 --points 가 필요하다")
    points = M.load_points(a.points) if a.points else {}

    def env_of(case, rep):
        if case["case_id"] not in points:
            sys.exit("관찰 지점 파일에 없는 케이스: %s" % case["case_id"])
        return {"IQ_POINT": json.dumps(points[case["case_id"]], ensure_ascii=False), "IQ_REP": str(rep)}
    if a.mode == "time-one":
        p = pathlib.Path(a.cases[0])
        r = _spawn("time", p, int(a.widths or 0), "-", a.timeout or HARD_LIMIT["time"], env_of(M.load_case(p), a.rep))
        print(json.dumps({**r, "rep": a.rep}, ensure_ascii=False))
        return
    if not a.out:
        ap.error("--out 이 필요하다")
    out = pathlib.Path(a.out)
"""),
 ("""    with open(rp, "a", encoding="utf-8") as log:
        for p in M.case_files(a.cases):
""", """    with open(rp, "a", encoding="utf-8") as log:
        files = M.case_files(a.cases)
        if a.mode == "time":                          # 한 바퀴(전체)가 끝난 뒤 다음 바퀴
            for rep in range(1, a.reps + 1):
                for p in files:
                    case = M.load_case(p)
                    if only is not None and case["definition_id"] not in only:
                        continue
                    for w in [int(x) for x in (a.widths or "0").split(",")]:
                        if w not in M.widths_of(case) or (str(p), w, "time", rep) in done:
                            continue
                        r = {**_spawn("time", p, w, out, a.timeout or HARD_LIMIT["time"], env_of(case, rep)), "rep": rep}
                        log.write(json.dumps(r, ensure_ascii=False) + chr(10))
                        log.flush()
            return
        for p in files:
"""),
 ("                    jobs = [(a.mode, r) for r in (range(a.reps + 1) if a.mode == \"time\" else [None])]   # rep 0 = 준비 회\n", "                    jobs = [(a.mode, None)]\n"),
], False)

edit("evaluation/measure/common.py", [("_CANON = None\n", '''# ── 첫 관찰(DECISIONS C-41) ─────────────────────────────────────────
# T_tgt 에 드는 단계. 파이썬 시작·엔진 import·케이스 읽기는 따로 남기고 여기 넣지 않는다.
TGT_LAPS = ("deps_read", "analyze", "slots", "evaluate", "observe")


def load_points(path):
    """관찰 지점 파일(jsonl): {"case_id", "point": {"file", "line", "vars": [이름…]} | null, "reason"}. case_id → point."""
    out = {}
    for r in map(json.loads, open(path, encoding="utf-8")):
        if r["case_id"] in out:
            raise ValueError("관찰 지점이 두 번 있다: %s" % r["case_id"])
        out[r["case_id"]] = r["point"]
    return out


def warm_observe():
    import test_nav_symmetry                          # noqa: F401


def observe(cfg, point):
    """대상 함수 CFG 에서 point 의 줄에 멈춰 실행 직전(IN) 값을 읽는다. 화면의 줄 기준 착지 규칙(navGraph.anchorsAt)과 같다.
    status: ok | no_point | not_landable(그 줄에 멈출 수 없음) | unreachable(⊥) | var_missing(일부 변수의 값이 없음)"""
    from test_nav_symmetry import NG
    if point is None:
        return {"status": "no_point"}
    g = NG(cfg)
    ns = [n for n in cfg.nodes if n.display_line == point["line"] and n.origin is None and g.is_landable(n)
          and not (n.modifier_site is not None and n.modifier_site.index > 0)]
    if not ns:
        return {"status": "not_landable"}
    n = ns[0]
    if g.is_dead(n.id):
        return {"status": "unreachable", "node": n.id}
    env = n.in_state or n.state
    vals = {v: {k: x for k, x in env.items() if k == v or k.startswith((v + ".", v + "["))} for v in point["vars"]}
    miss = sorted(v for v, x in vals.items() if not x)
    return {"status": "var_missing" if miss else "ok", "node": n.id, "values": vals, "missing": miss}


_CANON = None
''')], False)
