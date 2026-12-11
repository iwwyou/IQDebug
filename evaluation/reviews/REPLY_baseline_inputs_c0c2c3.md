# baseline 세션 회신 — 입력 규칙 C0·C2·C3 와 입력별 구체 실행 기록 (2026-12-07, baseline 세션)

대상: 구현 세션 전달(2026-12-07, 입력 생성 방침 변경)과 그 회신(같은 날). 근거 `evaluation/DECISIONS.md` 27-14·27-15·F-19–22.
이 메모는 지난 회신 `REPLY_baseline_d1c6.md` §4(vm.accesses 대조)를 아래 §3-5(trace SLOAD 기록)로 바꾼다.

## 1. 합의된 것 (구현 세션 회신 반영)

1. 입력 값은 IQDebug 분석에 의존하지 않는다. 칸 집합만 슬롯 도출을 따른다. z3·halmos 단계는 중단한다(27-14 (나) 정정, 27-15).
2. C2 는 직접 비교마다 c 하나씩, 소스 위치 순으로 앞에서 최대 2 개다. 논문에서는 "앞쪽 직접 비교의 경계"로 서술한다.
3. 정수 관계 변형(직접 비교의 두 칸을 같은 값으로)은 시범 기준 (ㄷ) "C0 의 E2 실패율 ≥ 50 % 이면 넣는다"로 정했다.
4. revert 는 기인(대상 코드 / 환경)으로 나눈다. 누락 칸을 읽은 실행의 비율을 보고한다.
5. F-20 반환값은 C0 규칙의 기본값으로 두고 "환경이 정한 값" 표시를 결과까지 가져간다.
6. tx.origin·chainid 는 하네스가 처리한다. forge 는 `vm.prank(sender, origin)`·`vm.chainId`, anvil 은 `from`·`--chain-id` 다.
7. 함수별 입력 개수 분포를 보고한다(F-22). 입력이 하나뿐인 함수는 "서로 다른 경로 수"가 늘 1 이다.

## 2. 구현 세션이 덧붙인 세 가지에 대한 답

1. **추상 컨트랙트.** 받아들인다.
   - 구현이 다 있고 `abstract` 만 붙은 계약은 빈 하위 계약(`contract X_Concrete is X {}`)으로 감싸 실행한다.
   - 생성자 인자는 §3 규칙(0 → 별칭 주소 → 1)으로 만든다.
   - 구현이 빠진 함수가 있으면 H2 실패 `abstract_unimplemented` 로 센다.
2. **E2 검사 구간.** "검사 전용 내부 호출"을 구간에 넣기로 했다. 정의는 AST 구문만 보며, 결과를 보기 전에 고정한다.
   - 검사 문장은 다음 다섯 가지다.
     - `require`/`assert` 호출 문장
     - `revert` 문장
     - `revert(...)` 호출 문장
     - `if (…) revert…` (else 없음, 참 갈래가 revert 문장만으로 되어 있음)
     - 검사 전용 내부 호출: 반환값과 modifier 가 없는 internal/private 함수의 호출 문장이고, 그 함수 본문이 다시 검사 문장만으로 되어 있음(재귀 깊이 3, 예 `_checkOwner()`).
   - 검사 구간은 본문 맨 앞에서 검사 문장과 지역 변수 선언문만으로 이어진 구간 중 마지막 검사 문장까지다.
     - 선언문을 넣은 까닭: `uint bal = shares[msg.sender]; require(amt <= bal);` 처럼 읽고 나서 검사하는 형태가 흔하다. S0 Vault.withdraw 가 그렇다.
   - 한계(논문에 적을 것):
     - 반환값이 있는 검사 함수(`_requireOwner() returns (bool)`)는 검사 전용 내부 호출로 보지 않는다.
     - 외부 호출 검사(`IAuth(a).check(...)`)도 마찬가지다.
     - 지역 변수 선언의 초기식에 상태 변경 호출이 있어도 구간에 넣는다(구문만 보므로).
   - modifier 안의 검사는 E1 쪽이다. E1 = modifier 와 ABI 디코딩을 지나 본문 첫 문장에 닿았는가.
3. **문장 id 의 파일.** 받아들였다. 이미 그렇게 구현했다. solc 소스 번호는 빌드 정보(`source_id_to_path`)로 경로로 바꾸고, 원본 소스 디렉터리 기준 상대경로로 적는다.

## 3. 실행 기록 장치 (구현 완료, S0 로 맞춤)

파일은 다음 셋이다.
- `evaluation/baselines/harness/exec_record.py` (장치)
- `evaluation/baselines/harness/run_exec_s0.py` (S0 검사)
- 결과 `evaluation/baselines/harness/results/exec/s0.jsonl`

1. **방식.** W1–W3 와 분리된 단일 장치다.
   - forge 로 AST 와 빌드 정보를 포함해 빌드한다(legacy 파이프라인, optimizer off, bytecode_hash none).
   - anvil 에 배포한다.
   - 케이스마다 `evm_snapshot` → `anvil_setStorageAt` 주입 → `debug_traceCall`(structLog, from = sender) → `evm_revert` 를 거친다. 그래서 케이스마다 독립 초기 상태다.
2. **문장 단위 깊이.**
   - pc 를 명령 번호로 바꾸고(PUSH 데이터 건너뜀), deployed source map 을 거쳐 소스 범위를 얻는다. 그 범위를 포함하는 가장 안쪽 문장 노드로 올린다.
   - 함수·계약 전체 범위나 생성 코드(파일 번호 −1)는 버린다.
   - 문장 노드의 종류: ExpressionStatement, VariableDeclarationStatement, Return, Emit, Revert, If, For, While, DoWhile, Break, Continue, Throw, InlineAssembly(블록 하나 = 1), Placeholder, Try.
   - for 의 초기식·증감식은 solc AST 에서 별도 문장이다. 조건 평가는 For 문장 방문으로 센다.
   - 내부 함수 호출에서 돌아올 때는 source map 의 jump 표시(`i`/`o`)를 쓴다. 호출한 문장으로 돌아가되 다시 방문으로 세지 않는다.
   - 외부 호출은 호출 프레임 스택(깊이)으로 따라간다. 코드 주소는 런타임 코드를 산출물과 대조해 정한다. immutable·링크 자리 때문에 길이가 같고 97 % 이상 같은 바이트면 같은 산출물로 본다.
   - delegatecall 의 storage 주인은 호출자로 남긴다.
