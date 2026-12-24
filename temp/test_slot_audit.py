# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-31; v23 사본 2026-12-23 — SLOT_COVERAGE_DEFINITION §8 로 다시 씀) 칸 덮기 감사(EngineSession.slot_audit, evaluation/SLOT_COVERAGE_DEFINITION.md §4) — 회귀.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_slot_audit.py
- 덮이는 접근은 dropped_ 가 없다(상태변수·동적 배열·storage 파라미터 묶임 27-26·옮길 수 없는 전체 칸)
- 아직 버려지는 자리를 감사가 잡는다: 옮길 수 없는 위치로 초기화한 callee 지역 storage 포인터(VERIFY_I-2026-12-11-29 §6)
- 감사 기록은 칸 목록을 바꾸지 않는다
- (2026-12-12, LOG_impl I-35) G1 이름 있는 storage 반환 = 지역 포인터, G2 옮길 수 없는 초기화식의 포인터는 뿌리 전체 칸,
  G3 Yul `.slot` 유래 포인터 = covered_by_runtime_unsupported, 일부 묶음만 옮긴 포인터도 기록, callee 안 getter 사각 고정
- (2026-12-15, LOG_impl I-144) 포인터를 포인터(의 접근)에 묶는 꼴(I39) = 묶음을 전이적으로 옮김: 깊이 0·callee 모두 칸,
  옮길 수 없는 키면 뿌리 전체 칸(G2), 서로 닿는 순환은 예전처럼 버려짐(감사가 잡음)
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api  # noqa
from Dependencies.main import slice_solidity  # noqa

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library SS {
    struct AddressSlot {
        address value;
    }
    function getAddressSlot(bytes32 slot) internal pure returns (AddressSlot storage r) {
        assembly {
            r.slot := slot
        }
    }
}
library SafeM {
    function add(uint256 a, uint256 b) internal pure returns (uint256) {
        return a + b;
    }
}
library ESet {
    struct UintSet {
        mapping(uint256 => bool) m;
    }
    function add(UintSet storage s, uint256 v) internal returns (bool) {
        s.m[v] = true;
        return true;
    }
}
contract X {
    using SafeM for uint256;
    using ESet for ESet.UintSet;
    ESet.UintSet uset;
    bytes32 internal constant SLOT_I = 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc;
    struct Q {
        uint256 a;
        uint256 b;
    }
    uint256[] values;
    mapping(uint256 => uint256[]) lu;
    mapping(uint256 => Q) qm;
    uint256 public total;
    mapping(uint256 => uint256) public mp;
    function plain(uint256 k) external view returns (uint256) {
        return values[k] + total + qm[k].a;
    }
    function sR(uint256 k) external view returns (uint256) {
        return _sg(k);
    }
    function _sg(uint256 k) internal view returns (uint256) {
        uint256 c = k;
        c += 1;
        return _sh(lu[c]);
    }
    function _sh(uint256[] storage arr) internal view returns (uint256) {
        return arr[0];
    }
    function ptr(uint256 k) external view returns (uint256) {
        return _pg(k);
    }
    function _pg(uint256 k) internal view returns (uint256) {
        uint256 c = k;
        c += 1;
        uint256[] storage p = lu[c];
        return p[0];
    }
    function ptrOk(uint256 k) external view returns (uint256) {
        uint256[] storage p = lu[k];
        return p[0];
    }
    function viaRet(uint256 k) external view returns (uint256) {
        return _getq(k).a;
    }
    function _getq(uint256 k) internal view returns (Q storage) {
        return qm[k];
    }
    function nr(uint256 k) external {
        _nr(k);
    }
    function _nr(uint256 k) internal returns (Q storage q) {
        q = qm[k];
        q.a += 1;
    }
    function pc(uint256 k) external view returns (uint256) {
        Q storage p = _getq(k);
        return _hq(p);
    }
    function _hq(Q storage x) internal view returns (uint256) {
        return x.a;
    }
    function gt() external view returns (uint256) {
        return this.total();
    }
    function gm(uint256 k) external view returns (uint256) {
        return this.mp(k);
    }
    function mix(uint256 k) external view returns (uint256) {
        return _mx(k);
    }
    function _mx(uint256 k) internal view returns (uint256) {
        uint256 c = k;
        c += 1;
        Q storage p = qm[k];
        if (k > 1) {
            p = _getq(c);
        }
        return p.a;
    }
    function alias(uint256 k) external view returns (uint256) {
        return _al(k);
    }
    function _al(uint256 k) internal view returns (uint256) {
        Q storage p = qm[k];
        Q storage r = p;
        return r.b;
    }
    function ys(uint256 k) external view returns (uint256) {
        Q storage p = _slotOf(k);
        return p.a;
    }
    function _slotOf(uint256 k) internal pure returns (Q storage q) {
        assembly {
            q.slot := k
        }
    }
    function ys2(uint256 k) external view returns (uint256) {
        Q storage p = _wrap(k);
        return p.b;
    }
    function _wrap(uint256 k) internal pure returns (Q storage) {
        return _slotOf(k);
    }
    function ys3(uint256 k) external view returns (uint256) {
        return _wrap(k).b;
    }
    function ys4(uint256 k) external view returns (uint256) {
        Q storage p = _wrapN(k);
        return p.a;
    }
    function _wrapN(uint256 k) internal pure returns (Q storage s) {
        s = _slotOf(k);
    }
    function ys5() external view returns (address) {
        return SS.getAddressSlot(SLOT_I).value;
    }
    function nr2(uint256 k) external view returns (uint256) {
        return _getN(k).a;
    }
    function _getN(uint256 k) internal view returns (Q storage q) {
        q = qm[k];
    }
    function sp(uint256 k) external view returns (uint256) {
        return _hN(_getN(k));
    }
    function _hN(Q storage p) internal view returns (uint256) {
        return p.b;
    }
    function cgt() external view returns (uint256) {
        return _cg();
    }
    function _cg() internal view returns (uint256) {
        return this.total();
    }
    struct R {
        bool v;
        uint256 w;
    }
    struct P {
        uint256 id;
        mapping(uint256 => R) rs;
    }
    mapping(uint256 => P) pm;
    function gv(uint256 pid, uint256 u) external view returns (bool) {
        P storage p = pm[pid];
        R storage r = p.rs[u];
        return r.v;
    }
    function gvc(uint256 pid, uint256 u) external view returns (bool) {
        return _gv(pid, u);
    }
    function _gv(uint256 pid, uint256 u) internal view returns (bool) {
        P storage p = pm[pid];
        R storage r = p.rs[u];
        return r.v;
    }
    function gu(uint256 pid) external view returns (bool) {
        return _gu(pid);
    }
    function _gu(uint256 pid) internal view returns (bool) {
        uint256 c = pid;
        c += 1;
        P storage p = pm[pid];
        R storage r = p.rs[c];
        return r.v;
    }
    function cy(uint256 k) external view returns (uint256) {
        return _cy(k);
    }
    function _cy(uint256 k) internal view returns (uint256) {
        Q storage p = qm[k];
        Q storage r = p;
        p = r;
        return r.b;
    }
    function _recS(uint256 k, uint256 d) internal view returns (Q storage) {
        if (d == 0) {
            return qm[k];
        }
        return _recS(k, d - 1);
    }
    function skr(uint256 k) external view returns (uint256) {
        Q storage p = _recS(k, 1);
        return p.a;
    }
    function _getQ2(uint256 k) internal view returns (Q storage) {
        return qm[k];
    }
    function fvr(uint256 k) external view returns (uint256) {
        function(uint256) internal view returns (Q storage) fp = _getQ2;
        Q storage p = fp(k);
        return p.a;
    }
    function nk(uint256 i) external view returns (uint256) {
        return mp[values[i]];
    }
    function su(uint256 i) external view returns (uint256) {
        return i.add(1);
    }
    function dc(uint256 k) external view returns (uint256) {
        if (k > 0) {
            return 1;
        }
        return 2;
        uint256 z = qm[k].a;
        return z;
    }
}
"""


def audit(func, ptypes):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        s.set_target_param_types(ptypes)
        st = s.structure(contract="X", func=func)
    return s.slot_audit(), sorted(x.key for x in st.debug_slots)


def getter_stops(func, ptypes):
    """(v23 사본) 자기 호출 getter 를 해석하면 "no function of that name" 으로 멈추는가(I95)."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="X", func=func)
            s.set_target_param_types(ptypes)
            s.structure(contract="X", func=func)
            ev = s.evaluate({}, contract="X", func=func)
    except Exception as e:                      # noqa: BLE001
        return "no function of that name" in str(e)
    return any("no function of that name" in str(d.message) for d in (ev.diagnostics or []))


fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def dropped(a):
    """(v23 감사 §8) 불변식 위반 — 위치를 모르는 storage 참조를 거친 읽기(unknown_location)와 StartFlow 가 남기지 않은 접근(unrecorded)."""
    return [r for r in a if r["kind"] in ("unknown_location", "unrecorded")]


KINDS = {"slot", "whole", "global", "param_root", "not_input", "container", "write_no_read", "location_only", "spurious_binding",
         "covered_by_runtime_unsupported", "unknown_location", "unrecorded", "dead_code", "ireturn"}


def of(a, kind, detail=None, text=None):
    return [r for r in a if r["kind"] == kind and (detail is None or r.get("detail") == detail) and (text is None or r["text"] == text)]


def common(fn, a, sl):
    """모든 함수: 버려짐 없음, kind 는 §8 의 것만, slot 기록이 가리키는 칸은 칸 목록에 있다(배열 원소는 배열 칸이 덮음)."""
    check(fn + ": 버려짐(unknown_location·unrecorded) 없음", not dropped(a), dropped(a))
    check(fn + ": kind 는 §8 의 것만", {r["kind"] for r in a} <= KINDS, sorted({r["kind"] for r in a} - KINDS))
    miss = [r["detail"] for r in of(a, "slot") if r["detail"] not in sl and not any(str(r["detail"]).startswith(s + "[") for s in sl)]
    check(fn + ": slot 기록의 칸은 칸 목록에 있다", not miss, (miss, sl))


