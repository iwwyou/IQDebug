# 화면 주소 입력 칸 설계안 (2026-12-15, LOG_impl I-2026-12-14-146)

요청: 사용자 결정(논문 세션 → 검증 세션 전달) "주소 칸 수정, 설계를 좀 하고". 문제 확인은 VERIFY_P-2026-12-15-36 §A.
동의받은 요구 셋: (1) `0xA1` 같은 16진수와 20 바이트 주소를 그대로 받고 넣은 그대로 보인다, (2) 빈칸·지운 칸은 모름(⊤)이다,
(3) 주소로 읽을 수 없는 값은 0 으로 바꾸지 않고 오류로 알린다. 범위는 화면 코드와 입출력 형식이다. 엔진 코어·실험 산출물은 건드리지 않는다.

이 문서는 설계안이다. ★ 표시는 사용자가 정한 것이다(§6). 구현 기록은 LOG_impl I-2026-12-14-147.

## 1. 지금 동작 (코드 읽기로 확인, 엔진 실행 없음)

1. 입력: `frontend/src/debug/DebugInputPanel.tsx` 369–381 이 `Number(e.target.value) || 0` 으로 받는다. 타입은 `result.ts` 171 `{ t: 'address'; id: number }`.
   - 2^53 을 넘는 값은 반올림돼 다른 주소가 된다(실제 20 바이트 주소 대부분).
   - 숫자가 아닌 글(`abc`, `0xZZ`)은 NaN → 0 이 되어 조용히 address(0) 이 된다.
   - 칸에는 `String(id)` 를 다시 보여 주므로, `0xA1` 을 치면 곧바로 `161` 로 바뀐다(넣은 그대로 보이지 않음).
2. 손대지 않은 칸은 보내지 않는다(확인함). 값은 `onChange` → `setDebugValue` 로만 `debugInputs` 에 들어가고(`state/store.ts` 222),
   evaluate 는 `debugInputs[함수키]` 만 보낸다(store.ts 287). 화면의 `valueOf` 가 쓰는 `emptyValue`(id 0)는 표시용이라 전송되지 않는다.
   다만 빈칸이 `0` 으로 보여 "address(0) 을 넣었다" 로 읽힌다.
3. 쳤다가 지운 칸은 `Number('') || 0 = 0` 이라 `{t:'address', id:0}` 가 저장·전송되고, 엔진은 `symbolicAddress 0` = address(0) 으로 받는다.
4. 엔진 쪽: `_parse_debug_value`(EnhancedSolidityVisitor 3201–3205)가 `int(text, 0)` 으로 읽어 `AddressSet({N})` 을 만든다.
   범위 검사가 없다(2^160 이상도 받는다). 문법상 `symbolicAddress` 뒤는 `numberLiteral`(십진·16진)이라 음수는 구문 오류가 된다.
   `engine_api._value_text` 961·`_debug_value_text` 1015 는 id 를 그대로 이어 붙일 뿐 형식 검사가 없다.
5. 빈칸의 엔진 값(코드 읽기): 주소 상태변수·파라미터는 ⊤ 이다(StaticCFGFactory 456–457, 반환 변수만 address(0)).
   그러나 **`msg.sender` 는 기호 주소 101, `tx.origin` 은 100 이다**(StaticCFGFactory 87·109 `_addr_fixed`). ⊤ 가 아니다. → §3.
