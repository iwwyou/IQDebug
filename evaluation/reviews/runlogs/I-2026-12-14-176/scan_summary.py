"""(LOG_impl I-176) 조건식에서 부른 함수(안쪽까지)가 요약으로 처리되며 상태를 모름으로 만드는 함수 수 — 엔진 없음, solc AST 만, 정적 상한.
  unimpl = 구현 없는 비-view 내부 함수, unimpl_ref = 구현 없는 view·pure 인데 memory·storage 참조 인자를 받음(인자를 모름으로 만든다), recur = 재귀(이미 경로에 있는 함수를 다시 부름), fptr = internal 함수 타입 변수 호출
사용: scan_summary.py run | scan_summary.py <묶음>"""
import collections, json, pathlib, subprocess, sys
D = pathlib.Path(__file__).resolve().parent
KS = ("unimpl", "unimpl_ref", "recur", "fptr")
if sys.argv[1] == "run":
    for i in range(11):
        p = subprocess.run([sys.executable, __file__, str(i)], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        if p.returncode:
            sys.exit(p.stderr[-800:])
    rows = [r for f in sorted((D / "parts").glob("s_*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    out = {"functions": len(rows), "any": sum(any(r[k] for k in KS) for r in rows), **{k: sum(bool(r[k]) for r in rows) for k in KS}}
    (D / "summary_static.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (D / "summary_rows.json").write_text(json.dumps([r for r in rows if any(r[k] for k in KS)], ensure_ascii=False, indent=0), encoding="utf-8")
    print(out)
    for x, n in collections.Counter(tuple(y) for r in rows for k in KS for y in r[k]).most_common(15): print(n, x)
    sys.exit()
P = D.parent / "I-2026-12-14-170" / "scan_cond_calls.py"
sys.argv = [sys.argv[0], sys.argv[1], "40"]
g = {"__file__": str(P), "__name__": "scan"}
exec(compile(P.read_text(encoding="utf-8").split("\nrows = []\n")[0], str(P), "exec"), g)
AC, SP, F, R, descend, man_all, parts_of, conds, IDX, SIZE = (g[k] for k in ("AC", "SP", "F", "R", "descend", "man_all", "parts_of", "conds", "IDX", "SIZE"))
CALL = lambda n: n["nodeType"] == "FunctionCall"


def kind_of(r, a, c, ctx):
    """요약으로 처리되는 호출이면 (갈래, 이름)."""
    e = c.get("expression") or {}
    if c.get("kind") not in (None, "functionCall"):
        return None
    d = a.nodes.get(e.get("referencedDeclaration")) or {}
    if d.get("nodeType") == "VariableDeclaration" and "function" in str((d.get("typeDescriptions") or {}).get("typeString")) \
            and "external" not in str((d.get("typeDescriptions") or {}).get("typeString")):
        return "fptr", d.get("name")
    res = r._callee(c, ctx)
    if res is not None and res[0] is None or (res is None and r._this_callee(c) is None and e.get("nodeType") == "MemberAccess"
                                               and (e.get("expression") or {}).get("name") == "this"):
        if d.get("nodeType") == "FunctionDefinition" and d.get("stateMutability") not in ("view", "pure"):
            return "unimpl", d.get("name")
        ps = (d.get("parameters") or {}).get("parameters", [])
        if d.get("nodeType") == "FunctionDefinition" and any(p.get("storageLocation") in ("memory", "storage") for p in ps):
            return "unimpl_ref", d.get("name")
    return None


def summaries(r, a, fd, on):
    """fd 본문(안쪽까지)에서 요약되는 호출들."""
    out, st, seen = set(), [(fd, on)], set()
    while st:
        f, path = st.pop()
        if f["id"] in path:
            out.add(("recur", f.get("name")))
            continue
        if f["id"] in seen:
            continue
        seen.add(f["id"])
        for body, ctx in parts_of(a, f):
            for c in descend(body, CALL, []):
                k = kind_of(r, a, c, ctx)
                if k:
                    out.add(k)
        st += [(t, path | {f["id"]}) for _k, t in r.sites(f)[0]]
    return out


rows = []
for rec in list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]:
    t = rec["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]}); rel_of = {o: r for r, o in man["files"].items()}
    for f in rec["functions"]:
        if not f["selected"]:
            continue
        p = f["definition_id"].split("|"); st, ln, _ = (int(x) for x in p[-1].split(":")); rel = rel_of[p[-3]]
        tc = next(c for c in a.contracts[p[-2]] if a.src_file.get(int(c["src"].split(":")[-1])) == rel)
        fd = a.find_function(rel, st, ln); r = R(a, fd, tc)
        row, seen, todo = {"definition_id": f["definition_id"], **{k: [] for k in KS}}, set(), [(fd, frozenset())]
        while todo:
            x, on = todo.pop()
            if x["id"] in seen:
                continue
            seen.add(x["id"]); todo += [(c, on | {x["id"]}) for _k, c in r.sites(x)[0]]
            for body, ctx in parts_of(a, x):
                for c in conds(body):
                    for call in descend(c, CALL, []):
                        got = set()
                        k = kind_of(r, a, call, ctx)
                        if k:
                            got.add(k)
                        q = r.target(call, ctx)
                        if q is not None:
                            got |= summaries(r, a, q, on | {x["id"]})
                        for k, nm in got:
                            if [nm, x.get("name")] not in row[k]:
                                row[k].append([nm, x.get("name")])
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("s_%02d.json" % IDX)).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
