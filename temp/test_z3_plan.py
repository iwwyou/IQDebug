# -*- coding: utf-8 -*-
"""입력 생성기 z3 계획기 회귀 (2026-12-05, DECISIONS B-27-10; v23 사본 2026-12-23 — 조건 입력을 AST 길로 옮김) — evaluation/Dataset/z3_plan.py + base_point·z3_ast.

1 단계 경계 계획이 못 맞추던 조건 꼴(첫 실패 resolved_violated·or 에서 나온 것)을 작은 컨트랙트로:
`||`, `== false`, 상수 비교, 상태변수끼리 `==`, `block.timestamp <= 파라미터`(문맥 전역 고정), 번역 못 하는 식은 untranslated 로 남는지,
그리고 만든 입력으로 엔진을 돌리면 정상 출구에 닿는지(검증과 같은 판정).
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_z3_plan.py
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import z3  # noqa: E402
import engine_api  # noqa: E402
import make_cases as MC  # noqa: E402
import z3_plan as ZP  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    uint256 constant NOT_ENTERED = 1;
    uint256 constant THRESHOLD = 1000;
    uint256 guard;
    uint256 entered;
    uint256 notEntered;
    bool paused;
    mapping(address => bool) done;
    address owner;
    address timelock;
    uint256 z;
    modifier auth() {
        require(msg.sender == owner || msg.sender == timelock, "auth");
        _;
    }
    function f(uint256 amount, uint256 expiry) public auth {
        require(paused == false, "paused");
        require(done[msg.sender] == false, "done");
        require(guard == NOT_ENTERED, "reentrant");
        require(entered == notEntered, "state");
        require(amount >= THRESHOLD, "small");
        require(block.timestamp <= expiry, "expired");
        if (amount > THRESHOLD * 2) {
            z = 1;
        }
        z = z + amount;
    }
    function g(uint256 a, uint256 b) public {
        require(a > 5 || b > 5, "or");
        uint256 t = a + b;
        require(t != 3, "local");
        z = t;
    }
}
"""

# (2026-12-06) 호출 펼치기 — callee 본문으로 번역(이름으로 짐작하지 않는다). `Weird.sub` 은 이름만 sub 이고 실제로는 더하기.
SRC2 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library SafeMath {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        return sub(a, b, "SafeMath: subtraction overflow");
    }
    function sub(uint256 a, uint256 b, string memory errorMessage) internal pure returns (uint256) {
        require(b <= a, errorMessage);
        uint256 c = a - b;
        return c;
    }
}
library Weird {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        return a + b;
    }
    function branchy(uint256 a) internal pure returns (uint256) {
        if (a > 10) {
            return a;
        }
        return 0;
    }
}
contract D {
    using SafeMath for uint256;
    mapping(address => uint256) lastClaimedTime;
    uint256 claimTime;
    uint256 cap;
    uint256 z;
    function claim() public {
        require(block.timestamp.sub(lastClaimedTime[msg.sender]) > claimTime, "early");
        z = 1;
    }
    function weird(uint256 a) public {
        require(Weird.sub(a, 5) > 100, "weird");
        z = a;
    }
    function branch(uint256 a) public {
        require(Weird.branchy(a) > 3, "branchy");
        z = a;
    }
}
"""

# (2026-12-06, B-27-12) (가) callee 파라미터가 호출 결과에 묶일 때 callee 안 require 를 호출 쪽 인자 트리로 번역,
#   (나) 펼친 본문 안의 상태변수 경로·msg 전역 번역 — `this.f()` 를 거친 문맥에서는 msg.sender 를 옮기지 않는다
SRC3 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library SafeMath {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        return sub(a, b, "SafeMath: subtraction overflow");
    }
    function sub(uint256 a, uint256 b, string memory errorMessage) internal pure returns (uint256) {
        require(b <= a, errorMessage);
        uint256 c = a - b;
        return c;
    }
}
contract E {
    using SafeMath for uint256;
    mapping(uint256 => mapping(address => bool)) members;
    uint256 constant MINTER = 7;
    uint256 total;
    uint256 claimed;
    uint256 z;
    function hasRole(uint256 role, address acc) internal view returns (bool) {
        return members[role][acc];
    }
    function _msgSender() internal view returns (address) {
        return msg.sender;
    }
    function mint() public {
        require(hasRole(MINTER, _msgSender()), "role");
        z = 1;
    }
    function viaThis() public {
        this.mintExt();
    }
    function mintExt() external {
        require(hasRole(MINTER, _msgSender()), "role");
        z = 2;
    }
    function deposit(uint256 x) public {
        z = total.sub(claimed.sub(x));
    }
}
"""

