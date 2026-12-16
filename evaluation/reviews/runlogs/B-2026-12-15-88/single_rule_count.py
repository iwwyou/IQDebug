"""B-2026-12-15-88 단일 규칙("대상 본문의 루프 밖에서 마지막으로 실행된, 볼 변수가 있는 문장")을 기록된 기준 실행에 적용해 센다. 엔진·anvil·forge 없음.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> tv11 tv12 tv13
- 볼 변수 = 문장이 읽거나 쓰는 파라미터·지역·상태변수. 그 문장에서 선언되는 변수와 constant 는 뺀다. 이름 있는 반환 변수는 넣는다.
- if·try 는 조건식·호출식만 본다. 블록은 세지 않는다. callee·modifier 안의 문장은 세지 않는다(본문 문장만 후보).
- 루프문 자신(for·while·do)의 머리는 되풀이해 실행되므로 루프 안으로 본다(B-87 은 루프 밖으로 봤다).
- 멈춘 자리가 modifier·callee 안이면 본문에서 마지막으로 실행된 문장이 곧 그것을 부른 문장이다.
- 실행 순서 = 기록 statements 의 처음 실행된 순서. 넓힌 안(B-87) 비교는 같은 볼 변수 정의·같은 루프 정의로 다시 고른 것과 견준다.
"""
import collections, glob, json, os, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
H = pathlib.Path(__file__).resolve().parents[3] / "baselines" / "harness"
os.chdir(H); sys.path.insert(0, str(H))
import case_v2 as V, exec_record as X
LOOPS = {"ForStatement", "WhileStatement", "DoWhileStatement"}


def asts(bk):
    res = {}
    for fp in glob.glob(os.path.join("work", bk[0], "exec_v2", bk[1], "out", "*", "*.json")):
        if "build-info" in fp:
            continue
        a = json.load(open(fp, encoding="utf-8")).get("ast")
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


def own(st):
    """그 문장 자신의 식만(제어문이면 조건·머리만, 안쪽 문장은 뺌)."""
    t = st["nodeType"]
    if t == "IfStatement":
        return [st.get("condition")]
    if t in LOOPS:
        return [st.get(k) for k in ("condition", "initializationExpression", "loopExpression")]
    if t == "TryStatement":
        return [st.get("externalCall")]
    return [] if t in ("Block", "UncheckedBlock", "InlineAssembly") else [{k: v for k, v in st.items()}]


def is_state_lhs(idx, e):
    if e is None:
        return False
    t, first = e.get("nodeType"), e
    if t == "TupleExpression":
        return any(is_state_lhs(idx, c) for c in e.get("components") or [])
    while t in ("IndexAccess", "MemberAccess", "IndexRangeAccess") or (t == "TupleExpression" and len(e.get("components") or []) == 1):
        e = e.get("baseExpression") or e.get("expression") or (e.get("components") or [None])[0]
        t = e.get("nodeType")
    if t == "Identifier":
        d = idx.by_id.get(e.get("referencedDeclaration")) or {}
        return bool(d.get("stateVariable")) or (d.get("storageLocation") == "storage" and first is not e)
    return first is not e and " storage " in (e.get("typeDescriptions") or {}).get("typeString", "") + " "


def writes(idx, st):
    for part in own(st):
        for n, _, _ in walk(part):
            t = n.get("nodeType")
            if t == "Assignment" and is_state_lhs(idx, n["leftHandSide"]):
                return True
            if t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete") and is_state_lhs(idx, n["subExpression"]):
                return True
            if t == "FunctionCall":
                e = n.get("expression") or {}
                if e.get("nodeType") == "MemberAccess" and e.get("memberName") in ("push", "pop") and \
                        ((e.get("expression") or {}).get("typeDescriptions") or {}).get("typeString", "").find("storage") >= 0:
                    return True
    return False


def seen(idx, st, fd):
    r = {}
    for part in own(st):
        for n, _, _ in walk(part):
            if n.get("nodeType") == "Identifier":
                d = idx.by_id.get(n.get("referencedDeclaration")) or {}
                if d.get("nodeType") == "VariableDeclaration" and not d.get("constant") and d.get("mutability") != "constant":
                    r[d["id"]] = d
    return r


def vkind(d):
    t = d["typeDescriptions"]["typeString"]
    if t.startswith("mapping") or "struct " in t.split("(")[0] or "[" in t:
        return "참조(mapping·배열·struct)"
    return "string·bytes" if t.split()[0] in ("string", "bytes") else "값"


def has_call(st):
    return any(n.get("nodeType") == "FunctionCall" and n.get("kind") == "functionCall" for p in own(st) for n, _, _ in walk(p))


