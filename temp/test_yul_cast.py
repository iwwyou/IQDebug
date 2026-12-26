# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 156, 검증 VERIFY_I §114 — B-387 PoolConfigurator) 칸 도출의 형변환·단항·Yul 대입·let·깃발 뒤 쓰기.
- 값 자리의 형변환 안 호출: `IACL a = IACL(p.getACL()); a.isAdmin(msg.sender)` 의 받는 쪽 이름 = `p.getACL()`(값을 바꾸지 않는 형변환은 뺀다) — 예전엔 `<?>`.
- modifier 안 Yul 대입(`cs := extcodesize(address())`) 뒤 `p = provider; p.getPool()` → `provider.getPool()` — 예전엔 상태 전체 ★ 로 `<?>`.
- Yul 대입·let 뒤 상태 읽기 `m[s]` 는 경로 칸 그대로 — 예전엔 전체 칸 `m`.
- 단항 안 호출 `!t.paused()` 의 이름.
- 다루지 않는 Yul(`.slot`)과 sstore 뒤는 예전처럼 상태 전체 ★(전체 칸).
기대 칸은 SLOT_RULES 253·2.10 의 규칙 값이고 실행값이 아니다. 실행 기대값은 IQDebug_w23_aux/pending/ireturn_recv/forge_pc(forge 2/2).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_yul_cast.py (몇 초)."""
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
interface IACL {
    function isPoolAdmin(address a) external view returns (bool);
}
interface IPAP {
    function getACLManager() external view returns (address);
    function getPool() external view returns (address);
}
interface IPool {
    function paused() external view returns (bool);
}
contract YC {
    uint256 private lastInitializedRevision = 0;
    bool private initializing;
    IPAP internal _addressesProvider;
    IPool internal _pool;
    mapping(uint256 => uint256) m;
    mapping(bool => uint256) mb;
    uint256 s;
    uint256 y;
    uint256 z;

    modifier initializer() {
        require(initializing || isConstructor() || 1 > lastInitializedRevision, "init");
        _;
    }

    function isConstructor() private view returns (bool) {
        uint256 cs;
        assembly {
            cs := extcodesize(address())
        }
        return cs == 0;
    }

    function initialize(IPAP provider) public initializer {
        _addressesProvider = provider;
        _pool = IPool(_addressesProvider.getPool());
    }

    function direct(uint256 v) external {
        IACL aclManager = IACL(_addressesProvider.getACLManager());
        require(aclManager.isPoolAdmin(msg.sender), "no");
        z = v;
    }

    function notPaused(uint256 v) external {
        bool ok = !_pool.paused();
        require(ok, "paused");
        z = v + mb[ok];
    }

    function yulRead(uint256 k) public {
        uint256 cs;
        assembly {
            let t := extcodesize(address())
            cs := t
        }
        y = m[s] + cs + k;
    }

    function slotRead(uint256 k) public {
        uint256 cs;
        assembly {
            cs := sload(0)
        }
        y = m[s] + cs + k;
    }
}
'''


def slots(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="YC", func=fn)
        st = s.structure(contract="YC", func=fn)
    return {(d.kind, d.key, bool(getattr(d, "unnamed", False))) for d in st.debug_slots}


k = slots("initialize")
print("initialize", sorted(k))
check("initialize: modifier 안 Yul 대입 뒤에도 쓴 값으로 받는 쪽 이름 — provider.getPool()", ("IReturn", "provider.getPool()", False) in k, sorted(k))
check("initialize: 이름 없는 IReturn 이 없다", not any(u for _k, _x, u in k), sorted(k))
k = slots("direct")
print("direct", sorted(k))
check("direct: 지역 = IACL(외부 반환) 의 받는 쪽 이름", ("IReturn", "_addressesProvider.getACLManager().isPoolAdmin(msg.sender)", False) in k, sorted(k))
check("direct: 이름 없는 IReturn 이 없다", not any(u for _k, _x, u in k), sorted(k))
k = slots("notPaused")
print("notPaused", sorted(k))
check("notPaused: 단항 안 외부 반환 칸 _pool.paused()", ("IReturn", "_pool.paused()", False) in k, sorted(k))
check("notPaused: 단항(안에 호출)의 값이 열쇠 이름 — mb[!_pool.paused()]", ("StateVar", "mb[!_pool.paused()]", False) in k
      and ("StateVar", "mb", False) not in k, sorted(k))
k = slots("yulRead")
print("yulRead", sorted(k))
check("yulRead: let·대입 뒤 상태 읽기는 경로 칸 m[s]", ("StateVar", "m[s]", False) in k and ("StateVar", "m", False) not in k, sorted(k))
k = slots("slotRead")
print("slotRead", sorted(k))
check("slotRead: sload 를 쓰는 대입도 상태를 바꾸지 않아 m[s](sload 는 읽기 — 2.10-1, 해석은 실행 때 YulUnsupported)",
      ("StateVar", "m[s]", False) in k, sorted(k))

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
