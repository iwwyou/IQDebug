# -*- coding: utf-8 -*-
"""이름 있는 반환 변수는 부를 때마다 0 에서 시작한다(2026-12-20, KNOWN_ISSUES I120) — 예전엔 같은 함수를 다시 부르면 앞 호출의 값(앞 호출이 늘 되돌렸으면 ⊥)에서 시작했다.
(1) 반환의 형식 × 쓰는 꼴 × 부르는 자리 × 부르는 길(안쪽, modifier 가 붙음, 라이브러리, super, this) × 범위. 기대값은 forge(`return_reset_evm.json`).
    넓은 답은 **부르는 자리마다 같은 함수를 따로 복제해 부른 것**과 견준다 — 복제는 샐 수 없으므로 답이 같아야 한다(반복문처럼 한 자리를 거듭 지나는 꼴도).
(2) 대상 함수 자신의 반환값: 이름 있는 꼴과 `return 값;` 꼴이 같다(calldata 배열·bytes·string·struct 포함).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_return_reset.py [K N] · 소스 내기 `sol <폴더>` · 실제 값 적기 `real <forge 출력>` · (2)만 `own`"""
import contextlib, io, itertools, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PRE = "    struct P {\n        uint256 x;\n        uint256 y;\n    }\n    enum E {\n        A,\n        B,\n        D\n    }\n    uint256 public out;\n    uint256 public o2;\n    uint256 public o3;\n    P p0;\n    P p1;\n"
#  형식: (반환 선언, 미리 쓰는 문장, v 로 쓰는 문장, 값 하나, 호출 e 를 수로 읽는 식, 받는 문장(튜플일 때))
TY = {"uint256": ("uint256 r", "", "r = v;", "7", "{e}"), "uint8": ("uint8 r", "", "r = uint8(v);", "7", "uint256({e})"), "int256": ("int256 r", "", "r = -int256(v);", "-7", "uint256(-{e})"),
      "bool": ("bool r", "", "r = true;", "true", "({e} ? 1 : 0)"), "address": ("address r", "", "r = address(uint160(v));", "address(1)", "({e} == address(0) ? 1 : 2)"),
      "bytes32": ("bytes32 r", "", "r = keccak256(\"a\");", "bytes32(uint256(1))", "({e} == bytes32(0) ? 1 : 2)"), "enum": ("E r", "", "r = E.D;", "E.B", "uint256({e})"), "string": ("string memory r", "", "r = \"ab\";", "\"abc\"", "bytes({e}).length"),
      "memory struct 의 칸": ("P memory r", "", "r.x = v;", "P(7, 1)", "{e}.x"), "memory struct 통째": ("P memory r", "", "r = P(v, 1);", "P(7, 1)", "{e}.x"), "memory 배열": ("uint256[] memory r", "", "r = new uint256[](v);", "new uint256[](3)", "{e}.length"),
      "정적 memory 배열": ("uint256[2] memory r", "", "r[0] = v;", None, "{e}[0]"), "storage struct": ("P storage r", "r = p0;", "r = p1;", "p0", "{e}.x"), "둘": ("uint256 r, bool k", "", "r = v;\n            k = true;", "(7, false)", None), "섞임": ("uint256 r, bool", "", "r = v;", "(7, true)", None)}
NUM = ("uint256", "uint8", "둘", "섞임")
WR = {"조건부": "{p}if (v > 5) {\n            {s}\n        }", "무조건": "{p}{s}", "쓰지 않음": "{p}uint256 z = v;\n        z;", "더하기": "{p}r += {v};", "읽고 쓰기": "{p}uint256 z = uint256(r);\n        r = {v} + {n}(z);", "일찍 return": "{p}if (v < 6) {\n            return {rr};\n        }\n        {s}",
      "명시적 return 과 본문 끝": "{p}if (v == 9) {\n            return {lit};\n        }\n        if (v > 5) {\n            {s}\n        }", "되돌리는 갈래": "{p}require(v > 5);\n        if (v > 6) {\n            {s}\n        }", "안쪽 반복문": "{p}for (uint256 i = 0; i < 2; i++) {\n            if (v > 5 + i) {\n                {s}\n            }\n        }"}
