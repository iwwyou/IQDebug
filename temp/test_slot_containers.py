"""(2026-12-04) 입력 칸 = 함수가 실제로 읽는 칸 (DECISIONS D2-30, D1). storage 위치로만 쓰이는 식(storage 참조 파라미터 인자·using-for
수신자·storage 포인터 초기화·재대입)은 칸이 아니고, 지역 storage 포인터를 거친 접근은 묶일 수 있는 위치마다로 번역한다. struct 는 멤버
leaf 만 칸이고, 경로 끝의 배열도 원소·길이 입력(arrayElements)을 받는다. 예전엔 `roles[role]`·`roles[role].bearer` 같은 채울 수 없는
컨테이너 칸이 생겨 케이스가 partial 이 됐고(partial 968 중 155 가 이것뿐), 지역 포인터 접근은 번역되지 않았다(초기화식 struct 펼치기가 가렸다).
원본: temp/slot_containers/Slots.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api

SRC = (pathlib.Path(__file__).parent / "slot_containers" / "Slots.sol").read_text(encoding="utf-8")
# 함수 → (상태변수 칸 집합(정확히), arrayElements 가 있어야 하는 칸)
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 17) r·ok 는 쓰기만 해 칸이 아니다(DECISIONS 56). ptr2 는 c 를 cfgs[id + 1] 로 다시 묶은 뒤
#   읽으므로 실제로 읽는 칸은 cfgs[id + 1].amount 하나다(55 1층 — 옛 판은 두 후보를 모두 넣었다).
CASES = {
    "hasRole": ({"roles[role].bearer[op]"}, set()),
    "ptr": ({"cfgs[id].key", "cfgs[id].amount", "m[cfgs[id].key]"}, set()),
    "ptr2": ({"cfgs[id + 1].amount"}, set()),
    "ptrArg": ({"cfgs[id].amount"}, set()),
    "listLen": ({"lists[a]", "accts[a].assets"}, {"lists[a]", "accts[a].assets"}),
}
bad = 0
for fn, (want, with_elems) in CASES.items():
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze_source(SRC)
            st = s.structure(contract="Slots", func=fn)
    except Exception as e:                                   # noqa: BLE001
        print(f"FAIL {fn}: {type(e).__name__}: {str(e)[:200]}")
        bad += 1
        continue
    got = {x.key for x in st.debug_slots if x.kind == "StateVar"}
    ok = got == want
    bad += not ok
    print(("ok   " if ok else "FAIL ") + f"{fn}: 칸 {sorted(got)}" + ("" if ok else f" (기대 {sorted(want)})"))
    for k in with_elems:
        sl = next((x for x in st.debug_slots if x.key == k), None)
        ok = sl is not None and sl.arrayElements is not None
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{fn}: {k} 원소 입력 {getattr(sl, 'arrayElements', None)}")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
