"""(LOG_impl I-174) 쓰는 내부 호출이 식 안 어디에 있는가 — 엔진 없음, solc AST 만, 정적 상한. I-170 의 writes·conds 를 그대로 쓴다.
조건식의 꼴: single = 조건 전체가 그 호출 하나(괄호 포함) — 지금도 한 번만 실행된다. 그 밖(not·compare·logic·other)과 반복문 조건은 여러 번 실행된다.
문장의 꼴(조건식 밖): right_of_logic = && || 의 오른쪽, ternary = 삼항의 갈래, lhs = 대입 왼쪽(index 등)
사용: scan_shapes.py <묶음> <크기>"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
P = D.parent / "I-2026-12-14-170" / "scan_cond_calls.py"
g = {"__file__": str(P), "__name__": "scan"}
exec(compile(P.read_text(encoding="utf-8").split("\nrows = []\n")[0], str(P), "exec"), g)
AC, SP, F, R, descend, man_all, parts_of, conds, writes, IDX, SIZE = (g[k] for k in (
    "AC", "SP", "F", "R", "descend", "man_all", "parts_of", "conds", "writes", "IDX", "SIZE"))
LOOPS = ("WhileStatement", "ForStatement", "DoWhileStatement")


def shape(a, call, root):
    """조건식 root 에서 call 까지 지나는 것 중 가장 바깥 꼴."""
    n = root
    while n.get("nodeType") == "TupleExpression" and len(n.get("components") or []) == 1:
        n = n["components"][0]
    if n["id"] == call["id"]:
        return "single"
    t = n["nodeType"]
    if t == "UnaryOperation" and n["operator"] == "!":
        return "not"
    if t == "BinaryOperation":
        return "logic" if n["operator"] in ("&&", "||") else "compare"
    return "other"


def stmt_spots(a, call, stop):
    out, c, p = set(), call, a.parent.get(call["id"])
    while p is not None and p["id"] not in stop:
        t = p["nodeType"]
        if t == "BinaryOperation" and p["operator"] in ("&&", "||") and p["rightExpression"]["id"] == c["id"]:
            out.add("right_of_logic")
        elif t == "Conditional" and p["condition"]["id"] != c["id"]:
            out.add("ternary")
        elif t == "Assignment" and p["leftHandSide"]["id"] == c["id"]:
            out.add("lhs")
        if t.endswith("Statement") or t in ("Return", "Block"):
            break
        c, p = p, a.parent.get(p["id"])
    return out


rows = []
for rec in list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]:
    t = rec["target"]; man = man_all[t]; u = SP.unit_of(t); root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {o: r for r, o in man["files"].items()}
    for f in rec["functions"]:
        if not f["selected"]:
            continue
        p = f["definition_id"].split("|"); st, ln, _ = (int(x) for x in p[-1].split(":")); rel = rel_of[p[-3]]
        fd = a.find_function(rel, st, ln)
        tc = next(c for c in a.contracts[p[-2]] if a.src_file.get(int(c["src"].split(":")[-1])) == rel)
        r, memo, seen, todo = R(a, fd, tc), {}, set(), [fd]
        row = {"definition_id": f["definition_id"], "name": "%s.%s" % (f["contract"], f["name"]), "cond": [], "stmt": []}
        while todo:
            x = todo.pop()
            if x["id"] in seen:
                continue
            seen.add(x["id"]); todo += [c for _k, c in r.sites(x)[0]]
            for body, ctx in parts_of(a, x):
                in_cond = set()
                loop_conds = {n["condition"]["id"] for n in descend(body, lambda n: n["nodeType"] in LOOPS, []) if n.get("condition")}
                for c in conds(body):
                    for call in descend(c, lambda n: n["nodeType"] == "FunctionCall", []):
                        in_cond.add(call["id"])
                        q = r.target(call, ctx)
                        if q is not None and writes(a, r, q, memo)[0]:
                            s = shape(a, call, c) + ("+loop" if c["id"] in loop_conds else "")
                            row["cond"].append([s, x.get("name"), q.get("name"), a.where(call)["line"]])
                for call in descend(body, lambda n: n["nodeType"] == "FunctionCall", []):
                    if call["id"] in in_cond:
                        continue
                    q = r.target(call, ctx)
                    if q is not None and writes(a, r, q, memo)[0]:
                        for s in stmt_spots(a, call, set()):
                            row["stmt"].append([s, x.get("name"), q.get("name"), a.where(call)["line"]])
        if row["cond"] or row["stmt"]:
            rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("h_%02d.json" % IDX)).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
