# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-11·I-13) 진입 칸 키의 index 가 접근 전에 쓰이면 그 접근은 칸이 덮지 않는다 — 회귀.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_entry_cell.py
원래 재현 — 작은 계약으로 '이 입력이면 이 칸을 읽는다' 를 엔진 실행으로 확인한다.
(a) Governor 꼴: proposalCount++ 뒤 proposals[proposalCount] 접근 — 칸 키 `ids[cnt]` 는 진입 시점 cnt 인가, 접근 시점 cnt 인가?
(b) VotingEscrow 꼴: 메모리 스냅샷 o = p(쓰기 전), 원본 p.end = 0 뒤 callee 에 (o, p) — 칸 sc[...] 키가 무엇을 가리키나?
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa
import make_cases as MC  # noqa
from Dependencies.main import slice_solidity  # noqa

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    struct Bal {
        uint256 amount;
        uint256 end;
    }
    mapping(address => Bal) ob;
    mapping(uint256 => int256) sc;
    uint256 cnt;
    mapping(uint256 => uint256) ids;
    function w() external {
        Bal storage p = ob[msg.sender];
        Bal memory old = p;
        p.end = 0;
        _cp(old, p);
    }
    function _cp(Bal memory o, Bal memory n) internal view {
        int256 a = sc[o.end];
        require(a == 90);
        if (n.end != 0) {
            require(sc[n.end] == 5);
        }
    }
    function w2() external {
        Bal storage p = ob[msg.sender];
        Bal memory old = p;
        p.end = 5;
        _cp(old, p);
    }
    function g3() external view {
        require(ids[cnt] == 0);
    }
    function g4() external {
        cnt++;
        ids[cnt] = 1;
    }
    function g1() external {
        cnt++;
        uint256 id = cnt;
        require(ids[id] == 0);
        ids[id] = id;
    }
    function g2() external {
        cnt++;
        require(ids[cnt] == 0);
        ids[cnt] = cnt;
    }
}
"""
A = {"t": "address", "id": 0x10001}
iv = lambda a: {"t": "interval", "lo": str(a), "hi": str(a)}


def run(func, iq=None):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        s.set_target_param_types([])
        st = s.structure(contract="X", func=func)
        slots = {x.key: x for x in st.debug_slots}
        ex = errs = None
        if iq is not None:
            ev = s.evaluate(iq, contract="X", func=func)
            ex = MC._exit_kind(ev.cfg)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return slots, ex, errs


def show(func):
    sl, _, _ = run(func)
    print("[%s] 칸:" % func)
    for k, s in sorted(sl.items()):
        print("   %-40s requiresIndex=%s entryKey=%s varMode=%s reason=%s distinctFrom=%s" % (
            k, s.requiresIndex, s.entryKey, s.varMode, (s.varModeReason or "")[:40], getattr(s, "distinctFrom", None)))
    return sl


fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


if __name__ == "__main__":
    print("[직접 키 + index 가 접근 전에 쓰임 → 전체 칸이 남는다]")
    sl, _, _ = run("g2")
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 19) 27-22 의 판정을 3층이 대신한다(DECISIONS 55) — 먼저 쓴 cnt 를 따라 시작 식 cnt + 1 로 적는다
    check("g2 (cnt++ 뒤 ids[cnt] 읽기): 칸 ids[cnt + 1], 전체 칸 ids 없음", "ids[cnt + 1]" in sl and "ids" not in sl, sorted(sl))
    sl, _, _ = run("w2")
    check("w2 (p.end = 5 뒤 callee 의 sc[n.end] 읽기): 전체 칸 sc 가 있다", "sc" in sl, sorted(sl))
    sl, _, _ = run("w")
    check("w (p.end = 0 뒤, 분기로 막힌 sc[n.end] 포함): 전체 칸 sc 가 있다(정적으로는 막힘을 모른다 — 보수)", "sc" in sl, sorted(sl))
    print("[접근 전에 쓰임이 없으면 그대로]")
    sl, _, _ = run("g3")
    check("g3 (쓰기 없이 ids[cnt] 읽기): 전체 칸 없음, ids[cnt] 변수 방식", "ids" not in sl and sl.get("ids[cnt]") is not None
          and sl["ids[cnt]"].varMode, sorted(sl))
    _, ex, errs = run("g3", {"cnt": iv(20), "ids[cnt]": iv(7)})
    check("g3 실행: ids[cnt]=7 → require 실패 → %s" % ex, ex == "normal_exit_unreachable" and not errs, (ex, errs))
    print("[스냅샷 읽기의 값은 진입 칸에서 온다]")
    base = {"msg.sender": A, "ob[msg.sender].amount": iv(1), "ob[msg.sender].end": iv(70)}
    for v, want in ((90, "normal_exit_may_reach"), (91, "normal_exit_unreachable")):
        _, ex, errs = run("w", {**base, "sc[ob[msg.sender].end]": iv(v)})
        check("w 실행: sc[ob[msg.sender].end]=%d → %s" % (v, ex), ex == want and not errs, (ex, errs))
    print("[쓰기만 하는 왼쪽은 대상 아님]")
    sl, _, _ = run("g4")
    check("g4 (cnt++ 뒤 ids[cnt] = 1 — 쓰기만): 전체 칸 ids 없음", "ids" not in sl and "cnt" in sl, sorted(sl))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    sl, _, _ = run("g1")
    # (v23 사본, 검증 승인 2026-12-23) 지역 id = cnt(먼저 cnt++) 를 따라 ids[cnt + 1] — 반복 변수가 아니라 requiresIndex 없음(55 1층·3층)
    check("g1 (바꿔 쓴 키 경로): 칸 ids[cnt + 1](requiresIndex 없음), 전체 칸 ids 없음",
          sl.get("ids[cnt + 1]") is not None and not sl["ids[cnt + 1]"].requiresIndex and "ids" not in sl, sorted(sl))
    print("FAILED %d" % fails if fails else "ALL PASSED")
    sys.exit(1 if fails else 0)
