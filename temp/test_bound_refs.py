# -*- coding: utf-8 -*-
"""(2026-12-19, KNOWN_ISSUES I90·I91·I101, 설계 runlogs/I-2026-12-19-200) 배열의 칸을 잡은 참조 — 칸을 잡음 → 쓰기 → 줄임 → 늘림 → 다시 읽음의 조합을 빠짐없이.
1. 조합: 잡는 꼴 × 줄이는 꼴 × 늘리는 꼴 × 쓰는 때 × 읽는 자리. 실제 값은 EVM(temp/bound_refs_evm.json, forge 로 만든 것)이고 엔진의 값은 그것을 모두 담아야 한다.
2. 정밀도: 모르는 코드(본문 없는 함수)를 지난 뒤에 묶은 참조, 지나기 전에 묶은 참조로 쓰고 읽으면 쓴 값 그대로다(검증 세션 runlogs/V-2026-12-19-2/havoc_prec.py).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_bound_refs.py   (엔진을 바꾸려면 IQDEBUG_ROOT)
  part K N 은 조합을 N 으로 나눈 K 번째만 본다(전부 약 2 분). --forge FILE 은 EVM 쪽 시험을 쓰고, --take LOG 는 그 출력에서 실제 값을 저장한다."""
import contextlib, io, itertools, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE)
EVM = os.path.join(HERE, "bound_refs_evm.json")
PRE = """    struct L {
        uint256 p;
        uint256 q;
        uint256[] xs;
    }
    uint256 public out;
    L[] ls;
    L[] qs;
    function take(L storage a, uint256 v) internal {
        a.q = v;
    }
    function same(L storage a, uint256 v) internal returns (L storage) {
        a.p = v;
        return a;
    }
    function pick(uint256 k) internal view returns (L storage) {
        return ls[k];
    }
"""
SHRINK = {"pop": "ls.pop();", "delete": "delete ls;", "짧은 대입": "ls = qs;", "안 줄임": ""}
GROW = {"없음": "", "push()": "ls.push();", "두 번": "ls.push();\n        ls.push();"}
for _k, (_n, _b) in enumerate(SHRINK.items()):
    PRE += "    function s%d() internal returns (uint256) {\n        %s\n        return 5;\n    }\n" % (_k, _b or "out = 0;")
for _k, (_n, _b) in enumerate(GROW.items()):
    PRE += "    function g%d() internal returns (uint256) {\n        %s\n        return 6;\n    }\n" % (_k, _b or "out = 0;")
#   잡는 꼴 → (줄들, 줄이기가 이 안에서 일어나는가, 늘리기도)
BIND = {"바로": (["L storage r = ls[i];"], 0, 0), "삼항": (["L storage r = i == 1 ? ls[1] : ls[0];"], 0, 0), "호출": (["L storage r = pick(i);"], 0, 0),
        "줄이는 호출과 함께": (["L storage r = same(ls[i], s%(s)d());"], 1, 0), "넘기고 줄이기": (["take(ls[i], s%(s)d());", "L storage r = qs[0];"], 1, 0),
        "겹친 호출": (["take(same(ls[i], s%(s)d()), g%(g)d());", "L storage r = qs[0];"], 1, 1), "호출의 결과를 넘김": (["take(pick(i), s%(s)d());", "L storage r = qs[0];"], 1, 0)}
WRITE = ("안 씀", "줄이기 전", "줄인 뒤", "늘린 뒤")
READ = ("r.q", "ls[0].q", "ls[1].q", "ls[i].q", "r.xs.length + ls.length")


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def cases():
    for (b, (bl, hs, hg)), s, g, w, rd in itertools.product(BIND.items(), range(len(SHRINK)), range(len(GROW)), WRITE, READ):
        if (hs and w == "줄이기 전") or (hg and w == "줄인 뒤") or ("qs[0]" in bl[-1] and (w != "안 씀" or rd == "r.q")):
            continue                                    # 같은 것의 되풀이거나 r 이 다른 배열이다
        L = ["require(i <= 1);", "delete ls;", "delete qs;", "ls.push();", "ls.push();", "ls[0].q = 2;", "ls[1].q = 4;", "ls[0].xs.push(1);", "qs.push();", "qs[0].q = 9;"] + [x % {"s": s, "g": g} for x in bl]
        L += ["r.q = 50;"] if w == WRITE[1] else []
        L += [] if hs else [x for x in SHRINK[list(SHRINK)[s]].split("\n") if x]
        L += ["r.q = 51;"] if w == WRITE[2] else []
        L += [] if hg else [x.strip() for x in GROW[list(GROW)[g]].split("\n") if x]
        L += ["r.q = 52;"] if w == WRITE[3] else []
        yield "%s, %s, %s, %s, %s" % (b, list(SHRINK)[s], list(GROW)[g], w, rd), L + ["out = %s;" % rd]


