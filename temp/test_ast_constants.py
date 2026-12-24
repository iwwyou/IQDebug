# -*- coding: utf-8 -*-
"""(2026-12-10) 입력 생성기 constant 값 = solc AST 초기식(evaluation/Dataset/ast_conds.contract_constants) · mapping(string ⇒ …) 키 slot
(storage_paths._key_word) — DECISIONS 27-15 경계(값의 근거에 IQDebug 엔진을 쓰지 않는다).

값은 forge 로 같은 상수를 반환하게 한 결과와 같은 형식(정수 십진·주소 정수·bytesN hex·문자열 JSON)으로 대조한다(기대값은 손 계산·Solidity 규칙).
string 키 slot 은 `cast index string <키> <slot>`(있으면)과 대조.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_ast_constants.py
"""
import os
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
from Utils.Keccak import keccak256  # noqa: E402

SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Base {
    uint256 constant BASE_ONLY = 7;
}
contract C is Base {
    uint256 constant A = 1000;
    uint256 constant B = A * 3 + 5;
    uint8 constant SMALL = uint8(300 - 45);
    uint256 constant E18 = 1 ether;
    uint256 constant MAXU = type(uint256).max;
    int256 constant NEG = -5;
    address constant DEAD = 0x000000000000000000000000000000000000dEaD;
    address constant FROM_INT = address(0x1234);
    bytes32 constant ROLE = keccak256("MINTER_ROLE");
    bytes32 constant PACKED = keccak256(abi.encodePacked("a", "bc"));
    bytes4 constant SEL = bytes4(keccak256("transfer(address,uint256)"));
    bytes32 constant HEXV = 0x00000000000000000000000000000000000000000000000000000000000000ff;
    string constant NAME = "whitelist";
    bool constant FLAG = true;
    uint256 constant DOUBLE = 1e36;
    bytes32 constant LONGHEX = 0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103;
    uint256 constant MASK = 0x5555555555555555555555555555555555555555555555555555555555555555;
    uint256 constant HALF = 1.5 ether;
    uint256 constant BIG = 2 ** 255 + 1;
    bytes32 constant EIP1967 = bytes32(uint256(keccak256("eip1967.proxy.admin")) - 1);
    address immutable DEAD_IMM = 0x000000000000000000000000000000000000dEaD;
    uint256 immutable NO_INIT;
    constructor() {
        NO_INIT = 9;
    }
    mapping(string => uint256) roles;
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


if __name__ == "__main__":
    u = SP.compile_unit({"T.sol": SRC}, SOLC)
    assert u.out is not None and u.err is None, u.err
    ast = AC.Ast(u.out, {"T.sol": SRC.encode()})
    c = AC.contract_constants(ast, ast.contracts["C"][0])
    print("[constant 값 — solc AST]")
    exp = {"A": 1000, "B": 3005, "SMALL": 255, "E18": 10 ** 18, "MAXU": 2 ** 256 - 1, "NEG": -5,
           "DEAD": 0xdead, "FROM_INT": 0x1234, "ROLE": "0x" + keccak256(b"MINTER_ROLE").hex(),
           "PACKED": "0x" + keccak256(b"abc").hex(), "SEL": "0xa9059cbb", "HEXV": "0x" + "00" * 31 + "ff",
           "NAME": '"whitelist"', "BASE_ONLY": 7, "FLAG": "true", "DOUBLE": 10 ** 36,
           "LONGHEX": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103", "MASK": int("55" * 32, 16),
           "HALF": 15 * 10 ** 17, "BIG": 2 ** 255 + 1,
           "EIP1967": "0x%064x" % (int.from_bytes(keccak256(b"eip1967.proxy.admin"), "big") - 1), "DEAD_IMM": 0xdead}
    for k, v in exp.items():
        check("%s = %s" % (k, v), c.get(k) == v, c.get(k))
    # 0.8.21 부터 선언에서 값을 받은 immutable 도 생성자에서 다시 대입할 수 있다 — 그 경우 값은 코드만으로 정해지지 않는다
    src2 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.21;
contract D {
    uint256 constant Y = 7;
    uint256 immutable X = 5;
    constructor() {
        X = 6;
    }
}
"""
    u2 = SP.compile_unit({"D.sol": src2}, SP.SOLC_DIR / "solc-0.8.38.exe")
    assert u2.out is not None and u2.err is None, u2.err
    a2 = AC.Ast(u2.out, {"D.sol": src2.encode()})
    cs2 = AC.contract_constants(a2, a2.contracts["D"][0])   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다(상수 Y 로 모음이 채워졌음을 본다)
    check("생성자에서 다시 대입하는 immutable 은 값이 없다(0.8.21+)", "X" not in cs2 and cs2.get("Y") == 7, cs2)
    check("선언 값 없는 immutable 은 값이 없다", "NO_INIT" not in c, c.get("NO_INIT"))

    print("[mapping(string ⇒ …) 키 slot]")
    layout, err = u.layout("C") if hasattr(u, "layout") else (None, "no layout")
    assert layout is not None, err
    got = SP.resolve(layout, 'roles["whitelist"]', {})
    base = next(e for e in layout["storage"] if e["label"] == "roles")["slot"]
    want = "0x" + keccak256(b"whitelist" + int(base).to_bytes(32, "big")).hex()
    check("roles[\"whitelist\"] = keccak(\"whitelist\" ‖ pad32(slot))", got["slot"] == want, (got, want))
    cast = pathlib.Path(ROOT) / "evaluation" / "baselines" / "forge" / "bin" / "cast.exe"
    if cast.exists():
        ref = subprocess.run([str(cast), "index", "string", "whitelist", str(base)], capture_output=True, text=True).stdout.strip()
        check("cast index string 과 같다", ref.lower() == got["slot"].lower(), (ref, got["slot"]))
    else:
        print("  (cast 없음 — 대조 건너뜀)")
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
