# 알려진 엔진 오류

구현 세션 소유. 재현이 확인됐지만 아직 고치지 않은 오류를 적는다. 지원 범위 밖으로 **결정한** 구문은 여기가
아니라 `evaluation/reviews/round9_operations.md` §9 에 있다. 할 일 순서는 `evaluation/ROADMAP.md`.

수치 기준(I3~I16): 타깃 486(`evaluation/Dataset/targets_final.json`, 2026-11-19 폐기 · `temp/dataset_legacy/` 로 옮김), 2026-11-13 빌드·파일럿.
새 데이터셋(415 파일, `evaluation/Dataset/target_functions.json`) 기준 재측정은 `deps/` 재빌드 뒤에 한다.
번호는 바꾸지 않는다. 해결된 항목은 맨 아래 "해결됨" 으로 옮기고 번호를 남긴다.

---

## I3. constructor 의 EXIT 줄이 따라오지 않는다 — S2 위반 153 함수

**빈도 (2026-12-04, F0 d1-c.6 전체 2,653 함수).** 0 — constructor 는 선정 대상이 아니다. 에디터에서 constructor 를 디버깅할 때만 나온다.

**증상.** constructor 본문이 있으면 EXIT 의 `src_line` 이 닫는 `}` 가 아니라 **첫 문장 줄**에 남아 착지 노드 둘이
한 줄에 놓인다. 일반 함수·modifier·fallback·receive 는 정상이다.

**원인 (2026-11-13 확정, 2026-11-06 의 추정을 정정).** EXIT 는 함수와 constructor 모두 `line_info` 의 `}` 줄에
**등록된다**(`ContractAnalyzer.py` 1345–1356, 1398–1408). 문제는 줄 이동 순서다. `_insert_lines`·delete 는 줄마다
`_shift_source_meta(old,new)` 로 `line_info[old]` 를 먼저 `new` 로 옮긴 뒤 `_shift_cfg_meta(old,new)` 를 부른다.
그래서 `_shift_cfg_meta` ①(“`line_info[old]` 에 등록된 노드의 `src_line` 보정”)은 **항상 조건이 거짓인 죽은
코드**다(계측: 모든 호출에서 `old in line_info` 가 False). `src_line` 은 ③(`iter_all_functions()` 전수 스캔)으로만
갱신되는데, constructor 는 `ccf.functions` 가 아니라 `ccf.constructor` 에 있어 ③ 에서 빠진다. 결과적으로
`line_info` 키는 맞는 `}` 줄, `src_line` 은 첫 문장 줄로 두 저장소가 어긋난다.

**더 넓은 문제.** 노드의 줄 위치가 `line_info` 키, `CFGNode.src_line`, `Statement.src_line`, `recorder.ledger`,
노드 이름(`Assign_4`)에 따로 저장된다. 작은 계약 실측에서 constructor 외에도 `catch_join`(src_line 20, line_info
22), 두 줄에 등록된 `if_join`, `line_info` 에 없는 `if_true`·`for_init`·`try_true`·`catch_true` 가 있었다.

**상태.** 국소 수정(① 이 `line_info[new]` 를 보게 하기 → 파일럿 S2 138 → 1, 또는 ③ 에 constructor 추가)은
중복이 남아 임시방편으로 판단해 보류했다(2026-11-13 사용자). 근본 설계(SourceMap·LineAnchor)를 외부 검토했고
합의된 이행 순서는 ① I1 분리 수정(완료) ② 불변식·죽은 앵커 후보·증분↔새분석 차분 하네스 ③ Shadow SourceMap
④ SourceMap + 호환 View ⑤⑥ 노드·문장 앵커 + 죽은 앵커 재바인딩(같은 브랜치) ⑦ 평가 캐시 수명(ledger 의 문장 없는
줄·`_states_cache`) ⑧ 차분 하네스 재실행. `before_envs`·`return_vals` 는 평가마다 실행 사본에서 새로 만들어지고
(`Engine.interpret_function_cfg_for_debug`), `ContractAnalyzer.during_annotations`·`post_annotations` 는 쓰기만 하고
읽는 곳이 없다 — 둘 다 앵커 대상이 아니다.

---

## I6. 여러 줄 문장 안의 라인 주석이 뒤를 삼킨다 — 에디터 경로

**증상.** 슬라이서가 줄을 공백으로 잇는데 `//` 를 지우지 않아 `g(n, // first` ⏎ `1, 2);` 가 `function(⊤)` 이 된다. 예외가
없다. 데이터셋 경로는 `normalize_source` 가 주석을 비워 해당 없다. **에디터 입력만** 남는다.

solc 컴파일 게이트로는 막을 수 없다. 이 소스는 합법이기 때문이다. `engine_api.Diagnostic` 주석에 따르면 solc
게이트는 구현됐다가 꺼진 것이 아니라 **보류**된 상태고 코드가 없다.

**더 넓은 증상 (2026-11-16 관찰).** 여러 줄 문장만이 아니다. 문장 **뒤에 붙은** 줄 주석도 같다. `total = 2; // c` 는
줄이 `;` 로 끝나지 않아 다음 줄들과 합쳐져, `total = 2; // c } g(1, 2);` 한 레코드(9–12행)가 됐다 — 닫는 `}` 와
다음 문장까지 삼켰다. 에디터 입력에서는 흔한 형태다. 미수정.

---

## I10. Yul `x.slot` 등이 렉싱 오류를 낸다

**증상.** 파일럿 출력에 `token recognition error at: '.'` 가 약 25 줄 나온다. assembly 안의 `_preBytes.slot`,
`storageData.slot` 같은 Yul 멤버 접근을 Yul 렉서가 인식하지 못하는 것으로 보인다. I9 와 같은 경로로 분석은 계속된다.
미조사.

---

## I16. 변수를 안 쓰게 된 뒤에도 증분 쪽에 이전 입력이 남는다 — 재현 안 됨, 닫음(2026-11-30, I24-6)

`require(n > 3); total = 1;` → `require(n > 3);` 처럼 `total` 을 더 이상 참조하지 않게 되면, 새 분석은 `total` 슬롯이
없어 EXIT `total` 이 ⊤ 인데 증분은 입력값 `[0,0]` 이다. 이전 소스의 슬롯이나 `related_variables` 가 `update` 뒤에도
남는 것으로 보인다. 조사 전.

---

## I19. evaluate 실패 — 의존성이 풀린 뒤 드러난 것 (2026-11-25 표본, 함수 521 중 196)

표본 = 5 번째 파일마다(파일 83). 많은 순. 원인 조사 전이다.

1. `@IReturn: 'aclManager' is not an interface-typed variable` — 30 (Aave).
2. `using-for lookup: static type of receiver of '.mul(...)' is unknown` — 15.
3. `Cannot join intervals of different type lengths` — 12.
4. `This 'ERC721' is may be array or struct but may not be declared` — 9. 컨트랙트 이름을 식에 쓴 경우로 보인다.
5. `@IReturn: function 'balanceOf' not found in interface 'IERC20Metadata'` — 9. 부모 인터페이스의 함수를 찾지 않는다.
6. `states 없음 (입력 0개 또는 전부 입력 오류)` — 9. 입력이 하나도 없으면 해석하지 않는 구조(`evaluate({})` = 빈 상태) 때문일 수 있다.
   (→ 2026-12-04 F0 전체 0: 원인은 F0 기본 입력이 인덱스 변수에 전 범위를 넣어 규칙 A 로 거부된 것 — I25 6.)
7. `unresolved member '.sub' on UnsignedIntegerInterval` — 6, `Cannot resolve overload for 'mul_'` — 6.
8. 그 밖: Yul `if`·`for` 미지원(명시적 거부), `unsupported 'new' type`, `tuple assignment: right-hand side is not a tuple value`,
   `return join ... BytesSet with UnsignedIntegerInterval`, `'int' object has no attribute 'is_bottom'` 등 각 1~5.

시간 초과: `PeckShield-AaveV3 .../Pool.sol` 은 파일당 540 초 안에 7 함수가 끝나지 않는다(어느 함수인지 미확인).

---

## I20. 해석 결과가 부정확하거나 틀린 곳 — 2026-11-24~25 재현, 미수정

1. ~~빈 동적 배열 접근이 revert 하지 않는다~~ — ✅ 2026-11-26 길이 밖 접근 = 그 경로 ⊥, 빈 배열 pop 도. 함께 찾은 결함: `arr.push(v)` 의 v 를
   멤버 접근식에서 찾아 **push 한 원소가 늘 ⊤** 였다(이전부터) — 호출식의 인자를 넘기게 고쳤다. forge 15 경우 확인.
2. **루프 정밀도.** 길이 3·원소 1,2,3 을 넣은 합 루프가 6 이 아니라 ⊤(widening). mapping 칸 `m[0..2]` 도 같다. sound 하지만 부정확하다.
3. ~~memory 별칭~~ — ✅ 2026-11-27 4단계: heap 객체 + 포인터(`SEMANTICS_LOCATIONS.md` §2.4). forge 17 경우.
4. ~~조건부 포인터~~ — ✅ 2026-11-26 후보 모음 join(I18).
5. ~~멤버 `++`~~ — ✅ 2026-11-26. `x++` 가 넘기는 정수 1 을 복합 대입이 왼쪽 타입의 값으로 바꾼다(`Update.compound_assignment`). `g.v++`·`m[k]++`·`a[1]++`·참조 경유·int·uint8 확인.
6. ✅ 2026-12-01(I24-6-6) `new L.Inner[](2)` 의 원소가 0 이 아니라 ⊤. return 변수를 거친 struct 값(`z = s; return`)은 그 사이 이미 고쳐져 있었다.
7. ✅ 2026-12-01(I24-6-6) `abi.decode(d, (L.Inner))`·`abi.decode(d, (uint256[], uint256))` 가 예외("unrecognised type-list element").
8. ✅ 2026-11-30(I24-6) **편집 중 struct 멤버 추가.** 기존 struct 에 멤버를 더하고 바로 쓰면 `Member 'w' not in struct 's'`. 선언 추가는 증분으로 적용하는데
   이미 만든 상태변수 객체가 옛 멤버를 가진다. 1단계 이전부터 같다.
9. ✅ 2026-11-30(I24-6-5) **S2(한 줄에 착지 노드 둘)** — 새로 해석까지 간 `StakefishERC20Wrapper.mintTo`, `VariableDebtToken.initialize`.
   원인 = 의존성 파일에 정의된 modifier 본문 노드가 그 파일의 줄 번호를 달고 타깃 파일 줄과 섞임.

---

## I18. storage 참조를 통한 쓰기가 원래 상태변수에 반영되지 않는다 — unsound, 2026-11-24 재현

**증상.** 진입 `s[x].v = [2,2]` 일 때 아래는 모두 마지막 `w` 가 `[1,1]` 이어야 하는데 `[2,2]` 다.

- 지역 storage 포인터: `D storage d = s[x]; d.v = 1; w = s[x].v;` (`d.v` 로 읽으면 `[1,1]` 로 맞다)
- 일반 상태 struct: `D storage d = g; d.v = 1; w = g.v;`
- callee 의 storage 파라미터: `function h(D storage p) internal { p.v = 1; }` 뒤 `h(s[x])`·`h(g)`
- 선택자 무효화도 빠진다: `m[s[x].v]` 를 읽고 `d.v = 1` 뒤 다시 읽으면 이전 칸의 값이 그대로 나온다.

직접 쓰기(`s[x].v = 1`)와 memory 파라미터(`h(D memory p)`)는 정상이다. 커밋 `0699ac7` 에서도 같다(2026-11-20 수정 이전).

**원인 (2026-11-24 확인).** (1) 노드 env 복사(`VariableEnv.copy_variables`)가 별칭을 끊는다 — 포인터와 상태변수가 서로 다른 사본이 된다.
(2) callee 는 `param_sources` 되쓰기 뒤에 exit env 의 상태변수 사본이 caller 를 다시 덮는다(`Engine._interpret_callee_body`).
(3) 선언의 데이터 위치가 기록되지 않았다(1단계에서 기록하게 했다). 2단계(storage 참조 = 위치)에서 고친다.

**진행 (2026-11-26).** 지역 포인터는 고쳤다 — `StorageRef`(Domain/Variable.py)가 묶을 때 고정한 경로를 갖고, 읽기·쓰기·선택자 해석에서
그 경로로 펼친다(`Storage.bind_ref`·`expand_refs`). 같은 날 callee storage 파라미터(위치로 넘김)·storage 반환·경로마다 다른 위치(후보 모음)도
고쳐 네 증상 모두 해결 — forge 예제로 확인, 규칙은 `SEMANTICS_LOCATIONS.md`. 이 항목은 해결됨으로 옮길 수 있다.

**규모.** 텍스트 집계로 선정 타깃 파일 중 지역 storage 포인터 선언이 있는 파일 41, 그 이름에 쓰기도 있는 파일 25.
callee storage 파라미터(EnumerableSet 류)는 세지 않았다. 실제 선정 함수에서 틀린 상태가 나오는지는 확인 전.

**상태.** 기록만(2026-11-24 사용자). 수정 전.

---

## I22. 3단계 슬롯 뒤 남은 것 — 2026-11-27

1. ✅ 2026-11-27 **callee 출구에 도달하지 않으면 튜플 대입이 예외** — `Pool.unlockAsset` 의 `(a, b) = unlockAssetInternal(..)` 에서
   기본 입력이 callee 의 `require` 를 모두 막으면 반환값이 None 이고 `Update._update_left_var` 가
   "tuple assignment: right-hand side is not a tuple value" 로 죽었다(3단계 전 코드도 단독 실행하면 같았다 — 표본의 ok 는 실행 순서 탓).
   수정: callee 출구가 ⊥ 이거나 어떤 경로도 닿지 않으면(`_interpret_callee_body`) caller 환경을 ⊥ 로 만들고, 튜플 대입은 ⊥ 경로에서
   반환값이 없으면 아무것도 하지 않는다. 스칼라 대입은 원래 이렇게 동작했다. 확인: 튜플 대입·지역 튜플·튜플 선언·분기 한쪽만 revert·뒤 문장.
2. 🔧 2026-11-27 **F0 기본 입력 생성기** — 새 슬롯 규칙에 맞췄다(`f0_measure.default_values`): 동적 배열은 원소 `F0_ARRAY_ELEMS`(기본 1)개,
   변수 방식이 안 되는 mapping·정적 배열의 변수 index 슬롯은 넣지 않음(= ⊤), 리터럴 index(형변환 상수 `bytes32(0)` 포함)는 그대로.
   표본 521(new13): 실패→ok 3, ok→실패 8. ok→실패는 (가) `.length` 키(아래 5, 생성기에서 다시 거름 → 2 개 복구) (나) 구체 원소 덕에 처음 도달한
   경로의 엔진 공백 — `Cannot join intervals of different type lengths`(Payments 2), `div_` overload 인자 None(claimComp), 재귀 요약의 enum ⊤
   (_aggregateAvailable), using-for `.transfer`·주소 `.balanceOf` 해석(FundsReceiver.drain, PoolToken.withdraw). 미수정.
   **주소 (2026-11-27 사용자 결정)**: 예전엔 주소 슬롯마다 다른 기호 id(= 모든 주소가 서로 다르다)를 줘서, 원소가 구체화되자
   `require(creditLines[id].borrower == msg.sender)` 같은 가드가 항상 거짓 → ⊥ 였다(Pool.closeCreditLine). 이제 주소는 넣지 않는다(⊤).
   `msg.sender` 는 엔진 기본 기호 주소({101}). `==` 는 통과 경로에서 좁혀지고 `!=` 는 좁히지 못한다(정밀도만 손해).
   그러자 주소 슬롯만 있는 함수가 입력 0개가 되어 해석이 건너뛰어졌다(24 함수) → 입력 0개도 ⊤ 로 해석하게 엔진을 바꿨다(`SEMANTICS_LOCATIONS.md` §4).
