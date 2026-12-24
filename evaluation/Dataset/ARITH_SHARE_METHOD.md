# 닿는 코드에 산술이 있는 함수의 몫 — 재는 방법 (B-2026-12-15-321–327)

이 문서는 "선정 함수 가운데, 실행이 지날 수 있는 코드에 산술 연산이 있는 함수가 얼마인가" 를 잰 방법을 한곳에 적는다.
계산은 `evaluation/Dataset/arith_share.py` 하나가 하고, 엔진·anvil·forge 는 쓰지 않는다(solc 로 AST 만 뽑는다).
사용자 요청 2026-12-23 "나로 한번 뽑아보기나 할까?", 범위 "2653개에 대해서만"(검증 세션 전달). 논문에 쓸지는 사용자가 정한다.

## 1. 대상

1. 대상은 평가 데이터셋의 선정 함수 **2,653** 개다. `evaluation/Dataset/target_functions.json`
   (sha256 64d7338c3468f2d0b2819c029b0d945549e05086e9463a08bb0a7d0d3d4be92e, DATASET_SELECTION §8.5-4 의 동결본)에서
   `stage == "selected"` 인 파일 415 개의 `selected == true` 인 함수다.
2. 나눔은 데이터셋의 것을 그대로 쓴다. 계층 T1 1,608 · T2 1,045, 선정 갈래 structural 2,467 · operation 186(DATASET_SELECTION §4.2).
3. 후보 4,360 전체의 몫은 내지 않는다(사용자 "전체 4,360개의 수는 필요 없을거 같고"). 다만 아래 5 절의 멈춤 검사는 415 파일의 후보 함수 4,153 개 전부에 건다.

## 2. 산술의 정의

1. **넣는 것.** 이항 `+ - * / % **`, 복합 대입 `+= -= *= /= %=`, 단항 `++ -- -`. `unchecked` 블록 안의 것도 넣는다.
2. **빼는 것.**
   - 시프트 `<< >> <<= >>=`. 선정 규칙(DATASET_SELECTION §4.2-3 (B))은 시프트를 산술로 세지만 여기서는 뺀다. 이 차이로 함수 12 개가 빠진다(4 절 1).
   - 컴파일 시점 상수 부분식. 리터럴·constant 변수·`type(T).min/max` 만으로 된 식(`10**18`, `-2**127`)이다. 판정은 선정 규칙과 같은 `select_functions._is_const_expr` 다. 엔진에서도 단일 값이라 구간 연산을 거치지 않는다.
   - Yul(inline assembly) 안의 `add`·`mul` 등. 어셈블리는 "못 보는 코드"로 따로 센다(6 절).
   - 오류 문구 자리(require 의 글, revert 와 사용자 오류의 인자) 안의 산술은 **센다**. 엔진이 문구 식과 그 안 호출의 인자를 계산하기 때문이다(3 절 3). 문구 자리의 산술을 뺀 수는 대조 행 `reach_engine_nomsg_all` 로만 낸다(B-329 에서 바로잡음, 10 절).
3. **넣지만 선정 규칙과 다른 것.** `emit` 문 안의 산술은 실행되므로 넣는다. 선정 규칙은 `emit` 을 빼므로 이 차이로 함수 2 개가 더해진다.
4. 세는 것은 **있음/없음**이다. 주 수치는 "산술이 하나라도 있는 함수"의 수이고, 산술의 개수는 함수별 행에만 있다.
5. 입력 의존 산술(`input_dep`)도 함께 낸다. 이것은 어림이다. 판정은 `select_functions.Taint` 그대로이고, 함수·modifier 마다 따로 한다. callee 안에서는 callee 의 파라미터·비상수 상태변수·`msg`/`block`/`tx` 가 입력이며, 부른 쪽의 입력이 실제로 흘러가는지는 보지 않는다. 그래서 주 수치는 `input_dep` 가 아니라 산술 있음이다.

