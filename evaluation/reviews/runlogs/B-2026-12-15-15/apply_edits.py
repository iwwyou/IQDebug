"""(B-2026-12-15-15) 블록 문맥 고정 고침을 하네스 세 파일에 적용한다. 줄 끝은 파일마다 그대로 둔다(case_v2·exec_record CRLF, common LF).
바꿀 자리(old)는 파일에 정확히 한 번 있어야 한다 — 아니면 아무것도 쓰지 않고 멈춘다."""
import pathlib, sys

H = pathlib.Path(sys.argv[1])
EDITS = {
"common.py": [
("""    def __init__(self, port=None, chain_id=None, manual_mining=False, no_code_size_limit=False):
        \"\"\"manual_mining: 자동 채굴은 RPC 응답과 비동기라 부하가 있으면 eth_sendTransaction 직후 영수증이 아직 없다
        (2026-12-07 실측: 부하 중 40 회에 1 회, 1 ms 늦음). 실행 기록 장치는 채굴을 evm_mine 으로 직접 한다.\"\"\"
""",
"""    def __init__(self, port=None, chain_id=None, manual_mining=False, no_code_size_limit=False, genesis_timestamp=None):
        \"\"\"manual_mining: 자동 채굴은 RPC 응답과 비동기라 부하가 있으면 eth_sendTransaction 직후 영수증이 아직 없다
        (2026-12-07 실측: 부하 중 40 회에 1 회, 1 ms 늦음). 실행 기록 장치는 채굴을 evm_mine 으로 직접 한다.
        genesis_timestamp: genesis 블록 시각(anvil --timestamp, B-2026-12-15-15). 주지 않으면 anvil 시작 때의 벽시계 시각이다.
        anvil 1.9.0 실측: 그 뒤 블록은 정하지 않으면 genesis + 지난 벽시계 초이고, evm_setNextBlockTimestamp 는 직전 블록보다 작은 값을 거부한다.\"\"\"
"""),
("""        if no_code_size_limit:
            self.extra.append("--disable-code-size-limit")
""",
"""        if no_code_size_limit:
            self.extra.append("--disable-code-size-limit")
        if genesis_timestamp is not None:
            self.extra += ["--timestamp", str(int(genesis_timestamp))]
"""),
],
"exec_record.py": [
("""    m = {"block.timestamp": "time", "block.number": "number", "block.coinbase": "coinbase",
         "block.gaslimit": "gasLimit", "block.basefee": "baseFee", "block.difficulty": "difficulty",
         "block.prevrandao": "random"}
    ov, unsupported = {}, []
    for k, v in (context or {}).items():
        if k in m:
            ov[m[k]] = v if isinstance(v, str) else hex(int(v))
""",
"""    m = {"block.timestamp": "time", "block.number": "number", "block.coinbase": "coinbase",
         "block.gaslimit": "gasLimit", "block.basefee": "baseFee", "block.difficulty": "random",
         "block.prevrandao": "random"}
    # (B-2026-12-15-15, anvil 1.9.0 실측) coinbase·random 은 고정 길이 바이트(20·32)로만 받는다 — 짧은 16 진("0x1")은
    # "odd number of digits" 로 거부된다. 병합 뒤 block.difficulty 는 0x44(PREVRANDAO)를 읽으므로 random 으로 놓는다
    # (difficulty override 는 0x44 에 닿지 않는다). 두 칸이 함께 오면 같은 값이어야 한다.
    width = {"coinbase": 20, "random": 32}
    ov, unsupported = {}, []
    for k, v in (context or {}).items():
        if k in m:
            key = m[k]
            if isinstance(v, str) and not v.lower().startswith("0x"):
                val = v                                     # 16 진이 아닌 문자열은 예전대로 그대로 넘긴다(anvil 이 거부하면 그 오류가 남는다)
            else:
                iv = int(v, 16) if isinstance(v, str) else int(v)
                val = f"0x{iv:0{2 * width[key]}x}" if key in width else hex(iv)
            if key in ov and ov[key] != val:
                raise ValueError(f"block.difficulty·block.prevrandao 가 다른 값이다(둘 다 0x44): {ov[key]} / {val}")
            ov[key] = val
"""),
],
"case_v2.py": [
("""MOCK_ROUNDS_MAX = 64        # 코드 없는 호출 대상 mock 라운드 안전 상한 — 닿으면 H3 실패(mock_rounds_exceeded)
""",
"""MOCK_ROUNDS_MAX = 64        # 코드 없는 호출 대상 mock 라운드 안전 상한 — 닿으면 H3 실패(mock_rounds_exceeded)
# (B-2026-12-15-15, 검증 세션 결정 VERIFY_B-2026-12-15-12 (가) ②) 기준 블록 문맥 고정.
# 대상 호출은 debug_traceCall(…, "latest") 이라 케이스가 덮지 않은 블록 값은 최신 블록 = deploy_runtime 이 마지막에 캐는 빈 블록
# (기준 블록)에서 온다(탐침 실측: block.number = 그 블록 번호, block.timestamp = 그 블록 시각). 예전에는 그 시각이 벽시계,
# prevrandao 가 anvil 이 블록마다 무작위로 정하는 mixHash 라 같은 입력도 실행마다 기록이 달랐다
# (tv4 대 tv4b15: exec_env timestamp 122·prevrandao 147 함수, ERC721VaultFactory.mint 의 sstore 값 하나).
# - 시각: genesis = BASE_BLOCK_TIMESTAMP − GENESIS_GAP. 라이브러리 배포 블록은 직전 블록 + 1 초, 기준 블록은 BASE_BLOCK_TIMESTAMP.
#   값은 생성기 기본 문맥(make_cases.CONTEXT block.timestamp)과 같다. GENESIS_GAP 은 라이브러리 블록 수보다 넉넉한 여유다.
# - prevrandao: anvil 1.9.0 에 블록 mixHash 를 정하는 RPC 가 없다(anvil_setPrevRandao·hardhat_setPrevRandao = Method not found).
#   그래서 케이스 context 가 주지 않으면 blockOverrides random = BASE_PREVRANDAO(생성기 기본 문맥 값 1)로 놓는다.
# IQDebug 쪽에서 케이스가 주지 않은 블록 값은 ⊤ 라 어떤 구체 값도 그 안에 든다(검증 세션 근거).
BASE_BLOCK_TIMESTAMP = 1700000000
GENESIS_GAP = 86400
BASE_PREVRANDAO = 1
# blockOverrides 키 → 탐침(PROBE_FIELDS) 칸. block_env_check 가 놓은 값이 실제 실행 환경에 들어갔는지 대조한다.
OV_PROBE_FIELD = {"time": "block.timestamp", "number": "block.number", "coinbase": "block.coinbase",
                  "gasLimit": "block.gaslimit", "baseFee": "block.basefee", "random": "block.prevrandao"}
"""),
("""                lc = link_creation(anvil, b, k, acct, linked)
                _, rc = X.send_and_mine(anvil, {"from": acct, "data": lc, "gas": hex(30_000_000)})
""",
"""                lc = link_creation(anvil, b, k, acct, linked)
                pin_next_block_time(anvil)                  # (B-2026-12-15-15) 라이브러리 블록 = 직전 블록 + 1 초
                _, rc = X.send_and_mine(anvil, {"from": acct, "data": lc, "gas": hex(30_000_000)})
"""),
("""def deploy_runtime(anvil, b, art_key):
""",
"""def pin_next_block_time(anvil, ts=None):
    \"\"\"(B-2026-12-15-15) 다음에 캘 블록의 시각을 정한다. ts 가 없으면 최신 블록 시각 + 1 — genesis 가 고정이라 결정적이다.\"\"\"
    if ts is None:
        ts = int(C.rpc(anvil.url, "eth_getBlockByNumber", ["latest", False])["timestamp"], 16) + 1
    C.rpc(anvil.url, "evm_setNextBlockTimestamp", [hex(ts)])
    return ts


def deploy_runtime(anvil, b, art_key):
"""),
("""    C.rpc(anvil.url, "evm_mine", [])
    return addr, len(linked), n_rt
""",
"""    pin_next_block_time(anvil, BASE_BLOCK_TIMESTAMP)        # (B-2026-12-15-15) 기준 블록 시각 고정
    C.rpc(anvil.url, "evm_mine", [])
    ts = int(C.rpc(anvil.url, "eth_getBlockByNumber", ["latest", False])["timestamp"], 16)
    if ts != BASE_BLOCK_TIMESTAMP:
        raise Stage("H2_materialize", "base_block_timestamp_mismatch", {"want": BASE_BLOCK_TIMESTAMP, "got": ts})
    return addr, len(linked), n_rt
"""),
("""    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True) as anvil:
""",
"""    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True,
                 genesis_timestamp=BASE_BLOCK_TIMESTAMP - GENESIS_GAP) as anvil:
"""),
("""            r["deploy"] = {"mode": "runtime_setcode", "libraries_linked": n_libs, "runtime_link_refs": n_rt_links,
                           "ctor_inputs": len(ctor_inputs), "target_nonce": 1, "empty_block_mined": 1}
""",
"""            r["deploy"] = {"mode": "runtime_setcode", "libraries_linked": n_libs, "runtime_link_refs": n_rt_links,
                           "ctor_inputs": len(ctor_inputs), "target_nonce": 1, "empty_block_mined": 1,
                           "base_block_timestamp": BASE_BLOCK_TIMESTAMP, "genesis_timestamp": BASE_BLOCK_TIMESTAMP - GENESIS_GAP}
"""),
("""def inject_plan(anvil, tx, ov, addr, r):
""",
"""def block_env_check(anvil, tx, ov):
    \"\"\"(B-2026-12-15-15) 대상 호출과 같은 from·value·blockOverrides 로 탐침을 불러, 놓은 블록 값이 실제 실행 환경에 들어갔는지 본다.
    anvil 1.9.0 실측: gasPrice 0 호출에서는 baseFee override 가 0 으로 바뀐다(하네스는 gasPrice 0 으로 부른다).
    어긋나면 H2 실패(block_override_not_applied) — 케이스 값을 조용히 다른 값으로 실행하지 않는다. 탐침 설치는 스냅샷 안에서 하고 되돌린다.\"\"\"
    snap = C.rpc(anvil.url, "evm_snapshot", [])
    try:
        C.rpc(anvil.url, "anvil_setCode", [C.PROBE_ADDR, C.PROBE_CODE])
        ptx = {"from": tx["from"], "to": C.PROBE_ADDR, "data": "0x", "value": tx.get("value", "0x0"),
               "gas": hex(100_000), "gasPrice": "0x0"}
        pr = C.rpc(anvil.url, "debug_traceCall", [ptx, "latest", {"tracer": "callTracer", "blockOverrides": ov}])
        env = C.probe_decode(pr.get("output"))
    finally:
        C.rpc(anvil.url, "evm_revert", [snap])
    bad = {k: {"set": v, "seen": hex(env[OV_PROBE_FIELD[k]])} for k, v in ov.items()
           if env[OV_PROBE_FIELD[k]] != int(v, 16)}
    if bad:
        raise Stage("H2_materialize", "block_override_not_applied", bad)


def inject_plan(anvil, tx, ov, addr, r):
"""),
("""    ov, unsup = X.block_overrides(case.get("context"))
""",
"""    ov, unsup = X.block_overrides(case.get("context"))
    # (B-2026-12-15-15) 케이스가 prevrandao(·difficulty)를 주지 않으면 하네스 고정 값 — anvil 블록 mixHash 는 실행마다 무작위다
    out["block_harness_default"] = {}
    if "random" not in ov:
        ov["random"] = f"0x{BASE_PREVRANDAO:064x}"
        out["block_harness_default"]["random"] = ov["random"]
"""),
("""    out["target_balance_set"] = tbal
    case_slots = {s for s, _, _ in words}
    out["H"]["H2_materialize"] = {"ok": True, "reason": None}
""",
"""    out["target_balance_set"] = tbal
    block_env_check(anvil, tx, ov)                          # (B-2026-12-15-15) 놓은 블록 값이 실행 환경에 들어갔는지
    case_slots = {s for s, _, _ in words}
    out["H"]["H2_materialize"] = {"ok": True, "reason": None}
"""),
],
}
new_texts = {}
for fn, edits in EDITS.items():
    p = H / fn
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw
    for old, new in edits:
        if crlf:
            old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{fn}: 바꿀 자리가 {n} 번 있다: {old[:80]!r}")
        t = t.replace(old, new)
    if crlf and "\n" in t.replace("\r\n", ""):
        raise SystemExit(f"{fn}: CRLF 파일에 LF 줄이 섞였다")
    new_texts[p] = t
for p, t in new_texts.items():
    p.write_bytes(t.encode("utf-8"))
    print("written", p.name)