3. **storage 파라미터끼리의 별칭** — 타깃의 두 storage 파라미터가 같은 칸을 가리키는 입력은 후보에 없다(`SEMANTICS_LOCATIONS.md` §3.2).
4. ✅ 화면 확인 — 2026-11-27 브라우저에서 확인(컨테이너 블록·방식 토글·원소 추가·위치 선택·지금 → 칸). Debug 화면 들여쓰기, 참조 표시의 숨은 이름, length 표시를 함께 고쳤다.
5. ✅ 2026-11-27 **footprint 경로가 다른 struct 의 멤버를 붙인다** — 원인: using-for 호출 `_tokenOwners.length()` 의 후보를 수신자 타입 확인 없이
   모든 using 라이브러리에서 모았다(EnumerableSet.length(UintSet) 까지 따라가 `_tokenOwners._inner._values` 가 생김). 수신자 타입을 알면 첫
   파라미터 타입이 같은 후보만 따라가게 했다(`_derive_debug_slots.candidates`). frax ERC721 `tokenByIndex`·`tokenOfOwnerByIndex` 통과.
6. 🔧 2026-11-27 **표본에서 드러난 엔진 공백** (주소 ⊤·배열 원소 1 개 입력으로 새로 도달한 경로)
   - ✅ 삼항식 두 분기의 정수 폭이 다름(`c ? uint48 : uint256`) — 같은 부호면 넓은 폭으로 맞춰 join(Solidity 공통 타입). Payments 2.
   - ✅ 괄호식 수신자의 using-for(`(a.mul(b)).div(c)`) — 정적 타입이 괄호를 따라 들어간다. ArthPoolInvestorForV2.mintRedeemPart1.
   - ✅ 자기 컨트랙트 이름 한정 호출(`ERC721.ownerOf()`, I19 의 `This 'ERC721' …` 9 건의 원인) — 실행 중인 함수의 컨트랙트·그 조상도
     정적 호출 시작점으로 받는다. frax ERC721 `transferFrom`·`_transfer`·`_burn`.
   - ✅ string·bytes `delete` 의 0 값 = 빈 문자열(리터럴과 같은 표현). ERC721 `_burn`.
   - ✅ 2026-11-27 **enum 값 도메인** — 값 = 멤버 index 의 uint8 구간(`EnumVariable`): 한 멤버 [i,i], 모름 [0,n-1], 0 값 [0,0].
     상태변수·파라미터·입력 안 한 칸 = 모름, 지역 선언·named return·delete = 첫 멤버. `E(x)` 캐스트(범위 밖 = revert → ⊥),
     `type(E).min/max`, havoc = 모름, 디버깅 입력(API `{t:"enum", v}`·화면 select), 표시 = 멤버 이름(`B`, `{B..C}`, `⊤{A..C}`).
     예전: 값이 멤버 이름 문자열·256 비트 구간이 섞였고, 서로 다른 멤버의 합류는 `symbolicJoin(A,B)` 문자열, "모름" 은 첫 멤버(unsound),
     입력 안 한 상태변수·파라미터는 None·`symbolicUint256(None)`, 지역 `S z;` 는 `symbol_z`, `delete st` 예외, `S(x)`·`type(S)` 미지원.
     forge: 범위 밖 캐스트 revert·delete = 0·지역 기본값 0·type().max 확인. 한계: 구간이라 `{A, C}` 합류는 `{A..C}` 로 넓어진다.
   - ✅ 2026-11-27 **@IReturn 수신자 일반화 (사용자 결정 규칙)** — 입력 = "키에 맞는 외부 view 호출들의 반환값 범위", 인자는 키에 없다.
     키 = `<수신자>.f()<반환값 접근>`. 수신자 원문에 메서드 호출이 없으면 원문 그대로(`token`, `s.token`, `pools[pid]`, `IERC20(addr)`,
     `IERC20(s.addr)`; 호출 지점의 이름 — callee 안이면 callee 이름), 있으면 `IFace()`(원문 키로 이름 붙지 않는 그 인터페이스 호출 전부).
     규칙 한 곳: `Interpreter/Semantics/IReturnKey.py` — 슬롯 도출·입력 파싱(문법 `debugIReturn` 의 varRef·빈 캐스트)·실행 조회가 같이 쓴다.
     슬롯 도출은 호출 사슬의 메서드 호출마다 수신자의 정적 타입이 인터페이스이고 그 함수를 선언하면 지점으로 잡는다(예전엔 루트가
     인터페이스 핸들·캐스트일 때만 — `s.token.f()`·`pools[i].f()`·`getPool().f()` 는 슬롯이 없었다). 입력 검증은 수신자 타입을 알 때만
     (예전엔 타깃 범위에서 못 찾는 callee·modifier 지역 핸들을 "is not an interface-typed variable" 로 거부 — 표본 30 함수).
     여러 호출 지점에 걸리는 키는 화면에 "호출 n곳". `test_ireturn_cast` 의 `IF(feeds[t]).get()` 검사를 새 규칙(입력 반영)으로 바꿨다.

## I23. 엔진 실패 묶음 — 2026-11-27 (표본 성공 426 → 472)

✅ 고친 것:
1. `using SafeMath for uint;` — 키 `uint` 와 수신자 타입 `uint256` 을 다른 타입으로 봤다. 조회(`CFG.find_library_function`)에서
   `uint`=`uint256`·`int`=`int256`·`byte`=`bytes1` (의존성 pkl 은 이미 별칭 키로 저장돼 있다). BSB 11 함수.
2. 슬롯 키에 존재하지 않는 경로 — (a) 이름 옮기기가 메서드 호출 인자를 버려 `holders.at(i)` 의 지역 `i` 가 사라짐
   (`depositedTokens[holders.at()]`), (b) 오버로드를 인자 개수로만 골라 `div_(Exp a, ..)` 까지 따라가 `compAccrued[x].mantissa`.
   인자를 남기고, 후보를 인자 정적 타입으로 거른다(`_derive_debug_slots.type_fit`). index 에 함수 호출이 있는 mapping 슬롯은
   변수 방식 불가(사용자 결정 (가)). 규칙 정리 = `DEBUG_SLOTS.md`.
3. 이름 있는 반환의 타입 변환이 `return_types` 만 봐 "4 values for 0 return types" (`Engine._coerce_return`).
4. 정적 타입 계산 빈칸: 중첩 오버로드 `mul_(mul_(a,b),c)`(인자 정적 타입으로 반환 타입 결정), struct 생성자 `Exp({..})`,
   컨트랙트 타입 캐스트 `CToken(c)` = interface 범주, public 상태변수 getter 반환 타입, `payable(x)`, `super.f()`·`this.f()` 반환 타입.
5. 괄호로 싼 리터럴 `(10**9)` 을 상수식으로 보지 않아 연산 폭이 uint256 으로 넓어짐(VVET9 — 3 의 변환 검사로 드러남).

남은 표본 실패 49: Yul 여러 줄 식·`if` 14 · 외부 컨트랙트 타입 멤버(`.onERC721Received`·`.provisionPool`·`IERC721Receiver`·
`type(I).interfaceId`) 14 · `new` struct 배열 4 · callee 출구 막힘 다른 형태의 튜플 대입 3 · 기타 단발.

## I24. 남은 한계·버그 검토와 결정 — 2026-11-30 (4단계 memory 뒤 표본 성공 478 / 521, 실패 43)

측정: 표본 = 5 번째 파일마다(83 파일 · 521 함수). 도구·최신 결과는 `temp/f0_tools/`(`f0_new22` = 기준, `failcat.py`·`cmpgen.py`·`fresh_tb2.py`).
결정 = 2026-11-30 사용자. 표시: 🔧 고침 예정 · ⛔ 명시적 미지원 유지 · ⏸ 보류.

### 24-1. 표본 실패 43

1. **Yul 14** — 여러 줄 Yul 문장 8(전부 Seaport), Yul `if` 7(Seaport 6, GovernorBravo `delegateTo` 1).
   🔧 여러 줄 문장은 괄호 균형이 맞을 때까지 줄을 모아 한 문장으로 파싱(편집 시 그 문장을 다시 파싱, CFG 줄 = 문장 첫 줄).
   Seaport 는 Yul 로 memory 포인터를 직접 다뤄(`mload(add(ptr, 0x20))`) 파싱 뒤에도 막힐 수 있다 — 효과 불확실.
   🔧 Yul `if` = 조건 분기·합류. ⛔ 해석할 수 없는 assembly(`.slot` 등)는 지금처럼 CFG 는 만들고 evaluate 에서 이유를 밝혀 거부
   (건너뛰면 조용히 틀린다).
2. **외부 호출의 부가 형태 10 + 구체 컨트랙트 캐스트 호출 1** — `IERC721Receiver.onERC721Received.selector`(import 한 인터페이스 이름이
   `try` 안에서 미해결), `.onERC1155Received`·`.onERC1155BatchReceived`, `controller.provisionPool.address`·`controller.provisionPool()`
   (abstract 컨트랙트 타입), `type(I).interfaceId`, `UniswapPairOracle(addr).consult(..)`(ArthPool `getCollateralGMUBalance` — 인터페이스가
   아닌 컨트랙트로 캐스트한 외부 호출이 None, IReturn 슬롯 없음). 🔧 `.selector`·`interfaceId` = bytes4 ⊤, `.address` = 수신자 주소,
   컨트랙트 타입 수신자의 외부 호출 = 인터페이스 호출과 같은 IReturn 규칙.
3. **`new C(..)` 컨트랙트 생성 4**(Aave PoolConfigurator `initReserves`). 🔧 새 주소 ⊤, 생성자는 실행하지 않는다(다른 인스턴스의 storage —
   외부 호출과 같은 취급). 논문: 타깃 컨트랙트 밖 인스턴스의 모델링은 범위 밖.
4. **구현 없는 함수의 튜플 반환 None 3**(OracleAbstract `readLower` 의 `(rate, ) = _readAll(inBase)`). 🔧 요약이 named return·반환 타입을 보게.
5. **엔진 결함 9 — 원인 분석(작은 예제로 재현)**. 🔧 전부.
   1. FullMath `mulDivRoundingUp` — **조용히 틀림.** `Interval.modulo` 가 제수 구간에 0 이 있으면 결과 전체를 ⊥ 로 만든다
      (`x % [0,max]` = "항상 revert"; `divide` 는 0 을 빼고 계산한다). `mulmod`·`addmod` 도 이 경로. 그 결과 `if` 두 갈래가 모두 불가가 되고,
      `Engine._run_worklist` 가 이때 후속 노드에 ⊥ 도 넣지 않고 `continue` 해 불변식 오류. 고칠 곳: modulo(0 제외), 두 갈래 불가 시 ⊥ 전파
      (require 분기와 같은 패턴).
   2. MinHeap `addToHeap` — `uint256 index = self.heapSize++;` 식 안의 후위 증감이 None(`evaluate_unary_operator` 가 `++`/`--` 를 처리하지 않음).
   3. MinHeap `popFromHeap` — **조용히 틀림.** `self.heap[--self.heapSize]` 의 감소가 무시돼 heapSize 가 [1,max] 그대로 → 루프 본문 전체 ⊥ →
      while 출구 미해석 불변식 오류. 추가 의심: `A && B` 의 거짓 갈래도 ⊥ — B 를 단락 없이 평가하는 듯(2·3 수정 뒤 재확인).
   4. BorrowLogic `executeBorrow` — `while ((firstCollateralPosition >>= 2) > 0)` 조건 안 복합 대입이 실행되지 않아 `'id'` 미선언
      (UserConfiguration `_getFirstAssetAsCollateralId`; unchecked 와 무관함을 확인).
   5. BorrowLogic `executeRepay` 등 2 — `DataTypes.InterestRateMode(params.rateMode)` 라이브러리 이름이 붙은 enum 캐스트를 라이브러리 함수
      호출로 봐 `library call 'None'`.
   6. ArthPool — 위 2 의 컨트랙트 캐스트 외부 호출.
   7. VVET9 `transfer` → `transferFrom` — 조건 `allowance[src][msg.sender] != max` 로 좁힐 때 index `msg.sender` 까지 변수처럼 좁히려다
      `'str'.identifier`. 전역값 index 는 좁히지 않는다.
   8. AOC_BEP `initialize` — 몸체가 빈 함수에 modifier(`__Context_init_unchained() internal onlyInitializing {}`). modifier 합성
      (`Engine._compose_modifiers`)이 `fn_entry → fn_exit` 간선을 두 번 지운다(NetworkXError).
   - 2·3·4 는 **식 안의 부수효과**(`x++`·`--x`·`(x = e)`·`(x op= e)` 를 식으로 씀) 한 계열이다. 데이터셋 고유 파일 775 개에 약 30 줄:
     permit `nonces[owner]++`(NFTPermit, UniswapV2ERC20, AnyswapV4Token), `require(nonce == nonces[signatory]++)`(Comp, SushiToken),
     `babcde[k++] = ..`(StringHelpers), `if ((amount = balanceOf(token)) > 0)`(Payment). nonce 증가가 사라지면 상태가 조용히 틀린다 — 최우선.

### 24-2. 설계상 한계 — ⛔ 명시적 미지원 유지

1. ✅ (2026-12-03 해소 — 이 줄은 늦게 고침) **memory 객체를 확정되지 않은 index 에 별칭 저장** — 이제 거부하지 않고 고를 수 있는 칸마다
   "옛 객체 또는 새 객체"(DECISIONS D2-13(e), `Engine._store_memory_pointer`, `test_memory_model`).
2. **assembly `.slot`** — 데이터셋 고유 파일에 대입 15 · 읽기 14. 논문 예시 후보:
   - VotingPower `VotingPowerStorage.appStorage()`: `bytes32 position = keccak256("voting.power.app.storage"); assembly { app.slot := position }`
     (고정 위치 저장소 패턴 — 가장 짧고 전형적).
   - OpenZeppelin `StorageSlotUpgradeable.getAddressSlot(bytes32 slot)`: `assembly { r.slot := slot }`(AOC_BEP).
   - Element Finance `Storage.addressPtr(name)`: `offset = keccak256(abi.encodePacked(typehash, name)); assembly { data.slot := offset }`.
   - BytesLib(DistributorGovernance): `sload(_preBytes.slot)`·`sstore(_preBytes.slot, ..)` 슬롯 직접 읽기·쓰기.
3. **pop·delete 뒤 떠 있는 storage 참조 사용** — 데이터셋에서 참조를 묶은 뒤 같은 배열을 pop/delete 하는 함수 6 곳, **그 뒤 참조를 쓰는 곳 0**.
   가장 가까운 예 = OpenZeppelin `EnumerableMap._remove`: `MapEntry storage lastEntry = map._entries[lastIndex];` → `map._entries.pop();`
   (pop 뒤에는 쓰지 않아 안전). 논문 예시는 forge 로 검증한 합성 예제(참조로 쓴 값이 다음 `push()` 원소로 나타남, `SEMANTICS_LOCATIONS.md`).

### 24-3. 조용히 틀릴 수 있는 것 — 🔧 (24-1 의 부수효과·modulo 를 맨 앞에)

1. `bytes`·`string` memory 바이트 단위 수정 별칭(`b2 = b; b2[0] = x` 뒤 `b` 그대로) — 별칭이 생기는 문장을 감지해 명시적 거부.
2. `this.f()` 가 반환한 memory 를 포인터로 다룸 — 외부 호출이라 ABI 복사로 바꾼다.
3. I20-8 편집 중 struct 멤버 추가(증분 경로의 옛 객체).
4. I16 — 재현부터.

### 24-4. 건전하지만 덜 정밀한 것

1. 📝 enum 합류 `{A..C}` → 멤버 집합(≤256) — 하지 않음(2026-12-01, I24-6-6). 합류가 사이 멤버를 포함하는 정밀도 손실, 건전.
2. 🔧 주소 `!=` — 한쪽이 값 하나, 다른 쪽이 유한 집합이면 그 값을 뺀다.
3. 🔧 I20-6(`new S[](n)` 원소 0), I20-7(`abi.decode` struct·배열 타입 = 그 타입의 ⊤).
4. ✅ 2026-12-01(I24-6-7) 같은 칸 관계(`d = s[x]` 뒤 `s[x]`) — 숨은 index 변수 → 묶은 index 식 대응(`Storage.ref_alias`).
5. 📝 storage 파라미터끼리 별칭(I22-3) — 위치 입력이 "앞선 같은 타입 파라미터" 를 후보로 주므로 기본값(서로 다른 칸)을 가정으로 문서화만.
6. ⏸ 루프 widening 합(I20-2).

