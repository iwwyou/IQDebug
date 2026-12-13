import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity
import Interpreter.Semantics.Storage as STG
_er = STG.expand_refs
def _er2(e, variables):
    try:
        return _er(e, variables)
    except ValueError as x:
        ref = variables.get("self")
        sys.__stdout__.write("  [probe] self=%r bottom_ref=%s target=%s\n" % (type(ref).__name__, getattr(ref, "is_bottom", lambda: None)(), getattr(ref, "target", None)))
        raise
STG.expand_refs = _er2
SRCS = {
"direct": """contract C {
    address[] addresses;
    mapping(address => uint) idx;
    function f(address a) external {
        delete addresses[idx[a]];
    }
}""",
"lib": """library L {
    struct Data {
        mapping(address => uint) idx;
        address[] addresses;
    }
    function remove(Data storage self, address a) public returns (bool) {
        delete self.addresses[self.idx[a]];
        return true;
    }
}
contract C {
    using L for L.Data;
    L.Data d;
    function f(address a) external {
        require(d.remove(a));
    }
}""",
}
for nm, src in SRCS.items():
    for ix in ("1", "10"):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                s = engine_api.EngineSession()
                st = s.analyze(slice_solidity(src), contract="C", func="f")
            vals = {}
            for d in st.debug_slots:
                if d.valueKind == "address": vals[d.key] = {"t": "address", "id": 65537}
                elif d.valueKind == "interval": vals[d.key] = {"t": "interval", "lo": ix, "hi": ix}
            arr = [d.key for d in st.debug_slots if d.valueKind == "array"]
            for k in arr:
                for i in range(3): vals["%s[%d]" % (k, i)] = {"t": "address", "id": 65540 + i}
            with contextlib.redirect_stdout(io.StringIO()):
                ev = s.evaluate(vals, contract="C", func="f")
            ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
            print("   exit", {k: str(v) for k, v in (ex.state or {}).items()} if hasattr(ex, "state") else None)
            print("ok  ", nm, ix, [ (d.key, d.valueKind) for d in st.debug_slots])
        except Exception as e:
            print("FAIL", nm, ix, type(e).__name__, e)
