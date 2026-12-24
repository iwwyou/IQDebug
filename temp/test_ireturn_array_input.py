# -*- coding: utf-8 -*-
"""(2026-12-23, 검증 VERIFY_I-2026-12-22-218 31 절) IReturn 배열 칸의 입력 = 상태변수 동적 배열과 같은 원소 목록(DECISIONS 27-23).
- 칸: 배열을 돌려주는 외부 view 의 칸(struct 멤버 배열·바로 배열·튜플 원소 배열·정적 배열)에 arrayElements(원소 형식)가 붙는다.
- 원소 키 `칸[n]`(리터럴 index)·동적 배열의 `칸.length` 를 받는다. 원소는 범위도 받는다(IReturn, 2026-12-01). 변수 index·정적 배열 길이 밖은 거부.
- 길이 = 넣은 가장 큰 index + 1, 띄운 원소는 원소 타입의 ⊤(상태변수 배열 finalize_entry_arrays 와 같다), 원소가 없으면 길이 ⊤, `.length = 0` = 빈 배열.
- 입력 줄은 호출 부분 키 그대로(hex) + 꼬리(`.arr[0]`·`[0][1]`) — 문법이 읽는다(구문 오류 진단 없음).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_ireturn_array_input.py (몇 초)."""
import contextlib, io, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


SRC = r'''// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    struct Q {
        uint256[] arr;
        uint256 k;
    }
    function rq(address a) external view returns (Q memory);
    function amts(uint256 x) external view returns (uint256[] memory);
    function two(address a) external view returns (uint256[] memory, uint256);
    function fix(address a) external view returns (uint256[3] memory);
}
contract E {
    IT tA;
    uint256 z;
    uint256 w;
    mapping(uint256 => uint256) m;
    function f1(address a, uint256 i) public {
        IT.Q memory r = tA.rq(a);
        z = m[r.arr[i]];
        w = r.arr.length;
    }
    function f2(uint256 x) public {
        uint256[] memory xs = tA.amts(x);
        z = xs[1];
        w = xs.length;
    }
    function f3(address a) public {
        (uint256[] memory xs, uint256 k) = tA.two(a);
        z = xs[0] + k;
        w = xs.length;
    }
    function f4(address a) public {
        uint256[3] memory xs = tA.fix(a);
        z = xs[2];
    }
    function f5(uint256 x) public {
        uint256[] memory xs = tA.amts(x);
        w = xs.length;
    }
}
'''
IV = lambda lo, hi=None: {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}
TOP = "[0,115792089237316195423570985008687907853269984665640564039457584007913129639935]"
SESS = {}


def sess(fn):
    if fn not in SESS:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="E", func=fn)
            st = s.structure(contract="E", func=fn)
        SESS[fn] = (s, st)
    return SESS[fn]


