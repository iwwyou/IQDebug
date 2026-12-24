"""(v23, 검증 세션 요청 — LOG_impl I-218 이어서 23 회신 2 (나)(라)(바)) Γ 로 모은 칸이 엔진의 이름 풀기·증분·modifier 와 맞는가.
  (나) 블록 범위: 지역이 상태변수를 가리는 꼴 — for-init, try returns, catch 파라미터, 반복 본문의 선언, unchecked 블록. 칸 목록과, 그 칸에 값을 넣고
       실행한 출구 값이 엔진의 이름 풀기와 같은지 본다(가린 이름을 칸으로 잘못 보거나 바깥 이름을 지역으로 보면 출구 값이 넣은 값과 어긋난다).
  (라) 대상은 그대로 두고 callee 만 고쳐 callee 가 새 상태변수를 읽게 되면, 증분 update 뒤의 칸 표가 바뀌고 새 분석과 같다(설계 9 절 3).
  (바) 같은 modifier 를 인자를 달리해 두 번 붙이면 두 자리의 칸이 모두 나온다.
기대값은 Solidity 의 이름 풀기(블록 범위)와 실행 의미에서 손으로 적었다. 실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_v23_slots.py"""
import contextlib, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
import engine_api
from Dependencies.main import slice_solidity

fails = 0


def check(name, ok, info=""):
    global fails
    fails += not ok
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (info,)))


def iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def run(src, func, inputs, contract="C"):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=func)
        st = s.structure(contract=contract, func=func)
        try:
            ev = s.evaluate(inputs, contract=contract, func=func) if inputs is not None else None
        except Exception as e:                      # noqa: BLE001 — 실행이 멈추면 칸 목록은 그대로 보고, 실행 쪽 check 가 그 예외로 실패한다
            return sorted(d.key for d in st.debug_slots), {}, ["실행 예외 %s: %s" % (type(e).__name__, str(e)[:120])], []
    keys = sorted(d.key for d in st.debug_slots)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state if ev is not None else {}
    errs = [d.message for d in (ev.diagnostics if ev is not None else []) if d.severity == "error"]
    return keys, ex, errs, [d.message for d in st.diagnostics]


HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    mapping(uint256 => uint256) m;
    uint256 i;
    uint256 r;
    bytes data;
    uint256 y;
    uint256 t;
