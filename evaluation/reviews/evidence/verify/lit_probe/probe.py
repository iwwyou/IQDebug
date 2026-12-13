"""검증 세션 탐침(VERIFY_I-2026-12-12-66): D2-45 checked 산술이 리터럴끼리 식(정확한 유리수 상수 산술)을 ⊥ 로 만드는지."""
import contextlib, io, pathlib, sys
ROOT = pathlib.Path(r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug")
sys.path.insert(0, str(ROOT))
import engine_api
SRC = (pathlib.Path(__file__).parent / "Lit.sol").read_text(encoding="utf-8")
WANT = {"f": 10**70, "g": 10**60, "h": 10**70, "k": -10**70}
for fn, want in WANT.items():
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="Lit", func=fn)
            ev = s.evaluate({}, contract="Lit", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
        print(fn, "r =", st.get("r"), "| expect", want, "| exit_state_empty" if not st else "")
    except Exception as e:
        print(fn, "ERROR", type(e).__name__, str(e)[:300])
