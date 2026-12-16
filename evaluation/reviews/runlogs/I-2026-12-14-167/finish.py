import hashlib, pathlib
p = pathlib.Path("evaluation/MEASUREMENT_READINESS.md")
t = p.read_bytes().decode("utf-8")
for a, b in [("대상이 `g(5); g(0);` 을 부르고", "대상이 `g(a); g(5);`(a 는 [0,10] 범위)를 부르고"),
             ("한 단계 호출이다(LOG_impl 의 경우 목록 기준). 실행해 보지 않았다.", "한 단계 호출뿐이라 이 모양을 덮지 않는다. 의심은 실행해 보지 않았다.")]:
    assert t.count(a) == 1, a
    t = t.replace(a, b)
p.write_bytes(t.encode("utf-8"))
h = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
txt = """
## I-2026-12-14-167 — 전체 실험 뒤 IQDebug 쪽 측정 준비 점검: C1–C8·RQ1 성공의 정의를 (가)(나)(다)로 분류 (2026-12-17, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-17). 확인 묶음은 새 결함 종류 0(VERIFY_B-2026-12-15-79), 도구 고정(C-38)은 전체 실험이 끝날 때까지 이어진다. 엔진·anvil 은 시작 전에 검증 세션에 묻는다.

산출물: `evaluation/MEASUREMENT_READINESS.md` HASH (새 파일). 코드 읽기로만 만들었다. (나)는 (나-1) 출력·케이스·AST 집계와 (나-2) 소스는 그대로 두고 실행 중에 함수를 감싸거나 세션 내부 객체를 읽는 것으로 나눴다.

요점:
1. 필수 값 중 엔진·engine_api 수정이 꼭 필요한 것은 없다. 조건: "CG3 반환 의존 ⊤" 를 solc AST 의존 분석으로 판정할 때. 이 판정 방식은 ROADMAP §0.3-2 에 미결로 남아 있다. 엔진 데이터 흐름으로 정하면 (다)라 고정이 깨진다. 권장 AST, 사용자 결정 필요.
2. 이름 없는 반환값이 CfgWithStates 에 없다(C-4 의 주 측정 지점). (나-2)로 받는다.
3. 정수 ⊤ 는 top_vars 에 없고 직렬화된 글에는 타입 폭이 없다. (나-2)로 값 객체에서 센다.
4. evaluate 시간에 C3 계산이 들어 있다. 시간 실행과 세는 실행을 나누고 C3 몫을 따로 적는다.
5. C8 의 Continue memo 적중률은 프론트 수정이 필요하나 RQ 에 쓰는 자리가 없어 빼기를 권한다.
6. 의심(미실행): callee 상태·C3 값의 저장 키가 바로 위 함수의 호출 노드라, 중첩 callee 를 여러 문맥에서 부르면 마지막 것만 남는다. termination 이 both 대신 normal_only 로 나올 수 있다. temp/test_c3.py 는 한 단계 호출만 덮는다. 확인에는 짧은 엔진 차례가 필요하다. 사실이어도 (나-2)로 모을 수 있다.
7. 새 스크립트는 고정 밖의 새 폴더 evaluation/measure/ 에 둔다. f0_measure.py 는 정본 케이스가 아닌 자체 기본 입력을 쓰고 S1–S4 를 대상 CFG 에서만 보며 termination 을 남기지 않아 그대로 쓸 수 없다.
""".replace("HASH", h)
assert chr(92) not in txt
with open("evaluation/reviews/LOG_impl.md", "ab") as f:
    f.write(txt.replace("\n", "\r\n").encode("utf-8"))
print("doc", h, "log", hashlib.sha256(pathlib.Path("evaluation/reviews/LOG_impl.md").read_bytes()).hexdigest()[:12])
