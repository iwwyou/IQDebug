# -*- coding: utf-8 -*-
"""문장마다의 엔진 값과 실제 값(정의 baselines/STATEMENT_VALUES_DESIGN.md 2–4 절). 엔진·anvil 없음.
usage(저장소 뿌리): stmt_compare.py run --exec <stmt_exec 의 결과 폴더> --out <sealed 아래 폴더> [--part i n] [--shift var|node|width]   (--shift 는 일부러 틀리게 해 보기)
  다른 엔진 판의 기록: --post <값 1 개의 기록> --range <값 3·5 개의 기록> --cells <range_compare 의 결과>(모두 sealed/records 아래 이름). 실제 실행은 그대로 쓴다
함수마다 한 줄: points = [{at, line, kind, before(닿기 전에 실행한 문장 수의 최댓값), reads, writes, cond, w: {폭: {n(지난 조합), dead, in: {변수: 판정}, out: {변수: 판정}}}}], no = 쓰지 않은 것의 수.
feat = 식의 꼴, gov = 이 문장이 조건을 지난 첫 문장이면 그 조건이 읽는 변수, prev = 바로 이어진 앞 지점, gap·loop_writes = 사이에 반복문 등이 낀 앞 지점과 그 안에서 쓴 변수, joint = [읽는 변수들의 실제 값의 짝의 수, 저마다의 수].
판정(out 은 끝에 값이 바뀐 조합의 수를 더함) = [가장 나쁜 갈래(exact·wide·top·wrong·na), 엔진의 개수|null, 실제의 개수|null, 서로 다른 실제 값의 수, 어긋난 조합의 수, 종류]. in = 문장을 실행하기 직전, out = 바로 이어진 다음 지점에서 본 직후."""
import argparse, collections, copy, gzip, hashlib, json, pathlib, re, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import range_compare as R, state_text as T, selfid      # noqa: E402
V, B, S = R.V, R.B, R.SEALED; C = collections.Counter; BARE = ("Continue", "Break"); RANK = {"wrong": 4, "top": 3, "wide": 2, "exact": 1, "na": 0}
NODE = {"Return": ("Return_",), "VariableDeclarationStatement": ("VarDecl_", "VarDeclTuple_"), "EmitStatement": ("Emit_",), "RevertStatement": ("revert_",), "IfStatement": ("if_condition_", "else_if_condition_")}


def walk(n):
    if isinstance(n, dict):
        if "nodeType" in n: yield n
        for k, v in n.items():
            if k != "typeDescriptions": yield from walk(v)
    elif isinstance(n, list):
        for v in n: yield from walk(v)


def own(st):
    """문장 자신의 식(if 는 조건만, try 는 호출만)."""
    t = st["nodeType"]; return st.get("condition") if t == "IfStatement" else st.get("externalCall") if t == "TryStatement" else st


def root(e):
    while e and e["nodeType"] in ("IndexAccess", "MemberAccess", "TupleExpression", "IndexRangeAccess"):
        e = e.get("baseExpression") or e.get("expression") or (e.get("components") or [None])[0]
    return e.get("name") if e and e["nodeType"] == "Identifier" else None


def touches(st):
    """(읽는 변수 이름들, 쓰는 변수 이름들). 쓰기는 대입의 왼쪽, 선언, ++·--·delete, push·pop."""
    rd, wr = set(), {d["name"] for d in st.get("declarations") or [] if d} if st["nodeType"] == "VariableDeclarationStatement" else set(); left = set()
    for n in walk(own(st)):
        t = n["nodeType"]
        if t == "Assignment":
            for x in ([y for y in n["leftHandSide"]["components"] if y] if n["leftHandSide"]["nodeType"] == "TupleExpression" else [n["leftHandSide"]]):
                if (q := root(x)): wr.add(q)
                if n["operator"] == "=" and x["nodeType"] == "Identifier": left.add(x["id"])
        elif t == "UnaryOperation" and n["operator"] in ("++", "--", "delete") and (q := root(n["subExpression"])): wr.add(q)
        elif t == "FunctionCall" and n["expression"].get("nodeType") == "MemberAccess" and n["expression"].get("memberName") in ("push", "pop") and (q := root(n["expression"]["expression"])): wr.add(q)
    for n in walk(own(st)):
        if n["nodeType"] == "Identifier" and n["id"] not in left and (n.get("referencedDeclaration") or -1) > 0: rd.add(n["name"])
    return sorted(rd), sorted(wr)


