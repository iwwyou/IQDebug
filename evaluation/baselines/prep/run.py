# -*- coding: utf-8 -*-
"""준비 파일을 길마다 만들고(gen.py) 컴파일하고 실행해서, 기준 실행과 같은 것만 "되는 길"로 남기고 가장 짧은 것을 고른다(정의 baselines/PREPARATION_DEFINITION.md 1 절).
usage(저장소 뿌리): run.py <타깃 id> …  |  run.py --list 파일
  작업 폴더 harness/work/_prep/<타깃>/ (프로젝트 하나에 그 타깃의 모든 함수). 결과 prep/out/<타깃>.jsonl: 함수마다 {길: 된다/까닭, 셈}, 고른 길, 파일의 해시. 고른 파일은 prep/files/<타깃>/ 에 남긴다.
같은지 보는 법: 센 파일을 고치지 않고 상속한 계약(Check)이 test_debug() 를 부르고, 종료·되돌림 데이터·저장 쓰기(값의 차례)를 낸다. 바깥에서 부른 함수는 추적에서 반환 데이터도 견준다.
고르는 차례: 손으로 자리를 계산한 값이 적은 것 → 문장이 적은 것 → 길의 차례(gen.WAYS)."""
import collections, ctypes, glob, gzip, hashlib, json, os, pathlib, re, shutil, subprocess, sys, time      # noqa: F401
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen as G      # noqa: E402
B, E, V = G.B, G.E, G.V
WORK, FORGE = B / "harness" / "work" / "_prep", B / "forge" / "bin" / "forge.exe"
STD = {True: B / "playground/forge/lib/forge-std", False: B / "forge/forge-std-1.13.0/forge-std-1.13.0"}      # solc 0.8.13 이상인가
STMT = {"ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement", "RevertStatement", "IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement", "TryStatement", "InlineAssembly"}
CHECK = '''pragma solidity {solc};

import {{PrepTest}} from "./{f}";
import {{Vm}} from "forge-std/Vm.sol";

contract Check is PrepTest {{
    event PrepWrite(address a, bytes32 s, bytes32 v);
    event PrepEnd(bool ok, bytes r);

    function test_check() public {{
        vm.startStateDiffRecording();
        (bool prepOk, bytes memory prepRet) = address(this).call(abi.encodeWithSignature("test_debug()"));
        Vm.AccountAccess[] memory prepAcc = vm.stopAndReturnStateDiff();
        emit PrepEnd(prepOk, prepRet);
        for (uint256 i = 0; i < prepAcc.length; i++) {{
            for (uint256 j = 0; j < prepAcc[i].storageAccesses.length; j++) {{
                Vm.StorageAccess memory q = prepAcc[i].storageAccesses[j];
                if (q.isWrite && !q.reverted) emit PrepWrite(q.account, q.slot, q.newValue);
            }}
        }}
    }}
}}
'''
topic = lambda s: "0x" + G.SP.keccak256(s.encode()).hex()
T_W, T_E = topic("PrepWrite(address,bytes32,bytes32)"), topic("PrepEnd(bool,bytes)")
sha = lambda b: hashlib.sha256(b).hexdigest()[:16]


def load(tids):
    """타깃마다 [(케이스, 기준 실행의 행)]."""
    out, by = collections.defaultdict(list), {}
    for f in sorted(glob.glob(str(B / "full/cases/c[0-9][0-9]/*/*.json"))):
        if pathlib.Path(f).parent.name in tids:
            c = json.loads(open(f, encoding="utf-8").read())
            by[c["case_id"]] = (pathlib.Path(f).parent.name, c)
    for f in sorted(glob.glob(str(B / "harness/results/exec/full_v1_c[0-9][0-9].jsonl"))):
        for l in open(f, encoding="utf-8"):
            if any(t in l[:200] for t in tids):
                r = json.loads(l)
                if r["case_id"] in by:
                    t, c = by[r["case_id"]]
                    out[t].append((c, r))
    for v in out.values():
        v.sort(key=lambda x: x[0]["case_id"])
    return out


