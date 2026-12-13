"""B-140: survey v1→v2 에서 A20 에서 빠진 함수의 X 뿌리 분류, A24 에서 빠진 함수의 검사 식 출력(읽기만)."""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
SURV = os.path.join(HERE, "..", "..", "..", "baselines", "survey")
sys.path.insert(0, SURV)
import shape_survey as S
import shapes_a as A
R = os.path.join(SURV, "results")
def load(n):
    return {r["definition_id"]: r for r in map(json.loads, open(os.path.join(R, n), encoding="utf-8"))}
a, b = load("full_survey.jsonl"), load("full_survey_v2.jsonl")
_, man = S.load_selection()
def gone(shape):
    return [x for x in a if shape in a[x]["flags"] and shape not in b[x]["flags"]]
cache = {}
def ctx(did):
    tid, ap, s, l, contract = S.locate(did, man)
    if tid not in cache:
        d = os.path.join(S.C.WORK, tid, "survey")
        asts, sizes, links = S.load_out(d)
        cache.clear(); cache[tid] = (asts, S.Index(asts))
    asts, idx = cache[tid]
    fd = next(x for x in A._walk(asts[ap]) if x.get("nodeType") == "FunctionDefinition" and x["src"].startswith(f"{s}:{l}:"))
    return idx, fd
def node_at(idx, src):
    return next((x for x in idx.by_id.values() if x.get("src") == src), None)
def root(e):
    e = A._strip_conv(e) or {}
    while e.get("nodeType") in ("MemberAccess", "IndexAccess"):
        e = A._strip_conv(e.get("expression") or e.get("baseExpression")) or {}
    return e
def classify(idx, fd, cnode):
    lens = [y for y in A._walk(cnode) if y.get("nodeType") == "MemberAccess" and y.get("memberName") == "length"]
    if not lens:
        return "no_length_node"
    X = lens[0].get("expression")
    if A._len_kind(A._type(X)) is None:
        return "type_excluded(bytesN·정적배열)"
    r = root(X)
    if r.get("nodeType") == "FunctionCall":
        return "call_expr"
    if r.get("nodeType") != "Identifier":
        return "other_expr:" + str(r.get("nodeType"))
    rid = r.get("referencedDeclaration")
    if rid is None or rid < 0:
        return "global(msg.data 등)"
    d = idx.by_id.get(rid) or {}
    if d.get("stateVariable"):
        return "state_var(?)"
    par = idx.by_id.get(idx.parent.get(rid)) or {}
    gp = idx.by_id.get(idx.parent.get(par.get("id"))) or {}
    if par.get("nodeType") == "VariableDeclarationStatement":
        iv = A._strip_conv(par.get("initialValue")) or {}
        if iv.get("nodeType") == "FunctionCall":
            return "local=call_result"
        return "local=" + str(iv.get("nodeType"))
    if par.get("nodeType") == "ParameterList":
        if gp.get("nodeType") == "TryCatchClause":
            return "catch_param"
        if gp.get("id") == fd.get("id"):
            return "target_param(?)" if par.get("id") == (fd.get("parameters") or {}).get("id") else "target_return_var"
        return "callee_param(" + ("return" if par.get("id") == (gp.get("returnParameters") or {}).get("id") else "param") + ")"
    return "other_decl:" + str(par.get("nodeType"))
out = {}
c = collections.Counter(); ex = {}
for did in gone("A20_length_vs_constant"):
    idx, fd = ctx(did)
    k = classify(idx, fd, node_at(idx, a[did]["flags"]["A20_length_vs_constant"]["src"][0]))
    c[k] += 1; ex.setdefault(k, (a[did]["tid"], a[did]["name"]))
out["A20_gone"] = {"n": sum(c.values()), "by_root": dict(c.most_common()), "example": ex}
rows = []
for did in gone("A24_cmp_input_vs_input"):
    idx, fd = ctx(did)
    for src in a[did]["flags"]["A24_cmp_input_vs_input"]["src"]:
        cn = node_at(idx, src)
        rows.append({"tid": a[did]["tid"], "name": a[did]["name"], "src": src, "nodeType": cn.get("nodeType")})
out["A24_gone"] = rows
print(json.dumps(out, ensure_ascii=False, indent=1))