def features(st, by):
    """식의 꼴(STATEMENT_VALUES_DESIGN.md 4 절 2)."""
    f, ids = set(), C()
    for n in walk(own(st)):
        t = n["nodeType"]
        if t == "Conditional": f.add("삼항")
        elif t in ("BinaryOperation", "Assignment"):
            o = n["operator"].rstrip("=") if t == "Assignment" else n["operator"]; f |= {"/": {"나눗셈"}, "%": {"나머지"}, "**": {"거듭제곱"}, "&": {"비트"}, "|": {"비트"}, "^": {"비트"}, "<<": {"비트"}, ">>": {"비트"}}.get(o, set())
            if t == "Assignment" and n["operator"] != "=" and (q := root(n["leftHandSide"])): ids[q] += 1
        elif t == "FunctionCall" and n.get("kind") == "functionCall":
            e = n["expression"]; e = e.get("expression", e) if e["nodeType"] == "FunctionCallOptions" else e; d = by.get(e.get("referencedDeclaration")) or {}; ext = "external" in (e["typeDescriptions"].get("typeIdentifier") or "") or "delegatecall" in (e["typeDescriptions"].get("typeIdentifier") or "")
            if d.get("nodeType") == "FunctionDefinition": f.add("외부 호출" if ext else "부른 함수" if d.get("body") else "외부 호출")
            elif e["nodeType"] == "MemberAccess" and e.get("memberName") in ("call", "staticcall", "delegatecall", "send", "transfer"): f.add("외부 호출")
            elif (e.get("name") or e.get("memberName")) in ("keccak256", "sha256", "ripemd160", "ecrecover", "gasleft", "blockhash", "encode", "encodePacked", "encodeWithSelector", "encodeWithSignature", "decode"): f.add("엔진이 값을 정하지 않는 내장")
        elif t == "Identifier" and (n.get("referencedDeclaration") or -1) > 0 and (by.get(n["referencedDeclaration"]) or {}).get("nodeType") == "VariableDeclaration" and not by[n["referencedDeclaration"]].get("constant"): ids[n["name"]] += 1
    if st["nodeType"] != "VariableDeclarationStatement":
        for n in walk(own(st)):
            if n["nodeType"] == "Assignment" and n["operator"] == "=" and n["leftHandSide"]["nodeType"] == "Identifier": ids[n["leftHandSide"]["name"]] -= 1
    if any(v > 1 for v in ids.values()): f.add("같은 변수를 두 번 읽음")
    return sorted(f)


def governed(stmts, out):
    """조건을 지난 첫 문장 → 그 조건이 읽는 변수. if 의 두 쪽의 첫 문장, require·assert 바로 다음 문장(STATEMENT_VALUES_DESIGN.md 3 절 4)."""
    first = lambda b: (next(iter(b["statements"]), None) if b["nodeType"] in ("Block", "UncheckedBlock") else b) if b else None
    for i, s in enumerate(stmts):
        f = ((s.get("expression") or {}).get("expression") or {}).get("name") if s["nodeType"] == "ExpressionStatement" else None
        if f in ("require", "assert") and i + 1 < len(stmts): out.setdefault(stmts[i + 1]["id"], set()).update(touches({"nodeType": "x", "e": s["expression"]["arguments"][0]})[0])
        if s["nodeType"] == "IfStatement":
            for b in (s["trueBody"], s.get("falseBody")):
                if (q := first(b)): out.setdefault(q["id"], set()).update(touches(s)[0])
                if b: governed(b["statements"] if b["nodeType"] in ("Block", "UncheckedBlock") else [b], out)
        elif s["nodeType"] in ("Block", "UncheckedBlock"): governed(s["statements"], out)
    return out


