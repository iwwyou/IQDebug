# -*- coding: utf-8 -*-
"""callee 반환값 = 실행된 모든 return 의 join (2026-12-14 사용자 승인, DECISIONS D2-46, LOG_impl I-137).

루프 본문 안 return(단일·tuple)·루프 안팎 return 합류·같은 callee 두 번 호출(호출 사이 누수 없음)·modifier 붙은 callee·
modifier 가 `_` 를 건너뛰는 경로(0 값)·명시 return 과 본문 끝 도달(이름 있는 반환 변수·0 값)이 섞인 callee 를 손 예제로 확인한다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_loop_return.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


HEAD = """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public n;
    uint256 public out;
    uint256 public out2;
    modifier pos() {
        require(rT > 0);
        _;
    }
    modifier big() {
        if (n > 100) {
            _;
        }
    }
    function _one() private view returns (uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (rT > 100) {
                return rT;
            }
        }
        return 1;
    }
    function _tup() private view returns (uint256, uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (i >= 0) {
                return (rT, tT);
            }
        }
        return (1, 1);
    }
    function _mod() private view pos returns (uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (i >= 0) {
                return rT;
            }
        }
        return 1;
    }
    function _skip() private view big returns (uint256) {
        return 5;
    }
    function _named(uint256 k) private view returns (uint256 r) {
        if (k > 5) {
            return 7;
        }
        r = rT;
    }
    function _named_loop(uint256 k) private view returns (uint256 r) {
        for (uint256 i = 0; i < k; i++) {
            if (i >= 2) {
                return 7;
            }
        }
        r = rT;
    }
    function _unnamed_loop(uint256 k) private view returns (uint256) {
        for (uint256 i = 0; i < k; i++) {
            if (i >= 2) {
                return 7;
            }
        }
    }
    function f(uint256 k) public {
        %s
    }
}"""


def run(body, state, k=(0, 0)):
    src = HEAD % body
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(src), contract="C", func="f")
        vals = {}
        for d in st.debug_slots:
            if d.valueKind != "interval":
                continue
            lo, hi = k if d.key == "k" else state.get(d.key, (0, 0))
            vals[d.key] = {"t": "interval", "lo": str(lo), "hi": str(hi)}
        ev = s.evaluate(vals, contract="C", func="f")
    ex = next(nd for nd in ev.cfg.nodes if nd.id == ev.cfg.exit)
    return ex.state, ev


def iv(lo, hi):
    return "[%d,%d]" % (lo, hi)


C = (
    # (이름, 본문, 상태 구간, k, {변수: 기대})
    ("루프 안 return 단일", "out = _one();", {"rT": (150, 150), "n": (3, 3)}, (0, 0), {"out": iv(150, 150)}),
    ("루프 안 return tuple", "(uint256 a, uint256 b) = _tup();\n        out = a * 100 + b;",
     {"rT": (30, 30), "tT": (20, 20), "n": (3, 3)}, (0, 0), {"out": iv(3020, 3020)}),
    ("루프 안·밖 return 합류(검증 세션 재현)", "out = _one();", {"rT": (50, 200), "n": (3, 3)}, (0, 0), {"out": iv(1, 200)}),
    ("루프 안 return 을 못 타면 밖 return", "out = _one();", {"rT": (50, 50), "n": (3, 3)}, (0, 0), {"out": iv(1, 1)}),
    ("같은 callee 두 번 — 호출 사이 누수 없음", "out = _one();\n        n = 0;\n        out2 = _one();",
     {"rT": (150, 150), "n": (3, 3)}, (0, 0), {"out": iv(150, 150), "out2": iv(1, 1)}),
    ("같은 callee 두 번 — 반대 순서", "n = 0;\n        out = _one();\n        n = 3;\n        out2 = _one();",
     {"rT": (150, 150), "n": (3, 3)}, (0, 0), {"out": iv(1, 1), "out2": iv(150, 150)}),
    ("modifier 붙은 callee 의 루프 안 return", "out = _mod();", {"rT": (40, 40), "n": (2, 2)}, (0, 0), {"out": iv(40, 40)}),
    ("modifier 가 _ 를 건너뜀 → 0 값", "out = _skip();", {"n": (3, 3)}, (0, 0), {"out": iv(0, 0)}),
    ("modifier 가 _ 를 실행 → return 값", "out = _skip();", {"n": (200, 200)}, (0, 0), {"out": iv(5, 5)}),
    ("modifier 가 _ 를 건너뛸 수도 → 0 ⊔ 5", "out = _skip();", {"n": (0, 200)}, (0, 0), {"out": iv(0, 5)}),
    ("명시 return ⊔ 본문 끝(이름 있는 반환)", "out = _named(k);", {"rT": (30, 30)}, (0, 10), {"out": iv(7, 30)}),
    ("본문 끝만(이름 있는 반환)", "out = _named(k);", {"rT": (30, 30)}, (0, 3), {"out": iv(30, 30)}),
    ("명시 return 만", "out = _named(k);", {"rT": (30, 30)}, (6, 9), {"out": iv(7, 7)}),
    ("루프 안 return ⊔ 본문 끝(이름 있는 반환)", "out = _named_loop(k);", {"rT": (30, 30)}, (0, 10), {"out": iv(7, 30)}),
    ("루프 안 return 만 실행", "out = _named_loop(k);", {"rT": (30, 30)}, (3, 3), {"out": iv(7, 7)}),
    ("루프 안 return ⊔ 본문 끝(0 값)", "out = _unnamed_loop(k);", {}, (0, 10), {"out": iv(0, 7)}),
    ("루프 안 return 만(이름 없는 반환)", "out = _unnamed_loop(k);", {}, (3, 3), {"out": iv(7, 7)}),
)

for name, body, state, k, want in C:
    print(name)
    try:
        got, ev = run(body, state, k)
    except Exception as e:  # noqa: BLE001
        check(name, False, repr(e))
        continue
    for var, w in want.items():
        check("%s = %s" % (var, w), got.get(var) == w, "got %s" % got.get(var))
    check("mode normal_only", (ev.termination or {}).get("mode") == "normal_only", ev.termination)

# 타깃 자신의 루프 안 return — EXIT.return_vals(GVE 가 읽는 칸) 의미는 그대로: 루프 안 return 줄의 값이 남는다
SRC_T = """contract C {
    uint256 public rT;
    uint256 public n;
    function f() public view returns (uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (rT > 100) {
                return rT;
            }
        }
        return 1;
    }
}"""
print("타깃 자신의 루프 안 return")
with contextlib.redirect_stdout(io.StringIO()):
    s = engine_api.EngineSession()
    st = s.analyze(slice_solidity(SRC_T), contract="C", func="f")
    vals = {d.key: {"t": "interval", "lo": lo, "hi": hi} for d in st.debug_slots if d.valueKind == "interval"
            for lo, hi in [{"rT": ("50", "200"), "n": ("3", "3")}.get(d.key, ("0", "0"))]}
    ev = s.evaluate(vals, contract="C", func="f")
fr = getattr(s._ca, "_frozen_debug_fcfg", None)
lines = [i for i, l in enumerate(SRC_T.splitlines(), 1) if "return rT;" in l or "return 1;" in l]
if fr is None:
    check("frozen 사본을 찾음", False, "engine session attribute not found")
else:
    rv = fr.get_exit_node().return_vals
    check("EXIT.return_vals 에 두 return 줄", sorted(rv) == sorted(lines), (sorted(rv), lines))
    check("루프 안 return 줄 값 = rT 좁힌 값", "101, 200" in str(rv.get(lines[0])), rv.get(lines[0]))
check("mode normal_only", (ev.termination or {}).get("mode") == "normal_only", ev.termination)

print("\n%s" % ("ALL PASS" if fails == 0 else "%d FAIL" % fails))
sys.exit(1 if fails else 0)
