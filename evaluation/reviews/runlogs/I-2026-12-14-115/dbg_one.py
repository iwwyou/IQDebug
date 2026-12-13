import sys, json, importlib.util, pathlib
D = pathlib.Path(__file__).resolve().parent; REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW, storage_paths as SP, f0_measure as F
spec = importlib.util.spec_from_file_location("ao", str(D / "before" / "ast_conds.py")); OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)
did = sys.argv[1]
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
for r in F.selected_files():
    if any(f["definition_id"] == did for f in r["functions"]):
        t = r["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
        srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}; rel_of = {o: rel for rel, o in man["files"].items()}
        wn = NEW.function_walk(NEW.Ast(u.out, srcs), did, rel_of); wo = OLD.function_walk(OLD.Ast(u.out, srcs), did, rel_of)
        print(len(wn.checks), len(wo.checks))
        for a, b in zip(wn.checks, wo.checks):
            if a["where"] != b["where"] or a["branch"] != b["branch"]:
                print("N", a["where"], a["branch"], a["kind"]); print("O", b["where"], b["branch"], b["kind"]); break
        break
