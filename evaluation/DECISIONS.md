# IQDebug — 확정 결정 모음 (입력 모델·입력 생성기·실험 설정·연산 의미론)

작성 2026-12-02 (구현 세션, 사용자 요청 — 논문 소스용). 원 문서에서 확정 표시가 있는 것만 모았다. **새 결정이 확정되면 이 문서에도 한 줄 추가한다**
(출처 필수). 경위·대안은 원 문서에. F 절은 사용자 확인이 필요한 항목이다.

## 머리말

1. 목적: ISSTA '27 원고를 쓸 때 근거로 삼을 **확정된 결정만** 한곳에 모은다. 경위·대안·미결은 원 문서에 있다.
2. 갱신 규칙: 원 문서가 확정·결정·채택·사용자 결정·"결정된 것" 으로 표시한 항목만 싣는다. 미결·보류·후보·제안·대체된 것(취소선·"예전")은 싣지 않는다. 다만 이번 논문 범위 밖으로 확정한 것은 E 에 싣는다.
3. 모든 항목에 `파일 §절`(날짜가 있으면 날짜)로 출처를 단다. 문서끼리 어긋나면 날짜가 늦은 쪽을 따르고 F 에 적는다.
4. 출처 약어: INPUT = `evaluation/INPUT_KEY_MODEL_DESIGN.md`(v0.6), SCHEMA = `evaluation/Dataset/CASE_SCHEMA.md`(d1-c.1), RM = `evaluation/ROADMAP.md`, SLOTS = `evaluation/DEBUG_SLOTS.md`, DSEL = `evaluation/Dataset/DATASET_SELECTION.md`, SA = `paper/SEMANTICS_AUDIT.md`, IP = `paper/ISSTA_PLAN.md`, PCL = `paper/CLAUDE.md`, EVO = `evaluation/DESIGN_EVOLUTION.md`, SL = `evaluation/SEMANTICS_LOCATIONS.md`. "RM 구현결정 n" 은 RM "구현 계획 — 결정된 것" 의 n 번이다.

---

## A. 입력 모델

### A.1 원칙

1. **입력하지 않으면 ⊤ 다.** 배포 기본값 0 을 가정하지 않는다. 근거: 단일 트랜잭션 범위라 다른 트랜잭션이 값을 이미 바꿨을 수 있다. — INPUT §2-1(확정 2026-12-01), SLOTS §2-2
2. **상태변수의 진입 값은 ⊤ 이고, 초기화식은 진입 값으로 쓰지 않는다**(constant 는 상수라 슬롯이 아니다). 근거: 초기화식을 쓰면 "배포 직후" 라는 특정 시나리오를 강요하게 된다. — SLOTS §2-2(2026-10-20 결정)·§4, EVO §3.2-4
3. **입력은 진입 시점 제약(meet)이다.** 프로그램 지점에 상태를 주입하지 않는다. 그래서 순서와 무관하고, 같은 칸에 대한 두 입력은 교집합으로 합쳐진다. — INPUT §2-2, SLOTS §2-1·§10.4-2
4. **입력은 엔진이 판정한다.** 받아들이지 못하는 입력은 이유와 함께 거부하고, 조용히 무시하지 않는다. — INPUT §2-3
5. 입력 0 개로 Apply 하면 모든 진입 값을 ⊤ 로 두고 해석한다. 넣은 입력이 **전부** 오류이면 ⊤ 로 대신하지 않고 오류만 돌려준다. — SLOTS §2-2
6. **슬롯은 엔진이 도출하고 사용자는 값만 넣는다.** 기본 슬롯은 파라미터·전역값·상태변수다. 지역변수는 디버깅 입력이 아니며, keccak256 은 계산하지 않는다(⊤). — RM 구현결정 2, SLOTS §0·§4
7. **슬롯 footprint 는 callee 가 어느 파일에 있는지가 아니라 어떻게 실행되는지로 정한다.** 타깃 문맥에서 실행되는 callee(상속·internal·library·`super`·`this.f()`)가 읽는 상태변수는 슬롯이 된다. callee 의 파라미터·지역변수와 다른 인스턴스의 storage 는 입력이 아니다. view 외부 호출의 반환값만 IReturn(CG2) 슬롯이다. — RM §0.B-9(2026-12-01 사용자 확인)
8. **IReturn 키 = `<수신자>.f()<반환값 접근>` 이고 인자는 넣지 않는다.** 수신자에 메서드 호출이 섞이면 `IFace().f()` 로 묶는다. 근거: 외부 코드가 없으므로 인자마다 값을 달리 줄 근거가 없다. — SLOTS §8(2026-11-27 사용자 결정)
9. **IReturn 은 기존 모델 그대로 둔다.** 규칙 A 의 출처가 아니며 범위 입력도 허용한다. IReturn 값이 mapping 키로 흘러가면 해석 중 선택자 칸으로 처리된다. — INPUT §3.1·§14(2026-12-01 사용자 결정)
10. **solc 게이트를 둔다.** 컴파일되지 않는 소스는 해석하지 않는다(`analyze_source`·`update` 앞단). — RM 구현결정 1

### A.2 칸 지정자와 규칙 A·B

11. **사용자가 넣은 mapping 키는 진입 시점에 그 식이 가리키는 칸이다.** 값 형태·변수 형태·섞은 형태를 모두 허용한다. 프로그램이 나중에 index 를 바꿔도 제약은 원래 칸에 남는다. — INPUT §3.1, SLOTS §6.1(2026-12-01 개정)
12. **인덱스 변수(규칙 A 의 대상)** = 진입 이름(파라미터·상태변수·전역) 가운데 footprint 안 어떤 mapping 접근의 키 값에 **데이터 의존**이나 **키 값을 바꾸는 제어 의존**으로 영향을 주는 것, 그리고 사용자 키 식에 쓰인 것이다. 해시를 거쳐도 포함한다. — INPUT §3.1(2026-12-01 사용자 채택, v0.4 정의)·§13(구문 경계를 없애려고 의존 분석으로 정의, 사용자 제안)
13. **규칙 A:** 인덱스 변수는 구체값 하나로만 입력한다(정수는 폭 0, 주소는 id 하나, bool 은 값 하나, bytesN 은 값 하나). 입력하지 않는 것은 허용한다(⊤). bool 의 `any` 는 입력하지 않은 것으로 본다. — INPUT §3.1·§15
14. **규칙 A 는 입력 규칙으로 둔다**(생성기 정책으로 옮기지 않는다). 성격은 건전성 때문에 필요한 제한이 아니라 의도적으로 고른 입력 언어의 제한이며, 영향 범위를 보고한다. — INPUT §13(사용자 결정)·§3.1·§7
15. **배열은 규칙 A 대상이 아니다.** 근거: 배열 입력은 늘 위치(리터럴 index)라 입력 사이에 may-alias 가 없다. 배열을 거쳐 mapping 키로 흐르는 의존은 잡는다. — INPUT §3.1·§13(2026-12-01 사용자 결정)
16. **제어 의존에서 빼는 것은 정상적으로 키 접근에 도달하지 않는 종료 경로뿐이다**(revert, `require` 실패, 잡히지 않은 하위 호출 실패). 잡히는 실패(catch, low-level call 의 `ok`)는 일반 분기로 본다. 접근이 일어나는지만 정하는 조건은 제외한다. 루프 안 대입은 루프 조건에 제어 의존한다. — INPUT §3.1·§14
17. **규칙 B(최종 위치 판정):** 키 식 전체를 진입 상태에서 평가한 결과가 정규화된 typed location 하나여야 Accepted 다. 변수 하나하나가 입력됐는지가 아니라 결과로 판정하며, 평가가 정의되지 않으면(0 으로 나누기, 범위 밖) Invalid 다. — INPUT §3.1, SLOTS §6.1
18. **판정은 키 단위·트랜잭션식이다.** 거부된 키만 빠지고, 이미 넣은 다른 입력이나 인덱스 변수 분류는 그대로 남는다. — INPUT §3.1·§3.4, SLOTS §6.1
19. **결과:** 사용자 mapping 키는 모두 구체 칸 하나다. 그래서 두 키는 반드시 같은 칸이거나 반드시 다른 칸이고, 한 mapping 안에서 형태를 섞어도 된다. — INPUT §3.1·§3.4-4, SLOTS §6.1

### A.3 판정(admissibility)

20. 판정은 키마다 다섯 단계로 한다: 진입 시점에 정의되고 부작용 없이 평가되는 식인가 → 위치·타입·경로 → 규칙 A·B(키 사이 의존 포함) → 동시 성립 → 표현 가능성. — INPUT §3.4
21. **허용하는 키 식:** 리터럴·파라미터·상태변수·전역·형변환과 그 접근식. 지역변수, 형변환이 아닌 호출, `++`·대입은 거부한다. — INPUT §3.4-1, SLOTS §6.4
22. **판정 결과는 네 가지다:** Accepted(정확 반영 / 넓게 근사를 플래그로 구분) · Contradictory · Unsupported · Invalid. Invalid 의 사유는 `missing_dependency` · `malformed` · `index_var_range` · `type_path` 로 나눈다. — INPUT §3.4·§14
23. **서로의 칸 값에 기대는 키**(`a[b[0]]` 와 `b[a[1]]` 처럼 해결 순서가 없는 경우)는 모순이라는 근거가 없으므로 Contradictory 로 판정하지 않고 **거부**한다. 설계는 Unsupported 였고, 구현(2026-12-02 P1-3)은 둘 다 `missing_dependency`(Invalid)로 거부한다 — 거부라는 결과는 같다. — INPUT §3.4·§14·§10 P1-3
24. **결과는 입력 순서와 무관하다.** 설계는 해결과 적용을 나눈다(제약 수집 → 키 사이 의존 → 위치 해석 → 같은 위치 병합·모순 검사 → 초기 상태). 구현은 키 단위 거부 + 되돌림·재적용 반복으로 같은 결과를 낸다(`m[n[0]]` 과 `n[0]` 을 어느 순서로 넣어도 같은 칸 — 회귀 `test_input_model` P1-3). — INPUT §3.4·§14·§10 P1-3
25. **같은 칸 판정은 정규화된 위치로 한다**(storage 뿌리·typed path·구체 키, 주소는 id, storage 참조는 펼친 위치). 같은 칸에 겹치지 않는 값이 오면 두 키 모두 Contradictory 로 거부한다. — INPUT §3.4-4·§13, SLOTS §6.1
26. **주소 id 불변식:** 같은 id 는 같은 주소, 다른 id 는 다른 주소다. 예약 id 는 0 `address(0)` · 1 `address(this)` · 100 `tx.origin` · 101 `msg.sender` 다. 주소 리터럴의 id 는 그 160 비트 값이다. — INPUT §3.4, SCHEMA §3 `addresses`
27. **하위 호환은 허용되는 부분집합에 한한다.** 기존 입력 중 새 언어에서도 허용되는 것은 의미를 보존하고, 조건부 선택자 입력(`x=[3,4]`, `m[x]=5`)은 명시적으로 Invalid(`index_var_range`)로 처리한다. 회귀 검사는 입력 수용성과 의미 보존을 나눠 본다. — INPUT §5·§10
28. **입력 안전성이 규칙 A 분석의 완전성에 기대지 않게 한다.** 규칙 B 가 사용자 키를 정확히 검증하므로, 규칙 A 분석이 무언가를 놓쳐도 불명확한 위치에 값이 놓이지 않는다. — INPUT §10(외부 검토 3 회 수용)

26-1. **keccak256 은 인자가 컴파일 시점 상수 바이트열일 때만 계산한다**(문자열·hex 리터럴, 그 abi.encodePacked, bytes(...)). 그 밖의 keccak256 은 ⊤ (RM 구현결정 2 의 좁은 예외). 근거: AccessControl 역할 상수 `ROLE = keccak256("ROLE")` 가 ⊤ 라 `_roles[ROLE]` 키가 칸 하나로 정해지지 않았다(입력 거부 52). 값은 정확하다(cast 대조). — 2026-12-03 사용자 승인, `Evaluation._const_bytes`, `Utils/Keccak.py`, 회귀 `test_input_model`
26-2. **주소 → 정수 형변환은 주소 id 를 그 160 비트 값으로 본다** — 단 예약 기호 id(1 `this`·100 `tx.origin`·101 `msg.sender` 기본값)는 실제 값이 아니므로 ⊤. 근거: 리터럴 주소 id = 값, 생성기 별칭 id = hex 값과 같은 체계(A-26). EnumerableSet `bytes32(uint256(uint160(account)))` 키가 ⊤ 라 입력 거부 67. 생성기는 `msg.sender`·`tx.origin` 별칭도 id = hex 값으로 준다. — 2026-12-03 사용자 승인, `Evaluation.evaluate_type_conversion_context`

