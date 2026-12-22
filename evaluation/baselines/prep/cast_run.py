# -*- coding: utf-8 -*-
"""cast call 디버거(W2)의 명령 목록을 실제로 실행해 기준 실행과 견주고, 되는 것 가운데 가장 짧은 것을 고른다. run.py --w2 가 부른다.
길을 고르고 빼 보는 동안은 목록과 같은 일(castgen 의 steps)을 노드에 RPC 로 바로 한다(명령 하나가 1–2 초라 모두 명령으로 하면 며칠이 걸린다). 고른 목록은 --w2cmd 일 때 명령 그대로 실행해 결과가 같은지 본다.
명령 그대로의 실행: 목록의 첫 줄대로 anvil 을 켜고(기본 자리 8545), 나머지를 sh 로 차례로 실행한다. 끝 줄은 셋으로 나눠 본다: (1) 디버거 없이(반환 데이터·되돌림 데이터), (2) `--trace -vvvvv`(저장 쓰기), (3) 고른 것은 목록 그대로 `--debug` 로 열어 기록이 실렸는지.
견주는 것: 종료, 되돌림·반환 데이터(안에서만 부르는 함수는 H 의 go() 가 반환을 돌려주지 않으므로 보지 못함), 대상의 slot 마다 마지막 값.
고르는 차례: 손으로 적어야 하는 자리의 값이 적은 것 → 문장 + 명령이 적은 것 → 길의 차례.
빼기: W1 에서 빼도 되던 것과, 보낸 계정과 같은 주소를 가진 값(배포하는 계정이 보낸 계정과 같아 생성자가 이미 넣었을 수 있다)을 뺀 것부터 해 보고(안 되면 뒤의 것 없이, 그다음 외부 응답은 빼지 않고), 그다음 명령줄에 적는 저장 값을 정한 차례로 하나씩 빼 본다. 시각·블록·보낸 계정은 명령의 인자일 뿐이라 문장과 명령의 수를 바꾸지 않으므로 빼 보지 않는다."""
import json, os, pathlib, re, shutil, socket, subprocess, time, urllib.request
import castgen as K, gen as G, vary as VV
from project import B, V, count, masks, quick, res_text, sha
BIN = B / "forge" / "bin"
PORT = 8545
STEP = (1, 4)


def bash():
    """Git Bash(System32 의 bash 는 WSL 이다)."""
    g = pathlib.Path(shutil.which("git")).resolve()
    for p in g.parents:
        for q in (p / "bin/bash.exe", p / "usr/bin/bash.exe"):
            if q.exists():
                return str(q)
    raise SystemExit("bash 를 찾지 못함")


BASH = bash()


def rpc(method, *params, raw=False):
    q = urllib.request.Request(f"http://127.0.0.1:{PORT}", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(), {"Content-Type": "application/json"})
    x = json.loads(urllib.request.urlopen(q, timeout=60).read())
    return x if raw else x["result"]


