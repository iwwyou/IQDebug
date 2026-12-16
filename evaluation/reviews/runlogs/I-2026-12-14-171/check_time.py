"""시간 실행기 점검 — 엔진 해석 없음. 세션은 가짜이고, 결과 CFG 는 저장된 실제 엔진 출력(I-137, record 형식으로 바꾼 것)을 쓴다.
사용: check_time.py <record DIR>    (내부: check_time.py fake <초> — 60 s 창을 1 s 로 줄인 가짜 실행)"""
import contextlib, gzip, io, json, os, pathlib, subprocess, sys, tempfile, time
R = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(R / "evaluation/measure"))
import common as M, run_iq as Q
from summarize_rq1 import ns
from test_nav_symmetry import NG


class FakeSession:
    def __init__(self, ev, nap): self.ev, self.nap = ev, nap
    def evaluate(self, *a, **k): time.sleep(self.nap); return self.ev


def fake(nap, rec):
    import engine_api
    full = json.load(gzip.open(rec, "rt", encoding="utf-8"))
    ev = ns(full["result"]); ev.diagnostics = []

    def opened(case, lap):
        for n in ("inputs", "deps_read", "analyze", "slots"):
            time.sleep(0.05); lap(n)
        return FakeSession(ev, nap), {"contract": "C", "name": "f"}, None
    M.open_session, engine_api.to_analysis_result, Q.WINDOW_S = opened, lambda *a: None, float(os.environ["FAKE_WINDOW"])
    Q._worker("time", pathlib.Path(full["file"]), 0, "-")


if __name__ == "__main__" and sys.argv[1] == "fake":
    fake(float(sys.argv[2]), sys.argv[3]); sys.exit()

if __name__ == "__main__":
    fails = []

    def check(n, ok, x=""):
        print("PASS" if ok else "FAIL", n, "" if ok else x); fails.append(n) if not ok else None
    st, pick = {}, None
    for p in sorted((pathlib.Path(sys.argv[1]) / "full").glob("*.gz")):
        full = json.load(gzip.open(p, "rt", encoding="utf-8")); cfg = ns(full["result"]).cfg; g = NG(cfg)
        for n in cfg.nodes:
            if n.origin is None and n.modifier_site is None and g.is_landable(n) and n.display_line > 0:
                env = n.in_state or n.state
                v = next((k for k in env if "[" not in k and "." not in k), None)
                if v is None:
                    continue
                r = M.observe(cfg, {"line": n.display_line, "vars": [v]})
                st[r["status"]] = st.get(r["status"], 0) + 1
                want = "unreachable" if g.is_dead(n.id) else "ok"
                if r["status"] != want or (want == "ok" and r["values"][v][v] != env[v]):
                    fails.append((full["case_id"], n.display_line, r))
                if want == "ok" and pick is None:
                    pick = (str(p), {"file": "a.sol", "line": n.display_line, "vars": [v]}, env[v])
    print("관찰", st); check("줄마다 읽은 값 = 그 노드의 IN 값", not fails, fails[:3])
    cfg = ns(json.load(gzip.open(pick[0], "rt", encoding="utf-8"))["result"]).cfg
    check("없는 변수", M.observe(cfg, {**pick[1], "vars": ["zz_none"]})["status"] == "var_missing")
    check("멈출 수 없는 줄", M.observe(cfg, {"line": 999999, "vars": []})["status"] == "not_landable")
    check("지점 없음", M.observe(cfg, None)["status"] == "no_point")

    def run(nap, window=20.0, before=0.0):
        e = {**os.environ, "IQ_POINT": json.dumps(pick[1]), "IQ_REP": "2", "IQ_SPAWNED": repr(time.time() - before), "FAKE_WINDOW": repr(window), "PYTHONIOENCODING": "utf-8"}
        o = subprocess.run([sys.executable, __file__, "fake", str(nap), pick[0]], capture_output=True, env=e)
        ls = [x for x in o.stdout.decode("utf-8").splitlines() if x.startswith("ROW ")]
        return (json.loads(ls[0][4:]), len(ls)) if ls else (o.stderr.decode("utf-8", "replace")[-600:], 0)
    r, n = run(0.2)
    check("정상 한 줄", n == 1 and r["status"] == "ok" and r["rep"] == 2 and r["observation"]["status"] == "ok", r)
    check("T_tgt = 다섯 단계의 합, inputs·import 제외", abs(r["t_tgt_s"] - sum(r["laps"][k] for k in M.TGT_LAPS)) < 1e-5 and 0.3 < r["t_tgt_s"] < 0.6, r)
    check("t_total = start + t_tgt, start 에 엔진 불러오기가 든다", abs(r["t_total_s"] - r["start_s"] - r["t_tgt_s"]) < 1e-5 and r["start_s"] > r["laps"]["import"] > 0, r)
    r, n = run(1.0, window=20.0, before=19.0)
    check("창은 프로세스 시작부터 — 시작이 19 초 걸렸으면 1 초 일에서 끊긴다", n == 1 and r["status"] == "censored", r)
    r, n = run(5, window=2.0)
    check("창을 넘으면 검열값과 그때까지의 단계", n == 1 and r["status"] == "censored" and set(r["laps"]) == {"import", "inputs", "deps_read", "analyze", "slots"}, r)

    with tempfile.TemporaryDirectory() as t:         # 바퀴 순서
        src = M.case_files([R / "evaluation/Dataset/cases_b11"])[:3]
        pts = pathlib.Path(t) / "p.jsonl"
        pts.write_text("".join(json.dumps({"case_id": M.load_case(x)["case_id"], "point": None}) + "\n" for x in src), encoding="utf-8")
        M.case_files = lambda d: src
        Q._spawn = lambda mode, p, w, out, to, extra=None: {"file": str(p), "w": w, "mode": mode, "env": extra}
        sys.argv = ["run_iq.py", "time", "x", "--out", t, "--points", str(pts), "--reps", "3"]
        Q.main()
        rows = [json.loads(x) for x in open(pathlib.Path(t) / "rows.jsonl", encoding="utf-8")]
        check("한 바퀴씩 세 번", [(r["rep"], r["file"]) for r in rows] == [(k, str(p)) for k in (1, 2, 3) for p in src], rows)
    print("ALL PASSED" if not fails else "FAILED %d" % len(fails))
