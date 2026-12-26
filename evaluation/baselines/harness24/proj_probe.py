"""투영 추적기(B-3′) 탐침(B-2026-12-12-86, 사용자 결정 2026-12-13 "1,2 모두 제안한대로 해줘" 의 2) — 측정 도구, 하네스 판에 넣지 않는다.

하네스 네 파일은 고치지 않는다. 두 방식:
  syn   : 작은 합성 계약(중첩 CALL·STATICCALL·DELEGATECALL·CREATE·CREATE2·하위 revert·하위 가스 소진·value CALL·precompile·
          코드 없는 주소 CALL·EXTCODESIZE, 맨 위 revert)으로 투영 ↔ structLog 를 step 마다 대조한다.
  merge : run_exec_v2.main() 을 그대로 부르되 첫 debug_traceCall(structLog) 을 가로채, 하네스가 준비한 같은 기준 tx 로
          투영·structLog 를 번갈아 준비 1 + 5 회 재고 매번 step 대조, 이어 가스 상한을 낮춘 실행 하나를 대조한 뒤 멈춘다(섭동은 돌지 않는다).
사용: .venv/Scripts/python.exe -u evaluation/baselines/harness/proj_probe.py syn  --out proj_probe_syn
      .venv/Scripts/python.exe -u evaluation/baselines/harness/proj_probe.py merge --out proj_probe_merge --limit-gb 4 -- <run_exec_v2 인자>
기록: results/exec/<out>.json(요약·대조)·<out>.mem.jsonl(0.2 초 표본, merge 만)·<out>.log(실행 쪽에서 남김).

투영 = step 마다 [pc, op 이름, depth, stack 아래→위 정수 16 진]. stack 개수 = min(필요, 실제 길이):
  SLOAD·EXTCODESIZE 1, SSTORE 2, CALL·CALLCODE·DELEGATECALL·STATICCALL 3, 직전 step 의 op 가 SLOAD·EXTCODESIZE 면 최소 1.
맨 위 = gasUsed·error·output. contract.getAddress() 는 쓰지 않는다(DELEGATECALL 에서 문맥 주소가 나온다).
"""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402
from mem_probe import mem_of, avail_phys   # noqa: E402

NEED = {"SLOAD": 1, "EXTCODESIZE": 1, "SSTORE": 2, "CALL": 3, "CALLCODE": 3, "DELEGATECALL": 3, "STATICCALL": 3}

PROJ_JS = """{out: [], prev: "",
 need: {SLOAD: 1, EXTCODESIZE: 1, SSTORE: 2, CALL: 3, CALLCODE: 3, DELEGATECALL: 3, STATICCALL: 3},
 step: function(log, db) { this.rec(log, 0); },
 fault: function(log, db) { this.rec(log, 1); },
 rec: function(log, isFault) {
   var op = log.op.toString();
   var n = this.need.hasOwnProperty(op) ? this.need[op] : 0;
   if ((this.prev == "SLOAD" || this.prev == "EXTCODESIZE") && n < 1) n = 1;
   var len = log.stack.length();
   if (n > len) n = len;
   var st = [];
   for (var i = n - 1; i >= 0; i--) st.push(log.stack.peek(i).toString(16));
   this.out.push([log.getPC(), op, log.getDepth(), st, isFault]);
   this.prev = op;
 },
 result: function(ctx, db) {
   return {gasUsed: ctx.gasUsed, error: (ctx.error === undefined || ctx.error === null) ? null : String(ctx.error),
           output: ctx.output ? toHex(ctx.output) : "0x", steps: this.out};
 }}"""
STRUCT = {"disableStorage": True, "enableMemory": False, "disableStack": False, "enableReturnData": False}  # = X.trace_call


def raw_rpc(url, method, params, timeout=600):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    t0 = time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=timeout) as r:
        raw = r.read()
    t1 = time.perf_counter()
    d = json.loads(raw)
    t2 = time.perf_counter()
    if "error" in d:
        raise RuntimeError(f"{method}: {d['error']}")
    return d["result"], {"bytes": len(raw), "sec_rpc": round(t1 - t0, 3), "sec_parse": round(t2 - t1, 3)}


def expect_from_struct(sl):
    out, prev = [], ""
    for lg in sl["structLogs"]:
        op, st = lg["op"], lg.get("stack") or []
        n = NEED.get(op, 0)
        if prev in ("SLOAD", "EXTCODESIZE") and n < 1:
            n = 1
        n = min(n, len(st))
        out.append((lg["pc"], op, lg["depth"], tuple(int(x, 16) for x in st[len(st) - n:])))
        prev = op
    return out


