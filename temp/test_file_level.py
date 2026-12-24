# -*- coding: utf-8 -*-
"""(2026-12-24, 검증 VERIFY_I 77 절 3 — 파일 수준 선언을 모르는 표가 struct·enum 말고 또 있는가, LOG_impl I-218 이어서 116)
[UDVT] 사용자 정의 값 타입의 `P.wrap(x)`·`P.unwrap(p)` 는 값을 바꾸지 않는 형변환이다(설계 13 절) — 칸 이름은 안쪽 값의 이름(`g[s]`).
     예전 판: visitor 가 이 호출에 identifier=P(타입 이름)를 실어 StartFlow 가 식별자로 읽었고 칸이 `g[P]`(틀린 이름)였다. 파일 수준·컨트랙트 안 같다.
[상수] 파일 수준 constant 는 컨트랙트 안 constant 와 같은 꼴(`g[KC]` 대 `g[KC2]`)이고 실행이 그 칸을 쓴다.
[멈춤] 자유 함수(파일 수준 function)와 파일 수준 `using L for T global` 은 분석이 명시적으로 멈춘다(Contract context not found) — 조용히 넘어가지 않는다.
     지금 판의 동작을 고정하는 단언이다(선정 415 파일 폐포에 두 꼴 모두 0 — 이어서 116).
실행 값의 기대는 forge 실측(IQDebug_w23_aux/forge_fl — src/FL.sol 은 temp/file_level/FL.sol 과 같은 글, test/FL.t.sol 통과).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_file_level.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "file_level", "FL.sol"), encoding="utf-8").read()
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


def _iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def session(src, contract, fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        st = s.structure(contract=contract, func=fn)
    return s, sorted(d.key for d in st.debug_slots)


# (함수, 있어야 할 칸, 없어야 할 칸, 까닭, 입력, 기대 y — forge 실측)
CASES = [
    ("udvtFile", ["g[s]"], ["g[P]", "g"], "[UDVT] 파일 수준 P — P.unwrap(P.wrap(s)) 는 s", {"s": _iv(5), "g[s]": _iv(105)}, 105),
    ("udvtContract", ["g[s]"], ["g[Q]", "g"], "[UDVT] 컨트랙트 안 Q — 같은 꼴", {"s": _iv(5), "g[s]": _iv(105)}, 105),
    ("udvtLib", ["g[s * 2]"], ["g[P]", "g"], "[UDVT] 라이브러리 함수 안에서 wrap·unwrap 을 거쳐도 값의 이름을 따라간다",
     {"s": _iv(5), "g[s * 2]": _iv(110)}, 110),
    ("fileConst", ["g[KC]"], ["g"], "[상수] 파일 수준 constant", {"g[KC]": _iv(107)}, 107),
    ("contractConst", ["g[KC2]"], ["g"], "[상수] 대조 — 컨트랙트 안 constant", {"g[KC2]": _iv(107)}, 107),
]

HEAD = "// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n"
STOPS = [
    ("자유 함수(파일 수준 function)", HEAD + """function addOne(uint256 v) pure returns (uint256) {
    return v + 1;
}
contract F1 {
    mapping(uint256 => uint256) g;
    uint256 s;
    function f() public view returns (uint256 y) {
        y = g[addOne(s)];
    }
}
""", "F1"),
    ("파일 수준 using … for … global", HEAD + """type P is uint128;
library LG {
    function twice(P a) internal pure returns (P) {
        return P.wrap(P.unwrap(a) * 2);
    }
}
using LG for P global;
contract F1 {
    mapping(uint256 => uint256) g;
    uint128 s;
    function f() public view returns (uint256 y) {
        y = g[P.unwrap(P.wrap(s).twice())];
    }
}
""", "F1"),
]


def main():
    print("[파일 수준 선언·UDVT] 칸 이름 + 실행 값(forge 실측)")
    for fn, must, mustnot, why, vals, want in CASES:
        try:
            s, ks = session(SRC, "FL", fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: 칸 %s 있음, %s 없음 — %s" % (fn, must, mustnot, why), all(m in ks for m in must) and not any(m in ks for m in mustnot), ks)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(vals, contract="FL", func=fn)
            ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
            errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
            check("%s: 실행 y = %d(forge 실측)" % (fn, want), str(ex.get("y")) == "[%d,%d]" % (want, want) and not errs, (ex.get("y"), errs))
        except Exception as e:      # noqa: BLE001
            check("%s: 실행 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
    print("[멈춤] 지원하지 않는 파일 수준 꼴은 분석이 명시적으로 멈춘다")
    for what, src, c in STOPS:
        try:
            session(src, c, "f")
            check("%s: 분석이 멈춘다" % what, False, "멈추지 않음")
        except Exception as e:      # noqa: BLE001
            check("%s: 분석이 명시적으로 멈춘다(Contract context not found)" % what, "Contract context not found" in str(e), "%s: %s" % (type(e).__name__, str(e)[:200]))
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
