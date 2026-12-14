"""B-2026-12-14-42/46: h7 실행의 CG2 실행 중 행(round·묶인 수신자·not_called)과 H 실패 사유별 건수(경보·call_trace_mismatch·
cg2_callsite_unresolved 포함, detail 함께). 사용: python rt_report_h7.py <출력 json>"""
import collections, hashlib, json, os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness", "results", "exec"))
WATCH = ("cg2_receiver_precompile", "cg2_receiver_mismatch", "cg2_callsite_unresolved", "call_trace_mismatch")
out = {}
for run in ("t1b_b13_h7", "tv2_h7", "tv3_h7"):
    p = os.path.join(R, run + ".jsonl")
    rows = [json.loads(l) for l in open(p, encoding="utf-8")]
    reasons = collections.Counter(); watch = []; rt = []
    for r in rows:
        for st, v in (r.get("H") or {}).items():
            if not v.get("ok"):
                reasons[f"{st}:{v.get('reason')}"] += 1
                if v.get("reason") in WATCH:
                    watch.append({"case_id": r["case_id"], "stage": st, "reason": v.get("reason"), "detail": v.get("detail")})
        m = r.get("materialize") or {}
        if m.get("cg2_runtime_resolved") or m.get("cg2_not_called"):
            rt.append({"case_id": r["case_id"], "resolved": m.get("cg2_runtime_resolved"), "not_called": m.get("cg2_not_called"),
                       "mock_rounds": m.get("mock_rounds"), "exit": (r.get("exit") or {}).get("kind")})
    out[run] = {"jsonl_sha256_12": hashlib.sha256(open(p, "rb").read()).hexdigest()[:12], "n": len(rows),
                "h_fail_reasons": dict(sorted(reasons.items())), "watch": watch, "runtime_rows": rt}
    print(run, out[run]["jsonl_sha256_12"], dict(sorted(reasons.items())), "watch", len(watch), "fn_with_runtime_rows", len(rt))
    for w in watch: print("   WATCH", w["case_id"].split("::")[1][:60], w["reason"], json.dumps(w["detail"], ensure_ascii=False)[:300])
    for x in rt:
        print("   RT", x["case_id"].split("::")[1][:55], [(y["slot"][:35], y["receiver"][-6:], y.get("round")) for y in x["resolved"] or []], "nc", x["not_called"], "rounds", x["mock_rounds"])
json.dump(out, open(sys.argv[1], "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
