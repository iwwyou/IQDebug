import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity
LIB = """library SafeMath {
    function mul(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * b;
    }
    function div(uint256 a, uint256 b) internal pure returns (uint256) {
        return a / b;
    }
}
interface I {
    function f(address a) external view returns (uint256);
    function g() external view returns (uint256);
}
"""
BODIES = {
 "plain": "r = x.f(address(this)).mul(2);",
 "paren_recv": "r = (x.f(address(this))).mul(1e8);",
 "paren_recv_div": "r = (x.f(address(this))).mul(1e8).div(y.g());",
 "paren_ml": "r = (x.f(address(this)))\n            .mul(1e8)\n            .div(y.g());",
}
for nm, body in BODIES.items():
    src = LIB + "contract C {\n    using SafeMath for uint256;\n    I x;\n    I y;\n    function t() external view returns (uint256 r) {\n        " + body + "\n    }\n}"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            st = s.analyze(slice_solidity(src), contract="C", func="t")
        keys = [d.key for d in st.debug_slots if d.kind == "IReturn"]
        vals = {d.key: ({"t": "interval", "lo": "5", "hi": "5"} if d.valueKind == "interval" else {"t": "address", "id": 65537 + i})
                for i, d in enumerate(st.debug_slots)}
        with contextlib.redirect_stdout(io.StringIO()):
            ev = s.evaluate(vals, contract="C", func="t")
        print("ok  ", nm, keys)
    except Exception as e:
        print("FAIL", nm, keys if 'keys' in dir() else '', type(e).__name__, e)
