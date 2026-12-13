"""(LOG_impl I-103) 지역 값 별칭 비교 쪽 풀이(생성기 d2-b.8)의 영향 — 선정 2,653 함수마다 새 Walk 의 검사 원자 중 render 로는 안 되고
지역 값 별칭으로 풀리는 비교 쪽·bool 원자를 센다(상대 쪽: 상수 | 진입 이름 | 그 밖). 옛 Walk 와 key_resolved·fixed_keys·recv_resolved 가
같은지도 본다(다르면 의도 밖 변화). solc AST 만(엔진 실행 없음). 칸 집합(엔진)을 보지 않으므로 기준점이 실제로 바뀌는지는 근사다."""
import json, sys, pathlib, importlib.util, collections
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW, storage_paths as SP, f0_measure as F, base_point as BP
spec = importlib.util.spec_from_file_location("ac_old", pathlib.Path(__file__).with_name("before") / "ast_conds.py")
OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
CMP = set(BP.FLIP)
def sig(w):
    return None if w is None else {"key_resolved": {k: sorted(v) for k, v in sorted(w.key_resolved.items())},
                                   "fixed_keys": {k: sorted(v) if isinstance(v, list) else v for k, v in sorted(w.fixed_keys.items())},
                                   "recv_resolved": {str(k): str(v) for k, v in sorted(w.recv_resolved().items(), key=str)}}
n, other_diff, rows = 0, [], []
cnt = collections.Counter()
for r in F.selected_files():
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    texts = {rel: (root / rel).read_bytes() for rel in man["files"]}
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    a_old, a_new = OLD.Ast(u.out, texts), NEW.Ast(u.out, texts)
    for f in r["functions"]:
        if not f["selected"]:
            continue
        n += 1
        wo, wn = OLD.function_walk(a_old, f["definition_id"], rel_of), NEW.function_walk(a_new, f["definition_id"], rel_of)
        if sig(wo) != sig(wn):
            other_diff.append(f["definition_id"])
        if wn is None:
            continue
        hits = []
        for ch in wn.checks:
            if ch["branch"] == "loop":
                continue
            for a, _tr, sb in BP._flat(ch["cond"], True, wn):
                sb = ch["subst"] if sb is None else sb
                if a.get("nodeType") == "BinaryOperation" and a.get("operator") in CMP:
                    L, R = a.get("leftExpression") or {}, a.get("rightExpression") or {}
                    for x, y in ((L, R), (R, L)):
                        if wn.render(x, sb) is None and BP._side(wn, x, sb, ch):
                            kind = "const" if wn.const(y, sb) is not None else ("entry" if BP._side(wn, y, sb, ch) else "other")
                            hits.append({"side": BP._side(wn, x, sb, ch), "vs": kind, "op": a.get("operator"), "branch": ch["branch"], "where": ch["where"]})
                elif wn.render(a, sb) is None and BP._side(wn, a, sb, ch):
                    hits.append({"side": BP._side(wn, a, sb, ch), "vs": "bool_atom", "branch": ch["branch"], "where": ch["where"]})
        if hits:
            rows.append({"definition_id": f["definition_id"], "hits": hits})
            for h in hits:
                cnt[h["vs"]] += 1
                cnt["branch:" + h["branch"]] += 1
out = {"functions": n, "functions_with_new_sides": len(rows), "atoms": sum(len(x["hits"]) for x in rows), "by_kind": dict(cnt),
       "guard_or_return_functions": sum(1 for x in rows if any(h["branch"] in ("check", "revert", "return") for h in x["hits"])),
       "other_walk_output_diff": other_diff, "rows": rows}
pathlib.Path(__file__).with_name("local_side_diff.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: v for k, v in out.items() if k != "rows"})
