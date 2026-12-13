"""(I-75, (b) immutable 공급 점검) 파일럿 케이스마다 배포 계약(선형화)의 immutable 을 정적으로 분류한다 — solc AST 만(엔진 없음).
칸: name · declared_in · init(초기화 갈래) · read(대상 함수 폐포가 읽음, ast_conds Walk.reads — 깊이 제한 안) · in_case(케이스 state 줄) · value(상수식이면 AST 값).
init 갈래: const_expr(선언 초기식이 상수식, 재대입 없음) · self(선언 `= address(this)`) · decl_other(선언 초기식이 상수 아님, 재대입 없음) ·
           ctor(생성자 등에서 대입 — rhs 꼴을 ctor_rhs 에: param·computed·msg_sender·self·const·other)
사용: immutable_audit.py <케이스 폴더> <출력 json>"""
import collections, glob, json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset"); sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, gen_cases as G, ast_conds as AC

CASES, OUT = sys.argv[1], sys.argv[2]
man_all = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
cases = []
for f in sorted(glob.glob(os.path.join(CASES, "*", "*.json"))):
    c = json.load(open(f, encoding="utf-8"))
    if isinstance(c, dict) and "case_kind" in c:
        cases.append(c)


def rhs_kind(ast, x, ctor_params):
    t = (x or {}).get("nodeType")
    if t == "FunctionCall" and x.get("kind") == "typeConversion" and x.get("arguments"):
        return rhs_kind(ast, x["arguments"][0], ctor_params)
    if t == "Identifier":
        if x.get("name") == "this":
            return "self"
        d = ast.nodes.get(x.get("referencedDeclaration")) or {}
        if d.get("id") in ctor_params:
            return "param"
        if d.get("constant"):
            return "const"
        return "state_or_local"
    if t == "MemberAccess" and (x.get("expression") or {}).get("name") == "msg" and x.get("memberName") == "sender":
        return "msg_sender"
    if t in ("Literal",):
        return "const"
    if t == "FunctionCall":
        return "computed"
    if AC.const_value(ast, x) is not None:
        return "const"
    return "other"


out = []
cache = {}
for c in cases:
    tgt = c["target"]
    if tgt not in cache:
        man = man_all.get(tgt)
        cache[tgt] = G._ast_for(tgt, man)
    ast, rel_of = cache[tgt]
    w = AC.function_walk(ast, c["definition_id"], rel_of)
    if w is None:
        out.append({"case": c["case_id"], "status": "walk_none"})
        continue
    tc = w.tc
    assigns = collections.defaultdict(list)
    for x in ast.nodes.values():
        if x.get("nodeType") == "Assignment":
            lhs = x.get("leftHandSide") or {}
            ids = []
            if lhs.get("nodeType") == "TupleExpression":
                comps = lhs.get("components") or []
                for i, cc in enumerate(comps):
                    if cc:
                        ids.append((cc.get("referencedDeclaration"), None))
                for rid, _ in ids:
                    assigns[rid].append(("tuple", x))
            else:
                assigns[lhs.get("referencedDeclaration")].append(("single", x))
    consts = AC.contract_constants(ast, tc)
    in_case = {r.get("path"): r for r in c.get("state") or [] if r.get("immutable")}
    rows = []
    for cid in tc.get("linearizedBaseContracts") or [tc["id"]]:
        cn = ast.nodes.get(cid) or {}
        cf = next((x for x in cn.get("nodes", []) if x.get("nodeType") == "FunctionDefinition" and x.get("kind") == "constructor"), None)
        for d in cn.get("nodes", []):
            if d.get("nodeType") != "VariableDeclaration" or d.get("mutability") != "immutable":
                continue
            asg = assigns.get(d["id"]) or []
            if asg:
                init = "ctor"
                kinds = []
                for form, a in asg:
                    fn = ast.parent.get(a["id"])
                    while fn is not None and fn.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
                        fn = ast.parent.get(fn["id"])
                    cps = {p["id"] for p in ((fn or {}).get("parameters") or {}).get("parameters", [])}
                    kinds.append("computed" if form == "tuple" else rhs_kind(ast, a.get("rightHandSide"), cps))
                ctor_rhs = sorted(set(kinds))
            elif d.get("value") is not None:
                v = d["value"]
                if (v.get("nodeType") == "FunctionCall" and v.get("kind") == "typeConversion" and v.get("arguments")
                        and v["arguments"][0].get("nodeType") == "Identifier" and v["arguments"][0].get("name") == "this"):
                    init = "self"
                elif d["name"] in consts:
                    init = "const_expr"
                else:
                    init = "decl_other"
                ctor_rhs = None
            else:
                init, ctor_rhs = "unassigned", None
            rows.append({"name": d["name"], "declared_in": cn.get("name"), "type": (d.get("typeDescriptions") or {}).get("typeString"),
                         "init": init, "ctor_rhs": ctor_rhs, "read": d["name"] in w.reads, "in_case": d["name"] in in_case,
                         "value": consts.get(d["name"]) if init == "const_expr" else None,
                         "init_text": AC._raw(d["value"])[:120] if d.get("value") is not None else None})
    if rows:
        out.append({"case": c["case_id"], "contract": c["contract"], "function": c["function"], "completeness": c["completeness"],
                    "unsupported_reason": c.get("unsupported_reason"), "immutables": rows})
summ = collections.Counter()
for o in out:
    for r in o.get("immutables", []):
        summ[(r["init"], r["read"], r["in_case"])] += 1
res = {"functions_with_immutables": sum(1 for o in out if o.get("immutables")),
       "functions_read_missing": [o["contract"] + "." + o["function"] for o in out
                                  if any(r["read"] and not r["in_case"] for r in o.get("immutables", []))],
       "by_init_read_incase": {"%s|read=%s|in_case=%s" % k: n for k, n in sorted(summ.items())}}
json.dump({"summary": res, "functions": out}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
