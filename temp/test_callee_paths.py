# -*- coding: utf-8 -*-
"""(2026-12-17, DECISIONS C-42, KNOWN_ISSUES I49·I51·I52) callee 기록은 확정된 값으로, 호출 경로마다, 한 번이다.
A–E 와 상태 계약은 검증 세션 재현(c3_nested_probe.py·c3_nested_states.py). S1 조건식 안 호출 · S2 루프 탈출 요약 · S3 오버로드·modifier 구조 · S4 조건식 안 쓰기 · N1 좁힌 뒤 불가가 된 갈래."""
import contextlib, io, os, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api
from Dependencies.main import slice_solidity

FAILS, RECAP = [], []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  — %s" % (extra,)))
    if not ok:
        FAILS.append(name)


def run(body):
    src = "contract C {\n    uint256 x;\n    uint256 public t;\n%s\n}" % body
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(src), contract="C", func="f")
        v = {d.key: {"t": "interval", "lo": "0", "hi": "10" if d.key == "x" else "0"} for d in st.debug_slots
             if d.kind == "StateVar" and d.valueKind == "interval"}
        ev = s.evaluate(v, contract="C", func="f")
    RECAP.append(s._ca._callee_recaptured)
    return ev


def follow(ev, *names):
    """대상에서 이름 순서로 Step Into 해서 닿는 callee CFG 들(refs 를 따라간다)."""
    cfgs = [ev.cfg]
    for nm in names:
        cfgs = [ev.callees[r.key] for c in cfgs for n in c.nodes for r in (n.callees or []) if r.enterable and r.name == nm]
    return cfgs


def seen(cfg, var):
    return sorted({n.in_state[var] for n in cfg.nodes if var in (n.in_state or {})})


H = """    function h(uint256 z) internal {
        require(z > 5);
        t = z;
    }
"""
G = """    function g(uint256 y) internal {
        h(y);
    }
"""
F = "    function f() public {\n%s\n    }"
for name, body, want in [
        ("A g(x); g(7)", H + G + F % "        g(x);\n        g(7);", "both"),
        ("B g(7); g(x)", H + G + F % "        g(7);\n        g(x);", "both"),
        ("C h(x); h(7)", H + F % "        h(x);\n        h(7);", "both"),
        ("D g(x)", H + G + F % "        g(x);", "both"),
        ("E g 안에서 h(y); h(7)", H + "    function g(uint256 y) internal {\n        h(y);\n        h(7);\n    }\n" + F % "        g(x);", "both")]:
    ev = run(body)
    check("%s — 종료 양상" % name, ev.termination["mode"] == want, ev.termination)

HS = "    function h(uint256 z) internal {\n        t = z;\n    }\n"
ev = run(HS + G + F % "        g(x);\n        g(7);")
got = [seen(c, "z") for c in follow(ev, "g", "h")]
check("경로마다 h 의 z", got == [["[0,10]"], ["[7,7]"]], got)

# S1 조건식 안의 호출 — h 가 받는 값은 좁히기 전의 x
ev = run("    function h(uint256 z) internal pure returns (bool) {\n        return z < 100;\n    }\n"
         + F % "        require(h(x) && x > 5);\n        t = x;")
got = [seen(c, "z") for c in follow(ev, "h")]
check("S1 조건식 안 호출의 z", got == [["[0,10]"]], got)

# S2 루프 탈출 요약 — 첫 호출은 return 으로 나갈 수 있고 둘째는 없다
ev = run("    function h(uint256 z) internal {\n        for (uint256 i = 0; i < 3; i++) {\n            if (z < 5) {\n                return;\n"
         "            }\n        }\n        t = z;\n    }\n" + F % "        h(x);\n        h(7);")
got = [sorted(e.kind for n in c.nodes for e in (n.loop_exits or []) if e.feasible) for c in follow(ev, "h")]
check("S2 호출마다 루프 탈출 경로", len(got) == 2 and "return" in got[0] and "return" not in got[1] and bool(got[1]), got)   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다

# S3 오버로드·modifier 있는 callee 의 구조
ev = run("    function h(uint256 z) internal {\n        t = z;\n    }\n    function h(uint256 z, uint256 w) internal {\n        t = z + w;\n    }\n"
         + F % "        h(x, 1);")
