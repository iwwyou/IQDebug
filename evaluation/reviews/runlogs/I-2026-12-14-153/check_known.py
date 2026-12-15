"""(I-153) scan_elserev 의 꼴 판정을 tv5 의 알려진 양성(_transferERC20·_transferERC721)과 음성(betting.setEndPrice — require 만)으로 확인한다."""
import json, pathlib, sys, glob, runpy
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
sys.argv = ["x", "9999", "1"]
g = runpy.run_path(str(D / "scan_elserev.py"))          # 함수·가로채기만 쓴다(묶음 9999 는 비어 있음)
AC, SP, ZA = g["AC"], g["SP"], g["ZA"]
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
for pat in ["ConsiderationInternal_1aec7f11/ConsiderationInternal._transferERC20__*B0.json",
            "ConsiderationInternal_1aec7f11/ConsiderationInternal._transferERC721__*B0.json",
            "betting_9bf96d3b/betting.setEndPrice__*B0.json"]:
    x = json.load(open(glob.glob(str(REPO / "evaluation/baselines/tuning/cases_tuning_v5" / pat))[0], encoding="utf-8"))
    t = x["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    w = AC.function_walk(a, x["definition_id"], {o: r for r, o in man["files"].items()})
    ifs = [c for c in w.checks if c.get("_node") is not None]
    fids = {id(c["_node"].get("falseBody")) for c in ifs if c["_node"].get("falseBody") is not None}
    tr = ZA.Tr(w, lambda k: True, set(g["FIX"]))
    found = []
    for c in ifs:
        if id(c["_node"]) in fids:
            continue
        L = g["chain"](c["_node"])
        if L:
            wy = []
            with ZA._at(w, c["snap"]):
                ts = [tr.tree(ln.get("condition"), c["subst"], c["snap"], c["written"], wy) for ln in L]
            found.append((c["where"]["file"], c["where"]["line"], len(L), [ZA._has_opaque(tt) for tt in ts], sorted(set().union(*[g["refs"](tt, set()) for tt in ts])), wy))
    print(x["function"], found)
