# -*- coding: utf-8 -*-
"""RQ1 집계 (LOG_impl I-169) — run_iq.py record 저장본만 읽는다. 엔진을 돌리지 않는다.
사용: summarize_rq1.py <record DIR> [--w 0] [--no-ast] --out <json>

함수마다: 완료 여부와 S1–S4(대상·callee), 종료 양상, 착지 줄, 후속 수 분포, callee 표시, 부분 ⊥ 노드, 출구 ⊤.
정의
- 문장 줄: 대상 함수 본문에서 solc AST 문장이 시작하는 줄(블록·Yul 안쪽 문장 제외). 빠진 줄의 사유 = loop_body | assembly | other.
- 종료 양상 revert_only: 정상 출구가 ⊥ (termination.normal_exit = false). v1 원인이 없는 mode "none" 도 여기에 들고 따로 센다.
- 후속 수: 도달 가능한 착지 노드 중 루프가 아닌 조건 노드에서 탐색 그래프로 갈 수 있는 곳의 수.
- 출구 ⊤: 출구에 도달 가능한 함수만, 값 종류를 판정할 수 있는 칸만. 반환값은 따로.
⚠ callee 수치와 종료 양상은 KNOWN_ISSUES I49 를 고친 엔진의 저장본에서만 쓴다."""
import argparse, collections, gzip, json, pathlib, types
import common as M                                    # noqa: F401 — sys.path
from test_nav_symmetry import NG, check, has, is_loop_head


def ns(x):
    if isinstance(x, dict):
        return types.SimpleNamespace(**{k: (v if k in ("state", "in_state", "loop_delta") else ns(v)) for k, v in x.items()})
    return [ns(v) for v in x] if isinstance(x, list) else x


def violations(cfg):
    c = collections.Counter(b.split(":", 1)[0][:2] for b in check("m", cfg))
    return {k: c.get(k, 0) for k in ("S1", "S2", "S3", "S4")}


def successors(cfg):
    g, out = NG(cfg), collections.Counter()
    for n in cfg.nodes:
        if has(n, "condition") and not is_loop_head(n) and g.is_landable(n) and not g.is_dead(n.id):
            out[len(g.succ(n.id))] += 1
    return dict(out)


def statement_lines(ast, fd):
    """{줄: 사유 | None} — 사유는 그 줄에 착지 노드가 없을 때 쓸 분류."""
    out = {}

    def walk(n, why):
        if isinstance(n, list):
            for v in n:
                walk(v, why)
            return
        if not isinstance(n, dict):
            return
        t = n.get("nodeType") or ""
        if t.startswith("Yul"):
            return
        if t == "InlineAssembly":
            out.setdefault(ast.where(n)["line"], "assembly")
            return
        if (t.endswith("Statement") or t in ("Return", "Break", "Continue")) and t != "PlaceholderStatement":
            ln = ast.where(n)["line"]
            out[ln] = out.get(ln) if ln in out and out[ln] is None else why
        for k, v in n.items():
            if k != "typeDescriptions":
                walk(v, "loop_body" if t in ("ForStatement", "WhileStatement", "DoWhileStatement") and k == "body" else why)
    walk((fd.get("body") or {}).get("statements") or [], None)
    return out


_AST = {}


def ast_of(target):
    import ast_conds as AC, storage_paths as SP
    if target not in _AST:
        _AST.clear()
        man = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"][target]
        root = SP.NORM / man["id"]
        _AST[target] = (AC.Ast(SP.unit_of(target).out, {r: (root / r).read_bytes()
                                                        for r in man["files"]}),
                        {o: r for r, o in man["files"].items()})
    return _AST[target]


def line_facts(case, cfg):
    ast, rel_of = ast_of(case["target"])
    p = case["definition_id"].split("|")
    st, ln, _ = (int(x) for x in p[-1].split(":"))
    fd = ast.find_function(rel_of[p[-3]], st, ln)
    if fd is None:
        return {"error": "function not found in AST"}
    want = statement_lines(ast, fd)
    g = NG(cfg)
    own = [n for n in cfg.nodes if n.origin is None and g.is_landable(n)]
    land = {n.display_line for n in own}
    live = {n.display_line for n in own if not g.is_dead(n.id)}
    miss = collections.Counter(want[x] or "other" for x in want if x not in land)
    return {"statement_lines": len(want), "landable": sum(1 for x in want if x in land), "reachable": sum(1 for x in want if x in live),
            "missing": dict(miss), "other_lines": sorted(x for x in want if x not in land and not want[x])}


