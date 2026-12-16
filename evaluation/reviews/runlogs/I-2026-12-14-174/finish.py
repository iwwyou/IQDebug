import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
p = pathlib.Path("evaluation/CALLEE_PATH_KEY_DESIGN.md"); t = p.read_bytes().decode("utf-8")
a = "## 6. 고치는 시점 — 사용자 결정"
assert t.count(a) == 1
t = t.replace(a, """## 5d. 구현하며 바꾼 것 (2026-12-17, 따로 된 사본에서 작성, 엔진 실행 전)

1. **어떤 호출이 쓰는지를 미리 추측하지 않고 실행해 보고 정한다.** §5b 는 `Engine._write_set` 으로 정한다고 했지만, 그 목록은 이름만 보므로 SafeMath 의 `add` 와 집합의 `add` 를 섞는다.
   대신 조건 노드를 방문할 때 들어온 환경의 사본에서 조건식을 왼쪽부터 단락을 지키며 한 번 실행하고, **환경이 실제로 달라진 호출만** 임시 값으로 바꾼다.
   view·pure 만 실행됐으면 상태는 바뀔 수 없으므로(solc 보장) memory 만 본다. 새 파일 `Interpreter/Semantics/CondExec.py`.
   아무것도 바뀌지 않으면 식도 환경도 원래 객체 그대로라 값 계산이 지금과 같다.
2. 호출이 index 나 인자 안에 든 식은 그 식 전체의 값을 임시 값으로 둔다. `m[f()]` 의 칸 이름 문제(§5b 가)가 생기지 않는다.
3. callee 기록: 루프 밖 조건은 1 의 한 번, 루프는 수렴한 뒤 마지막 입력·마지막 방식으로 노드를 한 번 돌며(`_record_loop`), 정제·가능성 검사·고정점 반복 중에는 끈다.
   같은 자리를 두 번 기록하면 `_callee_recaptured` 가 올라가고 시험이 0 인지 본다.
4. 조건이 아닌 문장의 `a && f()`·`c ? f() : g()` 안의 쓰기도 같은 규칙으로 고쳤다(`Evaluation._short_circuit`·`_guarded_right`·삼항). I51 의 "반대 방향" 이다. 정적 상한 0 함수.
5. **16 함수 밖에서 값이 달라질 수 있는 갈래가 하나 있다:** 실행되면 늘 revert 하는 오른쪽(`x == 0 || fail()`). 지금은 단락 경로까지 ⊥ 로 만든다(비건전). 고친 뒤에는 단락 경로가 남는다.
   정적으로 세지 않았다. 비교에서 나오면 하나씩 실제 실행과 맞춘다.

## 6. 고치는 시점 — 사용자 결정""")
p.write_bytes(t.encode("utf-8"))
D = "evaluation/reviews/runlogs/I-2026-12-14-174/"
P = ["evaluation/DECISIONS.md", "evaluation/KNOWN_ISSUES.md", "evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/measure/compare_records.py", "evaluation/measure/run_iq.py",
     "evaluation/measure/common.py", D + "core42.patch", D + "check_condexec.py", D + "scan_shapes.py", D + "shapes_static.json", D + "shapes_rows.json"]
txt = """
## I-2026-12-14-173 상태 — 검증 통과 (2026-12-17)

## I-2026-12-14-174 — 엔진 고침 승인 기록(C-42, C-38 예외), I51·I52, 코드 초안과 비교 도구 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진·engine_api·프론트 변경 0)

1. 사용자 승인("둘 다 추천대로 진행해줘")을 DECISIONS C-42 와 C-38 예외 조건으로 적었다. S1-S4 엔진 확인 결과를 KNOWN_ISSUES I51(조건 안 쓰기의 반복과 단락)·I52(callee 기록의 값·루프 탈출·구조)로 올렸다.
2. 호출 하나뿐인 조건이 맞는 까닭: 호출식의 연산자는 '()' 라 정제가 아무것도 하지 않고 돌아가서 _branch_feasible 의 한 번만 남는다. 따로 막는 장치는 없다. 부정·비교·논리와 섞이면 여러 번이다.
   첫 예에서 x 가 전체 범위로 나온 것은 결함이 아니다. 그 계약은 x 를 읽지 않아 입력 칸이 없고, 넣지 않은 값은 모름이다.
3. 정적 분류: 16 함수 중 호출 하나뿐인 조건 9(지금도 맞다), 비교와 섞임 7(CToken 4, Borrowable 1, Pool 2), 논리·부정·반복문 0. 조건이 아닌 문장의 단락 오른쪽·삼항·대입 왼쪽 0.
4. 코드: HEAD 의 사본(스크래치패드)에서 썼다. core42.patch 는 이 폴더에 그대로 적용되는 것을 검사만 했다. 설계와 달라진 점은 설계 문서 §5d.
5. 확인한 것(엔진 없음): 프론트 시험 36/36(I50 새 시험 포함), tsc 출력 없음, CondExec 논리 점검 14/14(가짜 해석기), 비교 스크립트는 같은 저장본 223 건에서 차이 0, 심은 변화 세 건을 모두 찾음.
   확인하지 못한 것: 고친 엔진의 실행 전부.
6. record 2,653 예상(폭 0 한 번): 시간 2-3.5 시간, 디스크 100 MB 안쪽. 근거는 I-137 의 250 케이스 재실행 합 824 초(상위 셋이 399 초)와 gz 1.2 MB 이고, 프로세스 시작과 반환값·모름 표시의 몫을 어림으로 더했다. 실제 측정이 아니다.
파일: FILES
""".replace("FILES", ", ".join("%s %s" % (x.replace("evaluation/reviews/", ""), sha(x)) for x in P))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for x in P + ["evaluation/reviews/LOG_impl.md"]: print(sha(x), x)