def ty(label, enums):
    """형식의 글 → (kind, bits) · ("enum", 멤버) · None."""
    if m := re.match(r"(u?)int(\d*)\b", label): return ("uint" if m[1] else "int"), int(m[2] or 256)
    if label.startswith("bool"): return "bool", 1
    if label.startswith("enum "): return "enum", enums.get(label[5:].split()[0])
    return None


def inside(q, label, structs):
    """memory 변수의 안쪽 이름(`a.b[0].c`) → 그 자리의 형식의 글. 멤버의 형식은 struct 의 선언에서, 원소의 형식은 배열의 글에서 온다."""
    nm, steps = T.name(q); t = label[nm]
    for s in steps:
        t = re.sub(r" (memory|calldata|storage)( ref| pointer| slice)*$", "", t)
        if "m" in s: t = structs[t.removeprefix("struct ")][s["m"]]
        else:
            assert t.endswith("]"), (q, t); t = t[:t.rindex("[")]
    return t


def word(x, t, no):
    """스택의 word → 실제 값. 타입의 폭으로 자르고 부호를 맞춘다. 자르기 전과 다르면 센다."""
    n = int(x, 16)
    if m := re.match(r"bytes(\d+)\b", t): z = 8 * (32 - int(m[1])); no["윗자리를 자름"] += bool(n & ((1 << z) - 1)); return "bytes", n >> z, int(m[1])
    if t.startswith(("address", "contract ", "interface ")): no["윗자리를 자름"] += n >> 160 > 0; return "addr", n & ((1 << 160) - 1)
    if t.startswith("bool"): no["윗자리를 자름"] += n > 1; return "int", int(n != 0)
    if t.startswith("enum "): no["윗자리를 자름"] += n > 255; return "int", n & 255
    m = re.match(r"(u?)int(\d*)\b", t)
    if not m: return None
    b = int(m[2] or 256); v = n & ((1 << b) - 1); neg = not m[1] and v >> (b - 1); no["윗자리를 자름"] += n != ((v - (1 << b)) & V.M256 if neg else v); return "int", v - (1 << b) if neg else v


def node_of(st, line, nodes, shared):
    """문장 → 엔진의 노드 하나, 아니면 까닭의 글."""
    if shared[line] > 1: return "한 줄에 문장이 여럿"
    t = st["nodeType"]; f = ((st.get("expression") or {}).get("expression") or {}).get("name") if t == "ExpressionStatement" else None
    want = {"require": ("require_condition_",), "assert": ("assert_condition_",), "revert": ("revert_",)}.get(f) or NODE.get(t) or (("Assign_", "FuncCall_", "Unary_") if t == "ExpressionStatement" else ())
    hit = [n for n in nodes.get(line, []) if n["name"].startswith(want) and not n["name"].endswith("_peel")] if want else []
    return hit[0] if len(hit) == 1 else "노드가 없음" if not hit else "노드가 여럿"


class Cells:
    """엔진의 상태변수 칸 이름 → 저장 자리(한 함수에서 되풀이해 쓴다)."""
    def __init__(self, lay, me): self.lay, self.me, self.memo = lay, me, {}

    def at(self, text):
        if text not in self.memo:
            try:
                nm, steps = T.name(text)
                if nm not in self.lay.roots: raise V.Na("배치에 없는 이름")
                if nm in self.lay.dup: raise V.Na("같은 이름의 상태변수가 둘")
                slot, off, tid = self.lay.roots[nm]
                for s in steps:
                    if "rest" in s: raise V.Na("묶음 칸")
                    if "m" in s: slot, off, tid = self.lay.member(slot, tid, s["m"]); continue
                    if s["sym"]: raise V.Na("선택자 칸")
                    x = V.scalar(s["at"], self.me)
                    if x is None: raise V.Na("열쇠가 하나로 정해지지 않음")
                    slot, off, tid = self.lay.index(slot, tid, x)
                k = self.lay.kind(tid); self.memo[text] = (slot, off, tid, "len" if k == "dyn" else "leaf" if k in ("leaf", "bytes") else None)
                if self.memo[text][3] is None: raise V.Na("칸으로 나뉘지 않음")
            except V.Na as e: self.memo[text] = str(e)
        return self.memo[text]


