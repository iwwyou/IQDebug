"""(2026-12-17, KNOWN_ISSUES I72) callee 화면의 이름 — Step Into 로 들어간 함수의 상태에 내부 이름(`@heap␞…`, `z␞….k0`)이 보이지 않고, memory 파라미터는 `q.asset` 으로 보인다.
화면으로 보내는 글(_callee_view)만 바뀌고 evaluate 의 결과(기록)는 그대로다. 같은 본문을 대상 함수로 돌린 화면과도 견준다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_callee_view.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, copy, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
import engine_api
from Dependencies.main import slice_solidity
FAILS = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (extra,)))
    if not ok:
        FAILS.append(name)


H = """contract C {
    struct P {
        uint256 asset;
        uint256 n;
    }
    struct O {
        P p;
        uint256[] xs;
    }
    struct R {
        uint256 idx;
    }
    mapping(uint256 => R) reserves;
    mapping(address => uint256) bal;
    uint256 x;
"""
#    이름, g 의 파라미터와 본문, f 의 본문, g 의 출구에 있어야 할 칸(이름: 값, None 은 있기만), 없어야 할 칸
S = [("memory struct 와 storage 포인터", "P memory q", ["R storage z = reserves[q.asset];", "z.idx = 7;", "x = reserves[q.asset].idx;"], ["P memory p = P(a, 1);", "g(p);"],
      {"q.asset": None, "q.n": "[1,1]", "reserves[q.asset].idx": "[7,7]", "x": "[7,7]"}),
     ("안쪽 struct 와 배열", "O memory o", ["x = o.p.n + o.xs[0];"], ["O memory o;", "o.p = P(a, 5);", "o.xs = new uint256[](2);", "o.xs[0] = 3;", "g(o);"], {"o.p.n": "[5,5]", "o.xs[0]": "[3,3]", "x": "[8,8]"}),
     ("두 객체 가운데 하나", "P memory q", ["P memory r = P(2, 9);", "if (x > 5) {", "    r = q;", "}", "x = r.n;"], ["P memory p = P(a, 1);", "g(p);"], {"q.n": "[1,1]", "r.n": "[1,9]", "x": "[1,9]"}),
     ("같은 객체를 가리키는 둘", "P memory q", ["P memory r = q;", "reserves[r.asset].idx = 7;", "x = r.n;"], ["P memory p = P(a, 1);", "g(p);"], {"q.n": "[1,1]", "r.n": "[1,1]", "reserves[?].idx": "[7,7]"}),
     ("정해진 index", "uint256 k", ["R storage z = reserves[k];", "z.idx = k;", "x = z.idx;"], ["g(4);"], {"z": "→ reserves[4]", "x": "[4,4]"}),
     ("memory 가 없는 함수", "uint256 k", ["x = k + 1;"], ["g(4);"], {"k": "[4,4]", "x": "[5,5]"}),
     ("도달 불가", "P memory q", ["require(q.n > 5);", "x = q.n;"], ["P memory p = P(a, 1);", "g(p);"], {"q": "→ ⊥", "x": "⊥"})]
for nm, ps, gb, fb, want in S:
    src = H + "    function g(%s) internal {\n%s    }\n    function f(uint256 a) public {\n%s    }\n}\n" % (ps, "".join("        %s\n" % l for l in gb), "".join("        %s\n" % l for l in fb))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity(src), contract="C", func="f"); st = s.structure(contract="C", func="f"); ev = s.evaluate({}, contract="C", func="f")
        k, c = next((k, c) for k, c in ev.callees.items() if k.endswith("C.g"))
        before = copy.deepcopy(c)
        view = engine_api.to_analysis_result(st, ev, [], [])["callees"][k]
        check("%s: 기록은 그대로" % nm, c == before)
        bad = sorted({t for n in view["nodes"] for m in (n["state"], n["in_state"] or {}) for kv in m.items() if not kv[0].startswith(("msg.", "block.", "tx.")) for t in map(str, kv) if "\x1e" in t or "@heap" in t or "None" in t})
        check("%s: 내부 이름이 없다" % nm, not bad, bad[:5])
        x = next(n for n in view["nodes"] if n["id"] == view["exit"])["state"]
        miss = {q: x.get(q) for q, v in want.items() if q not in x or v is not None and x[q] != v}
        check("%s: 칸" % nm, not miss, (miss, {q: v for q, v in x.items() if not q.startswith(("block.", "msg.", "tx."))}))
        dead = [(("⊥" in str(list(n.state.values()))), ("⊥" in str(list(m["state"].values())))) for n, m in zip(c.nodes, view["nodes"]) if n.state]
        check("%s: 도달 불가 판단이 같다" % nm, all(p == q for p, q in dead), dead)
    except Exception as e:                              # noqa: BLE001
        check(nm, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(bool(FAILS))