def proj_rows(pr):
    return [(s[0], s[1], s[2], tuple(int(x, 16) for x in s[3])) for s in pr["steps"]]


def _hex(x):
    x = (x or "").lower()
    return x[2:] if x.startswith("0x") else x


def compare(sl, pr):
    """L1: step 마다 (pc, op, depth, stack 정수·개수·순서) 와 맨 위 gas·failed·returnValue."""
    e, p = expect_from_struct(sl), proj_rows(pr)
    diffs = [i for i in range(min(len(e), len(p))) if e[i] != p[i]]
    top = {"struct_gas": sl.get("gas"), "proj_gasUsed": pr.get("gasUsed"),
           "struct_failed": sl.get("failed"), "proj_error": pr.get("error"),
           "struct_ret": sl.get("returnValue"), "proj_out": pr.get("output")}
    top_eq = {"gas": sl.get("gas") == pr.get("gasUsed"),
              "failed": bool(sl.get("failed")) == (pr.get("error") is not None),
              "ret": _hex(sl.get("returnValue")) == _hex(pr.get("output"))}
    ops = {}
    for r in e:
        ops[r[1]] = ops.get(r[1], 0) + 1
    faults = [(i, s[1], s[2]) for i, s in enumerate(pr["steps"]) if len(s) > 4 and s[4]]
    return {"steps_struct": len(e), "steps_proj": len(p), "step_diffs": len(diffs) + abs(len(e) - len(p)),
            "fault_steps": len(faults), "fault_ops": sorted({f"{op}@{d}" for _i, op, d in faults}),
            "first_diffs": [{"k": i, "struct": e[i], "proj": p[i]} for i in diffs[:5]],
            "max_depth": max((r[2] for r in e), default=0), "top": top, "top_eq": top_eq,
            "ops_of_interest": {k: v for k, v in ops.items() if k in NEED or k in ("CREATE", "CREATE2", "REVERT", "INVALID")}}


# ------------------------------------------------------------------ syn

