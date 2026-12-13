"""(2026-12-12 사용자 승인) callee 가 만든 memory 객체의 수명(DECISIONS D2-44)과 checked 산술 `+`·`*`·signed `-`(D2-45).

원본: temp/callee_heap/CalleeHeap.sol. 실제 값 = forge 1.9 / solc 0.8.38 실측(temp/callee_heap/forge_values.log).
  D2-44: 같은 callee 를 두 번 부를 때, 첫 호출이 만든(복귀 뒤 닿을 수 없는) memory 객체가 남아 두 번째 호출의 같은 지점 할당이
         다중 객체(weak)가 되던 결함 — ve.merge 두 번째 `_checkpoint` 의 `u_new.ts` 가 [0, ts] (LOG_impl I-66).
         반환된 객체·호출자 객체에 매단 새 객체·호출자 객체 수정은 그대로 보여야 한다.
  D2-45: `unchecked` 밖의 `+`·`*`·signed `-` 는 넘는 경로가 revert — 범위 교집합, 전부 넘으면 ⊥. unchecked 는 예전대로(넘으면 TOP).
각 항목: (함수, 입력, {변수: 기대}) — 기대는 ("eq", 값) 정확히 그 값 / ("in", 값) 그 값을 포함 / ("range", lo, hi) 정확히 그 구간 /
("lo>=", v, 실제값) 하한이 v 이상이며 실제값 포함 / "⊥"."""
import contextlib, io, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "callee_heap" / "CalleeHeap.sol").read_text(encoding="utf-8")
U = (1 << 256) - 1


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


TS, BN = 1700000000, 18000000
GLOB = {"block.timestamp": iv(TS), "block.number": iv(BN)}
CASES = [
    ("twice", {"a": iv(1), "b": iv(2), "cnt[a]": iv(100), "cnt[b]": iv(120), **GLOB},
     {"hist[1][101].x": ("eq", TS), "hist[1][101].y": ("eq", BN), "hist[2][121].x": ("eq", TS), "hist[2][121].y": ("eq", BN)}),
    ("useRet", {"a": iv(1), "b": iv(2)}, {"ra": ("in", 1), "rb": ("in", 2)}),
    ("fillTwice", {"a": iv(5), "b": iv(7)}, {"r": ("eq", 7)}),
    ("setInner", {"a": iv(9)}, {"r": ("eq", 9), "s": ("eq", 10)}),
    ("setArr", {"n": iv(3)}, {"len": ("eq", 3), "first": ("eq", 5)}),         # callee 가 호출자 객체 필드에 new 배열(검증 세션 요청)
    ("addLoop", {"s": iv(40)}, {"r": ("lo>=", 41, 43)}),
    ("uadd", {"x": iv(U)}, {"r": ("in", 0)}),
    ("add8", {"x": iv(250)}, {"r": ("eq", 251)}),
    ("add8", {"x": iv(250, 255)}, {"r": ("range", 251, 255)}),
    ("add8", {"x": iv(255)}, {"r": "⊥"}),
    ("mul8", {"x": iv(100)}, {"r": ("eq", 200)}),
    ("mul8", {"x": iv(100, 200)}, {"r": ("range", 200, 255)}),
    ("mul8", {"x": iv(128)}, {"r": "⊥"}),
    ("ssub", {"x": iv(-127)}, {"r": ("eq", -128)}),
    ("ssub", {"x": iv(-128, -120)}, {"r": ("range", -128, -121)}),
    ("ssub", {"x": iv(-128)}, {"r": "⊥"}),
    ("sadd", {"x": iv(27)}, {"r": ("eq", 127)}),
    ("sadd", {"x": iv(28)}, {"r": "⊥"}),
]


def bounds(text):
    t = str(text).strip()
    if not (t.startswith("[") and t.endswith("]")):
        return None
    lo, hi = t[1:-1].split(",")
    return int(lo), int(hi)


def ok_of(text, want):
    if want == "⊥":
        return str(text).strip() == "⊥"
    b = bounds(text)
    if b is None:
        return False
    lo, hi = b
    kind = want[0]
    if kind == "eq":
        return lo == hi == want[1]
    if kind == "in":
        return lo <= want[1] <= hi
    if kind == "range":
        return (lo, hi) == (want[1], want[2])
    if kind == "lo>=":
        return lo >= want[1] and lo <= want[2] <= hi
    raise ValueError(want)


bad = 0
for fn, vals, truth in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="CalleeHeap", func=fn)
            ev = s.evaluate(vals, contract="CalleeHeap", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn} {vals}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    for k, want in truth.items():
        got = st.get(k)
        if want == "⊥" and got is None and not st:
            got = "⊥"                                         # 출구에 닿는 경로가 없다(항상 revert)
        good = ok_of(got, want)
        bad += not good
        print(("ok   " if good else "FAIL ") + f"{fn} {({x: v['lo'] if v['lo'] == v['hi'] else (v['lo'], v['hi']) for x, v in vals.items() if not x.startswith('block.')})}: {k} = {got} (기대 {want})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
