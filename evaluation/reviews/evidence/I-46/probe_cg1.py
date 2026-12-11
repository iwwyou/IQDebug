import contextlib, io, os, sys
ROOT = r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug"
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract O {
    uint256 s;
    function up() external view returns (bool) {
        return s > 5;
    }
}
contract F {
    mapping(address => O) feeds;
    address p;
    uint256 z;
    function work() external {
        bool ok = feeds[p].up();
        if (ok) {
            z = 1;
        } else {
            z = 2;
        }
    }
}
"""
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession()
    s.analyze(slice_solidity(SRC), contract="F", func="work")
    s.set_target_param_types([])
    st = s.structure(contract="F", func="work")
print("slots:", [(x.key, x.kind, x.valueKind) for x in st.debug_slots])
vals = {}
for x in st.debug_slots:
    if x.valueKind == "address": vals[x.key] = {"t": "address", "id": 65537 + len(vals)}
    elif x.valueKind == "interval": vals[x.key] = {"t": "interval", "lo": "10", "hi": "10"}
print("input:", vals)
with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
    ev = s.evaluate(vals, contract="F", func="work")
print("diags:", [str(d.message)[:150] for d in (ev.diagnostics or [])])
print("ev attrs:", [a for a in dir(ev) if not a.startswith("_")])
print("top_vars:", ev.top_vars)
print("callees:", type(ev.callees), (list(ev.callees.keys()) if isinstance(ev.callees, dict) else [getattr(c, "name", None) or getattr(c, "function", None) for c in ev.callees]))
def dump(cfg, tag):
    nodes = getattr(cfg, "nodes", None) or []
    for n in nodes:
        st = getattr(n, "state", None) or getattr(n, "out", None) or getattr(n, "states", None)
        txt = str(st)[:300] if st is not None else None
        print(" ", tag, getattr(n, "id", None), getattr(n, "label", None) or getattr(n, "kind", None), "|", getattr(n, "code", None) or getattr(n, "text", None), "|", txt)
dump(ev.cfg, "F")
cs = ev.callees.values() if isinstance(ev.callees, dict) else ev.callees
for c in cs:
    dump(getattr(c, "cfg", c), "CALLEE")
