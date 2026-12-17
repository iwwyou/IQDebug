# -*- coding: utf-8 -*-
"""(2026-12-17, DECISIONS C-43·C-44, 설계 evaluation/CALL_ORDER_DESIGN.md §5) 무작위로 겹쳐 만든 문장의 실행 순서를 실제 EVM 과 견준다.

e(k) 는 불릴 때마다 장부 log 에 k 를 이어 적고, inc()·dec() 는 t 를 바꾼다. 끝의 x·t·log 는 엔진 구간에 들어야 하고, 엔진이 정확할 수 있는 문장(처음부터 모르는 mapping 칸을 읽지 않고, 같은 함수가 만든 memory 객체 둘이
합쳐지지 않는 것)에서는 셋 다 정확히 같아야 한다.
씨앗을 고정해 같은 문장이 다시 만들어진다. EVM 값은 temp/call_order/random_evm.json (forge, solc 0.8.38, via_ir 끔).
  test_call_order_random.py                  저장된 EVM 값과 견준다
  test_call_order_random.py --forge DIR      forge 시험을 만든다      --save LOG   그 출력에서 EVM 값을 저장한다"""
import contextlib, io, json, os, pathlib, random, re, sys
ROOT = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(pathlib.Path(__file__).resolve().parent))
SEED, N = 20261217, 300
DATA = pathlib.Path(__file__).resolve().parent / "call_order" / "random_evm.json"
SRC = """library L {
    function plus(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 2 + b;
    }
}
contract %s {
    using L for uint256;
    struct N {
        uint256 n;
        uint256 k;
    }
    uint256 x;
    uint256 t;
    uint256 log;
    mapping(uint256 => uint256) m;
    mapping(uint256 => mapping(uint256 => uint256)) mm;
    mapping(uint256 => uint256[]) ml;
    function e(uint256 k) internal returns (uint256) {
        log = log * 10 + k;
        return k;
    }
    function inc() internal returns (uint256) {
        t += 1;
        return t;
    }
    function dec() internal returns (uint256) {
        t -= 1;
        return t;
    }
    function g(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 3 + b;
    }
    function h(uint256 a) internal returns (uint256) {
        t += 2;
        return e(3) + t + a;
    }
    function nk(uint256 a, uint256 b) internal pure returns (N memory) {
        return N(a, b);
    }
    function f() public {
        t = 50;
        log = 0;
        uint256 y = 1;
%s
    }
"""


