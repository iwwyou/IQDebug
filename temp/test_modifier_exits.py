"""(2026-12-17, KNOWN_ISSUES I62·I63) 여러 return 이 modifier 의 `_` 뒤에서 만난다 — 모든 길이 합쳐진 뒤 한 번 실행해야 한다. 글 값의 삼항식 합치기.
기대값은 forge(`--forge <폴더>` → `--read <출력>`), i = 0..3 의 실제 값을 모두 담아야 한다. s 는 modifier 뒷부분이 쓰는 값이라 하나로 정해진다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_modifier_exits.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    uint256 s;
    uint256 x;
    uint256 y;
    mapping(uint256 => uint256) m;
    modifier guard() {
        require(s != 2);
        s = 2;
        _;
        s = 1;
    }
    modifier tailif() {
        _;
        if (x > 2) {
            y = 5;
        } else {
            y = 6;
        }
    }
    modifier tailfor() {
        _;
        for (uint256 q = 0; q < 2; ++q) {
            y += 1;
        }
    }
    modifier taildecl() {
        _;
        uint256 w = x;
        y = w;
    }
    modifier last() {
        s = 2;
        _;
    }
    modifier args(uint256 k) {
        _;
        y = k;
    }
    modifier rep() {
        for (uint256 q = 0; q < 2; ++q) {
            _;
            y += 1;
        }
    }
    function set(uint256 v) internal returns (uint256) {
        uint256 a = v;
        uint256 b = a + 1;
        x = b;
        return b;
    }
"""
EARLY = ["if (i == 0) {", "    x = 3;", "    return 7;", "}"]
LONG = ["uint256 a = i;", "uint256 b = a;", "m[1] = b;", "x = 1;"]
THREE = EARLY + ["if (i == 1) {", "    x = 2;", "    return 8;", "}"] + LONG + ["return 9;"]
LOOP = ["for (uint256 j = 0; j < 3; ++j) {", "    if (j == i) {", "        x = j + 4;", "        return 7;", "    }", "}", "x = 1;", "return 9;"]
TWO = "    function g(uint256 i) internal guard returns (uint256) {\n%s    }\n"
body = lambda ls: "".join("        %s\n" % l for l in ls)
# (이름, 앞에 둘 함수, f 의 modifier, 본문)
S = [("이른 return 과 긴 본문", "", "guard", EARLY + LONG + ["return 9;"]), ("이른 return 과 호출로 끝남", "", "guard", EARLY + ["return set(i);"]), ("return 셋", "", "guard", THREE),
     ("이른 return 뒤 끝까지", "", "guard", EARLY + LONG), ("수식어 둘이 겹침", "", "guard tailif", THREE), ("수식어 둘, 거꾸로", "", "tailif guard", THREE), ("뒤가 if", "", "tailif", EARLY + LONG + ["return 9;"]),
     ("뒤가 for", "", "tailfor", EARLY + LONG + ["return 9;"]), ("뒤가 지역 선언", "", "taildecl", EARLY + LONG + ["return 9;"]), ("뒤가 없음", "", "last", THREE), ("인자 있는 수식어", "", "args(i)", THREE),
     ("부른 함수에서", TWO % body(THREE), "", ["y = g(i);", "return y;"]), ("부른 함수와 부르는 함수 모두", TWO.replace("guard", "tailif") % body(THREE), "guard", ["uint256 r = g(i);"] + EARLY + ["x = r;", "return r;"]),
     ("revert 로 끝나는 갈래", "", "guard", ["if (i == 3) {", "    revert();", "}"] + THREE), ("반복 안의 return", "", "guard", LOOP), ("반복 안의 return 뿐", "", "guard", ["for (uint256 j = 0; j < 9; ++j) {", "    if (j == i) {", "        x = j;", "        return 7;", "    }", "}", "revert();"]),
     ("부른 함수의 반복 안의 return", TWO % body(LOOP), "", ["y = g(i);", "return y;"]), ("겹친 반복 안의 return", "", "guard", ["for (uint256 j = 0; j < 2; ++j) {", "    for (uint256 k = 0; k < 2; ++k) {", "        if (j + k == i) {", "            x = j + k;", "            return 7;", "        }", "    }", "}", "x = 9;", "return 9;"]),
     ("while 안의 return 과 break", "", "guard tailfor", ["uint256 j = 0;", "while (j < 5) {", "    if (j == i) {", "        x = 4;", "        return 7;", "    }", "    if (j == 2) {", "        break;", "    }", "    j += 1;", "}", "x = 1;", "return 9;"]),
     ("반복 앞의 return", "", "guard", EARLY + ["for (uint256 j = 0; j < 2; ++j) {", "    x = j;", "}", "return 9;"]), ("수식어 없음", "", "", THREE),
     ("`_` 가 반복 안", "", "rep", THREE), ("`_` 가 반복 안, 본문에도 반복", "", "rep", LOOP), ("`_` 가 반복 안, 겹친 수식어", "", "guard rep", LOOP)]
