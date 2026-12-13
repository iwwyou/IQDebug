"""(LOG_impl I-103, 검증 세션 요청 4) 배열 index 기준값이 넣은 원소 수 밖일 수 있는 꼴의 정적 빈도 — 고치지 않고 센다.
생성기 규칙(make_cases): 배열 index 로 쓰이는 **파라미터**는 0(idx_params), 그 밖의 정수 칸은 10·20·…(_next_int), 동적 배열 원소는 3 개(ARRAY_LEN),
정적 배열은 min(길이, 8). 그래서 index 식이 파라미터가 아닌 진입 칸(상태변수·mapping 값·struct 필드·외부 반환)인 동적 배열 접근은 기준 실행이
배열 밖(Panic)이 되기 쉽다(기준점이 그 칸을 정하지 않으면). solc AST·Walk 만(엔진 실행 없음). 칸 집합·기준점을 보지 않으므로 위쪽 근사."""
import json, sys, pathlib, re, collections
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
REC = []
_orig = AC.Walk._note_index
def _rec(self, n, subst):
    bt = AC._type_string(n.get("baseExpression") or {})
    m = re.search(r"\[(\d*)\]( storage| memory| calldata)?( ref| pointer)?$", bt)
    if m:
        ix = n.get("indexExpression") or {}
        ik = self.render(ix, subst) or self._render_alias(ix, subst) or self._local_value(ix, subst, set(), 0)   # 지역 값 별칭 index 포함
        bk = self.render(n.get("baseExpression") or {}, subst)
        REC.append({"w": id(self), "base": bk, "index": ik, "static_len": int(m.group(1)) if m.group(1) else None,
                    "where": self.ast.where(n), "params": set(self.target_params.values())})
    return _orig(self, n, subst)
AC.Walk._note_index = _rec
rows, n = [], 0
kinds = collections.Counter()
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
        REC.clear()
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        hits, seen = [], set()
        for x in REC:
            ik, bk = x["index"], x["base"]
            if not ik or not bk or re.fullmatch(r"\d+", ik) or ik in x["params"]:
                continue                      # 진입 칸이 아닌 index·리터럴·파라미터(0) — 넣은 원소 수 안
            if x["static_len"] is not None and x["static_len"] > 10:
                continue                      # 정적 배열이 충분히 길다(근사)
            k = "dynamic" if x["static_len"] is None else "static"
            if (bk, ik) in seen:
                continue
            seen.add((bk, ik))
            hits.append({"base": bk, "index": ik, "array": k, "where": x["where"]})
        if hits:
            rows.append({"definition_id": f["definition_id"], "hits": hits})
            for h in hits:
                kinds[h["array"]] += 1
out = {"functions": n, "functions_with_hits": len(rows), "accesses": sum(len(x["hits"]) for x in rows), "by_array": dict(kinds), "rows": rows}
pathlib.Path(__file__).with_name("array_index_oob.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: v for k, v in out.items() if k != "rows"})