## 3. 범위와 폐포

1. **세 범위(누적).**
   - `self`: 대상 함수 본문.
   - `self+modifier`: 여기에 대상 함수에 붙은 modifier 본문을 더한다. modifier 가 부르는 함수는 넣지 않는다.
   - `reach`: 여기에 거기서 닿는 정의 전부를 전이적으로 더한다. 거쳐 간 모든 함수의 modifier 도 넣는다.
2. "닿는다"는 **정적 호출 그래프**로 정한다. 어떤 입력에서 그 호출이 실제로 실행되는지(분기 조건)는 보지 않는다. 9 절 1 을 보라.
3. **폐포 셋.** 셋 다 수를 내고, 주 수치는 engine 이다.
   - `static`: 선정 파이프라인의 폐포(`compile_survey.survey_function`) 그대로다. 내부·library·상속 호출(CG1)의 `referencedDeclaration` 이 가리키는 본문 있는 정의를 따라간다. free function(CG4)은 따라가지 않는다. 크기가 `target_functions.json` 의 `reached_defs` 와 같아야 한다(5 절 검사 3).
   - `dispatch`: 실행 디스패치를 따른다. 대상 함수가 속한 컨트랙트 M 의 C3 선형화로 virtual 을 푼다.
     - 내부 호출·`this` 호출·modifier 는 M 의 선형화에서 본문 있는 첫 재정의로 푼다.
     - `super` 는 호출이 든 함수의 소유 컨트랙트 다음부터 찾는다.
     - `B.f`·library 호출은 정적으로 둔다. free function 도 따라간다.
     - 대상이 library 함수거나 free function 이면 M 이 없어 static 과 같다.
     - 엔진의 디스패치 규칙(`test_dispatch_slots`)과 같은 뜻이다.
   - `engine`: dispatch 에 엔진의 오류 문구 규칙(DECISIONS C-45 의 예외, `Interpreter/Engine.py` `_message_only`)을 더한 것이다.
     - 문구 자리: require 의 둘째 인자부터, 내장 `revert(...)` 의 인자, `revert E(...)` 의 인자. 엔진이 `_in_message` 를 켜는 자리와 같다(Engine.py 160 행 근처, CallOnce.py 206 행 근처).
     - 그 안의 호출 가운데 callee 가 view·pure 이고, memory(또는 string·bytes) 파라미터에 부른 쪽의 memory(또는 상태변수가 아닌 string·bytes) 변수가 닿지 않는 것은 본문을 따라가지 않는다. 엔진도 이런 호출은 본문을 실행하지 않고 반환을 모름으로 둔다.
     - 그 밖의 문구 안 호출은 엔진처럼 따라간다.
     - 문구 식 자체와 그 안 호출의 인자에 쓴 산술은 센다. 엔진이 계산하기 때문이다: `Engine._execute_cond` 가 require 의 글을 `CallOnce.settle` 로 실행하고, 호출 마디는 인자 값을 먼저 계산한 뒤 `invoke_callee` 가 `_message_only` 이면 본문만 건너뛴다. 그래서 `require(c, toStr(a + 1))` 의 `a + 1`, `revert E(a - b)` 의 `a - b`, `require(c, string(abi.encodePacked(a + 1)))` 의 `a + 1` 은 세고, `toStr` 의 본문은 세지 않는다. checked 산술이면 넘침 되돌림도 엔진이 본다.
     - 대조 행 `reach_engine_nomsg_all` 은 같은 폐포에서 문구 자리의 산술까지 뺀 것이다. B-325 판의 주 수치가 이것이었고, 엔진보다 좁아서 B-329 에서 대조 행으로 내렸다.
