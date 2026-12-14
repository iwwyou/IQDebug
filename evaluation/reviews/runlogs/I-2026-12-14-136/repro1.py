"""(LOG_impl I-136) SpaceMonkey._getValues 꼴 국소 재현: pure callee 의 인자에 view 호출(_getRate())이 들어 있다."""
import contextlib, io, os, sys
sys.path.insert(0, os.getcwd())
import engine_api
from Dependencies.main import slice_solidity
VARIANTS = {
"A_nested_arg_multiline": """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public out;
    function _getRate() private view returns (uint256) {
        return rT / tT;
    }
    function _r(uint256 a, uint256 rate) private pure returns (uint256) {
        return a * rate;
    }
    function f(uint256 a) public {
        uint256 x = _r(
            a,
            _getRate()
        );
        out = x;
    }
}""",
"B_nested_arg_oneline": """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public out;
    function _getRate() private view returns (uint256) {
        return rT / tT;
    }
    function _r(uint256 a, uint256 rate) private pure returns (uint256) {
        return a * rate;
    }
    function f(uint256 a) public {
        uint256 x = _r(a, _getRate());
        out = x;
    }
}""",
"C_tuple_decl": """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public out;
    function _getRate() private view returns (uint256) {
        return rT / tT;
    }
    function _r(uint256 a, uint256 rate) private pure returns (uint256, uint256) {
        return (a * rate, a);
    }
    function f(uint256 a) public {
        (uint256 x, uint256 y) = _r(a, _getRate());
        out = x + y;
    }
}""",
"D_separate": """contract C {
    uint256 public rT;
    uint256 public tT;
    uint256 public out;
    function _getRate() private view returns (uint256) {
        return rT / tT;
    }
    function _r(uint256 a, uint256 rate) private pure returns (uint256) {
        return a * rate;
    }
    function f(uint256 a) public {
        uint256 rate = _getRate();
        uint256 x = _r(a, rate);
        out = x;
    }
}""",
}
for name, src in VARIANTS.items():
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            st = s.analyze(slice_solidity(src), contract="C", func="f")
            vals = {}
            for d in st.debug_slots:
                if d.valueKind == "interval":
                    v = {"rT": (30, 30), "tT": (20, 20), "a": (5, 5)}.get(d.key.split(".")[-1], (0, 0))
                    vals[d.key] = {"t": "interval", "lo": str(v[0]), "hi": str(v[1])}
            ev = s.evaluate(vals, contract="C", func="f")
        ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
        ent = {k.split("#")[-1]: next((n.state for n in c.nodes if n.id == c.entry), None) for k, c in ev.callees.items()}
        print(name, "out =", ex.state.get("out"), "| callees:", list(ent), "| _r ENTRY OUT:",
              {k: v for k, v in (ent.get("C._r") or {}).items() if k in ("a", "rate")}, "| mode", (ev.termination or {}).get("mode"))
    except Exception as e:
        print(name, "예외", type(e).__name__, str(e)[:200])
