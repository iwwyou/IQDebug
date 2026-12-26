# -*- coding: utf-8 -*-
"""문장마다의 실제 값(설계와 정의 baselines/STATEMENT_VALUES_DESIGN.md). 엔진은 쓰지 않는다. range_exec.py 를 고치지 않고 그 위에 얹는다:
추적기에 "문장이 시작될 때의 스택(과 필요하면 memory)"을 더하고, 조합의 줄에 ev 를 더한다. 나머지(준비, 빠른 길, 대조, 이어 하기)는 range_exec.py 그대로이다.
usage(저장소 뿌리): stmt_exec.py run --out sealed/records/range_exec/<폴더> [--only 파일]
줄의 ev = [[활성 번호, 문장 번호, 쓰기 수, 그때까지 실행한 문장 수, [변수마다의 word 또는 memory 값]] …](반복문·어셈블리에 들어가면 [활성, 문장, null] 표시만), 줄의 ws = 대상의 저장 쓰기 [[slot, 값]], 줄의 acts = [[함수의 선언 번호, 부른 활성, 부른 문장]], 줄의 evn = 점검의 수, 줄의 rets = 대상 함수가 나갈 때 스택의 반환값.
머리의 tab = {문장: [[변수의 선언 번호, 이름, 형식, 자리의 꼴]]}. 활성 = 함수가 한 번 불린 것.
문장의 시작: 문장에 속한 명령으로 처음 들어간 때. 문장이 constant 를 먼저 계산하면 그 명령의 소스 자리는 문장이 아니라 constant 의 선언이므로, 바로 앞에 이어진 그런 명령들의 처음을 시작으로 본다.
자리: 최적화를 끈 옛 코드 생성기는 [돌아갈 곳, 파라미터, 반환 변수, modifier 의 것, 살아 있는 지역변수] 차례로 쌓는다. 문장의 시작에서 높이가 그 합과 다르면 쓰지 않고 센다."""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import range_exec as RE, exec_record as X, common as C, case_v2 as V      # noqa: E402
LOOPS = {"ForStatement", "WhileStatement", "DoWhileStatement"}; BLOCKS = {"Block", "UncheckedBlock"}; MEMMAX = 4096
TRACER = X.PROJ_TRACER.replace("{out: [],", "{out: [], caps: [], pcs: __PCS__, tgt: \"__TGT__\",").replace("   this.out.push(", """   var want = this.pcs[log.getPC()];
   if (want && toHex(log.contract.getAddress()).toLowerCase() == this.tgt) {
     var all = [];
     for (var j = len - 1; j >= 0; j--) all.push(log.stack.peek(j).toString(16));
     this.caps.push([this.out.length, all, want == 2 ? toHex(log.memory.slice(0, log.memory.length())) : ""]);
   }
   this.out.push(""").replace("steps: this.out}", "steps: this.out, caps: this.caps}")
assert TRACER.count("this.caps.push") == 1 and TRACER.count("caps: this.caps") == 1


# ── 소스 쪽: 문장마다 스택에 있는 변수 ─────────────────────────
def size(vd):
    """스택에서 차지하는 칸의 수."""
    t, loc = vd["typeDescriptions"]["typeString"], vd.get("storageLocation")
    if loc == "calldata" and (t.split(" calldata")[0].endswith("[]") or re.match(r"(bytes|string)\b(?!\d)", t)): return 2
    return 2 if t.startswith("function ") and " external" in t else 1


def place(vd):
    """값을 어떻게 읽는가: value / memory / calldata / storage(자리 번호라 견주지 않음) / function."""
    t, loc = vd["typeDescriptions"]["typeString"], vd.get("storageLocation")
    return loc if loc in ("memory", "calldata", "storage") else "function" if t.startswith("function ") else "storage" if t.startswith("mapping(") else "value"


