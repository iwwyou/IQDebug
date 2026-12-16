"""첫 관찰 지점 파일 — 기준 실행 기록에서 함수마다 "대상 본문의 루프 밖에서 마지막으로 실행된, 볼 변수가 있는 문장" 을 뽑는다(사용자 결정 2026-12-17).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/time_points.py --out FILE.jsonl [--cases-root DIR] RUN...
  RUN = harness/results/exec/<RUN>.jsonl. 케이스 폴더는 실행 meta 의 cases_dir. 엔진·anvil·forge 없음(빌드 폴더의 AST 만 읽는다).
출력 한 줄(evaluation/measure/TIME_DESIGN.md §3 형식 + 확인용 칸):
  {"case_id", "point": {"file", "line", "vars"} | null, "reason", "stmt": 문장 id, "offset": [시작, 길이], "end_line", "kind": AST 종류, "reads": [{"var", "expr", "type", "state"}], "insert": "before" | "wrap_else_if"}
- 볼 변수 = 문장이 읽거나 쓰는 파라미터·지역·상태변수. 그 문장에서 선언되는 변수와 constant 는 뺀다. 이름 있는 반환 변수는 넣는다. if·try 는 조건식·호출식만 본다.
- 루프문의 머리는 루프 안. 문장이 두 번 이상 실행됐거나(visits > 1) 같은 줄에서 먼저 실행된 본문 문장이 있으면 reason 에 적고 지점을 둔다(첫 번째 멈춤이 직전이라는 보장이 깨진다).
- line 은 norm_sources 파일의 줄이다. 그 파일에서 문장의 바이트가 빌드 사본과 같은지 확인하고 다르면 멈춘다.
"""
import argparse, collections, glob, json, os, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
HARNESS = pathlib.Path(__file__).resolve().parents[1] / "harness"
sys.path.insert(0, str(HARNESS))
import case_v2 as V, exec_record as X                      # noqa: E402
LOOPS = {"ForStatement", "WhileStatement", "DoWhileStatement"}
BLOCKS = {"Block", "UncheckedBlock"}


def asts(bk):
    res = {}
    for fp in glob.glob(str(HARNESS / "work" / bk[0] / "exec_v2" / bk[1] / "out" / "*" / "*.json")):
        with open(fp, encoding="utf-8") as f:
            a = json.load(f).get("ast")
        if a:
            res[a["absolutePath"]] = a
    return res


def walk(n, loop=False, parent=None):
    if isinstance(n, dict):
        yield n, loop, parent
        inner = loop or n.get("nodeType") in LOOPS
        for v in n.values():
            if isinstance(v, (dict, list)):
                yield from walk(v, inner, n if "nodeType" in n else parent)
    elif isinstance(n, list):
        for v in n:
            yield from walk(v, loop, parent)


