"""(2026-12-16, LOG_impl I-157, evaluation/SELF_CAST_CALL_DESIGN.md) 자기 캐스트 호출 `I(address(this)).f()` = this.f() 와 같은 해석.
사용자 결정 "엔진 고침 (추천)"(검증 세션 전달). 예전엔 interface 호출 길로 가서 반환 ⊤·상태 효과 없음·revert 없음이었다
(검증 재현 VERIFY_I-2026-12-14-156: this.pay(5) = ⊥, I(address(this)).pay(5) = 정상).
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv\\Scripts\\python.exe temp\\test_self_cast_call.py"""
import contextlib, io, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import engine_api  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IPay {
    function pay(uint256 a) external returns (uint256);
    function who() external view returns (address);
}
interface IOwn {
    function ownerOf(uint256 id) external view returns (address);
}
contract A {
    uint256 public bal;
    uint256 public t1;
    address public w;
    mapping(uint256 => address) public owners;
    function pay(uint256 a) public returns (uint256) {
        require(bal >= a, "low");
        bal -= a;
        return a;
    }
    function who() public view returns (address) {
        return msg.sender;
    }
    function ownerOf(uint256 id) public view returns (address) {
        return owners[id];
    }
    function viaThis() public {
        t1 = this.pay(5);
    }
    function viaIface() public {
        t1 = IPay(address(this)).pay(5);
    }
    function viaPayable() public {
        t1 = IPay(payable(address(this))).pay(5);
    }
    function stmtOnly() public {
        IPay(address(this)).pay(5);
        t1 = 7;
    }
    function viaLocal() public {
        address self = address(this);
        t1 = IPay(self).pay(5);
    }
    function frame() public {
        w = IPay(address(this)).who();
        require(msg.sender != address(this), "restored");
        t1 = 1;
    }
    function check(uint256 id) public {
        require(IOwn(address(this)).ownerOf(id) == msg.sender, "owner");
        t1 = 2;
    }
    function viaContractCast() public {
        t1 = A(address(this)).pay(5);
    }
    function lowStatic() public {
        (bool ok, ) = address(this).staticcall(abi.encodeWithSignature("who()"));
        require(ok, "s");
        t1 = 3;
    }
    function lowCall() public {
        (bool ok, ) = address(this).call(abi.encodeWithSignature("pay(uint256)", 5));
        require(ok, "c");
        t1 = 4;
    }
    function lowDelegate() public {
        (bool ok, ) = address(this).delegatecall(abi.encodeWithSignature("pay(uint256)", 5));
        require(ok, "d");
        t1 = 5;
    }
    function payTransfer() public {
        payable(address(this)).transfer(0);
        t1 = 6;
    }
    function paySend() public {
        bool ok = payable(address(this)).send(0);
        require(ok, "send");
        t1 = 7;
    }
    function balRead() public {
        t1 = address(this).balance;
    }
    function viewImpl() public view returns (uint256) {
        (bool ok, bytes memory d) = address(this).staticcall(abi.encodeWithSignature("who()"));
        assembly {
            let free := mload(0x40)
            returndatacopy(free, 0, returndatasize())
            switch ok case 0 { revert(free, returndatasize()) } default { return(add(d, 0x20), mload(d)) }
        }
    }
}
"""

fails = []


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        fails.append(name)


def run(func, inputs):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze_source(SRC, contract="A", func=func)
        ev = s.evaluate(_v23_drop(s, inputs, {"t1"}), contract="A", func=func)
    return st, ev


def mode(ev):
    return (ev.termination or {}).get("mode")


def exit_val(ev, var):
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
    return str(ex.state.get(var))


def errs(ev):
    return [d.message for d in (ev.diagnostics or []) if d.severity == "error"]


I = lambda lo, hi=None: {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}  # noqa: E731
A = lambda v: {"t": "address", "id": v}  # noqa: E731

# 1. 검증 재현 꼴 — 잔고가 모자라면 둘 다 ⊥(늘 revert), 넉넉하면 같은 상태 변화
for f in ("viaThis", "viaIface", "viaPayable"):
    st, ev = run(f, {"bal": I(3), "t1": I(0)})
    check(f"1a {f} bal=3 → revert_only, t1 출구 ⊥", mode(ev) == "revert_only" and exit_val(ev, "t1") == "⊥",
          (mode(ev), exit_val(ev, "t1"), errs(ev)))
    st, ev = run(f, {"bal": I(10), "t1": I(0)})
    check(f"1b {f} bal=10 → normal_only, t1=[5,5], bal=[5,5]",
          mode(ev) == "normal_only" and exit_val(ev, "t1") == "[5,5]" and exit_val(ev, "bal") == "[5,5]",
          (mode(ev), exit_val(ev, "t1"), exit_val(ev, "bal"), errs(ev)))
    keys = {d.key: d.kind for d in st.debug_slots}
    check(f"1c {f} 칸: bal 이 StateVar, IReturn 칸 없음", keys.get("bal") == "StateVar" and "IReturn" not in keys.values(), keys)

# 2. 결과를 버리는 문장 꼴(TimeLock.release 꼴) — 안쪽 require 가 실행을 가른다
st, ev = run("stmtOnly", {"bal": I(3), "t1": I(0)})
check("2a stmtOnly bal=3 → revert_only", mode(ev) == "revert_only", (mode(ev), errs(ev)))
st, ev = run("stmtOnly", {"bal": I(0, 10), "t1": I(0)})
check("2b stmtOnly bal=[0,10] → both, 정상 출구 bal=[0,5]", mode(ev) == "both" and exit_val(ev, "bal") == "[0,5]",
      (mode(ev), exit_val(ev, "bal")))

# 3. 정적 꼴만 — 지역 변수에 담은 자기 주소는 지금처럼 외부 호출(반환 ⊤, 상태 효과 없음, 본문을 따라가지 않으니 bal 은 칸이 아니다)
st, ev = run("viaLocal", {"t1": I(0)})
keys = {d.key: d.kind for d in st.debug_slots}
check("3 viaLocal(I(self)) 는 외부 호출 그대로 → normal_only, bal 칸 없음, t1 = 반환 ⊤",
      mode(ev) == "normal_only" and "bal" not in keys and exit_val(ev, "t1").startswith("[0,1157920892"),
      (mode(ev), keys, exit_val(ev, "t1")))

# 4. this 프레임 — 안쪽 msg.sender = this, 복귀 뒤 호출자 msg.sender 복원
st, ev = run("frame", {"msg.sender": A("0xA1"), "t1": I(0)})
check("4a 안쪽 msg.sender = this → w = THIS_ADDRESS", exit_val(ev, "w") == "address({1375974882530718055837310483096072268509759191237})", exit_val(ev, "w"))
check("4b 복귀 뒤 msg.sender 복원 → normal_only, t1=[1,1]", mode(ev) == "normal_only" and exit_val(ev, "t1") == "[1,1]",
      (mode(ev), exit_val(ev, "t1")))

# 5. view 꼴(DECISIONS 31 의 self IReturn 행) — IReturn 칸 없이 대상 함수 결과, callee 가 읽는 owners[id] 가 칸
st, ev = run("check", {})
keys = {d.key: d.kind for d in st.debug_slots}
check("5a check 칸에 IReturn 없음", "IReturn" not in keys.values(), keys)
okey = next((k for k in keys if k.startswith("owners[")), None)
check("5b callee 가 읽는 owners[…] 가 StateVar 칸", okey is not None and keys[okey] == "StateVar", keys)
if okey is not None:
    st, ev = run("check", {"id": I(4), okey: A("0xA1"), "msg.sender": A("0xA1"), "t1": I(0)})
    check("5c owners[id] = 호출자 → normal_only", mode(ev) == "normal_only", (mode(ev), errs(ev)))
    st, ev = run("check", {"id": I(4), okey: A("0xA1"), "msg.sender": A("0xB2"), "t1": I(0)})
    check("5d owners[id] ≠ 호출자 → revert_only", mode(ev) == "revert_only", (mode(ev), errs(ev)))

# 6. (2026-12-16 tv8 회귀 수정, LOG_impl I-161) 바깥 형변환이 interface·contract 일 때만 자기 캐스트 — address(this)·payable(address(this)) 의
#    주소 내장 멤버는 예전 저수준 길(this.f() 로 보내지 않는다, "no function of that name" 오류 없음). contract 타입 캐스트 A(address(this)) 는 자기 캐스트.
st, ev = run("viaContractCast", {"bal": I(3), "t1": I(0)})
check("6a viaContractCast A(address(this)).pay(5) bal=3 → revert_only(자기 캐스트 — contract 타입)", mode(ev) == "revert_only", (mode(ev), errs(ev)))
for f, var, want in (("lowStatic", "t1", "[3,3]"), ("lowCall", "t1", "[4,4]"), ("lowDelegate", "t1", "[5,5]"),
                     ("payTransfer", "t1", "[6,6]"), ("paySend", "t1", "[7,7]")):
    try:
        st, ev = run(f, {"t1": I(0)})
        e = errs(ev)
        check(f"6b {f}: 저수준 길 — 오류 없음, 정상 출구 {var} = {want}",
              not e and mode(ev) in ("normal_only", "both") and exit_val(ev, var) == want, (mode(ev), exit_val(ev, var), e))
    except Exception as ex:                       # noqa: BLE001
        check(f"6b {f}: 저수준 길 — 예외 없음", False, "%s: %s" % (type(ex).__name__, str(ex)[:200]))
st, ev = run("balRead", {"t1": I(0)})
check("6c balRead address(this).balance — 오류 없음", not errs(ev), errs(ev))
try:
    st, ev = run("viewImpl", {})
    msgs = [d.message for d in (ev.diagnostics or [])]
    check("6d tv8 꼴(address(this).staticcall + assembly) — 'no function of that name' 오류 없음",
          not any("no function of that name" in m for m in msgs) and bool(ev.cfg.nodes), msgs)   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
except Exception as ex:                           # noqa: BLE001
    check("6d tv8 꼴 — 'no function of that name' 예외 없음", "no function of that name" not in str(ex), "%s: %s" % (type(ex).__name__, str(ex)[:200]))

# 7. (2026-12-16 사용자 결정 "미구현 요약 (추천)", LOG_impl I-161 — I-157 두 번째 회귀 NFTPermit.permit) abstract 대상(mixin)이 그 이름의 함수를
#    선언조차 하지 않으면 D2-37 미구현 요약(수신자 interface 선언 — 반환 ⊤, view 면 상태 불변, view 가 아니면 상태 ⊤).
#    concrete 대상에 함수가 없으면(fallback 으로 가는 호출) 명시적 오류.
SRC2 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IO {
    function ownerOf(uint256 id) external view returns (address);
    function bump() external;
}
abstract contract M {
    uint256 public s;
    uint256 public t1;
    address public w;
    function viaView(uint256 id) public {
        w = IO(address(this)).ownerOf(id);
        t1 = s;
    }
    function viaNonView() public {
        IO(address(this)).bump();
        t1 = s;
    }
}
contract K {
    uint256 public s;
    function missing() public {
        IO(address(this)).bump();
        s = 1;
    }
}
"""


