"""tv2(하네스 case_v2 9040f2f4d13e) 대 tv2_hfix4(B-2026-12-14-31 고친 하네스) 함수별 비교. 같은 cases_tuning_v2, --no-perturb.
기대: NFTPermit.permit 만 H4_observe → H2 cg2_receiver_has_code, 나머지 149 는 H 상태·exit 꼴·path_sig·depth·n_steps 같음.
사용: python compare_tv2_hfix4.py <출력 json>"""
import hashlib, json, os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness", "results", "exec"))
load = lambda n: {json.loads(l)["case_id"]: json.loads(l) for l in open(os.path.join(R, n + ".jsonl"), encoding="utf-8")}
a, b = load("tv2"), load("tv2_hfix4")
assert set(a) == set(b), (len(a), len(b))
def key(r):
    H = r.get("H") or {}
    bad = [(k, v.get("reason")) for k, v in sorted(H.items()) if not v.get("ok")]
    e = r.get("exit") or {}
    return {"H_bad": bad, "exit": {k: e.get(k) for k in ("kind", "panic_code", "error_string", "cause", "return_data")},
            "path_sig": r.get("path_sig"), "depth": r.get("depth"), "n_steps": r.get("n_steps")}
diff = {}
for cid in sorted(a):
    ka, kb = key(a[cid]), key(b[cid])
    if ka != kb:
        diff[cid] = {"tv2": ka, "tv2_hfix4": kb, "H2_detail": (b[cid].get("H") or {}).get("H2_materialize")}
sha = lambda n: hashlib.sha256(open(os.path.join(R, n), "rb").read()).hexdigest()[:12]
out = {"tv2": sha("tv2.jsonl"), "tv2_hfix4": sha("tv2_hfix4.jsonl"), "n": len(a), "n_same": len(a) - len(diff), "diff": diff}
json.dump(out, open(sys.argv[1], "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print(json.dumps({k: out[k] for k in ("tv2", "tv2_hfix4", "n", "n_same")}), [c.split("::")[1][:60] for c in diff])
