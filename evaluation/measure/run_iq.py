# -*- coding: utf-8 -*-
"""IQDebug 측정 실행기 (LOG_impl I-169). 정본 케이스(B0)와 폭 w 마다 **새 프로세스·새 세션**에서 한 번씩, 직렬로 돈다.

  run_iq.py record    --out DIR CASES...   결과 원본 + 반환값 + ⊤ 표시를 저장. 뒤의 집계는 이 저장본만 읽는다
  run_iq.py count     --out DIR CASES...   C1 단계별·C2·C6 (실행 중 감싸기). 여기 시간은 본문 수치로 쓰지 않는다
  run_iq.py time      --out DIR --points FILE CASES...   감싸지 않은 시간. 전체를 한 바퀴씩 --reps 번(기본 3, DECISIONS C-20 변경·C-41), 원값 전부
  run_iq.py time-one  --points FILE --rep N CASE         한 번만 재고 결과 한 줄을 표준 출력에 낸다(다른 하네스가 부르는 자리)
  run_iq.py selfcheck --out DIR CASES...   감싸지 않은 실행과 record·count 실행의 결과가 같은지(식별자 정규화 뒤 해시)
  공통: --widths 0,1,…(기본 = 케이스가 정한 폭) --defs 파일(definition_id 목록만) --timeout 초 --resume(이미 있는 행은 건너뜀)

출력: DIR/rows.jsonl(한 실행 한 줄), record 는 DIR/full/<sha1>_w<폭>.json.gz(result·ret·tops, 실제 값과 견줄 exit·inputs — common.exit_values·slots_of). 있는 rows.jsonl 은 --resume 없이는 덮거나 잇지 않는다."""
import argparse, dataclasses, gzip, json, os, pathlib, subprocess, sys, threading, time

T_ENTER = time.time()                                 # 이 프로세스가 파이썬 코드를 시작한 때

import common as M                                    # noqa: E402

WINDOW_S = 60.0                                       # 측정 창(C-20)
HARD_LIMIT = {"time": 150, "record": 1800, "count": 1800, "plain": 1800}


def _asdict(ev):
    return json.loads(json.dumps(dataclasses.asdict(ev), ensure_ascii=False, default=str))


