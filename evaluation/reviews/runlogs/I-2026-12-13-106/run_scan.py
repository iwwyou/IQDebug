"""(LOG_impl I-106) 정적 집계 구동 — 타깃 SIZE 개 묶음을 하위 프로세스로 직렬로(정순 다음 역순), 묶음마다 끝나면 메모리가 풀린다.
묶음별 parts/*.json 을 합쳐 z3_scope.json(정순)·z3_scope_rev.json(역순)과 둘의 함수별 일치 여부를 쓴다."""
import json, pathlib, subprocess, sys, collections, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
sys.path[:0] = [str(D.parents[3] / "evaluation" / "Dataset")]
import z3_ast as ZA
log = open(D / "run_scan.log", "a", encoding="utf-8")
for order in ("fwd", "rev"):
    for i in range((N_TARGETS + SIZE - 1) // SIZE):
        t0 = time.time()
        p = subprocess.run([sys.executable, str(D / "scan_z3_scope.py"), order, str(i), str(SIZE)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        log.write("%s %s rc=%d %.0fs %s %s\n" % (order, i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
        log.flush()
        if p.returncode != 0:
            sys.exit("chunk failed: %s %s" % (order, i))


def merge(order):
    rows, mems = [], []
    for fp in sorted((D / "parts").glob("%s_*.json" % order)):
        d = json.loads(fp.read_text(encoding="utf-8"))
        rows += d["rows"]
        mems.append({"idx": d["idx"], **d["mem_mb"], "top_ws_jumps_mb": d["top_ws_jumps_mb"]})
    st, ur, why, c = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    calls = sorted(r.get("calls", 0) for r in rows)
    for r in rows:
        st[r["status"]] += 1
        if r["status"] == "unknown":
            ur[r.get("reason")] += 1
        if r["status"] == "no_walk":
            continue
        c["soft_total"] += r["soft_total"]; c["fn_with_soft"] += bool(r["soft_total"]); c["fn_changed_approx"] += bool(r["changed_approx"])
        c["slots_changed_approx"] += r["changed_approx"]; c["unsat"] += r["unsat"]
        for k in ("total", "unresolved", "signed"):
            c["arith_" + k] += r["arith"][k]
        c["untranslated"] += len(r["untranslated_why"]); c["fn_soft_capped"] += bool(r.get("soft_capped"))
        c["fn_unimplemented_call"] += bool(r["unimplemented_call"])
        for y in r["untranslated_why"]:
            why[y] += 1
    q = lambda p: calls[min(len(calls) - 1, int(p * len(calls)))] if calls else None
    out = {"functions": len(rows), "rlimit_per_call": ZA.RLIMIT, "calls_max": ZA.CALLS_MAX, "memory_max_mb": ZA.MEMORY_MAX_MB,
           "status": dict(st), "unknown_reason": dict(ur), "calls": {"p50": q(.5), "p90": q(.9), "p99": q(.99), "max": calls[-1] if calls else None},
           "counts": dict(c), "untranslated_why": dict(why.most_common()), "process_mem_mb": mems,
           "unknown_rows": [r for r in rows if r["status"] == "unknown"], "rows": rows}
    (D / ("z3_scope%s.json" % ("" if order == "fwd" else "_rev"))).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


a, b = merge("fwd"), merge("rev")
key = lambda r: {k: v for k, v in r.items()}
ra, rb = {r["definition_id"]: r for r in a["rows"]}, {r["definition_id"]: r for r in b["rows"]}
diff = [d for d in ra if ra[d] != rb.get(d)]
res = {"fwd_rev_rows": [len(ra), len(rb)], "fwd_rev_differ": len(diff), "differ_ids": diff[:20]}
(D / "z3_scope_order_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in a.items() if k not in ("rows", "process_mem_mb")}, ensure_ascii=False))
print("peak MB per chunk (fwd):", [m["peak"] for m in a["process_mem_mb"]], "(rev):", [m["peak"] for m in b["process_mem_mb"]])
print(json.dumps(res, ensure_ascii=False))