got = [seen(c, "w") for c in follow(ev, "h")]
check("S3 오버로드 callee 의 w", got == [["[1,1]"]], got)
ev = run("    modifier m() {\n        require(x < 100);\n        _;\n    }\n    function h(uint256 z) internal m {\n        t = z;\n    }\n"
         + F % "        h(x);")
got = [sorted({n.cond_type for n in c.nodes if n.cond_type}) for c in follow(ev, "h")]
check("S3 modifier 의 require 노드", got == [["require"]], got)

# N1 넓힌 뒤에만 들어갔다가 좁힌 뒤 불가가 된 갈래 — 도달 불가 노드에 매달린 호출이 남지 않는다
ev = run("    function h(uint256 z) internal {\n        require(z > 5);\n        t = z;\n    }\n"
         + F % "        for (uint256 i = 0; i < 400; i++) {\n            if (i > 500) {\n                h(0);\n            }\n        }")
bad = [(n.name, r.label) for n in ev.cfg.nodes for r in (n.callees or []) if r.enterable and any("⊥" in v for v in n.state.values())]
dead = [s for s in ev.termination["sources"] if ":" in s]
check("N1 도달 불가 노드에 callee 없음", not bad and not (dead and not follow(ev, "h")), (bad, ev.termination))


# S4 조건식 안 호출의 쓰기는 한 번 — 출구 상태(실제 EVM: t = 1, 둘째는 t = 7 이고 참 갈래로 간다)
def exit_t(ev):
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("t")


INC = "    function inc() internal returns (bool) {\n        t += 1;\n        return true;\n    }\n"
for nm, b in [("require(inc())", "        require(inc());"), ("if (inc())", "        if (inc()) {\n            x = 0;\n        }"),
              ("require(inc() && x < 100)", "        require(inc() && x < 100);")]:
    ev = run(INC + F % b)
    check("S4 %s 의 출구 t" % nm, exit_t(ev) == "[1,1]", exit_t(ev))
ADD = "    function add() internal returns (bool) {\n        if (t == 0) {\n            t = 1;\n            return true;\n        }\n        return false;\n    }\n"
ev = run(ADD + F % "        if (add()) {\n            t = 7;\n        }")
check("S4 if (add()) 참 갈래", exit_t(ev) == "[7,7]", exit_t(ev))


# S5 (2026-12-17 사용자 결정 "실제 실행 순서대로 해줘", DECISIONS C-44) 한 노드의 호출들은 실제 실행이 끝난 순서로 늘어선다(CallOnce 의 순서 표)
AB = "".join("    function %s() internal returns (uint256) {\n        t = %d;\n        return %d;\n    }\n" % (n, v, v) for n, v in (("a", 1), ("b", 2))) + """    function g(uint256 z) internal pure returns (uint256) {
        return z;
    }
    function k(uint256 p, uint256 q) internal pure returns (uint256) {
        return p + q;
    }
    function c1() internal view returns (bool) {
        return x < 100;
    }
    function c2() internal view returns (bool) {
        return x < 200;
    }
    function owner() internal view returns (address) {
        return address(uint160(x));
    }
    function _msgSender() internal view returns (address) {
        return msg.sender;
    }
"""
for nm, b, want in [
        ("a() + b()", "        x = a() + b();", "b a"), ("g(a())", "        x = g(a());", "a g"), ("k(a(), b())", "        x = k(a(), b());", "a b k"),
        ("g(a() + b())", "        x = g(a() + b());", "b a g"), ("k(a() + b(), g(3))", "        x = k(a() + b(), g(3));", "b a g k"), ("k({q: a(), p: b()})", "        x = k({q: a(), p: b()});", "b a k"),
        ("c1() && c2()", "        require(c1() && c2());", "c1 c2"), ("owner() == _msgSender()", "        require(owner() == _msgSender());", "_msgSender owner"),
        ("문장의 c1() && c2()", "        bool r = c1() && c2();\n        x = r ? 1 : 0;", "c1 c2"),
        ("루프 첫 방문에 앞 호출이 빠진다(인자)", "        for (uint256 i = 0; i < 3; i++) {\n            x = k(i > 0 ? a() : 0, b());\n        }", "a b k"),
        ("루프 첫 방문에 뒤 호출이 빠진다(이항)", "        for (uint256 i = 0; i < 3; i++) {\n            x = a() + (i > 0 ? b() : 0);\n        }", "b a"),
        ("루프 안 조건, 첫 방문에 c1 이 빠진다", "        for (uint256 i = 0; i < 3; i++) {\n            if ((i == 0 || c1()) && c2()) {\n                x = i;\n            }\n        }", "c1 c2"),
        ("루프 조건", "        for (uint256 i = 0; i < a() + b(); i++) {\n            x = i;\n        }", "b a")]:
    ev = run(AB + F % b)
    got = [" ".join(r.name for r in n.callees if r.enterable) for n in ev.cfg.nodes if any(r.enterable for r in (n.callees or []))]
    check("S5 %s 의 순서" % nm, got == [want], got)
