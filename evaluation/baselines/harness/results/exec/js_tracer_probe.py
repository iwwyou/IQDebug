"""B-83 5번 JS 추적기 실측을 다시 남기는 탐침(VERIFY_B-2026-12-12-83 3번 요청). 하네스와 무관한 작은 호출 두 개.
실행: .venv/Scripts/python.exe -u evaluation/baselines/harness/results/exec/js_tracer_probe.py > js_tracer_probe.log
(1) 6 step 생성 코드: JS 추적기의 pc·op·depth·stack 꼭대기·contract 주소를 structLog 와 나란히 찍는다.
(2) 70 만 step 반복: JS 추적기(매 step pc 기록 + SLOAD/SSTORE 때 stack 읽기)와 structLog(stack 켬)의 시간·응답 바이트."""
import json, os, sys, time, urllib.request
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import common as C

JS_SMALL = """{n:0, ops:[], step:function(log,db){this.n++; if(this.ops.length<12){var s=log.stack.length(); this.ops.push([log.getPC(), log.op.toString(), log.getDepth(), s>0? log.stack.peek(0).toString(16):null, toHex(log.contract.getAddress())]);}}, fault:function(){}, result:function(){return {n:this.n, ops:this.ops};}}"""
JS_LOOP = """{n:0, pcs:[], step:function(log,db){this.n++; var op=log.op.toNumber(); this.pcs.push(log.getPC()); if(op==0x54||op==0x55){log.stack.peek(0).toString(16);} }, fault:function(){}, result:function(){return {n:this.n, k:this.pcs.length};}}"""
SMALL = "0x602a60005560005400"          # PUSH1 2a PUSH1 0 SSTORE PUSH1 0 SLOAD STOP
LOOP = "0x620186a05b600190038060045700"  # 100000 회: JUMPDEST PUSH1 1 SWAP1 SUB DUP1 PUSH1 4 JUMPI → 700,002 step
STRUCT = {"disableStorage": True, "enableMemory": False, "disableStack": False}


def call(url, tx, opt):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "debug_traceCall", "params": [tx, "latest", opt]}).encode()
    t = time.perf_counter()
    raw = urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=600).read()
    t1 = time.perf_counter()
    d = json.loads(raw)
    return d.get("result", d), len(raw), round(t1 - t, 3), round(time.perf_counter() - t1, 3)


with C.Anvil() as a:
    print("anvil:", C.rpc(a.url, "web3_clientVersion", []))
    acct = C.rpc(a.url, "eth_accounts", [])[0]
    tx = {"from": acct, "data": SMALL}
    r, n, s, p = call(a.url, tx, {"tracer": JS_SMALL})
    print("small js:", json.dumps(r))
    r, n, s, p = call(a.url, tx, STRUCT)
    print("small struct:", json.dumps([[l["pc"], l["op"], l["depth"], (l["stack"] or [None])[-1]] for l in r["structLogs"]]))
    tx = {"from": acct, "data": LOOP, "gas": hex(30_000_000)}
    for name, opt in (("js", {"tracer": JS_LOOP}), ("struct", STRUCT)):
        r, n, s, p = call(a.url, tx, opt)
        steps = r["n"] if name == "js" else len(r["structLogs"])
        print(f"loop {name}: steps={steps} bytes={n} rpc_s={s} parse_s={p}")
