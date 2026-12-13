"""(LOG_impl I-101) memory 필드 별칭 끊기 수정의 영향 — 선정 함수마다 옛·새 ast_conds.Walk 의 key_resolved·fixed_keys·recv_resolved 를 비교한다
(solc AST 만, 엔진 실행 없음). 다른 함수만 적는다."""
import json, sys, pathlib, importlib.util
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW, storage_paths as SP, f0_measure as F
spec = importlib.util.spec_from_file_location("ac_old", pathlib.Path(__file__).with_name("before") / "ast_conds.py")
OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
def sig(w):
    if w is None:
        return None
    return {"key_resolved": {k: sorted(v) for k, v in sorted(w.key_resolved.items())},
            "fixed_keys": {k: sorted(v) if isinstance(v, list) else v for k, v in sorted(w.fixed_keys.items())},
            "recv_resolved": {str(k): str(v) for k, v in sorted(w.recv_resolved().items(), key=str)}}
diffs, n = [], 0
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
        so, sn = sig(OLD.function_walk(a_old, f["definition_id"], rel_of)), sig(NEW.function_walk(a_new, f["definition_id"], rel_of))
        if so != sn:
            diffs.append({"definition_id": f["definition_id"], "old": so, "new": sn})
pathlib.Path(__file__).with_name("alias_diff.json").write_text(json.dumps({"functions": n, "diffs": diffs}, ensure_ascii=False, indent=1), encoding="utf-8")
print("functions", n, "diff", len(diffs), "targets", len({d["definition_id"].split("|")[1] for d in diffs}))
