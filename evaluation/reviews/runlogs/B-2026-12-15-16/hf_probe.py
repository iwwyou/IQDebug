import sys; sys.path.insert(0, sys.argv[1]); import common as C
CODES = {"CLZ(osaka)": "0x60011e60005260206000f3", "MCOPY(cancun)": "0x6000600060005e00"}
for label, extra, cid in (("기본·벽시계·chain 1", [], 1), ("기본·genesis 1699913600·chain 1", ["--timestamp", "1699913600"], 1),
                          ("기본·벽시계·chain 56", [], 56), ("osaka·genesis 1699913600·chain 1", ["--timestamp", "1699913600", "--hardfork", "osaka"], 1)):
    a = C.Anvil(chain_id=cid, manual_mining=True); a.extra += extra
    with a as an:
        C.rpc(an.url, "evm_mine", [])
        res = {}
        for k, code in CODES.items():
            C.rpc(an.url, "anvil_setCode", ["0x" + "00"*19 + "c1", code])
            r = C.rpc(an.url, "debug_traceCall", [{"to": "0x" + "00"*19 + "c1", "data": "0x", "gas": hex(100000), "gasPrice": "0x0"}, "latest", {"tracer": "callTracer"}])
            res[k] = r.get("error") or "ok"
        print(label, res, flush=True)