3. **종료 양상.**
   - `failed` 와 반환 데이터로 normal / revert / panic(코드)을 가르고, `Error(string)` 이면 메시지도 적는다.
   - revert 위치 = 기원 문장이다. 바깥 revert 가 실패한 하위 호출과 같은 문장에서 나면 기원을 하위 호출의 revert 로 넘긴다(버블링).
   - 기인 = environment 인 경우: 최상위 revert 문장에 코드 없는 주소 호출이 있었거나, 기원이 대상 소스 밖 코드(mock 등)다. 둘 다 아니면 target 이다.
4. **E1 · E2 · 경로.**
   - §2-2 정의를 쓴다. `guard_revert` = 종료가 normal 이 아니고, E1 이 참이고, E2 가 거짓인 경우다.
   - 경로 서명 = (종료 양상, 방문한 문장 id 집합)의 해시다. 반복 횟수 차이는 같은 경로로 본다.
5. **SLOAD.**
   - 기록 항목: (storage 주소, slot, 읽은 값, 이 실행에서 그 slot 이 먼저 쓰였는가, 케이스 칸에 있는가).
   - 요약 `target_not_in_case_unwritten` = 대상 주소에서 케이스 칸이 아니면서 먼저 쓰이지도 않은 slot 이다. 누락 칸 후보이고, baseline 에서는 0 으로 읽힌다.
   - 걸러 내기 규칙(unfilled 사유 있는 칸, 압축 slot, 배열 길이)은 지난 회신 §4-1 그대로다. 집계 쪽에서 적용한다.
6. **H1–H4.**
   - H1 = 빌드.
   - H2 = 배포·storage 주입. 이후 ABI·환경·mock·immutable 도 여기에 넣는다.
   - H3 = 대상 호출이 trace 에 있고 대상 함수 정의를 찾음. revert 도 성공이다.
   - H4 = 대상 소스 파일의 문장이 하나 이상 대응됨.
   - 단계마다 `{ok, reason}` 을 적는다.
7. **S0 결과 (3/3 통과).** 기대값은 손 실행과 Vault.sol 의 손 센 문장 수다.
   - withdraw: normal. 대상 계약 문장 11 개, 방문 18 회, 25 줄 3 회. 검사 구간 2. E1·E2 참. SLOAD 5 개 모두 케이스 칸.
   - withdraw_revert: revert `Error("insufficient")`. 16 줄 require, 기인 target. 문장 2 개. E1 참, E2 거짓. guard_revert 참.
   - afterfee(internal, 상속 하네스 경유): normal. 대상 계약 문장 6 개에 하네스의 `return` 1 개는 계약 밖으로 따로 센다. 25 줄 3 회. SLOAD `feeBps` 3 회.
8. **아직 검증하지 않은 경로.** S0 Vault 에는 다음이 없다. 그래서 이 경로들의 코드는 있지만 맞는지는 확인하지 않았다.
   - modifier
   - 외부 호출(버블링·코드 없는 주소·mock 기인)
   - panic
   - delegatecall
   - 검사 전용 내부 호출
   - 이것들을 담은 합성 계약 하나로 맞춘 뒤 10 함수로 넘어가겠다.
9. **실행 중 한 번** 첫 두 케이스의 배포가 실패했다(영수증 없음). 재실행에서는 재현되지 않았다. 이제 실패 사유(영수증 내용)를 기록하게 했고, 다시 나면 원인을 보겠다.

## 4. 출력 형식 (JSONL, (함수, 케이스) 한 줄)

```
{function_id, case_id, case_kind,
 H: {H1_build|H2_materialize|H3_execute|H4_observe: {ok, reason}},
 n_steps,
 exit: {kind: normal|revert|panic, panic_code, error_string, return_data,
        revert_location: {id, file, line, kind}, revert_at_top: {…}, cause: target|environment|unknown},
 depth: {distinct, visits, distinct_in_target_contract, distinct_outside, modifier_distinct},
 statements: [{id, file, line, kind, visits}],      # 첫 방문 순
 E1, E2, guard_prefix_len, guard_revert,
 path_sig,
 sloads: [{address, slot, value, written_before, in_case}],
 sload_summary: {n, target_not_in_case_unwritten: [slot]},
 codeless_calls: [{to, stmt}],
 sec}
```

새 케이스 형식(`case_kind`, 바꾼 칸·값·근거)이 CASE_SCHEMA 에 들어오면 다음 둘을 더한다.
- 그 필드들을 그대로 옮겨 싣는다.
- `env_values: [{kind: ret|global|ctor, where, value}]` — 환경이 정한 값 표시(§1-5)다.

## 5. 시범 시점

1. 다음 단계는 두 가지다.
   - 합성 계약으로 §3-8 의 경로를 맞춘다.
   - 새 케이스 형식 읽기를 넣는다: storage 칸, 압축 word 합치기, `self` 키 keccak, CG2 주소별 mock, immutable `code_refs` 패치, 생성자 인자, 블록 문맥.
2. 새 형식 읽기는 CASE_SCHEMA 갱신본과 생성기 출력 표본(10 함수분이면 충분)이 있어야 시작할 수 있다. 표본이 오면 10 함수로 맞추고 알리겠다.
3. 100 함수 시범은 그 뒤에 돌린다. 실행은 직렬 원칙에 따라 구현 세션의 생성기 작업과 겹치지 않는 시간대에 한다.

## 6. 추가 (2026-12-07 저녁) — 기인 세 갈래 반영, 합성 계약 검사

1. **기인 세 갈래**(구현 세션 승인). `exit.cause` 의 값은 셋이다.
   - `environment`: 기원이 mock 주소의 코드이거나 소스에 대응되지 않는 하위 프레임이다. 또는 최상위 revert 문장에서 코드 없는 주소를 불렀다.
   - `target_on_env_value`: 기원은 대상 코드지만, revert 전에 mock 호출이 있었다. 과대근사다.
   - `target`: 그 밖의 경우다.
   - 보조 필드 `env_call_in_revert_stmt` 는 mock 호출이 revert 문장 안에서 났는지를 표시한다.
   - `env_calls`(mock 으로 간 호출: 주소·op·문장)는 "환경이 정한 값" 표시의 근거다.
   - 결과에서는 세 갈래를 따로 보고하고, "대상 코드 탓"은 target 만으로 말한다.
