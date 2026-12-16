# -*- coding: utf-8 -*-
"""초안(LOG_impl I-172, CALLEE_PATH_KEY_DESIGN §5b) — 조건식 안 호출은 실제 실행처럼 왼쪽부터, 필요할 때만, 한 번 실행된다. 실행한 적 없음.
기대값은 Solidity 실행을 손으로 따라간 값이다. 고칠 때 forge 로 다시 잰다(C-18). 고치기 전에는 FAIL 이 정상이다."""
import contextlib, io, os, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api
from Dependencies.main import slice_solidity
FAILS = []
INC = """    function inc() internal returns (bool) {
        t += 1;
        return true;
    }
    function dec() internal returns (uint256) {
        t -= 1;
        return t;
    }
    function id(uint256 z) internal pure returns (uint256) {
        return z;
    }
"""


def ends(x, t, body):
    src = "contract C {\n    uint256 x;\n    uint256 public t;\n%s    function f() public {\n%s\n    }\n}" % (INC, body)
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(src), contract="C", func="f")
        v = {k: {"t": "interval", "lo": str(r[0]), "hi": str(r[1])} for k, r in (("x", x), ("t", t)) if any(d.key == k for d in st.debug_slots)}
        ev = s.evaluate(v, contract="C", func="f")
    e = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    return e.get("x"), e.get("t")


CASES = [  # 이름, x, t, 본문, 출구 (x, t) — None 은 보지 않는다
    ("(가) 호출 결과로는 좁히지 않고 변수 쪽만 좁힌다", (0, 10), (0, 0), "        require(id(3) < x);", ("[4,10]", None)),
    ("(가) 순수 호출은 지금과 같다", (0, 10), (0, 0), "        if (id(x) > 0) {\n            t = 1;\n        }", (None, "[0,1]")),
    ("(나) 두 호출 모두 한 번씩", (1, 1), (0, 0), "        require(inc() && inc());", (None, "[2,2]")),
    ("(나) 앞의 쓰기를 뒤의 식이 읽는다", (1, 1), (0, 0), "        require(inc() && t == 1);", (None, "[1,1]")),
    ("(나) 앞에서 읽은 값은 쓰기 전 값", (1, 1), (0, 0), "        require(t == 0 && inc());", (None, "[1,1]")),
    ("(나) && 앞이 거짓이면 실행하지 않는다", (1, 1), (0, 0), "        if (x > 5 && inc()) {\n            x = 9;\n        }", ("[1,1]", "[0,0]")),
    ("(나) || 앞이 참이면 실행하지 않는다", (1, 1), (0, 0), "        require(x == 1 || inc());", (None, "[0,0]")),
    ("(다) while 조건은 반복마다 한 번", (0, 0), (3, 3), "        while (dec() > 0) {\n            x += 1;\n        }", ("[2,2]", "[0,0]")),
]
for nm, x, t, body, want in CASES:
    try:
        got = ends(x, t, body)
    except Exception as e:                            # noqa: BLE001
        got = ("%s: %s" % (type(e).__name__, str(e)[:120]),) * 2
    ok = all(w is None or w == g for w, g in zip(want, got))
    print(("PASS " if ok else "FAIL ") + nm + ("" if ok else "  — got %s, 기대 %s" % (got, want)))
    FAILS += [] if ok else [nm]
print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(bool(FAILS))
