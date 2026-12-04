"""(2026-12-04) 오버로드 선택의 리터럴·상수식과 표기 차이 (DECISIONS D2-26). 리터럴은 독립 타입이 없고 값으로 변환 가능성이
정해진다(숫자 → 값이 들어가는 intN/uintN, 0·자릿수가 맞는 16진 → bytesN, bool·문자열은 그 타입). 중첩 호출의 반환 타입도
같은 규칙(예전엔 문자열 정확 일치라 `uint256` 인자가 `uint` 파라미터를 못 받았다). Controller `div_(mul_(r, expScale), 100)`.
원본: temp/literal_overload/LitOv.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "literal_overload" / "LitOv.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


CASES = [
    ("g1", {"r": iv(5)}, 5 * 10 ** 18 // 100),
    ("g2", {"r": iv(5)}, 5 * 10 ** 18 // 100),
    ("g3", {"r": iv(5)}, 3),
    ("h1", {}, 107),
    ("h3", {}, 300),
    ("h4", {}, 400),
    ("h5", {}, 1500),
]

bad = 0
for fn, vals, want in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="LitOv", func=fn)
            ev = s.evaluate(vals, contract="LitOv", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    t = str(st.get("out")).strip()
    ok = t == f"[{want},{want}]"
    bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{fn}: out = {t} (기대 {want})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
