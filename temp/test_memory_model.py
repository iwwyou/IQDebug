"""(2026-12-03) memory 객체 모델 회귀 — 각 함수의 실제 실행 값(forge 1.9.0, solc 0.8.38 로 구한 값을 아래에 적어 둠)이
엔진 결과(exit 상태의 구간)에 드는가. 원본: temp/memory_model/MemCases.sol (forge 프로젝트는 저장소 밖에서 한 번 돌렸다).

c1–c17 = 4단계 memory heap(2026-11-27)을 forge 로 확인했던 17 경우(그때는 회귀로 남기지 않았다).
c18–c26 = memory 객체 안의 복합 멤버·원소 표현 통일(2026-12-03): `new S[](n)` 원소의 배열 멤버, 확정되지 않은 index 에 struct 저장,
중첩 struct 별칭, 원소 다시 묶기, 길이를 모를 때의 요약 객체·루프 안 할당(다중 객체 weak 쓰기).
"""
import sys, io, contextlib, pathlib, traceback
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "memory_model" / "MemCases.sol").read_text(encoding="utf-8")


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


# (함수, 입력, {반환 변수: forge 실제 값})
CASES = [
    ("c1", {}, {"r": 3}), ("c2", {}, {"r": 5}), ("c3", {}, {"r": 4, "q": 9}), ("c4", {}, {"r": 7}), ("c5", {}, {"r": 4}),
    ("c6", {}, {"r": 0, "q": 1}),
    ("c7", {"x": iv(9)}, {"r": 9, "q": 0}), ("c7", {"x": iv(0)}, {"r": 0, "q": 9}),
    ("c8", {}, {"r": 5}), ("c10", {}, {"r": 5}), ("c11", {}, {"r": 7}), ("c12", {}, {"r": 4}), ("c13", {}, {"r": 8}),
    ("c14", {"i": iv(0)}, {"r": 6, "q": 0}), ("c14", {"i": iv(1)}, {"r": 0, "q": 6}),
    ("c15", {}, {"r": 6}), ("c16", {"st.arr.length": iv(0)}, {"r": 3, "q": 5}), ("c17", {}, {"r": 2}),
    ("c18", {"j": iv(1), "x": iv(5)}, {"r": 5, "q": 1}), ("c18", {"j": iv(2), "x": iv(6)}, {"r": 6, "q": 1}),
    ("c18", {"j": iv(0, 2), "x": iv(5)}, {"r": 5, "q": 1}),
    ("c19", {}, {"r": 0, "q": 4}), ("c20", {}, {"r": 9}), ("c21", {}, {"r": 8, "q": 2}),
    ("c22", {"n": iv(0)}, {"r": 0}), ("c22", {"n": iv(3)}, {"r": 2}), ("c22", {"n": iv(4)}, {"r": 2}),
    ("c23", {}, {"r": 7, "q": 2}),
    # 길이가 구체적이면 원소별 객체(정확), 범위면 요약 객체(weak — 실제 값 포함)
    ("c24", {"n": iv(2), "i": iv(0)}, {"r": 3, "q": 0}), ("c24", {"n": iv(3), "i": iv(1)}, {"r": 0, "q": 3}),
    ("c24", {"n": iv(2, 3), "i": iv(0)}, {"r": 3, "q": 0}), ("c24", {"n": iv(2, 3), "i": iv(1)}, {"r": 0, "q": 3}),
    ("c25", {}, {"r": 1, "q": 2}),                       # 루프 안 할당 = 다중 객체(weak)
    ("c26", {"n": iv(2)}, {"r": 4, "q": 0}), ("c26", {"n": iv(2, 3)}, {"r": 4, "q": 0}),
]


def run(func, vals):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        s = engine_api.EngineSession()
        s.analyze_source(SRC)
        s.structure(contract="MemCases", func=func)
        ev = s.evaluate(_v23_drop(s, vals, {"i"}), contract="MemCases", func=func)
    errs = [d.message for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
    return ex.state, errs


def contains(text, v):
    t = str(text).strip()
    if not (t.startswith("[") and t.endswith("]")):
        return False
    lo, hi = t[1:-1].split(",")
    return int(lo) <= v <= int(hi)


bad = 0
for func, vals, truth in CASES:
    name = f"{func} {vals}" if vals else func
    try:
        state, errs = run(func, vals)
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {name}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    if errs:
        print(f"FAIL {name}: input errors {errs[:2]}")
        bad += 1
        continue
    for k, v in truth.items():
        got = state.get(k) if isinstance(state, dict) else None
        if not contains(got, v):
            print(f"FAIL {name}: {k} = {got} does not contain actual {v}")
            bad += 1
        else:
            print(f"ok   {name}: {k} = {got} ∋ {v}")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
