# I-2026-12-13-92 — baseline 정적 조사 shapes_a.py(20ef5cb78c3b) 대 SHAPE_DEFINITIONS_GENERATOR M1–M10 검토

읽은 것: `evaluation/baselines/survey/shapes_a.py`(20ef5cb78c3b), `shape_survey.py` 폐포 부분(135–298, 440–457),
`results/full_survey.summary.json`(44622beb3cdc — 모양별 수만), 생성기 `evaluation/Dataset/ast_conds.py`·`cases_b`(파일럿, 공개 범위).
full_survey.jsonl 은 열지 않았다. 엔진 분석은 돌리지 않았다(엔진 표 `engine_api.yul_builtin_kind` 를 이름으로만 조회).

표시: [과대] 정의보다 넓게 잡음, [과소] 빠뜨림, [오분류], [일치], [문서] 정의 문서 쪽 결함(이번에 고침).

## 공통(폐포·검사)
1. [과소] 라이브러리 public·external 함수 본문을 폐포에 넣지 않는다(`shape_survey._callees` 291). 생성기 Walk 는 visibility 와 무관하게 걷는다 —
   `ast_conds._callee` 165–199(Identifier 갈래 175–177, MemberAccess 갈래 188–192, visibility 검사 없음) → `_descend` 453 이 본문으로 들어가고,
   M7 기록(`_note_lowlevel`·`_note_yul`)은 걸은 본문 안에서 일어난다. 그래서 M7 폐포는 public 라이브러리 본문을 포함한다 → survey 도 넣어야 정의가 같다.
2. [일치] 가상 함수: 둘 다 타깃 선형화의 가장 파생된 구현(생성기 `_most_derived` 152). [문서] 정의 M1 경계의 "referencedDeclaration 기준" 은 코드와 달라 고쳤다.
3. [일치] `checks()` 는 정의의 "검사"(require·assert 첫 인자, if-revert·if-return 거짓 쪽, 그 밖 if 참 쪽, `&&`·`||`·`!` 원자 분해)와 같다.
4. 깊이: survey 는 깊이 무제한, 생성기는 비교·읽기 3·외부 호출 기록 6. by_min_depth 가 있어 대조할 수 있다(A9 최대 3 — 차이 없음).

## M1 (A16·A17)
- [일치] 원자·비교 한쪽의 내부 호출, `_straight`(modifier 없음·require/assert·지역 선언·마지막 `return 식;`)가 정의와 같다.
- [과소] 공통 1(public 라이브러리 getter).
- 참고: sub 에 SafeMath `sub`·`add` 가 많다(정의상 라이브러리 함수 호출이라 맞다).

## M2 (A28)
- [과소] "풀 수 있음" 판정이 타깃 파라미터만 진입 이름으로 본다 → 깊이 ≥1 callee 에서 callee 파라미터로 된 초기화식은 unresolvable 로 간다. 생성기는 호출 지점 인자로 치환한다.
- [과대] 초기화식에 상태변수 참조만 있으면 "storage 읽기" 로 본다 — struct 생성식 `L(a, s)`·함수 호출 인자도 들어온다.
- 작은 차이: index 식 뿌리를 IndexAccess 사슬로도 내려간다(`l.arr[i]`) — 정의는 멤버(또는 변수).

## M3 (A19)
- [일치] msg.sender(또는 직선 getter 가 msg.sender 반환)와 ==/!=, constant·immutable·other, require_ne 표시.
- 작은 차이: constant 의 초기식이 주소 리터럴·정수 상수 식인지는 보지 않는다(수 영향 작음).

## M4 (A20)
- [오분류] typeString 이 `bytes`/`string` 으로 시작하면 dynamic_bytes 로 둔다 → `bytes[]`·`string[]`(동적 **배열**, 원소가 bytes/string)과 `bytes32.length` 가 dynamic_bytes 로 간다. `bytes[]`·`string[]` 은 dynamic_array(그리고 M5 경계의 "원소 입력 형식 없음" 표시)여야 한다.
- [과대] X 의 출처를 거르지 않는다 — 정의는 storage 상태변수·그 경로·타깃 파라미터. 지역 memory 배열(`new address[](2)`)·callee 파라미터도 들어온다.
- [과소] 검사 전 push/pop(written_before)을 따로 두지 않는다(정의 경계).

## M5 (A21)
- [과대] A·B 가 동적 배열인지 보지 않는다(bytes/string 길이 쌍도 센다).
- [과소] 묶음 안 `string[]`·`bytes[]` 배열 별도 표시가 없다(정의 경계).
- [결함] `group_sizes` 를 폐포 노드마다 덮어쓴다(425 행 `arity_pairs = []` 와 501 행 `F.f["A21_length_arity"]["group_sizes"] = …` 가 모두 노드 루프 안) → 마지막 노드의 묶음만 남는다.