### A.4 컨테이너·값 종류

29. **동적 배열은 어디에 있든 + 버튼으로 원소를 추가한다.** 길이는 넣은 원소 수(가장 큰 index + 1)이고, `arr[*]` 기본값은 두지 않는다. 원소가 struct 이면 멤버별로, 배열이면 다시 +로, mapping 이면 mapping 규칙으로 넣는다. — INPUT §3.2(2026-12-01 사용자 결정), SLOTS §6.2
30. **미설정 배열과 빈 배열을 구분한다.** 아무것도 하지 않은 배열은 미설정(길이 ⊤·원소 ⊤), "빈 배열" 을 명시하면 길이 0, 원소를 추가하면 그 개수다. 컨테이너 안 배열도 같다. 근거: 기본을 0 으로 두면 미입력 = ⊤ 원칙과 어긋나고, `require(arr.length > 0)` 이 있는 함수가 revert 만 하는 것처럼 보인다. — INPUT §3.2·§14(2026-12-01 사용자 결정, 외부 검토 3 회 절충안), SLOTS §6.2
31. **정적 배열**은 선언 길이 안의 원소만 넣고, 입력하지 않은 원소는 ⊤ 다. — INPUT §3.2, SLOTS §6.3
32. **struct** 는 멤버 leaf 단위로 넣고, 멤버가 컨테이너이면 그 종류의 규칙을 따른다. — INPUT §3.2, SLOTS §5.3
33. **타깃 자신의 storage 파라미터**는 가리킬 곳을 디버깅 입력으로 받는다. 기본은 별도 칸이고, 후보는 같은 타입의 상태변수 칸과 앞선 같은 타입 파라미터다. — RM 구현결정 8, SLOTS §7
34. **storage 참조는 위치(화살표)다.** 분기마다 다른 곳을 가리키면 join 은 후보 모음이 된다. 후보가 하나면 strong update, 여럿이면 weak update(path-insensitive)다. — RM 구현결정 6
35. **memory 별칭:** memory→memory 는 화살표 복사, storage·calldata→memory 는 새 객체, 루프 안 `new` 는 하나로 합쳐 weak update 한다. 타깃의 memory 파라미터는 서로 다른 객체로 가정한다(가정으로 명시). — RM 구현결정 7
36. 같은 이름의 선언은 이름 글자가 아니라 어느 선언인지로 구분한다. — RM 구현결정 9
37. **enum** 입력은 멤버 하나이고, ⊤ 는 모든 멤버다. — SLOTS §9, SL enum 행(2026-11-27)
37-1. **bytesN** 입력은 값 하나(16진수, 짧으면 오른쪽 0 채움 = Solidity `hex"…"`)다. 엔진에는 정수 한 값으로 넘어가 bytesN 칸에서 BytesSet 한 값이 된다. 동적 bytes·string 입력은 두지 않는다(E-4). — INPUT §10 P1-3(2026-12-02), `engine_api.BytesValue`

37-2. **키 안의 내부 함수 호출은 진입 시점 동등 키를 갖는다**(슬롯 형식). 호출이 이름만 있는 내부 호출이고, 인자 개수로 거른 대상이 하나이며,
그 본문이 `return E;` 한 문장이고, E 를 인자로 번역한 식이 진입 시점 식이면 슬롯에 그 식으로 쓴 키를 싣는다(`userInfo[_msgSender()]` →
`entryKey = userInfo[msg.sender]`). `this.f()`·외부 호출(호출 문맥이 바뀜)과 그 안, 분기 있는 override(ERC-2771), 지역변수를 거치는 래퍼, 구현 미확인은
바꾸지 않는다. 원래 키·해석 의미론은 그대로이고 입력은 기존 키 특수화·규칙 B 로 받는다. 근거: 이름(`_msgSender`)이 아니라 본문의 의미로 판정해야
override 에서 틀리지 않는다. 논문에서는 새 기여가 아니라 슬롯 형식의 일부로 쓰고 입력 완성률 개선을 보고한다. — INPUT §3.6(2026-12-02 사용자 승인,
외부 검토 의견 반영), `Analyzer/EntryEquiv.py`, 회귀 `temp/test_entry_equiv.py`
37-3. 생성기는 동등 키가 쓰는 이름이 모두 그 케이스의 슬롯일 때만 동등 키로 칸을 채운다(`entry_keyed`), 아니면 `unfilled`. — SCHEMA(d1-c.2), `make_cases.py`

### A.5 인덱스 변수 분석(규칙 A)의 구현 방침

38. **이름 = (종류, 경로)이고 경로 단위로 본다**(멤버는 구분하고 index 는 무시한다). 멤버는 4 단계에서 자르며, 자를 때는 막는 쪽으로 자른다. — INPUT §15
39. **흐름 무관 과대 근사를 허용한다**(`i = x; i = 5; m[i]` 에서도 x 를 막는다). 근거: 막는 쪽으로만 틀리므로 보장이 유지된다. 그 밖에 허용하는 과대 근사: 경로 index 무시, 모르는 타입은 mapping 으로 봄, 오버로드 합집합, 루프 `break`·경계의 제어 의존. — INPUT §3.1·§15
40. **함수 단위 요약을 만든다**(반환값 의존·키 의존·상태변수 경로 쓰기·참조 파라미터 쓰기). 호출 지점에서 번역하고, modifier 도 같은 방식으로 합친다. 재귀는 호출 그래프 SCC 단위로 고정점을 구한다. — INPUT §15
41. 참조의 별칭(가리키는 경로)은 값 의존과 따로 둔다. 근거: 섞으면 거짓 키가 생긴다(ComptrollerG7 `borrowAllowed`). — INPUT §15
42. **"정상 종료 경로만" 은 제어 의존에만 적용한다.** 데이터 의존은 revert 로만 끝나는 경로를 포함해 모든 노드를 본다(과대 근사, 허용). 키 의존은 접근식 단위로 본다. — INPUT §15
43. **`dependency_unknown`** 은 따라가지 못한 경우에 붙인다: Yul 의 저장소·메모리 직접 접근, 찾지 못한 modifier, 고정점·재귀 예산 초과, post-dominator 실패. 엔진은 이를 warning diagnostic 과 evaluate 경고로 드러내고, 조용히 빼지 않는다. — INPUT §3.1·§15
44. **지연 계산:** 규칙 A 분석은 structure 단계에서 돌리지 않는다. 정수 슬롯에 범위 입력이 실제로 들어올 때만 계산하고 캐시한다. 화면과 생성기는 `index_vars_info()` 를 부른다. 근거: 규칙 A 는 건전성이 아니라 입력 언어 정책인데, 표본에서 structure 시간의 92 % 를 이 분석이 차지했다. — INPUT §15(2026-12-02 사용자 승인)
45. **unknown 정책:** unknown 이 있는 함수는 규칙 A 분류가 완전하다고 말할 수 없으므로 D1 범위 실험에서 빼고 개수를 따로 보고한다. 폭 0(w = 0) 비교에는 그대로 쓴다. — INPUT §15, SCHEMA §1-4(2026-12-02 사용자 결정)

---

## B. 입력 생성기·실험 케이스

### B.1 정본 케이스 원칙

1. **선정 함수 하나 = 정본 케이스 하나.** 모든 도구의 입력은 이 케이스에서 기계적으로 생성하고 손으로 고치지 않는다. 세 도구 모두 정규화 소스를 쓴다. — SCHEMA §1-1, RM §0.A-2·§0.1-2
2. **채우는 상태는 IQDebug 가 도출한 슬롯이다.** 슬롯이 놓친 상태는 baseline 에서 0, IQDebug 에서 ⊤ 이므로 포함 관계(⊤ ⊇ 0)가 유지된다. — SCHEMA §1-2
3. **IQDebug 슬롯은 전부 구체값으로 채운다.** 채우지 못한 슬롯은 `unfilled` 에 사유와 함께 남기고 케이스에 표시한다. — SCHEMA §1-3, RM §0.1-3
4. **범위는 정수에만 준다.** 주소·bool·enum 은 구체값 하나다. — SCHEMA §1-4, RM §0.A-2·§0.1-4
5. **모든 정수 변수에 같은 폭 w 를 준다**(실행할 때 정하는 매개변수). — SCHEMA §1-4, RM §0.A-9
6. **예외: 인덱스 변수는 폭 0 이다.** `range.vars` 에 넣지 않고 `range.index_fixed` 에 적는다. 그래서 키 경로가 조합마다 바뀌지 않으며 `reinstantiate` 가 필요 없다. 사라지는 것은 키 재계산뿐이고, 조합마다 다른 칸을 읽는 문제는 `completeness: partial` 로 다룬다. — RM §0.A-9(2026-12-01 사용자 결정), SCHEMA §1-4·§3(d1-c.1), INPUT §6·§14
7. 생성기는 엔진이 표시한 인덱스 변수를 그대로 폭 0 으로 두고, 따로 고르지 않는다. — INPUT §6
8. **결정적이다.** 같은 데이터셋과 같은 생성기 버전이면 같은 케이스가 나온다(무작위 없음). — SCHEMA §1-5
9. mapping 키 경로는 범위 조합마다 바뀌지 않는다. 배열 index 는 규칙 A 대상이 아니므로 범위 변수가 배열 index 면 `reinstantiate` 가 남고 baseline 은 그 줄만 조합마다 경로를 다시 만든다. — SCHEMA §3(d1-c.1, 2026-12-02 파일럿 확인)

### B.2 값 규칙

10. **값을 정하는 규칙은 경계값 분석이다.** 조건식의 상수·비교 대상을 AST 에서 꺼내 범위가 분기 경계에 걸치도록 중심을 잡는다. 폭 0 에서는 `require` 를 통과하는 쪽, `if` 는 참 쪽 값을 고른다. 주소의 같음·다름은 `==` 가드에서 정한다. 솔버는 쓰지 않는다. — SCHEMA §4(2026-11-17 확정, 2026-12-01 재확인), RM §0.A-9·§0.2-4
11. 해시·외부 반환값·비선형 조건은 **"경계 맞춤 불가"** 로 표시하고 그 수를 보고한다. — RM §0.A-9·§0.2-4
12. **정수 대체값**(어떤 조건식에도 나오지 않는 변수에만 쓴다): 슬롯마다 서로 다른 10, 20, 30, … 를 준다. 배열의 첫 index 로 쓰이는 정수 파라미터는 0 이다. — SCHEMA §4-1
13. **주소 별칭:** `sender` = id 101(`msg.sender`·`tx.origin`), `self` = id 1(baseline 에서는 배포 주소)이다. `aN` 의 hex 는 `0x10000 + N` 이고 **id 는 그 hex 의 정수값**이다. 근거: 엔진은 소스의 주소 리터럴 id 를 그 값으로 쓰므로, 이렇게 해야 엔진과 baseline 이 같은 체계를 쓴다. — SCHEMA §3(d1-c.1)
14. bool 은 `true`, enum 은 첫 멤버, **bytesN** 은 슬롯마다 첫 바이트 0x11, 0x12, … 에 나머지 0 이다. — SCHEMA §4-3(d1-c.1)
15. **동적 배열은 원소 3 개**를 넣는다(처음·중간·끝이 모두 있게). 정적 배열의 변수 index 슬롯은 원소 전부를 넣되 최대 8 개다. — SCHEMA §4-4(2026-12-01)
16. storage 참조 파라미터에는 첫 후보 위치를 주고, 힌트가 없으면 `unfilled` 다. — SCHEMA §4-6
17. **블록 문맥:** `block.timestamp` 1700000000, `block.number` 18000000, `block.chainid` 1, `msg.value` 0, 그 밖의 블록 값은 1. — SCHEMA §4-7
18. **immutable** 은 입력 슬롯이면 정수·주소 규칙을 따른다. 초기화식이 상수식이면 상수이므로 슬롯이 아니다. — SCHEMA §4-8(2026-12-01)
19. overload 해석이 `unique`·`param_types`·`arity` 가 아니면 케이스를 만들지 않는다. — SCHEMA §4-9

### B.3 케이스 필드·집계

