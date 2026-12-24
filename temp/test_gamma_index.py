# -*- coding: utf-8 -*-
"""(2026-12-24, v23 결함 P4 — 검증 53 절, LOG_impl 이어서 86) Γ 의 뿌리별 색인(StartNames.RootDict)과 뿌리 ★ 약한 쓰기의 멱등 건너뛰기.
  A. 색인 일관: CHECK_INDEX 를 켜고 무작위 연산열(쓰기·약한 쓰기·뿌리 ★·havoc·havoc_root·resize·지역 지우기·읽기·합치기·넓히기·복사·
     RootDict 의 pop·update·setdefault·del)을 돌린다 — 항목이 바뀔 때마다 색인을 항목에서 다시 만들어 대조한다(어긋나면 AssertionError).
  B. 결과 같음(`old <앞 판 StartNames.py>` 를 주면): 같은 씨앗의 연산열을 앞 판(색인·건너뛰기 없음)과 새 판에 똑같이 돌려 연산마다 Γ
     (vals·weak·ptr·깃발)와 읽기 값이 같은지 본다 — 같은 뿌리만 도는 것과 멱등 건너뛰기가 결과를 바꾸지 않음.
  C. 멱등 건너뛰기가 실제로 일어난다(뿌리 ★ 를 두 번 쓰면 둘째는 건너뜀 — 걸음 수 셈으로).
실행: `python temp/test_gamma_index.py [old <StartNames.py>]` — 몇 초."""
import importlib.util, os, random, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from Analyzer import StartNames as SN

FAILS = []


def check(name, ok, detail=""):
    print(("  ok  " if ok else "  FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


ROOTS = ["s", "m", "\x03a:x", "\x03b:y"]
MEMBERS = ["f", "g"]
KEYS = ["1", "2", "k", None]          # None = ANY
TEXTS = ["s", "m[1]", "a", "b", "c", "d", "e", "f1", "g1", "h", "i", "j"]


def rand_path(rnd):
    p = [rnd.choice(ROOTS)]
    for _ in range(rnd.randint(0, 2)):
        if rnd.random() < 0.5:
            p.append(("m", rnd.choice(MEMBERS)))
        else:
            p.append(("k", rnd.choice(KEYS)))
    return tuple(p)


def rand_val(rnd):
    x = rnd.random()
    if x < 0.05:
        return "TOP"
    if x < 0.3:
        return ("★",)
    return tuple(sorted(rnd.sample(TEXTS, rnd.randint(1, 6))))


def ops(seed, n):
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        kind = rnd.choice(["write", "weak", "weak_root_star", "weak_root_star", "havoc", "havoc_root", "resize", "drop", "read",
                           "join", "widen", "copy"])
        out.append((kind, rand_path(rnd), rand_val(rnd), rnd.choice(ROOTS)))
    return out


def conv(M, path, val):
    p = tuple([path[0]] + [(a, M.ANY if (a == "k" and x is None) else x) for a, x in path[1:]])
    v = M.TOP if val == "TOP" else frozenset(val)
    return p, v


def canon(M, g):
    def fz(v):
        return ("\x00TOP",) if v is M.TOP else tuple(sorted(v))

    def pk(p):
        return tuple([p[0]] + [(a, "ANY" if x is M.ANY else x) for a, x in p[1:]])
    return (sorted((pk(k), fz(v)) for k, v in dict.items(g.vals)),
            sorted((r, sorted((pk(p), fz(v)) for p, v in s)) for r, s in g.weak.items()),
            g.all_state_top, sorted((k, fz(v)) for k, v in g.ptr.items()))


def run(M, seq, counter=None):
    g = M.Gamma()
    other = M.Gamma()
    trace = []
    for kind, path, val, root in seq:
        p, v = conv(M, path, val)
        res = None
        if kind == "write":
            g.write(p, v)
        elif kind == "weak":
            g.weak_write(p, v)
        elif kind == "weak_root_star":
            g.weak_write((root,), frozenset({M.STAR}))
        elif kind == "havoc":
            g.havoc(p)
        elif kind == "havoc_root":
            g.havoc_root(root)
        elif kind == "resize":
            g.resize(p, v)
        elif kind == "drop":
            g.drop_local(root)
        elif kind == "read":
            r = g.read(p)
            res = "T" if r is M.TOP else tuple(sorted(r))
        elif kind == "join":
            other.write(p, v)
            g = M.Gamma.join(g, other)
        elif kind == "widen":
            h = g.copy()
            h.write(p, v)
            g = M.Gamma.widen(g, h)
        elif kind == "copy":
            g = g.copy()
            g.ptr["&" + root] = frozenset({ROOTS[0]})
        trace.append((kind, canon(M, g), res))
    return trace


def main():
    a = sys.argv[1:]
    print("[A] 색인 일관(CHECK_INDEX 켬) — 무작위 연산열 40 개 × 200 연산")
    SN.CHECK_INDEX = True
    err = None
    try:
        for seed in range(40):
            run(SN, ops(seed, 200))
        d = SN.RootDict({("s",): frozenset({"s"}), ("m", ("k", "1")): frozenset({"a"})})
        d[("m", ("k", "2"))] = frozenset({"b"})
        d.pop(("m", ("k", "1")))
        d.setdefault(("x",), frozenset({"c"}))
        d.update({("y", ("m", "f")): frozenset({"e"})})
        del d[("s",)]
        d.popitem()
        e = d.copy()
        e[("m", ("k", "3"))] = frozenset({"z"})
        import copy as _copy, pickle as _pickle
        f = _copy.deepcopy(e)
        f2 = _pickle.loads(_pickle.dumps(e))
        ok_extra = set(d.keys_of("m")) == {("m", ("k", "2"))} and ("m", ("k", "3")) in f.keys_of("m") and dict(f2) == dict(e)
    except AssertionError as x:
        err, ok_extra = str(x), False
    finally:
        SN.CHECK_INDEX = False
    check("A: 색인이 항목과 늘 같다(연산 8,000 + RootDict 메서드·복사·deepcopy·pickle)", err is None and ok_extra, err)

    print("[C] 멱등 건너뛰기가 일어난다")
    cnt = [0]
    o_ext = SN._ext

    def ext_count(v, sub):
        cnt[0] += 1
        return o_ext(v, sub)
    SN._ext = ext_count
    try:
        g = SN.Gamma()
        g.write(("m", ("k", "1"), ("m", "f")), frozenset({"a"}))
        g.weak_write(("m",), frozenset({SN.STAR}))
        c1 = cnt[0]
        before = canon(SN, g)
        g.weak_write(("m",), frozenset({SN.STAR}))
        c2 = cnt[0]
        check("C: 같은 뿌리 ★ 를 두 번 쓰면 둘째는 건너뛴다(아래 자리 값 계산 없음)·Γ 그대로", c1 >= 1 and c2 == c1 and canon(SN, g) == before,
              (c1, c2))
    finally:
        SN._ext = o_ext

    if len(a) >= 2 and a[0] == "old":
        print("[B] 앞 판(%s)과 결과 같음 — 연산마다 Γ·읽기" % os.path.basename(a[1]))
        spec = importlib.util.spec_from_file_location("StartNames_old", a[1])
        OLD = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(OLD)
        bad = None
        for seed in range(40):
            seq = ops(1000 + seed, 200)
            t_new, t_old = run(SN, seq), run(OLD, seq)
            for i, (x, y) in enumerate(zip(t_new, t_old)):
                if x != y:
                    bad = (seed, i, x[0])
                    break
            if bad:
                break
        check("B: 연산열 40 × 200 에서 새 판 = 앞 판", bad is None, bad)
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
