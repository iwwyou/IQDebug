"""(2026-12-03) storage 위치의 뿌리 = 상태변수 — 다른 스코프의 같은 이름(라이브러리 파라미터, 지역변수 — 컨트랙트 함수 파라미터가 상태변수를 가리는 것은 기존 결정대로 명시적 미지원)이 가로채지 않는가.
실제 값은 forge 1.9.0(solc 0.8.38)로 구해 적어 둠. 원본: temp/memory_model/StateRoot.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "memory_model" / "StateRoot.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


CASES = [
    ("s1", {"k": iv(2), "x": iv(3), "ms[2].a": iv(10)}, {"r": 7, "q": 7}),
    ("s3", {"arr.length": iv(0)}, {"r": 1, "q": 9}),
]


def contains(text, v):
    t = str(text).strip()
    if not (t.startswith("[") and t.endswith("]")):
        return False
    lo, hi = t[1:-1].split(",")
    return int(lo) <= v <= int(hi)


bad = 0
for func, vals, truth in CASES:
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="StateRoot", func=func)
            ev = s.evaluate(vals, contract="StateRoot", func=func)
        errs = [d.message for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        state = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {func}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    if errs:
        print(f"FAIL {func}: input errors {errs[:2]}")
        bad += 1
        continue
    for k, v in truth.items():
        got = state.get(k)
        ok = contains(got, v)
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{func}: {k} = {got} {'∋' if ok else '∌'} {v}")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
