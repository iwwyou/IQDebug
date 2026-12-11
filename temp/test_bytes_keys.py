# -*- coding: utf-8 -*-
"""(2026-12-10) bytesN 키 mapping 의 구체 키 정규형 — KNOWN_ISSUES I34, evaluation/KEY_REWRITE_DESIGN.md §3.

예전엔 리터럴 키(`m[0x22…]`, 디버그 입력 `bval[0x22…]`)가 10진 정수 문자열 키가 되고, bytes32 값으로 찾는 키는
`BytesSet({0x22…}, size=32)` 라 같은 칸이 다른 칸이 됐다(구체 키 입력이 무시돼 ⊤). `Storage._coerce_key` 가 bytesN 키에
정수를 그 크기의 BytesSet 으로 맞추고, `_key_point` 가 BytesSet 키 문자열을 alias 판정 값으로 읽는다.
기대값은 Solidity 의미(같은 bytes32 값이면 같은 칸)다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_bytes_keys.py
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

K = "0x22" + "00" * 31
O = "0x33" + "00" * 31
SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    bytes32 constant K = %s;
    mapping(bytes32 => bytes32) admin;
    mapping(bytes32 => mapping(address => bool)) members;
    mapping(bytes32 => uint256) bval;
    mapping(bytes4 => uint256) sel;
    mapping(bytes32 => uint256) m;
    uint256 public z;
    function getAdmin(bytes32 r) public view returns (bytes32) {
        return admin[r];
    }
    function grantCall(bytes32 r) public {
        require(members[getAdmin(r)][msg.sender]);
        z = 7;
    }
    function viaLocal(bytes32 r) public {
        bytes32 a = admin[r];
        require(bval[a] <= 5);
        z = 7;
    }
    function small(bytes4 s) public {
        require(sel[s] <= 5);
        z = 7;
    }
    function aliasConst(bytes32 r) public {
        m[r] = 5;
        require(m[K] == 7);
        z = 1;
    }
    function aliasLit(bytes32 r) public {
        m[%s] = 5;
        require(m[r] == 7);
        z = 1;
    }
}
""" % (K, K)

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(func, ptype, iq):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        s.set_target_param_types([ptype])
        st = s.structure(contract="X", func=func)
        keys = [x.key for x in st.debug_slots]
        ev = s.evaluate(iq, contract="X", func=func)
    errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return keys, MC._exit_kind(ev.cfg), errs


b = lambda h: {"t": "bytes", "hex": h}
iv = lambda a: {"t": "interval", "lo": str(a), "hi": str(a)}
SENDER = {"t": "address", "id": 101}
REACH = ("normal_exit_reached", "normal_exit_may_reach")

if __name__ == "__main__":
    print("[bytes32 구체 키 입력이 실행에 쓰인다]")
    base = {"r": b("0x11" + "00" * 31), "admin[r]": b(K), "msg.sender": SENDER}
    for v, want in (("false", ("normal_exit_unreachable",)), ("true", REACH)):
        _k, ex, errs = run("grantCall", "bytes32", {**base, "members[%s][address(101)]" % K: {"t": "bool", "v": v}})
        check("키 안 함수 호출: members[admin 값][sender]=%s → %s" % (v, ex), ex in want and not errs, (ex, errs))
    base2 = {"r": b("0x11" + "00" * 31), "admin[r]": b(K)}
    for v, want in ((3, REACH), (9, ("normal_exit_unreachable",))):
        _k, ex, errs = run("viaLocal", "bytes32", {**base2, "bval[%s]" % K: iv(v)})
        check("지역변수 키: bval[admin 값]=%d → %s" % (v, ex), ex in want, (ex, errs))
    # bytes4 — 작은 크기·작은 값(str(BytesSet) 이 10진으로 적는 범위)
    for v, want in ((3, REACH), (9, ("normal_exit_unreachable",))):
        _k, ex, errs = run("small", "bytes4", {"s": b("0x00000005"), "sel[0x00000005]": iv(v)})
        check("bytes4 작은 값 키: sel[0x00000005]=%d → %s" % (v, ex), ex in want, (ex, errs))

    print("[상수·리터럴 키와 값 키가 같은 칸이다(r = K)]")
    for fn in ("aliasConst", "aliasLit"):
        _k, ex, errs = run(fn, "bytes32", {"r": b(K)})
        check("%s: r = K 이면 5 를 쓴 칸을 읽는다 → require(== 7) 실패 → %s" % (fn, ex), ex == "normal_exit_unreachable", (ex, errs))
        keys, _ex, _e = run(fn, "bytes32", {"r": b(O)})
        mk = [k for k in keys if k.startswith("m[") and "r" not in k]
        iq = {"r": b(O), **{k: iv(7) for k in mk}}
        _k, ex, errs = run(fn, "bytes32", iq)
        check("%s: r ≠ K 이고 m[K] 입력 7 이면 통과 가능 → %s" % (fn, ex), ex in REACH, (ex, errs, mk))
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
