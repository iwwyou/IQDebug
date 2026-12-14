"""(LOG_impl I-136) 루프 본문 안 return 으로 끝나는 callee 의 반환값 국소 재현(SpaceMonkey._getCurrentSupply 꼴)."""
import contextlib, io, os, sys
sys.path.insert(0, os.getcwd())
import engine_api
from Dependencies.main import slice_solidity
BASE = """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256[] public ex;
    uint256 public out;
    function _cur() private view returns (uint256, uint256) {
        uint256 r = rT;
        uint256 t = tT;
        for (uint256 i = 0; i < ex.length; i++) {
            if (ex[i] > r) {
                return (rT, tT);
            }
            r = r - ex[i];
        }
        return (r, t);
    }
    function _one() private view returns (uint256) {
        for (uint256 i = 0; i < ex.length; i++) {
            if (ex[i] > 0) {
                return 7;
            }
        }
        return 3;
    }
    function f() public {
        %s
    }
}"""
BODIES = {
    "tuple_loop_return": "(uint256 a, uint256 b) = _cur();\n        out = a + b;",
    "single_loop_return": "uint256 a = _one();\n        out = a;",
}
for name, body in BODIES.items():
    for exv in ((1, 1, 100), (0, 0, 0), (1, 1, 1)):     # (길이 lo, hi, 원소 값)
        src = BASE % body
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            st = s.analyze(slice_solidity(src), contract="C", func="f")
            vals = {}
            for d in st.debug_slots:
                k = d.key
                if d.valueKind == "interval":
                    v = {"rT": (30, 30), "tT": (20, 20)}.get(k.split(".")[-1], (exv[2], exv[2]))
                    vals[k] = {"t": "interval", "lo": str(v[0]), "hi": str(v[1])}
                elif "length" in (d.valueKind or "") or d.valueKind == "array":
                    vals[k] = {"t": "interval", "lo": str(exv[0]), "hi": str(exv[1])}
            slots = [(d.key, d.valueKind) for d in st.debug_slots]
            ev = s.evaluate(vals, contract="C", func="f")
        ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
        print(name, exv, "out =", ex.state.get("out"), "| mode", (ev.termination or {}).get("mode"), "| slots", slots, "| diag", [d.message[:80] for d in ev.diagnostics][:2])