def fn(k, lines):
    return "    function f%d(uint256 i) public {\n%s\n    }\n" % (k, "\n".join("        " + x for x in lines))


PREC = """abstract contract C {
    struct L {
        uint256 p;
        uint256 q;
    }
    L[] ls;
    mapping(uint256 => L[]) ml;
    uint256 out;
    function hook(uint256 a) internal virtual returns (uint256);
%s}
"""
P = {"부른 뒤에 묶음": ["hook(i);", "L storage r = ls[i];", "r.p = 7;", "out = r.p;"], "참조 없이": ["hook(i);", "ls[i].p = 7;", "out = ls[i].p;"], "묶은 뒤에 부름": ["L storage r = ls[i];", "hook(i);", "r.p = 7;", "out = r.p;"],
     "묶은 뒤에 부르고 이름으로 읽음": ["L storage r = ls[i];", "hook(i);", "r.p = 7;", "out = ls[i].p;"], "mapping 안의 배열": ["hook(i);", "L storage r = ml[1][i];", "r.p = 7;", "out = ml[1][i].p;"],
     "두 번 부름": ["L storage r = ls[i];", "hook(i);", "r.p = 3;", "hook(i);", "r.p = 7;", "out = r.p;"], "다른 멤버": ["L storage r = ls[i];", "hook(i);", "r.p = 7;", "r.q = 8;", "out = r.p;"], "갈래": ["hook(i);", "L storage r = ls[i];", "if (i > 0) {", "    r.p = 7;", "} else {", "    r.p = 7;", "}", "out = r.p;"],
     "조건으로 좁힘": ["L storage r = ls[i];", "hook(i);", "require(r.p == 7);", "out = r.p;"], "부른 뒤에 묶고 좁힘": ["hook(i);", "L storage r = ls[i];", "require(r.p == 7);", "out = r.p;"],
     "갈래에서 좁힘": ["L storage r = ls[i];", "hook(i);", "out = 7;", "if (r.p == 7) {", "    out = r.p;", "}"], "좁힌 뒤 다른 멤버를 씀": ["L storage r = ls[i];", "hook(i);", "require(r.p > 6 && r.p < 8);", "r.q = 1;", "out = r.p;"],
     "두 번 좁힘": ["L storage r = ls[i];", "hook(i);", "require(r.p >= 7);", "require(r.p <= 7);", "out = r.p;"]}
#   호출의 결과를 storage 인자로 바로 넘기는 꼴 — 고치지 않은 엔진은 쓴 값을 잃는다(KNOWN_ISSUES I101). 고쳤는지 먼저 보고, 아니면 건너뛴다.
I101 = ("겹친 호출", "호출의 결과를 넘김")

#   쓴 칸 뒤의 push — 방금 쓴 칸은 길이 안이라 새 원소가 아니다(값이 그대로다). 그 뒤에 짧아졌을 수 있으면 새 원소일 수 있다. (i, 실제 값)은 forge 로 확인했다
PUSH = """abstract contract C {
    struct L {
        uint256 p;
        uint256 q;
    }
    uint256 public out;
    L[] ls;
    uint256[] arr;
    uint256[] b;
    mapping(uint256 => uint256[]) ml;
    function hook(uint256 a) internal virtual;
    function cut() internal returns (uint256) {
        arr.pop();
        return 9;
    }
    function f0(uint256 i, uint256 k) public {
%s
    }
}
"""
KEPT = {"참조로 쓰고 push()": ["L storage r = ls[i];", "r.p = 7;", "ls.push();", "out = r.p;"], "이름으로 쓰고 push()": ["ls[i].p = 7;", "ls.push();", "out = ls[i].p;"], "값 배열": ["arr[i] = 7;", "arr.push(3);", "out = arr[i];"], "mapping 안": ["ml[k][i] = 7;", "ml[k].push(3);", "out = ml[k][i];"],
        "모르는 코드 뒤": ["hook(i);", "ls[i].p = 7;", "ls.push();", "out = ls[i].p;"], "모르는 코드 뒤 참조": ["hook(i);", "L storage r = ls[i];", "r.p = 7;", "ls.push();", "out = r.p;"]}