PL = {"한 번": "out = {X};", "두 문장": "out = {X};\n        o2 = {Y};", "세 번": "out = {X};\n        o2 = {Y};\n        o3 = {X};", "한 식": "out = {X} + {Y};", "겹침": "out = {N};\n        o2 = {Y};", "갈래마다": "if (x % 2 == 0) {\n            out = {X};\n        } else {\n            o2 = {Y};\n        }",
      "갈래마다(반대)": "if (x % 2 == 0) {\n            out = {Y};\n        } else {\n            o2 = {X};\n        }", "다른 함수를 거쳐": "out = via(x);\n        o2 = {Y};\n        o3 = via(y);", "반복문 안": "for (uint256 i = x; i < x + 2; i++) {\n            out = {I};\n        }\n        o2 = {Y};",
      "반복문의 조건": "uint256 i = 0;\n        while (i < 2 && {X} < 1000) {\n            i++;\n        }\n        out = i;\n        o2 = {Y};", "if 의 조건": "if ({X} > 0) {\n            out = 1;\n        } else {\n            out = 2;\n        }\n        o2 = {Y};", "삼항": "out = y > 5 ? {X} : {Y};\n        o2 = {Y};", "modifier 앞": "o2 = {Y};", "modifier 뒤": "o2 = {Y};"}
WAY = {"안쪽": "", "modifier 가 붙음": "", "라이브러리": "L.", "super": "super.", "this": "this."}
R0, R1, R2 = ((9, 10), (1, 2)), ((1, 2), (9, 10)), ((4, 7), (4, 7))


def ok(t, w, p, way):
    if w in ("더하기", "읽고 쓰기") and t not in NUM: return False
    if t in ("둘", "섞임") and p != "한 번" and p not in ("두 문장", "세 번", "갈래마다", "갈래마다(반대)", "반복문 안"): return False
    if t == "섞임" and w == "일찍 return": return False
    if TY[t][3] is None and w == "명시적 return 과 본문 끝": return False
    if t == "storage struct" and way != "안쪽": return False
    return True


CASES = [(t, w, p, "안쪽", r) for t, w, p in itertools.product(TY, WR, PL) for r in ((R0, R1) if w in ("조건부", "되돌리는 갈래") else (R0,)) if ok(t, w, p, "안쪽")]
CASES += [(t, w, p, way, R0) for t, w, p, way in itertools.product(("uint256", "memory struct 의 칸", "섞임"), WR, PL, [k for k in WAY if k != "안쪽"]) if ok(t, w, p, way)]
CASES += [("uint256", w, p, "안쪽", r) for w, p in itertools.product(WR, PL) for r in ((R2,) if w in ("조건부", "되돌리는 갈래") else (R1, R2))]


