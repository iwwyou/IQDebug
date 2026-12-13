"""d2-b.3(cases_b) 대 d2-b.4(재생성) 함수별 비교 (I-68). 사용: compare_b3_b4.py <d2-b.3 폴더> <d2-b.4 폴더>
바뀐 것만 찍는다: completeness·unsupported 사유·yul_static(엔진·AST)·입력 칸 집합·값·빈칸 사유·규칙 A 인덱스 변수·engine_check."""
import collections, glob, json, os, sys

A, B = sys.argv[1], sys.argv[2]


def cases(d):
    out = {}
    for f in glob.glob(os.path.join(d, "*", "*.json")):
        c = json.load(open(f, encoding="utf-8"))
        out[c["definition_id"]] = c
    return out


def rows(d):
    return {json.loads(l)["definition_id"]: json.loads(l) for l in open(os.path.join(d, "_validate", "rows.jsonl"), encoding="utf-8")}


ca, cb, ra, rb = cases(A), cases(B), rows(A), rows(B)
fn = lambda c: "%s.%s" % (c["contract"], c["function"])
sa = json.load(open(os.path.join(A, "manifest.json"), encoding="utf-8"))["summary"]
sb = json.load(open(os.path.join(B, "manifest.json"), encoding="utf-8"))["summary"]
for k in ("generator", "stage", "cases", "invalid_cases", "completeness", "unsupported_reason", "unsupported_yul_detail", "engine_check",
          "unfilled_by", "generation_cap_cases", "functions_without_case", "evaluate_time_s"):
    if sa.get(k) != sb.get(k):
        print("요약 %s: %s → %s" % (k, json.dumps(sa.get(k), ensure_ascii=False), json.dumps(sb.get(k), ensure_ascii=False)))
print("케이스 수 %d → %d, 함수 행 %d → %d" % (len(ca), len(cb), len(ra), len(rb)))
changed = collections.Counter()
for d in sorted(set(ca) | set(cb), key=lambda d: fn(cb.get(d) or ca.get(d))):
    x, y = ca.get(d), cb.get(d)
    if x is None or y is None:
        print("  케이스 있음/없음 변화:", d, x is not None, y is not None)
        continue
    out = []
    if x["completeness"] != y["completeness"] or x.get("unsupported_reason") != y.get("unsupported_reason") \
            or x.get("unsupported_detail") != y.get("unsupported_detail"):
        out.append("completeness %s/%s/%s → %s/%s/%s" % (x["completeness"], x.get("unsupported_reason"), x.get("unsupported_detail"),
                                                       y["completeness"], y.get("unsupported_reason"), y.get("unsupported_detail")))
        changed["completeness"] += 1
    if (x.get("engine_check") or {}).get("status") != (y.get("engine_check") or {}).get("status"):
        out.append("engine_check %s → %s" % (x.get("engine_check"), y.get("engine_check")))
        changed["engine_check"] += 1
    ka, kb = set(x["iqdebug"]), set(y["iqdebug"])
    if ka != kb:
        out.append("입력 칸 −%s +%s" % (sorted(ka - kb), sorted(kb - ka)))
        changed["slots"] += 1
    vd = sorted(k for k in ka & kb if x["iqdebug"][k] != y["iqdebug"][k])
    if vd:
        out.append("값 변화 %d 칸 %s" % (len(vd), vd[:5]))
        changed["values"] += 1
    ua = sorted((u.get("code"), u.get("slot")) for u in x.get("unfilled") or [])
    ub = sorted((u.get("code"), u.get("slot")) for u in y.get("unfilled") or [])
    if ua != ub:
        out.append("빈칸 −%s +%s" % (sorted(set(ua) - set(ub)), sorted(set(ub) - set(ua))))
        changed["unfilled"] += 1
    if (x.get("rule_a") or {}) != (y.get("rule_a") or {}):
        out.append("규칙 A %s → %s" % (x.get("rule_a"), y.get("rule_a")))
        changed["rule_a"] += 1
    ya, yb = (ra.get(d) or {}).get("yul_static") or {}, (rb.get(d) or {}).get("yul_static") or {}
    fa = (sorted({(i["fn"], i["kind"]) for i in ya.get("engine") or []}), sorted({(i["fn"], i["kind"]) for i in ya.get("ast") or []}))
    fb = (sorted({(i["fn"], i["kind"]) for i in yb.get("engine") or []}), sorted({(i["fn"], i["kind"]) for i in yb.get("ast") or []}))
    if fa != fb:
        out.append("yul engine −%s +%s | ast −%s +%s | ast_only %s engine_only %s" % (
            sorted(set(fa[0]) - set(fb[0])), sorted(set(fb[0]) - set(fa[0])), sorted(set(fa[1]) - set(fb[1])), sorted(set(fb[1]) - set(fa[1])),
            yb.get("ast_only_fns"), yb.get("engine_only_fns")))
        changed["yul"] += 1
    if out:
        print("== %s" % fn(y))
        for o in out:
            print("   " + o)
print("\n바뀐 항목 수(함수):", dict(changed))
print("ast_only·engine_only 가 남은 함수:", [(fn(cb[d]), (r.get("yul_static") or {}).get("ast_only_fns"), (r.get("yul_static") or {}).get("engine_only_fns"))
                                    for d, r in rb.items() if d in cb and ((r.get("yul_static") or {}).get("ast_only_fns") or (r.get("yul_static") or {}).get("engine_only_fns"))])
