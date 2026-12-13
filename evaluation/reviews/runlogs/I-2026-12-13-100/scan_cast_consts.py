"""(LOG_impl I-100) 정수 형변환 상수의 폭 자르기 수정(ast_conds.Walk.const)이 닿는 곳을 정적으로 센다 — 엔진 실행 없음, solc AST 만.
선정 415 타깃의 컴파일 단위에서 typeConversion 노드마다 옛 Walk.const 값과 새 값을 비교하고, 다르면 그 노드를 감싸는 함수를 적는다."""
import json, sys, pathlib, importlib.util
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW
import storage_paths as SP
import f0_measure as F
spec = importlib.util.spec_from_file_location("ast_conds_old", pathlib.Path(__file__).with_name("ast_conds_old.py"))
OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)

class W:                                     # Walk.const 는 self.ast·self.const 만 쓴다
    def __init__(s, ast, mod): s.ast, s.mod = ast, mod
    def const(s, n, subst): return s.mod.Walk.const(s, n, subst)

out, n_units = [], 0
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
for r in F.selected_files():
    t = r["target"]; man = man_all.get(t)
    u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    n_units += 1
    root = SP.NORM / man["id"]
    texts = {rel: (root / rel).read_bytes() for rel in man["files"]}
    ast = NEW.Ast(u.out, texts)
    wo, wn = W(ast, OLD), W(ast, NEW)
    funcs = [d for d in ast.nodes.values() if d.get("nodeType") in ("FunctionDefinition", "ModifierDefinition")]
    for n in list(ast.nodes.values()):
        if n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion":
            a, b = wo.const(n, {}), wn.const(n, {})
            if a != b:
                s, l, f = map(int, n["src"].split(":"))
                fn = [d for d in funcs if d["src"].split(":")[2] == str(f) and int(d["src"].split(":")[0]) <= s < sum(map(int, d["src"].split(":")[:2]))]
                out.append({"target": t, "src": n["src"], "type": NEW._type_string(n), "old": str(a), "new": str(b),
                            "in": [(d.get("name"), d["src"]) for d in fn]})
pathlib.Path(__file__).with_name("cast_const_hits.json").write_text(json.dumps({"units": n_units, "hits": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print("units", n_units, "hits", len(out), "targets", len({h["target"] for h in out}))