def parts(i, clone=False):
    """(라이브러리의 글, 부모의 글, 계약의 글). clone 이면 부르는 자리마다 따로 복제한 함수를 부른다."""
    t, w, p, way, ((x1, x2), (y1, y2)) = CASES[i]; dec, pre, st, lit, rd = TY[t]; lib, base, own, made = [], [], [], []
    num = "uint8" if t == "uint8" else ""
    body = WR[w].replace("{p}", pre + "\n        " if pre else "").replace("{s}", st).replace("{v}", "uint8(v)" if num else "v").replace("{n}", num).replace("{lit}", lit or "").replace("{rr}", "(r, k)" if t == "둘" else "r")

    def new():
        n = f"h{i}" + (f"_{len(made)}" if clone else "")
        if made and not clone: return n
        made.append(n); mut = "view" if t == "storage struct" else "pure"
        f = lambda vis, extra="": f"    function {n}(uint256 v) {vis} {mut}{extra} returns ({dec}) {{\n        {body}\n    }}\n"
        if way == "라이브러리": lib.append(f("internal").replace("P memory", "Q.P memory").replace("P(", "Q.P("))
        elif way == "super": base.append(f("internal", " virtual")); own.append(f"    function {n}(uint256 v) internal pure override returns ({dec}) {{\n        {'r = v;' if t != 'memory struct 의 칸' else 'r.y = v;'}\n    }}\n")
        elif way == "this": own.append(f("public"))
        elif way == "modifier 가 붙음": own.append(f("internal", " lim(v)"))
        else: own.append(f("internal"))
        return n
    call = lambda a: f"{WAY[way]}{new()}({a})"; body2 = PL[p]
    if rd is None:                                          # 튜플 — 받는 문장으로
        n = [0]
        def tup(m):
            n[0] += 1; ind = re.match(r" *", body2[body2.rfind("\n", 0, m.start()) + 1:] if "\n" in body2[:m.start()] else "        ")[0] or "        "
            return f"(uint256 u{n[0]}, bool w{n[0]}) = {call({'X': 'x', 'Y': 'y', 'I': 'i'}[m[2]])};\n{ind}{m[1]} = u{n[0]} + (w{n[0]} ? 100 : 0);"
        b = re.sub(r"(\w+) = \{([XYI])\};", tup, body2)
    else:
        g = lambda a: rd.replace("{e}", call(a))
        b = re.sub(r"\{([XYIN])\}", lambda m: g(g("x")) if m[1] == "N" else g({"X": "x", "Y": "y", "I": "i"}[m[1]]), body2)
        if p == "다른 함수를 거쳐": own.append(f"    function via{i}(uint256 v) internal view returns (uint256 r) {{\n        r = {g('v')};\n    }}\n"); b = b.replace("via(", f"via{i}(")
        if p == "modifier 앞": own.append(f"    modifier m{i}(uint256 v) {{\n        out = {g('v')};\n        _;\n    }}\n")
        if p == "modifier 뒤": own.append(f"    modifier m{i}(uint256 v) {{\n        _;\n        out = {g('v')};\n    }}\n")
    mod = f" m{i}(x)" if p.startswith("modifier") else ""
    own.append(f"    function f{i}(uint256 x, uint256 y) public{mod} {{\n        {b}\n    }}\n")
    return "".join(lib), "".join(base), "".join(own)


LIM = "    modifier lim(uint256 v) {\n        if (v != 2) {\n            _;\n        }\n    }\n"
QQ = "library Q {\n    struct P {\n        uint256 x;\n        uint256 y;\n    }\n}\n"


def source(i, clone=False):
    """한 꼴의 소스. 범위는 대상 함수의 첫머리 require 로 좁히고 칸은 0 으로 놓는다."""
    lib, base, own = parts(i, clone); (x1, x2), (y1, y2) = CASES[i][4]
    g = f"        require(x >= {x1});\n        require(x <= {x2});\n        require(y >= {y1});\n        require(y <= {y2});\n        out = 0;\n        o2 = 0;\n        o3 = 0;\n        p0.x = 3;\n        p1.x = 4;\n"
    own = re.sub(rf"(    function f{i}\(uint256 x, uint256 y\) public)(?: m{i}\(x\))? \{{\n", lambda m: f"    function f{i}(uint256 x, uint256 y) public {{\n{g}        z{i}(x, y);\n    }}\n    function z{i}(uint256 x, uint256 y) internal" + (f" m{i}(x)" if CASES[i][2].startswith("modifier") else "") + " {\n", own)
    return lib, base, own


def whole(i, clone=False):
    lib, base, own = source(i, clone); s = "pragma solidity ^0.8.0;\n" + (QQ + "library L {\n" + lib + "}\n" if lib else "") + ("contract B {\n    uint256 bb;\n    struct P {\n        uint256 x;\n        uint256 y;\n    }\n" + base + "}\n" if base else "")
    return s + "contract C" + (" is B" if base else "") + " {\n" + (PRE.replace("    struct P {\n        uint256 x;\n        uint256 y;\n    }\n", "") if base else PRE) + LIM + own + "}\n"


