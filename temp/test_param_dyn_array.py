# -*- coding: utf-8 -*-
"""(2026-12-26 검증 VERIFY_I §176·§177, LOG_impl I-2026-12-24-218 이어서 181–) storage 참조 파라미터 경로의 동적 배열도 배열 칸 하나(원소 목록, 길이 = 넣은 원소 수)
— DECISIONS 27-23. 예전 engine_api dyn_trunc 은 storage 참조 파라미터를 "가리킬 곳 칸이라" 빼서 `self.heap[i]` 가 원소 칸으로 나왔다(길이를 넣을 칸 없음,
데이터셋 out_M8 21 함수·32 칸 — MinHeap 등). 가리킬 곳의 기본은 별도 칸이고 그 아래 멤버 칸이 값이므로 상태변수와 같은 규칙이다.
기대값: forge 실측 `IQDebug_w23_aux/pending/forge_paramarr`(forge_test1.txt, 3/3 통과 — L.g(d,1) = 20, L.g(d,2) 되돌림, MinHeap.pop 뒤 heapSize 1·heap [9,9]).
  P1 storage 파라미터 멤버 동적 배열 `self.heap[i]` → 칸 `self.heap`(arrayElements dynamic), 원소 칸 없음
  P2 원소 목록 [10,20], i = 1 → v = 20 / i = 2 → 길이 밖 되돌림(⊥) / i = [0,1] → v = [10,20]
  P3 storage 파라미터 자체가 동적 배열 `a[i]` → 배열 칸 `a`(원소 목록, arrayElements dynamic)이고 원소 칸은 없다(27-23; 이어서 190 — 예전엔 가리킬 곳 칸 `a` 가 원소 목록을 함께 실었다)
  P4 storage 파라미터 멤버 정적 배열 `self.fx[i]` → 원소 칸 그대로(정적 배열은 읽은 index 마다, SLOT_RULES 6-10)
  P5 MinHeap.popFromHeap(데이터셋 꼴, deps MinHeap.sol 의 pragma 만 ^0.8.0) — 칸 `self.heap` 배열, 원소 칸 없음, heapSize 2·heap [5,9] → last 9, heapSize 1, heap [9,9]
  P6 P3 꼴 입력: a[0] 10·a[1] 20, i = 1 → v 20 / i = 2 → 길이 밖 ⊥ / 원소 없음 → v 모름·되돌림 아님 / `a[a.length - 1]` 꼴에 a[0] 7 → v 7(길이 1)
  P7 가리킬 곳을 상태변수 배열로 고름(컨트랙트 내부 함수, 위치 입력 arr) — 위치 입력은 받는다. 그 상태변수 arr 는 함수가 직접 읽지 않아 칸이 아니므로
     arr[0]·arr[1] 입력은 "디버그 슬롯이 아니다"(칸이 아닌 상태변수를 바로 넣는 것은 그대로)
  P8 (검증 §182 — 가리킬 곳을 고르면 파라미터 쪽 입력을 고른 곳으로 옮겨 적용, DECISIONS 3 · SLOT_RULES 7.5)
     (ㄱ) a = arr + a[0] 10·a[1] 20, i 1 → v 20 / (c1) arr 를 직접 읽는 h2, a = arr + arr[0] 10·arr[1] 20 → v 20·w 10
     (c2) (c1) + a[0] 99·a[1] 99 → 교집합 빈 → Contradictory 진단(옮긴 열쇠와 그 칸 열쇠), 놓인 입력에 세지 않음
     (c2') (c1) 에 a[1] = [15,25] → arr[1] 20 과 교집합 20 → v 20 / (c3) 고르지 않음 → 별도 칸 v 2·w 10
     (s1) struct p = s0 + p.x 5 → v 5 / (s2) 고르지 않음 p.x 5 → v 5
(2026-12-26 사용자 결정 "응 그렇게 진행해줘" — 검증 전달, LOG_impl 이어서 187) 대상 함수 자신의 storage 참조 파라미터를 거치는 접근이 있는데 가리킬 곳을
고르지 않으면 해석하지 않고 StorageParamUnbound 로 멈춘다(예전의 "따로 된 자리" 해석을 거둠). 그래서 기대가 바뀐 것:
  P2·P5·P6 은 라이브러리 대상(가리킬 곳 후보 없음)이라 멈춤 — 값 기대(forge)는 이제 엔진에서 볼 수 없다. 칸 모양(P1·P3·P4)은 그대로.
  P8 (c3)·(s2) 고르지 않음 → 멈춤. 고른 꼴(P7·P8 (ㄱ)·(c1)·(c2)·(c2')·(s1))은 그대로.
(2026-12-26 사용자 결정 date 16:29:45 이전 "응 그렇게 미지원으로 하고 회귀에 같이 넣자" — 검증 전달, LOG_impl 이어서 190) 대상 함수 자신의 storage 참조
파라미터는 전부 미지원 — 그 파라미터를 쓰면 입력과 상관없이 멈추고, 가리킬 곳 고르기(위치 입력)를 지웠다. 그래서 다시 바뀐 것:
  P7·P8 (ㄱ)·(c1)·(c2)·(c2')·(s1)(위치 입력을 준 꼴) → 모두 StorageParamUnbound. P3 의 칸 `a` 는 가리킬 곳 칸이 아니라 배열 칸.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_param_dyn_array.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — " + str(extra)[:400]))
    fails += 0 if ok else 1


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library L {
    struct D {
        uint64[] heap;
        uint64[3] fx;
        uint32 n;
    }
    function g(D storage self, uint256 i) internal view returns (uint64) {
        uint64 v = self.heap[i];
        return v;
    }
    function h(uint64[] storage a, uint256 i) internal view returns (uint64) {
        uint64 v = a[i];
        return v;
    }
    function s(D storage self, uint256 i) internal view returns (uint64) {
        uint64 v = self.fx[i];
        return v;
    }
    function hl(uint64[] storage a) internal view returns (uint64) {
        uint64 v = a[a.length - 1];
        return v;
    }
}
"""
SRC8 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K {
    struct S {
        uint256 x;
    }
    uint64[] arr;
    S s0;
    function h(uint64[] storage a, uint256 i) internal view returns (uint64) {
        uint64 v = a[i];
        return v;
    }
    function h2(uint64[] storage a, uint256 i) internal view returns (uint64) {
        uint64 w = arr[0];
        uint64 v = a[i];
        return v + w;
    }
    function k(S storage p) internal view returns (uint256) {
        uint256 v = p.x;
        return v;
    }
}
"""
SRC7 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K {
    uint64[] arr;
    function h(uint64[] storage a, uint256 i) internal view returns (uint64) {
        uint64 v = a[i];
        return v;
    }
}
"""
MINHEAP = os.path.join(os.path.dirname(__file__), "param_dyn_array", "MinHeapCopy.sol")


