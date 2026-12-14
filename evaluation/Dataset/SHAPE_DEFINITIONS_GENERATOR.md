# 생성기 관련 코드 모양 — 판정 정의 (정적 전수 조사용, 2026-12-12)

구현 세션이 쓰고 검증 세션을 거쳐 baseline 에 전한다(DECISIONS 27-45, 정적 조사 담당은 baseline — 사용자 결정 2026-12-12).
baseline 은 생성기 Walk 와 **독립된** AST 경로로 센다. 아래 "생성기 대응" 은 대조용이다. 같은 결과를 내려고 그 코드를 가져다 쓰지 않는다.

공통 사항은 다음과 같다.
- **AST**: solc compact JSON(`--ast-compact-json`)이다. "폐포" 는 타깃 함수에서 내부·라이브러리·using-for 호출로 닿는 함수(와 modifier) 본문이다.
  - 라이브러리 함수는 visibility 와 무관하게(public·external 포함) 본문을 따라간다. 가상 함수는 타깃 선형화에서 가장 파생된 구현으로, `super.f()` 는 현재 컨트랙트 다음 기반부터 푼다. `this.f()`·인터페이스 호출은 따라가지 않는다. 생성기 대응: `ast_conds._callee`(165–199, 라이브러리 갈래 175–177·188–192 에 visibility 검사 없음)·`_most_derived`(152)·`_descend`(453). (2026-12-13 명시, LOG_impl I-92)
- **깊이**: 생성기는 비교·읽기를 깊이 3, 외부 호출 기록을 깊이 6 까지 따라간다(`ast_conds.MAX_DEPTH`·`EXT_DEPTH`). baseline 은 깊이 제한을 따로 정하고, 결과 파일에 깊이별 수를 남기면 대조하기 쉽다.
- **"결과를 쓴다"**: 호출 노드의 부모가 `ExpressionStatement` 가 아니라는 뜻이다. 즉 `x = f()`, `require(f())`, `if (f())`, 인자 안 등이다.
- **"검사"**: `require`·`assert` 호출의 첫 인자, 그리고 몸통이 revert(문·`revert()` 호출)나 return 인 `if` 의 조건이다. 진리 쪽은 다음과 같다.
  - require·assert: 참이어야 통과한다.
  - if-revert: 거짓이어야 통과한다.
  - if-return: 거짓이어야 계속한다.
  - 그 밖의 if: 참 쪽을 본다.
  - 조건은 `&&`·`||`·`!` 로 원자까지 나눈다(`base_point.atoms`).
- 코드 위치는 2026-12-12 기준 줄 번호다.

---

## M1. 내부 호출을 거치는 가드 — 직선 / 갈래 getter (27-11·27-44)

**판정**: 검사 원자 자체나 비교의 한쪽이 내부·라이브러리 함수 호출이다. 예: `require(!paused())`, `require(amt > proposalThreshold())`, `require(ownerOf(id) == msg.sender)`.

callee 가 **직선**이면 "직선 getter 가드" 다. 직선의 조건은 모두 만족해야 한다.
- modifier 가 없다.
- 본문 문장이 `require`/`assert` 식 문장, 지역 변수 선언, 그리고 마지막 `return 식;` 하나뿐이다.

그 밖에는 "갈래 getter 가드" 다. if·반복·여러 return·다른 내부 호출 문장 등이 있는 경우다.

**생성기 대응**
- `ast_conds._straight_getter`(19)와 `_descend`(453)가 `_call_straight` 를 기록한다.
- `base_point._expand`(271)와 `_flat`(288)이 반환식으로 바꾼다. 반환식이 지역 변수(`return owner`)면 그 초기화식(`_val_alias`)을 쓴다. 깊이는 4 다.

**경계 사례**
- 반환식이 다시 직선 getter 를 부르면 이어서 펼친다(깊이 4 까지).
- `virtual` 함수는 타깃 선형화에서 가장 파생된 구현으로 푼다(`_most_derived`, 공통 사항). (2026-12-13 정정: 예전 문구 "solc `referencedDeclaration` 기준이라 재정의된 함수를 고르지 않을 수 있다" 는 코드와 달랐다, LOG_impl I-92)
- 외부 호출(인터페이스·컨트랙트 핸들)은 M1 이 아니다. 결과를 쓰는 비-view 이면 M6 이다. `this.f()` 는 M1 도 M6 도 아니다 — 생성기는 본문을 따라가지도 외부 호출로 기록하지도 않는다(`_callee`·`_note_external` 589). (2026-12-13 정정: 예전 문구는 `this.f()` 를 M6 으로 적었다, LOG_impl I-92)
- modifier 안의 가드(`onlyOwner` 의 require)는 검사에 포함되지만, modifier 자체를 펼치는 것은 아니다.
- 갈래 getter 예: GovernorAlpha.queue 의 `state()`.

