# -*- coding: utf-8 -*-
"""(2026-12-18, KNOWN_ISSUES I79·I84, 설계 runlogs/I-2026-12-18-187/DESIGN_V19C.md C2·C5) ⊥ 를 받으면 ⊥ 를 낸다 — 변수에 담기지 않는 값(return·emit·외부 호출의 인자·index·키)이 늘 되돌려지면 그 뒤는 도달하지 않고,
블록이 닫혀도 되살아나지 않는다. 계산되지 않는 쪽(단락·삼항·unchecked)의 ⊥ 는 새지 않는다. 기대값 None = 늘 되돌림(출구 ⊥), 정수·구간 = out 이 정확히 그것, "live" = 살아 있고 실제를 담음.
입력은 a, b 둘. 실제 값(EVM)은 구간에 들고, 엔진이 ⊥ 라 한 점은 실제로 되돌려져야 한다.
  test_dead_values.py --forge FILE | --evm LOG    (test_try_self.py 와 같은 방식)"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC0 = """contract T {
    function g(uint256 x) external pure returns (uint256) {
        return x;
    }
}
contract C {
    struct P {
        uint256 x;
    }
    event E(uint256 v);
    uint256 public out;
    uint256 s;
    P p;
    mapping(uint256 => uint256) m;
    mapping(uint256 => P) mp;
    uint256[] arr;
    uint256[3] fixed_;
    bytes data;
    function id(uint256 x) internal pure returns (uint256) {
        return x;
    }
    function sub(uint256 x) internal pure returns (uint256) {
        return x - 10;
    }
    function divi(uint256 x) internal pure returns (uint256 r) {
        r = 10 / (x - 5);
    }
    function maybe(uint256 x) internal pure returns (uint256) {
        if (x > 10) {
            return 1;
        }
        return x - 10;
    }
    function wrap_(uint256 x) internal pure returns (uint256) {
        unchecked {
            return x - 10;
        }
    }
    function readM(uint256 x) internal view returns (uint256) {
        return m[x - 10];
    }
"""
MAX = 2 ** 256
W = MAX - 5
#  이름: (본문, {(a, b): 기대})      b 는 안 쓰면 0
D5 = {(5, 0): None, (15, 0): "live", ((5, 15), 0): "live"}
T = {
    "emit_": ("emit E(a - 10);\nout = 1;", {(5, 0): None, (15, 0): 1, ((5, 15), 0): 1}),
    "call_arg": ("out = id(a - 10);", {(5, 0): None, (15, 0): 5, ((5, 15), 0): (0, 5)}),
    "hash_arg": ("s = uint256(keccak256(abi.encode(a - 10)));\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "decode_": ("(uint256[] memory xs, uint256[2] memory ys, uint256 n) = abi.decode(abi.encode(new uint256[](1), [uint256(1), 2], a), (uint256[], uint256[2], uint256));\nout = 1;", {(5, 0): 1}),
    "decode_arg": ("s = abi.decode(abi.encode(a - 10), (uint256));\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "map_write": ("m[a - 10] = 1;\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "map_read": ("m[5] = 3;\nout = m[a - 10];", {(5, 0): None, (15, 0): 3}),
    "map_struct": ("mp[a - 10].x = 4;\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "map_delete": ("delete m[a - 10];\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "arr_read": ("arr.push(4);\nout = arr[a - 10];", {(5, 0): None, (10, 0): "live"}),
    "arr_zero": ("uint256[] memory z = new uint256[](0);\nout = z[a];", {(0, 0): None}),
    "fixed_read": ("out = fixed_[a - 10];", {(5, 0): None, (12, 0): "live"}),
    "stmt": ("a - 10;\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "block_local": ("if (a > 1) {\nuint256 r = a - 10;\nr = r + 1;\n}\nout = 2;", {(5, 0): None, (1, 0): 2, (15, 0): 2}),
    "block_one_side": ("if (a > 7) {\nout = 1;\n} else {\nuint256 r = a - 10;\nr = r + 1;\n}\nout = out + 5;", {(5, 0): None, (8, 0): 6, ((5, 8), 0): 6}),
    "bare_block": ("{\nuint256 r = a - 10;\nr = r + 1;\n}\nout = 2;", {(5, 0): None, (15, 0): 2}),
    "ret_callee": ("out = sub(a);", {(5, 0): None, (15, 0): 5, ((5, 15), 0): (0, 5)}),
    "ret_dropped": ("sub(a);\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "ret_named": ("out = divi(a);", {(5, 0): None, (7, 0): 5}),
    "ret_maybe": ("out = maybe(a);", {(5, 0): None, (15, 0): 1, ((5, 15), 0): "live"}),
    "ret_index": ("m[5] = 8;\nout = readM(a);", {(5, 0): None, (15, 0): 8}),
    "in_loop": ("for (uint256 i = 0; i < 2; i++) {\nemit E(a - 10);\n}\nout = 1;", {(5, 0): None, (15, 0): 1}),
    "loop_never": ("for (uint256 i = 0; i < b; i++) {\nemit E(a - 10);\n}\nout = 1;", {(5, 0): 1, (5, 1): None, (5, (0, 1)): 1}),
    "nested_if": ("if (b > 0) {\nemit E(a - 10);\n}\nout = 1;", {(5, 0): 1, (5, 1): None, (5, (0, 1)): 1}),
    "try_arg": ("try this.ext(a - 10) returns (uint256 r) {\nout = r;\n} catch {\nout = 7;\n}", {(5, 0): None}),
    "try_inside": ("try this.ext2(a) returns (uint256 r) {\nout = r;\n} catch {\nout = 7;\n}", {(5, 0): 7}),
    # ── 계산되지 않는 쪽 — 새지 않아야 한다
    "tern": ("out = b > 0 ? a - 10 : 3;", {(5, 0): 3, (5, 1): None, (5, (0, 1)): 3, (15, (0, 1)): (3, 5)}),
    "tern_arg": ("out = id(b > 0 ? a - 10 : 3);", {(5, 0): 3, (5, 1): None, (5, (0, 1)): 3}),
    "tern_index": ("m[1] = 4;\nout = m[b > 0 ? a - 10 : 1];", {(5, 0): 4, (5, 1): None, (5, (0, 1)): 4}),
    "and_": ("out = 1;\nif (a > 10 && m[a - 10] == 0) {\nout = 2;\n}", {(5, 0): 1, (15, 0): "live", ((5, 15), 0): "live"}),
    "or_": ("out = 1;\nif (a < 10 || m[a - 10] == 0) {\nout = 2;\n}", {(5, 0): 2, ((5, 15), 0): "live"}),
    "and_call": ("out = 1;\nif (a > 10 && id(a - 10) > 0) {\nout = 2;\n}", {(5, 0): 1, (15, 0): 2}),
    "emit_tern": ("emit E(b > 0 ? a - 10 : 3);\nout = 1;", {(5, 0): 1, (5, 1): None, (5, (0, 1)): 1}),
    "unchecked_ret": ("out = wrap_(a) == %d ? 1 : 2;" % W, {(5, 0): 1}),
    "unchecked_index": ("unchecked {\nm[a - 10] = 1;\n}\nout = 1;", {(5, 0): 1}),
    "bytes_index": ("data = hex\"010203\";\nout = uint256(uint8(data[a - 10]));", {(5, 0): None, (11, 0): "live"}),
}


def ind(body):
    out, d = [], 2
    for ln in body.split("\n"):
        d -= ln.startswith("}")
        out.append("    " * d + ln)
        d += ln.endswith("{")
    return "\n".join(out)


EXT = """    function ext(uint256 x) external returns (uint256) {
        s = 1;
        return x;
    }
    function ext2(uint256 x) external returns (uint256) {
        s = 1;
        return x - 10;
    }
"""


def src_of(names):
    return SRC0 + EXT + "".join("    function f_%s(uint256 a, uint256 b) external {\n%s\n    }\n" % (n, ind(T[n][0])) for n in names) + "}\n"


SRC = src_of(T)
pts = lambda a: (a, a) if isinstance(a, int) else a
grid = lambda k: [(x, y) for x in range(pts(k[0])[0], pts(k[0])[1] + 1) for y in range(pts(k[1])[0], pts(k[1])[1] + 1)]
if "--forge" in sys.argv:
    calls = "".join('        run(%d, abi.encodeWithSignature("f_%s(uint256,uint256)", %d, %d), %d);\n' % (i, n, x, y, x * 100 + y) for i, n in enumerate(T) for k in T[n][1] for x, y in grid(k))
    open(sys.argv[sys.argv.index("--forge") + 1], "w", encoding="utf-8").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + SRC + """contract DeadTest {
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


for i, name in enumerate(T):
    for k, want in T[name][1].items():
        tag = f"{name} a={k[0]} b={k[1]}"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                e = engine_api.EngineSession()
                e.analyze(slice_solidity(src_of([name])), contract="C", func="f_" + name)
                # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 다 30) out 은 쓰기만 해 칸이 아니고(DECISIONS 56) b 는 읽지 않으면 칸이 아니다(55) — 그때만 뺀다
                ev = e.evaluate({kk: vv for kk, vv in {"a": iv(pts(k[0])), "b": iv(pts(k[1])), "out": iv((0, 0)), **({"arr.length": iv((0, 0))} if "arr." in T[name][0] else {})}.items()
                                 if not (kk in ("out", "b") and e.match_slot(kk) is None)
                                 # a 가 열쇠에 쓰이는 인덱스 변수인데 범위로 주면 엔진이 거부한다(규칙 A) — 옛 판도 그 입력은 거부되고 a = ⊤ 로 돌았다(out 입력이
                                 #   받아들여져 해석이 돌았다). out 을 빼면 남는 입력이 없어 해석이 돌지 않으므로, 그때 a 도 빼 같은 ⊤ 로 둔다(engine_gaps 의 x 와 같은 꼴)
                                 #   (B-2026-12-15-413, VERIFY_I §132·§133) b 도 같다 — b 가 인덱스 변수인데 범위로 주던 호출(1)이 단언 없이 거부되고 있었다
                                 and not (kk in ("a", "b") and isinstance(pts(k["ab".index(kk)]), tuple) and pts(k["ab".index(kk)])[0] != pts(k["ab".index(kk)])[1]
                                          and e.match_slot(kk) is not None and (e._ensure_index_vars() or e._index_kind_of(kk, "Param")))}, contract="C", func="f_" + name)
            # (B-413) 넣은 입력이 거부되지 않았다 — 거부에 기대지 않는다
            check(tag + " 입력 오류 없음", not [d for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"],
                  [d.message[:100] for d in ev.diagnostics or []])
        except Exception as ex:                          # noqa: BLE001
            check(tag, False, f"{type(ex).__name__}: {ex}"[:200])
            continue
        # (v23 사본) "출구 ⊥" 는 out 값이 아니라 출구에 닿는가로 본다(make_cases._exit_kind 와 같은 기준: 출구 상태에 ⊥ 가 있거나 비었으면 닿지 않음).
        #   out 은 칸이 아니라 닿지 않는 출구에는 out 열쇠가 없다. 닿는 출구에서는 out 값을 그대로 본다.
        exst = next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit).state or {}
        got = exst.get("out")
        rng = None if (not exst or any("⊥" in str(v) for v in exst.values())) else tuple(int(z) for z in got.strip("[]").split(","))
        check(tag, rng is not None if want == "live" else rng is None if want is None else rng == pts(want), f"{got} 기대 {want}")
        for x, y in grid(k):
            if (i, x * 100 + y) in evm:
                checked += 1
                v = evm[(i, x * 100 + y)]
                check(f"{tag} 실제 ({x},{y}) {v}", v is None or (rng is not None and rng[0] <= v <= rng[1]), got)
        if evm and rng is None:
            check(tag + " ⊥ 라 한 것은 실제로 모두 되돌려진다", all(evm[(i, x * 100 + y)] is None for x, y in grid(k)))
print(f"test_dead_values: {n - bad}/{n} 통과, 실제 값 견줌 {checked}" + (f", FAILED {bad}" if bad else ""))
sys.exit(bool(bad))
