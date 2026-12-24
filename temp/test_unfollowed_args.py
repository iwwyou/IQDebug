# -*- coding: utf-8 -*-
"""(2026-12-24, 검증 58 절 2 · LOG_impl 이어서 88) 들어가지 않는 호출(설계 8 절)의 인자: 값 타입 인자는 복사로 넘어가 callee 가 부르는 쪽 변수를
바꿀 수 없으므로 ★ 를 더하지 않는다. memory·storage 참조 인자는 예전처럼 ★ 를 약하게 더한다. callee 를 모르는 함수 변수 호출은 예전 규칙(넓게).
관찰: 호출 뒤 `y = m[k]` 의 칸 — k 가 이름을 지키면 m[k], ★ 를 품으면 전체 칸 m."""
import contextlib, io, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import engine_api
from Dependencies.main import slice_solidity

fails = 0


def check(name, ok, info=""):
    global fails
    fails += not ok
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else " — %s" % (info,)))


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
abstract contract C {
    struct S {
        uint256 x;
    }
    mapping(uint256 => uint256) m;
    S st;
    uint256 y;
    function ext(uint256 a) internal virtual;
    function extv(uint256 a) internal view virtual returns (uint256);
    function extm(S memory s) internal virtual;
    function exts(S storage s) internal virtual;
    function f1(uint256 a) public {
        ext(a);
        y = m[a];
    }
    function f2(S memory s) public {
        extm(s);
        y = m[s.x];
    }
    function f3(uint256 a) public {
        uint256 b = a;
        ext(b);
        y = m[b];
    }
    function f4(uint256 a, uint256 n) public {
        if (n > 0) {
            f4(a, n - 1);
        }
        y = m[a];
    }
    function f6(uint256 a) public {
        extv(a);
        y = m[a];
    }
    function f7(uint256 a) public {
        ext({a: a});
        y = m[a];
    }
    function f8() public {
        exts(st);
        y = m[st.x];
    }
    function f9(uint256 a, function(uint256) internal g) internal {
        g(a);
        y = m[a];
    }
    function f10(S memory s, function(S memory) internal g) internal {
        g(s);
        y = m[s.x];
    }
    function f11(uint256 a, function(uint256) internal g) internal {
        uint256 b = a;
        g(b);
        y = m[b];
    }
}
"""


def slots(func):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="C", func=func)
        st = s.structure(contract="C", func=func)
    return sorted(d.key for d in st.debug_slots if d.key == "m" or d.key.startswith("m["))


def main():
    print("[A] 값 타입 인자 — ★ 없음, 열쇠 칸")
    for fn, want, why in (("f1", ["m[a]"], "본문 없는 비-view 호출에 값 파라미터 a(1006 자리)"),
                          ("f3", ["m[a]"], "값 지역 b = a 를 넘김"),
                          ("f4", ["m[a]"], "재귀(1095 자리)에 값 a"),
                          ("f6", ["m[a]"], "본문 없는 view 호출 — 예전에도 ★ 없음"),
                          ("f7", ["m[a]"], "이름 붙은 인자 {a: a}")):
        got = slots(fn)
        check("%s: %s → %s" % (fn, why, want), got == want, got)
    print("[B] 참조 인자 — ★ 를 약하게(그대로)")
    for fn, want, why in (("f2", ["m"], "memory struct 인자 s — callee 가 s.x 를 바꿀 수 있다"),
                          ("f8", ["m"], "storage 인자 st — 비-view 깃발(상태 전체)")):
        got = slots(fn)
        check("%s: %s → 전체 칸 %s" % (fn, why, want), got == want, got)
    print("[C] 함수 변수 호출(1053, callee 모름) — 인자 식의 정적 타입으로 가른다(검증 59 절 2)")
    for fn, want, why in (("f9", ["m[a]"], "값 파라미터 a"),
                          ("f11", ["m[a]"], "값 지역 b = a"),
                          ("f10", ["m"], "memory struct 인자 s — 참조라 ★ 를 약하게(그대로)")):
        got = slots(fn)
        check("%s: %s → %s" % (fn, why, want), got == want, got)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