CH = 48
if sys.argv[1:2] == ["sol"]:
    d = sys.argv[2]; os.makedirs(d + "/src", exist_ok=True); os.makedirs(d + "/test", exist_ok=True)
    for g in range(0, len(CASES), CH):
        j, ns = g // CH, range(g, min(g + CH, len(CASES))); S = [source(n) for n in ns]
        open(f"{d}/src/A{j}.sol", "w", encoding="utf-8").write("pragma solidity ^0.8.0;\n" + QQ + "library L {\n" + "".join(s[0] for s in S) + "}\ncontract B {\n    struct P {\n        uint256 x;\n        uint256 y;\n    }\n" + "".join(s[1] for s in S) + "}\ncontract A%d is B {\n" % j + PRE.replace("    struct P {\n        uint256 x;\n        uint256 y;\n    }\n", "") + LIM + "".join(s[2] for s in S) + "}\n")
        open(f"{d}/test/A{j}.t.sol", "w", encoding="utf-8").write(f'pragma solidity ^0.8.0;\nimport "../src/A{j}.sol";\ncontract T{j} {{\n    event R(uint256 n, bool ok, uint256 a, uint256 b, uint256 c);\n    function go(bytes4 s, uint256 n, uint256 a1, uint256 a2, uint256 b1, uint256 b2) internal {{\n        for (uint256 a = a1; a <= a2; a++) {{\n            for (uint256 b = b1; b <= b2; b++) {{\n                A{j} x = new A{j}();\n                (bool ok,) = address(x).call(abi.encodeWithSelector(s, a, b));\n                emit R(n, ok, x.out(), x.o2(), x.o3());\n            }}\n        }}\n    }}\n'
            + "".join("    function test_%d() public {\n        go(A%d.f%d.selector, %d, %d, %d, %d, %d);\n    }\n" % (n, j, n, n, *CASES[n][4][0], *CASES[n][4][1]) for n in ns) + "}\n")
    print(len(CASES), "꼴"); sys.exit(0)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE); J = os.path.join(HERE, "return_reset_evm.json")
if sys.argv[1:2] == ["real"]:
    REAL = {}
    for n, k, *v in re.findall(r"R\(n: (\d+)[^,]*, ok: (true|false), a: (\d+)[^,]*, b: (\d+)[^,]*, c: (\d+)", open(sys.argv[2], encoding="utf-8", errors="replace").read()):
        REAL.setdefault(int(n), set()); REAL[int(n)] |= {tuple(map(int, v))} if k == "true" else set()
    assert len(REAL) == len(CASES), (len(REAL), len(CASES)); json.dump([sorted(REAL[i]) for i in range(len(CASES))], open(J, "w", encoding="utf-8")); print("실제 값", len(REAL), "늘 되돌림", sum(not v for v in REAL.values())); sys.exit(0)
sys.path.insert(0, ROOT)
import collections, engine_api
from Dependencies.main import slice_solidity


def run(src, fn, want=None):
    """(정상으로 끝나는가, 출구의 상태, 대상 함수가 돌려준 값)"""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(); st = s.analyze(slice_solidity(src), contract="C", func=fn); e = s._ca.engine; o = e.interpret_function_cfg_for_debug; got = []
        e.interpret_function_cfg_for_debug = lambda *a, **k: got.append(o(*a, **k)) or got[-1]
        try: ev = s.evaluate({}, contract="C", func=fn)
        finally: e.interpret_function_cfg_for_debug = o
    assert not st.diagnostics, st.diagnostics
    return ev.termination["normal_exit"], next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state, got[-1] if got else None


def ask(src, fn):
    try: nor, st, _ = run(src, fn)
    except Exception as x: return "오류 %s: %s" % (type(x).__name__, str(x)[:120])                # noqa: BLE001
    return [tuple(map(int, m.groups())) if (m := re.match(r"\[(\d+),(\d+)\]", str(st.get(x)))) else None for x in ("out", "o2", "o3")] if nor else "되돌림"


def unnamed(i):
    s = whole(i); u = s.replace("returns (P memory r) {\n        r = P(v, 1);", "returns (P memory) {\n        return P(v, 1);").replace("returns (uint256[] memory r) {\n        r = new uint256[](v);", "returns (uint256[] memory) {\n        return new uint256[](v);")
    return u if u != s else None