# (2026-12-06, B-27-12) 먼저 쓰인 상태변수를 읽는 조건은 진입 값 조건이 아니다 — Compound accrueInterest → mintFresh 꼴.
#   같은 문장의 쓰기(`balances[..] = balances[..].sub(x)`)는 그 문장 안 호출보다 뒤, 쓰기 앞의 require 는 진입 값 조건 그대로
SRC4 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library SafeMath {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        require(b <= a, "sub");
        return a - b;
    }
}
contract F {
    using SafeMath for uint256;
    uint256 acc;
    uint256 z;
    mapping(address => uint256) balances;
    function getBlockNumber() internal view returns (uint256) {
        return block.number;
    }
    function accrue() internal {
        if (acc == getBlockNumber()) {
            return;
        }
        acc = getBlockNumber();
    }
    function mintFresh() internal {
        if (acc != getBlockNumber()) {
            revert("stale");
        }
        z = 1;
    }
    function mint() public {
        accrue();
        mintFresh();
    }
    function init() public {
        require(acc == 0, "once");
        acc = getBlockNumber();
        mintFresh();
    }
    function withdraw(uint256 x) public {
        require(balances[msg.sender] >= x, "bal");
        balances[msg.sender] = balances[msg.sender].sub(x);
    }
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def unit():
    print("[z3_plan 단위]")
    check("z3 버전 고정", z3.get_version_string() == ZP.Z3_VERSION, z3.get_version_string())
    check("리터럴 단위·지수", ZP.parse_literal("1 ether") == ("int", 10 ** 18) and ZP.parse_literal("2e3") == ("int", 2000)
          and ZP.parse_literal("1 days") == ("int", 86400) and ZP.parse_literal("false") == ("bool", False))
    v = {"x": {"kind": "int", "signed": False, "bits": 8, "pref": 10}, "y": {"kind": "int", "signed": False, "bits": 8, "pref": 20}}
    p = ZP.Z3Plan(v, {}, {})
    ref = lambda k: {"t": "ref", "label": k}
    lit = lambda n: {"t": "lit", "v": str(n)}
    f = p.formula({"t": "bin", "op": "||", "l": {"t": "bin", "op": ">", "l": ref("x"), "r": lit(50)},
                   "r": {"t": "bin", "op": ">", "l": ref("y"), "r": lit(50)}}, True)
    r = p.solve([(f, "x>50||y>50")])
    check("|| — 한쪽만 바꾼다(앞 키 유지 우선 → y 를 51)", r == {"status": "changed", "changed": {"y": 51}}, r)
    p = ZP.Z3Plan(v, {}, {})
    f = p.formula({"t": "bin", "op": "&&", "l": {"t": "bin", "op": "<", "l": ref("x"), "r": lit(5)},
                   "r": {"t": "opaque", "text": "h()"}}, False)
    r = p.solve([(f, "!(x<5 && h())")])
    check("A && opaque 를 거짓으로 = ¬A 로 충분(이미 참이면 그대로)", r["status"] == "kept", r)
    p = ZP.Z3Plan(v, {}, {})
    check("A && opaque 를 참으로 = 번역 불가", p.formula({"t": "bin", "op": "&&", "l": ref("x"), "r": {"t": "opaque", "text": "h()"}}, True) is None)
    p = ZP.Z3Plan(v, {}, {})
    f = p.formula({"t": "bin", "op": ">", "l": ref("x"), "r": lit(300)}, True)
    r = p.solve([(f, "x>300")])
    check("타입 범위(uint8) 밖이면 unsat — 값을 지어내지 않는다", r["status"] == "unsat", r)
    # (2026-12-06) 빼기 결과는 음수가 될 수 없다(0.8 revert · 그 전 감싸기) — x - y < 0 은 unsat
    p = ZP.Z3Plan(v, {}, {})
    f = p.formula({"t": "bin", "op": "<", "l": {"t": "bin", "op": "-", "l": ref("x"), "r": ref("y")}, "r": lit(0)}, True)
    check("x - y < 0 은 unsat(뺄셈 곁조건)", p.solve([(f, "x-y<0")])["status"] == "unsat")
    # (2026-12-06) 펼친 callee: 값 = return 식, 곁조건 = 본문 require. guard 를 거짓으로 원해도 곁조건은 유지
    bv = {"x": {"kind": "int", "signed": False, "bits": 8, "pref": 3}, "y": {"kind": "int", "signed": False, "bits": 8, "pref": 9}}
    g = {"t": "guard", "fn": "sub", "conds": [{"t": "bin", "op": "<=", "l": ref("y"), "r": ref("x")}],
         "v": {"t": "bin", "op": "-", "l": ref("x"), "r": ref("y")}}
    p = ZP.Z3Plan(bv, {}, {})
    f = p.formula({"t": "bin", "op": ">", "l": g, "r": lit(10)}, True)
    r = p.solve([(f, "x.sub(y)>10")])
    check("guard 참: y <= x 이고 x - y > 10", r["status"] == "changed" and r["changed"].get("x", 3) - r["changed"].get("y", 9) > 10
          and r["changed"].get("y", 9) <= r["changed"].get("x", 3), r)
    p = ZP.Z3Plan(bv, {}, {})
    gb = {"t": "guard", "fn": "ok", "conds": [{"t": "bin", "op": ">", "l": ref("x"), "r": lit(5)}], "v": {"t": "lit", "v": "true"}}
    f = p.formula({"t": "not", "a": gb}, True)
    check("bool guard 를 거짓으로 = 불가능(값이 늘 참) — 곁조건이 거짓인 해를 쓰지 않는다", p.solve([(f, "!ok(x)")])["status"] == "unsat")
    # (2026-12-07) 40 자리 hex 리터럴 = 주소(Solidity 주소 리터럴, 엔진 D2-38 과 같은 규칙). 예전엔 parse_literal 이 정수로 먼저 잡아
    #   주소 칸과의 비교가 종류 불일치로 번역에서 빠졌다(외부 LLM 검토가 짚음)
    A40 = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
    av = {"owner": {"kind": "addr", "signed": False, "bits": 160, "pref": 1}}
    p = ZP.Z3Plan(av, {}, {})
    f = p.formula({"t": "bin", "op": "==", "l": ref("owner"), "r": lit(A40)}, True)
    check("주소 칸 == 40 자리 hex 리터럴 — 번역된다", f is not None)
    r = p.solve([(f, "owner==A40")]) if f is not None else None
    check("주소 칸 == 40 자리 hex 리터럴 — 그 주소로 맞춘다", r is not None and r.get("changed", {}).get("owner") == int(A40, 16), r)
    check("40 자리 hex 가 아닌 16 진 = 정수 그대로", ZP.parse_literal("0xff") == ("int", 255))


# ── (v23 사본, 검증 요청 2026-12-23) 조건 입력을 엔진 entry_conditions 에서 AST 경로(ast_conds.Walk → base_point.build_case → z3_ast)로 옮겼다.
#   27-15·27-16: 생성기 조건은 solc AST 에서 뽑는다 — 엔진 조건 수집은 지울 대상(27-13). 이 시험은 정본 생성기(27-55)가 같이 쓰는
#   z3_plan 번역기의 회귀다. 엔진 조건 트리에만 있던 단언(guard 트리 모양·written_before 집합)은 뺐고, 뺀 목록은 LOG_impl I-218 이어서 45.
#   정상 출구 판정은 MC._diagnose(엔진 조건 필요) 대신 출구 도달(MC._exit_kind = normal_exit_may_reach).
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import base_point as BPm  # noqa: E402
import z3_ast as ZA  # noqa: E402

SOLC_AST = SP.SOLC_DIR / "solc-0.8.9.exe"


def walk_of(src, contract, fn):
    u = SP.compile_unit({"T.sol": src}, SOLC_AST)
    assert u.out is not None, u.err
    ast = AC.Ast(u.out, {"T.sol": src.encode()})
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == contract)
    return AC.Walk(ast, fd, ast.contracts[contract][0])


