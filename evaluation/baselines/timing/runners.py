"""첫 관찰 시간 — 도구별 준비(재지 않음)와 한 번 재기. 설계: ../TIMING_HARNESS_DESIGN.md. 고정된 harness/ 는 부르기만 한다.

준비 prepare(ctx): 기준 빌드의 소스로 도구마다 프로젝트를 만들고, 잴 때 쓰는 바로 그 명령을 한 번 돌려 둔 스냅샷(한 번 열어 본 뒤 타깃을 고친 상태).
  forge build, forge test --debug, cast call --debug 는 컴파일 설정이 서로 달라 다른 명령으로 만든 결과를 쓰지 못하고 전부 다시 컴파일한다(2026-12-21 실측). 그래서 같은 명령으로 만든다.
재기 measure(tool, ctx, run_dir, rep): 스냅샷 사본에서 타깃 파일만 바꾼 뒤 t0 부터 잰다. 컴파일은 따로 부르지 않는다: 값을 보는 명령 하나(forge test --debug, cast call --debug --with-local-artifacts, hardhat run)가 스스로 컴파일하고,
  따로 부르면 프로그램을 한 번 더 켜는 시간이 1.1 초쯤 더 들어 기존 도구에 불리하다(2026-12-21 실측). laps.until_compiled·until_debugger 는 그 명령의 글에서 읽은, t0 부터의 때이다. 돌려주는 것 = {status, t_s, laps, stage, reads, ...}.
  status: ok(읽을 값을 모두 봄) | partial(일부만) | unread(지점에는 멈췄으나 하나도 못 봄) | not_hit | F_COMPILE | F_TOOL | censored(60 초)
  t_s 는 마지막으로 필요한 값이 출력에 나타난 순간까지. ok·partial 이 아니면 null 이고 elapsed_s 만 남는다.
정본의 끝점(사용자 결정 2026-12-21): 지점의 문장을 실행한 뒤의 값을 모두 본 때. 실제 실행이 그 문장에서 끝났으면(지점 파일의 ended) 직전의 값을 모두 본 때. at = before | after 로 어느 쪽인지 적는다.
  Hardhat 에서 if 조건처럼 문장 뒤에 넣을 자리가 없고 끝나지도 않은 것은 앞에 넣은 것을 쓴다(조건식은 값을 바꾸지 않는다. at = before_only).
직전과 직후를 모두 남긴다(2026-12-21): before·after = {식: {value, t}}(t = t0 부터의 초), t_before_s = 읽을 값을 모두 직전에 본 때(하나라도 직전에 못 봤으면 null), t_after_s = 직후에 읽을 값(그 문장이 선언한 변수까지)을 모두 본 때,
  after_at = next 뒤에 선 자리."""
import http.client, json, os, pathlib, re, shutil, socket, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); import harness_sel as HS      # noqa: E402  (B-436 — IQ_HARNESS, 기본 harness/)
HARNESS = HS.HARNESS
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


W1_CMD = [C.FORGE, "test", "--offline", "--match-test", "test_debug", "--debug"]
W3B_CMD = ["node", CLI, "run", "scripts/t.js", "--network", "sim", "--config", "hardhat.config.mjs"]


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


def libraries(ctx):
    """외부 라이브러리를 쓰는 대상: 기준 실행이 쓴 주소로 연결하게 설정에 적는다. 적지 않으면 forge 가 다른 주소로 연결한 산출물만 지녀, 놓은 코드가 어느 소스인지 디버거가 알아보지 못한다(2026-12-21 시험에서 W1 이 멈추지 못함).
    이 설정이 있으면 타깃만 고쳐도 forge 가 모든 파일을 다시 컴파일하므로 W1 에만, 그런 대상에만 적는다(W2 는 없어도 알아본다)."""
    a, out = ctx["ref_build"]["arts"][ctx["art_key"]], set()
    code = ctx["plan"]["prestate"][ctx["plan"]["tx"]["to"].lower()]["code"][2:]
    for f, ls in (a.get("deployed_link_refs") or {}).items():
        for l, rs in ls.items():
            out.add(f"{f}:{l}:0x{code[2 * rs[0]['start']:2 * rs[0]['start'] + 40]}")
    return sorted(out)


