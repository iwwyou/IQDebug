# -*- coding: utf-8 -*-
"""(2026-12-26, LOG_impl I-2026-12-24-218 이어서 189 — w24 FlashLoanLogic.executeFlashLoan 칸 도출 고정점 실패의 작은 재현)
view interface 조회의 결과(설계 IRETURN_WHOLE_DESIGN 2.3-3 — 칸 도출이 자리표시 글로 들고 다님)가 반복문 안에서 다시 걷는 callee 안에서
mapping 열쇠로 쓰이면, 예전 판(자리표시 정체 = (문맥, 식))은 바퀴마다 새 문맥 → 새 자리표시 → 새 열쇠의 약한 쓰기 기록이 쌓여 Γ 가 서지 않았다
(StartNames.run "고정점이 200 바퀴 안에 서지 않음", 바퀴마다 메모리 증가). 기대값은 설계 글에서 손으로 적었다(엔진 출력에서 옮기지 않음).
  L1  callee 안 `m[o.price(a)] += 1`, 대상의 반복문이 그 callee 를 부름 — 칸 도출이 끝난다(예외 없음)
  L2  조회 자리는 소스 자리 하나라 IReturn 칸은 `o.price` 조회 하나(설계 2.3-1 "한 자리가 여러 문맥 사슬로 닿아도 slot 은 하나")
  L3  그 결과가 열쇠에 든 칸은 `m[<그 IReturn 칸 키>]` 하나(설계 2.3-3 "결과의 이름이 그 slot 의 키다") — 칸 글에 내부 표시가 없다
  L4  같은 callee 를 반복 밖에서 다른 인자로 한 번 더 부르면(사슬이 다름) 조회 자리는 여전히 소스 자리 하나지만 인자가 달라 칸이 갈릴 수 있다 —
      어떤 경우든 칸 도출이 끝나고 열쇠 칸은 IReturn 칸 키마다 하나(§162 "인자가 다르면 다른 slot")
  L5  안쪽 조회 결과가 바깥 조회의 인자(`o.price(address(o.base(a)))`) — 끝나고, 칸 글에 내부 표시가 없다
  LA  (검증 회신 3(a) (A)) 앞 바퀴의 인자 글이 넓힌 뒤 바뀌는 꼴(`a = b` 로 들어가 바퀴 끝에 `a = list[i]`) — 앞 바퀴 자리표시가 남아
      출구 불변식(InternalMarkerLeak)에 걸리지 않고 끝난다, 열쇠 칸 = IReturn 칸 키마다 하나
  LB  (같은 회신 (B)) 같은 조회식이 두 사슬로 — 반복 밖 `g(b)`(이름 있음 o.price(b)) 와 반복 안 `g(a)`(바퀴마다 인자가 바뀜) — 한 자리표시가
      두 칸 키로 풀려 SiteNameConflict 로 멈추지 않고 끝난다, 열쇠 칸 = IReturn 칸 키마다 하나
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_site_tok_loop.py (몇 초)"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — " + str(extra)[:600]))
    fails += 0 if ok else 1


HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IO {
    function price(address a) external view returns (uint256);
    function base(address a) external view returns (uint160);
}
contract L {
    mapping(uint256 => uint256) m;
    IO o;
    address[] list;
%s
}
"""
B1 = """    function g(address a) internal {
        m[o.price(a)] += 1;
    }
    function f(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            g(list[i]);
        }
    }"""
B4 = """    function g(address a) internal {
        m[o.price(a)] += 1;
    }
    function f(uint256 n, address b) public {
        for (uint256 i = 0; i < n; i++) {
            g(list[i]);
        }
        g(b);
    }"""
B5 = """    function g(address a) internal {
        m[o.price(address(o.base(a)))] += 1;
    }
    function f(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            g(list[i]);
        }
    }"""


def run(body):
    """칸 목록 | 예외."""
    s = engine_api.EngineSession()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s.analyze(slice_solidity(HEAD % body), contract="L", func="f")
            st = s.structure(contract="L", func="f")
    except Exception as e:  # noqa: BLE001 — 고정점 실패(RuntimeError) 등을 그대로 보인다
        return e
    return list(st.debug_slots)


