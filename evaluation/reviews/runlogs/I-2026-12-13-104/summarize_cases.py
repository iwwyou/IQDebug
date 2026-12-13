"""(LOG_impl I-104) 케이스 폴더 요약 — d2-b.9 규칙 셋의 효과(배열 index·문맥 전역·enum)와 상태. 비교 폴더를 주면 칸 값 차이도 센다.
사용: summarize_cases.py <새 폴더> [<옛 폴더>]"""
import json, os, sys, glob, collections, hashlib
new = sys.argv[1]; old = sys.argv[2] if len(sys.argv) > 2 else None
def load(d):
    m = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    out = {}
    for cid, rel in m["cases"].items():
        c = json.load(open(os.path.join(d, rel), encoding="utf-8"))
        out[c["definition_id"]] = c
    return m, out
mn, N = load(new)
c = collections.Counter()
rows = []
for d, x in sorted(N.items()):
    bp = x.get("base_point") or {}
    c["cases"] += 1
    c["engine_" + str((x.get("engine_check") or {}).get("status"))] += 1
    c["completeness_" + str(x.get("completeness"))] += 1
    ai = bp.get("array_index") or []; ec = bp.get("enum_cast") or []
    ctxc = [k for k, v in (bp.get("centers") or {}).items() if v.get("context_const")]
    conf = collections.Counter(y.get("why", "kept_vs_wanted") for y in bp.get("conflicts") or [])
    for y in ai:
        c["ai_rows"] += 1; c["ai_src_" + y["source"]] += 1
        c["ai_changed"] += y.get("before_rule") != y["value"]
    for y in ec:
        c["ec_rows"] += 1; c["ec_src_" + y["source"]] += 1
        c["ec_changed"] += y.get("before_rule") != y["value"]
    c["fn_ai"] += bool(ai); c["fn_ec"] += bool(ec); c["fn_ctx"] += bool(ctxc); c["ctx_centers"] += len(ctxc)
    c["fn_context_expr"] += bool((bp.get("unmatched_why") or {}).get("context_expr"))
    for k, v in conf.items():
        c["conflict_" + k] += v
    crit = (x.get("range") or {}).get("criterion_b") or {}
    c["critB_checked"] += crit.get("checked", 0); c["critB_violations"] += len(crit.get("violations") or [])
    rows.append({"definition_id": d, "engine": (x.get("engine_check") or {}).get("status"), "completeness": x.get("completeness"),
                 "array_index": ai, "enum_cast": ec, "context_const": ctxc, "conflicts": [y for y in bp.get("conflicts") or [] if y.get("why") in ("array_index_out_of_range", "enum_cast_out_of_range", "unsatisfiable")]})
res = {"folder": new, "manifest_sha256_12": hashlib.sha256(open(os.path.join(new, "manifest.json"), "rb").read()).hexdigest()[:12],
       "generator": mn["summary"].get("generator"), "counts": dict(sorted(c.items()))}
if old:
    mo, O = load(old)
    res["old"] = {"folder": old, "generator": mo["summary"].get("generator"), "same_function_set": set(O) == set(N)}
    dv = collections.Counter(); ch = []
    for d in sorted(set(O) & set(N)):
        a, b = O[d].get("iqdebug") or {}, N[d].get("iqdebug") or {}
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        if diff:
            dv["functions_with_value_diff"] += 1; dv["keys_diff"] += len(diff)
            ch.append({"definition_id": d, "keys": diff})
    res["value_diff"] = dict(dv); res["value_diff_rows"] = ch
res["rows"] = rows
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "summary_" + os.path.basename(os.path.normpath(new)) + ".json")
json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("rows", "value_diff_rows")}, ensure_ascii=False))
