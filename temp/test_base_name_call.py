# -*- coding: utf-8 -*-
"""(2026-12-07) 기반 이름 내부 호출 `B.f()` 의 callee 가 읽는 칸도 입력 칸이 된다 — engine_api._derive_debug_slots.candidates.

OZ ERC721Enumerable `require(index < ERC721.balanceOf(owner))` 에서 `_balances[owner]` 칸이 빠졌다(입력 생성기 2 판 AST 완전성 검사).
해석기는 본문을 따라가므로(Evaluation 0-1b) 칸이 있으면 그 값이 쓰여야 한다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_base_name_call.py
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
import make_cases as MC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract A {
    mapping(address => uint256) _balances;
    function balanceOf(address owner) public view virtual returns (uint256) {
        require(owner != address(0), "zero");
        return _balances[owner];
    }
}
contract B is A {
    uint256 bonus;
    function balanceOf(address owner) public view virtual override returns (uint256) {
        return A.balanceOf(owner) + bonus;
    }
}
contract E is B {
    mapping(address => mapping(uint256 => uint256)) _owned;
    function viaBase(address owner, uint256 index) public view returns (uint256) {
        require(index < A.balanceOf(owner), "oob");
        return _owned[owner][index];
    }
    function viaMid(address owner, uint256 index) public view returns (uint256) {
        require(index < B.balanceOf(owner), "oob");
        return _owned[owner][index];
    }
    function viaPlain(address owner, uint256 index) public view returns (uint256) {
        require(index < balanceOf(owner), "oob");
        return _owned[owner][index];
    }
}
contract Other {
    function balanceOf(address) public pure returns (uint256) {
        return 7;
    }
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(fn, bal=None):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="E", func=fn)
        s.set_target_param_types(["address", "uint256"])
        st = s.structure(contract="E", func=fn)
        iq = {"owner": {"t": "address", "id": 65537}, "index": {"t": "interval", "lo": "3", "hi": "3"},
              "bonus": {"t": "interval", "lo": "0", "hi": "0"}}
        if bal is not None:
            iq["_balances[owner]"] = {"t": "interval", "lo": str(bal), "hi": str(bal)}
        keys = [x.key for x in st.debug_slots]
        iq = {k: v for k, v in iq.items() if k in keys}
        ev = s.evaluate(iq, contract="E", func=fn)
    return keys, MC._exit_kind(ev.cfg), [str(d.message)[:120] for d in (ev.diagnostics or [])
                                          if getattr(d, "severity", "error") == "error"]


if __name__ == "__main__":
    print("[기반 이름 호출 B.f() — 슬롯 도출]")
    for fn in ("viaBase", "viaPlain"):
        keys, _e, _d = run(fn)
        check("%s: callee 가 읽는 _balances[owner] 가 칸" % fn, "_balances[owner]" in keys, keys)
    keys, _e, _d = run("viaMid")
    check("viaMid: B.balanceOf → B 구현(A.balanceOf 를 거쳐 _balances·bonus)", "_balances[owner]" in keys and "bonus" in keys, keys)
    _k, ex, errs = run("viaBase", bal=2)
    check("viaBase: _balances[owner]=2, index=3 → 정상 출구 불가(값이 실제로 쓰인다)", ex == "normal_exit_unreachable" and not errs, (ex, errs))
    _k, ex, errs = run("viaBase", bal=10)
    check("viaBase: _balances[owner]=10 → 정상 출구", ex in ("normal_exit_reached", "normal_exit_may_reach") and not errs, (ex, errs))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
