"""d2-b.3 집계 (LOG_impl I-64 검증 요청 항목 2–6). 사용: b3_stats.py <d2-b.2 폴더> <d2-b.3 폴더>"""
import collections, glob, json, os, sys
B2, B3 = sys.argv[1], sys.argv[2]
C = collections.Counter

def load(d):
    out = {}
    for f in glob.glob(os.path.join(d, "*", "*.json")):
        c = json.load(open(f, encoding="utf-8"))
        out[c["definition_id"]] = c
    return out

b2, b3 = load(B2), load(B3)
fn = lambda c: "%s.%s" % (c["contract"], c["function"] if isinstance(c["function"], str) else c["function"].get("name"))
print("cases b2 %d b3 %d" % (len(b2), len(b3)))
m = json.load(open(os.path.join(B3, "manifest.json"), encoding="utf-8"))["summary"]
for k in ("generator", "generated", "functions", "stage", "cases", "invalid_cases", "completeness", "unsupported_reason",
          "unsupported_yul_detail", "engine_check", "unfilled_by"):
    print("%s: %s" % (k, json.dumps(m.get(k), ensure_ascii=False)))
print("\n[2] 빈칸 사유(code) 분포 — 케이스 수 / 행 수(write_only 제외·포함)")
rows3 = C(u.get("code") for c in b3.values() for u in c.get("unfilled") or [])
cases3 = C(code for c in b3.values() for code in {u.get("code") for u in c.get("unfilled") or []})
rows2 = C(u.get("code") for c in b2.values() for u in c.get("unfilled") or [])
for code in sorted(set(rows3) | set(rows2), key=str):
    print("  %-28s rows b2 %3d → b3 %3d · b3 cases %d" % (code, rows2[code], rows3[code], cases3[code]))
print("  write_only rows:", sum(1 for c in b3.values() for u in c.get("unfilled") or [] if u.get("write_only")))
print("\n[2] 케이스별 변화(completeness·새 사유)")
for d in sorted(b3, key=lambda d: fn(b3[d])):
    c3, c2 = b3[d], b2.get(d)
    if c2 is None:
        print("  NEW", fn(c3)); continue
    s3, s2 = {u.get("code") for u in c3.get("unfilled") or []}, {u.get("code") for u in c2.get("unfilled") or []}
    comp = (c2["completeness"], c3["completeness"])
    if s3 != s2 or comp[0] != comp[1] or c2.get("unsupported_reason") != c3.get("unsupported_reason"):
        print("  %s: %s→%s (%s→%s) +%s -%s" % (fn(c3), comp[0], comp[1], c2.get("unsupported_reason"), c3.get("unsupported_reason"),
                                            sorted(s3 - s2, key=str), sorted(s2 - s3, key=str)))
        for u in c3.get("unfilled") or []:
            if u.get("code") in s3 - s2 or u.get("write_only"):
                print("      %s %s%s" % (u.get("code"), u["slot"], " (write_only)" if u.get("write_only") else ""))
print("\n[3] Yul 정적 판정 — 엔진·AST 대조(함수 행)")
rows = [json.loads(l) for l in open(os.path.join(B3, "_validate", "rows.jsonl"), encoding="utf-8")]
for r in rows:
    y = r.get("yul_static")
    if y and (y.get("engine") or y.get("ast")):
        e = sorted({(x["fn"], x["kind"], x["what"]) for x in y["engine"]})
        a = sorted({(x["fn"], x["kind"], x["what"]) for x in y["ast"]})
        print("  %s.%s engine_fns %s ast_fns %s" % (r["contract"], r["name"], sorted({x[0] for x in e}), sorted({x[0] for x in a})))
        print("      ast_only_fns %s engine_only_fns %s" % (y["ast_only_fns"], y["engine_only_fns"]))
        print("      engine kinds %s" % dict(C(x[1] for x in e)))
        print("      ast kinds %s" % dict(C(x[1] for x in a)))
print("  static-yul unsupported cases:", sorted(fn(c) for c in b3.values() if str(c.get("unsupported_detail", "")).startswith("static:")))
print("\n[4] getter 펼치기 — 펼친 원자에서 온 기준점(centers.getter)과 iqdebug 변화")
for d in sorted(b3, key=lambda d: fn(b3[d])):
    c3, c2 = b3[d], b2.get(d) or {}
    g = {k: v for k, v in c3["base_point"]["centers"].items() if v.get("getter")}
    if g:
        ch = sorted(k for k in set(c3["iqdebug"]) | set(c2.get("iqdebug") or {}) if (c2.get("iqdebug") or {}).get(k) != c3["iqdebug"].get(k))
        print("  %s getter centers %s" % (fn(c3), sorted(g)))
        print("      iqdebug changed %s" % ch[:12])
print("\n[4b] ⑶ 입구 실패 7 후보")
for name in ("AOC_BEP", "ComptrollerG7", "AccessControl", "ERC721", "DSM", "GovernorAlpha"):
    for c in b3.values():
        if c["contract"] == name:
            g = sorted(k for k, v in c["base_point"]["centers"].items() if v.get("getter"))
            print("  %s getter_centers %s sender %s" % (fn(c), g, c.get("sender")))
print("\n[5] FeeRegistry·Staking.unstake·propose 길이")
for c in sorted(b3.values(), key=fn):
    if c["contract"] in ("FeeRegistry", "Staking") or c["contract"].startswith("Governor"):
        c2 = b2.get(c["definition_id"]) or {}
        print("  %s sender %s→%s array_len %s" % (fn(c), c2.get("sender"), c.get("sender"), c["base_point"].get("array_len")))
        for arr in sorted({k.split("[")[0] for k in c["iqdebug"] if "[" in k}):
            n3 = len({k.split("]")[0] for k in c["iqdebug"] if k.startswith(arr + "[")})
            n2 = len({k.split("]")[0] for k in (c2.get("iqdebug") or {}) if k.startswith(arr + "[")})
            if n2 != n3 or arr in (c["base_point"].get("array_len") or {}):
                print("      %s elements %d→%d" % (arr, n2, n3))
        if c["contract"] == "FeeRegistry":
            print("      msg.sender %s  addresses[sender] %s" % (c["iqdebug"].get("msg.sender"), (c.get("addresses") or {}).get(c.get("sender"))))
        um = [u for u in c["base_point"].get("unmatched") or [] if isinstance(u, dict) and u.get("why", "").startswith("length")]
        if um:
            print("      length unmatched %s" % um)
print("\n[6] context address(this).balance")
for c in sorted(b3.values(), key=fn):
    if "address(this).balance" in (c.get("context") or {}):
        print("  %s balance %s value %s" % (fn(c), c["context"]["address(this).balance"], c.get("value")))
print("  value_transfer_balance cases:", sorted(fn(c) for c in b3.values() if any(u.get("code") == "value_transfer_balance" for u in c.get("unfilled") or [])))
