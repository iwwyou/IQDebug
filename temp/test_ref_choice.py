# -*- coding: utf-8 -*-
"""후보가 여럿인 참조 가운데 일부만 길이 밖 (2026-12-19, KNOWN_ISSUES I107) — 그 후보를 고른 실행만 되돌리고 나머지는 이어진다.
첫 조각은 한 후보가 길이 밖이면 전체를 도달 불가로 만들어 정상인 실행을 놓쳤다. 실제 값은 forge(`temp/ref_choice_evm.json`, 입력 c·d·x 의 모든 조합).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_ref_choice.py [K N] · `--sol <폴더>` · `--real <forge 출력>`"""
import contextlib, io, itertools, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE)
PRE = """contract C {
    struct P {
        uint256 n;
        uint256 m;
    }
    struct S {
        uint256 a;
        P[] ps;
        uint256[] xs;
    }
    uint256 public out;
    P[] ps;
    P[] pt;
    S[] ss;
    S so;
    P one;
    uint256[][] nest;
    uint256[] ix;
    mapping(uint256 => P[]) mq;
    mapping(uint256 => uint256) idx;
    mapping(uint256 => S) ms;
    function setup() internal {
        delete ps;
        delete pt;
        delete nest;
        delete mq[1];
        delete mq[2];
        delete ix;
        delete ss;
        delete so;
        delete ms[1];
        delete ms[2];
        out = 99;
        one = P(50, 51);
        ps.push(P(1, 2));
        ps.push(P(3, 4));
        pt.push(P(5, 6));
        mq[1].push(P(11, 12));
        mq[1].push(P(13, 14));
        mq[1].push(P(15, 16));
        mq[2].push(P(17, 18));
        ss.push();
        ss.push();
        ss[0].ps.push(P(21, 22));
        ss[1].ps.push(P(23, 24));
        ss[1].ps.push(P(25, 26));
        ss[1].ps.push(P(27, 28));
        so.ps.push(P(31, 32));
        ms[1].ps.push(P(33, 34));
        ms[2].ps.push(P(35, 36));
        ms[2].ps.push(P(37, 38));
        nest.push();
        nest.push();
        nest[0].push(41);
        nest[1].push(42);
        nest[1].push(43);
        ix.push(0);
        ix.push(7);
        idx[1] = 5;
        idx[2] = 1;
    }
    function byIf(bool c) internal returns (P storage) {
        if (c) {
            return ps[5];
        }
        return ps[0];
    }
    function named(bool c) internal returns (P storage r) {
        r = ps[0];
        if (c) {
            r = ps[5];
        }
    }
    function tern(bool c) internal returns (P storage) {
        return c ? ps[5] : ps[1];
    }
    function at(uint256 i) internal returns (P storage) {
        return ps[i];
    }
    function from(P[] storage a, uint256 i) internal returns (P storage) {
        return a[i];
    }
    function deep(bool c) internal returns (P storage) {
        return byIf(c);
    }
    function inner(bool c) internal returns (uint256[] storage) {
        return c ? nest[5] : nest[1];
    }
    function set(P storage r, uint256 v) internal {
        r.n = v;
    }
    function two(P storage r, P storage q) internal {
        r.n = q.n + 100;
    }
    function ext(bool c, uint256 x) public {
        P storage r = c ? ps[5] : ps[0];
        r.n = x;
    }
    function extAt(uint256 x) public {
        P storage r = mq[x][2];
        r.n = 77;
    }
"""
# 참조를 만드는 식 (P storage)
SRC = {
    "삼항": "c ? ps[5] : ps[0]", "삼항 뒤집음": "c ? ps[1] : ps[5]", "삼항, 다른 배열": "c ? pt[1] : ps[1]", "겹친 삼항": "c ? (d ? ps[5] : ps[0]) : ps[1]", "겹친 삼항, 하나만 안": "c ? (d ? ps[5] : ps[1]) : ps[6]",
    "삼항과 상태 struct": "c ? ps[5] : one", "삼항 안의 호출": "c ? at(5) : at(0)", "삼항 안의 호출과 칸": "c ? at(5) : pt[0]",
    "그릇이 여럿(mapping)": "mq[x][2]", "그릇이 여럿, 다른 index": "mq[x][x - 1]", "그릇이 여럿(삼항)": "(c ? ps : pt)[1]", "그릇이 여럿(struct 배열)": "ss[x - 1].ps[1]", "그릇이 여럿(mapping 의 struct)": "ms[x].ps[1]",
    "index 가 삼항": "ps[c ? 5 : 0]", "index 가 mapping 값": "ps[idx[x]]", "index 가 배열 값": "ps[ix[x - 1]]", "index 가 범위": "ps[x]", "index 가 계산": "ps[x * x - 1]",
    "갈래마다 return": "byIf(c)", "이름 있는 반환": "named(c)", "삼항 return": "tern(c)", "호출을 지난 호출": "deep(c)", "index 를 넘김": "at(x)", "배열과 index 를 넘김": "from(c ? ps : pt, x - 1)", "배열 인자의 그릇이 여럿": "from(mq[x], 1)",
    "둘 다 밖": "c ? ps[5] : ps[6]", "둘 다 안": "c ? ps[1] : ps[0]",
}
# 그 참조를 쓰는 꼴. @ = 식
USE = {
    "선언하고 읽기": "P storage r = @;\nout = r.n;", "선언만": "P storage r = @;\nout = 5;", "쓰고 원래 자리를 읽기": "P storage r = @;\nr.n = 7;\nout = ps[0].n * 100 + ps[1].n;",
    "인자로": "set(@, 8);\nout = ps[0].n * 100 + ps[1].n;", "두 인자의 앞": "two(@, ps[1]);\nout = ps[0].n * 1000 + ps[1].n;", "두 인자의 뒤": "two(ps[0], @);\nout = ps[0].n;",
    "다시 묶기": "P storage r = ps[0];\nr = @;\nout = r.n;", "한쪽에서만 다시 묶기": "P storage r = ps[0];\nif (d) {\nr = @;\n}\nout = r.n;", "memory 로 복사": "P memory t = @;\nout = t.n;",
    "잡은 것을 다시 잡기": "P storage r = @;\nP storage q = r;\nq.n = 9;\nout = r.n;", "push 의 인자": "pt.push(@);\nout = pt[pt.length - 1].n;", "반복문 안에서": "uint256 z = 0;\nfor (uint256 k = 0; k < 2; k++) {\nP storage r = @;\nz += r.n;\n}\nout = z;",
    "지우기": "P storage r = @;\nr.n = 0;\nout = ps[0].n + ps[1].n;", "뒤의 문장이 남음": "set(@, 8);\nout = out + 1;", "조건 안에서": "P storage r = @;\nif (r.n > 2) {\nout = 1;\n} else {\nout = 2;\n}",
}
MORE = {                                                   # 참조를 잡아서 거기서 다시, 반복하며 커지는 index, try
    "잡은 struct 를 거침": "S storage s = c ? ss[0] : ss[1];\nP storage r = s.ps[2];\nout = r.n;", "잡은 struct 가 길이 밖": "S storage s = c ? ss[5] : ss[1];\nP storage r = s.ps[2];\nout = r.n;", "잡은 struct, 상태 struct": "S storage s = c ? so : ss[1];\nP storage r = s.ps[x];\nout = r.n;",
    "안쪽 배열": "uint256[] storage a = c ? nest[5] : nest[1];\nout = a.length;", "안쪽 배열, 그릇이 여럿": "uint256[] storage a = nest[x];\nout = a.length;", "돌려준 안쪽 배열": "uint256[] storage a = inner(c);\na.push(1);\nout = a.length;", "안쪽 배열의 길이": "out = nest[c ? 5 : 1].length;", "안쪽 배열의 칸": "out = nest[x - 1][1];",
    "반복하며 커짐": "uint256 z = 0;\nfor (uint256 k = 0; k < x; k++) {\nP storage r = pt[k];\nz += r.n;\n}\nout = z;", "반복하며 커짐, break": "uint256 z = 0;\nfor (uint256 k = 0; k < 9; k++) {\nif (k == x) {\nbreak;\n}\nP storage r = ps[k];\nz += r.n;\n}\nout = z;", "반복하며 커짐, 마지막에 잡은 것": "P storage r = ps[0];\nfor (uint256 k = 0; k < x; k++) {\nr = pt[k];\n}\nout = r.n;",
    "늘 밖으로 가는 반복": "uint256 z = 0;\nfor (uint256 k = 0; k < 5; k++) {\nP storage r = ps[k];\nz += r.n;\n}\nout = z;", "try 안의 삼항": "try this.ext(c, 60) {\nout = ps[0].n;\n} catch {\nout = 200 + ps[0].n;\n}", "try 안의 그릇이 여럿": "try this.extAt(x) {\nout = mq[1][2].n;\n} catch {\nout = 300 + mq[1][2].n;\n}", "try 의 인자": "try this.extAt(ps[c ? 5 : 0].n) {\nout = 1;\n} catch {\nout = 2;\n}",
    "단락 안": "if (c && at(5).n > 0) {\nout = 1;\n} else {\nout = 2;\n}", "삼항 값": "out = c ? ps[5].n : ps[0].n;", "삼항에 쓰기": "(c ? ps[5] : ps[0]).n = 7;\nout = ps[0].n;", "돌려준 것에 쓰기": "byIf(c).n = 7;\nout = ps[0].n;", "돌려준 것을 버림": "byIf(c);\nout = 5;", "돌려준 것을 버림, index": "at(x);\nout = 5;", "돌려준 것을 버림, 늘 밖": "at(5);\nout = 5;", "push 가 돌려준 것": "P storage r = c ? ps[5] : ps.push();\nr.n = 3;\nout = ps[ps.length - 1].n;",
    "뺀 뒤에 삼항": "ps.pop();\nP storage r = c ? ps[1] : ps[0];\nout = r.n;", "삼항으로 잡고 뺌": "P storage r = c ? ps[5] : ps[1];\nps.pop();\nr.n = 70;\nps.push();\nout = ps[1].n;",
}
CASES = [(a + " · " + b, t.replace("@", e)) for (a, e), (b, t) in itertools.product(SRC.items(), USE.items())] + [("따로 · " + a, t) for a, t in MORE.items()]
def ind(b):
    k, out = 2, []
    for l in b.split("\n"):
        if l.startswith("}"): k -= 1
        out.append("    " * k + l)
        if l.endswith("{"): k += 1
    return "\n".join(out)
