"""첫 관찰 시간 — 도구별 준비(재지 않음)와 한 번 재기. 설계: ../TIMING_HARNESS_DESIGN.md. 고정된 harness/ 는 부르기만 한다.

준비 prepare(ctx): 기준 빌드의 소스로 forge·Hardhat 프로젝트를 만들어 전체를 한 번 컴파일해 둔 스냅샷.
재기 measure(tool, ctx, run_dir, rep): 스냅샷 사본에서 타깃 파일만 바꾼 뒤 t0 부터 잰다. 돌려주는 것 = {status, t_s, laps, stage, reads, ...}.
  status: ok(읽을 값을 모두 봄) | partial(일부만) | unread(지점에는 멈췄으나 하나도 못 봄) | not_hit | F_COMPILE | F_TOOL | censored(60 초)
  t_s 는 마지막으로 필요한 값이 출력에 나타난 순간까지. ok·partial 이 아니면 null 이고 elapsed_s 만 남는다.
디버거는 직전에 안 보인 값(<unknown>)을 next 한 번 뒤에 다시 읽는다. 값마다 at = before | after_next 로 적는다."""
import json, os, pathlib, re, shutil, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).resolve().parent
HARNESS = HERE.parent / "harness"
sys.path[:0] = [str(HARNESS), str(HERE)]
import case_v2 as V, common as C, exec_record as X, inject_v2 as J          # noqa: E402
import instrument as I                                                     # noqa: E402
WINDOW_S = 60.0
CLI = os.path.join(C.WORK, "node_modules", "hardhat", "dist", "src", "cli.js")
KEEP = ("F_COMPILE", "F_TOOL", "not_hit", "unread", "partial", "censored")   # 이 상태면 출력 전문을 남긴다


class Censored(Exception):
    pass


def kill_tree(p):
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    p.wait()


def stream(cmd, cwd, deadline, stdin=b"", env=None):
    """프로세스를 돌리며 출력 줄마다 시각을 단다. deadline(perf_counter)을 넘으면 우리가 띄운 그 프로세스 나무만 끊고 Censored."""
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    lines = []

    def pump():
        for b in p.stdout:
            lines.append((time.perf_counter(), b.decode("utf-8", "replace").rstrip("\r\n")))
    t = threading.Thread(target=pump, daemon=True); t.start()
    try:
        p.stdin.write(stdin); p.stdin.close()
    except OSError:
        pass
    try:
        p.wait(max(0.01, deadline - time.perf_counter()))
    except subprocess.TimeoutExpired:
        kill_tree(p); t.join(5)
        raise Censored(lines)
    t.join()
    return p.returncode, lines


# ---------------------------------------------------------------- 준비

TEST = """// 생성물 (timing/runners.py W1)
pragma solidity ^0.8.0;
import * as Target from "../src/{entry}";
interface Vm {{
{vm}
}}
contract TimeTest {{
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    function test_debug() public {{
{setup}
        bytes memory data = hex"{data}";
        vm.prank({frm}, {frm});
        (bool ok, ) = {to}.call{{value: {value}, gas: {gas}}}(data);
        ok;
    }}
}}
"""
VM = ["chainId(uint256)", "warp(uint256)", "roll(uint256)", "coinbase(address)", "fee(uint256)", "prevrandao(bytes32)", "txGasPrice(uint256)",
      "etch(address, bytes calldata)", "setNonceUnsafe(address, uint64)", "deal(address, uint256)", "store(address, bytes32, bytes32)", "prank(address, address)"]


def w1_test(ctx):
    plan, env, A = ctx["plan"], ctx["plan"]["exec_env"], J._sol_addr
    su = [f"vm.chainId({env['block.chainid']});", f"vm.warp({env['block.timestamp']});", f"vm.roll({env['block.number']});",
          f"vm.coinbase({A(hex(env['block.coinbase']))});", f"vm.fee({env['block.basefee']});",
          f"vm.prevrandao(bytes32(uint256({env['block.prevrandao']})));", f"vm.txGasPrice({env['tx.gasprice']});"]
    for x in J._accounts(plan):
        if x["code"]:
            su.append(f'vm.etch({A(x["addr"])}, hex"{x["code"][2:]}");')
            if x["nonce"] is not None:
                su.append(f'vm.setNonceUnsafe({A(x["addr"])}, {x["nonce"]});')
        su.append(f'vm.deal({A(x["addr"])}, {x["balance"]});')
        su += [f'vm.store({A(x["addr"])}, bytes32(uint256({int(s, 16)})), bytes32(uint256({v})));' for s, v in sorted(x["storage"].items())]
    tx = plan["tx"]
    return TEST.format(entry=ctx["entry"], vm="\n".join(f"    function {v} external;" for v in VM), setup="\n".join("        " + x for x in su),
                       data=tx["data"][2:], frm=A(tx["from"]), to=A(tx["to"]), value=J._i(tx.get("value")), gas=J._i(tx.get("gas")))