def build(src, contract, fn, params):
    """정본 생성기 길(B0 + z3_ast) — (body, errs, 출구 종류, z3 기록)."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        s.set_target_param_types([p["type"] for p in params])
        st = s.structure(contract=contract, func=fn)
    w = walk_of(src, contract, fn)
    finfo = {"params": params, "contract": contract, "name": fn, "sig": "%s(%s)" % (fn, ",".join(p["type"] for p in params))}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, contract), "index_kind": s._index_kind_of,
          "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
          "recv_resolved": w.recv_resolved(), "recv_written": w.recv_written(),
          "env_reads": w.env_reads, "value_transfers": w.value_transfers,
          "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
    body, _invalid = BPm.build_case(finfo, st.debug_slots, kw, w)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(body["iqdebug"], contract=contract, func=fn)
    errs = [d for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return body, errs, MC._exit_kind(ev.cfg), (body.get("base_point") or {}).get("z3") or {}


REACH = "normal_exit_may_reach"


def whys(z):
    return [w_ for u in z.get("untranslated") or [] for w_ in u.get("why") or []]


def e2e():
    print("[정본 생성기 끝까지 — 엔진 검증]")
    body, errs, ex, z = build(SRC, "C", "f", [{"name": "amount", "type": "uint256"}, {"name": "expiry", "type": "uint256"}])
    iq = body["iqdebug"]
    check("f: 부드러운 제약을 모두 맞춘다(B0 가 먼저 맞추면 z3 는 kept)", z.get("status") in ("kept", "changed") and z.get("soft_sat") == z.get("soft_total")
          and not z.get("untranslated"), z)
    check("f: paused == false → false", iq.get("paused", {}).get("v") == "false", iq.get("paused"))
    check("f: done[msg.sender] == false → false", iq.get("done[msg.sender]", {}).get("v") == "false", iq.get("done[msg.sender]"))
    check("f: guard == NOT_ENTERED(상수) → 1", iq.get("guard", {}).get("lo") == "1", iq.get("guard"))
    check("f: entered == notEntered(상태변수끼리)", iq.get("entered", {}).get("lo") == iq.get("notEntered", {}).get("lo"),
          (iq.get("entered"), iq.get("notEntered")))
    check("f: amount >= THRESHOLD", int(iq.get("amount", {}).get("lo", 0)) >= 1000, iq.get("amount"))
    check("f: expiry >= 문맥 block.timestamp(고정)", int(iq.get("expiry", {}).get("lo", 0)) >= MC.CONTEXT["block.timestamp"]
          and body["context"].get("block.timestamp") == MC.CONTEXT["block.timestamp"], (iq.get("expiry"), body["context"]))
    check("f: modifier || — owner 나 timelock 이 sender", iq.get("owner", {}).get("id") == MC.SENDER_ID
          or iq.get("timelock", {}).get("id") == MC.SENDER_ID, (iq.get("owner"), iq.get("timelock")))
    check("f: 입력 오류 없음", not errs, [str(d.message) for d in errs])
    check("f: 정상 출구에 닿는다", ex == REACH, ex)
    body, errs, ex, z = build(SRC, "C", "g", [{"name": "a", "type": "uint256"}, {"name": "b", "type": "uint256"}])
    a, b = int(body["iqdebug"]["a"]["lo"]), int(body["iqdebug"]["b"]["lo"])
    check("g: a > 5 || b > 5 를 맞춘다", a > 5 or b > 5, body["iqdebug"])
    #   옛 판(엔진 조건)은 지역변수 t 의 조건을 untranslated 로 두었다. AST 길은 지역 별칭(t = a + b)으로 a + b != 3 을 번역한다.
    check("g: 지역변수 조건 t != 3 은 별칭 a + b 로 번역되어 맞춘다", not z.get("untranslated") and a + b != 3, (z, a, b))
    check("g: 정상 출구에 닿는다", ex == REACH and not errs, (ex, [str(d.message) for d in errs]))


def inline():
    print("[호출 펼치기 — callee 본문]")
    body, errs, ex, z = build(SRC2, "D", "claim", [])
    check("claim: z3 가 맞춘다", z.get("status") in ("kept", "changed") and not z.get("untranslated"), z)
    check("claim: 정상 출구에 닿는다", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))
    body, errs, ex, z = build(SRC2, "D", "weird", [{"name": "a", "type": "uint256"}])
    check("weird: 이름이 sub 여도 본문(a + b)대로 — a + 5 > 100 의 가장 가까운 해 96(빼기로 읽었으면 106)",
          int(body["iqdebug"]["a"]["lo"]) == 96, body["iqdebug"]["a"])
    check("weird: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs]))
    body, errs, ex, z = build(SRC2, "D", "branch", [{"name": "a", "type": "uint256"}])
    check("branch: 갈래 있는 본문은 펼치지 않는다 — 그 검사는 untranslated", bool(z.get("untranslated")), z)


def args_and_paths():
    print("[호출 쪽 인자 · 본문 안 경로/전역]")
    body, errs, ex, z = build(SRC3, "E", "mint", [])
    check("mint: hasRole 본문의 members[role][acc] → 칸 members[MINTER][msg.sender] = true",
          (body["iqdebug"].get("members[MINTER][msg.sender]") or {}).get("v") == "true", body["iqdebug"])
    check("mint: z3 번역 불가 없음", not z.get("untranslated"), z)
    check("mint: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))
    body, errs, ex, z = build(SRC3, "E", "viaThis", [])
    check("viaThis: this.mintExt() 안의 msg.sender 를 대상의 msg.sender 칸으로 옮기지 않는다", "members[MINTER][msg.sender]" not in body["iqdebug"],
          body["iqdebug"])
    body, errs, ex, z = build(SRC3, "E", "deposit", [{"name": "x", "type": "uint256"}])
    check("deposit: z3 번역 불가 없음", not z.get("untranslated"), z)
    iq = body["iqdebug"]
    _v = lambda k: int((iq.get(k) or {}).get("lo", -1))
    check("deposit: 같은 callee(sub)를 두 번 펼쳐도 지역 c 는 그 걸음의 인자로 — x <= claimed, claimed - x <= total",
          0 <= _v("x") <= _v("claimed") and _v("claimed") - _v("x") <= _v("total"), iq)
    check("deposit: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))


def written_before():
    print("[먼저 쓰인 상태변수 — 진입 값 조건에서 뺀다]")
    body, errs, ex, z = build(SRC4, "F", "mint", [])
    check("mint: acc 를 block.number 로 바꾸지 않는다 — mintFresh 의 조건은 written_before 로 untranslated",
          not any(ch["slot"] == "acc" for ch in z.get("changed") or []) and "written_before" in whys(z), z)
    check("mint: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))
    body, errs, ex, z = build(SRC4, "F", "init", [])
    check("init: unsat 아님(acc == 0 과 acc == block.number 가 부딪히지 않는다)", z.get("status") != "unsat" and not z.get("unsat"), z)
    check("init: require(acc == 0) 은 진입 값 조건 그대로 — acc = 0", (body["iqdebug"].get("acc") or {}).get("lo") == "0", body["iqdebug"])
    check("init: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))
    body, errs, ex, z = build(SRC4, "F", "withdraw", [{"name": "x", "type": "uint256"}])
    check("withdraw: 같은 문장의 쓰기는 그 안 sub 의 require 보다 뒤 — written_before 없음", "written_before" not in whys(z), z)
    check("withdraw: z3 번역 불가 없음", not z.get("untranslated"), z)
    check("withdraw: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))


SRC_LIT = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract L {
    address owner;
    uint256 z;
    function f(uint256 a) public {
        require(owner == 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed, "owner");
        z = a;
    }
}
"""


