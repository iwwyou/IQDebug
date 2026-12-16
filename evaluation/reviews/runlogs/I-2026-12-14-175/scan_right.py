"""(LOG_impl I-175) 단락·삼항 안의 내부 호출 — 엔진 없음, solc AST 만, 정적 상한. 조건식과 문장을 모두 본다.
  right_call    && || 의 오른쪽이나 삼항 갈래에 내부 호출이 있다
  right_revert  그중 부른 함수(안쪽까지)에 require·assert·revert 가 있다 — "실행되면 늘 revert" 일 수 있는 곳의 상한. 산술·배열 범위 revert 는 세지 않는다
  both_call     && || 의 양쪽에 내부 호출이 있다 — 왼쪽이 결과를 정하면 오른쪽을 이제 실행하지 않는다
사용: scan_right.py run | scan_right.py <묶음>"""
import json, pathlib, subprocess, sys
D = pathlib.Path(__file__).resolve().parent
if sys.argv[1] == "run":
    for i in range(11):
        p = subprocess.run([sys.executable, __file__, str(i)], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        if p.returncode:
            sys.exit(p.stderr[-800:])
    rows = [r for f in sorted((D / "parts").glob("r_*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    out = {"functions": len(rows), **{k: sum(bool(r[k]) for r in rows) for k in ("right_call", "right_revert", "both_call")}}
    (D / "right_static.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (D / "right_rows.json").write_text(json.dumps([r for r in rows if r["right_call"]], ensure_ascii=False), encoding="utf-8")
    print(out); sys.exit()
P = D.parent / "I-2026-12-14-170" / "scan_cond_calls.py"
sys.argv = [sys.argv[0], sys.argv[1], "40"]
g = {"__file__": str(P), "__name__": "scan"}
exec(compile(P.read_text(encoding="utf-8").split("\nrows = []\n")[0], str(P), "exec"), g)
AC, SP, F, R, descend, man_all, parts_of, IDX, SIZE = (g[k] for k in ("AC", "SP", "F", "R", "descend", "man_all", "parts_of", "IDX", "SIZE"))
CALL = lambda n: n["nodeType"] == "FunctionCall"


def can_revert(r, fd):
    seen, st = set(), [fd]
    while st:
        f = st.pop()
        if f["id"] not in seen:
            seen.add(f["id"])
            s, info = r.sites(f)
            if info["fail"]:
                return True
            st += [t for _k, t in s]
    return False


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
        row, seen, todo = {"definition_id": f["definition_id"], "right_call": 0, "right_revert": 0, "both_call": 0}, set(), [fd]
        while todo:
            x = todo.pop()
            if x["id"] in seen:
                continue
            seen.add(x["id"]); todo += [c for _k, c in r.sites(x)[0]]
            for body, ctx in parts_of(a, x):
                inner = lambda e: [q for q in (r.target(c, ctx) for c in descend(e, CALL, [])) if q is not None]
                for n in descend(body, lambda n: n["nodeType"] == "Conditional" or (n["nodeType"] == "BinaryOperation" and n["operator"] in ("&&", "||")), []):
                    sides = [n["rightExpression"]] if n["nodeType"] == "BinaryOperation" else [n["trueExpression"], n["falseExpression"]]
                    hit = [q for s in sides for q in inner(s)]
                    row["right_call"] += bool(hit)
                    row["right_revert"] += any(can_revert(r, q) for q in hit)
                    row["both_call"] += n["nodeType"] == "BinaryOperation" and bool(hit) and bool(inner(n["leftExpression"]))
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("r_%02d.json" % IDX)).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