4. **주 수치가 engine 인 까닭.** 이 몫이 말하려는 것은 "도구가 구간으로 보여 줄 산술이 있는 함수"다.
   - 엔진이 실행하지 않는 문구 함수의 산술을 세면 그 뜻에서 벗어난다. 예로 `uint2str` 의 자릿수 고리나 OZ `toHexString` 이 있다.
   - 검증 세션의 표본(Borrowable.unlockAssetInternal)이 이 꼴을 찾았고(VERIFY_B-2026-12-15-321 4 절), 그래서 engine 폐포를 두었다(B-325).
   - dispatch 와 static 은 대조 행으로 남긴다.

## 4. 결과 (r4, 2026-12-23 21:56–21:58 — B-329 판 스크립트)

선정 2,653 가운데 산술이 있는 함수의 수(몫 %)다.

**B-329 의 고침이 수를 바꾸지 않았다(r4).** 고친 주 수치 `reach_engine` 과 대조 행 `reach_engine_nomsg_all`(B-325 판의 engine)은 2,653 함수 모두에서 산술의 개수까지 같다. 선정 함수의 engine 폐포 안 어느 정의에도 문구 자리에 직접 쓴 산술이 없다는 뜻이다. r4 의 나머지 열·행도 r3 와 같다(같은 이름끼리, 함수별 행 2,653 줄의 칸 차이 0).

| 범위 | 전체 2,653 | structural 2,467 | T1 1,608 | T2 1,045 |
|---|---|---|---|---|
| self | 1,018 (38.4) | 836 (33.9) | 445 (27.7) | 573 (54.8) |
| self+modifier | 1,019 (38.4) | 837 (33.9) | 446 (27.7) | 573 (54.8) |
| reach static | 1,767 (66.6) | 1,585 (64.2) | 1,014 (63.1) | 753 (72.1) |
| reach dispatch | 1,767 (66.6) | 1,585 (64.2) | 1,014 (63.1) | 753 (72.1) |
| **reach engine (주 수치)** | **1,735 (65.4)** | **1,553 (63.0)** | **989 (61.5)** | **746 (71.4)** |
| 대조: reach engine, 문구 자리 산술도 뺌(`reach_engine_nomsg_all`, B-325 판) | 1,735 (65.4) | 1,553 (63.0) | 989 (61.5) | 746 (71.4) |

1. **선정 규칙과의 대조.** 선정 json 의 `arith_ops > 0` 은 1,028 이다. 여기서 시프트만 있는 함수 12 개를 빼고 emit 안에만 산술이 있는 함수 2 개를 더하면 self 1,018 이 된다(출력 `self_reconcile`).
2. **선정 규칙의 영향.** operation 186 은 산술이 있어서 뽑힌 함수라 몫을 부풀린다. 이 함수들은 시프트로만 뽑힌 4 개를 빼고 182 개 모두 산술이 있다. 그래서 선정 규칙의 영향을 뺀 수는 structural 2,467 의 행이다: engine 1,553 (63.0%).
3. **static 과 dispatch.** 폐포가 다른 함수는 66 개인데, 산술 있음의 답이 다른 함수는 0 개다. 폐포의 가장 큰 크기는 셋 다 49 다.
4. **dispatch 와 engine.**
   - engine 에서 산술 있음을 잃은 함수는 32 개다(T1 25 · T2 7, 모두 structural). 얻은 함수는 0 개다.
   - 컨트랙트별로는 ACLManager 13, AccessControl 6, Controller 4, Pool 4, TimelockController 2, Borrowable 2, AccessControlEnumerable 1 이다.
   - 건너뛴 문구 안 호출은 175 자리(69 함수), 따라간 문구 안 호출은 1 자리(1 함수)다. `input_dep` 기준으로는 34 개를 잃는다.
   - 잃는 것은 모두 건너뛴 문구 함수의 본문 안 산술 때문이다. 문구 자리에 직접 쓴 산술로 답이 바뀐 함수는 0 이다(r4 `nomsg_change` 의 `reach_engine->reach_engine_nomsg_all` lost·gained 0).
5. **입력 의존 산술이 있는 함수.** engine 1,637 (61.7%), structural 1,455 (59.0%), dispatch 1,671 (63.0%)이다.

