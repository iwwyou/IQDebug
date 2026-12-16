# -*- coding: utf-8 -*-
"""IQDebug 측정 실행기 (LOG_impl I-169). 정본 케이스(B0)와 폭 w 마다 **새 프로세스·새 세션**에서 한 번씩, 직렬로 돈다.

  run_iq.py record    --out DIR CASES...   결과 원본 + 반환값 + ⊤ 표시를 저장. 뒤의 집계는 이 저장본만 읽는다
  run_iq.py count     --out DIR CASES...   C1 단계별·C2·C6 (실행 중 감싸기). 여기 시간은 본문 수치로 쓰지 않는다
  run_iq.py time      --out DIR CASES...   감싸지 않은 시간. 준비 1 + 반복 5 (DECISIONS C-20), 원시값 전부
  run_iq.py selfcheck --out DIR CASES...   감싸지 않은 실행과 record·count 실행의 결과가 같은지(식별자 정규화 뒤 해시)
  공통: --widths 0,1,…(기본 = 케이스가 정한 폭) --defs 파일(definition_id 목록만) --timeout 초 --resume(이미 있는 행은 건너뜀)

출력: DIR/rows.jsonl(한 실행 한 줄), record 는 DIR/full/<sha1>_w<폭>.json.gz. 있는 rows.jsonl 은 --resume 없이는 덮거나 잇지 않는다."""
import argparse, dataclasses, gzip, json, os, pathlib, subprocess, sys, time

import common as M                                    # noqa: E402

HARD_LIMIT = {"time": 120, "record": 1800, "count": 1800, "plain": 1800}


def _asdict(ev):
    return json.loads(json.dumps(dataclasses.asdict(ev), ensure_ascii=False, default=str))


def _worker(mode, path, w, out):
    case = M.load_case(path)
    row = {"case_id": case["case_id"], "file": str(path), "w": w, "mode": mode}
    laps, last = {}, [time.perf_counter()]

    def lap(name):
        now = time.perf_counter()
        laps[name] = round(now - last[0], 6)
        last[0] = now
    try:
        import engine_api, f0_measure                 # noqa: F401 — import 시간을 따로 잰다
        lap("import")
        vals = M.values(case, w)
        with M.Patches() as ps:
            tap = M.ReturnTap(ps) if mode == "record" else None
            cnt = M.Counters(ps) if mode == "count" else None
            with M.quiet():
                s, f, st = M.open_session(case, lap)
                if cnt is not None:
                    cnt.reset()
                ev = s.evaluate(vals, contract=f["contract"], func=f["name"])
                lap("evaluate")
                if mode == "time":
                    engine_api.to_analysis_result(st, ev, [], [])
                    lap("first_obs")
                    s.evaluate(vals, contract=f["contract"], func=f["name"])
                    lap("reevaluate")
        row["diagnostics"] = [d.message for d in ev.diagnostics if d.severity == "error"][:5]
        if mode == "time":
            row["laps"] = laps
        else:
            res = _asdict(ev)
            row["canon"] = M.canon_sha(res)
            if cnt is not None:
                row.update(cnt.result(), callee_keys=len(s._ca._frozen_callee_states or {}))
            if tap is not None:
                fr = s._ca._frozen_debug_fcfg
                if tap.seen != 1:
                    raise RuntimeError("return tap: target interpreted %d times" % tap.seen)
                full = {"case_id": case["case_id"], "file": str(path), "w": w, "result": res,
                        "ret": M.flat_return(s, tap.value, fr),
                        "tops": {n.uid: {"in": (M.env_tops(n, n.in_variables) if n.in_variables is not None else None),
                                         "out": M.env_tops(n, n.variables)} for n in fr.graph.nodes() if n.variables}}
                with gzip.open(pathlib.Path(out) / "full" / M.out_name(case["case_id"], w), "wt", encoding="utf-8") as g:
                    json.dump(full, g, ensure_ascii=False)
        row["status"] = "ok"
    except Exception as e:                            # noqa: BLE001 — 함수 하나의 실패는 그 행에 남긴다
        row.update(status="error", error_type=type(e).__name__, error=str(e)[:400], laps=laps)
    print("ROW " + json.dumps(row, ensure_ascii=False), flush=True)


def _spawn(mode, path, w, out, timeout):
    t0 = time.perf_counter()
    cmd = [sys.executable, str(pathlib.Path(__file__).resolve()), "_worker", mode, str(path), str(w), str(out)]
    try:
        p = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired:
        return {"file": str(path), "w": w, "mode": mode, "status": "timeout", "limit_s": timeout}
    wall = time.perf_counter() - t0
    line = next((x[4:] for x in p.stdout.decode("utf-8", "replace").splitlines() if x.startswith("ROW ")), None)
    if line is None:
        return {"file": str(path), "w": w, "mode": mode, "status": "worker_fail", "rc": p.returncode,
                "stderr": p.stderr.decode("utf-8", "replace")[-400:]}
    return {**json.loads(line), "process_s": round(wall, 6)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("record", "count", "time", "selfcheck"))
    ap.add_argument("cases", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--widths")
    ap.add_argument("--defs")
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    (out / "full").mkdir(parents=True, exist_ok=True)
    rp = out / "rows.jsonl"
    if rp.exists() and not a.resume:
        sys.exit("이미 있다: %s (--resume 으로 잇거나 새 폴더를 준다)" % rp)
    done = {(r["file"], r["w"], r["mode"], r.get("rep")) for r in map(json.loads, open(rp, encoding="utf-8"))} if rp.exists() else set()
    only = set(pathlib.Path(a.defs).read_text(encoding="utf-8").split("\n")) if a.defs else None
    bad = 0
    with open(rp, "a", encoding="utf-8") as log:
        for p in M.case_files(a.cases):
            case = M.load_case(p)
            if only is not None and case["definition_id"] not in only:
                continue
            for w in ([int(x) for x in a.widths.split(",")] if a.widths else M.widths_of(case)):
                if w not in M.widths_of(case):
                    continue
                if a.mode == "selfcheck":
                    jobs = [("plain", None), ("record", None), ("count", None)]
                else:
                    jobs = [(a.mode, r) for r in (range(a.reps + 1) if a.mode == "time" else [None])]   # rep 0 = 준비 회
                rows = []
                for mode, rep in jobs:
                    if (str(p), w, mode, rep) in done:
                        continue
                    r = _spawn(mode, p, w, out, a.timeout or HARD_LIMIT[mode])
                    r["rep"] = rep
                    rows.append(r)
                    log.write(json.dumps(r, ensure_ascii=False) + "\n")
                    log.flush()
                if a.mode == "selfcheck" and len(rows) == 3:
                    sig = {(r["status"], r.get("canon"), r.get("error_type")) for r in rows}
                    bad += len(sig) != 1
                    print("%s w%d %s" % (case["case_id"], w, "same" if len(sig) == 1 else "DIFF %s" % sorted(map(str, sig))), flush=True)
    if a.mode == "selfcheck":
        print("selfcheck:", "ALL SAME" if not bad else "DIFF %d" % bad)
        sys.exit(bool(bad))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "_worker":
        _worker(sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        main()
