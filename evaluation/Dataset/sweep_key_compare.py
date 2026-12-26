# -*- coding: utf-8 -*-
"""(B-2026-12-15-459 첫 판 · B-2026-12-15-509 둘째 판) w24 sweep 출력으로 생성기의 외부 조회 이름이 엔진 자리 표와 짝지어지는지 센다 — 엔진을 돌리지 않는다(solc 다시 컴파일만).

첫 판은 엔진 키 == 생성기 AST 글을 견줬다(다름 293, B-507). 둘째 판부터 생성기는 외부 조회 이름을 엔진 자리 표에서 받으므로(SLOT_START_NAME_DESIGN 4 절 2,
B-509) 글 견줌은 같은 원천을 견주는 일이 되어 뺀다. 대신 센다:
  · 엔진 view 행 가운데 같은 (site, chain) 의 AST 기록이 없는 행(engine_rows_unmatched) · 둘 이상인 행(engine_rows_ambiguous)
  · AST 걸음의 칸이 될 외부 조회 마디(interface·view/pure·contract 타입 받는 쪽·자기 캐스트 아님) 가운데 엔진 이름을 짓지 못한 것(사유별)과
    그 가운데 조건(if/while/for/do-while/삼항 condition, require·assert 첫 인자) 안인 것 — 기준점 z3 에서 불투명이 되는 자리
  · 대체 규칙(자리 하나의 엔진 키가 하나)이 쓰인 수와 그 예(자리·지금 사슬·엔진 사슬)
입력: 구현 세션 sweep 출력 rows_*.jsonl(plugin.site_rows = EngineSession.ireturn_sites() 행 그대로, id·fn·target). 2,653 함수 전체(sealed 목록은 읽지 않는다).
사용(저장소 뿌리): PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/baselines/gen24/sweep_key_compare.py <rows 폴더> <출력 json>"""
import collections
import glob
import json
import os
import sys

GEN = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402  (baseline B-2026-12-15-504) 엔진 폴더 글 정규화·생성기 위치 단언
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import f0_measure as F          # noqa: E402
import storage_paths as SP      # noqa: E402
import ast_conds as AC          # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤


def _cond_ids(root):
    s = set()

    def mark(n):
        if isinstance(n, dict):
            s.add(id(n))
            for v in n.values():
                mark(v)
        elif isinstance(n, list):
            for v in n:
                mark(v)

    def go(n):
        if isinstance(n, dict):
            t = n.get("nodeType")
            if t in ("IfStatement", "WhileStatement", "ForStatement", "DoWhileStatement", "Conditional") and isinstance(n.get("condition"), dict):
                mark(n["condition"])
            if t == "FunctionCall" and (n.get("expression") or {}).get("name") in ("require", "assert") and n.get("arguments"):
                mark(n["arguments"][0])
            for v in n.values():
                go(v)
        elif isinstance(n, list):
            for v in n:
                go(v)
    go(root)
    return s


def _lookup(ast, n):
    e = n.get("expression") or {}
    while e.get("nodeType") == "FunctionCallOptions":
        e = e.get("expression") or {}
    base = e.get("expression") or {}
    d = ast.nodes.get(e.get("referencedDeclaration"))
    dc = ast.contract_of(d) if d is not None else None
    return (AC._type_string(base).startswith("contract ") and not AC._self_cast(base) and d is not None
            and d.get("nodeType") == "FunctionDefinition" and (dc or {}).get("contractKind") == "interface"
            and d.get("stateMutability") in ("view", "pure"))


def main(rows_dir, out_fp):
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
    tgt_of_id = {m["id"]: t for t, m in man.items()}
    by_t = collections.defaultdict(list)
    n_rows = 0
    for fp in sorted(glob.glob(os.path.join(rows_dir, "rows_*.jsonl"))):
        for line in open(fp, encoding="utf-8"):
            r = json.loads(line)
            n_rows += 1
            by_t[r.get("target")].append((r.get("id"), r.get("fn"), (r.get("plugin") or {}).get("site_rows")))
    C = collections.Counter()
    miss_list, unmatched_list, fallback_ex = [], [], []
    fn_none, fn_none_cond = set(), set()
    for tid in sorted(by_t):
        t = tgt_of_id.get(tid)
        if t is None:
            C["target_not_in_manifest"] += len(by_t[tid])
            continue
        u = SP.unit_of(t)
        if u.err or not u.out:
            C["compile_error"] += len(by_t[tid])
            SP._UNIT_CACHE.pop(t, None)
            continue
        m = man[t]
        root = F.NORM / m["id"]
        ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in m["files"]})
        rel_of = {orig: rel for rel, orig in m["files"].items()}
        ic = set()
        for su in (u.out.get("sources") or {}).values():
            ic |= _cond_ids(su.get("ast") or {})
        for did, fn, sr in by_t[tid]:
            C["functions"] += 1
            if sr is None:
                C["site_rows_none"] += 1
                continue
            w = AC.function_walk(ast, did, rel_of, engine_sites=sr)
            if w is None:
                C["walk_none"] += 1
                continue
            view = [x for x in sr if x.get("key") and x.get("view", True)]
            if view:
                C["functions_with_view_sites"] += 1
            for x in view:
                C["engine_rows_view"] += 1
                hit = [c for c in w.iface_calls if c.get("site") == (x.get("site") or [None] * 4) and c.get("chain") == x.get("chain")]
                if not hit:
                    C["engine_rows_unmatched"] += 1
                    if len(unmatched_list) < 400:
                        unmatched_list.append({"id": did, "fn": fn, "key": x.get("key"), "site": x.get("site")})
                elif len({id(c["node"]) for c in hit}) > 1:
                    C["engine_rows_ambiguous"] += 1
            seen = set()
            for c in w.iface_calls:
                n = c["node"]
                if id(n) in seen or not _lookup(ast, n):
                    continue
                seen.add(id(n))
                C["lookup_nodes"] += 1
                if c.get("key") is None:
                    why = w._eng_miss_why.get(id(n)) or "key_none"
                    C["lookup_key_none"] += 1
                    C["lookup_key_none:" + why] += 1
                    fn_none.add(did)
                    if id(n) in ic:
                        C["lookup_key_none_in_cond"] += 1
                        fn_none_cond.add(did)
                    miss_list.append({"id": did, "fn": fn, "why": why, "in_cond": id(n) in ic, "where": c.get("where"), "site": c.get("site")})
                elif id(n) in ic:
                    C["lookup_key_ok_in_cond"] += 1
            C["engine_key_fallback"] += w.engine_key_fallback
            for k_, v_ in getattr(w, "engine_fallback_why", {}).items():
                C["engine_key_fallback:" + k_] += v_       # (B-511) 대체가 쓰인 사유별
            for e_ in w.engine_fallback_log:
                if len(fallback_ex) < 200:
                    fallback_ex.append({"id": did, "fn": fn, **e_})
            for k_, v_ in w.engine_key_miss.items():
                C["render_miss:" + k_] += v_
        SP._UNIT_CACHE.pop(t, None)
    C["functions_key_none"] = len(fn_none)
    C["functions_key_none_in_cond"] = len(fn_none_cond)
    out = {"rows": n_rows, "counts": dict(sorted(C.items())), "key_none_list": miss_list, "engine_unmatched_list": unmatched_list,
           "fallback_examples": fallback_ex}
    with open(out_fp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out["counts"], ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1], sys.argv[2])