def scopes(body):
    """본문 → ({문장 id: 그 문장이 시작될 때 살아 있는 지역변수들}, {`_` 의 문장 id: 같은 것}, 반복문 안의 문장 id)."""
    at, hole, loop = {}, {}, set()

    def visit(n, sc, lp):
        t = n["nodeType"]
        if t in BLOCKS:
            sc = list(sc)
            for s in n["statements"]: visit(s, sc, lp)
            return
        at[n["id"]] = list(sc)
        if lp or t in LOOPS: loop.add(n["id"])
        if t == "PlaceholderStatement": hole[n["id"]] = list(sc)
        elif t == "VariableDeclarationStatement": sc += [d for d in n["declarations"] if d]
        elif t == "IfStatement":
            for k in ("trueBody", "falseBody"):
                if n.get(k): visit(n[k], list(sc), lp)
        elif t == "ForStatement":
            sc = list(sc)
            if n.get("initializationExpression"): visit(n["initializationExpression"], sc, True)
            if n.get("loopExpression"): visit(n["loopExpression"], list(sc), True)
            visit(n["body"], list(sc), True)
        elif t in LOOPS: visit(n["body"], list(sc), True)
        elif t == "TryStatement":
            for c in n["clauses"]: visit(c["block"], list(sc) + [p for p in (c.get("parameters") or {}).get("parameters") or []], lp)
    visit(body, [], False); return at, hole, loop


def cut(x, t):
    """스택의 word 를 타입의 폭으로 자른 수(부호는 그대로 두 보수). 값 형식이 아니면 그대로."""
    n = int(x, 16)
    if m := re.match(r"bytes(\d+)\b", t): return n >> (8 * (32 - int(m[1])))
    b = 160 if t.startswith(("address", "contract ", "interface ")) else 8 if t.startswith("enum ") else 1 if t.startswith("bool") else int((re.match(r"u?int(\d*)\b", t) or [0, "256"])[1] or 256)
    return int(n != 0) if b == 1 else n & ((1 << b) - 1)


class Source:
    """한 빌드의 함수와 modifier."""
    def __init__(self, idx):
        self.idx, self.fn, self.of, self.mod, self.memo = idx, {}, {}, {}, {}; self.const = [X._src(n) for n in idx.by_id.values() if n["nodeType"] == "VariableDeclaration" and n.get("constant")]
        for n in idx.by_id.values():
            if n["nodeType"] in ("FunctionDefinition", "ModifierDefinition") and n.get("body"):
                at, hole, loop = scopes(n["body"]); self.fn[n["id"]] = (n, at, hole, loop); self.of.update({i: n["id"] for i in at})

    def constant(self, rng):
        """소스의 자리가 constant 선언의 안인가."""
        if rng not in self.memo: self.memo[rng] = any(f == rng[2] and s <= rng[0] and rng[0] + rng[1] <= s + l for s, l, f in self.const)
        return self.memo[rng]

    def between(self, fd):
        """본문과 반환 변수 사이에 놓일 수 있는 변수의 목록들(modifier 의 `_` 가 여럿이면 여럿)."""
        if fd["id"] not in self.mod:
            opts = [[]]
            for m in fd.get("modifiers") or []:
                d = self.idx.by_id.get(m["modifierName"].get("referencedDeclaration")) or {}
                if d.get("nodeType") != "ModifierDefinition" or d["id"] not in self.fn: continue      # 부모 생성자이거나 본문이 없음
                opts = [o + d["parameters"]["parameters"] + h for o in opts for h in self.fn[d["id"]][2].values()]
            self.mod[fd["id"]] = opts
        return self.mod[fd["id"]]


def memory(vd_or_type, ptr, mem, by, depth=0):
    """memory 의 값 → 나무(수 · {멤버: …} · [원소 …] · "0x…" 글). tn = typeName 마디."""
    tn = vd_or_type; w = lambda p: int.from_bytes(mem[p:p + 32].ljust(32, b"\0"), "big"); t = tn.get("nodeType")
    if depth > 4 or ptr >= len(mem) + 32: return None
    ref = lambda q: q.get("nodeType") == "ArrayTypeName" or q.get("nodeType") == "UserDefinedTypeName" and (by.get(q.get("referencedDeclaration")) or {}).get("nodeType") == "StructDefinition" or q.get("nodeType") == "ElementaryTypeName" and q["name"] in ("string", "bytes"); at = lambda q, p: memory(q, w(p), mem, by, depth + 1) if ref(q) else w(p)
    if t == "ArrayTypeName":
        n = w(ptr) if tn.get("length") is None else None; first = ptr + 32 if n is not None else ptr
        if n is None: m = re.search(r"\[(\d+)\]( memory| storage| calldata|$)", tn["typeDescriptions"]["typeString"]); n = int(m[1])
        return {"len": n, "el": [at(tn["baseType"], first + 32 * i) for i in range(min(n, 64))]}
    if t == "UserDefinedTypeName": return {m["name"]: at(m["typeName"], ptr + 32 * i) for i, m in enumerate(by[tn["referencedDeclaration"]]["members"]) if m["typeName"]["nodeType"] != "Mapping"}
    if t == "ElementaryTypeName": n = w(ptr); return {"hex": mem[ptr + 32:ptr + 32 + min(n, 1024)].hex(), "n": n}
    return None


