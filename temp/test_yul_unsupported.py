# -*- coding: utf-8 -*-
"""(2026-12-11, DECISIONS 27-21) Yul 미지원은 전용 예외 `Utils.Errors.YulUnsupported(kind)` 로 멈춘다.

종류(kind)는 표식을 만든 자리(EnhancedYulVisitor·YulEval)가 정한다 — 메시지 문자열로 가르지 않는다.
ValueError 의 하위 클래스라 기존 `except ValueError` 처리는 그대로다. 해석되는 Yul(산술)은 예외 없이 돈다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_yul_unsupported.py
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
from Utils.Errors import YulUnsupported  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Y {
    struct S {
        uint256 v;
    }
    mapping(uint256 => S) m;
    function arith(uint256 a) public pure returns (uint256 r) {
        assembly {
            r := add(a, 1)
        }
    }
    function memOp(uint256 a) public pure returns (uint256 r) {
        assembly {
            r := mload(a)
        }
    }
    function ctrl(uint256 a) public pure returns (uint256 r) {
        assembly {
            if iszero(a) {
                r := 7
            }
        }
    }
    function slotPtr(uint256 a) public view returns (uint256) {
        S storage p;
        assembly {
            p.slot := a
        }
        return p.v;
    }
    function term(uint256 a) public pure returns (uint256) {
        assembly {
            return(0, a)
        }
    }
}
"""

fails = 0


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(fn):
    """(예외 또는 None, 오류 진단 목록)"""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="Y", func=fn)
        s.set_target_param_types(["uint256"])
        s.structure(contract="Y", func=fn)
        try:
            ev = s.evaluate(_v23_drop(s, {"a": {"t": "interval", "lo": "3", "hi": "3"}}, {"a"}), contract="Y", func=fn)
        except Exception as e:                       # noqa: BLE001
            return e, []
    return None, [str(d.message)[:120] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]


if __name__ == "__main__":
    print("[Yul 미지원 = YulUnsupported(kind)]")
    e, errs = run("arith")
    check("arith: 해석되는 Yul(add) 은 예외 없음", e is None and not errs, (e, errs))
    for fn, kind in (("memOp", "state_op"), ("ctrl", "control"), ("slotPtr", "pointer"), ("term", "terminate")):
        e, _ = run(fn)
        check("%s: YulUnsupported(kind=%s)" % (fn, kind), isinstance(e, YulUnsupported) and e.kind == kind,
              "%s: %s / kind=%s" % (type(e).__name__, e, getattr(e, "kind", None)))
        check("%s: ValueError 하위 클래스(기존 처리 유지)" % fn, isinstance(e, ValueError), type(e).__name__)
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
