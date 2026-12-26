# -*- coding: utf-8 -*-
"""(2026-12-26 사용자 결정 — 검증 세션 전달, LOG_impl I-2026-12-24-218 이어서 187·190) 대상 함수 자신의 storage 참조 파라미터는 미지원.
결정 글(이어서 190, date 16:29:45 이전): "응 그렇게 미지원으로 하고 회귀에 같이 넣자" — 물음 "디버깅 대상 함수 자신의 storage 참조 파라미터를 전부 미지원으로
확정하고, 가리킬 곳 고르기 기능(엔진 API·화면·후보 목록)과 코어 Engine.py 의 위치 묶기 세 줄을 지운 뒤 …". 앞선 말 "뭐는 되고 뭐는 안되고 하는게 일관성이
없는거 같은데". 범위(검증 전달 2): 그 파라미터를 읽거나 쓰거나 넘기는 접근이 있으면 입력과 상관없이 해석 전에 멈춘다. 쓰지 않는 파라미터는 멈추지 않는다.
불린 함수의 storage 파라미터는 부르는 쪽 인자로 묶이므로 지원("애초에 파라미터로 넘기니까"). 라이브러리 대상은 27-20 그대로(멈춤).
(이어서 187 판은 "가리킬 곳을 고르면 그대로 해석" 이었다 — U4·U4b·U8 이 그 판의 기대였고, 이 판에서 멈춤으로 바뀌었다.)
멈춤 = Utils.Errors.StorageParamUnbound(params, fn). 가리킬 곳 칸(valueKind location)은 없다. 기대값은 위 결정 글에서 적었다(엔진 출력에서 옮기지 않음).
  U1 읽기 → 멈춤, 칸 s 없음        U2 쓰기만 → 멈춤, 칸 s 없음        U3 다른 함수에 넘기기 → 멈춤, 칸 s 없음
  U4 위치 입력(예전 고르기 꼴 `s` = g0)과 멤버 입력을 넣어도 → 멈춤(입력과 상관없이)       U4b 위치 입력 + 쓰기만 → 멈춤
  U5 쓰지 않는 storage 파라미터 → 멈추지 않음      U6 대상이 부른 callee 의 storage 파라미터(인자 g0) → 멈추지 않음      U7 라이브러리 대상 → 멈춤
  U8 잘못된 위치 입력을 넣어도 → 멈춤(예전엔 그 입력의 진단)      U8b 입력 열쇠 `s` 는 디버그 칸이 아니다(match_slot 없음 — 보통 길이면 "디버그 슬롯이 아니다")
  U9 (검증 2026-12-26) 이름 글자가 아니라 식별자 마디만 센다 — 멤버 이름(h0.s 의 s)·문자열 리터럴("s")·이름 붙인 인자의 이름 쪽({s: 2})에 파라미터 이름이
     나와도 '씀' 이 아니다 → 멈추지 않음, 칸 s 없음, v = h0.s + 2(문자열은 require 문구 — `bytes("s").length` 는 엔진이 상수로 셈하지 않아 쓰지 않음)
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_storage_param_unbound.py (몇 초)"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
from Utils.Errors import StorageParamUnbound  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — " + str(extra)[:400]))
    fails += 0 if ok else 1


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    struct G {
        uint256 a;
    }
    struct H {
        uint256 s;
    }
    G g0;
    G g1;
    H h0;
    uint256 z;
    function rd(G storage s) internal view returns (uint256 v) {
        v = s.a;
    }
    function wr(G storage s) internal {
        s.a = 1;
    }
    function inner(G storage s) internal view returns (uint256) {
        return s.a;
    }
    function pass(G storage s) internal view returns (uint256 v) {
        v = inner(s);
    }
    function unused(G storage s) internal view returns (uint256 v) {
        v = z;
    }
    function caller() public view returns (uint256 v) {
        v = inner(g0);
    }
    function named(uint256 s) internal pure returns (uint256) {
        return s;
    }
    function lookalike(G storage s) internal view returns (uint256 v) {
        require(h0.s > 0, "s");
        v = h0.s + named({s: 2});
    }
}
library L {
    struct S {
        uint256 a;
    }
    function lf(S storage s) internal view returns (uint256 v) {
        v = s.a;
    }
}
"""


