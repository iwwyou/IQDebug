import hashlib, os, sys
H = "evaluation/baselines/harness/"
OUT = sys.argv[1]
sha = lambda b: hashlib.sha256(b).hexdigest()[:12]

def rd(p): return open(H + p, "rb").read()

def crlf(s): return s.replace("\n", "\r\n").encode("utf-8")

res = {}
# exec_record 1ae8c5b30077
s = rd("exec_record.py")
a = s.index("# 투영 추적기(B-3′".encode()); b = s.index(b"def trace_logs")
old = crlf('''def trace_call(anvil, tx, overrides=None):
    opt = {"disableStorage": True, "enableMemory": False, "disableStack": False, "enableReturnData": False}
    if overrides:
        opt["blockOverrides"] = overrides
    return C.rpc(anvil.url, "debug_traceCall", [tx, "latest", opt])


''')
res["exec_record.py"] = (s[:a] + old + s[b:], "1ae8c5b30077")

# case_v2 0074ee11bf37
s = rd("case_v2.py").decode("utf-8").replace("\r\n", "\n")
new1 = '''    rounds, exceeded = 0, None
    base_gas = None
    while True:
        rounds += 1
        # (B-0, B-2026-12-13-88) trace 는 analyze_trace 와 가스 읽기에만 쓴다 — 그 뒤 바로 놓아 다음 라운드·섭동 중에
        #   기준 trace 를 들고 있지 않는다(ve.merge 기준 trace 하나 ≈ 1.5 GiB 를 섭동 내내 들던 것, B-83)
        try:
            tr = X.trace_call(anvil, tx, ov)
        except RuntimeError as e:
            raise Stage("H3_execute", "rpc_error", str(e)[:300])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks)
        base_gas = tr.get("gas")
        tr = None
'''
old1 = '''    rounds, exceeded = 0, None
    while True:
        rounds += 1
        try:
            tr = X.trace_call(anvil, tx, ov)
        except RuntimeError as e:
            raise Stage("H3_execute", "rpc_error", str(e)[:300])
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, case_slots, fd, mock_addrs=env_mocks)
'''
assert s.count(new1) == 1
s = s.replace(new1, old1).replace("env_mocks, r, base_gas)", 'env_mocks, r, tr.get("gas"))')
res["case_v2.py"] = (crlf(s), "0074ee11bf37")

# mem_probe 23f75abdccda
s = rd("mem_probe.py").decode("utf-8").replace("\r\n", "\n")
s = s.replace('''        if tracer == X.PROJ_TRACER:          # 투영 추적기(B-3′, B-2026-12-13-88) — JS 본문 대신 이름으로 남긴다
            tracer = "proj"
        elif tracer.lstrip().startswith("{"):
            tracer = "js_other"
''', "")
s = s.replace('''        elif isinstance(res, dict) and "steps" in res:      # 투영: stack 은 필요한 것만이라 max_stack 은 남기지 않는다
            rec["steps"] = len(res["steps"])
''', "")
s = s.replace("rpc.jsonl  debug_traceCall 한 번마다 tracer 종류(structLog·proj·callTracer…)·응답 바이트·단계 수·걸린 시간",
              "rpc.jsonl  debug_traceCall 한 번마다 tracer 종류·응답 바이트·structLogs 단계 수·걸린 시간")
res["mem_probe.py"] = ([s.encode("utf-8"), crlf(s)], "23f75abdccda")

# proj_probe 384f79eab1c2
s = rd("proj_probe.py").decode("utf-8").replace("\r\n", "\n")
a = s.index("SYN2_SOL = r"); b = s.index("# ------------------------------------------------------------------ merge")
old_syn = '''def run_syn(out):
    solc = os.path.join(C.EVAL, "solc", "solc-0.8.38.exe")
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "Syn.sol")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(SYN_SOL)
        cj = json.loads(subprocess.run([solc, "--combined-json", "bin,hashes", "Syn.sol"], cwd=td,
                                       capture_output=True, text=True, check=True).stdout)
    outer = cj["contracts"]["Syn.sol:Outer"]
    res = {"mode": "syn", "solc": os.path.basename(solc), "runs": {}}
    with C.Anvil() as a:
        acct = C.rpc(a.url, "eth_accounts", [])[0]
        h = C.rpc(a.url, "eth_sendTransaction", [{"from": acct, "data": "0x" + outer["bin"], "gas": hex(10_000_000)}])
        addr = C.rpc(a.url, "eth_getTransactionReceipt", [h])["contractAddress"]
        sel = {k.split("(")[0]: v for k, v in outer["hashes"].items()}
        cases = {"run": {"from": acct, "to": addr, "data": "0x" + sel["run"], "value": hex(2), "gas": hex(5_000_000)},
                 "failTop": {"from": acct, "to": addr, "data": "0x" + sel["failTop"], "gas": hex(5_000_000)},
                 "run_lowgas": {"from": acct, "to": addr, "data": "0x" + sel["run"], "value": hex(2), "gas": hex(150_000)}}
        for name, tx in cases.items():
            pr, mp = raw_rpc(a.url, "debug_traceCall", [tx, "latest", {"tracer": PROJ_JS}])
            sl, ms = raw_rpc(a.url, "debug_traceCall", [tx, "latest", STRUCT])
            c = compare(sl, pr)
            c["proj_io"], c["struct_io"] = mp, ms
            res["runs"][name] = c
            print(f"{name}: steps {c['steps_struct']}/{c['steps_proj']} diffs={c['step_diffs']} top_eq={c['top_eq']} "
                  f"max_depth={c['max_depth']} ops={c['ops_of_interest']}", flush=True)
    return res


'''
s = s[:a] + old_syn + s[b:]
res["proj_probe.py"] = ([s.encode("utf-8"), crlf(s)], "384f79eab1c2")

os.makedirs(OUT, exist_ok=True)
for name, (cands, want) in res.items():
    cands = cands if isinstance(cands, list) else [cands]
    hit = [c for c in cands if sha(c) == want]
    print(name, want, [sha(c) for c in cands], "OK" if hit else "MISMATCH")
    if hit:
        open(os.path.join(OUT, name), "wb").write(hit[0])