def seen(idx, st):
    """문장 자신의 식에 나오는 볼 변수 이름(안쪽 문장은 뺌)."""
    t = st["nodeType"]
    if t in BLOCKS or t == "InlineAssembly" or t in LOOPS:
        return []
    part = st.get("condition") if t == "IfStatement" else st.get("externalCall") if t == "TryStatement" else st
    r = set()
    for n, _, _ in walk(part):
        if n.get("nodeType") == "Identifier":
            d = idx.by_id.get(n.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and not d.get("constant") and d.get("mutability") != "constant":
                r.add(d["name"])
    return sorted(r)


def own(st):
    t = st["nodeType"]
    return st.get("condition") if t == "IfStatement" else st.get("externalCall") if t == "TryStatement" else st


def is_value_type(ts):
    return "[" not in ts and ts.split()[0].split("(")[0] not in ("mapping", "struct", "function", "tuple", "type", "string", "bytes", "module", "library")


def reads(idx, st, norm):
    """디버거의 print 와 console.log 에 넘길 식. 값 타입·string·bytes 변수는 이름 그대로, 참조 변수는 그 문장이 쓰는 칸(vars.x, m[k]) 가운데
    index 안에 호출·대입이 없는 것. 쓸 식이 없으면 expr = null. 원문은 norm_sources 의 바이트에서 자른다."""
    ids, chains = {}, {}
    def root(e):
        t, calls = e.get("nodeType"), False
        while t in ("IndexAccess", "MemberAccess"):
            if t == "IndexAccess":
                calls |= any(m.get("nodeType") in ("FunctionCall", "Assignment", "UnaryOperation", "FunctionCallOptions") for m, _, _ in walk(e.get("indexExpression") or {}))
            e = e.get("baseExpression") or e.get("expression") or {}
            t = e.get("nodeType")
        d = idx.by_id.get(e.get("referencedDeclaration")) if t == "Identifier" else None
        return (None if calls else d)
    for n, _, _ in walk(own(st)):
        t = n.get("nodeType")
        if t == "Identifier":
            d = idx.by_id.get(n.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and not d.get("constant") and d.get("mutability") != "constant":
                ids[d["id"]] = d
        elif t in ("IndexAccess", "MemberAccess"):
            ts, d = n["typeDescriptions"].get("typeString") or "", root(n)
            if d and ts and is_value_type(ts):
                s, ln, _ = X._src(n)
                chains.setdefault(d["id"], {})[" ".join(norm[s:s + ln].decode("utf-8", "replace").split())] = ts
    out = []
    for i, d in sorted(ids.items(), key=lambda x: x[1]["name"]):
        ts = d["typeDescriptions"]["typeString"]
        if is_value_type(ts) or ts.split()[0] in ("string", "bytes") and "[" not in ts:
            out.append({"var": d["name"], "expr": d["name"], "type": ts, "state": bool(d.get("stateVariable"))})
        else:
            out += [{"var": d["name"], "expr": e, "type": t, "state": bool(d.get("stateVariable"))} for e, t in sorted(chains.get(i, {}).items())] or \
                [{"var": d["name"], "expr": None, "type": ts, "state": bool(d.get("stateVariable"))}]
    return out


def point(r, case):
    if not all(v["ok"] for v in r["H"].values()):
        return {"point": None, "reason": "no_baseline_run"}
    idx = X.AstIndex({"asts": asts(r["build_key"])})
    rel = case["file"].split("/", 2)[2]
    fd = V.find_function(idx, V.find_contract(idx, rel, case["contract"]), case["function"], [p["type"] for p in case["params"]])
    path = next(p for p, a in idx.b["asts"].items() if any(n.get("id") == fd["scope"] for n in a["nodes"]))
    rel = path[4:] if path.startswith("src/") else path
    body = {}
    for n, lp, par in walk(fd["body"]):
        if n.get("nodeType") in X.STMT_TYPES:
            s, ln, _ = X._src(n)
            body[f"{rel}:{s}:{ln}"] = (n, lp or n["nodeType"] in LOOPS, par)
    seq = [s for s in r["statements"] if s["id"] in body]
    if not seq:
        return {"point": None, "reason": "no_body_statement_executed"}
    q = [s for s in seq if seen(idx, body[s["id"]][0])]
    out = [s for s in q if not body[s["id"]][1]]
    if not out:
        return {"point": None, "reason": "only_in_loop" if q else "assembly_only" if all(
            body[s["id"]][0]["nodeType"] == "InlineAssembly" for s in seq) else "no_variable"}
    sid = out[-1]["id"]
    n, _, par = body[sid]
    s, ln, _ = X._src(n)
    norm = pathlib.Path(V.NORM, case["file"].split("/")[1], *rel.split("/")).read_bytes()
    built = (HARNESS / "work" / r["build_key"][0] / "exec_v2" / r["build_key"][1] / "src").joinpath(*rel.split("/")).read_bytes()
    L = norm[:s].count(b"\n") + 1
    if norm[s:s + ln] != built[s:s + ln] or built[:s].count(b"\n") + 1 != L:
        raise SystemExit(f"norm_sources 와 빌드 사본의 문장이 다르다: {r['case_id']}")
    line = lambda i: norm[:int(i.rsplit(":", 2)[1])].count(b"\n") + 1
    prior = seq[:[x["id"] for x in seq].index(sid)]
    why = "visited_more_than_once" if out[-1]["visits"] > 1 else "earlier_statement_on_same_line" if any(
        line(x["id"]) == L and body[x["id"]][0]["nodeType"] not in BLOCKS for x in prior) else None
    return {"point": {"file": rel, "line": L, "vars": seen(idx, n)}, "reason": why, "stmt": sid, "offset": [s, ln],
            "end_line": norm[:s + ln - 1].count(b"\n") + 1, "kind": n["nodeType"], "reads": reads(idx, n, norm), "insert": "before" if par["nodeType"] in BLOCKS else "wrap_else_if"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("이미 있다: " + a.out)
    rows, c = [], collections.Counter()
    for run in a.runs:
        base = HARNESS / "results" / "exec" / run
        meta = json.loads(pathlib.Path(f"{base}.meta.json").read_text(encoding="utf-8"))
        cdir = pathlib.Path(os.path.normpath(os.path.join(V.DATASET, meta["cases_dir"])))
        man = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))["cases"]
        for l in open(f"{base}.jsonl", encoding="utf-8"):
            r = json.loads(l)
            case = json.loads((cdir / man[r["case_id"]]).read_text(encoding="utf-8"))
            p = {"case_id": r["case_id"], **point(r, case)}
            rows.append(p); c["point" if p["point"] else "none"] += 1
            if p["reason"]: c[p["reason"]] += 1
            if p.get("insert") == "wrap_else_if": c["wrap_else_if"] += 1
    pathlib.Path(a.out).write_bytes("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows).encode())
    print(json.dumps({"rows": len(rows), **c}, ensure_ascii=False))


if __name__ == "__main__":
    main()