def run(contract, func, inputs):
    """반환 (칸 사전, 결과): 결과 = StorageParamUnbound | (출구 상태, 오류 글들)."""
    s = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        s.analyze(slice_solidity(SRC), contract=contract, func=func)
        st = s.structure(contract=contract, func=func)
        try:
            ev = s.evaluate(inputs, contract=contract, func=func)
        except StorageParamUnbound as e:
            return {d.key: d for d in st.debug_slots}, e
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    return {d.key: d for d in st.debug_slots}, (ex, [d.message for d in ev.diagnostics if d.severity == "error"])


def stopped(r, params):
    return isinstance(r, StorageParamUnbound) and r.params == params


LOC = {"t": "location", "path": "g0"}          # (이어서 190) 예전 위치 입력 꼴 — 이제 받는 칸이 없다


def no_loc_slot(d):
    return "s" not in d and not any(getattr(v, "valueKind", None) == "location" for v in d.values())


d, r = run("C", "rd", {"s.a": iv(5)})
check("U1 읽기 → StorageParamUnbound(s)", stopped(r, ["s"]), r)
check("U1 가리킬 곳 칸 s 없음", no_loc_slot(d), [(k, v.valueKind) for k, v in d.items()])
d, r = run("C", "wr", {})
check("U2 쓰기만 → StorageParamUnbound(s)", stopped(r, ["s"]), r)
check("U2 가리킬 곳 칸 s 없음", no_loc_slot(d), [(k, v.valueKind) for k, v in d.items()])
d, r = run("C", "pass", {})
check("U3 다른 함수에 넘기기 → StorageParamUnbound(s)", stopped(r, ["s"]), r)
check("U3 가리킬 곳 칸 s 없음", no_loc_slot(d), [(k, v.valueKind) for k, v in d.items()])
d, r = run("C", "rd", {"s": LOC, "s.a": iv(5)})
check("U4 위치 입력 + 멤버 입력을 넣어도 → StorageParamUnbound(s)(입력과 상관없이)", stopped(r, ["s"]), r)
d, r = run("C", "rd", {"s": LOC, "g0.a": iv(5)})
check("U4 위치 입력 + 고른 곳의 입력을 넣어도 → StorageParamUnbound(s)", stopped(r, ["s"]), r)
d, r = run("C", "wr", {"s": LOC})
check("U4b 위치 입력 + 쓰기만 → StorageParamUnbound(s)", stopped(r, ["s"]), r)
d, r = run("C", "unused", {"z": iv(3)})
check("U5 쓰지 않는 storage 파라미터 → 멈추지 않음, v 3", not isinstance(r, Exception) and r[0].get("v") == "[3,3]" and not r[1], r)
check("U5 쓰지 않는 파라미터는 칸이 아니다(예전 그대로)", "s" not in d, sorted(d))
d, r = run("C", "caller", {"g0.a": iv(7)})
check("U6 대상이 부른 callee 의 storage 파라미터(인자 g0) → 멈추지 않음, v 7", not isinstance(r, Exception) and r[0].get("v") == "[7,7]" and not r[1], r)
d, r = run("L", "lf", {"s.a": iv(5)})
check("U7 라이브러리 대상 → StorageParamUnbound(s)(27-20)", stopped(r, ["s"]), (r, sorted(d)))
d, r = run("C", "rd", {"s": {"t": "location", "path": "nope"}, "s.a": iv(5)})
check("U8 잘못된 위치 입력을 넣어도 → StorageParamUnbound(s)(예전엔 그 입력의 진단)", stopped(r, ["s"]), r)
_s8 = engine_api.EngineSession()
with contextlib.redirect_stdout(io.StringIO()):
    _s8.analyze(slice_solidity(SRC), contract="C", func="rd")
    _s8.structure(contract="C", func="rd")
check("U8b 입력 열쇠 `s` 는 디버그 칸이 아니다(match_slot 없음)", _s8.match_slot("s") is None, _s8.match_slot("s"))
d, r = run("C", "lookalike", {"h0.s": iv(4)})
check("U9 멤버 이름·문자열 리터럴·이름 붙인 인자 이름의 같은 글자는 씀이 아님 → 멈추지 않음, v 6", not isinstance(r, Exception) and r[0].get("v") == "[6,6]" and not r[1], r)
check("U9 칸 s 없음(쓰지 않는 파라미터)", "s" not in d, sorted(d))
print("FAILS", fails)
sys.exit(1 if fails else 0)