## M2. memory 복사를 거친 키 (27-40 (마))

**판정**: storage mapping·배열 접근의 index 식이 다음 꼴이다.
- 지역 memory 변수의 멤버(또는 그 변수)다.
- 그 지역 변수의 초기화식이 storage 읽기(`L memory l = lk2[id]`)다. 또는 초기화식이 struct 생성식이고, 접근하는 멤버 자리의 인자가 storage 읽기다(`V memory v = V(0, epoch)` 뒤 `pts[v.e]` = `pts[epoch]`, VotingEscrow `CheckPointVars(…, epoch, …)` 꼴). (2026-12-13 넓힘 — 생성기 `_render_alias` 의 structConstructorCall 갈래와 맞춤, VERIFY_B-2026-12-13-138 §2-3, LOG_impl I-101)

예: `sc[l.e]`. 초기화식이 타깃 진입 이름(파라미터·상태변수·msg.*)으로만 이루어지면 "풀 수 있음", 아니면 "풀 수 없음" 이다.

**생성기 대응**
- `ast_conds._note_index`(282)가 `_render_alias`(434)로 `key_resolved` 를 기록한다. 필드 별칭을 끊는 곳은 `_invalidate_local`(405)이다.
- `make_cases.Builder._resolved_key`(596)와 mapping·requiresIndex 갈래가 쓴다.

**경계 사례**
- 그 지역 변수의 뿌리(또는 초기화식이 읽는 뿌리)를 접근 **전에** 이 함수에서 쓰면, 진입 값 키가 아니라서 풀지 않는다.
- struct 통째 복사 뒤 필드 접근(`Payment memory p = tokenPayments[id]; … receivers[p.receiver]`)도 같은 꼴이다.
- 반복 index 를 거치면(`l = arr[i]`) 풀 수 없다.
- 지역 memory **배열의 원소**를 키로 쓰는 꼴(`uint256[] memory a = paymentIds[r]; … tokenPayments[a[i]]`, Payments)은 정의 밖이다. 생성기 `_render_alias` 의 Identifier 갈래는 값 별칭을 따라가지 않는다.
- 그 멤버를 `=` 가 아닌 방법(`+=`·`-=`·`++`·`--`·delete, 또는 `l.m.x = …`·`l.m[i] = …` 같은 더 깊은 경로 쓰기)으로 바꾼 **뒤**의 접근은 풀지 않는다(2026-12-13, LOG_impl I-101). `l.m = x` 는 그 뒤의 `l.m` 을 x 로 푼다(예전 그대로). l 을 통째로 다시 대입하거나 delete 하면 옛 필드 별칭을 버린다.
  - 한계 ①: `key_resolved` 는 원문 키 하나에 묶인다. 같은 원문(`pts[v.a]`)이 쓰기 전·후에 모두 있으면 쓰기 전 풀이만 남는다.
  - 한계 ②: 같은 memory 객체를 가리키는 다른 지역(`L memory l2 = l;`)을 통한 쓰기는 l 의 별칭을 끊지 않는다.

## M3. msg.sender 대 상수 / immutable 주소 (27-43 (가))

**판정**: 검사 원자가 `==`·`!=` 비교이고, 한쪽은 `msg.sender`(또는 직선 getter `_msgSender()`), 다른 쪽은 다음 중 하나다.
- **상수**: `constant` 상태변수다. AST `value` 초기식이 주소 리터럴이나 정수 상수 식이다.
- **immutable**: `mutability == "immutable"` 이다. 값이 생성자에서 정해지므로 AST 로 모른다.
- **그 밖**: 일반 상태변수, 파라미터 등이다.

"같음을 요구" 는 다음 두 경우다.
- 검사 통과 쪽에서 `==` 가 참인 경우.
- `!=` 가 거짓인 경우(if-revert 의 `msg.sender != owner`).