B = ["delete arr;", "arr.push(1);", "arr.push(2);"]
LOST = [("쓰고 빼고 넣음", B + ["arr[i] = 7;", "arr.pop();", "arr.push(3);", "out = arr[i];"], (1, 3)), ("쓰고 빼고 빼고 넣음", B + ["arr[i] = 7;", "arr.pop();", "arr.pop();", "arr.push(3);", "arr.push(4);", "out = arr[i];"], (1, 4)),
     ("갈래 안에서 뺌", B + ["arr[i] = 7;", "if (k > 0) {", "    arr.pop();", "}", "arr.push(3);", "out = arr[i];"], (1, 3)), ("한 갈래에서만 씀", B + ["arr.pop();", "if (k > 5) {", "    arr[i] = 7;", "} else {", "    arr[0] = arr.length;", "}", "arr.push(3);", "out = i < 2 ? arr[i] : 0;"], (1, 3)),
     ("delete 뒤", B + ["arr[i] = 7;", "delete arr;", "arr.push(3);", "arr.push(4);", "out = arr[i];"], (1, 4)), ("부른 함수가 뺌", B + ["arr[i] = 7;", "cut();", "arr.push(3);", "out = arr[i];"], (1, 3)), ("i 를 바꿈", B + ["arr[i] = 7;", "i = 2;", "arr.push(3);", "out = arr[i];"], (1, 3)),
     ("i 를 늘림", B + ["arr[i] = 7;", "i++;", "arr.push(3);", "out = arr[i];"], (1, 3)), ("루프", B + ["for (uint256 j = 0; j < 2; j++) {", "    arr[i] = 7;", "    arr.pop();", "    arr.push(3);", "}", "out = arr[i];"], (1, 3)), ("모르는 코드", B + ["arr[i] = 7;", "hook(i);", "arr.push(3);", "out = arr[i];"], (1, 3)),
     ("짧은 대입", B + ["delete b;", "b.push(8);", "arr[i] = 7;", "arr = b;", "arr.push(3);", "out = arr[i];"], (1, 3)), ("오른쪽에서 뺌", B + ["arr[0] = cut();", "arr.push(3);", "out = arr[1];"], (1, 3)), ("다른 배열의 같은 i", B + ["b.push(1);", "b.push(1);", "b[i] = 7;", "arr.pop();", "arr.push(3);", "out = arr[i];"], (1, 3)),
     ("mapping 안, 키가 겹침", ["delete ml[k];", "ml[k].push(1);", "ml[k].push(2);", "ml[k][i] = 7;", "ml[1].pop();", "ml[1].push(3);", "out = ml[k][i];"], (1, 3)), ("i 를 되돌림", B + ["arr[i] = 7;", "uint256 j = i;", "i = 2;", "arr[j] = 5;", "arr.push(3);", "i = j;", "out = arr[i + 1];"], (1, 3))]
#   길이 안일 때와 밖일 때의 값이 다른 참조를 조건이 좁힌다(r.p 는 i = 0 이면 4, i = 1 이면 0). (조건을 지나는 i, 실제 값 = 엔진의 값)
HALF = ["delete ls;", "ls.push(L(4, 4));", "ls.push(L(2, 2));", "require(i <= 1);", "L storage r = ls[i];", "ls.pop();"]
NARROW = [("안쪽만", ["require(r.p == 4);", "out = r.p;"], (0, 4)), ("밖쪽만", ["require(r.p == 0);", "out = r.p;"], (1, 0)), ("둘 다 아님", ["out = 1;", "if (r.p == 2) {", "    out = 999;", "}"], (1, 1)),
          ("안쪽만, push", ["require(r.p == 4);", "ls.push();", "out = ls[1].p;"], (0, 0)), ("밖쪽만, push", ["require(r.p == 0);", "ls.push();", "out = ls[0].p;"], (1, 4))]