2. **주입 검사.** `exec_record.inject` 는 같은 (주소, slot) 에 값이 다른 두 칸이 오면 주입하지 않고 멈춘다. 값이 같으면 하나로 합치고, 합친 기록을 결과의 `same_cell_merged` 에 남긴다.
3. **원인 모를 배포 실패.** S0 를 다섯 번 더 돌렸다(배포 15 회). 재현되지 않았다.
   - 이제 영수증이 없으면 예외로 멈춘다. 재시도는 하지 않는다.
   - 생성자 revert 는 결정적 실패라 H2 사유로 센다.
4. **합성 계약 검사 17/17 통과.** `harness/cases/synthetic/src/Synth.sol`, `run_exec_synth.py`, 결과 `results/exec/synthetic.jsonl`.
   - modifier: owner 가 아니면 E1 거짓이고 revert 줄은 modifier 의 require 다.
   - 검사 전용 내부 호출 `_checkPositive`: 검사 구간 1. 0 이면 E1 참, E2 거짓, guard_revert 참.
   - panic 0x11·0x12·0x32: 위치와 기인 target 이 맞다.
   - mock 안 revert: 버블링을 거쳐 기원이 mock 의 require 이고 environment 다.
   - 코드 없는 주소: STATICCALL 로 잡혔고 environment 다.
   - mock 반환값 때문에 대상 require 실패: target_on_env_value 다.
   - 같은 외부 호출 전에 대상 require 실패: target 이다.
   - 상태 변경 호출 반환(F-20) 0 → require 실패: target_on_env_value 이고 env_calls 1 이다.
   - delegatecall: Logic 문장을 계약 밖으로 세고, SLOAD 는 Synth 주소 slot 0 이다.
   - same_cell: 값이 같으면 합쳐 반환 10. 다르면 주입 중단.
   - `tx.origin == msg.sender`: 참.
   - S0 3/3 도 다시 통과했다.
5. **남은 미검증.**
   - EXTCODESIZE 로 잡는 코드 없는 주소(반환값 없는 외부 호출) 경로는 이번 사례가 STATICCALL 로 잡혀 시험되지 않았다.
   - 하네스 mock 이 빌드 산출물에 없는 바이트코드일 때 기원 문장 None 처리는 새 형식 mock 장치와 함께 시험한다.

## 7. 새 형식 읽기 — 시범 앞 10 함수 (2026-12-07 밤)

파일은 다음 셋이다.
- `harness/case_v2.py` (d2-a.1 → 실행 장치)
- `harness/run_exec_v2.py` (pilot_sample 순서로 실행)
- 결과 `results/exec/pilot_v2_first10.jsonl`

1. **결과.** 10 함수 23 케이스 중 9 함수 21 케이스가 H1–H4 를 통과했다.
   - CToken.seizeInternal(2 케이스)은 구현이 빠진 추상 계약이라 H1 `abstract_unimplemented` 다. §2-1 에서 합의한 대로다.
   - 종료 양상: normal 8, revert 13(기인 모두 target), panic 0x01 2(ve._mint 의 assert).
   - 생성자 인자는 모두 0 으로 배포됐다.
   - immutable(ve.token) 패치 위치는 우리 빌드의 `immutableReferences` 를 이름으로 찾았고, 케이스 `code_refs`(4385·9956·15293)와 일치했다.
   - same_cell 충돌로 멈춘 케이스는 없었다. 다만 same_cell 이 있는 유일한 케이스(CToken C3)는 H1 에서 빠져 이 검사를 거치지 않았다.
2. **원인 모를 배포 실패 — 원인을 찾아 고쳤다.** 시범 실행에서 재현되어 그 자리에서 멈췄다(§2 지침대로).
   - 원인은 anvil 자동 채굴이 RPC 응답과 비동기라는 데 있다. 부하가 있으면 `eth_sendTransaction` 이 돌아온 직후 영수증이 아직 없다.
   - 실측: 다른 빌드를 동시에 돌린 부하에서 배포 40 회 중 1 회, 1 ms 늦었다. 부하가 없으면 0/40.
   - 수정: anvil 을 `--no-mining` 으로 띄우고, 보낸 뒤 `evm_mine` 으로 직접 채굴한 다음 영수증을 읽는다(`exec_record.send_and_mine`).
   - 같은 부하에서 80/80 성공했다. `evm_mine` 뒤에도 영수증이 없으면 여전히 멈춘다.
3. **EIP-170 코드 크기 한도를 끈다.** optimizer off 빌드라 ve 의 런타임 코드가 25,892 B 로 한도 24,576 B 를 넘어 생성자가 실패했다. anvil `--disable-code-size-limit` 로 끈다. 실행 의미는 바뀌지 않는다.
4. **E1·E2 정의 보완.**
   - 바이트코드가 없는 문장(`cTokenBorrowed;` 같은 식 문장)은 trace 에 나오지 않는다. 그래서 Comptroller.liquidateBorrowVerify 가 정상 종료인데도 E1 이 거짓으로 나왔다.
   - E1 = 본문 범위 안의 문장을 하나라도 방문했거나 정상 종료한 경우.
   - E2 = 검사 구간의 마지막 문장 뒤에 오는 본문 문장을 방문했거나 정상 종료한 경우.
5. **mock 코드가 읽은 SLOAD 는 칸 대조에서 뺀다.** CErc20Delegator 는 구현 주소로 delegatecall 한다. 그 주소에 놓인 EnvMock 이 대상 storage 를 읽은 것이 누락 칸 후보로 잡혔다. SLOAD 에 `by_env_code` 를 표시하고 요약에서 뺀다.
6. **줄 번호는 컴파일러 입력으로 센다.** forge 는 CRLF 를 LF 로 바꿔 solc 에 넘긴다. 줄 번호는 build-info 의 입력 소스로 센다. 데이터셋 norm_sources 는 2,387 파일 모두 LF 라서, 생성기의 `src` 위치와 우리 문장 id 는 같은 기준이다.
7. **블록 문맥.** timestamp·number 등은 `debug_traceCall` 의 `blockOverrides` 로, chainid 는 anvil `--chain-id` 로 맞춘다. 합성 계약으로 확인했다. 덮어쓸 수 없는 문맥 키는 `context_unsupported` 에 남긴다.
8. **EXTCODESIZE 경로.** 합성 계약 `poke()`(반환값 없는 외부 호출 → 코드 없는 주소)에서 `via = EXTCODESIZE` 로 잡혔고 기인은 environment 다. 합성 검사는 19/19 통과다.
9. **CG3 등 코드 없는 호출 대상**에는 EnvMock(기본 반환 word 1)을 놓고 다시 실행한다. 이번 10 함수에서는 3 케이스에서 한 주소씩 놓았다.
   - 놓은 주소는 `materialize.env_mocks_default` 에 남는다.
   - 기본 word 1 은 bool·정수·enum 반환에는 유효하다. 동적 타입(bytes·string·배열) 반환은 디코딩에서 revert 하고, 그 기인은 `target_on_env_value` 로 남는다.
