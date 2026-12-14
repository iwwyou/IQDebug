"""(LOG_impl I-137) 고치기 전 탐침 — 명시 return 과 본문 끝 도달(암묵 반환)이 섞인 callee 의 반환값."""
import contextlib, io, os, sys
sys.path.insert(0, os.getcwd())
import engine_api
from Dependencies.main import slice_solidity
BASE = """contract C {
    uint256 public rT;
    uint256 public n;
    uint256 public out;
    function _named_mix(uint256 k) private view returns (uint256 r) {
        if (k > 5) {
            return 7;
        }
        r = rT;
    }
    function _named_loop(uint256 k) private view returns (uint256 r) {
        for (uint256 i = 0; i < k; i++) {
            if (i >= 2) {
                return 7;
            }
        }
        r = rT;
    }
    function _unnamed_loop_only(uint256 k) private view returns (uint256) {
        for (uint256 i = 0; i < k; i++) {
            if (i >= 2) {
                return 7;
            }
        }
    }
    function f(uint256 k) public {
        %s
    }
}"""
BODIES = {
    "named_mix": "out = _named_mix(k);",
    "named_loop": "out = _named_loop(k);",
    "unnamed_loop_only": "out = _unnamed_loop_only(k);",
}
for name, body in BODIES.items():
    src = BASE % body
    for kv in ((0, 10), (3, 3), (0, 0)):
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            st = s.analyze(slice_solidity(src), contract="C", func="f")
            vv = {"rT": 30, "n": 3}
            vals = {}
            for d in st.debug_slots:
                if d.valueKind != "interval":
                    continue
                if d.key == "k":
                    vals[d.key] = {"t": "interval", "lo": str(kv[0]), "hi": str(kv[1])}
                else:
                    v = vv.get(d.key, 0)
                    vals[d.key] = {"t": "interval", "lo": str(v), "hi": str(v)}
            ev = s.evaluate(vals, contract="C", func="f")
        ex = next(nd for nd in ev.cfg.nodes if nd.id == ev.cfg.exit)
        print(name, "k=", kv, "out =", ex.state.get("out"), "| mode", (ev.termination or {}).get("mode"))
