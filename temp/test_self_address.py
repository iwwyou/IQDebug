"""(2026-12-17 사용자 결정, KNOWN_ISSUES I46) address(this) 의 기본 주소는 실제 주소와 겹치지 않는 상수(Domain.AddressSet.THIS_ADDRESS)다. 예전 번호 1 은 실제 주소
0x…01(ecrecover precompile)과 같은 주소가 되어 `address(this) == address(1)` 이 참이고 두 열쇠가 한 칸이었다. 기대값은 forge(--forge·--read 는 test_language_gaps 와 같다).
this 의 실제 값은 배포마다 다르므로 정수로 바꾸면 모름이다. 입력 칸에는 `this` 로 넣고 `0x1`·`1`·정수 1 은 실제 주소 1 이다. 케이스의 번호 1(addresses.self)은 engine_values.for_engine 이 옮긴다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_self_address.py"""
import contextlib, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path[:0] = [str(root), str(root / "evaluation/Dataset"), str(pathlib.Path(__file__).resolve().parent)]
import test_language_gaps as G
import re
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Base {
}
contract C is Base {
    uint256 x;
    address owner;
    mapping(address => uint256) bal;
    address constant ONE = 0x0000000000000000000000000000000000000001;
    function who() external view returns (uint256) {
        return msg.sender == address(this) ? 1 : msg.sender == address(1) ? 2 : 3;
    }
    function f(uint256 i, uint256[] memory q, bytes memory d) public {
"""
G.H = H
S = [("this 와 address(1)", ["x = address(this) == address(1) ? 1 : 2;"], True), ("두 열쇠는 다른 칸", ["bal[address(this)] = 3;", "bal[address(1)] = 4;", "x = bal[address(this)] * 10 + bal[address(1)];"], True),
     ("this.f() 의 msg.sender", ["x = this.who();"], True), ("address(1) 의 값", ["x = uint160(address(1));"], True), ("this 의 값은 모름", ["x = uint160(address(this)) > 0 ? 5 : 6;"], False),
     ("상수로 적은 주소 1", ["x = ONE == address(this) ? 1 : ONE == address(0x1) ? 2 : 3;"], True), ("변수에 담은 this", ["owner = address(this);", "x = owner == address(1) ? 1 : owner == address(this) ? 2 : 3;"], True),
     ("지운 칸", ["bal[address(1)] = 9;", "delete bal[address(this)];", "x = bal[ONE];"], True)]
WANT = [[2, 2], [34, 34], [1, 1], [1, 1], [5, 5], [2, 2], [2, 2], [9, 9]]      # forge — [i = 0, i = 1]
G.S, G.WANT = S, WANT


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def run(body, values):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession(); s.analyze(slice_solidity(H + "".join("        %s\n" % l for l in body) + "    }\n}\n"), contract="C", func="f")
        ev = s.evaluate(_v23_drop(s, values, {"x"}), contract="C", func="f")
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state, [d.message for d in ev.diagnostics]


def main():
    from Domain.AddressSet import AddressSet, THIS_ADDRESS as T
    from engine_values import case_key, for_engine
    fails = [0]

    def check(nm, ok, extra=""):
        fails[0] += not ok
        print("%s %s%s" % ("PASS" if ok else "FAIL", nm, "" if ok else " — %s" % (extra,)))
    for (nm, ls, exact), want in zip(S, WANT):
        st, dg = run(ls, {})
        m = re.fullmatch(r"\[(\d+),(\d+)\]", str(st.get("x")))
        check(nm, bool(m) and not dg and all(int(m[1]) <= w <= int(m[2]) for w in want) and (not exact or m[1] == m[2]), (st.get("x"), want, dg))
    A, iv = lambda v: {"t": "address", "id": v}, lambda n: {"t": "interval", "lo": str(n), "hi": str(n)}
    cmp_ = ["x = owner == address(this) ? 1 : owner == address(1) ? 2 : 3;"]
    for v, w in (("this", 1), (" this ", 1), ("0x1", 2), ("1", 2), (1, 2), (T, 1), ("0x2", 3)):
        st, dg = run(cmp_, {"owner": A(v)})
        check("입력 %r" % (v,), st.get("x") == "[%d,%d]" % (w, w) and not dg, (st.get("x"), dg))
    st, dg = run(cmp_, {"owner": A("self")})
    check("모르는 글은 오류", any(m.startswith("owner: 주소로 읽을 수 없다") for m in dg), dg)   # (B-2026-12-15-413) 그 진단을 단언(예전: 아무 진단)
    st, dg = run(["x = address(this).balance;"], {"address(this).balance": iv(1000)})
    check("this 의 잔고는 입력한 값", st.get("x") == "[1000,1000]", st.get("x"))
    st, dg = run(["x = address(1).balance;", "owner = address(this).balance > 5 ? owner : owner;"], {"address(this).balance": iv(1000)})
    check("address(1) 의 잔고는 모름", str(st.get("x")).startswith("[0,1157920"), st.get("x"))
    case = {"owner": A(1), "bal[address(1)]": iv(7), "x": iv(1), "bal[address(12)]": iv(8)}
    got = for_engine(case)
    check("케이스의 번호 1 → this", got == {"owner": A(T), "bal[address(%d)]" % T: iv(7), "x": iv(1), "bal[address(12)]": iv(8)} and case["owner"] == A(1) and [case_key(k) for k in got] == list(case), got)
    deep = {"ps": {"t": "array", "items": [A(1), {"t": "struct", "members": {"o": A(1), "n": iv(1)}}, A(2)]}}
    check("안쪽 값의 번호 1 도 옮긴다", for_engine(deep) == {"ps": {"t": "array", "items": [A(T), {"t": "struct", "members": {"o": A(T), "n": iv(1)}}, A(2)]}}, for_engine(deep))
    st, dg = run(["x = owner == address(this) ? bal[address(this)] : 0;"], got)
    check("옮긴 케이스를 돌린다", st.get("x") == "[7,7]" and not dg, (st.get("x"), dg))
    ts = (root / "frontend/src/debug/address.ts").read_text(encoding="utf-8")
    check("화면의 상수가 엔진과 같다", int(re.search(r"THIS_ADDRESS = (0x[0-9a-f]+)n", ts)[1], 16) == T)
    n = len(S) + 14
    print("ALL PASSED %d" % n if not fails[0] and len(WANT) == len(S) else "FAILED %d / %d" % (fails[0], n))
    return 1 if fails[0] or len(WANT) != len(S) else 0


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"; t.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(S):
            (t / ("G%d.t.sol" % k)).write_text(G.source(c[1], k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(G.read_forge(sys.argv[2]))
    else:
        sys.exit(main())