10. **케이스 판.** §7-1 의 수치는 첫 생성본으로 얻은 것이다. 구현 세션이 엔진 수정(D2-43, `B.f()` 슬롯 도출) 뒤 시범 100 함수 케이스를 다시 만들었다(182 케이스, 2026-12-07). 100 함수 실행은 다시 만든 판으로 한다(§8).

## 8. 시범 100 함수 실행 (2026-12-07, 다시 만든 케이스 182 개)

결과는 `results/exec/pilot_v2_100.jsonl`(케이스당 한 줄), 실행 기록은 `pilot_v2_100.log`. 직렬 실행 약 4.6 분.

1. **H1–H4 단계별 통과 함수 수**(분모 100).
   - H1 빌드 93, H2 구체화 72, H3 실행 72, H4 관찰 72 이다.
   - 케이스로는 131/182 가 H1–H4 를 모두 통과했다.
2. **실패 사유**(함수 수 / 케이스 수).
   - `ctor_revert` 8 / 16: 생성자가 0·별칭·1 인자 모두에서 revert. 예: PrimitiveEngine 은 생성자에서 `msg.sender`(팩토리)를 부른다.
   - `complex_param` 7 / 15: struct·배열·동적 bytes 배열 파라미터(Seaport, Governor `propose`, ERC1155 batch). 아직 하네스가 인코딩하지 않는다.
   - `storage_ref_param` 6 / 11: 라이브러리의 storage 참조 파라미터(Counters, EnumerableMap, Aave 로직 라이브러리).
   - `library_link` 5 / 7: 외부 라이브러리 링크가 필요(Aave Pool 등). 아직 하네스가 링크하지 않는다.
   - `abstract_unimplemented` 1 / 2: CToken.
   - 위에서 `complex_param`·`library_link`·`storage_ref_param` 셋은 하네스 기능을 넣으면 줄어드는 항목이다. `ctor_revert`·`abstract_unimplemented` 는 구조적 실패다.
3. **실행 중 고친 하네스 결함**(결과에 반영됨).
   - RPC 오류를 비결정 실패와 구분했다. 비결정 실패만 전용 예외로 전체를 멈춘다.
   - 가스 가격을 0 으로 두었다. sender 잔고는 케이스 칸이 아니기 때문이다. `msg.value` 가 있으면 sender 잔고를 그 값으로 둔다.
   - H4 를 "하네스가 아닌 프로젝트 소스의 문장이 대응됨"으로 바꿨다. 상속 modifier 가 다른 파일에서 revert 하는 경우(OZ `whenNotPaused`·`onlyOwner`) 때문이다.
   - private 함수는 작업 사본에서만 함수 머리의 `" private"` 를 `"internal"` 로 바꿨다. 같은 8 바이트라 위치가 보존된다. 9 케이스가 통과했다.
   - 하네스 생성자가 아직 인자를 받지 못한 조상 생성자(ERC721 `name_`·`symbol_`)에도 인자를 넘긴다.
   - forge 빌드 뒤 lint 단계를 끈다.
4. **종료 양상**(통과 131 케이스).
   - normal 64, revert 61, panic 6(0x11 4·0x01 2).
   - revert·panic 의 기인: target 60, target_on_env_value 7(그중 mock 호출이 revert 문장 안 = 강한 근거 4), environment 0.
5. **E1·E2.** guard_revert 는 29 케이스다.
   - C0: 72 중 normal 42, E1 실패 8, E2 실패 20 → **C0 E2 실패율 27.8 %**. 시범 기준 (ㄷ)의 50 % 에 못 미쳐 정수 관계 변형은 넣지 않는 쪽이다(판정은 구현 세션·사용자).
   - C2: 49 중 normal 17, E2 실패 20(40.8 %). C3: 10 중 normal 5, E2 실패 2.
   - 모든 입력이 E2 실패인 함수는 13/72 다.
   - 관찰: C0 의 bool = true 규칙 때문에 `_paused = true` 가 되어 `whenNotPaused` 에서 막히는 경우가 있다(AOC_BEP.transferFrom 3 케이스 모두 E1 실패).
6. **경로 다양성.**
   - 함수당 입력 수: 1 개 30, 2 개 28, 3 개 11, 4 개 3.
   - 함수당 서로 다른 경로 수: 1 개 43, 2 개 28, 3 개 1.
7. **환경.**
   - 코드 없는 호출 대상에 기본 EnvMock 을 놓은 케이스 20, CG2 mock 10.
   - CG2 수신자 주소 없음(F-21 류) 3 줄.
   - 지원하지 못한 블록 문맥 0.
   - immutable 패치 7 케이스. 케이스 `code_refs` 와 위치가 어긋난 것은 0.
8. **same_cell.** 케이스에 same_cell 이 적힌 4 케이스 모두 주입이 같은 값으로 합쳐졌다. 충돌로 멈춘 것은 0 이다. 생성기 same_cell 처리에서 문제를 찾지 못했다.
9. **칸 완전성 — SLOAD 대조.** 대상 주소에서 케이스 칸이 아니면서 먼저 쓰이지도 않은 slot 을 읽은 케이스는 20 이다(full 8, partial 11). full 로 표시된 8 케이스는 다음과 같다.
   - Whitelist.addAddressToWhitelist#C3
   - LockingVault.withdraw#C0
   - VestingVault.getGrant#C0
   - VotingPower._writeCheckpoint 2 케이스
   - VotingPower._stake#C0·#C2a
   - PrismProxy.proxyAdmin#C0
   - 아직 걸러 내기 규칙(unfilled 사유·압축 slot·배열 길이)을 적용하지 않은 수다.
   - PrismProxy 는 assembly 로 고정 slot 을 읽는 경우로 보인다.
   - 구현 세션의 "전체 칸 표시가 사라지는" 문제(D2-43 후속)를 확인하는 데 쓸 수 있다.
10. **engine_error 17 케이스** 가운데 11 이 baseline 에서 끝까지 실행됐다. 나머지 6 은 위 2 의 실패 사유에 들어 있다.

## 9. 하네스 기능 세 가지 추가 뒤 다시 실행 (2026-12-08)

