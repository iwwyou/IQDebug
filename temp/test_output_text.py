"""(2026-12-17, KNOWN_ISSUES I70, LOG_impl I-184) 결과에 나가는 글 — 되돌림 자리의 순서와 칸 이름.
순서: termination.sources 는 대상의 노드 순서, 그다음 callee 를 실행한 순서다. 예전엔 노드 uid(실행마다 무작위)로 정렬해 같은 결과의 나열이 달라졌다.
      되돌리는 callee 다섯 · 한 함수 안의 되돌림 다섯이라 무작위 순서로는 맞을 수 없다.
이름: `reserves[params.asset]` 처럼 memory 객체의 멤버가 열쇠인 칸은 그 객체를 가리키는 보이는 변수 하나의 이름으로 적고, 둘 이상이면 `?` 다. 내부 이름이나 None 은 남지 않는다.
      callee 의 상태는 엔진이 글로 떠낸 것(Engine._capture_callee_states)이라 내부 이름(`@heap…`)이 남는다 — 원래 있던 별개의 결함이고 여기서는 None 만 본다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_output_text.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
import engine_api
from Dependencies.main import slice_solidity
FAILS = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (extra,)))
    if not ok:
        FAILS.append(name)


def run(src):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        s.structure(contract="C", func="f")
        return s.evaluate({}, contract="C", func="f")


def cfgs(ev):
    return [ev.cfg, *ev.callees.values()]


# ── 순서 ──
REQ = lambda lo: "".join("        require(a != %d);\n" % k for k in range(lo, lo + 5))
ORDER = "contract C {\n    uint256 x;\n" + "".join("    function c%d(uint256 a) internal pure {\n%s    }\n" % (i, REQ(10 * i)) for i in range(5)) + \
        "    function f(uint256 a) public {\n" + REQ(90) + "".join("        c%d(a);\n" % i for i in (3, 0, 4, 1, 2)) + "        x = 1;\n    }\n}\n"
for k in range(3):
    ev = run(ORDER)
    line = {n.id: n.display_line for c in cfgs(ev) for n in c.nodes}
    got = [(s.split(":")[0].rsplit(".", 1)[1] if ":" in s else "f", line[s.rsplit(":", 1)[-1]]) for s in ev.termination["sources"]]
    names = list(dict.fromkeys(a for a, _ in got))
    per = {a: [ln for b, ln in got if b == a] for a in names}
    check("순서 %d: 대상, 그다음 실행한 순서" % k, names == ["f", "c3", "c0", "c4", "c1", "c2"], names)
    check("순서 %d: 한 함수 안은 줄 순서, 다섯씩" % k, all(v == sorted(v) and len(v) == 5 for v in per.values()), per)

# ── 이름 ──
H = """contract C {
    struct P {
        uint256 asset;
        uint256 n;
    }
    struct R {
        uint256 idx;
        uint256 debt;
    }
    mapping(uint256 => R) reserves;
    uint256 x;
    function g(P memory q) internal {
        reserves[q.asset].idx = 7;
        x = reserves[q.asset].idx;
    }
    function f(uint256 a, bool b) public {
"""
SHAPES = [  # 이름, f 의 본문, 있어야 할 칸 이름(어느 CFG 에서든), 없어야 할 글
    ("변수 하나", ["P memory p = P(a, 1);", "reserves[p.asset].idx = 7;", "x = reserves[p.asset].idx;"], "reserves[p.asset].idx"),
    ("같은 객체를 가리키는 변수 둘", ["P memory p = P(a, 1);", "P memory r = p;", "reserves[r.asset].idx = 7;", "x = reserves[p.asset].idx + r.n;"], "reserves[?].idx"),
    ("callee 가 파라미터로 받은 객체", ["P memory p = P(a, 1);", "g(p);"], None),
    ("두 객체 가운데 하나를 가리키는 변수", ["P memory p = P(a, 1);", "P memory r = P(2, 1);", "if (b) {", "    r = p;", "}", "reserves[r.asset].idx = 7;", "x = reserves[r.asset].idx;"], None),
]
for nm, body, want in SHAPES:
    try:
        ev = run(H + "".join("        %s\n" % l for l in body) + "    }\n}\n")
        st = [m for c in cfgs(ev) for n in c.nodes for m in (n.state, n.in_state) if m]
        keys = {k for m in st for k in m}
        own = {k for n in ev.cfg.nodes for m in (n.state, n.in_state) if m for k in m}
        bad = sorted({k for k in own if any(c in k for c in "\x1d\x1e\x1f") or "@heap" in k} | {k for k in keys if "None" in k})
        check("이름, %s: 내부 이름·None 이 없다" % nm, not bad, bad[:6])
        if want:
            check("이름, %s: %s" % (nm, want), want in keys, sorted(k for k in keys if k.startswith("reserves"))[:8])
        refs = sorted({str(v) for m in st for v in m.values() if str(v).startswith("→") and "None" in str(v)})
        check("이름, %s: 참조의 글에 None 이 없다" % nm, not refs, refs[:4])
    except Exception as e:                              # noqa: BLE001
        check("이름, %s" % nm, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(bool(FAILS))
