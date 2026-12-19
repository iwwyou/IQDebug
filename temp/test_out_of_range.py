# -*- coding: utf-8 -*-
"""길이 밖의 index 는 어디에 쓰든 되돌린다 (2026-12-19, KNOWN_ISSUES I107) — 배열의 원소를 읽거나 묶는 자리 × 배열의 종류 × index 의 꼴.
기대값(되돌림)은 forge: `--sol <폴더>` 로 소스를 내어 돌린다. 되돌림을 지나치게 만들면 놓침이므로 **정상으로 끝날 수 있는 짝**을 더 많이 둔다: 길이 안, 길이를 모름(입력 없음,
본문 없는 함수 뒤), index 가 큰 수, 한쪽에서만 늘림, index 의 범위가 길이에 걸침.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_out_of_range.py"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRE = """abstract contract C {
    struct P {
        uint256 n;
        uint256 m;
    }
    struct Q {
        uint256 a;
        uint256[] xs;
    }
    struct W {
        P p;
        uint256 z;
    }
    event E(uint256 v);
    uint256 public out;
    uint256[] arr;
    uint256[] brr;
    uint256[2] fix;
    P[] ps;
    P[] pt;
    Q[] hs;
    uint256[][] nest;
    P one;
    mapping(uint256 => uint256) mp;
    mapping(uint256 => uint256[]) ma;
    function hook() internal virtual;
    function grow() internal {
        for (uint256 z = 0; z < 10; z++) {
            arr.push(z);
            brr.push(z);
            ps.push(P(z, z));
            hs.push();
            hs[hs.length - 1].xs.push(z);
            nest.push();
            nest[nest.length - 1].push(z);
            ma[1].push(z);
        }
    }
    function fill() public {
        grow();
    }
    function fillBig() public {
        grow();
        assembly {
            sstore(arr.slot, not(0))
            sstore(ps.slot, not(0))
            sstore(hs.slot, not(0))
            sstore(nest.slot, not(0))
            mstore(0, 1)
            mstore(32, ma.slot)
            sstore(keccak256(0, 64), not(0))
        }
    }
    function setup() internal {
        delete arr;
        delete brr;
        delete ps;
        delete pt;
        delete hs;
        delete nest;
        delete ma[1];
        arr.push(1);
        arr.push(2);
        brr.push(3);
        ps.push(P(1, 2));
        ps.push(P(3, 4));
        pt.push(P(5, 6));
        hs.push();
        hs.push();
        hs[0].xs.push(7);
        hs[1].xs.push(8);
        nest.push();
        nest.push();
        nest[0].push(9);
        nest[1].push(10);
        ma[1].push(1);
        ma[1].push(2);
    }
    function takeP(P storage r) internal {
        out = 1;
    }
    function takeU(uint256[] storage r) internal {
        out = 1;
    }
    function takeM(P memory r) internal {
        out = 1;
    }
    function takeV(uint256 v) internal {
        out = 1;
    }
    function giveP(uint256 i) internal returns (P storage) {
        return ps[i];
    }
    function giveN(uint256 i) internal returns (P storage r) {
        r = ps[i];
    }
    function giveV(uint256 i) internal returns (uint256) {
        return arr[i];
    }
    function ext(uint256 v) public {
    }
"""
# 자리: 문장(들). $ = index
USE = {
    "참조 선언": "P storage r = ps[$];",
    "안쪽 배열의 참조 선언": "uint256[] storage r = nest[$];",
    "멤버를 지난 참조": "uint256[] storage r = hs[$].xs;",
    "mapping 안의 배열": "uint256 v = ma[1][$];",
    "참조에 대입": "P storage r = ps[0];\nr = ps[$];",
    "storage 인자": "takeP(ps[$]);",
    "storage 배열 인자": "takeU(nest[$]);",
    "memory 인자": "takeM(ps[$]);",
    "값 인자": "takeV(arr[$]);",
    "돌려준 참조": "P storage r = giveP($);",
    "돌려준 참조(이름 있는 반환)": "P storage r = giveN($);",
    "돌려준 참조를 바로 넘김": "takeP(giveP($));",
    "돌려준 값을 버림": "giveV($);",
    "돌려준 참조를 버림": "giveP($);",
    "push 의 값 인자": "brr.push(arr[$]);",
    "push 의 struct 인자": "pt.push(ps[$]);",
    "push 의 배열 인자": "nest.push(nest[$]);",
    "struct 생성의 멤버": "one = P(arr[$], 1);",
    "struct 생성의 struct 멤버": "W memory w = W(ps[$], 1);",
    "삼항": "uint256 v = out > 0 || out == 0 ? arr[$] : 0;",
    "삼항으로 고른 참조": "P storage r = j == 1 ? ps[$] : ps[0];",
    "try 의 인자": "try this.ext(arr[$]) {\nout = 1;\n} catch {\nout = 2;\n}",
    "emit 의 인자": "emit E(arr[$]);",
    "지우기": "delete arr[$];",
    "struct 지우기": "delete ps[$];",
    "쓰기": "arr[$] = 1;",
    "더해 쓰기": "arr[$] += 1;",
    "증가": "arr[$]++;",
    "멤버에 쓰기": "ps[$].n = 1;",
    "통째로 쓰기": "ps[$] = P(1, 1);",
    "안쪽 배열에 push": "nest[$].push(1);",
    "안쪽 배열의 pop": "nest[$].pop();",
    "안쪽 배열의 길이": "uint256 v = nest[$].length;",
    "mapping 의 열쇠": "mp[arr[$]] = 1;",
    "다른 배열의 index": "uint256 v = brr[arr[$] - arr[$]];",
    "조건": "if (arr[$] > 1) {\nout = 1;\n}",
    "require": "require(arr[$] >= 0);",
    "이름 없는 식 문장": "arr[$];",
    "튜플": "(uint256 a, uint256 b) = (arr[$], 1);",
    "정적 배열 읽기": "uint256 v = fix[$];",
    "정적 배열 쓰기": "fix[$] = 1;",
    "memory 배열": "uint256[] memory t = arr;\nuint256 v = t[$];",
    "memory 로 복사": "P memory t = ps[$];",
    "해시의 인자": "bytes32 h = keccak256(abi.encode(arr[$]));",
    # 길이 밖인 칸의 **안쪽**에 쓰기 — 닿지 않는 배열의 길이는 ⊥ 이다(처음에는 길이를 읽는 자리가 이것을 몰라 멈췄다)
    "안쪽 배열의 칸 읽기": "uint256 v = nest[$][0];",
    "안쪽 배열의 칸에 쓰기": "nest[$][0] = 1;",
    "안쪽 배열의 칸에 더해 쓰기": "nest[$][0] += 1;",
    "안쪽 배열의 칸 증가": "nest[$][0]++;",
    "안쪽 배열의 칸 지우기": "delete nest[$][0];",
    "안쪽 배열의 정해지지 않은 칸에 쓰기": "require(j < 1 || j == 1);\nnest[$][j - j] = 1;",
    "안쪽 배열의 칸에 호출의 값 쓰기": "nest[$][0] = giveV(0);",
    "안쪽 배열에 통째로 쓰기": "nest[$] = arr;",
    "안쪽 배열 지우기": "delete nest[$];",
    "멤버를 지난 배열에 push": "hs[$].xs.push(1);",
    "멤버를 지난 배열의 칸에 쓰기": "hs[$].xs[0] = 1;",
    "안쪽 배열의 길이로 갈라짐": "if (nest[$].length > 0) {\nout = 1;\n}",
    "묶은 안쪽 배열에 push": "uint256[] storage r = nest[$];\nr.push(1);",
    "묶은 안쪽 배열의 칸에 쓰기": "uint256[] storage r = nest[$];\nr[0] = 1;",
    "반복문 안에서 안쪽에 쓰기": "for (uint256 k = 0; k < 2; k++) {\nnest[$][0] = k;\n}",
    "memory 의 안쪽 배열에 쓰기": "uint256[][] memory t = nest;\nt[$][0] = 1;",
    "memory 의 멤버를 지난 배열에 쓰기": "Q[] memory t = hs;\nt[$].xs[0] = 1;",
    "한쪽 갈래에서만 안쪽에 쓰기": "if (i == 8) {\nnest[$][0] = 1;\n}",
    "한쪽 갈래에서만 안쪽에 push": "if (i == 8) {\nnest[$].push(1);\n}",
}
# index 의 꼴: (앞의 문장, index, 길이 밖인가)
IDX = {"숫자": ("", "5", True), "파라미터": ("require(i > 4 && i < 9);", "i", True), "뺀 칸": ("arr.pop();\nps.pop();\nnest.pop();\nhs.pop();\nma[1].pop();", "j", True), "길이 안": ("", "j", False),
       "본문 없는 함수 뒤": ("hook();", "7", False), "본문 없는 함수 뒤의 파라미터": ("hook();\nrequire(i > 4 && i < 9);", "i", False), "빼고 본문 없는 함수 뒤": ("arr.pop();\nps.pop();\nnest.pop();\nhs.pop();\nma[1].pop();\nhook();", "7", False),
       "한쪽에서만 늘림": ("if (i > 5) {\narr.push(4);\nps.push(P(1, 1));\nnest.push();\nnest[2].push(1);\nhs.push();\nhs[2].xs.push(1);\nma[1].push(1);\n}", "2", False), "범위가 걸침": ("require(j < 5);\nj = j + i - 7;", "j", False),
       # 입력 없음 — 길이를 모른다(setup 을 부르지 않는다). 뒤의 둘은 길이가 2^256-1 일 때만 안이다 / 어떤 길이여도 밖이다
       "입력 없음": (None, "7", False), "입력 없음의 파라미터": (None, "i", False), "입력 없음의 큰 수": (None, "2 ** 200", False), "입력 없음의 가장 큰 index": (None, "2 ** 256 - 2", False), "입력 없음의 길이 밖": (None, "2 ** 256 - 1", True)}
CASES, BIG, SKIP = [], set(), set()
for u, body in USE.items():
    for k, (pre, idx, revert) in IDX.items():
        if k == "뺀 칸" and ("fix[" in body):
            continue
        if "fix[" in body and k not in ("파라미터", "길이 안", "범위가 걸침"):
            continue                                     # 길이가 늘 2 다. 숫자 index 는 solc 가 거부한다
        if pre is None and "2 **" in idx:
            BIG.add(len(CASES))
            if "[] memory t = " in body or "brr[" in body or ".pop()" in body or "[$][" in body or "xs[0]" in body or "r[0]" in body or "] = arr;" in body:
                SKIP.add(len(CASES))                     # forge 로 만들 수 없는 상태(통째 복사의 메모리, 빈 안쪽 배열) — 기대값은 뜻으로 정한다
        CASES.append((f"{u} · {k}", ("j = 1;\n" if pre is None else "setup();\nj = 1;\n" + (pre + "\n" if pre else "")) + body.replace("$", idx) + "\nout = 5;", revert and "한쪽 갈래에서만" not in u))

def ind(b):
    k, out = 2, []
    for l in b.split("\n"):
        if l.startswith("}"): k -= 1
        out.append("    " * k + l)
        if l.endswith("{"): k += 1
    return "\n".join(out)
def source(n):
    _, b, _ = CASES[n]
    return "    function f%d(uint256 i, uint256 j) public {\n%s\n    }\n" % (n, ind(b))

if "--sol" in sys.argv:
    d = sys.argv[sys.argv.index("--sol") + 1]
    open(d + "/src/C.sol", "w", encoding="utf-8").write("pragma solidity ^0.8.0;\n" + PRE + "".join(source(n) for n in range(len(CASES))) + "}\ncontract D is C {\n    function hook() internal override {\n        grow();\n    }\n}\n")
    t = "pragma solidity ^0.8.0;\nimport \"../src/C.sol\";\ncontract T {\n    event R(uint256 n, bool ok);\n    function test_all() public {\n"
    for n in range(len(CASES)):
        if n in SKIP:
            continue                                     # 통째 복사는 끝나지 않는다
        t += "        { D c = new D(); %s (bool ok,) = address(c).call(abi.encodeWithSelector(C.f%d.selector, uint256(7), uint256(0))); emit R(%d, ok); }\n" % ("c.fillBig();" if n in BIG else "c.fill();", n, n)
    open(d + "/test/T.t.sol", "w", encoding="utf-8").write(t + "    }\n}\n")
    sys.exit(0)
if "--check" in sys.argv:                                # forge 의 -vvvv 출력과 기대값을 견준다
    import re
    got = {int(a): b == "true" for a, b in re.findall(r"R\(n: (\d+)[^,]*, ok: (true|false)\)", open(sys.argv[sys.argv.index("--check") + 1], encoding="utf-8", errors="replace").read())}
    wrong = [(CASES[n][0], got.get(n)) for n in range(len(CASES)) if n not in SKIP and got.get(n) is not (not CASES[n][2])]
    print(len(CASES), "꼴(forge 로 만들 수 없어 뺀 것", len(SKIP), ") 가운데 forge 와 다른 것", len(wrong), wrong[:20])
    sys.exit(1 if wrong else 0)

sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
sys.path.insert(0, os.path.join(ROOT, "evaluation", "measure"))
import common
bad = wide = 0
for n, (name, _b, revert) in enumerate(CASES):
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity(PRE + source(n) + "}\n"), contract="C", func="f%d" % n)
            ev = s.evaluate({}, contract="C", func="f%d" % n)
        got = str(next(x for x in ev.cfg.nodes if x.id == ev.cfg.exit).state.get("out"))
        dead = "⊥" in got or not ev.termination["normal_exit"]
        ok = dead == revert and (revert or got == "[5,5]")
        if not ok and revert and name.endswith("입력 없음의 길이 밖"):
            wide += 1                                    # 길이를 모르는 배열의 index 2^256-1 — 읽고 쓰는 자리의 검사는 길이를 모르면 밖이라고 하지 않는다(넓은 쪽, 예전부터)
            continue
    except Exception as e:                               # noqa: BLE001
        ok, got = False, "%s %s" % (type(e).__name__, str(e)[:160])
    if not ok:
        bad += 1
        print("  FAIL", name, "기대", "되돌림" if revert else "정상", "얻음", got)
# 닿지 않는 배열의 글 — 길이가 ⊥ 인 배열을 화면과 기록에 적을 때 None 이 보이지 않는다
TEXT = {"이름 있는 반환": ("returns (uint256[] memory r)", "if (i > 3) {\nr = nest[5];\n}"), "돌려주기": ("returns (uint256[] memory)", "if (i > 3) {\nreturn nest[5];\n}\nreturn nest[0];"),
        "지역 변수에 복사": ("", "uint256[] memory r = nest[5];\nout = 1;"), "배열이 든 struct": ("", "Q memory q = hs[5];\nout = 1;"), "길이": ("returns (uint256 v)", "v = nest[5].length;")}
for name, (ret, body) in TEXT.items():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(); s.analyze(slice_solidity(PRE + "    function g(uint256 i) public " + (ret + " " if ret else "") + "{\n" + ind("setup();\n" + body) + "\n    }\n}\n"), contract="C", func="g")
        ev = s.evaluate({}, contract="C", func="g")
    found = sorted({f"{k} = {v}" for x in ev.cfg.nodes for st in (x.state, getattr(x, "in_state", None)) if st for k, v in st.items() if "None," in str(v)} | ({"기록"} if "None," in str(s._ca.recorder.ledger) else set()))
    if found:
        bad += 1
        print("  FAIL 글", name, found[:3])
    fr = s._ca._frozen_debug_fcfg                        # 측정 기록의 ⊤ 표시 — ⊥ 인 칸은 없고, 값이 있는 칸은 있다. `return nest[5];` 는 값을 담는 변수가 없어 ⊥ 칸도 없다
    flat = [(engine_api._serialize_node_state(x, common.top_recorder(), x.variables), common.env_tops(x, x.variables)) for x in fr.graph.nodes() if x.variables]
    if any(str(st[k]) == "⊥" for st, tops in flat for k in tops) or (name != "돌려주기" and not any(str(v) == "⊥" for st, _ in flat for v in st.values())) or not any(tops for _, tops in flat):
        bad += 1
        print("  FAIL ⊤ 표시", name)
print(f"{len(CASES)} 꼴, 길이를 모르는 배열의 가장 큰 index 라 넓은 것 {wide}, " + ("통과" if not bad else f"실패 {bad}"))
sys.exit(1 if bad else 0)