def engine_skipped(func, ptypes):
    """(2026-12-24, DECISIONS 58) evaluate 가 전용 예외 SkippedCallStorageRef 로 멈추면 그 까닭(why), 아니면 None."""
    from Utils.Errors import SkippedCallStorageRef
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="X", func=func)
            s.set_target_param_types(ptypes)
            s.structure(contract="X", func=func)
            s.evaluate({}, contract="X", func=func)
    except Exception as e:                      # noqa: BLE001
        c = e
        while c is not None and not isinstance(c, SkippedCallStorageRef):
            c = c.__cause__ or c.__context__
        return c.why if c is not None else ("other: " + type(e).__name__)
    return None


def engine_stops(func, ptypes, words):
    """(v23 사본) evaluate 가 그 문구로 멈추는가."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="X", func=func)
            s.set_target_param_types(ptypes)
            s.structure(contract="X", func=func)
            ev = s.evaluate({}, contract="X", func=func)
    except Exception as e:                      # noqa: BLE001
        return words in str(e)
    return any(words in str(d.message) for d in (ev.diagnostics or []))


if __name__ == "__main__":
    # (v23 사본, 2026-12-23) 칸 덮기 감사를 SLOT_COVERAGE_DEFINITION §8(검증 조건부 통과 2026-12-23)로 다시 썼다 — 분류는 StartFlow 의 같은 판정 길,
    #   세는 쪽은 옛 scan 의 접근 목록(독립)과 대조해 없으면 unrecorded. 없어진 kind: entry_eq·via_call·via_storage_call·dropped_but_covered.
    #   옛 기대(전체 칸 lu·pm, 순환의 dropped_storage_ref, ys 의 covered_by_runtime_unsupported 표시)는 v23 이 바뀐 이름을 따라가고(DECISIONS 55 1층)
    #   돌려준 위치를 경로로 전파해서(§8-1 의 2) 뜻이 바뀐다. 앞 판은 IQDebug_w23_aux/before_expect/test_slot_audit_before_v23audit.py.
    print("[덮이는 접근 — 버려짐 없음, 이름 칸]")
    for fn, pt, want in (("plain", ["uint256"], {"qm[k].a", "values[k]", "total"}),
                         ("sR", ["uint256"], {"lu[k + 1][0]"}),
                         ("ptrOk", ["uint256"], {"lu[k][0]"}),
                         ("viaRet", ["uint256"], {"qm[k].a"}),
                         ("nr", ["uint256"], {"qm[k].a"}),
                         ("pc", ["uint256"], {"qm[k].a"}),
                         ("ptr", ["uint256"], {"lu[k + 1][0]"}),
                         ("nr2", ["uint256"], {"qm[k].a"}),
                         ("sp", ["uint256"], {"qm[k].b"}),
                         ("alias", ["uint256"], {"qm[k].b"}),
                         ("gv", ["uint256", "uint256"], {"pm[pid].rs[u].v"}),
                         ("gvc", ["uint256", "uint256"], {"pm[pid].rs[u].v"}),
                         ("gu", ["uint256"], {"pm[pid].rs[pid + 1].v"}),
                         ("cy", ["uint256"], {"qm[k].b"}),
                         ("mix", ["uint256"], {"qm[k].a", "qm[k + 1].a"})):
        a, sl = audit(fn, pt)
        common(fn, a, sl)
        got = {r["detail"] for r in of(a, "slot")}
        check("%s: slot 기록이 %s 를 덮는다" % (fn, sorted(want)), want <= got, (sorted(got), sl))
        check(fn + ": spurious_binding 없음(호출 자리마다 문맥이 따로 — §8-3)", not of(a, "spurious_binding"), of(a, "spurious_binding"))
    #   옛 판과 달라진 것: sR·ptr(c = k + 1 을 따라 lu[k + 1], 옛 판 전체 칸 lu), gu(pm[pid].rs[pid + 1].v, 옛 판 전체 칸 pm),
    #   cy(순환 r = p; p = r 를 고정점이 qm[k] 로 푼다, 옛 판 dropped_storage_ref), mix(p 의 두 후보 qm[k].a·qm[k + 1].a 가 다 칸)
    print("[Yul .slot 으로 정한 참조 — 해석이 멈추는 자리(§8-2 의 3)]")
    for fn, txt in (("ys", "p.a"), ("ys2", "p.b"), ("ys3", "_wrap(k).b"), ("ys4", "p.a"), ("ys5", "SS.getAddressSlot().value")):
        a, sl = audit(fn, ["uint256"] if fn != "ys5" else [])
        common(fn, a, sl)
        check("%s: %s 는 covered_by_runtime_unsupported(까닭 yul_slot)" % (fn, txt),
              bool(of(a, "covered_by_runtime_unsupported", "yul_slot", txt)), a)
    print("[자기 호출 getter — 해석이 멈춘다(I95)]")
    for fn, pt in (("gt", []), ("gm", ["uint256"]), ("cgt", [])):
        a, sl = audit(fn, pt)
        check("%s (this.x() — I95): evaluate 가 no function of that name 으로 멈춘다" % fn, getter_stops(fn, pt), (a, sl))
    print("[들어가지 않는 호출이 돌려준 storage 참조 — 해석이 멈추는 자리(I123, §8-6 의 7)]")
    for fn, why in (("skr", "recursion"), ("fvr", "variable")):
        a, sl = audit(fn, ["uint256"])
        common(fn, a, sl)
        check(fn + ": p.a 는 covered_by_runtime_unsupported(까닭 skipped_call_storage_ref)",
              bool(of(a, "covered_by_runtime_unsupported", "skipped_call_storage_ref", "p.a")), a)
        # (2026-12-24) 멈춤 문구 대신 전용 예외와 까닭을 본다 — DECISIONS 58(사용자 "전용 예외로 해야 하지 않을까 싶긴 한데 2번")
        got = engine_skipped(fn, ["uint256"])
        check(fn + ": evaluate 가 SkippedCallStorageRef(why = %s) 로 멈춘다(I123, DECISIONS 58)" % why, got == why, (fn, got))
    print("[닿지 않는 문장 — 감사 대상 아님(§8-1 의 4)]")
    a, sl = audit("dc", ["uint256"])
    common("dc", a, sl)
    check("dc: return 뒤의 qm[k].a 는 dead_code(세지 않음), 칸 아님",
          bool(of(a, "dead_code", text="qm[k].a")) and "qm[k].a" not in sl and "k" in sl, (a, sl))
    print("[독립 대조 — StartFlow 가 남기지 않은 접근은 unrecorded 로 잡힌다(§8-3)]")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func="plain")
        s.set_target_param_types(["uint256"])
        s.structure(contract="X", func="plain")
    (sflow, sroot), info = s._start_flow[0], s._start_flow[1]
    from Analyzer import StartFlow as SFm
    for c in SFm.contexts(sroot):           # 일부러 qm[k].a 의 읽기 기록을 지운다 — StartFlow 가 지나가지 못한 꼴을 흉내
        for k_ in [k_ for k_, (e, _g) in c.reads.items() if engine_api._ap_label(e) == "qm[k].a"]:
            del c.reads[k_]
    a2 = engine_api._v23_audit(sflow, sroot, info["old_audit"])
    check("지운 qm[k].a 는 unrecorded(옛 scan 목록이 센다)", any(r["kind"] == "unrecorded" and r["text"] == "qm[k].a" for r in a2),
          [(r["kind"], r["text"]) for r in a2])
    check("지우지 않은 것은 그대로(total 은 slot)", any(r["kind"] == "slot" and r["detail"] == "total" for r in a2),
          [(r["kind"], r["text"]) for r in a2])
    print("[안쪽 열쇠·디스패치]")
    a, sl = audit("nk", ["uint256"])
    common("nk", a, sl)
    check("nk: 안쪽 열쇠 values[i] 와 바깥 mp[values[i]] 가 다 slot", {"values[i]", "mp[values[i]]"} <= {r["detail"] for r in of(a, "slot")}, a)
    a, sl = audit("su", ["uint256"])
    common("su", a, sl)
    check("su: using SafeM·ESet 의 i.add(1) — 해석기 디스패치대로 SafeM.add 만 따라가 spurious_binding 0, ESet 쪽 기록 없음",
          not of(a, "spurious_binding") and "i" in sl and not any("s.m" in str(r["text"]) or "uset" in str(r["text"]) for r in a), a)

    def run_s(fn):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="X", func=fn)
            s.set_target_param_types(["uint256"])
            s.structure(contract="X", func=fn)
        return s._start_flow[0], s._start_flow[1]
    print("[독립 대조 (a) — 안쪽 열쇠 읽기 기록만 지우면 unrecorded(검증 회신 2026-12-23 의 2)]")
    (sflow, sroot), info = run_s("nk")
    for c in SFm.contexts(sroot):
        for k_ in [k_ for k_, (e, _g) in c.reads.items() if engine_api._ap_label(e) == "values[i]"]:
            del c.reads[k_]
    a3 = engine_api._v23_audit(sflow, sroot, info["old_audit"])
    check("(a) 지운 안쪽 열쇠 values[i] 는 unrecorded — 바깥 mp[values[i]] 의 기록이 안쪽을 덮지 않는다",
          any(r["kind"] == "unrecorded" and r["text"] == "values[i]" for r in a3), [(r["kind"], r["text"]) for r in a3])
    print("[독립 대조 (b) — 닿는 노드를 지나지 않은 것처럼 만들면 dead_code 가 아니라 unrecorded(검증 회신 2026-12-23 의 1)]")
    (sflow, sroot), info = run_s("plain")
    hit = None
    for c in SFm.contexts(sroot):
        for k_, (e, _g) in list(c.reads.items()):
            if engine_api._ap_label(e) == "qm[k].a":
                hit = (c, k_[0])
    c, nid = hit
    c.node_in.pop(nid, None)
    for dct in (c.reads, c.writes, c.lens, c.locuse, c.callval, c.callwhy):
        for k_ in [k_ for k_ in dct if k_[0] == nid]:
            del dct[k_]
    for k_ in [k_ for k_ in c.calls if k_[0] == nid]:
        del c.calls[k_]
    a4 = engine_api._v23_audit(sflow, sroot, info["old_audit"])
    check("(b) 그 노드의 qm[k].a 는 unrecorded(CFG 로는 닿는 노드) — dead_code 가 아니다",
          any(r["kind"] == "unrecorded" and r["text"] == "qm[k].a" for r in a4) and not any(r["kind"] == "dead_code" for r in a4),
          [(r["kind"], r["text"]) for r in a4])
    print("FAILED %d" % fails if fails else "ALL PASSED")
    sys.exit(1 if fails else 0)