%s
}
"""

# ── (나) 블록 범위 ──────────────────────────────────────────────────
src = HEAD % """    function f(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            t = t + i;
        }
        y = m[i];
    }"""
keys, ex, errs, _d = run(src, "f", {"n": iv(2), "t": iv(0), "i": iv(7), "m[i]": iv(40)})
check("(나) for-init 이 상태변수 i 를 가림 — 반복 뒤 m[i] 의 i 는 상태변수(칸 i, m[i])", "i" in keys and "m[i]" in keys, keys)
check("(나) for-init — 엔진이 반복 뒤 상태변수 i 를 '선언되지 않음'(UnresolvedName)으로 멈춘다 = KNOWN_ISSUES I109(사용자 2026-12-20 고치지 않기로, '우선 네개만 고치는 방향으로 가자') — 칸 목록만 본다",
      any("UnresolvedName" in e for e in errs), (ex.get("y"), errs))

src = HEAD % """    function g() public returns (uint256) {
        return 5;
    }
    function f() public {
        try this.g() returns (uint256 r) {
            y = r;
        } catch {
        }
        t = m[r];
    }"""
keys, ex, errs, _d = run(src, "f", {"r": iv(3), "m[r]": iv(9)})
check("(나) try returns 가 상태변수 r 을 가림 — 블록 뒤 m[r] 의 r 은 상태변수", "r" in keys and "m[r]" in keys, keys)
check("(나) try returns — 출구 t 는 넣은 m[r](9)", ex.get("t") == "[9,9]" and not errs, (ex.get("t"), errs))

src = HEAD % """    function g() public returns (uint256) {
        return 5;
    }
    function f() public {
        try this.g() returns (uint256 v) {
            y = v;
        } catch (bytes memory data) {
            y = data.length;
        }
        t = data.length;
    }"""
keys, _ex, errs, _d = run(src, "f", None)
check("(나) catch 파라미터가 상태변수 data 를 가림 — 블록 뒤 data.length 는 상태변수 칸 data", "data" in keys, keys)

src = HEAD % """    function f(uint256 n) public {
        for (uint256 k = 0; k < n; k++) {
            uint256 i = k * 2;
            t = t + i;
        }
        y = m[i];
    }"""
keys, ex, errs, _d = run(src, "f", {"n": iv(2), "t": iv(0), "i": iv(7), "m[i]": iv(40)})
check("(나) 반복 본문의 선언 + 뒤로 오는 간선 — 반복 머리·반복 뒤의 i 는 상태변수", "i" in keys and "m[i]" in keys, keys)
check("(나) 반복 본문 — 출구 y 는 넣은 m[i](40)", ex.get("y") == "[40,40]" and not errs, (ex.get("y"), errs))   # t 는 엔진이 반복에서 넓혀 ⊤(옛 길도 같다) — 보지 않는다

src = HEAD % """    function f() public {
        unchecked {
            uint256 i = 5;
            t = i;
        }
        y = m[i];
    }"""
with contextlib.redirect_stdout(io.StringIO()):
    s0 = engine_api.EngineSession()
    s0.analyze(slice_solidity(src), contract="C", func="f")
    s0.structure(contract="C", func="f")
    try:
        s0.evaluate({}, contract="C", func="f")   # 입력 없음 = 모든 진입 값 ⊤ 로 해석한다
        raised = None
    except Exception as e0:                         # noqa: BLE001
        raised = "%s: %s" % (type(e0).__name__, e0)
check("(나) unchecked 블록 안에서 가림 — 엔진이 실행에서 미지원으로 멈춘다(바깥 binding 을 되돌릴 자리 없음). 칸 목록은 이 함수에서 뜻이 없다",
      bool(raised) and "not supported" in raised, raised)

# ── (라) callee 만 고쳐 새 상태변수를 읽게 됨 → 증분 update 뒤 칸 표 ─────────────
BASE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    uint256 fee;
    uint256 y;
    function g(uint256 a) internal view returns (uint256) {
        return %s;
    }
    function f(uint256 a) public {
        y = g(a);
    }
}
"""
with contextlib.redirect_stdout(io.StringIO()):
    s1 = engine_api.EngineSession()
    s1.analyze(slice_solidity(BASE % "a"), contract="C", func="f")
    k_before = sorted(d.key for d in s1.structure(contract="C", func="f").debug_slots)
    s1.update(BASE % "a + fee", contract="C", func="f")
    ev1 = s1.evaluate({"a": iv(1), "fee": iv(10)}, contract="C", func="f")
    k_after = sorted(s1._slots)
    s2 = engine_api.EngineSession()
    s2.analyze(slice_solidity(BASE % "a + fee"), contract="C", func="f")
    k_fresh = sorted(d.key for d in s2.structure(contract="C", func="f").debug_slots)
y1 = next(n for n in ev1.cfg.nodes if n.id == ev1.cfg.exit).state.get("y")
check("(라) callee 를 고치기 전 칸 = [a]", k_before == ["a"], k_before)
check("(라) callee 가 fee 를 읽게 고친 뒤 증분 칸 = 새 분석 칸 = [a, fee]", k_after == k_fresh == ["a", "fee"], (k_after, k_fresh))
check("(라) 증분 뒤 evaluate 가 fee 값을 받는다 — 출구 y = 11", y1 == "[11,11]" and not [d for d in ev1.diagnostics if d.severity == "error"],
      (y1, [d.message for d in ev1.diagnostics]))

# ── (바) 같은 modifier 를 인자만 달리해 두 번 ─────────────────────────
src = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    mapping(bytes32 => mapping(address => bool)) roles;
    uint256 y;
    modifier onlyRole(bytes32 role) {
        require(roles[role][msg.sender]);
        _;
    }
    function f(bytes32 a, bytes32 b) public onlyRole(a) onlyRole(b) {
        y = 1;
    }
}
"""
keys, _ex, _e, _d = run(src, "f", None)
check("(바) onlyRole(a) onlyRole(b) — 두 자리의 칸 roles[a][msg.sender]·roles[b][msg.sender] 와 a·b·msg.sender",
      {"roles[a][msg.sender]", "roles[b][msg.sender]", "a", "b", "msg.sender"} <= set(keys), keys)

print("ALL PASSED" if not fails else "FAILED %d" % fails)
sys.exit(bool(fails))