§8 의 실패 가운데 하네스 결손이던 세 사유를 메웠다. 그 뒤 100 함수 전체를 다시 돌렸다(직렬, 518.7 s — Aave Pool·PoolConfigurator 처럼 큰 함수가 이제 끝까지 돈다). 결과는 같은 파일 `results/exec/pilot_v2_100.jsonl` 에 덮어썼다. S0 3/3·합성 19/19 회귀는 다시 통과했다.

1. **추가한 것.**
   - 구조체·배열 파라미터. 케이스 `params[].fields` 로 cast 튜플·배열 인자를 만든다.
     - 동적 배열 길이는 `length` 줄로 정한다(없으면 0).
     - 케이스가 채우지 않은 잎은 그 타입의 0 으로 두고 `materialize.param_defaulted` 에 적는다. 실제로 기본값이 들어간 잎은 모두 string·bytes 다.
     - 쓰이지 않은 케이스 경로는 `param_unused` 에 적는다. 162 케이스 모두 0 이다.
   - storage 참조 파라미터.
     - 하네스에 같은 타입의 상태변수 `__s<i>` 를 두고 그것을 넘긴다.
     - fields 는 하네스 storageLayout 으로 푼다. 생성기와 같은 `storage_paths.resolve` 를 읽기만 한다.
     - 케이스가 적지 않은 칸(mapping 파라미터의 내용 등)은 0 이다.
     - storage 참조를 받는 **public/external 라이브러리 함수**(BorrowLogic.executeRepay)는 하네스가 `Lib.f(__s0, …)` 를 부른다. solc 가 링크된 라이브러리로 DELEGATECALL 하므로 storage 는 하네스 것이 된다.
     - 이 시범의 케이스에는 `location`(대상 상태를 가리키는 storage 참조)이 하나도 없다. 그런 케이스가 오면 `storage_location_param` 으로 멈춘다.
   - 외부 라이브러리 링크. 생성 코드의 `linkReferences` 를 따라 필요한 라이브러리를 먼저 배포하고(재귀) 자리를 채운다. 링크한 수는 `libraries_linked` 에 적는다.
2. **단계별 통과**(100 함수 · 182 케이스).
   - H1 99 함수, H2·H3·H4 각각 90 함수.
   - 네 단계를 모두 통과한 것은 162 케이스다(§8 의 72 함수 · 131 케이스에서 늘었다).
3. **남은 실패 10 함수 · 20 케이스.** 모두 하네스로 풀 수 없는 사유다.
   - 생성자 revert 9 함수 · 18 케이스. ArthPool 은 라이브러리를 링크한 뒤 생성자에서 막힌다. PrimitiveEngine 4 함수는 생성자가 배포자를 팩토리로 보고 호출한다.
   - 구현이 빠진 추상 계약 1 함수 · 2 케이스(CToken.seizeInternal).
4. **종료 양상**(통과 162 케이스).
   - normal 75, revert 75, panic 12(0x11 5 · 0x21 4 · 0x01 2 · 0x32 1).
   - 새 panic 0x21 4 케이스는 BorrowLogic.executeRepay 다. 케이스가 `params.rateMode = 140` 을 주고, 소스가 그것을 멤버 3 개짜리 enum 으로 바꾼다(`DataTypes.InterestRateMode(params.rateMode)`). 하네스 오류가 아니라 정수 기본값이 enum 변환에 들어간 결과다. 생성기의 C0·C2 규칙이 enum 변환 대상 정수를 따로 다룰지는 구현 세션이 판단할 일이다.
   - 기인: target 67, target_on_env_value 20(그중 강한 근거 8), environment 0.
5. **E1·E2.** guard_revert 는 34 케이스다.
   - C0: 90 중 normal 50, E1 실패 8, E2 실패 22 → **C0 E2 실패율 24.4 %**. §8 의 27.8 % 와 같은 결론이다(기준 50 % 미만).
   - C2: 61 중 normal 20, E1 실패 5, E2 실패 23(37.7 %). C3: 11 중 normal 5, E2 실패 2.
   - 모든 입력이 E2 실패인 함수는 15/90 이다.
6. **경로 다양성.**
   - 함수당 입력 수: 1 개 40, 2 개 32, 3 개 14, 4 개 4.
   - 함수당 서로 다른 경로 수: 1 개 58, 2 개 31, 3 개 1.
7. **환경.**
   - 기본 EnvMock 26 케이스, CG2 mock 29 케이스. CG2 수신자 주소가 없는 줄이 있는 케이스는 14(대부분 Aave — 수신자가 `reserveCache.…` 같은 지역값).
   - immutable 패치 12 케이스. 케이스 `code_refs` 와 위치가 어긋난 것은 0.
   - private 패치 11, 라이브러리 링크 9, storage 참조 파라미터 11 케이스.
8. **same_cell.** 통과 케이스 중 same_cell 이 적힌 것은 13 이다. 충돌로 멈춘 것은 전체 0 이다.
9. **칸 완전성 — SLOAD 대조.** 케이스 칸 밖의 쓰이지 않은 slot 을 읽은 케이스는 24(full 8, partial 16)다. full 8 케이스는 §8-9 와 같은 목록이다. 새로 통과한 함수에서 full 이 늘지 않았다.
10. **engine_error 17 케이스** 가운데 16 이 baseline 에서 끝까지 실행됐다. 남은 1 은 생성자 revert 함수에 속한다.

## 10. d2-a.4 케이스로 다시 실행 (2026-12-10)

하네스 코드는 고치지 않았다. 형식이 d2-a.1 과 같아서 그대로 읽혔다. 결과는 `results/exec/pilot_v2_100_a4.jsonl` 에 있다(§9 결과 `pilot_v2_100.jsonl` 은 비교용으로 남긴다).

1. **단계 통과는 §9 와 같다.** 90 함수 · 162 케이스가 통과했고, 실패는 생성자 revert 18 · 추상 계약 2 케이스다.
2. **칸 완전성.** 27-17 에 따라 `unsupported` 를 따로 센다.
   - 케이스 칸 밖의 쓰이지 않은 slot 을 읽은 케이스는 19(partial 11, unsupported 8)다.
   - **full 은 0 이다.** §8·§9 의 "full 인데 칸 밖을 읽음" 8 케이스는 모두 unsupported 로 옮겨졌다.
