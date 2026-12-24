# -*- coding: utf-8 -*-
"""if 갈래 revert 판정 — 반드시(`*_reverts`) vs 할 수도(`*_may_revert`) (2026-12-05, DECISIONS B-27-7).

입력 생성기는 "revert 갈래" 를 피하는 값을 고른다. 예전엔 갈래 안 어떤 길이라도 revert 면 revert 갈래로 봐서
`if (x > 0) { if (y == 0) revert(); z = 1; }` 의 바깥 참 갈래 전체를 피했다(본문을 건너뛰는 입력).
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_branch_revert.py
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    uint256 z;
    function f(uint256 x, uint256 y, uint256 w) public {
        if (x > 0) {
            if (y == 0) {
                revert();
            }
            z = 1;
        }
        if (w == 7) {
            revert();
        }
        if (y > 5) {
            z = 2;
        } else {
            revert();
        }
    }
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def main():
    # (v23 사본, 검증 요청 2026-12-23) 갈래 판정을 엔진 entry_conditions(`*_reverts`·`*_may_revert`) 대신 생성기 AST 쪽(ast_conds._if_branch·
    #   _always_revert — 27-57 (가), 정본 생성기가 쓰는 판정)으로 본다. 엔진 조건 수집은 27-15 에 따라 지울 대상(27-13).
    #   뺀 단언: "x > 0: 참 갈래는 revert 할 수도" — AST 판정에는 "할 수도" 가 없다(반드시만 본다). "할 수도" 는 옛 d1-b 비교 실행
    #   (make_cases BRANCH_REVERT=may)에만 쓰였다.
    import storage_paths as SP
    import ast_conds as AC
    u = SP.compile_unit({"T.sol": SRC}, SP.SOLC_DIR / "solc-0.8.9.exe")
    ast = AC.Ast(u.out, {"T.sol": SRC.encode()})
    src = SRC.encode()
    by = {}
    for n in ast.nodes.values():
        if n.get("nodeType") == "IfStatement":
            s0, l0, _ = (int(x) for x in n["condition"]["src"].split(":"))
            by[src[s0:s0 + l0].decode()] = n
    a, b, d = by.get("x > 0"), by.get("w == 7"), by.get("y > 5")
    check("조건 수집(AST if 셋)", a is not None and b is not None and d is not None, sorted(by))
    if a is not None:
        check("x > 0: 참 갈래가 반드시 revert 는 아니다(plain — 안쪽 if 만 revert)", AC._if_branch(a) == "plain", AC._if_branch(a))
        check("x > 0: 거짓 갈래는 없다(revert 아님)", a.get("falseBody") is None, a.get("falseBody"))
    if b is not None:
        check("w == 7: 참 갈래는 반드시 revert", AC._if_branch(b) == "revert", AC._if_branch(b))
        check("w == 7: 거짓 갈래는 없다(revert 아님)", b.get("falseBody") is None, b.get("falseBody"))
    if d is not None:
        check("y > 5: else 갈래는 반드시 revert", AC._always_revert(d.get("falseBody")), d.get("falseBody"))
        check("y > 5: 참 갈래는 revert 아님", AC._if_branch(d) == "plain" and not AC._always_revert(d.get("trueBody")), AC._if_branch(d))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
