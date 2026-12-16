# -*- coding: utf-8 -*-
"""초안(LOG_impl I-168, KNOWN_ISSUES I49) — callee 상태는 호출 경로마다 따로다. 실행한 적 없음. 고친 뒤 temp/test_callee_paths.py 로 옮긴다.
A–E 와 상태 계약은 검증 세션 재현(c3_nested_probe.py·c3_nested_states.py). S1–S3 은 CALLEE_PATH_KEY_DESIGN §5 의 의심 확인용이다."""
import contextlib, io, os, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api
from Dependencies.main import slice_solidity

FAILS = []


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
        return s.evaluate(v, contract="C", func="f")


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
check("S2 호출마다 루프 탈출 경로", len(got) == 2 and "return" in got[0] and "return" not in got[1], got)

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

print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(bool(FAILS))
