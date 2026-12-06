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
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="C", func="f")
        s.structure(contract="C", func="f")
    conds = s.entry_conditions()
    by = {}
    for c in conds:
        if c.get("kind") in ("if", "else if", "else_if"):
            by.setdefault(c.get("text", "").strip(), c)

    def get(sub):
        return next((c for t, c in by.items() if sub in t), None)

    a, b, d = get("x > 0"), get("w == 7"), get("y > 5")
    check("조건 수집", a is not None and b is not None and d is not None, sorted(by))
    if a is not None:
        check("x > 0: 참 갈래는 revert 할 수도(안쪽 if)", a.get("true_may_revert") is True, a)
        check("x > 0: 참 갈래가 반드시 revert 는 아니다", a.get("true_reverts") is False, a)
        check("x > 0: 거짓 갈래는 revert 아님", a.get("false_reverts") is False and a.get("false_may_revert") is False, a)
    if b is not None:
        check("w == 7: 참 갈래는 반드시 revert", b.get("true_reverts") is True and b.get("true_may_revert") is True, b)
        check("w == 7: 거짓 갈래는 revert 아님", b.get("false_reverts") is False, b)
    if d is not None:
        check("y > 5: else 갈래는 반드시 revert", d.get("false_reverts") is True, d)
        check("y > 5: 참 갈래는 revert 아님", d.get("true_reverts") is False and d.get("true_may_revert") is False, d)
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
