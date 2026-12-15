"""(B-2026-12-15-16) 하네스와 같은 anvil 설정(genesis = BASE − GAP, 기준 블록 BASE, hardfork EVM_HARDFORK)에서
Osaka(CLZ 0x1e)·Cancun(MCOPY 0x5e) 명령이 유효한지, 그리고 hardfork 를 빼면 무효인지(대조) 본다.
사용: python check_hardfork.py <harness 폴더>"""
import sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C, case_v2 as V
CODES = {"CLZ": "0x60011e60005260206000f3", "MCOPY": "0x6000600060005e00"}
ok = True
for label, hf, want in (("hardfork " + V.EVM_HARDFORK, V.EVM_HARDFORK, "ok"), ("hardfork 없음(대조)", None, "invalid opcode")):
    with C.Anvil(chain_id=1, manual_mining=True, no_code_size_limit=True,
                 genesis_timestamp=V.BASE_BLOCK_TIMESTAMP - V.GENESIS_GAP, hardfork=hf) as an:
        V.pin_next_block_time(an, V.BASE_BLOCK_TIMESTAMP)
        C.rpc(an.url, "evm_mine", [])
        for k, code in CODES.items():
            C.rpc(an.url, "anvil_setCode", ["0x" + "00" * 19 + "c1", code])
            r = C.rpc(an.url, "debug_traceCall", [{"to": "0x" + "00" * 19 + "c1", "data": "0x", "gas": hex(100000), "gasPrice": "0x0"},
                                                  "latest", {"tracer": "callTracer", "blockOverrides": {"random": "0x" + "0" * 63 + "1"}}])
            got = r.get("error") or "ok"
            ok &= got == want
            print(("PASS " if got == want else "FAIL ") + f"{label}: {k} → {got}", flush=True)
print("ALL PASS" if ok else "SOME FAIL")