def facts(full, use_ast=True):
    r = ns(full["result"])
    g, case = r.cfg, M.load_case(full["file"])
    ex = next((n for n in g.nodes if n.id == g.exit), None)
    alive = ex is not None and bool(ex.state) and not any("⊥" in v for v in ex.state.values())
    refs = [x for n in g.nodes for x in (n.callees or [])]
    tops = (full["tops"].get(g.exit) or {}).get("out") or {} if alive else {}
    row = {"case_id": full["case_id"], "w": full["w"], "completeness": case["completeness"],
           "has_states": any(n.state for n in g.nodes), "nav": violations(g),
           "nav_callees": dict(sum((collections.Counter(violations(c)) for c in vars(r.callees).values()), collections.Counter())),
           "termination": (full["result"].get("termination") or {}), "successors": successors(g),
           "callees": len(vars(r.callees)), "refs_enterable": sum(x.enterable for x in refs), "refs_opaque": sum(not x.enterable for x in refs),
           "partial_bottom": sum(1 for n in g.nodes if n.state and 0 < sum("⊥" in v for v in n.state.values()) < len(n.state)),
           "exit_cells": len(tops), "exit_top": sum(tops.values()),
           "ret_cells": sum(1 for v in full["ret"].values() if v[1] is not None) if alive else 0,
           "ret_top": sum(1 for v in full["ret"].values() if v[1]) if alive else 0}
    if use_ast:
        row["lines"] = line_facts(case, g)
    return row


def summarize(rows, status):
    ok = [r for r in rows if r["has_states"]]
    clean = [r for r in ok if not any(r["nav"].values()) and not any(r["nav_callees"].values())]
    C = collections.Counter
    tm = C("revert_only" if not r["termination"].get("normal_exit") else r["termination"].get("mode") for r in ok if r["termination"])
    s = {"runs": dict(status), "recorded": len(rows), "with_states": len(ok), "analysis_complete": len(clean),
         "nav_violations": dict(sum((C(r["nav"]) + C(r["nav_callees"]) for r in ok), C())), "termination": dict(tm),
         "termination_mode_none": sum(1 for r in ok if r["termination"].get("mode") == "none"),
         "termination_unknown": sum(1 for r in ok if r["termination"].get("unknown")),
         "successors": {str(k): v for k, v in sorted(sum((C(r["successors"]) for r in ok), C()).items())},
         "refs": {k: sum(r["refs_" + k] for r in ok) for k in ("enterable", "opaque")},
         "functions_with_partial_bottom": sum(1 for r in ok if r["partial_bottom"]),
         "exit_top": [sum(r["exit_top"] for r in ok), sum(r["exit_cells"] for r in ok)],
         "ret_top": [sum(r["ret_top"] for r in ok), sum(r["ret_cells"] for r in ok)]}
    ls = [r["lines"] for r in ok if "lines" in r and "error" not in r["lines"]]
    if ls:
        s["lines"] = {k: sum(x[k] for x in ls) for k in ("statement_lines", "landable", "reachable")}
        s["lines"]["missing"] = dict(sum((C(x["missing"]) for x in ls), C()))
        s["lines"]["errors"] = sum(1 for r in ok if "error" in r.get("lines", {}))
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--w", type=int, default=0)
    ap.add_argument("--no-ast", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    log = [r for r in map(json.loads, open(pathlib.Path(a.dir) / "rows.jsonl", encoding="utf-8")) if r["w"] == a.w and r["mode"] == "record"]
    rows = []
    for r in log:
        if r["status"] == "ok":
            with gzip.open(pathlib.Path(a.dir) / "full" / M.out_name(r["case_id"], a.w), "rt", encoding="utf-8") as g:
                rows.append(facts(json.load(g), not a.no_ast))
    s = summarize(rows, collections.Counter(r["status"] for r in log))
    pathlib.Path(a.out).write_text(json.dumps({"summary": s, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
