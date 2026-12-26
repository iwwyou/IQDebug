# -*- coding: utf-8 -*-
"""(B-2026-12-15-364, VERIFY_B §19) ext_expr.evaluate 의 시프트 수·지수 경계 시험 — 순수 python(엔진·solc·생성기 실행·anvil·forge 없음).
usage: .venv/Scripts/python.exe temp/test_shift_bounds.py — 본 폴더 evaluation/Dataset 의 생성기 판. (B-2026-12-15-400 에서 runlogs 로부터 temp/ 로 옮김 — 본 폴더 판만 시험한다. 옛 new|old 인자와 before/ 견줌은 runlogs 의 원본에 남는다.)
보는 것: 생성기 evaluate 와 하네스 case_v2.expr_eval 이 같은 값(둘 다 되돌림 포함)이고, 큰 정수를 만들지 않는다(꼴마다 걸린 시간 < 0.5 초,
tracemalloc 최대 < 1 MB). old 판에서는 r = 2^40 꼴처럼 큰 정수를 실제로 만드는 꼴을 돌리지 않는다(공유 컴퓨터 메모리 — 2^40 비트 = 128 GiB).
화면에는 ok/FAIL 과 합만."""
import importlib.util, os, sys, time, tracemalloc
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))                                 # 저장소 뿌리(IQDebug)
NEW = True
SRC = os.path.join(ROOT, "evaluation", "Dataset")
HARNESS = os.path.join(ROOT, "evaluation", "baselines", "harness")
sys.path[:0] = [ROOT, SRC, HARNESS]


def load(name, fp):
    spec = importlib.util.spec_from_file_location(name, fp)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


EX = load("ext_expr_t", os.path.join(SRC, "ext_expr.py"))
V = load("case_v2_t", os.path.join(HARNESS, "case_v2.py"))
ok = []


def check(name, cond):
    ok.append(bool(cond))
    print("ok  " if cond else "FAIL", name)


def gen(e, env):
    tracemalloc.start()
    t0 = time.perf_counter()
    try:
        v = EX.evaluate(e, lambda k: env[k])
        v = None if v is None else int(v)
    except EX.Unresolved as u:
        v = "Unresolved:%s" % u
    except Exception as x:                                   # noqa: BLE001 — 예전 판의 OverflowError 등
        v = "%s" % type(x).__name__
    dt = time.perf_counter() - t0
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return v, dt, peak


def harness(e, env, types_):
    case = {"addresses": {}, "params": [{"name": k, "type": types_[k], "value": v} for k, v in env.items()]}
    try:
        return int(V.expr_eval(e, case, None, None)[0])
    except V.NoRow:
        return None


def case(name, op, lt, rt, l, r, unchecked=False, big=False):
    if big and not NEW:
        print("skip", name, "(old 판: 큰 정수를 실제로 만드는 꼴이라 돌리지 않음)")
        return
    e = {"op": op, "l": {"slot": "x"}, "r": {"slot": "s"}, "type": lt, "unchecked": unchecked}
    env, types_ = {"x": l, "s": r}, {"x": lt, "s": rt}
    g, dt, peak = gen(e, env)
    h = harness(e, env, types_)
    check("%s: 생성기 %r = 하네스 %r, %.3f 초, 최대 %d 바이트" % (name, g, h, dt, peak), g == h and dt < 0.5 and peak < 1_000_000)


U256 = "uint256"
for n_t, n in (("uint8", 8), ("int16", 16), (U256, 256)):
    for l in ((5, 255) if n_t == "uint8" else (-3, 7) if n_t == "int16" else (1, 2 ** 255)):
        case("%s %d << %d(= 비트 수)" % (n_t, l, n), "<<", n_t, U256, l, n)
        case("%s %d >> %d(= 비트 수)" % (n_t, l, n), ">>", n_t, U256, l, n)
        case("%s %d << 2^255" % (n_t, l), "<<", n_t, U256, l, 2 ** 255)
        case("%s %d >> 2^255" % (n_t, l), ">>", n_t, U256, l, 2 ** 255)
        case("%s %d << 2^200" % (n_t, l), "<<", n_t, U256, l, 2 ** 200)
        case("%s %d << 2^40" % (n_t, l), "<<", n_t, U256, l, 2 ** 40, big=True)
        case("%s %d >> 2^40" % (n_t, l), ">>", n_t, U256, l, 2 ** 40, big=True)
        case("%s %d << %d(= 비트 수 - 1)" % (n_t, l, n - 1), "<<", n_t, U256, l, n - 1)
        case("%s %d >> %d(= 비트 수 - 1)" % (n_t, l, n - 1), ">>", n_t, U256, l, n - 1)
# 같은 뿌리: ** 의 지수 크기
case("uint256 3 ** 2^200 checked = 넘침", "**", U256, U256, 3, 2 ** 200, big=True)
case("uint256 3 ** 2^200 unchecked = 법 2^256", "**", U256, U256, 3, 2 ** 200, unchecked=True, big=True)
case("uint256 2 ** 300 checked = 넘침", "**", U256, U256, 2, 300)
case("uint256 2 ** 255 checked", "**", U256, U256, 2, 255)
case("uint256 1 ** 2^255 checked = 1", "**", U256, U256, 1, 2 ** 255, big=True)
case("int256 -1 ** (2^255 + 1) checked = -1", "**", "int256", U256, -1, 2 ** 255 + 1, big=True)
case("uint8 0 ** 0 = 1", "**", "uint8", U256, 0, 0)
case("int8 -2 ** 7 checked = -128", "**", "int8", U256, -2, 7)
case("int8 -2 ** 8 unchecked = 0", "**", "int8", U256, -2, 8, unchecked=True)
case("uint8 3 ** 5000 unchecked(예전 pow_big)", "**", "uint8", U256, 3, 5000, unchecked=True)
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