6. 주소 리터럴의 id 는 그 160 비트 값이다(Evaluation 1894–1900, DECISIONS 26). 예약 id 는 0 address(0) · 1 address(this) · 100 tx.origin · 101 msg.sender.
7. 실험 쪽 입력(생성기 케이스의 iqdebug 값)은 `{"t":"address","id":<정수>}` 로 engine_api 에 들어간다. 이 길은 이번에 바뀌면 안 된다.
8. 주소가 들어가는 다른 자리:
   - 배열 원소 칸·IReturn 주소 칸: 같은 `ValueInput`(배열 블록 570 행 `leafSlot`)을 쓴다. 1 을 고치면 함께 고쳐진다. 화면은 `arrayAddress[…]` 를 쓰지 않는다.
   - mapping 구체 키 행: 키는 사용자가 친 글(`m[address(1001)]`, INPUT_KEY_MODEL_DESIGN 31 행)이라 숫자 변환이 없다. 정밀도 문제는 없다.
   - 변수 창: RecordManager 312–320 이 `address({161})`(십진, 여러 id 면 `{1, 101}`)로 낸다. `slotCells` 는 engine_api 5624–5625 가 `symbolicAddress 161` 로 바꾼다.
   - localStorage: `debugInputs` 는 persist 판 3 부터 저장하지 않는다(store.ts 375·389–396). 옛 숫자 값이 남아 있을 곳이 없다.

## 2. 설계

1. 형식. `RangeValue` 의 주소를 `{ t: 'address'; id: string }` 로 바꾼다. id 는 사용자가 친 글 그대로이고, `''` 는 미입력이다.
   engine_api `AddressValue.id` 는 `Union[int, str]` 로 넓힌다. 정수는 지금처럼 받는다(실험 입력 길, §1-7).
2. 읽기 규칙(화면 TS 와 engine_api Python 에 같은 규칙 하나). 앞뒤 공백을 떼고:
   - `''` → 미입력.
   - `0x` 또는 `0X` 뒤 16진수 1–40 자리(대소문자 무관) → 그 값. 체크섬(EIP-55 대소문자)은 검사하지 않는다.
   - 십진수 `0` 또는 `[1-9][0-9]*` → 그 값. 앞자리 0(`0161`)은 오류다(Python `int(…, 0)` 도 거부한다).
   - 그 밖(음수, `1e3`, `_`, 공백 섞임, 16진수 아닌 글자) → 오류.
   - 값이 2^160 이상 → 오류("주소는 160 비트다").
   - 정규형은 정수값이다. `0xa1`·`0xA1`·`0x00a1`·`161` 은 같은 주소다(엔진 id 가 정수라 같다고 볼 수밖에 없다).
   - 화면은 BigInt 로 읽는다(2^53 넘는 값 그대로).
3. 화면 칸.
   - 글 입력칸(`type="text"`)이다. 값은 친 글 그대로 들고 그대로 보인다. 앞의 `symbolicAddress` 글자는 내부 표기라 뺀다. 자리표시자 "모름(⊤)".
   - 잘못된 글이면 칸 옆에 바로 오류를 보인다(입력은 막지 않는다).
4. 빈칸·지운 칸 = 미입력. `emptyValue` 는 `id: ''`. 지우면 `{t:'address', id:''}` 가 남고, `valueToText` 는 `''` 를 돌려주어 보내도 엔진이 건너뛴다
   (engine_api 4878 의 "빈 칸 = 입력 안 함" 분기에 주소 `''` 를 더한다). 그래서 지운 칸과 손대지 않은 칸이 같다.
5. 오류 알림. 화면의 즉시 표시와 별도로, engine_api `_debug_value_text` 가 같은 규칙으로 검사해 잘못된 값이면 그 입력을 버리고
   오류 Diagnostic 을 낸다(interval 의 "Fix A" 와 같은 길 — 지금 화면의 `value-errors` 에 그대로 뜬다). 화면 밖 호출(HTTP·스크립트)도 막힌다.
6. 엔진에 보내는 글. engine_api 가 정수로 바꾼 뒤 `symbolicAddress <십진수>` 로 낸다. 정수 id 를 받는 지금의 출력과 글자 하나 다르지 않으므로
   생성기·하네스 입력의 엔진 입력은 그대로다(재생성 불필요). 엔진 코어(visitor·도메인)는 고치지 않는다.
