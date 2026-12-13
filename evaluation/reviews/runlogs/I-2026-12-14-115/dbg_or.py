import sys, json, pathlib
D = pathlib.Path(__file__).resolve().parent; REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC
did = sys.argv[1]
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
for r in F.selected_files():
    if any(f["definition_id"] == did for f in r["functions"]):
        t = r["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
        srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}; rel_of = {o: rel for rel, o in man["files"].items()}
        w = NEW.function_walk(NEW.Ast(u.out, srcs), did, rel_of)
        tr = ZA.Tr(w, lambda k: True, {"msg.sender", "this"})
        for c in w.checks:
            if c["branch"] != "check": continue
            whys = []
            with ZA._at(w, c["snap"]):
                tree = tr.tree(c["cond"], c["subst"], c["snap"], c["written"], whys)
            print(c["where"]["line"], c["kind"], whys, json.dumps(tree)[:300])
