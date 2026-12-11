import collections, json, os, sys
ROOT = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug"
DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import gen_cases as G, ast_conds as AC, f0_measure as F
hits = collections.defaultdict(list)
orig = AC.Walk._callee
def patched(self, call, ctx_fn):
    r = orig(self, call, ctx_fn)
    e = call.get("expression") or {}
    if r is None and call.get("kind") in (None, "functionCall") and e.get("nodeType") == "MemberAccess":
        d = self.ast.nodes.get(e.get("referencedDeclaration"))
        base = e.get("expression") or {}
        if d is not None and d.get("nodeType") == "FunctionDefinition" and d.get("body"):
            dc = self.ast.contract_of(d)
            bd = self.ast.nodes.get(base.get("referencedDeclaration"))
            is_typename = bd is not None and bd.get("nodeType") == "ContractDefinition"
            if dc is not None and dc.get("contractKind") == "contract" and not is_typename and base.get("name") not in ("this", "super"):
                w = self.ast.where(call)
                hits[self._key].append({"callee": "%s.%s" % (dc.get("name"), d.get("name")), "mut": d.get("stateMutability"),
                                        "line": w.get("line"), "file": w.get("file")})
    return r
AC.Walk._callee = patched
man_all = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
defs = {l.strip() for l in open(os.path.join(DS, "pilot_defs.txt"), encoding="utf-8") if l.strip()}
n = 0
for r in F.selected_files():
    fs = [f for f in r["functions"] if f["definition_id"] in defs]
    if not fs:
        continue
    target = r["target"]
    ast, rel_of = G._ast_for(target, man_all[target])
    if ast is None:
        print("NOAST", target); continue
    for f in fs:
        n += 1
        AC.Walk._key = "%s.%s" % (f["contract"], f["name"])
        try:
            AC.function_walk(ast, f["definition_id"], rel_of)
        except Exception as ex:
            print("ERR", f["name"], ex)
print("walked", n)
print("functions with cross-instance contract calls:", len(hits))
for k, v in hits.items():
    uniq = sorted({(x["callee"], x["mut"]) for x in v})
    print(" ", k, uniq)
