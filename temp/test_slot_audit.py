# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-31) 칸 덮기 감사(EngineSession.slot_audit, evaluation/SLOT_COVERAGE_DEFINITION.md §4) — 회귀.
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
contract X {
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
}
"""


def audit(func, ptypes):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="X", func=func)
        s.set_target_param_types(ptypes)
        st = s.structure(contract="X", func=func)
    return s.slot_audit(), sorted(x.key for x in st.debug_slots)


fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def dropped(a):
    return [r for r in a if r["kind"] in ("dropped_storage_ref", "dropped_other")]   # dropped_but_covered 는 칸 단위로 덮임


if __name__ == "__main__":
    print("[덮이는 접근 — dropped 없음]")
    a, sl = audit("plain", ["uint256"])
    kinds = {r["kind"] for r in a}
    check("plain: dropped 없음, 칸·배열 칸 기록", not dropped(a) and {"slot", "container"} <= kinds, a)
    a, sl = audit("sR", ["uint256"])
    check("sR (27-26 storage 파라미터 묶임): dropped 없음, whole 기록", not dropped(a) and any(r["kind"] == "whole" for r in a), a)
    a, sl = audit("ptrOk", ["uint256"])
    check("ptrOk (옮길 수 있는 지역 포인터): dropped 없음", not dropped(a), a)
    a, sl = audit("viaRet", ["uint256"])
    check("viaRet (storage 참조를 돌려주는 호출 뒤 .a): dropped 아님(via_storage_call), qm[k] 칸 있음",
          not dropped(a) and any(r["kind"] == "via_storage_call" for r in a) and any(k.startswith("qm[k]") for k in sl), (a, sl))
    a, sl = audit("nr", ["uint256"])
    check("nr (이름 있는 storage 반환 q = qm[k]; q.a += 1 — G1, I-35): q 를 거친 접근이 칸(slot qm[k].a)으로 옮겨진다, 버려짐 기록 없음",
          not dropped(a) and not any(r["kind"] == "dropped_but_covered" for r in a)
          and any(r["kind"] == "slot" and r["detail"] == "qm[k].a" for r in a) and "qm[k].a" in sl, (a, sl))
    a, sl = audit("pc", ["uint256"])
    check("pc (storage 반환 호출로 초기화한 대상 함수 지역 포인터를 _hq(p) 로 넘김 — VERIFY_I-31 §9): spurious 로 숨지 않는다",
          not any(r["kind"] == "spurious_binding" for r in a) and any(r["kind"] in ("dropped_storage_ref", "dropped_but_covered") for r in a), a)
    a, sl = audit("gt", [])
    print("    gt (this.total() — public getter) 기록:", [(r["kind"], r["text"]) for r in a], "칸:", sl)
    check("gt (this.total() public getter — VERIFY_I-31 §17): 감사 기록과 칸을 고정(아래 출력 — 칸 total 이 있어야 덮임)", "total" in sl, (a, sl))
    a, sl = audit("gm", ["uint256"])
    print("    gm (this.mp(k) — public mapping getter) 기록:", [(r["kind"], r["text"]) for r in a], "칸:", sl)
    check("gm (this.mp(k)): 감사 기록 없음(사각) — 칸은 이름 참조로 생긴 전체 칸 mp 뿐(키 칸 mp[k] 없음)",
          not a and "mp" in sl and "mp[k]" not in sl, (a, sl))
    a, sl = audit("ptr", ["uint256"])
    check("ptr (callee 지역 포인터 p = lu[c], c 옮길 수 없음 — G2, I-35): 버려짐 없음, 뿌리 전체 칸 lu(whole 기록)",
          not dropped(a) and any(r["kind"] == "whole" for r in a) and "lu" in sl, (a, sl))
    a, sl = audit("ys", ["uint256"])
    check("ys (Yul q.slot := k 로 정한 storage 반환에 묶인 포인터 — G3, I-35): covered_by_runtime_unsupported, 버려짐 없음",
          not dropped(a) and any(r["kind"] == "covered_by_runtime_unsupported" and (r["detail"] or {}).get("name") == "p" for r in a), a)
    a, sl = audit("ys2", ["uint256"])
    check("ys2 (Yul .slot 함수를 return 으로 한 번 감싼 _wrap — LockingVault _deposits 꼴, I-35): covered_by_runtime_unsupported",
          not dropped(a) and any(r["kind"] == "covered_by_runtime_unsupported" and (r["detail"] or {}).get("name") == "p" for r in a), a)
    a, sl = audit("ys3", ["uint256"])
    check("ys3 (감싼 Yul 함수 호출 뒤 바로 접근 _wrap(k).b — VERIFY_I-36 (f) 반례 1, 감사 v4): covered_by_runtime_unsupported, via_storage_call 아님",
          not dropped(a) and any(r["kind"] == "covered_by_runtime_unsupported" for r in a)
          and not any(r["kind"] == "via_storage_call" for r in a), a)
    a, sl = audit("ys4", ["uint256"])
    check("ys4 (이름 있는 storage 반환 s = _slotOf(k) 로만 감싼 _wrapN — VERIFY_I-36 (f) 반례 2, 감사 v4): covered_by_runtime_unsupported, "
          "dropped_but_covered 아님",
          not dropped(a) and any(r["kind"] == "covered_by_runtime_unsupported" and (r["detail"] or {}).get("name") == "p" for r in a)
          and not any(r["kind"] == "dropped_but_covered" for r in a), a)
    a, sl = audit("ys5", [])
    check("ys5 (이름 있는 storage 반환 + Yul r.slot — OZ StorageSlot.getAddressSlot(S).value, VERIFY_I-39 §6, 감사 v5): "
          "기록이 생기고 covered_by_runtime_unsupported, via_storage_call 아님",
          not dropped(a) and any(r["kind"] == "covered_by_runtime_unsupported" for r in a)
          and not any(r["kind"] == "via_storage_call" for r in a), a)
    a, sl = audit("nr2", ["uint256"])
    check("nr2 (이름 있는 storage 반환 q = qm[k] 의 직접 꼴 _getN(k).a — VERIFY_I-39 §6, 감사 v5): via_storage_call 기록, 칸 qm[k] 계열 있음",
          not dropped(a) and any(r["kind"] == "via_storage_call" for r in a) and any(k.startswith("qm[k]") for k in sl), (a, sl))
    a, sl = audit("sp", ["uint256"])
    check("sp (_hN(_getN(k)) — 이름 있는 storage 반환 호출을 storage 인자로 넘김, VERIFY_I-39 §6, 감사 v5·v6): spurious_binding 아님, "
          "p.b 는 dropped_but_covered(파라미터를 묶은 호출 인자가 모두 Yul 아닌 storage 반환 호출 — 지역 포인터와 같은 via_call_ok 규칙, 감사 v6, I-45), 칸 qm[k].b 있음",
          not any(r["kind"] == "spurious_binding" for r in a) and not dropped(a)
          and any(r["kind"] == "dropped_but_covered" and r["text"] == "p.b" for r in a) and "qm[k].b" in sl, (a, sl))
    a, sl = audit("cgt", [])
    print("    cgt (callee 안 this.total()) 기록:", [(r["kind"], r["text"]) for r in a], "칸:", sl)
    check("cgt (callee _cg 안의 this.total() — VERIFY_I-33 권고 1): 사각 고정 — 감사 기록도 칸 total 도 없다(말없이 full 가능, 미해결)",
          not a and "total" not in sl, (a, sl))
    print("[포인터를 포인터로 묶음 — I39 해결, LOG_impl I-144]")
    # 2026-12-15 까지는 미해결 갈래로 dropped_storage_ref·칸 qm[k].b 없음을 기대했다. I-143 재현(Governor receipt) 뒤 묶음을 전이적으로 옮긴다.
    a, sl = audit("alias", ["uint256"])
    check("alias (callee 안 r = p, p = qm[k]): 버려짐 없음, 칸 qm[k].b",
          not dropped(a) and "qm[k].b" in sl, (a, sl))
    a, sl = audit("gv", ["uint256", "uint256"])
    check("gv (깊이 0, p = pm[pid]; r = p.rs[u] — Governor receipt 꼴): 버려짐 없음, 칸 pm[pid].rs[u].v",
          not dropped(a) and "pm[pid].rs[u].v" in sl, (a, sl))
    a, sl = audit("gvc", ["uint256", "uint256"])
    check("gvc (callee 깊이 1, 같은 꼴): 버려짐 없음, 칸 pm[pid].rs[u].v",
          not dropped(a) and "pm[pid].rs[u].v" in sl, (a, sl))
    a, sl = audit("gu", ["uint256"])
    check("gu (callee 안 r = p.rs[c], c 옮길 수 없음): 버려짐 없음, 뿌리 전체 칸 pm(G2, whole 기록), 원소 칸 없음",
          not dropped(a) and any(r["kind"] == "whole" for r in a) and "pm" in sl
          and not any(k.startswith("pm[") for k in sl), (a, sl))
    print("[아직 버려지는 자리 — 감사가 잡는다]")
    a, sl = audit("cy", ["uint256"])
    d = dropped(a)
    check("cy (callee 안 r = p; p = r — 서로 닿는 순환): r 은 예전처럼 dropped_storage_ref 로 잡힌다",
          any(r["kind"] == "dropped_storage_ref" and (r["detail"] or {}).get("name") == "r" for r in d), (a, sl))
    print("[일부 묶음만 옮긴 포인터 — I-35]")
    a, sl = audit("mix", ["uint256"])
    check("mix (p = qm[k] 또는 p = _getq(c), c 옮길 수 없음): 옮긴 묶음은 칸 qm[k].a, 호출 묶음은 callee return 의 전체 칸 qm 이 덮어 "
          "dropped_but_covered(직접 쓴 _getq(c).a 의 via_storage_call 과 같은 규칙)",
          not dropped(a) and any(r["kind"] == "dropped_but_covered" and (r["detail"] or {}).get("name") == "p" for r in a)
          and "qm[k].a" in sl and "qm" in sl, (a, sl))
    print("FAILED %d" % fails if fails else "ALL PASSED")
    sys.exit(1 if fails else 0)
