"""첫 관찰 지점 파일 — 기준 실행 기록에서 함수마다 "대상 본문의 루프 밖에서 마지막으로 실행된, 볼 변수가 있는 문장" 을 뽑는다(사용자 결정 2026-12-17).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/time_points.py --out FILE.jsonl [--ids FILE] RUN...
  RUN = harness/results/exec/<RUN>.jsonl. 케이스 폴더는 실행 meta 의 cases_dir. 엔진·anvil·forge 없음(빌드 폴더의 AST 만 읽는다).
출력 한 줄(evaluation/measure/TIME_DESIGN.md §3 형식 + 확인용 칸):
  {"case_id", "point": {"file", "line", "vars"} | null, "reason", "stmt": 문장 id, "offset": [시작, 길이], "end_line", "kind": AST 종류, "reads": [{"var", "expr", "type", "state"}], "insert": "before" | "wrap_else_if"}
- 직후의 값(2026-12-21, 검증 세션 요청): point.after_vars = 볼 변수 + 그 문장이 선언하는 변수. after_reads 는 그것을 읽을 식, after_insert 는 console.log 를 문장 뒤에 넣을 바이트 위치(문장을 끝내는 세미콜론 다음) 또는 null 과 까닭 after_reason.
- 정본의 끝점(사용자 결정 2026-12-21 "그렇게 하자"): 문장을 실행한 뒤에 읽고, 실제 실행이 그 문장에서 끝났으면 직전에 읽는다. 끝났는가(ended)는 문장의 종류가 아니라 기준 실행으로 정한다:
  return 이거나, 실행이 되돌렸고 그 문장 뒤에 실행된 대상 본문의 문장이 없음. 지점 뒤에 볼 변수가 없는 문장(예: revert())이 더 실행됐으면 지점의 문장은 끝까지 실행된 것이다. ended_by = 까닭.
- 볼 변수 = 문장이 읽거나 쓰는 파라미터·지역·상태변수. 그 문장에서 선언되는 변수와 constant 는 뺀다. 이름 있는 반환 변수는 넣는다. if·try 는 조건식·호출식만 본다.
- 읽을 식이 없는 변수: 배열·struct 전체는 변수 하나로 읽는다(whole. 디버거의 vars, console.logBytes(abi.encode(x))). mapping 은 칸을 식으로 정할 수 없으면(열쇠 안에 호출이 있음 등) 값 하나로 보일 것이 없으므로
  네 도구 모두에서 읽을 목록에서 빼고 left_out 에 적는다.
- 루프문의 머리는 루프 안. 문장이 두 번 이상 실행됐거나(visits > 1) 같은 줄에서 먼저 실행된 본문 문장이 있으면 reason 에 적고 지점을 둔다(첫 번째 멈춤이 직전이라는 보장이 깨진다).
- line 은 norm_sources 파일의 줄이다. 그 파일에서 문장의 바이트가 빌드 사본과 같은지 확인하고 다르면 멈춘다.
"""
import argparse, collections, glob, json, os, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import harness_sel as HS      # noqa: E402  (B-436 — IQ_HARNESS, 기본 harness/)
HARNESS = HS.HARNESS
sys.path.insert(0, str(HARNESS))
import case_v2 as V, exec_record as X                      # noqa: E402
LOOPS = {"ForStatement", "WhileStatement", "DoWhileStatement"}
BLOCKS = {"Block", "UncheckedBlock"}


def asts(bk):
    res = {}
    for fp in glob.glob(str(HARNESS / "work" / bk[0] / "exec_v2" / bk[1] / "out" / "*" / "*.json")):
        with open(fp, encoding="utf-8") as f:
            a = json.load(f).get("ast")
        if a:
            res[a["absolutePath"]] = a
    return res


def walk(n, loop=False, parent=None):
    if isinstance(n, dict):
        yield n, loop, parent
        inner = loop or n.get("nodeType") in LOOPS
        for v in n.values():
            if isinstance(v, (dict, list)):
                yield from walk(v, inner, n if "nodeType" in n else parent)
    elif isinstance(n, list):
        for v in n:
            yield from walk(v, loop, parent)


