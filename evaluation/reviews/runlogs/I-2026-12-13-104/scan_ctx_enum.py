"""(LOG_impl I-104 (나)(다)) 정적 영향 — 엔진 없음(칸 집합을 보지 않으므로 위쪽 근사), 2,653 함수.
(나) 기준점 비교 원자(base_point.plan 과 같은 _flat·_expand·_side) 중 한쪽이 block.timestamp·block.number·now 이고 다른 쪽이 진입 이름(상수 아님)인 것
     = 새로 값을 정하는 원자(옛 판은 slot_vs_slot·context_fixed 로 정하지 않았다). 반복 조건 제외. 갈래별로 센다.
     context_expr = 문맥 전역이 식 안에 있어 정하지 않는 원자(다른 쪽이 진입 이름일 때).
(다) enum 형변환되는 정수 진입 칸(Walk.enum_casts) — 파라미터 이름 그 자체와 그 밖을 가른다."""
import json, sys, pathlib, collections
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, base_point as BP
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
n = 0
ctx_rows, enum_rows = [], []
cnt = collections.Counter()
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
        n += 1
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        hits, exprs = [], []
        for ch in w.checks:
            br = ch["branch"]
            if br == "loop":
                continue
            want = {"check": True, "revert": False, "return": False, "plain": True}[br]
            for a, truth, asub in BP._flat(ch["cond"], want, w):
                asub = ch["subst"] if asub is None else asub
                if a.get("nodeType") != "BinaryOperation" or a.get("operator") not in BP.FLIP:
                    continue
                L, Ls = BP._expand(w, a.get("leftExpression") or {}, asub)
                R, Rs = BP._expand(w, a.get("rightExpression") or {}, asub)
                lk, rk = BP._side(w, L, Ls, ch), BP._side(w, R, Rs, ch)
                lc, rc = w.const(L, Ls), w.const(R, Rs)
                for ctx, other, oc, OX in ((lk, rk, rc, R), (rk, lk, lc, L)):
                    if ctx in BP.CTX_CONST and other and other not in BP.CTX_CONST and oc is None:
                        hits.append({"branch": br, "ctx": ctx, "slot": other, "where": ch["where"]})
                for X, xk, other in ((L, lk, rk), (R, rk, lk)):
                    if BP._has_ctx(X) and xk not in BP.CTX_CONST and other and other not in BP.CTX_CONST:
                        exprs.append({"branch": br, "slot": other, "where": ch["where"]})
        if hits or exprs:
            ctx_rows.append({"definition_id": f["definition_id"], "new": hits, "context_expr": exprs})
            for h in hits:
                cnt["ctx_atoms"] += 1; cnt["ctx_branch_" + h["branch"]] += 1
            cnt["ctx_expr_atoms"] += len(exprs)
        ps = set(w.target_params.values())
        if w.enum_casts:
            enum_rows.append({"definition_id": f["definition_id"], "casts": {k: v for k, v in w.enum_casts.items()},
                              "param_only": all(k in ps for k in w.enum_casts)})
fn_new = [x for x in ctx_rows if x["new"]]
out = {"functions": n,
       "ctx": {"functions_new": len(fn_new), "functions_new_guard_or_return": sum(1 for x in fn_new if any(h["branch"] != "plain" for h in x["new"])),
               "functions_new_require": sum(1 for x in fn_new if any(h["branch"] == "check" for h in x["new"])),
               "functions_context_expr": sum(1 for x in ctx_rows if x["context_expr"]), **dict(cnt)},
       "enum": {"functions": len(enum_rows), "param_only": sum(1 for x in enum_rows if x["param_only"]), "keys": sum(len(x["casts"]) for x in enum_rows)},
       "ctx_rows": ctx_rows, "enum_rows": enum_rows}
pathlib.Path(__file__).with_name("ctx_enum.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("functions", "ctx", "enum")}, ensure_ascii=False))