7. ★ 예약 id 와 같은 값. 0 은 그대로 받는다(뜻이 address(0) 으로 같다). 1·100·101(`0x1`·`0x64`·`0x65`)은 받되 화면에 경고를 띄운다
   — "엔진에서 address(this)/tx.origin 기본값/msg.sender 기본값과 같은 주소로 본다. 소스에 이 값의 주소 상수(0x…01/64/65)가 있어도 같은 주소다(DECISIONS 26)".
   (보정 2, VERIFY_I-146 §2-3) 겹침은 화면 입력만의 문제가 아니라 엔진 id 체계(리터럴 id = 값)의 기존 겹침이다 — KNOWN_ISSUES I46.
   경고는 화면에서만 낸다. engine_api 는 경고 Diagnostic 을 내지 않는다(생성기가 `self` 별칭으로 id 1 을 정상으로 쓰므로 실험 기록에 섞이면 안 된다).
8. ★ 변수 창·`slotCells` 표시. 입력은 16진수인데 변수 창은 `address({161})`·`symbolicAddress 161`(십진)이라 큰 주소는 48 자리 십진수로 보인다.
   화면에서만 바꿔 쓴다(`frontend/src/debug/address.ts` `addrText`): id 는 `0x` 16진수(소문자, 앞 0 없음), 예약 id 는 이름을 붙인다
   (`this(0x1)`·`tx.origin(0x64)`·`msg.sender(0x65)`, 0 은 `0x0`). id 하나면 `address(0xa1)`, 여럿이면 `address({this(0x1), msg.sender(0x65)})`, ⊤·⊥ 는 그대로.
   (보정 1) 값뿐 아니라 **변수 이름 안의 주소**(`grants[AddressSet({178})].amount` → `grants[address(0xb2)].amount`)와 `slotCells` 의 `symbolicAddress N` 도
   같은 함수로 바꾼다 — 이름과 값의 표기가 맞는다. `address(0x…)` 는 mapping 구체 키 입력 표기와도 같다. 엔진 출력 글은 그대로 둔다(engine_api·RecordManager 무변경).
9. 옛 숫자 값. localStorage 에는 없다(§1-8). 그래도 화면 읽기 함수는 `id` 가 number 면 `String(n)` 으로 받는다(mock JSON 등). persist 판은 올리지 않는다.

## 3. ★ 범위 밖으로 드러난 것 — msg.sender·tx.origin 의 빈칸

요구 2 는 "빈칸 = ⊤" 인데, `msg.sender`·`tx.origin` 은 화면이 아무것도 보내지 않아도 엔진이 기호 주소 101·100 을 쓴다(§1-5).
이 기호 주소는 다른 모든 id 와 다른 주소라, 예컨대 `require(msg.sender == 0x…상수)` 는 빈칸이어도 늘 거짓(늘 revert)이 된다. ⊤ 였다면 "될 수도, 안 될 수도" 다.
debug 값 문법에는 주소 ⊤ 를 적을 글이 없어서 화면만으로는 ⊤ 를 보낼 수 없다. 고치려면 엔진 기본값(StaticCFGFactory) 또는 문법(코어)을 바꿔야 한다.
이것은 이번 범위(화면·입출력 형식) 밖이고, 실험 산출물에 닿을 수 있어(케이스는 sender 를 늘 주지만, 빈 sender 로 도는 길·101 을 키로 쓰는 칸·DECISIONS 26-2 와 엮임) 사용자 결정이다.
- 안 A(추천, 이번 작업): 엔진은 그대로 두고, msg.sender·tx.origin 칸의 자리표시자를 "기호 주소(다른 어떤 주소와도 다름)" 로 적어 화면이 사실대로 말하게 한다.
- 안 B: 엔진 기본값을 ⊤ 로 바꾼다. 따로 영향 조사(250 재생성 비교 등) 뒤 결정. 코어에 가까운 변경이라 승인 필요.
- ★ 결정(2026-12-15): "A 지금 + B 영향 조사". 칸 안내는 "비우면 다른 모든 주소와 다른 호출자". 건전성 문제다 — 관리자 주소만 채우고 호출자를 비우면
  `require(msg.sender == _governance)` 가 늘 거짓이고, `require(msg.sender == tx.origin)` 도 101 ≠ 100 이라 늘 실패한다(논문 세션 지적).
  영향 조사(볼 수 있는 묶음의 "msg.sender·tx.origin 을 읽는데 값을 주지 않은 케이스 수")를 보고한 뒤 엔진 기본값 변경(코어 승인)을 다시 묻는다.