def forge_toml(ctx, link=False):
    limit = f"block_gas_limit = {ctx['plan']['exec_env']['block.gaslimit']}\n" if ctx["gaslimit"] else ""      # 대상이 block.gaslimit 을 읽을 때만 맞춘다. 늘 적으면 코드가 큰 대상에서 시험 계약의 배포가 가스 부족으로 실패한다(시험에서 W1 이 멈추지 못함)
    rm = ",".join(json.dumps(r.split("=", 1)[0] + "=src/" + r.split("=", 1)[1]) for r in ctx["remaps"])
    return ("[profile.default]\nsrc = \"src\"\ntest = \"test\"\nout = \"out\"\nlibs = []\n"
            f"solc = \"{C.solc_path(ctx['solc'])}\"\noptimizer = false\nbytecode_hash = \"none\"\nauto_detect_remappings = false\nremappings = [{rm}]\n"
            f"gas_limit = 9223372036854775807\n{limit}disable_block_gas_limit = true\ncode_size_limit = 1000000\n{'libraries = ' + json.dumps(libraries(ctx)) + chr(10) if link and libraries(ctx) else ''}"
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
    fg, ca, hh, ins = snap / "forge", snap / "cast", snap / "hh", snap / "ins"
    for d in (fg, hh, ins):
        shutil.copytree(ctx["ref_src"], d / "src")
    (fg / "test").mkdir(); (fg / "foundry.toml").write_text(forge_toml(ctx), encoding="utf-8")
    (fg / "test" / "Time.t.sol").write_bytes(w1_test(ctx).encode())
    shutil.copytree(fg, ca); (fg / "foundry.toml").write_text(forge_toml(ctx, link=True), encoding="utf-8")
    if ctx.get("git") == "own":                     # 보통의 forge·hardhat 프로젝트처럼 자기 저장소(커밋 없음). 재는 사본에도 .git 이 따라간다
        for d in (fg, ca, hh): subprocess.run(["git", "init", "-q"], cwd=d, check=True)
    prime = lambda cmd, cwd, sure: None if sure in (o := "\n".join(l for _, l in stream(cmd, cwd, time.perf_counter() + 900, b"quit\n")[1])) else o[-1500:]
    log["W1"] = prime(W1_CMD, fg, "Loaded trace with")
    with w2_anvil(ctx) as an:                       # 잴 때와 같은 노드 설정과 상태로(B-2026-12-15-289: 상태 없이 돌리면 value 가 기본 잔고보다 큰 호출이 거절돼 준비 실패로 남았다)
        w2_state(an, ctx)
        log["W2"] = prime(w2_cmds(ctx, an.url), ca, "Loaded trace with")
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
        log["W3b"] = prime(W3B_CMD, hh, "__DONE__")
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


key = lambda r: r["expr"] or r["var"]


def soldb_script(pt):
    """문장의 모든 줄에 멈춤을 건다(여러 줄에 걸친 문장은 첫 줄에 해당하는 명령이 없을 수 있다. 처음 멈춘 곳이 문장의 첫 명령이다).
    next 는 한 줄씩 가므로 여러 줄 문장은 문장을 벗어날 때까지 되풀이해야 한다: 넉넉히 되풀이해 적고, 읽을 때 문장을 벗어난 첫 자리의 것을 쓴다."""
    rd = ["vars"] + [f"print {r['expr']}" for r in pt["reads"] if r["expr"]]
    ra = ["vars"] + [f"print {r['expr']}" for r in pt["after_reads"] if r["expr"]]
    a, b, f = pt["point"]["line"], pt["end_line"], pt["point"]["file"]
    return ("\n".join([*(f"break src/{f}:{i}" for i in range(a, b + 1)), "continue", *rd, *(["next", *ra] * (1 if a == b else 4 * (b - a + 1))), "quit"]) + "\n").encode()


class FastAnvil(C.Anvil):
    """common.Anvil 과 같은 노드를 켜되, 자리가 열렸는지를 짧게 끊어 묻는다. common 의 기다림(닫힌 자리에 이으려 하면 Windows 가 0.5 초쯤 붙든다)이 W2 의 시간을 0.4 초 부풀렸다(2026-12-21 실측 0.53 → 0.14 초)."""
    def __enter__(self):
        self.p = subprocess.Popen([C.ANVIL, "--port", str(self.port), "--silent", *self.extra], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.perf_counter() + 30
        while time.perf_counter() < end:
            with socket.socket() as s:
                s.settimeout(0.02)
                if s.connect_ex(("127.0.0.1", self.port)) == 0:
                    self.c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60); self.c.connect(); self.c.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    self.rpc("eth_chainId", [])
                    return self
        raise RuntimeError("anvil did not start")

    def rpc(self, method, params):
        """연결 하나를 이어 쓴다. common.rpc 는 부를 때마다 새로 이어 하나에 12.4 ms 가 들었고(이어 쓰면 0.4 ms), 저장 값이 많은 함수에서 W2 의 시간을 14 초까지 부풀렸다(2026-12-21 실측)."""
        self.c.request("POST", "/", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}), {"Content-Type": "application/json"})
        d = json.loads(self.c.getresponse().read())
        if "error" in d: raise RuntimeError(f"{method}: {d['error']}")
        return d["result"]


