# -*- coding: utf-8 -*-
"""오른쪽 결합 연산자 — `**`·`?:`·대입 (2026-12-04, DECISIONS D2-35).

문법(Parser/Solidity.g4)에 `<assoc=right>` 가 없어 셋 다 왼쪽 결합으로 파싱됐다:
  a == 0 ? 1 : b == 1 ? 5 : 7  → ((a==0 ? 1 : b==1) ? 5 : 7)   a = 0 이면 예외, 아니면 우연히 맞음
  2 ** a ** b                  → ((2 ** a) ** b)                 64 (solc 512)
  a = b = 9                    → ((a = b) = 9)                  대입이 예외 없이 사라짐 (Aave StableDebtToken·ReserveLogic)
기대값 = forge 실측(solc 0.8.0·0.8.38 동일, scratchpad forge_assoc/test/Assoc.t.sol).
함께: 대입문의 왼쪽 식이 저장 위치가 아니면 건너뛰지 않고 오류(Update._update_left_var).
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_assoc.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity

fails = 0


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


SRC = """contract C {
    struct S {
        uint256 x;
    }
    uint256 public total;
    S public s;
    mapping(uint256 => uint256) public m;
    function f(uint256 a, uint256 b) public {
%s
    }
}"""


def run(body, a, b):
    src = SRC % "\n".join("        " + x for x in body.split("\n"))
    I = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        ev = s.evaluate(_v23_drop(s, {"a": I(a), "b": I(b), "total": I(0), "s.x": I(0), "m[3]": I(0)}, {"a", "b", "total", "s.x", "m[3]"}), contract="C", func="f")
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
    return {k: str(v) for k, v in ex.state.items()}


def val(st, k):
    v = st.get(k)
    return v.strip("[]").split(",")[0] if v and v.startswith("[") and v.strip("[]").split(",")[0] == v.strip("[]").split(",")[-1] else v


def main():
    T = "total = a == 0 ? 1 : b == 1 ? 5 : 7;"
    for (a, b), want in {(0, 0): "1", (1, 0): "7", (1, 1): "5"}.items():
        try:
            got = val(run(T, a, b), "total")
        except Exception as e:                                  # noqa: BLE001
            got = "%s: %s" % (type(e).__name__, e)
        check(f"중첩 삼항 (a,b)=({a},{b}) = {want}", got == want, got)
    got = val(run("total = 2 ** a ** b;", 3, 2), "total")
    check("2 ** 3 ** 2 = 512", got == "512", got)
    st = run("a = b = 9;\ntotal = a + b;", 0, 0)
    check("a = b = 9 → a = b = 9", (val(st, "a"), val(st, "b"), val(st, "total")) == ("9", "9", "18"), st)
    st = run("a = total = b + 1;", 0, 5)
    check("a = total = b + 1 (StableDebtToken 모양)", (val(st, "a"), val(st, "total")) == ("6", "6"), st)
    st = run("total = a += b += 2;", 1, 1)
    check("total = a += b += 2", (val(st, "a"), val(st, "b"), val(st, "total")) == ("4", "3", "4"), st)
    st = run("s.x = m[3] = a + 1;\ntotal = s.x + m[3];", 4, 0)
    check("s.x = m[3] = a + 1 (ReserveLogic 모양 — 멤버·매핑)", (val(st, "s.x"), val(st, "m[3]"), val(st, "total")) == ("5", "5", "10"), st)
    try:
        run("(total + a) = 5;", 0, 0)
        check("저장 위치가 아닌 대입 대상 = 오류", False, "예외 없음")
    except ValueError as e:
        check("저장 위치가 아닌 대입 대상 = 오류", "저장 위치가 아니다" in str(e), e)
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
