"""(LOG_impl I-157) d2-b.17 생성기 AST 걸음 확인 — 엔진 없음. 지목된 세 함수의 외부 호출 키·varying·자기 캐스트 본문 걷기."""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
want = set(json.loads((D / "check_ids.json").read_text(encoding="utf-8")))
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
for r in F.selected_files():
    fs = [f for f in r["functions"] if f["selected"] and f["definition_id"] in want]
    if not fs:
        continue
    t = r["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in fs:
        w = AC.function_walk(a, f["definition_id"], rel_of)
        print(json.dumps({"fn": "%s.%s" % (f["contract"], f["name"]),
                          "iface_calls": [(c["text"], c["loop_varying"]) for c in w.iface_calls],
                          "varying": sorted(w.varying_iface_keys()), "contract_calls": [c["text"] for c in w.contract_calls],
                          "reads": sorted(w.reads), "env_reads": [e["code"] + ":" + e["text"] for e in w.env_reads]}, ensure_ascii=False))