fn = lambda n: "    function f%d(bool c, bool d, uint256 x) public {\n        require(x == 1 || x == 2);\n        setup();\n%s\n    }\n" % (n, ind(CASES[n][1]))
CH = 40
if "--sol" in sys.argv:
    d = sys.argv[-1]
    for g in range(0, len(CASES), CH):
        i, R = g // CH, range(g, min(g + CH, len(CASES)))
        open(f"{d}/src/C{i}.sol", "w", encoding="utf-8").write("pragma solidity ^0.8.0;\n" + PRE.replace("contract C ", f"contract C{i} ") + "".join(fn(n) for n in R) + "}\n")
        open(f"{d}/test/T{i}.t.sol", "w", encoding="utf-8").write(f'pragma solidity ^0.8.0;\nimport "../src/C{i}.sol";\ncontract T{i} {{\n    event R(uint256 n, uint256 k, bool ok, uint256 v);\n    function go(bytes4 s, uint256 n) internal {{\n        for (uint256 k = 0; k < 8; k++) {{\n            C{i} a = new C{i}();\n            (bool ok,) = address(a).call(abi.encodeWithSelector(s, k % 2 == 1, (k / 2) % 2 == 1, 1 + k / 4));\n            emit R(n, k, ok, a.out());\n        }}\n    }}\n    function test_all() public {{\n' + "".join(f"        go(C{i}.f{n}.selector, {n});\n" for n in R) + "    }\n}\n")
    print(len(CASES), "꼴"); sys.exit(0)