## 5. 멈춤 검사 (어긋나면 수를 내지 않는다)

`arith_share.py` 는 415 파일을 선정 파이프라인과 똑같이 다시 만든다. `select_functions.run_target` → `normalize` → `compile_survey.pick_solc` 순서이고, solc 버전이 json 의 기록과 다르면 그 파일에서 멈춘다. 그 뒤 후보 함수 4,153 개 전부에 다음을 건다. r3 의 값은 모두 0 이고 `checks_ok = true` 다.

1. 다시 만든 후보 함수 집합이 json 과 `definition_id` 로 1:1 이다(`only_json` 0, `only_rebuilt` 0, `file_failures` 0).
2. `select_functions.features` 를 다시 돌린 값이 json `features` 와 같다(`features_mismatch` 0).
3. static 폐포의 크기가 json `reached_defs` 와 같다(`reached_defs_mismatch` 0). 아울러 이 문서의 static 폐포와 survey 폐포의 크기가 같다(`static_closure_vs_survey_mismatch` 0).
4. 산술 세기를 선정 규칙(시프트 포함·emit 제외)으로 돌리면 json `arith_ops`·`arith_input_dep` 와 같다(`arith_rule_mismatch` 0).

검사 1–4 는 "이 스크립트가 데이터셋과 같은 AST·같은 함수·같은 산술 판정 위에서 센다"는 것을 보인다. 그 위에서 바꾼 것은 2 절의 정의와 3 절의 폐포뿐이다.

## 6. 못 보는 코드와 한계

1. **세지 못하는 코드.** 다음 코드 안의 산술은 세지 못한다. 그래서 주 수치는 **아래 한계**다.
   - 외부 호출(CG2·CG3: 다른 컨트랙트의 코드, interface 호출, 저수준 call).
   - `new` 로 컨트랙트를 만드는 호출(생성자 코드, 출력 이름 `other_call:new_contract`).
   - 함수 포인터 호출(`other_call:function_pointer`).
   - 본문 없는 CG1 대상(interface·abstract 선언).
   - inline assembly.
2. engine 폐포에서 산술이 없는 함수는 918 개다. 그 까닭은 겹쳐 셀 수 있다.
   - 못 보는 코드가 없는 함수 389
   - 외부 호출 435
   - inline assembly 168
   - `new` 로 컨트랙트 만들기 16(함수 포인터 0)
   - 본문 없는 CG1 대상 15
3. **위 한계.** 못 보는 코드가 있는 529 개(= 918 − 389)가 모두 산술을 지난다고 치면 1,735 + 529 = **2,264 (85.3%)** 다. dispatch 로는 1,767 + 520 = 2,287 (86.2%)이다.
4. 참고로 2,653 전체에서 못 보는 코드가 하나라도 있는 함수는 다음과 같다(겹침). 외부 호출 1,080, inline assembly 326, 본문 없는 CG1 85, `new` 로 컨트랙트 만들기 21, 함수 포인터 5. 못 보는 코드가 없는 함수는 1,370 이다. 이 수는 폐포에만 기대므로 B-329 에서 바뀌지 않는다.

## 7. 다시 만들기 (명령 하나)

1. **환경.** DATASET_SELECTION §8.1–8.3 과 같다: `.venv`, DAppSCAN 원천(sparse checkout), `evaluation/solc` 의 13 개 solc. 엔진 빌드(deps)는 필요 없다.
2. **명령** (저장소 루트에서):

   ```
   PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe evaluation/Dataset/arith_share.py <out.json> --rows <out.rows.jsonl>
   ```

   - 걸리는 시간은 70–170 초다. 빈 메모리가 2 GB 아래면 멈춘다.
   - 주 수치는 `<out.json>` 의 `table.selected.<묶음>.ops.reach_engine` 이다(`k`·`n`·`pct`).
   - 함수별 행은 `<out.rows.jsonl>` 에 있다. 한 줄이 함수 하나이고, `ops_gt0`·`input_dep_gt0`·`ops`·`reach_n`·`unseen_*` 를 담는다.
