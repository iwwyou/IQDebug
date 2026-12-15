"""(B-2026-12-15-15) 블록 문맥 고정 고침 점검 — 대상 함수 없이 던질 anvil 하나로 본다.
사용: python check_block_ctx.py <harness 폴더>"""
import sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C, exec_record as X, case_v2 as V

ok = True
def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name, info)

# 1. block_overrides 인코딩 (anvil 없음)
ov, un = X.block_overrides({"block.prevrandao": 1, "block.coinbase": 0x10001, "block.timestamp": 5, "block.number": "0x9",
                            "block.basefee": 7, "block.gaslimit": 30000000, "block.chainid": 1, "msg.value": 0})
check("random 32 바이트", ov["random"] == "0x" + "0" * 63 + "1", ov["random"])
check("coinbase 20 바이트", ov["coinbase"] == "0x" + "0" * 35 + "10001", ov["coinbase"])
check("수량 칸은 짧은 16 진", ov["time"] == "0x5" and ov["number"] == "0x9" and ov["baseFee"] == "0x7", ov)
check("chainid·msg.value 는 override 아님, unsupported 0", "chainid" not in ov and un == [], un)
ov2, _ = X.block_overrides({"block.difficulty": 3})
check("difficulty → random", ov2 == {"random": "0x" + "0" * 63 + "3"}, ov2)
ov3, _ = X.block_overrides({"block.difficulty": 3, "block.prevrandao": 3})
check("difficulty·prevrandao 같은 값 허용", ov3 == {"random": "0x" + "0" * 63 + "3"})
try:
    X.block_overrides({"block.difficulty": 3, "block.prevrandao": 4}); check("difficulty·prevrandao 다른 값 거부", False)
except ValueError as e:
    check("difficulty·prevrandao 다른 값 거부", True, str(e)[:60])
check("빈 context", X.block_overrides({}) == ({}, []))

# 2. anvil: genesis·라이브러리 블록·기준 블록 시각, 탐침 대조, 스냅샷
with C.Anvil(chain_id=1, manual_mining=True, no_code_size_limit=True,
             genesis_timestamp=V.BASE_BLOCK_TIMESTAMP - V.GENESIS_GAP) as an:
    g = lambda t: C.rpc(an.url, "eth_getBlockByNumber", [t, False])
    check("genesis 시각", int(g("0x0")["timestamp"], 16) == V.BASE_BLOCK_TIMESTAMP - V.GENESIS_GAP)
    acct = C.rpc(an.url, "eth_accounts", [])[0]
    for i in range(2):                                     # 라이브러리 배포와 같은 길: pin → send_and_mine
        V.pin_next_block_time(an)
        X.send_and_mine(an, {"from": acct, "data": "0x6001600c60003960016000f300", "gas": hex(1_000_000)})
    check("라이브러리 블록 = genesis + 1, + 2", [int(g(h)["timestamp"], 16) for h in ("0x1", "0x2")]
          == [V.BASE_BLOCK_TIMESTAMP - V.GENESIS_GAP + 1, V.BASE_BLOCK_TIMESTAMP - V.GENESIS_GAP + 2])
    V.pin_next_block_time(an, V.BASE_BLOCK_TIMESTAMP)
    C.rpc(an.url, "evm_mine", [])
    check("기준 블록 시각", int(g("latest")["timestamp"], 16) == V.BASE_BLOCK_TIMESTAMP, g("latest")["number"])
    outer = C.rpc(an.url, "evm_snapshot", [])
    tx = {"from": acct, "to": "0x" + "00" * 19 + "aa", "data": "0x", "value": "0x0", "gasPrice": "0x0"}
    rnd = "0x" + "0" * 63 + "1"
    V.block_env_check(an, tx, {"random": rnd})
    check("random 만: 통과", True)
    V.block_env_check(an, tx, {"random": rnd, "time": "0x5", "number": "0x9", "coinbase": "0x" + "0" * 35 + "10001",
                               "gasLimit": "0x2000000"})
    check("time·number·coinbase·gasLimit: 통과", True)
    try:
        V.block_env_check(an, tx, {"random": rnd, "baseFee": "0x7"}); check("baseFee: H2 실패", False)
    except V.Stage as s:
        check("baseFee: H2 실패", s.stage == "H2_materialize" and s.reason == "block_override_not_applied", s.detail)
    check("탐침 코드가 남지 않음", (C.rpc(an.url, "eth_getCode", [C.PROBE_ADDR, "latest"]) or "0x") == "0x")
    C.rpc(an.url, "anvil_setBalance", ["0x" + "00" * 19 + "bb", "0x5"])
    check("바깥 스냅샷 되돌리기 성공(안쪽 되돌리기 뒤)", C.rpc(an.url, "evm_revert", [outer]) is True)
    check("되돌린 뒤 상태", int(C.rpc(an.url, "eth_getBalance", ["0x" + "00" * 19 + "bb", "latest"]), 16) == 0)
    # 탐침이 기준 블록 값을 그대로 읽는지(덮지 않은 시각)
    snap = C.rpc(an.url, "evm_snapshot", [])
    C.rpc(an.url, "anvil_setCode", [C.PROBE_ADDR, C.PROBE_CODE])
    pr = C.rpc(an.url, "debug_traceCall", [dict(tx, to=C.PROBE_ADDR, gas=hex(100_000)), "latest", {"tracer": "callTracer", "blockOverrides": {"random": rnd}}])
    env = C.probe_decode(pr["output"])
    C.rpc(an.url, "evm_revert", [snap])
    check("덮지 않은 실행 시각 = 기준 블록 시각, prevrandao = 1", env["block.timestamp"] == V.BASE_BLOCK_TIMESTAMP and env["block.prevrandao"] == 1,
          {k: env[k] for k in ("block.timestamp", "block.number", "block.prevrandao")})
print("ALL PASS" if ok else "SOME FAIL")