# ── 추적 쪽 ───────────────────────────────────────────────────
CUR = {}


def prepare(b, idx, code_map, addr):
    """대상 코드에서 멈춰 볼 자리: 문장에 처음 들어갈 수 있는 명령(앞 명령이 그 문장이 아니거나 점프로 올 수 있음), 함수의 입구, 함수에서 나가는 점프."""
    src = Source(idx); sm, i2pc = code_map["sm"], {i: p for p, i in code_map["pc2i"].items()}; fr = {X._src(n): n for n, *_ in src.fn.values() if n["nodeType"] == "FunctionDefinition"}; pcs, prev, pk = {}, None, False; code = bytes.fromhex(code_map["art"]["code"].replace("_", "0").replace("$", "0"))
    for i, (s, l, f, j) in enumerate(sm):
        if i not in i2pc: break
        n = idx.stmt_at(s, l, f) if f >= 0 else None; op = code[i2pc[i]]
        if n is not None and (prev is not n or op == 0x5b) and n["id"] in src.of:
            fd, at, _, loop = src.fn[src.of[n["id"]]]
            if n["id"] not in loop and n["nodeType"] not in ("InlineAssembly", "PlaceholderStatement"):
                vs = at[n["id"]] + (fd["parameters"]["parameters"] + fd["returnParameters"]["parameters"] if fd["nodeType"] == "FunctionDefinition" else fd["parameters"]["parameters"]); pcs[i2pc[i]] = 2 if any(place(v) == "memory" for v in vs) else 1
        elif (s, l, f) in fr and (op == 0x5b or op == 0x56 and j == "o"): pcs[i2pc[i]] = 1
        ck = n is None and f >= 0 and src.constant((s, l, f))
        if ck and (not pk or op == 0x5b): pcs[i2pc[i]] = 2
        prev, pk = n, ck
    CUR.update(hs={}, src=src, idx=idx, pcs=pcs, entry=fr, addr=addr.lower(), map=code_map, tab={}, tracer=TRACER.replace("__PCS__", json.dumps({str(k): v for k, v in pcs.items()})).replace("__TGT__", addr.lower()))


def traced(anvil, tx, overrides=None):
    opt = {"tracer": CUR["tracer"]}
    if overrides: opt["blockOverrides"] = overrides
    r = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt]); out = X.proj_to_struct(r); out["caps"] = r["caps"]; out["input"] = tx["data"]; return out


