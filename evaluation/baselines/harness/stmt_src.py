# -*- coding: utf-8 -*-
"""확인용 — 소스에 기록하는 문장을 넣어 같은 지점의 값을 얻는다(STATEMENT_VALUES_DESIGN.md 1.2 절). stmt_exec.py(스택의 자리)와 값이 같은지 보는 데만 쓴다.
대상 본문의 문장 앞에 __Obs.u(번호, 값) 을 넣는다. 그 호출은 되돌려 주기만 하는 프리컴파일(0x04)을 불러 추적에 값만 남기고, 잡아 둔 memory 를 쓰지 않는다.
usage(저장소 뿌리): stmt_src.py run --out <폴더> --only 파일 [--base]      (--base 는 범위 칸마다 가운데 값과 그 이웃 하나, 곧 2^k 조합만)
                    stmt_src.py compile <i> <n>                              850 의 고친 소스를 컴파일만 한다(anvil 없음) → sealed/records/stmt_src/compile_i.jsonl
                    stmt_src.py check <stmt_exec 의 폴더> <이 길의 폴더> [<둘째 짝> …]   두 길의 값이 지점·변수·조합마다 같은가(수만). 짝을 여럿 주면 짝마다와 합을 낸다. 다르면 종료 코드 1
850 의 대조(실행 없음, IQDEBUG_SOLC_DIR=evaluation/solc, R = evaluation/baselines/sealed/records/range_exec):
  .venv/Scripts/python.exe evaluation/baselines/harness/stmt_src.py check R/stmt_main R/src_main R/stmt_fix R/src_fix
한 조합이 같은 문장을 두 번 지나면(if 의 본문을 마치고 되돌아옴 등) 두 길 모두 첫 기록을 쓴다. 이름 없는 변수는 소스에서 부를 수 없어 뺀다(B-2026-12-15-268)."""
import collections, glob, gzip, json, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import stmt_exec as SE      # noqa: E402
RE, X, C, V = SE.RE, SE.X, SE.C, SE.V; TAG = 0x5354D7 << 64; NOWF = {}
LIB = """
library __Obs {
    function u(uint256 k, uint256 v) internal pure { function(uint256, uint256) internal pure f; function(uint256, uint256) internal view g = w; assembly { f := g } f(k, v); }
    function w(uint256 k, uint256 v) private view { assembly { let m := mload(0x40) mstore(m, k) mstore(add(m, 32), v) pop(staticcall(gas(), 4, m, 64, 0, 0)) } }
}
"""
TRACER = X.PROJ_TRACER.replace("{out: [],", "{out: [], caps: [],").replace("   this.out.push(", """   if (op == "STATICCALL" && len > 4 && log.stack.peek(1).toString(16) == "4" && log.stack.peek(3).toString(16) == "40") {
     var a = parseInt(log.stack.peek(2).toString(16), 16);
     this.caps.push([this.out.length, toHex(log.memory.slice(a, a + 64))]);
   }
   this.out.push(""").replace("steps: this.out}", "steps: this.out, caps: this.caps}")


def conv(x, t):
    """값 형식의 식 → uint256 식. 값 형식이 아니면 None."""
    if re.match(r"uint\d*\b", t): return f"uint256({x})"
    if re.match(r"int\d*\b", t): return f"uint256(int256({x}))"
    if t.startswith("bool"): return f"({x} ? uint256(1) : uint256(0))"
    if t.startswith("address"): return f"uint256(uint160(address({x})))"
    if t.startswith(("contract ", "interface ")): return f"uint256(uint160(address({x})))"
    if re.match(r"bytes\d+\b", t): return f"uint256(bytes32({x}))"
    return f"uint256({x})" if t.startswith("enum ") else None


def plan(idx, fd):
    """대상 함수 → [(문장, 부모가 블록인가, [(변수 이름, 식)])]."""
    at, _, loop = SE.scopes(fd["body"]); out = []; mem = {}
    for n, par in X._walk(fd["body"]):
        if n.get("id") not in at or n["id"] in loop or n["nodeType"] in ("InlineAssembly", "PlaceholderStatement"): continue
        vis = {v["name"]: v for v in fd["parameters"]["parameters"] + fd["returnParameters"]["parameters"] + at[n["id"]] if v["name"]}; ex = []
        for nm, v in vis.items():
            t, pl = v["typeDescriptions"]["typeString"], SE.place(v)
            if pl == "value" and (c := conv(nm, t)): ex.append((nm, c))
            elif pl == "memory" and t.startswith("struct "):
                for m in idx.by_id[v["typeName"]["referencedDeclaration"]]["members"]:
                    if (c := conv(f"{nm}.{m['name']}", m["typeDescriptions"]["typeString"])): ex.append((f"{nm}.{m['name']}", c))
        out.append((n, par["nodeType"] in SE.BLOCKS, ex))
    return out


