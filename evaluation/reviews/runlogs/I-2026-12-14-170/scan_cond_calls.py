"""(LOG_impl I-170) 조건식 안의 내부 호출 정적 집계 — 엔진 없음, solc AST 만. 정적 상한(도달 불가 포함).
조건식 = if·while·for·do-while 조건, require·assert 첫 인자(삼항은 조건 노드가 아니라 뺀다). 대상 함수와 닿는 callee(modifier 포함)를 모두 본다.
  cond_call      조건식에서 내부 함수를 부른다(본문으로 들어가는 것)
  cond_write     그중 부른 함수(안쪽 호출까지)가 상태변수를 쓴다 — 쓰기가 여러 번 적용될 수 있는 자리
  cond_accum     그중 옛 값에 기대는 쓰기(복합 대입·++·--·push·pop·오른쪽에서 같은 상태변수를 읽는 대입)가 있다 — 다시 적용하면 값이 달라진다
사용: scan_cond_calls.py <묶음> <크기> (scan_paths.py 의 R 을 빌린다)"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
P = D.parent / "I-2026-12-14-168" / "scan_paths.py"
IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
g = {"__file__": str(P), "__name__": "scan"}
exec(compile(P.read_text(encoding="utf-8").split("\nrows = []\n")[0], str(P), "exec"), g)
AC, SP, F, R, descend, man_all = g["AC"], g["SP"], g["F"], g["R"], g["descend"], g["man_all"]


def parts_of(a, fd):
    out = [(fd.get("body"), fd)]
    for mi in fd.get("modifiers") or []:
        md = a.nodes.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
        if md is not None and md.get("nodeType") == "ModifierDefinition":
            out.append((md.get("body"), md))
    return out


def conds(body):
    for n in descend(body, lambda n: n["nodeType"] in ("IfStatement", "WhileStatement", "ForStatement", "DoWhileStatement"), []):
        if n.get("condition"):
            yield n["condition"]
    for n in descend(body, lambda n: n["nodeType"] == "FunctionCall", []):
        e = n.get("expression") or {}
        if e.get("nodeType") == "Identifier" and e.get("name") in ("require", "assert") and n.get("arguments"):
            yield n["arguments"][0]


def state_of(a, e):
    """식의 뿌리가 상태변수면 그 선언 id."""
    while isinstance(e, dict):
        t = e.get("nodeType")
        if t == "Identifier":
            d = a.nodes.get(e.get("referencedDeclaration")) or {}
            return d.get("id") if d.get("stateVariable") else None
        e = e.get("baseExpression") or e.get("expression") if t in ("IndexAccess", "MemberAccess") else None
    return None


def writes(a, r, fd, memo):
    """(쓴다, 누적 쓰기) — 닿는 callee 까지. 지역 storage 포인터·storage 파라미터를 거친 쓰기는 '쓴다' 로만 센다."""
    seen, st, w, acc = set(), [fd], False, False
    if fd["id"] in memo:
        return memo[fd["id"]]
    while st:
        f = st.pop()
        if f["id"] in seen:
            continue
        seen.add(f["id"])
        st += [t for _k, t in r.sites(f)[0]]
        for body, _c in parts_of(a, f):
            for n in descend(body, lambda n: n["nodeType"] in ("Assignment", "UnaryOperation", "FunctionCall"), []):
                t = n["nodeType"]
                if t == "Assignment":
                    lhs = n["leftHandSide"]
                    for x in (lhs.get("components") or [lhs]) if lhs.get("nodeType") == "TupleExpression" else [lhs]:
                        s = state_of(a, x)
                        ptr = x is not None and x.get("nodeType") in ("MemberAccess", "IndexAccess") and "storage" in str(
                            ((x.get("expression") or x.get("baseExpression") or {}).get("typeDescriptions") or {}).get("typeString"))
                        if s is None and not ptr:
                            continue
                        w = True
                        rd = s is not None and any(state_of(a, i) == s for i in descend(n["rightHandSide"], lambda q: q["nodeType"] == "Identifier", []))
                        acc = acc or n.get("operator") != "=" or rd
                elif t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete") and state_of(a, n.get("subExpression")) is not None:
                    w = True
                    acc = acc or n["operator"] != "delete"
                elif t == "FunctionCall":
                    e = n.get("expression") or {}
                    if e.get("nodeType") == "MemberAccess" and e.get("memberName") in ("push", "pop") and "storage" in str(
                            ((e.get("expression") or {}).get("typeDescriptions") or {}).get("typeString")):
                        w = acc = True
    memo[fd["id"]] = (w, acc)
    return w, acc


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
        r, memo = R(a, fd, tc), {}
        seen, todo, row, ex = set(), [fd], {"definition_id": f["definition_id"], "cond_call": 0, "cond_write": 0, "cond_accum": 0}, []
        while todo:
            x = todo.pop()
            if x["id"] in seen:
                continue
            seen.add(x["id"])
            todo += [c for _k, c in r.sites(x)[0]]
            for body, ctx in parts_of(a, x):
                for c in conds(body):
                    for call in descend(c, lambda n: n["nodeType"] == "FunctionCall", []):
                        q = r.target(call, ctx)
                        if q is None:
                            continue
                        w, acc = writes(a, r, q, memo)
                        row["cond_call"] += 1; row["cond_write"] += w; row["cond_accum"] += acc
                        if w:
                            ex.append("%s %s L%s accum=%s" % (x.get("name"), q.get("name"), a.where(call)["line"], acc))
        row["where"] = sorted(set(ex))
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("c_%02d.json" % IDX)).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