**생성기 대응**
- `base_point.plan` 224행: 상수면 sender 를 그 주소로 정한다.
- immutable·일반 상태변수는 `_addr_pair` 가 그 칸을 sender 와 같게 둔다(칸이 있을 때).

**경계 사례**
- 서로 다른 상수 둘을 모두 요구하면 충족할 수 없다(`conflicts`).
- `tx.origin` 비교는 M3 가 아니다(context 고정).
- modifier 안의 비교도 센다.
- `hasRole(ROLE, msg.sender)` 처럼 mapping 을 거치면 M3 가 아니다. 칸끼리의 같음이다.

## M4. 배열 길이 대 상수 (27-43 (나))

**판정**: 검사 원자가 비교(`== != < <= > >=`)이고, 한쪽은 **동적 배열** `X.length`, 다른 쪽은 정수 상수다. X 는 storage 상태변수, 그 경로, 또는 타깃 파라미터이고, 상수는 리터럴이나 constant 상태변수다.

동적 `bytes`·`string` 의 `.length` 는 따로 센다. 생성기 입력 형식이 없어 M4 대상이 아니다(`dynamic_bytes`).

**생성기 대응**: `base_point.plan` 181행. 통과 쪽 경계 바로 옆 원소 수를 고르고, 상한 8 을 넘으면 `length_capped` 다.

**경계 사례**
- 원하는 길이가 8 을 넘는 경우(`> 10` 등)를 따로 센다.
- 길이를 그 검사 전에 바꾸는 경우(`push`·`pop`)는 `written_before` 로 적용하지 않는다.
- 반복 조건의 `i < arr.length` 는 M4 가 아니다(반복 상한).

## M5. arity 길이 묶음

**판정**: 검사 원자가 `A.length == B.length`(통과 쪽에서 같음 요구)이고, A·B 모두 동적 배열(M4 와 같은 범위)이다. `&&` 로 여러 쌍이 묶인 경우(`a.length == b.length && a.length == c.length`)는 원자마다 센다. 묶음 크기(연결된 배열 수)를 남긴다.

**생성기 대응**: `base_point.plan` 130행. union-find 로 묶고, M4 의 길이를 묶음 전체에 적용한다.

**경계 사례**
- 묶음 안의 배열 하나에만 M4 가 걸리는 경우(propose: `targets.length != 0`)가 대표적이다.
- 묶음 안에 bytes·string 배열(`string[] signatures` 은 배열 칸이고 원소가 string)이 있으면 원소 입력 형식이 없다. 별도 표시한다.

## M6. 결과를 쓰는 비-view 외부 호출 · 저수준 호출 (27-40 (가)(나))

**판정**
- (a) **비-view 외부 호출**
  - 수신자의 정적 타입이 `contract`(인터페이스 포함)이고, 호출된 함수의 `stateMutability` 가 view·pure 가 아니며, 결과를 쓴다.
  - 예: `require(token.transfer(to, v))`, `z = minter.mint(a)`.
  - 수신자가 interface 인지 일반·abstract 컨트랙트인지 나눠 센다.
- (b) **저수준 호출**
  - 수신자 타입이 `address`/`address payable` 이고 멤버가 `call`·`staticcall`·`delegatecall`·`send` 이며, 결과를 쓴다.
  - 예: `(bool ok, ) = to.call{value: 1}("")`.
  - `Address.functionCall` 같은 라이브러리 래퍼 안의 저수준 호출도 폐포에 들어오면 센다.

**생성기 대응**: `ast_conds._note_external`(538, nonview_return)과 `_note_lowlevel`(472, lowlevel_result). 빈칸 사유 문구는 `make_cases` 543행에 있다.

**경계 사례**
- 결과를 버리는 호출(`token.transfer(to, v);`)은 (a) 가 아니다. 반환값을 읽지 않기 때문이다.
- 결과를 쓰는 view 외부 호출은 IReturn 칸이 있으므로 M6 이 아니다. 단 수신자가 interface 일 때만이다(27-14·27-34).
- try/catch 의 `try c.f() returns (…)` 는 결과를 쓰는 것으로 본다.
- `address(x).call` 처럼 캐스트한 수신자도 센다.

## M7. ETH 전송 (27-46 — 케이스 unsupported `eth_transfer`; 옛 27-40 (아)·27-43 (다) 대체)

**판정**: 폐포 안에 다음 중 하나가 있고, 보내는 값이 **상수 0 이 아니다**. 결과 사용 여부와 무관하다.

