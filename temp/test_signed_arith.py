"""부호 있는 나눗셈, 단항 -, 거듭제곱 (KNOWN_ISSUES I89, 2026-12-19).
1. 예제 20: 기대값은 forge 실측(solc 0.8.38, evaluation/reviews/runlogs/V-2026-12-19-1/forge_signed). 엔진의 값이 실제 값을 모두 담고, 정확하다고 적은 것은 그 범위와 같아야 한다.
2. 폭 4 비트에서 모든 구간 쌍: 세 연산이 실제 값을 모두 담고 타입 밖의 값을 내지 않는다. 값 하나끼리의 나눗셈과 단항 - 는 정확하다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_signed_arith.py   (엔진을 바꾸려면 IQDEBUG_ROOT)
--forge FILE: 실제 값을 뽑을 시험 소스"""
import contextlib, io, os, re, sys
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# 이름, 몸(a = int256 인자), {넣은 a: 실제 값 | None(되돌림)}, 정확한가
T = [
    ('나눗셈 -7/2', 'int256 z = -7;\n        int256 y = 2;\n        out = z / y;',
     {0: -3}, True),
    ('나눗셈 7/-2', 'int256 z = 7;\n        int256 y = -2;\n        out = z / y;',
     {0: -3}, True),
    ('나눗셈 a/2, a 는 -3', 'require(a >= -3 && a <= -3);\n        out = a / 2;',
     {-3: -1}, True),
    ('나눗셈 a/2, a 는 -3..-1', 'require(a >= -3 && a <= -1);\n        out = a / 2;',
     {-3: -1, -2: -1, -1: 0}, True),
    ('나눗셈 a/-2, a 는 1..3', 'require(a >= 1 && a <= 3);\n        out = a / -2;',
     {1: 0, 2: -1, 3: -1}, True),
    ('나눗셈 a /= 2', 'require(a >= -3 && a <= -3);\n        a /= 2;\n        out = a;',
     {-3: -1}, True),
    ('작은 음수가 0 이 되는 갈래', 'require(a >= -1 && a <= -1);\n        if (a / 2 == 0) {\n            out = 1;\n        } else {\n            out = 2;\n        }',
     {-1: 1}, True),
    ('나머지 -7%3', 'require(a >= -7 && a <= -7);\n        out = a % 3;',
     {-7: -1}, False),
    ('오른쪽 시프트 -7>>1', 'require(a >= -7 && a <= -7);\n        out = a >> 1;',
     {-7: -4}, True),
    ('제곱 a**2, a 는 -3..2', 'require(a >= -3 && a <= 2);\n        out = a ** 2;',
     {-3: 9, -1: 1, 0: 0, 1: 1, 2: 4}, True),
    ('세제곱까지 (-2)**n', 'int256 z = -2;\n        require(a >= 1 && a <= 3);\n        out = z ** uint256(a);',
     {1: -2, 2: 4, 3: -8}, False),
    ('unchecked 최솟값 부호', 'int256 z = type(int256).min;\n        unchecked {\n            z = -z;\n        }\n        out = z;',
     {0: -57896044618658097711785492504343953926634992332820282019728792003956564819968}, True),
    ('unchecked 최솟값 / -1', 'int256 z = type(int256).min;\n        unchecked {\n            z = z / -1;\n        }\n        out = z;',
     {0: -57896044618658097711785492504343953926634992332820282019728792003956564819968}, True),
    ('unchecked int8 최솟값 부호', 'int8 z = -128;\n        unchecked {\n            z = -z;\n        }\n        out = z;',
     {0: -128}, True),
    ('unchecked int8 부호, 범위', 'require(a >= -128 && a <= -127);\n        int8 z = int8(a);\n        unchecked {\n            z = -z;\n        }\n        out = z;',
     {-128: -128, -127: 127}, False),
    ('unchecked int8 ++', 'int8 z = 127;\n        unchecked {\n            z++;\n        }\n        out = z;',
     {0: -128}, False),
    ('unchecked uint8 <<', 'uint8 z = 200;\n        z = z << 1;\n        out = int256(uint256(z));',
     {0: 144}, False),
    ('checked 최솟값 부호', 'int256 z = type(int256).min;\n        z = -z;\n        out = 1;',
     {0: None}, True),
    ('checked 최솟값 / -1', 'int256 z = type(int256).min;\n        z = z / -1;\n        out = 1;',
     {0: None}, True),
    ('checked int8 부호, 범위', 'require(a >= -128 && a <= -127);\n        int8 z = int8(a);\n        z = -z;\n        out = z;',
     {-128: None, -127: 127}, True)]
