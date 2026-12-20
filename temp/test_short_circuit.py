# -*- coding: utf-8 -*-
"""`A && B`·`A || B` 의 단락(2026-12-20, KNOWN_ISSUES I114) — A 가 막으면 B 를 계산하지 않는다. A 에 호출이 있고 B 에 호출이 없으며 B 가 늘 되돌리는 꼴을 중심으로,
A 의 종류 × 잇는 꼴 × B × 쓰는 자리(변수, 인자, require, if, 삼항, return, 반복문의 조건) × 범위. 기대값은 forge(`short_circuit_evm.json`).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_short_circuit.py [K N] · 소스 내기 `sol <폴더>` · 실제 값 적기 `real <forge 출력>`"""
import contextlib, io, itertools, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PRE = "    uint256 public out;\n    uint256 public t;\n    uint256[] arr;\n    uint256[] xs;\n    struct P {\n        uint256 x;\n    }\n    P p;\n    P[] ps;\n    mapping(uint256 => uint256) mp;\n    function id(uint256 v) internal pure returns (uint256) {\n        return v;\n    }\n    function inc(uint256 v) internal returns (uint256) {\n        t = t + 1;\n        return v;\n    }\n"
L = {"호출 없음": "a", "형변환": "uint256(uint8(a))", "pure 호출": "id(a)", "쓰는 호출": "inc(a)"}
OP = {"&&": ("{l} < b && {r}", "거짓이면 막음"), "||": ("{l} >= b || {r}", "참이면 막음")}
RI = {"빼기": "b - a > 0", "배열": "arr[a] == 0", "나누기": "10 / (b > a ? 1 : 0) > 0", "괜찮음": "b > 1"}
USE = {"변수": "bool r = {e};\n        out = r ? 1 : 2;", "대입": "bool r;\n        r = {e};\n        out = r ? 1 : 2;", "require": "require({e});\n        out = 1;", "if": "if ({e}) {\n            out = 1;\n        } else {\n            out = 2;\n        }",
       "삼항의 조건": "out = ({e}) ? 1 : 2;", "인자": "out = pick({e});", "부정": "bool r = !({e});\n        out = r ? 1 : 2;", "돌려줌": "out = g(a, b) ? 1 : 2;"}
RG = [((5, 7), (2, 3)), ((2, 3), (2, 3)), ((0, 1), (2, 3)), ((1, 4), (2, 3))]; AR = 2                         # (a 의 범위, b 의 범위), 배열 길이 2
CASES = [(k, (OP[k[1]][0].format(l=L[k[0]], r=RI[k[2]])), USE[k[3]], rg) for k in itertools.product(L, OP, RI, USE) for rg in RG]
MORE = []                                                   # `more` 를 붙이면 더한다(끝에 붙여 앞의 번호는 그대로)
if True:
    E2 = {"사슬": "{l} < b && b > 0 && {r}", "괄호로 겹침": "{l} < b && (b > 0 && {r})", "|| 의 사슬": "{l} >= b || b == 0 || {r}", "섞음": "({l} >= b || {r}) && {l} < b"}
    U2 = {"while": "uint256 k = 0;\n        while (k < 1 && ({e})) {\n            k++;\n        }\n        out = k + 1;", "while 의 첫 자리": "while ({e}) {\n            out = 1;\n            return;\n        }\n        out = 2;", "for": "for (uint256 k = 0; ({e}) && k < 1; k++) {\n            out = 1;\n        }",
          "do while": "uint256 k = 0;\n        do {\n            k++;\n        } while (k < 2 && ({e}));\n        out = k;", "변수": USE["변수"], "if": USE["if"]}
    for (ln, l), (en, e), (rn, r), (un, u), rg in itertools.product(L.items(), {**{o: OP[o][0] for o in OP}, **E2}.items(), RI.items(), U2.items(), RG):
        if en in OP and un in USE: continue                     # 앞에 이미 있다
        MORE.append(((ln, en, rn, un), e.format(l=l, r=r), u, rg))
    for (en, e), rg in itertools.product({"갈래가 되돌림(참)": "(a < b ? b - a : b) > 0", "갈래가 되돌림(거짓)": "(a < b ? a : arr[9]) < 9", "갈래가 되돌림(0 으로 나눔)": "(b > a ? b / (b - a) : 1) > 0"}.items(), RG):
        MORE += [(("삼항", en, "-", un), e, USE[un], rg) for un in ("변수", "require", "if")]
    #  왼쪽이 저장된 칸을 읽는다 — 좁히기가 칸과 참조를 거친다(xs = [a, a + 1], ps 도, p.x = mp[7] = a)
    L2 = {"배열 원소": "xs[0]", "정해지지 않은 원소": "xs[a % 2]", "storage 필드": "p.x", "배열 안의 필드": "ps[0].x", "참조의 필드": "q.x", "정해지지 않은 참조의 필드": "z.x", "mapping 칸": "mp[7]", "정해지지 않은 mapping 칸": "mp[b]"}
    for (ln, l), (on, o), (rn, r), un, rg in itertools.product(L2.items(), OP.items(), RI.items(), ("변수", "require", "if"), RG):
        MORE.append(((ln, on, rn, un), o[0].format(l=l, r=r), "P storage q = ps[0];\n        P storage z = ps[a % 2];\n        " + USE[un], rg))
    CASES += MORE