20. **`completeness`:** `full`(모든 슬롯 구체화 — RQ2·RQ3 의 주 비교)과 `partial`(따로 집계, 조건부 포함 검사)로 나눈다. 입력이 거부되면 케이스가 아니다(`_invalid`). baseline 비교를 "같은 초기 정보" 라고 쓰지 않는다. — SCHEMA §3, INPUT §6·§7
21. **`range.vars`** 는 Param·StateVar 정수 슬롯이다. GlobalVar·IReturn 은 고정 환경으로 두고 인덱스 변수는 뺀다. 조합 수는 Π(hiᵢ − loᵢ + 1) 이고 (w+1)^k 는 상한이다. — SCHEMA §3
22. **storage 위치:** 경로마다 slot·offset·타입을 적는다. 정규화본의 storageLayout 과 keccak 으로 계산하고 Foundry `cast index` 와 대조해 회귀를 막는다. 풀지 못하면 사유를 적는다(`self` 키, `path_expr`, 동적 bytes·string 키). `baseline.ready` 는 모든 위치를 풀었다는 뜻이다. — SCHEMA §3(d1-c.1)
23. **생성 품질 지표**(`--validate`): `normal_exit_may_reach` / `normal_exit_unreachable` / `exit_state_missing` 을 센다. `input_errors > 0` 이면 `case_invalid` 로 정본에서 뺀다. 실제 종료 양상은 baseline 이 기록한다. — SCHEMA §4.1
24. **측정 경계:** 규칙 A 분석 비용(`rule_a_ms`)은 생성기가 오프라인으로 계산한다. 이 비용은 디버깅 지연(analyze·evaluate·탐색)과 따로 "입력 검증·생성 비용" 으로 보고한다. — INPUT §15, SCHEMA §3
25. `expected_termination` 과 정답은 생성기가 채우지 않고 baseline 실행이 적는다. — SCHEMA §3
26. **witness 는 경계값 규칙으로 정본 케이스에 미리 넣는다.** baseline 은 그 입력으로 재실행하는 시간만 잰다(witness 탐색 시간은 넣지 않는다 — baseline 에 유리한 보수적 비교). — RM §0.A-11·§0.2-4(2026-11-17 확정)
27. **revert 케이스**는 IQDebug 에서 "ERROR 로 가는 분기가 feasible 한가" 로 판정한다. 사후 상태 비교는 `return` 케이스만 한다. constructor 는 baseline 이 `ctor_args` 로 배포한 직후 storage 를 덤프해 공통 초기 상태로 쓴다. — RM §0.1-6
27-1. **CG2 외부 반환의 baseline mock 은 selector 만으로, 인자와 무관하게 같은 값이다** — IQDebug IReturn 이 수신자·함수당 값 하나라서(B-8 계열). 케이스 `externals[].call` 에 수신자·수신자 별칭·selector 들을 싣는다. — SCHEMA §3(d1-c.3, 2026-12-03), SLOTS §8
27-2. **immutable 입력은 baseline 에서 배포 코드 패치로 맞춘다**(`immutable.code_refs` = solc `immutableReferences`). 생성자 인자 역산은 하지 않는다. 상수로 초기화한 immutable 은 슬롯이 아니다. — SCHEMA §4-8(d1-c.3, 2026-12-03 사용자 승인)
27-0. **엔진이 키 단위로 거부한 입력은 unfilled 로 옮기고 케이스는 partial 로 남긴다**(그 줄은 baseline 입력에서도 뺀다). 키 단위가 아닌 입력 오류가 남을 때만 케이스가 아니다(`_invalid`). 근거: 엔진은 그 키만 거부하고 나머지를 적용하므로 그 칸이 ⊤ 인 partial 과 같은 의미다. 경고(규칙 A unknown 등)는 케이스를 무효로 만들지 않는다. — SCHEMA §3(d1-c.4, 2026-12-03 사용자 승인 — 예전 "입력이 거부되면 케이스가 아니다" 를 대체)
27-3. **`path_expr`(식 키)은 생성기가 풀 수 있는 만큼 풀고(형변환·`address(this)`), 남은 것은 `baseline.ready = false` 로 따로 센다** — baseline 에 식 평가기를 두지 않는다. — SCHEMA §3(d1-c.3, 2026-12-03 baseline 세션 제안·사용자 승인)
27-5. **immutable 판정은 AST 선언(상속 선형화 포함)으로 하고, 배포 코드 위치가 없으면 `code_refs = null` + 사유로 싣는다** — 추상 컨트랙트는 배포 코드가 없고, 그 immutable 을 읽는 external 함수가 없으면 solc 가 박을 위치를 만들지 않아 `immutableReferences` 가 빈다(OZ `EIP712`·`ERC20Permit`, Seaport `ConsiderationInternal` 등 d1-c.6 의 "layout 에 없다" 80 줄 전부). 이런 함수는 baseline 이 하네스로 감싸 배포하므로 위치는 하네스 컴파일에서 이름(`immutable.name`·`declared_in`)으로 찾는다. 예전엔 storage 로 풀다 실패해 `ready = false` 로 빠졌다. — SCHEMA §4-8(d1-c.7, 2026-12-05 baseline 회신 §2-3·사용자 승인), `storage_paths.Unit.immutable_decls`, 회귀 `test_storage_paths`
27-6. **`reinstantiate` 줄에 배열 index 단계별 위치 계산 정보(`array_index`)를 싣는다** — base slot(동적 = keccak 뒤), 원소 크기(slot 당 원소 수 또는 원소당 slot 수), 그 index 뒤가 struct 멤버뿐일 때 원소 → 최종 위치 거리. baseline 은 조합마다 `base + ⌊idx/per⌋`(압축) 또는 `base + idx·spe + delta` 로 계산한다. d1-c.6 의 6 함수 모두 마지막 index 가 범위 변수이고 뒤는 멤버뿐이다. — SCHEMA §3(d1-c.7, 2026-12-05 baseline 회신 §2-4·사용자 승인), `storage_paths.resolve(arrays_out)`
27-7. **if 갈래를 "revert 갈래" 로 보는 기준은 "그 갈래의 모든 길이 합류 전에 revert" 다**(엔진 조건 수집 `true_reverts`/`false_reverts`; 어떤 길이라도 revert 면 `*_may_revert` 로 따로 싣는다). 예전엔 하나라도 revert 면 revert 갈래로 봐서 `if (x > 0) { if (y == 0) revert(); z = 1; }` 의 바깥 참 갈래 전체를 피하는 입력(본문을 건너뜀)을 만들었다. 비교 실행용으로 생성기 `--branch-revert may` 를 남긴다. — 2026-12-05 외부 검토(정상 종료 입력 생성) 지적·사용자 승인, `engine_api.collect_conditions`, `make_cases.BRANCH_REVERT`
27-8. **생성 입력이 정상 출구에 닿지 못하면 첫 실패 지점을 기록한다**(`first_failure`: 종류·함수·줄·조건 텍스트·modifier 여부·호출 경로·`approx` = partial 이라 ⊤ 칸이 있는 근사). 막힌 지점 = 들어온 상태가 ⊥ 아님 + 정상 쪽 다음 노드가 모두 ⊥ 인 첫 노드(진입부터 너비 우선), revert 문이면 지배하는 조건 노드. 종류: `or`·`external_return`·`internal_call`·`length`·`arith`·`resolved_violated`·`implicit_check`(호출 없는 문장)·`call_reverts`(callee CFG 가 한 단계뿐이라 더 깊이 못 따라감)·`other`. 경로 지표 `path`(도달 노드 수·들어간 callee 수·바뀐 변수 수)도 모든 케이스에 싣는다. 빈도가 아니라 이 분포로 생성기 보강 순서를 정한다(정상 종료 입력 생성 1 단계). — 2026-12-05 외부 검토·사용자 승인, `make_cases._diagnose`
27-9. **정상 종료 입력 생성(2 단계 이후)의 원칙** — (가) 제약은 선택한 정상 종료 경로 기준이다(모든 require 를 무조건 제약으로 넣지 않는다). (나) 풀이 해의 모든 값은 케이스 입력(파라미터·storage 칸·외부 반환 mock·주소 별칭)으로 실현할 수 있어야 하고, 실현 못 하는 변수에 기댄 해는 정상 종료 근거가 아니다. (다) 후보가 미지원 기능(Yul 등)에 닿으면 탐색을 멈추고 "미지원 도달" 로 기록한다 — 그 기능을 피하는 경로를 찾지 않는다(생성기가 미지원을 가리는 편향 방지, §6-6). (라) "생성기가 못 찾음" 과 "함수가 정상 종료 불가" 를 섞지 않는다 — 후자는 구조로 증명된 경우(무조건 revert)만. 실제 정상 종료 확인은 baseline(forge) 실행이 채운다. (마) 분모는 늘 선정 함수 2,653 이다. (바) 재현성: 정본 케이스 JSON 자체가 아티팩트이고, 생성 과정은 같은 기계에서 두 번 생성해 같은 파일인지 검사한다(풀이기를 쓰면 판 고정·seed·연산 예산 `rlimit`·해를 하나로 정하는 목적). — 2026-12-05 외부 검토·사용자 승인
27-10. **입력 생성기 2 단계 — 진입 조건을 z3 로 함께 푼다(z3-solver 5.5.0 고정, seed 0, rlimit 고정)** — 경계 계획이 정한 값을 선호값으로 두고, require·assert(참)와 "반드시 revert" 갈래만 있는 if(그 갈래를 피함)를 엔진이 넘긴 조건 트리(`expr`, 타깃 진입 이름)에서 **충분 조건** z3 식으로 옮겨 함께 푼다. 선호값이 이미 모두 지키면 값은 그대로다. 번역: 슬롯(정수 = 타입 범위 Int, bool, 주소 = 유한 정의역 별칭 id)·문맥 전역(고정값)·상수·리터럴·정수/주소 형변환·비교·`&&`/`||`/`!`·사칙·`%`·리터럴 지수 `**`. 지역변수·호출·해시 등은 번역하지 않고 `untranslated` 로 남긴다(근사·가드 없음; `A && opaque` 를 참으로 = 번역 불가, 거짓으로 = ¬A). 목표는 사전식(키 순서대로 선호값 유지 → 바뀐 칸은 선호값에 가장 가까운 값 → 작은 값)이라 해가 하나다. 같은 날 **문맥 전역은 경계 계획에서도 처음부터 고정값**으로 둔다 — 예전엔 `block.timestamp <= expiry` 에서 block.timestamp 를 10 에 맞추고 실제 입력은 1700000000 이라 조건을 어겼다(첫 실패 `resolved_violated` 128 개 중 23 개). 근거: 1 단계 진단(B 실행)의 `resolved_violated` 128 개 중 127 개가 추출기가 놓친 조건(상태변수끼리 비교 50·`== false` 30·문맥 전역 24·상수 14·목록 밖 8)이었고 `or` 78 개와 같은 장치로 풀린다. **27-9 (가)와의 차이**: 이번 판은 예전 경계 계획처럼 갈래 안·내부 호출 안의 require 도 항상 지킬 조건으로 본다(경로 기준 제약은 다음 단계 — 첫 실패 조건 뒤집기). 케이스 `boundary.z3` = {status kept|changed|unsat|unknown, hard 수, untranslated, changed[{slot, from, to}]}. — 2026-12-05 사용자 승인(2 단계 착수), `evaluation/Dataset/z3_plan.py`, `make_cases.Builder.z3_adjust`, `engine_api.collect_conditions`(`expr`), 회귀 `test_z3_plan`
27-11. **z3 계획기 — 호출은 callee 본문으로 펼친다(이름으로 짐작하지 않는다)·산술 결과 범위** — 조건 트리의 내부·라이브러리 호출(using-for 포함)을 엔진의 callee 선택 규칙(후보·인자 타입 거르기)으로 정한 callee 가 **하나**이고 modifier 가 없고 본문이 갈래 없는 직선(지역변수 선언·재대입·require/assert·마지막 return)일 때만 `guard` = {값: return 식, 곁조건: 본문 require/assert 가 모두 참} 으로 옮긴다(파라미터 = 호출 쪽 인자, 수신자 = 첫 파라미터, 본문 안 상태변수·경로는 번역하지 않음, 중첩 깊이 4). 그 밖은 지금처럼 `untranslated`. 이름 기반(`sub` = 빼기)은 같은 이름의 다른 라이브러리에서 틀리므로 쓰지 않는다(회귀: 이름만 sub 이고 본문은 더하기인 라이브러리). 같은 날 `+`·`-`·`*` 결과에 0 ≤ · ≤ 2^256−1 곁조건을 붙인다 — 0.8 은 넘으면 revert, 그 전 판은 감싸기라 정수 의미와 달라 충분 조건이 깨졌다(식의 타입을 모르므로 부호 없는 256 비트로 본다: 부호 있는 식의 음수 결과 해를 잃을 뿐). bool 값(펼친 bool callee 포함)을 거짓으로 맞출 때 곁조건은 부정하지 않는다. 계기: d1-c.7-pre 재생성에서 `block.timestamp` 고정 뒤 `block.timestamp.sub(lastClaimedTime[msg.sender]) > claimTime` 을 번역하지 못해 정상 종료하던 BSB claimDivs 3 개가 깨졌다. 같은 수정에서 호출식(operator `()`)이 부수효과 갈래로 빠져 호출형 형변환(`uint256(x)`)도 번역되지 않던 결함을 고쳤다. — 2026-12-06 사용자 승인(본문 펼치기 방식), `engine_api.collect_conditions`(`inline_call`), `evaluation/Dataset/z3_plan.py`, 회귀 `test_z3_plan`
27-4. **의존성 빌드(`deps/*/builds`)는 엔진(visitor) 변경 뒤 다시 만든다** — 2025-11-25 빌드가 12-01 immutable 처리 전 것이라 상수 immutable 이 슬롯으로 샜다(2026-12-03 발견, 전체 재빌드). — 이 문서(구현 세션 기록)
28. 기본 케이스에서는 키를 정할 수 있는 칸을 추가해 채운다. 나머지는 ⊤(IQDebug) / 0(baseline) 인 "부분 구체화" 로 두고 따로 집계한다. — INPUT §6