SRC = "contract C {\n    int256 public out;\n" + "".join("    function f%d(int256 a) public {\n        %s\n    }\n" % (i, t[1]) for i, t in enumerate(T)) + "}\n"


def engine(src, func):
    """(출구의 out 의 [최소, 최대] | None(⊥) | "미지원 …")"""
    import engine_api
    from Dependencies.main import slice_solidity
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(src), contract="C", func=func)
            ev = s.evaluate({}, contract="C", func=func)
    except ValueError as e:
        if "미지원" in str(e):
            return "미지원"
        raise
    v = str(next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state["out"])
    return None if v == "⊥" else [int(x) for x in re.fullmatch(r"\[(-?\d+),(-?\d+)\]", v).groups()]


def report(bad, n):
    for b in bad:
        print("FAIL", *b)
    print("%d 가운데 %d 통과" % (n, n - len(bad)), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


def brute():
    """폭 4 비트 전수 — [(무엇, 입력, 실제, 엔진)]"""
    from Domain.Interval import IntegerInterval as S
    W, LO, HI = 4, -8, 7
    div = lambda a, b: None if b == 0 else (abs(a) // abs(b)) * (1 if (a < 0) == (b < 0) else -1)
    power = lambda a, b: a ** b
    IV = [(a, b) for a in range(LO, HI + 1) for b in range(a, HI + 1)]
    bad, n = [], 0
    for name, f, op, ys in (("/", div, S.divide, IV), ("**", power, S.exponentiate, [iv for iv in IV if iv[0] >= 0])):
        for checked in (True, False):
            fit = lambda v: None if v is None or (checked and not LO <= v <= HI) else (v - LO) % 16 + LO
            t = {(a, b): fit(f(a, b)) for a in range(LO, HI + 1) for b in range(0 if name == "**" else LO, HI + 1)}
            for x in IV:
                for y in ys:
                    want = {t[a, b] for a in range(x[0], x[1] + 1) for b in range(y[0], y[1] + 1)} - {None}
                    r = op(S(*x, W), S(*y, W), checked=checked)
                    n += 1
                    got = None if r.is_bottom() else (r.min_value, r.max_value)
                    one = name == "/" and x[0] == x[1] and y[0] == y[1]
                    if (want and (got is None or not got[0] <= min(want) <= max(want) <= got[1])) or (got and not LO <= got[0] <= got[1] <= HI) \
                            or (one and got != ((min(want),) * 2 if want else None)):
                        bad.append(("폭 4", name, "checked" if checked else "unchecked", x, y, "실제", sorted(want), "엔진", got))
    for checked in (True, False):
        for x in IV:
            want = {-a if -a <= HI else LO for a in range(x[0], x[1] + 1) if -a <= HI or not checked}
            r = S(*x, W).negate(checked=checked)
            n += 1
            got = None if r.is_bottom() else (r.min_value, r.max_value)
            if (want and (got is None or not got[0] <= min(want) <= max(want) <= got[1])) or (got and not LO <= got[0] <= got[1] <= HI) \
                    or (x[0] == x[1] and got != ((min(want),) * 2 if want else None)):
                bad.append(("폭 4", "단항 -", checked, x, "실제", sorted(want), "엔진", got))
    return bad, n


def main():
    bad = []
    for i, (name, _b, real, exact) in enumerate(T):
        vs = [v for v in real.values() if v is not None]
        got = engine(SRC, "f%d" % i)
        ok = got is None if not vs else isinstance(got, list) and got[0] <= min(vs) and max(vs) <= got[1] and (not exact or got == [min(vs), max(vs)])
        if not ok:
            bad.append((name, "실제", real, "엔진", got))
    try:
        b, n = brute()
    except TypeError as e:                               # checked 를 받지 않는 예전 엔진
        b, n = [("폭 4", e)], 1
    report(bad + b[:20], len(T) + n)


if "--forge" in sys.argv:
    calls = "".join('        run(%d, abi.encodeWithSignature("f%d(int256)", int256(%d)), %d);\n' % (i, i, a, a) for i, t in enumerate(T) for a in t[2])
    open(sys.argv[-1], "w", encoding="utf-8", newline="\n").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + SRC + """contract SignedTest {
    event OK(uint256 i, int256 a, int256 v);
    event REVERT(uint256 i, int256 a);
    function run(uint256 i, bytes memory d, int256 a) internal {
        C c = new C();
        (bool ok, ) = address(c).call(d);
        if (ok) emit OK(i, a, c.out());
        else emit REVERT(i, a);
    }
    function test_all() public {
""" + calls + "    }\n}\n")
else:
    main()