J = os.path.join(HERE, "ref_choice_evm.json")
if "--real" in sys.argv:
    R, seen = [[] for _ in CASES], 0
    for n, k, ok, v in re.findall(r"R\(n: (\d+)[^,]*, k: (\d+)[^,]*, ok: (true|false), v: (\d+)", open(sys.argv[-1], encoding="utf-8", errors="replace").read()):
        seen += 1; R[int(n)].append(int(v) if ok == "true" else None)
    assert seen == 8 * len(CASES), (seen, len(CASES))
    json.dump(R, open(J, "w", encoding="utf-8")); print("실제 값", len(R), "섞임", sum(None in x and any(v is not None for v in x) for x in R), "늘 되돌림", sum(all(v is None for v in x) for x in R)); sys.exit(0)
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
REAL = json.load(open(J, encoding="utf-8")); K, N = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1); TOP = 2 ** 256 - 1
miss, wide, late, err, exact, known = [], 0, [], [], 0, 0
for n in range(K, len(CASES), N):
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity(PRE + fn(n) + "}\n"), contract="C", func="f%d" % n); ev = s.evaluate({}, contract="C", func="f%d" % n)
        v = str(next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out")); m = re.match(r"\[(\d+),(\d+)\]", v); lo, hi = (int(m[1]), int(m[2])) if m else (1, 0)
    except Exception as e:                               # noqa: BLE001
        if CASES[n][0].endswith("push 가 돌려준 것") and "cannot join branch values" in str(e):
            known += 1; continue                         # 삼항 안의 `a.push()` 를 참조로 — 명시적 미지원(KNOWN_ISSUES I111)
        err.append((CASES[n][0], type(e).__name__, str(e)[:150])); continue
    ok = sorted({x for x in REAL[n] if x is not None})
    if any(not lo <= x <= hi for x in ok): miss.append((CASES[n][0], ok, v))
    elif not ok and lo <= hi: late.append((CASES[n][0], v))
    elif ok: wide += (lo, hi) == (0, TOP); exact += (lo, hi) == (ok[0], ok[-1])
for t, L in (("놓침", miss), ("오류", err), ("늘 되돌리는데 정상", late)):
    for b in L[:14]: print("  FAIL" if t != "늘 되돌리는데 정상" else "  넓음", t, *b)
print(f"{len(range(K, len(CASES), N))} 꼴: 놓침 {len(miss)}, 오류 {len(err)}, 명시적 미지원 {known}, 늘 되돌리는데 정상 {len(late)}, 모름 {wide}, 실제의 폭 그대로 {exact}")
sys.exit(1 if miss or err else 0)