def _worker(mode, path, w, out):
    case = M.load_case(path)
    row = {"case_id": case["case_id"], "file": str(path), "w": w, "mode": mode}
    laps, last, guard = {}, [time.perf_counter()], None

    def lap(name):
        now = time.perf_counter()
        laps[name] = round(now - last[0], 6)
        last[0] = now
    try:
        import engine_api, f0_measure                 # noqa: F401 — import 시간을 따로 잰다
        lap("import")
        vals = M.values(case, w)
        if mode == "time":
            point = json.loads(os.environ["IQ_POINT"])
            row.update(tool="iqdebug", rep=int(os.environ["IQ_REP"]), point=point,
                       start_s=round(T_ENTER - float(os.environ["IQ_SPAWNED"]) + laps["import"], 6))   # 프로세스 시작 + 엔진 불러오기
            M.warm_observe()                          # 관찰 코드의 import 를 창 밖에서 끝낸다

            def censor():
                row.update(status="censored", window_s=WINDOW_S, laps=dict(laps))
                os.write(1, ("ROW " + json.dumps(row, ensure_ascii=False) + chr(10)).encode("utf-8"))
                os._exit(0)

            def lap_time(name):                       # 창은 프로세스 시작부터 센다(네 도구 공통). 하네스가 케이스를 찾는 시간(inputs)은 뺀다
                nonlocal guard
                lap(name)
                if name == "inputs":
                    guard = threading.Timer(max(0.0, WINDOW_S - row["start_s"]), censor)
                    guard.daemon = True
                    guard.start()
                    last[0] = time.perf_counter()
        with M.Patches() as ps:
            tap = M.ReturnTap(ps) if mode == "record" else None
            held = M.HeldTap(ps) if mode == "record" else None
            cnt = M.Counters(ps) if mode == "count" else None
            with M.quiet():
                s, f, st = M.open_session(case, lap_time if mode == "time" else lap)
                if cnt is not None:
                    cnt.reset()
                ev = s.evaluate(vals, contract=f["contract"], func=f["name"])
                lap("evaluate")
                if mode == "time":
                    obs = M.observe(ev.cfg, point)
                    lap("observe")
                    guard.cancel()
                    row["observation"] = obs
                    row["t_tgt_s"] = round(sum(laps[k] for k in M.TGT_LAPS), 6)
                    row["t_total_s"] = round(row["start_s"] + row["t_tgt_s"], 6)
                    last[0] = time.perf_counter()     # 위의 기록하는 시간은 하네스의 것이라 뺀다
                    try:                              # 직후를 못 읽어도 직전의 결과는 남는다
                        after = M.observe_after(ev.cfg, point, obs)
                        lap("observe_after")
                        row["t_after_s"] = round(sum(laps[k] for k in M.AFTER_LAPS), 6)
                        row["t_after_total_s"] = round(row["start_s"] + row["t_after_s"], 6)
                    except Exception as e:            # noqa: BLE001
                        after = {"status": "error", "error_type": type(e).__name__, "error": str(e)[:400]}
                    obs["after"] = after
                    last[0] = time.perf_counter()
                    engine_api.to_analysis_result(st, ev, [], [])   # 화면으로 보낼 모양 — T_tgt 밖, 따로 남긴다
                    lap("to_view")
        row["diagnostics"] = [d.message for d in ev.diagnostics if d.severity == "error"][:5]
        row["laps"] = laps                                # record·count 의 시간은 전후 비교용(본문 수치 아님)
        if mode != "time":
            res = _asdict(ev)
            row.update(M.capture_facts(s._ca))
            row["canon"] = M.canon_sha(res)
            if os.environ.get("IQ_KEEP"):             # selfcheck — 다를 때 어디가 다른지 보려고 정규화한 글을 남긴다
                with gzip.open(os.environ["IQ_KEEP"], "wt", encoding="utf-8") as g:
                    g.write(M.canon_text(res))
            if cnt is not None:
                row.update(cnt.result())
            if tap is not None:
                fr = s._ca._frozen_debug_fcfg
                if tap.seen != 1:
                    raise RuntimeError("return tap: target interpreted %d times" % tap.seen)
                full = {"case_id": case["case_id"], "file": str(path), "w": w, "result": res,
                        "ret": M.flat_return(s, tap.value, fr), "exit": M.exit_values(s, fr, tap.value), "inputs": M.slots_of(s, st, vals),
                        "tops": {n.uid: {"in": (M.env_tops(n, n.in_variables) if n.in_variables is not None else None),
                                         "out": M.env_tops(n, n.variables)} for n in fr.graph.nodes() if n.variables}}
                row["held"] = held.result()           # 호출이 든 대입의 쓰기가 사라졌나·같은 호출을 되풀이했나(I53)
                with gzip.open(pathlib.Path(out) / "full" / M.out_name(case["case_id"], w), "wt", encoding="utf-8") as g:
                    json.dump(full, g, ensure_ascii=False)
        row["status"] = "ok"
    except Exception as e:                            # noqa: BLE001 — 함수 하나의 실패는 그 행에 남긴다
        if guard is not None:
            guard.cancel()
        row.update(status="error", error_type=type(e).__name__, error=str(e)[:400], laps=laps)
    row["engine_fingerprint"] = _fingerprint()        # 행마다 어느 판의 것인지 남긴다 — 기록을 옮기거나 여러 폴더를 합쳐도 알 수 있게(2026-12-19, baseline 요청)
    row["engine_api"] = _engine_api_hash()            # (2026-12-27) 지문에 engine_api 가 없어 따로 — LOG_impl 이어서 199
    print("ROW " + json.dumps(row, ensure_ascii=False), flush=True)


def _fingerprint():
    from Dependencies import registry
    return registry.engine_fingerprint()


def _engine_api_hash():
    """(2026-12-27, LOG_impl 이어서 199 — 검증 요청) 이 행을 낸 engine_api.py 의 sha256 앞 12 자. 엔진 지문(ENGINE_DIRS)에는 engine_api 가 없어
    engine_api 만 다른 두 판의 기록을 가리지 못했다(random_cmp 답 이름도 같은 까닭으로 고침, 이어서 198). 불러온 engine_api 가 있으면 그 파일,
    아직이면(일꾼을 띄우는 쪽) common.REPO 의 engine_api.py — 일꾼이 불러오는 파일과 같다.
    (2026-12-27, 이어서 209) 해시 규칙은 common.engine_api_hash(= api_hash.py, CRLF → LF 뒤 sha256 앞 12 자) — 예전엔 바이트 그대로여서
    본 폴더(CRLF) 판은 사본(LF)과 같은 내용이어도 다른 값이었다."""
    mod = sys.modules.get("engine_api")
    f = pathlib.Path(mod.__file__) if mod is not None and getattr(mod, "__file__", None) else M.REPO / "engine_api.py"
    return M.engine_api_hash(f)


