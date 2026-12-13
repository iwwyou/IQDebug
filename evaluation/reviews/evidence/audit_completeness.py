"""cases_b completeness(full·partial·unsupported) 독립 점검 — solc AST 만 사용(엔진·생성기 Walk 미사용).
함수 폐포(modifier·내부·라이브러리·super 호출, 깊이 ≤ 10)를 훑어 입력 칸 밖 세계를 읽는 지점을 모은 뒤 케이스 표시와 대조한다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe <this> [--json out.json]
"""
import json, glob, os, sys, collections, pathlib
ROOT = pathlib.Path(r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug")
sys.path.insert(0, str(ROOT / "evaluation" / "Dataset"))
import storage_paths as SP  # 컴파일만(solc --standard-json)

NORM = ROOT / "evaluation" / "Dataset" / "norm_sources"
MAN = json.loads((NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
CB = ROOT / "evaluation" / "Dataset" / "cases_b"
MAXD = 10


class U:
    def __init__(self, target):
        self.man = MAN[target]
        self.unit = SP.unit_of(target)
        self.nodes, self.parent, self.fileidx, self.text = {}, {}, {}, {}
        root = NORM / self.man["id"]
        for rel, s in self.unit.out.get("sources", {}).items():
            a = s.get("ast")
            self.fileidx[s.get("id")] = rel
            p = root / rel
            self.text[rel] = p.read_bytes() if p.exists() else b""
            self._idx(a, None)

    def _idx(self, n, par):
        if isinstance(n, dict):
            if "id" in n and "nodeType" in n:
                self.nodes[n["id"]] = n
                if par is not None:
                    self.parent[n["id"]] = par["id"]
                par = n
            for v in n.values():
                self._idx(v, par)
        elif isinstance(n, list):
            for v in n:
                self._idx(v, par)

    def src(self, n):
        st, ln, fi = (int(x) for x in n["src"].split(":"))
        rel = self.fileidx.get(fi)
        return self.text.get(rel, b"")[st:st + ln].decode("utf-8", "replace") if rel else "?"

    def contract_of(self, nid):
        while nid in self.parent:
            nid = self.parent[nid]
            if self.nodes[nid]["nodeType"] == "ContractDefinition":
                return self.nodes[nid]
        return None


def ptypes(fd):
    return tuple((p.get("typeDescriptions") or {}).get("typeString", "").replace(" storage ref", "").replace(" memory", "")
                 .replace(" calldata", "").replace(" storage pointer", "") for p in fd["parameters"]["parameters"])


class Closure:
    def __init__(self, u, fd, tc):
        self.u, self.tc = u, tc
        self.lin = tc.get("linearizedBaseContracts") or [tc["id"]]
        self.seen = set()
        self.hits = []          # (kind, detail)
        self.where = []         # (kind, fn, depth)
        self.funcs = []
        self.visit_fn(fd, 0, tc)

    def most_derived(self, fd, after=None):
        name, pt = fd.get("name"), ptypes(fd) if fd["nodeType"] == "FunctionDefinition" else None
        lin = self.lin
        if after is not None and after in lin:
            lin = lin[lin.index(after) + 1:]
        for cid in lin:
            c = self.u.nodes.get(cid)
            if not c:
                continue
            for m in c.get("nodes", []):
                if m.get("nodeType") == fd["nodeType"] and m.get("name") == name and (pt is None or ptypes(m) == pt) \
                        and (m.get("body") is not None or m["nodeType"] == "ModifierDefinition" and m.get("body")):
                    return m
        return fd

    def visit_fn(self, fd, depth, ctxc):
        if fd["id"] in self.seen or depth > MAXD:
            return
        self.seen.add(fd["id"])
        c = self.u.contract_of(fd["id"])
        self.funcs.append("%s.%s" % (c["name"] if c else "?", fd.get("name") or fd.get("kind")))
        for mi in fd.get("modifiers") or []:
            ref = self.u.nodes.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
            if ref and ref["nodeType"] == "ModifierDefinition":
                self.visit_fn(self.most_derived(ref), depth + 1, ctxc)
        if fd.get("body"):
            self.walk(fd["body"], depth, fd)

    def walk(self, n, depth, ctx):
        _h0 = len(self.hits)
        self._walk(n, depth, ctx)

    def _walk(self, n, depth, ctx):
        h0 = len(self.hits)
        if isinstance(n, list):
            for v in n:
                self._walk(v, depth, ctx)
            return
        if not isinstance(n, dict):
            return
        t = n.get("nodeType")
        if t in ("InlineAssembly",):
            self.hits.append(("ASM", self.u.src(n)[:60].replace("\n", " ")))
        if t == "TryStatement":
            self.hits.append(("TRY", self.u.src(n)[:60]))
        if t == "NewExpression":
            self.hits.append(("NEW", self.u.src(n)[:60]))
        if t == "MemberAccess" and n.get("memberName") in ("balance", "code", "codehash"):
            et = (n["expression"].get("typeDescriptions") or {}).get("typeString", "")
            if et.startswith("address") or et.startswith("contract"):
                self.hits.append(("BAL", self.u.src(n)[:60]))
        if t == "FunctionCall":
            self.call(n, depth, ctx)
        for k, v in n.items():
            if k in ("typeDescriptions",):
                continue
            if isinstance(v, (dict, list)):
                self._walk(v, depth, ctx)
        c = self.u.contract_of(ctx["id"])
        while len(self.where) < len(self.hits):
            self.where.append(("%s.%s" % (c["name"] if c else "?", ctx.get("name")), depth))

    def used(self, call):
        p = self.u.nodes.get(self.u.parent.get(call["id"]))
        return not (p and p["nodeType"] in ("ExpressionStatement",))

    def call(self, n, depth, ctx):
        if n.get("kind") != "functionCall":
            return
        e = n["expression"]
        while e.get("nodeType") in ("FunctionCallOptions",):
            e = e["expression"]
        et = e.get("nodeType")
        if et == "Identifier":
            ref = self.u.nodes.get(e.get("referencedDeclaration"))
            if ref and ref["nodeType"] == "FunctionDefinition":
                self.visit_fn(self.most_derived(ref), depth + 1, ctx)
            elif e.get("referencedDeclaration", 0) < 0 or ref is None:
                if e.get("name") in ("ecrecover", "blockhash", "gasleft", "selfdestruct", "suicide"):
                    self.hits.append(("BUILTIN", e["name"]))
            elif ref and ref["nodeType"] == "VariableDeclaration":
                self.hits.append(("FNPTR", self.u.src(n)[:60]))
            return
        if et != "MemberAccess":
            return
        mname = e.get("memberName")
        base = e["expression"]
        bt = (base.get("typeDescriptions") or {}).get("typeString", "")
        ref = self.u.nodes.get(e.get("referencedDeclaration"))
        if mname in ("call", "delegatecall", "staticcall", "send", "transfer") and bt.startswith("address"):
            self.hits.append(("LOWLEVEL", self.u.src(n)[:70]))
            return
        if bt.startswith("type(library") or (ref is not None and ref["nodeType"] == "FunctionDefinition"
                                              and (self.u.contract_of(ref["id"]) or {}).get("contractKind") == "library"):
            if ref is not None and ref["nodeType"] == "FunctionDefinition":
                self.visit_fn(ref, depth + 1, ctx)
            return
        if bt.startswith("type(contract super"):
            if ref is not None:
                cur = self.u.contract_of(ctx["id"])
                self.visit_fn(self.most_derived(ref, after=cur["id"] if cur else None), depth + 1, ctx)
            return
        if bt.startswith("type(contract ") or bt.startswith("type(interface"):
            # 기반 이름 호출 B.f() (내부)
            if ref is not None and ref["nodeType"] == "FunctionDefinition":
                self.visit_fn(ref, depth + 1, ctx)
            return
        if bt.startswith("contract ") or bt.startswith("interface "):
            if base.get("nodeType") == "Identifier" and base.get("name") == "this":
                self.hits.append(("SELF", self.u.src(n)[:70]))
                return
            rc = self.u.contract_of(ref["id"]) if ref is not None else None
            kind = (rc or {}).get("contractKind", "?")
            if kind == "contract" and (rc or {}).get("abstract"):
                kind = "abstract"
            mut = ref.get("stateMutability") if ref is not None and ref["nodeType"] == "FunctionDefinition" else \
                ("getter" if ref is not None and ref["nodeType"] == "VariableDeclaration" else "?")
            self.hits.append(("EXT", {"kind": kind, "contract": (rc or {}).get("name"), "fn": mname, "mut": mut,
                                      "used": self.used(n), "recv": self.u.src(base)[:50], "text": self.u.src(n)[:80]}))


def find_fn(u, definition_id):
    parts = definition_id.split("|")
    path, contract, loc = parts[-3], parts[-2], parts[-1]
    st, ln, _ = (int(x) for x in loc.split(":"))
    rel = next((r for r, o in u.man["files"].items() if o == path), None)
    fd = None
    for n in u.nodes.values():
        if n["nodeType"] in ("FunctionDefinition", "ModifierDefinition"):
            s, l, fi = (int(x) for x in n["src"].split(":"))
            if u.fileidx.get(fi) == rel and s == st and l == ln:
                fd = n
                break
    tc = None
    for n in u.nodes.values():
        if n["nodeType"] == "ContractDefinition" and n["name"] == contract:
            s, l, fi = (int(x) for x in n["src"].split(":"))
            if u.fileidx.get(fi) == rel:
                tc = n
    return fd, tc


def main():
    out = []
    cache = {}
    files = sorted(glob.glob(str(CB / "**" / "*.json"), recursive=True))
    for f in files:
        d = json.load(open(f, encoding="utf-8"))
        if "case_kind" not in d:
            continue
        tgt = d["target"]
        if tgt not in cache:
            cache[tgt] = U(tgt)
        u = cache[tgt]
        fd, tc = find_fn(u, d["definition_id"])
        name = d["contract"] + "." + d["function"]
        if fd is None or tc is None:
            out.append({"fn": name, "error": "fn/contract not found"})
            continue
        cl = Closure(u, fd, tc)
        ext_slots = {e["slot"]: e for e in d.get("externals") or []}
        unf = [(x.get("code"), x.get("slot"), x.get("reason")) for x in d.get("unfilled") or []]
        tops = [k for k, v in (d.get("iqdebug") or {}).items() if isinstance(v, dict) and v.get("t") in ("top", "⊤")]
        lib_sp = tc.get("contractKind") == "library" and any(p.get("storageLocation") == "storage" for p in fd["parameters"]["parameters"])
        out.append({"fn": name, "file": os.path.relpath(f, CB), "completeness": d["completeness"],
                    "unsupported_reason": d.get("unsupported_reason"), "engine_check": d.get("engine_check"),
                    "lib_storage_param_ast": lib_sp, "funcs": cl.funcs, "hits": cl.hits, "where": cl.where,
                    "ext_slots": sorted(ext_slots), "unfilled": unf, "iq_tops": tops})
    return out


if __name__ == "__main__":
    res = main()
    p = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    if p:
        json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("cases", len(res), "errors", sum(1 for r in res if "error" in r))
