"""(B-2026-12-15-17) W2(inject_v2.w2)와 같은 anvil 설정·cast call 방식에서 CLZ(Osaka)·MCOPY(Cancun) 가 유효한지, --block.time 에 따라 보인다.
사용: python tool_hf_w2.py <harness 폴더>"""
import sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C
CODES = {"CLZ": "0x60011e60005260206000f3", "MCOPY": "0x6000600060005e60206000f3"}
T = "0x" + "00" * 19 + "c1"
for hf in (None, "osaka"):
    an = C.Anvil(chain_id=1, no_code_size_limit=True, hardfork=hf)
    an.extra += ["--gas-limit", "30000000", "--block-base-fee-per-gas", "0"]
    with an:
        for k, code in CODES.items():
            C.rpc(an.url, "anvil_setCode", [T, code])
            for bt in (None, 1700000000, 1797280000):
                flags = ["--block.time", str(bt), "--block.number", "1"] if bt else []
                rc, out, _ = C.run([C.CAST, "call", T, "0x", "--gas-price", "0", "--rpc-url", an.url, *flags])
                res = "ok" if rc == 0 else ("invalid opcode" if "invalid" in out.lower() or "opcode" in out.lower() else out.strip()[-120:])
                print(f"hardfork {hf}: {k} --block.time {bt} → {res}", flush=True)