def seen(idx, st):
    """문장 자신의 식에 나오는 볼 변수 이름(안쪽 문장은 뺌)."""
    t = st["nodeType"]
    if t in BLOCKS or t == "InlineAssembly" or t in LOOPS:
        return []
    part = st.get("condition") if t == "IfStatement" else st.get("externalCall") if t == "TryStatement" else st
    r = set()
    for n, _, _ in walk(part):
        if n.get("nodeType") == "Identifier":
            d = idx.by_id.get(n.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and not d.get("constant") and d.get("mutability") != "constant":
                r.add(d["name"])
    return sorted(r)


def own(st):
    t = st["nodeType"]
    return st.get("condition") if t == "IfStatement" else st.get("externalCall") if t == "TryStatement" else st


def is_value_type(ts):
    return "[" not in ts and ts.split()[0].split("(")[0] not in ("mapping", "struct", "function", "tuple", "type", "string", "bytes", "module", "library")


def reads(idx, st, norm):
    """디버거의 print 와 console.log 에 넘길 식. 값 타입·string·bytes 변수는 이름 그대로, 참조 변수는 그 문장이 쓰는 칸(vars.x, m[k]) 가운데
    index 안에 호출·대입이 없는 것. 쓸 식이 없으면 expr = null. 원문은 norm_sources 의 바이트에서 자른다."""
    ids, chains = {}, {}
    def root(e):
        t, calls = e.get("nodeType"), False
        while t in ("IndexAccess", "MemberAccess"):
            if t == "IndexAccess":
                calls |= any(m.get("nodeType") in ("FunctionCall", "Assignment", "UnaryOperation", "FunctionCallOptions") for m, _, _ in walk(e.get("indexExpression") or {}))
            e = e.get("baseExpression") or e.get("expression") or {}
            t = e.get("nodeType")
        d = idx.by_id.get(e.get("referencedDeclaration")) if t == "Identifier" else None
        return (None if calls else d)
    for n, _, _ in walk(own(st)):
        t = n.get("nodeType")
        if t == "Identifier":
            d = idx.by_id.get(n.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and not d.get("constant") and d.get("mutability") != "constant":
                ids[d["id"]] = d
        elif t in ("IndexAccess", "MemberAccess"):
            ts, d = n["typeDescriptions"].get("typeString") or "", root(n)
            if d and ts and is_value_type(ts):
                s, ln, _ = X._src(n)
                chains.setdefault(d["id"], {})[" ".join(norm[s:s + ln].decode("utf-8", "replace").split())] = ts
    out = []
    for i, d in sorted(ids.items(), key=lambda x: x[1]["name"]):
        ts = d["typeDescriptions"]["typeString"]
        if is_value_type(ts) or ts.split()[0] in ("string", "bytes") and "[" not in ts:
            out.append({"var": d["name"], "expr": d["name"], "type": ts, "state": bool(d.get("stateVariable")), "_decl": d["id"]})
        else:
            m = members(idx, d)
            out += [{"var": d["name"], "expr": e, "type": t, "state": bool(d.get("stateVariable"))} for e, t in sorted(chains.get(i, {}).items())] or \
                [{"var": d["name"], "expr": None, "type": ts, "state": bool(d.get("stateVariable")), **({} if m is None else {"members": m})}]
    return out


def has_map(idx, tn, seen=frozenset()):
    """타입 이름 노드가 mapping 을 품는가(struct 멤버·배열 원소를 따라감). 그런 값은 abi.encode 할 수 없다."""
    t = (tn or {}).get("nodeType")
    if t == "Mapping": return True
    if t == "ArrayTypeName": return has_map(idx, tn.get("baseType"), seen)
    if t == "UserDefinedTypeName":
        r = tn.get("referencedDeclaration"); sd = idx.by_id.get(r) or {}
        if sd.get("nodeType") == "StructDefinition" and r not in seen:
            return any(has_map(idx, m.get("typeName"), seen | {r}) for m in sd.get("members") or [])
    return False


def members(idx, d):
    """mapping 을 품은 struct 변수: console 로 찍을 수 있는 멤버(mapping 을 품지 않은 것)의 이름. 그런 struct 의 배열 = [](찍을 수 없음).
    mapping 을 품지 않으면 None(통째로 찍는다). B-2026-12-15-280 의 W3b 준비 실패."""
    tn = d.get("typeName") or {}
    if not has_map(idx, tn): return None
    sd = idx.by_id.get(tn.get("referencedDeclaration")) or {} if tn.get("nodeType") == "UserDefinedTypeName" else {}
    return [m["name"] for m in sd.get("members") or [] if not has_map(idx, m.get("typeName"))] if sd.get("nodeType") == "StructDefinition" else []


def cells(idx, r, rd, contract):
    """실제 실행에 그 칸의 값이 놓였는가(검증 B-2026-12-15-282·285). 이름 그대로 읽는 상태변수만 정한다: 대상 계약의 storageLayout 에서 그 선언(astId)의 slot 을 찾아
    넣는 계획의 대상 계정 storage(prestate) 에 그 slot 이 있는지 본다. 계획은 기준 실행이 읽은 칸만 놓으므로, 읽지 않았거나 쓰기만 한 칸은 실제 실행의 처음 값이 0 이고
    도구가 찍는 값이 입력과 무관하다(지점이 쓰기 뒤라 견줄 수 있는 경우도 빼는 보수적인 쪽). 정할 수 없으면(멤버·원소 식, 배치를 못 찾음) cell = None."""
    plan = json.loads((HARNESS / "results" / "exec" / r["inject_plan"]["file"]).read_text(encoding="utf-8"))
    tgt = plan["target"].lower()
    lay = collections.defaultdict(set)
    for fp in glob.glob(str(HARNESS / "work" / r["build_key"][0] / "exec_v2" / r["build_key"][1] / "out" / "*" / "*.json")):
        with open(fp, encoding="utf-8") as f:
            j = json.load(f)
        if pathlib.Path(fp).stem != ("__H" if r["harness"] else contract): continue
        for s in (j.get("storageLayout") or {}).get("storage") or []: lay[s["astId"]].add(int(s["slot"]))
    placed = {int(s, 16) for s in ((plan["prestate"].get(tgt) or {}).get("storage") or {})}
    for x in rd:
        sl = lay.get(x.pop("_decl", None))
        x["cell"] = {"slot": min(sl), "placed_by_plan": min(sl) in placed} if x["state"] and x["expr"] == x["var"] and sl and len(sl) == 1 else None
    return rd


def declared(st):
    """문장이 선언하는 변수(선언 노드). 이름 없는 자리는 뺀다."""
    return [d for d in st.get("declarations") or [] if d and d.get("name")] if st["nodeType"] == "VariableDeclarationStatement" else []


def after(n, s, ln, norm):
    """문장 뒤에 넣을 자리 → (바이트 위치 | None, 까닭 | None)."""
    e = n.get("expression") or {}
    if n["nodeType"] in ("Return", "RevertStatement", "Break", "Continue"):
        return None, "문장 뒤로 가지 않음(" + n["nodeType"] + ")"
    if n["nodeType"] == "ExpressionStatement" and e.get("nodeType") == "FunctionCall" and (e.get("expression") or {}).get("name") == "revert":
        return None, "문장 뒤로 가지 않음(revert)"
    if n["nodeType"] in ("IfStatement", "TryStatement"):
        return None, "조건식이라 앞만 봄"
    return norm.index(b";", s + ln - 1) + 1, None


def ended(n, sid, seq, r, idx, fd):
    """실제 실행이 이 문장에서 끝났는가 → (예/아니오, 까닭)."""
    if n["nodeType"] == "Return":
        return True, "return"
    if r["exit"]["kind"] == "normal" or seq[-1]["id"] != sid:
        return False, None
    ids = [s["id"] for s in r["statements"]]
    span = [tuple(map(int, m["src"].split(":")))[:2] for x in fd.get("modifiers") or [] for m in [idx.by_id.get(x["modifierName"].get("referencedDeclaration")) or {}] if m.get("nodeType") == "ModifierDefinition"]
    if any(a <= int(i.rsplit(":", 2)[1]) < a + l for i in ids[ids.index(sid) + 1:] for a, l in span):
        return False, "본문 뒤의 modifier 에서 되돌림"
    e = (n.get("expression") or {}).get("expression") or {}
    mine = r["statements"][-1]["id"] == sid
    return True, ("require·assert 실패" if e.get("name") in ("require", "assert") else "revert" if n["nodeType"] == "RevertStatement" or e.get("name") == "revert" else "문장 안의 되돌림(넘침 등)") if mine else "부른 함수나 modifier 안에서 되돌림"


def point(r, case):
    if not all(v["ok"] for v in r["H"].values()):
        return {"point": None, "reason": "no_baseline_run"}
    idx = X.AstIndex({"asts": asts(r["build_key"])})
    rel = case["file"].split("/", 2)[2]
    fd = V.find_function(idx, V.find_contract(idx, rel, case["contract"]), case["function"], [p["type"] for p in case["params"]])
    path = next(p for p, a in idx.b["asts"].items() if any(n.get("id") == fd["scope"] for n in a["nodes"]))
    rel = path[4:] if path.startswith("src/") else path
    body = {}
    for n, lp, par in walk(fd["body"]):
        if n.get("nodeType") in X.STMT_TYPES:
            s, ln, _ = X._src(n)
            body[f"{rel}:{s}:{ln}"] = (n, lp or n["nodeType"] in LOOPS, par)
    seq = [s for s in r["statements"] if s["id"] in body]
    if not seq:
        return {"point": None, "reason": "no_body_statement_executed"}
    q = [s for s in seq if seen(idx, body[s["id"]][0])]
    out = [s for s in q if not body[s["id"]][1]]
    if not out:
        return {"point": None, "reason": "only_in_loop" if q else "assembly_only" if all(
            body[s["id"]][0]["nodeType"] == "InlineAssembly" for s in seq) else "no_variable"}
    sid = out[-1]["id"]
    n, _, par = body[sid]
    s, ln, _ = X._src(n)
    norm = pathlib.Path(V.NORM, case["file"].split("/")[1], *rel.split("/")).read_bytes()
    built = (HARNESS / "work" / r["build_key"][0] / "exec_v2" / r["build_key"][1] / "src").joinpath(*rel.split("/")).read_bytes()
    L = norm[:s].count(b"\n") + 1
    if norm[s:s + ln] != built[s:s + ln] or built[:s].count(b"\n") + 1 != L:
        raise SystemExit(f"norm_sources 와 빌드 사본의 문장이 다르다: {r['case_id']}")
    line = lambda i: norm[:int(i.rsplit(":", 2)[1])].count(b"\n") + 1
    prior = seq[:[x["id"] for x in seq].index(sid)]
    why = "visited_more_than_once" if out[-1]["visits"] > 1 else "earlier_statement_on_same_line" if any(
        line(x["id"]) == L and body[x["id"]][0]["nodeType"] not in BLOCKS for x in prior) else None
    dv = declared(n)
    rd = cells(idx, r, reads(idx, n, norm), case["contract"])
    simple = lambda t: is_value_type(t) or t.split()[0] in ("string", "bytes") and "[" not in t
    ard = rd + [{"var": d["name"], "expr": d["name"] if simple(d["typeDescriptions"]["typeString"]) else None, "type": d["typeDescriptions"]["typeString"], "state": False} for d in dv]
    at, no = after(n, s, ln, norm)
    end, by = ended(n, sid, seq, r, idx, fd)
    gone = sorted({x["var"] for x in rd if x["expr"] is None and x["type"].startswith("mapping")})
    rd, ard = ([{**x, "whole": True} if x["expr"] is None else x for x in q if x["var"] not in gone] for q in (rd, ard))
    names = [v for v in seen(idx, n) if v not in gone]
    return {"ended": end, "ended_by": by, "after_reads": ard, "after_insert": at, "after_reason": no, "point": {"file": rel, "line": L, "vars": names, "after_vars": sorted({*names, *(d["name"] for d in dv)})}, "left_out": gone, "reason": why, "stmt": sid, "offset": [s, ln],
            "end_line": norm[:s + ln - 1].count(b"\n") + 1, "kind": n["nodeType"], "reads": rd, "insert": "before" if par["nodeType"] in BLOCKS else "wrap_else_if"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--ids")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("이미 있다: " + a.out)
    rows, c = [], collections.Counter()
    ids = set(open(a.ids, encoding="utf-8").read().split("\n")) - {""} if a.ids else None
    for run in a.runs:
        base = HARNESS / "results" / "exec" / run
        meta = json.loads(pathlib.Path(f"{base}.meta.json").read_text(encoding="utf-8"))
        cdir = pathlib.Path(os.path.normpath(os.path.join(V.DATASET, meta["cases_dir"])))
        man = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))["cases"]
        for l in open(f"{base}.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if ids is not None and r["case_id"] not in ids:
                continue
            case = json.loads((cdir / man[r["case_id"]]).read_text(encoding="utf-8"))
            p = {"case_id": r["case_id"], **point(r, case)}
            rows.append(p); c["point" if p["point"] else "none"] += 1
            if p["reason"]: c[p["reason"]] += 1
            if p.get("insert") == "wrap_else_if": c["wrap_else_if"] += 1
            if p["point"]: c["뒤에 넣음" if p["after_insert"] else p["after_reason"]] += 1; c["종류 " + p["kind"]] += 1; c["끝남: " + p["ended_by"] if p["ended"] else "끝나지 않음" + (f"({p['ended_by']})" if p["ended_by"] else "")] += 1; c["읽을 목록에서 뺀 mapping 이 있음"] += bool(p["left_out"]); c["통째로 읽는 배열·struct 가 있음"] += any(x.get("whole") for x in p["reads"]); c["여러 줄 문장"] += p["end_line"] > p["point"]["line"]
    pathlib.Path(a.out).write_bytes("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows).encode())
    print(json.dumps({"rows": len(rows), **c}, ensure_ascii=False))


if __name__ == "__main__":
    main()