def combos(K, N):
    R = json.load(open(J, encoding="utf-8")); assert len(R) == len(CASES); T, ex, dump = collections.Counter(), [], open(os.environ["DUMP"], "a", encoding="utf-8") if os.environ.get("DUMP") else None
    for i in list(range(len(CASES)))[K::N]:
        got, vs = ask(whole(i), f"f{i}"), R[i]
        if isinstance(got, str) and got != "되돌림": r = "오류"
        elif not vs: r = "맞음" if got == "되돌림" or None in got else "되돌림인데 정상"
        elif got == "되돌림" or None in got or any(not g[0] <= v[j] <= g[1] for v in vs for j, g in enumerate(got)): r = "놓침"
        else: r = "맞음" if all(g == (min(v[j] for v in vs), max(v[j] for v in vs)) for j, g in enumerate(got)) else "넓음"
        if r in ("넓음", "되돌림인데 정상", "오류") or os.environ.get("CLONE"):
            c = ask(whole(i, True), f"f{i}"); r += "" if r in ("맞음", "놓침") else "(복제도 같음)" if c == got or r == "오류" and isinstance(c, str) and c != "되돌림" else "(복제와 다름)"
            if os.environ.get("CLONE") and c != got: r = r.replace("(복제와 다름)", "") + "(복제와 다름)"
        if r == "넓음(복제와 다름)" and (u := unnamed(i)) and ask(u, f"f{i}") == got: r = "넓음(같은 자리의 할당)"      # 이름 없는 반환에서도 같다 — 같은 자리에서 다시 할당한 memory 객체를 합친다(ROADMAP 결정 7)
        T[r] += 1
        if dump: dump.write(json.dumps([i, r, got], ensure_ascii=False) + "\n"); dump.flush()
        if r not in ("맞음", "넓음(복제도 같음)", "되돌림인데 정상(복제도 같음)", "넓음(같은 자리의 할당)"): ex.append((r, i, CASES[i], "실제", vs[:6], "얻음", got))
    print(sum(T.values()), "꼴", dict(T)); [print(" ", *x) for x in ex[:int(os.environ.get("SHOW", 12))]]; return len(ex)


Z = "    function t({a}) external{m} returns ({d}) {{\n        {b}\n    }}\n"
OWN = [("uint256 x", "uint256 r", "require(x < 9);\n        r = x;", "uint256", "require(x < 9);\n        return x;"), ("uint256 x", "uint256 r", "if (x > 5) {\n            r = 4;\n        }", "uint256", "if (x > 5) {\n            return 4;\n        }\n        return 0;"), ("uint256 x", "uint256 r, bool k", "r = 3;\n        k = x > 5;", "uint256, bool", "return (3, x > 5);"),
       ("uint256 x", "uint256 r, bool", "require(x == 1);\n        r = x;", "uint256, bool", "require(x == 1);\n        return (x, false);"), ("uint256 x", "uint256 r", "", "uint256", ""), ("uint256 x", "P memory r", "r.x = 5;", "P memory", "return P(5, 0);"), ("uint256 x", "uint256[] memory r", "r = new uint256[](3);", "uint256[] memory", "return new uint256[](3);"),
       ("uint256 x", "string memory r", "r = \"ab\";", "string memory", "return \"ab\";"), ("uint256 x", "address r", "r = address(this);", "address", "return address(this);"), ("uint256 x", "bool r", "r = x == x;", "bool", "return x == x;"), ("uint256 x", "uint256 r", "require(x > 5 && x < 3);\n        r = 1;", "uint256", "require(x > 5 && x < 3);\n        return 1;"),
       ("uint256 x", "uint256 r", "for (uint256 i = 0; i < 3; i++) {\n            r += i;\n        }", "uint256", "uint256 q;\n        for (uint256 i = 0; i < 3; i++) {\n            q += i;\n        }\n        return q;")]