def events(tr, map_of, mocks):
    """추적 → (ev, ws, acts, 점검의 수). 문장에 들어갔다는 판정은 exec_record.analyze_trace 와 같다."""
    src, idx, T = CUR["src"], CUR["idx"], CUR["addr"]; caps = {c[0]: c for c in tr["caps"]}; logs = tr["structLogs"]; n = collections.Counter(); ev, ws, acts = [], [], []; frames = []; done = set()
    new = lambda code, store: {"code": code, "store": store, "map": map_of(code) if code else None, "cur": None, "ist": [], "act": None, "w": 0}
    frames.append(new(T, T)); lost = False; cnt = 0; hs = CUR["hs"]
    for k, lg in enumerate(logs):
        d, op, st = lg["depth"], lg["op"], lg["stack"]
        while d < len(frames):
            f = frames.pop(); end = logs[k - 1]["op"]
            if f["w"] and end not in RE.OK_END: lost = True; n["되돌려진 안쪽 호출의 쓰기"] += 1
            elif f["w"]: frames[-1]["w"] += f["w"]
        if d > len(frames):
            p = logs[k - 1]
            if p["op"] in X.CALL_OPS: to = RE.low160(p["stack"][-2]); frames.append(new(to, frames[-1]["store"] if p["op"] in ("DELEGATECALL", "CALLCODE") else to))
            else: frames.append(new(None, None))
        fr = frames[-1]; m = fr["map"]; node, jt, rng = None, "-", None
        if m:
            i = m["pc2i"].get(lg["pc"])
            if i is not None and i < len(m["sm"]):
                s, l, f, jt = m["sm"][i]
                if f >= 0: node, rng = idx.stmt_at(s, l, f), (s, l, f)
        mine = fr["code"] == T
        if mine and node is None and rng and src.constant(rng): fr["const"] = k if fr.get("const") is None else fr["const"]
        elif node is None: fr["const"] = None
        if mine and k and op == "JUMPDEST" and rng in CUR["entry"] and fr.get("into"):
            fd = CUR["entry"][rng]; c = caps.get(k)
            if c is None: n["입구의 스택 없음"] += 1
            else: P = sum(map(size, fd["parameters"]["parameters"])); up = fr["act"]; acts.append([fd["id"], None if up is None else up["no"], fr["cur"]["id"] if fr["cur"] else None]); fr["act"] = {"no": len(acts) - 1, "fd": fd, "base": len(c[1]) - P, "up": up, "seen": set()}
        fr["into"] = op == "JUMP" and jt == "i"
        if node is not None and (fr["cur"] is None or node["id"] != fr["cur"]["id"]):
            fr["cur"] = node; hs.setdefault(node["id"], idx.stmt_id(node).startswith(C.HARNESS_DIR + "/")); cnt += not hs[node["id"]]
            if mine and node["id"] in src.of and node["nodeType"] != "PlaceholderStatement":
                own, at, _, loop = src.fn[src.of[node["id"]]]
                if node["id"] not in loop and node["nodeType"] != "InlineAssembly": point(k, caps.get(k if fr.get("const") is None else fr["const"]), node, own, at, fr, ev, ws, n, lost, cnt - (not hs[node["id"]]))
                elif fr["act"] and (not ev or ev[-1][:3] != [fr["act"]["no"], node["id"], None]): ev.append([fr["act"]["no"], node["id"], None])
        if node is not None: fr["const"] = None
        if jt == "i" and op == "JUMP": fr["ist"].append((fr["cur"], fr["act"]))
        elif jt == "o" and op == "JUMP" and fr["ist"]:
            a = fr["act"]
            if mine and a and rng in CUR["entry"] and CUR["entry"][rng]["id"] == a["fd"]["id"] and (c := caps.get(k)):
                R = a["fd"]["returnParameters"]["parameters"]; z = sum(map(size, R)); n["나갈 때 높이가 맞음" if len(c[1]) == a["base"] + z else "나갈 때 높이가 다름"] += 1
                if a["fd"]["id"] == CUR["fd"] and CUR["ret"] is None and len(c[1]) == a["base"] + z: CUR["ret"] = c[1][a["base"] - 1:a["base"] - 1 + z] if z else []
            fr["cur"], fr["act"] = fr["ist"].pop()
        if op == "SSTORE" and len(st) >= 2 and fr["store"] == T: ws.append([st[-1], st[-2]]); fr["w"] += 1
    return ev, ws, acts, dict(n)


