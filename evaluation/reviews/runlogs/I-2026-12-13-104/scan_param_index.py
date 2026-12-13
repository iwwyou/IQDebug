"""(LOG_impl I-104) index 가 곧바로 대상 함수 파라미터 이름인 배열 접근(array_index_direct 키 = 파라미터)이 있는 함수 수 — 엔진 없음.
이 중 예전 규칙(make_cases.idx_params: 배열 칸 키의 첫 index 가 파라미터)이 이미 0 을 주던 것은 칸 집합 없이 가를 수 없으므로 위쪽 근사다.
실제로 바뀐 칸은 케이스 base_point.array_index 의 before_rule ≠ value 로 센다."""
import json, sys, pathlib
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
rows, n = [], 0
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
        ps = set(w.target_params.values())
        hits = sorted(k for k in w.array_index_direct if k in ps)
        if hits:
            rows.append({"definition_id": f["definition_id"], "params": hits})
out = {"functions": n, "functions_with_param_index": len(rows), "rows": rows}
pathlib.Path(__file__).with_name("param_index.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: v for k, v in out.items() if k != "rows"})