def reference(T, r):
    """기준 실행의 행 → 생성기가 쓰는 것. 대역 계약이 실제로 불린 selector 는 대역이 읽은 자리(keccak(selector))로 안다."""
    plan = json.loads((B / "harness/results/exec" / r["inject_plan"]["file"]).read_text(encoding="utf-8"))
    m, read = r["materialize"], collections.defaultdict(dict)
    for s in r["sloads"]:
        if s["address"] is None:                        # 만들어지는 중인 계약의 읽기
            continue
        read[s["address"].lower()][int(s["slot"], 16)] = int(s["value"] or "0x0", 16)
    if not hasattr(T, "kec"):
        T.kec = {sel: int.from_bytes(G.SP.keccak256(bytes.fromhex(sel[2:]).ljust(32, b"\0")), "big") for sel in [*T.sel, *T.low]}
    mocks = {a.lower(): {sel: [read[a.lower()].get(k + 1 + i, 1) for i in range(read[a.lower()][k])] for sel, k in T.kec.items() if k in read[a.lower()]} for a in list(m.get("cg2_mocks") or {}) + (m.get("env_mocks_default") or [])}
    return {"opcodes": r["opcodes"], "exec_env": plan["exec_env"], "mocks": mocks, "sized": set(mocks), "target": plan["target"].lower()}


def count(asts):
    """새로 쓴 파일들의 AST → 셈."""
    n = collections.Counter()
    for a in asts:
        for x in G.walk(a):
            t = x["nodeType"]
            n["계약"] += t == "ContractDefinition"
            n["문장"] += t in STMT
            n["import·using"] += t in ("ImportDirective", "UsingForDirective")
            if t == "FunctionDefinition":
                n["함수" if x["kind"] == "function" else "생성자"] += 1
    return dict(n)


def parse(solc, files):
    """쓴 파일 그대로의 AST(컴파일러의 글 읽기만). forge 의 결과에 든 AST 는 forge 가 시험 파일을 고쳐 쓴 뒤의 것이라 쓰지 않은 계약과 함수가 더 있다. import 하는 파일은 빈 글로 둔다."""
    src = dict(files)
    for p, t in files.items():
        for q in re.findall(r'import [^;]*?"([^"]+)";', t):
            src.setdefault(os.path.normpath(os.path.join(os.path.dirname(p), q)).replace(os.sep, "/") if q.startswith(".") else q, "")
    q = subprocess.run([str(V.C.solc_path(solc)), "--standard-json"], input=json.dumps({"language": "Solidity", "sources": {k: {"content": v} for k, v in src.items()}, "settings": {"stopAfter": "parsing", "outputSelection": {"*": {"": ["ast"]}}}}).encode(), capture_output=True)
    out = json.loads(q.stdout)
    bad = [e["formattedMessage"][:200] for e in out.get("errors", []) if e["severity"] == "error"]
    if bad:
        raise SystemExit("쓴 파일을 읽지 못함: " + bad[0])
    return [out["sources"][p]["ast"] for p in files]


def judge(res, ref, r, fn, way, created):
    """실행 결과 하나 → None(같음) 또는 다른 까닭."""
    if res is None:
        return "실행 결과가 없음", {}
    ev = [x for x in res["logs"] if x["topics"] and x["topics"][0] in (T_W, T_E)]
    end = next((x["data"][2:] for x in ev if x["topics"][0] == T_E), None)
    if end is None:
        return "확인하는 함수가 끝나지 않음: " + str(res.get("reason"))[:120], {}
    ok, n = int(end[:64], 16) == 1, int(end[128:192], 16)
    ret, want = "0x" + end[192:192 + 2 * n], r["exit"]
    if ok != (want["kind"] == "normal"):
        return f"종료가 다름: 여기 {'정상' if ok else '되돌림'}, 기준 {want['kind']} ({res_text(ret)})", {}
    arena = next(a["arena"] for k, a in res["traces"] if k == "Execution")
    sel = "0x" + (fn.fd.get("functionSelector") or "-")
    hit = [x["trace"] for x in arena if x["trace"]["data"].startswith(sel) and x["trace"]["kind"] in ("CALL", "STATICCALL")]
    me = int(hit[-1]["address"], 16) if hit and way[:2] != "D1" else None
    old = ref["target"][2:]
    same = lambda a, b: a == b or me is not None and a.replace(format(me, "040x"), old) == b or a.replace("7fa9385be102ac3eac297483dd6233d62b3e1496", old) == b
    info = {}
    if not ok:
        return (None if same(ret[2:].lower(), want["return_data"][2:].lower()) else "되돌림 데이터가 다름: " + res_text(ret)), {}
    if hit:
        if not same((hit[-1]["output"] or "0x")[2:].lower(), want["return_data"][2:].lower()):
            return "반환 데이터가 다름", {}
        info["반환을 봄"] = 1
    w = [x["data"][2:] for x in ev if x["topics"][0] == T_W]
    got, exp = [x[128:192] for x in w], ["%064x" % int(v, 16) for a, s, v in r["sstore_seq"] if v is not None and a not in ref["mocks"]]
    if exp and (len(got) < len(exp) or not all(same(a, b) for a, b in zip(got[-len(exp):], exp))):
        return "저장 쓰기의 값이 다름", {}
    if exp and way[:2] != "D1":
        info["쓰기의 자리까지 같음"] = int([x[64:128] for x in w][-len(exp):] == ["%064x" % int(s, 16) for a, s, v in r["sstore_seq"] if v is not None and a not in ref["mocks"]])
    return None, info