### 24-5. 탐색 불변식 — 🔧 B1(탐색 모듈 추출)과 함께: I3(S2 153), I8, I20-9.

진행 순서: 24-1-5 의 부수효과·modulo·두 갈래 ⊥ → 24-3 → 24-1 나머지(작은 것, Yul) → 24-4 → 24-5(B1).

### 24-6. 진행 기록

1. ✅ 2026-11-30 **식 안의 부수효과·나머지 연산 0 제수·두 갈래 불가·단락 평가** (24-1-5 의 1–4) — 표본 성공 478 → 482, 성공→실패 0
   (`temp/f0_tools/f0_new24`, 탐색 불변식 검사 포함), 둘 다 성공한 478 함수의 출구 ⊤ 변수 1842 → 1839.
   - `Interpreter/Semantics/SideEffects.py`(새): 문장·조건 노드를 해석하기 전에 효과를 평가 순서대로 실행하고 식을 부수효과 없는 식으로
     바꾼다(`++x`·`(x = e)`·`(x op= e)` → `x`, `x++` → `x - 1`). `&&`·`||` 오른쪽·삼항식 갈래 안의 효과는 **조건부 효과**
     (Guarded — "조건이 실행 극성인 env 에 효과" ⊔ "효과 없는 env"): DSMath/SafeMath `require(y == 0 || (z = x * y) / y == x)`.
     같은 자리를 한 식에서 두 번 바꾸거나 바꾸면서 읽으면 명시적 거부.
   - `Engine`: 문장 직전 효과 실행, 조건 노드는 출력 상태에 한 번 적용하고 정제·가능성 검사·루프 간선·반복 추정은 부수효과 없는 식
     (`_cond_expr`, 조건이 증분 modify 로 바뀌면 다시 만든다). 두 갈래 모두 불가 → 두 후속에 ⊥ 전파(예전 `continue`).
   - `Domain/Interval.modulo`: 제수가 정확히 0 일 때만 ⊥, 0 을 포함하면 0 을 빼고 계산, 결과 크기 ≤ 피제수 크기(unsigned·signed).
   - `Evaluation`: `A && B`·`A || B` 는 B 를 A 가 참(거짓)인 env 에서 평가(A 에 호출이 있으면 예전 방식). 폴백 대입식 평가가 연산자를 본다.
   - `engine_api._derive_debug_slots`: 식 안의 증감·대입도 "footprint 안에서 바뀌는 이름" 에 넣는다(mapping 변수 방식 판정).
   - 회귀 `temp/test_side_effects.py`(13 검사), forge 로 같은 예제의 실제 값 확인(c1·c2·c4·c5·c7).
   - 남은 표본 실패 39 = 24-1 의 1–4, 5-5(enum 한정 캐스트 2), 5-6(ArthPool), 5-7(VVET9), 5-8(AOC_BEP).
2. ✅ 2026-11-30 **24-3 조용히 틀릴 수 있는 것** — 표본 482 그대로, 성공→실패 0(`f0_new25`), 회귀 스크립트 전부 이전과 같음.
   - bytes 원소 쓰기(사용자 결정 (나)): 쓴 변수 ⊤ + memory 면 env·heap 객체 안의 모든 memory bytes·string ⊤ + callee 에서 썼으면 돌아와 호출자
     쪽도 ⊤(`Update.havoc_memory_bytes`, `Engine.invoke_callee`). 예전엔 `Literal context '0' not handled` 로 전부 실패(데이터셋 46 곳 ·
     8 파일 — Strings.toString, ERC721 tokenURI, RevertReasonParser 등).
   - **새로 찾아 고침 — bytes·bytesN 원소 읽기가 조용히 틀림**: `b[1]`·`h[3]` 이 원소가 아니라 index 값(1, 3)을 bytes1 로 돌려줬다
     (`evaluate_index_access_context` 의 폴백). 이제 bytes1 ⊤.
   - `this.f()` 의 memory 인자·반환: **이미 복사로 처리됨**(4단계에서 `kind == "this"` 를 별칭에서 뺐다) — 24-3-2 의 판단이 틀렸다. 회귀만 추가.
   - I20-8: struct·enum 본문 안의 추가도 선언 수준 편집처럼 전체 재분석(`engine_api.update`, `_struct_enum_body_lines`). 증분 = 새 분석.
   - I16: 재현 안 됨(증분·새 분석의 슬롯·출구 값 같음, 사라진 슬롯의 옛 입력은 무시) — 그 사이 변경으로 해소된 것으로 보고 닫는다.
   - 회귀 `temp/test_bytes_incremental.py`(9 검사).
3. ✅ 2026-11-30 **24-1 작은 수정 묶음** — 표본 482 → 504(`f0_new26`). 그 측정의 성공→실패 2(`bytes32` 0 값, 아래 마지막 항목)는 바로 고쳐
   두 함수 단독 재실행으로 확인(표본 재측정은 다음 묶음 때). 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py`(8 검사).
   - 몸체가 빈 함수 + modifier: 합성이 같은 간선을 두 번 지움 → `_` 앞을 바로 `_` 다음으로(AOC_BEP).
   - 정제(assume) 중 바탕 칸을 못 찾으면 건너뜀(VVET9 — `src != msg.sender` 로 src 가 ⊥ 인 경로).
   - 라이브러리 한정 enum 캐스트 `DataTypes.Mode(x)`(BorrowLogic 2).
   - 이름 없는 반환을 선언하고 return 없이 끝나는 함수(빈 virtual 기본 구현) = 타입의 0(OracleAbstract 3). `_zero_of` 가 bytesN 심볼 값도 0 으로.
   - `new C(..)` = 새 주소 ⊤, 생성자 미실행(1단계 뒤 컨트랙트 타입 범주가 "contract" 인데 "userDefined" 만 봤다; Aave·Pool·TrancheFactory 4).
   - 함수 타입 멤버 `.selector`(bytes4 ⊤)·`.address`(수신자 주소)·`type(I).interfaceId`(bytes4 ⊤) — 바탕을 값으로 평가하지 않는다.
   - 외부 호출 반환 타입 조회·IReturn 조립이 이름 있는 반환(`returns (uint256 amountOut)`)을 void 로 봤다 → `declared_return_types`(ArthPool).
   - **새로 찾음 — `if` 안의 try/catch 가 해석을 끝내지 못함**(이전부터): revert 로 끝나는 catch 의 `catch_join` 은 들어오는 간선이 없는데
     합류 노드가 그것을 기다렸고, 기다리는 합류 노드가 둘 이상이면 서로 미루며 무한 반복(ERC1155 `_doSafeTransferAcceptanceCheck`,
     ERC721 `_checkOnERC721Received`). `_run_worklist` 가 도달 가능한 선행만 기다리고, 서로 기다리기만 하면 명시적 불변식 오류.
   - 남은 표본 실패 = Yul(Seaport·GovernorBravo·Proxy `switch`/`return`) — 24-7 검토.
4. ✅ 2026-11-30 **24-7 Yul 범위 확정(사용자 결정 (나))** — 표본 504 → 489(`f0_new27`), 성공→실패 17, 실패→성공 2(`bytes32` 0 값).
   - 해석하는 것: 산술·비트·비교 builtin, 환경값 읽기(`caller`·`timestamp` 등 → 전역 변수 값 또는 ⊤), `let`·Solidity 변수 대입,
     문장 수준 `revert`. 그 밖은 전부 **명시적 미지원**(CFG 는 만들고 evaluate 에서 이유를 밝혀 거부):
     memory·storage 직접 연산(`mload`·`mstore`·`mstore8`·`sload`·`sstore`·`tload`·`msize`·`*copy`), 외부 호출(`call`·`staticcall`·
     `delegatecall`·`callcode`)·생성(`create`·`create2`), 제어 흐름(`if`·`switch`·`for`·사용자 정의 `function`·`leave`·`break`·`continue`),
     `return`·`stop`, `.slot`·`.offset`, 참조 타입 변수에 대입.
   - 예전엔 읽기 = ⊤, 쓰기 = 겹칠 수 있는 memory 변수·상태변수 havoc 으로 근사했다(건전). memory·storage 모델을 Yul 에 연결하지 않는다는
     원칙에 맞춰 근사 대신 거부로 바꿨다(`YulEval._MEMORY_STORAGE`, `EnhancedYulVisitor` 의 파싱 실패 메시지가 구문 이름을 밝힘).
   - **대가**: 성공→실패 17 은 전부 `mload` — OpenZeppelin `Address.verifyCallResult` 의 revert 사유 전달
     (`let returndata_size := mload(returndata)  revert(add(32, returndata), returndata_size)`). 호출 성공 여부가 ⊤ 라 이 경로가 해석되므로
     SafeERC20·`functionCall*` 을 거치는 함수가 모두 실패한다(Address 8, Payments 7, StakingRewards 2). 전체 F0 에서 더 크게 나타날 것.
   - 남은 표본 실패 32: `mload` 21 · `sload` 5(Proxy) · Yul `if` 5(Seaport 4, GovernorBravo 1) · `mstore` 1.
5. ✅ 2026-11-30 **24-5 B1 탐색 모듈 추출 + 표본 S2 위반 8 함수**.
   - `frontend/src/debug/navCore.ts`(새): 탐색 연산의 의미론을 순수 함수로 — 설정 C = (stack, bps, F+, F-, folded, msg),
     연산마다 `(ctx, C, 인자) → C'`. `useNavigation.ts` 는 설정 하나를 React 상태로 들고 연산을 적용하는 얇은 훅(`NavState` 계약 그대로).
     B3 테스트 `frontend/test/navCore.test.ts`(19, `npm run test:nav` — Node 22 type stripping, 새 의존성 없음).
   - 표본 S2 위반 8 함수(f0_new27)의 원인은 I3·I8 이 아니라 **modifier** 두 가지였다:
     (가) 한 헤더 줄에 modifier 마다 인자 바인딩 노드(`M::ARGS`)가 하나씩 — StakingRewards `_stake` 22행에 셋.
     실행 순서(헤더 → modifier 본문 → 헤더 → …)는 실제 실행에 충실하므로 그대로 두고(사용자 결정), 위치를 (파일, 줄, modifier 호출 순번)으로
     세분했다. 줄만 주는 연산(breakpoint·Jump)은 첫 호출 = 함수 진입점(`navGraph.isLineAnchor`, K1 과 같은 원칙). 코드 창은 지금 들어가는
     modifier 호출 토큰을 표시한다.
     (나) 의존성 파일 부모의 modifier 본문(I20-9). 프레임은 그대로 두고 **노드 단위로 파일을 따라간다**(사용자 결정 — modifier 는 `_` 로 본문을
     감싸므로 호출 프레임이 아니다): 엔진이 펼친 modifier 노드에 출처(`origin` = 정의 컨트랙트·의존성 여부·줄 범위)를 붙이고
     (`Engine._compose_modifiers`, `ContractAnalyzer._find_in_ancestors(with_owner=True)`, `engine_api.NodeOrigin`·`ModifierSite`),
     프론트는 노드의 파일 = origin 이면 그 파일, 아니면 프레임 파일. 코드 창은 커서 노드의 파일(의존성이면 `depContents`)을 보이고,
     breakpoint 키도 그 파일. 같은 파일 부모의 modifier 도 같은 규칙(예전엔 함수 범위 밖이라 커서 줄이 안 보였다).
   - S2 정의 = **위치 단사성**: 위치 (파일, 줄, modifier 호출)마다 착지 노드 최대 1(`temp/test_nav_symmetry.py`, f0_measure 의 nav 단계가 공유).
     8 함수 모두 S1–S4 위반 0. ⚠ 논문 쪽 S2 서술(`paper/SEMANTICS_AUDIT.md`)은 논문 세션이 맞춰야 한다.
   - I3(constructor EXIT 줄)·I8(`} catch {}`)은 표본에 나오지 않았다 — 전체 F0 에서 빈도를 보고 다시 판단.
   - 2026-12-01 Previous Breakpoint 버튼·연산 제거(D4 결정대로 — 코드에 남아 있었다).