def instrument(src, pl):
    """(새 소스, {번호: (문장의 위치 글, 변수)}). 줄은 바뀌지 않는다."""
    ins, key = [], {}

    def end(n):
        t = n["nodeType"]; s, l, _ = X._src(n)
        if t == "IfStatement": return end(n.get("falseBody") or n["trueBody"])
        return s + l if t in SE.BLOCKS or t in ("ForStatement", "WhileStatement", "TryStatement") else src.index(b";", s + l) + 1
    for i, (n, inblock, ex) in enumerate(pl):
        s, l, _ = X._src(n); txt = ""
        for j, (nm, c) in enumerate(ex): k = TAG + i * 1000 + j; key[k] = (f"{s}:{l}", nm); txt += f"__Obs.u({k}, {c}); "
        if not inblock: txt = "{ " + txt; ins.append((end(n), 0, b" }"))
        ins.append((s, 1, txt.encode()))
    for p, _, t in sorted(ins, key=lambda x: (x[0], x[1]), reverse=True): src = src[:p] + t + src[p:]
    return src + LIB.encode(), key


_build = V._build


def build(d, solc, remaps):
    """작업 사본의 대상 파일에 기록을 넣고 빌드한다. 위치는 정규화한 소스를 solc 로 한 번 읽은 AST 에서 얻는다(private 을 여는 고침은 길이가 같아 위치가 바뀌지 않는다)."""
    c = NOWF["case"]; u = V.SP.unit_of(c["target"]); asts, names = {"src/" + k: v["ast"] for k, v in u.out["sources"].items()}, {v["id"]: k for k, v in u.out["sources"].items()}
    idx = X.AstIndex({"asts": asts, "id2path": {}, "srcs": {}}); rel = c["file"].split("/", 2)[2]; fd = V.find_function(idx, V.find_contract(idx, rel, c["contract"]), c["function"], [p["type"] for p in c["params"]]); at = names[X._src(fd)[2]]; fp = os.path.join(d, "src", *at.split("/"))
    with open(fp, "rb") as f: raw = f.read()
    with open(os.path.join(V.NORM, c["file"].split("/")[1], *at.split("/")), "rb") as f: norm = f.read()
    if len(raw) != len(norm) or sum(x != y for x, y in zip(raw, norm)) > 8 or b"\r" in raw: raise RuntimeError("작업 사본이 정규화한 소스와 다름")
    new, NOWF["key"] = instrument(raw, plan(idx, fd))
    with open(fp, "wb") as f: f.write(new)
    return _build(d, solc, remaps)


def traced(anvil, tx, overrides=None):
    opt = {"tracer": TRACER}
    if overrides: opt["blockOverrides"] = overrides
    r = C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt]); out = X.proj_to_struct(r); out["caps"] = r["caps"]; return out


def digest(tr, *rest):
    row, path = SE._digest(tr, *rest); log = []
    for _, h in tr["caps"]:
        k, v = int(h[2:66], 16), h[66:130]
        if k in NOWF["key"]: log.append([*NOWF["key"][k], hex(int(v, 16))[2:]])
    row["log"] = log; return row, path


def differs(a, pa, b, pb, jumps=True):
    """고친 소스는 위치가 다르므로 종료·반환·쓰기만 본다."""
    return ["exit." + k for k in ("kind", "panic_code", "error_string", "return_data") if a["exit"].get(k) != b["exit"].get(k)] + [k for k in ("sstore_seq",) if a[k] != b[k]]


def function(job, anvil, b, idx, cmap, case0, *rest):
    if NOWF["base"]:
        case0 = json.loads(json.dumps(case0)); job["n"] = 1
        for v in case0["range"]["vars"]: lo, hi = v["bounds"]["2"]; q = [v["center"], v["center"] + 1] if hi > v["center"] else [v["center"] - 1, v["center"]] if lo < v["center"] else [v["center"]] * 2; v["bounds"] = {"1": q, "2": q}; job["n"] *= q[1] - q[0] + 1
    return SE._function(job, anvil, b, idx, cmap, case0, *rest)


def run(a):
    RE.digest, RE.function, RE._trace_call, RE.differs, V._build = digest, function, traced, differs, build; old = V.run_function; NOWF["base"] = a.base
    def rf(tid, cases, key): NOWF["case"] = cases[0]; return old(tid, cases, key)
    V.run_function = rf; ver = RE.version; RE.version = lambda: {**ver(), "stmt_src.py": RE.sha(open(os.path.join(HERE, "stmt_src.py"), "rb").read()), "base": str(a.base)}; RE.run(a)


