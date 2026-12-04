"""(2026-12-04) 라이브러리 함수의 오버로드 선택 (DECISIONS D2-25). using-for(`a.contains(x)` — 수신자가 첫 인자)·
한정 호출(`L.kind(x)`)·`using M for *` 모두 내부 호출과 같은 규칙(개수 → 정확 일치 → 암시적 변환)으로 고른다.
예전엔 인자 개수만 맞는 첫 함수라 EnumerableSet `contains(AddressSet, address)` 가 `contains(Bytes32Set, bytes32)` 로
해석돼 다른 키를 읽었다(AccessControl). 원본: temp/library_overload/LibOv.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "library_overload" / "LibOv.sol").read_text(encoding="utf-8")


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


X = {"t": "address", "id": 65537}
Y = {"t": "bytes", "hex": "0x11" + "00" * 31}
# (함수, 입력, {변수: 기대 구간}) — 틀린 오버로드면 다른 키(`_indexes[x]`)를 읽어 [0,1]·다른 상수가 된다
CASES = [
    ("f", {"x": X, "a._inner._indexes[bytes32(uint256(uint160(x)))]": iv(3)}, {"r1": "[1,1]"}),
    ("g", {"y": Y, "b._inner._indexes[y]": iv(0)}, {"r2": "[0,0]"}),
    ("h", {"x": X}, {"k": "[1,1]"}),
    ("h2", {"v": iv(5)}, {"k": "[2,2]"}),
    ("t", {"x": X}, {"k": "[20,20]"}),
    ("t2", {"v": iv(5)}, {"k": "[10,10]"}),
]

bad = 0
for fn, vals, truth in CASES:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            s.structure(contract="LibOv", func=fn)
            ev = s.evaluate(vals, contract="LibOv", func=fn)
        st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    for k, v in truth.items():
        t = str(st.get(k)).strip()
        ok = t == v
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {k} = {t} (기대 {v})")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
