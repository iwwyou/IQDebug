"""(LOG_impl I-108, 검증 세션 요청 1 — 분석만, 생성기 불변) b10 파일럿에서 남은 멈춤 7 함수: 멈춘 자리(baseline b10_ga100 revert_location)의
검사·산술 자리를 z3_ast 번역기로 다시 옮겨 opaque(번역 못 한 잎)의 사유와 그 잎의 원문을 찍는다. 변수 = 케이스 iqdebug 키(실제 칸 집합)."""
import json, sys, pathlib, glob
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC
STOPS = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))   # [{contract, function, file, line}]
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
cases = {}
for f in glob.glob(str(REPO / "evaluation/Dataset/cases_b10/*/*.json")):
    if f.endswith("manifest.json"):
        continue
    c = json.loads(open(f, encoding="utf-8").read())
    cases[(c["contract"], c["function"])] = c


class Tr2(ZA.Tr):
    """opaque 잎마다 (사유, 원문)을 모은다."""
    def tree(self, n, sub, snap, written, whys, depth=0):
        k0 = len(whys)
        t = super().tree(n, sub, snap, written, whys, depth)
        if isinstance(t, dict) and t.get("t") == "opaque" and len(whys) > k0:
            self.leaves.append((t["why"], AC._raw(n) if isinstance(n, dict) else "?", n.get("nodeType") if isinstance(n, dict) else None))
        return t


def show(t):
    if not isinstance(t, dict):
        return str(t)
    k = t.get("t")
    if k == "lit":
        return t["v"]
    if k == "ref":
        return t["label"]
    if k == "opaque":
        return "<?%s>" % t["why"]
    if k == "bin":
        return "(%s %s %s)" % (show(t["l"]), t["op"], show(t["r"]))
    if k in ("not", "neg"):
        return "%s%s" % ("!" if k == "not" else "-", show(t["a"]))
    if k == "cast":
        return "%s(%s)" % (t["type"], show(t["a"]))
    return str(t)


out = []
for s in STOPS:
    c = cases[(s["contract"], s["function"])]
    did = c["definition_id"]
    r = next(x for x in F.selected_files() if any(f["definition_id"] == did for f in x["functions"]))
    man = man_all[r["target"]]; u = SP.unit_of(r["target"]); root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    w = AC.function_walk(ast, did, rel_of)
    keys = set(c["iqdebug"])
    fixed = set(ZA.CTX) | {"msg.sender", "this", "tx.origin", "msg.value"}
    src = (root / s["file"]).read_text(encoding="utf-8").splitlines()
    rec = {"function": "%s.%s" % (s["contract"], s["function"]), "stop": "%s:%d" % (s["file"], s["line"]),
           "stop_src": src[s["line"] - 1].strip(), "items": []}
    for mode, isv in (("slots", lambda k: k in keys), ("any_entry", lambda k: True)):
        tr = Tr2(w, isv, fixed); tr.leaves = []
        for ch in w.checks:
            if ch["where"]["file"].endswith(s["file"]) and abs(ch["where"]["line"] - s["line"]) <= s.get("near", 1):
                whys = []; tr.leaves = []
                t = tr.tree(ch["cond"], ch["subst"], ch["snap"], ch["written"], whys)
                rec["items"].append({"mode": mode, "what": "check", "kind": ch["kind"], "branch": ch["branch"], "line": ch["where"]["line"],
                                     "tree": show(t), "opaque": sorted(set(tr.leaves))})
        for a in w.arith:
            if a["where"]["file"].endswith(s["file"]) and abs(a["where"]["line"] - s["line"]) <= s.get("near", 0):
                tr.leaves = []
                t, why = ZA._arith_tree(a, tr)
                rec["items"].append({"mode": mode, "what": "arith", "op": a["op"], "ts": a["ts"], "line": a["where"]["line"],
                                     "result": why or "translated", "tree": show(t) if t else None, "opaque": sorted(set(tr.leaves))})
    rec["case_z3"] = {k: c["base_point"]["z3"].get(k) for k in ("status", "soft_sat", "soft_total", "unsat", "changed")}
    out.append(rec)
pathlib.Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
for rec in out:
    print("==", rec["function"], rec["stop"], "|", rec["stop_src"][:110])
    for it in rec["items"]:
        print("   ", it["mode"], it["what"], it.get("kind") or it.get("op"), it.get("branch", it.get("result")), it["line"], (it["tree"] or "")[:160])
        for o in it["opaque"][:6]:
            print("        ?", o)