from Utils.Errors import StorageParamUnbound  # noqa: E402


def run(src, contract, func, inputs=None):
    """반환 (칸, 출구 상태 | StorageParamUnbound, 오류)."""
    s = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        s.analyze(slice_solidity(src), contract=contract, func=func)
        st = s.structure(contract=contract, func=func)
        try:
            ev = s.evaluate(inputs, contract=contract, func=func) if inputs is not None else None
        except StorageParamUnbound as e:
            return {d.key: d for d in st.debug_slots}, e, None
    slots = {d.key: d for d in st.debug_slots}
    if ev is None:
        return slots, None, None
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message for d in ev.diagnostics if d.severity == "error"]
    return slots, ex, errs


d, _ex, _e = run(SRC, "L", "g")
check("P1 칸 self.heap 이 배열 칸(원소 목록)", "self.heap" in d and d["self.heap"].valueKind == "array" and (d["self.heap"].arrayElements or {}).get("dynamic"),
      sorted(d))
check("P1 원소 칸 없음", not any(k.startswith("self.heap[") for k in d), sorted(d))
_d, ex, errs = run(SRC, "L", "g", {"i": iv(1), "self.heap[0]": iv(10), "self.heap[1]": iv(20)})
check("P2 라이브러리 대상 L.g — 가리킬 곳 후보 없음 → StorageParamUnbound(self)", isinstance(ex, StorageParamUnbound) and ex.params == ["self"], (ex, errs))
d, _ex, _e = run(SRC, "L", "h")
check("P3 storage 파라미터 자체가 동적 배열 → 배열 칸 a(원소 목록)·원소 칸 없음(27-23, 이어서 190 가리킬 곳 칸 없음)",
      "a" in d and d["a"].valueKind == "array" and (d["a"].arrayElements or {}).get("dynamic") and not any(k.startswith("a[") for k in d),
      [(k, v.valueKind, v.arrayElements) for k, v in d.items()])
