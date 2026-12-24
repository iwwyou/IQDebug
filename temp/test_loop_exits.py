# -*- coding: utf-8 -*-
"""반복문이 끝나는 길(`loop_exits`) — 함수에 modifier 가 붙어도 붙지 않은 것과 같은 길이 같은 상태로 나온다 (2026-12-19, KNOWN_ISSUES I104).

modifier 를 펼치면 return 의 간선이 RETURN 이 아니라 `_` 뒤의 지점이나 함수의 끝으로 바뀐다. 예전엔 RETURN 과 ERROR 로 가는 것만 모아, modifier 가 하나라도
있으면 반복문 안의 return 이 빠졌다. 늘 return 하는 반복문이면 머리에서 갈 곳이 없어 "늘 되돌려진다" 로 보였다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_loop_exits.py"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "temp")]
import engine_api
from Dependencies.main import slice_solidity
from test_nav_symmetry import NG, check as nav_check
bad = 0
def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def check(name, ok, extra=""):
    global bad
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok else "   " + str(extra)[:400]))

PRE = """contract C {
    uint256 s;
    uint256 t;
    uint256 lock;
    modifier guard() {
        require(lock == 0);
        lock = 1;
        _;
        lock = 0;
    }
    modifier before() {
        require(t < 100);
        _;
    }
    modifier cond(uint256 k) {
        if (k > 0) {
            _;
        }
    }
    modifier tail() {
        _;
        t = 1;
        t = 2;
    }
    modifier tailCheck() {
        _;
        require(t < 50);
    }
    modifier tailLoop() {
        _;
        for (uint256 j = 0; j < 2; j++) {
            t = j;
        }
    }
"""
MODS = ["", " guard", " before", " cond(a)", " tail", " tailCheck", " tailLoop", " guard tail", " tail guard", " before tail", " guard cond(a) tail"]
LOOPS = {
    "늘 return": "for (uint256 i = 0; i < 3; i++) {\ns = 7;\nreturn 5;\n}\ns = 9;",
    "때로 return": "for (uint256 i = 0; i < 3; i++) {\nif (i == a) {\ns = 7;\nreturn 5;\n}\n}\ns = 9;",
    "while": "while (s < a) {\nif (s == 2) {\nreturn 6;\n}\ns += 1;\n}\ns = 9;",
    "안쪽 반복문의 return": "for (uint256 i = 0; i < 3; i++) {\nfor (uint256 j = 0; j < 2; j++) {\nif (j == a) {\ns = 8;\nreturn 5;\n}\n}\n}\ns = 9;",
    "return·break·require": "for (uint256 i = 0; i < 9; i++) {\nif (i == a) {\nbreak;\n}\nrequire(s < 50);\nif (s == 5) {\nreturn 7;\n}\ns += 1;\n}\ns = 9;",
    "try 안의 return": "for (uint256 i = 0; i < 3; i++) {\ntry this.p(i) {\nif (i == a) {\nreturn 5;\n}\n} catch {\ns = 3;\nreturn 6;\n}\n}\ns = 9;",
    "do while": "do {\nif (s == a) {\nreturn 5;\n}\ns += 1;\n} while (s < 4);\ns = 9;",
}
def ind(b):
    k, out = 2, []
    for l in b.split("\n"):
        if l.startswith("}"): k -= 1
        out.append("    " * k + l)
        if l.endswith("{"): k += 1
    return "\n".join(out)

def src(mod, code, inner):
    body = "    function %s(uint256 a) %s%s returns (uint256) {\n%s\n    }\n"
    p = "    function p(uint256 a) public {\n        require(a < 2);\n        t = t + 0;\n    }\n"
    if not inner:
        return PRE + p + body % ("f", "public", mod, ind(code)) + "}\n"
    return PRE + p + body % ("g", "internal", mod, ind(code)) + "    function f(uint256 a) public returns (uint256) {\n        return g(a);\n    }\n}\n"

iv = lambda a, b: {"t": "interval", "lo": str(a), "hi": str(b)}
def run(mod, code, inner):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        e = engine_api.EngineSession(); e.analyze(slice_solidity(src(mod, code, inner)), contract="C", func="f")
        ev = e.evaluate(_v23_drop(e, {"s": iv(0, 60), "t": iv(0, 60), "lock": iv(0, 0), "a": iv(1, 4)}, {"s", "t", "lock", "a"}), contract="C", func="f")
    cfg = next(iter(ev.callees.values())) if inner else ev.cfg
    return cfg

def exits(cfg):
    """반복문 머리(줄 순서)마다 끝나는 길 — (종류, 갈 수 있는가, s 의 값). modifier 자신의 반복문은 뺀다."""
    return [sorted((x.kind, x.feasible, x.state.get("s", "")) for x in n.loop_exits or []) for n in sorted(cfg.nodes, key=lambda n: n.src_line) if n.loop_exits and n.origin is None and "loop_body" not in n.flags]

for inner in (False, True):
    for name, code in LOOPS.items():
        base = None
        for mod in MODS:
            tag = ("불린 함수 " if inner else "") + f"[{mod.strip() or 'modifier 없음'}] {name}"
            # cond 는 a 를 좁혀야 본문에 들어가므로 같은 입력의 modifier 없는 것과 견준다
            want = run("", code, inner) if "cond" not in mod else None
            cfg = run(mod, code, inner)
            got = exits(cfg)
            if mod == "":
                base = got
                check(tag + " 길이 있다", bool(got) and all(any(k == "return" for k, *_ in g) for g in got), got)
            elif "cond" not in mod:
                check(tag, got == base, (got, base))
            else:
                check(tag + " return 의 길", [sorted({k for k, *_ in g}) for g in got] == [sorted({k for k, *_ in g}) for g in base], (got, base))
            check(tag + " other 없음", not any(k == "other" for g in got for k, *_ in g), got)
            # (v23 사본, 검증 요청 2026-12-23) 경우마다 갈 수 있는 return 이 적어도 하나 — I104 는 갈 수 있는 return 이 사라지는 꼴이라, 머리마다의
            #   조건부 검사(아래 "닿는 곳")와 got == base 만으로는 모든 판에서 똑같이 사라지면 잡지 못한다. 일곱 꼴 모두 설계상 갈 수 있는 return 이 있다
            #   (a ∈ [1,4]·s ∈ [0,60] 입력, guard 의 lock = 0, before 의 t < 100, cond 의 a ≥ 1 — 모두 본문에 들어갈 길이 있다).
            check(tag + " 갈 수 있는 return", any(k == "return" and feas for g in got for k, feas, *_ in g), got)
            # 머리에서 return 의 길로 실제로 갈 수 있다 — 닿는 곳은 `_` 뒤의 첫 지점, 없으면 함수의 끝
            ng = NG(cfg)
            for h in cfg.nodes:
                if not h.loop_exits or h.origin is not None or "loop_body" in h.flags: continue
                ret = [x for x in h.loop_exits if x.kind == "return" and x.feasible]
                to = {ng.cfg.exit if x.to == cfg.return_exit else ng.land_fwd(x.to) for x in ret}
                check(tag + " 닿는 곳", not ret or (None not in to and to <= set(ng.succ(h.id))), to)
            v = nav_check(tag, cfg)
            check(tag + " 탐색 규칙", not v, v)
print("통과" if not bad else f"실패 {bad}")
sys.exit(1 if bad else 0)
