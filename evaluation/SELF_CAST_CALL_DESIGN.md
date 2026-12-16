# 자기 캐스트 호출 `I(address(this)).f()` 설계 메모 (2026-12-16, LOG_impl I-2026-12-14-157)

결정: 사용자 "엔진 고침 (추천)" — 형변환을 벗긴 수신자가 자기 자신(this)이면 `this.f()` 와 같은 방식으로 해석한다(검증 세션 전달, 코어 수정 승인).
진단: LOG_impl I-156 (나), VERIFY_I-2026-12-14-156(검증 재현: `this.pay(5)` = ⊥, `I(address(this)).pay(5)` = 정상).

## 1. 판정 — "자기 캐스트 수신자"

외부 호출 `R.f(...)` 의 수신자 식 R 에서 형변환을 벗긴다. 형변환은 한 인자 `T(x)` 이고, T 는 기본 타입(`address`·`payable`)이나 interface·contract 이름이다(IReturnKey.is_cast 와 같은 판정).
괄호 하나도 벗긴다. 벗기고 남은 식이 식별자 `this` 면 자기 캐스트 수신자다.
- 예: `BEP(address(this))`, `IERC721Ownable(address(this))`, `I(payable(address(this)))`, `C(address(this))`(contract 타입도 같다).
- 아닌 것: 값으로 this 를 담은 변수(`I(self).f()` — `address self = address(this)`), 상태 변수에 저장된 자기 주소. 정적 꼴만 본다.
  이것들은 지금처럼 외부 호출(다른 인스턴스)로 남는다. 자료흐름을 더하지 않는다(27-58 과 같은 경계).
- `address(this).call(...)`·`.balance` 같은 주소 내장 멤버는 interface·contract 함수 호출이 아니라 대상 밖이다.
- (2026-12-16 정정, LOG_impl I-161 — tv8 회귀) I-157 판 코드는 이 줄을 지키지 못했다: 형변환이 하나라도 있으면 참이라 `address(this).staticcall(…)` 도
  자기 캐스트가 되어 this.f() 길에서 "no function of that name" 오류가 났다(tv8 CErc20Delegator.delegateToViewImplementation). 그래서 판정을
  **바깥(첫) 형변환이 interface·contract 타입일 때만** 참으로 고쳤다(`IReturnKey.self_cast_type`, 생성기 `_self_cast` 는 typeString "contract …").
  `address(this)`·`payable(address(this))` 의 주소 내장 멤버와 using-for 라이브러리 함수는 예전 저수준 길이다. 정적 규모: 저수준 호출 11 함수
  (staticcall 9·delegatecall 2), balance 106 함수(호출이 아니라 회귀가 닿지 않았다), using-for 0.

## 2. 엔진(코어) — 해석

1. `Evaluation.evaluate_function_call_context` 에서 멤버 호출의 수신자가 자기 캐스트면 @IReturn 조회(`_ireturn_lookup`)보다 먼저
   `this.f()` 와 같은 길로 보낸다: `evaluate_this_function_call_context(expr, variables, linearize(dispatch root))`.
   - 결과: 대상 인스턴스의 가장 파생된 f 로 들어가 this 프레임(msg.sender = this, msg.value = 0, 인자는 ABI 복사)으로 해석한다(Engine.invoke_callee kind="this").
   - 구현 없는 f 면 this.f() 와 같은 미구현 요약(D2-37).
   - 대상이 f 를 갖지 않으면(인터페이스에만 있는 함수 — fallback 으로 가는 호출) `_dispatch` 가 예외를 낸다. 조용히 ⊤ 로 두지 않는다.
     ~~정적 조사에서 이런 꼴은 없다(자기 캐스트 호출 2 함수 모두 대상에 구현이 있다).~~ **(2026-12-16 정정, LOG_impl I-161) 틀렸다** —
     NFTPermit.permit 의 대상 NFTPermit 은 abstract mixin 이라 ownerOf 를 선언조차 하지 않는다(구현은 하위 컨트랙트). 엔진으로 확인하지 않아 놓쳤고,
     I-157 엔진은 그 자리에서 "no function of that name" 오류를 냈다(I-157 두 번째 회귀).
   - (2026-12-16 사용자 결정 "미구현 요약 (추천)", LOG_impl I-161) 그래서 둘로 나눈다:
     (가) 대상(dispatch root)이 abstract 이고 그 이름의 함수가 대상 선형화에 없으면, this.f() 로 부른 미구현 함수와 같은 D2-37 요약 —
     수신자 interface(부모 포함)의 선언으로 반환 ⊤, view·pure 가 아니면 상태 ⊤. 생성기는 이미 이 자리를 unimplemented_call(by tool)로 적는다.
     (나) 대상이 abstract 가 아닌데 함수가 없으면(fallback 으로 가는 호출) 지금처럼 명시적 오류 — 실제 실행이 정해져 있으므로 ⊤ 로 계속 가면
     I-156 (나)와 같은 비건전성이 생긴다. 데이터셋 규모 0. IReturn 칸은 어느 쪽에서도 되살리지 않는다.