for ty, rq in (("uint256[]", "q.length == 3 && q[1] == 7"), ("uint256[3]", "q[1] == 7"), ("bytes", "q.length == 3 && q[1] == 0x07"), ("string", "bytes(q).length == 3"), ("P", "q.x == 7"), ("P[]", "q[1].x == 7"), ("uint256[][]", "q[1][0] == 7")):
    OWN.append((f"{ty} calldata q", f"{ty} calldata r", f"require({rq});\n        r = q;", f"{ty} calldata", f"require({rq});\n        return q;"))
    OWN.append((f"{ty} calldata q, uint256 x", f"uint256 k, {ty} calldata r", f"require({rq});\n        k = 5;\n        r = q;", f"uint256, {ty} calldata", f"require({rq});\n        return (5, q);"))
CD = [(ty, rq, rd) for ty, rq, rd in (("uint256[]", "q[1] == 7", "{e}[1]"), ("uint256[]", "q.length == 3", "{e}.length"), ("uint256[3]", "q[1] == 7", "{e}[1]"), ("bytes", "q.length == 3", "{e}.length"), ("string", "bytes(q).length == 3", "bytes({e}).length"), ("P", "q.x == 7", "{e}.x"), ("P[]", "q[1].x == 7", "{e}[1].x"), ("uint256[][]", "q[1][0] == 7", "{e}[1][0]"))]


def text(v, deep=0):
    """돌려준 값을 이름에 기대지 않고 글로 — 칸과 멤버까지"""
    if isinstance(v, (list, tuple)): return [text(x, deep) for x in v]
    if hasattr(v, "members"): return {k: text(x, deep + 1) for k, x in v.members.items()}
    if hasattr(v, "elements"): return {"length": str(v.length), **{str(k): text(x, deep + 1) for k, x in v.elements.items()}, "칸": {str(k).replace(str(v.identifier), "·"): text(x, deep + 1) for k, x in (getattr(v, "sym_cells", None) or {}).items()}}
    if hasattr(v, "targets"): return ["참조", len(v.targets), v.is_bottom()]
    return str(getattr(v, "value", v))


def own():
    bad = n = 0; head = "pragma solidity ^0.8.0;\ncontract C {\n" + PRE
    for a, d1, b1, d2, b2 in OWN:
        n += 1; r = []
        for d, b in ((d1, b1), (d2, b2)):
            try: nor, st, v = run(head + Z.format(a=a, d=d, b=b, m="") + "}\n", "t"); r.append((nor, text(v)))
            except Exception as x: r.append(f"오류 {type(x).__name__}: {str(x)[:150]}")              # noqa: BLE001
        same = r[0] == r[1] and not isinstance(r[0], str) or not isinstance(r[0], str) and not isinstance(r[1], str) and r[0][0] == r[1][0] is False
        if not same: bad += 1; print("다름", (a, d1, b1), r)
    for ty, rq, rd in CD:                                    # 부른 함수의 calldata 반환: 부르지 않고 바로 읽은 것과 같다
        base = None
        for nm, f in (("바로", None), ("이름", "r = q;"), ("이름 있고 return r", "r = q;\n        return r;"), ("이름 없음", "return q;"), ("두 번", "r = q;")):
            n += 1; e = rd.replace("{e}", "q" if f is None else "h(q)"); h = "" if f is None else f"    function h({ty} calldata q) internal pure returns ({ty} calldata{'' if nm == '이름 없음' else ' r'}) {{\n        {f}\n    }}\n"
            try: g = str(run(head + h + f"    function t({ty} calldata q) external {{\n        require({rq});\n        {'o2 = ' + e + ';' if nm == '두 번' else 'o2 = 0;'}\n        out = {e};\n    }}\n}}\n", "t")[1].get("out"))
            except Exception as x: g = f"오류 {type(x).__name__}: {str(x)[:150]}"                     # noqa: BLE001
            base = g if base is None else base
            if g != base or g.startswith("오류"): bad += 1; print("다름", ty, rd, nm, g, "바로 읽으면", base)
    print("자신의 반환과 calldata", n, "가지, 어긋남", bad); return bad


if __name__ == "__main__":
    if sys.argv[1:2] == ["own"]: sys.exit(1 if own() else 0)
    K, N = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (0, 1); b = combos(K, N) + (own() if K == 0 else 0); print("FAILED" if b else "PASSED"); sys.exit(1 if b else 0)