### B.4 데이터셋 선정

29. **원천:** DAppSCAN 커밋 `66a56619…`(2025-03-25), `.sol` 21,457 개. `contracts`·`SWCsource` 만 sparse checkout 으로 받는다. — DSEL §2
30. **데이터셋은 버그 벤치마크가 아니라 실제 DApp 함수의 모집단이다.** 취약점 라벨·SWC·버그 oracle 은 쓰지 않는다. — DSEL §1-1
31. **세 단계를 분리한다**(소스 적격성 / 사전 정의한 함수 기준 / 실행 결과). 앞의 둘은 엔진 실행 전에 고정하며, IQDebug 를 한 번도 실행하지 않고 정했다. — DSEL §0-5·§1-2
32. **도구 중립 컴파일 기준을 쓴다:** pragma 가 허용하는 설치된 최대 solc, optimizer off, `bytecodeHash = none`. 버전 내리기나 optimizer 켜기 같은 보완 규칙은 두지 않는다. — DSEL §1-3·§1-4, RM §0.A-3·§0.1-7(2026-11-17 확정)·§0.3-6-4
33. **0.8 전용 pragma 파일만 넣는다.** 근거: checked 산술 의미가 균일하다. — DSEL §3-3
34. **수치 흐름:** 21,457 → 569(옵션 2′) → 중복 62 → 507 → 컴파일 실패 5 → 502 → 선정 함수 없음 87 → **415 파일 · 2,653 함수**(T1 1,608 · T2 1,045). 전부 평가 대상이며 holdout 은 두지 않는다. — DSEL §0·§3·§4, RM §0.A-3(2026-11-19 동결)
35. **T1**(일반 계약의 public/external)과 **T2**(internal·private·library)를 모두 단독 디버깅 대상으로 두고, tier 별 분모로 보고한다. — DSEL §4.2-1, RM §0.A-5(2026-11-19)
36. **구조 계층**은 타깃 본문에 비-builtin 호출 ∨ 분기 ∨ 루프가 있는 함수다. 판정에는 타깃 본문만 쓰고 modifier·`require` 는 넣지 않는다. — DSEL §4.2-2, RM §0.A-5
37. **연산 계층**(직선형 함수): (A) 셀 문장 3 개 이상이면서 입력 의존 산술이 하나 이상 있거나, (B) 한 문장에 산술 연산자가 2 개 이상이거나 두 입력에 함께 의존하는 비선형 연산이 있으면 넣는다. 컴파일 시점 상수 부분식은 산술로 세지 않는다. — DSEL §4.2-3, RM §0.A-5·§0.2-2(2026-11-17 확정)
38. **T2 얇은 래퍼**는 단독 대상에서 빼고 callee 로만 관찰한다. 제외 사유는 "사전 복잡도 기준 미달" 이지 "디버깅 가치 없음" 이 아니다. — DSEL §4.2-4·§4.2-5, RM §0.A-5
39. **root 로 한정하지 않는다.** `is_root` 부분집합은 민감도 분석으로만 쓴다. — RM §0.A-5·§0.2-7(2026-11-17 확정), DSEL §6-3
40. **정규화 정합성:** 컴파일된 502 타깃 모두 원본과 정규화본의 creation·deployed 바이트코드가 같다. 공통 입력 트리 `norm_sources/` 의 415 파일도 원본 바이트코드와 같다. — DSEL §4.1-4·§8.7, RM §0.A-4
41. **IQDebug 의 지원 범위 안에서 생긴 실패는 버그로 보고 고쳐서 포함한다.** 도구 실패를 이유로 데이터셋에서 빼지 않는다. — RM §0.A-3·§0.1-8, DSEL §1-2
42. 프로젝트 편중이 있으므로 함수 단위(micro)와 스냅샷 단위(macro) 결과를 함께 보고한다. 민감도 변형(`suspected_flattened` 제외, (A) 문장 계수 4 변형 186/133/151/110, `is_root`)도 보고한다. — DSEL §5-2·§6, RM §0.B-4

---

## C. 실험 설정

1. **비교군:** W1 = forge 테스트 + `forge test --debug`, W2 = anvil + `forge create` + `cast call --trace --debug`, W3b = Hardhat 3 `console.log` 계측 사본. W3a 는 제외하고, W4(SolDB)는 비교군이 아니라 계측 도구로 쓴다. — RM §0.A-1·§0.1-1
2. **전제:** single transaction / multi contract 이고 재진입은 고려하지 않는다(discussion 에 적는다). multi transaction·contract invariant·reachable-state 실험은 하지 않고 위협 요소로 적는다. — RM §0.A-7·§0.3-4
3. **지원 범위:** 루프 본문 안 지점은 "관찰 불가" 로 집계한다. free function 은 데이터셋에 0 개라 구현하지 않는다. 호출 지점은 CG1(완전 실행)·CG2(인터페이스 view/pure, IReturn)·CG3(효과 미모델링)로 나눈다. view 외부 호출은 STATICCALL 이라 CG3 가 아니며, 반환값만 ⊤ 다. — RM §0.A-6·§0.1-5·§0.1-11
4. **CG3 포함 함수도 집계에서 빼지 않는다.** 주 측정 지점은 함수 exit 상태(storage 사후 상태 + 반환값)다. soundness 와 정밀도를 항상 같이 내고, CG3 반환에 의존한 ⊤ 는 따로 센다. baseline mock 은 콜백하지 않고, `delegatecall` 이 있는 함수(47)는 표시한다. — RM §0.A-8
5. **범위 실험:** IQDebug 는 구간으로 한 번 실행하고 baseline 은 조합을 전수 열거해 정답을 만든다(표본 추출·pairwise 불필요). soundness 검사는 조합 수가 전수 상한 이하인 설정에서만 하고, 넘는 설정은 비용만 보고한다(한계로 명시). — RM §0.A-9·§0.2-3(2026-11-17 확정)
6. **baseline 비용:** T = T_고정 + n·t 로 둔다. t 는 범위 안 표본으로 재고, 전수 상한 이하 설정에서는 실측으로 외삽을 검증한다. 보고하는 전략은 셋이다: B-전수(같은 보장의 비용), B-대표(경계값 입력, 놓친 범위 측정), **B-동일예산(주 공정 비교)**. w^k 는 실행 횟수로 먼저 보이고 초는 보조로 둔다. — RM §0.A-10·§0.3-3(2026-11-17 사용자 승인, 세부 수치 제외)
7. **재관찰**은 A(같은 입력·경로)·B(다른 경로·입력)·C(편집 후)로 나눠 잰다. A 에서는 IQDebug 의 이점이 없음을 그대로 보고하고, B 의 핵심은 범위 실험과 같다. W1·W2 도 trace 재생이라 같은 입력 안에서는 재실행이 없으므로, "재실행 없음" 은 IQDebug 만의 장점으로 쓰지 않는다. — RM §0.A-11·§0.1-12·§0.2-4
8. **분모:** D0(도구 중립 자격) / D1(IQDebug 관찰) / D2-W(baseline 별) / D3-W(둘 다 성공, 시간 쌍체 비교). timeout 은 실패 유형으로 센다. — RM §0.A-12·§0.2-1
9. **주장의 중심:** 다른 도구보다 준비물이 적게 들고, 범위 입력 전체를 한 번에 sound 하게 덮는다. 속도는 중심 주장이 아니며(손익분기점 약 25 회), w 에 따라 baseline 비용이 지수로 느는 추세로만 보인다. — RM §0.A-13·§0.3-3-5
10. **베이스라인 대비 세 주장:** (1) 준비할 artifact 가 적다, (2) 해석 한 번이 입력 영역 전체를 건전하게 덮는다 — 정밀도 비용(⊤ 비율)과 함께 제시한다, (3) 그 입력 영역에서 feasible 한 모든 후속을 동시에 본다. D5·D8 은 scope 로 정직하게 적는다. — PCL "논문의 주장"(2026-11-27 사용자 지정)
11. **Forge/Hardhat 비교를 RQ2 의 중심에 둔다.** — PCL "확정된 설계 결정"(2026-11-27 해소), RM A-2
12. **"framework"·"prototype" 이라는 단어를 쓰지 않는다.** interpretation-driven debugging 을 디버깅 모델로 정의하고 IQDebug 를 그 구현체로 둔다. — PCL "논문의 주장"
13. **IntentChecker 는 3인칭 게재문헌으로 인용만 한다.** intent 모델·검증 의미론·3값 판정·표현 가능성 평가는 다시 주장하지 않는다. — PCL "확정된 설계 결정"(2026-11-27), IP §1 "주장하지 않을 것"
14. 가스·컨트랙트 잔액·전면 assembly 같은 미지원 영역은 "미완성" 이 아니라 추상 도메인의 범위로 적고, 영향은 threats 에 쓴다. — PCL "논문의 주장"
15. **Framing(저자 결정):** slot 은 새 개념이 아니다(바뀐 것은 누가 목록을 만드는가, 언제 고정되는가). 채택한 서술은 pipeline(소스 → (CFG, Slots) → 입력 → 해석 → CFG-with-states → 탐색)이고, novelty 는 navigation operational semantics 와 evaluation 에서 나온다. 구현 정정은 threats·구현 절 소재로만 쓴다. — EVO §1(2026-11-30 저자 결정)
16. 슬롯 발견률은 지표로 쓰지 않는다. 근거: 정의한 슬롯이 나오지 않으면 그것은 비율이 아니라 결함이다. — RM 구현결정 5, RM §0.B-7
17. **규칙 A 의 영향을 보고한다:** 고정되는 변수 수·비율, 영향받는 케이스 수, range 를 전부 잃는 케이스 수, 의존 종류별(직접·데이터·제어) 내역. — RM §0.A-9, INPUT §7
18. 엔진 수정 단계마다 작은 예제를 forge(실제 EVM)로 실행해, 엔진 결과가 실제 값을 포함하는지 확인한다. — RM 구현결정 11
19. do-while(B10)은 이번 실험에 포함하되 주요 항목 뒤로 미룬다. — RM B10(2026-11-06 결정)

---

## D. 연산(operation) 의미론

