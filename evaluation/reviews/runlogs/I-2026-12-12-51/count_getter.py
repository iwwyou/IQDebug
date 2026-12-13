import json, os, sys
ROOT = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug"
DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import gen_cases as G, ast_conds as AC, f0_measure as F
man_all = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
defs = {l.strip() for l in open(os.path.join(DS, "pilot_defs.txt"), encoding="utf-8") if l.strip()}
hits = []
for r in F.selected_files():
    fs = [f for f in r["functions"] if f["definition_id"] in defs]
    if not fs: continue
    ast, rel_of = G._ast_for(r["target"], man_all[r["target"]])
    for f in fs:
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        for c in w.contract_calls:
            if c["mutability"] == "view(getter)":
                hits.append((f["contract"] + "." + f["name"], c["text"], c["callee"]))
print("pilot functions with contract-receiver public getter calls:", len({h[0] for h in hits}))
for h in hits: print("  ", h)
