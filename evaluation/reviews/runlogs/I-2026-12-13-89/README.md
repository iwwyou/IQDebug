# I-2026-12-13-89 — 파일럿 밖에서 구현 세션이 개별로 본 함수 (확인 묶음 제외용)

요청: 검증 세션(27-45 (사) 확인 묶음 모집단에서 뺄 것). 읽기만 했다 — 엔진·생성기·anvil 실행 없음.

## 파일
1. `excluded_defs.txt` — definition_id 한 줄씩(65). 확실한 것만.
2. `excluded_reasons.txt` — 같은 순서로 `단위 | 계약.sig | 이유(출처 파일:줄)`.
3. `ambiguous.txt` — 이름은 기록에 있으나 넣지 않은 것(24 키)과 그 이유.
4. `index.json`(build_index.py) — 선정 2,653 색인(단위 id = build_deps.tid_of(타깃), 파일럿 표시). 케이스에서 읽은 단위와 0 건 어긋남.
5. `make_list.py` — 판정 규칙과 수동 표(NOT_SEEN·RESOLVE·MANUAL)가 코드 안에 있다. `extract_mentions.py`·`mentions.json` 은 첫 추출(참고).

## 방법
- 기록 141 파일을 읽었다: LOG_impl·KNOWN_ISSUES·DECISIONS·evaluation/*.md·evaluation/Dataset/*.md(·*.py)·temp/*.py·temp/f0_tools/*.py·엔진 코드 주석(engine_api·Interpreter·Analyzer·Domain·Utils).
- 언급 꼴: `계약.함수`, 계약 `함수`(백틱), 회귀 시험 `test_dataset_regressions` CASES(시험과 같은 해소 규칙 — 7 개가 파일럿 밖, Counters.decrement 는 파일럿).
- (계약, 함수 이름)의 선정 정의가 하나뿐이고 파일럿이 아니면 넣었다. 같은 이름의 파일럿 정의가 있으면 파일럿 쪽 언급으로 보고 뺐다(cases_v2·cases_b 는 파일럿 100 만 담는다 — 확인함). 그 14 키를 손으로 다시 봤고, frax ERC721 만 파일럿 밖 판이 기록에 밝혀져 MANUAL 로 넣었다.

## 넣지 않은 것 — 이유가 애매한 무리(ambiguous.txt 밖)
1. 계약 이름만 나온 것(함수 미상): Keep3rV2OracleFactory(파일럿 밖 16)·PrimitiveEngine(9)·DateString(6)·ProxyFactory(6)·Controller(36)·RewardsManager(17)·Consideration(Seaport) 계열(31)·CEther(9)·BSB_Staking*(48) — KNOWN_ISSUES F0 실패 분류, DECISIONS F-19·F-20 halmos 시제품.
2. frax ERC721 단위(ERC721_fefff26c, 17 함수 중 6 개는 목록에 있음): KNOWN_ISSUES I19 "`This 'ERC721'` 9 건" — 어느 9 함수인지 기록에 없음.
3. halmos 1판 배치 373·2판 부분 27(temp/halmos_backup, 2026-12-07 중단): 배치 실행이라 개별로 본 것이 아니다. 시제품에서 개별로 본 UniswapV2Pair.burn 은 목록에 있다(DECISIONS F-21).
4. 일괄 실행: F0(2,653 전부)·옛 케이스 생성(cases/, 2,409)·ctor_deps 전수 — 결과 표를 일괄로 다뤘다. 그중 이름이 기록에 남은 것만 목록에 들어갔다.
5. 파일럿 단위의 형제 함수: 파일럿 75 단위 안의 파일럿 밖 선정 함수 895 개는 파일럿 작업 중 같은 원문 파일을 봤다. 함수 단위로 본 것은 아니라 넣지 않았다 — 뺄지는 검증 세션 판단.
6. 대화 원문(세션 transcript)은 읽지 않았다. 기록에 남지 않은 개별 조회(f0_tools 스크립트를 인자로 돌린 것 등)는 빠졌을 수 있다.
