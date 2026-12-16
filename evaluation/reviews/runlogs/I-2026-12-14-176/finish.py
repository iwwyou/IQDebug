import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
p = pathlib.Path("evaluation/CALLEE_PATH_KEY_DESIGN.md"); t = p.read_bytes().decode("utf-8")
def sub(a, b):
    global t
    assert t.count(a) == 1, a; t = t.replace(a, b)
sub("   구현 없는 함수와 재귀의 요약(상태를 모름으로)은 적지 않는다. 여러 번 해도 같은 결과라 지금처럼 둔다(건전).\n",
    "   **요약으로 처리하는 호출(구현 없음·재귀·함수 타입 변수)도 적는다(셋째 판, 검증 세션 의견).** 여러 번 해도 모름이라 틀리지는 않지만, 적지 않으면\n"
    "   `unimpl() && t == 5` 에서 정제가 좁힌 t 를 재평가가 다시 모름으로 지운다. 셋 모두 `Engine._havoc` 을 지나므로 그 한 곳에서 적는다.\n"
    "   조건에서 이런 호출에 닿는 선정 함수는 4 개(모두 구현 없는 비-view 함수, 재귀 0, 함수 타입 0)라 이번에 넣었다(`runlogs/I-2026-12-14-176/summary_static.json`).\n")
sub("합격 기준(검증 세션 고침): 대상의 값이 달라진 함수는 16 안이거나 이 갈래이고, 모두 실제 실행과 맞는 쪽으로 달라졌음을 하나씩 보인다.",
    "합격 기준(검증 세션 고침): 대상의 값이 달라진 함수는 (i) 쓰는 호출 16 (ii) 오른쪽 revert 78 (iii) 양쪽 호출 62, 그리고 요약 호출 4 안이어야 하고, 어느 쪽이든\n"
    "함수마다 까닭과 기준 실행 값의 대조가 있어야 한다. 표지에 들었다는 것만으로 통과시키지 않는다. `compare_records.py` 는 양쪽 호출 표지만 있는 함수를 따로 센다.")
p.write_bytes(t.encode("utf-8"))
D = "evaluation/reviews/runlogs/I-2026-12-14-176/"
P = [D + x for x in ("core42_v3.patch", "v2_to_v3.diff", "scan_summary.py", "summary_static.json", "summary_rows.json")] + ["evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/measure/compare_records.py"]
txt = """
## I-2026-12-14-176 — 엔진 고침 셋째 판: 요약으로 처리하는 호출의 쓰기 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진 변경 0)

I-175 는 통과, 보탤 것 하나를 반영했다.
1. 구현 없는 함수·재귀·함수 타입 변수의 요약이 상태를 모름으로 만드는 것도 쓰기로 적는다. Engine._havoc 한 곳이다. 조건에서 이런 호출에 닿는 선정 함수는 4(정적 상한)라 넣었다. 구현 없는 view·pure 가 참조 인자를 받는 경우는 0 이다.
2. 시험 두 경우를 더해 temp/test_cond_calls.py 는 39 경우다. 새 두 경우는 abstract 계약이라 forge 로 돌릴 수 없고 엔진만 본다.
3. compare_records.py: 대상의 값이 달라진 함수를 표지별로 따로 센다. 양쪽 호출 표지만 있는 함수는 target_changed_I51_both_call_only 다.
4. 확인한 것(엔진 없음): 논리 점검 19/19, solc 로 시험 계약이 컴파일됨, 묶음을 HEAD 의 빈 사본에 적용해 초안과 같음, 이 폴더에 대한 적용 검사 통과. 고친 엔진은 아직 한 번도 돌리지 않았다.
첫 판 5d3210676e2c 와 둘째 판 11a037f66b2c 는 쓰지 않는다.
파일: FILES
""".replace("FILES", ", ".join("%s %s" % (x.replace("evaluation/reviews/", ""), sha(x)) for x in P))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for x in P + ["evaluation/reviews/LOG_impl.md"]: print(sha(x), x)