6. ✅ 2026-12-01 **24-4 정밀도 (2·3)** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 13 검사. 표본 재측정은 아직(CPU 부하로 중단, 다음 측정 때).
   - **24-4-2 의 실제 원인 = 도달 불가 갈래가 합류를 오염**. 주소 `!=` 좁히기 자체는 이미 있었다(한쪽 값 하나 · 다른 쪽 유한 집합이면 뺀다).
     정제는 불가능한 갈래를 "변수 하나를 ⊥" 로 나타내는데, 합류(`VariableEnv._merge_by_mode`)가 그 환경을 변수별로 합쳐 실행되지 않은 경로의
     낡은 값이 살아 있는 갈래에 섞였다 — `a == owner` 일 때 `if (b != owner) r = 1; else r = 2;` 뒤 r = 전 범위(정답 [2,2]). 이제 도달 불가 환경
     (변수 하나라도 ⊥ — 엔진의 infeasibility 기준과 같다)은 join·widen 의 항등원. 건전성은 그대로다: 그런 환경에서는 원래 문장을 실행하지 않는다.
     주소만이 아니라 모든 정제 갈래에 해당한다(표본의 부분 ⊥ 노드 431 이 후보).
   - I20-6: `new S[](n)` 의 struct·주소·bytes·enum 원소 = 0(`delete` 와 같은 0 만들기). I20-7: `abi.decode` 타입 목록의 struct·배열·enum·컨트랙트 타입
     = 그 타입의 ⊤(`Evaluation._soltype_of_type_expr`).
   - 새로 찾음(미수정): **한 줄 struct 선언**(`struct S { uint a; uint b; }`)이 있으면 뒤 컨트랙트가 인식되지 않는다("target contract 'C' is not
     defined"). 평가 데이터셋(`norm_sources`)에는 0 건 — 에디터 입력 경로만. I6(여러 줄 문장의 주석)과 같은 슬라이서 계열로 보인다.
   - 📝 **24-4-1 enum 멤버 집합은 하지 않는다(2026-12-01 사용자 결정 — 덜 정밀하지만 건전, 한계로 문서화)** — enum 은 11-27 에 멤버 번호 구간(uint8)으로 바꿔 합류·비교·좁히기를 정수 구간 연산에 맡겼다.
     멤버 집합으로 가려면 도메인을 하나 더 두고(구간 + 멤버 비트마스크의 축소 곱) 합류·`==`/`!=` 평가·정제·표시·복사를 손봐야 한다.
     데이터셋 소스 2,387 파일 중 enum 선언 78 파일, 표본 슬롯 4,096 중 enum 7 — 효과에 비해 비용이 크다.
7. ✅ 2026-12-01 **24-4-4 storage 참조의 같은 칸 관계** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 18 검사.
   - `D storage d = s[x]` 의 숨은 index 변수 `d␞k0` 는 x 를 다시 대입하기 전까지 x 와 같은 값 → 그동안 `d.v` 와 `s[x].v` 를 같은 선택자 칸으로 해석
     (`Storage.ref_alias`, 호출 대응과 같은 must-alias). `e = d` 는 대응을 잇는다. 끊는 때: index 식이 읽는 변수·숨은 변수 재대입, callee 진입·복귀.
     예전: `d.v = 1` 뒤 `s[x].v` = `[1,2]`, `s[x].v = 7` 뒤 `d.v` = ⊤(입력 없는 요약과 join) — 둘 다 이제 정확.
   - 건전성 확인: 분기·루프에서 x 가 바뀌는 경우·다시 묶기·callee 안 재대입은 넓게 남는다. forge Cases.sol 범위 입력 7 경우 전부 구체 결과와 같은 구간.
   - 남은 손실: callee 파라미터를 index 로 묶은 참조(`g(x)` 안 `s[k]`)는 대응을 잇지 않는다(파라미터 재대입 추적이 호출 대응과 따로 — 잇다가 틀리지 않게).
   - 표본(`temp/f0_tools/f0_new31`, 24-6-6·24-6-7 모두 반영) vs `f0_new28`: 성공 489 그대로, 성공↔실패 0, S1–S4 위반 0, 출구 ⊤ 1871 → 1868
     (Payments `claimableBalance` 6 → 3), 출구 변수 14973 → 14948(같은 칸으로 합쳐져 따로 보이던 선택자 칸이 준 것 — ComptrollerG7 5 함수 등).
     24-6-6 만 넣은 `f0_new30` 은 출구 ⊤ 그대로(기본 입력이 전 범위라 ⊥ 갈래가 드묾 — 좁힌 입력의 RQ2·RQ3 에서 드러날 개선).
     ⚠ `f0_new30_mixed` 는 측정 준비 실수로 17 파일이 f0_new31 판으로 덮인 디렉터리 — 쓰지 않는다.
8. ✅ 2026-12-01 **immutable 확인·정리** — 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 19 검사.
   - immutable 은 **이미 디버깅 입력(슬롯)이다**. 선언 줄은 상수 문맥으로 분류되지만 실제 파싱은 `stateVariableDeclaration` 이라
     `process_state_variable` 로 간다(상수 경로는 `constant` 키워드만). `baselines/EXPERIMENT_PLAN.md` 0.6-2 의 "엔진이 isConstant 로 슬롯에서 뺀다"
     는 지금 코드와 다르다(그 문서는 baseline 세션 소관 — 사용자가 전달).
   - 고친 것: immutable 에 `isImmutable` 표시(`EnhancedSolidityVisitor.visitStateVariableDeclaration`) → 대상을 모르는 호출의 요약(구현 없는 internal
     함수·internal 함수 포인터, `Evaluation._unimplemented_call_summary`·`_call_function_pointer`)이 ⊤ 로 지우지 않는다(건전 — 배포 뒤 바뀌지 않음).
     외부 호출(CG3)은 원래 상태를 지우지 않는다(효과 미모델링) — immutable 이 유지된 것은 그래서였다.
   - 초기화식이 **컴파일 타임 상수식**인 immutable(`uint256 immutable fee = 30;`, `= BASE * 2 + 1`)은 constant 처럼 고정하고 슬롯에서 뺀다
     (2026-12-01 사용자 결정 — 배포 뒤 값이 그것 하나뿐). 판정 = `ContractAnalyzer.compile_time_constant` 성공. 생성자 대입·`msg.sender`·
     생성자 인자 등에 기대는 immutable 은 입력 슬롯.
   - **측정 도구 결함(표본만)**: 측정 사본에 `evaluation/DAppSCAN`·`evaluation/solc` 가 없어 F0 의 AST 단계가 늘 `ModuleNotFoundError: select_targets`
     였다 — 표본(f0_new22~31)의 `ast`(미구현 함수 도달·immutable 참조·abstract) 항목은 전부 비어 있다. 저장소에서 돌린 11-20 전체 F0 는 정상.
     `temp/f0_tools/mkf0.py` 가 사본의 `compile_survey.R` 을 실제 저장소로 바꾸게 고쳤다(이미 바꾼 사본에 다시 쓰면 거부).
9. ✅ 2026-12-01 **D1 입력 생성기(d1-a.2)와 외부 검토 라운드 10 반영** — `evaluation/Dataset/make_cases.py`·`CASE_SCHEMA.md`,
   검토 요청 `evaluation/reviews/REVIEW_PROMPT_round10_input_generator.md`. 회귀 전부 이전과 같음 + `temp/test_engine_gaps.py` 21 검사.
   - 생성기: 값 → 경로 두 단계(상태변수 index 의 순서 의존 제거), 주소 별칭 id 를 엔진 예약값(0·1=`address(this)`·100·101)과 겹치지 않게(1000+N —
     예전엔 a1 = 1 = `address(this)` 라 `balanceOf[_from]`·`balanceOf[address(this)]` 가 "디버그 입력 모순"), mapping 한 개에 한 방식(리터럴 index 와
     변수 방식이 섞이면 값 방식 `m[address(id)]` 로), 범위 실험용 `index_sources`·`reinstantiate`(폭 w > 0 에서 baseline 이 조합마다 경로를 다시 만든다),
     입력 거부 케이스 분리(`_invalid/`), 시간 초과·비정상 종료 함수 보충(기록 수 = 선정 함수 수), overload 해석 근거 확인, 메타데이터(엔진 커밋·
     슬롯 fingerprint·소스 해시), `completeness`(full / partial), 다른 슬롯을 읽는 index(`numCheckpoints[delegates[user]]`)의 구체 경로.
   - F0: 성공 = 분석 완료 — S1–S4 위반이 있으면 `nav_violation`(예전엔 위반이 있어도 `ok`). `_literal_indexes` 가 index 없는 키를 리터럴로 보던 것.
   - **엔진 결함 2 — 구체 입력이 드러낸 "도달 불가 경로를 계속 해석"**: (1) 루프 본문이 늘 revert 하면(길이 0 배열 읽기) 루프 출구 env 가 빈 `{}` 라
     ⊥ 로 판정되지 않아 뒤 문장이 "may not be declared" 로 죽음(`Engine.fixpoint` — 출구 흐름이 없으면 ⊥ env, BSB `getStakersList`).
     (2) 대입 오른쪽의 호출이 정상 출구 없이 끝나도 왼쪽을 ⊥ env 에 써 memory struct 를 "묶기 전에 쓴 storage 참조" 로 보고 죽음
     (`Engine._interpret_assignment` — 오른쪽 평가 뒤 env 가 ⊥ 면 건너뜀, Pool `unlockAsset`). 둘 다 F0 의 전 범위 입력에서는 경로가 살아 있어 숨어 있었다.
   - 검토가 남긴 것(미착수): F0 AST 호출 추적의 `super.f()`·library 멤버 호출 누락, 시간 초과를 함수 초과·파일 예산 소진으로 구분,
     탐색 검사를 실제 TypeScript 모듈로, IReturn mock 의 호출 지점 식별자(D1-c), RQ1 주 결과 = D1 입력(F0 입력은 보조).

## I25. 전체 케이스 생성(d1-c.3) 실패 묶음 — 2026-12-03 (415 파일 · 2,653 함수 → 유효 케이스 2,170)

기준: 의존성 전체 재빌드(2026-12-03, 415 전부 Complete) 뒤 `make_cases.py --validate` 전체. 기록은 `evaluation/Dataset/cases/_validate/rows.jsonl`.
같은 날 고친 것(해결): 규칙 A 분석 이름 폭주(VotingEscrow 165 s·Aave 로직 라이브러리 3 GB → 1–2 s), using-for 한정자 타입 이름(놓침),
타깃 오버로드 한정자 타입 이름(Compound `mul_` 8 함수 structure 실패), `Refine.py` ⊥ 구간 TypeError, 의존성 빌드가 엔진보다 오래돼 상수 immutable 이 슬롯으로 샘.

1. **인라인 어셈블리 — 235 함수(evaluate).** Yul 메모리·저장소 연산(`mload`·`sstore` …) 111, Yul 제어 흐름 62, `.slot`/`.offset` 62.
   지원 범위 결정 사항(round9 §9)이라 버그가 아니다 — 케이스에서 빠지는 수로 보고한다.
2. **엔진 버그 — 49 함수(evaluate, 미수정).**
   - 주소 멤버를 못 찾음(`.sendValue`·`.update` 등 using-for 라이브러리 함수 미해석) 15 — Keep3rV2OracleFactory 등.
   - 이름 미해결(`UnresolvedName: … may be elementary variable`) 5, `… may be array or struct` 1 — Consideration(Seaport) 계열.
   - 값 객체에 멤버 없음(`unresolved member … on Variables`) 4 — DateString, (`on MappingVariable`) 2 — PrimitiveEngine.
   - `AttributeError` 3 — CompoundLens.getGovBravoProposals, ConsiderationPure._convertOrdersToAdvanced, StringHelpers.parseAddr.
   - 외부 호출 반환 타입 미해결(GovernorAlpha.proposals()·Comp.delegates()) 4 — CompoundLens(인터페이스가 아니라 컨트랙트 타입 수신자).
   - 디버그 입력 위치를 못 찾음(`VarRefMemberAccess (member: mantissa|selector) (base: None)`) 4 — Controller, RewardsManager.
   - callee capture 실패 2(ProxyFactory), using-for 수신자 정적 타입 미상 1(CDaiDelegate.accrueInterest), Yul 의 enum 대입 1,
     storage 참조를 묶기 전에 씀 1, `TypeError: - None` 1(MinHeap.removeExpiryFromHeap — Refine 과 다른 곳), memory 에 StorageRef 대입 1,
     BytesSet 시프트 1, 리터럴 좌변 1, return join str↔BytesSet 1, `type(UniswapV2Pair).creationCode` 1.
3. **메모리 상한(3 GB) — evaluate 단계 5 함수.** `Multicall.multicall`(두 판, 최대 4.5 GB), `StringHelpers.strConcat`, `TemplateUtils.getTemplates`,
   `DepositContract.get_deposit_root`, `AaveProtocolDataProvider.getAllReservesTokens`. 공통점: bytes·string·배열을 루프에서 다룬다 — 해석 쪽 폭주 의심
   (규칙 A 단계 상한 6 함수는 이름 폭주 수정으로 해결). 생성기는 상한을 넘은 함수만 빼고 같은 타깃의 나머지는 이어서 처리한다(2026-12-03).
4. **시간 초과 5 함수**(타깃 하나 15 분 상한), **입력 거부 119**(대부분 인덱스 진입 값 미정 — 원인 셋, 사용자 결정 대기: keccak 상수 키·주소→정수 형변환·
   거부 키 처리 정책).

5. **경과 — d1-c.4 → d1-c.5 → d1-c.6 (2026-12-04).** 유효 케이스 2,358 → 2,398 → **2,409**, 메모리 상한 7 → 0 → 0, 입력 거부 2 → 0 → 0.
   - d1-c.6 의 evaluate 실패 241 은 **전부 인라인 어셈블리**(1 의 지원 범위 결정). 위 2 의 엔진 버그 묶음은 d1-c.4~c.6 사이에 모두 고쳤다
     (DECISIONS D2-24–31: 블록 닫기·라이브러리/리터럴 오버로드·지역변수 0 기본값·do-while·구문 오류·입력 칸·시그니처).
   - 함수 시간 초과 3(PrimitiveEngine `swap` evaluate, VariableDebtToken `initialize`·`balanceOf` analyze)은 **엔진 원인이 아니다**:
     단독 재실행 64 s·1 s·1 s. VariableDebtToken 두 건의 기록 시간(4,453 s·8,436 s)은 PC 절전 구간과 맞는다(Windows Kernel-Power 506→507,
     07:27:14 → 09:47:53 = 8,439 s) — 감시 스레드가 깨어난 뒤 경과 시간을 재서 끊었다. 측정용 생성은 절전을 끄고 다시 돌려야 한다.
     `swap` 은 원래 무거운 함수(d1-c.5 165 s, B5 대상).
   - completeness full 1,430 → 1,697, partial 968 → 712(D2-30 입력 칸 정리). 슬롯 합 20,670 → 19,484, 미입력 3,246 → 1,980.
   - **입력 값이 불변식을 어겨 늘 revert 하는 케이스 24**(정상 출구 도달 가능 → 불가): 예전엔 그 칸이 비어(⊤) 두 갈래가 다 살았는데,
     이제 채워지면서 생성기의 구체값이 계약 불변식과 어긋난다. 엔진 결과는 그 입력의 실제 실행과 같다 — 예: EnumerableSet `_indexes[v] = 10`
     인데 `_values.length = 3` → `_values[9]` 범위 밖 Panic(AccessControl·ERC721·MerkleDistributor 계열), Aave `dropReserve` 의
     `totalSupply() = 120 ≠ 0` → `validateDropReserve` revert. 생성기 품질 문제(케이스 가치)이지 엔진 버그가 아니다 — baseline 세션이 정상 출구 비율을
     볼 때 참고. 반대로 불가 → 가능 3(Quickselect 2 — do-while, Vesting `_claim`).
   - **긴 해석 시간 = 255주 루프의 설계상 비용, 엔진 결함 아님 (B5, 2026-12-04).** VotingEscrow(Amplify) `_delegate` 의 시간 초과(단독 82–680 s,
     기계 부하로 흔들림)와 F0 `ve.sol`(veMULTI) 파일 제한 900 s 초과는 Curve 계열 `_checkpoint`·`_supply_at` 의 `for (i = 0; i <= 255 / < 255; …)`
     를 지연 widening 규칙(d = min(N̂, 300), 2026-10-23 결정)대로 끝까지 도는 비용이다 — 본문이 매 반복 `timeIndex += WEEK`·`epoch += 1` 로 값을
     바꿔 그 전에 수렴하지 않는다. forge 실행(같은 케이스 입력, solc 0.8.4)도 두 `_checkpoint` 모두 256 회 다 돈다(break 없음, epoch 10 → 522, gas 1,750 만).
     `ve.sol` 900 s 의 내역: 분석 110 s + 평가 770 s, 그중 `_checkpoint` 를 부르는 11 함수가 약 740 s(함수당 35–166 s), `balanceOfAtNFT` 2(128 회
     이분 탐색) 약 30 s. 제한에 걸려 못 잰 7 함수는 단독(케이스 입력)으로 6 정상(`totalSupply` 계열 15–22 s), `_tokenURI` 1 은 Base64 Yul 미지원.
     d1-c.6 생성기는 함수당 제한이라 `ve.sol` 케이스 35 가 정상 생성됐다. 지연 시간 지표는 생성 중 기록(`eval_sec`)을 쓰지 말고 같은 조건에서 따로 잰다.
     (참고: F0 기본 입력(전 범위)은 인덱스 변수에서 규칙 A 로 거부돼 states 없음이 된다 — `totalSupply` 계열 등 F0 "states 없음" 109 의 원인.
     → 아래 6 에서 해소.)

6. **F0 재측정 (2026-12-04, S3·I8 수정 + 규칙 A 기본 입력, 2,653 함수).** 이전 ok 2,236 / evaluate 406 / 시간 초과 7 / S1–S4 위반 4
   → **ok 2,357 / evaluate 296 / 시간 초과 0 / 위반 0**(S1–S4 전부 0).
   - `f0_measure` 기본 입력이 규칙 A 를 지킨다: 인덱스 변수(`index_vars_info`)의 정수 칸은 전 범위 대신 값 하나(GlobalVar 는 `make_cases.CONTEXT`
     값, 나머지 0). "states 없음" 109 → 0: 108 ok, 1(VestingVault `claim`)은 실행이 진행돼 Yul `.slot` 미지원이 드러났다.
   - 이전 시간 초과 7 = `ve.sol` 함수(위 B5) — 이번엔 끝까지 돌아 6 ok, `_tokenURI` Yul 미지원.
   - 실행 중 ComptrollerG7 이 900 s 를 넘겨 마지막 4 함수가 빠졌으나 **엔진 원인 아님**: 13:30–14:30 에 돈 파일만 분석·평가가 일제히 3–4 배
     느렸고(인덱스 변수 없는 함수도 4.5 → 18 s) 14:32 이후는 이전과 같다. 단독 재실행 43 함수 모두 ok, 268 s(이전 269 s). 위 수치는 재실행 반영.
     이 실행의 시간 기록은 지연 시간 지표로 쓰지 않는다.
   - 경로가 바뀐 경우: Consideration 계열 3 함수가 Yul `mload` 실패 → ok(인덱스가 값 하나로 정해져 assembly 에 닿지 않음 — EXIT ⊥ 변수 16–33 개로,
     대부분 revert 경로로 끝났을 가능성; ok ≠ 본문 전체 실행). ConsiderationInternal `_performFinalChecksAndExecuteOrders` 는
     `merge: 변수 종류가 다르다 (Variables vs StorageRef)` → Yul `mstore` 로 실패 이유가 바뀌었다 — **merge 결함은 고쳐진 게 아니라 가려졌을 수 있다**(미조사).
   - solc 호출 대상 대조(`evaluation/Dataset/solc_resolution_check.py`, 393 타깃): 정확 일치 5,988 · 느슨 일치 304(modifier 안 호출 — 실행 중 함수
     표기 차이로 줄·호출 이름 대응) · **mismatch 0 · unmatched 0** · 오류 0. 이전 mismatch 195·unmatched 305 는 대조 스크립트 개선 전 실행
     (`array` vs `address[]` 표기, modifier 호출 지점)이었다. 데이터셋 안에서 엔진이 solc 와 다른 함수를 조용히 고른 경우는 없다.

## I32. 결정성 수정(D2-42) 뒤 남은 것 — 2026-12-05

외부 LLM 검토가 지적한 것과 D2-42 가 다루지 않은 것. 우선순위 순.
1. ~~참조 의미론 검증~~ — ✅ 2026-12-05 확인: forge 6 경우(`temp/ref_semantics/RefSem.sol`, `test_ref_semantics`) 전부 건전. 3 정확(같은 함수
   두 번 호출이 돌려준 참조, 별칭 대조군, 묶은 뒤 인덱스 변경), 3 넓음(`saved = r` 뒤 재바인딩 total [10,20]/forge 10, 루프 뒤 불확실한 참조로 쓰기
   [7,10]/10·[7,20]/7 — weak 로 됨, 복사해 둔 참조로 쓰기 [10,99]/99). 넓은 것은 루프 머리가 모든 반복의 i 를 합치는 비관계형 손실 — saved 가 r 을
   "따라 움직이는" 위험은 틀린 값이 아니라 정밀도 손실로만 나타났다(루프 본문이 머리의 합친 i 로 해석되므로). 정밀도를 올리려면 루프 펼치기·관계형 도메인.
2. **주소로 짓는 다른 이름** — 24 비트 자르기는 2026-12-05 전부 없앴다(`Storage.heap_name`, 호출 인자 객체 `arg:…@id`, 호출 프레임 `@id` —
   서로 다른 지점이 겹치는 위험). 남은 것: 이름이 주소라 실행 간 비교 불가(`heap_name(site)`·shadow `@{id(stmt)}`·`symbolic_index_`·`new_`·`temp_`).
   원래 객체를 넘기는 한 실행 안에서는 안정 — **결과에는 영향 없음**(결정성 회귀로 확인). 프로그램 위치 기반 이름(함수·문장·식 경로)으로 한 번에
   정리하는 것은 다음 단계(외부 검토 권고안).
3. narrowing 종료(N_MAX 30) — 2026-12-05 구현 확인: 수렴 상태에서 transfer 를 다시 적용하는 표준 하강 반복이고 join 노드는 위 경계만 좁힌다
   (`Interval.narrow`) → transfer 가 단조면 어디서 끊어도 건전. 결함이 아니라 보증용 검사(post-fixpoint 단언) 후보로 남긴다.
4. `.k<n>` 번호 — 후보 순서가 바뀌면 다른 index 가 같은 번호를 공유해 index 범위가 넓어질 수 있다 → 정밀도 위험(값이 넓어질 뿐, 범위 밖 index 는
   그 경로 ⊥). 후보 순서는 이제 결정적(D2-42). 확인만.
5. ~~`traverse_loop_nodes` 가 루프 밖 노드를 담는가~~ — 2026-12-05 확인: 함수 출구 sink(`RETURN`·`ERROR`)가 루프 노드 집합에 들어가지만 엔진이
   처리한다 — 루프 안 `return`/`break`/`revert` 5 경우(n 구체·범위) 값이 정확([7,100]·[100,107]·revert 경로 제외 등).

---

## I30. F0 비-Yul 실패 — 남은 것 (2026-12-04)

F0 d1-c.6 재측정의 evaluate 실패 296 중 Yul 288 을 뺀 8 과 가려진 1. 1–4 는 해결(아래 해결됨 I30), 남은 것:
1. ~~D2-41 최소 재현 회귀 사례~~ — 작은 예제 15 개로는 재현 못 함(수정 전에도 통과) → 실제 함수로 회귀(`test_dataset_regressions`: Seaport
   `_applyCriteriaResolvers` 이유가 포인터 오류가 아니라 Yul — 수정 전 코드로는 실패 확인, 2026-12-05). 같은 테스트가 I28·I30 의 고친 함수 7 개를
   F0 조건(기본 입력·새 의존성 빌드)으로 다시 돌린다 — 전부 기대대로(ok).
2. ConsiderationInternal `_performFinalChecksAndExecuteOrders` 의 `merge: Variables 와 StorageRef` 는 같은 계열로 추정 — 지금은 Yul `mstore` 에
   가려져 확인할 수 없다.
3. Yul — Seaport 2(함수 타입·enum 변수에 Yul 대입)와 288 은 명시적 미지원(DECISIONS E-14).

---

## I49. 중첩 callee 를 여러 경로에서 부르면 마지막 호출의 상태만 남는다 — Step Into 가 틀린 값을 보이고 종료 양상이 틀린다 (2026-12-17) — 고침 승인됨(DECISIONS C-42)

재현(검증 세션 엔진 실행, VERIFY I-2026-12-14-167 회신, 엔진 지문 f1edb4b7d4a1):

```solidity
contract C {
    uint256 x;                                   // 입력 [0,10]
    uint256 public t;                            // 입력 [0,0]
    function h(uint256 z) internal {
        require(z > 5);
        t = z;
    }
    function g(uint256 y) internal {
        h(y);
    }
    function f() public {
        g(x);
        g(7);
    }
}
```

- 종료 양상이 `normal_only`, `sources` 가 빈 목록이다. 맞는 답은 `both`(첫 `g(x)` 에서 z ≤ 5 면 revert).
- `callees` 에 h 가 하나뿐이다. require 를 뺀 같은 계약에서 그 상태는 z = [7,7] 이다. `g(x)` → `h` 로 들어가도 [7,7] 이 보인다. 맞는 값은 [0,10].
- `g(7); g(x);` 순서이거나 h 를 바로 부르면(`h(x); h(7);`) `both` 로 맞다.

원인: `Engine._capture_callee_states` 의 저장 키가 (바로 위 함수의 호출 노드, 순번, 컨트랙트, 함수)라서 `g` 안의 h 호출은 어느 경로로 왔든 같은 키다.
`engine_api` 의 `callees`·`per_node`·C3 값이 모두 이 키를 쓴다.
영향: Step Into 로 보는 callee 상태, `may_fail`, `termination`. 대상 함수의 상태와 출구 상태는 이 저장소를 쓰지 않는다.
규모(solc AST 정적 상한, 선정 2,653): 겹치는 호출 자리가 있는 함수 375, 그중 겹치는 callee 에 직접 쓴 require·assert·revert 가 있는 함수 171.
고침 설계: `evaluation/CALLEE_PATH_KEY_DESIGN.md`(LOG_impl I-168). 같은 자리의 다른 결함은 I51·I52 다.

## I50. Continue 가 같은 함수의 두 호출을 구별하지 못해 도달 가능한 breakpoint 를 건너뛴다 (2026-12-17) — 고침 승인됨(DECISIONS C-42)

재현(Node 로 `navCore.ts` 를 바로 실행, 손으로 만든 CFG, `evaluation/reviews/runlogs/I-2026-12-14-168/continue_memo_probe.test.ts`):
대상의 두 줄이 같은 함수 h 를 부른다. h 안의 breakpoint 가 첫 호출에서는 도달 불가, 둘째 호출에서는 도달 가능하다.
Continue 는 함수 끝(EXIT)으로 간다. 맞는 답은 둘째 호출 안의 breakpoint 다. 도달 가능한 쪽이 첫 호출이면 맞게 멈춘다.
원인: `findNext` 의 `memoKey` 가 (파일, 노드, 깊이, `cfg.entry`)인데 같은 함수의 CFG 는 노드 uid 와 entry 가 같다. 첫 호출에서 얻은 "없음" 을 둘째 호출에 다시 쓴다.
고침: `memoKey` 에 프레임의 `cfgKey` 를 넣는다. 범위: 같은 함수를 두 경로 이상에서 부르는 함수 815(정적 상한). 엔진과는 무관하다.

## I51. 조건식 안에서 상태를 바꾸는 호출이 여러 번 실행되고 단락이 지켜지지 않는다 — 출구 상태가 틀린다 (2026-12-17) — 고침 승인됨(DECISIONS C-42)

재현(검증 세션 엔진 실행 2026-12-17, 엔진 지문 f1edb4b7d4a1, `evaluation/reviews/runlogs/I-2026-12-14-172/test_cond_calls.draft.py` 와 `…-168/test_callee_paths.draft.py`).
`inc()` 는 `t += 1; return true;`, `dec()` 는 `t -= 1; return t;` 다. 틀린 값 → 맞는 값:

1. `require(inc() && inc())`, t = 0 → 출구 t = [4,4]. 맞는 값 2.
2. `require(inc() && x < 100)` → t = [2,2]. 맞는 값 1.
3. `require(inc() && t == 1)`, t = 0 → 출구 ⊥. 맞는 값 1.
4. `require(t == 0 && inc())`, t = 0 → 출구 ⊥. 맞는 값 1.
5. `if (x > 5 && inc())`, x = 1 → t = [1,1]. 맞는 값 0(오른쪽은 실행되지 않는다).
6. `require(x == 1 || inc())`, x = 1 → t = [1,1]. 맞는 값 0.
7. `while (dec() > 0) { x += 1; }`, t = 3, x = 0 → x = [0,0]. 맞는 값 2.

조건 전체가 호출 하나이면(`require(inc())`, `if (add())`) 맞다.

원인: 조건식 하나를 여러 자리에서 평가하고, 평가할 때마다 안의 호출이 환경에 쓴다.
- `Refine._update_logical_condition` 이 정제 전에 왼쪽과 오른쪽을 모두 평가한다(단락 없음). `_update_comparison_condition`·`_update_single_condition` 도 평가한다.
- 정제한 그 환경에서 `Engine._branch_feasible` 이 조건 전체를 다시 평가한다. 루프는 지연값을 정하는 `_estimate_loop_iterations` 도 진입 환경에서 평가한다.
- 호출 하나뿐인 조건이 맞는 까닭: 호출식의 연산자는 `'()'` 라 정제가 아무것도 하지 않고 돌아간다. 그래서 `_branch_feasible` 의 한 번만 남는다. 한 번만 실행하는 장치가 따로 있는 것은 아니다.
- 반대 방향의 잘못도 있다. 오른쪽에만 호출이 있으면 `_short_circuit` 이 환경의 **사본**에서 오른쪽을 평가하고 버린다. 조건이 아닌 문장(`bool ok = x > 5 && inc();`)이면 쓰기가 사라진다(코드 읽기, 미재현).

규모(solc AST 정적 상한, 선정 2,653, `runlogs/I-2026-12-14-174/shapes_static.json`): 조건식에서 쓰는 내부 호출이 있는 함수 16. 그중 호출 하나뿐인 조건 9(지금도 맞다), 비교와 섞인 것 7(CToken 4, Borrowable·Pool 3 — 여러 번 실행된다),
`&&`·`||`·`!`·반복문과 섞인 것 0. 조건이 아닌 문장의 단락 오른쪽·삼항 갈래·대입 왼쪽에 쓰는 호출이 있는 함수 0.

## I52. callee 기록이 실제로 실행된 것과 다르다 — 조건식 안 호출의 값, 루프 탈출 요약, 오버로드·modifier 의 구조 (2026-12-17) — 고침 승인됨(DECISIONS C-42)

재현(I51 과 같은 실행, `test_callee_paths.draft.py` S1–S3). 대상 함수의 상태에는 영향이 없고 Step Into 와 종료 양상에 영향이 있다.

1. **조건식 안 호출(S1):** `require(h(x) && x > 5)`, x = [0,10] → h 의 z 가 [6,10]. 맞는 값 [0,10]. 정제한 환경에서 다시 평가한 호출의 기록이 남는다. 정적 상한 736 함수.
2. **루프 탈출 요약(S2):** `h(x); h(7);` 에서 두 h 의 탈출 경로가 모두 `normal` 이다. 맞는 값은 첫 h 에 `return` 도 있어야 한다. 요약을 살아 있는 노드에서 마지막에 읽기 때문이다. 정적 상한 89 함수.
3. **오버로드(S3):** `h(x, 1)` 로 들어가면 다른 오버로드 `h(uint256)` 의 구조가 나오고 상태가 없다. 구조를 이름으로만 다시 찾기 때문이다. 정적 상한 548 함수.
4. **modifier(S3):** modifier 가 붙은 callee 로 들어가면 modifier 의 줄(require 노드)이 없다. 합치기 전 구조를 쓰기 때문이다. 정적 상한 118 함수.

## 해결됨

### I33. 같은 mapping 에 구체 키 칸이 있으면 옮길 수 없는 접근의 "전체" 칸이 사라진다 — 완전성 표시 누락 (2026-12-07) — ✅ 2026-12-10

**증상.** 함수가 같은 mapping 을 진입 시점 칸으로 옮길 수 없는 키(지역변수 등)와 옮길 수 있는 키 둘 다로 읽으면, 슬롯 도출이
옮길 수 없는 쪽의 "mapping 전체" 칸(valueKind array)을 만들지 않는다. 예: OZ `_burn` 의 `address owner = ERC721.ownerOf(tokenId);
… _balances[owner] -= 1;` 과 `_beforeTokenTransfer(owner, address(0))` → `ERC721.balanceOf(address(0))` 의 `_balances[address(0)]` —
`_balances[address(0)]` 칸만 남고 `_balances` 전체 칸이 없다. 구체 키 접근을 빼면 전체 칸이 다시 생긴다(이름 없는 호출·`B.f()` 모두 같음).

**영향.** 값의 효과는 같다(그 접근은 IQDebug ⊤, baseline 0). 그러나 전체 칸이 있으면 생성기가 `unfilled`("mapping 전체 슬롯")로 적어
케이스가 partial 이 되는데, 이 경우엔 표시가 없어 **full 로 잡힐 수 있다** — 완전성 집계가 실제보다 좋게 나온다.

**재현.** 2026-12-07 D2-43(기반 이름 호출) 대조에서 TestNFT.burn(`_balances` → `_balances[address(0)]`). 최소 예는
`temp/i33_whole_slot/`(based·plain·plain_without_keyed — 마지막 것만 `_balances` 전체 칸이 나온다, 함수 `burn`) — 고칠 때 회귀 테스트로 옮길 것. 원인 위치(슬롯 정리 단계의 규칙)는 아직 찾지 않았다.

**다음.** 원인 규칙을 찾아, 옮길 수 없는 접근이 남아 있으면 구체 키 칸과 함께 전체 칸(또는 그 접근의 unfilled 사유)을 남기게 한다.

**2026-12-10 조사.** 원인 = `engine_api._derive_debug_slots` 2 단계(상태변수 스칼라)의 규칙 — 뿌리가 `compound_roots`(키 경로 칸이 하나라도
있는 뿌리)면 mapping·배열 전체 칸을 만들지 않는다(10-28 최초 복사 때부터, "원소 접근 칸이 없을 때만 전체 칸" 설계). 옮길 수 없는 접근은
라벨이 None 이 되어도 뿌리를 `scalars` 에 넣으므로, 전체 칸이 사실상 "옮길 수 없는 접근이 있다" 표시였고 구체 키 칸(죽은 코드의 것이라도)이
생기면 그 표시가 사라졌다. 영향은 완전성 표시뿐(입력·해석 무관). 옮길 수 없는 키에 사용자가 구체 키 칸을 더하면 실행이 그 값을 쓴다
(`temp/test_i33_dynamic_key.py`). 같은 날 키 식 바꿔 쓰기(`evaluation/KEY_REWRITE_DESIGN.md` §1)로 옮길 수 있는 접근이 늘었고, 바꿔 쓴 칸을
만들 때는 같은 뿌리에 "먼저 쓰여" 바꾸지 못한 문맥이 있으면 새 칸을 만들지 않아 이 결함을 키우지 않게 했다. 남은 수정(옮길 수 없는 뿌리를
기록해 2 단계 규칙에서 빼기)은 미적용.

**수정(2026-12-10, 사용자 승인).** `untranslatable_roots` — 어느 칸으로도 옮기지 못한 접근(동등 라벨도 없음, 또는 먼저 쓰여 동등이 아님)이 남은
상태변수 뿌리는 키 칸이 있어도 전체 칸을 남긴다(생성기가 채우지 못해 `whole_mapping` → partial). 순수 대입 `m[k] = v` 의 왼쪽은 읽지 않으므로
세지 않는다(`pure_lhs`) — 그 뿌리를 참조 상태변수(`scalars`)로도 넣지 않아, 쓰기만 하는 callee 접근 때문에 전체 칸이 생기던 예전 과대근사(ve `_addTokenToOwnerList`)도 없앴다. 키 식 바꿔 쓰기 때 넣은 임시 규칙(먼저 쓰인 문맥이 있는 뿌리엔 새 칸을 만들지 않음)은 이 수정으로 대체했다.
파일럿 d2-a.6: 드러난 옮길 수 없는 읽기 — SushiToken `numCheckpoints`, VotingEscrow `slopeChanges`, ve `slope_changes`(전부 이미 partial 이던 케이스). 케이스 full 112 → 115(182 케이스 기준, 쓰기만 하던 전체 칸이 사라짐: ve `_transferFrom` 등).
회귀 `temp/test_key_rewrite.py`(burn · writeOnly).

### I48. 자기 주소로 하는 저수준 호출(call·delegatecall·transfer·send)의 상태 변화를 모델링하지 않는다 — `address(this).call(…)` 뒤 상태가 입력 그대로 (2026-12-16) — 한계(사용자 결정: 고치지 않음, DECISIONS C-2 넓힘)

재현(VERIFY_I-2026-12-14-161 §4, 검증 세션 엔진 재현, 엔진 HEAD 51cdbe0): bal [10,10] 에서 `address(this).call(abi.encodeWithSignature("pay(uint256)", 5))` 를 돌리면
IQDebug 출구 bal 은 [10,10] 이다. 실제로는 호출이 성공해 bal = 5 다.
원인: `Evaluation.evaluate_member_access_context` 의 주소 내장 멤버 길(3-A AddressSet)은 call·delegatecall·staticcall 결과를 (bool ⊤, returndata 심볼)로,
send 를 bool ⊤ 로, transfer 를 None 으로 돌릴 뿐 호출 대상의 상태 효과를 두지 않는다. 대상이 자기 자신이면 자기 함수·receive·fallback 이 자기 storage 를
바꿀 수 있으므로 비건전하다. staticcall 은 상태를 바꿀 수 없어 해당하지 않는다. I-157 전부터 있던 동작이다(회귀 아님).
범위(사용자 결정 2026-12-16, DECISIONS C-2 넓힘): "외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출이 만드는 상태 변화는, 다시 들어온 함수가 같은 함수든 다른 함수든 모델링하지 않는다. 다른 계약이 대상을 다시 부르는 경우와 대상이 자기 주소로 저수준 호출(call·delegatecall·transfer·send)을 하는 경우가 여기에 든다. 소스에 직접 적힌 내부 호출, this.f(), I(address(this)).f() 는 해석한다."
다른 계약을 거쳐 대상으로 다시 들어오는 재진입도 같은 문장에 든다(외부 코드가 없어 원래부터 모델링하지 않았다).
풀이(2026-12-16 덧말, 출처: 검증 세션 풀이 — 논문 세션 P-105, LOG_impl I-162 덧붙임. 뜻을 바꾸지 않는 풀이이며 사용자 확정 문장은 고치지 않는다): 수신자가 정적으로 this 로 보이지 않는 호출(예: 자기 주소를 담은 변수로 부르는 I(self).f() — self_cast_receiver 는 값으로 this 를 담은 변수를 보지 않음, D2-47)은 외부 호출로 다루므로 첫 절(외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출)에 든다.
규모(선정 2,653 함수, 엔진 없음, solc AST 걸음 — LOG_impl I-2026-12-14-161, `evaluation/reviews/runlogs/I-2026-12-14-161/addrthis_static.json` a45b01b3d42f):
`address(this)`·`payable(address(this))` 수신자의 call 0·transfer 0·send 0, delegatecall 2 자리(2 함수, Multicall.multicall). Multicall 은 상태변수가 없는 abstract 라
바뀔 자기 상태가 없어 실험 영향은 0 이다(검증 세션 확인). 같은 걸음에서 staticcall 은 9 자리(해당 없음).
정밀한 고침 설계(나중 작업의 출발점, 지금 구현하지 않음):
1. call·delegatecall 의 데이터가 정적으로 풀리면(`abi.encodeWithSignature("리터럴")`·`abi.encodeWithSelector(this.f.selector, …)`·`abi.encodeCall(this.f, …)`)
   그 시그니처의 자기 함수를 this.f() 처럼 실행한다.
2. 맞는 함수가 없으면 fallback 을 실행하고, fallback 도 없으면 호출이 실패한다(상태 그대로, 결과 false).
3. 안쪽 실행이 revert 할 수 있으면 상태는 실행 뒤 상태와 호출 전 상태(되돌림)의 join, 결과 bool 도 그에 맞춘다.
4. transfer·send 는 receive(없으면 fallback)를 실행한다. 둘 다 없으면 transfer 는 revert, send 는 false 이고 상태는 그대로다.
5. 데이터를 정적으로 모르면 변경 가능한 상태변수 전체 ⊤(D2-37 미구현 요약과 같은 장치).
초안(wip, 5 번만 — 늘 상태 ⊤, 엔진 실행·시험 없음): `evaluation/reviews/runlogs/I-2026-12-14-162/wip/` Evaluation.py 668d7854f3a3 · IReturnKey.py 5cd60ba9ba72.
수신자 판정 `IReturnKey.self_address_receiver`(I-161 의 바깥 형변환 규칙과 반대쪽 — 바깥이 address·payable 이고 벗기면 this)와
상태 ⊤ 함수 `Evaluation._havoc_mutable_state` 는 정밀한 고침에도 그대로 쓸 수 있다. 엔진 파일은 HEAD 판으로 되돌렸다(LOG_impl I-2026-12-14-162).
경위: 사용자는 처음 "엔진 고침"(자기 주소 저수준 call·delegatecall 뒤 상태 ⊤)을 골랐다가 범위를 다시 물었고, "fallback 이 없으면 상태는 그대로일 수 있지 않나" 와 "외부 호출로 내 상태가 바뀌는 재진입도 모델링하지 않았다" 를 짚은 뒤 한계로 바꾸었다.

### I47. IReturn 키 규칙이 `payable(x)` 를 메서드 호출로 본다 — `IFace(payable(x)).f()` 의 키가 `IFace().f()` 로 묶인다 (2026-12-16) — 기록(사용자 결정: 고치지 않음, 영향 0)

꼴: 외부 호출의 수신자 식 안에 `payable(x)` 가 있고, 그 밖에는 형변환 아닌 호출이 없는 interface 호출(`IERC20(payable(a)).balanceOf(u)`).
원인: visitor 는 `payable(x)` 를 `PayableFunctionCallContext` 호출 모양(function = 식별자 `payable`, 문맥 없음)으로 만든다. `Interpreter/Semantics/IReturnKey.is_cast` 는
`TypeConversion` 문맥이나 `IdentifierExpContext` 함수 이름이 타입 이름일 때만 형변환으로 보므로 `payable(x)` 를 형변환으로 보지 않고,
`has_method_call` 이 참이 되어 `receiver_key` 가 원문 대신 `IFace()` 를 낸다. 그래서 수신자가 서로 다른 두 호출이 한 칸으로 묶일 수 있고,
하네스 짝짓기(cg2_callsite — 칸의 수신자 글을 원문 호출식과 짝지음)가 원문 `IFace(payable(a))` 를 찾지 못할 수 있다.
DECISIONS D2-23("@IReturn 키의 캐스트 수신자는 기본 타입·인터페이스 캐스트의 중첩을 받는다") 과 어긋난다 — `payable(x)` 는 주소 형변환이다.
생성기 d2-b.17(DECISIONS 27-66)은 키를 엔진 규칙에 맞추므로 이 규칙도 그대로 따른다(`ast_conds._has_engine_call`). 자기 캐스트 판정(D2-47 `self_cast_receiver`)은 payable 을 형변환으로 벗긴다.
규모(선정 2,653 함수, 엔진 없음, solc AST 걸음 — LOG_impl I-2026-12-14-158, `evaluation/reviews/runlogs/I-2026-12-14-158/payable_static.json` 9f25647ae9cc):
payable 때문에만 IFace() 키가 되는 IReturn 칸 후보(view·pure, 결과 씀)가 있는 함수 0, 그중 다른 수신자가 한 칸으로 묶이는 함수 0, 하네스 짝짓기에 닿을 수 있는 함수 0.
수신자에 payable 이 든 interface 호출은 4 자리(4 함수)뿐이고 모두 nonview 이거나 결과를 버려 칸 키가 생기지 않는다 — 이 데이터셋에서 영향 0.
고친다면: `is_cast`(또는 has_method_call)가 `PayableFunctionCallContext` 한 인자 호출을 형변환으로 보게 하고(코어 — Interpreter/Semantics), 키 `label` 은 지금처럼 `payable(x)`,
생성기 `_has_engine_call` 의 payable 예외를 함께 지운다. 엔진 변경이라 deps 재빌드·회귀·250 재생성 비교가 필요하다.
사용자 결정 2026-12-16: "payable 문제는 제안한대로 해줘"(검증 세션 권고 "KNOWN_ISSUES 기록만", 검증 세션 전달). LOG_impl I-2026-12-14-159.

### I46. 예약 주소 id 가 실제 주소 값과 겹친다 — `0x…01`·`0x…64`·`0x…65` = this·tx.origin·msg.sender 기본값 (2026-12-15) — 기록(범위 밖)

주소 리터럴의 id 는 그 160 비트 값이고(DECISIONS 26), 예약 기호 id 는 1 address(this) · 100 tx.origin 기본값 · 101 msg.sender 기본값이다.
그래서 소스의 주소 상수 `0x0000000000000000000000000000000000000001`(ecrecover precompile)·`…0064`·`…0065`, 또는 화면에서 넣은 `0x1`·`0x64`·`0x65` 는
엔진에서 this·tx.origin·msg.sender 기본값과 같은 주소가 된다. 26-2 는 주소 → 정수 변환에서 예약 id 를 ⊤ 로 보지만, 같음 비교·mapping 키는 같은 주소로 본다.
화면은 이런 값을 받되 경고를 띄운다(사용자 결정 2026-12-15, `evaluation/ADDRESS_INPUT_DESIGN.md` §2-7, LOG_impl I-147). 겹침 자체를 없애려면 엔진 id 체계(코어)를 바꿔야 한다.
표본 데이터셋의 소스 상수 중 이 값은 아직 세지 않았다.
(2026-12-16 갱신, 사용자 결정 안 B, LOG_impl I-2026-12-14-155, ADDRESS_INPUT_DESIGN §7) 엔진은 빈 msg.sender·tx.origin 을 이제 ⊤ 로 둔다 — 100·101 은 엔진 기본값이 아니라
화면이 두 칸에 미리 채우는 값(그리고 생성기 이전 판·사용자가 넣는 값)이다. 겹침은 이 값을 쓸 때 그대로 남는다(미리 채운 값을 지우지 않으면 예전과 같은 겹침).
화면 경고는 호출자 두 칸에서 100·101 에 띄우지 않고(자기 칸 기본값·"호출자 = 원 발신자" 는 뜻 있는 값), 다른 주소 칸과 1(this)에는 띄운다(§7-3).

### I45. 루프 노드 방문마다 환경 전체를 깊은 복사한다 — ve.merge evaluate ≈ 300 s (2026-12-12) — ⏸ 기록(사용자 결정: 일단 설계상 비용)

ve.merge(`19028:707:0`)의 evaluate 가 265–325 s 였다(d2-b.2·d2-b.3 입력, 인덱스 변수까지 전 범위인 입력 285.8 s). D2-44·45 뒤 d2-b.2 입력 104 s.
- 두 `_checkpoint` 루프(`for (uint i = 0; i < 255; ++i)`, merge 가 직접 한 번·`_deposit_for` 경유 한 번)가 각각 조건식 지연 d = 255 그대로 노드 35 개를 255–260 회씩 방문한다(W_MAX 강제 widening 없음, narrowing 30).
- 방문당 시간은 방문 순번과 무관하게 일정하다(환경 크기도 그대로).
- cProfile(`runlogs/I-2026-12-12-66/merge_b2.prof`): transfer 18,044 회에 `copy_variables` 140,315 회 — 노드 방문마다 환경 전체 깊은 복사 약 7.8 회(전이·간선 흐름·합류·비교·스냅샷). 비율은 복사 48 %, ⊥ 검사(`is_bottom_env`) 11 %, 나머지 join.
- 이 비용은 지연 widening 의 반복 수 자체가 아니라 방문당 구현 비용이고 모든 루프에 공통이다(환경 크기 × 방문 수).
- 복사를 없애도(추정 2–3 배) 30 s 측정 기준(DECISIONS C-20) 안에는 들지 않는다.

F0 기록의 0.08 s(⊥ 노드 14/20)는 엔진 오해석이 아니다. F0 기본 입력은 규칙 A 인덱스 변수 칸에 값 하나(0)를 넣는데(`f0_measure._index_value`),
ve.merge 의 `_from`·`_to` 가 둘 다 0 이라 `require(_from != _to)` 에서 항상 revert 한다(Solidity 에서도 `merge(0, 0)` 은 revert). 지금 엔진도 F0 와
같은 순서로 돌리면 0.14 s·⊥ 노드 14/20(`runlogs/I-2026-12-12-66/f0_exact.log`). 12월 5일 커밋(b40c323) 엔진에 인덱스 변수까지 전 범위인 입력을 주면
루프를 다 돌아 114 s(`old_engine_b40c323_f0.log`) — 그 사이 ⊥ 를 없앤 엔진 변경은 없다.
- 그러므로 F0 시간 분포(p50·p99)는 케이스 입력의 시간 추정으로 쓰기 어렵다 — 인덱스 변수 0 이 진입 검사를 막아 본문을 돌지 않는 함수가 섞여 있다.
- F0 기록 중 partial_bottom_nodes > 0 인 함수: 2,362 개 중 260 개(그 evaluate p99 34.0 s, 나머지 2,102 개 p99 12.5 s).
- 사용자 결정(DECISIONS C-22): 일단 설계상 비용으로 둔다. 전수 점검(27-45 (아))의 시간 분포를 본 뒤 다시 판단한다.
- 진단 중 드러난 값 버그 둘은 D2-44·D2-45 로 고쳤다.

### I44. 기준점 규칙 밖의 검사 실패 — 칸+파라미터 대 칸·칸끼리 불변식 (2026-12-12) — 한계(기록)

기준점(27-31)은 칸(또는 칸 길이) 대 상수의 직접 비교만 통과 쪽으로 맞춘다. 다음 꼴은 규칙 밖이라 B0 가 입구에서 되돌려질 수 있다(baseline ⑶, VERIFY_B-2026-12-12-38 §4): AgriUTToken `require(_balances[_to] + _value <= _totalSupply)`(칸+파라미터 대 칸), VotingEscrow.withdraw `_totalSupply -= value` 의 underflow(칸끼리 불변식 — 사용자 잔고 합 ≤ 총량). 관계 제약을 푸는 것은 정수 관계 변형(27-15 (ㄷ), 채택 안 함)·솔버(27-14 로 중단)의 영역이라 한계로 적는다 — 사용자 결정 2026-12-12(VERIFY_B-38, 검증 세션 전달).

### I43. value 전송에서 잔고 부족 revert 를 모델링하지 않는다 (2026-12-12) — 한계(논문 범위 밖, unsupported eth_transfer)

`.transfer(amount)`·`.send`·`call{value: v}` 에서 엔진은 대상 잔고를 보지 않고 성공으로 본다. 구체 실행은 잔고가 모자라면 되돌린다(Staking.unstake·SpaceMonkey — 잔고 칸도 없다). ~~생성기는 잔고 칸 없는 value 전송을 `value_transfer_balance`(by tool) 빈칸으로 드러낸다(DECISIONS 27-40 (아)).~~ **2026-12-12 사용자 결정(DECISIONS 27-46)**: 이번 논문은 ETH 송금·수신을 모델링하지 않는다 — 폐포에 ETH 를 보내는 코드가 있는 함수는 `unsupported(eth_transfer)` 로 비교에서 빼고 한계로 보고한다. 엔진의 잔고 부족 revert 모델링(코어)은 하지 않는다.

### I42. Yul 의 caller·address·selfbalance 가 기존 입력과 이어지지 않는다 (2026-12-12) — ⏸ 보류(파일럿 필요 0)

YulEval 은 `caller`·`address`·`selfbalance` 를 `_VALUE_TOP`(⊤)으로 둔다 — msg.sender·address(this)·address(this).balance 입력과 잇지 않는다. 잇는 것은 YulEval(코어) 수정이다. 시범 100 함수 폐포에서 필요한 곳은 caller 1(Consideration.fulfillAdvancedOrder — 27-41 로 정적 unsupported)뿐이라 미룬다(LOG_impl I-60, DECISIONS 27-42).

### I41. IReturn 키가 캐스트 수신자의 인자를 버린다 — `IKeep3rV1Helper().getQuoteLimit()` (2026-12-12) — ⏸ 기록(지금 영향 없음)

엔진 IReturn 키의 수신자가 호출 결과를 캐스트한 꼴이면(`IKeep3rV1Helper(KP3R.KPRH()).getQuoteLimit()` 류) 캐스트 안의 식이 빠진 원문 `IKeep3rV1Helper().getQuoteLimit()` 이 된다. 다른 주소를 같은 인터페이스로 캐스트한 두 호출이 한 칸으로 겹칠 수 있다(값 하나 강제 — DECISIONS 27-35 가 피하려는 꼴). 생성기의 AST 호출 기록(`ast_conds._raw`)은 인자를 넣은 원문이라 이 키와 맞지 않아, 인자 차이 판정에서도 빠진다(시범 IReturn 키 60 중 이 1 건, LOG_impl I-48 (d)). 시범에서는 호출 지점이 하나라 영향이 없다. 고칠 때는 엔진 키에 캐스트 안 식을 남기는 쪽(엔진 `IReturnKey`)이 근본이다 — 검증 세션 지적(VERIFY_I-2026-12-12-48 (다)).

### I40. callee 안에서 `this.x()` 로 부르는 public getter 는 칸이 없다 — 말없이 full 가능 (2026-12-12) — ⏸ 보류(고칠 방식 미정)

public 상태변수 getter(본문 없는 자동 함수)는 칸 도출이 따라가지 않는다. 대상 함수 본문에 `this.total()` 이 있으면 본문 글자 참조로 전체 칸 `total` 이 생겨 덮이지만,
callee 안(`_cg()` 안 `this.total()`)이면 칸도 감사 기록도 없다(검증 세션 VERIFY_I-2026-12-12-33 권고 1). 회귀 `temp/test_slot_audit.py` cgt 가 지금 동작을 고정한다.
고칠 방식(getter 를 그 상태변수 읽기로 보고 칸을 낼지, D2-37 요약과 맞출지)은 엔진 실행 의미 확인과 함께 정한다 — `evaluation/SLOT_COVERAGE_DEFINITION.md` §4 한계 5.

### I39. 지역 storage 포인터를 다른 지역 포인터(의 접근)로 묶으면(`Q storage r = p;`, `R storage r = p.rs[u];`) 그 포인터를 거친 접근이 버려진다 (2026-12-12) — ✅ 2026-12-15

`pointer_bindings` 는 묶음 오른쪽을 진입 이름으로 옮긴다. callee(strict) 에서 오른쪽이 지역 포인터 `p` 면 옮길 수 없고, 뿌리도 정할 수 없어(`uroot_of` 가 상태변수·uroot 파라미터만 본다) 묶음이 빠진다.
`r.b` 는 칸도 빈칸 표시도 없다 — 감사가 `dropped_storage_ref` 로 잡는다(회귀 `test_slot_audit` alias, LOG_impl I-35 에서 찾음). 대상 함수(깊이 0)에서는 지역 이름을 그대로 적어 이 꼴이 아니다.
고치려면 포인터 묶음을 포인터의 묶음으로 이어야 한다(D2-30 (b) 의 합집합을 전이적으로). 파일럿·전체 데이터셋 감사에서 건수를 보고 정한다.

(2026-12-15 정정, LOG_impl I-143) 위의 "대상 함수(깊이 0)에서는 이 꼴이 아니다" 는 틀렸다. 깊이 0 에서는 라벨이 지역 이름 그대로(`proposal.receipts[voter]`)라 뿌리 분류가 없어(classify None) 역시 묶음이 빠진다. 감사 v6 의 dropped 19 중 GovernorAlpha 6·GovernorBravoDelegate 4 가 이 꼴(`Proposal storage proposal = proposals[proposalId]; Receipt storage receipt = proposal.receipts[voter];`)이고, 깊이 0 인 _castVote·castVoteInternal 대상도 칸이 없었다. 칸 없는 receipt.hasVoted 를 엔진은 [0,1](⊤)로 읽었다(건전, 입력 자리 없음).

**해결 (2026-12-15, 사용자 결정 "고친다 (추천)", DECISIONS 27-64, LOG_impl I-144).** `pointer_bindings` 가 오른쪽 뿌리가 다른 지역 포인터인 묶음을 미뤄 두었다가 그 포인터의 묶음마다 치환해 다시 옮긴다. 옮길 수 없으면 뿌리 전체 칸(G2)이다. 서로 닿는 순환(`r = p; p = r;`)만 예전처럼 버려짐으로 남아 감사가 잡는다. 회귀 `test_slot_audit` alias(기대값 뒤집음)·gv(깊이 0)·gvc(callee)·gu(G2)·cy(순환). 생성기 d2-b.16.

### I38. 동적 배열 원소 안의 mapping 은 원소 입력 형식이 받지 못한다 (2026-12-11, 2026-12-11 범위 좁힘 — DECISIONS 27-25) — ⏸ 보류

원소 안 배열은 27-25 (가)로 원소 목록이 되었고, 남는 것은 원소 안 mapping(`qs[i].m[k]`)이다. mapping 은 원소처럼 0 부터 다 채울 수 없고 키 칸이 따로 있어야 해서 배열 칸의 원소 형식(`arrayElements`)에 넣지 않았다.
- 접근을 진입 이름으로 옮길 수 있으면 예전 원소 칸 `qs[i].m[k]` 을 둔다. 생성기는 첫 index 를 0..2 로 바꿔 `qs[0].m[k]` … 를 채우고 바깥 길이 행 3 을 낸다. mapping 에는 길이가 없으므로 하네스 위치와 맞는다. 리터럴 바깥 index(`qs[5].m[k]`)도 길이 행 index + 1 을 낸다.
- 어느 index 든 옮길 수 없으면(callee 지역 `qs[jj].m[k] = v` 포함, 27-25 (다)) 전체 칸 `qs` 에 원소 형식을 붙이지 않고 빈칸 사유 `elem_inner_mapping`(tool)으로 둔다 — 케이스는 partial.
- 원소 안 mapping 의 값이 다시 배열인 꼴(`qs[i].m[k][j]`)은 그 안쪽 배열 길이 행이 없다(파일럿 0 건).
고치려면 원소 형식에 mapping 키 칸(원소마다 mapping 규칙, INPUT §3.2)을 넣어 엔진·생성기·화면이 함께 받아야 한다.

관찰(이번 변경과 무관한 기존 동작): 리터럴 index 로 길이 밖 원소를 **읽으면**(`values[5]`, 원소 3 개) 엔진은 revert 를 확정하지 않고 정상 종료 "도달 가능" 으로 둔다(건전한 쪽 — 값만 ⊥, `Storage.read`; 쓰기는 경계 검사로 revert 를 확정한다). 회귀 `temp/test_dyn_array_slot.py` 를 만들며 봤다.

### I37. 먼저 쓴 칸을 다시 읽어도 index 가 접근 전에 쓰였으면 전체 칸이 생긴다 — 27-22 의 보수(과대 partial) (2026-12-11) — ⏸ 보류

(2026-12-11, DECISIONS 27-28) 이 경로로만 남은 mapping 전체 칸은 빈칸 사유 `entry_index_written` 으로 따로 센다 — 전체 데이터셋에서 건수를 보고 must-write 로 고칠지, 한계로 적을지 정한다.

DECISIONS 27-22 의 '먼저 쓰임' 판정은 index 가 읽는 진입 이름(`cnt`)이 접근 전에 쓰였는지만 본다. `cnt++; ids[cnt] = 1; return ids[cnt];` 처럼 그 칸을 같은 함수에서 먼저 쓰고 다시 읽으면
입력이 필요 없는데도 전체 칸 `ids` 가 남아 케이스가 partial(`whole_mapping`)이 된다(`temp/` 탐침 g5 로 확인). 파일럿 d2-a.10 에서는 GovernorAlpha(ee535697).propose 의 `proposals` 하나이고
그 케이스는 원래 dynamic_bytes 로 partial 이라 completeness 는 바뀌지 않았다. 건전성 문제는 아니다(과대 근사). 고치려면 '그 칸이 모든 경로에서 먼저 쓰였다'(must-write)를 알아야 한다 — 지금은 may-write 만 있다.

### I36. 효과 표에 없는 Yul 이름은 모두 control(사용자 정의 함수)로 분류된다 — 표 누락이 결손이 아니라 미지원으로 집계될 수 있다 (2026-12-11) — ⏸ 보류(사용자 결정)

`Interpreter/Semantics/YulEval.py` `builtin` 의 마지막 갈래는 `_ENV_GLOBALS`·`_MEMORY_STORAGE`·`_op_*`·`_VALUE_TOP`·`_NO_EFFECT` 어디에도 없는 이름을
`YulUnsupported("control")`(사용자 정의 Yul 함수 호출)로 멈춘다. 표에서 어떤 builtin 이 빠지면 그것은 엔진 결손인데도 "정해 둔 미지원 control" 로 집계된다(DECISIONS 27-21).
지금 표에 없는 이름은 `clz`(데이터셋 pragma 범위 밖 EVM)와 Yul 객체 전용 builtin(`loadimmutable`·`setimmutable`·`linkersymbol`·`memoryguard`·`verbatim_*` —
인라인 어셈블리에서 solc 가 거부)뿐이라, 컴파일되는 데이터셋 코드에서 실제 오분류는 없다고 본다(VERIFY_I-2026-12-11-02 §7). 근본 수정은 visitor 가 같은
assembly 블록의 `function` 정의 이름을 넘기고, 정의된 이름만 control·그 밖은 일반 ValueError(결손)로 두는 것이다 — 코어 수정이라 보류.
확인 방법(엔진 실행 없이): 케이스 `engine_check.first` 에 "builtin 효과 표에 없음" 이 든 케이스 수 — 0 이어야 한다(전체 생성 전에 센다).

### I35. 괄호로 감싼 접근의 바깥 index 를 놓친다 — `(m[a])[b]` (2026-12-10) — ✅ 2026-12-10

**증상.** ve `(ownerToOperators[owner])[_spender]` 에서 칸이 `ownerToOperators[owner]`(값이 mapping — "mapping 전체" 로 unfilled)로 잡히고
바깥 `[_spender]` 가 없다. 완전성 표시는 맞다(partial). 키 식 바꿔 쓰기 뒤 파일럿에서 `ownerToOperators[idToOwner[_tokenId]]` 로 드러났다
(ve `_transferFrom`·`merge`). **수정.** 원소 하나인 괄호(튜플) 식을 벗기는 `_ap_unparen` 을 접근 사슬(`_ap_spine`·`_ap_side_exprs`)·라벨(`_ap_label`·`lab`)에 넣었다. 해석은 원래 맞게 읽었다(`ops[o][sp]` 입력 false → 정상 종료 불가). 회귀 `test_key_rewrite`(I35).

### I34. bytesN 키 mapping 의 구체 키가 두 문자열로 갈린다 — 구체 키 입력 무시·별칭 정밀도 손실 — ✅ 2026-12-10

**증상.** `mapping(bytes32 => …)` 에 구체 키 칸(`bval[0x22…]`)을 입력해도 실행이 그 값을 쓰지 않고 ⊤ 로 본다. 소스의 리터럴 키
`m[0x22…] = 5` 뒤 `m[r]`(r = 0x22…)를 읽어도 같은 칸으로 보지 않는다(건전 — "정상 종료 가능" — 하지만 정밀도 손실).
**원인.** 정수로 평가되는 키(리터럴·디버그 입력 키)는 `_concrete_key` 가 10진 정수 문자열을, bytes32 값으로 평가되는 키는
`str(BytesSet)` = `BytesSet({0x22…}, size=32)` 를 만들었다. `Storage._coerce_key` 가 address 키에만 정수 → 주소 집합 맞춤을 했다.
**수정.** `_coerce_key` 가 bytesN 키 타입이면 정수(단일 구간 포함)를 그 크기의 BytesSet 으로 맞춘다(범위면 ⊤, ⊥ 는 ⊥).
`_key_point` 가 BytesSet 키 문자열을 alias 판정 값으로 읽는다(예전엔 None = 모든 칸과 겹칠 수 있음).
키 정규형은 여전히 `BytesSet.__str__` 이다 — 표시용 함수라 바꾸면 키가 깨진다는 점을 주의(작은 값은 10진으로 적는다, 양쪽이 같은 함수를 쓰므로 일치).
**발견.** 입력 생성기 키 바꿔 쓰기 설계 중 AccessControl 형 `_roles[getRoleAdmin(role)]` 시험(`evaluation/KEY_REWRITE_DESIGN.md` §3).
**회귀.** `temp/test_bytes_keys.py`(10 검사 — 수정 전 4 실패: 키 안 함수 호출·지역변수 키·bytes4 작은 값 키·리터럴 키 별칭).

### I31. 같은 코드·입력에서 실행마다 해석 시간(종료 여부)이 달라진다 — ✅ 2026-12-05

입력 없는 memory 구조체 배열 루프 `for (i = 0; i < rs.length; ++i) { R memory r = rs[i]; total = r.oi; }` 가 실행마다 1.6 s ~ 끝나지 않음
(transfer 207/519/621/…, `PYTHONHASHSEED` 고정해도 갈림). 원인: `memory_pointer` 가 숨은 index 변수 이름을 참조를 펼친 **사본**의 주소로
지어 반복마다 새 숨은 변수가 생겼다(바퀴마다 그때의 i 범위를 담은 새 칸 A=[0,0], B=[0,1], …, 옛 칸은 남음) → 환경이 계속 커져 수렴 실패,
해제된 주소가 우연히 재사용될 때만 멈춤. `id()` 를 순번으로 바꾸는 실험은 효과 없음(새 객체엔 새 번호) — 원인과 맞는다. 부수 원인:
`traverse_loop_nodes` 의 `set` 순회 순서(transfer 41/42). 수정: 이름 자리 = 원래 식, 주소 자르기 제거, 루프 노드 발견 순서 — DECISIONS D2-42.
외부 LLM 검토 동의. 결과 transfer 41 고정·0.1–0.3 s. 회귀 `temp/test_determinism.py`. 기존 회귀 34 통과. 남은 것 I32.
VotingEscrow `_delegate` 의 82–680 s 흔들림(I25 B5)과의 관계는 미확인(F0 기본 입력으로는 수정 전후 모두 1 s — 흔들림은 케이스 생성기 입력에서였다).

### I30. F0 비-Yul 실패 1–4 + 루프 밖 조건부 부수효과(I29) — ✅ 2026-12-04

조사·수정안은 몽키패치로 실제 실패 함수와 회귀 전체(34)를 먼저 확인한 뒤 적용했다. 최종 코드로 실패 함수 재실행은 F0 재측정에서(I31 뒤).
1. 주소 리터럴이 정수로 평가됐다(Harvester `getHarvestTransaction`, 예외 없는 오답 + 합류 시 merge 오류) — DECISIONS D2-38.
2. `this.f()` 가 구현 없는 함수면 예외(Lender `redeemInternal`) — 이름 호출과 같은 미구현 요약. DECISIONS D2-37.
3. 부수효과 검사 오탐(Aave Pool·BridgeLogic `mintUnbacked`, `uint256 unbacked = reserve.unbacked = reserve.unbacked + x;`) — DECISIONS D2-40.
   이 두 함수는 고친 뒤 옛 의존성 pkl 의 `(a = b) = e`(ReserveLogic) 에서 D2-35 의 새 오류로 멈췄다 → 엔진 지문 검사와 재빌드(D2-36).
4. memory 구조체 필드의 포인터를 위치 고정이 따라가지 못했다(Seaport `_applyCriteriaResolvers` — 고친 뒤 Yul enum 대입에서 멈춤) — DECISIONS D2-41.
5. (I29) 루프 밖 일반 문장의 조건부 부수효과가 버려졌다 — `total = a > 0 ? (b = 3) : 4;` 가 b·total 을 그대로 뒀다(예외 없음). 루프 밖 worklist
   경로가 문장 처리의 반환값(조건부 효과는 새 환경 객체)을 노드에 넣지 않았다. 데이터셋 해당 ProxyFactory 1 문장. — DECISIONS D2-39.
회귀 `temp/test_expr_fixes.py`(A–E 18 검사). 회귀 전체 34 통과(`test_transaction` T8 은 기존).

### I28. `**`·삼항·대입이 왼쪽 결합으로 파싱된다 — ✅ 2026-12-04

문법에 `<assoc=right>` 가 없어 `a = b = 9` 가 `(a = b) = 9` 로 묶여 대입이 예외 없이 사라졌다(Aave StableDebtToken `mint`·`burn`, ReserveLogic
`x = y = e` — F0 에서 ok 로 집계됐다). 중첩 삼항은 첫 조건이 참일 때만 실패(Counters `decrement`, F0 evaluate 실패 1), `2**3**2` 는 64.
재측정: Counters `decrement` ok, StableDebtToken 12·ReserveLogic 7 함수 ok. — DECISIONS D2-35, 회귀 `temp/test_assoc.py`(forge 실측값).

### I27. do-while 본문의 증분 편집이 조용히 틀린다 — ✅ 2026-12-04

D2-28 의 loop peeling 이 만든 루프 앞 사본 B′ 를 증분 수술이 고치지 않아 옛 문장이 남았다(`t = 1` → `t = 7` 수정: 증분 [1,7] / 새 분석
[7,7], 추가·삭제도 같음, 예외 없음). 꼬리 `} while (c);` 수정은 delete+add 로 가 do_end 를 지우고 실패했다. `update` 가 B′ 를 떼고 B 만
수술한 뒤 다시 만든다. 꼬리 조건 수정은 in-place. — DECISIONS D2-34, 회귀 `temp/test_do_while_incremental.py`(증분 ≡ 새 분석 13 경우).

### I26. 루프 본문 안 안쪽 루프의 머리·출구가 착지 노드로 샌다 — ✅ 2026-12-04

F0(d1-c.6, 전 범위 입력)에서 S3 위반 3 함수(Comptroller·ComptrollerG7 `claimComp`, Rewards `claimAMPT` — d1-c.6 에서 처음 성공해 처음 검사됨).
while·for 머리·출구가 감싸는 블록의 `is_loop_body` 를 물려받지 않아, 바깥 루프 본문 안에서 안쪽 루프 출구 → if_join → 본문 안 다음 if 조건
(후속 2)으로 land closure 가 샜다. 루프 본문 안 try/catch 에서 예전에 고친 것과 같은 결함. 재측정 세 함수 ok. — DECISIONS D2-32, 회귀
`test_nav_symmetry`("loop in if in loop" — 수정 전 S3 로 실패 확인).

### I8. 블록이 헤더 줄에서 닫히면 착지 노드 둘 — ✅ 2026-12-04

`} catch {}`(IncentiveController `updateOracle`, F0 d1-c.6 의 S2 위반 1 함수)만이 아니라 `if (c) {}`·`} else if (c) {}`·`while (c) {}` 도
같았다 — 블록을 닫는 merge·loop_exit 노드가 마지막 `}` 줄 = 조건 헤더 줄에 놓인다. 그 노드는 착지하지 않고 통과한다(탐색 규칙). 재측정 ok.
— DECISIONS D2-33, 회귀 `test_nav_symmetry`(한 줄 빈 블록 4).

### I9. 코드 줄의 ANTLR 구문 오류가 콘솔에만 찍힌다 — ✅ 2026-12-04

코드 줄의 렉서·파서 오류를 모아 `GrammarGapError`(엔진 내부 실패, `SourceError` 아님)로 올린다(`Utils/Helper.generate_parse_tree`). 해석하는
코드는 solc 게이트를 통과했으므로 ANTLR 오류는 우리 문법·문맥 판정의 결손이다. 드러난 숨은 오류 둘을 고쳤다: do-while 꼬리 `} while (c);`
(문맥 `doWhileWhile`), 데이터셋 13 타깃의 함수 안 단독 블록 `{ … }`(문법 `interactiveBareBlock`, 문맥 판정의 키워드 단어 경계).
고친 뒤 데이터셋 415 타깃 분석 예외 0. — DECISIONS D2-29, 회귀 `temp/test_grammar_gap.py`.

### I21. 도달 불가 경로·bytesN 값 표현 — ✅ 2026-11-26

배열 진입 길이를 "입력한 원소 수"(기본 0)로 바꾸자 도달 불가(⊥) 경로가 자주 생겨, 이전부터 있던 결함이 드러났다. 모두 이전 코드에서도
같은 입력(길이 0 을 직접 입력)으로 재현됐다.

- **루프 탈출 요약이 도달하지 않은 본문 노드를 빈 env 로 평가**: `for (i < arr.length) require(arr[i] != c);` 에서 길이 0 이면
  `'arr' may not be declared`. `Engine._fixpoint_impl._pred_src` 가 도달하지 않은 루프 노드에 `{}` 대신 None(제외)을 준다.
- **도달하지 않은 안쪽 루프가 "loop nodes not interpreted" 로 멈춤**(ComptrollerG7.claimComp): 미해석 노드를 ⊥ 로 판정할 때 선행이
  먼저 판정되기를 기다려, 서로 순환하는 노드들이 끝내 판정되지 않았다. 수렴 후에는 "도달한 선행의 feasible 흐름이 없으면 도달 불가".
- **bytes32 배열 원소 기본값이 문자열 심볼**이었다(mapping 값은 BytesSet ⊤). push 값이 반영되자 경로마다 BytesSet·문자열이 섞여 join 이
  깨졌다(ERC721 `_holderTokens`). 원소 기본값 = BytesSet ⊤.
- **bytesN 칸에 정수 구간이 저장**됐다(경로에 따라 같은 칸이 구간·BytesSet). `coerce_to_declared` 가 선언 bytesN 이면 BytesSet 으로
  맞춘다(한 값이면 그 값, 아니면 ⊤). 덤으로 EIP712 `_domainSeparatorV4`·Seaport `_domainSeparator` 의 "cannot join BytesSet with Interval" 4 함수가 풀렸다.


### I5·I7. 의존성 빌드·분석 실패 — ✅ 2026-11-25

새 데이터셋 빌드에서 미완 83 타깃(선정 함수 913)이었다. 단위마다 첫 오류로 나누고 최소 예제로 재현해 고쳤다. 지금 415 / 415 Complete.

- **A. 본문이 빈 한 줄 함수**(`constructor() {}` 뒤의 선언, I7). `find_contract_context` 가 줄 안의 `{`·`}` 순서를 보지 않고 개수로 세어
  `contract C {` 를 닫힌 것으로 봤다 → 괄호 순서를 보는 `_enclosing_open_brace_line` 을 쓴다.
- **B. 여러 줄 enum.** 슬라이서가 멤버를 한 줄로 합치면서 레코드 끝 줄을 첫 줄로 적어 뒤의 선언이 한 줄씩 밀렸다(ErrorReporter 의 `event Failure`).
- **C. 소수 상수**(`0.95 * 1e27`). 리터럴만으로 된 식을 Solidity 처럼 유리수로 계산한다(`_fold_literals`). `1 / 2 * 4` = 2.
- **D. 뒤에 선언된 타입**(struct·enum·interface·contract, Aave `DataTypes`). 줄 분석 전에 소스 전체의 선언을 먼저 등록한다
  (`Analyzer/Declarations.py`, `analyze_source`·`update`·레지스트리). 서로를 쓰는 인터페이스처럼 순서로 풀 수 없는 경우도 된다.
- **E. 여러 줄 Yul `for`**(`} lt(i, n) {` · `} {`). 그 줄을 새 블록으로만 세어 assembly 가 끝나지 않았고, 뒤의 함수가 Yul 로 읽혔다
  (`else: target join not found` 도 이것). 오류 없이 Complete 로 판정되는 경우도 있었다.
- **F. 파일 수준 상수**(`uint256 constant OneWord = 0x20;`). 파일 수준에 등록하고 값은 읽을 때 계산한다(`ContractAnalyzer.file_constant`).
- **G. 컨트랙트 뒤의 `pragma`·`import`.** 앞 줄의 함수 컨텍스트가 남아 문장으로 읽혔다.
- **H. 배열 초기화**(`uint256[2] a = [1, 10000]`). 상태변수 초기화식은 진입값이 아니라는 원칙(⊤)을 모든 타입에 적용한다.

함께 고친 것: 1단계에서 struct 선언을 세션 사본에서 공유하게 해 **실패한 편집이 원래 세션의 선언을 바꿀 수 있었다** — 선언도 사본에서 함께 복사한다.


### I17. `this.f()` 의 callee 가 호출자의 `msg.sender` 를 쓴다 — ✅ 2026-11-16

`this.f()` 는 메시지 호출이라 callee 안의 `msg.sender` 는 컨트랙트 자신이어야 하는데, `Engine._interpret_callee_body` 가
호출자 환경의 전역(`msg.*` 포함)을 그대로 넘겼다. 그래서 `require(msg.sender == address(this))` 가 거짓 → EXIT ⊥
(거짓 unreachable), 반대로 callee 의 `require(msg.sender == owner)` 는 호출자 기준으로 통과해 실제로는 revert 하는 경로를
도달 가능으로 냈다(거짓 reachable). 1차 외부 검토(2.1절)가 지적해 실측으로 확인했다. 이제 `invoke_callee` 가 호출 종류를
`frame_kind` 로 넘기고, `kind == "this"` 이면 callee 프레임의 `msg.sender = address(this)`(symbolicAddress 1), `msg.value = 0` 으로
두며, 복귀 시 callee 의 `msg.*` 를 호출자에게 되쓰지 않는다(호출자의 값은 그대로). 내부 호출은 같은 프레임이라 바꾸지 않는다.
남은 한계: `this.f{value: x}()` 의 값 전달은 미지원(0). 타깃 486 중 `this.f()` 는 4 파일 5 회. 회귀: `temp/test_this_context.py`.

### I1. 증분 `update` 가 `⊥` 를 낸다 — ✅ 2026-11-16

원인은 줄 메타가 아니라 삭제 수술이었다. `DynamicCFGBuilder.delete_cfg_range` 가 지운 구간 뒤의 노드 중 공유
sink 를 모두 버렸는데 함수 EXIT 도 포함돼, 함수 끝 `}` 바로 앞 문장·블록을 지우면 앞 노드가 EXIT 에 다시 이어지지
않았다. 원래 사례(앞 추가 + 뒤 삭제)는 그 한 경우다. 이제 지운 문장의 제어 효과(require/assert → ERROR,
return → RETURN, break → loop exit)만 빼고 EXIT 로 흘러 지나가는 간선은 잇는다. 회귀: `temp/test_delete_fallthrough.py`.

### I13. 루프 안 블록을 지우면 바깥 루프가 통째로 사라진다 — ✅ 2026-11-16

삭제 구간 `descendants(entry) ∩ ancestors(exit_)` 가 exit_ 에서 멈추지 않아, 블록이 루프 안이면 바깥 루프 back edge 의
사이클 전체가 들어갔다(루프 안 if 삭제 → 함수 전체 ⊥). 반대로 블록 안 `return` 처럼 exit_ 에 닿지 않는 노드는 빠져
고아로 남았다. `DynamicCFGBuilder._delete_region` 이 entry 에서 따라가되 sink 로 가는 간선(return·revert·require/assert
실패)은 따라가지 않고, break·continue 노드와 exit_ 에서는 멈춘다. 블록 밖으로 나가는 간선은 이 둘뿐이다(sink 간선을
만드는 빌더는 return·revert·require·assert 넷). 단일 진입 검사로 새는 경우를 수술 실패로 올린다.

### I14. 감싸기·벗기기가 조용히 틀린다 — ✅ 2026-11-16

`x;` → `if (c) { x; }`(감싸기)는 diff 가 "if 헤더 추가"만 내 `x` 가 if 밖에 남았고, 반대(벗기기)는 "if 헤더 삭제"가 블록
전체를 지워 `x` 도 사라졌다. diff 가 텍스트가 같은 `x` 를 equal 로 짝지었기 때문이다. `incremental.diff_records` 가
추가·삭제된 블록 헤더 안의 equal 레코드를 delete + add 로 낸다 — 모든 op 가 연속 범위 하나만 건드린다. 블록 범위는
레코드에서 구한다(어떤 레코드도 덮지 않는 줄 = 단독 `}`). 못 구하면 `IncrementalSurgeryError`.

### I15. `} else {` 삭제가 줄을 하나 더 지운다 — ✅ 2026-11-16

else·else-if 절 삭제가 `ok` 로 끝나면서 엔진 줄 공간을 소스보다 한 줄 짧게 만들었다(`if_join` 이 `line_info` 에서 사라지고,
그 뒤 if 아래 추가가 `No CFG node found after line N` 로 실패). `_apply_delete` 가 레코드 범위 `[startLine, endLine]` 을 그대로
지웠는데, 헤더 레코드의 endLine 은 가짜 `}` 줄이고 본문이 먼저 지워진 뒤에는 그 줄이 절의 실제 닫는 `}` 와 겹친다. 일반 헤더는
그 줄까지 지우는 게 맞지만 `} else {`·`} else if (…) {` 는 그 줄의 `}` 가 앞 블록을 닫으므로 헤더 줄만 지운다
(`engine_api._apply_delete`). 회귀: `temp/test_delete_fallthrough.py` 의 else·else-if 삭제 사례(수정 전 5 실패). `} catch {` 는
증분 편집 자체가 미지원(`_is_risky_op`)이라 해당 없다.

### I2. 식별자 `from` 이 키워드로 파싱된다 — ✅ 2026-11-09

`identifier` 에 `'from'` 을 추가했다. 같은 문맥 키워드 `'error'`(`uint256 error`)도 2026-11-13 추가.

### I4. `revert CustomError()` 가 한 줄에 착지 노드 둘을 만든다 — ✅ 2026-11-13

원인은 `revert` 일반이 아니라 경로가 붙은 `revert Errors.X()` 였다. 문법이 `revert identifier …` 만 받아 I9 경로로
두 문장이 됐다. `revertStatement` 를 공식 문법 `'revert' expression callArgumentList ';'` + 도구 확장
`'revert' '(' expression? ')' ';'`(내장 `revert(...)`)로 바꿨다. 오류 이름은 저장만 되고 해석되지 않으므로
분석기·빌더·엔진은 고칠 것이 없었다.

### I11. 작은따옴표 문자열과 상속 지정 인자 — ✅ 2026-11-13

`SingleQuotedPrintable` 이 큰따옴표 범위를 복사해 `'a', 'b'` 가 한 토큰이 됐다(`x > '9' && y < 'a'` 가 조건 하나로
조용히 바뀜). 공식 범위로 고쳤다. `inheritanceSpecifier` 가 괄호를 두 번 요구하던 것(`ERC20(('a'))`)도 공식
`identifierPath callArgumentList?` 로 고쳤다.

### I12. intent 전용 키워드가 Solidity 이름과 충돌한다 — ✅ 2026-11-13

`array`(159 토큰)·`not`·`Entry` 등이 코드에서도 키워드로 렉싱됐다. 렉서 action(B′)으로 `intentMode=False` 일 때
토큰 타입을 `Identifier` 로 바꾸고, intent 의 이름 자리에는 `intentIdentifier`·`intentMemberName` 을 둔다(`arg` 는
`f.arg[i]` 와 겹쳐 멤버 자리에서 뺀다). 렉서는 `ParserHelpers.new_lexer(src, intent=…)` 로만 만든다. `Current`·
`Unchanged` 토큰은 삭제했다. 회귀: `temp/test_intent_keywords.py`. 외부 검토 반영.