3. **기준 출력** r4(`evaluation/reviews/runlogs/B-2026-12-15-336/`, 스크립트 4310b8d3fa87 = B-329 판, 2026-12-23 21:56–21:58, 111 초):

   ```
   5241f9caee60c3a4b72a723916992be53eea0fe4860913468fb81e87ca3b0b41 *evaluation/reviews/runlogs/B-2026-12-15-336/arith_share_2653_r4.json
   47b2c4e1e4841f40bf27babd6a70f020b83f13c4c00fba083f854b6a2f19a4d4 *evaluation/reviews/runlogs/B-2026-12-15-336/arith_share_2653_r4.log
   ba2697ec9ed54750d2b1a119d16ab88aaa5b652825972babef68e58257348e8f *evaluation/reviews/runlogs/B-2026-12-15-336/arith_share_2653_r4.rows.jsonl
   ```

   앞 판의 기준 출력 r3(B-325 판 23d71a0c14c1, `runlogs/B-2026-12-15-321/arith_share_2653_r3.*`)와 r4 는 같은 이름의 열·행이 모두 같다. r3 의 `reach_engine` 은 r4 의 `reach_engine_nomsg_all` 이름으로 옮겨 견준다.
4. **같은지 보는 법.**
   - 행 파일은 바이트까지 같아야 한다.
   - JSON 은 `free_GB_end` 와 `time_s` 만 다를 수 있다.
   - 검증 세션이 커밋본(80f05b9)으로 다시 돌려 이것을 확인했다(VERIFY_B-2026-12-15-321 6 절).
5. **자체 시험.** `evaluation/Dataset/arith_share_selftest.py` 다(B-329 판 37 경우, 어긋남 0). 처음 판은 `runlogs/B-2026-12-15-321/selftest.py`(29 경우)에 기록으로 남아 있다.
   - 실행: `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe evaluation/Dataset/arith_share_selftest.py` — 마지막 줄이 `cases 37 mismatch 0` 이어야 한다.
   - 손으로 만든 소스 하나를 solc 0.8.38 로 AST 만 뽑아, 정의·폐포·문구 규칙의 기대값과 견준다.
   - 다루는 것: 시프트·상수식·emit, virtual·super·modifier 재정의, 기반 본문의 virtual 호출, free function, 문구 규칙 m1–m10(문구 함수의 인자 `a + 1` 은 셈, `revert E2(a - b)`, `string(abi.encodePacked(a + 1))`, message_only 가 아닌 문구 함수 `note` 는 본문을 따라감), 그리고 같은 경우의 대조 행(`reach_engine_nomsg_all`) 값.

## 8. 손 대조 기록

검증 세션이 함수별 행을 따로 다시 세고, 정규화 소스에서 함수 글을 꺼내 표본을 손으로 대조했다(VERIFY_B-2026-12-15-321 4·5 절, `verify_sample_rows.py` 시드 20261223).

1. **닿는 함수에서만 산술이 있는 표본 5 개.** 다섯 모두 맞았다.
   - MigratableFarmBSC.withdrawLocked, Citrus.mint, SafeBEP20.safeDecreaseAllowance, Comptroller.distributeSupplierComp 는 그대로 맞았다.
   - Borrowable.unlockAssetInternal 은 산술이 require 문구의 `uint2str` 안에만 있었다. 이 꼴이 engine 폐포를 두게 했고, engine 에서는 잃은 32 개 안에 든다(폐포 3 → 1, 산술 8 → 0).
2. **산술이 없고 못 보는 코드도 없는 표본 5 개.** 모두 맞았다.
3. **잃은 쪽 표본 하나 더.** ACLManager.addRiskAdmin 도 문구 안(`toHexString`)의 산술뿐인 꼴이었다.
4. 행을 다시 센 값은 보고와 같았다(B-325 판): reach_engine 1,735, 잃은 32, 얻은 0, 컨트랙트 나눔.

