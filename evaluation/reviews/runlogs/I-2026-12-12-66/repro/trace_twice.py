"""twice 의 두 _cp 호출을 노드별로 — user_point_history 칸이 어디서 [0, v] 가 되는지 (I-66)."""
import contextlib, io, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[5]; sys.path.insert(0, str(ROOT))
import engine_api
SRC = (pathlib.Path(__file__).parent / "Repro.sol").read_text(encoding="utf-8")
iv = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}
vals = {"a": iv(1), "b": iv(2), "user_point_epoch[a]": iv(100), "user_point_epoch[b]": iv(120),
        "block.timestamp": iv(1700000000), "block.number": iv(18000000)}
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(); s.analyze_source(SRC); s.structure(contract="Repro", func="twice")
    ev = s.evaluate(vals, contract="Repro", func="twice")
for k, g in ev.callees.items():
    print("==", k)
    for n in g.cfg.nodes if hasattr(g, "cfg") else g.nodes:
        for side in ("in_state", "state"):
            st = getattr(n, side, None) or {}
            hit = {x: v for x, v in st.items() if (x.startswith("user_point_history") and x.endswith(".ts")) or "u_new" in x or x.startswith("@") or "heap" in x.lower()}
            print("  ", n.src_line, n.name, n.flags, side, "_tokenId=", st.get("_tokenId"), hit)
