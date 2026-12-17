"""(2026-12-17, KNOWN_ISSUES I68) Solidity 0.8 공식 문서의 내장 목록(v0.8.39 의 cheatsheet 와 units-and-global-variables)의 모든 항목을 한 번씩 쓴다.
값은 그 타입의 모름이거나 정확한 값이어야 한다. 잔고는 이 컨트랙트의 것일 때만 입력을 쓰고 ETH 를 보낸 뒤에는 모름이다. selfdestruct 는 실행을 끝낸다(기대값 forge).
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_builtins.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
U, U64, ADR, B32, B20, B4, TXT, BOOL = "[0,%d]" % (2 ** 256 - 1), "[0,%d]" % (2 ** 64 - 1), "address(⊤)", "BytesSet(⊤, size=32)", "BytesSet(⊤, size=20)", "BytesSet(⊤, size=4)", None, "[0,1]"
VAR = {U: "x", U64: "w", ADR: "a", B32: "h", B20: "g", B4: "s", BOOL: "o"}
# 문서의 목록 그대로 — 엔진의 표(Domain/Builtins)와 따로 적는다. TXT = 내용을 다루지 않는 글(특정한 글로 정해지면 안 되는 것은 아래에서 따로 본다)
ITEMS = [("block.basefee", U), ("block.blobbasefee", U), ("block.chainid", U), ("block.coinbase", ADR), ("block.difficulty", U), ("block.gaslimit", U), ("block.number", U), ("block.prevrandao", U), ("block.slotnum", U64), ("block.timestamp", U),
         ("msg.sender", ADR), ("msg.value", U), ("msg.sig", B4), ("msg.data", TXT), ("tx.gasprice", U), ("tx.origin", ADR),
         ("blockhash(n)", B32), ("blobhash(n)", B32), ("gasleft()", U), ("keccak256(b)", B32), ("sha256(b)", B32), ("ripemd160(b)", B20), ("ecrecover(h, 27, h, h)", ADR), ("erc7201(t)", U),
         ("addmod(n, 1, 7)", "[0,6]"), ("mulmod(n, 3, 7)", "[0,6]"), ("who.balance", U), ("who.code", TXT), ("who.code.length", U), ("who.codehash", B32), ("who.send(n)", BOOL),
         ("bytes.concat(b, h)", TXT), ("string.concat(t, t)", TXT), ("abi.encode(n)", TXT), ("abi.encodePacked(n)", TXT), ("abi.encodeWithSelector(s, n)", TXT), ("abi.encodeWithSignature(\"f(uint256)\", n)", TXT), ("abi.encodeCall(this.k, (n))", TXT),
         ("abi.decode(b, (uint256))", U), ("type(C).name", TXT), ("type(I).creationCode", TXT), ("type(I).runtimeCode", TXT), ("type(I).interfaceId", B4), ("type(uint8).max", "[255,255]"), ("type(int8).min", "[-128,-128]"),
         ("1 wei", "[1,1]"), ("1 gwei", "[1000000000,1000000000]"), ("1 ether", "[1000000000000000000,1000000000000000000]"), ("1 seconds", "[1,1]"), ("1 minutes", "[60,60]"), ("1 hours", "[3600,3600]"), ("1 days", "[86400,86400]"), ("1 weeks", "[604800,604800]"),
         ("address(this)", "address({1375974882530718055837310483096072268509759191237})")]
H = "// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\ninterface I {\n    function go() external payable;\n}\ncontract D {\n    constructor() payable {}\n}\nlibrary A {\n    function sendValue(address payable r, uint256 v) internal {\n        (bool ok, ) = r.call{value: v}(\"\");\n        require(ok);\n    }\n}\ncontract C {\n    uint256 x;\n    uint64 w;\n    uint256 st;\n    int256 z;\n    address a;\n    bytes32 h;\n    bytes20 g;\n    bytes4 s;\n    bool o;\n    bytes b;\n    string t;\n" \
    "    modifier guard() {\n        st = 2;\n        _;\n        st = 1;\n    }\n    function k(uint256 n) external {}\n    function end() internal {\n        selfdestruct(payable(msg.sender));\n    }\n    function pay(address payable who, uint256 n) internal {\n        who.transfer(n);\n    }\n    modifier pays(address payable who) {\n        who.transfer(1);\n        _;\n    }\n    function inner(address payable who) internal pays(who) returns (uint256) {\n        return address(this).balance;\n    }\n    function rec(address payable who, uint256 k) internal {\n        if (k > 0) {\n            rec(who, k - 1);\n            x = address(this).balance;\n        }\n        who.transfer(1);\n    }\n    function cnt() internal returns (uint256) {\n        w += 1;\n        return w;\n    }\n"
iv = lambda n: {"t": "interval", "lo": str(n), "hi": str(n)}
BAL = {"address(this).balance": iv(1000)}
# (이름, 문장, 입력, 변수, 기대값 글 | "top" | 오류 글)
CASES = [("내 잔고", ["x = address(this).balance;"], BAL, "x", "[1000,1000]"), ("남의 잔고", ["x = who.balance;", "o = address(this).balance > 5;"], BAL, "x", U), ("내 주소를 담은 변수", ["address me = address(this);", "x = me.balance + address(this).balance;"], BAL, "x", "[2000,2000]"),
         ("transfer 뒤", ["who.transfer(10);", "x = address(this).balance;"], BAL, "x", U), ("send 뒤", ["o = who.send(10);", "x = address(this).balance;"], BAL, "x", U), ("call 로 보낸 뒤", ['(o, ) = who.call{value: 10}("");', "x = address(this).balance;"], BAL, "x", U),
         ("값 없는 call 뒤", ['(o, ) = who.call("");', "x = address(this).balance;"], BAL, "x", "[1000,1000]"), ("0 을 보낸 뒤", ["who.transfer(0);", "x = address(this).balance;"], BAL, "x", "[1000,1000]"), ("외부 함수에 보낸 뒤", ["I(who).go{value: n}();", "x = address(this).balance;"], BAL, "x", U),
         ("만들며 보낸 뒤", ["new D{value: 1}();", "x = address(this).balance;"], BAL, "x", U), ("부른 함수가 보낸 뒤", ["pay(who, 1);", "x = address(this).balance;"], BAL, "x", U), ("라이브러리가 보낸 뒤", ["A.sendValue(who, 1);", "x = address(this).balance;"], BAL, "x", U), ("수식어가 보낸 뒤", ["x = inner(who);"], BAL, "x", U), ("반복하며 보냄", ["for (uint256 j = 0; j < 2; ++j) {", "    x = address(this).balance;", "    who.transfer(1);", "}"], BAL, "x", U),
         ("보내는 값의 호출은 한 번", ["w = 0;", "who.transfer(cnt());", "x = w;"], BAL, "x", "[1,1]"), ("call 의 값도 한 번", ["w = 0;", '(o, ) = who.call{value: cnt()}("");', "x = w;"], BAL, "x", "[1,1]"), ("재귀가 보냄", ["rec(who, 2);", "x = address(this).balance;"], BAL, "x", U), ("두 갈래 모두 안 보냄", ["if (n > 0) {", "    w = 1;", "}", "x = address(this).balance;"], BAL, "x", "[1000,1000]"), ("잔고를 좁힘", ["require(address(this).balance > 5);", "x = address(this).balance;"], BAL, "x", "[1000,1000]"),
         ("보내기 전에 읽음", ["x = address(this).balance;", "who.transfer(1);"], BAL, "x", "[1000,1000]"),
         ("한 갈래만 보냄", ["if (n > 0) {", "    who.transfer(1);", "}", "x = address(this).balance;"], BAL, "x", U),
         ("coinbase 는 0 이 아닐 수 있다", ["x = block.coinbase != address(0) ? 5 : 6;"], {}, "x", "[5,6]"), ("sig 와 bytes4", ["s = n > 0 ? msg.sig : bytes4(0x12345678);"], {}, "s", B4), ("sig 비교", ["x = msg.sig == bytes4(0x12345678) ? 1 : 2;"], {}, "x", "[1,2]"),
         ("모르는 전역", ["x = block.nosuch;"], {}, "x", "unknown global value"), ("모르는 함수", ["x = nosuch(n);"], {}, "x", "undefined function"), ("모르는 타입 함수", ["b = bytes.nosuch(b);"], {}, "b", "unknown function"), ("모르는 주소 멤버", ["x = who.nosuch;"], {}, "x", "unresolved address member")]
# selfdestruct — i = 0·1 의 실제 값 [x, st](forge). 뒤의 문장과 modifier 의 뒷부분은 실행되지 않는다
END = [("끝난 뒤의 문장", "", ["x = 1;", "if (n > 0) {", "    selfdestruct(payable(msg.sender));", "    x = 2;", "}"]), ("modifier 의 뒷부분", "guard ", ["x = 1;", "if (n > 0) {", "    selfdestruct(payable(msg.sender));", "}", "x = 3;"]),
       ("늘 끝남", "", ["x = 4;", "selfdestruct(payable(msg.sender));", "x = 5;"]), ("반복 안", "guard ", ["x = 0;", "for (uint256 j = 0; j < 3; ++j) {", "    if (j == n) {", "        selfdestruct(payable(msg.sender));", "    }", "    x = j + 1;", "}", "x = 9;"])]
WANT = [[[1, 0], [1, 0]], [[3, 1], [1, 2]], [[4, 0], [4, 0]], [[0, 2], [1, 2]]]      # forge — END 의 [x, st] * (n = 0, 1)


def source(ls, mods="", test=None):
    s = H + "    function f(address payable who, uint256 n) public payable %s{\n%s    }\n" % (mods, "".join("        %s\n" % l for l in ls))
    if test is None:
        return s + "}\n"
    s = s.replace("contract C {", "contract S%d {" % test).replace("contract D {", "contract D%d {" % test)
    s += "    function get() external view returns (uint256, uint256) {\n        return (x, st);\n    }\n}\ncontract Run%d {\n    event V(uint256 a, uint256 b);\n" % test
    return s + "".join("    function test_%d() public {\n        S%d c = new S%d();\n        c.f(payable(address(this)), %d);\n        (uint256 p, uint256 q) = c.get();\n        emit V(p, q);\n    }\n" % (i, test, test, i) for i in (0, 1)) + "    receive() external payable {}\n}\n"


def read_forge(p):
    got = {}
    for bl in re.split(r"\nRan \d+ tests? for ", pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))[1:]:
        k = int(re.search(r":Run(\d+)", bl)[1])
        for one in re.split(r"\n(?=\[(?:PASS|FAIL))", bl.split("\nSuite result")[0])[1:]:
            v = re.search(r"emit V\(a: (\d+)[^,]*, b: (\d+)", one)
            got.setdefault(k, {})[int(re.search(r"\] test_(\d)\(\)", one)[1])] = [int(v[1]), int(v[2])] if one.startswith("[PASS") else None
    return [[got[k][0], got[k][1]] for k in range(len(END))]


def run(src, values=None):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        e = engine_api.EngineSession()
        e.analyze(slice_solidity(src), contract="C", func="f")
        keys = [x.key for x in e.structure(contract="C", func="f").debug_slots]
        ev = e.evaluate({k: v for k, v in (values or {}).items() if k in keys}, contract="C", func="f")
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state


def main():
    fails = n = 0

    def say(ok, text):
        nonlocal fails, n
        fails, n = fails + (not ok), n + 1
        print(("PASS " if ok else "FAIL ") + text)
    for e, want in ITEMS:
        var = VAR.get(want, "t" if want is None and e.startswith(("string.", "type(C)")) else "b" if want is None else "a" if want.startswith("address") else "z" if want.startswith("[-") else "x")
        try:
            got = run(source(["%s = %s;" % (var, e)])).get(var)
            ok = got is not None and (got == want if want is not None else not re.match(r"[\[A]|address|BytesSet", got))
        except Exception as ex:                         # noqa: BLE001
            got, ok = "%s: %s" % (type(ex).__name__, str(ex)[:150]), False
        say(ok, "%s: 엔진 %s, 맞는 값 %s" % (e, got, want or "글"))
    for nm, ls, val, var, want in CASES:
        try:
            got = str(run(source(ls), val).get(var)); ok = got == want
        except Exception as ex:                         # noqa: BLE001
            got = "%s: %s" % (type(ex).__name__, str(ex)[:150]); ok = want in got
        say(ok, "%s: 엔진 %s, 맞는 값 %s" % (nm, got, want))
    for (nm, mods, ls), want in zip(END, WANT or []):
        try:
            st = run(source(ls, mods)); iv2 = [re.fullmatch(r"\[(\d+),(\d+)\]", str(st.get(v))) for v in ("x", "st")]
            ok = all(iv2) and all(int(m[1]) <= w[k] <= int(m[2]) for w in want for k, m in enumerate(iv2)) and (nm != "끝난 뒤의 문장" or st["x"] == "[1,1]") and (nm != "늘 끝남" or st["x"] == "[4,4]")
            got = [str(st.get(v))[:30] for v in ("x", "st")]
        except Exception as ex:                         # noqa: BLE001
            got, ok = "%s: %s" % (type(ex).__name__, str(ex)[:150]), False
        say(ok, "selfdestruct, %s: 엔진 %s, 실제 %s" % (nm, got, want))
    try:                                                # 한 세션에서 값을 바꿔 가며 — 앞의 입력이 남지 않는다
        import engine_api
        from Dependencies.main import slice_solidity
        with contextlib.redirect_stdout(io.StringIO()):
            e = engine_api.EngineSession()
            e.analyze(slice_solidity(source(["x = address(this).balance;"])), contract="C", func="f")
            got = []
            for v in (BAL, {}, {"address(this).balance": iv(500)}, BAL, {}):
                ev = e.evaluate(v, contract="C", func="f")
                got.append(next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit).state.get("x"))
        ok = got == ["[1000,1000]", U, "[500,500]", "[1000,1000]", U]
    except Exception as ex:                             # noqa: BLE001
        got, ok = "%s: %s" % (type(ex).__name__, str(ex)[:150]), False
    say(ok, "잔고를 바꿔 가며 다시: %s" % got)
    try:
        got = run(source(["end();", "x = 2;"])).get("x"); ok = False
    except Exception as ex:                             # noqa: BLE001
        got = str(ex); ok = "selfdestruct inside a called function" in got
    say(ok, "부른 함수 안의 selfdestruct 는 거부: %s" % got[:90])
    print("ALL PASSED %d" % n if not fails and WANT and len(WANT) == len(END) else "FAILED %d / %d" % (fails, n))
    return 0 if not fails and WANT else 1


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"; t.mkdir(parents=True, exist_ok=True)
        for k, (nm, mods, ls) in enumerate(END):
            (t / ("S%d.t.sol" % k)).write_text(source(ls, mods, k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(read_forge(sys.argv[2]))
    else:
        sys.exit(main())