## 9. 이 수가 말하지 않는 것

1. **"닿는다"는 정적이다.** 폐포 안 함수에 산술이 있으면, 어떤 입력에서도 그 호출이 실행되지 않더라도 센다(분기 조건·죽은 코드를 보지 않는다).
   - 그래서 주 수치는 "못 보는 코드" 쪽으로는 아래 한계다.
   - 그러나 "실제 실행에서 산술을 지나는 함수" 쪽으로는 아래 한계라고 할 수 없다.
   - 논문에 쓸 때는 "실행이 지날 수 있는 코드(정적 호출 폐포)에 산술이 있다"고 적어야 한다.
2. **(B-329 에서 바로잡음) 문구 자리의 산술.** B-325 판은 문구 자리에 직접 쓴 산술(`require(c, string(abi.encodePacked(a + 1)))` 꼴)과 문구 함수의 인자 안 산술도 뺐다. 엔진은 이것들을 계산하므로 정한 정의(도구가 해석하는 코드)와 어긋난 결함이었다(검증 세션 판정, B-328). 지금은 세고, 뺀 판은 대조 행 `reach_engine_nomsg_all` 이다. r3 행으로 본 크기는 다음과 같다.
   - 대상 2,653 의 본문과 modifier 에서는 이 산술이 0 개다(`self`·`mod` 의 산술 수가 문구 제외 전후로 모든 함수에서 같다).
   - 폐포 크기가 같은데 산술 수가 준 함수도 0 개다.
   - 새 실행 r4 에서 고친 셈과 뺀 셈은 2,653 함수 모두 산술의 개수까지 같았다. 결함은 정의의 어긋남이었고, 이 데이터셋의 수는 바꾸지 않았다(1,735).
3. **산술의 개수와 위치는 주 수치에 들지 않는다.** 1 개만 있어도 "있음"이다.
4. **`input_dep` 는 어림이다**(2 절 5).
5. **연산자의 수를 센다.** 그 산술이 구간을 넓히는지(입력에 따라 값이 달라지는지)는 보지 않는다. 상수식만 뺐다.

## 10. 이력

- B-321: 첫 판과 selftest. B-322: 시험 실행. B-323: 전체 실행. 검증 세션이 B-323 을 통과시켰다.
- B-324: 함수별 행(`--rows`)을 더했다. 계산은 그대로다. 검증 세션이 표본을 손으로 대조했다.
- B-325: engine 폐포(C-45 문구 규칙)와 주 수치를 바꿨다. 검증 세션이 통과시켰다(B-326).
- B-327: 이 문서를 쓰고 스크립트 머리말을 고쳤다. 계산 코드는 바꾸지 않았다. 검증 세션이 통과시켰다(B-328).
- B-329: engine 폐포가 문구 자리의 산술을 세게 바로잡았다(결함, B-328). 뺀 판은 대조 행 `reach_engine_nomsg_all` 로 남겼다. selftest 를 `evaluation/Dataset/arith_share_selftest.py` 로 옮기고 경우를 더했다(29 → 37). 6 절의 "풀리지 않은 호출" 을 실제 까닭(`new`·함수 포인터)으로 나눴다. 검증 세션이 통과시켰다(B-330).
- B-336: B-329 판으로 전체 실행 r4. 주 수치 1,735(65.4%), structural 1,553(63.0%) — r3 와 같다. 고친 셈과 뺀 셈이 모든 함수에서 같다.
- 앞 판의 스크립트는 `runlogs/B-2026-12-15-321/before/arith_share_v1–v4.py`, `runlogs/B-2026-12-15-327/before/arith_share_v5.py`, `runlogs/B-2026-12-15-329/before/arith_share_v6.py` 에 있다.
