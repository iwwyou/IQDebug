# -*- coding: utf-8 -*-
"""(2026-12-18, KNOWN_ISSUES I78, 설계 runlogs/I-2026-12-18-187/DESIGN_V19C.md C1) 상태변수와 이름이 같은 다른 것이 호출을 지날 때 — 블록·함수의 지역변수, 라이브러리의 파라미터·이름 있는 반환·상수·지역변수.
호출은 상태변수를 이름이 아니라 상태변수로 잇는다. 각 경우는 함수 하나이고 결과를 out 에 쓴다. 값 = 엔진의 출구 구간이 정확히 그 값, (a, b) = 그 구간. 실제 값(EVM)은 구간에 들어야 한다.
  test_shadow_calls.py --forge FILE | --evm LOG    (test_try_self.py 와 같은 방식)"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC0 = """library L {
    uint256 internal constant K = 7;
    uint256 internal constant ONLY = 3;
    function one() internal pure returns (uint256) {
        return 1;
    }
    function konst() internal pure returns (uint256) {
        return K;
    }
    function konstAfter() internal pure returns (uint256) {
        uint256 z = one();
        return K + z + ONLY;
    }
    function named(uint256 a) internal pure returns (uint256 s) {
        s = a;
        uint256 z = one();
        s = s + z;
    }
    function par(uint256 s) internal pure returns (uint256) {
        uint256 k = one();
        return s + k;
    }
    function loc(uint256 a) internal pure returns (uint256) {
        uint256 s = a;
        uint256 k = one();
        return s + k;
    }
    function sto(mapping(uint256 => uint256) storage s, uint256 a) internal returns (uint256) {
        uint256 k = one();
        s[a] = s[a] + k;
        return s[a];
    }
    function stoNamed(mapping(uint256 => uint256) storage x, uint256 a) internal returns (uint256 m) {
        x[a] = x[a] + one();
        m = x[a] * 2;
    }
}
library M {
    uint256 internal constant K = 9;
    function viaL() internal pure returns (uint256) {
        return L.konst() * 10 + K;
    }
}
contract B {
    uint256 bs;
    function setB(uint256 v) internal {
        bs = v;
    }
    function getB() internal view returns (uint256) {
        return bs;
    }
}
contract C is B {
    struct P {
        uint256 x;
        uint256 y;
    }
    uint256 constant K = 100;
    uint256 public out;
    uint256 s;
    mapping(uint256 => uint256) m;
    uint256[] arr;
    P p;
    modifier chk() {
        uint256 s = 3;
        put(s + 1);
        _;
        out = out + s;
    }
    function id(uint256 a) internal pure returns (uint256) {
        return a;
    }
    function get() internal view returns (uint256) {
        return s;
    }
    function put(uint256 v) internal {
        s = v;
    }
    function putM(uint256 v) internal {
        m[1] = v;
    }
    function pushA(uint256 v) internal {
        arr.push(v);
    }
    function putP(uint256 v) internal {
        p.x = v;
    }
    function ext(uint256 v) external returns (uint256) {
        s = v;
        require(v > 10);
        return s;
    }
    function mid(uint256 a) internal returns (uint256) {
        uint256 s = a;
        put(s + 1);
        return s * 10 + get();
    }
    function down(uint256 a) internal returns (uint256) {
        uint256 s = a;
        if (a == 0) {
            return 0;
        }
        put(a);
        down(a - 1);
        return s;
    }
"""
T = {
    "block": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nout = id(1);\nout = s;\n}", {5: 7}),
    "block_after": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\ns = s + id(1);\nout = s;\n}\nout = out * 1000 + s;", {5: 8100}),
    "top": ("uint256 s = 7;\nout = id(1);\nout = s;", {5: 7}),
    "reads": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nout = get() * 10 + s;\n}", {5: 1007}),
    "writes": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nput(55);\nout = s;\n}\nout = out * 1000 + s;", {5: 7055, (0, 5): "wide"}),
    "callee": ("s = 100;\nout = mid(7);\nout = out * 1000 + s;", {5: 78008}),
    "nested": ("s = 100;\n{\nif (a > 0) {\nuint256 s = 7;\nif (a > 1) {\nuint256 s = 8;\nput(9);\nout = s;\n}\nout = out * 10 + s;\n}\n}\nout = out * 10 + s;", {5: 879}),
    "loop": ("s = 100;\nfor (uint256 i = 0; i < 2; i++) {\nuint256 s = i;\nput(get() + 1);\nout = s;\n}\nout = s;", {5: "wide"}),
    "base": ("bs = 4;\nuint256 bs = 3;\nsetB(8);\nout = bs * 1000 + getB();", {5: 3008}),
    "mapping": ("m[1] = 4;\nif (a > 0) {\nuint256 m = 7;\nputM(8);\nout = m;\n}\nout = out * 1000 + m[1];", {5: 7008}),
    "array": ("uint256 n = arr.length;\nif (a > 0) {\nuint256 arr = 7;\npushA(8);\nout = arr;\n}\nout = out * 1000 + (arr.length - n);", {5: 7001}),
    "struct_": ("p = P({x: 1, y: 2});\nif (a > 0) {\nuint256 p = 7;\nputP(8);\nout = p;\n}\nout = out * 1000 + p.x * 10 + p.y;", {5: 7082}),
    "self_call": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nout = this.ext(20) * 100 + s;\n}\nout = out * 100 + s;", {5: 200720}),
    "try_fail": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\ntry this.ext(5) {\nout = 1;\n} catch {\nout = s;\n}\n}\nout = out * 1000 + s;", {5: 7100}),
    "recursive": ("s = 100;\nuint256 s = 7;\nout = down(1);\nout = s;", {5: 7}),
    "two_calls": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nput(1);\nput(get() + 1);\nout = s;\n}\nout = out * 1000 + s;", {5: 7002}),
    "lib_par": ("s = 100;\nout = L.par(a) * 1000 + s;", {5: 6100}),
    "lib_loc": ("s = 100;\nout = L.loc(a) * 1000 + s;", {5: 6100}),
    "lib_named": ("s = 50;\nout = L.named(a);\nout = out * 1000 + s;", {5: 6050}),
    "lib_sto": ("s = 100;\nm[a] = 4;\nout = L.sto(m, a) * 1000 + s;", {5: 5100}),
    "lib_sto_named": ("m[a] = 4;\nout = L.stoNamed(m, a) * 100 + m[a];", {5: 1004}),
    "lib_const": ("out = L.konst() * 1000 + K;", {5: 7100}),
    "lib_const_after": ("out = L.konstAfter() * 1000 + K;", {5: 11100}),
    "lib_two": ("out = M.viaL() * 1000 + K;", {5: 79100}),
    "lib_in_shadow": ("s = 100;\nif (a > 0) {\nuint256 s = 7;\nout = L.par(s) * 10 + s;\n}\nout = out * 1000 + s;", {5: 87100}),
}
HDR = {"modifier_": ("chk", "out = s;", {5: 7})}


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def ind(body):
    out, d = [], 2
    for ln in body.split("\n"):
        d -= ln.startswith("}")
        out.append("    " * d + ln)
        d += ln.endswith("{")
    return "\n".join(out)


ALL = {**{n: ("", b, w) for n, (b, w) in T.items()}, **HDR}
# `nested` 의 맨 블록 안 if 는 괜찮다 — 맨 블록 자신의 선언만 미지원(KNOWN_ISSUES I82)
def src_of(names):
    return SRC0 + "".join("    function f_%s(uint256 a) external%s {\n%s\n    }\n" % (n, " " + ALL[n][0] if ALL[n][0] else "", ind(ALL[n][1])) for n in names) + "}\n"


SRC = src_of(ALL)
pts = lambda a: (a, a) if isinstance(a, int) else a
if "--forge" in sys.argv:
    calls = "".join('        run(%d, abi.encodeWithSignature("f_%s(uint256)", %d), %d);\n' % (i, n, x, x) for i, n in enumerate(ALL) for a in ALL[n][2] for x in range(pts(a)[0], pts(a)[1] + 1))
    open(sys.argv[sys.argv.index("--forge") + 1], "w", encoding="utf-8").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + SRC + """contract ShadowTest {
    event OK(uint256 i, uint256 a, uint256 v);
    event REVERT(uint256 i, uint256 a);
    function run(uint256 i, bytes memory d, uint256 a) internal {
        C c = new C();
        (bool ok, ) = address(c).call(d);
        if (ok) emit OK(i, a, c.out());
        else emit REVERT(i, a);
    }
    function test_all() external {
""" + calls + "    }\n}\n")
    sys.exit()
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
evm = {}
if "--evm" in sys.argv:
    for g in re.finditer(r"emit (?:OK\(i: (\d+)[^,]*, a: (\d+)[^,]*, v: (\d+)|REVERT\(i: (\d+)[^,]*, a: (\d+))", open(sys.argv[sys.argv.index("--evm") + 1], encoding="utf-8").read()):
        evm[(int(g[1] or g[4]), int(g[2] or g[5]))] = int(g[3]) if g[3] else None
iv = lambda a: {"t": "interval", "lo": str(a[0]), "hi": str(a[1])}
bad = n = checked = 0


def check(name, ok, info=""):
    global bad, n
    n += 1
    bad += not ok
    if not ok:
        print("FAIL " + name, info)


for i, name in enumerate(ALL):
    for a, want in ALL[name][2].items():
        tag = f"{name} a={a}"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                e = engine_api.EngineSession()
                e.analyze(slice_solidity(src_of([name])), contract="C", func="f_" + name)
                ev = e.evaluate(_v23_drop(e, {"a": iv(pts(a)), **({"arr.length": iv((0, 0))} if name == "array" else {}), "out": iv((0, 0))}, {"a", "out"}), contract="C", func="f_" + name)
        except Exception as ex:                          # noqa: BLE001
            check(tag, False, f"{type(ex).__name__}: {ex}"[:200])
            continue
        got = next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit).state.get("out")
        rng = None if "⊥" in got else tuple(int(z) for z in got.strip("[]").split(","))
        check(tag, rng is not None if want == "wide" else rng == pts(want), f"{got} 기대 {want}")
        for p in range(pts(a)[0], pts(a)[1] + 1):
            if (i, p) in evm:
                checked += 1
                check(f"{tag} 실제 {evm[(i, p)]}", rng is not None and evm[(i, p)] is not None and rng[0] <= evm[(i, p)] <= rng[1], got)
        if name == "block":
            q = {x.display_line: x.state for x in ev.cfg.nodes}
            ln = [k for k, t in enumerate(src_of([name]).split("\n"), 1) if t.strip() == "out = id(1);"][0]
            check("호출을 지난 지점에서도 지역변수의 값", q[ln].get("s") == "[7,7]", q[ln].get("s"))
print(f"test_shadow_calls: {n - bad}/{n} 통과, 실제 값 견줌 {checked}" + (f", FAILED {bad}" if bad else ""))
sys.exit(bool(bad))
