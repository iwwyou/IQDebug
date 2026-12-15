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
}
"""

fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        fails.append(name)


def run(func, inputs):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze_source(SRC, contract="A", func=func)
        ev = s.evaluate(inputs, contract="A", func=func)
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
check("4a 안쪽 msg.sender = this → w = address({1})", exit_val(ev, "w") == "address({1})", exit_val(ev, "w"))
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

print("ALL PASSED" if not fails else f"FAILED {len(fails)}: {fails}")
sys.exit(1 if fails else 0)
