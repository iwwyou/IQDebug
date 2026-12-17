"""(2026-12-17, KNOWN_ISSUES I60) 본문을 펼치지 않는 호출(재귀·본문 없는 함수·함수 타입 변수)에 넘긴 memory 인자 — 참조로 닿는 객체까지 모름이 된다.
기대값은 forge(`--forge <폴더>` → `--read <출력>`). 실제 값을 담아야 통과, exact 면 그 값 하나여야 통과.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_summary_args.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
abstract contract C {
    struct P {
        uint256 n;
    }
    struct O {
        P[] items;
        uint256 k;
    }
    uint256 x;
    mapping(uint256 => uint256) m;
    function wr(O memory o) internal pure {
        o.items[0].n = 9;
    }
    function wu(uint256[] memory u) internal pure {
        u[0] = 9;
    }
    function wp(P[] memory a) internal pure {
        a[0].n = 9;
    }
    function rec(O memory o, uint256 k) internal pure {
        if (k == 0) {
            o.items[0].n = 9;
            return;
        }
        rec(o, k - 1);
    }
    function recvia(O memory o, uint256 k) internal pure {
        if (k == 0) {
            wr(o);
            return;
        }
        recvia(o, k - 1);
    }
    function recnew(O memory o, uint256 k) internal pure {
        if (k == 0) {
            o.items = new P[](3);
            return;
        }
        recnew(o, k - 1);
    }
    function recbind(O memory o, P[] memory q, uint256 k) internal pure {
        if (k == 0) {
            o.items = q;
            return;
        }
        recbind(o, q, k - 1);
    }
    function recret(P memory p, uint256 k) internal pure returns (P memory) {
        if (k == 0) {
            return p;
        }
        return recret(p, k - 1);
    }
    function recswap(P[] memory a, uint256 k) internal pure {
        if (k == 0) {
            a[0] = a[1];
            return;
        }
        recswap(a, k - 1);
    }
    function recu(uint256[] memory u, uint256 k) internal pure {
        if (k == 0) {
            u[0] = 9;
            return;
        }
        recu(u, k - 1);
    }
    function recp(P memory p, uint256 k) internal pure {
        if (k == 0) {
            p.n = 9;
            return;
        }
        recp(p, k - 1);
    }
    function hook(O memory o) internal virtual;
    function hookp(P memory p) internal virtual;
    function f() public {
        O memory o;
        o.items = new P[](2);
        uint256[] memory u = new uint256[](2);
        P memory p = P(1);
"""
S = [("재귀, 안쪽에 씀", ["rec(o, 1);", "x = o.items[0].n;"], False), ("재귀, 다른 함수에 넘겨 씀", ["recvia(o, 1);", "x = o.items[0].n;"], False),
     ("재귀, 안쪽 배열을 새로 묶음", ["recnew(o, 1);", "x = o.items.length;"], False),
     ("재귀, 다른 인자로 묶음", ["P[] memory q = new P[](1);", "recbind(o, q, 1);", "o.items[0].n = 7;", "x = q[0].n;"], False),
     ("재귀, 받은 객체를 돌려줌", ["P memory r = recret(p, 1);", "r.n = 8;", "x = p.n;"], False),
     ("재귀, 원소를 다시 묶음", ["P[] memory a = new P[](2);", "recswap(a, 1);", "a[1].n = 6;", "x = a[0].n;"], False),
     ("재귀, 먼저 잡은 별칭", ["P memory w = o.items[0];", "rec(o, 1);", "x = w.n;"], False), ("재귀, 뒤의 별칭으로 씀", ["P memory w = o.items[0];", "rec(o, 1);", "w.n = 5;", "x = o.items[0].n;"], False),
     ("본문 없는 함수", ["hook(o);", "x = o.items[0].n;"], False), ("함수 타입 변수", ["function (O memory) internal pure g = wr;", "g(o);", "x = o.items[0].n;"], False),
     ("함수 타입 변수, struct 배열", ["P[] memory a = new P[](2);", "function (P[] memory) internal pure g = wp;", "g(a);", "x = a[0].n;"], False),
     ("재귀, 값 배열", ["recu(u, 1);", "x = u[0];"], False), ("재귀, 값 struct", ["recp(p, 1);", "x = p.n;"], False), ("본문 없는 함수, 값 struct", ["hookp(p);", "x = p.n;"], False),
     ("함수 타입 변수, 값 배열", ["function (uint256[] memory) internal pure g = wu;", "g(u);", "x = u[0];"], False),
     ("재귀, 후보가 둘인 배열", ["uint256[] memory t = u;", "if (m[1] > 0) {", "    t = new uint256[](1);", "}", "recu(t, 1);", "x = u[0];"], False),
     ("재귀, 후보가 둘인 struct", ["O memory t = o;", "if (m[1] > 0) {", "    t = O(new P[](1), 1);", "}", "rec(t, 1);", "x = o.items[0].n;"], False),
     ("반복 안의 재귀", ["for (uint256 j = 0; j < 2; ++j) {", "    rec(o, 1);", "}", "x = o.items[0].n;"], False),
     ("길이가 0 일 수 있는 배열", ["P[] memory a;", "if (m[1] == 0) {", "    a = new P[](1);", "}", "function (P[] memory) internal pure g = wp;", "g(a);", "x = a[0].n;"], False),
     ("길이를 모르는 배열", ["uint256 z = m[3] + 1;", "P[] memory a = new P[](z);", "function (P[] memory) internal pure g = wp;", "g(a);", "x = a[0].n;"], False),
     ("길이를 모르는 배열, 먼저 쓴 칸", ["uint256 z = m[3] + 2;", "P[] memory a = new P[](z);", "a[0].n = 1;", "a[1].n = 2;", "recswap(a, 1);", "a[1].n = 6;", "x = a[0].n;"], False),
     ("안쪽 배열의 길이가 0", ["O memory e;", "recnew(e, 1);", "x = e.items.length;"], False), ("안쪽 배열의 길이가 0, 본문 없는 함수", ["O memory e;", "e.items = new P[](m[3] + 1);", "hook(e);", "x = e.items[0].n;"], False),
     ("넘기지 않은 객체는 그대로", ["P memory z = P(4);", "rec(o, 1);", "x = z.n;"], True), ("배열의 길이는 그대로", ["recu(u, 1);", "x = u.length;"], True)]