1. **탐색은 엔진을 부르지 않는다**(엔진 호출 0). 모든 operation 은 `evaluate` 가 준 frozen CFG-with-states 위에서 로컬로 동작한다. — EVO §3.3-5(decision #3·#4, 2026-06-19)·§1-3, `frontend/src/debug/useNavigation.ts` 머리말
2. **재계산 범위를 트리거별로 나눈다:** 코드 편집은 CFG·slot 만, intent 변경은 CFG 를 유지하고 slot 만 재도출, 입력 변경은 해석만, 탐색은 아무것도 재계산하지 않는다. slot 은 값과 무관하므로 what-if 반복에서 다시 계산하지 않는다. — EVO §1-3·§3.5-1(저자 결정 2026-11-30), SLOTS §10.4-5
3. **형식 객체 이름:** Structure = (CFG, Slots); Input = Slots → 추상값; Eval(Structure, Input) = CFG-with-states; operation = CFG-with-states 위의 configuration 전이. — EVO §1-3·§3.5-4(저자 결정)
4. **D3 — Step Out 은 커서를 호출 지점에 그대로 둔다.** 표시 상태는 IN(그 줄 실행 직전)이다. 대신 변화 집합 Δ(n) = {x | IN(n)(x) ≠ OUT(n)(x)} 를 전체 상태 목록에 인라인으로(`이전 → 이후`) 보인다. `phase`(pre/post) 좌표는 도입하지 않는다. 근거: 한 칸 전진하면 `calleeIdx` 가 리셋돼 그 줄의 남은 호출로 Step Into 할 수 없고(호출 보유 줄의 21.7 % 가 비-builtin 호출 2 개 이상), 분기 꼬리에서는 merge 로 가 값이 섞인다. — SA §5 D3(2026-10-29 확정), RM A-D3, PCL
5. **루프 헤더의 Δ 는 `loopDelta` 를 포함하므로 O14(loop delta)는 Δ 와 하나로 합친다.** 조건·merge·loop_exit·EXIT 은 IN = OUT 이라 Δ 가 저절로 비므로 별도 제외 규칙이 필요 없다. 표시 라벨은 문장 "실행 전 → 실행 후", 호출 문장 "호출 전 → 호출 후", 루프 헤더 "루프 진입 전 → 고정점 수렴 후" 다. — SA §5 D3, RM B7(완료)
6. **D4 — Previous Breakpoint 를 operation 목록에서 뺀다.** 근거: 역방향 호출 경로가 유일하지 않아 전함수가 아니고, 방문 이력을 설정에 넣으면 "탐색은 경로가 아니라 관계" 라는 주장과 충돌한다. — SA §5 D4, RM A-D4
7. **D5 — `error_exit`(ERROR sink)는 착지 대상이 아니다.** 실패 가능성은 루프 탈출 요약(K3)이 `revert` 를 경로 종류로 싣는 식으로 요약에서만 1급으로 다룬다. try/catch 의 "맞는 catch 절이 없는 경로" 는 CFG 에 남기지 않는다(건전하고, 남기면 모든 try/catch 의 정밀도가 떨어진다). scope/threats 에 "실패 상태의 환경은 보존하지 않는다" 를 적는다. — SA §5 D5, RM A-D5
8. **D8 — 루프 본문은 탐색에서 양방향 블랙박스다.** 루프 본문 안 호출로는 Step Into 할 수 없다. 근거: 이 대칭이 P6(Pred = Succ⁻¹)과 L2(land-closure frontier 의 분기 금지)의 전제다. 대신 루프 헤더가 "이 루프가 어떻게 끝날 수 있는가" 의 유일한 요약 지점이다(K3 + Δ). 빈도 측정은 RQ1 항목이다. — SA §5 D8, RM A-D8
9. **D10 — 스택 리셋을 유지한다.** 근거: `depth(Jump(C, ℓ)) = 1` 이고, `Jump(C₁, ℓ) = Jump(C₂, ℓ)` 로 출발 문맥과 무관하게 결정적으로 위치를 지정한다. 리셋하는 곳은 7 곳이다: Apply · Reconcile · Continue-Exhaust · Next/Prev Intent · Restart · JumpRoot. — SA §5 D10, RM A-D10
10. **Jump 는 2 단이다.** 줄이 현재 프레임의 CFG 에 있으면 프레임 안에서만 움직이고(스택 보존), 없으면 타깃 CFG 에서 찾아 리셋한다. 그래서 리셋은 예외 경로가 된다. — SA §5 D10
11. **Continue 가 breakpoint 를 찾지 못하면 루트 EXIT 로 간다.** 근거는 "프로세스 종료" 가 아니라, 선택할 검색 목표가 없을 때도 결정적인 정규화 위치를 주기 위해서다. — SA §5 D10
12. **Apply(디버깅 입력 재적용)는 타깃 함수의 첫 착지 노드로 리셋한다.** 특정 지점을 다시 보려면 breakpoint 를 걸고 Continue 한다(그래야 callee 안에서도 프레임이 바르게 복원된다). — SA §5 D10
13. **O11 — Next/Prev Intent 를 operation 카탈로그에 넣는다.** intent 줄 전순서 위를 움직이는 ordered positioning 계층으로, 임의 줄을 지정하는 Jump(direct positioning)와 구분한다. intent 에 대한 RQ 는 두지 않고 IntentChecker 를 인용한다. — SA §5 O11, RM A-O11, IP §3 권고
14. **SolQDebug 를 인용하고 넘기는 부분:** 함수 호출의 CFG 연결, modifier 연결, 루프 고정점, require/revert → error 노드. — RM §0.B-9(사용자 확인)
15. 루프 본문 안 지점은 IQDebug 에서 무조건 "관찰 불가" 로 집계한다(설계 결정의 대가를 정직하게 보고). — RM §0.1-5·§0.A-6

## D2. 해석 의미론(엔진 — 값·위치·호출) — 2026-12-03

d1-c.4 엔진 버그 진단(KNOWN_ISSUES I25)에서 확정한 것. 원칙: 증상을 막는 가드·⊤ 대체를 두지 않고 Solidity 규칙대로 고치거나, 모델링하지 않기로 하면 명시적 미지원으로 둔다(사용자 지시).

1. **명시적 정수 변환 `uintN(x)`·`intN(x)` 은 원천 타입별 규칙이다** — 정수 = 2의 보수 자르기, bool = 0/1, bytesN = big-endian 정수값, 주소 = id 값(예약 id 1·100·101·여러 id 는 타입 전체, A-26-2), hex 리터럴 = 그 값. 그 밖의 값은 명시적 예외(예전엔 `"symbolicUintN(..)"` 문자열을 값 자리에 돌려줘 다음 연산에서 엉뚱하게 터졌다). — `Evaluation._convert_to_integer`
2. **조건으로 좁히는(refine) 대상은 저장 위치가 있는 식(lvalue)뿐이다** — 환경의 변수 식별자, 그 위의 index·멤버 접근, 그것을 감싼 괄호. 상수·괄호 상수·호출 결과·enum 멤버는 좁히지 않는다(예전 블랙리스트는 이름이 파서와 달랐다). — `Refine._is_narrowable_lvalue`
3. **bytesN 의 시프트(`<<` `>>`)와 비트 연산(`&` `|` `^`, 같은 크기 또는 크기에 맞는 숫자 리터럴)은 bytesN 결과다.** 값 집합끼리 모든 조합(상한 K 를 넘거나 ⊤ 면 ⊤). — `Evaluation._bytes_binary`
4. **동적 string·bytes 는 어디서 나오든 심볼이다**(`abi.decode(..,(string))`·`abi.encode*`·`type(C).creationCode` 포함 — 예전엔 일부가 32 바이트 BytesSet). return 합류: 같은 심볼이면 그대로, 다르면 join 심볼. `type(T)` 의 멤버는 한 곳에서 처리한다. — `Evaluation._evaluate_abi_call`·`Engine._join_return_value`
5. **컨트랙트·인터페이스 이름은 스코프다** — 상속 관계 없는 `C.E.Member`(enum 타입)를 푼다. 다른 컨트랙트의 상수는 solc 가 거부하므로 해당 없음. 기반 컨트랙트(`Base.X`)는 상수도. — `Evaluation._contract_scope_member`
6. **public 상태변수 getter 의 반환 = Solidity 규칙** — mapping 은 키마다, 배열은 index 마다 안쪽으로 내려가고, 끝이 struct 면 mapping·배열 멤버를 뺀 멤버들(하나면 그 값). 못 찾을 때 메시지는 "로드됐지만 없음" 과 "의존성 누락" 을 구분한다. — `Evaluation._getter_return`
7. **storage → memory 대입은 복사다(한 규칙)** — 변수 선언·반환값·memory 객체의 복합 멤버가 같은 함수를 쓴다. storage 를 반환하는 내부 호출(`D memory d = get(i)`)도 그 위치의 값을 복사한다. — `Storage.to_memory`
8. **타입 이름 비교는 표준 형태 하나로 한다** — 데이터 위치·`payable`·`struct/enum/contract` 접두어·`user:`·공백·한정자(`Lib.S`→`S`)를 떼고 별칭(`uint`→`uint256` 등)을 표준 이름으로(mapping·배열 안까지). using-for 등록·조회, 타깃 overload 대조, 규칙 A 가 같은 함수를 쓴다. — `Utils/TypeKey.py`
9. **"형변환이냐 호출이냐" 는 소스 전체 선언을 보고 정한다** — 줄 분석 시점의 CFG 와 줄 분석 전 선언표(Predeclared)를 함께 본다(Solidity 는 선언보다 먼저 쓰는 것을 허용한다). 변수 타입 판정과 같은 함수. — `EnhancedSolidityVisitor._is_contract_type_name`
10. **이름 있는 반환 변수는 지역변수다**(슬롯 도출) — callee 의 named return 으로 만든 키가 타깃 진입 키로 새지 않는다. — `engine_api._declared_locals`
11. **부수효과를 떼어 낸 식의 사본은 원본을 기억한다** — 호출 지점 대응(몇 번째 호출인가)은 원래 문장 기준이다. — `SideEffects._derive`·`Engine._call_ordinal`
12. **storage 참조의 위치는 묶는 쪽 스코프에서 정해지고, 뿌리는 이름이 아니라 "상태변수 X" 다.** 다른 스코프의 같은 이름(라이브러리 파라미터·지역변수)이 가로채지 않는다. 그 이름에 가려진 상태변수는 보관 키(`이름␟state`)에 두고 함수 종료 때 되돌려 호출자에게 되쓴다. 위치를 slot 번호로 모델링하지 않는다 — 같은 컨트랙트 안에서 "상태변수 + 경로" 가 slot 과 일대일이다. 컨트랙트 함수 파라미터가 상태변수를 가리는 것은 기존대로 명시적 미지원(UnsupportedShadowing). — `Storage.state_root_key`, 회귀 `test_state_root`
13. **memory 객체 모델(4단계 보완):** (a) memory 객체 안의 복합 멤버·원소는 항상 다른 heap 객체를 가리키는 포인터다. (b) `new S[](n)` 의 길이가 구체적이고 20 이하면 원소마다 자기 객체(정밀), 길이를 모르거나 크면 요약 원소 하나. (c) 실제 객체 여럿을 대표하는 **다중 객체**(요약 원소의 객체, 같은 지점에서 다시 할당된 루프 객체)에 쓰기는 weak(쓰지 않은 환경 ⊔ 쓴 환경). (d) 원소 자리에 새 struct 를 넣으면 포인터를 다시 묶는다(그 원소를 먼저 가리키던 별칭은 옛 객체). (e) 확정되지 않은 index 에 객체를 저장하면 고를 수 있는 칸마다 "옛 객체 또는 새 객체". — `Storage.alloc`·`_heapify`·`MULTI`, `Engine._store_memory_pointer`, 회귀 `test_memory_model`(forge 실측 34)
14. **후보가 여럿인 위치에 쓰기 = ⊔_후보(그 후보에 쓴 환경)** — 쓰면 revert 하는 후보는 ⊥ 환경이라 합류에서 빠진다(예전엔 한 환경에 차례로 써서 길이 0 후보 하나가 환경 전체를 ⊥ 로 만들었다). — `Update.update_left_var`
15. **동적 bytes 의 원소 변경(`b[i] = x`·`.push()`·`.pop()`)은 같은 규칙이다** — 바뀐 변수(storage 참조면 그 위치, `bytes(s)` 의 s)의 값을 ⊤ 로, memory 면 별칭일 수 있는 모든 memory bytes·string 도 ⊤. 내용·길이는 모델링하지 않는다(길이는 원래 ⊤). `b.push()` 의 값은 새 0 바이트. — 사용자 결정 2026-12-03(처음 "push/pop 미지원" 으로 정했다가 원소 쓰기가 이미 이 규칙(I24-3)이라는 정정 뒤 바꿈), `Evaluation` 0-2c·`Update.update_left_var_of_index_access_context`

16. **도달 불가 환경(⊥)은 어떤 transfer 에서도 그대로 ⊥ 다(strict)** — 불변식 "변수 하나라도 ⊥ 이면 도달 불가" 를 transfer 가 지킨다: (a) refine 은 들어올 때·좁히는 도중 환경이 ⊥ 면 멈춘다, (b) 비교의 피연산자 값이 ⊥(길이 밖 원소 읽기 등)면 그 갈래는 ⊥, (c) 분기 간선 판정은 좁힌 환경이 ⊥ 면 조건을 다시 평가하지 않고 "갈 수 없음", (d) ⊥ 환경에서는 문장을 실행하지 않는다, (e) 도달 불가 경로의 참조는 ⊥ 참조로 표시해 "묶이지 않은 참조" 와 구분하고(합류의 항등원, 읽으면 그 타입의 ⊥) ⊥ 판정이 이를 본다. ⊥ 판정 함수는 하나(`VariableEnv.is_bottom_var`). 그 전에 refine 한 분기에 둔 ⊥ index 가드는 지웠다. — 2026-12-03 사용자 승인, `Refine.update_variables_with_condition`·`Engine._branch_feasible`·`Engine.update_statement_with_variables`·`StorageRef.bottom`, 회귀 `test_bottom_strict`
17. **동적 string·bytes 값은 평평한 격자다** — 특정 심볼 | ⊤(`symbol_⊤`). 서로 다르면 join·widen = ⊤, narrow 는 ⊤ 가 아닌 쪽. 예전 `symbolicJoin(a,b)` 문자열은 높이가 무한해 루프 고정점에서 반복마다 두 배로 자라 수렴하지 않았다(multicall·strConcat·get_deposit_root 메모리 상한). 엔진은 문자열 내용을 의미에 쓰지 않으므로 정밀도 손실이 없다. — 2026-12-03 사용자 승인, `Utils/Helper.STR_TOP`·`VariableEnv._merge_values`
18. **서로 다른 값 종류의 합류는 명시적 예외다**(BytesSet ⊔ 구간 등) — 표현 오류를 원인 자리에서 드러낸다(예전엔 문자열을 값 자리에 넣었다). — 2026-12-03 사용자 승인, `VariableEnv._merge_values`
19. **해시 내장 함수의 반환 타입은 Solidity 대로** — `keccak256`(상수 아닌 인자)·`sha256`·`blockhash` = bytes32 ⊤, `ripemd160` = bytes20 ⊤(예전 uint ⊤). — 2026-12-03 사용자 승인, `Evaluation._evaluate_builtin_function`
20. **인터페이스 호출의 대상 인터페이스는 수신자 식의 정적 타입으로 정한다**(Solidity 와 같다). 값의 태그는 정적 타입을 정할 수 없을 때만 쓴다(형변환 결과의 정적 타입을 적어 둔 것). 디버그 입력으로 넣은 인터페이스 타입 값(`feeds[p]`·`pool.token`)의 호출이 "unresolved address member" 이던 것. — 2026-12-03 사용자 승인, `Evaluation._static_interface_of`
21. **슬롯 도출의 호출 대상은 엔진의 overload 선택과 같은 규칙으로 고른다**(인자 정적 타입의 암시적 변환, 표준 타입 이름). 맞는 후보가 없으면 따라가지 않는다(예전 "다 걸러지면 원래 후보" 폴백을 지웠다). — 2026-12-03 사용자 승인, `engine_api` `type_fit`·`Evaluation._implicitly_convertible`
22. **입력 키 경로는 저장 위치로만 이어진다** — struct 필드 멤버와 mapping·배열 index. 인터페이스·주소·함수 값의 멤버(`pool.token.transfer.selector`)에서 경로가 끝난다(위치인 가장 긴 앞부분까지). 복합 타입 파라미터가 호출 결과(형변환 아님)에 묶이면 callee 의 지역값이다(`price0Average.mul(amountIn)._x` 같은 키를 만들지 않는다). 값 타입 파라미터·index 안의 호출은 기존 규칙 그대로. — 2026-12-03 사용자 승인, `engine_api._derive_debug_slots`
23. **@IReturn 키의 캐스트 수신자는 기본 타입·인터페이스 캐스트의 중첩을 받는다**(`IFace(address(this)).f()`) — 키 규칙(원문)과 입력 문법을 맞췄다. — 2026-12-03 사용자 승인, `Parser/Solidity.g4` `ireturnCastArg`(파서 재생성 ANTLR 4.13.2)
24. **블록은 간선마다, 합류 전에 닫는다** — 블록을 빠져나가는 간선(분기 합류·루프 출구·back-edge)의 환경에서 블록 지역변수를 지우고 가린 바깥 binding 을 되살린 뒤 합친다. 예전엔 갈래를 먼저 합치고 닫아, 한 갈래만 상태변수를 가린 블록(`if (…) { uint compAccrued = …; }` 와 mapping `compAccrued`)이 합류에서 다른 종류의 변수로 만났고, fixpoint 안의 if 합류·중첩 루프 back-edge 는 아예 닫지 않았다. 중첩 while/for 의 진입 이름 = 그 루프 밖에서 들어오는 간선들의 환경 이름. do-while φ 는 진입 간선이 없어 예전 그대로. — 2026-12-04 사용자 승인, `Engine._exit_block_on_edge`·`_fixpoint_impl`, 회귀 `test_block_scope_join`
25. **라이브러리 함수의 오버로드는 내부 호출과 같은 규칙으로 고른다** — using-for(`x.f(a)`: 수신자 타입에 붙은 모든 라이브러리, `using … for *` 포함, 의 같은 이름 함수가 한 집합, 수신자 = 첫 인자)·한정 호출(`L.f(a)`) 모두 `_select_overload`(인자 개수 → 암시적 변환 → 정확 일치, 못 고르면 예외). 예전엔 인자 개수만 맞는 첫 함수라 EnumerableSet `contains(AddressSet, address)` 가 `contains(Bytes32Set, bytes32)` 로 해석돼 다른 키를 읽었다(예외 없이 틀린 값 — AccessControl 계열). — 2026-12-04 사용자 승인, `Utils/CFG.using_overloads`·`Evaluation._select_overload`, 회귀 `test_library_overload`
26. **오버로드 판정에서 리터럴·상수식은 값으로 변환 가능성을 정한다**(Solidity 규칙: 숫자 → 값이 들어가는 intN/uintN, 0·자릿수가 맞는 16진 → bytesN, 40자리 16진 → address, bool·문자열 리터럴 → 그 타입; struct 등으로는 안 됨). 정확 일치는 표준 타입 이름으로 비교한다(`uint`=`uint256`). 반환 타입만 구하는 경로(`_return_type_of_call`)도 같은 규칙. `div_(mul_(r, expScale), 100)` 이 "Cannot resolve overload" 이던 것(Controller). — 2026-12-04 사용자 승인, `Evaluation._literal_arg_kind`·`_literal_convertible`, 회귀 `test_literal_overload`
27. **초기화식 없는 지역변수·이름 붙은 반환 변수는 타입의 0 값에서 시작한다** — bytesN 도(0x00…), string·bytes 는 빈 값. uint·int·bool·address·struct·배열·enum 은 이미 그랬고(Phase 3a), bytesN·string·bytes 는 값이 심볼 문자열이라 0 단계를 건너뛰었다(deposit_contract `get_deposit_root` 의 `bytes32 node;` 가 BytesSet 과 합류해 예외). 상태변수·파라미터(⊤)는 그대로. forge 실측: 루프 본문 안 선언도 반복마다 0, 앞 호출이 스택·메모리를 더럽혀도 0. — 2026-12-04 사용자 승인, `Engine` 선언 1-b·`StaticCFGFactory` ⑤, 회귀 `test_local_defaults`
28. **do-while 은 본문 한 번 + while 로 펼친다**(`do { B } while (c);` ≡ `B′; while (c) { B }`, loop peeling) — 루프 부분은 while 과 같은 모양이라 탐색 규칙(머리 착지·본문 블랙박스·반복 요약)이 그대로이고, 첫 반복은 루프 밖 사본 B′ 에서 그 반복의 실제 상태로 해석된다. B′ 의 continue = 조건 재평가(join), break = 출구, 블록은 join·출구로 들어갈 때 닫힌다. 출구는 조건과 같은 줄이라 착지 노드로 내지 않는다(S2) — 반복 요약의 대상은 그 다음 착지 노드(S4 검사도 `land_fwd` 로 맞춤). 예전엔 do-while 이 파이프라인에 연결돼 있지 않았다(`process_do_*` 는 죽은 코드, `} while (c);` 가 일반 문장으로 파싱돼 ANTLR 오류 복구로 본문이 빈 while) — 여러 번 도는 루프가 ⊥(unsound). 함께 고친 fixpoint 규칙(모든 루프): 아직 계산되지 않은 루프 안 선행 = ⊥(낡은 env 를 쓰지 않는다), 루프 join 은 루프 밖 선행을 모두 기다린다, 진입 환경도 간선의 블록 닫기를 거친다. 편집기에서 do 본문 수정은 기존대로 증분 수술 미지원(→ 실제로는 거부되지 않고 조용히 틀렸다, 34 로 대체). forge 실측 8 경우. — 2026-12-04 사용자 승인, `DynamicCFGBuilder.build_do_statement`·`build_do_while_statement`, `Engine._run_worklist`·`_fixpoint_impl`, `engine_api._node_flags`, 회귀 `test_do_while`
29. **코드 줄의 구문 오류는 멈춘다**(KNOWN_ISSUES I9) — 해석하는 코드는 solc 게이트를 통과했으므로 ANTLR 오류는 우리 문법·문맥 판정의 결손이고 `GrammarGapError`(엔진 내부 실패, SourceError 아님)로 올린다. 예전엔 콘솔에만 찍고 복구된 트리를 분석했다 — do-while 꼬리(`} while (c);` → 빈 while)와, 데이터셋 13 타깃의 함수 안 단독 블록 `{ … }`(문맥 없음 → 소스 단위 규칙)이 숨은 오류였다. 단독 블록은 문법(`interactiveBareBlock`)이 받고 노드를 만들지 않는다(실행 효과 없음 — 블록 안 바깥 이름 가리기는 기존대로 명시적 미지원). 키워드 문맥은 단어 경계로 판정한다(`doubleIt(…) {` 는 do 가 아니다). 디버그 입력 위치 식의 구문 오류는 입력 오류로 낸다. — 2026-12-04 사용자 승인, `Utils/Helper.ParserHelpers.generate_parse_tree`·`Utils/Errors.GrammarGapError`·`ContractAnalyzer.determine_top_level_context`·`Parser/Solidity.g4`(재생성 ANTLR 4.13.2), 회귀 `test_grammar_gap`
30. **입력 칸 = 함수가 실제로 읽는 칸**(슬롯 도출) — (a) storage 위치로만 쓰이는 식(모든 후보 callee 에서 storage 참조 파라미터에 묶이는 인자·using-for 수신자, storage 포인터의 초기화식·재대입 오른쪽)은 값을 읽지 않으므로 칸이 아니다(안의 index 만 값). (b) 지역 storage 포인터를 거친 접근(`c.key`, `m[c.key]`, 인자 `h(c)`)은 포인터가 묶일 수 있는 위치(초기화식·재대입 전부 — 흐름 무관 합집합)마다로 번역한다(callee storage 파라미터와 같은 번역). (c) struct 는 멤버 leaf 만 칸이다(통째 칸 없음, 3 단계 초과는 예전대로). (d) 경로 끝의 배열(`accountAssets[redeemer]`, `s.members._inner._values`)도 원소·길이 입력을 받는다(경로 index 가 진입 시점에 정해질 때). 예전엔 채울 수 없는 컨테이너 칸(`roles[_role]`·`roles[_role].bearer`)이 생겨 케이스가 partial 이 됐고(d1-c.5 partial 968 중 155 가 컨테이너 칸 때문뿐), 지역 포인터 접근은 번역되지 않았다(초기화식 struct 펼치기가 가렸다). 생성기의 미입력 사유도 정확히(경로 배열·지역 index·호출 index 를 "mapping 전체" 로 적지 않는다). — 2026-12-04 사용자 승인, `engine_api._derive_debug_slots`(`scan_location`·`location_args`·`pointer_bindings`·`emit_path`)·`EngineSession.structure`(arrayElements)·`make_cases.Builder.assign`, 회귀 `test_slot_containers`
31. **함수 시그니처(오버로드 등록 키)는 정확한 선언 타입이다** — 배열은 원소 타입까지(`uint256[]`·`uint256[3]`), mapping 은 키·값(`mapping(address=>S)`), 컨트랙트·인터페이스 타입은 그 이름(`IERC20`). 등록 키 조회(`get_function_cfg`)는 글자가 달라도 표준 형태가 같으면 그 함수(헤더 글자 `uint[] memory` ↔ 등록 `uint256[]`). 예전엔 `array`·`mapping`·`address` 로 거칠어 `f(uint256[])`·`f(address[])` 가 같은 키로 겹쳐 하나가 조용히 사라질 수 있었고(데이터셋 948 컨트랙트에서는 0 건), 하네스 표기와 맞지 않아 타깃 지정이 인자 개수로 대신 골랐다. 결과: 오버로드 판정에서 컨트랙트 타입은 서로 다른 타입이다(상속 관계의 암시적 변환 `Derived → Base` 는 아직 판정하지 않는다 — 후보가 개수로 하나면 영향 없음). 의존성 pkl 재빌드 필요. — 2026-12-04 사용자 승인, `Utils/TypeKey.type_str`·`same_signature`·`StaticCFGFactory.param_type_str`·`Utils/CFG.get_function_cfg`
32. **루프 머리·출구는 감싸는 블록의 루프 본문 표시를 물려받는다** — while·for·do-while 의 join·조건·출구(for 의 init·incr)가 if·try 처럼 `cur_block.is_loop_body` 를 받는다. 출구 뒤 문장도 그 표시를 물려받고, 바깥 루프 안 do-while 의 B′ 도 바깥 본문이다. 예전엔 바깥 루프 본문 안의 안쪽 루프 머리·출구만 표시가 빠져 착지 노드가 됐고(breakpoint 는 걸리지만 Continue 로 도달 불가), 출구 → 합류 → 본문 안 다음 조건(후속 2개)으로 land closure 가 새 S3 위반(F0 d1-c.6: Comptroller·ComptrollerG7 `claimComp`, Rewards `claimAMPT`). 표시는 탐색에만 쓰인다(해석 결과 불변). — 2026-12-04 사용자 승인, KNOWN_ISSUES I26, `DynamicCFGBuilder.build_while_statement`·`build_for_statement`·`build_do_statement`·`peel_do_while`, 회귀 `test_nav_symmetry`("loop in if in loop" 외 2)
33. **블록을 닫는 노드가 조건 헤더와 같은 위치면 착지하지 않는다**(한 줄 한 착지) — merge·loop_exit 노드가 조건 노드와 같은 (파일, 줄, modifier 호출 순번)에 있으면(`} catch {}`, `} else if (c) {}`, `if (c) {}`, `while (c) {}`) 통과시킨다. 그 줄의 착지는 조건이고, 블록이 닫힌 뒤 상태는 다음 착지 노드의 IN 이다(K1 for init/incr, D2-28 do-while 출구와 같은 이유). 예전엔 한 줄에 착지 노드 둘(S2, F0 d1-c.6 IncentiveController `updateOracle`). 탐색 규칙이라 엔진은 그대로다. — 2026-12-04 사용자 승인, KNOWN_ISSUES I8, `frontend/src/debug/navGraph.isLandable`(`locKey`)·`temp/test_nav_symmetry.NG`, 회귀 `test_nav_symmetry`(한 줄 빈 블록 4)
34. **do-while 본문의 증분 편집 = B′ 떼기 → 수술 → B′ 다시 만들기** — B′(루프 앞 사본, 28)는 본문 B 만으로 정해지므로 `update` 는 대상 함수의 B′ 를 바깥 do-while 부터 떼고(루프 밖 선행 → do_join 복원, `} while` 을 읽기 전 while 모양), 기존 수술을 B 에 적용한 뒤(줄 정보에 등록된 것은 B 뿐), 안쪽부터 같은 복제 코드로 다시 만든다 — 결과가 새 분석과 같다는 것이 구성상 보장되고 함수 전체를 다시 분석하지 않는다. 두 사본을 함께 수술하는 방식은 버렸다(모든 수술 규칙이 "한 줄 = 노드 한 벌" 전제, B′ 의 break·continue 배선이 다르다, 중첩 시 사본이 겹으로 는다). 이번 편집이 새로 만든 do-while 은 자기 `} while` 레코드에서 만든다. 꼬리 `} while (c);` 의 조건만 바뀐 수정은 while 처럼 in-place(예전엔 delete+add 로 가 do_end 를 지웠다). `do {` 줄 삭제는 기존대로 `IncrementalSurgeryError`. 예전엔 B′ 에 옛 문장이 남아 본문 편집이 조용히 틀렸다(수정 증분 t=[1,7] / 새 분석 [7,7]). — 2026-12-04 사용자 승인, KNOWN_ISSUES I27, `DynamicCFGBuilder.peel_do_while`·`unpeel_do_while`·`peeled_do_bodies`, `engine_api.EngineSession.update`·`_is_condition_header`, `ContractAnalyzer.process_do_while_statement`(modify), 회귀 `test_do_while_incremental`(증분 ≡ 새 분석 13 경우)
35. **`**`·삼항 `?:`·대입(`=`, `op=`)은 오른쪽 결합이다** — 문법에 `<assoc=right>`(solc 0.8.0·0.8.38 forge 실측: `2**3**2` = 512, `a==0 ? 1 : b==1 ? 5 : 7` 은 1/7/5, `a = b = 9` → 둘 다 9; 데이터셋은 0.8 전용이라 0.8 미만의 왼쪽 결합 `**` 는 해당 없음). 예전엔 표시가 없어 셋 다 왼쪽 결합으로 파싱됐다: 연쇄 대입 `(a = b) = 9` 는 **예외 없이 무시**됐고(Aave StableDebtToken `mint`·`burn`·ReserveLogic 의 `x = y = e` — F0 에서 ok 로 집계), 중첩 삼항은 첫 조건이 참일 때만 실패했다(Counters `decrement`). 함께: 대입문의 왼쪽 식 자체가 저장 위치가 아니면 건너뛰지 않고 오류(조건 정제 assume 은 예외 — 좁히기라 건너뜀). visitor·Evaluation 은 파스 트리를 그대로 따르므로 바꿀 것이 없고, 식 안 대입은 SideEffects 가 꺼낸다(IndexDeps·슬롯 도출도 같은 정리를 쓴다). — 2026-12-04 사용자 승인, KNOWN_ISSUES I28, `Parser/Solidity.g4`(재생성 4.13.2)·`Update._update_left_var`, 회귀 `test_assoc`
36. **의존성 빌드는 만든 엔진 코드의 지문을 갖고, 지문이 다르면 쓰지 않는다** — manifest 에 엔진 지문(`Parser`·`Analyzer`·`Interpreter`·`Domain`·`Utils`·`Dependencies` 의 `.py` 해시)을 적고, `current_build` 가 지금 지문과 다르면 `StaleBuild`(옛 빌드를 조용히 쓰지 않는다 — 다시 빌드). 단위 pkl 은 파서·분석기가 만든 CFG·식 객체를 그대로 굽기 때문에 같은 소스라도 엔진이 바뀌면 내용이 다르다. 예전엔 소스 sha 만 확인해 D2-35 뒤에도 의존성 ReserveLogic 의 `a = b = e` 가 `(a = b) = e` 로 남았다(D2-31 때도 재빌드가 필요했다). 소스만 읽는 solc 게이트는 검사하지 않는다(`check_engine=False`). 엔진 서버는 빌드 실패 시 다시 빌드하므로 옛 빌드를 자동으로 새로 만든다. 재빌드 점검(2026-12-04): 415 타깃·2,387 단위 전부 Complete, 오류·미해소·충돌 0, 함수 CFG 19,878 에 왼쪽 결합 흔적 0, 415 타깃 로드 0 실패. — 2026-12-04 사용자 승인, `Dependencies/registry.engine_fingerprint`·`current_build`·`StaleBuild`, `solc_gate.Project.load`, 회귀 `test_expr_fixes` A
37. **구현 없는 함수의 호출 = 미구현 요약**(모든 호출 형태) — abstract 계약의 미구현 virtual 은 구현을 하위 계약이 정하므로 어떤 구현이든 될 수 있다: 인자는 평가하고, view/pure 가 아니면 변경 가능한 상태변수 전체 ⊤(constant·immutable 유지), 복합 타입 인자 ⊤, 반환값 = 선언 반환 타입의 ⊤. 반환값 ⊤ 는 CG3 와 같지만 구현이 **같은 storage** 에서 돌기 때문에 CG3 의 "내 storage 불변" 전제는 쓰지 않는다. 이름 호출(`getCash()`)은 2026-11-20 부터 이 요약이었고(이 결정 목록에 없었다), 2026-12-04 `this.f()` 에도 적용 — 예전엔 같은 함수를 `this.getCash()` 로 부르면 예외였다(Lender `redeemInternal`). 하위 계약 구현을 골라 쓰는 것은 다른 하위 계약이 있을 수 있어 건전하지 않고, 반환값을 입력(IReturn)으로 받는 것은 IReturn = 인터페이스 호출만(2026-10-23, F49 폐기)과 어긋나 택하지 않았다. 데이터셋은 abstract 계약 함수를 포함한다(299, DSEL). — 2026-11-20·2026-12-04 사용자 승인, `Evaluation._unimplemented_call_summary`·`_dispatch(allow_abstract)`·`evaluate_this_function_call_context`, 회귀 `test_expr_fixes` B
38. **Solidity 코드의 정확히 40 자리 16진 리터럴 = address 리터럴** — Solidity 는 40 자리 hex 가 checksum 을 통과하면 address, 아니면 컴파일 오류이므로 solc 게이트를 지난 코드의 40 자리 hex 는 전부 주소다. Yul 리터럴은 따로 파싱되어 정수 그대로다(`0xff..ff` 마스크). 예전엔 "맨몸 40-hex 는 비트마스크" 라며 정수로 두어 주소 변수에 정수 구간이 들어갔고(예외 없음), 기본값 주소와 합류할 때만 merge 오류였다(Harvester). 그 마스크는 데이터셋에서 전부 Yul 안이었다. pkl 의 40 자리 리터럴 120 중 119 가 address, 1 이 Yul. — 2026-12-04 사용자 승인, `EnhancedSolidityVisitor.visitLiteralExp`, 회귀 `test_expr_fixes` C
39. **문장 처리의 반환값이 노드 OUT 이다**(두 해석 경로 공통) — 루프 밖 worklist 경로(일반 문장·for 증감·try)도 fixpoint 경로(`transfer_function`)처럼 `update_statement_with_variables` 의 반환값을 노드 환경으로 쓴다. 예전엔 문장이 환경을 제자리에서 바꾼다고 가정해, 새 환경을 돌려주는 조건부 부수효과(`x = c ? (b = 3) : 4`, `ok = p && (q = f())`)의 결과가 후속·노드 상태에서 사라졌다(예외 없음, 조건 노드 `require`·`if` 와 루프 안은 정상이었다 — DSMath `mul` 은 영향 없음). 데이터셋 해당 문장 ProxyFactory 1. — 2026-12-04 사용자 승인, KNOWN_ISSUES I29, `Engine._run_worklist`(문장 노드 3 곳), 회귀 `test_expr_fixes` D
40. **대입의 오른쪽 안에서 같은 자리를 읽는 것은 그 쓰기보다 먼저다**(식 안 부수효과 겹침 검사에서 제외) — 오른쪽을 다 평가한 뒤 저장하므로 평가 순서와 무관하다(`x = x + 1` 과 같다). 순서가 정해지지 않은 것 — 같은 식의 다른 곳에서 읽기(`b = (x = 3) + x`), 두 번 쓰기 — 는 계속 `SideEffectUnsupported`. 예전엔 Aave `uint256 unbacked = reserve.unbacked = reserve.unbacked + x;` 를 거부했다(Pool·BridgeLogic `mintUnbacked`). — 2026-12-04 사용자 승인, `SideEffects._Purifier.expr`, 회귀 `test_expr_fixes` E
41. **memory 읽기 별칭도 경로 안의 포인터를 푼다** — `memory_pointer`(지역 memory 변수를 기존 객체 안의 위치에 묶기)가 쓰기 경로(`Update.update_left_var`, `Engine._store_memory_pointer`)와 같은 `Storage.expand_pointers` 를 거친다(13(a): 복합 멤버는 다른 heap 객체를 가리키는 포인터). 포인터가 여러 객체를 가리키면 후보 모음(RefChoice)의 후보가 모두 heap 뿌리일 때 별칭이다(아니면 복사로 끊겨 조용히 틀린다). 예전엔 여기만 빠져 `p.offer[i]`(`offer` = 포인터)의 위치 고정이 "`…offer` 는 mapping·배열이 아니다" 로 실패했다(Seaport `_applyCriteriaResolvers` — 고친 뒤 Yul enum 대입에서 멈춘다, Yul 은 범위 밖). 최소 재현은 만들지 못했다(작은 예제 15 개 — 필드·지역·⊤ 인덱스, 입력 유무, F0 기본 입력 — 모두 수정 전에도 통과). 회귀는 실제 함수로: `test_dataset_regressions`(Seaport `_applyCriteriaResolvers` 의 실패 이유가 포인터 오류가 아니라 Yul 이어야 함 — 수정 전 코드로는 실패 확인). — 2026-12-04 사용자 승인, KNOWN_ISSUES I30-4, `Evaluation.memory_pointer`
42. **해석은 결정적이어야 한다 — 숨은 index 변수 이름은 묶는 자리(원래 식)로, 루프 노드는 발견 순서로** — (a) `freeze_ref` 의 숨은 index 이름 `<참조>␞<자리>.k<n>` 의 `<자리>` 는 CFG 문장에 붙어 해석 내내 같은 **원래 식 객체**(`site_expr`, 없으면 init_expr)다. `memory_pointer` 는 계산에 참조를 펼친 사본을 쓰고 이름에는 원래 식을 넘긴다. 예전엔 사본(호출마다 새 객체)의 주소로 지어 루프에서 반복마다 새 숨은 변수가 생겼고(값은 맞지만 `{A=[0,0]}`, `{A,B=[0,1]}`, … 로 환경이 계속 커짐) fixpoint 가 해제된 주소가 우연히 재사용될 때만 멈춰 같은 입력에서 1.6 s ~ 끝나지 않음(transfer 207~621+). (b) 주소를 24 비트로 자르지 않는다 — 서로 다른 자리의 이름이 겹치면 `dict.update` 로 숨은 index 가 덮어써질 수 있다(외부 검토 지적). (c) `traverse_loop_nodes` 는 발견 순서 집합을 돌려준다 — `set`(노드 주소 해시) 순회 순서가 widening·narrowing(N_MAX 30 으로 끊김) 작업 순서를 바꿔 작업량이 갈렸다. 결과: 같은 예제 transfer 41 고정, 0.1–0.3 s. 참조 의미론 검증(2026-12-05, forge 6 경우 — `test_ref_semantics`): 전부 건전(forge 값 ∈ 엔진 구간), 3 정확(같은 함수 두 번 호출이 돌려준 참조, 별칭 대조군, 묶은 뒤 인덱스 변경), 3 넓음(`saved = r` 재바인딩·루프 뒤 불확실한 참조를 통한 쓰기·복사해 둔 참조로 쓰기 — 루프 머리가 모든 반복의 i 를 합치는 비관계형 손실이지 틀린 값이 아니다; 불확실한 쓰기는 weak 로 됨). 남은 것(다음 단계): 주소로 짓는 다른 이름(heap 객체 `heap_name`, 호출 인자 객체 `arg:…@id`, shadow `@id(stmt)`, `symbolic_index_`·`new_`·`temp_`)을 **프로그램 위치 기반 이름**으로 정리, narrowing 종료 시 post-fixpoint 검사, `.k<n>` 번호의 의미 안정성. 외부 LLM 검토(2026-12-05)는 A+B 채택에 동의, 위치 기반 이름을 최종안으로 권고. — 2026-12-05 사용자 승인, KNOWN_ISSUES I31, `Storage.freeze_ref(site_expr)`·`Evaluation.memory_pointer`·`Engine.traverse_loop_nodes`·`_OrderedNodes`, 회귀 `test_determinism`(사례 3 × 해시 시드 4 × 2 회, 별도 프로세스)
---

## E. 범위 밖으로 확정한 것

1. **mapping 기본값 `m[*] = v`** — 이번 논문에서는 구현하지 않는다(future work). 이번 판의 입력 언어는 칸 지정 + 키·원소 추가 + 규칙 A·B 다. — INPUT §3.3·§10 P2-1(2026-12-02 사용자 결정)
2. **`m[*]` 를 실험 기본 정책으로 쓰는 것과 그 기능 평가용 소규모 실험** — 둘 다 하지 않는다. — INPUT §6·§9-2
3. **해석 기반 키 제안**(`INPUT_COMPLETION_DESIGN.md`) — 범위 밖(future work). — INPUT §10 P2-2(사용자 결정)
4. **동적 bytes·string 입력** — 입력 형식이 없어 `unfilled` 로 둔다(baseline 은 빈 값). — SCHEMA §4-3
5. **칸 선택을 range 로 탐색하는 입력**(`pid ∈ [0,3]`)과 **조건부 선택자 입력**(`x=[3,4]`, `m[x]=5`) — 규칙 A 로 의도적으로 포기한다. 인덱스 변수의 산술도 range 로 볼 수 없다. — INPUT §3.1 "대가"·§5
6. **동적 배열의 `arr[*]` 기본값** — 두지 않는다. — INPUT §3.2
7. **multi transaction·contract invariant·reachable-state 실험, 재진입** — 위협 요소로만 적는다. — RM §0.A-7·§0.3-4
8. **W3a 비교군** — 제외. — RM §0.A-1
9. **free function(CG4)** — 구현하지 않는다(데이터셋에 0 개). — RM §0.A-6·§0.1-11
10. **holdout 집합, 컴파일 보완 규칙(버전 내리기·optimizer 켜기)** — 두지 않는다. — RM §0.A-3, DSEL §1-4
11. **실패(revert) 경로의 환경 보존과 착지**(D5), **루프 본문 안 탐색·Step Into**(D8), **Previous Breakpoint**(D4), **`phase` 좌표**(D3). — SA §5
12. **다른 컨트랙트 인스턴스의 storage 모델**(본문 있는 컨트랙트 타입 외부 호출의 입력화) — future work. — SLOTS §4 "제외하는 것"
13. **intent 모델·검증 의미론·3값 판정·표현 가능성 평가·탐지기 비교의 재주장.** — PCL, IP §1·§3
14. **인라인 어셈블리(Yul)의 메모리·storage 연산(`mload`·`mstore`·`sload`·`.slot`/`.offset` 등), 제어 흐름(`if`·`for`·`switch`), 함수 타입·enum 변수에 대한 대입** — 명시적 미지원(해석하면 예외로 멈춘다, 조용히 건너뛰지 않는다). Yul 은 산술·비트·비교만 해석한다. F0 d1-c.6 재측정의 evaluate 실패 296 중 Yul 288 + Seaport 2(함수 타입·enum 대입). — 2026-12-04 사용자 확인, KNOWN_ISSUES I30-5

---

## F. 확인 필요 (충돌·모호)

1. **동적 배열 미입력의 의미가 문서마다 다르다.** RM 구현결정 4("기본 0", 2026-11-24~), SLOTS §2-3·§11 표("입력 안 하면 빈 배열"), EVO §3.1-2·§3.2-3(2026-11-30, "기본 빈 배열")은 옛 규칙이다. INPUT §3.2·§14 와 SLOTS §6.2(2026-12-01)는 "미설정 = 길이 ⊤ / 빈 배열 명시 = 0" 이다. 이 문서는 뒤의 규칙을 따랐다(A-30). RM 구현결정 4·SLOTS §2-3·§11·EVO 의 갱신이 필요하다.
2. **mapping 두 방식 + 섞기 금지는 폐지되었는데 여러 문서에 남아 있다.** RM 구현결정 3, SLOTS §10.2·§10.3·§10.4-3·§11 표, EVO §3.1-2, SCHEMA §3("한 mapping 에는 한 방식 … 값 방식 키로 바꾼다", DEBUG_SLOTS §6.1 인용)·SCHEMA §4-5("변수 방식이 안 되는 슬롯은 `unfilled`")에 있다. SLOTS §6 머리말(2026-12-01)과 INPUT §3.4 끝은 "폐지, 섞어도 된다" 다. 확인 결과(2026-12-02): 엔진은 섞기를 허용하고, 생성기는 결정성을 위해 섞인 mapping 의 변수 형태 키를 값 형태로 바꾸는 동작을 유지한다(둘 다 유효한 입력) — SCHEMA §3 문장을 그렇게 고쳤다. RM 구현결정 3·SLOTS §10·§11·EVO 의 옛 서술 정정은 남아 있다.
3. **입력을 놓는 순서.** SLOTS §2-4 는 "경로가 얕은 것부터(`[` 개수 순)" 이고, INPUT §3.4 는 "키 사이 의존 그래프 순서, 해결과 적용 분리" 다. 뒤의 것을 따랐다.
4. **"자동 슬롯 추천은 하지 않는다"(RM 구현결정 5)와 INPUT §3.5 "제안(suggestions)"** — INPUT §10 P1-4 의 "정적 제안 목록" 과 P2-3(화면) 의 확정 여부가 문서에 명시되어 있지 않다. 제안 기능을 논문에 쓸지 확인이 필요하다(INPUT §8 은 "엔진이 후보를 제안하고 판정한다" 로 서술).
5. ~~주소 별칭 id 가 SCHEMA 안에서 어긋난다~~ — 2026-12-02 SCHEMA §4-2·INPUT §9-10 정정(id = hex 정수값). INPUT §3.4·§14 의 "1000 + N" 은 옛 상태를 설명하는 경위 서술이다.
6. **예약 값 주소 리터럴을 Unsupported 로 표시하는 규칙**(INPUT §3.4 "고칠 것", §14) — 결정인지 구현되었는지 확인되지 않아 A 에 넣지 않았다.
7. ~~SCHEMA §4·§5 의 "코드 분석은 다음 판"~~ — 2026-12-02 정정(d1-b 에서 구현).
8. **폭 w 의 범위가 확정인지.** SCHEMA §1-4 는 "w ∈ {0,…,5}" 로 적었지만, RM §0.B-1·§0.3-3 은 w 상한(5 또는 10)·표본 수·전수 상한을 미결(⚑)로 둔다. B-5 에는 "같은 폭" 만 넣었다.
9. ~~인덱스 변수 폭 0 의 승인 상태~~ — 2026-12-02 INPUT §9-8 정정(승인 2026-12-01, 생성기 d1-c.1 반영).
10. **RQ 구성·디자인 섹션 구성·성공의 정의**(RM §0.B-7·§0.B-8·§0.B-9, 2026-12-01)는 "사용자 동의 — 확정은 논문 세션" 이라 C·D 에 넣지 않았다. 다만 §0.B-9 안의 "footprint 규칙"(A-7)과 "SolQDebug 인용 범위"(D-14)는 "사용자 확인" 이라 넣었다. RQ3 가정 목록, "개발자 시간 절약은 주장하지 않는다", "형식 증명 계획 없음", "RQ 에서 빼는 것(update 시간 등)" 도 같은 묶음이라 넣지 않았다.
11. **operation 적합성 테스트.** RM §0.A-13 은 "결정된 것" 목록에 있지만 문구가 "아마 하지 않는다" 이고, §0.3-5 의 사용자 의견도 "아마" 다. 확정 여부를 확인해야 한다.
12. **컴파일 실패 5 개의 이름이 다르다.** RM §0.A-3 은 "token_audit, Compound cToken, eden governance, Keep3r 2" 이고, DSEL §4.1-3 은 "Compound `DAIInterestRateModelV3.sol`, eden `Vault.sol`" 이다. 같은 파일을 다르게 부른 것인지 확인해야 한다(논문에는 DSEL 이 정본, PCL "데이터 출처").
13. **Apply 후 커서 위치.** SA §2 O13 과 §3.2 D9 는 "breakpoint 가 있으면 entry 에서 Continue, 없으면 EXIT" 이고, SA §5 D10(2026-10-29)은 "타깃 첫 착지 노드로 리셋(예전엔 Continue 재사용)" 이다. 뒤의 것을 따랐다(D-12). SA §6 은 Apply 후 재배치의 브라우저 실측이 아직이라고 적는다.
14. **탐색 기반 정의에는 "결정" 표기가 없다.** NG(back edge·루프 헤더 본문 간선·비착지 노드 제거 + land-closure, DAG), `Feas(n)`(변수 하나라도 ⊥ 이면 dead, `error_exit` 은 항상 dead, 빈 환경은 feasible — 엔진 불변식), `Landable`, (focus, frontier) 커서, 설정 `C = (stack, bps, F+, F-, folded)`·`Frame = (cfgKey, node, fileKey, calleeIdx)`, breakpoint 키 (파일, 줄), 표시 상태 IN(EXIT 만 OUT)은 SA §0–§2 에 구현 대조로 적혀 있을 뿐 결정으로 표시되어 있지 않다. 그래서 D 에 넣지 않았다(표시 상태 IN 은 D3 안에서 확정). L2 의 올바른 서술("land-closure 가 통과하는 비착지 노드는 out-degree ≤ 1", `WellFormedSnapshot(A)`, SA §6)도 같다. 본문 서술의 기반으로 쓰려면 확정 표기가 필요하다.
15. **기여 목록이 정해지지 않았다.** IP §1 의 C1–C5 는 2026-10-26 "후보" 다. C1(입력 모델의 전환)을 기여로 내세우는 것은 EVO §1-2(2026-11-30 저자 결정 "slot 은 새 개념이 아니다")·INPUT §8("새 기여로 크게 주장하지 않는다")과 긴장 관계에 있다. 최종 기여 목록을 확인해야 한다.
16. **약어 D1 이 세 가지 뜻으로 쓰인다.** RM D 절의 D1 = 입력 생성기, RM §0.A-12 의 분모 D1 = IQDebug 관찰, SA §3.2 의 D1 = 표시 상태 IN 이다. 원고에서 혼동하지 않도록 이름을 나눠야 한다.
17. **`new C()` 인스턴스 호출 하강**은 RM §0.A-6 에 "데이터셋 확정 뒤 구현 대상" 으로만 적혀 있어, 이번 실험 범위 안인지 밖인지 불분명하다.

18. ~~동적 bytes 원소 변경의 처리가 둘로 갈렸다~~ — 2026-12-03 사용자 결정: push/pop 도 원소 쓰기와 같은 규칙(D2-15).

---

읽은 문서: INPUT(전체), SCHEMA(전체), RM(§0–§G, §0.1–§0.3, 이전 결정 절은 대체된 것으로 제외), SLOTS(전체), DSEL(전체), SA(전체), IP(전체), PCL(시스템 첨부), EVO(§1–§3.5), SL(결정 관련 줄만 검색). `evaluation/reviews/round9_operations.md` 는 읽지 않았다(SA §5 가 그 결론을 요약한다고 명시).
