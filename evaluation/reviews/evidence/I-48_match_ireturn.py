import collections, glob, json, os, sys
ROOT = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug"
DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import gen_cases as G, ast_conds as AC, f0_measure as F, make_cases as MC
man_all = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
defs = {l.strip() for l in open(os.path.join(DS, "pilot_defs.txt"), encoding="utf-8") if l.strip()}
cases = {}
for p in glob.glob(os.path.join(DS, "cases_v2", "**", "*__C0.json"), recursive=True):
    d = json.load(open(p, encoding="utf-8"))
    cases[d.get("definition_id") or d.get("case_id")] = d
unmatched, varying, total = [], [], 0
for r in F.selected_files():
    fs = [f for f in r["functions"] if f["definition_id"] in defs]
    if not fs: continue
    ast, rel_of = G._ast_for(r["target"], man_all[r["target"]])
    for f in fs:
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        ia, vk = w.iface_args(), w.varying_iface_keys()
        c = next((x for x in cases.values() if x.get("definition_id") == f["definition_id"]), None)
        if c is None: continue
        keys = {e["slot"] for e in c.get("externals") or []} | {u["slot"] for u in c.get("unfilled") or [] if u.get("code") == "ireturn_varying_args"}
        for k in keys:
            total += 1
            st = MC._call_site_text(k)
            if st not in ia: unmatched.append((f["contract"] + "." + f["name"], k))
            if st in vk: varying.append((f["contract"] + "." + f["name"], k))
print("IReturn keys in a16 C0:", total, "unmatched by AST:", len(unmatched))
for x in unmatched: print("  UNMATCHED", x)
print("varying now (depth 6):", len(varying))
for x in varying: print("  VARY", x)
