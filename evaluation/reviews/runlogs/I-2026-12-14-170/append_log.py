import hashlib, pathlib
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]
R = "evaluation/reviews/runlogs/"
def fl(ps): return ", ".join("%s %s" % (p.replace("evaluation/reviews/", ""), sha(p)) for p in ps)
A = ["evaluation/measure/" + x for x in ("common.py", "run_iq.py", "summarize_rq1.py", "nav_measure.ts")] + \
    [R + "I-2026-12-14-169/" + x for x in ("check_wraps.py", "adapt_replay.py", "rq1_on_i137.json", "nav_on_i137.json")]
B = ["evaluation/EXTERNAL_TOP_DESIGN.md", "evaluation/CALLEE_PATH_KEY_DESIGN.md", "evaluation/DECISIONS.md", "evaluation/ROADMAP.md", "evaluation/MEASUREMENT_READINESS.md",
     R + "I-2026-12-14-168/test_callee_paths.draft.py"] + [R + "I-2026-12-14-170/" + x for x in ("scan_cond_calls.py", "run_cond.py", "cond_static.json", "cond_rows.json", "edit_docs.py")]
txt = """
## I-2026-12-14-168 상태 — 설계 통과, 보탤 것 둘 반영 (2026-12-17, 문서만)

검증 세션 회신: 통과. I50 은 검증 세션도 Node 로 재현. 보탬 (가) 남의 자식을 가져가지 않게 — 호출 노드 uid 가 부모 그래프의 노드인지 보고 아니면 예외. (나) 반복 안에서 불가가 된 자리의 자식 — 부모를 넣을 때 호출 노드가 최종 ⊥ 인 자식을 뺀다, 시험 N1 추가. 생성 결과 비교 범위는 250 대신 2,653 전체(baseline 실행). c3_replay 250 은 그대로.

## I-2026-12-14-169 — 측정 스크립트 evaluation/measure/ (2026-12-17, 새 파일만 — 엔진 실행 0, 고정 코드 변경 0)

1. run_iq.py: record(결과 원본 + 반환값 + ⊤ 표시)·count(C1 단계별·C2·C6)·time(준비 1 + 반복 5, 감싸지 않음)·selfcheck(감싼 실행과 안 감싼 실행의 결과가 같은지, 검증 세션 조건). 케이스·폭마다 새 프로세스, 직렬.
2. summarize_rq1.py: record 저장본만 읽어 RQ1 값을 낸다. nav_measure.ts: 저장본 위에서 navCore 의 연산 시간과 후속 수.
3. 시험한 것(엔진 없이): I-137 에 저장된 실제 엔진 결과 223 건에 집계와 탐색을 돌렸다. 오류 0. 후속 수 분포가 파이썬 이식판과 navGraph.ts 에서 같다(0: 3, 1: 283, 2: 14). 감싸기는 가짜 객체로 되돌리기·고정점 세기를 점검했다(6/6). 이 수치는 옛 판·튜닝 케이스라 논문 수치가 아니다.
4. 시험하지 못한 것: run_iq.py 의 실제 실행 전부(반환값 받기, ⊤ 표시, count, time, selfcheck). 엔진 차례에 함수 몇 개로 selfcheck 부터 돌려야 한다.
5. 알림: 폭 w 의 입력은 케이스의 range.vars[].bounds 를 쓴다. make_cases.iqdebug_values 는 옛 폭 규칙([c - w/2, c + w/2])이라 B0 케이스와 맞지 않는다. CASE_SCHEMA 223행이 아직 이 함수를 가리킨다. Dataset 은 고정이라 고치지 않았다.
6. 외부 반환 의존 ⊤ 와 RQ2 재관찰 C(update) 측정은 아직 없다.
파일: FA

## I-2026-12-14-170 — 외부 반환 ⊤ 판정 검토(DECISIONS C-40), 기록 문제의 근본 해결 비교, 새 의심 S4 (2026-12-17, 문서와 정적 집계만 — 엔진 실행 0, 코드 변경 0)

1. C-40 기록: 엔진을 두 번 돌려 비교한다(사용자 원문 포함, 구체 규칙은 확인 대기). ROADMAP 98행·§0.3-2 "남은 것" 에 덧붙였다.
2. 검토(EXTERNAL_TOP_DESIGN.md): 외부 반환 ⊤ 를 만드는 네 곳 모두 감쌀 수 있다. 값 하나 대신 넓지만 ⊤ 가 아닌 범위를 권한다. bool 은 두 값을 따로 돌려야 해 일부 함수는 세 번이다. 세는 칸 다섯. 대상 1,090 함수.
3. 근본 해결 비교(CALLEE_PATH_KEY_DESIGN.md §5a): 안 1(경로 키 + 기록 끄기), 안 2(끝난 뒤 다시 실행), 안 3(조건식 호출을 한 번만 실행 + 루프만 따로 기록 + 경로 키). "확정된 값으로, 경로마다, 정확히 한 번" 을 구조로 보장하는 것은 안 3 이다.
4. 새 의심 S4(미확인): 조건식을 여러 번 평가하면서 그 안의 호출이 상태에 쓴 것도 여러 번 적용된다. 사실이면 출구 상태가 틀린다(RQ3 주 측정). 정적 상한 16 함수, 옛 값에 기대는 쓰기가 보이는 것 9. 조건식에서 내부 함수를 부르는 함수는 736. 시험은 초안의 S4.
5. 사용자 물음 "너가 제안한게 근본 해결책이야?" 에 대한 답: 처음 설계(경로 키)는 겹치는 문제의 해결이고, 기록이 계산의 부수효과라는 원인은 남는다. S4 확인 뒤 안을 정한다.
파일: FB
""".replace("FA", fl(A)).replace("FB", fl(B))
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
for p in B[:6] + A[:4]: print(sha(p), p)
print("LOG", sha("evaluation/reviews/LOG_impl.md"))