def forge_toml(ctx):
    rm = ",".join(json.dumps(r.split("=", 1)[0] + "=src/" + r.split("=", 1)[1]) for r in ctx["remaps"])
    env = ctx["plan"]["exec_env"]
    return ("[profile.default]\nsrc = \"src\"\ntest = \"test\"\nout = \"out\"\nlibs = []\n"
            f"solc = \"{C.solc_path(ctx['solc'])}\"\noptimizer = false\nbytecode_hash = \"none\"\nauto_detect_remappings = false\nremappings = [{rm}]\n"
            f"gas_limit = 9223372036854775807\nblock_gas_limit = {env['block.gaslimit']}\ndisable_block_gas_limit = true\ncode_size_limit = 1000000\n"
            "\n[lint]\nlint_on_build = false\n")


HH_CONFIG = """import {{ defineConfig }} from "hardhat/config";
export default defineConfig({{
  paths: {{ sources: "src", artifacts: "artifacts", cache: "cache" }},
  solidity: {{ version: "{ver}", path: "{path}", settings: {{ optimizer: {{ enabled: false }}, metadata: {{ bytecodeHash: "none" }} }} }},
  networks: {{ sim: {{ type: "edr-simulated", chainType: "l1", chainId: {chain}, initialBaseFeePerGas: 0,
    allowUnlimitedContractSize: true, blockGasLimit: {gaslimit}, transactionGasCap: false, initialDate: "{date}" }} }},
}});
"""
HH_SCRIPT = """// 생성물 (timing/runners.py W3b) — harness/inject_v2.py 의 주입 순서에서 다시 읽기만 뺐다.
import { network } from "hardhat";
import fs from "node:fs";
const { provider } = await network.create();
const P = JSON.parse(fs.readFileSync("plan_w3b.json", "utf8")), E = P.env;
const rq = (method, params) => provider.request({ method, params });
const hx = (v) => "0x" + BigInt(v).toString(16), w = (v) => "0x" + BigInt(v).toString(16).padStart(64, "0");
for (const a of P.accounts) {
  if (a.code) { await rq("hardhat_setCode", [a.addr, a.code]); if (a.nonce !== null) await rq("hardhat_setNonce", [a.addr, hx(a.nonce)]); }
  await rq("hardhat_setBalance", [a.addr, hx(a.balance)]);
  for (const [s, v] of a.storage) await rq("hardhat_setStorageAt", [a.addr, s, w(v)]);
}
const k = Number(BigInt(E["block.number"])) - 1 - Number(BigInt(await rq("eth_blockNumber", [])));
if (k > 0) await rq("hardhat_mine", [hx(k), "0x1"]);
await rq("evm_setNextBlockTimestamp", [hx(E["block.timestamp"])]);
await rq("hardhat_setCoinbase", ["0x" + BigInt(E["block.coinbase"]).toString(16).padStart(40, "0")]);
await rq("hardhat_setPrevRandao", [w(E["block.prevrandao"])]);
await rq("hardhat_setNextBlockBaseFeePerGas", [hx(E["block.basefee"])]);
await rq("hardhat_setBalance", [P.tx.from, hx(BigInt(P.sender_balance) + BigInt(P.tx.gas) * BigInt(E["block.basefee"]))]);
await rq("hardhat_impersonateAccount", [P.tx.from]);
try { await rq("eth_sendTransaction", [{ ...P.tx, gasPrice: hx(E["block.basefee"]) }]); } catch (e) { console.log("__SEND__" + String(e.message).slice(0, 300)); }
console.log("__DONE__");
"""


def w3b_plan(ctx, code):
    plan = ctx["plan"]; tx = plan["tx"]
    return {"accounts": [{**x, "code": code if x["addr"] == tx["to"].lower() else x["code"], "balance": str(x["balance"]),
                          "storage": [[s, str(v)] for s, v in sorted(x["storage"].items())]} for x in J._accounts(plan)],
            "env": {k: str(v) for k, v in plan["exec_env"].items()}, "sender_balance": str(J._sender_balance(plan)),
            "tx": {"from": tx["from"], "to": tx["to"], "data": tx["data"], "value": hex(J._i(tx.get("value"))), "gas": hex(J._i(tx.get("gas")))}}


