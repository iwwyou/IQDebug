"""(B-2026-12-15-17) W1(inject_v2.w1)와 같은 foundry.toml 꼴(evm_version 없음, solc 0.8.38)로 forge test 를 돌려,
vm.warp(1700000000) 뒤 CLZ(Osaka)·MCOPY(Cancun) 코드가 실행되는지 본다. 작업 폴더는 인자로 받는다(산출물이 크므로 runlogs 밖).
사용: python tool_hf_w1.py <harness 폴더> <작업 폴더>"""
import os, sys
sys.path.insert(0, sys.argv[1])
sys.dont_write_bytecode = True
import common as C
d = sys.argv[2]
os.makedirs(os.path.join(d, "src"), exist_ok=True)
os.makedirs(os.path.join(d, "test"), exist_ok=True)
toml = ("[profile.default]\nsrc = \"src\"\ntest = \"test\"\nout = \"out\"\nlibs = []\n"
        f"solc = \"{C.solc_path('0.8.38')}\"\noptimizer = false\nbytecode_hash = \"none\"\n"
        f"auto_detect_remappings = false\nremappings = [\"forge-std/={C.posix(C.FORGE_STD)}/\"]\n"
        f"allow_paths = [\"{C.posix(os.path.dirname(C.FORGE_STD))}\"]\n"
        "gas_limit = 9223372036854775807\nblock_gas_limit = 30000000\ndisable_block_gas_limit = true\n"
        "\n[lint]\nlint_on_build = false\n")
open(os.path.join(d, "foundry.toml"), "w", encoding="utf-8").write(toml)
test = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
import "forge-std/Test.sol";
contract HfTest is Test {
    function _run(bytes memory code, string memory name) internal {
        address t = address(0xc1);
        vm.etch(t, code);
        (bool ok,) = t.call{gas: 100000}("");
        console.log(name, ok);
    }
    function test_hf() public {
        vm.chainId(1);
        vm.warp(1700000000);
        vm.prevrandao(bytes32(uint256(1)));
        _run(hex"60011e60005260206000f3", "CLZ warp1700000000");
        _run(hex"6000600060005e60206000f3", "MCOPY warp1700000000");
    }
}
"""
open(os.path.join(d, "test", "Hf.t.sol"), "w", encoding="utf-8").write(test)
rc, out, sec = C.run([C.FORGE, "test", "--offline", "--match-test", "test_hf", "-vv"], cwd=d, timeout=600)
print("rc", rc)
print("\n".join(l for l in out.splitlines() if "warp" in l or "PASS" in l or "FAIL" in l or "evm" in l.lower() or "Error" in l))
rc2, out2, _ = C.run([C.FORGE, "config", "--json"], cwd=d, timeout=120)
import json
try:
    cfg = json.loads(out2[out2.index("{"):])
    print("forge config evm_version:", cfg.get("evm_version"))
except Exception as e:
    print("config parse failed", out2[-200:])
