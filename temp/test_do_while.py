"""(2026-12-04) do-while = 본문 한 번 + while (DECISIONS D2-28). `do { B } while (c);` 를 `B′; while (c) { B }` 로 펼친다(loop peeling).
기대값은 forge 실측(solc 0.8.38): d1 s=3 i=3 · d2(10)=11 · d2(1)=5 · d3 s=6 · d4 s=1 acc=1 · d5 s=4 i=4 · d6 s=4 ·
partition([50,20,30],0,2)=2. 엔진 결과는 그 값을 포함해야 하고(루프 합은 widening 으로 넓을 수 있다), 탐색 불변식 S1–S4 위반 0.
예전엔 do-while 이 파이프라인에 연결돼 있지 않아 `} while (c);` 가 빈 while 루프가 됐고 여러 번 도는 루프가 ⊥ 였다.
원본: temp/do_while/DoW.sol·QS.sol (QS = QuickSelect.partition)."""
import sys, io, contextlib, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation" / "Dataset"))
import engine_api
from f0_measure import nav_facts

D = pathlib.Path(__file__).parent / "do_while"


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


A = {"t": "address", "id": 65537}
# (파일, 컨트랙트, 함수, 입력, {변수: (실측값, 정확해야 하나)})
CASES = [
    ("DoW.sol", "DoW", "d1", {}, {"s": (3, False), "i": (3, True)}),
    ("DoW.sol", "DoW", "d2", {"n": iv(10)}, {"s": (11, True)}),
    ("DoW.sol", "DoW", "d2", {"n": iv(1)}, {"s": (5, True)}),
    ("DoW.sol", "DoW", "d3", {}, {"s": (6, False)}),
    ("DoW.sol", "DoW", "d4", {"a": A, "acc[a]": iv(0)}, {"s": (1, False), "acc[": (1, True)}),
    ("DoW.sol", "DoW", "d5", {}, {"s": (4, False), "i": (4, True)}),
    ("DoW.sol", "DoW", "d6", {}, {"s": (4, False)}),
    ("QS.sol", "Q", "partition", {"array[0]": iv(50), "array[1]": iv(20), "array[2]": iv(30), "lo": iv(0), "hi": iv(2)},
     {"pivotInd": (2, False)}),
]


def interval(t):
    t = str(t).strip()
    if not (t.startswith("[") and t.endswith("]")):
        return None
    lo, hi = map(int, t[1:-1].split(","))
    return lo, hi


bad = 0
for fname, c, fn, vals, truth in CASES:
    src = (D / fname).read_text(encoding="utf-8")
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(src)
            s.structure(contract=c, func=fn)
            ev = s.evaluate(vals, contract=c, func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn} {vals}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    for k, (v, exact) in truth.items():
        key = next((x for x in st if x.startswith(k)), k) if k.endswith("[") else k
        r = interval(st.get(key))
        ok = r is not None and (r == (v, v) if exact else r[0] <= v <= r[1])
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {key} = {st.get(key)} (실측 {v}{', 정확' if exact else ''})")
    nav, ex = nav_facts(ev.cfg)
    ok = not any(nav.values())
    bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{fn}: 탐색 불변식 {nav} {ex if not ok else ''}")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