def carry_code(ref_b, ref_idx, new_b, new_idx, key, ref_code):
    """계측한 빌드의 런타임 코드에 기준 코드의 immutable 값과 라이브러리 주소를 이름으로 옮긴다. 이름이 안 맞으면 멈춘다(추측하지 않는다)."""
    a0, a1, old = ref_b["arts"][key], new_b["arts"][key], bytes.fromhex(ref_code[2:])
    code = bytearray(bytes.fromhex(re.sub(r"__\$.{34}\$__", "0" * 40, a1["code"])))
    L = lambda a: {(f, l): r for f, ls in (a.get("deployed_link_refs") or {}).items() for l, r in ls.items()}
    M = lambda b, i: {(n, c["declared_in"]): c["refs"] for n, cs in V.immutable_refs(b, i, key).items() for c in cs}
    for src, dst, n in ((L(a0), L(a1), 20), (M(ref_b, ref_idx), M(new_b, new_idx), 32)):
        if set(src) != set(dst):
            raise RuntimeError("계측한 빌드의 immutable·링크 이름이 기준 빌드와 다르다")
        for k, refs in dst.items():
            v = old[src[k][0]["start"]:][:n]
            for r in refs:
                code[r["start"]:r["start"] + n] = v
    return "0x" + code.hex()


def prepare(ctx):
    """ctx: {plan, pt(지점 한 줄), entry, art_key, rel(타깃 파일), solc, remaps, ref_src(기준 빌드의 src), snap(새 폴더)}. 재지 않는다."""
    snap = pathlib.Path(ctx["snap"]); shutil.rmtree(snap, ignore_errors=True)
    log = {}
    fg, hh, ins = snap / "forge", snap / "hh", snap / "ins"
    for d in (fg, hh, ins):
        shutil.copytree(ctx["ref_src"], d / "src")
    (fg / "test").mkdir(); (fg / "foundry.toml").write_text(forge_toml(ctx), encoding="utf-8")
    (fg / "test" / "Time.t.sol").write_bytes(w1_test(ctx).encode())
    rc, out, _ = C.run([C.FORGE, "build", "--offline"], cwd=fg, timeout=900)
    log["W1"] = log["W2"] = None if rc == 0 else out[-1500:]
    src = (hh / "src" / ctx["rel"]).read_bytes()
    new, n, skipped = I.instrument(src, ctx["pt"])
    ctx.update(instrumented=new, log_stmts=n, skipped=skipped)
    env = ctx["plan"]["exec_env"]
    (hh / "package.json").write_text('{"name":"t","private":true,"type":"module"}\n')
    (hh / "src" / "_Console.sol").write_text('pragma solidity ^0.8.0;\nimport "hardhat/console.sol";\n')
    if ctx["remaps"]:
        (hh / "remappings.txt").write_text("\n".join(r.split("=", 1)[0] + "=src/" + r.split("=", 1)[1] for r in ctx["remaps"]) + "\n")
    import datetime
    start = max(env["block.timestamp"] - env["block.number"] - 3600, 0)
    (hh / "hardhat.config.mjs").write_text(HH_CONFIG.format(ver=ctx["solc"], path=C.solc_path(ctx["solc"]), chain=env["block.chainid"], gaslimit=env["block.gaslimit"],
                                                            date=datetime.datetime.fromtimestamp(start, datetime.timezone.utc).isoformat()), encoding="utf-8")
    (hh / "scripts").mkdir(); (hh / "scripts" / "t.js").write_text(HH_SCRIPT, encoding="utf-8")
    rc, out, _ = C.run(["node", CLI, "build", "--config", "hardhat.config.mjs"], cwd=hh, timeout=900)
    log["W3b"] = None if rc == 0 else out[-1500:]
    # 계측한 코드(immutable·링크를 채운 것)는 미리 만들어 둔다 — W1·W2 가 기준 실행의 코드를 놓는 것과 짝
    (ins / "src" / ctx["rel"]).write_bytes(new)
    cons = pathlib.Path(C.WORK, "node_modules", "hardhat", "console.sol")
    (ins / "src" / "__console__").mkdir(); shutil.copyfile(cons, ins / "src" / "__console__" / "console.sol")
    b1 = V._build(str(ins), ctx["solc"], ctx["remaps"] + ["hardhat/=__console__/"])
    if not b1.get("ok"):
        log["W3b"] = "F_COMPILE(계측한 소스): " + str(b1.get("log"))[-1500:]
    else:
        code = carry_code(ctx["ref_build"], X.AstIndex(ctx["ref_build"]), b1, X.AstIndex(b1), ctx["art_key"], ctx["plan"]["prestate"][ctx["plan"]["tx"]["to"].lower()]["code"])
        (hh / "plan_w3b.json").write_text(json.dumps(w3b_plan(ctx, code)), encoding="utf-8")
    shutil.rmtree(ins)
    return log