## 4. 고칠 파일 (설계 승인 뒤)

1. `frontend/src/types/result.ts` — 주소 id 를 string 으로.
2. `frontend/src/debug/address.ts`(새 파일) — 읽기 규칙 `parseAddress(text) → {kind:'empty'} | {kind:'ok', value: bigint, reserved?} | {kind:'error', message}` 와 표시 함수.
3. `frontend/src/debug/DebugInputPanel.tsx` — 주소 `ValueInput`, `preview`, 즉시 오류·경고 표시. 변수 창 표시(§2-8 결정에 따라).
4. `frontend/src/debug/serialize.ts` — `valueToText`·`emptyValue`.
5. `engine_api.py`(코어 아님) — `AddressValue` 주석, `_value_text`·`_debug_value_text` 의 주소 읽기·범위 검사·오류, 4878 빈칸 분기.
6. 시험: `frontend/test/address.test.ts`(Node 단독, 읽기 규칙), `temp/test_address_input.py`(엔진, 아래).

## 5. 시험

1. 읽기 규칙(엔진 없음, `frontend/test/address.test.ts`): `0xA1`·`0xa1`·`161`·`0x00…a1`(40 자리) 같은 값, 체크섬 대소문자 섞인 주소,
   41 자리·2^160·음수·`1e3`·`0161`·`abc` 오류, `''` 미입력, 예약 id 경고, 표시 변환(값·이름·slotCells).
2. 엔진(temp/test_address_input.py, 직렬·낮엔 "공유 중 측정"):
   - 2^53 을 넘는 주소 왕복: 20 바이트 주소를 글로 넣으면 변수 창 id 가 그 정수와 같다.
   - `require(msg.sender == 0x<40자리 상수>)` 에서 msg.sender 에 그 상수를 넣으면 통과(normal), 다른 주소면 revert.
   - 주소 상태변수·파라미터의 빈칸과 `''` 은 `address(⊤)`, 이전 동작(id 0 전송)이 address(0) 이던 것과 대비.
   - 잘못된 값은 Diagnostic 오류가 나고 그 입력은 놓이지 않는다(appliedInputs 에 안 셈).
   - 정수 id 입력의 엔진 입력 글이 고치기 전과 같다(실험 길 불변).
   - (보강 1) `0x00…a1`(40 자리)과 `161` 의 id 가 같다. 체크섬 주소가 받아진다. 잘못된 값을 HTTP 경로(engine_server 라우트)로 보내도 Diagnostic 이 나고 0 이 되지 않는다.
3. 회귀: `npx tsc --noEmit`, `npm run test:nav`, `smoke_engine_api`.

## 6. 사용자 결정·보정 (2026-12-15, VERIFY_I-2026-12-14-146)

1. 예약 id 1·100·101: 받고 경고(§2-7, 보정 2 문구).
2. 변수 창 주소 표기: 화면에서만 16진수, 예약 id 는 이름, 변수 이름 안의 주소 포함(§2-8, 보정 1). 엔진 출력 글은 그대로.
3. msg.sender·tx.origin 빈칸: A 지금 + B 영향 조사(§3).
4. 구현 파일(§4)은 그대로다. 다만 `serialize.ts` 는 `./address.ts` 를 확장자까지 적어 가져온다(Node 단독 시험이 같은 모듈을 읽도록, navCore 와 같은 관례).