def read_soldb(lines, pt):
    """첫 멈춤 뒤의 출력에서 읽을 식의 값을 찾는다 → (멈췄나, {직전: {식: {value, t}}, 직후: …, 선 자리}). <unknown>·<…index it…> 은 값이 아니다.
    두 번째 위치 줄(파일:줄 (step …))부터는 next 뒤이고, 문장의 줄을 벗어난 첫 자리가 직후다. 기록이 문장 안에서 끝나면 직후는 없다."""
    want = {"before": {key(r) for r in pt["reads"]}, "after": {key(r) for r in pt["after_reads"]}}
    in_stmt = lambda l: (m := re.search(r"(\S+):(\d+)\b.*\(step \d+/\d+", l)) and m[1] == f"src/{pt['point']['file']}" and pt["point"]["line"] <= int(m[2]) <= pt["end_line"]
    hit, phase, got = False, "before", {"before": {}, "after": {}, "after_at": None}
    for t, l in lines:
        if C.HIT.search(l):
            if not hit: hit, nloc = True, 0
            continue
        if not hit:
            continue
        if re.search(r"\(step \d+/\d+", l):
            nloc += 1
            if phase == "after": break                  # 직후의 자리에서 읽은 것만 쓴다
            if nloc > 1: phase = "within" if in_stmt(l) else "after"
            if phase == "after": got["after_at"] = l.strip()[:200]
            continue
        if phase == "within": continue
        if re.match(r"\s*\d+ \|", l):           # 소스 줄 표시("25 |  r = …")는 값이 아니다
            continue
        m = VAR.match(l)
        if m and m["n"] in want[phase] and m["n"] not in got[phase] and not m["v"].lstrip().startswith("<"):
            got[phase][m["n"]] = {"value": m["v"], "t": t}
    return hit, got


def read_console(lines, pt):
    got, last, hit = {"before": {}, "after": {}, "after_at": None}, None, False
    for t, l in lines:
        m = re.match(rf"\s*(?:({I.TAG})|{I.AFTER})(\d+)\s*$", l)
        if m:
            hit = True; last = ("before", "reads") if m[1] else ("after", "after_reads"); last = (*last, int(m[2])); continue
        if last is not None:
            got[last[0]].setdefault(key(pt[last[1]][last[2]]), {"value": l.strip(), "t": t}); last = None
    return hit, got