def prepared(ctx, key):
    """스냅샷을 함수마다 한 번만 만든다(바퀴마다 다시 컴파일하면 재지 않는 시간이 하루쯤 는다). key(입력·코드 해시)가 같을 때만 다시 쓴다."""
    mp = pathlib.Path(ctx["snap"]) / "prep.json"
    if mp.exists():
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m["key"] == key:
            ctx["instrumented"], ctx["log_stmts"], ctx["skipped"] = I.instrument((pathlib.Path(ctx["ref_src"]) / ctx["rel"]).read_bytes(), ctx["pt"])
            return m["log"]
    t0 = time.perf_counter()
    try:
        log = prepare(ctx)
    except Exception as e:                          # 준비 실패는 이 함수의 세 도구 실패로 남긴다
        log = {t: f"prepare: {type(e).__name__}: {e}"[:1500] for t in ("W1", "W2", "W3b")}
        pathlib.Path(ctx["snap"]).mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps({"key": key, "log": log, "sec": round(time.perf_counter() - t0, 2), "log_stmts": ctx.get("log_stmts"), "skipped": ctx.get("skipped")}, ensure_ascii=False), encoding="utf-8")
    return log


# ---------------------------------------------------------------- 출력 읽기

VAR = re.compile(r"^\s*(?:\(soldb\)\s*)?(?:(?P<t>[^=]+?)\s+)?(?P<n>[\w\[\].]+(?:\[[^=]*\][\w.\[\]]*)?) = (?P<v>.*?)(?:\s+\[[^\]]*\])?\s*$")


def soldb_script(pt):
    ex = [r["expr"] for r in pt["reads"] if r["expr"]]
    rd = ["vars"] + [f"print {e}" for e in ex]
    return ("\n".join([f"break src/{pt['point']['file']}:{pt['point']['line']}", "continue", *rd, "next", *rd, "quit"]) + "\n").encode()


def read_soldb(lines, pt):
    """첫 멈춤 뒤의 출력에서 읽을 식의 값을 찾는다 → (멈췄나, {식: {value, at, t}}). <unknown>·<…index it…> 은 값이 아니다.
    두 번째 위치 줄(파일:줄 (step …))부터는 next 뒤다."""
    want = {r["expr"] for r in pt["reads"] if r["expr"]}
    hit, phase, got = False, "before", {}
    for t, l in lines:
        if C.HIT.search(l):
            if hit: break                       # 같은 줄에 다시 멈춤 — 첫 멈춤만 쓴다
            hit, nloc = True, 0; continue
        if not hit:
            continue
        if re.search(r"\(step \d+/\d+", l):
            nloc += 1
            if nloc > 1: phase = "after_next"
            continue
        if re.match(r"\s*\d+ \|", l):           # 소스 줄 표시("25 |  r = …")는 값이 아니다
            continue
        m = VAR.match(l)
        if m and m["n"] in want and m["n"] not in got and not m["v"].lstrip().startswith("<"):
            got[m["n"]] = {"value": m["v"], "at": phase, "t": t}
    return hit, got


def read_console(lines, pt):
    got, last, hit = {}, None, False
    for t, l in lines:
        m = re.match(rf"\s*{I.TAG}(\d+)\s*$", l)
        if m:
            hit = True; last = int(m[1]); continue
        if last is not None:
            e = pt["reads"][last]["expr"]
            got.setdefault(e, {"value": l.strip(), "at": "before", "t": t}); last = None
    return hit, got


# ---------------------------------------------------------------- 재기

def finish(t0, hit, got, pt, skipped=()):
    need = [r for r in pt["reads"]]
    ok = [r for r in need if r["expr"] in got]
    st = "not_hit" if not hit else "ok" if len(ok) == len(need) else "partial" if ok else "unread"
    t = max((got[r["expr"]]["t"] for r in ok), default=None)
    return {"status": st, "t_s": round(t - t0, 6) if t and st in ("ok", "partial") else None,
            "reads": {e: {k: v for k, v in g.items() if k != "t"} for e, g in got.items()},
            "unread": [r["expr"] or r["var"] for r in need if r["expr"] not in got]}