3. **구현 세션이 바뀌었다고 한 함수.**
   - grantRole C0: 케이스 칸이 7 에서 8 로 늘었다. 칸 밖 읽기가 1 에서 0 이 됐고, 종료가 revert(110 행)에서 normal 로 바뀌었다(문장 5 → 12).
   - Tribe.transferFrom: 칸이 하나씩 늘었다. 칸 밖 읽기는 C2a·C2b·C3 에서 1 → 0 이고, C0 에는 1 이 남았다.
     종료는 다음처럼 바뀌었다.
     - C0: 같은 줄(374)에서 revert 하지만 지나간 문장이 8 → 26 이다.
     - C2b: 316 행 revert 다.
     - C3: normal 이다.
     세 케이스 모두 본문에 더 깊이 들어갔다.
   - ve._mint(3 → 4), ve.merge(16 → 18), ERC721Enumerable._removeTokenFromOwnerEnumeration(2 → 3), Consideration.fulfillAdvancedOrder(1 → 2): 칸은 늘었지만 실행 경로와 종료는 같다.
   - ERC721Enumerable._removeTokenFromOwnerEnumeration C0 는 아직 칸 밖 읽기 1 이 남았다(partial).
4. **종료 양상.** normal 77, revert 73, panic 12. 기인은 target 65, target_on_env_value 20 이다. C0 · C2 · C3 의 E1 · E2 실패 수는 §9 와 같다(C0 E2 실패 22/90).

## 11. d2-a.6 케이스로 다시 실행 (2026-12-10)

하네스 코드는 고치지 않았다. 새 필드(`unfilled[].code`·`by`, state 줄의 `reinstantiate`)를 읽는 데 문제가 없었다. 결과는 `results/exec/pilot_v2_100_a6.jsonl` 에 있다(270.8 s, 직렬).

1. **단계 통과는 §10 과 같다.** 90 함수 · 162 케이스가 통과했다. 실패는 생성자 revert 18 · 추상 계약 2 케이스다.
2. **완전성 표시가 바뀌었다.** 182 케이스 중 full 115 · partial 50 · unsupported 17 이다(d2-a.4 는 105 · 60 · 17). partial → full 로 바뀐 것은 다음 케이스들이다.
   - AOC_BEP.updateUserInfo, Comptroller.getAccountLiquidity, ERC1155.balanceOfBatch
   - ERC721Enumerable._addTokenToOwnerEnumeration 2 케이스
   - Keep3rV2OracleFactory.work
   - ve._transferFrom 4 케이스
3. **칸 밖 읽기.** 케이스 칸 밖의 쓰이지 않은 slot 을 읽은 케이스는 19 에서 14(partial 6, unsupported 8)로 줄었다.
   - **full 은 계속 0 이다.** 새로 full 이 된 케이스들도 실제 실행에서 칸 밖을 읽지 않았다.
   - 줄어든 곳: AOC_BEP.updateUserInfo 6 → 0, ERC1155.balanceOfBatch 3 → 0, Payments.activePaymentBalances 3 → 0, Keep3rV2OracleFactory.work 1 → 0, ERC721Enumerable._removeTokenFromOwnerEnumeration C0 1 → 0.
   - 남은 partial 6 케이스와 그 케이스의 unfilled 사유는 다음과 같다. 모두 baseline 이 그 칸을 0 으로 실행한 것이다.
     - RBAC.hasRole C0: tool(dynamic_bytes, engine_rejected)
     - WithdrawalLocks.unlock C0: generator(local_index, whole_mapping), tool(storage_ref_no_location)
     - SushiToken.delegateBySig 2 케이스: generator(local_index, whole_mapping), tool(dynamic_bytes)
     - Pool.getUserAccountData C0: generator(whole_mapping), 칸 밖 3
     - Tribe.transferFrom C0: generator(whole_mapping), 칸 밖 3
4. **실행 경로가 바뀐 케이스.**
   - Tribe.transferFrom C0: revert → normal 이다. 지나간 문장이 26 → 40 으로 늘었다. 더 깊이 들어가면서 칸 밖 읽기가 1 → 3 이 됐다(whole_mapping 칸).
   - Keep3rV2OracleFactory.work C0: 같은 revert 지만 문장 7 → 13 이다.
   - Payments.activePaymentBalances C0: 문장 16 → 19 다.
   - 나머지 바뀐 케이스(GovernorAlpha·GovernorBravo·ve.merge·AOC_BEP.transferFrom 등)는 칸만 늘었고 경로는 같다.
5. **칸이 줄어든 곳 하나.** ve._mint 3 케이스의 칸이 4 → 3 이다. 두 판 모두 실행에서 칸 밖 읽기가 0 이다. 빠진 칸은 읽기 전에 쓰이는 칸으로 보인다(I33 "쓰기만 하는 경우" 수정과 맞는다). 입력 의미에는 영향이 없다.
6. **종료 양상.** normal 78, revert 72, panic 12. 기인은 target 64, target_on_env_value 20 이다. C0 E2 실패는 21/90(23.3 %)이다.

## 12. d2-a.9 케이스로 다시 실행 + 미지원 사유 필드 옮기기 (2026-12-11)

결과 `evaluation/baselines/harness/results/exec/pilot_v2_100_a9.jsonl`·`.log`, 비교 대상 §11(`pilot_v2_100_a6`). 로그 B-2026-12-11-06·07.

