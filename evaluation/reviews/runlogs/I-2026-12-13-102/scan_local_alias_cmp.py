"""(LOG_impl I-102) 기준점(27-31 (가))·판단 기준 B(27-32 (나))가 보지 않는 비교를 센다 — 검사 조건의 비교 원자 중 한쪽이 상수이고, 다른 쪽이
진입 이름으로 render 되지 않는 지역 값 변수인데 그 초기화식은 진입 이름으로 풀리는 것(`uint96 x = allowances[s][p]; if (x != C)`).
solc AST·ast_conds.Walk 만(엔진 실행 없음). 지역 값 별칭은 Walk 를 다 걸은 뒤의 상태로 본다(근사)."""
import json, sys, pathlib, collections
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, base_point as BP
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
CMP = {"<", "<=", ">", ">=", "==", "!="}
out, nfun = [], 0
for r in F.selected_files():
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        if w is None:
            continue
        nfun += 1
        hits = []
        for ch in w.checks:
            ats = []
            BP.atoms(ch["cond"], True, ats)
            for a, _tr in ats:
                if a.get("nodeType") != "BinaryOperation" or a.get("operator") not in CMP:
                    continue
                for x, y in ((a.get("leftExpression"), a.get("rightExpression")), (a.get("rightExpression"), a.get("leftExpression"))):
                    if w.render(x, ch["subst"]) is not None or w.const(y, ch["subst"]) is None:
                        continue
                    if (x or {}).get("nodeType") != "Identifier":
                        continue
                    d = ast.nodes.get(x.get("referencedDeclaration"))
                    if d is None or d["id"] in ch["subst"] or d["id"] not in w._val_alias:
                        continue
                    init, s2 = w._val_alias[d["id"]]
                    if w.const(init, s2) is not None:
                        continue                    # 초기화식이 상수(enum 값 등) — 진입 칸이 아니다
                    alt = w._render_alias(init, s2)
                    if alt:
                        hits.append({"local": x.get("name"), "init": alt, "op": a.get("operator"), "where": ch["where"]})
        if hits:
            out.append({"definition_id": f["definition_id"], "hits": hits})
pathlib.Path(__file__).with_name("local_alias_cmp.json").write_text(json.dumps({"functions": nfun, "with_hits": out}, ensure_ascii=False, indent=1), encoding="utf-8")
print("functions", nfun, "with_hits", len(out), "atoms", sum(len(x["hits"]) for x in out))
