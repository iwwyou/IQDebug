# -*- coding: utf-8 -*-
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity
SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    struct P {
        uint256 a;
        address b;
        uint256[] arr;
    }
    uint256[] values;
    P[] ps;
    mapping(address => uint256[]) lists;
    uint256[3] fixedv;
    uint256[][] nested;
    uint256 count;
    function a4(uint256 k, uint256 v) external {
        _set(k, v);
    }
    function _set(uint256 k, uint256 v) internal {
        uint256 j = k;
        j += 1;
        values[j] = v;
    }
    function two(uint256 i) external view returns (uint256) {
        uint256 j = i + 1;
        return values[i] + values[j];
    }
    function lit() external view returns (uint256) {
        return values[5];
    }
    function st(uint256 i) external view returns (uint256) {
        return ps[i].a;
    }
    function stArr(uint256 i, uint256 k) external view returns (uint256) {
        return ps[i].arr[k];
    }
    function ml(uint256 i) external view returns (uint256) {
        return lists[msg.sender][i];
    }
    function fx(uint256 i) external view returns (uint256) {
        return fixedv[i];
    }
    function ne(uint256 i, uint256 k) external view returns (uint256) {
        return nested[i][k];
    }
    function lp() external view returns (uint256 s) {
        for (uint256 i = 0; i < values.length; i++) {
            s += values[i];
        }
    }
    function stale() external {
        count++;
        values[count] = 1;
    }
}
"""
def show(func):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        st = s.structure(contract="X", func=func)
    print("[%s]" % func)
    for x in st.debug_slots:
        print("   %-8s %-26s vk=%-8s req=%s cont=%s/%s ae=%s loop=%s" % (x.kind, x.key, x.valueKind, x.requiresIndex,
              x.container, x.containerKind, x.arrayElements, bool(x.loopIndex)))
for f in sys.argv[1:] or ["a4","two","lit","st","stArr","ml","fx","ne","lp","stale"]:
    show(f)