WANT = [[[1, 3, 0], [1, 1, 0], [1, 1, 0], [1, 1, 0]], [[1, 3, 0], [1, 2, 0], [1, 3, 0], [1, 4, 0]], [[1, 3, 0], [1, 2, 0], [1, 1, 0], [1, 1, 0]], [[1, 3, 0], [1, 1, 0], [1, 1, 0], [1, 1, 0]], [[1, 3, 5], [1, 2, 6], [1, 1, 6], [1, 1, 6]], [[1, 3, 5], [1, 2, 6], [1, 1, 6], [1, 1, 6]], [[0, 3, 5], [0, 1, 6], [0, 1, 6], [0, 1, 6]], [[0, 3, 2], [0, 1, 2], [0, 1, 2], [0, 1, 2]], [[0, 3, 3], [0, 1, 1], [0, 1, 1], [0, 1, 1]], [[2, 3, 0], [2, 2, 0], [2, 1, 0], [2, 1, 0]], [[0, 3, 0], [0, 2, 1], [0, 1, 2], [0, 1, 3]], [[1, 3, 7], [1, 2, 8], [1, 1, 9], [1, 1, 9]], [[1, 3, 5], [1, 8, 6], [1, 9, 6], [1, 9, 6]], [[1, 3, 0], [1, 2, 0], [1, 1, 0], None], [[1, 4, 0], [1, 5, 0], [1, 6, 0], [1, 1, 0]], [[1, 0, 0], [1, 1, 0], [1, 2, 0], [1, 3, 0]], [[1, 4, 7], [1, 5, 7], [1, 6, 7], [1, 1, 9]], [[1, 0, 0], [1, 1, 0], [1, 2, 0], [1, 9, 0]], [[1, 4, 2], [1, 4, 2], [1, 4, 2], [1, 1, 2]], [[1, 3, 0], [1, 1, 0], [1, 1, 0], [1, 1, 0]], [[0, 3, 0], [0, 2, 0], [0, 1, 0], [0, 1, 0]], [[0, 3, 2], [0, 2, 2], [0, 1, 2], [0, 1, 2]], [[0, 4, 2], [0, 5, 2], [0, 6, 2], [0, 1, 2]], [[1, 4, 2], [1, 5, 2], [1, 6, 2], [1, 1, 2]]]      # forge — [[s, x, y] | None(되돌린다)] * (i = 0..3)
# 글 값의 삼항식 — 두 글이 다르면 어느 글도 아니다(모르는 글)
TEXT = [("두 글이 다름", 'i > 0 ? "ab" : ""', True), ("두 글이 같음", 'i > 0 ? "ab" : "ab"', False), ("한쪽이 인코딩", 'i > 0 ? string(abi.encodePacked("a", "b")) : ""', True), ("배열의 원소", None, True)]


def source(pre, mods, ls, test=None):
    s = H + pre + "    function f(uint256 i) public %sreturns (uint256) {\n%s    }\n" % (mods + " " if mods else "", body(ls))
    if test is None:
        return s + "}\n"
    s = s.replace("contract C {", "contract M%d {" % test)
    return s + "    event V(uint256 i, uint256 a, uint256 b, uint256 c);\n" + "".join("    function test_%d() public {\n        f(%d);\n        emit V(%d, s, x, y);\n    }\n" % (k, k, k) for k in range(4)) + "}\n"


