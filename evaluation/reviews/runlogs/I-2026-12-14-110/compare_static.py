"""(I-110) 정적 z3 집계 옛(d2-b.10, I-106 z3_scope.json)·새(d2-b.11, 이 runlog z3_scope.json) 함수별 차이 — status·바뀐 칸(out).
I-108 이 찾은 필드 별칭 시점 결함 함수(arith_why.json rows 의 late_alias)가 어떻게 바뀌었는지 따로."""
import json, pathlib, collections
D = pathlib.Path(__file__).resolve().parent
old = {r["definition_id"]: r for r in json.loads((D.parent / "I-2026-12-13-106" / "z3_scope.json").read_text(encoding="utf-8"))["rows"]}
new = {r["definition_id"]: r for r in json.loads((D / "z3_scope.json").read_text(encoding="utf-8"))["rows"]}
aw = json.loads((D.parent / "I-2026-12-13-108" / "arith_why.json").read_text(encoding="utf-8"))["rows"]
late = {r["definition_id"] for r in aw if r["late_alias_checks"] or any(a["late_alias"] for a in r["atoms"])}
trans = collections.Counter()
diff_rows = []
for d in sorted(new):
    o, n = old.get(d) or {}, new[d]
    so, sn = o.get("status"), n.get("status")
    trans["%s→%s" % (so, sn)] += 1
    if o.get("out") != n.get("out") or so != sn or o.get("soft_total") != n.get("soft_total"):
        diff_rows.append({"definition_id": d, "status": [so, sn], "soft_total": [o.get("soft_total"), n.get("soft_total")],
                          "soft_sat": [o.get("soft_sat"), n.get("soft_sat")], "out_old": o.get("out"), "out_new": n.get("out"),
                          "late_alias_fn": d in late})
def summ(rows):
    c = collections.Counter()
    for r in rows:
        c["functions"] += 1
        c["status_changed"] += r["status"][0] != r["status"][1]
        c["values_changed"] += r["out_old"] != r["out_new"]
        c["soft_total_up"] += (r["soft_total"][1] or 0) > (r["soft_total"][0] or 0)
        c["soft_total_down"] += (r["soft_total"][1] or 0) < (r["soft_total"][0] or 0)
    return dict(c)
late_rows = [r for r in diff_rows if r["late_alias_fn"]]
out = {"functions": len(new), "status_transitions": {k: v for k, v in sorted(trans.items()) if v},
       "differ": summ(diff_rows), "late_alias_functions": len(late), "late_alias_differ": summ(late_rows),
       "late_alias_unchanged": len(late) - len(late_rows), "rows": diff_rows}
(D / "static_diff.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))
