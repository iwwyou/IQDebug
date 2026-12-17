"""(2026-12-17 사용자 결정, DECISIONS C-45 의 예외) 오류 문구 안에서 부르는 함수는 본문을 실행하지 않는다: view·pure 이고 부른 쪽의 memory 변수를 받지 않을 때만.
값은 실제(forge)를 담아야 하고, 호출 목록에는 이유와 함께 들어갈 수 없는 항목으로 보인다. 조건을 벗어나면 지금처럼 실행한다.
실제와 다른 것 하나: EVM 은 조건이 참이어도 글을 먼저 만들므로 `require(ok, f(x))` 의 f 가 되돌리면 문장 전체가 되돌린다. 엔진은 f 를 실행하지 않으므로 이 되돌림을
계산하지 않고 정상으로 지나간다 — 종료 기록의 범위 글(C3_SCOPE)에 적은 한계이고, 아래 "문구 함수가 되돌림" 두 꼴은 엔진의 값을 기대값으로 둔다(실제는 되돌림 = None).
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_message_calls.py   (--forge·--read 는 test_language_gaps 와 같다)"""
import contextlib, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path[:0] = [str(root), str(pathlib.Path(__file__).resolve().parent)]
import test_language_gaps as G
import re
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Base {
}
contract C is Base {
    uint256 x;
    uint256 c;
    error E(string s, uint256 n);
    function hex2(uint256 k) internal pure returns (string memory) {
        bytes memory b = new bytes(3);
        for (uint256 t = 0; t < 3; ++t) {
            b[t] = bytes1(uint8(48 + k));
        }
        return string(b);
    }
    function outer(uint256 k) internal view returns (string memory) {
        return k > x ? hex2(k) : "a";
    }
    function writes(uint256 k) internal returns (string memory) {
        c += 1;
        return hex2(k);
    }
    function poke(uint256[] memory p) internal pure returns (string memory) {
        p[0] = 77;
        return "p";
    }
    function same(uint256[] memory p) internal pure returns (uint256[] memory) {
        return p;
    }
    function size(uint256[] memory p) internal pure returns (string memory) {
        return p.length > 1 ? "b" : "s";
    }
    function strict(uint256 k) internal pure returns (string memory) {
        require(k > 5, "k");
        return "s";
    }
    function bump() internal returns (uint256) {
        c += 1;
        return c;
    }
    function viaWrite(uint256 k) internal returns (uint256) {
        require(k < 9, hex2(k));
        c += 10;
        return c;
    }
    function f(uint256 i, uint256[] memory q, bytes memory d) public {
"""
G.H = H
S = [("건너뜀", ["x = 1;", "require(i < 5, hex2(i));", "x = x + i;"], ["C.hex2"], []), ("겹친 글", ["x = 1;", "require(i < 5, string(abi.encodePacked(\"a\", hex2(i), outer(2))));", "x = 2;"], ["C.hex2", "C.outer"], []),
     ("쓰는 함수는 실행", ["c = 0;", "require(i < 5, writes(1));", "x = c;"], [], ["C.writes"]), ("memory 변수를 받으면 실행", ["require(i < 5, poke(q));", "x = q[0];"], [], ["C.poke"]),
     ("읽기만 해도 변수를 받으면 실행", ["require(i < 5, size(q));", "x = q[1];"], [], ["C.size"]), ("인자 안의 쓰기", ["c = 0;", "require(i < 5, hex2(bump()));", "x = c;"], ["C.hex2"], ["C.bump"]),
     ("revert 의 글", ["x = 1;", "if (i > 5) {", "    revert(hex2(i));", "}", "x = 3;"], ["C.hex2"], []), ("사용자 오류의 인자", ["x = 1;", "if (i > 5) {", "    revert E(hex2(i), bump());", "}", "x = c + 4;"], ["C.hex2"], ["C.bump"]),
     ("조건의 호출은 실행", ["c = 0;", "require(bump() > 0, hex2(1));", "x = c;"], ["C.hex2"], ["C.bump"]), ("글 밖의 같은 함수", ["string memory s = hex2(1);", "x = bytes(s).length;"], [], ["C.hex2"]),
     ("부른 함수 안의 글", ["c = 0;", "x = viaWrite(1);"], [], ["C.viaWrite"]), ("받은 것을 돌려주는 함수를 거침", ["require(i < 5, poke(same(q)));", "x = q[0];"], [], ["C.poke", "C.same"]),
     ("문구 함수가 되돌림", ["x = 1;", "require(i < 5, strict(i));", "x = 3;"], ["C.strict"], [], "[3,3]"), ("문구 함수가 되돌림, 글 안에서", ["x = 1;", "require(i < 5, string(abi.encodePacked(\"a\", strict(i))));", "x = 4;"], ["C.strict"], [], "[4,4]")]
WANT = [[1, 2], [2, 2], [1, 1], [77, 77], [20, 20], [1, 1], [3, 3], [4, 4], [1, 1], [3, 3], [10, 10], [77, 77], [None, None], [None, None]]      # forge — [i = 0, i = 1]
G.S, G.WANT = [(a, b, False) for a, b, *_ in S], WANT


def main():
    import engine_api
    from Dependencies.main import slice_solidity
    fails = 0
    for (nm, ls, skip, enter, *only), want in zip(S, WANT or []):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                e = engine_api.EngineSession(); e.analyze(slice_solidity(G.source(ls)), contract="C", func="f")
                ev = e.evaluate({}, contract="C", func="f")
            st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state; m = re.fullmatch(r"\[(\d+),(\d+)\]", str(st.get("x")))
            refs = [r for n in ev.cfg.nodes for r in n.callees or []]
            got = sorted({r.label for r in refs if not r.enterable and "오류 문구" in (r.reason or "")}), sorted({r.label for r in refs if r.enterable})
            fits = want == [None, None] and st.get("x") == only[0] and "오류 문구를 만드는 함수" in ev.termination["scope"] if only else bool(m) and all(int(m[1]) <= w <= int(m[2]) for w in want)
            ok = fits and got == (sorted(skip), sorted(enter)) and "has_external_call" not in ev.termination["tags"]      # 건너뛴 것은 외부 호출이 아니다
            got = [st.get("x"), *got]
        except Exception as ex:                         # noqa: BLE001
            got, ok = "%s: %s" % (type(ex).__name__, str(ex)[:150]), False
        fails += not ok
        print("%s %s: %s, 실제 %s" % ("PASS" if ok else "FAIL", nm, got, want))
    ok = not fails and WANT and len(WANT) == len(S)
    print("ALL PASSED %d" % len(S) if ok else "FAILED %d / %d" % (fails, len(S)))
    return 0 if ok else 1


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"; t.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(G.S):
            (t / ("G%d.t.sol" % k)).write_text(G.source(c[1], k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(G.read_forge(sys.argv[2]))
    else:
        sys.exit(main())