class Mem:
    __slots__ = ("post",)


def judge(v, acts, me):
    """엔진 값 하나와 실제 값들(조합마다) → 판정."""
    n = C(a for a in acts if a is not None)
    if not n or v is None: return ["na", None, None, len(n), 0, ""]
    if "len" in v: v = v["len"]
    if "ref" in v: return ["na", None, None, len(n), 0, "참조"]
    got = {a: V.compare(v, a, me)[0] for a in n}; bad = sum(n[a] for a, r in got.items() if r == "wrong"); worst = max(got.values(), key=RANK.get); kd = v.get("kind") or ("addr" if "addr" in v else "bytes" if "bytes" in v else "text"); size = real = None
    if worst in ("exact", "wide") and v.get("iv") and all(a[0] in ("int", "addr") for a in n): size, real = int(v["iv"][1]) - int(v["iv"][0]) + 1, max(a[1] for a in n) - min(a[1] for a in n) + 1
    elif worst in ("exact", "wide"): size, real = len(v.get("addr") or v.get("bytes") or [1]), len(n)
    return [worst, None if size is None else str(size), None if real is None else str(real), len(n), bad, kd]


def flat(pre, x, t, out, no):
    """memory 의 나무 → {칸 이름: 실제 값}. t = 형식의 글이 없으므로 정수는 엔진 값의 폭으로 해석한다."""
    if x is None: return
    if isinstance(x, int): out[pre] = ("int", x)
    elif "hex" in x: out[pre] = ("str", bytes.fromhex(x["hex"]))
    elif "el" in x:
        out[pre] = ("int", x["len"]) if x["len"] is not None else None
        for i, y in enumerate(x["el"]): flat(f"{pre}[{i}]", y, t, out, no)
    else:
        for k, y in x.items(): flat(f"{pre}.{k}", y, t, out, no)


def fit(v, a):
    """memory 의 정수를 엔진 값의 종류에 맞춘다."""
    if a is None or v is None or a[0] != "int" or "len" in v: return a
    if "addr" in v: return "addr", a[1] & ((1 << 160) - 1)
    if "bytes" in v: return "bytes", a[1] >> (8 * (32 - v["size"])), v["size"]
    if v.get("iv") and int(v["iv"][0]) < 0 and a[1] >> 255: return "int", a[1] - (1 << 256)
    return a


