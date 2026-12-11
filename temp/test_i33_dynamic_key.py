# -*- coding: utf-8 -*-
"""(2026-12-10) I33 조사 — 옮길 수 없는 키(callee `_burn` 의 `address owner = ownerOf(t); _balances[owner]`)에 사용자가 리터럴 키 칸(`_balances[address(N)]`)을
더하면, 실행 중 owner 값이 N 일 때 그 값이 쓰이는가. 전체 칸이 있을 때(키 칸 없음)와 없을 때(구체 키 칸 있음) 모두.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_i33_dynamic_key.py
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

BASE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    mapping(address => uint256) _balances;
    mapping(uint256 => address) _owners;
    function ownerOf(uint256 t) public view returns (address) {
        address o = _owners[t];
        require(o != address(0));
        return o;
    }
    function _burn(uint256 t) internal {
        address owner = ownerOf(t);
%s        _balances[owner] -= 1;
    }
    function burn(uint256 t) public {
        _burn(t);
    }
}
"""
SRC_PLAIN = BASE % ""
SRC_KEYED = BASE % "        uint256 z = _balances[address(0)];\n"

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(src, bal=None, owner_id=1001):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="X", func="burn")
        s.set_target_param_types(["uint256"])
        st = s.structure(contract="X", func="burn")
        keys = [x.key for x in st.debug_slots]
        iq = {"t": {"t": "interval", "lo": "1", "hi": "1"},
              "_owners[t]": {"t": "address", "id": owner_id}}
        if "_balances[address(0)]" in keys:
            iq["_balances[address(0)]"] = {"t": "interval", "lo": "0", "hi": "0"}
        matched = None
        if bal is not None:
            k = "_balances[address(%d)]" % owner_id
            matched = s.match_slot(k) if hasattr(s, "match_slot") else None
            iq[k] = {"t": "interval", "lo": str(bal), "hi": str(bal)}
        ev = s.evaluate(iq, contract="X", func="burn")
    errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return keys, matched, MC._exit_kind(ev.cfg), errs


if __name__ == "__main__":
    for tag, src in (("키 칸 없음(전체 칸 있음)", SRC_PLAIN), ("구체 키 칸 있음(I33 — 전체 칸 없음)", SRC_KEYED)):
        print("[%s]" % tag)
        keys, _m, ex, errs = run(src)
        print("    칸:", keys)
        print("    키 입력 없음 →", ex, errs)
        for bal in (0, 5):
            _k, m, ex, errs = run(src, bal=bal)
            print("    _balances[address(1001)]=%d → match=%s exit=%s errs=%s" % (bal, getattr(m, "key", m), ex, errs))
            want = "normal_exit_unreachable" if bal == 0 else ("normal_exit_reached", "normal_exit_may_reach")
            check("%s: _balances[address(1001)]=%d 이 owner(=1001) 접근에 쓰인다" % (tag, bal),
                  (ex == want if bal == 0 else ex in want) and not errs, (ex, errs))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
