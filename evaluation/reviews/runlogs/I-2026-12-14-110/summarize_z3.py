"""(LOG_impl I-110 — I-106 판 복사, 새 = cases_b11·옛 = cases_b10) cases_b11 요약 — z3 status 분포·바뀐 칸·부드러운 제약·번역 못 한 사유, b9 대비 값 차이, z3 끈 판(noz3)이 b9 와 값이 같은지, 생성 시간."""
import json, os, sys, collections, hashlib
D = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(D, *[".."] * 4))
def load(d):
    m = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    out = {}
    for cid, rel in m["cases"].items():
        c = json.load(open(os.path.join(d, rel), encoding="utf-8"))
        out[c["definition_id"]] = c
    return m, out
def sha(d):
    return hashlib.sha256(open(os.path.join(d, "manifest.json"), "rb").read()).hexdigest()[:12]
b10d, b9d, nzd = os.path.join(REPO, "evaluation/Dataset/cases_b11"), os.path.join(REPO, "evaluation/Dataset/cases_b10"), os.path.join(REPO, "evaluation/reviews/runlogs/I-2026-12-13-106/cases_b10_noz3")
m10, B10 = load(b10d); m9, B9 = load(b9d); mn, NZ = load(nzd)
c, why = collections.Counter(), collections.Counter()
rows = []
for d, x in sorted(B10.items()):
    z = (x.get("base_point") or {}).get("z3") or {}
    c["status_" + str(z.get("status"))] += 1
    c["soft_total"] += z.get("soft_total", 0); c["soft_sat"] += z.get("soft_sat", 0)
    c["changed_slots"] += len(z.get("changed") or []); c["fn_changed"] += bool(z.get("changed"))
    c["unsat"] += len(z.get("unsat") or []); c["untranslated"] += len(z.get("untranslated") or [])
    c["arith_total"] += (z.get("arith") or {}).get("total", 0)
    c["critB_z3_changed"] += len(((x.get("range") or {}).get("criterion_b") or {}).get("z3_changed") or [])
    c["critB_violations"] += len(((x.get("range") or {}).get("criterion_b") or {}).get("violations") or [])
    c["engine_" + str((x.get("engine_check") or {}).get("status"))] += 1
    c["completeness_" + str(x.get("completeness"))] += 1
    for u in z.get("untranslated") or []:
        for y in u["why"]:
            why[y.split(":")[0]] += 1
    a, b = (B9.get(d) or {}).get("iqdebug") or {}, x.get("iqdebug") or {}
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    c["fn_value_diff_vs_b9"] += bool(diff); c["keys_value_diff_vs_b9"] += len(diff)
    rows.append({"definition_id": d, "status": z.get("status"), "soft": [z.get("soft_sat"), z.get("soft_total")],
                 "changed": z.get("changed"), "unsat": z.get("unsat"), "diff_vs_b9": diff,
                 "engine": (x.get("engine_check") or {}).get("status"), "completeness": x.get("completeness")})
nz_same = sum(1 for d in B9 if (NZ.get(d) or {}).get("iqdebug") == B9[d].get("iqdebug"))
def times(m):
    fs = m.get("functions") or m.get("rows") or []
    return fs
res = {"cases_b10": {"manifest_sha256_12": sha(b10d), "generator": m10["summary"].get("generator"), "same_function_set_as_b9": set(B10) == set(B9)},
       "cases_b9": {"manifest_sha256_12": sha(b9d), "generator": m9["summary"].get("generator")},
       "noz3": {"manifest_sha256_12": sha(nzd), "iqdebug_same_as_b9": nz_same, "of": len(B9)},
       "counts": dict(sorted(c.items())), "untranslated_why": dict(why.most_common()),
       "summary_b10": {k: v for k, v in m10["summary"].items() if k in ("completeness", "engine_check", "time_s", "elapsed_s", "function_time_s")},
       "summary_noz3": {k: v for k, v in mn["summary"].items() if k in ("time_s", "elapsed_s", "function_time_s")},
       "rows": rows}
json.dump(res, open(os.path.join(D, "summary_z3.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "rows"}, ensure_ascii=False))
