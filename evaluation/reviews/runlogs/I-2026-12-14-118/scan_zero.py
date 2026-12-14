"""(LOG_impl I-118) d2-b.13 정적 꼴 수 — 엔진 없음, AST 걸음 + z3_ast 번역 트리만. 2,653 함수 중 부드러운 제약이 되는 검사(check·revert·return)에서
`&&`·`||` 안 opaque 잎이 0 대안(zero)을 갖는 꼴을 센다. 칸 집합(케이스 빈칸 행·놓인 칸)이 없으므로 **위 한계** 근사:
  · 렌더되는 키는 모두 칸으로 본다(is_var = 참 — not_slot 없음), 모든 상태 변수 뿌리를 생성기가 비운·놓이지 않은 뿌리로 본다(zero_roots = 전부).
  · 그래서 실제 케이스에서 0 으로 바뀌는 수는 이보다 작거나 같다(뿌리 아래 놓인 칸·도구 빈칸이 있으면 빠진다). 실제 수는 t1b·파일럿 실생성으로 잰다.
분류: full = 0 대안을 쓰면 opaque 가 남지 않음 / rest = 0 대안을 썼지만 다른 opaque 가 남음.
사용: scan_zero.py <묶음 번호> <묶음 크기(타깃 수)> → parts/zero_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC


class _All:
    def __contains__(self, x):
        return True

    def __bool__(self):
        return True


IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}
    a = AC.Ast(u.out, srcs)
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        did = f["definition_id"]
        try:
            w = AC.function_walk(a, did, rel_of)
        except Exception as e:                      # noqa: BLE001
            rows.append({"definition_id": did, "error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            continue
        if w is None:
            rows.append({"definition_id": did, "no_walk": True})
            continue
        fx = {k: v for k, v in MC.CONTEXT.items() if isinstance(v, int)}
        fx.update({"msg.sender": 1, "tx.origin": 1, "this": 2})
        tr = ZA.Tr(w, lambda k: True, set(fx), zero_roots=_All())
        full, rest, roots = 0, 0, set()
        try:
            softs, _ar = ZA.soft_list(w, tr)
        except Exception as e:                      # noqa: BLE001
            rows.append({"definition_id": did, "error": "soft_list %s: %s" % (type(e).__name__, str(e)[:200])})
            continue
        for _seq, kind, tree, _want, where, _whys in softs:
            if kind.startswith("arith"):
                continue
            t2, used = ZA.zero_logic(tree)
            if not used:
                continue
            roots |= used
            if ZA._has_opaque(t2):
                rest += 1
            else:
                full += 1
        row = {"definition_id": did}
        if full:
            row["zero_full"] = full
        if rest:
            row["zero_rest"] = rest
        if roots:
            row["roots"] = sorted(roots)
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("zero_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