HERE = pathlib.Path(__file__).resolve().parent; PTS = []
K, X0, why, types, vis, ln_, wide, inst = (collections.Counter() for _ in range(8)); ex3, ex_rep = [], []
for run in sys.argv[1:]:
    meta = json.load(open(f"results/exec/{run}.meta.json", encoding="utf-8"))
    cdir = os.path.join(V.DATASET, meta["cases_dir"]); man = json.load(open(os.path.join(cdir, "manifest.json"), encoding="utf-8"))["cases"]
    for l in open(f"results/exec/{run}.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if not all(v["ok"] for v in r["H"].values()):
            X0["하네스 실패(적용 안 함)"] += 1; continue
        X0["적용한 행"] += 1
        case = json.load(open(os.path.join(cdir, man[r["case_id"]]), encoding="utf-8"))
        idx = X.AstIndex({"asts": asts(r["build_key"])})
        fd = V.find_function(idx, V.find_contract(idx, case["file"].split("/", 2)[2], case["contract"]), case["function"], [p["type"] for p in case["params"]])
        path = next(p for p, a in idx.b["asts"].items() if any(n.get("id") == fd["scope"] for n in a["nodes"]))
        rel = path[4:] if path.startswith("src/") else path
        src = open(os.path.join("work", r["build_key"][0], "exec_v2", r["build_key"][1], "src", *rel.split("/")), "rb").read()
        line = lambda o: src[:o].count(b"\n") + 1
        txt = lambda i: " ".join(src[int(i.rsplit(":", 2)[1]):][:int(i.rsplit(":", 2)[2])].decode("utf-8", "replace").split())[:110]
        body = {}
        for n, lp, par in walk(fd["body"]):
            if n.get("nodeType") in X.STMT_TYPES:
                s, ln, _ = X._src(n); body[f"{rel}:{s}:{ln}"] = (n, lp or n["nodeType"] in LOOPS, par)
        visits = {s["id"]: s["visits"] for s in r["statements"]}
        seq = [s["id"] for s in r["statements"] if s["id"] in body]
        bad, loc = r["exit"]["kind"] != "normal", (r["exit"].get("revert_location") or {}).get("id")
        q = [i for i in seq if seen(idx, body[i][0], fd)]
        out = [i for i in q if not body[i][1]]
        sid = out[-1] if out else None
        # 루프 조건을 뺐을 때(처음 실행된 순서의 마지막)
        if (q[-1] if q else None) != sid:
            X0["루프 조건 때문에 바뀜"] += 1
            X0["  그중 루프 안 문장 → " + ("지점 없음" if sid is None else "루프 밖 문장")] += 1
        if sid is None:
            why["본문에 하나도 들어가지 못하고 멈춤(modifier 등)" if not seq and bad else "실행된 본문 문장이 없음" if not seq else
                "assembly 만 실행됨" if all(body[i][0]["nodeType"] == "InlineAssembly" for i in seq) else
                "볼 변수가 루프 안에만 있음" if q else "볼 변수가 있는 문장이 없음"] += 1
            continue
        n, _, par = body[sid]; t = n["nodeType"]; e = n.get("expression") or {}
        name = (e.get("expression") or {}).get("name") if e.get("nodeType") == "FunctionCall" else None
        kind = {"Return": "return", "IfStatement": "if 조건", "EmitStatement": "emit", "VariableDeclarationStatement": "변수 선언(초기식을 읽음)",
                "TryStatement": "try"}.get(t) or ("상태 쓰기" if writes(idx, n) else "require·assert·revert" if name in ("require", "assert", "revert")
                else "호출문" if e.get("nodeType") == "FunctionCall" else "지역변수 대입" if e.get("nodeType") in ("Assignment", "UnaryOperation") else "그 밖(" + t + "/" + str(e.get("nodeType")) + ")")
        K[kind] += 1; X0[("멈춘 함수: " if bad else "정상 함수: ") + "지점 있음"] += 1
        if bad:
            X0["  멈춘 함수의 지점이 " + ("멈춘 문장 자신" if loc == sid else "부른 문장(멈춘 자리는 본문 밖)" if loc not in body else "멈춘 문장보다 앞(멈춘 문장에 볼 변수가 없거나 루프 안)")] += 1
        if seq[-1] != sid:
            X0["마지막 문장이 아니라 그 앞 문장이 뽑힘"] += 1; X0["  건너뛴 마지막 문장: " + body[seq[-1]][0]["nodeType"]] += 1
        vs = seen(idx, n, fd); ks = {vkind(d) for d in vs.values()}
        types["값 타입 변수가 하나 이상" if "값" in ks else "참조·string·bytes 뿐"] += 1
        if "값" not in ks: types["  참조·string·bytes 뿐: 같은 문장"+ ("에 index 접근이 있음" if any(m.get("nodeType") == "IndexAccess" for p in own(n) for m, _, _ in walk(p)) else "에 index 접근 없음")] += 1
        rets = {x["id"] for x in fd["returnParameters"]["parameters"]}
        if set(vs) <= rets: types["볼 변수가 이름 있는 반환 변수뿐"] += 1
        if all(d.get("mutability") == "immutable" for d in vs.values()): types["볼 변수가 immutable 뿐"] += 1
        pids = {x["id"] for x in fd["parameters"]["parameters"]}
        if set(vs) <= pids: types["볼 변수가 파라미터뿐"] += 1
        a1 = int(sid.rsplit(":", 2)[1]); z1 = a1 + int(sid.rsplit(":", 2)[2])
        PTS.append({"run": run, "case_id": r["case_id"], "definition_id": case["definition_id"], "tier": case["tier"], "completeness": case["completeness"], "exit": r["exit"]["kind"],
                    "stmt": sid, "file": rel, "line": line(a1), "end_line": line(z1 - 1), "kind": kind, "vars": sorted(d["name"] for d in vs.values()),
                    "ref_only": "값" not in ks, "block_parent": (par or {}).get("nodeType") in ("Block", "UncheckedBlock"), "stop_in_body": loc in body if bad else None,
                    "mutability": fd["stateMutability"], "visibility": fd["visibility"], "wrapped": bool(r.get("harness")), "mocks": bool(case.get("cg2")), "solc": r.get("solc"),
                    "sec_function": r["sec_function"], "library": (idx.by_id.get(fd["scope"]) or {}).get("contractKind") == "library"})
        # 넓힌 안(B-87)
        o2 = [i for i in seq if not body[i][1]]; w = [i for i in o2 if writes(idx, body[i][0])]; rt = [i for i in o2 if body[i][0]["nodeType"] == "Return"]
        alt = w[-1] if w else rt[-1] if rt and not (bad and loc == rt[-1]) else loc if bad and loc in body and not body[loc][1] else (o2[-1] if bad and o2 and loc not in body else None)
        if alt is None or not seen(idx, body[alt][0], fd): alt = sid
        if alt != sid:
            wide["다른 줄이 뽑힘"] += 1; wide[f"  넓힌 안 {'상태 쓰기' if writes(idx, body[alt][0]) else body[alt][0]['nodeType']} → 새 안 {kind}"] += 1
            ex3.append(f"{case['contract']}.{case['function']}: 넓힌 안 `{txt(alt)}` → 새 안 `{txt(sid)}`")
        # 중단점
        v = visits[sid]; hc = has_call(n)
        vis["방문 1"] += v == 1; vis["방문 2 이상: 문장 안에 호출이 있음(돌아올 때 다시 셈)"] += v > 1 and hc
        if v > 1 and not hc:
            vis["방문 2 이상: 호출 없음"] += 1; ex_rep.append(f"{case['contract']}.{case['function']} visits={v} `{txt(sid)}`")
        a0 = int(sid.rsplit(":", 2)[1]); L, n1 = line(a0), int(sid.rsplit(":", 2)[2])
        same = [i for i in seq if i != sid and line(int(i.rsplit(":", 2)[1])) == L and body[i][0]["nodeType"] not in ("Block", "UncheckedBlock")]
        ln_["같은 줄에서 먼저 실행된 다른 문장이 있음"] += any(seq.index(i) < seq.index(sid) for i in same)
        ln_["같은 줄에서 시작하는 다른 문장 있음(나중 실행 포함)"] += bool(same)
        ln_["문장이 여러 줄에 걸침"] += line(a0 + n1 - 1) != L
        ln_["문장이 그 줄의 처음이 아님"] += src[src.rfind(b"\n", 0, a0) + 1:a0].strip() != b""
        inst["문장의 부모가 블록(앞에 넣을 수 있음)" if (par or {}).get("nodeType") in ("Block", "UncheckedBlock") else "부모가 블록이 아님: " + str((par or {}).get("nodeType"))] += 1
        inst["함수가 pure"] += fd["stateMutability"] == "pure"; inst["함수가 view"] += fd["stateMutability"] == "view"
(HERE / "points.jsonl").write_bytes("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in PTS).encode())
R = lambda c: {k: v for k, v in c.most_common() if v}
print(json.dumps({"전체": R(X0), "(가) 지점 없음": {"합": sum(why.values()), **R(why)}, "(나) 문장 종류": R(K), "(라) 넓힌 안과 다른 줄": R(wide), "(라) 예": ex3[:12],
                  "볼 변수 종류": R(types), "중단점 방문": R(vis), "호출 없이 여러 번 방문": ex_rep[:10], "줄": R(ln_), "console.log 자리": R(inst)}, ensure_ascii=False, indent=1))
