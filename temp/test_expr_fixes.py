# -*- coding: utf-8 -*-
"""F0 비-Yul 실패·조용한 오답 수정 묶음 (2026-12-04, DECISIONS D2-36–D2-41, KNOWN_ISSUES I29·I30).

  A. 의존성 빌드의 엔진 지문 — 다른 엔진 코드로 만든 빌드는 StaleBuild(옛 빌드를 쓰지 않는다)        D2-36
  B. this.f() 가 구현 없는 함수면 이름 호출과 같은 미구현 요약                                       D2-37
  C. Solidity 코드의 40 자리 hex 리터럴 = address                                                    D2-38
  D. 루프 밖 문장 노드도 문장 처리의 반환값이 노드 OUT(조건부 부수효과가 사라지지 않는다)              D2-39
  E. 대입의 오른쪽에서 같은 자리를 읽는 것은 그 쓰기보다 먼저(부수효과 겹침 검사 제외)                 D2-40
  F. 괄호로 싼 외부 호출 뒤 using-for 호출 — 가짜 IReturn 칸 없음(2026-12-13, LOG_impl I-102)
  G. storage 참조를 거친 배열 밖 index delete = revert(⊥), 예외 아님(2026-12-13, LOG_impl I-102)
기대값은 Solidity 의미(값은 손으로 계산 — 전부 한 경로 구체 실행).
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_expr_fixes.py
"""
import contextlib, io, json, os, pathlib, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
from Dependencies import registry as R
from Interpreter.Semantics.SideEffects import SideEffectUnsupported

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def I(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def exit_state(src, inp, contract="C", func="f", with_diag=False):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=func)
        # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가·다 28) 칸이 아니게 된 입력만 뺀다 — 읽지 않는 파라미터 a·b(DECISIONS 55),
        #   쓰기만 하는 total·done·r(56). 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다.
        ev = s.evaluate({k: v for k, v in inp.items() if not (k in {"a", "b", "total", "done", "r"} and s.match_slot(k) is None)},
                        contract=contract, func=func)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
    out = {k: str(v) for k, v in ex.state.items()}
    if with_diag:                               # (2026-12-23) 오류 진단(입력 거부 등)도 함께
        return out, [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return out


def W(body):
    return ("contract C {\n    uint256 public total;\n    address public who;\n    mapping(address => uint256) public bal;\n"
            "    function f(uint256 a, uint256 b) public {\n" + "\n".join("        " + x for x in body.split("\n")) + "\n    }\n}")


U = {"a": I(1), "b": I(0), "total": I(0)}
LIT = "0x7Fc66500c84A76Ad7e9c93437bFc5Ac33E2DDaE9"
LIT_INT = int(LIT, 16)


def test_registry_engine():
    print("=== A. 엔진 지문 ===")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="iq_engine_fp_"))
    try:
        root = tmp / "p"
        (root / "sources").mkdir(parents=True)
        (root / "sources" / "P.sol").write_text("pragma solidity ^0.8.0;\n\ncontract P {\n    uint256 public y;\n}\n",
                                                encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            R.build_root(root)
        bdir, m = R.current_build(root)
        check("새 빌드는 지금 엔진 지문을 적는다", m.get("engine") == R.engine_fingerprint(), m.get("engine"))
        mp = bdir / "manifest.json"
        m["engine"] = "0" * 64
        mp.write_text(json.dumps(m), encoding="utf-8")
        try:
            R.current_build(root)
            check("다른 엔진의 빌드 = StaleBuild", False, "예외 없음")
        except R.StaleBuild:
            check("다른 엔진의 빌드 = StaleBuild", True)
        try:
            R.current_build(root, check_engine=False)
            check("소스만 읽는 쪽(check_engine=False)은 통과", True)
        except R.StaleBuild as e:
            check("소스만 읽는 쪽(check_engine=False)은 통과", False, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_this_abstract():
    print("=== B. this.f() → 구현 없는 함수 ===")
    src = ("abstract contract A {\n    uint256 public total;\n    function g() public virtual view returns (uint256);\n"
           "    function f() public {\n        total = %s;\n    }\n}")
    outs = {}
    for form in ("this.g()", "g()"):
        try:
            outs[form] = exit_state(src % form, {"total": I(0)}, contract="A")["total"]
        except Exception as e:                                   # noqa: BLE001
            outs[form] = "%s: %s" % (type(e).__name__, e)
    check("this.g() = 미구현 요약(예외 없음)", not outs["this.g()"].startswith(("ValueError", "Exception")), outs["this.g()"])
    check("this.g() 와 g() 가 같은 결과", outs["this.g()"] == outs["g()"], outs)


def test_address_literal():
    print("=== C. 40 자리 hex = address ===")
    st = exit_state(W("who = %s;" % LIT), U)
    check("주소 변수에 주소 값", st["who"] == "address({%d})" % LIT_INT, st["who"])
    try:
        st = exit_state(W("if (a > 0) {\n    who = %s;\n}" % LIT), {"a": {"t": "interval", "lo": "0", "hi": "1"}, "b": I(0), "total": I(0)})
        check("분기 합류(주소 ⊔ 주소) — 예외 없음", st["who"].startswith("address("), st["who"])
    except Exception as e:                                       # noqa: BLE001
        check("분기 합류(주소 ⊔ 주소) — 예외 없음", False, e)
    # (2026-12-16, LOG_impl I-155 안 B) 빈 msg.sender = ⊤ → 두 갈래. 화면이 미리 채우는 101(예전 빈칸 기본값)을 주면 리터럴과 다른 주소라 거짓.
    # (v23 사본, 검증 승인 2026-12-23) total 을 한 갈래에서만 쓰면 다른 갈래는 진입 값 = ⊤(56) — 지역 y(0 시작)를 거쳐 같은 비교 판정을 본다
    st = exit_state(W("uint256 y = 0;\nif (msg.sender == %s) {\n    y = 1;\n}\ntotal = y;" % LIT), {**U, "msg.sender": {"t": "address", "id": 101}})
    check("msg.sender(기호 주소 101) == 리터럴 → 거짓", st["total"] == "[0,0]", st["total"])
    st = exit_state(W("uint256 y = 0;\nif (msg.sender == %s) {\n    y = 1;\n}\ntotal = y;" % LIT), U)
    check("빈 msg.sender(⊤) == 리터럴 → 두 갈래", st["total"] == "[0,1]", st["total"])
    st = exit_state(W("bal[%s] = 5;\ntotal = bal[%s];" % (LIT, LIT)), U)
    check("mapping 키 쓰기 → 같은 리터럴로 읽기", st["total"] == "[5,5]", st["total"])
    st = exit_state(W("total = uint160(address(%s));" % LIT), U)
    check("uint160(address(리터럴))", st["total"] == "[%d,%d]" % (LIT_INT, LIT_INT), st["total"])
    st = exit_state(W("total = 0xffffffffffffffffffffffffffffffffffffffffff;"), U)   # 42 자리 = 정수
    v = int("ff" * 21, 16)
    check("40 자리가 아닌 hex 는 정수", st["total"] == "[%d,%d]" % (v, v), st["total"])


def test_conditional_effects():
    print("=== D. 루프 밖 조건부 부수효과 ===")
    st = exit_state(W("total = a > 0 ? (b = 3) : 4;\ntotal = total + b;"), U)
    check("x = c ? (b = 3) : 4 → b = 3, total = 6", (st["b"], st["total"]) == ("[3,3]", "[6,6]"), (st["b"], st["total"]))
    st = exit_state(W("bool ok = a > 0 && (b = 7) > 0;\ntotal = b;"), U)
    check("p && (b = 7) > 0 → b = 7", st["total"] == "[7,7]", st["total"])
    st = exit_state(W("bool ok = a == 0 && (b = 7) > 0;\ntotal = b;"), U)
    check("p 거짓이면 오른쪽 효과 없음 → b = 0", st["total"] == "[0,0]", st["total"])
    # 루프(fixpoint 경로) — 효과가 사라지지 않는다(b 에 3). 값이 [0,3] 인 것은 구간 도메인이 비관계형이라서다: 머리 상태에서
    #   i ∈ [0,1]·b ∈ {0,3} 이 합쳐지고 출구의 `i >= 1` 정제는 b 를 좁히지 못한다(효과 없는 `b = 3;` 루프도 같다 — 건전, 기존 설계).
    st = exit_state(W("for (uint256 i = 0; i < 1; i++) {\n    total = a > 0 ? (b = 3) : 4;\n}\ntotal = total + b;"), U)
    check("루프 안(fixpoint 경로)도 효과 유지 — b ∋ 3", st["b"] == "[0,3]", st["b"])


def test_side_effect_order():
    print("=== E. 대입 오른쪽의 같은 자리 읽기 ===")
    try:
        st = exit_state(W("uint256 t = total = total + 5;\nb = t;"), {"a": I(1), "b": I(0), "total": I(2)})
        check("t = total = total + 5 → 7, 7", (st["b"], st["total"]) == ("[7,7]", "[7,7]"), (st["b"], st["total"]))
    except Exception as e:                                       # noqa: BLE001
        check("t = total = total + 5 → 7, 7", False, e)
    try:
        exit_state(W("b = (total = 3) + total;"), U)
        check("순서가 정해지지 않은 읽기는 계속 거부", False, "예외 없음")
    except SideEffectUnsupported:
        check("순서가 정해지지 않은 읽기는 계속 거부", True)
    try:
        exit_state(W("total = (total = 3) + 1;"), U)
        check("같은 자리 두 번 쓰기는 계속 거부", False, "예외 없음")
    except SideEffectUnsupported:
        check("같은 자리 두 번 쓰기는 계속 거부", True)


PAREN_SRC = """library SafeMath {
    function mul(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * b;
    }
    function div(uint256 a, uint256 b) internal pure returns (uint256) {
        return a / b;
    }
}
interface I {
    function f(address a) external view returns (uint256);
    function g() external view returns (uint256);
}
contract C {
    using SafeMath for uint256;
    I x;
    I y;
    uint256 public r;
    function f() public {
        r = (x.f(address(this)))
            .mul(3)
            .div(y.g());
    }
}"""


def test_paren_ireturn():
    """F. (2026-12-13, LOG_impl I-102) 괄호로 싼 외부 호출 뒤 using-for 호출 — IReturn 칸은 안쪽 호출 지점 하나(`x.f()`),
    `x.f().mul()` 같은 가짜 칸이 없다. 예전엔 그 칸에 값을 넣으면 수신자가 빠져 "call to 'mul': expected 2 arguments, got 1"."""
    print("[F] 괄호로 싼 외부 호출의 IReturn 칸")
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(PAREN_SRC), contract="C", func="f")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    # (2026-12-23, v23 설계 3 절 1 — 검증 13 절 6) 칸 이름에 인자가 든다: 소스의 x.f(address(this)) 그대로. 옛 기대 ['x.f()', 'y.g()']
    check("IReturn 칸 = ['x.f(address(this))', 'y.g()']", keys == ["x.f(address(this))", "y.g()"], keys)
    inp = {d.key: ({"t": "address", "id": 65537 + i} if d.valueKind == "address" else I(0)) for i, d in enumerate(st.debug_slots)}
    inp.update({"x.f(address(this))": I(10), "y.g()": I(5), "r": I(0)})
    try:
        st2, diag2 = exit_state(PAREN_SRC, inp, with_diag=True)
        check("(10 * 3) / 5 = 6", st2.get("r") == "[6,6]", st2.get("r"))
        # (2026-12-23 검증 13 절 6) 옛 키를 넣으면 엔진이 "이 함수의 디버그 슬롯이 아니다" 로 거부하고 r = 0 이 됐다 — 진단을 보지 않았다
        check("입력 오류 진단 0", not diag2, diag2)
    except Exception as e:                      # noqa: BLE001
        check("(10 * 3) / 5 = 6", False, "%s: %s" % (type(e).__name__, e))


OOB_SRC = """library L {
    struct Data {
        mapping(address => uint256) idx;
        address[] addresses;
    }
    function remove(Data storage self, address a) public returns (bool) {
        delete self.addresses[self.idx[a]];
        return true;
    }
}
contract C {
    using L for L.Data;
    L.Data d;
    uint256 public done;
    function f(address a) public {
        require(d.remove(a));
        done = 1;
    }
}"""


def test_delete_oob_ref():
    """G. (2026-12-13, LOG_impl I-102) storage 참조를 거친 배열 밖 index delete = Panic revert(EXIT ⊥). 예전엔 위치를 푸는 중에
    환경이 ⊥ 가 된 뒤 쓰기 단계가 ⊥ 참조 `self` 를 "묶기 전에 썼다" 로 읽어 예외(sweep_v1 Controller.removeStableCoin)."""
    print("[G] storage 참조를 거친 배열 밖 delete")
    base = {"a": {"t": "address", "id": 65537}, "done": I(0),
            "d.addresses[0]": {"t": "address", "id": 65540}, "d.addresses[1]": {"t": "address", "id": 65541},
            "d.addresses[2]": {"t": "address", "id": 65542}}
    for ix, want in ((1, "[1,1]"), (10, "⊥")):
        try:
            st = exit_state(OOB_SRC, {**base, "d.idx[a]": I(ix)})
            check("idx = %d → done = %s" % (ix, want), st.get("done") == want, st.get("done"))
        except Exception as e:                  # noqa: BLE001
            check("idx = %d → done = %s" % (ix, want), False, "%s: %s" % (type(e).__name__, e))


def main():
    test_registry_engine()
    test_this_abstract()
    test_address_literal()
    test_conditional_effects()
    test_side_effect_order()
    test_paren_ireturn()
    test_delete_oob_ref()
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
