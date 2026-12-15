"""msg.sender / tx.origin: per bundle, cases whose iqdebug gives them, and unfilled rows naming them. Engine-free."""
import json, os, sys, glob, collections
B = {
 "pilot_b16": "evaluation/reviews/runlogs/I-2026-12-14-144/cases_pilot_b16",
 "t1b_b16": "evaluation/reviews/runlogs/I-2026-12-14-144/cases_t1b_b16",
 "tuning_v4_b14": "evaluation/baselines/tuning/cases_tuning_v4_b14",
 "tuning_v4": "evaluation/baselines/tuning/cases_tuning_v4",
}
G = ("msg.sender", "tx.origin")
out = {}
for name, d in B.items():
    c = collections.Counter(); ids = collections.Counter(); odd = []
    for f in sorted(glob.glob(os.path.join(d, "*", "*.json"))):
        if os.path.basename(f) == "manifest.json":
            continue
        x = json.load(open(f, encoding="utf-8"))
        if "iqdebug" not in x:
            continue
        c["cases"] += 1
        iq = x.get("iqdebug") or {}
        comp = x.get("completeness")
        c["comp:" + str(comp)] += 1
        for g in G:
            if g in iq:
                c[g + ":given"] += 1
                v = iq[g]
                ids[(g, type(v.get("id")).__name__, v.get("t"))] += 1
            un = [u for u in (x.get("unfilled") or []) if g in json.dumps(u, ensure_ascii=False)]
            if un:
                c[g + ":unfilled_rows"] += 1
                odd.append((g, os.path.relpath(f, d), [u.get("code") for u in un]))
        if "msg.sender" in iq and "tx.origin" in iq and iq["msg.sender"] != iq["tx.origin"]:
            c["sender!=origin"] += 1
        if x.get("sender") is None:
            c["no_sender_field"] += 1
    out[name] = {"counts": dict(sorted(c.items())), "id_types": {"|".join(map(str, k)): v for k, v in ids.items()},
                 "unfilled_naming": odd}
json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
