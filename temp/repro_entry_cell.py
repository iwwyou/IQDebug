# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-11) I-2026-12-11-05 의심점 재현 — 작은 계약으로 '이 입력이면 이 칸을 읽는다' 를 엔진 실행으로 확인한다.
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


sl = show("w")
base = {"msg.sender": A, "ob[msg.sender].amount": iv(1), "ob[msg.sender].end": iv(70)}
for k in sorted(sl):
    if k.startswith("sc"):
        for v in (90, 91):
            _, ex, errs = run("w", {**base, k: iv(v)})
            print("   w: %s = %d → %s %s" % (k, v, ex, errs or ""))

sl = show("w2")
for v in (90, 91):
    _, ex, errs = run("w2", {**base, "sc[ob[msg.sender].end]": iv(v)})
    print("   w2: sc[ob[msg.sender].end] = %d → %s %s" % (v, ex, errs or ""))
for f in ("g1", "g2", "g3"):
    sl = show(f)
    for k in sorted(sl):
        if k.startswith("ids"):
            for v in (0, 7):
                _, ex, errs = run(f, {"cnt": iv(20), k: iv(v)})
                print("   %s: cnt=20, %s = %d → %s %s" % (f, k, v, ex, errs or ""))