def point(k, c, node, own, at, fr, ev, ws, n, lost, cnt):
    a = fr["act"]
    if c is None: n["문장의 스택 없음"] += 1; return
    if a is None: n["활성을 모름"] += 1; return
    src, fd = CUR["src"], a["fd"]; par, ret = fd["parameters"]["parameters"], fd["returnParameters"]["parameters"]; H = len(c[1]); head = a["base"] + sum(map(size, par + ret))
    if own["id"] == fd["id"]: opts = [(o, at[node["id"]]) for o in src.between(fd)]
    elif own["nodeType"] == "ModifierDefinition":
        opts, pre = [], [[]]                               # modifier 의 문장: 앞선 modifier 들의 것 + 이 modifier 의 인자와 지역변수
        for m in fd.get("modifiers") or []:
            d = src.idx.by_id.get(m["modifierName"].get("referencedDeclaration")) or {}
            if d.get("nodeType") != "ModifierDefinition" or d["id"] not in src.fn: continue
            if d["id"] == own["id"]: opts = [(o + d["parameters"]["parameters"], at[node["id"]]) for o in pre]; break
            pre = [o + d["parameters"]["parameters"] + h for o in pre for h in src.fn[d["id"]][2].values()]
    else: n["문장이 지금 함수의 것이 아님"] += 1; return
    fit = [o for o in opts if head + sum(map(size, o[0] + o[1])) == H]
    if not fit: n["이미 지난 문장으로 되돌아옴(높이가 다름)" if (a["no"], node["id"]) in a["seen"] else "높이가 다름"] += 1; return
    a["seen"].add((a["no"], node["id"]))
    n["높이가 맞음"] += 1; mid, loc = fit[0]; q, vals = a["base"], []
    if len({tuple(v["id"] for v in o[0]) for o in fit}) > 1: n["modifier 의 자리가 여럿"] += 1
    tab = CUR["tab"].setdefault(str(node["id"]), None); row = par + ret + (mid if own["id"] != fd["id"] else []) + loc
    skip = 0 if own["id"] != fd["id"] else sum(map(size, mid)); pos = a["base"]
    for i, v in enumerate(row):
        if i == len(par) + len(ret): pos += skip
        z, pl = size(v), place(v); w = c[1][pos:pos + z]; pos += z
        if pl == "memory": vals.append({"mem": memory(v["typeName"], int(w[0], 16), bytes.fromhex(c[2][2:]), src.idx.by_id)})
        else: vals.append(w[0] if z == 1 else w)
    if tab is None: CUR["tab"][str(node["id"])] = {"fn": own["id"], "kind": node["nodeType"], "at": src.idx.stmt_id(node), "vars": [[v["id"], v["name"], v["typeDescriptions"]["typeString"], place(v)] for v in row]}
    elif [x[0] for x in tab["vars"]] != [v["id"] for v in row]: n["문장의 변수가 길마다 다름"] += 1; return
    ev.append([a["no"], node["id"], -1 if lost else len(ws), cnt, vals])


_digest, _function, _version = RE.digest, RE.function, RE.version


def digest(tr, r, idx, cmap, code_of, target, mocks, words):
    row, path = _digest(tr, r, idx, cmap, code_of, target, mocks, words); seen = {}

    def map_of(a):
        if a not in seen: seen[a] = None if a in mocks else cmap.match(code_of(a))
        return seen[a]
    CUR["ret"] = None; ev, ws, acts, n = events(tr, map_of, mocks); row.update(ev=ev, ws=ws, acts=acts, evn=n, rets=CUR["ret"]); return row, path


def function(job, anvil, b, idx, cmap, case0, addr, fd, *rest):
    prepare(b, idx, cmap.match(C.rpc(anvil.url, "eth_getCode", [addr, "latest"])), addr); CUR["fd"] = fd["id"]
    r0 = _function(job, anvil, b, idx, cmap, case0, addr, fd, *rest)
    if job["result"]: job["result"]["head"].update(tab=CUR["tab"], fd=fd["id"], rt=[[v["typeDescriptions"]["typeString"], place(v)] for v in fd["returnParameters"]["parameters"]], body=[X._src(fd["body"])[0], sum(X._src(fd["body"])[:2])], names={str(n["id"]): n["name"] for n, *_ in CUR["src"].fn.values()})
    return r0


def patch():
    RE.digest, RE.function, RE._trace_call = digest, function, traced
    RE.version = lambda: {**_version(), "stmt_exec.py": RE.sha(open(os.path.join(HERE, "stmt_exec.py"), "rb").read())}


if __name__ == "__main__":
    import argparse
    sys.stdout.reconfigure(encoding="utf-8"); ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("mode", choices=("run",)); ap.add_argument("--out", required=True); ap.add_argument("--only"); ap.add_argument("--state", default="override")
    patch(); RE.run(ap.parse_args())