def compile_all(i, n, only=None):
    """컴파일만. 안 되는 것의 까닭(스택이 깊음 등)을 남긴다."""
    ts = json.load(open(RE.TARGETS, encoding="utf-8")); ts = [t for t in ts if only is None or t["case_id"] in only]; ts = ts[i * len(ts) // n:(i + 1) * len(ts) // n]; out = os.path.join(C.BASE, "sealed/records/stmt_src"); os.makedirs(out, exist_ok=True); C.WORK = os.path.join(C.WORK, "_s%d" % i); V._build = build; k = collections.Counter()
    with open(os.path.join(out, f"compile_{'ten_' if only else ''}{i}.jsonl"), "w", encoding="utf-8") as z:
        for t in ts:
            NOWF["case"] = json.load(open(os.path.join(C.BASE, t["file"]), encoding="utf-8"))
            try: b, _ = V.build_target(os.path.basename(os.path.dirname(t["file"])), "k"); r = "ok" if b["ok"] else "stack too deep" if "too deep" in str(b.get("log")) else "그 밖: " + str(b.get("log"))[:300]
            except Exception as e: r = f"예외 {type(e).__name__}: {e}"[:300]
            k[r[:40]] += 1; z.write(json.dumps({"case_id": t["case_id"], "r": r}, ensure_ascii=False) + "\n")
    print(i, dict(k), flush=True)


def check(pairs):
    """짝마다의 수와 합 → 다른 것이 없는가. 읽기만 하므로 세 프로세스로 나눈다."""
    from multiprocessing import Pool
    tot = collections.Counter()
    with Pool(3) as pool:
        for d1, d2 in pairs:
            fs = sorted(glob.glob(os.path.join(d2, "*.jsonl.gz"))); n = collections.Counter()
            for c in pool.imap_unordered(check_one, [(d1, fs[i::12]) for i in range(12)]): n.update(c)
            tot.update(n); print(os.path.basename(d1), "|", os.path.basename(d2), dict(sorted(n.items())), flush=True)
    print("합", dict(sorted(tot.items()))); return not (tot["다름"] or tot["종료·쓰기·반환이 다름"] or tot["스택 쪽 결과가 없는 함수"]) and tot["같음"] > 0


def check_one(job):
    """두 길 — 지점·변수·조합마다 word 가 같은가."""
    d1, files = job; n = collections.Counter()
    for f in files:
        g = os.path.join(d1, os.path.basename(f))
        if not os.path.exists(g): n["스택 쪽 결과가 없는 함수"] += 1; continue
        (h1, _, *r1), (h2, _, *r2) = ([json.loads(l) for l in gzip.open(p, "rt", encoding="utf-8")] for p in (g, f)); n["함수"] += 1; tab = h1["tab"]; by = {}
        for x in r1: by[tuple(x["i"])] = x
        for y in r2:
            x = by[tuple(c1["values"].index(c2["values"][i]) for c1, c2, i in zip(h1["cells"], h2["cells"], y["i"]))]; n["조합"] += 1
            if differs(x, None, y, None): n["종료·쓰기·반환이 다름"] += 1
            top = next((i for i, q in enumerate(x["acts"]) if q[0] == h1["fd"]), None); a, b, ty = {}, {}, {}
            for e in x["ev"]:
                if e[0] == top and e[2] is not None:
                    q = tab[str(e[1])]
                    for (_, nm, t, pl), w in zip(q["vars"], e[4]):
                        if pl == "value" and nm: ky = q["at"].split(":", 1)[1], nm; a.setdefault(ky, w); ty[ky] = t
                        elif pl == "memory" and nm and isinstance((w or {}).get("mem"), dict) and not {"el", "hex"} & set(w["mem"]):
                            for m, v in w["mem"].items():
                                if isinstance(v, int): a.setdefault((q["at"].split(":", 1)[1], f"{nm}.{m}"), hex(v)[2:])
            for s, nm, w in y["log"]: b.setdefault((s, nm), w)
            for k in b.keys() | a.keys():
                if k not in a: n["소스 쪽에만"] += 1
                elif k not in b: n["스택 쪽에만(modifier 의 문장)" if k[0] not in {s for s, _ in b} and not (h1["body"][0] <= int(k[0].split(":")[0]) < h1["body"][1]) else "스택 쪽에만"] += 1
                else:
                    same = SE.cut(a[k], ty[k]) == SE.cut(b[k], ty[k]) if k in ty else int(a[k], 16) == int(b[k], 16); n["같음" if same else "다름"] += 1; n["그 가운데 자르기 전에는 다름"] += same and int(a[k], 16) != int(b[k], 16)
            vals = collections.Counter((s, w) for (s, _), w in b.items()); n["한 지점에서 값이 같은 변수의 짝"] += sum(v * (v - 1) // 2 for v in vals.values())
    return n


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "compile": compile_all(int(sys.argv[2]), int(sys.argv[3]), {l.strip() for l in open(sys.argv[4], encoding="utf-8")} if len(sys.argv) > 4 else None)
    elif sys.argv[1] == "check": sys.exit(0 if check(list(zip(sys.argv[2::2], sys.argv[3::2]))) else 1)
    else:
        import argparse; ap = argparse.ArgumentParser(); ap.add_argument("mode"); ap.add_argument("--out", required=True); ap.add_argument("--only"); ap.add_argument("--base", action="store_true"); ap.add_argument("--state", default="override"); run(ap.parse_args())