def fn(i):
    k, e, u, ((a1, a2), (b1, b2)) = CASES[i]; ret = k[3] == "돌려줌"
    s = f"    function f{i}(uint256 a, uint256 b) public {{\n        require(a >= {a1});\n        require(a <= {a2});\n        require(b >= {b1});\n        require(b <= {b2});\n        t = 0;\n        out = 0;\n        delete arr;\n        arr.push(0);\n        arr.push(0);\n        delete xs;\n        xs.push(a);\n        xs.push(a + 1);\n        delete ps;\n        ps.push(P(a));\n        ps.push(P(a + 1));\n        p.x = a;\n        mp[7] = a;\n        mp[2] = a;\n        mp[3] = a;\n        {u.replace('{e}', e).replace(' g(', f' g{i}(')}\n    }}\n"
    return s + (f"    function g{i}(uint256 a, uint256 b) internal returns (bool) {{\n        return {e};\n    }}\n" if ret else "")
PICK = "    function pick(bool r) internal pure returns (uint256) {\n        if (r) {\n            return 1;\n        }\n        return 2;\n    }\n"
CH = 64
if sys.argv[1:2] == ["sol"]:
    d = sys.argv[2]; os.makedirs(d + "/src", exist_ok=True); os.makedirs(d + "/test", exist_ok=True)
    for g in range(0, len(CASES), CH):
        j, ns = g // CH, range(g, min(g + CH, len(CASES)))
        open(f"{d}/src/A{j}.sol", "w", encoding="utf-8").write("pragma solidity ^0.8.0;\ncontract A%d {\n%s%s%s}\n" % (j, PRE, PICK, "".join(map(fn, ns))))
        open(f"{d}/test/A{j}.t.sol", "w", encoding="utf-8").write(f'pragma solidity ^0.8.0;\nimport "../src/A{j}.sol";\ncontract T{j} {{\n    event R(uint256 n, bool ok, uint256 v, uint256 w);\n    function go(bytes4 s, uint256 n, uint256 a1, uint256 a2, uint256 b1, uint256 b2) internal {{\n        for (uint256 a = a1; a <= a2; a++) {{\n            for (uint256 b = b1; b <= b2; b++) {{\n                A{j} x = new A{j}();\n                (bool ok,) = address(x).call(abi.encodeWithSelector(s, a, b));\n                emit R(n, ok, x.out(), x.t());\n            }}\n        }}\n    }}\n'
            + "".join("    function test_%d() public {\n        go(A%d.f%d.selector, %d, %d, %d, %d, %d);\n    }\n" % (n, j, n, n, *CASES[n][3][0], *CASES[n][3][1]) for n in ns) + "}\n")
    print(len(CASES), "꼴"); sys.exit(0)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE); J = os.path.join(HERE, "short_circuit_evm.json")
if sys.argv[1:2] == ["real"]:
    REAL = {}
    for n, ok, v, w in re.findall(r"R\(n: (\d+)[^,]*, ok: (true|false), v: (\d+)[^,]*, w: (\d+)", open(sys.argv[2], encoding="utf-8", errors="replace").read()):
        REAL.setdefault(int(n), set()); REAL[int(n)] |= {(int(v), int(w))} if ok == "true" else set()
    assert len(REAL) == len(CASES), (len(REAL), len(CASES)); json.dump([sorted(REAL[i]) for i in range(len(CASES))], open(J, "w", encoding="utf-8")); print("실제 값", len(REAL)); sys.exit(0)
REAL = json.load(open(J, encoding="utf-8")); assert len(REAL) == len(CASES); sys.path.insert(0, ROOT); K, N = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (0, 1)
import collections, engine_api
from Dependencies.main import slice_solidity
DUMP = open(os.environ["DUMP"], "a", encoding="utf-8") if os.environ.get("DUMP") else None      # 꼴마다 한 줄 — 앞 판과 견줄 때
T = collections.Counter(); D = collections.Counter(); ex = {}
for i, (k, e, u, rg) in list(enumerate(CASES))[K::N]:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity("pragma solidity ^0.8.0;\ncontract C {\n" + PRE + PICK + fn(i) + "}\n"), contract="C", func=f"f{i}"); ev = s.evaluate({}, contract="C", func=f"f{i}")
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state; got = [tuple(map(int, m.groups())) if (m := re.match(r"\[(\d+),(\d+)\]", str(st.get(x)))) else None for x in ("out", "t")]
    except Exception as x:                                  # noqa: BLE001
        r = "오류"; got = f"{type(x).__name__}: {str(x)[:110]}"
    else:
        vs = REAL[i]
        if not vs: r = "맞음" if None in got or not ev.termination["normal_exit"] else "되돌림인데 정상"
        elif None in got or any(not g[0] <= v[j] <= g[1] for v in vs for j, g in enumerate(got)): r = "놓침"
        else: r = "맞음" if all(g == (min(v[j] for v in vs), max(v[j] for v in vs)) for j, g in enumerate(got)) else "넓음"
    T[r] += 1
    if DUMP: DUMP.write(json.dumps([i, r, got]) + "\n"); DUMP.flush()
    if r in ("놓침", "오류"): D[(r,) + k] += 1; ex.setdefault((r,) + k, (e, rg, "실제", sorted(REAL[i]), "얻음", got))
print(sum(T.values()), "꼴", dict(T)); [print(v, k, ex[k]) for k, v in sorted(D.items())]
sys.exit(1 if T["놓침"] or T["오류"] else 0)