class Gen:
    def __init__(self, r):
        self.r, self.calls, self.plain = r, 0, False      # plain = 엔진이 정확할 수 있는 식만(mapping 읽기·addmod·memory 객체 없음)

    def leaf(self):
        r = self.r
        self.calls += 1
        k = r.random()
        if k < .42:
            return "e(%d)" % r.randint(1, 9)
        self.calls -= 1
        if k < .60:
            return "t"
        if k < .78:
            self.calls += 1
            return r.choice(("inc()", "dec()"))
        if k < .88:
            return "y"
        return "uint256(%d)" % r.randint(0, 9)

    def cond(self, d):
        r = self.r
        k = r.random()
        if d > 0 and k < .35:
            return "(%s %s %s)" % (self.cond(d - 1), r.choice(("&&", "||")), self.cond(d - 1))
        if d > 0 and k < .45:
            return "!(%s)" % self.cond(d - 1)
        return "%s %s %s" % (self.expr(d - 1), r.choice(("<", "<=", ">", ">=", "==", "!=")), self.expr(d - 1))

    def expr(self, d):
        r = self.r
        if d <= 0 or self.calls > 9:
            return self.leaf()
        k = r.random()
        a = lambda: self.expr(d - 1)
        if k < .30:
            return "(%s + %s)" % (a(), a())
        if k < .36:
            return "(%s * %s)" % (a(), self.leaf())
        if k < .48:
            return "g(%s, %s)" % (a(), a())
        if k < .54:
            return "g({b: %s, a: %s})" % (a(), a())
        if k < .64:
            if r.random() < .25:                      # 받는 쪽만 쓰고 인자는 그 변수를 읽는다
                self.calls += 1
                return "%s.plus(%s)" % (r.choice(("inc()", "dec()")), r.choice(("t", "t + y", "g(t, t)")))
            q = a()
            while "?" in q or "addmod" in q:          # 받는 쪽이 삼항·addmod 면 엔진이 그 타입을 정하지 못한다(순서와 무관한 한계)
                q = self.leaf()
            return "(%s).plus(%s)" % (q, a())
        if k < .68:
            return "L.plus(%s, %s)" % (a(), a())
        if k < .76 or self.plain:
            return "(%s ? %s : %s)" % (self.cond(d - 1), a(), a())
        if k < .82:
            return "mm[%s][%s]" % (a(), a())
        if k < .87:
            return "h(%s)" % a()
        if k < .91:
            return "nk(%s, %s).%s" % (a(), a(), r.choice("nk"))
        if k < .94:
            return "N(%s, %s).k" % (a(), a())
        if k < .97:
            return "uint256(uint128(%s))" % a()
        return "addmod(%s, %s, 97)" % (a(), a())

    def stmt(self):
        r = self.r
        self.calls = 0
        k = r.random()
        if k < .40:
            self.plain = r.random() < .6
            return ["x = %s;" % self.expr(3)]
        if k < .47:
            return ["mm[%s][%s] %s %s;" % (self.expr(1), self.expr(2), r.choice(("=", "=", "+=")), self.expr(2))]
        if k < .55:                                   # 이어 대입 — 안쪽이 먼저
            self.plain = True
            return ["N memory p = N(1, 2);", "%s = %s = %s;" % (r.choice(("y", "p.n")), r.choice(("p.k", "t", "m[%s]" % self.expr(1))), self.expr(2)), "x = y * 10000 + p.n * 100 + p.k;"]
        if k < .62:
            return ["(y, t) = (%s, %s);" % (self.expr(2), self.expr(2))]
        if k < .69:
            return ["(m[%s], y) = (%s, %s);" % (self.expr(1), self.expr(1), self.expr(1))]
        if k < .76:
            return ["m[%s]++;" % self.expr(2)]
        if k < .82:
            return ["delete mm[%s][%s];" % (self.expr(1), self.expr(1))]
        if k < .88:
            return ["ml[%s].push(%s);" % (self.expr(1), self.expr(2))]
        if k < .94:
            return ["if (%s) {" % self.cond(2), "    y = %s;" % self.expr(1), "} else {", "    y = %s;" % self.expr(1), "}"]
        self.calls += 1
        return ["uint256[] memory q = new uint256[](3);", "q[%s] = %s;" % (r.choice(("e(0)", "e(1)", "e(2)", "inc() - t", "dec() - t + 1")), self.expr(2)), "y = q[0] * 10000 + q[1] * 100 + q[2];"]


def cases():
    r = random.Random(SEED)
    out = []
    while len(out) < N:
        body = [ln for _ in range(r.randint(1, 2)) for ln in Gen(r).stmt()]
        if sum("memory q" in ln for ln in body) < 2 and sum("memory p" in ln for ln in body) < 2:
            out.append(body)
    return out


def source(name, body):
    return SRC % (name, "\n".join("        " + b for b in body))