def one(t, E, recs, read, a, inner=None):
    """inner = 부른 함수의 안을 볼 때(callee_compare.py): {data: (머리, 줄들), fd, rel, cfg: {폭: 부른 CFG}, top: {줄 번호: 활성 번호}}. 없으면 대상 본문."""
    case = json.loads((B / t["file"]).read_bytes()); fp = pathlib.Path(a.exec) / (hashlib.sha1(t["case_id"].encode()).hexdigest()[:16] + ".jsonl.gz"); out = {"case_id": t["case_id"], "k": t["k"], "no": C(), "points": []}; no = out["no"]
    if not inner and not fp.exists(): out["skip"] = "실행 없음"; return out
    if inner: head, rows = inner["data"]
    else:
        with gzip.open(fp, "rt", encoding="utf-8") as z: head, _, *rows = map(json.loads, z)
    fd, rel = V.function_of(case); lay = V.layout_of(case, fd, rel); fd, rel = (inner["fd"], inner["rel"]) if inner else (fd, rel); recs = {w: r for w, r in recs.items() if not inner or w in inner["cfg"]}; cfgs = {w: inner["cfg"][w] if inner else r["result"]["cfg"] for w, (r, _) in recs.items()}; ast, _ = E.S.ast_of(case["target"]); body = [(x, lp) for x, lp in E.stmts((fd.get("body") or {}).get("statements") or [])]; where = {f"{rel}:{x['src'].rsplit(':', 1)[0]}": x for x, _ in body}; line = {k: ast.where(x)["line"] for k, x in where.items()}; shared = C(line.values()); sid = {i: v["at"] for i, v in head["tab"].items()}; pos = {k: i for i, k in enumerate(where)}
    enums = {n["canonicalName"]: [m["name"] for m in n["members"]] for s in V.unit(case["target"])[0].out["sources"].values() for n in walk(s["ast"]) if n["nodeType"] == "EnumDefinition"}
    cells = []
    for c in head["cells"]: hit = [x for x in case["state"] if x.get("slot") == c["slot"]] + [x for p in case["params"] for x in [p] + list(p.get("fields") or []) if c["slot"] in (x.get("slot"), x.get("name"))]; assert len(hit) == 1; cells.append((hit[0], c["values"]))
    # 1. 실제 값: 지점마다 조합마다
    by = {n["id"]: n for q in V.unit(case["target"])[0].out["sources"].values() for n in walk(q["ast"]) if "id" in n}; gov = governed((fd.get("body") or {}).get("statements") or [], {}); gap = collections.defaultdict(set); prev = collections.defaultdict(set)
    real = collections.defaultdict(dict); nxt = {}; before = C(); me0 = int(head["target"], 16); tab = head["tab"]; evn = C()
    use = {w: rec for w, (rec, _) in recs.items()}; nodes = {}; ngs = {w: E.S.NG(E.S.ns({"cfg": cfgs[w]}).cfg) for w, rec in use.items()}      # 닿지 않음 = 화면(navGraph.ts isDead)과 같은 규칙
    for w, rec in use.items():
        at = collections.defaultdict(list)
        for n in cfgs[w]["nodes"]:
            if n["origin"] is None: at[n["display_line"]].append(n)
        nodes[w] = {k: node_of(x, line[k], at, shared) for k, x in where.items()}
        if a.shift == "node": ks = [k for k in where if isinstance(nodes[w][k], dict)]; nodes[w].update({k: nodes[w][ks[(i + 1) % len(ks)]] for i, k in enumerate(list(ks))} if ks else {})
    ids = next(iter(recs.values()))[1]; cs = Cells(lay, selfid.Own(me0, ids)); mine = {v["name"] for x in (fd["parameters"]["parameters"], fd["returnParameters"]["parameters"]) for v in x}
    want = {}                                           # 지점마다 볼 상태변수 칸(읽거나 쓴 칸만)
    for k in where:
        want[k] = {q for w in use if isinstance(nodes[w][k], dict) for st in ("in_state", "state") for q in (nodes[w][k][st] or {}) if q in read}
    for j, x in enumerate(rows):
        if "na" in x: continue
        evn.update(x["evn"])
        for (row, vals), i in zip(cells, x["i"]): row["value"] = vals[i]
        top = inner["top"].get(j) if inner else next((i for i, q in enumerate(x["acts"]) if q[0] == head["fd"]), None)
        if inner and top is None: continue
        if top is None: no["대상 함수에 들어가지 않은 조합"] += 1; continue
        st = Mem(); st.post = {int(p, 16): int(q, 16) for p, q in V.start_storage(case, lay, {"target": head["target"], "prestate": {head["target"]: {"storage": x["pre"]}}})[0].items()}; nw, last, seenp = 0, None, None
        for e in x["ev"]:
            if e[0] != top: continue
            k = sid.get(str(e[1]))
            if e[2] is None: last = None; continue
            if k not in where: last = None; no["본문 밖의 문장(modifier)"] += 1; continue
            if e[2] < 0: no["되돌려진 안쪽 쓰기 뒤의 지점"] += 1; last = None; continue
            for p, q in x["ws"][nw:e[2]]: st.post[int(p, 16)] = int(q, 16)
            nw = e[2]; val = {}; vs = tab[str(e[1])]["vars"]; ws_ = e[4]
            if a.shift == "var" and len(ws_) > 1: ws_ = ws_[1:] + ws_[:1]
            for (_, nm, ts, pl), w_ in zip(vs, ws_):
                if not nm: continue
                if pl == "value": val[nm] = word(w_, ts, no) if isinstance(w_, str) else None
                elif pl == "memory" and isinstance(w_, dict): flat(nm, w_["mem"], ts, val, no)
                else: no["스택의 값으로 견주지 않는 변수: " + pl] += 1
            loc = {v[1] for v in vs}
            for q in want[k]:
                r = re.match(r"[\w$]+", q)[0]
                if r in loc: no["지역변수가 같은 이름의 상태변수를 가림"] += 1; continue                 # 같은 이름의 지역변수가 가림
                z = cs.at(q)
                if isinstance(z, str): no["상태변수 칸을 풀지 못함: " + z] += 1; continue
                try: val[q] = ("int", st.post.get(z[0], 0)) if z[3] == "len" else V.leaf(lay, st, z[0], z[1], z[2])
                except V.Na as ex: no["상태변수 값을 읽지 못함: " + str(ex)] += 1; continue
            if k in real and j in real[k]: no["한 조합이 같은 지점을 두 번 지남"] += 1; last = None; continue
            real[k][j] = val; before[k] = max(before[k], e[3])
            if last is not None: nxt.setdefault(last, {})[j] = k; prev[k].add(last)
            elif seenp is not None or before[k] > 0: gap[k].add(seenp or "")      # 앞 지점과 사이에 견주지 않는 문장이 있음(앞 지점, 없으면 빈 글)
            last = seenp = k
    for (row, vals), i in zip(cells, head["base"]): row["value"] = vals[i]
    out["evn"] = dict(evn)
    label, shown = {}, {x["at"]: x["vars"] for x in tab.values()}      # label 은 지점마다 다시 채운다: 부른 함수나 다른 갈래에 같은 이름이 있어도 그 지점에 보이는 것의 형식을 쓴다(B-246)
    structs = {n["canonicalName"]: {m["name"]: m["typeDescriptions"]["typeString"] for m in n["members"]} for n in by.values() if n["nodeType"] == "StructDefinition"}
    typ = lambda q: ty(label[q], enums) if q in label else ty(inside(q, label, structs), enums) if re.match(r"[\w$]+", q)[0] in label else ty(lay.types[z[2]]["label"], enums) if not isinstance(z := cs.at(q), str) and z[3] == "leaf" else None
    sub = {w: {j for j, x in enumerate(rows) if "na" not in x and (w == 2 or (w == 1 and x["in1"]) or (w == 0 and x["i"] == head["base"]))} for w in use}
    if a.shift == "width": sub[1] = sub[2]
    # 2. 판정
    for k in sorted(real, key=pos.get):
        label.clear(); label.update({v[1]: v[2] for q in [*sorted(set(nxt.get(k, {}).values())), k] for v in shown[q]})
        x = where[k]; rd, wr = touches(x); loop = next(lp for y, lp in body if y is x)
        if x["nodeType"] in BARE or x["nodeType"] == "Return" and not x.get("expression"): no["값 없는 return·continue·break"] += 1; continue
        P = {"at": k, "line": line[k], "kind": x["nodeType"], "before": before[k], "reads": rd, "writes": wr, "feat": features(x, by), "gov": sorted(gov.get(x["id"], ())), "prev": sorted(prev[k]), "gap": sorted(gap[k]), "w": {}}; a0 = pos[k]
        if gap[k]: lo = max([int(q.rsplit(":", 2)[1]) for q in gap[k] if q], default=0); hi = int(k.rsplit(":", 2)[1]); P["loop_writes"] = sorted({q for y, lp in body if y["nodeType"] in E.LOOPS and lo <= int(y["src"].split(":")[0]) < hi for z in walk(y) if z["nodeType"] in ("ExpressionStatement", "VariableDeclarationStatement") for q in touches(z)[1]})
        for w, rec in use.items():
            js = [j for j in real[k] if j in sub[w]]
            if not js: continue
            nd = nodes[w][k]
            if isinstance(nd, str): no[f"{nd}({x['nodeType']})"] += 1; continue
            me = selfid.Own(me0, recs[w][1]); dead = ngs[w].is_dead(nd["id"]); W = {"n": len(js), "dead": dead, "in": {}, "out": {}}; P["w"][w] = W
            if dead: continue
            ints = [q for q in sorted({q for j in js for q in real[k][j]}) if re.match(r"[\w$]+", q)[0] in rd and any((real[k][j].get(q) or ("",))[0] in ("int", "addr") for j in js)]; W["joint"] = [len({tuple(real[k][j].get(q) for q in ints) for j in js}), [len({real[k][j].get(q) for j in js}) for q in ints]]
            for side, sts, acts in (("in", nd["in_state"], {j: real[k][j] for j in js}), ("out", nd["state"] or {}, {j: real[q][j] for j, q in nxt.get(k, {}).items() if j in sub[w]})):
                if side == "out" and (x["nodeType"] == "IfStatement" or not acts): continue
                for q in sorted({q for v in acts.values() for q in v}):
                    if q not in sts: no["엔진에 이름이 없음(%s)" % side] += 1; continue
                    try: v = T.value(str(sts[q]), typ(q))
                    except T.Unread: no["읽지 못한 글"] += 1; continue
                    jj = judge(v, [fit(v, u.get(q)) if q not in label or label[q].split()[-1] == "memory" or "." in q or "[" in q else u.get(q) for u in acts.values()], me)
                    W[side][q] = jj + [sum(real[k][j].get(q) != u[q] for j, u in acts.items() if q in u)] if side == "out" else jj
        if P["w"]: out["points"].append(P)
    return out


