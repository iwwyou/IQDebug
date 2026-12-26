# -*- coding: utf-8 -*-
"""(LOG_impl 이어서 165–, 검증 VERIFY_I §132·§133) 식 안의 쓰기(전위·후위 ++·--, op=) × 읽는 자리 행렬의 Solidity 를 만든다.
산출: temp/rmw/RMW.sol(대상), <forge 폴더>/src/RMW.sol·test/RMW.t.sol(실측 — 함수마다 (a, r, n) 을 console.log 로 낸다).
상태(실측과 엔진 입력이 같다): n = 5, m[k] = 10k+1, mv[k] = 10k+2, mm[i][j] = 100i+j+3, sm[i].w[j] = 100i+j+7 (0 ≤ k,i,j ≤ 15),
  h.n = 5, ext.get(x) = x + 100.
(이어서 167, 검증 §135 4) 호출 꼴 묶음 "call": 상태를 바꾸는 내부 호출 inc()(n += 1, 0 을 돌려줌)·자기 호출 this.incx()·storage 참조 인자 bumpH(h)·
  view 호출 vget()(n - 4) 이 이항·사슬·열쇠 안·멤버 앞부분에 있을 때.
usage: python gen_rmw.py [<forge 폴더>]"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OPS = {  # 열쇠 -> (쓰기 식, 증가 쪽인가)
    "pi": ("n++", True), "ip": ("++n", True), "pd": ("n--", False), "dp": ("--n", False), "ae": ("(n += 2)", True),
}


def sites(W, inc):
    """자리 이름 -> 본문(a, r 을 정한다). 값 자리는 r = mv[a] 로 a 의 이름을 칸 이름에 드러낸다."""
    loop = f"while ({W} < 8) {{ a += 1; }}" if inc else f"while ({W} > 2) {{ a += 1; }}"
    return {
        "binl": f"a = {W} + 1; r = mv[a];",
        "binr": f"a = 1 + {W}; r = mv[a];",
        "sibr": f"a = {W} + n; r = mv[a];",
        "sibl": f"a = n + {W}; r = mv[a];",
        "tern": f"a = n > 0 ? {W} : 0; r = mv[a];",
        "neg": f"a = ~(~({W})); r = mv[a];",   # 괄호: 엔진 문법은 `~n++` 을 `(~n)++` 로 읽는다(Solidity 는 `~(n++)`, 따로 보고)
        "cast": f"a = uint256(uint128({W})); r = mv[a];",
        "keyr": f"a = m[{W}]; r = n;",
        "keyw": f"m[{W}] = 9; a = n; r = m[n];",
        "keccak": f"a = uint256(keccak256(abi.encode({W}))) % 1000; r = n;",
        "emit": f"emit E({W}); a = n; r = n;",
        "icall": f"a = add1({W}); r = mv[a];",
        "ecall": f"a = ext.get({W}); r = n;",
        "tuple": f"(a, r) = ({W}, n);",
        "ifc": f"if ({W} > 5) {{ a = 1; }} else {{ a = 2; }} r = n;",
        "loop": loop + " r = n;",
        "req": f"require({W} > 1); a = n; r = n;",
        "ret": f"return ({W} + 1, n);",
        "cmpd": f"m[7] += {W}; a = m[7]; r = n;",
        "andc": f"if (n > 0 && {W} > 5) {{ a = 1; }} else {{ a = 2; }} r = n;",
        "chain1": f"a = mm[n][{W}]; r = n;",
        "chain2": f"a = mm[{W}][n]; r = n;",
    }


CALL_SITES = {  # (이어서 167) 호출 꼴 — 자리 이름 -> 본문
    "cbinl": "a = n + inc(); r = mv[a];",
    "cbinr": "a = inc() + n; r = mv[a];",
    "cchain1": "a = mm[n][inc()]; r = n;",
    "cchain2": "a = mm[inc()][n]; r = n;",
    "ckeybin": "a = mv[inc() + n]; r = n;",
    "cmember": "a = sm[n].w[inc()]; r = n;",
    "cview": "a = mv[vget() + n]; r = n;",
    "cview2": "a = vget() + n; r = mv[a];",
    "cthis": "a = this.incx() + n; r = mv[a];",
    "cref": "a = bumpH(h) + h.n; r = mv[a] + 1000 * h.n;",   # n 은 읽지 않아 칸이 아니다 — 바뀐 h.n 을 r 에 담는다
}

# (이어서 169, 검증 §138 1) 이름 있는 반환 꼴 "nr" — callee 의 이름 있는 반환 값 2·3 개가 서로 다른 상태를 읽고끝에 닿아 나감),
#   부르는 쪽이 그 값들을 열쇠 이름에 쓴다. 값: nr2a (5, 6) · nr2f (6, 5) · nr3a (5, 7, 11) · nr3f (11, 2, 7).
#   `return;` 으로 나가는 꼴은 solc 0.8 이 이름 있는 반환이 있는 함수에서 받지 않아(오류 6777 Return arguments required) 넣지 않는다.
NR_SITES = {
    "nr2a": "(uint256 p, uint256 q) = nr2a(); a = mm[p][q]; r = mv[q];",
    "nr2f": "(uint256 p, uint256 q) = nr2f(); a = mm[p][q]; r = mv[p];",
    "nr3a": "(uint256 p, uint256 q, uint256 s) = nr3a(); a = mm[q][s]; r = mv[p] + 1000 * q;",
    "nr3f": "(uint256 p, uint256 q, uint256 s) = nr3f(); a = mm[q][s]; r = mv[s] + p;",
}
# (이어서 169, 검증 §138 2) 사슬 바탕이 삼항이고 그 안에 실행이 든 꼴 "tb" — 바탕(조건)을 열쇠보다 먼저 셈한다(forge).
TB_SITES = {
    "tbm": "a = (n > 5 ? m : mv)[inc()]; r = n;",
    "tbs": "a = (n > 5 ? sm[n] : sm[1]).w[n++]; r = n;",
}


def all_sites():
    """(열쇠, 자리, 본문) — 쓰기 식 묶음·호출 꼴 묶음·이름 있는 반환 꼴·삼항 바탕 꼴."""
    out = []
    for ok, (W, inc) in OPS.items():
        for sk, body in sites(W, inc).items():
            out.append((ok, sk, body))
    for sk, body in CALL_SITES.items():
        out.append(("call", sk, body))
    for sk, body in NR_SITES.items():
        out.append(("nr", sk, body))
    for sk, body in TB_SITES.items():
        out.append(("tb", sk, body))
    return out


def names():
    return [(f"f_{sk}_{ok}", sk, ok) for ok, sk, _b in all_sites()]


def contract():
    L = ["// SPDX-License-Identifier: MIT", "pragma solidity 0.8.38;", "",
         "// (이어서 165–) 식 안의 쓰기 × 읽는 자리 행렬 — temp/rmw/gen_rmw.py 가 만든다. 고치지 말고 생성기를 고칠 것.",
         "interface IExt {", "    function get(uint256 x) external view returns (uint256);", "}", "",
         "contract RMW {",
         "    uint256 public n;",
         "    mapping(uint256 => uint256) public m;",
         "    mapping(uint256 => uint256) public mv;",
         "    mapping(uint256 => mapping(uint256 => uint256)) public mm;",
         "    IExt public ext;",
         "    struct S {", "        uint256 v;", "        mapping(uint256 => uint256) w;", "    }",
         "    mapping(uint256 => S) internal sm;",
         "    struct H {", "        uint256 n;", "    }",
         "    H public h;",
         "    event E(uint256 x);", "",
         "    function inc() internal returns (uint256) {", "        n += 1;", "        return 0;", "    }", "",
         "    function incx() external returns (uint256) {", "        n += 1;", "        return 0;", "    }", "",
         "    function vget() internal view returns (uint256) {", "        return n - 4;", "    }", "",
         "    function bumpH(H storage x) internal returns (uint256) {", "        x.n += 1;", "        return 0;", "    }", "",
         "    function add1(uint256 x) internal pure returns (uint256) {",
         "        return x + 1;",
         "    }", "",
         "    function nr2a() internal view returns (uint256 x, uint256 y) {",
         "        x = n;", "        y = h.n + 1;", "    }", "",
         "    function nr2f() internal view returns (uint256 x, uint256 y) {",
         "        x = h.n + 1;", "        y = n;", "    }", "",
         "    function nr3a() internal view returns (uint256 x, uint256 y, uint256 z) {",
         "        x = n;", "        y = h.n + 2;", "        z = m[1];", "    }", "",
         "    function nr3f() internal view returns (uint256 x, uint256 y, uint256 z) {",
         "        x = m[1];", "        y = n - 3;", "        z = h.n + 2;", "    }", ""]
    for ok, sk, body in all_sites():
        L.append(f"    function f_{sk}_{ok}() external returns (uint256 a, uint256 r) {{")
        for stmt in _split(body):
            L.append("        " + stmt)
        L.append("    }")
        L.append("")
    L.append("}")
    return "\n".join(L) + "\n"


def _split(body):
    """한 줄 본문을 문장마다 한 줄로(엔진은 한 줄씩 읽는다)."""
    out, depth, cur = [], 0, ""
    i = 0
    while i < len(body):
        ch = body[i]
        cur += ch
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == ";" and depth == 0:
            out.append(cur.strip())
            cur = ""
        elif ch == "{" and depth == 0:
            out.append(cur.strip())
            cur = ""
        elif ch == "}" and depth == 0:
            if cur.strip() != "}":
                out.append(cur[:-1].strip())
            out.append("}")
            cur = ""
        i += 1
    if cur.strip():
        out.append(cur.strip())
    # 닫는 괄호 뒤 else 를 한 줄로 붙인다: "}" "else {" -> "} else {"
    res = []
    for s in out:
        if s.startswith("else") and res and res[-1] == "}":
            res[-1] = "} " + s
        elif s:
            res.append(s)
    return res


def forge_test():
    L = ["// SPDX-License-Identifier: MIT", "pragma solidity 0.8.38;",
         "// (이어서 165–) RMW.sol 의 실측 — 함수마다 새 배포·같은 상태에서 부르고 (이름, a, r, n) 을 console.log 로 낸다(gen_rmw.py 가 만든다).",
         'import "../src/RMW.sol";', "",
         "contract Ext is IExt {", "    function get(uint256 x) external pure returns (uint256) {", "        return x + 100;", "    }", "}", "",
         "contract RMWT is RMW {",
         "    function setUp_(IExt e) external {",
         "        n = 5;",
         "        h.n = 5;",
         "        ext = e;",
         "        for (uint256 k = 0; k <= 15; k++) {",
         "            m[k] = 10 * k + 1;",
         "            mv[k] = 10 * k + 2;",
         "            for (uint256 j = 0; j <= 15; j++) {",
         "                mm[k][j] = 100 * k + j + 3;",
         "                sm[k].w[j] = 100 * k + j + 7;",
         "            }",
         "        }",
         "    }",
         "}", "",
         "contract RMWTest {",
         "    address constant CONSOLE = 0x000000000000000000636F6e736F6c652e6c6f67;",
         "    Ext e;",
         "    function setUp() public {",
         "        e = new Ext();",
         "    }",
         "    function _log(string memory s, uint256 a, uint256 r, uint256 n) internal view {",
         '        (bool ok, ) = CONSOLE.staticcall(abi.encodeWithSignature("log(string,uint256,uint256,uint256)", s, a, r, n));',
         "        ok;",
         "    }",
         "    function _fresh() internal returns (RMWT t) {",
         "        t = new RMWT();",
         "        t.setUp_(e);",
         "    }"]
    for fn, _sk, _ok in names():
        L += [f"    function test_{fn}() public {{",
              "        RMWT t = _fresh();",
              f"        (uint256 a, uint256 r) = t.{fn}();",
              f'        _log("RMW {fn}", a, r, t.n());',
              "    }"]
    L.append("}")
    return "\n".join(L) + "\n"


def evm_json(log_path, out_path):
    """(이어서 169) forge 로그의 `RMW <함수> a r n` 줄 -> rmw_evm.json(함수마다 {a, n, r}). 함수 목록과 같아야 한다."""
    import json, re
    d = {}
    for line in open(log_path, encoding="utf-8"):
        m = re.match(r"\s*RMW (\S+) (\d+) (\d+) (\d+)\s*$", line)
        if m:
            d[m.group(1)] = {"a": int(m.group(2)), "r": int(m.group(3)), "n": int(m.group(4))}
    want = {fn for fn, _s, _o in names()}
    if set(d) != want:
        sys.exit("forge 로그의 함수 %d 개가 목록 %d 개와 다르다: 빠짐 %s" % (len(d), len(want), sorted(want - set(d))[:5]))
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(d, indent=0, sort_keys=True, ensure_ascii=False))
    print("evm", len(d))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--evm":     # python gen_rmw.py --evm <forge 로그>
        evm_json(sys.argv[2], os.path.join(HERE, "rmw_evm.json"))
        sys.exit(0)
    sol = contract()
    with open(os.path.join(HERE, "RMW.sol"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sol)
    if len(sys.argv) > 1:
        fd = sys.argv[1]
        os.makedirs(os.path.join(fd, "src"), exist_ok=True)
        os.makedirs(os.path.join(fd, "test"), exist_ok=True)
        with open(os.path.join(fd, "src", "RMW.sol"), "w", encoding="utf-8", newline="\n") as f:
            f.write(sol)
        with open(os.path.join(fd, "test", "RMW.t.sol"), "w", encoding="utf-8", newline="\n") as f:
            f.write(forge_test())
    print("functions", len(names()))