def run(fn, inp):
    s, _st = sess(fn)
    with contextlib.redirect_stdout(io.StringIO()):
        ev = s.evaluate(inp, contract="E", func=fn)
    errs = [str(d.message) for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    ex = next((n for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
    stt = (ex.state or {}) if ex is not None else {}
    return errs, str(stt.get("z")), str(stt.get("w"))


def slot(fn, key):
    return next((d for d in sess(fn)[1].debug_slots if d.key == key), None)


# 1. 칸: struct 멤버 배열
d = slot("f1", "tA.rq(a).arr")
check("f1 IReturn 배열 칸에 원소 형식(동적, 값 leaf 하나)", d is not None and d.arrayElements is not None
      and d.arrayElements.get("dynamic") is True and d.arrayElements.get("leaves") == [""], d and d.arrayElements)
dm = slot("f1", "m[tA.rq(a).arr[i]]")
check("f1 열쇠 칸 m[tA.rq(a).arr[i]] 은 varMode False, indexIReturns = [tA.rq(a).arr]",
      dm is not None and dm.varMode is False and dm.indexIReturns == ["tA.rq(a).arr"], dm and (dm.varMode, dm.indexIReturns))

# 2. 원소 목록 입력 → 열쇠·길이
e, z, w = run("f1", {"tA.rq(a).arr[0]": IV(5), "tA.rq(a).arr[1]": IV(6), "i": IV(1), "m[6]": IV(7)})
check("f1 원소 두 개 → z = m[arr[1]] = 7, 길이 2, 오류 없음", not e and z == "[7,7]" and w == "[2,2]", (e, z, w))
e, z, w = run("f1", {"tA.rq(a).arr[0]": IV(4, 5), "i": IV(0)})
check("f1 원소는 범위도 받는다(IReturn) — 오류 없음, 길이 1", not e and w == "[1,1]", (e, z, w))
e, z, w = run("f1", {"tA.rq(a).arr[i]": IV(5)})
check("f1 변수 index 원소 키는 거부(원소 목록은 리터럴 index)", any("tA.rq(a).arr[i]" in x for x in e), e)

# 3. 바로 배열을 돌려주는 함수 — 띄운 원소·길이
e, z, w = run("f2", {"tA.amts(x)[0]": IV(5), "tA.amts(x)[2]": IV(9)})
check("f2 띄운 원소: 길이 = 넣은 가장 큰 index + 1 = 3", not e and w == "[3,3]", (e, z, w))
check("f2 띄운 원소의 빈자리(xs[1]) = 원소 타입의 ⊤(0 이 아님 — 상태변수 배열과 같다)", z == TOP, z)
e, z, w = run("f5", {"tA.amts(x).length": IV(0)})
check("f5 `.length = 0` = 빈 배열 → 길이 0", not e and w == "[0,0]", (e, z, w))
e, z, w = run("f5", {"tA.amts(x).length": IV(1, 2)})
check("f5 `.length` 범위는 진단으로 거부(값 하나)", any(x.startswith("tA.amts(x).length: 배열 길이는 값 하나로 입력한다") for x in e), (e, w))
e, z, w = run("f5", {})
check("f5 원소를 넣지 않으면 길이 ⊤", not e and w == TOP, (e, w))

# 4. 튜플 원소 배열
d3 = slot("f3", "tA.two(a)[0]")
check("f3 튜플 원소 배열 칸에 원소 형식", d3 is not None and d3.arrayElements is not None, d3 and d3.arrayElements)
e, z, w = run("f3", {"tA.two(a)[0][0]": IV(5), "tA.two(a)[1]": IV(2)})
check("f3 tA.two(a)[0][0] = 5, [1] = 2 → z = 7, 길이 1", not e and z == "[7,7]" and w == "[1,1]", (e, z, w))

# 5. 정적 배열
e, z, w = run("f4", {"tA.fix(a)[2]": IV(9)})
check("f4 정적 배열 원소 → z = 9", not e and z == "[9,9]", (e, z))
e, z, w = run("f4", {"tA.fix(a)[3]": IV(9)})
check("f4 정적 배열 길이 밖 원소 키는 거부", any("tA.fix(a)[3]" in x for x in e), e)
e, z, w = run("f4", {"tA.fix(a).length": IV(3)})
check("f4 정적 배열의 `.length` 는 입력 칸이 아니다", any("tA.fix(a).length" in x for x in e), e)

# 6. 상태변수 동적 배열의 `.length` 범위도 같은 진단(예전엔 해석기 ValueError 로 evaluate 가 멈췄다, aux/repro/svlen_probe.py)
SV = r'''// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract E {
    uint256[] xs;
    uint256 w;
    function f() public {
        w = xs.length;
    }
}
'''
with contextlib.redirect_stdout(io.StringIO()):
    s6 = engine_api.EngineSession()
    s6.analyze(slice_solidity(SV), contract="E", func="f")
    s6.structure(contract="E", func="f")
    ev6 = s6.evaluate({"xs.length": IV(1, 2)}, contract="E", func="f")
e6 = [str(d.message) for d in (ev6.diagnostics or []) if getattr(d, "severity", "error") == "error"]
check("상태변수 xs.length 범위도 진단(예외 아님)", any(x.startswith("xs.length: 배열 길이는 값 하나로 입력한다") for x in e6), e6)

print("ALL PASSED" if not FAILS else f"FAILED {len(FAILS)}: {FAILS}")
