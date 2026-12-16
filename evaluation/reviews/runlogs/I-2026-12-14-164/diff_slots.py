"""(LOG_impl I-164) slots_before.json ↔ slots_after.json 칸·규칙 A·감사 차이 → slots_diff.json"""
import json, pathlib, collections
D = pathlib.Path(__file__).resolve().parent
b = json.loads((D / "slots_before.json").read_text(encoding="utf-8")); a = json.loads((D / "slots_after.json").read_text(encoding="utf-8"))
out, cnt = {}, collections.Counter()
for k in sorted(set(b) | set(a)):
    x, y = b.get(k, {}), a.get(k, {})
    d = {"tags": y.get("tags") or x.get("tags")}
    if x.get("error") or y.get("error"):
        d["error"] = [x.get("error"), y.get("error")]
    for f in ("slots", "unknown", "audit_dropped"):
        p, q = set(x.get(f) or []), set(y.get(f) or [])
        if p != q:
            d[f] = {"-": sorted(p - q), "+": sorted(q - p)}
    if (x.get("rule_a") or {}) != (y.get("rule_a") or {}):
        d["rule_a"] = [x.get("rule_a"), y.get("rule_a")]
    changed = len(d) > 1
    for t in d["tags"]:
        cnt["%s:%s" % (t, "changed" if changed else "same")] += 1
    out[k] = d
(D / "slots_diff.json").write_text(json.dumps({"counts": dict(sorted(cnt.items())), "functions": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(dict(sorted(cnt.items())), ensure_ascii=False))
for k, d in out.items():
    if len(d) > 1:
        print(k.split("|")[-2], k.split("|")[-1], d["tags"], {f: v for f, v in d.items() if f != "tags"})
