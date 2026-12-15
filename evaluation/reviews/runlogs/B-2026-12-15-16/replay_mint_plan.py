import sys, json; sys.path.insert(0, sys.argv[1]); import common as C
rec = json.loads(open(sys.argv[2], encoding="utf-8").readline())
plan = json.load(open("results/exec/" + rec["inject_plan"]["file"], encoding="utf-8"))
print("plan block", plan["block"], "exec_env ts", plan["exec_env"]["block.timestamp"], "tx keys", list(plan["tx"]))
def run(genesis, base_ts, ov, hf=None):
    a = C.Anvil(chain_id=plan["chain_id"], manual_mining=True, no_code_size_limit=True)
    if genesis: a.extra += ["--timestamp", str(genesis)]
    if hf: a.extra += ["--hardfork", hf]
    with a as an:
        for addr, acc in plan["prestate"].items():
            if acc.get("code"): C.rpc(an.url, "anvil_setCode", [addr, acc["code"]])
            if acc.get("nonce") is not None: C.rpc(an.url, "anvil_setNonce", [addr, hex(acc["nonce"])])
            if acc.get("balance"): C.rpc(an.url, "anvil_setBalance", [addr, acc["balance"]])
            for k, v in (acc.get("storage") or {}).items(): C.rpc(an.url, "anvil_setStorageAt", [addr, k, v])
        if base_ts: C.rpc(an.url, "evm_setNextBlockTimestamp", [hex(base_ts)])
        C.rpc(an.url, "evm_mine", [])
        opt = {"tracer": "callTracer"}
        if ov: opt["blockOverrides"] = ov
        r = C.rpc(an.url, "debug_traceCall", [plan["tx"], "latest", opt])
        def walk(c, d=0):
            print("  " * d, c.get("type"), c.get("to"), c.get("error"), (c.get("output") or "")[:20], "gasUsed", int(c.get("gasUsed", "0x0"), 16))
            for s in c.get("calls") or []: walk(s, d + 1)
        print("== genesis", genesis, "base_ts", base_ts, "ov", ov, "hf", hf)
        walk(r)
R = "0x" + "0" * 63 + "1"
R = "0x" + "0" * 63 + "1"
hf = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
run(1699913600, 1700000000, {"random": R}, hf)
