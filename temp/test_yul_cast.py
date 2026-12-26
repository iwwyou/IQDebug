# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 156, 검증 VERIFY_I §114 — B-387 PoolConfigurator) 칸 도출의 형변환·단항·Yul 대입·let·깃발 뒤 쓰기.
- 값 자리의 형변환 안 호출: `IACL a = IACL(p.getACL()); a.isAdmin(msg.sender)` 의 받는 쪽 이름 = `p.getACL()`(값을 바꾸지 않는 형변환은 뺀다) — 예전엔 `<?>`.
- modifier 안 Yul 대입(`cs := extcodesize(address())`) 뒤 `p = provider; p.getPool()` → `provider.getPool()` — 예전엔 상태 전체 ★ 로 `<?>`.
- Yul 대입·let 뒤 상태 읽기 `m[s]` 는 경로 칸 그대로 — 예전엔 전체 칸 `m`.
- 단항 안 호출 `!t.paused()` 의 이름.
- 다루지 않는 Yul(`.slot`)과 sstore 뒤는 예전처럼 상태 전체 ★(전체 칸).
- (2026-12-27, LOG_impl 이어서 204 — 검증 승인) 깃발 뒤 강한 쓰기(DECISIONS D2 절 68, SLOT_RULES 2.4-5 초안): sstore 로 깃발이 선 뒤 강하게 쓴 상태 자리를
  읽으면 그 이름은 쓴 값이다(열쇠면 경로 칸) — storeThenWrite `m[k]`. 깃발이 다시 서면 다시 ★ — writeThenStore 전체 칸 `m`. 합치기는 둘 다 깃발이면
  강한 쓰기 자리의 교집합 — joinBoth(두 갈래 모두 s) `m[k]`, joinBothOneWrite(한 갈래만) 전체 칸 `m`, 한쪽만 깃발이면 그쪽 것을 쓴다 — joinOne `m[k]`.
  합치기 꼴은 열쇠 값이 시작 식 하나가 되게 짰다(둘이면 SLOT_RULES 2.1-3·5.1 로 깃발과 상관없이 전체 칸). callee 안 깃발 뒤 쓰기 — viaCallee `m[k]`.
  memo 를 다시 쓸 때(StartFlow._apply) callee 가 깃발을 세웠으면 부르는 쪽의 강한 쓰기도 ★ — memoReflag 전체 칸 `m`(처음 sstore 로 두 flagOnly 호출의
  들어가는 열쇠(깃발 여부)를 같게 해 두 번째가 memo 로 가는 것과 그때 havocked 가 참인 것을 꽂개로 함께 본다).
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

    // (이어서 204) 깃발(sstore) 뒤 강한 쓰기 — D2 절 68
    function flagOnly() internal {
        assembly {
            sstore(0, 1)
        }
    }

    function storeSet(uint256 v) internal {
        assembly {
            sstore(0, 1)
        }
        s = v;
    }

    function storeThenWrite(uint256 k) public {
        assembly {
            sstore(0, 1)
        }
        s = k;
        y = m[s];
    }

    function writeThenStore(uint256 k) public {
        s = k;
        assembly {
            sstore(0, 1)
        }
        y = m[s];
    }

    function joinBoth(uint256 k, bool c) public {
        assembly {
            sstore(0, 1)
        }
        if (c) {
            s = k;
        } else {
            s = k;
        }
        y = m[s];
    }

    function joinBothOneWrite(uint256 k, bool c) public {
        assembly {
            sstore(0, 1)
        }
        if (c) {
            s = k;
        }
        y = m[s];
    }

    function joinOne(uint256 k, bool c) public {
        if (c) {
            assembly {
                sstore(0, 1)
            }
            s = k;
        } else {
            s = k;
        }
        y = m[s];
    }

    function viaCallee(uint256 k) public {
        storeSet(k);
        y = m[s];
    }

    function memoReflag(uint256 k) public {
        assembly {
            sstore(0, 1)
        }
        flagOnly();
        s = k;
        flagOnly();
        y = m[s];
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

# ── (이어서 204) 깃발 뒤 강한 쓰기 — 기대값 DECISIONS D2 절 68·SLOT_RULES 2.4-5 초안 ──
SV = lambda k: {x for _k, x, _u in k if _k == "StateVar"}          # noqa: E731
k = slots("storeThenWrite")
print("storeThenWrite", sorted(k))
check("storeThenWrite: 깃발 뒤 강하게 쓴 s 는 쓴 값 k — 경로 칸 m[k], 전체 칸 m 없음(D2-68)", "m[k]" in SV(k) and "m" not in SV(k), sorted(k))
k = slots("writeThenStore")
print("writeThenStore", sorted(k))
check("writeThenStore: 쓴 뒤 깃발이 다시 서면 다시 ★ — 전체 칸 m(D2-68)", "m" in SV(k) and "m[k]" not in SV(k), sorted(k))
k = slots("joinBoth")
print("joinBoth", sorted(k))
check("joinBoth: 둘 다 깃발이면 강한 쓰기 자리의 교집합 — 두 갈래 모두 s 를 써서 m[k], 전체 칸 m 없음(D2-68)",
      "m[k]" in SV(k) and "m" not in SV(k), sorted(k))
k = slots("joinBothOneWrite")
print("joinBothOneWrite", sorted(k))
check("joinBothOneWrite: 둘 다 깃발이고 한 갈래만 s 를 쓰면 교집합에 없어 ★ — 전체 칸 m, m[k] 없음(D2-68)",
      "m" in SV(k) and "m[k]" not in SV(k), sorted(k))
k = slots("joinOne")
print("joinOne", sorted(k))
check("joinOne: 한쪽만 깃발이면 그쪽 강한 쓰기를 쓴다 — m[k], 전체 칸 m 없음(D2-68)",
      "m[k]" in SV(k) and "m" not in SV(k), sorted(k))
k = slots("viaCallee")
print("viaCallee", sorted(k))
check("viaCallee: callee 안에서 깃발 뒤 강하게 쓴 s — 부르는 쪽 읽기도 m[k](D2-68)", "m[k]" in SV(k) and "m" not in SV(k), sorted(k))
from Analyzer import StartFlow as _SFmod                               # noqa: E402
_seen = []
_orig_apply = _SFmod.StartFlow._apply


def _spy_apply(self, cur, done, K=None, M=None, havocked=True):
    _seen.append(bool(havocked))
    return _orig_apply(self, cur, done, K, M, havocked)


_SFmod.StartFlow._apply = _spy_apply
try:
    k = slots("memoReflag")
finally:
    _SFmod.StartFlow._apply = _orig_apply
print("memoReflag", sorted(k), "apply", _seen)
check("memoReflag: 두 번째 flagOnly 는 memo 로 다시 씀(StartFlow._apply) — havocked 참", True in _seen, _seen)
check("memoReflag: 그 사이 강하게 쓴 s 도 다시 선 깃발로 ★ — 전체 칸 m, m[k] 없음(D2-68 '깃발이 다시 서면 다시 ★')",
      "m" in SV(k) and "m[k]" not in SV(k), sorted(k))

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
