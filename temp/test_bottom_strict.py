"""(2026-12-03) ⊥ strictness — 도달 불가 환경은 refine·분기 판정·문장 실행에서 그대로 ⊥ (DECISIONS D2-16).
`&&` 앞 조건이 index 를 ⊥ 로 만든 뒤 뒤 조건(MinHeap), 길이 밖 원소의 멤버 비교(Seaport), ⊥ 환경의 부수효과. 원본: temp/bottom_strict/Strict.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "bottom_strict" / "Strict.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


# (함수, 입력, {변수: 기대 — "⊥" 또는 포함해야 할 실제 값})
CASES = [
    ("f", {"v": iv(7), "size": iv(0), "heap.length": iv(0)}, {"i": 0}),
    ("f", {"v": iv(7), "size": iv(0, 3)}, {"i": 0}),
    ("g", {"b": iv(5), "batch.length": iv(2)}, {"c": "⊥"}),          # 길이 밖 읽기 = 항상 revert
    ("g", {"b": iv(0, 5)}, {"c": 3}),
    ("h", {"b": iv(0), "n": iv(1)}, {"c": 0}),
]


def contains(text, v):
    t = str(text).strip()
    if v == "⊥":
        return t == "⊥"
    if not (t.startswith("[") and t.endswith("]")):
        return False
    lo, hi = t[1:-1].split(",")
    return int(lo) <= v <= int(hi)


bad = 0
for fn, vals, truth in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="Strict", func=fn)
            ev = s.evaluate(vals, contract="Strict", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn} {vals}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    for k, v in truth.items():
        ok = contains(st.get(k), v)
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {k} = {st.get(k)} (기대 {v})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