def marker(t):
    return engine_api.leaked_marker(t)


print("[L1–L3] 반복문 안에서 다시 걷는 callee 의 view 조회 결과가 mapping 열쇠")
r = run(B1)
check("L1 칸 도출이 끝난다(예외 없음)", not isinstance(r, Exception), repr(r)[:400])
if not isinstance(r, Exception):
    ir = [d.key for d in r if d.kind == "IReturn" and ".price(" in d.key]
    mk = [d.key for d in r if d.key.startswith("m[")]
    check("L2 IReturn 칸은 o.price 조회 하나", len(ir) == 1, sorted(d.key for d in r))
    check("L3 열쇠 칸은 m[<그 IReturn 칸 키>] 하나", len(ir) == 1 and mk == ["m[%s]" % ir[0]], (ir, mk))
    check("L3 칸 글에 내부 표시가 없다", not any(marker(d.key) for d in r), [d.key for d in r if marker(d.key)])
print("[L4] 같은 callee 를 반복 안과 반복 밖(다른 인자)에서")
r = run(B4)
check("L4 칸 도출이 끝난다(예외 없음)", not isinstance(r, Exception), repr(r)[:400])
if not isinstance(r, Exception):
    ir = sorted(d.key for d in r if d.kind == "IReturn" and ".price(" in d.key)
    mk = sorted(d.key for d in r if d.key.startswith("m["))
    check("L4 열쇠 칸 = IReturn 칸 키마다 하나", mk == sorted("m[%s]" % k for k in ir) and len(ir) >= 1, (ir, mk))
    check("L4 칸 글에 내부 표시가 없다", not any(marker(d.key) for d in r), [d.key for d in r if marker(d.key)])
print("[L5] 안쪽 조회 결과가 바깥 조회의 인자")
r = run(B5)
check("L5 칸 도출이 끝난다(예외 없음)", not isinstance(r, Exception), repr(r)[:400])
if not isinstance(r, Exception):
    check("L5 칸 글에 내부 표시가 없다", not any(marker(d.key) for d in r), [d.key for d in r if marker(d.key)])
    mk = [d.key for d in r if d.key.startswith("m[")]
    check("L5 열쇠 칸은 하나", len(mk) == 1, sorted(d.key for d in r))
BA = """    function g(address a) internal {
        m[o.price(a)] += 1;
    }
    function f(uint256 n, address b) public {
        address a = b;
        for (uint256 i = 0; i < n; i++) {
            g(a);
            a = list[i];
        }
    }"""
BB = """    function g(address a) internal {
        m[o.price(a)] += 1;
    }
    function f(uint256 n, address b) public {
        g(b);
        address a = b;
        for (uint256 i = 0; i < n; i++) {
            g(a);
            a = list[i];
        }
    }"""
for tag, body in (("LA", BA), ("LB", BB)):
    print("[%s]" % tag)
    r = run(body)
    check("%s 칸 도출이 끝난다(예외 없음)" % tag, not isinstance(r, Exception), "%s: %s" % (type(r).__name__, str(r)[:400]))
    if not isinstance(r, Exception):
        ir = sorted(d.key for d in r if d.kind == "IReturn" and ".price(" in d.key)
        mk = sorted(d.key for d in r if d.key.startswith("m["))
        check("%s 열쇠 칸 = IReturn 칸 키마다 하나" % tag, len(ir) >= 1 and mk == sorted("m[%s]" % k for k in ir), (ir, mk))
        check("%s 칸 글에 내부 표시가 없다" % tag, not any(marker(d.key) for d in r), [d.key for d in r if marker(d.key)])
        if tag == "LB":
            check("LB 반복 밖 g(b) 의 조회는 이름 있는 칸 o.price(b)(설계 2.3-1 — 키 글이 같으면 한 slot)", "o.price(b)" in ir, ir)
print()
print("FAILED - %d" % fails if fails else "ALL PASSED")
sys.exit(1 if fails else 0)
