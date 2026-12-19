# -*- coding: utf-8 -*-
"""(2026-12-19, KNOWN_ISSUES I92·I93, 설계 runlogs/I-2026-12-19-195/DESIGN_SLOTS.md) 입력 칸은 해석이 읽는 것을 빠짐없이 덮는가.
문법 파일(Parser/Solidity.g4)에서 식의 갈래와 문장의 갈래를 읽는다. 예제 표에 없는 갈래가 있거나 예제의 식 자리 수가 문법보다 적으면 실패한다.
예제의 식 자리마다 서로 다른 상태변수를 읽는 함수 호출을 넣고 (1) 자리마다 칸이 있는지 (2) 해석이 들어간 함수가 읽는 것에 모두 칸이 있는지 본다.
대상 함수와, 그것이 부른 함수 안 양쪽에서 한다 — 대상 함수에서는 본문의 글자로 칸을 만드는 규칙이 빠진 것을 가린다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_slot_walk.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, random, re, sys
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api                                        # noqa: E402
from Dependencies.main import slice_solidity             # noqa: E402

# 자리 표시: {u} 정수, {t} 참·거짓, {a} 주소 — 자리마다 새 함수 호출(u0(), t1(), …)로 바뀌고, 그 함수는 자기만의 상태변수를 읽는다
EXPR = {                                                 # 갈래 → (식, 타입)
    "IndexAccess": ("m[{u}]", "uint256"), "IndexRangeAccess": ("len(msg.data[{u}:{u}])", "uint256"), "MemberAccess": ("mk({u}).n", "uint256"),
    "FunctionCallOptions": ("this.pay{value: {u}, gas: {u}}({u})", "uint256"), "TypeConversion": ("uint256(uint128({u}))", "uint256"),
    "FunctionCall": ("id({u})", "uint256"), "PayableFunctionCall": ("uint256(uint160(address(payable({a}))))", "uint256"), "MetaType": ("type(uint256).max", "uint256"),
    "UnaryPrefixOp": ("~{u}", "uint256"), "UnarySuffixOp": ("m[{u}]++", "uint256"), "Exponentiation": ("{u} ** {u}", "uint256"), "MultiplicativeOp": ("{u} * {u}", "uint256"),
    "AdditiveOp": ("{u} + {u}", "uint256"), "ShiftOp": ("{u} << {u}", "uint256"), "BitAndOp": ("{u} & {u}", "uint256"), "BitXorOp": ("{u} ^ {u}", "uint256"),
    "BitOrOp": ("{u} | {u}", "uint256"), "RelationalOp": ("{u} < {u}", "bool"), "EqualityOp": ("{u} == {u}", "bool"), "AndOperation": ("{t} && {t}", "bool"),
    "OrOperation": ("{t} || {t}", "bool"), "ConditionalExp": ("{t} ? {u} : {u}", "uint256"), "Assignment": ("(m[{u}] = {u})", "uint256"),
    "NewExp": ("new uint256[]({u}).length", "uint256"), "TupleExp": ("({u})", "uint256"), "InlineArrayExp": ("[{u}, {u}][0]", "uint256"), "IdentifierExp": ("sv", "uint256"),
    "LiteralExp": ("3", "uint256"), "LiteralSubDenomination": ("1 days", "uint256"), "TypeNameExp": ("abi.decode(abi.encode({u}), (uint256))", "uint256")}
STMT = {                                                 # 문장 규칙 → 예제들(줄 목록)
    "variableDeclarationStatement": [["uint256 x = {u};"], ["(uint256 x, uint256 y) = ({u}, {u});"]],
    "expressionStatement": [["out = {u};"], ["m[{u}] += {u};"], ["m[{u}]++;"], ["delete m[{u}];"], ["id({u});"], ["{u};"], ["{u} == {u};"], ["{t} && put({u});"],
                            ["{t} ? put({u}) : put({u});"], ["payable({a}).transfer({u});"], ['{a}.call{value: {u}}("");'], ["arr.push({u});"], ["(out, sv) = ({u}, {u});"]],
    "ifStatement": [["if ({t}) {", "out = {u};", "} else if ({t}) {", "out = {u};", "} else {", "out = {u};", "}"]],
    "forStatement": [["for (uint256 i = {u}; i < {u}; i = i + {u}) {", "out = {u};", "}"]], "whileStatement": [["while ({t}) {", "out = {u};", "}"]],
    "doWhileStatement": [["do {", "out = {u};", "} while ({t});"]], "returnStatement": [["return {u};"]], "emitStatement": [["emit E({u}, {u});"]],
    "tryStatement": [["try tok.get({u}) returns (uint256 r) {", "out = {u};", "} catch {", "out = {u};", "}"]],
    "revertStatement": [["revert Bad({u});"]], "requireStatement": [["require({t});"], ["require({t}, \"no\");"]], "assertStatement": [["assert({t});"]],
    "modifierInvocation": [["@lim({u})", "out = {u};"]], "block": [["{", "out = {u};", "}"], ["unchecked {", "out = {u};", "}"]]}
#   훑지 않는 것: 일부러 그렇게 정한 것과 식이 없는 것
SKIP = {"simpleStatement": "다른 문장의 묶음", "continueStatement": "식이 없다", "breakStatement": "식이 없다", "assemblyStatement": "Yul — 산술과 환경 값만(temp/test_yul_unsupported.py)"}
HEAD = """interface IT {
    function get(uint256 a) external view returns (uint256);
}
contract C {
    struct S {
        uint256 n;
    }
    uint256 out;
    uint256 sv;
    uint256[] arr;
    mapping(uint256 => uint256) m;
    IT tok;
    event E(uint256 a, uint256 b);
    error Bad(uint256 a);
    modifier lim(uint256 k) {
        require(k > 0);
        _;
    }
    function id(uint256 x) internal pure returns (uint256) {
        return x;
    }
    function mk(uint256 x) internal pure returns (S memory) {
        return S(x);
    }
    function len(bytes calldata x) internal pure returns (uint256) {
        return x.length;
    }
    function put(uint256 x) internal returns (bool) {
        out = x;
        return true;
    }
    function pay(uint256 x) external payable returns (uint256) {
        return x;
    }
"""
KIND = {"u": ("uint256", "v%d"), "t": ("bool", "w%d"), "a": ("address", "x%d")}


def fill(lines, start=0):
    """자리마다 새 호출 → (줄들, {함수: 상태변수})."""
    made = {}

    def one(m):
        k = m[1]
        n = "%s%d" % (k, start + len(made))
        made[n] = KIND[k][1] % (start + len(made))
        return n + "()"
    return [re.sub(r"\{([uta])\}", one, x) for x in lines], made


def source(lines, made, inner):
    """inner = 부른 함수 안에 넣는다."""
    mod = next((x[1:] for x in lines if x.startswith("@")), "")
    body = "\n".join("        " + x for x in lines if not x.startswith("@"))
    decl = "".join("    %s %s;\n    function %s() internal view returns (%s) {\n        return %s;\n    }\n" % (KIND[f[0]][0], v, f, KIND[f[0]][0], v) for f, v in made.items())
    fn = "    function %s public %s returns (uint256) {\n%s\n    }\n"
    tail = fn % ("f()", mod, body) if not inner else fn % ("g()", mod, body) + "    function f() public returns (uint256) {\n        g();\n    }\n"
    return HEAD + decl + tail + "}\n"


def look(src):
    """(칸 이름들, 해석이 들어간 함수들 | 오류 글)."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        st = s.structure(contract="C", func="f")
        keys = {d.key for d in st.debug_slots}
        try:
            ev = s.evaluate({}, contract="C", func="f")
        except Exception as e:                           # noqa: BLE001 — 해석의 미지원은 칸의 문제가 아니다
            return keys, "%s: %s" % (type(e).__name__, str(e)[:120])
    cfgs = [ev.cfg, *ev.callees.values()]
    return keys, {c.label.split(".")[-1] for g in cfgs for n in g.nodes for c in n.callees or [] if c.enterable}


def grammar():
    """식의 갈래 → 그 안의 식의 수, 문장의 갈래 이름들."""
    t = open(os.path.join(ROOT, "Parser", "Solidity.g4"), encoding="utf-8").read()
    body = re.search(r"^expression\n(.*?)^\s*;", t, re.S | re.M)[1]
    alts = {}
    for m in re.finditer(r"^\s*[:|]\s*(.*?)#\s*(\w+)\s*$", body, re.M):
        alts[m[2]] = len(re.findall(r"(?<!\w)expression(?!\w)", m[1]))
    st = re.search(r"^statement\n(.*?);", t, re.S | re.M)[1]
    return alts, re.findall(r"[:|]\s*(\w+)", st)


def main():
    bad, n, refused = [], 0, []
    alts, stmts = grammar()
    n += 2
    if len(alts) < 30:
        bad.append(("문법에서 식의 갈래를 읽지 못했다", len(alts)))
    if set(alts) != set(EXPR):
        bad.append(("예제 표와 문법의 식 갈래가 다르다", sorted(set(alts) ^ set(EXPR))))
    if set(stmts) - set(STMT) - set(SKIP):
        bad.append(("예제가 없는 문장 갈래", sorted(set(stmts) - set(STMT) - set(SKIP))))
    cases = []
    for k, (x, ty) in EXPR.items():
        holes = len(re.findall(r"\{[uta]\}", x))
        want = alts.get(k, 0) - (1 if k in ("IndexAccess", "IndexRangeAccess", "MemberAccess", "FunctionCallOptions", "FunctionCall") else 0)    # 첫 식은 m, t 같은 이름이다
        if holes < want:
            bad.append((k, "예제의 식 자리가 문법보다 적다", holes, want))
        cases.append((k, ["%s z = %s;" % (ty, x)]))
        cases.append((k + " (문장)", [x + ";"])) if k not in ("TupleExp", "InlineArrayExp", "TypeNameExp", "NewExp", "IndexRangeAccess") else None
    cases += [(k, ls) for k, xs in STMT.items() for ls in xs]
    rnd = random.Random(7)
    U = [x for x, ty in EXPR.values() if ty == "uint256" and "{" in x and "this.pay" not in x and "msg.data" not in x and "=" not in x and "++" not in x]
    B = [x for x, ty in EXPR.values() if ty == "bool"]
    for i in range(60):                                  # 겹친 식
        x = rnd.choice(U)
        for _ in range(rnd.randint(2, 4)):
            h = [m for m in re.finditer(r"\{([ut])\}", x)]
            if not h or len(h) > 6:
                break
            m = rnd.choice(h)
            x = x[:m.start()] + "(" + rnd.choice(U if m[1] == "u" else B) + ")" + x[m.end():]
        cases.append(("겹침 %d" % i, ["out = %s;" % x] if i % 3 else ["emit E(%s, 1);" % x]))
    for name, lines in cases:
        for inner in (False, True):
            ls, made = fill(lines)
            n += 1
            try:
                keys, entered = look(source(ls, made, inner))
            except Exception as e:                       # noqa: BLE001
                bad.append((name, "분석이 멈췄다", " ".join(ls), "%s: %s" % (type(e).__name__, str(e)[:160])))
                continue
            miss = sorted(v for v in made.values() if v not in keys)
            if miss:
                bad.append((name, "부른 함수 안" if inner else "대상 함수", " ".join(ls), "칸이 없다", miss))
            if isinstance(entered, str):
                refused.append((name, entered))
            elif {made[f] for f in entered if f in made} - keys:
                bad.append((name, "해석이 들어갔는데 칸이 없다", " ".join(ls), sorted({made[f] for f in entered if f in made} - keys)))
    for N in (5, 7, 12):                                 # 깊이
        n += 1
        fs = "".join("    function h%d(address x) internal view returns (uint256) {\n        return %s;\n    }\n" % (i, "h%d(x)" % (i + 1) if i < N else "bal[x] + deep") for i in range(1, N + 1))
        keys, _ = look("contract C {\n    mapping(address => uint256) bal;\n    uint256 deep;\n%s    function f(address a) public view returns (uint256) {\n        return h1(a);\n    }\n}\n" % fs)
        if not {"bal[a]", "deep"} <= keys:
            bad.append(("깊이 %d" % N, sorted(keys)))
    REC = {"자라는 재귀": ("    function r(uint256 x) internal view returns (uint256) {\n        if (x > 9) {\n            return m[x];\n        }\n        return r(x + 1);\n    }\n", "r(a)", {"m[a]"}),
           "돌아오는 두 함수": ("    function r(uint256 x) internal view returns (uint256) {\n        return x > 9 ? m[x] : q(x + 1);\n    }\n    function q(uint256 x) internal view returns (uint256) {\n        return n[x] + r(x);\n    }\n", "r(a)", {"m[a]", "n[a + 1]"}),
           "다른 길로 다시": ("    function r(uint256 x) internal view returns (uint256) {\n        return x > 9 ? m[x] : q(x);\n    }\n    function q(uint256 x) internal view returns (uint256) {\n        return n[x] + (x > 3 ? r(x + 1) : 0);\n    }\n", "r(a) + q(a)", {"m[a]", "n[a]", "m[a + 1]"})}
    for t, (fs, call, want) in REC.items():
        n += 1
        keys, _ = look("contract C {\n    mapping(uint256 => uint256) m;\n    mapping(uint256 => uint256) n;\n%s    function f(uint256 a) public view returns (uint256) {\n        return %s;\n    }\n}\n" % (fs, call))
        if not want <= keys or len(keys) > 12:
            bad.append((t, sorted(keys)))
    for b in bad:
        print("FAIL", *b)
    print("해석이 거부한 예제(칸은 보았다):", len(refused), sorted({r[1][:90] for r in refused})[:6])
    print("%d 가운데 %d 통과" % (n, n - len(bad)), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


main()