| sub | 꼴 |
|---|---|
| `transfer` / `send` | address 수신자의 `.transfer(v)`·`.send(v)` |
| `call_value` | `x.call{value: v}(…)`(address 수신자의 `FunctionCallOptions` value) |
| `opt_value` | 고수준 외부 호출의 value 옵션 `IWETH(w).deposit{value: v}()` |
| `yul_call` | Yul `call(g, to, v, …)`·`callcode(g, to, v, …)` 의 세 번째 인자 v |
| `selfdestruct` | `selfdestruct(to)`(Solidity·Yul, 잔고 전송) |
| `new_value` | `new C{value: v}()`·`new C{salt: s, value: v}()`(생성 + 전송, 2026-12-12 덧붙임) |

**상수 0 판정**
- v 가 리터럴 0 이거나 0 인 constant 면 대상이 아니다.
- v 가 callee 파라미터면 호출 지점의 인자로 따라간다(재귀). 이 경로의 인자가 리터럴 0 이면 그 경로는 대상이 아니다. 폐포 안에서 **모든** 경로가 0 일 때만 함수가 대상에서 빠진다. 예: `Address.functionCallWithValue(target, data, 0)` 만 쓰는 함수.
- Yul v 는 Yul 리터럴 0 일 때만 대상이 아니다. Solidity 변수를 참조하면 값을 모르므로 전송으로 본다(보수적).

**생성기 대응**
- `ast_conds._note_lowlevel`(`_zero`·`_eth`)과 `_note_yul`(yul_call·selfdestruct)이 `value_transfers[{kind, text, where}]` 를 기록한다.
- Walk 는 callee 본문을 호출 지점마다 그 치환으로 다시 걷는다. 그래서 "모든 경로가 0" 이 자연히 판정된다.
- `gen_cases` 는 이 목록이 비어 있지 않으면 `unsupported_reason = eth_transfer` 로 둔다. 우선순위는 library_storage_param > yul > eth_transfer > engine_error 다.

**경계 사례**
- `new C{value: v}()`(생성 + 전송)은 2026-12-12 사용자 결정으로 M7 에 넣었다(sub `new_value`, salt 가 함께 있는 꼴 포함). 잔고가 모자라면 생성이 실패해 revert 되는 같은 실패 경로이기 때문이다. 데이터셋 0 건이라 판정은 바뀌지 않는다. baseline 11 번(create)의 집계와 겹쳐 세어도 된다.
- Yul `create(v, …)`·`create2(v, …)` 의 value 는 넣지 않았다(데이터셋 7 건 모두 리터럴 0, LOG_impl I-67).
- `address(this).balance` 를 읽기만 하는 함수는 대상이 아니다(context 잔고 입력).
- payable 로 받기만 하는 함수(msg.value)는 대상이 아니다(M10).
- 외부 호출 기록 깊이 6 을 넘는 callee 안의 전송은 생성기가 놓친다. 정적 조사에서 깊이별로 남겨 주면 대조할 수 있다.

## M8. Yul 전역값 · 입력 밖 값 (27-40 (다)·27-41·27-42)

**판정**: 폐포 안 `InlineAssembly` 의 `YulFunctionCall` 이름으로 나눈다.
- **전역값**(GlobalVar 칸이 생기는 것):
  - `chainid`, `timestamp`, `number`, `origin`, `gasprice`, `coinbase`, `difficulty`, `prevrandao`, `gaslimit`, `basefee`, `callvalue`
  - 생성기가 쓰는 정본은 엔진 `YulEval._ENV_GLOBALS` 표이고, 판정 함수는 `engine_api.yul_builtin_kind`(1520)다.