1. 하네스 변경. 결과 레코드에 케이스의 `unsupported_reason`·`unsupported_detail`·`engine_check.kind` 를 그대로 옮긴다(`case_v2._case_rec`). `engine_check.status` 는 전부터 옮기고 있었다. 하네스 예외 경로 레코드도 같은 머리를 갖는다.
2. 케이스 수. 182 → 196. 늘어난 14 개는 모두 CR 케이스이고 a6 에만 있던 케이스는 없다. 실행까지 간 케이스는 175/196. 실패 21 은 ctor_revert 19(§11 의 18 + Tranche.prefundedDeposit#CR)와 abstract_unimplemented 2 로, 종류는 §11 과 같다.
3. completeness. full 127, partial 42, unsupported 27(yul 16, library_storage_param 11). 엔진 미지원 27 중 26 이 하네스에서 실행된다. library_storage_param 11 은 전부 실행되고, yul 16 중 15 가 실행된다(남은 1 은 RewardsManager#C3 로, 미지원과 무관한 ctor_revert). 즉 이 묶음은 비교표에서 "엔진 미지원 · 실행 가능" 으로 따로 세어야 한다.
4. 종료·원인. normal 81, revert 82, panic 12. target 72, target_on_env_value 22. C0 E2 실패 21/90 으로 §11 과 같다.
5. 공통 케이스에서 바뀐 것. completeness 만 바뀐 것: BorrowLogic.executeRepay ×4·Counters.decrement ×3·EnumerableMap._get·UserConfiguration.getIsolationModeState·WithdrawalLocks.unlock 이 partial → unsupported(사유 재분류, 실행 결과는 같음), Tribe.transferFrom ×4 가 partial → full. 실행이 바뀐 것: Pool.getUserAccountData#C0 가 normal → revert(GenericLogic.sol:176, target_on_env_value). 케이스 칸이 4 → 13 으로 늘면서 환경 주소 값이 채워져 외부 호출 쪽에서 되돌아간다. 입력이 풍부해져 생긴 변화이고 하네스 문제는 아니다.
6. 케이스 칸 밖 SLOAD. 15 케이스(unsupported 9, partial 5, full 1). full 인 1 건은 Tribe.transferFrom#C0 의 두 slot 이다. 두 slot 은 처음 읽을 때 값 0 이고 바로 뒤에 같은 slot 에 0x112a880 이 쓰인다. 소스는 `checkpoints[delegatee][nCheckpoints] = Checkpoint(blockNumber, newVotes);`(Tribe.sol:350)이고 Checkpoint 는 uint32 + uint96 이 한 slot 에 묶인 구조체다. 묶인 slot 에 쓰면 컴파일러가 나머지 비트를 보존하려고 먼저 SLOAD 한다(read-modify-write). 이 읽기 값은 의미상 입력이 아니므로 엔진이 칸으로 내지 않은 것이 맞다. 계약 위반이 아니라 하네스 지표의 거짓 양성이다. 다만 지금 지표는 이를 구별하지 못하므로, "full 이면 칸 밖 읽기 0" 을 주장하려면 지표를 고쳐야 한다(B-07, 승인 대기). a6 에서 칸 밖이던 세 번째 slot(0xb7bd…)은 이번에 케이스 칸에 들어왔다.

## 12-정정. manifest 기준으로 다시 실행 (2026-12-11)

§12 의 숫자에는 구현 세션이 지웠어야 할 d2-a.8 CR 파일 14 개가 섞여 있었다. 원인은 하네스가 cases_v2 폴더의 파일을 모두 읽었기 때문이다(manifest 를 보지 않았다). 구현 세션이 그 파일들을 지웠고(I-2026-12-11-07), 하네스도 manifest 의 cases 목록만 읽도록 고쳤다(B-08). 결과는 `pilot_v2_100_a9m.jsonl`·`.log` 이고 §12 의 `pilot_v2_100_a9` 는 대체된다.

1. 182 케이스(manifest d2-a.9, 밖 파일 0)에서 175 가 아니라 162 가 실행된다. 실패 20 은 ctor_revert 18·abstract_unimplemented 2 로 §11 과 같다.
2. completeness full 119, partial 36, unsupported 27(yul 16, library_storage_param 11) — manifest summary 와 같다. 미지원 27 중 26 이 실행된다는 §12-3 은 그대로다.
3. 종료 normal 77, revert 73, panic 12. 원인 target 64, target_on_env_value 21. C0 E2 실패 21/90.
4. 칸 밖 SLOAD 14 케이스(unsupported 9, partial 4, full 1). full 1 은 여전히 Tribe.transferFrom#C0 의 두 slot 이다.
5. Tribe 확인 재실행(`results/exec/tribe_rmw_check.py`). 두 slot 에 0xabab…ab(256 비트)를 넣고 C0 를 다시 돌렸다. exit(normal)·반환값(1)·path_sig(7be26fab83e428ae)·실행 문장 40 개가 넣기 전과 모두 같다. 쓴 뒤 다시 읽은 값의 위쪽 비트에 넣은 값이 남아 있어, 첫 읽기가 묶인 slot 의 나머지 비트를 보존하는 read-modify-write 임이 직접 확인된다. 따라서 이 건은 계약 위반이 아니라 지표의 거짓 양성이다. 지표 수정은 아직 하지 않았다.

## 13. 칸 밖 읽기 판정: 값 바꿔 다시 실행 (2026-12-11)

결과는 `results/exec/pilot_v2_100_a9p.jsonl`·`.log` 이고 로그 항목은 B-2026-12-11-11 이다. 원래 지표 `sload_summary.target_not_in_case_unwritten` 은 그대로 두고, 판정을 새로 더했다.

1. 판정 방법(`case_v2.perturb_out_of_case`). 원 지표에 걸린 slot 마다 그 slot 하나만 1 또는 0xab…ab 로 바꾸고, 같은 호출을 다시 추적한다. 비교하는 것은 exit, panic 코드, 반환값, path_sig, 문장 목록과 방문 수다. 두 값에서 모두 같으면 effect=false 이고, 하나라도 다르면 effect=true 다. 끝나면 slot 을 원 실행에서 읽은 값으로 되돌린다. 레코드 필드는 `out_of_case_perturb` 이다.
2. 위치 기록. SLOAD 마다 문장 위치(`stmt`)와 `next_sstore` 를 남긴다. `next_sstore` 는 같은 storage 의 다음 SSTORE 가 같은 slot 인가, 같은 문장인가를 적는다. 판정에는 쓰지 않는다. 이 모양은 `x.f += v` 에서도 똑같이 나오기 때문이다(VERIFY_B-09 §5).
3. 가스 상한. 섭동 실행의 가스 상한은 max(원 실행 가스 × 4, 30 만)이다. 처음에는 상한 없이 돌렸는데, History.find 의 칸 밖 slot 이 길이 칸이라 0xab…ab 를 넣자 추적이 RPC 60 초를 넘었다. 이어 slot 을 되돌리는 호출도 시간 초과로 실패해 함수 전체가 harness_error 가 됐다. 상한을 두면 같은 결과의 실행은 가스도 비슷하게 쓴다. 따라서 상한에 걸려 결과가 달라지면 그것도 effect=true 로 판정한다. 시도 중 추적이 실패하면 `diff = ["trace_error"]` 로 기록하고 effect=true 로 둔다. 이번 실행에서는 그런 시도가 0 회였다.
4. 결과. 원 실행 결과(exit·path_sig·문장·원 지표)는 182 케이스 모두 a9m 과 같다. 칸 밖 읽기는 14 케이스, 27 slot 이고 그중 effect=true 는 11 slot 이다.
   - full 1 케이스(Tribe.transferFrom#C0): effect=false. 두 slot 모두 첫 읽기가 Tribe.sol:350 이고, 다음 SSTORE 가 같은 slot·같은 문장이다.
   - partial 4 케이스: 모두 effect=true. RBAC.hasRole, SushiToken.delegateBySig ×2, Pool.getUserAccountData 다. 엔진이 칸이 빠졌음을 이미 partial 로 알린 케이스들이다.
   - unsupported 9 케이스: 4 개가 effect=true 다. History.find, LockingVault.withdraw, VestingVault.getGrant, PrismProxy.proxyAdmin 로 모두 yul 미지원이다. 나머지 5 개(VotingPower ×4, WithdrawalLocks.unlock)는 effect=false 다.
   - 위치 모양이 RMW 꼴(다음 SSTORE 가 같은 slot·같은 문장)인 slot 은 12 개이고, 그중 effect=true 는 0 개다. 반대로 RMW 꼴이 아니면서 effect=false 인 slot 도 있다(VotingPower.sol:366·396). 위치 모양만으로는 판정을 대신할 수 없다는 뜻이다.
5. 계약 주장. 이 파일럿에서 completeness=full 인 케이스는 실행 결과에 영향을 주는 칸 밖 읽기가 0 개다. 원 지표로는 1 케이스(Tribe)였다. 논문에는 두 값을 함께 쓴다. 한계는 두 값을 시도한 결과이지 모든 값에 대한 증명이 아니라는 점이다.
6. 회귀. 지금 코드로 S0 와 synthetic 검사를 다시 돌렸고 둘 다 PASS 다. 콘솔 출력은 처음으로 파일로 남겼다: `results/exec/s0_check.log`(OK 26, FAIL 0), `results/exec/synthetic_check.log`(OK 71, FAIL 0).

## 14. 칸 밖 읽기 판정에 storage 쓰기·이벤트 비교 추가 (2026-12-11)

결과는 `results/exec/pilot_v2_100_a9q.jsonl`·`.log` 이고, §13 의 a9p 를 대체한다. 로그 항목은 B-2026-12-11-13 이다.

1. 바꾼 점.
   - 비교 대상에 storage 쓰기를 더했다. (주소, slot, 값) 순서열로, structLog 의 SSTORE 스택에서 읽어 `sstore_seq` 에 남긴다.
   - 이벤트도 더했다. (주소, topics, data) 순서열을 callTracer `withLog` 로 받는다(`exec_record.trace_logs`).
   - 섭동한 slot 자신에 대한 쓰기는 비트 단위로 비교한다(`_writes_same`). 두 실행의 쓴 값이 다른 비트가 모두 다음을 만족하면 같다고 본다: 쓰기 직전 값이 두 실행에서 다른 비트이고, 두 실행 모두 그 비트를 직전 값 그대로 보존했다.
   - 시도 값에 모든 비트가 1 인 값을 더해 세 개(1, 0xab…ab, 2^256−1)가 됐다. 시도마다 `hit_gas_cap` 을 남긴다.
2. 모든 비트 1 을 더한 이유. 첫 시험에서 비트 규칙이 덧셈에 속았다. VotingPower.sol:330 `amount = amount + t` 에서 원래 값 0 을 1 로 바꾸면, t 가 짝수일 때 결과가 t|1 이라 "보존 비트만 다름"으로 보인다. 0xab…ab 도 t 와 겹치는 비트가 없으면 자리올림이 생기지 않아 똑같다. 모든 비트가 1 이면 0 아닌 값을 더할 때 자리올림이나 overflow 를 피할 수 없다. 그래도 :331 은 1 과 0xab…ab 에서는 여전히 같다고 나오고, 2^256−1 에서만 잡힌다(overflow panic). 비트 규칙은 값의 우연에 기대므로 시도 값을 늘린 것은 완화일 뿐이다.
3. 결과. 원 실행은 182 케이스 모두 a9m 과 같다. 칸 밖 읽기는 14 케이스, 27 slot 이고 그중 effect=true 는 16 slot 이다(a9p 는 11).
   - full 1 케이스(Tribe#C0): effect 0.
   - partial 4 케이스: 모두 effect.
   - unsupported 9 케이스: 6 케이스가 effect 다. a9p 의 넷에 VotingPower._stake#C0 와 #C2a 가 더해졌다.
   - a9p → a9q 에서 판정이 바뀐 것은 다섯 slot 으로, 모두 false → true 다. _stake#C0 의 :366·:330·:331, _stake#C2a 의 :330·:331 이다. 검증 세션이 짚은 거짓 음성이 모두 잡혔다.
   - trace_error 는 0 회다. 가스 상한에 닿은 시도는 6 회로, SushiToken.delegateBySig ×2 와 History.find 에서 0xab…ab·2^256−1 을 넣었을 때다. 세 slot 은 모두 상한과 무관하게 1 에서도 이미 effect 다.
4. effect=false 로 남은 11 slot.
   - RMW 꼴 8 개: Tribe:350 ×2, VotingPower:399·400 ×5, WithdrawalLocks:32.
   - Pool GenericLogic:176 1 개.
   - _stake#C2a:366 1 개: 그 뒤 `_writeCheckpoint` 에서 어차피 revert 하므로 값이 결과에 닿지 않는다.
   - VotingPower:396 1 개. 이 slot 은 `checkpoints[...][n-1].fromBlock == blockNumber` 분기의 조건 값이다. 시도한 세 값이 blockNumber 와 같지 않아 같은 분기로 갔을 뿐, 특정 값에서는 분기가 바뀌는 진짜 입력이다. 섭동 판정의 근본 한계다. 같음 비교처럼 특정 값에서만 결과가 바뀌는 읽기는 시도 값이 그 값을 맞히지 않으면 놓친다.
5. 계약 주장의 현재 형태. 이 파일럿에서 completeness=full 인 케이스는 칸 밖 읽기 1 케이스(Tribe)다. 반환·경로·이벤트·storage 쓰기 기준으로, 세 시도 값에서 결과에 영향이 없다. 그 두 slot 은 묶인 구조체의 두 멤버를 모두 덮어쓰는 대입(350 행)의 read-modify-write 다. 한계는 4 의 VotingPower:396 사례처럼 시도 값이 맞히지 못한 특정 값은 판정하지 못한다는 것이다.
6. 회귀. 지금 코드로 S0·synthetic 이 PASS 다(FAIL 0, `s0_check.log`·`synthetic_check.log` 를 갱신했다).