## M6 (A3·A8)
- [일치] 결과를 쓰는 비-view(nonpayable·payable) 외부 호출, interface/contract 구분, try 는 사용으로 봄, 저수준 call·staticcall·delegatecall·send 결과 사용.
- [문서] 정의 M1 경계가 `this.f()` 를 M6 으로 적었으나 생성기는 this·super 를 외부 호출에서 뺀다(`_note_external` 589). survey 도 뺀다(A36 따로) → 둘은 같고 문서를 고쳤다.
- [과소] 공통 1(public 라이브러리 안 저수준 호출).

## M7 (A9) — eth_transfer(27-46)와 같아야 함
- [과소] **Yul `selfdestruct` 를 A9 에 넣지 않는다**(A11 terminate 로만). 생성기는 넣는다(`_note_yul` 554–555). 정의 표 `selfdestruct`(Solidity·Yul).
- [일치] Yul call·callcode value 리터럴 0 판정 `("0","0x0","0x00")` 이 생성기 552 행과 글자까지 같다. Solidity 변수 참조는 전송으로 봄(보수적).
- [일치] 0 값 제외의 호출 지점 치환: `_zero_value` 가 폐포 안 모든 호출 지점 인자가 0 일 때만 0 으로 본다 — 생성기의 경로별 치환("모든 경로가 0" 일 때만 빠짐)과 같은 결과. 타깃 자신의 파라미터는 0 아님(입력).
- [일치] transfer/send·call_value·opt_value·new_value·Solidity selfdestruct.
- 작은 차이: constant 가 식(`0 * X`)이면 0 으로 못 본다(보수적, 전송 쪽).
- [과소] 공통 1(public 라이브러리 안 전송).
- 파일럿 대조: A9 pilot_covered 8 = 생성기 cases_b 의 `eth_transfer` 비어 있지 않은 함수 8(unsupported_reasons 에 eth_transfer 8, 그중 yul 우선 2).

## M8 (A12·A13·A11 근사)
- [일치] A12 전역값·A13 입력 밖 값·top 이름 목록이 정의와 같다.
- [과대] A11 state_op 에 `log0–log4`·`keccak256`·`calldataload` 가 들어 있다 — 엔진은 이것들을 해석한다(`engine_api.yul_builtin_kind` → None).
- [과소] 엔진 표에 없는 builtin 은 엔진에서 미지원(control)인데 survey 는 세지 않는다.
- [문서] `.slot`/`.offset` 은 읽기도 pointer(생성기 I-68). survey 는 참조 전체를 센다 → 생성기와 같다. 정의 문구("대입")를 고쳤다.
- 파일럿 대조: A11 pilot_covered 15 = 생성기 cases_b `yul_static` 비어 있지 않은 함수 15.

## M9 (A22)
- [과소] (a) 의 파라미터가 타깃 파라미터뿐 → callee 안 비교의 callee 파라미터 산술은 a_slot_param_arith 로 안 잡힌다.
- [과대] SafeMath `.sub`: 0.8 미만 제한이 없고, 빼는 값이 칸·파라미터인지 보지 않으며, revert 하지 않는 `trySub` 도 센다.

## M10 (A23)
- [일치] payable·payable_check·비-payable msg.value 읽기·Yul callvalue 비교. msg.value 가 낀 비교 전체를 잡아 정의보다 조금 넓지만 정의가 M9 겹침을 허용한다.

## 엔진 필요(A11·A29·A31) — 별도 엔진 실행은 권하지 않음
1. 정확한 수는 생성기 실행이 함수마다 낸다: Yul 미지원 = 케이스 `yul_static`/unsupported yul(엔진 `yul_static`), 옮길 수 없는 키 = 칸 도출, library storage 바인딩 = unsupported library_storage_param.
   - 확인 묶음 함수는 확인 묶음 실행에서, 나머지는 27-45 (3) "확인 묶음을 뺀 나머지 전체로 생성 전수 점검" 에서 나온다. 봉인을 연 뒤 둘을 합치면 모집단 전체의 정확한 수가 된다.
2. 지금 2,653 전부에 엔진을 돌리면 구현 세션이 확인 묶음 함수의 함수별 결과를 보게 된다(27-45 (사) 눈가림과 충돌).
3. 엔진 없이 좁힐 수 있는 것
   - A11 의 builtin 분류를 엔진 표 `yul_builtin_kind` 로 바꾸면 위 M8 과대·과소 중 builtin 쪽은 없어진다(생성기 코드가 아니라 엔진 표다). Yul 문 종류(if·for·switch…)의 지원 여부는 visitor 가 정하므로 여전히 근사다.
   - library storage 바인딩은 `target_functions.json` 의 `requires_storage_binding`(선정 117)로 이미 정적으로 센다.
4. 그래도 봉인 전에 정확한 수가 필요하다면: 함수 id 를 내보내지 않고 모양별 수만 쓰는 스크립트로 415 타깃을 analyze 하고 `yul_static` 을 센다. F0 전수와 같은 규모이며, 지난 전수 시간 기록은 이 세션 기록에서 찾지 못했다 — 먼저 10 타깃으로 시간을 재고 알린 뒤 시작한다.