2. 이 호출에는 IReturn 칸이 없다(외부 반환값이 아니라 같은 컨트랙트의 실행 결과다).

## 3. 칸 도출(engine_api, 코어 아님) — 해석과 같게

1. `candidates`: 수신자가 자기 캐스트면 `this.f()` 갈래와 같은 후보(대상 상속 계층의 같은 이름 함수).
2. `follow_call`: 자기 캐스트도 `ext`(this 프레임 — 안쪽 msg.sender 는 대상 진입 값이 아니다)로 들어간다.
3. `ireturn_sites`: 자기 캐스트 수신자의 호출은 IReturn 지점으로 등록하지 않는다.
   그러면 callee 안의 상태 읽기(`balances[msg.sender]` — 안쪽 msg.sender = this)가 지금 this.f() 와 같은 규칙으로 칸이 되거나 빈칸 사유가 된다.

## 4. 생성기(evaluation/Dataset/ast_conds.py) — 해석과 같게, 판 d2-b.17

1. `_this_callee`: 자기 캐스트 수신자도 this.f() 로 보고 그 본문을 this 문맥으로 걷는다(I-115 (바)와 같은 규칙 — 빈칸 사유·쓰기는 모으고 검사·산술은 모으지 않는다).
2. `_note_external`: 자기 캐스트 수신자는 this 와 같이 외부 호출 기록(IReturn 후보·contract_receiver_return)에서 뺀다. 미구현이면 unimplemented_call(I-106)과 같다.
3. DECISIONS 31(하네스가 self 수신자 IReturn 행을 지원하지 않음)은 이 꼴에 IReturn 행이 생기지 않게 되므로 풀린다. 그 항목에 갱신 덧말을 붙인다.
   baseline 은 실제 자기 호출을 그대로 돈다. 케이스 칸은 callee 가 읽는 대상 storage 다(하네스의 일반 칸 길).

## 5. 같은 판(d2-b.17)의 생성기 고침 — 반복 안 IReturn 수신자(I-156 (가), 사용자 "생성기 고침 (추천)")

1. 키 맞추기(일반 고침): AST 쪽 외부 호출 기록의 키를 엔진 키 규칙(DECISIONS 8, IReturnKey.receiver_key)과 같게 만든다.
   수신자 식에 형변환이 아닌 호출이 있으면 `<수신자 정적 타입 이름>().f()`, 아니면 지금처럼 원문 `<수신자 원문>.f()`.
   수신자 정적 타입 이름은 solc typeDescriptions(`contract X`)의 X 다(엔진 iface_of 의 정적 타입과 같다).
   그러면 varying_iface_keys·iface_args·recv_resolved·recv_written 이 엔진 칸 키에 닿는다.
   한 IFace() 칸으로 묶인 지점들의 수신자가 원문으로 다르면 인자 꼴(ident)이 달라 27-35 그대로 varying 이다 — 새 규칙이 아니다.
2. 반복 판정(27-37 (1))의 이름 모으기에서 지역 변수를 이미 있는 값 별칭(27-53 `_val_alias` — 지역 선언의 초기화식과 그 치환)으로 따라간다.
   callee 파라미터는 지금처럼 호출 쪽 인자로 따라간다(27-54 (가), `_names`). 새 자료흐름은 만들지 않는다:
   별칭이 없거나(선언 뒤 다시 쓰여 지워짐) 갈래 있는 callee 반환식이면 따라가지 않는다(지금처럼 그 이름만).
   cTokenMetadataAll: `cErc20` → `CErc20(address(cToken))` → `cToken` = 호출 쪽 `cTokens[i]` → i 는 반복 안에서 쓰인다 → varying.

## 6. 시험

1. 엔진(temp/test_self_cast_call.py, 새): 검증 재현 꼴 — `I(address(this)).pay(5)` 출구 ⊥ = `this.pay(5)`, 잔고가 충분하면 둘 다 같은 상태 변화.
   view 꼴(DECISIONS 31) — `I(address(this)).ownerOf(id)` 의 값 = 대상 함수 결과, IReturn 칸 없음, callee 가 읽는 칸이 슬롯.
   msg.sender = this 프레임, 복귀 뒤 호출자 msg.sender 복원, payable(address(this)) 꼴, `I(self)`(변수)는 그대로 외부 호출.
2. 생성기: test_gen_cases 에 두 꼴의 키·varying 단언(AST 만, 엔진 불필요한 부분은 정적), 회귀 전체, 250 재생성 비교(자기 캐스트·반복 안 IFace() 꼴이 없는 함수는 같아야 한다).
