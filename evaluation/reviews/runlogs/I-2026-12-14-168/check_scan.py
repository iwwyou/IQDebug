"""scan_paths 의 세는 함수를 손으로 답을 아는 계약으로 점검한다(엔진 없음, solc AST 만)."""
import json, pathlib, subprocess, sys
D = pathlib.Path(__file__).resolve().parent
sys.argv = ["scan_paths.py", "999", "40"]
src = (D / "scan_paths.py").read_text(encoding="utf-8").split("\nrows = []\n")[0]
g = {"__file__": str(D / "scan_paths.py"), "__name__": "scan"}
exec(compile(src, "scan_paths.py", "exec"), g)
SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C { uint256 x; uint256 public t;
 modifier m() { h(1); _; }
 function h(uint256 z) internal { require(z > 5); t = z; }
 function g(uint256 y) internal { h(y); }
 function f1() public { g(x); g(7); }
 function f2() public { h(x); h(7); }
 function r(uint256 n) internal { if (n > 0) { r(n - 1); } h(n); }
 function f3() public { r(x); }
 function q() internal m { t = 2; }
 function f4() public { q(); this.f2(); }
}"""
solc = sorted((g["REPO"] / "evaluation" / "solc").rglob("*0.8.1*.exe"))[0]
inp = {"language": "Solidity", "sources": {"a.sol": {"content": SRC}}, "settings": {"outputSelection": {"*": {"": ["ast"]}}}}
out = json.loads(subprocess.run([str(solc), "--standard-json"], input=json.dumps(inp), capture_output=True, text=True).stdout)
a = g["AC"].Ast(out, {"a.sol": SRC.encode()})
c = a.contracts["C"][0]
want = {"f1": (3, 4, 1), "f2": (2, 2, 0), "f3": (2, 2, 0), "f4": (5, 5, 0)}
for n, w in want.items():
    fd = next(m for m in c["nodes"] if m.get("name") == n)
    keys, fns, paths, depth, cap = g["count"](g["R"](a, fd, c), fd)
    got = (len(keys), paths, sum(1 for v in keys.values() if v > 1))
    print(n, got, "depth", depth, "OK" if got == w else "FAIL want %s" % (w,))