ev = run(AB + F % "        x = a() + b();")
got = [c.nodes and next(n.state.get("t") for n in c.nodes if n.id == c.exit) for nm in ("b", "a") for c in follow(ev, nm)]
check("S5 순서대로 값이 이어진다", got == ["[2,2]", "[1,1]"] and [seen(c, "t") for c in follow(ev, "a")][0][0] in ("[1,1]", "[2,2]"), got)


# S6 (2026-12-17 사용자 결정 "응 호출마다 들어가는 걸로 하고 화면에도 보여줘", DECISIONS C-45) 외부 호출은 들어갈 수 없는 항목으로 제자리에, 실행되지 않은 호출은 없다
TOK = "interface IT {\n    function transfer(address to, uint256 v) external returns (bool);\n    function price() external view returns (uint256);\n}\n"
MORE = """    function sub(uint256 p, uint256 q) internal pure returns (uint256) {
        require(q <= p);
        return p - q;
    }
    function bad() internal pure returns (uint256) {
        require(false);
        return 1;
    }
    function inc() internal returns (bool) {
        t += 1;
        return true;
    }
    function msgOf(uint256 p) internal pure returns (string memory) {
        return "a";
    }
"""
for nm, b, want in [
        ("외부 호출의 인자", "        IT(address(7)).transfer(msg.sender, sub(x, 1));", "sub IT(address(7)).transfer!"), ("외부 호출이 안쪽", "        x = sub(x, IT(address(7)).price());", "IT(address(7)).price! sub"),
        ("require 안의 외부 호출", "        require(IT(address(7)).transfer(msg.sender, sub(x, 1)));", "sub IT(address(7)).transfer!"), ("이항 — 외부 호출과 내부 호출", "        x = sub(x, 1) + IT(address(7)).price();", "IT(address(7)).price! sub"),
        ("해시·인코딩의 인자", "        bytes32 h = keccak256(abi.encode(g(x)));", "g"), ("emit 의 인자", "        emit Ev(sub(x, 1));", "sub"), ("require 의 글 — 오류 문구를 만드는 함수는 실행하지 않는다(C-45 의 예외)", "        require(x >= 0, msgOf(x));", "C.msgOf!"),
        ("실행되지 않는 호출", "        x = 1;\n        bool r = x > 5 && inc();", ""), ("실행될 수도 있는 호출", "        bool r = x > 5 && inc();", "inc"), ("되돌려진 뒤의 호출은 없다", "        require(a() > bad());", "bad"),
        ("뒤가 되돌려지면 앞의 것까지", "        require(bad() > a());", "a bad"), ("삼항은 조건 → 참 → 거짓", "        x = c1() ? (x > 3 ? a() : b()) : g(3);", "c1 a b"), ("외부 호출만", "        x = IT(address(7)).price();", "IT(address(7)).price!")]:
    src = TOK + "contract C {\n    event Ev(uint256 v);\n    uint256 x;\n    uint256 public t;\n%s\n}" % (AB + MORE + F % b)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            st = s.analyze(slice_solidity(src), contract="C", func="f")
            v = {d.key: {"t": "interval", "lo": "0", "hi": "10" if d.key == "x" else "0"} for d in st.debug_slots if d.kind == "StateVar" and d.valueKind == "interval"}
            ev = s.evaluate(v, contract="C", func="f")
    except Exception as e:                      # noqa: BLE001 — (2026-12-23 검증 요청) 한 경우의 예외가 뒤 경우를 가리지 않게 FAIL 로 센다
        check("S6 %s" % nm, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
        continue
    RECAP.append(s._ca._callee_recaptured)
    got = " ".join(r.name if r.enterable else r.label + "!" for n in ev.cfg.nodes for r in (n.callees or []))
    check("S6 %s" % nm, got == want, got)

check("어느 경우에도 같은 자리를 두 번 기록하지 않았다", not any(RECAP), RECAP)
print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(bool(FAILS))
