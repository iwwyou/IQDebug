# -*- coding: utf-8 -*-
"""C3 계측 회귀 (2026-12-14, DECISIONS C-37, LOG_impl I-127·I-128·I-134).

require·assert 노드와 ERROR 직전 revert 문 노드의 `may_fail`(may_fail | never_fails | unreachable | unknown:<사유>)과
함수 단위 `termination.mode`(normal_only | revert_only | both | none)를 손 예제로 확인한다. callee 안의 값(코어 고리)도 본다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_c3.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity

fails = 0
LAST = [None]


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def run(src, x_lo, x_hi):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(src), contract="C", func="f")
        vals = {}
        for d in st.debug_slots:
            if d.kind == "StateVar" and d.valueKind == "interval":
                lo, hi = (x_lo, x_hi) if d.key.endswith("x") else (0, 0)
                vals[d.key] = {"t": "interval", "lo": str(lo), "hi": str(hi)}
        ev = s.evaluate(vals, contract="C", func="f")
    LAST[0] = s
    return ev


def line_of(src, marker):
    for i, l in enumerate(src.splitlines(), 1):
        if marker in l:
            return i
    raise KeyError(marker)


def vals_at(nodes, ln):
    return sorted(n.may_fail for n in nodes if n.src_line == ln and n.may_fail is not None)


# (이름, 소스, x 구간, {표식: 기대 may_fail}, 기대 mode, callee 쪽 {표식: 기대})
CASES = [
    ("require 실패 가능", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        require(x > 5);
        t = x;
    }
}""", (0, 10), {"require(x > 5)": "may_fail"}, "both", {}),
    ("require 실패 불가", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        require(x > 5);
        t = x;
    }
}""", (6, 10), {"require(x > 5)": "never_fails"}, "normal_only", {}),
    ("앞 return 으로 좁혀져 실패 불가", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        if (x <= 5) {
            return;
        }
        require(x > 5);
        t = x;
    }
}""", (0, 10), {"require(x > 5)": "never_fails"}, "normal_only", {}),
    ("assert 실패 가능", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        assert(x != 3);
        t = x;
    }
}""", (0, 10), {"assert(x != 3)": "may_fail"}, "both", {}),
    ("뒤 require 는 도달 불가, 함수는 revert 만", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        require(x > 20);
        require(x > 30);
        t = x;
    }
}""", (0, 10), {"require(x > 20)": "may_fail", "require(x > 30)": "unreachable"}, "revert_only", {}),
    ("revert 문 도달 가능", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        if (x == 3) {
            revert();
        }
        t = x;
    }
}""", (0, 10), {"revert()": "may_fail"}, "both", {}),
    ("revert 문 도달 불가", """contract C {
    uint256 x;
    uint256 public t;
    function f() public {
        if (x == 3) {
            revert();
        }
        t = x;
    }
}""", (4, 10), {"revert()": "unreachable"}, "normal_only", {}),
    ("callee require 실패 불가", """contract C {
    uint256 x;
    uint256 public t;
    function g(uint256 a) internal pure returns (uint256) {
        require(a < 100);
        return a + 1;
    }
    function f() public {
        t = g(x);
    }
}""", (0, 10), {}, "normal_only", {"require(a < 100)": "never_fails"}),
    ("callee require 실패 가능", """contract C {
    uint256 x;
    uint256 public t;
    function g(uint256 a) internal pure returns (uint256) {
        require(a < 100);
        return a + 1;
    }
    function f() public {
        t = g(x);
    }
}""", (0, 200), {}, "both", {"require(a < 100)": "may_fail"}),
]

for name, src, (lo, hi), want, want_mode, want_callee in CASES:
    try:
        ev = run(src, lo, hi)
        for mk, exp in want.items():
            got = vals_at(ev.cfg.nodes, line_of(src, mk))
            check("%s — %s" % (name, mk), got == [exp], "got %s, 기대 [%s]" % (got, exp))
        for mk, exp in want_callee.items():
            ln = line_of(src, mk)
            got = sorted(v for c in ev.callees.values() for v in vals_at(c.nodes, ln))
            check("%s — callee %s" % (name, mk), got == [exp], "got %s, 기대 [%s] (callees %s)" % (got, exp, list(ev.callees)))
        term = ev.termination or {}
        check("%s — mode" % name, term.get("mode") == want_mode, "got %s, 기대 %s" % (term, want_mode))
        check("%s — unknown 없음" % name, not term.get("unknown"), term.get("unknown"))
    except Exception as e:
        check(name, False, "예외 %s: %s" % (type(e).__name__, e))

# 고리 기본값: evaluate 밖에서는 고리가 비어 있다
check("evaluate 뒤 고리 비움", LAST[0] is not None and getattr(LAST[0]._ca, "callee_capture_hook", None) is None)

print("실패 %d" % fails)
sys.exit(1 if fails else 0)
