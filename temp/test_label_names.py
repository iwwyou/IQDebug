"""(2026-12-17, KNOWN_ISSUES I73) 칸 도출은 이름에 기대지 않는다 — 부른 함수의 쓰기 키를 부른 쪽 이름으로 옮길 때, 인자의 이름이 다른 파라미터의 이름과 엇갈려도 이름만 다른 같은 코드와
같은 칸·entryKey·distinctFrom 이 나온다. 예전엔 이름을 하나씩 차례로 바꿔 `w(b, a)` 의 쓰기 `d[a][b]` 가 `d[a][a]` 가 되고, "앞에서 쓴 칸을 키로 읽는다" 를 알아보지 못해 전체 칸 `z` 가 빠졌다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_label_names.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
import engine_api
from Dependencies.main import slice_solidity
H = """contract C {
    mapping(uint256 => mapping(uint256 => uint256)) d;
    mapping(uint256 => mapping(uint256 => mapping(uint256 => uint256))) e;
    mapping(uint256 => uint256) z;
    uint256 x;
    function w(uint256 a, uint256 b) internal {
        d[a][b] = 1;
    }
    function w3(uint256 a, uint256 b, uint256 c) internal {
        e[a][b][c] = 1;
    }
    function wp(uint256 a, uint256 ab) internal {
        d[a][ab] = 1;
    }
    function outer(uint256 a, uint256 b) internal {
        w(b, a);
    }
    function f(%s) public {
        %s
        x = %s;
    }
}
"""
# 이름, f 의 파라미터 수, 본문(P0, P1, … 은 f 의 파라미터), 읽는 식, 파라미터 이름(엇갈리는 것), 앞에서 쓴 칸을 읽는가
S = [("둘이 엇갈림", 2, "w(P1, P0);", "z[d[P1][P0]]", ("a", "b"), True), ("둘이 엇갈림, 다른 칸", 2, "w(P1, P0);", "z[d[P0][P1]]", ("a", "b"), False),
     ("셋이 도는 것", 3, "w3(P1, P2, P0);", "z[e[P1][P2][P0]]", ("a", "b", "c"), True), ("셋이 도는 것, 다른 칸", 3, "w3(P1, P2, P0);", "z[e[P0][P1][P2]]", ("a", "b", "c"), False),
     ("앞부분이 같은 이름", 2, "wp(P1, P0);", "z[d[P1][P0]]", ("a", "ab"), True), ("앞부분이 같은 이름, 거꾸로", 2, "wp(P1, P0);", "z[d[P1][P0]]", ("ab", "a"), True),
     ("두 파라미터를 함께 쓰는 식", 2, "w(P0 + P1, P0);", "z[d[P0 + P1][P0]]", ("a", "b"), True), ("두 파라미터를 함께 쓰는 식, 거꾸로", 2, "w(P0 + P1, P0);", "z[d[P0 + P1][P0]]", ("b", "a"), True),
     ("두 겹 호출", 2, "outer(P0, P1);", "z[d[P1][P0]]", ("a", "b"), True), ("두 겹 호출, 다시 엇갈림", 2, "outer(P1, P0);", "z[d[P0][P1]]", ("a", "b"), True)]


def slots(names, body, read):
    put = lambda t: re.sub(r"P(\d)", lambda m: names[int(m[1])], t)
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(H % (", ".join("uint256 " + n for n in names), put(body), put(read))), contract="C", func="f")
        st = s.structure(contract="C", func="f")
    back = lambda t: None if t is None else re.sub(r"(?<![\w$])(%s)(?![\w$])" % "|".join(sorted(names, key=len, reverse=True)), lambda m: "P%d" % names.index(m[1]), t)
    return sorted((back(k.key), back(k.entryKey) or "", sorted([back(p), back(q)] for p, q in k.distinctFrom or [])) for k in st.debug_slots)


fails = 0
for nm, n, body, read, names, wrote in S:
    got, want = slots(names, body, read), slots(tuple("pqr"[:n]), body, read)
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 23) 앞에서 쓴 칸(d[..] = 1)을 열쇠로 읽으면 쓴 값 1 을 따라 이름 칸 z[1](DECISIONS 55 1층·3층),
    #   겹칠 수 있는 다른 칸을 읽으면 열쇠에 이름이 없어 전체 칸 z. 이름 불변(I73)은 got == want 가 본다.
    ok = got == want and (("z[1]", "", []) in want and ("z", "", []) not in want if wrote else ("z", "", []) in want)
    fails += not ok
    print("%s %s%s" % ("PASS" if ok else "FAIL", nm, "" if ok else " — %s, 다른 이름으로는 %s" % (got, want)))
print("ALL PASSED %d" % len(S) if not fails else "FAILED %d / %d" % (fails, len(S)))
sys.exit(bool(fails))
