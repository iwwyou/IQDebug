"""B-2026-12-15-87 중간 지점 규칙(논문 세션 안, 검증 세션 전달)을 기록된 기준 실행에 적용해 종류별로 센다. 엔진·anvil·forge 없음.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> tv11 tv12 tv13
규칙: 대상 함수 본문의 루프 밖에서 실제로 마지막에 실행된 상태 쓰기 문장. 없으면 실행된 return 문. 그것도 없고 revert·panic 이면 실패한 검사 문장. 모두 없으면 지점 없음.
읽는 값 = 그 문장이 읽고 쓰는 변수(선언을 가리키는 식별자 — 지역·파라미터·상태변수).
이 스크립트가 정한 세부(규칙 글에 없는 것):
- 실행 순서 = 기록 statements 의 처음 실행된 순서(exec_record). 루프 밖 문장은 대상이 한 번 불리면 이 순서가 실행 순서다.
- 상태 쓰기 = 대입·복합 대입·++·--·delete·push·pop 의 대상 뿌리가 상태변수이거나 storage 참조(포인터를 다시 묶는 것은 뺌). 호출한 함수 안의 쓰기와
  assembly 의 sstore 는 이 문장의 쓰기로 세지 않고 따로 센다.
- 실패한 검사 = exit.revert_location 의 문장이 대상 함수 본문 안이면 그것. 본문 밖(modifier·callee)이면 본문에서 마지막으로 실행된 문장(호출한 문장)이 있으면
  그것을 "검사가 본문 밖 — 부른 문장", 본문에 하나도 들어가지 못했으면 "본문 진입 전 멈춤(지점 없음)" 으로 나눠 센다.
- 루프 조건의 영향 = 루프 안 문장까지 후보에 넣었을 때 고른 문장(처음 실행 순서 기준)이 달라지는 함수 수.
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


def nvars(idx, st):
    s = set()
    for part in own(st):
        for n, _, _ in walk(part):
            if n.get("nodeType") == "Identifier" and (idx.by_id.get(n.get("referencedDeclaration")) or {}).get("nodeType") == "VariableDeclaration":
                s.add(n["referencedDeclaration"])
    return len(s)


E = collections.Counter()
C, per, extra = collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
SHOW = "--show" in sys.argv; import random; RND = random.Random(1)
for run in [x for x in sys.argv[1:] if x != "--show"]:
    meta = json.load(open(f"results/exec/{run}.meta.json", encoding="utf-8"))
    cdir = os.path.join(V.DATASET, meta["cases_dir"]); man = json.load(open(os.path.join(cdir, "manifest.json"), encoding="utf-8"))["cases"]
    for l in open(f"results/exec/{run}.jsonl", encoding="utf-8"):
        r = json.loads(l); extra["행"] += 1
        if not all(v["ok"] for v in r["H"].values()):
            C["(하네스 실패 — 적용 안 함)"] += 1; continue
        case = json.load(open(os.path.join(cdir, man[r["case_id"]]), encoding="utf-8"))
        idx = X.AstIndex({"asts": asts(r["build_key"])})
        cd = V.find_contract(idx, case["file"].split("/", 2)[2], case["contract"])
        fd = V.find_function(idx, cd, case["function"], [p["type"] for p in case["params"]])
        assert fd and fd.get("body"), r["case_id"]
        path = next(p for p, a in idx.b["asts"].items() if any(n.get("id") == fd["scope"] for n in a["nodes"]))
        rel = path[4:] if path.startswith("src/") else path
        body = {}                                           # 문장 id → (노드, 루프 안, 부모)
        for n, lp, par in walk(fd["body"]):
            if n.get("nodeType") in X.STMT_TYPES:
                s, ln, _ = X._src(n); body[f"{rel}:{s}:{ln}"] = (n, lp, par)
        seq = [s["id"] for s in r["statements"] if s["id"] in body]
        ex = r["exit"]; bad = ex["kind"] != "normal"; loc = (ex.get("revert_location") or {}).get("id")

        def choose(allow_loop):
            q = [i for i in seq if allow_loop or not body[i][1]]
            w = [i for i in q if writes(idx, body[i][0])]
            if w:
                return "상태 쓰기", w[-1]
            rt = [i for i in q if body[i][0]["nodeType"] == "Return"]
            if rt and not (bad and loc == rt[-1]):
                return "return", rt[-1]
            if bad:
                if loc in body:
                    return ("실패한 검사", loc) if allow_loop or not body[loc][1] else ("지점 없음: 실패한 검사가 루프 안", None)
                return ("실패한 검사가 본문 밖 — 부른 문장", q[-1]) if q else ("지점 없음: 본문 진입 전 멈춤", None) if not seq else ("지점 없음: 부른 문장이 루프 안", None)
            if any(body[i][0]["nodeType"] == "InlineAssembly" for i in q):
                return "지점 없음: assembly 만 있음", None
            return "지점 없음: 상태 쓰기도 return 문도 없음", None
        kind, sid = choose(False); k2, s2 = choose(True)
        C[kind] += 1; per["정상" if not bad else "revert·panic"][kind] += 1
        if (kind, sid) != (k2, s2):
            extra["루프 조건 때문에 바뀜"] += 1; extra[f"  루프 조건: {k2} → {kind}"] += 1
        if any(v[1] for v in body.values()):
            extra["본문에 루프가 있는 함수"] += 1
        src = None
        if SHOW or kind.startswith("지점 없음: 상태"):
            q = [i for i in seq if not body[i][1]]
            v = [i for i in q if nvars(idx, body[i][0])]
            if kind.startswith("지점 없음: 상태"):
                if not v:
                    extra["  지점 없음(상태 쓰기·return 없음)의 속: 변수가 있는 문장이 아예 없음"] += 1
                else:
                    n = body[v[-1]][0]; t = n["nodeType"]; e = n.get("expression") or {}
                    names = {x["id"] for x in fd["returnParameters"]["parameters"] if x.get("name")}
                    nret = [i for i in q for m, _, _ in walk(own(body[i][0])) if m.get("nodeType") == "Assignment" and any(
                        k.get("referencedDeclaration") in names for k, _, _ in walk(m["leftHandSide"]))]
                    extra["  지점 없음(상태 쓰기·return 없음)의 속: " + ("이름 있는 반환 변수에 대입한 문장이 있음" if nret else {
                        "FunctionCall": "마지막이 호출문(검사 포함)"}.get(e.get("nodeType"), "마지막이 " + t))] += 1
        # 넓힌 안(baseline 제안): 상태 쓰기 → 변수가 있는 return → 변수가 있는 마지막 문장(모두 루프 밖). 실패한 검사 규칙은 그대로
        q2 = [i for i in seq if not body[i][1] and nvars(idx, body[i][0])]
        ext = kind if (kind == "상태 쓰기" or (sid and nvars(idx, body[sid][0]))) else ("변수가 있는 마지막 문장" if q2 else "지점 없음")
        E[ext] += 1
        if SHOW and sid and RND.random() < 0.05:
            f0, s0, l0 = sid.rsplit(":", 2)
            txt = open(os.path.join("work", *([r["build_key"][0], "exec_v2", r["build_key"][1], "src"] + f0.split("/"))), "rb").read()[int(s0):int(s0) + int(l0)].decode()
            print(f"[{run}] {case['contract']}.{case['function']} | {ex['kind']} | {kind} | {' '.join(txt.split())[:130]}", file=sys.stderr)
        if sid:
            n, _, par = body[sid]
            if nvars(idx, n) == 0:
                extra[f"볼 변수가 없는 지점: {kind}"] += 1
            if (par or {}).get("nodeType") not in ("Block", "UncheckedBlock"):
                extra["중괄호 없는 자리의 문장(console.log 를 앞에 넣으려면 중괄호 필요)"] += 1
            if kind == "상태 쓰기" and loc == sid:
                extra["고른 상태 쓰기 문장 자신이 멈춘 자리"] += 1
            if kind == "상태 쓰기" and bad:
                extra["멈춘 함수인데 상태 쓰기가 골라짐"] += 1
print(json.dumps({"지점 종류": dict(C.most_common()), "종료별": {k: dict(v.most_common()) for k, v in per.items()}, "그 밖": dict(extra.most_common()), "넓힌 안의 종류": dict(E.most_common())}, ensure_ascii=False, indent=1))
