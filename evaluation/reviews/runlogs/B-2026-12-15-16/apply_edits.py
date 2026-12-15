"""(B-2026-12-15-16) anvil EVM 규칙(hardfork)을 명시한다. 줄 끝은 파일마다 그대로 둔다(case_v2 CRLF, common LF).
바꿀 자리(old)는 파일에 정확히 한 번 있어야 한다 — 아니면 아무것도 쓰지 않고 멈춘다."""
import pathlib, sys

H = pathlib.Path(sys.argv[1])
EDITS = {
"common.py": [
("""    def __init__(self, port=None, chain_id=None, manual_mining=False, no_code_size_limit=False, genesis_timestamp=None):
""",
"""    def __init__(self, port=None, chain_id=None, manual_mining=False, no_code_size_limit=False, genesis_timestamp=None,
                 hardfork=None):
"""),
("""        anvil 1.9.0 실측: 그 뒤 블록은 정하지 않으면 genesis + 지난 벽시계 초이고, evm_setNextBlockTimestamp 는 직전 블록보다 작은 값을 거부한다.\"\"\"
""",
"""        anvil 1.9.0 실측: 그 뒤 블록은 정하지 않으면 genesis + 지난 벽시계 초이고, evm_setNextBlockTimestamp 는 직전 블록보다 작은 값을 거부한다.
        hardfork: EVM 규칙(anvil --hardfork, B-2026-12-15-16). 주지 않으면 anvil 은 블록 시각으로 규칙을 고른다 — 실측: genesis 를
        1699913600 으로 두면 MCOPY(Cancun)·CLZ(Osaka)가 invalid opcode, 벽시계(2026)면 둘 다 유효.\"\"\"
"""),
("""        if genesis_timestamp is not None:
            self.extra += ["--timestamp", str(int(genesis_timestamp))]
""",
"""        if genesis_timestamp is not None:
            self.extra += ["--timestamp", str(int(genesis_timestamp))]
        if hardfork is not None:
            self.extra += ["--hardfork", hardfork]
"""),
],
"case_v2.py": [
("""BASE_PREVRANDAO = 1
""",
"""BASE_PREVRANDAO = 1
# (B-2026-12-15-16) EVM 규칙 고정. anvil 은 --hardfork 가 없으면 블록 시각으로 규칙을 고른다(anvil 1.9.0 실측, chain id 1·56 같음):
# 벽시계(2026) 시각이면 Osaka 라 예전 실행은 모두 Osaka 규칙이었다. 기준 블록 시각을 1700000000(2023-11)으로 고정하면 Cancun 이전
# 규칙이 되어 solc 0.8.38(forge 기본 evmVersion osaka) 코드의 MCOPY 가 invalid opcode 가 된다(ERC721VaultFactory.mint 의
# new TokenVault, 첫 스모크). 그래서 규칙을 시각과 떼어 osaka 로 명시한다 — 하네스 빌드의 evmVersion 이자 예전 실행이 실제로 받은 규칙이다.
EVM_HARDFORK = "osaka"
"""),
("""    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True,
                 genesis_timestamp=BASE_BLOCK_TIMESTAMP - GENESIS_GAP) as anvil:
""",
"""    with C.Anvil(chain_id=chain, manual_mining=True, no_code_size_limit=True,
                 genesis_timestamp=BASE_BLOCK_TIMESTAMP - GENESIS_GAP, hardfork=EVM_HARDFORK) as anvil:
"""),
("""                           "base_block_timestamp": BASE_BLOCK_TIMESTAMP, "genesis_timestamp": BASE_BLOCK_TIMESTAMP - GENESIS_GAP}
""",
"""                           "base_block_timestamp": BASE_BLOCK_TIMESTAMP, "genesis_timestamp": BASE_BLOCK_TIMESTAMP - GENESIS_GAP,
                           "hardfork": EVM_HARDFORK}
"""),
],
}
new_texts = {}
for fn, edits in EDITS.items():
    p = H / fn
    t = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in t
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