- **입력 밖 값**(`yul_world_read`): `extcodesize`, `extcodehash`, `balance`, `returndatasize`, `blockhash`, `gas` 다(`ast_conds.YUL_WORLD`, 39행).
- **internal 대상의 calldata 직접 읽기**(`calldata_read`, 27-62, d2-b.14): 대상이 internal·private 일 때만 `calldataload`, `calldatasize`(`ast_conds.CALLDATA_READ`)와 `msg.sig` 를 센다. 같은 실행 맥락만 — `this.f()` 본문은 빼고, external·public 대상은 세지 않는다. `calldatacopy` 는 엔진 명시적 미지원이라 여기 들지 않는다.
- **⊤ 이지만 이어지지 않는 것**: `caller`, `address`, `selfbalance` 다(KNOWN_ISSUES I42).
- **해석 불가 kind**(정적 unsupported): 엔진이 있어야 정확하다. baseline 은 "엔진 필요" 로 둔다.
  - 참고용 AST 근사는 `ast_conds._note_yul`(500)이다.
  - 근사로 세는 것: `if`·`for`·`switch`·Yul 함수 정의·`leave`/`break`/`continue` 는 control, `.slot`/`.offset` 은 대입·읽기 모두 pointer(읽기 `p := s.slot` 도 — 2026-12-12 LOG_impl I-68, `_note_yul` 561; 2026-12-13 문구 정정 I-92), `mstore`·`sload` 등 메모리·저장소 builtin 은 state_op, `return`·`revert`·`stop` 등은 terminate.

**경계 사례**
- 같은 함수에 전역값과 해석 불가 Yul 이 함께 있으면, 해석 불가가 이긴다(unsupported).
- OZ `Address.isContract` 의 `extcodesize` 는 폐포에 자주 들어온다.
- `assembly ("memory-safe")` 표기는 판정과 무관하다.

## M9. 상태 불변식 꼴 (KNOWN_ISSUES I44)

**판정**(근사, AST): 둘 중 하나다.
- (a) 검사 원자가 비교이고 양쪽이 모두 상수가 아니며, 한쪽 이상이 상태변수 칸과 파라미터의 산술식이다. 예: `_balances[to] + value <= _totalSupply`.
  - 칸 대 칸 단독 비교(`a[x] <= b`)도 따로 센다.
- (b) checked 산술(0.8 이상, `unchecked` 블록 밖)의 `-=`·`-` 에서 두 피연산자가 모두 상태변수 칸, 또는 칸과 파라미터다. underflow 가능성으로, 예는 `_totalSupply -= value`, `balances[a] - amt` 다.
  - SafeMath `.sub`(`trySub` 제외)는 판과 무관하게 같은 모양이다. 0.8 이상에서는 checked `-` 와 같은 검사다. (2026-12-13 정정: 예전 문구 "(0.8 미만)" 은 checked `-` 와의 대응 설명이었고 판 제한이 아니었다 — 검증 세션 판단, LOG_impl I-95·I-96. 생성기는 M9 를 다루지 않으며(아래 "생성기 대응: 없음") SafeMath·판으로 가르는 코드가 없다.)

**생성기 대응**: 없음(기준점 규칙 밖, 한계로 기록).

**경계 사례**
- 검사가 먼저 그 관계를 보장하면 underflow 꼴이어도 실패하지 않는다. 예: `require(balances[a] >= amt); balances[a] -= amt;`.
- (b) 는 "같은 관계를 앞에서 검사하는가" 를 함께 남기면 좋다(위험 꼴과 안전 꼴의 구분).

## M10. payable · msg.value 검사

**판정**: 함수의 `stateMutability == "payable"` 이다. 그중 검사 원자에 `msg.value`(또는 Yul `callvalue()`)가 상수나 칸과 비교로 나오는 것을 따로 센다.

**생성기 대응**: `base_point.plan`.
- 비-payable 의 msg.value 비교는 `msg_value_not_payable`(222)이다.
- payable 직접 검사는 기준점이 `context["msg.value"]` 를 정한다.

**경계 사례**
- msg.value 가 칸·파라미터 산술과 비교되는 경우(`msg.value == price * n`)는 M9 꼴이 겹친다.
- 비-payable 함수 안의 msg.value 읽기(항상 0)는 따로 센다.
- payable 이 아닌 타깃에서 payable callee 를 부르는 경우는 해당하지 않는다(msg.value 는 타깃 값).

---

### 엔진이 있어야 정확한 것 (baseline: "엔진 필요" 표시)

- Yul 해석 불가 kind(M8 마지막 항목): 엔진 footprint 의 미지원 표식으로 정한다(`EngineSession.yul_static()`, 4927).
- 옮길 수 없는 키(지역 index·반복 index 를 거친 storage 접근이 전체 칸으로 남는지)와 진입 시점 동등 키로 풀리는지: 엔진 칸 도출이다. M2 의 "풀 수 있음" 판정도 엔진 `entryKey` 가 먼저 풀 수 있다.
- library storage 파라미터 바인딩(F0 기록 `requires_storage_binding` 으로는 셀 수 있음).