WANT = [9, 9, 3, 7, 8, 6, 9, 5, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 6, 3, 9, 4, 2]      # forge


def source(body, test=None):
    s = H + "".join("        %s\n" % l for l in body) + "    }\n}\n"
    if test is None:
        return s
    s = s.replace("abstract contract C {", "abstract contract C%d {" % test)
    return s + "contract R%d is C%d {\n    event V(uint256 v);\n    function hook(O memory o) internal override {\n        o.items[0].n = 9;\n        m[2] = 1;\n    }\n    function hookp(P memory p) internal override {\n        p.n = 9;\n        m[2] = 1;\n    }\n    function test_0() public {\n        f();\n        emit V(x);\n    }\n}\n" % (test, test)


def read_forge(p):
    got = {}
    for b in re.split(r"\nRan \d+ tests? for ", pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))[1:]:
        got[int(re.search(r":R(\d+)", b)[1])] = int(re.search(r"emit V\(v: (\d+)", b)[1])
    return [got[k] for k in range(len(S))]


def main():
    import engine_api
    from Dependencies.main import slice_solidity
    from Domain.Variable import ArrayVariable, StructVariable
    from Interpreter.Engine import Engine
    from Interpreter.Semantics.Storage import Storage
    fails, bad, old = 0, [], Engine.update_statement_with_variables

    def watch(self, stmt, variables, *a, **k):
        """문장마다(도달하는 환경만) memory 객체의 복합 칸에 참조가 아닌 값이 없는가 — I59 의 불변식"""
        out = old(self, stmt, variables, *a, **k)
        env = out if isinstance(out, dict) else variables
        if not bad and not self._is_bottom_env(env):
            for key, o in env.items():
                if str(key).startswith(Storage.HEAP) and isinstance(o, (StructVariable, ArrayVariable)):
                    cells = o.members.items() if isinstance(o, StructVariable) else [*o.elements.items(), *o.sym_cells.items(), ("*", o.summary)]
                    bad.extend("L%s 칸 %s" % (getattr(stmt, "src_line", "?"), c) for c, v in cells if isinstance(v, (StructVariable, ArrayVariable)))
        return out
    Engine.update_statement_with_variables = watch
    for (nm, body, exact), want in zip(S, WANT):
        bad.clear()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                s = engine_api.EngineSession()
                s.analyze(slice_solidity(source(body)), contract="C", func="f")
                ev = s.evaluate({}, contract="C", func="f")
            got = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("x")
            m = re.fullmatch(r"\[(\d+),(\d+)\]", str(got))
            ok = bool(m) and int(m[1]) <= want <= int(m[2]) and (not exact or m[1] == m[2]) and not bad
        except Exception as e:                          # noqa: BLE001
            got, ok = "%s: %s" % (type(e).__name__, str(e)[:160]), False
        fails += not ok
        print("%s %s: 엔진 %s, 실제 %s%s" % ("PASS" if ok else "FAIL", nm, got, want, " 본체가 든 자리 " + bad[0] if bad else ""))
    good = not fails and len(S) == len(WANT)
    print("ALL PASSED %d" % len(S) if good else "FAILED %d / %d (기대값 %d)" % (fails, len(S), len(WANT)))
    return 0 if good else 1


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"
        t.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(S):
            (t / ("R%d.t.sol" % k)).write_text(source(c[1], k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(read_forge(sys.argv[2]))
    else:
        sys.exit(main())