SYN_SOL = r"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Inner {
    uint public x;
    function set(uint v) external { x = v; }
    function get() external view returns (uint) { return x; }
    function boom() external pure { revert("boom"); }
    function pay() external payable {}
    function spin() external { uint i; while (true) { i++; x = i; } }
}
contract Lib { uint public x; function dset(uint v) external { x = v; } }
contract Outer {
    uint public x; Inner public inner; Lib public lib;
    constructor() { inner = new Inner(); lib = new Lib(); }
    function run() external payable returns (uint) {
        inner.set(7);
        uint g = inner.get();
        (bool ok,) = address(lib).delegatecall(abi.encodeWithSignature("dset(uint256)", 9));
        try inner.boom() {} catch {}
        try inner.spin{gas: 50000}() {} catch {}
        inner.pay{value: 1}();
        Inner c = new Inner();
        c.set(1);
        Inner d = new Inner{salt: bytes32(uint256(1))}();
        d.set(2);
        bytes32 h = sha256(abi.encode(g));
        address r = ecrecover(h, 27, h, h);
        (bool ok2,) = address(0x1234).call("");
        uint s; assembly { s := extcodesize(0x1234) }
        x = g + s + (uint(h) % 7) + (ok ? 1 : 0) + (ok2 ? 1 : 0) + (uint160(r) % 3);
        return x;
    }
    function failTop() external { inner.set(3); x = 5; revert("top"); }
}
"""


SYN2_SOL = r"""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Mid {
    function hop(address t, bytes calldata d, uint g) external returns (bool ok) {
        if (g == 0) { (ok,) = t.call(d); } else { (ok,) = t.call{gas: g}(d); }
    }
}
contract Driver2 {
    uint public n;
    function go(address[] calldata raws, address sst, address sl, address mid) external returns (uint c) {
        // 실패하는 하위 호출은 넘긴 가스를 다 쓰므로(INVALID 등) 호출마다 가스를 제한한다
        for (uint i; i < raws.length; i++) { (bool ok,) = raws[i].call{gas: 100000}(""); if (ok) c++; }
        (bool ok2,) = sst.staticcall{gas: 100000}(""); if (ok2) c++;
        (bool ok3,) = sl.call{gas: 2000}(""); if (ok3) c++;
        if (Mid(mid).hop(raws[0], "", 100000)) c++;
        if (Mid(mid).hop(mid, abi.encodeWithSelector(Mid.hop.selector, raws[1], bytes(""), uint(100000)), 300000)) c++;
        if (Mid(mid).hop(mid, abi.encodeWithSelector(Mid.hop.selector, sst, bytes(""), uint(100000)), 300000)) c++;
        if (Mid(mid).hop(mid, abi.encodeWithSelector(Mid.hop.selector, raws[5], bytes(""), uint(100000)), 300000)) c++;
        n = c;
    }
}
"""
# 바이트코드로만 만들 수 있는 실패 step(VERIFY_B-2026-12-13-86 §5): runtime 코드
RAW = {
    "invalid": "60016002fe",            # PUSH1 1 PUSH1 2 INVALID
    "badjump": "600556000000",          # PUSH1 5 JUMP → 5 는 JUMPDEST 아님
    "underflow": "01",                  # ADD, 빈 stack
    "sload_invalid": "600054fe",        # PUSH1 0 SLOAD INVALID — SLOAD 직후 실패(꼭대기 = 읽은 값)
    "sload_underflow": "6000540100",    # PUSH1 0 SLOAD ADD — SLOAD 직후 stack 부족
    "sload_revert": "60006000600054fd",  # PUSH1 0 ×3 SLOAD REVERT — REVERT 는 fault() 로 오고 직전 op 가 SLOAD 라 stack 1 개를 넘긴다
}
SSTORE_RAW = "602a60005500"             # PUSH1 2a PUSH1 0 SSTORE STOP — STATICCALL 안이면 SSTORE 실패
SLOAD_RAW = "60005400"                  # PUSH1 0 SLOAD STOP — 가스 2000 이면 SLOAD 자체가 가스 소진


def _initcode(rt):
    n = len(rt) // 2
    return "0x61" + f"{n:04x}" + "80600c6000396000f3" + rt


def _solc(src, name):
    solc = os.path.join(C.EVAL, "solc", "solc-0.8.38.exe")
    with tempfile.TemporaryDirectory() as td:
        with open(os.path.join(td, name), "w", encoding="utf-8") as f:
            f.write(src)
        return json.loads(subprocess.run([solc, "--combined-json", "bin,hashes", name], cwd=td,
                                         capture_output=True, text=True, check=True).stdout)["contracts"]


def _deploy(a, acct, initcode, value=0):
    # 하네스와 같이 수동 채굴(Anvil(manual_mining=True)) + evm_mine 으로 영수증을 읽는다 — 자동 채굴은 영수증이 늦게 생길 수 있다
    _h, rc = X.send_and_mine(a, {"from": acct, "data": initcode, "gas": hex(10_000_000), "value": hex(value)})
    assert rc["status"] == "0x1" and rc["contractAddress"], rc
    return rc["contractAddress"]


def _syn_case(a, tx):
    """하네스 추적기(X.PROJ_TRACER)와 structLog 를 step 마다 대조하고, 탐침 추적기(PROJ_JS)로 fault 경로 step 을 찾는다."""
    pr, mp = raw_rpc(a.url, "debug_traceCall", [tx, "latest", {"tracer": X.PROJ_TRACER}])
    pf, _ = raw_rpc(a.url, "debug_traceCall", [tx, "latest", {"tracer": PROJ_JS}])
    sl, ms = raw_rpc(a.url, "debug_traceCall", [tx, "latest", STRUCT])
    c = compare(sl, pr)
    c["probe_tracer_same_rows"] = [s[:4] for s in pf["steps"]] == pr["steps"]
    fi = [i for i, s in enumerate(pf["steps"]) if s[4]]
    exp = expect_from_struct(sl)
    c["fault_steps"] = len(fi)
    c["fault_ops"] = sorted({f"{pf['steps'][i][1]}@{pf['steps'][i][2]}" for i in fi})
    c["fault_rows"] = [{"k": i, "row": exp[i], "prev_op": exp[i - 1][1] if i else None,
                        "same": i < len(pr["steps"]) and proj_rows(pr)[i] == exp[i]} for i in fi[:20]]
    c["fault_with_stack"] = sum(1 for r in c["fault_rows"] if r["row"][3])
    c["proj_io"], c["struct_io"] = mp, ms
    return c


def run_syn(out):
    outer = _solc(SYN_SOL, "Syn.sol")["Syn.sol:Outer"]
    cj2 = _solc(SYN2_SOL, "Syn2.sol")
    drv, mid = cj2["Syn2.sol:Driver2"], cj2["Syn2.sol:Mid"]
    res = {"mode": "syn", "solc": "solc-0.8.38.exe", "tracer": "exec_record.PROJ_TRACER", "runs": {}}
    with C.Anvil(manual_mining=True) as a:
        acct = C.rpc(a.url, "eth_accounts", [])[0]
        addr = _deploy(a, acct, "0x" + outer["bin"])
        sel = {k.split("(")[0]: v for k, v in outer["hashes"].items()}
        raws = {k: _deploy(a, acct, _initcode(v)) for k, v in RAW.items()}
        sst, sld = _deploy(a, acct, _initcode(SSTORE_RAW)), _deploy(a, acct, _initcode(SLOAD_RAW))
        mid_a, drv_a = _deploy(a, acct, "0x" + mid["bin"]), _deploy(a, acct, "0x" + drv["bin"])
        gsel = {k.split("(")[0]: v for k, v in drv["hashes"].items()}["go"]
        order = ["invalid", "badjump", "underflow", "sload_invalid", "sload_underflow", "sload_revert"]
        w = lambda x: x.lower().removeprefix("0x").rjust(64, "0")
        go_data = "0x" + gsel + w(hex(0x80)) + w(sst) + w(sld) + w(mid_a) + w(hex(len(order))) + "".join(w(raws[k]) for k in order)
        cases = {"run": {"from": acct, "to": addr, "data": "0x" + sel["run"], "value": hex(2), "gas": hex(5_000_000)},
                 "failTop": {"from": acct, "to": addr, "data": "0x" + sel["failTop"], "gas": hex(5_000_000)},
                 "run_lowgas": {"from": acct, "to": addr, "data": "0x" + sel["run"], "value": hex(2), "gas": hex(150_000)},
                 "faults_nested": {"from": acct, "to": drv_a, "data": go_data, "gas": hex(5_000_000)}}
        for k in order:
            cases[f"top_{k}"] = {"from": acct, "to": raws[k], "data": "0x", "gas": hex(1_000_000)}
        cases["top_sload_oog"] = {"from": acct, "to": sld, "data": "0x", "gas": hex(21_000 + 2_000)}
        # 그림자 100 에서 0 건이던 op(B-2026-12-13-97): CALLCODE(→ sst 코드를 자기 storage 로, depth 2) · SELFDESTRUCT
        cc = _deploy(a, acct, _initcode("6000600060006000600073" + sst.lower().removeprefix("0x") + "5af200"))
        sd = _deploy(a, acct, _initcode("33ff"))
        cases["top_callcode"] = {"from": acct, "to": cc, "data": "0x", "gas": hex(1_000_000)}
        cases["top_selfdestruct"] = {"from": acct, "to": sd, "data": "0x", "gas": hex(1_000_000)}
        for name, tx in cases.items():
            c = _syn_case(a, tx)
            res["runs"][name] = c
            print(f"{name}: steps {c['steps_struct']}/{c['steps_proj']} diffs={c['step_diffs']} top_eq={c['top_eq']} "
                  f"max_depth={c['max_depth']} faults={c['fault_steps']} fault_with_stack={c['fault_with_stack']} "
                  f"fault_ops={c['fault_ops']} same_rows={c['probe_tracer_same_rows']}", flush=True)
            for r in c["fault_rows"]:
                print(f"    fault k={r['k']} row={r['row']} prev={r['prev_op']} same={r['same']}", flush=True)
    return res


# ------------------------------------------------------------------ merge

class ProbeDone(BaseException):
    """첫 기준 trace 측정이 끝나면 하네스 실행을 멈춘다(except Exception 에 잡히지 않게 BaseException)."""


def run_merge(out, limit_gb, rest):
    import run_exec_v2 as R
    base = os.path.join(C.RESULTS, "exec", out)
    f_mem = open(base + ".mem.jsonl", "w", encoding="utf-8")
    limit = limit_gb * 1024 ** 3
    anvils, me = [], os.getpid()
    state = {"stage": "start", "peak_sum": 0, "killed": False}
    peaks = {}                     # stage → {"python": 최고, "anvil": 최고, "sum": 최고}
    res = {"mode": "merge", "limit_gib": limit_gb, "reps": [], "lowgas": None}
    t_start = time.perf_counter()
    lock = threading.Lock()

    orig_enter = C.Anvil.__enter__

    def enter(self):
        r = orig_enter(self)
        anvils.append(self.p)
        return r
    C.Anvil.__enter__ = enter

    def sampler(stop):
        while not stop.is_set():
            py = (mem_of(me) or {}).get("ws", 0)
            an = sum((mem_of(p.pid) or {}).get("ws", 0) for p in anvils if p.poll() is None)
            tot = py + an
            st = state["stage"]
            pk = peaks.setdefault(st, {"python": 0, "anvil": 0, "sum": 0})
            pk["python"], pk["anvil"], pk["sum"] = max(pk["python"], py), max(pk["anvil"], an), max(pk["sum"], tot)
            state["peak_sum"] = max(state["peak_sum"], tot)
            with lock:
                f_mem.write(json.dumps({"t": round(time.perf_counter() - t_start, 3), "stage": st, "python": py,
                                        "anvil": an, "avail_phys": avail_phys()}) + "\n")
                f_mem.flush()
            if tot > limit and not state["killed"]:
                state["killed"] = True
                for p in anvils:
                    if p.poll() is None:
                        p.kill()
                res["killed"] = {"t": round(time.perf_counter() - t_start, 3), "stage": st, "ws_sum": tot}
                dump(res, peaks, base)
                print(f"KILLED at stage {st}: ws_sum {tot / 1024 ** 3:.2f} GiB", flush=True)
                os._exit(3)
            stop.wait(0.2)

    def measure(anvil, tx, ov):
        def opt(o):
            o = dict(o)
            if ov:
                o["blockOverrides"] = ov
            return o
        for rep in range(6):            # 0 = 준비 회
            row = {"rep": rep, "warmup": rep == 0}
            state["stage"] = f"proj#{rep}"
            pr, row["proj_io"] = raw_rpc(anvil.url, "debug_traceCall", [tx, "latest", opt({"tracer": PROJ_JS})])
            row["proj_py_ws_after_parse"] = (mem_of(me) or {}).get("ws")
            state["stage"] = f"struct#{rep}"
            sl, row["struct_io"] = raw_rpc(anvil.url, "debug_traceCall", [tx, "latest", opt(STRUCT)])
            row["struct_py_ws_after_parse"] = (mem_of(me) or {}).get("ws")
            state["stage"] = f"compare#{rep}"
            row["cmp"] = compare(sl, pr)
            del sl, pr
            res["reps"].append(row)
            c = row["cmp"]
            print(f"rep {rep}: proj {row['proj_io']} | struct {row['struct_io']} | steps {c['steps_struct']}/{c['steps_proj']} "
                  f"diffs={c['step_diffs']} top_eq={c['top_eq']}", flush=True)
        gas_used = c["top"]["struct_gas"]
        tx2 = dict(tx, gas=hex(gas_used // 2))
        state["stage"] = "lowgas"
        pr, mp = raw_rpc(anvil.url, "debug_traceCall", [tx2, "latest", opt({"tracer": PROJ_JS})])
        sl, ms = raw_rpc(anvil.url, "debug_traceCall", [tx2, "latest", opt(STRUCT)])
        c2 = compare(sl, pr)
        c2["gas_limit"], c2["proj_io"], c2["struct_io"] = gas_used // 2, mp, ms
        res["lowgas"] = c2
        res["tx_keys"] = sorted(tx.keys())
        res["block_overrides"] = ov
        print(f"lowgas {gas_used // 2}: steps {c2['steps_struct']}/{c2['steps_proj']} diffs={c2['step_diffs']} "
              f"top_eq={c2['top_eq']} failed={c2['top']['struct_failed']}", flush=True)

    orig_trace = X.trace_call

    def trace_call(anvil, tx, overrides=None):
        state["stage"] = "measure"
        measure(anvil, tx, overrides)
        raise ProbeDone()
    X.trace_call = trace_call

    stop = threading.Event()
    th = threading.Thread(target=sampler, args=(stop,), daemon=True)
    th.start()
    sys.argv = [os.path.join(HERE, "run_exec_v2.py")] + rest
    try:
        R.main()
        res["note"] = "trace_call 이 불리지 않았다"
    except ProbeDone:
        res["note"] = "기준 trace 에서 측정 후 멈춤(섭동 안 돎)"
    finally:
        X.trace_call = orig_trace
        stop.set()
        th.join(timeout=3)
    res["wall_s"] = round(time.perf_counter() - t_start, 3)
    res["peak_sum_sampled"] = state["peak_sum"]
    return res, peaks


def dump(res, peaks, base):
    res = dict(res)
    res["peaks_by_stage"] = peaks
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)


def main():
    argv = sys.argv[1:]
    mode = argv[0]
    out = argv[argv.index("--out") + 1]
    base = os.path.join(C.RESULTS, "exec", out)
    if mode == "syn":
        dump(run_syn(out), {}, base)
    elif mode == "merge":
        sep = argv.index("--")
        limit = float(argv[argv.index("--limit-gb") + 1])
        res, peaks = run_merge(out, limit, argv[sep + 1:])
        dump(res, peaks, base)
    else:
        raise SystemExit("mode = syn | merge")
    print("written " + base + ".json", flush=True)


if __name__ == "__main__":
    main()
