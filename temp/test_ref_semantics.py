# -*- coding: utf-8 -*-
"""memory 참조 재바인딩·복사·약한 쓰기의 건전성 (2026-12-05, DECISIONS D2-42 후속, KNOWN_ISSUES I32-1).

D2-42 뒤 같은 자리를 다시 묶으면 같은 숨은 index 변수를 고쳐 쓴다. 외부 검토가 지적한 위험 — 참조를 복사해 둔 뒤(`saved = r`) 원래
변수를 다시 묶으면 saved 가 따라 움직이는가, 같은 함수가 두 번 돌려준 참조가 섞이는가, 불확실한 참조를 통한 쓰기가 weak 인가 — 를
forge 실측값(solc 0.8.38, `temp/ref_semantics/RefSem.sol`, 입력 rs = [(10,0), (20,1)])과 대조한다.

판정: forge 값 ∈ 엔진 구간(건전) 이 필수. 정확(구간 = 한 값)이어야 하는 사례는 따로 표시. 루프 사례가 넓은 것은 비관계형 도메인에서
루프 머리가 모든 반복의 i 를 합치기 때문이다(예상된 정밀도 손실 — 틀린 값이 아니다).
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_ref_semantics.py
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = open(os.path.join(ROOT, "temp", "ref_semantics", "RefSem.sol"), encoding="utf-8").read()
SRC = "\n".join(l for l in SRC.splitlines() if not l.startswith(("// SPDX", "pragma")))


def I(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


INP = {"rs[0].oi": I(10), "rs[0].ci": I(0), "rs[1].oi": I(20), "rs[1].ci": I(1), "total": I(0), "total2": I(0)}
# 함수: ((total, total2) forge 실측, 정확해야 하는 변수들, 현재 엔진 구간 — 정밀도가 바뀌면 알 수 있게)
CASES = {
    "savedRebind":       ((10, None), set(), {"total": (10, 20)}),
    "twoCalls":          ((10, 7), {"total", "total2"}, {}),
    "weakWrite":         ((10, 7), set(), {"total": (7, 10), "total2": (7, 20)}),
    "plainAlias":        ((10, 7), {"total", "total2"}, {}),
    "writeThroughSaved": ((99, 20), set(), {"total": (10, 99), "total2": (20, 99)}),
    "indexChanges":      ((5, 20), {"total", "total2"}, {}),
}

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def interval(v):
    s = str(v)
    if not s.startswith("["):
        return None
    lo, hi = s.strip("[]").split(",")
    return int(lo), int(hi)


def main():
    for fn, ((fa, fb), exact, now) in CASES.items():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                s = engine_api.EngineSession()
                s.analyze(slice_solidity(SRC), contract="RefSem", func=fn)
                # (B-2026-12-15-413, VERIFY_I §132·§133) 칸이 아니게 된 입력(쓰기만 하는 자리, DECISIONS 56)만 이름으로 빼고 입력 오류가 없음을 단언 — 예전엔 넣고 거부되게 두었다
                ev = s.evaluate({k: v for k, v in INP.items() if not (k in ("total", "total2") and s.match_slot(k) is None)}, contract="RefSem", func=fn)
            check(fn + " — 입력 오류 없음(B-413)", not [d for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"],
                  [d.message[:100] for d in ev.diagnostics or []])
        except Exception as e:                                   # noqa: BLE001
            check(fn + " — 해석", False, "%s: %s" % (type(e).__name__, e))
            continue
        ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
        for var, want in (("total", fa), ("total2", fb)):
            if want is None:
                continue
            r = interval(ex.state.get(var))
            check(f"{fn}.{var}: forge {want} ∈ 엔진 {r}", r is not None and r[0] <= want <= r[1], ex.state.get(var))
            if var in exact:
                check(f"{fn}.{var}: 정확", r == (want, want), r)
            elif var in now:
                check(f"{fn}.{var}: 구간 {now[var]} 그대로(정밀도 변화 감지)", r == now[var], r)
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")


if __name__ == "__main__":
    main()
