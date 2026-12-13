# -*- coding: utf-8 -*-
"""(2026-12-12 사용자 결정, DECISIONS 27-41·27-42 — LOG_impl I-61) Yul 정적 판정과 Yul 전역값 칸.

1. 한 곳에서 정한 판정(engine_api.yul_builtin_kind)이 해석기(YulEvaluator.builtin)의 실제 결과와 모든 Yul builtin 이름에서 같다 —
   어긋나면 이 회귀가 실패한다(27-41 조건).
2. footprint 정적 수집(EngineSession.yul_static): 닿지 않는 callee 의 mload(state_op)·`.slot`(pointer)·`if`(control)도 잡고,
   산술만 쓰는 assembly 는 비어 있다.
3. Yul `chainid()` 는 GlobalVar 칸 `block.chainid` 를 낸다(27-42) — 엔진이 그 입력을 받는다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_yul_static.py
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
from Domain.IR import Expression  # noqa: E402
from Interpreter.Semantics.YulEval import YulEvaluator  # noqa: E402
from Utils.Errors import YulUnsupported  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


# EVM Yul builtin 이름(Solidity 0.8 문서 표) + 사용자 정의 함수 이름 하나
BUILTINS = """stop add sub mul div sdiv mod smod exp not lt gt slt sgt eq iszero and or xor byte shl shr sar addmod mulmod
signextend keccak256 pc pop mload mstore mstore8 sload sstore tload tstore msize gas address balance selfbalance caller callvalue
calldataload calldatasize calldatacopy codesize codecopy extcodesize extcodecopy returndatasize returndatacopy mcopy extcodehash
create create2 call callcode delegatecall staticcall return revert selfdestruct invalid log0 log1 log2 log3 log4 chainid basefee
blobbasefee origin gasprice blockhash blobhash coinbase timestamp number difficulty prevrandao gaslimit datasize dataoffset datacopy
myUserFunction""".split()


def actual_kind(name):
    """해석기의 실제 결과: YulUnsupported 면 그 kind, 값·효과 없음이면 None(전역값 builtin 도 값을 돌려주므로 None)."""
    ev = YulEvaluator(None)
    try:
        ev.builtin(Expression(identifier=name, arguments=[], context="YulBuiltinContext"), {})
    except YulUnsupported as e:
        return getattr(e, "kind", None) or (e.args[0] if e.args else None)
    except TypeError:
        return None                       # `_op_*` 가 인자를 요구 — 해석하는 연산
    return None


def single_source_part():
    print("[판정 한 곳 — yul_builtin_kind ≡ YulEvaluator.builtin]")
    bad = []
    for nm in BUILTINS:
        k = engine_api.yul_builtin_kind(nm)
        want = actual_kind(nm)
        got = None if k == "global" else k
        if got != want:
            bad.append((nm, k, want))
    check("모든 builtin 이름에서 정적 판정 = 해석기 결과(%d 이름)" % len(BUILTINS), not bad, bad)
    check("chainid·timestamp·number·callvalue 는 전역값(global)",
          all(engine_api.yul_builtin_kind(x) == "global" for x in ("chainid", "timestamp", "number", "callvalue")))
    check("mload·sload·call·create 는 state_op, 사용자 정의 함수는 control",
          all(engine_api.yul_builtin_kind(x) == "state_op" for x in ("mload", "sload", "call", "create"))
          and engine_api.yul_builtin_kind("myUserFunction") == "control")


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Y {
    struct S {
        uint256 a;
    }
    uint256 z;
    function _neverMem(uint256 p) internal view returns (uint256 r) {
        assembly {
            r := mload(p)
        }
    }
    function memDeep(uint256 x) public returns (uint256) {
        if (x > 1000000) {
            return _neverMem(x);
        }
        z = x;
        return x;
    }
    function _slotOf(uint256 k) internal pure returns (S storage s) {
        assembly {
            s.slot := k
        }
    }
    function ptr(uint256 k) public view returns (uint256) {
        return _slotOf(k).a;
    }
    function arith(uint256 x) public pure returns (uint256 y) {
        assembly {
            y := add(x, 1)
        }
    }
    function chain() public view returns (uint256 c) {
        assembly {
            c := chainid()
        }
    }
}
"""


def run(fn, ptypes):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="Y", func=fn)
        s.set_target_param_types(ptypes)
        st = s.structure(contract="Y", func=fn)
    return s, st


def footprint_part():
    print("[footprint 정적 수집 — yul_static]")
    s, st = run("memDeep", ["uint256"])
    ys = s.yul_static()
    check("memDeep: 닿기 어려운 callee(_neverMem)의 mload 도 state_op 로 잡는다", any(r["kind"] == "state_op" and r["what"] == "mload" for r in ys), ys)
    s, st = run("ptr", ["uint256"])
    ys = s.yul_static()
    check("ptr: `.slot` 대입은 pointer", any(r["kind"] == "pointer" for r in ys), ys)
    s, st = run("arith", ["uint256"])
    check("arith: 산술만 쓰는 assembly 는 비어 있다", not s.yul_static(), s.yul_static())


def chainid_part():
    print("[Yul 전역값 — chainid() → GlobalVar block.chainid]")
    s, st = run("chain", [])
    keys = {x.key: x.kind for x in st.debug_slots}
    check("chain: GlobalVar 칸 block.chainid 가 있다", keys.get("block.chainid") == "GlobalVar", keys)
    check("chain: yul_static 은 비어 있다(전역값은 unsupported 가 아니다)", not s.yul_static(), s.yul_static())
    errs = []
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ev = s.evaluate({"block.chainid": {"t": "interval", "lo": "1", "hi": "1"}}, contract="Y", func="chain")
        errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    except Exception as e:                       # noqa: BLE001
        errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
    check("chain: 엔진이 block.chainid 입력을 받는다", not errs, errs)


if __name__ == "__main__":
    single_source_part()
    footprint_part()
    chainid_part()
    print("FAILED %d" % fails if fails else "ALL PASSED")
    sys.exit(1 if fails else 0)
