"""(B-2026-12-15-18) W2 anvil 의 EVM 규칙 점검.
- 정적(엔진·anvil 없음): inject_v2.W2_HARDFORK == case_v2.EVM_HARDFORK, w2() 소스가 hardfork=W2_HARDFORK 로 anvil 을 띄우는지.
- --probe(anvil 하나, 검증 세션 신호 뒤에만): w2() 와 같은 anvil 옵션·cast call 로 --block.time 1700000000 에서 CLZ(Osaka)·MCOPY(Cancun) 실행,
  그리고 anvil 이 받은 명령줄에 --hardfork osaka 가 있는지.
사용: python check_w2_hardfork.py <harness 폴더> [--probe]"""
import inspect, sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C, inject_v2 as I, case_v2 as V
ok = True
def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name, info, flush=True)
check("W2_HARDFORK == case_v2.EVM_HARDFORK", I.W2_HARDFORK == V.EVM_HARDFORK, (I.W2_HARDFORK, V.EVM_HARDFORK))
src = inspect.getsource(I.w2)
check("w2() 가 hardfork=W2_HARDFORK 로 anvil 을 띄움", "hardfork=W2_HARDFORK" in src)
if "--probe" in sys.argv:
    an = C.Anvil(chain_id=1, no_code_size_limit=True, hardfork=I.W2_HARDFORK)
    an.extra += ["--gas-limit", "30000000", "--block-base-fee-per-gas", "0"]
    check("anvil 명령줄에 --hardfork osaka", an.extra[an.extra.index("--hardfork") + 1] == "osaka", an.extra)
    T = "0x" + "00" * 19 + "c1"
    with an:
        for k, code in {"CLZ": "0x60011e60005260206000f3", "MCOPY": "0x6000600060005e60206000f3"}.items():
            C.rpc(an.url, "anvil_setCode", [T, code])
            rc, out, _ = C.run([C.CAST, "call", T, "0x", "--gas-price", "0", "--rpc-url", an.url,
                                "--block.time", "1700000000", "--block.number", "1"])
            check(f"W2 {k} --block.time 1700000000 실행", rc == 0, out.strip()[-120:])
print("ALL PASS" if ok else "SOME FAIL")