def forge(d):
    cs = cases()
    os.makedirs(os.path.join(d, "test"), exist_ok=True)
    lib, _ = source("X", []).split("contract X {")
    out = ["// SPDX-License-Identifier: MIT", "pragma solidity ^0.8.0;", lib]
    out += ["contract " + source("K%d" % i, b).split("contract ", 1)[1] + "    function get() external view returns (uint256, uint256, uint256) {\n        return (x, t, log);\n    }\n}" for i, b in enumerate(cs)]
    out.append("interface IK {\n    function f() external;\n    function get() external view returns (uint256, uint256, uint256);\n}\ncontract T {\n    event OK(uint256 i, uint256 x, uint256 t, uint256 log);\n    event REVERT(uint256 i);\n"
               "    function go(uint256 i, address k) internal {\n        (bool ok, ) = k.call(abi.encodeWithSignature(\"f()\"));\n        if (ok) {\n            (uint256 a, uint256 b, uint256 c) = IK(k).get();\n            emit OK(i, a, b, c);\n        } else {\n            emit REVERT(i);\n        }\n    }")
    for a in range(0, len(cs), 30):
        out.append("    function test_%d() public {\n%s\n    }" % (a // 30, "\n".join("        go(%d, address(new K%d()));" % (i, i) for i in range(a, min(a + 30, len(cs))))))
    pathlib.Path(d, "test", "Random.t.sol").write_text("\n".join(out) + "\n}\n", encoding="utf-8", newline="\n")


def save(log):
    evm = {}
    for m in re.finditer(r"emit (OK\(i: (\d+), x: (\d+)(?: \[[^\]]*\])?, t: (\d+)(?: \[[^\]]*\])?, log: (\d+)|REVERT\(i: (\d+))", open(log, encoding="utf-8", errors="replace").read()):
        evm[int(m.group(2) or m.group(6))] = [m.group(3), m.group(4), m.group(5)] if m.group(2) else None
    assert sorted(evm) == list(range(N)), "빠진 경우 %s" % sorted(set(range(N)) - set(evm))
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps({"seed": SEED, "cases": ["\n".join(b) for b in cases()], "evm": [evm[i] for i in range(N)]}, indent=0), encoding="utf-8", newline="\n")
    print("저장", N, "정상", sum(v is not None for v in evm.values()))


from test_call_once import bad_values                                       # noqa: E402


def main():
    if "--forge" in sys.argv:
        return forge(sys.argv[sys.argv.index("--forge") + 1])
    if "--save" in sys.argv:
        return save(sys.argv[sys.argv.index("--save") + 1])
    d, cs, bad, exact, sharps = json.loads(DATA.read_text(encoding="utf-8")), cases(), 0, 0, 0
    assert d["seed"] == SEED and d["cases"] == ["\n".join(b) for b in cs], "저장된 EVM 값이 다른 문장의 것이다"
    import engine_api
    from Dependencies.main import slice_solidity
    for i, (b, want) in enumerate(zip(cs, d["evm"])):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                s = engine_api.EngineSession()
                s.analyze(slice_solidity(source("C", b) + "}"), contract="C", func="f")
                ev = s.evaluate({}, contract="C", func="f")
            if bad_values(s._ca):
                raise RuntimeError("값 자리에 참조 객체: %s" % bad_values(s._ca))
            st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
            got = [st.get("x"), st.get("t"), st.get("log")]
        except Exception as e:                        # noqa: BLE001
            got = ["%s: %s" % (type(e).__name__, str(e)[:160])] * 3
        if want is None:                              # EVM 이 되돌렸다 — 엔진이 정상 값을 정확하게 내면 되돌림을 놓친 것일 수 있다(모름이 섞이면 판단하지 않는다)
            continue
        def within(g, v):
            m = re.fullmatch(r"\[(\d+),(\d+)\]", g or "")
            return bool(m) and int(m[1]) <= int(v) <= int(m[2])
        one = [g == "[{0},{0}]".format(v) for g, v in zip(got, want)]
        text = "\n".join(b)
        sharp = not any(w in text for w in ("mm[", "m[", "addmod", "nk(")) and "x =" in text      # 정확할 수 있는 문장
        ok = all(within(g, v) for g, v in zip(got, want)) and (not sharp or all(one))
        exact += all(one)
        sharps += sharp
        if not ok:
            bad += 1
            print("FAIL %d got x=%s t=%s log=%s, EVM %s\n     %s" % (i, *got, want, "\n     ".join(b)))
    n = sum(v is not None for v in d["evm"])
    print("정상 종료 %d, 셋 다 정확 %d, 정확해야 하는 문장 %d" % (n, exact, sharps))
    print("ALL PASSED %d" % n if not bad else "FAILED %d / %d" % (bad, n))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