def address_literal():
    print("[주소 리터럴 — 40 자리 hex]")
    body, errs, ex, z = build(SRC_LIT, "L", "f", [{"name": "a", "type": "uint256"}])
    lit = int("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", 16)
    al = [k for k, v in body["addresses"].items() if v.get("id") == lit]
    check("f: 리터럴 주소 별칭이 생긴다(hex = 그 주소, id = 정수값)", len(al) == 1 and body["addresses"][al[0]]["hex"] == "0x%040x" % lit,
          body["addresses"])
    check("f: owner = 그 주소", body["iqdebug"].get("owner", {}).get("id") == lit, body["iqdebug"].get("owner"))
    check("f: z3 번역 불가 없음", not z.get("untranslated"), z)
    check("f: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs]))



SRC5 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function bal() external view returns (uint256);
}
contract G {
    struct H {
        IT t;
    }
    mapping(uint256 => H) hs;
    uint256 z;
    function tok(uint256 k) internal view returns (IT) {
        H storage h = hs[k];
        return h.t;
    }
    function twoRecv() public {
        require(tok(1).bal() > 5 && tok(2).bal() == 0, "r");
        z = 1;
    }
    function tokM(uint256 k) internal view returns (IT) {
        H memory m;
        m.t = hs[k].t;
        return m.t;
    }
    function twoRecvM() public {
        require(tokM(1).bal() > 5 && tokM(2).bal() == 0, "m");
        z = 2;
    }
    struct Q {
        uint256 a;
    }
    mapping(uint256 => uint256) vals;
    function fq(uint256 k) internal view returns (uint256) {
        Q memory q;
        q.a = vals[k];
        return q.a;
    }
    function twoField() public {
        require(fq(1) > 5 && fq(2) == 0, "f");
        z = 3;
    }
}
"""


SRC6 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K {
    struct P {
        uint256 v;
    }
    mapping(uint256 => P) ps;
    mapping(uint256 => uint256[]) arrs;
    uint256 z;
    function g(uint256 k) internal view returns (uint256) {
        P storage p = ps[k];
        return p.v;
    }
    function twoPtr() public {
        require(g(1) > 5 && g(2) == 0, "p");
        z = 1;
    }
    function ga(uint256 k) internal view returns (uint256) {
        uint256[] storage a = arrs[k];
        return a[0];
    }
    function twoArr() public {
        require(ga(1) > 5 && ga(2) == 0, "a");
        z = 2;
    }
    function gw(uint256 k) internal {
        P storage p = ps[k];
        p.v = 7;
    }
    function twoWrite(uint256 x) public {
        require(ps[1].v > 5, "w1");
        gw(2);
        require(ps[1].v + x > 9, "w2");
        z = 3;
    }
}
"""


