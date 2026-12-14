"""(LOG_impl I-136) 루프 본문 안 return 의 반환값이 호출자에 전달되는가 — 배열 없이 반드시 그 return 을 타게 한다."""
import contextlib, io, os, sys
sys.path.insert(0, os.getcwd())
import engine_api
from Dependencies.main import slice_solidity
BASE = """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public n;
    uint256 public out;
    function _tup() private view returns (uint256, uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (i >= 0) {
                return (rT, tT);
            }
        }
        return (1, 1);
    }
    function _one() private view returns (uint256) {
        for (uint256 i = 0; i < n; i++) {
            if (i >= 0) {
                return rT;
            }
        }
        return 1;
    }
    function _tup_noloop() private view returns (uint256, uint256) {
        if (n > 0) {
            return (rT, tT);
        }
        return (1, 1);
    }
    function f() public {
        %s
    }
}"""
BODIES = {
    "tuple_in_loop": "(uint256 a, uint256 b) = _tup();\n        out = a * 100 + b;",
    "single_in_loop": "uint256 a = _one();\n        out = a;",
    "tuple_no_loop": "(uint256 a, uint256 b) = _tup_noloop();\n        out = a * 100 + b;",
}
for name, body in BODIES.items():
    src = BASE % body
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(src), contract="C", func="f")
        vals = {d.key: {"t": "interval", "lo": str(v), "hi": str(v)} for d in st.debug_slots if d.valueKind == "interval"
                for v in [{"rT": 30, "tT": 20, "n": 3}.get(d.key, 0)]}
        ev = s.evaluate(vals, contract="C", func="f")
    ex = next(nd for nd in ev.cfg.nodes if nd.id == ev.cfg.exit)
    print(name, "out =", ex.state.get("out"), "(기대 3020 또는 30)", "| mode", (ev.termination or {}).get("mode"))
