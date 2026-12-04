"""(2026-12-04) 초기화식 없는 지역변수·이름 붙은 반환 변수의 기본값 (DECISIONS D2-27). bytesN 은 0, string·bytes 는 빈 값으로
시작한다. 예전엔 값이 심볼 문자열이라 0 으로 초기화되지 않았고 BytesSet 과 합류하면 예외였다(deposit_contract
`get_deposit_root` 의 `bytes32 node;`). 원본: temp/local_defaults/Defaults.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "local_defaults" / "Defaults.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


Z32, Z4 = "BytesSet({0}, size=32)", "BytesSet({0}, size=4)"
CASES = [
    ("g", {"k": iv(0)}, {"out": Z32, "sel": Z4, "n": "[0,0]"}),
    ("g", {"k": iv(1)}, {"out": "BytesSet(⊤, size=32)", "sel": Z4}),       # 합류 = 0 이 아닌 해시 ⊤ (예외 없이)
    ("r", {}, {"out": Z32, "sel": Z4}),                                     # 이름 붙은 반환 변수
    ("t", {}, {"str": ""}),                                                 # string memory 지역변수
    ("h", {}, {"out": Z32}),                                                # callee 의 이름 붙은 반환 변수
]

bad = 0
for fn, vals, truth in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="Defaults", func=fn)
            ev = s.evaluate(vals, contract="Defaults", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    for k, v in truth.items():
        t = str(st.get(k)).strip()
        ok = t == v
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {k} = {t!r} (기대 {v!r})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