class Node:
    """목록의 첫 줄대로 켠 anvil."""
    def __init__(self, line, vs):
        for v in vs:
            n, x = v.split("=", 1)
            line = line.replace("$" + n, x)
        if self.up():
            raise SystemExit(f"{PORT} 번 자리를 다른 프로그램이 쓰고 있음")
        self.p = subprocess.Popen([str(BIN / "anvil.exe"), *line.split()[1:]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        for _ in range(200):
            if self.up():
                rpc("eth_chainId")
                return
            if self.p.poll() is not None:
                raise SystemExit("anvil 이 켜지지 않음: " + line)
        self.stop()
        raise SystemExit("anvil 이 답하지 않음")

    @staticmethod
    def up():
        """자리가 열려 있는가. Windows 에서는 닫힌 자리에 이으려 하면 2 초를 기다리므로 짧게 끊는다."""
        with socket.socket() as s:
            s.settimeout(0.1)
            return s.connect_ex(("127.0.0.1", PORT)) == 0

    def stop(self):
        self.p.kill()
        self.p.wait()


def sh(P, vs, cmds, stdin=""):
    t = time.perf_counter()
    text = "\n".join(["set -e", *vs, *cmds]) + "\n"
    f = P.d / "run.sh"
    f.write_text(text, encoding="utf-8", newline="\n")
    env = dict(os.environ, PATH=str(BIN) + os.pathsep + os.environ["PATH"], MSYS2_ARG_CONV_EXCL="*", MSYS_NO_PATHCONV="1", NO_COLOR="1")
    q = subprocess.run([BASH, "run.sh"], cwd=P.d, capture_output=True, text=True, encoding="utf-8", errors="replace", input=stdin, env=env, timeout=600)
    P.sec["명령"] += time.perf_counter() - t
    return q


def artifact(P, spec):
    f, n = spec.rsplit(":", 1)
    return json.loads((P.d / "out" / f.rsplit("/", 1)[-1] / f"{n}.json").read_text(encoding="utf-8"))


def libs(P):
    def go(spec):
        out, a = [], artifact(P, spec)
        for k in ("bytecode", "deployedBytecode"):
            for p, ls in sorted((a[k].get("linkReferences") or {}).items()):
                for l in sorted(ls):
                    out += [x for x in go(f"{p}:{l}") if x not in out]
                    if (p, l) not in out:
                        out.append((p, l))
        return out
    return go


def make(fn, way, P, f, linked=True):
    x = K.Cast(fn).build(way, P.solc, f'import "../{fn.rel}";\n', f"src/prep/{f}.sol", libs(P) if linked else None)
    if linked:                                          # 코드 크기의 한도를 넘으면 노드의 설정으로 끈다
        spec = f"src/{fn.rel}:{fn.d['name']}" if way[1] == "0" else f"src/prep/{f}.sol:H"
        big = len(artifact(P, spec)["deployedBytecode"]["object"]) // 2 - 1 > 24576
        x["cmds"][0] = x["cmds"][0].replace("@SIZE@", " --disable-code-size-limit --disable-block-gas-limit" if big else "")
    return x


def judge(q, x, fn, ref, r, mask):
    """실행한 글 → (None 또는 다른 까닭, 본 것)."""
    if "@@RAW" not in q.stdout:
        return "명령: 준비가 끝나지 않음: " + " ".join((q.stderr or q.stdout)[-300:].split())[:200], {}
    raw, tr = q.stdout.split("@@RAW", 1)[1].split("@@TRACE", 1)
    ok = "@@OK" in raw
    if ok:
        good = [l.strip() for l in raw.splitlines() if re.fullmatch(r"\s*0x[0-9a-fA-F]*\s*", l)]
        data = good[-1] if good else "0x"
    else:
        m = re.search(r'data: "?(0x[0-9a-fA-F]*)', raw)
        data = m[1] if m else "0x"
    got = {}
    for m in re.finditer(r"@ (0x[0-9a-fA-F]+|\d+)[^:\n]*: (\S+?)(?: \[[^\]]*\])? → (\S+)", tr):
        got[int(m[1], 0)] = int(m[3], 0)
    return core(ok, data, got, " ".join(raw.split())[-160:], x, fn, ref, r, mask)


def core(ok, data, got, note, x, fn, ref, r, mask):
    """종료, 데이터, 대상의 slot 마다 마지막 값 → (None 또는 다른 까닭, 본 것)."""
    want, tgt, old = r["exit"], format(x["target"], "040x"), ref["target"][2:]
    norm = lambda s: s.lower().replace(tgt, old)
    if ok != (want["kind"] == "normal"):
        return f"실행: 종료가 다름: 여기 {'정상' if ok else '되돌림'}, 기준 {want['kind']} ({note})", {}
    if not ok:
        return (None, {"되돌림을 봄": 1}) if norm(data[2:]) == want["return_data"][2:].lower() else ("실행: 되돌림 데이터가 다름: " + (res_text(data) if len(data) > 2 else note), {})
    seen, last = {}, {}
    if not x["go"]:
        if norm(data[2:]) != want["return_data"][2:].lower():
            return "실행: 반환 데이터가 다름", {}
        seen["반환을 봄"] = 1
    for s, v in ref["writes"]:
        last[s] = v
    same = lambda g, s, v: norm("%064x" % g) == "%064x" % v or (g | mask.get(s, 0)) == (v | mask.get(s, 0))
    if fn.lib:                                          # 부르는 계약의 자리가 달라 값만 본다
        left = sorted(last.values())
        bad = [g for g in got.values() if g not in left and norm("%064x" % g) not in ["%064x" % v for v in left]]
        if bad:
            return "실행: 저장 쓰기의 값이 다름", {}
    else:
        for s, v in last.items():
            if s in got:
                if not same(got[s], s, v):
                    return "실행: 저장 쓰기의 값이 다름", {}
            else:                                       # 달라진 것이 없으면 찍히지 않는다: 부르기 전의 값이 이미 그 값인가
                pre = x["over"].get(s)
                if pre is None:
                    pre = int(rpc("eth_getStorageAt", f"0x{x['target']:040x}", hex(s), "latest"), 16)
                if not same(pre, s, v):
                    return "실행: 저장 쓰기의 값이 다름", {}
        if any(s not in last for s in got):
            return "실행: 기준에 없는 자리에 씀", {}
    if last:
        seen["쓰기를 봄"] = len(last)
    return None, seen


def ask(P, x, data, fn, ref, r, mask):
    """켜 둔 노드에 같은 호출을 RPC 로 바로 묻는다(빼 볼 때만. 고른 것은 명령 그대로 다시 돌린다)."""
    q, h, a = x["rq"], lambda n: f"0x{n:x}", lambda n: f"0x{n:040x}"
    ov = {}
    if x["over"]:
        ov.setdefault(a(x["target"]), {})["stateDiff"] = {f"0x{s:064x}": f"0x{v:064x}" for s, v in x["over"].items()}
    for t, b in q["balance"].items():
        ov.setdefault(a(t), {})["balance"] = h(b)
    if q["value"] >= 9 * 10 ** 21:
        ov.setdefault(a(q["from"]), {})["balance"] = h(q["value"])
    for t, sp in q["codes"].items():
        ov.setdefault(a(t), {})["code"] = artifact(P, sp)["deployedBytecode"]["object"] if sp else "0x00"
    bl = {k: h(q[k]) for k in ("time", "number") if q[k] is not None}
    tx = {"to": a(x["target"]), "data": data, "from": a(q["from"]), "value": h(q["value"])}
    e = rpc("eth_call", tx, "latest", ov, bl, raw=True)
    ok = "result" in e
    d = e["result"] if ok else (e["error"].get("data") or "0x")
    got = {}
    if ok:
        z = rpc("debug_traceCall", tx, "latest", {"tracer": "prestateTracer", "tracerConfig": {"diffMode": True}, "stateOverrides": ov, "blockOverrides": bl})
        pre, post = ({int(k, 16): int(v, 16) for k, v in (z[w].get(a(x["target"]), {}).get("storage") or {}).items()} for w in ("pre", "post"))
        got = {s: post.get(s, 0) for s in {*pre, *post} if pre.get(s, 0) != post.get(s, 0)}
    return core(ok, d if isinstance(d, str) else "0x", got, "", x, fn, ref, r, mask)


def linked(P, spec, x, key):
    """실행 파일의 코드(외부 라이브러리의 주소를 채운 것)."""
    b = artifact(P, spec)[key]
    h = b["object"][2:]
    for p, ls in (b.get("linkReferences") or {}).items():
        for l, ats in ls.items():
            for a in ats:
                h = h[:2 * a["start"]] + format(x["libs"][p, l], "040x") + h[2 * (a["start"] + a["length"]):]
    return "0x" + h


def emulate(P, x, fn, ref, r, mask):
    """명령 목록과 같은 일을 RPC 로 → (까닭, 본 것, 켜 둔 노드 또는 None, 부를 때의 calldata)."""
    text = ["cast calldata" + re.split(r" --(?:from|value|block|override)", x["raw"][len("cast call 0x") + 40:])[0]] + [f"cast abi-encode {a}" for s, _, a in x["steps"] if s == "create" and a]
    out = sh(P, x["vars"], text).stdout.split()
    data, args = out[0], iter(out[1:])
    n, frm = Node(x["cmds"][0], x["vars"]), "0x" + G.SENDER[2:].lower()
    why, seen = "명령: 준비가 끝나지 않음", {}
    try:
        for s, a, b in x["steps"]:
            if s == "rpc":
                rpc(a, b)
            elif s == "code":
                rpc("anvil_setCode", f"0x{a:040x}", linked(P, b, x, "deployedBytecode"))
            else:
                tx = {"from": frm, "gas": hex(1 << 40) if "disable-block-gas" in x["cmds"][0] else "0x1c9c380"}
                tx.update({"data": linked(P, a, x, "bytecode") + (next(args)[2:] if b else "")} if s == "create" else {"to": f"0x{a:040x}", "data": "0x" + G.SP.keccak256(b.encode())[:4].hex()})
                e = rpc("eth_sendTransaction", tx, raw=True)
                c = {"status": "0x0"}
                for _ in range(200 if "result" in e else 0):      # 블록에 담길 때까지(최대 10 초)
                    c = rpc("eth_getTransactionReceipt", e["result"])
                    if c:
                        break
                    time.sleep(0.05)
                if not c:
                    raise SystemExit("거래가 블록에 담기지 않음")
                if c["status"] != "0x1":
                    d = (e.get("error") or {})
                    why = f"명령: 준비가 끝나지 않음: {'배포' if s == 'create' else b} 가 되돌림 " + str(d.get("message") or "")[:120]
                    return why, {}, None, data
        why, seen = ask(P, x, data, fn, ref, r, mask)
        return why, seen, None if why else n, data
    finally:
        if why:
            n.stop()


LAST = lambda x: ["echo @@RAW", f"{x['raw']} 2>&1 && echo @@OK || true", "echo @@TRACE", f"{x['trace']} 2>&1 || true"]


def run(P, x, fn, ref, r, mask):
    """목록 하나를 처음부터 명령 그대로 → (까닭, 본 것, 디버거에 실린 걸음)."""
    n = Node(x["cmds"][0], x["vars"])
    try:
        why, seen = judge(sh(P, x["vars"], [c + " > /dev/null" for c in x["cmds"][1:-1]] + LAST(x)), x, fn, ref, r, mask)
        m = why is None and re.search(r"Loaded trace with (\d+) steps", sh(P, x["vars"], [x["cmds"][-1]], stdin="q\n").stdout)
        return why, seen, int(m[1]) if m else 0
    finally:
        n.stop()


def score(x, i):
    t = K.tally(x["cmds"])
    return (x["info"].get("자리를 적은 값", 0), quick(x["sol"]) + t["명령"], i)


def best(P, fns, drops, keep=None):
    """run.best 와 같은 일을 명령 목록으로. keep(열쇠, 상태, 노드) 가 있으면 된 것의 노드가 켜져 있는 동안 부른다."""
    st = {}
    for k in drops:
        fn = fns[k][0]
        fn.drop, s = set(drops[k]), {"tried": {}, "way": None, "x": None, "seen": None, "score": None}
        s["left"] = []
        for i, w in enumerate((*K.WAYS, *K.LATE)):
            try:
                s["left"].append((score(make(fn, w, P, "x", linked=False), i), w))
            except (G.Cannot, V.Stage) as e:
                s["tried"][w] = str(e)
        s["left"].sort()
        st[k] = s
    n = 0
    while todo := {k: s["left"][:STEP[min(n, 1)]] for k, s in st.items() if s["left"] and not s["way"]}:      # 첫 판에서 안 되면 다음부터는 넷씩 함께 컴파일하고 짧은 것부터 실행한다
        n += 1
        P.clear()
        for k, ws in todo.items():
            for _, w in ws:
                x = make(fns[k][0], w, P, f"F{k}_{w}", linked=False)
                P.place(f"F{k}_{w}", {f"src/prep/F{k}_{w}.sol": x["sol"]} if x["sol"] else {})
        bad = P.build()
        for k, ws in todo.items():
            s, (fn, ref, r) = st[k], fns[k]
            s["left"] = s["left"][len(ws):]
            for m, (sc, w) in enumerate(ws):
                if f"F{k}_{w}" in bad:
                    s["tried"][w] = bad[f"F{k}_{w}"]
                    continue
                try:
                    x = make(fn, w, P, f"F{k}_{w}")
                except G.Cannot as e:
                    s["tried"][w] = str(e)
                    continue
                why, seen, node, data = emulate(P, x, fn, ref, r, masks(fn, drops[k]))
                if why:
                    s["tried"][w] = why
                    continue
                s.update(way=w, x=x, seen=seen, score=score(x, sc[2]), data=data)
                try:
                    if keep:
                        keep(k, s)
                finally:
                    node.stop()
                s["tried"].update({w2: "더 길어서 해 보지 않음" for _, w2 in ws[m + 1:]})
                break
    for s in st.values():
        s["tried"].update({w: "더 길어서 해 보지 않음" for _, w in s["left"]})
    return st


def target(P, fns, rows, read1, low1, base, save, cmd=True):
    use = {k: f for k, f in fns.items() if read1[k]["way"]}
    P.clear()
    read = best(P, use, {k: base[k] for k in use})
    drops, w1drop = {}, lambda k: {x for x in low1[k].get("drop", base[k]) if x[0] in ("v", "mock")}
    for k, s in read.items():
        fn = use[k][0]
        if not s["way"]:
            continue
        fn.drop = set(base[k])
        me = set() if fn.lib else {("v", x["path"]) for x in fn.rows() if x["t"].startswith("address") and fn.num(x["v"]) == fn.snd}
        drops[k] = w1drop(k) | me
    more, low, fail = {}, {}, {}

    def peel(k, s):
        """명령줄에 적는 저장 값을 하나씩 빼 본다(배포된 것은 그대로)."""
        fn, ref, r = use[k]
        d, x = set(fn.drop), s["x"]
        data = s["data"]
        for it in [("v", p) for p in x["rest"]]:
            if it in d:
                continue
            fn.drop = d | {it}
            try:
                y = make(fn, s["way"], P, f"F{k}_{s['way']}")
            except G.Cannot:
                continue
            if y["host"] != x["host"] or y["sol"] != x["sol"] or y["cmds"][0] != x["cmds"][0]:
                continue
            if not ask(P, y, data, fn, ref, r, masks(fn, fn.drop))[0]:
                d |= {it}
        fn.drop = d
        more[k] = d
    for cand in (drops, {k: w1drop(k) for k in drops}, {k: {x for x in drops[k] if x[0] != "mock"} for k in drops}):
        rest = {k: v for k, v in cand.items() if k not in low}
        for k, s in best(P, use, rest, keep=peel).items():
            if s["way"] and s["score"] <= read[k]["score"]:
                low[k] = dict(s, drop=set(rest[k]))
            else:
                fail[k] = {w: y for w, y in s["tried"].items() if y.startswith(("실행", "명령", "컴파일"))}
    again = {k: d for k, d in more.items() if k in low and d != low[k]["drop"]}
    for k, s in best(P, use, again).items():
        if s["way"] and s["score"] <= low[k]["score"]:
            low[k] = dict(s, drop=again[k])
        else:
            low[k]["note"] = "명령줄에서 뺀 것을 처음부터 다시 돌렸을 때 확인을 통과하지 못해 앞의 것을 씀"
    todo = []                                           # 명령 그대로 돌려 볼 것 [(열쇠, 이름, 글, 가릴 비트, 놓을 파일)]
    for k in use:
        fn, ref, r = use[k]
        row = rows[k]["W2"] = {}
        for lv, s in (("읽음", read[k]), ("뺌", low.get(k) or dict(read[k], drop=base[k], note=f"뺀 판이 되지 않아 읽음 판을 그대로 씀: {fail.get(k)}"))):
            if not s["way"]:
                row[lv] = {"길": None, "해 본 길": s["tried"]}
                continue
            x = s["x"]
            n, st = count(P.solc, {"src/prep/P.sol": x["sol"]} if x["sol"] else {})
            if n["문장"] != quick(x["sol"]):
                raise SystemExit("W2 문장의 수가 어긋남")
            row[lv] = {"길": s["way"], "셈": {**n, **K.tally(x["cmds"]), **x["info"]}, "문장의 글": st, "명령의 글": [sha(c.encode()) for c in x["cmds"]], "넣은 법": x["how"], "확인": s["seen"], "해 본 길": s["tried"]}
            if "drop" in s:
                row[lv]["뺀 것"] = sorted("·".join(map(str, i)) for i in s["drop"] - base[k])
            if s.get("note"):
                row[lv]["적어 둠"] = s["note"]
            save(rows[k], f"F{k}_W2_{lv}", {".sol": x["sol"], ".sh": "\n".join([*x["vars"], *x["cmds"]]) + "\n"})
            if lv == "읽음" or x["cmds"] != read[k]["x"]["cmds"] or x["sol"] != read[k]["x"]["sol"]:
                todo.append((k, lv, x, masks(fn, s.get("drop", base[k])), f"F{k}_{s['way']}"))
    P.clear()
    for k in use:                                       # 입력 바꾸기: 글은 이미 컴파일된 H 의 것으로 만든다
        if not read[k]["way"]:
            continue
        fn, ref, r = use[k]
        fn.drop, w, f = set(base[k]), read[k]["way"], f"F{k}_{read[k]['way']}"
        go = lambda g: make(g, w, P, f, linked=False)      # 라이브러리를 놓는 명령은 입력과 무관하므로 빼고 견준다
        vr, xv = VV.study(fn, go)
        rows[k]["W2"]["입력 바꾸기"] = {"행": vr, "늘어난 선언": (xv or {"info": {}})["info"].get("변수로 뺀 선언", 0)}
        if xv:
            fn.mark = VV.marks(fn, [c for (c, _), q in zip(fn.inputs(), vr) if q.get("리터럴", 0) >= 2])
            f = f"F{k}v_{w}"
            P.place(f, {f"src/prep/{f}.sol": make(fn, w, P, f, linked=False)["sol"]} if xv["sol"] else {})
    bad = P.build() if P.live else {}
    for k in use:
        fn, ref, r = use[k]
        if fn.mark:
            f = f"F{k}v_{read[k]['way']}"
            x = None if f in bad else make(fn, read[k]["way"], P, f)
            rows[k]["W2"]["입력 바꾸기"]["변수로 뺀 꼴"] = bad.get(f) or finish(emulate(P, x, fn, ref, r, {})) or "같음"
            if x:
                save(rows[k], f"F{k}_W2_변수", {".sol": x["sol"], ".sh": "\n".join([*x["vars"], *x["cmds"]]) + "\n"})
                todo.append((k, "변수", x, {}, f))
            fn.mark = {}
    if cmd:                                             # 명령 그대로
        for lv in ("읽음", "뺌", "변수"):             # 같은 길이면 파일의 이름이 같으므로 판마다 따로 놓는다
            P.clear()
            for k, l, x, _, f in todo:
                if l == lv:
                    P.place(f, {f"src/prep/{f}.sol": x["sol"]} if x["sol"] else {})
            P.build()
            for k, l, x, m, f in todo:
                if l == lv:
                    why, seen, steps = run(P, x, *use[k], m)
                    rows[k]["W2"].setdefault("명령 그대로", {})[lv] = why or f"같음, 디버거에 실린 걸음 {steps}"
    P.clear()


def finish(e):
    """emulate 의 결과에서 까닭만(켜 둔 노드는 끈다)."""
    if e[2]:
        e[2].stop()
    return e[0]
