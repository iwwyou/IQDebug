# -*- coding: utf-8 -*-
"""(2026-12-17, DECISIONS C-42, KNOWN_ISSUES I51) 조건식 안 호출은 실제 실행처럼 왼쪽부터, 필요할 때만, 한 번 실행된다.

기대값은 Solidity 실행을 손으로 따라간 값이다. 문자열 = 엔진의 구간과 정확히 같음, 정수 = 그 값을 담음(루프는 넓혀져 정확할 수 없다),
"⊥" = 늘 revert. 실제 EVM 값은 forge 로 잰다(C-18):
  test_cond_calls.py --forge DIR    경우마다 입력 끝값으로 실행해 "EVM 경우 x0 t0 ok x t" 를 찍는 forge 시험을 만든다
  test_cond_calls.py --evm LOG      그 출력을 읽어 실제 값이 엔진 구간에 드는지까지 본다"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAILS, RECAP = [], []
LIB = """    struct S {
        uint256 n;
    }
    struct Set {
        uint256[] vals;
        mapping(uint256 => uint256) idx;
    }
    uint256 x;
    uint256 public t;
    S s;
    mapping(uint256 => uint256) m;
    uint256[3] a;
    Set set;
    function inc() internal returns (bool) {
        t += 1;
        return true;
    }
    function dec() internal returns (uint256) {
        t -= 1;
        return t;
    }
    function id(uint256 z) internal pure returns (uint256) {
        return z;
    }
    function sub(uint256 p, uint256 q) internal pure returns (uint256) {
        return p - q;
    }
    function pick(uint256 z) internal returns (uint256) {
        return z == 1 ? dec() : id(3);
    }
    function fail() internal pure returns (bool) {
        require(false);
        return true;
    }
    function bad() internal pure returns (uint256) {
        require(false);
        return 1;
    }
    function touch(uint256 i, uint256 k) internal returns (bool) {
        if (i == k) {
            t += 1;
        }
        return true;
    }
    function bumpS() internal returns (bool) {
        s.n += 1;
        return true;
    }
    function bumpM(uint256 k) internal returns (uint256) {
        m[k] += 1;
        return m[k];
    }
    function bumpA(uint256 k) internal returns (uint256) {
        a[k] += 1;
        return a[k];
    }
    function bumpP(S memory p) internal pure returns (bool) {
        p.n += 1;
        return true;
    }
    function add(Set storage q, uint256 v) internal returns (bool) {
        if (q.idx[v] == 0) {
            q.vals.push(v);
            q.idx[v] = q.vals.length;
            return true;
        }
        return false;
    }
    function readM(uint256 k) internal view returns (uint256) {
        return m[k];
    }
