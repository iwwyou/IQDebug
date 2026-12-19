# -*- coding: utf-8 -*-
"""합류와 잡아 둔 참조 (2026-12-19, KNOWN_ISSUES I106) — 칸을 참조로 잡고, 한쪽에서만 줄이거나 늘린 뒤 합치고, 참조로 쓰거나 다시 늘려 읽는다.
길이 밖인 쪽이 합류에서 값을 보태지 않아도 남은 값(gone)이 빠짐없이 대신하는지 본다. 기대값은 forge(`temp/merge_refs_evm.json`, c 가 참일 때와 거짓일 때).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_merge_refs.py [K N] · 소스 내기 `--sol <폴더>` · 실제 값 적기 `--real <forge 출력>`"""
import contextlib, io, itertools, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE)
PRE = """contract C {
    struct P {
        uint256 n;
        uint256 m;
    }
    uint256 public out;
    P[] ps;
    mapping(uint256 => P[]) mq;
    uint256[][] nest;
    function setup() internal {
        delete ps;
        delete mq[1];
        delete nest;
        ps.push(P(11, 1));
        ps.push(P(12, 2));
        ps.push(P(13, 3));
        mq[1].push(P(11, 1));
        mq[1].push(P(12, 2));
        mq[1].push(P(13, 3));
        nest.push();
        nest.push();
        nest.push();
        nest[0].push(11);
        nest[1].push(12);
        nest[2].push(13);
    }
"""
ARR = {"struct 배열": ("ps", "P storage r = ps[$];", ".n", "P({v}, 0)"), "mapping 안의 배열": ("mq[1]", "P storage r = mq[1][$];", ".n", "P({v}, 0)"), "배열의 배열": ("nest", "uint256[] storage r = nest[$];", None, None)}
IDX = {"마지막": "2", "가운데": "1", "둘 가운데": "i"}                    # i 는 1 이거나 2
ONE = {"pop": "A.pop();", "pop 둘": "A.pop();\nA.pop();", "delete": "delete A;", "push": "A.push();", "pop 뒤 push": "A.pop();\nA.push();", "참조로 쓰고 pop": "R = 31;\nA.pop();"}
SIDE = {"한쪽만": "if (c) {\nX\n}", "다른 쪽은 push": "if (c) {\nX\n} else {\nA.push();\n}"}
AFTER = {"참조로 쓰기": "R = 41;", "push": "A.push();", "참조로 쓰고 push": "R = 41;\nA.push();", "push 하고 참조로 쓰기": "A.push();\nR = 41;", "push 둘": "A.push();\nA.push();", "pop": "A.pop();", "없음": ""}
READ = {"참조": "out = R;", "마지막 칸": "out = LAST;", "칸 1": "out = AT1;", "칸 2": "out = AT2;", "길이": "out = A.length;"}

def cases():
    for (an, (a, bind, mem, _)), (kn, k), (on, one), (sn, side), (fn, after), (rn, read) in itertools.product(ARR.items(), IDX.items(), ONE.items(), SIDE.items(), AFTER.items(), READ.items()):
        if an == "배열의 배열":
            ref = lambda s: s.replace("R = 31;", "r.push(31);").replace("R = 41;", "r.push(41);")
            rd = {"참조": "out = r.length;", "마지막 칸": "out = nest[nest.length - 1].length;", "칸 1": "out = nest[1].length;", "칸 2": "out = nest[2].length;", "길이": "out = nest.length;"}[rn]
        else:
            ref = lambda s: s.replace("R =", "r.n =")
            rd = read.replace("R", "r.n").replace("LAST", a + "[" + a + ".length - 1].n").replace("AT1", a + "[1].n").replace("AT2", a + "[2].n")
        body = "setup();\n" + bind.replace("$", k) + "\n" + ref(side.replace("X", one)) + ("\n" + ref(after) if after else "") + "\n" + rd
        yield " · ".join((an, kn, on, sn, fn, rn)), re.sub(r"\bA\b", a, body)
CASES = list(cases())

def ind(b):
    k, out = 2, []
    for l in b.split("\n"):
        if l.startswith("}"): k -= 1
        out.append("    " * k + l)
        if l.endswith("{"): k += 1
    return "\n".join(out)
fn = lambda n: "    function f%d(bool c, uint256 i) public {\n        require(i == 1 || i == 2);\n%s\n    }\n" % (n, ind(CASES[n][1]))
CH = 60
if "--sol" in sys.argv:
    d = sys.argv[-1]
    for g in range(0, len(CASES), CH):
        open(f"{d}/src/C{g // CH}.sol", "w", encoding="utf-8").write("pragma solidity ^0.8.0;\n" + PRE.replace("contract C ", f"contract C{g // CH} ") + "".join(fn(n) for n in range(g, min(g + CH, len(CASES)))) + "}\n")
        t = f'pragma solidity ^0.8.0;\nimport "../src/C{g // CH}.sol";\ncontract T{g // CH} {{\n    event R(uint256 n, uint256 k, bool ok, uint256 v);\n    function go(bytes4 s, uint256 n) internal {{\n        for (uint256 k = 0; k < 4; k++) {{\n            C{g // CH} x = new C{g // CH}();\n            (bool ok,) = address(x).call(abi.encodeWithSelector(s, k % 2 == 1, 1 + k / 2));\n            emit R(n, k, ok, x.out());\n        }}\n    }}\n    function test_all() public {{\n'
        t += "".join(f"        go(C{g // CH}.f{n}.selector, {n});\n" for n in range(g, min(g + CH, len(CASES)))) + "    }\n}\n"
        open(f"{d}/test/T{g // CH}.t.sol", "w", encoding="utf-8").write(t)
    print(len(CASES), "꼴"); sys.exit(0)
J = os.path.join(HERE, "merge_refs_evm.json")
if "--real" in sys.argv:
    R = [set() for _ in CASES]; seen = 0
    for n, k, ok, v in re.findall(r"R\(n: (\d+)[^,]*, k: (\d+)[^,]*, ok: (true|false), v: (\d+)", open(sys.argv[-1], encoding="utf-8", errors="replace").read()):
        seen += 1
        if ok == "true": R[int(n)].add(int(v))
    assert seen == 4 * len(CASES), (seen, len(CASES))
    json.dump([sorted(x) for x in R], open(J, "w", encoding="utf-8")); print("실제 값", len(R), "늘 되돌림", sum(not x for x in R)); sys.exit(0)

sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
REAL = json.load(open(J, encoding="utf-8")); K, N = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
miss = top = exact = 0; TOP = 2 ** 256 - 1; bad = []
for n in range(K, len(CASES), N):
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity(PRE + fn(n) + "}\n"), contract="C", func="f%d" % n); ev = s.evaluate({}, contract="C", func="f%d" % n)
        v = str(next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out")); m = re.match(r"\[(\d+),(\d+)\]", v)
        lo, hi = (int(m[1]), int(m[2])) if m else (1, 0)
    except Exception as e:                               # noqa: BLE001
        v, lo, hi = "%s %s" % (type(e).__name__, str(e)[:140]), 1, 0
    if any(not lo <= x <= hi for x in REAL[n]):
        miss += 1; bad.append((CASES[n][0], REAL[n], v))
    top += (lo, hi) == (0, TOP) and bool(REAL[n]); exact += bool(REAL[n]) and (lo, hi) == (REAL[n][0], REAL[n][-1])
for b in bad[:12]: print("  FAIL", *b)
print(f"{len(range(K, len(CASES), N))} 꼴: 놓침 {miss}, 모름 {top}, 실제의 폭 그대로 {exact}")
sys.exit(1 if miss else 0)
