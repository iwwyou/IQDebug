"""immutable 읽기 판정 합성 시험(B-2026-12-13-103, VERIFY_B-2026-12-13-102 회신 2 "판정 사본을 합성 1 건으로 시험") — 측정 도구.

하네스와 같은 경로로 한다: exec_record.build_dir(forge) → case_v2.deploy_runtime(생성자 건너뛰기, setCode·nonce 1) →
exec_record.trace_call(투영 추적기) → exec_record.analyze_trace(_target_push32_pcs) → case_v2.unprovided_immutables.
합성 계약:
  T  immutable a(읽음)·c(안 읽음)·o(다른 계약 주소, 읽음). f() 는 a 와 B(o).g() 를 더한다.
  B  immutable b(읽음) — 다른 주소의 PUSH32 가 T 의 판정에 섞이지 않는지 본다.
기대: T 의 unprovided = a(read) · c(unread) · o(read). B 의 immutable 자리 pc 가 T 의 판정 집합에 따로 들어가지 않는다
(T 코드의 같은 pc 에 PUSH32 가 없으면). B 는 setCode 로 놓고 b 자리에 7 을 패치한다.
사용: .venv/Scripts/python.exe -u evaluation/baselines/harness/imm_probe.py > evaluation/baselines/harness/results/exec/imm_probe.log
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402
import case_v2 as V         # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
contract B {
    uint256 public immutable b;
    constructor() { b = 7; }
    function g() external view returns (uint256) { return b; }
}
contract T {
    uint256 public immutable a;
    uint256 public immutable c;
    address public immutable o;
    constructor(uint256 a_, uint256 c_, address o_) { a = a_; c = c_; o = o_; }
    function f() external view returns (uint256) { return a + B(o).g(); }
}
"""


def main():
    td = tempfile.mkdtemp(prefix="imm_probe_")
    os.makedirs(os.path.join(td, "src"))
    with open(os.path.join(td, "src", "Imm.sol"), "w", encoding="utf-8") as f:
        f.write(SRC)
    with open(os.path.join(td, "foundry.toml"), "w", encoding="utf-8") as f:
        f.write(f'[profile.default]\nsrc = "src"\nout = "out"\nlibs = []\nsolc = "{C.solc_path("0.8.38")}"\n'
                'optimizer = false\nbytecode_hash = "none"\nast = true\nbuild_info = true\n')
    b = X.build_dir(td)
    assert b["ok"], b
    idx = X.AstIndex(b)
    cmap = X.CodeMap(b)
    kT = next(k for k, a in b["arts"].items() if a["name"] == "T")
    kB = next(k for k, a in b["arts"].items() if a["name"] == "B")
    res = {}
    with C.Anvil(manual_mining=True) as anvil:
        tB, _, _ = V.deploy_runtime(anvil, b, kB)
        immB = V.immutable_refs(b, idx, kB)
        code = bytearray.fromhex(C.rpc(anvil.url, "eth_getCode", [tB, "latest"])[2:])
        for ref in immB["b"][0]["refs"]:
            code[ref["start"]:ref["start"] + 32] = (7).to_bytes(32, "big")
        C.rpc(anvil.url, "anvil_setCode", [tB, "0x" + code.hex()])
        # T 는 다른 주소에 놓는다 — deploy_runtime 은 배포 계정의 다음 CREATE 주소를 쓰므로 nonce 를 하나 올린다
        acct = C.rpc(anvil.url, "eth_accounts", [])[V.DEPLOYER_IDX]
        X.send_and_mine(anvil, {"from": acct, "to": acct, "value": "0x0"})
        tT, _, _ = V.deploy_runtime(anvil, b, kT)
        immT = V.immutable_refs(b, idx, kT)
        # o 만 케이스가 준 것처럼 패치(= B 주소) — a·c 는 주지 않는다(0)
        code = bytearray.fromhex(C.rpc(anvil.url, "eth_getCode", [tT, "latest"])[2:])
        for ref in immT["o"][0]["refs"]:
            code[ref["start"]:ref["start"] + 32] = int(tB, 16).to_bytes(32, "big")
        C.rpc(anvil.url, "anvil_setCode", [tT, "0x" + code.hex()])
        done = [{"name": "o", "declared_in": "T"}]
        fsel = C.run([C.CAST, "sig", "f()"])[1].strip().splitlines()[-1]
        tx = {"from": C.rpc(anvil.url, "eth_accounts", [])[0], "to": tT, "data": fsel, "gas": hex(3_000_000)}
        tr = X.trace_call(anvil, tx)
        fd = idx.by_id.get(next(n["id"] for n in idx.by_id.values() if n.get("nodeType") == "FunctionDefinition"
                                and n.get("name") == "f"))
        r = X.analyze_trace(tr, b, idx, cmap, anvil, tT, set(), fd)
        pcs = r["_target_push32_pcs"]
        un = V.unprovided_immutables(immT, done, pcs)
        b_pcs = [x["start"] - 1 for x in immB["b"][0]["refs"]]
        t_push32_any = set(pcs)
        res = {"T": tT, "B": tB, "exit": r["exit"], "return": tr.get("returnValue"),
               "unprovided": un, "target_push32_pcs": pcs,
               "B_imm_pcs": b_pcs, "B_pcs_in_target_set": [p for p in b_pcs if p in t_push32_any],
               "expect": {"a": True, "c": False}}
    ok = {u["name"]: u["read"] for u in un} == {"a": True, "c": False}
    res["pass"] = ok
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