"""
MAX = 2 ** 256 - 1
I = "        "
CASES = [  # 이름, x, t, 본문 줄들, 출구 x, 출구 t — None 은 보지 않는다
    ("호출 결과로는 좁히지 않고 변수 쪽만 좁힌다", (0, 10), (0, 0), ["require(id(3) < x);"], "[4,10]", None),
    # (v23 사본, 검증 승인 2026-12-23) t 를 한 갈래에서만 쓰면 다른 갈래의 t 는 진입 값 = ⊤(56) — 지역 y(0 시작)를 거쳐 같은 갈래 판정을 본다
    ("쓰지 않는 호출은 예전과 같다", (0, 10), (0, 0), ["uint256 y = 0;", "if (id(x) > 0) {", "    y = 1;", "}", "t = y;"], None, "[0,1]"),
    ("두 호출 모두 한 번씩", (1, 1), (0, 0), ["require(inc() && inc());"], None, "[2,2]"),
    ("앞의 쓰기를 뒤의 식이 읽는다", (1, 1), (0, 0), ["require(inc() && t == 1);"], None, "[1,1]"),
    ("앞에서 읽은 값은 쓰기 전 값", (1, 1), (0, 0), ["require(t == 0 && inc());"], None, "[1,1]"),
    ("앞의 호출이 읽은 값도 쓰기 전 값", (1, 1), (0, 0), ["require(id(t) == 0 && inc());"], None, "[1,1]"),
    ("&& 앞이 거짓이면 실행하지 않는다", (1, 1), (0, 0), ["if (x > 5 && inc()) {", "    x = 9;", "}"], "[1,1]", "[0,0]"),
    ("|| 앞이 참이면 실행하지 않는다", (1, 1), (0, 0), ["require(x == 1 || inc());"], None, "[0,0]"),
    ("비교에 섞인 호출", (0, 0), (0, 0), ["require(inc() == true);"], None, "[1,1]"),
    ("부정", (0, 0), (0, 0), ["if (!inc()) {", "    x = 9;", "}"], None, "[1,1]"),
    ("값이 모름이어도 쓰기는 쓰기", (1, 1), (0, MAX - 1), ["require(inc() && t == 5);"], None, "[5,5]"),
    ("비운 칸에 쓰는 호출", (1, 1), None, ["require(inc() && t == 5);"], None, "[5,5]"),
    ("중첩된 &&", (1, 1), (0, 0), ["require((inc() && t == 1) && (inc() && t == 2));"], None, "[2,2]"),
    ("오른쪽이 늘 revert — 단락 경로만 남는다", (0, 10), (0, 0), ["require(x == 0 || fail());"], "[0,0]", None),
    ("왼쪽이 늘 revert — 오른쪽은 실행되지 않는다", (0, 0), (5, 5), ["require(bad() > dec());"], "⊥", "⊥"),
    # 이항 연산은 오른쪽이 먼저 실행된다(forge 실측, LOG_impl I-179)
    ("비교의 왼쪽은 호출 뒤의 값", (0, 0), (5, 5), ["require(t == dec());", "x = t;"], "[4,4]", "[4,4]"),
    ("비교의 왼쪽은 호출 뒤의 값, if", (0, 0), (5, 5), ["if (t > dec()) {", "    x = 1;", "} else {", "    x = 2;", "}"], "[2,2]", "[4,4]"),
    ("비교의 오른쪽은 호출 앞의 값", (0, 0), (5, 5), ["if (dec() < t) {", "    x = 1;", "} else {", "    x = 2;", "}"], "[1,1]", "[4,4]"),
    ("산술 양쪽의 호출", (0, 0), (5, 5), ["require(dec() * 100 + t == 405);", "x = 1;"], "[1,1]", "[4,4]"),
    ("비교 양쪽의 호출", (0, 0), (5, 5), ["require(dec() * 2 == dec() + 2);", "x = 1;"], "[1,1]", "[3,3]"),
    # 조건이 아닌 문장
    ("문장의 && 오른쪽, 실행됨", (9, 9), (0, 0), ["bool ok = x > 5 && inc();", "require(ok);"], None, "[1,1]"),
    ("문장의 && 오른쪽, 실행 안 됨", (1, 1), (0, 0), ["bool ok = x > 5 && inc();", "require(!ok);"], None, "[0,0]"),
    ("삼항 — 한 갈래의 쓰기만", (1, 1), (5, 5), ["uint256 y = x == 1 ? dec() : id(3);", "x = y;"], "[4,4]", "[4,4]"),
    ("삼항 — 조건을 모르면 쓰기를 합친다", (0, 1), (5, 5), ["uint256 y = x == 1 ? dec() : id(3);", "x = y;"], "[3,4]", "[4,5]"),
    ("삼항 — 두 갈래 모두 늘 revert", (0, 1), (5, 5), ["uint256 y = x == 1 ? bad() : bad();", "x = y;"], "⊥", "⊥"),
    ("삼항 — 한 갈래만 늘 revert", (0, 1), (5, 5), ["uint256 y = x == 1 ? bad() : id(3);", "x = y;"], "[3,3]", None),
    # 식을 평가하는 동안 환경이 합쳐져도, 먼저 잡아 둔 왼쪽 변수에 값이 들어간다 (turn1 에서 잡힌 결함)
    ("선언 bool = && — 실행됐을 수도", (4, 6), (0, 0), ["bool ok = x > 5 && inc();", "x = ok ? 1 : 0;"], "[0,1]", "[0,1]"),
    ("선언 bool = && — 실행됨", (9, 9), (0, 0), ["bool ok = x > 5 && inc();", "x = ok ? 1 : 0;"], "[1,1]", "[1,1]"),
    ("선언 bool = || — 실행됐을 수도", (4, 6), (0, 0), ["bool ok = x > 5 || inc();", "x = ok ? 1 : 0;"], "[1,1]", "[0,1]"),
    ("선언 bool = && — 왼쪽도 호출", (4, 6), (0, 0), ["bool ok = id(x) > 5 && inc();", "x = ok ? 1 : 0;"], "[0,1]", "[0,1]"),
    ("선언 bool = || — 왼쪽도 호출", (4, 6), (0, 0), ["bool ok = id(x) > 5 || inc();", "x = ok ? 1 : 0;"], "[1,1]", "[0,1]"),
    ("대입 = 삼항", (0, 1), (5, 5), ["x = x == 1 ? dec() : id(3);"], "[3,4]", "[4,5]"),
    ("삼항이 쓰는 변수에 대입", (0, 1), (5, 5), ["t = x == 1 ? dec() : id(3);"], None, "[3,4]"),
    ("복합 대입 += 삼항", (0, 1), (5, 5), ["uint256 y = 1;", "y += x == 1 ? dec() : id(3);", "x = y;"], "[4,5]", "[4,5]"),
    ("한 갈래만 늘 revert — 상태가 남는다", (0, 1), (5, 5), ["uint256 y = x == 1 ? bad() : id(3);", "t = t + y;"], None, "[8,8]"),
    ("튜플 선언", (0, 1), (5, 5), ["(uint256 y, bool ok) = (x == 1 ? dec() : id(3), x > 5 || inc());", "x = y + (ok ? 1 : 0);"], "[4,5]", "[5,6]"),
    ("튜플 대입", (0, 1), (5, 5), ["uint256 y;", "(x, y) = (x == 1 ? dec() : id(3), 2);", "x = x + y;"], "[5,6]", "[4,5]"),
    ("struct 칸 = 삼항", (0, 1), (5, 5), ["s.n = x == 1 ? dec() : id(3);", "x = s.n;"], "[3,4]", "[4,5]"),
    ("memory 칸 = 삼항", (0, 1), (5, 5), ["S memory p = S(0);", "p.n = x == 1 ? dec() : id(3);", "x = p.n;"], "[3,4]", "[4,5]"),
    ("인자 = 삼항", (0, 1), (5, 5), ["x = id(x == 1 ? dec() : id(3));"], "[3,4]", "[4,5]"),
    ("둘째 인자가 환경을 합쳐도 첫 인자는 그대로", (0, 1), (5, 5), ["x = sub(t, x == 1 ? dec() : id(3));"], "[1,2]", "[4,5]"),
    ("return 삼항", (0, 1), (5, 5), ["x = pick(x);"], "[3,4]", "[4,5]"),
    ("조건 안의 삼항", (0, 0), (5, 5), ["require((x == 1 ? dec() : id(3)) == 3);"], None, "[5,5]"),
    # 루프
    ("while 조건은 반복마다 한 번", (0, 0), (3, 3), ["while (dec() > 0) {", "    x += 1;", "}"], 2, 0),
    ("for 조건", (0, 0), (3, 3), ["for (uint256 i = 0; dec() > 0; i++) {", "    x += 1;", "}"], 2, 0),
    ("do-while 조건", (0, 0), (3, 3), ["do {", "    x += 1;", "} while (dec() > 0);"], 3, 0),
    ("중첩 루프 안의 조건 호출", (0, 0), (6, 6), ["for (uint256 i = 0; i < 2; i++) {", "    while (dec() > 3) {", "        x += 1;", "    }", "}"], 2, 2),
    ("둘째 방문부터 쓴다", (0, 0), (0, 0), ["for (uint256 i = 0; i < 3 && touch(i, 1); i++) {", "    x += 1;", "}"], 3, 1),
    ("첫 방문에만 쓴다", (0, 0), (0, 0), ["for (uint256 i = 0; i < 3 && touch(i, 0); i++) {", "    x += 1;", "}"], 3, 1),
    ("루프 안 if 의 조건 호출", (0, 0), (0, 0), ["for (uint256 i = 0; i < 3; i++) {", "    if (touch(i, 2) && i == 2) {", "        x += 1;", "    }", "}"], 1, 1),
    # 쓰는 곳의 꼴
    ("struct 칸", (0, 0), (0, 0), ["s.n = 0;", "require(bumpS() && s.n == 1);", "x = s.n;"], "[1,1]", None),
    ("mapping 칸", (7, 7), (0, 0), ["m[7] = 0;", "require(bumpM(x) == 1);", "t = m[7];"], None, "[1,1]"),
    ("배열 칸", (0, 0), (0, 0), ["a[1] = 0;", "require(bumpA(1) == 1 && a[1] == 1);", "x = a[1];"], "[1,1]", None),
    ("호출이 index 에 든 식", (0, 0), (0, 0), ["m[1] = 4;", "require(m[t + (inc() ? 1 : 0)] == 4);"], None, "[1,1]"),
    ("memory 인자", (0, 0), (0, 0), ["S memory p = S(0);", "require(bumpP(p) && p.n == 1);", "x = p.n;"], "[1,1]", None),
    ("집합에 넣기", (0, 0), (0, 0), ["delete set.vals;", "set.idx[7] = 0;", "if (add(set, 7)) {", "    x = 1;", "} else {", "    x = 2;", "}", "t = set.vals.length;"], "[1,1]", "[1,1]"),
    ("집합에 두 번 넣기", (0, 0), (0, 0), ["delete set.vals;", "set.idx[7] = 0;", "require(add(set, 7) && !add(set, 7));", "t = set.vals.length;"], None, "[1,1]"),
    ("읽기만 하는 호출", (3, 3), (0, 0), ["m[3] = 8;", "require(readM(x) == 8 && readM(x) > t);", "t = m[3];"], None, "[8,8]"),
]

ABSTRACT = [  # 구현 없는 내부 함수 u() — 상태를 모름으로 요약한다(D2-37). 배포할 수 없어 forge 대조는 없다
    ("구현 없는 호출 뒤의 정제가 남는다", (1, 1), (3, 3), ["require(u() && t == 5);"], None, "[5,5]"),
    ("구현 없는 호출도 && 앞이 거짓이면 실행하지 않는다", (1, 1), (3, 3), ["if (x > 5 && u()) {", "    x = t;", "}"], "[1,1]", "[3,3]"),
]


def source(name, body, abstract=False):
    if abstract:
        return source(name, body).replace("contract ", "abstract contract ", 1).replace(
            "    function inc()", "    function u() internal virtual returns (bool);\n    function inc()", 1)
    return "contract %s {\n%s    function f() public {\n%s\n    }\n}" % (name, LIB, "\n".join(I + b for b in body))


def ends(x, t, body, abstract=False, need=()):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st = s.analyze(slice_solidity(source("C", body, abstract)), contract="C", func="f")
        v = {k: {"t": "interval", "lo": str(r[0]), "hi": str(r[1])} for k, r in (("x", x), ("t", t))
             if r is not None and any(d.key == k for d in st.debug_slots)}
        gone = [k for k, r in (("x", x), ("t", t)) if r is not None and k in need and k not in v]
        if gone:                                      # 넣은 값이 엔진에 닿지 않으면 기대값과 견줄 수 없다
            raise RuntimeError("입력 칸이 없다: %s" % gone)
        ev = s.evaluate(v, contract="C", func="f")
    RECAP.append(getattr(s._ca, "_callee_recaptured", None))
    bad = [d.message for d in ev.diagnostics if d.severity == "error"]
    if bad:
        raise RuntimeError("입력 오류: %s" % bad)
    e = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    return e.get("x"), e.get("t")


def holds(want, got):
    if want is None:
        return True
    if isinstance(want, str):
        return want == got
    m = re.fullmatch(r"\[(\d+),(\d+)\]", got or "")
    return bool(m) and int(m.group(1)) <= want <= int(m.group(2))


def forge_source():
    out = ["// SPDX-License-Identifier: MIT", "pragma solidity ^0.8.0;", "// temp/test_cond_calls.py --forge 가 만든 파일 — 손으로 고치지 않는다"]
    calls = []
    for i, (nm, x, t, body, _wx, _wt) in enumerate(CASES):
        out.append(source("K%d" % i, body)[:-1] + "    function setIn(uint256 x0, uint256 t0) external {\n        x = x0;\n        t = t0;\n    }\n"
                   "    function get() external view returns (uint256, uint256) {\n        return (x, t);\n    }\n}")
        ts = sorted(set(t)) if t is not None and t[1] < MAX - 1 else [0, 4, 9]
        calls += ["        go(%d, address(new K%d()), %d, %d);" % (i, i, x0, t0) for x0 in sorted(set(x)) for t0 in ts]
    out.append("""interface IK {
    function setIn(uint256 x0, uint256 t0) external;
    function f() external;
    function get() external view returns (uint256, uint256);
}
contract CondCallsTest {
    function say(string memory k, uint256 a, uint256 b, uint256 c) internal view {
        (bool r, ) = address(0x000000000000000000636F6e736F6c652e6c6f67).staticcall(abi.encodeWithSignature("log(string,uint256,uint256,uint256)", k, a, b, c));
        r;
    }
    function go(uint256 i, address k, uint256 x0, uint256 t0) internal {
        IK(k).setIn(x0, t0);
        (bool ok, ) = k.call(abi.encodeWithSignature("f()"));
        (uint256 x, uint256 t) = IK(k).get();
        say("IN", i, x0, t0);
        say(ok ? "OK" : "REVERT", i, x, t);
    }
    function test_all() public {
%s
    }
}""" % "\n".join(calls))
    return "\n".join(out) + "\n"


def main():
    if "--forge" in sys.argv:
        d = sys.argv[sys.argv.index("--forge") + 1]
        os.makedirs(os.path.join(d, "test"), exist_ok=True)
        with open(os.path.join(d, "test", "CondCalls.t.sol"), "w", encoding="utf-8", newline="\n") as f:
            f.write(forge_source())
        return
    evm = {}
    if "--evm" in sys.argv:                           # "OK|REVERT i x t"
        for m in re.finditer(r"\b(OK|REVERT) (\d+) (\d+) (\d+)", open(sys.argv[sys.argv.index("--evm") + 1], encoding="utf-8").read()):
            evm.setdefault(int(m.group(2)), []).append((m.group(1) == "OK", int(m.group(3)), int(m.group(4))))
        assert set(evm) == set(range(len(CASES))), "EVM 결과가 빠진 경우: %s" % sorted(set(range(len(CASES))) - set(evm))
    for i, (nm, x, t, body, wx, wt) in enumerate(CASES + ABSTRACT):
        try:
            # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 다 27) 쓰기만 하는 x·t 는 칸이 아니다(DECISIONS 56). 기대가 정확한 구간 글이면
            #   입력이 엔진에 닿지 않을 때 값이 ⊤ 로 바뀌어 기대와 어긋나므로 need 없이도 드러난다 — need 는 정확한 글이 아닌 기대에만 둔다.
            got = ends(x, t, body, i >= len(CASES), [k for k, w in (("x", wx), ("t", wt)) if w is not None and w != "⊥" and not (isinstance(w, str) and w.startswith("["))])
        except Exception as e:                        # noqa: BLE001
            got = ("%s: %s" % (type(e).__name__, str(e)[:160]),) * 2
        bad = [] if holds(wx, got[0]) and holds(wt, got[1]) else ["기대 %s" % ((wx, wt),)]
        for ok, ex, et in evm.get(i, ()):             # 정상으로 끝난 실제 실행의 값은 구간 안이어야 한다
            if ok and not (holds(ex, got[0]) and holds(et, got[1])):
                bad.append("EVM x=%d t=%d" % (ex, et))
        print(("FAIL " if bad else "PASS ") + nm + ("  — got %s, %s" % (got, "; ".join(bad)) if bad else ""))
        FAILS.extend([nm] if bad else [])
    if any(RECAP):
        FAILS.append("recaptured")
        print("FAIL 같은 자리를 두 번 기록했다", RECAP)
    print("ALL PASSED %d" % len(CASES + ABSTRACT) if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