def refs_of(src, contract, fn):
    """생성기 번역만(엔진 없음) — 조건 트리에 나온 칸 이름."""
    w = walk_of(src, contract, fn)
    seen = []

    def go(x):
        if isinstance(x, dict):
            if x.get("t") == "ref":
                seen.append(x["label"])
            for v in x.values():
                go(v)
    tr = ZA.Tr(w, lambda k: True, set())
    softs, _ = ZA.soft_list(w, tr)
    for s in softs:
        go(s[2])
    return seen


def alias_frame():
    print("[같은 callee 를 두 번 펼친 지역 별칭 — 그 걸음의 치환으로]")
    #   (v23, 2026-12-23, LOG_impl I-218 이어서 45) 지역 값 별칭 표(_val_alias)는 선언마다 하나라 예전엔 마지막 걸음의 치환으로 풀었다 —
    #   g(1)·g(2) 가 모두 ps[2].v 가 되었다(본 폴더 생성기에도 있던 결함). 고치기 전 규칙으로 실패하는 것은 aux/alias_revert_check.py.
    body, errs, ex, z = build(SRC6, "K", "twoPtr", [])
    iq = body["iqdebug"]
    check("twoPtr: 포인터 필드 읽기 두 번 — ps[1].v > 5, ps[2].v == 0 을 맞춘다",
          not z.get("untranslated") and int((iq.get("ps[1].v") or {}).get("lo", 0)) > 5 and (iq.get("ps[2].v") or {}).get("lo") == "0", (z, iq))
    check("twoPtr: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], iq))
    r = refs_of(SRC6, "K", "twoArr")
    check("twoArr: 포인터 배열 원소 두 번 — 번역이 arrs[1][0]·arrs[2][0] 로 나뉜다", sorted(set(r)) == ["arrs[1][0]", "arrs[2][0]"], r)
    body, errs, ex, z = build(SRC6, "K", "twoArr", [])
    check("twoArr: 정상 출구", ex == REACH and not errs, (ex, [str(d.message) for d in errs], body["iqdebug"]))
    #   twoRecv: 엔진의 IReturn 칸은 아직 수신자를 가르지 않아(`IT().bal()` 하나 — v23 남은 일 "IReturn 인자·수신자") 끝까지 시험은 그때 더한다.
    #   여기서는 생성기 번역만 본다.
    r = refs_of(SRC5, "G", "twoRecv")
    check("twoRecv: 두 수신자가 다른 이름 hs[1].t.bal()·hs[2].t.bal() 로 번역된다(생성기 번역)",
          sorted(set(r)) == ["hs[1].t.bal()", "hs[2].t.bal()"], r)


if __name__ == "__main__":
    unit()
    e2e()
    inline()
    args_and_paths()
    written_before()
    address_literal()
    alias_frame()
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