# ---------------------------------------------------------------- 재기

def finish(t0, hit, seen, pt, tool):
    b, a = seen["before"], seen["after"]
    at = "before" if pt["ended"] else "before_only" if tool == "W3b" and not pt["after_insert"] else "after"
    need = pt["after_reads"] if at == "after" else pt["reads"]
    got = {e: {**g, "at": at} for e, g in (a if at == "after" else b).items()}
    rel = lambda g: {e: {"value": x["value"], "t": round(x["t"] - t0, 6)} for e, x in g.items()}
    full = lambda g, rs: round(max((g[key(r)]["t"] for r in rs), default=t0) - t0, 6) if hit and rs and all(key(r) in g for r in rs) else None
    ok = [r for r in need if key(r) in got]
    st = "not_hit" if not hit else "ok" if len(ok) == len(need) else "partial" if ok else "unread"
    t = max((got[key(r)]["t"] for r in ok), default=None)
    return {"status": st, "t_s": round(t - t0, 6) if t and st in ("ok", "partial") else None,
            "reads": {e: {k: v for k, v in g.items() if k != "t"} for e, g in got.items()}, "before": rel(b), "after": rel(a), "after_at": seen["after_at"],
            "at": at, "t_before_s": full(b, pt["reads"]), "t_after_s": full(a, pt["after_reads"]),
            "unread": [key(r) for r in need if key(r) not in got]}


def w2_anvil(ctx):
    """W2 의 노드. 준비(prime)와 재기가 같은 것을 쓴다."""
    env = ctx["plan"]["exec_env"]
    an = FastAnvil(chain_id=env["block.chainid"], no_code_size_limit=True, hardfork=J.W2_HARDFORK)
    an.extra += ["--gas-limit", str(env["block.gaslimit"]), "--block-base-fee-per-gas", str(env["block.basefee"])]
    return an


def w2_state(an, ctx):
    """W2 의 상태 넣기(재는 구간 "state"). 준비(prime)와 재기가 같은 것을 쓴다."""
    env = ctx["plan"]["exec_env"]
    an.rpc("anvil_setCoinbase", ["0x" + format(env["block.coinbase"], "040x")])
    for x in J._accounts(ctx["plan"]):
        if x["code"]:
            an.rpc("anvil_setCode", [x["addr"], x["code"]])
            if x["nonce"] is not None: an.rpc("anvil_setNonce", [x["addr"], hex(x["nonce"])])
        an.rpc("anvil_setBalance", [x["addr"], hex(x["balance"])])
        for a, v in x["storage"].items(): an.rpc("anvil_setStorageAt", [x["addr"], a, J._hex32(v)])
    an.rpc("anvil_setBalance", [ctx["plan"]["tx"]["from"], hex(w2_sender_balance(ctx))])


def w2_sender_balance(ctx):
    """W2 의 보내는 주소 잔고. eth_call 도 실행 전에 gas 한도 × gas 값을 잔고에서 미리 뗀다(모자라면 "lack of funds" 로 거절, B-2026-12-15-280).
    그만큼을 더해 두면 실행 중 잔고가 계획의 잔고와 같다. W1(forge test)은 떼지 않고, W3b 는 같은 몫(gas × basefee)을 더한다."""
    tx, env = ctx["plan"]["tx"], ctx["plan"]["exec_env"]
    return J._sender_balance(ctx["plan"]) + J._i(tx.get("gas")) * int(env["tx.gasprice"])


def w2_cmds(ctx, u):
    env, tx = ctx["plan"]["exec_env"], ctx["plan"]["tx"]
    return [C.CAST, "call", tx["to"], tx["data"], "--from", tx["from"], "--value", str(J._i(tx.get("value"))), "--gas-price", str(env["tx.gasprice"]),
            "--gas-limit", str(J._i(tx.get("gas"))), "--rpc-url", u, "--block.time", str(env["block.timestamp"]), "--block.number", str(env["block.number"]),
            "--trace", "--debug", "--with-local-artifacts"]


