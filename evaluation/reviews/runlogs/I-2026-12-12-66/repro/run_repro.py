"""Repro.sol 실행 — 출구 상태에서 user_point_history·epoch 값을 찍는다 (I-66)."""
import contextlib, io, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
import engine_api

SRC = (pathlib.Path(__file__).parent / "Repro.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


GLOB = {"block.timestamp": iv(1700000000), "block.number": iv(18000000)}
CASES = [
    ("once", {"b": iv(2), "user_point_epoch[b]": iv(120), **GLOB}),
    ("twice", {"a": iv(1), "b": iv(2), "user_point_epoch[a]": iv(100), "user_point_epoch[b]": iv(120), **GLOB}),
    ("loopTwice", {"a": iv(1), "b": iv(2), "user_point_epoch[a]": iv(100), "user_point_epoch[b]": iv(120),
                   "epoch": iv(40), **GLOB}),
]
for fn, vals in CASES:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze_source(SRC)
        st = s.structure(contract="Repro", func=fn)
        ev = s.evaluate(vals, contract="Repro", func=fn)
    print("==", fn, "slots", [x.key for x in st.debug_slots])
    print("   diag", [str(d.message)[:120] for d in (ev.diagnostics or [])])
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    for k, v in sorted(ex.items()):
        if k.startswith(("user_point_history", "epoch", "user_point_epoch")):
            print("  ", k, "=", v)