## 7. ★ 안 B 결정(2026-12-16): 빈 msg.sender·tx.origin = 제약 없음, 화면에 지금 주소를 미리 채움 (LOG_impl I-2026-12-14-155)

사용자 원문: "1번으로 하되 기본 주소는 지금처럼 하는건 어때? 반대로 require (msg.sender != tx.origin) 일수도 있짢아" → 검증 세션 정리 → "그렇게 하자"
(검증 세션 전달, 코어 인접 수정 승인은 검증 세션 창에서 사용자가 직접). §3 의 안 A 를 대체한다.

1. 엔진. `Analyzer/StaticCFGFactory.py` 의 `msg.sender`(예전 `_addr_fixed(101)`)·`tx.origin`(예전 `_addr_fixed(100)`) 기본값을 `AddressSet.top()` 으로 바꾼다
   — 빈 주소 상태변수·파라미터와 같다. `this`(1)·`address(0)`·`block.coinbase` 는 그대로다. `this.f()` 문맥의 msg.sender = this(Engine 1621)도 그대로다.
   빈 msg.sender 로 `balances[msg.sender]` 를 읽으면 키는 기존 ⊤ 키 길(`"msg.sender"` 이름 키, Evaluation 2525–2540)을 탄다 — 새 길이 아니다.
   예약 id 체계(DECISIONS 26)와 주소 → 정수 형변환의 1·100·101 = ⊤(26-2)는 그대로다. 100·101 은 이제 "엔진 기본값" 이 아니라 "화면이 미리 채우는 값" 이다.
2. 화면 — 미리 채우기. 칸 키가 `msg.sender` 인 GlobalVar 주소 칸은 `0x65`(101), `tx.origin` 은 `0x64`(100)을 미리 채운 값으로 시작한다.
   - 손대지 않은 칸 = 미리 채운 값. 이 값은 evaluate 요청에 실제로 실려 간다(엔진 입력 글 `symbolicAddress 101`·`100` — 예전 기본값과 같은 주소).
     구현: `serialize.ts` `emptyValue` 가 두 칸에 미리 채운 값을 내고, 새 순수 함수 `withCallerDefaults(slots, inputs)` 가 손대지 않은 두 칸을 요청 입력에 더한다
     (`store.ts` evaluate 호출 한 자리). 다른 칸은 지금처럼 손대지 않으면 보내지 않는다.
   - 고친 칸 = 친 값. 지운 칸(`id: ''`) = 빈칸 = 제약 없음(⊤) — 이미 있는 "빈 글은 보내도 엔진이 건너뛴다" 길.
   - 자리표시자는 다른 주소 칸과 같은 "모름(⊤)" 으로 바꾸고, title 에 "처음엔 기본 호출자 주소 0x65(tx.origin 0x64)를 채워 둔다. 지우면 어떤 주소든 될 수 있다(⊤)" 를 적는다.
3. ★ 예약 id 경고 범위(검증 세션 확인 요청). I-146 결정 "받고 경고 띄우기" 를 이렇게 좁힌다.
   - msg.sender·tx.origin 칸: 100·101 에는 경고를 띄우지 않는다. 자기 칸의 미리 채운 값이면 사용자가 친 값이 아니라 잡음이고,
     다른 칸의 값(msg.sender 칸에 0x64)은 "호출자 = 원 발신자" 를 뜻하려고 일부러 넣는 흔한 값이라 경고가 뜻을 더하지 않는다. 1(this)에는 지금처럼 띄운다.
   - 그 밖 주소 칸(상태변수·파라미터·배열 원소·IReturn): 1·100·101 모두 지금처럼 띄운다. 문구의 100·101 설명만 "tx.origin 기본값" → "tx.origin 칸에 미리 채우는 주소",
     "msg.sender 기본값" → "msg.sender 칸에 미리 채우는 주소" 로 바꾼다(엔진 기본값이 아니게 되었으므로). 예: owner 칸에 0x65 를 넣으면 "msg.sender 칸의 기본 주소와 같다" 가 뜬다 — 의도한 값이면 확인용, 아니면 실수 경고다.
   - 겹침 자체(소스 상수 0x…64/65 와 같은 주소, KNOWN_ISSUES I46)는 그대로 남는다. 미리 채운 값을 쓰는 한 예전과 같은 겹침이다.