def run2(contract, func, inputs):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze_source(SRC2, contract=contract, func=func)
        ev = s.evaluate(_v23_drop(s, inputs, {"t1"}), contract=contract, func=func)
    return st, ev


st, ev = run2("M", "viaView", {"s": I(3), "t1": I(0)})
check("7a abstract mixin view 꼴 — 오류 없음, 정상, 호출 뒤 s 불변(t1 = s = [3,3]), w = 반환 ⊤",
      not errs(ev) and mode(ev) == "normal_only" and exit_val(ev, "t1") == "[3,3]" and exit_val(ev, "w") == "address(⊤)",
      (errs(ev), mode(ev), exit_val(ev, "t1"), exit_val(ev, "w")))
keys = {d.key: d.kind for d in st.debug_slots}
check("7b abstract mixin — IReturn 칸 없음", "IReturn" not in keys.values() and "s" in keys, keys)   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
st, ev = run2("M", "viaNonView", {"s": I(3), "t1": I(0)})
check("7c abstract mixin non-view 꼴 — 오류 없음, 호출 뒤 상태 ⊤(t1 = s 가 [3,3] 이 아닌 ⊤)",
      not errs(ev) and exit_val(ev, "t1") != "[3,3]" and exit_val(ev, "t1").startswith("[0,115792089"),
      (errs(ev), exit_val(ev, "t1")))
try:
    st, ev = run2("K", "missing", {})
    msgs = [d.message for d in (ev.diagnostics or [])]
    check("7d concrete 대상에 함수 없음 — 명시적 오류(no function of that name)", any("no function of that name" in m for m in msgs), msgs)
except Exception as ex:                           # noqa: BLE001
    check("7d concrete 대상에 함수 없음 — 명시적 오류(no function of that name)", "no function of that name" in str(ex),
          "%s: %s" % (type(ex).__name__, str(ex)[:200]))

print("ALL PASSED" if not fails else f"FAILED {len(fails)}: {fails}")
sys.exit(1 if fails else 0)
