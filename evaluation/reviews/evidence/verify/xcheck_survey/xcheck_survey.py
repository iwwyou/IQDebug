"""(다) 정적 전수 조사 독립 대조 — 검증 세션. audit_completeness.Closure(solc AST, 생성기·survey 코드와 무관)를 2,653 함수에 돌려
몇 모양을 따로 센 뒤 survey 행과 함수 단위로 맞춘다. 폐포 깊이는 survey 와 같은 6 으로 둔다."""
import json, sys, collections, time, pathlib
EV = pathlib.Path(r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug\evaluation\reviews\evidence")
sys.path.insert(0, str(EV))
import audit_completeness as A
A.MAXD = 6

class C2(A.Closure):
    def _walk(self, n, depth, ctx):
        if isinstance(n, dict):
            t = n.get("nodeType")
            if t == "FunctionCallOptions" and "value" in (n.get("names") or []):
                self.hits.append(("VALUE", "opts"))
            if t == "NewExpression":
                tn = n.get("typeName") or {}
                ts = (tn.get("typeDescriptions") or {}).get("typeString", "")
                if ts.startswith("contract "):
                    self.hits.append(("NEWC", ts))
        return super()._walk(n, depth, ctx)
    def call(self, n, depth, ctx):
        e = n.get("expression") or {}
        while e.get("nodeType") == "FunctionCallOptions":
            e = e["expression"]
        if n.get("kind") == "functionCall" and e.get("nodeType") == "MemberAccess":
            m = e.get("memberName"); bt = ((e.get("expression") or {}).get("typeDescriptions") or {}).get("typeString", "")
            if m in ("transfer", "send") and bt.startswith("address"):
                self.hits.append(("VALUE", m))
            ref = self.u.nodes.get(e.get("referencedDeclaration"))
            if ref is not None and ref.get("nodeType") == "FunctionDefinition":
                rc = self.u.contract_of(ref["id"]) or {}
                if rc.get("contractKind") == "library" and ref.get("visibility") in ("public", "external"):
                    self.hits.append(("LIBEXT", ref.get("name")))
        return super().call(n, depth, ctx)

tf = json.load(open(A.ROOT / "evaluation/Dataset/target_functions.json", encoding="utf-8"))
sel = [fn["definition_id"] for fl in tf["files"] for fn in (fl.get("functions") or []) if fn.get("selected")]
cache, out, err, t0 = {}, {}, [], time.time()
for i, did in enumerate(sel):
    tgt = did.split("|")[1] if did.split("|")[1] in A.MAN else did.split("|")[0]
    try:
        if tgt not in cache:
            cache.clear(); cache[tgt] = A.U(tgt)
        u = cache[tgt]
        fd, tc = A.find_fn(u, did)
        if fd is None or tc is None:
            err.append((did, "notfound")); continue
        cl = C2(u, fd, tc)
        kinds = collections.Counter(k for k, _ in cl.hits)
        lib_sp = tc.get("contractKind") == "library" and any(p.get("storageLocation") == "storage" for p in fd["parameters"]["parameters"])
        sref = any(p.get("storageLocation") == "storage" for p in fd["parameters"]["parameters"])
        out[did] = {"TRY": kinds["TRY"] > 0, "NEWC": kinds["NEWC"] > 0, "SELF": kinds["SELF"] > 0, "VALUE": kinds["VALUE"] > 0,
                    "LIBEXT": kinds["LIBEXT"] > 0, "LIB_SP": lib_sp, "SREF": sref,
                    "VIS": fd.get("visibility"), "LIB": tc.get("contractKind") == "library", "ASM": kinds["ASM"] > 0}
    except Exception as ex:
        err.append((did, repr(ex)[:200]))
    if i % 300 == 0:
        print(i, round(time.time() - t0), flush=True)
json.dump({"rows": out, "errors": err}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
print("done", len(out), "errors", len(err), round(time.time() - t0))