def read_forge(p):
    got = {}
    for b in re.split(r"\nRan \d+ tests? for ", pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))[1:]:
        k = int(re.search(r":M(\d+)", b)[1])
        for one in re.split(r"\n(?=\[(?:PASS|FAIL))", b.split("\nSuite result")[0])[1:]:
            v = re.search(r"emit V\(i: \d+, a: (\d+)[^,]*, b: (\d+)[^,]*, c: (\d+)", one)
            got.setdefault(k, {})[int(re.search(r"\] test_(\d)\(\)", one)[1])] = [int(q) for q in v.groups()] if one.startswith("[PASS") else None
    return [[got[k][i] for i in range(4)] for k in range(len(S))]


def leaks(cfg):
    """간선마다 앞 노드의 나가는 값이 뒤 노드의 들어오는 값에 담기는가 — 담기지 않으면 합류가 빠졌거나 덮인 것이다. 조건 간선과 루프 머리는 뺀다."""
    iv = lambda t: (lambda m: m and (int(m[1]), int(m[2])))(re.fullmatch(r"\[(\d+),(\d+)\]", str(t or "")))
    N, out = {n.id: n for n in cfg.nodes}, []
    for e in cfg.edges:
        u, v = N.get(getattr(e, "from_", None)), N.get(e.to)
        if e.kind != "normal" or u is None or v is None or not v.in_state or any("loop" in f for f in list(u.flags) + list(v.flags)):
            continue
        if v.name.split("::")[-1].startswith(("for_cond", "while_cond", "do_")):
            continue
        for k, t in (u.state or {}).items():
            a, b = iv(t), iv(v.in_state.get(k))
            if a and b and not (b[0] <= a[0] and a[1] <= b[1]):
                out.append("%s → %s: %s %s 가 %s 에 없음" % (u.name, v.name, k, t, v.in_state[k]))
    return out


def evaluate(src):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        ev = s.evaluate({}, contract="C", func="f")
    bad = [x for g in [ev.cfg, *(ev.callees or {}).values()] for x in leaks(g)]
    if bad:
        raise AssertionError("흐름이 샌다 " + bad[0])
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state


def main():
    fails = 0
    for (nm, pre, mods, ls), want in zip(S, WANT):
        try:
            st = evaluate(source(pre, mods, ls))
            iv = [re.fullmatch(r"\[(\d+),(\d+)\]", str(st.get(v))) for v in ("s", "x", "y")]
            rows = [w for w in want if w is not None]
            ok = all(iv) and all(int(m[1]) <= w[k] <= int(m[2]) for w in rows for k, m in enumerate(iv))
            if "guard" in mods or "guard" in pre and not mods:       # 뒷부분이 실제로 돌았으면 1 하나다
                ok = ok and iv[0][0] == "[1,1]"
            got = [str(st.get(v)) if len(str(st.get(v))) < 30 else "⊤" for v in ("s", "x", "y")]
        except Exception as e:                          # noqa: BLE001
            got, ok = "%s: %s" % (type(e).__name__, str(e)[:160]), False
        fails += not ok
        print("%s %s: 엔진 %s, 실제 %s" % ("PASS" if ok else "FAIL", nm, got, want))
    for nm, e, differs in TEXT:
        ls = ["t = %s;" % e] if e else ['t = i > 0 ? (i > 1 ? "q" : "r") : "";']
        src = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\ncontract C {\n    string t;\n    function f(uint256 i) public {\n%s    }\n}\n" % body(ls)
        try:
            from Utils.Helper import STR_TOP
            v = str(evaluate(src).get("t")); ok = STR_TOP in v if differs else v == '"ab"'
        except Exception as ex:                         # noqa: BLE001
            v, ok = "%s: %s" % (type(ex).__name__, str(ex)[:160]), False
        fails += not ok
        print("%s 글: %s: 엔진 %s" % ("PASS" if ok else "FAIL", nm, v))
    n = len(S) + len(TEXT)
    print("ALL PASSED %d" % n if not fails and len(S) == len(WANT) else "FAILED %d / %d (기대값 %d)" % (fails, n, len(WANT)))
    return 1 if fails or len(S) != len(WANT) else 0


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"; t.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(S):
            (t / ("M%d.t.sol" % k)).write_text(source(*c[1:], k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(read_forge(sys.argv[2]))
    else:
        sys.exit(main())
