"""(LOG_impl I-104) 고친 Walk(d2-b.9)의 array_index_direct — index 가 곧바로 진입 칸(지역 값 별칭·callee 파라미터를 따라 푼 것 포함)인
배열 접근을 2,653 함수 전체에서 센다. 엔진 없음(칸 집합을 보지 않으므로 위쪽 근사). I-103 scan_array_index_oob 의 35 함수와 비교한다.
센 것: 리터럴·대상 함수의 파라미터 이름 그 자체가 아닌 index 칸(파라미터는 예전부터 0)."""
import json, sys, pathlib, re, collections
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
old = {r["definition_id"] for r in json.loads((REPO / "evaluation/reviews/runlogs/I-2026-12-13-103/array_index_oob.json").read_text(encoding="utf-8"))["rows"]}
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
        params = set(w.target_params.values())
        hits = []
        for k, uses in sorted(w.array_index_direct.items()):
            if k in params:
                continue
            for x in uses:
                if x["static_len"] is not None and x["static_len"] > 10:
                    continue
                hits.append({"index": k, "base": x["base"], "array": "dynamic" if x["static_len"] is None else "static"})
        if hits:
            rows.append({"definition_id": f["definition_id"], "in_I103": f["definition_id"] in old, "hits": hits})
new_ids = {x["definition_id"] for x in rows}
out = {"functions": n, "functions_with_hits": len(rows), "accesses": sum(len(x["hits"]) for x in rows),
       "by_array": dict(collections.Counter(h["array"] for x in rows for h in x["hits"])),
       "I103_35_also_here": len(old & new_ids), "I103_only": sorted(old - new_ids), "new_only": sorted(new_ids - old), "rows": rows}
pathlib.Path(__file__).with_name("array_index_direct.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: (v if not isinstance(v, list) or k != "rows" else len(v)) for k, v in out.items() if k != "rows"})