_d, ex, errs = run(SRC, "L", "h", {"i": iv(1), "a[0]": iv(10), "a[1]": iv(20)})
check("P6 라이브러리 대상 L.h(a 가 동적 배열) → StorageParamUnbound(a)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], (ex, errs))
d, ex, errs = run(SRC, "L", "hl", {"a[0]": iv(7)})
check("P6 hl: 칸 a 하나(원소 칸 없음) 그대로, 해석은 StorageParamUnbound(a)", "a" in d and not any(k.startswith("a[") for k in d) and isinstance(ex, StorageParamUnbound),
      (sorted(d), ex, errs))
d7, ex, errs = run(SRC7, "K", "h", {"i": iv(1), "a": {"t": "location", "path": "arr"}, "arr[0]": iv(10), "arr[1]": iv(20)})
check("P7 위치 입력(a = arr)을 넣어도 → StorageParamUnbound(a)(이어서 190 — 입력과 상관없이)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], (sorted(d7), ex, errs))
LOC = {"t": "location", "path": "arr"}


def run_ev(func, inputs):
    s_ = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        s_.analyze(slice_solidity(SRC8), contract="K", func=func)
        s_.structure(contract="K", func=func)
        try:
            ev_ = s_.evaluate(inputs, contract="K", func=func)
        except StorageParamUnbound as e:
            return e, None, None
    ex_ = next(n for n in ev_.cfg.nodes if n.id == ev_.cfg.exit).state or {}
    return ex_, [d for d in ev_.diagnostics if d.severity == "error"], ev_.appliedInputs


ex, ds, ap = run_ev("h", {"a": LOC, "i": iv(1), "a[0]": iv(10), "a[1]": iv(20)})
check("P8 (ㄱ) 위치 입력 a = arr + a[0]·a[1] → StorageParamUnbound(a)(이어서 190)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], ex)
ex, ds, ap = run_ev("h2", {"a": LOC, "i": iv(1), "arr[0]": iv(10), "arr[1]": iv(20)})
check("P8 (c1) 위치 입력 a = arr + arr 칸 → StorageParamUnbound(a)(이어서 190)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], ex)
ex, ds, ap = run_ev("h2", {"a": LOC, "i": iv(1), "arr[0]": iv(10), "arr[1]": iv(20), "a[0]": iv(99), "a[1]": iv(99)})
check("P8 (c2) 위치 입력 + 겹치지 않는 입력 → StorageParamUnbound(a)(이어서 190 — 예전엔 Contradictory 진단)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], ex)
ex, ds, ap = run_ev("h2", {"a": LOC, "i": iv(1), "arr[0]": iv(10), "arr[1]": iv(20), "a[1]": iv(15, 25)})
check("P8 (c2') 위치 입력 + 겹치는 범위 → StorageParamUnbound(a)(이어서 190)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], ex)
ex, ds, ap = run_ev("h2", {"i": iv(1), "arr[0]": iv(10), "arr[1]": iv(20), "a[0]": iv(1), "a[1]": iv(2)})
check("P8 (c3) 고르지 않음 → StorageParamUnbound(a)(예전: 별도 칸)", isinstance(ex, StorageParamUnbound) and ex.params == ["a"], ex)
ex, ds, ap = run_ev("k", {"p": {"t": "location", "path": "s0"}, "p.x": iv(5)})
check("P8 (s1) 위치 입력 p = s0 + p.x 5 → StorageParamUnbound(p)(이어서 190)", isinstance(ex, StorageParamUnbound) and ex.params == ["p"], ex)
ex, ds, ap = run_ev("k", {"p.x": iv(5)})
check("P8 (s2) 고르지 않음 p.x 5 → StorageParamUnbound(p)(예전: 별도 칸)", isinstance(ex, StorageParamUnbound) and ex.params == ["p"], ex)
d, _ex, _e = run(SRC, "L", "s")
check("P4 정적 배열 멤버는 원소 칸 그대로(self.fx[i])", "self.fx[i]" in d and "self.fx" not in d, sorted(d))
MH = open(MINHEAP, encoding="utf-8").read()
d, ex, errs = run(MH, "MinHeap", "popFromHeap", {"self.heapSize": iv(2), "self.heap[0]": iv(5), "self.heap[1]": iv(9)})
check("P5 MinHeap 칸 self.heap 배열·원소 칸 없음", "self.heap" in d and d["self.heap"].valueKind == "array" and not any(k.startswith("self.heap[") for k in d), sorted(d))
check("P5 MinHeap.popFromHeap 은 라이브러리 대상 → StorageParamUnbound(self)(데이터셋 꼴 — 이제 지원 안 됨으로 셈)", isinstance(ex, StorageParamUnbound) and ex.params == ["self"], (ex, errs))
print("FAILS", fails)
sys.exit(1 if fails else 0)