def _spawn(mode, path, w, out, timeout, extra=None):
    t0 = time.perf_counter()
    cmd = [sys.executable, str(pathlib.Path(__file__).resolve()), "_worker", mode, str(path), str(w), str(out)]
    try:
        p = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8", "IQ_SPAWNED": repr(time.time()), **(extra or {})})
    except subprocess.TimeoutExpired:
        return {"file": str(path), "w": w, "mode": mode, "status": "timeout", "limit_s": timeout, "engine_fingerprint": _fingerprint(),
                "engine_api": _engine_api_hash()}
    wall = time.perf_counter() - t0
    line = next((x[4:] for x in p.stdout.decode("utf-8", "replace").splitlines() if x.startswith("ROW ")), None)
    if line is None:
        return {"file": str(path), "w": w, "mode": mode, "status": "worker_fail", "rc": p.returncode,
                "stderr": p.stderr.decode("utf-8", "replace")[-400:], "engine_fingerprint": _fingerprint(), "engine_api": _engine_api_hash()}
    return {"engine_fingerprint": _fingerprint(), "engine_api": _engine_api_hash(), **json.loads(line), "process_s": round(wall, 6)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("record", "count", "time", "time-one", "selfcheck"))
    ap.add_argument("cases", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--points")
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--widths")
    ap.add_argument("--defs")
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    if a.mode in ("time", "time-one") and not a.points:
        ap.error("시간 실행에는 --points 가 필요하다")
    points = M.load_points(a.points) if a.points else {}

    def env_of(case, rep):
        if case["case_id"] not in points:
            sys.exit("관찰 지점 파일에 없는 케이스: %s" % case["case_id"])
        return {"IQ_POINT": json.dumps(points[case["case_id"]], ensure_ascii=False), "IQ_REP": str(rep)}
    if a.mode == "time-one":
        p, w = pathlib.Path(a.cases[0]), int(a.widths or 0)
        case = M.load_case(p)
        if w not in M.widths_of(case):                # 범위 변수가 없는 케이스를 값 하나로 재고 폭만 다르게 적지 않는다
            sys.exit("이 케이스에 없는 폭 %d: %s" % (w, case["case_id"]))
        r = _spawn("time", p, w, "-", a.timeout or HARD_LIMIT["time"], env_of(case, a.rep))
        print(json.dumps({**r, "rep": a.rep}, ensure_ascii=False))
        return
    if not a.out:
        ap.error("--out 이 필요하다")
    out = pathlib.Path(a.out)
    (out / "full").mkdir(parents=True, exist_ok=True)
    rp = out / "rows.jsonl"
    if rp.exists() and not a.resume:
        sys.exit("이미 있다: %s (--resume 으로 잇거나 새 폴더를 준다)" % rp)
    done = {(r["file"], r["w"], r["mode"], r.get("rep")) for r in map(json.loads, open(rp, encoding="utf-8"))} if rp.exists() else set()
    only = set(pathlib.Path(a.defs).read_text(encoding="utf-8").split("\n")) if a.defs else None
    bad = 0
    with open(rp, "a", encoding="utf-8") as log:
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
            case = M.load_case(p)
            if only is not None and case["definition_id"] not in only:
                continue
            for w in ([int(x) for x in a.widths.split(",")] if a.widths else M.widths_of(case)):
                if w not in M.widths_of(case):
                    continue
                if a.mode == "selfcheck":
                    jobs = [("plain", None), ("record", None), ("count", None)]
                else:
                    jobs = [(a.mode, None)]
                rows = []
                for mode, rep in jobs:
                    if (str(p), w, mode, rep) in done:
                        continue
                    keep = out / "canon" / ("%s_%s.gz" % (M.out_name(case["case_id"], w), mode))
                    if a.mode == "selfcheck":
                        keep.parent.mkdir(exist_ok=True)
                    r = _spawn(mode, p, w, out, a.timeout or HARD_LIMIT[mode], {"IQ_KEEP": str(keep)} if a.mode == "selfcheck" else None)
                    r["rep"] = rep
                    rows.append(r)
                    log.write(json.dumps(r, ensure_ascii=False) + "\n")
                    log.flush()
                if a.mode == "selfcheck" and len(rows) == 3:
                    sig = {(r["status"], r.get("canon"), r.get("error_type")) for r in rows}
                    bad += len(sig) != 1
                    print("%s w%d %s" % (case["case_id"], w, "same" if len(sig) == 1 else "DIFF %s" % sorted(map(str, sig))), flush=True)
                    kept = [gzip.open(out / "canon" / ("%s_%s.gz" % (M.out_name(case["case_id"], w), m)), "rt", encoding="utf-8").read()
                            for m, _ in jobs if (out / "canon" / ("%s_%s.gz" % (M.out_name(case["case_id"], w), m))).exists()]
                    for m, t in zip([m for m, _ in jobs][1:], kept[1:]) if len(sig) != 1 else ():
                        for d in M.first_diffs(kept[0], t):
                            print("   plain ↔ %s: %s" % (m, json.dumps(d, ensure_ascii=False)), flush=True)
    if a.mode == "selfcheck":
        print("selfcheck:", "ALL SAME" if not bad else "DIFF %d" % bad)
        sys.exit(bool(bad))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "_worker":
        _worker(sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        main()
