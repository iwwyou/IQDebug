"""(LOG_impl I-168) scan_paths.py 를 타깃 40 개씩 하위 프로세스로 직렬 실행하고 합친다. 개수는 paths_static.json, 함수별 행은 paths_rows.json."""
import json, pathlib, statistics as S, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
for i in range((415 + 39) // 40):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_paths.py"), str(i), "40"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL)
    if p.returncode:
        sys.exit("chunk %d failed: %s" % (i, p.stderr[-800:]))
    print(p.stdout.strip(), "%.0fs" % (time.time() - t0), flush=True)
rows = [r for fp in sorted((D / "parts").glob("p_*.json")) for r in json.loads(fp.read_text(encoding="utf-8"))]
ok = [r for r in rows if "error" not in r]
n = lambda g: sum(1 for r in ok if g(r))
call = [r for r in ok if r["paths"]]
ratio = sorted(r["paths"] / r["keys"] for r in call)
cl = [r for r in ok if r["clash"]]
out = {"functions": len(rows), "errors": len(rows) - len(ok), "with_internal_call": len(call), "depth2plus": n(lambda r: r["depth"] >= 2),
       "clash_functions": len(cl), "clash_fail_functions": n(lambda r: r["clash_fail"]), "same_callee_twice": n(lambda r: r["same_fn2"]),
       "loop_callee_twice": n(lambda r: r["loop2"]), "overloaded_callee": n(lambda r: r["over"]), "callee_with_modifier": n(lambda r: r["mod"]),
       "capped": n(lambda r: r["capped"]), "sum_keys": sum(r["keys"] for r in ok), "sum_paths": sum(r["paths"] for r in ok),
       "ratio_all": {"median": S.median(ratio), "p90": ratio[int(.9 * len(ratio))], "p99": ratio[int(.99 * len(ratio))], "max": ratio[-1]},
       "clash_paths": {"median": S.median(r["paths"] for r in cl), "max": max(r["paths"] for r in cl)} if cl else None,
       "paths_over": {str(k): n(lambda r, k=k: r["paths"] > k) for k in (50, 100, 500, 1000)},
       "max_depth": max(r["depth"] for r in ok)}
(D / "paths_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "paths_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