4. 변수 창 표기(§2-8)의 이름 `tx.origin(0x64)`·`msg.sender(0x65)` 는 그대로 둔다(미리 채운 값에서 왔음을 보인다).
5. 실험 길. 생성기 케이스는 msg.sender 칸이 있으면 늘 값을 준다(I-151: 칸 있는데 값 없음 0). 그래서 케이스 실행은 바뀌지 않아야 한다 — 250 재생성 비교로 확인한다(바뀐 케이스 0 이 아니면 멈춤).
6. 시험. `temp/test_address_input.py` 2a·2b(빈 msg.sender)의 기대를 "기호 호출자 101 기록" 에서 "⊤ — 같은 검사의 두 갈래" 로 바꾸고, "msg.sender 에 101 을 넣으면 예전 빈칸과 같다" 사례를 더한다.
   `frontend/test/address.test.ts` 에 미리 채우기(손대지 않음 → 101 전송, 지움 → 안 보냄, 고침 → 친 값)와 경고 범위를 더한다.
7. (검증 회신 반영, 2026-12-16) 구현 확인 셋.
   - (가) 미리 채운 값은 `address.ts` `CALLER_PREFILL` 상수 하나에서 정한다. `emptyValue`(표시)와 `withCallerDefaults`(전송)가 같은 상수를 쓰고(전송은 `emptyValue` 를 그대로 부른다),
     시험이 "손대지 않은 칸의 표시값(`values[key] ?? emptyValue(slot)`) == 보내는 값" 을 단언한다.
   - (나) `withCallerDefaults` 는 값을 쓰는 요청(evaluate·verify — 서버에서 inputs 를 읽는 라우트는 이 둘뿐)의 입력을 만드는 `store.ts` 한 자리에서 부른다.
     structure 를 먼저 도는 길(첫 분석·코드 편집 뒤)에서도 갱신된 마지막 슬롯으로 만든다.
   - (다) `removeDebugValue` 로 호출자 칸의 키가 지워지면 그 칸은 "손대지 않음" 으로 돌아가 미리 채운 값이 다시 보이고 다시 보내진다 — 의도한 동작이다(표시와 전송이 맞는다).
     빈칸(⊤)은 글을 지운 `id: ''` 로만 만들어진다.

## 8. this 의 번호를 바꾼다 (2026-12-17, 사용자 결정 "2번은 한계 까지는 아닌것 같은데 더군다나 실험 함수가 이때문에 달라지는게 없으면 디폴트 주소 그냥 밖기만 하면 되는거 아니야?", KNOWN_ISSUES I46, LOG_impl I-184) — 2026-12-17 본 폴더 적용(v18)

1. address(this) 의 번호는 1 이 아니라 0xf104d9013875ebcd124b5eda47022de8b004b8c5(THIS_ADDRESS)다. §1-6, §2-7 의 1 에 대한 말은 이것으로 바뀐다.
2. 주소 칸은 글 `this` 를 받는다(화면 address.ts parseAddress 와 engine_api _parse_address_id 가 같은 규칙). `0x1`·`1`·정수 1 은 실제 주소 0x…01 이고 경고를 띄우지 않는다.
3. 화면은 이 번호를 `this(0xf104…)` 로 적는다. 이 값을 수로 넣으면 this 와 같은 주소라는 경고를 띄운다. 100·101 은 그대로다(§7).
4. §1-7 의 실험 입력: 케이스 파일의 번호 1 은 그대로 두고, 엔진에 넣기 바로 앞에서 evaluation/Dataset/engine_values.py 가 옮긴다.