def w2_cmds(ctx, u):
    env, tx = ctx["plan"]["exec_env"], ctx["plan"]["tx"]
    return [C.CAST, "call", tx["to"], tx["data"], "--from", tx["from"], "--value", str(J._i(tx.get("value"))), "--gas-price", str(env["tx.gasprice"]),
            "--gas-limit", str(J._i(tx.get("gas"))), "--rpc-url", u, "--block.time", str(env["block.timestamp"]), "--block.number", str(env["block.number"]),
            "--trace", "--debug", "--with-local-artifacts"]


def measure(tool, ctx, run_dir):
    """run_dir 은 새 폴더 이름. 복사·타깃 바꾸기까지는 재지 않는다."""
    run_dir = pathlib.Path(run_dir); shutil.rmtree(run_dir, ignore_errors=True)
    pt, snap = ctx["pt"], pathlib.Path(ctx["snap"])
    shutil.copytree(snap / ("hh" if tool == "W3b" else "forge"), run_dir)
    f = run_dir / "src" / ctx["rel"]
    f.write_bytes(ctx["instrumented"] if tool == "W3b" else f.read_bytes() + b"\n// timing\n")   # 타깃(과 그것을 쓰는 파일)만 다시 컴파일
    t0 = time.perf_counter(); end = t0 + WINDOW_S
    laps, stage, lines, prev = {}, "compile", [], t0
    res = {"status": "F_TOOL", "t_s": None}

    def lap(n):
        nonlocal prev
        now = time.perf_counter(); laps[n] = round(now - prev, 6); prev = now
    try:
        cmd = ["node", CLI, "build", "--config", "hardhat.config.mjs"] if tool == "W3b" else [C.FORGE, "build", "--offline"]
        rc, out = stream(cmd, run_dir, end); lines += out; lap("compile")
        m = re.search(r"Compil(?:ing|ed) (\d+)", "\n".join(l for _, l in out)); res["compiled_files"] = int(m[1]) if m else None
        if rc != 0:
            res["status"] = "F_COMPILE"
        elif tool == "W1":
            stage = "debug"
            _, out = stream([C.FORGE, "test", "--offline", "--match-test", "test_debug", "--debug"], run_dir, end, soldb_script(pt)); lines += out
            res.update(finish(t0, *read_soldb(out, pt), pt)); lap("debug")
        elif tool == "W2":
            stage = "node"; env = ctx["plan"]["exec_env"]
            an = C.Anvil(chain_id=env["block.chainid"], no_code_size_limit=True, hardfork=J.W2_HARDFORK)
            an.extra += ["--gas-limit", str(env["block.gaslimit"]), "--block-base-fee-per-gas", str(env["block.basefee"])]
            with an:
                lap("node"); stage = "state"
                C.rpc(an.url, "anvil_setCoinbase", ["0x" + format(env["block.coinbase"], "040x")])
                for x in J._accounts(ctx["plan"]):
                    if x["code"]:
                        C.rpc(an.url, "anvil_setCode", [x["addr"], x["code"]])
                        if x["nonce"] is not None: C.rpc(an.url, "anvil_setNonce", [x["addr"], hex(x["nonce"])])
                    C.rpc(an.url, "anvil_setBalance", [x["addr"], hex(x["balance"])])
                    for s, v in x["storage"].items(): C.rpc(an.url, "anvil_setStorageAt", [x["addr"], s, J._hex32(v)])
                lap("state"); stage = "debug"
                _, out = stream(w2_cmds(ctx, an.url), run_dir, end, soldb_script(pt)); lines += out
                res.update(finish(t0, *read_soldb(out, pt), pt)); lap("debug")
        else:
            stage = "execute"
            _, out = stream(["node", CLI, "run", "scripts/t.js", "--no-compile", "--network", "sim", "--config", "hardhat.config.mjs"], run_dir, end); lines += out
            res.update(finish(t0, *read_console(out, pt), pt)); lap("execute")
            if not any("__DONE__" in l for _, l in out) and res["status"] == "not_hit": res["status"] = "F_TOOL"
        if res["t_s"] is not None and res["t_s"] > WINDOW_S: res["status"], res["t_s"] = "censored", None
    except Censored as e:
        lines += e.args[0]; res = {"status": "censored", "t_s": None}
    except Exception as e:                          # 한 줄의 실패는 그 줄에 남기고 다음으로 간다
        res = {"status": "F_TOOL", "t_s": None, "error": f"{type(e).__name__}: {e}"[:400]}
    res.update(stage=stage, laps=laps, elapsed_s=round(time.perf_counter() - t0, 6))
    if res["status"] in KEEP or ctx.get("keep_logs"):
        res["log"] = "\n".join(l for _, l in lines)[-20000:]
    return res
