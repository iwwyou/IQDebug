"""(2026-12-16 결함 수정, LOG_impl I-164 — tv9 Asset.markAsRedeemed, 진단 I-163) 칸 도출·규칙 A 의 callee 후보 = 해석기 디스패치.
1. 이름 호출 `f(…)`: 첫 부모 쪽에 본문 없는 interface 선언이 있어도 C3 선형화의 본문 있는 첫 함수를 걷는다(`_owners[id]` 칸).
   예전엔 선언 순 깊이 우선 첫 보유(find_function_overloads_in_hierarchy)라 interface 선언을 걸어 칸이 없었다.
2. `super.f()`: 호출이 든 함수의 소유 컨트랙트 다음부터. 예전엔 대상의 직속 부모마다의 합집합이라 부모 함수 안 super 가 자기 자신으로 갔다.
3. 상태변수 글자 참조에서 문자열 리터럴을 지운다(require 메시지의 owner·bal 이 칸을 만들지 않는다).
검증 세션 재현 꼴(scratchpad dispatch_probe.py)을 그대로 옮겼다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv\\Scripts\\python.exe temp\\test_dispatch_slots.py"""
import contextlib, io, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import engine_api  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface I {
    function ownerOf(uint256 id) external view returns (address owner);
}
abstract contract AI is I {}
contract E is I {
    mapping(uint256 => address) private _owners;
    function ownerOf(uint256 id) public view virtual override returns (address) {
        address owner = _owners[id];
        require(owner != address(0), "nonexistent");
        return owner;
    }
}
contract O {
    address public owner;
    mapping(address => uint256) public bal;
}
contract A is AI, E, O {
    uint256 public t;
    function m(uint256 id) external {
        require(ownerOf(id) == msg.sender, "only the owner and bal");
        t = 1;
    }
    function viaThis(uint256 id) external {
        require(this.ownerOf(id) == msg.sender, "x");
        t = 2;
    }
}
contract Base {
    mapping(uint256 => uint256) public x;
    function _h(uint256 k) internal virtual {
        require(x[k] > 0, "x");
    }
}
contract Mid is Base {
    mapping(uint256 => uint256) public y;
    function _h(uint256 k) internal virtual override {
        super._h(k);
        require(y[k] > 0, "y");
    }
}
contract Top is Mid {
    uint256 public u;
    function m(uint256 k) external {
        _h(k);
        u = 1;
    }
}
"""

fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        fails.append(name)


def structure(contract, func):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze_source(SRC, contract=contract, func=func)
    return s, st


def keys(st):
    return {d.key for d in st.debug_slots}


def mode(ev):
    return (ev.termination or {}).get("mode")


I = lambda lo, hi=None: {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}  # noqa: E731
AD = lambda v: {"t": "address", "id": v}  # noqa: E731

# 1. 이름 호출 — interface 선언이 먼저 걸리는 계층
s, st = structure("A", "m")
k = keys(st)
check("1a A.m 칸에 _owners[id] (E.ownerOf 본문의 읽기)", "_owners[id]" in k, sorted(k))
check("1b A.m 칸에 owner 없음 (문자열 리터럴의 owner)", "owner" not in k, sorted(k))
check("1c A.m 칸에 bal 없음 (문자열 리터럴의 bal — mapping 전체 칸)", "bal" not in k, sorted(k))
if "_owners[id]" in k:
    with contextlib.redirect_stdout(io.StringIO()):
        ev = s.evaluate({"id": I(10), "_owners[id]": AD(65537), "msg.sender": AD(65537)}, contract="A", func="m")
    check("1d _owners[id]=a1·msg.sender=a1 → 정상 종료", mode(ev) == "normal_only", ev.termination)
    with contextlib.redirect_stdout(io.StringIO()):
        s2, _ = structure("A", "m")
        ev = s2.evaluate({"id": I(10), "_owners[id]": AD(0), "msg.sender": AD(65537)}, contract="A", func="m")
    check("1e _owners[id]=0 → 늘 revert (ERC721 require)", mode(ev) == "revert_only", ev.termination)
s, st = structure("A", "viaThis")
check("1f this.ownerOf(id) 도 _owners[id] 칸", "_owners[id]" in keys(st), sorted(keys(st)))

# 2. super — 부모 함수 안의 super 는 선형화에서 그 함수의 소유 컨트랙트 다음
s, st = structure("Top", "m")
k = keys(st)
check("2a Top.m 칸에 y[k] (Mid._h)", "y[k]" in k, sorted(k))
check("2b Top.m 칸에 x[k] (Mid._h 의 super._h → Base._h)", "x[k]" in k, sorted(k))
with contextlib.redirect_stdout(io.StringIO()):
    iv = s.index_vars_info()
check("2c 규칙 A: k = direct", (iv.get("vars") or {}).get("k") == "direct", iv)
if "x[k]" in k:
    with contextlib.redirect_stdout(io.StringIO()):
        ev = s.evaluate({"k": I(3), "x[k]": I(0), "y[k]": I(5)}, contract="Top", func="m")
    check("2d x[k]=0 → 늘 revert (Base._h)", mode(ev) == "revert_only", ev.termination)

print("ALL PASSED" if not fails else f"FAILED {len(fails)}: {fails}")
sys.exit(1 if fails else 0)