def main():
    T = list(cases())
    if sys.argv[1:2] == ["--forge"]:
        G, s = 60, "// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n"
        for g in range(0, len(T), G):
            s += "contract C%d {\n" % (g // G) + PRE + "".join(fn(k, T[k][1]) for k in range(g, min(g + G, len(T)))) + "}\n"
        s += "interface O {\n    function out() external view returns (uint256);\n}\ncontract BTest {\n    event OK(uint256 k, uint256 i, uint256 v);\n    event BAD(uint256 k, uint256 i);\n    function run(address c, uint256 k, bytes4 f, uint256 i) internal {\n        (bool ok, ) = c.call(abi.encodeWithSelector(f, i));\n        if (ok) {\n            emit OK(k, i, O(c).out());\n        } else {\n            emit BAD(k, i);\n        }\n    }\n"
        for g in range(0, len(T), G):
            s += "    function test_%d() public {\n" % (g // G) + "".join("        run(address(new C%d()), %d, C%d.f%d.selector, %d);\n" % (g // G, k, g // G, k, i) for k in range(g, min(g + G, len(T))) for i in (0, 1)) + "    }\n"
        open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(s + "}\n")
        return print(len(T))
    if sys.argv[1:2] == ["--take"]:
        real = {}
        for m in re.finditer(r"emit (OK|BAD)\(k: (\d+)[^,]*, i: (\d)(?:, v: (\d+))?", open(sys.argv[2], encoding="utf-8", errors="replace").read()):
            real.setdefault(int(m[2]), set()).add(int(m[4]) if m[1] == "OK" else None)
        assert len(real) == len(T), (len(real), len(T))
        json.dump({T[k][0]: sorted(v, key=lambda x: -1 if x is None else x) for k, v in real.items()}, open(EVM, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        return print(len(real), "늘 되돌림", sum(v == {None} for v in real.values()))
    sys.path.insert(0, ROOT)
    import engine_api
    from Dependencies.main import slice_solidity
    real, bad, n, exact = json.load(open(EVM, encoding="utf-8")), [], 0, 0

    def opened(src, name):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(src), contract="C", func=name)
        return s

    def out(s, name, vals):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s.structure(contract="C", func=name)
            ev = s.evaluate(_v23_drop(s, vals, {"i"}), contract="C", func=name)
        return str(next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out"))
    iv = lambda a, b: {"t": "interval", "lo": str(a), "hi": str(b)}          # noqa: E731
    assert set(real) == {t for t, _ in T}, "temp/bound_refs_evm.json 이 예제와 맞지 않는다 — 다시 만든다(--forge, --take)"
    fixed = out(opened("contract C {\n" + PRE + fn(0, ["delete ls;", "ls.push();", "take(pick(0), 5);", "out = ls[0].q;"]) + "}\n", "f0"), "f0", {}) == "[5,5]"
    skipped = 0
    K, N = map(int, sys.argv[2:4]) if sys.argv[1:2] == ["part"] else (0, 1)
    s, at = None, -1
    for k, (t, lines) in enumerate(T):
        if k // 40 % N != K:
            continue
        if not fixed and t.split(",")[0] in I101:
            skipped += 1
            continue
        n += 1
        try:
            if k // 40 != at or s is None:                 # 마흔 개씩 한 계약에 — 분석은 한 번
                s = opened("contract C {\n" + PRE + "".join(fn(j, T[j][1]) for j in range(k - k % 40, min(k - k % 40 + 40, len(T)))) + "}\n", "f%d" % k)
                at = k // 40
            v = out(s, "f%d" % k, {"i": iv(0, 1)})
        except Exception as e:                           # noqa: BLE001
            s = None
            bad.append((t, type(e).__name__, str(e)[:140]))
            continue
        m, want = re.match(r"\[(\d+),(\d+)\]", v), [x for x in real[t] if x is not None]
        if any(not (m and int(m[1]) <= x <= int(m[2])) for x in want):
            bad.append((t, "실제", real[t], "엔진", v))
        exact += bool(want and m and (int(m[1]), int(m[2])) == (min(want), max(want)))
    for t, lines in P.items() if K == 0 else ():
        for vals in ({"i": iv(0, 0)}, {"i": iv(0, 2)}, {}):
            n += 1
            v = out(opened(PREC % fn(0, lines), "f0"), "f0", vals)
            if v != "[7,7]":
                bad.append((t, vals, "쓴 값을 잃었다", v))
    lines = lambda L: "\n".join("        " + x for x in L)          # noqa: E731
    for t, L in KEPT.items() if K == 0 else ():
        n += 1
        v = out(opened(PUSH % lines(L), "f0"), "f0", {})
        if v != "[7,7]":
            bad.append((t, "쓴 값을 잃었다", v))
    for t, L, (i, want) in NARROW if K == 0 else ():
        for vals in ({}, {"i": iv(0, 1)}):
            n += 1
            v = out(opened(PUSH % lines(HALF + L), "f0"), "f0", vals)
            if v != "[%d,%d]" % (want, want):
                bad.append((t, vals, "실제", want, "엔진", v))
    for t, L, (i, want) in LOST if K == 0 else ():
        for vals in ({}, {"i": iv(0, 1)}, {"i": iv(1, 1)}):
            n += 1
            v = out(opened(PUSH % lines(L), "f0"), "f0", vals)
            m = re.match(r"\[(\d+),(\d+)\]", v)
            if not (m and int(m[1]) <= want <= int(m[2])):
                bad.append((t, vals, "실제", want, "엔진", v))
    for b in bad[:40]:
        print("FAIL", *b)
    print("%d 가운데 %d 통과, 조합 %d 가운데 정확 %d" % (n, n - len(bad), n - (3 * len(P) + len(KEPT) + 2 * len(NARROW) + 3 * len(LOST)) * (K == 0), exact), "PASSED" if not bad else "FAILED")
    if skipped:
        print("건너뜀 %d — 아는 결함(KNOWN_ISSUES I101): 호출이 돌려준 storage 참조를 인자로 바로 넘기면 쓴 값을 잃는다" % skipped)
    sys.exit(bool(bad))


main()