def res_text(h):
    b = bytes.fromhex(h[2:])
    return b[68:68 + int.from_bytes(b[36:68], "big")].decode("utf-8", "replace")[:80] if b[:4].hex() == "08c379a0" else h[:74]


def one(tid, items):
    T = G.Target(items[0][0]["target"])
    solc = V.manifest()[tid]["solc"]
    new = tuple(map(int, re.findall(r"\d+", solc)[:3])) >= (0, 8, 13)
    d = WORK / tid
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(E / "Dataset/norm_sources" / tid, d / "src")
    shutil.copytree(STD[new] / "src", d / "lib/forge-std/src")
    (d / "test").mkdir()
    (d / "src/prep").mkdir()
    rp = d / "src/remappings.txt"
    rm = [l.strip() for l in rp.read_text(encoding="utf-8").splitlines() if l.strip()] if rp.exists() else []
    maps = ["forge-std/=lib/forge-std/src/"] + [x.split("=", 1)[0] + "=src/" + x.split("=", 1)[1] for x in rm]
    (d / "foundry.toml").write_text(f'[profile.default]\nsrc = "src"\ntest = "test"\nlibs = ["lib"]\nsolc = "{V.C.solc_path(solc)}"\noptimizer = false\nbytecode_hash = "none"\nauto_detect_remappings = false\nremappings = {json.dumps(maps)}\n'
                                    'gas_limit = 9223372036854775807\ncode_size_limit = 1000000\n\n[lint]\nlint_on_build = false\n', encoding="utf-8")
    fns, files, rows = [], {}, []
    for i, (c, r) in enumerate(items):
        row = {"case_id": c["case_id"], "ways": {}}
        rows.append(row)
        if not r.get("inject_plan") or not all(x["ok"] for k, x in r["H"].items() if k in ("H1_build", "H2_materialize", "H3_execute")):
            row["none"] = "기준 실행이 없음: " + ", ".join(f"{k}:{x['reason']}" for k, x in r["H"].items() if not x["ok"])
            fns.append(None)
            continue
        try:
            ref = reference(T, r)
            fn = G.Fn(T, c, ref)
        except G.Cannot as e:
            row["none"] = str(e)
            fns.append(None)
            continue
        fns.append((fn, ref, r))
        for way in G.WAYS:
            f = f"F{i}_{way}"
            try:
                x = fn.build(way, solc, f'import "../src/{fn.rel}";\n', f"../src/prep/{f}.sol")
            except (G.Cannot, V.Stage) as e:
                row["ways"][way] = {"안 됨": str(e)}
                continue
            x["files"] = {f"test/{f}.t.sol": x["test"]}
            if x["host"]:
                x["files"][f"src/prep/{f}.sol"] = x["host"].replace("@SRC@", f'import "../{fn.rel}";\n')
            files[f] = x
            row["ways"][way] = {"info": x["info"]}
            if x["patch"]:
                row["private 을 엶"] = 1
    # private 함수 열기: 같은 길이의 치환이라 위치가 바뀌지 않는다
    opened = set()
    for q in fns:
        if q and q[0].fd["visibility"] == "private" and q[0].fd["id"] not in opened:
            fd = q[0].fd
            opened.add(fd["id"])
            s, l, fi = map(int, fd["src"].split(":"))
            p = d / "src" / next(k for k, v in T.u.out["sources"].items() if v["id"] == fi)
            b = p.read_bytes()
            m = re.search(rb"\sprivate\b", b[s:s + l])
            p.write_bytes(b[:s + m.start()] + b" internal"[:1] + b"internal" + b[s + m.end():])
    for f, x in files.items():
        for p, t in x["files"].items():
            (d / p).write_text(t, encoding="utf-8", newline="\n")
        (d / f"test/{f}.check.t.sol").write_text(CHECK.format(solc=solc, f=f"{f}.t.sol"), encoding="utf-8", newline="\n")
    run = lambda *a: subprocess.run([str(FORGE), *a], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    way_of = lambda f: rows[int(f.split("_")[0][1:])]["ways"], lambda f: f.split("_")[1]
    t0, rounds = time.perf_counter(), 0
    while files:
        rounds += 1
        q = run("build", "--offline")
        if q.returncode == 0:
            break
        log = q.stdout + q.stderr
        bad = {}
        for blk in re.split(r"\n(?=Error)", log):
            m = re.search(r"(?:test|src/prep)/(F\d+_\w+?)\.", blk)
            if blk.startswith("Error") and m and m[1] in files:
                bad.setdefault(m[1], " ".join(blk.split("\n")[0].split())[:160] + " | " + " ".join((re.search(r"\n *\d+ *\|(.*)", blk) or ["", ""])[1].split())[:160])
        if not bad:
            for row in rows:
                for w, x in row["ways"].items():
                    if "info" in x:
                        row["ways"][w] = {"안 됨": "프로젝트가 컴파일되지 않음: " + " ".join(log[-300:].split())}
            files = {}
            break
        for f, why in bad.items():
            way_of[0](f)[way_of[1](f)] = {"안 됨": "컴파일: " + why}
            for p in [*files[f]["files"], f"test/{f}.check.t.sol"]:
                (d / p).unlink()
            del files[f]
    tb = time.perf_counter() - t0
    if files:
        run("fmt")
        q = run("test", "--offline", "--match-test", "test_check", "-vvvv", "--json")
        try:
            res = {re.match(r"test/(F\d+_\w+)\.check", k)[1]: next(iter(v["test_results"].values()), None) for k, v in json.loads(q.stdout[q.stdout.index("{"):]).items()}
        except ValueError:
            res = {}
        for f, x in files.items():
            i, way = int(f.split("_")[0][1:]), f.split("_")[1]
            fn, ref, r = fns[i]
            why, info = judge(res.get(f), ref, r, fn, way, None)
            e = rows[i]["ways"][way]
            if why:
                rows[i]["ways"][way] = {"안 됨": "실행: " + why}
                continue
            asts = parse(solc, {p: (d / p).read_text(encoding="utf-8") for p in x["files"]})
            lines = sum(sum(bool(l.strip()) for l in (d / p).read_text(encoding="utf-8").splitlines()) for p in x["files"])
            e.update(센것=count(asts), 줄=lines, 확인=info)
    keep = HERE / "files" / tid
    shutil.rmtree(keep, ignore_errors=True)
    for i, row in enumerate(rows):
        ok = {w: x for w, x in row["ways"].items() if "센것" in x}
        if not ok:
            continue
        w = min(ok, key=lambda w: (ok[w]["info"].get("자리를 계산한 값", 0), ok[w]["센것"]["문장"], G.WAYS.index(w)))
        row["고른 길"], row["파일"] = w, {}
        row["문장이 가장 적은 길"] = min(ok, key=lambda w: (ok[w]["센것"]["문장"], ok[w]["info"].get("자리를 계산한 값", 0), G.WAYS.index(w)))      # 다른 차례로 골랐을 때(함께 낸다)
        for p in files[f"F{i}_{w}"]["files"]:
            keep.mkdir(parents=True, exist_ok=True)
            b = (d / p).read_bytes()
            (keep / p.rsplit("/", 1)[-1]).write_bytes(b)
            row["파일"][p] = sha(b)
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / f"{tid}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8", newline="\n")
    print(tid, solc, "함수", len(rows), "된 함수", sum("고른 길" in x for x in rows), "| 길", dict(collections.Counter(x.get("고른 길") for x in rows)), "| 빌드", rounds, "번", round(tb, 1), "초, 모두", round(time.perf_counter() - t0, 1), flush=True)


def free():
    """(물리 여유, 커밋 여유) GB."""
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in "abcdefg"]
    s = S(n=ctypes.sizeof(S))
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.b / 2 ** 30, s.d / 2 ** 30


def main():
    a = sys.argv[1:]
    tids = [l.strip() for l in open(a[1], encoding="utf-8") if l.strip()] if a[0] == "--list" else a
    L = load(set(tids))
    for t in tids:
        f = free()
        if min(f) < 2:
            sys.exit("메모리 여유가 2 GB 밑이라 멈춤: 물리 %.1f, 커밋 %.1f" % f)
        one(t, L[t])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