def read_cells(d):
    """함수마다 읽거나 쓴 상태변수의 칸 이름(range_compare 의 결과)."""
    return {r["case_id"]: {q.split(" ", 1)[1] for q, s in r["cells"].items() if q.startswith("cell ") and (s["read"] or R_made(q, s))} | {q.split(" ", 1)[1][:-7] for q, s in r["cells"].items() if q.startswith("len ") and (s["read"] or R_made(q, s))} for f in (S / d).glob("rows_w2*.jsonl") for r in map(json.loads, open(f, encoding="utf-8"))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=("run",)); ap.add_argument("--exec", required=True); ap.add_argument("--out", required=True); ap.add_argument("--part", type=int, nargs=2, default=(0, 1)); ap.add_argument("--shift", choices=("var", "node", "width")); ap.add_argument("--only"); ap.add_argument("--post", default="post20"); ap.add_argument("--range", default="range_iq"); ap.add_argument("--cells", default="range_cmp"); a = ap.parse_args(); o = pathlib.Path(a.out).resolve(); assert B / "sealed" in o.parents; o.mkdir(parents=True, exist_ok=True)
    E = R.extract(); D = {0: sorted((S / a.post).glob("c[0-9][0-9]")), 1: sorted((S / a.range).glob("c[0-9][0-9]"))}; D[2] = D[1]; F = {w: R.engine_records(D[w], w)[1] for w in D}; K = read_cells(a.cells); ts = json.loads(R.TARGETS.read_text(encoding="utf-8"))
    if a.only: want = {l.strip() for l in open(a.only, encoding="utf-8")}; ts = [t for t in ts if t["case_id"] in want]
    with open(o / ("rows_%d_%d.jsonl" % tuple(a.part)), "w", encoding="utf-8", newline="\n") as z:
        for t in R.part(ts, a):
            r = one(t, E, {w: R.load(F[w], t["case_id"]) for w in F}, K[t["case_id"]], a); r["no"] = dict(r["no"]); z.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("ok", a.part, flush=True)


def R_made(q, s):
    import range_metrics as M
    return M.made(q, s)


if __name__ == "__main__": main()