def measure(tool, ctx, run_dir):
    """run_dir 은 새 폴더 이름. 복사·타깃 바꾸기까지는 재지 않는다."""
    run_dir = pathlib.Path(run_dir); shutil.rmtree(run_dir, ignore_errors=True)
    pt, snap = ctx["pt"], pathlib.Path(ctx["snap"])
    shutil.copytree(snap / {"W1": "forge", "W2": "cast", "W3b": "hh"}[tool], run_dir)
    f = run_dir / "src" / ctx["rel"]
    f.write_bytes(ctx["instrumented"] if tool == "W3b" else f.read_bytes() + b"\n// timing\n")   # 타깃(과 그것을 쓰는 파일)만 다시 컴파일
    t0 = time.perf_counter(); end = t0 + WINDOW_S
    laps, stage, lines, prev = {}, "", [], t0
    res = {"status": "F_TOOL", "t_s": None}

    def lap(n):
        nonlocal prev
        now = time.perf_counter(); laps[n] = round(now - prev, 6); prev = now
    def compiled(out):
        """컴파일이 끝난 때(글이 나온 때)와 다시 컴파일한 파일의 수. 컴파일은 값을 보는 명령 안에서 일어난다."""
        m = [(t, x) for t, l in out for x in [re.search(r"Compil(?:ing|ed) (\d+)", l)] if x]; res["compiled_files"] = int(m[0][1][1]) if m else None
        e = [t for t, l in out if re.search(r"Compiler run |Solc [\d.]+ finished in |Compiled \d+ ", l)]; laps["until_compiled"] = round(e[-1] - t0, 6) if e else None
        d = [t for t, l in out if "Loaded trace with" in l]; laps["until_debugger"] = round(d[0] - t0, 6) if d else None
        return any(re.search(r"Compiler run failed|[Cc]ompilation failed|HHE902", l) for _, l in out)
    try:
        if tool == "W1":
            stage = "debug"
            _, out = stream(W1_CMD, run_dir, end, soldb_script(pt)); lines += out
            res.update(finish(t0, *read_soldb(out, pt), pt, tool)); lap("debug")
        elif tool == "W2":
            stage = "node"
            with w2_anvil(ctx) as an:
                lap("node"); stage = "state"
                w2_state(an, ctx)
                lap("state"); stage = "debug"
                _, out = stream(w2_cmds(ctx, an.url), run_dir, end, soldb_script(pt)); lines += out
                res.update(finish(t0, *read_soldb(out, pt), pt, tool)); lap("debug")
        else:
            stage = "execute"
            _, out = stream(W3B_CMD, run_dir, end); lines += out
            res.update(finish(t0, *read_console(out, pt), pt, tool)); lap("execute")
            if not any("__DONE__" in l for _, l in out) and res["status"] == "not_hit": res["status"] = "F_TOOL"
        if compiled(out) and res["status"] in ("not_hit", "F_TOOL"): res["status"], stage = "F_COMPILE", "compile"
        if res["t_s"] is not None and res["t_s"] > WINDOW_S: res["status"], res["t_s"] = "censored", None
    except Censored as e:
        lines += e.args[0]; res = {"status": "censored", "t_s": None}
    except Exception as e:                          # 한 줄의 실패는 그 줄에 남기고 다음으로 간다
        res = {"status": "F_TOOL", "t_s": None, "error": f"{type(e).__name__}: {e}"[:400]}
    res.update(stage=stage, laps=laps, elapsed_s=round(time.perf_counter() - t0, 6))
    if res["status"] in KEEP or ctx.get("keep_logs"):
        res["log"] = "\n".join(l for _, l in lines)[-20000:]
    return res
