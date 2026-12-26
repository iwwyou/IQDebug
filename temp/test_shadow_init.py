# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 159 — KNOWN_ISSUES I134, 갈래 B 초안) 가리는 선언의 초기화식은 바깥 이름을 읽는다.
대상 temp/shadow_init/SH.sol(아홉 꼴). 기대값은 forge 실측(IQDebug_w23_aux/pending/shadow_init/forge_sh, 1/1 PASS — 상태 tot=5·st=C·a=1·b=2·sp.n=7):
vTot 6, vEnum C, vTuple (2, 1), vStorage 7, vMem 7, vParam(0, B)=B, vFor 6, vLoop 11, vLocal(3)=8, vCall 11·calls 1, vTupleCall (4, 1)·calls 2.
- 칸: 초기화식이 읽는 바깥 이름의 칸이 있다(예전엔 칸 도출이 가린 뿌리로 풀어 빠졌다).
- 값: 입력을 넣으면 출구 반환값이 forge 값을 담는다(건전) — 반복이 없는 꼴은 그 값 하나(정밀). 예전엔 vEnum A·vTuple (0,0)(건전하지 않음), vStorage 명시 멈춤.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_shadow_init.py (몇 초)."""
import contextlib, io, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity

SRC = open(os.path.join(ROOT, "temp", "shadow_init", "SH.sol"), encoding="utf-8").read()
FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


IV = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}
ADDR = lambda i: {"t": "address", "id": i}
STATE = {"tot": IV(5), "st": {"t": "enum", "v": "C"}, "a": IV(1), "b": IV(2), "sp.n": IV(7), "sp": None}


def run(fn, extra=None):
    try:
        return _run(fn, extra)
    except Exception as e:                                  # noqa: BLE001 — 멈춤도 실패 한 줄로(옛 판 vStorage 는 명시 멈춤)
        return set(), {}, ["%s: %s" % (type(e).__name__, str(e)[:160])]


def _run(fn, extra=None):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="SH", func=fn)
        st = s.structure(contract="SH", func=fn)
        keys = {d.key for d in st.debug_slots}
        want = {k: v for k, v in {**STATE, **(extra or {})}.items() if v is not None}
        inp = {k: v for k, v in want.items() if s.match_slot(k) is not None}
        ev = s.evaluate(inp, contract="SH", func=fn)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message for d in (ev.diagnostics or []) if d.severity == "error"]
    # (조건 ②) 화면에 나가는 모든 상태 글(대상·callee)의 열쇠 — 숨은 임시(␞tup)·`?` 이름이 없어야
    shown = [k for n in ev.cfg.nodes for st in (n.state or {}, n.in_state or {}) for k in st]
    # callee 는 화면에 나가는 꼴(engine_api._callee_view — 기록의 내부 이름을 보이는 이름으로 바꾼 것)으로 본다
    shown += [k for c in (ev.callees or {}).values() for n in engine_api._callee_view(c)["nodes"]
              for st in (n.get("state") or {}, n.get("in_state") or {}) for k in st]
    ex["_shown"] = shown
    return keys, ex, errs


def iv(text):
    m = re.fullmatch(r"\[(-?\d+),(-?\d+)\]", str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def holds(text, v):
    r = iv(text)
    return r is not None and r[0] <= v <= r[1]


def exact(text, v):
    return iv(text) == (v, v)


k, ex, errs = run("vTot")
check("vTot: 칸 tot", "tot" in k, sorted(k))
check("vTot: r = 6 (forge)", exact(ex.get("r"), 6) and not errs, (ex.get("r"), errs))
k, ex, errs = run("vEnum")
check("vEnum: 칸 st", "st" in k, sorted(k))
check("vEnum: r = C (forge) — 예전엔 첫 멤버 A", str(ex.get("r")) == "C" and not errs, (ex.get("r"), errs))
k, ex, errs = run("vTuple")
check("vTuple: 칸 a·b", {"a", "b"} <= k, sorted(k))
check("vTuple: (r, q) = (2, 1) (forge) — 예전엔 (0, 0)", exact(ex.get("r"), 2) and exact(ex.get("q"), 1) and not errs,
      (ex.get("r"), ex.get("q"), errs))
k, ex, errs = run("vStorage")
check("vStorage: 칸 sp.n", "sp.n" in k, sorted(k))
check("vStorage: r = 7 (forge) — 예전엔 명시 멈춤", exact(ex.get("r"), 7) and not errs, (ex.get("r"), errs))
k, ex, errs = run("vMem")
check("vMem: 칸 sp.n 또는 sp", "sp.n" in k or "sp" in k, sorted(k))
check("vMem: r 이 7 을 담는다 (forge)", holds(ex.get("r"), 7) and not errs, (ex.get("r"), errs))
k, ex, errs = run("vParam", {"d": ADDR(0), "w": ADDR(11)})
check("vParam: 칸 d·w", {"d", "w"} <= k, sorted(k))
check("vParam(0, 11): r = 11 (forge: d 가 0 이면 w)", "11" in str(ex.get("r")) and "⊤" not in str(ex.get("r")) and not errs, (ex.get("r"), errs))
k, ex, errs = run("vFor")
check("vFor: 칸 tot", "tot" in k, sorted(k))
check("vFor: s 가 6 을 담는다 (forge)", holds(ex.get("s"), 6) and not errs, (ex.get("s"), errs))
k, ex, errs = run("vLoop")
check("vLoop: 칸 tot", "tot" in k, sorted(k))
check("vLoop: s 가 11 을 담는다 (forge)", holds(ex.get("s"), 11) and not errs, (ex.get("s"), errs))
k, ex, errs = run("vLocal", {"x": IV(3)})
check("vLocal(3): r = 8 (forge)", exact(ex.get("r"), 8) and not errs, (ex.get("r"), errs))
# (조건 ①, 검증 VERIFY_I §123) 초기화식 안의 상태를 바꾸는 호출은 정확히 한 번 — forge test_calls(base=10, calls 0 → vCall, 그다음 calls 1 → vTupleCall)
k, ex, errs = run("vCall", {"base": IV(10), "calls": IV(0)})
check("vCall: 칸 base", "base" in k, sorted(k))
check("vCall: r = 11 (forge: base 10 + inc() 1)", exact(ex.get("r"), 11) and not errs, (ex.get("r"), errs))
check("vCall: 호출 뒤 calls = 1 (inc 가 한 번)", exact(ex.get("calls"), 1), ex.get("calls"))
k, ex, errs = run("vTupleCall", {"calls": IV(1)})
check("vTupleCall: 칸 a·b", {"a", "b"} <= k, sorted(k))
check("vTupleCall: (r, q) = (4, 1) (forge: (b 2 + inc() 2, a 1))", exact(ex.get("r"), 4) and exact(ex.get("q"), 1) and not errs,
      (ex.get("r"), ex.get("q"), errs))
check("vTupleCall: 호출 뒤 calls = 2 (inc 가 한 번)", exact(ex.get("calls"), 2), ex.get("calls"))

# (조건 ②, 검증 VERIFY_I §123) 튜플 가림의 숨은 임시가 화면(대상·callee 상태 글)에 보이지 않는다 — forge test_tuple_mem 8
k, ex, errs = run("vTupleMem")
check("vTupleMem: r = 8 (forge: sp.n 7 + a 1)", exact(ex.get("r"), 8) and not errs, (ex.get("r"), errs))
bad = sorted({x for x in ex.get("_shown", []) if "\x1e" in x or "tup" in x or x.startswith("?")})
check("vTupleMem: 대상·callee 상태 글에 숨은 임시(␞tup·`?` 이름)가 없다", not bad, bad[:10])
for fn in ("vTuple", "vTupleCall"):
    k, ex, errs = run(fn, {"calls": IV(1)} if fn == "vTupleCall" else None)
    bad = sorted({x for x in ex.get("_shown", []) if "\x1e" in x or "tup" in x or x.startswith("?")})
    check("%s: 상태 글에 숨은 임시가 없다" % fn, not bad, bad[:10])

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
