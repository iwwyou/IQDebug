"""(2026-12-04) 블록 닫기는 간선마다, 합류 전 (DECISIONS D2-24). 블록 지역변수가 같은 이름의 상태변수 mapping 을 가릴 때
if·else-if·루프 출구(break)·중첩 루프·루프 안 if 에서 합류가 서로 다른 종류의 변수를 만나지 않고, 블록이 끝난 뒤 이름은
상태변수로 돌아온다. 원본: temp/block_scope/Scope.sol (Comptroller `updateCompSupplyIndex` 의 `uint compAccrued`)."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "block_scope" / "Scope.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


A = {"a": {"t": "address", "id": 65537}, "acc[a]": iv(7), "total": iv(0)}
# (함수, 입력, {변수: (lo, hi) 정확히 같아야 하는 구간 또는 int(포함)})
CASES = [
    ("f1", {**A, "d": iv(3), "speed": iv(2)}, {"acc[a]": (8, 8), "speed": (6, 6)}),
    ("f1", {**A, "d": iv(0, 5), "speed": iv(2)}, {"acc[a]": (8, 8), "speed": (2, 10)}),
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 다 26) d = 2 길에서 s 는 진입 값인데 s 는 쓰기만 해 칸이 아니라 ⊤ 다(DECISIONS 56).
    #   그 갈래가 쓰는 flag(bool 지역 acc = true)를 본다 — 그 갈래의 acc 가 지역 bool 로 해석됐다는 증거. d == 1 의 s = 5 는 아래 경우가 본다.
    ("f2", {**A, "d": iv(2)}, {"acc[a]": (8, 8), "flag": (1, 1)}),
    ("f2", {**A, "d": iv(1)}, {"acc[a]": (8, 8), "s": (5, 5)}),   # (v23 사본) s 는 칸이 아니라 입력에서 뺌(56)
    ("f3", {**A, "n": iv(5)}, {"acc[a]": (8, 8), "total": 12}),
    ("f4", {**A}, {"acc[a]": (8, 8), "total": 4}),
    ("f5", {**A}, {"acc[a]": (8, 8), "total": 2}),
]


def get(st, k):
    if k == "acc[a]":
        k = next((x for x in st if x.startswith("acc[")), k)
    v = str(st.get(k)).strip()
    return {"true": "[1,1]", "false": "[0,0]"}.get(v, v)          # (v23 사본) bool 글을 구간 꼴로


def check(text, want):
    if not (text.startswith("[") and text.endswith("]")):
        return False
    lo, hi = map(int, text[1:-1].split(","))
    return (lo, hi) == want if isinstance(want, tuple) else lo <= want <= hi


bad = 0
for fn, vals, truth in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="Scope", func=fn)
            # (v23 사본, 검증 승인 2026-12-23) total 은 f1·f2 에서 건드리지 않아 칸이 아니다 — 그때만 뺀다(그 밖의 칸 아닌 입력은 엔진이 거부)
            ev = s.evaluate({k: v for k, v in vals.items() if not (k == "total" and s.match_slot(k) is None)}, contract="Scope", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn} {vals}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    if any("\x1f" in k for k in st):
        print(f"FAIL {fn}: 블록 보관 키가 함수 출구에 남았다 {[k for k in st if chr(31) in k]}")
        bad += 1
    for k, v in truth.items():
        t = get(st, k)
        ok = check(t, v)
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {k} = {t} (기대 {v})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
