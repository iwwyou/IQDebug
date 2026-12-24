# -*- coding: utf-8 -*-
"""(2026-12-24, VERIFY_I §80·§81 (가) — 사용자 "응 그렇게 고치고 상수식 접기도 같이 해줘")
초기화식 없는 memory 참조 = 0 값 새 객체. 해석기(D2-27)는 0 으로 보는데 칸 도출(StartFlow)은 뿌리만 ★ 로 두어, 멤버·원소·길이를 읽으면
★ — 칸이 통째(g)가 되어 이름을 잃었다(건전하지만 어긋남). 고친 자리 셋(모양은 delete 와 같음 — A1 _sf_delete_plan):
  · 지역 선언 `S memory s;`(struct 멤버마다 0·중첩 struct·동적 배열 길이 0·정적 배열 원소마다 0) — 반복 안이면 매번 다시
  · 이름 있는 memory 반환 변수의 시작(callee·대상 모두) `returns (S memory r)`
  · 이름 없는 반환의 끝 도달 `returns (S memory) {}`
남는 것: bytes·string 지역·이름 있는 반환(`bytes memory bb;`)은 칸 도출에서 memory 참조가 아니라 값 갈래라 길이를 모른다(칸 g 통째).
  해석기도 그 길이를 ⊤ 로 본다(forge 는 0) — 칸 도출만 0 으로 하면 칸 g[0] 에 넣은 값을 해석기가 쓰지 못해 결과가 ⊤ 였다(해 본 판
  before_next/StartFlow_with_zero2_reverted.py). 해석기(코어) 쪽 빈틈이라 칸 도출은 해석기에 맞춰 둔다 — 아래 KEEP.
  `S memory t = s; t.a = 7` 뒤 s.a 는 {0, 7} — 약한 쓰기라 이름 둘(칸 g 통째, 건전).
실행 값의 기대는 forge 실측(IQDebug_w23_aux/forge_zm — src/ZM.sol 은 temp/zero_mem/ZM.sol 과 같은 글, test/ZM.t.sol 통과).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_zero_mem.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "zero_mem", "ZM.sol"), encoding="utf-8").read()
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


def _iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def session(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="ZM", func=fn)
        st = s.structure(contract="ZM", func=fn)
    return s, sorted((d.kind, d.key) for d in st.debug_slots)


def run(s, fn, vals, outs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(vals, contract="ZM", func=fn)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
    return tuple(str(ex.get(o)) for o in outs), errs


G0 = ("StateVar", "g[0]")
GW = ("StateVar", "g")
# (함수, 있어야 할 칸, 없어야 할 칸, 까닭, [(입력, 기대 출력 — forge 실측)])
CASES = [
    ("structMember", [G0], [GW], "struct 멤버 s.b = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("nestedMember", [G0], [GW], "중첩 struct s.inn.q = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("dynLen", [G0], [GW], "동적 배열 지역 d.length = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("memberDynLen", [G0], [GW], "struct 안 동적 배열 s.d.length = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("staticElem", [G0], [GW], "정적 배열 지역 f[2] = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("memberStaticElem", [G0], [GW], "struct 안 정적 배열 s.f[1] = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("accumX", [("StateVar", "g[0 + x]")], [GW], "누적 `s.a += x` — 0 + x(변수가 든 식은 접지 않는다)",
     [({"x": _iv(7), "g[0 + x]": _iv(107)}, (107,))]),
    ("namedRetCallee", [G0, ("StateVar", "g[5]")], [GW], "callee 의 이름 있는 memory 반환 — r.a = 5 를 쓰고 r.b 는 0",
     [({"g[0]": _iv(100), "g[5]": _iv(105)}, (205,))]),
    ("unnamedRetCallee", [G0], [GW], "이름 없는 반환의 끝 도달 `_unnamed().inn.p` = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("namedRetTarget", [G0], [GW], "대상 자신의 이름 있는 memory 반환 r.b = 0", [({"g[0]": _iv(100)}, (100,))]),
    ("aliasWrite", [GW], [G0], "별칭 t 로 쓴 t.a = 7 — s.a ∈ {0, 7}(약한 쓰기) 이름 둘이라 통째 칸(건전, forge 107)", []),
]
# 남는 것(값 갈래 — memory 참조 아님): bytes 의 길이를 칸 도출·해석기 모두 모른다 — 칸 통째(예전과 같음). forge 100(길이 0).
KEEP = [("bytesLen", [GW], "bytes 지역 bb.length — 해석기도 ⊤(코어 빈틈, forge 0)"),
        ("bytesNamed", [GW], "이름 있는 bytes 반환 r.length — 해석기도 ⊤(코어 빈틈, forge 0)")]


def main():
    print("[(가)] 초기화식 없는 memory 참조 = 0 값 새 객체 — 칸 이름 + 실행 값(forge 실측)")
    for fn, must, mustnot, why, runs in CASES:
        try:
            s, ks = session(fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: 칸 %s 있음, %s 없음 — %s" % (fn, [k for _c, k in must], [k for _c, k in mustnot], why),
              all(m in ks for m in must) and not any(m in ks for m in mustnot), ks)
        for vals, want in runs:
            try:
                got, errs = run(s, fn, vals, ("y",))
            except Exception as e:      # noqa: BLE001
                check("%s: 실행 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
                continue
            exp = tuple("[%d,%d]" % (w, w) for w in want)
            check("%s: 실행 y = %s(forge 실측)" % (fn, want), got == exp and not errs, (got, errs))
    print("[(가)] 남는 것 — 지금 칸")
    for fn, must, why in KEEP:
        try:
            _s, ks = session(fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: 칸 %s — %s" % (fn, [k for _c, k in must], why), all(m in ks for m in must), ks)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
