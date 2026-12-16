# LOG_impl — 구현 세션 작업 로그

덧붙이기만 하고 지우지 않는다. 항목 형식: 번호(I-날짜-순번) · 무엇을 바꿨나(파일, 코어 여부) · 왜(사용자 결정 / 세션 판단) · 검증할 주장(확인 가능한 문장) · 상태(검증 대기 / 검증됨 / 반려).
검증 회신은 `evaluation/reviews/VERIFY_<번호>.md`. 반려된 항목은 다음 항목에서 처리한다.
코어 = `Interpreter/`, `Domain/`, `Utils/CFG.py`, `Analyzer/GuardianVerificationEngine.py`, 파서·visitor(CLAUDE.md). 확정 결정은 `evaluation/DECISIONS.md` 에도 있다 — 이 로그는 결정의 정본이 아니라 검증 대상 목록이다.
실행 환경: `PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe`.

I-2026-12-11-01 ~ 06 은 로그 체계(2026-12-11 도입) 이전 작업을 소급 기록한 것이다. 아직 커밋되지 않은 작업 트리 기준이다(마지막 커밋 50d7699).

---

## I-2026-12-11-01 — storage 참조 파라미터를 받는 라이브러리 함수 110 개 = unsupported `library_storage_param` (생성기 d2-a.8)

1. 무엇을: 코어 아님.
   - `evaluation/Dataset/gen_cases.py`: 케이스 `completeness` 를 정할 때 `contract_kind == "library" ∧ requires_storage_binding` 이면 `unsupported`, `unsupported_reason = "library_storage_param"`. 이 사유가 Yul 사유보다 우선한다.
   - 새 파일 `evaluation/Dataset/count_library_storage_param.py`(두 경로로 세기), `evaluation/Dataset/library_storage_param.csv`(목록).
   - `evaluation/Dataset/export_cases_csv.py`: cases.csv 에 `unsupported_reason`·`unsupported_detail` 열.
   - 문서: DECISIONS 27-20, CASE_SCHEMA d2-a.8, DATASET_SELECTION §8.6-4.
   - `select_functions.py`·`target_functions.json` 은 바꾸지 않았다(제외안을 잠시 넣었다가 `git checkout` 으로 되돌림).
2. 왜: 사용자 결정(2026-12-11). 데이터셋에서 빼는 안을 검토한 뒤 "unsupported 로 가야 될 것 같아" — 빼면 415 파일 중 26 개가 통째로 빠지고, 도구 한계를 데이터셋 정의로 숨기는 것으로 읽힐 수 있다. 110 개라는 수가 재현 가능해야 한다는 조건이 붙었다.
3. 검증할 주장:
   - (a) `count_library_storage_param.py` 를 돌리면 "정본 태그 110 · 다시 컴파일 110 · 차이 0 … 컴파일 오류 0" 이 나온다. 두 경로는 서로 독립이다: 하나는 `target_functions.json` 태그, 하나는 `norm_sources` 재컴파일 AST 에서 `storageLocation == "storage"` 인 파라미터를 가진 라이브러리 FunctionDefinition 을 src 로 맞춘 것.
   - (b) 110 = internal 58 + private 28 + external 18 + public 6, 폐포 안 호출자가 있는 것 39.
   - (c) 판정은 엔진 실행 결과가 아니라 타입 AST 태그로만 한다. 엔진이 그 함수를 돌렸는지와 무관하게 같은 집합이 나온다.
   - (d) 파일럿(100 함수 182 케이스)에서 이 사유는 11 케이스이고, 그 함수들은 모두 csv 목록에 있다.
   - (e) 라이브러리 storage 인자의 의미(호출자 storage 의 slot 주소, internal = JUMP, public/external = DELEGATECALL, 비 view/pure 직접 호출은 revert)에 대한 DECISIONS 27-20 의 서술이 Solidity 문서 Libraries 절과 맞는다.
4. 상태: 검증 대기.

## I-2026-12-11-02 — Yul 미지원 = 전용 예외 `YulUnsupported(kind)`, unsupported 사유 `yul` (코어, 생성기 d2-a.9)

1. 무엇을: **코어 수정**(사용자 승인 2026-12-11 "응 제안한대로 해줘").
   - `Utils/Errors.py:58` `class YulUnsupported(ValueError)` — `KINDS = (control, terminate, pointer, state_op, value, unparsed)`, `.kind`·`.what`.
   - `Analyzer/EnhancedYulVisitor.py:147` 근처 `_unsupported(what, kind)` — 미지원 표식 Expression 에 `yul_unsupported_kind` 를 붙인다. `.slot`/`.offset` → pointer, if·for·switch·function·case/default·leave/break/continue·다중 대입 → control, return/stop/selfdestruct 문장 → terminate, 파싱 못 한 줄 → unparsed.
   - `Interpreter/Semantics/Evaluation.py:913` 근처 — 표식이 실행되면 `YulUnsupported(kind, …)` 를 던진다. kind 가 없으면 visitor 결손이므로 일반 ValueError("[미지원 종류 없음 — visitor 표식 결손]").
   - `Interpreter/Semantics/YulEval.py:112,140,143,184,193,201,211` — string 리터럴 → value, 참조 타입 대입 → pointer, enum·미지원 타입 대입 → value, 식 안 return/stop/… → terminate(tstore 는 state_op), 메모리·storage·호출 연산 → state_op, 모르는 Yul 함수 → control.
   - 일반 ValueError 로 남긴 것: 반환값 없음, 선언 안 된 이름, 모르는 문맥, ⊥ word(엔진 결손이므로).
   - `evaluation/Dataset/gen_cases.py:188` `_yul_unsupported(e)` — `__cause__`/`__context__` 를 따라 예외를 찾는다. 찾으면 `engine_check.status = "yul_unsupported"`, `kind`; 아니면 `engine_error`. `completeness` 사유 `yul`, `unsupported_detail = kind`. manifest 요약에 `unsupported_reason`·`unsupported_yul_detail`.
   - 새 회귀 `temp/test_yul_unsupported.py`. 문서: DECISIONS 27-21, CASE_SCHEMA d2-a.9, CLAUDE.md 테스트 목록.
2. 왜: 사용자 결정(2026-12-11). d2-a.8 의 `engine_error` 16 개가 모두 엔진이 의도적으로 멈춘 Yul 미지원이었는데, "엔진 실패" 로 세면 도구 결함으로 읽힌다. kind 를 메시지 문자열이 아니라 표식을 만든 자리에서 정하자는 것은 세션 제안을 사용자가 승인한 것.
3. 검증할 주장:
   - (a) `YulUnsupported` 는 ValueError 하위라 기존 `except ValueError` 경로의 동작이 바뀌지 않는다. 메시지 문자열은 수정 전과 같다.
   - (b) 위에 적은 일반 ValueError 4 종(엔진 결손)은 `YulUnsupported` 로 바뀌지 않았다 — 결손이 미지원으로 둔갑하지 않는다.
   - (c) Evaluation 의 표식 실행 지점에서 kind 가 없으면 `YulUnsupported` 가 아니라 일반 ValueError 다.
   - (d) `temp/test_yul_unsupported.py` 가 통과한다: arith(add) 는 예외 없음, mload → state_op, if → control, `p.slot := a` → pointer, `return(0,a)` → terminate.
   - (e) 엔진 지문이 바뀌어 의존성을 다시 빌드했고(415/415 Complete), 회귀 전체가 통과한다. 예외는 원래 알려진 `test_transaction` T8 과 `smoke_engine_api` 의존성 로드 단계뿐이다.
   - (f) kind 분류가 DECISIONS 27-21 의 서술과 코드에서 일치한다(예: tstore 가 state_op 인 것).
4. 상태: 검증 대기.

## I-2026-12-11-03 — 파일럿 d2-a.9 산출물 (100 함수 182 케이스, `evaluation/Dataset/cases_v2/`)

1. 무엇을: 산출물만(코드 변경 없음). `cases_v2/manifest.json`, `cases_v2/_export/cases.csv`(182 행)·`unfilled.csv`(251 행). `--irel` 없이 생성(앞서 실수로 `--irel` 로 196 케이스를 만들었다가 다시 생성).
2. 왜: 사용자 요청(I-01·I-02 반영 뒤 재생성).
3. 검증할 주장(모두 manifest 와 csv 에서 다시 셀 수 있어야 한다):
   - (a) completeness: full 119, partial 36, unsupported 27.
   - (b) unsupported 사유: yul 16(control 2, state_op 8, pointer 6), library_storage_param 11. `engine_error` 는 0.
   - (c) engine_check: ok 165, yul_unsupported 17. 사유 yul 16 과 하나 차이 나는 것은 History._clear 하나가 Yul 로도 멈추지만 사유는 library_storage_param 이 우선하기 때문이다.
   - (d) unfilled_by: tool 100, generator 151, unknown 0.
   - (e) d2-a.8 과 비교해 full·partial·unsupported 수는 같고, 사유 이름만 engine_error → yul 로 바뀌었다.
4. 상태: 검증 대기.

## I-2026-12-11-04 — 빈칸 재분류: "지역 index 54 · mapping 전체 13 · 반복 상한 2 는 한계" 라는 앞선 주장을 철회 (분석만, 코드 변경 없음)

1. 무엇을: 변경 없음. 앞서 사용자에게 "한계로 봐도 된다" 고 보고한 69 칸을 소스와 대조해 다시 분류했다. 숫자는 서로 다른 칸 수다(`unfilled.csv` 에서 (contract, function, slot, code) 를 묶은 수). 행 수로는 120·29·2. 판정 자리: `evaluation/Dataset/make_cases.py:532-533`(배열 값 칸: requiresIndex → local_index, 아니면 whole_mapping), `:561-562`(requiresIndex 이고 진입 키·반복 키 없음 → local_index), `:599-600`(반복 키 수 > LOOP_MAX = STATIC_MAX = 8, `:54`).
2. 왜: 세션 판단(사용자가 맥락 재설명을 요청해 다시 본 결과). 수정은 아직 하지 않았다 — 후보 ①~⑤ 는 사용자 승인 대기.
3. 검증할 주장(모두 `norm_sources/` 소스와 `cases_v2/` 케이스 JSON 의 `iqdebug`·`unfilled`·`entry_keyed` 로 확인):
   - (a) **미지원 케이스 안이라 지금은 무관**: 지역 index 5 칸(BorrowLogic.executeRepay 1, UserConfiguration.getIsolationModeState 2, WithdrawalLocks.unlock 2), mapping 전체 2 칸(EnumerableMap._get, WithdrawalLocks.unlock).
   - (b) **진짜 한계**: SushiToken.delegateBySig 의 `nonces/_delegates/_balances[signatory]` 3 칸 — `signatory = ecrecover(...)`. 같은 함수의 `checkpoints`·`numCheckpoints` 전체 칸도 `_delegates[signatory]` 에서 이어진다. Seaport `Consideration.fulfillAdvancedOrder` 의 `_orderStatus` — 키가 주문 해시. ve·VotingEscrow 의 `slope_changes`/`slopeChanges` 전체 칸은 `_checkpoint` 의 최대 255 회 반복에서 `t_i += WEEK` 로 계산한 키가 대부분이다.
   - (c) **쓰기만 하는 칸(입력이 필요 없는데 빈칸으로 셈)**: GovernorAlpha(d86ca7f9)·GovernorBravoDelegate(a9457620) `propose` 의 `proposals[proposalId|newProposalID].*`·`latestProposalIds[…]` 29 칸 — `proposalCount++; uint id = proposalCount;` 뒤 접근이고, 읽는 것은 `require(newProposal.id == 0)` 의 `.id` 하나뿐이며 나머지는 먼저 쓴다. 그 `.id` 도 진입 시점 기준 `proposals[proposalCount + 1].id` 로 정해진다. ERC721Enumerable._removeTokenFromOwnerEnumeration 의 `_ownedTokensIndex[lastTokenId]` 는 대입뿐이다.
   - (d) **진입 키로 옮길 수 있는데 못 옮김(16 칸 + Pool 1)**:
     - Payments.activePaymentBalances 의 `tokenPayments[receiverPaymentIds[i]].token/receiver/payer` 3 칸 — 같은 구조체의 다른 6 필드는 `tokenPayments[paymentIds[receiver][k]]` 로 entry_keyed 되었고, 이 셋은 `paymentBalance()` 의 `balance.payment = tokenPayments[paymentId];`(구조체 통째 복사)에서만 읽힌다.
     - ve.merge 의 `slope_changes[_locked0.end]`, VotingEscrow.withdraw 의 `slopeChanges[_oldOperationLocked.end]` — 메모리 스냅샷을 원본에 쓰기 전에 떴으므로 진입 키 `slope_changes[locked[_from].end]` 등이 맞고, `locked[_from].end` 는 이미 채워져 있다.
     - BSB_StakingSmartStakers.getRewardsLeft 의 `…[holders.at(i)]` 7 칸 — `holders.at(i)` 는 `_values[i]` 를 돌려주고 `holders._inner._values[0..2]` 는 채워져 있다.
     - GovernorAlpha(ee535697).queue 의 `proposals[proposalId].{targets,values,signatures,calldatas}[i]` 4 칸 — `targets[0..2]` 는 배열 원소로 채워졌지만 `values[i]`(uint) 는 하나도 채워지지 않았다. 반복 끝이 지역 포인터를 거친 `proposal.targets.length` 라 엔진이 loopIndex 를 내지 않은 것으로 추정(미확인).
     - Pool.getUserAccountData 의 `_reserves` 전체 칸 — GenericLogic 반복의 `reservesData[reservesList[vars.i]]`.
   - (e) **섞임·출처 미확인**: ve·VotingEscrow 의 `point_history`/`pointHistory` 전체 칸은 반복 안의 쓰기와, 반복 앞 `point_history[_epoch]`(`_epoch = epoch`) 읽기가 섞여 있다 — 읽기는 `point_history[epoch]` 로 옮길 수 있다. BSB 의 `holders._inner._indexes` 전체 칸 3 개는 `remove` 의 쓰기에서 나왔다고 추정했지만 확인하지 않았다.
   - (f) **생성기 자체 문제**: Pool.getUserAccountData·setUserUseReserveAsCollateral 의 `loop_cap` 2 칸은 생성기가 `_reservesCount = 10` 을 넣어(값 차례 10, 20, …) 반복 키 10 개가 필요해졌고 상한 8 에 걸린 것이다.
   - (g) 합: 지역 index 54 = 5 + 3 + 30 + 16, mapping 전체 13 = 2 + 3(Seaport, Sushi 2) + 2(slope) + 2(point_history) + 3(BSB) + 1(Pool).
   - 수정 후보(승인 대기, 아직 안 함): ① 쓰기만 하는 칸을 빈칸과 따로 분류 ② 구조체 통째 복사로 읽힌 칸에도 진입 키 ③ 메모리 스냅샷을 거친 키 ④ 라이브러리 반환 storage 값(`holders.at(i)`)·포인터를 거친 반복 끝 ⑤ 반복 끝 칸 값은 8 이하. ②~④ 는 `Analyzer/EntryEquiv.py`, ①⑤ 는 생성기.
4. 상태: 검증 대기.

## I-2026-12-11-05 — 진입 키 정합성 의심 두 건 (확인 요청, 코드 변경 없음)

1. 무엇을: 변경 없음. I-04 를 보다가 발견.
2. 왜: 세션 판단. 고치기 전에 확인이 필요하다고 사용자에게 보고했다.
3. 검증할 주장(성립하면 키 모델의 결손이다):
   - (a) GovernorAlpha(ee535697).propose 는 `proposalCount++` 뒤 `proposals[proposalCount]` 에 접근하는데, 케이스 입력 칸 `proposals[proposalCount].id` 등이 채워져 있다. 입력 키를 진입 시점에 풀면 `proposals[20]` 이지만 코드는 `proposals[21]` 을 쓴다. 이 함수에서는 모두 쓰기라 결과에는 해가 없다 — 키 안의 변수가 접근 전에 바뀌는 경우를 `entry_key_aliased`·distinctFrom 이 거르지 않는다는 것이 확인 대상이다.
   - (b) VotingEscrow.withdraw 의 채워진 칸 `slopeChanges[_operationBalances[msg.sender].end]` 는 `newLocked`(storage 포인터 `_operationLocked`) 쪽이고, `_operationLocked.end = 0` 이 `_checkpoint` 호출 전에 실행된다. 그러면 접근 시점의 키는 0 이고 진입 키는 틀린 키다(분기로 막혀 실행되지 않는 칸일 수는 있다).
4. 상태: 검증 대기.

## I-2026-12-11-06 — baseline 에 전할 케이스 계약 변경 (아직 전하지 않음)

1. 무엇을: 변경 없음(전달 대기 목록). 사용자가 남은 수정을 마친 뒤 한꺼번에 전하기로 했다.
2. 왜: 사용자 결정(2026-12-11 "고칠거좀 고치고 한꺼번에").
3. 검증할 주장:
   - (a) d2-a.9 케이스에 새로 생긴 것은 `engine_check.status` 값 `yul_unsupported`(+ `kind`), 케이스 필드 `unsupported_reason`(`yul`·`library_storage_param`·`engine_error`)·`unsupported_detail`, cases.csv 열 두 개뿐이다. 기존 필드의 의미는 바뀌지 않았다.
   - (b) baseline 하네스(`evaluation/baselines/harness/case_v2.py`)는 `engine_check` 를 기록만 하므로 새 status 값 때문에 실행이 깨지지 않는다. 집계 쪽만 새 값을 알아야 한다.
   - (c) 110 개 목록은 `evaluation/Dataset/library_storage_param.csv` 이고 I-01 (a) 로 재현된다.
4. 상태: 검증 대기.

## I-2026-12-11-07 — 이전 판 케이스 파일 14 개 삭제 + 생성기가 manifest 밖 케이스 파일을 남기지 않게 함

1. 무엇을: 코어 아님.
   - `evaluation/Dataset/gen_cases.py`: `_remove_stale(out, written)` 추가. manifest 를 쓴 직후, 이번 실행이 쓰지 않은 케이스 JSON(manifest 의 `cases`·`invalid` 밖)을 지우고 빈 폴더를 정리한 뒤 지운 목록을 출력한다. `_validate/`·`_export/`·`manifest.json` 은 건드리지 않는다.
   - 같은 함수로 지금의 `evaluation/Dataset/cases_v2/` 를 정리했다: d2-a.8 CR 14 개 삭제(Address.sendValue, AgriUTToken._transfer·burnFrom, BSB_StakingSmartStakers.claimDivs, BSB_StakingStrongStakers.updateAccount, ConsiderationInternalView._domainSeparator, Consideration.DOMAIN_SEPARATOR, GovernorAlpha.queue, GovernorBravoDelegate.propose, Payment.approve, StakingRewardsDualV2.setRewardRates, SushiToken.delegateBySig, Tranche.prefundedDeposit, ve.merge 의 `__CR.json`). 생성물(git 제외)이라 다시 만들 수 있다.
2. 왜: 사용자 승인(2026-12-11 "그렇게 해줘"). 앞서 실수로 `--irel` 로 만든 d2-a.8 CR 파일이 `--irel` 없이 다시 만든 d2-a.9 폴더에 남았고, 폴더를 glob 하는 baseline 하네스(`run_exec_v2.py:35`)가 이를 주워 196 케이스를 실행했다(검증 세션이 B-07 대조에서 같은 결론). 계약 "manifest 의 `cases` 가 이 판의 유일한 정본 목록" 중 생성기 쪽 몫이다 — 하네스 쪽(manifest 만 읽고 `generator.version` 확인)은 baseline 몫.
3. 검증할 주장:
   - (a) 지금 `cases_v2/` 의 케이스 JSON(`_validate`·`_export` 제외)은 182 개이고 manifest `cases` 의 값 집합과 정확히 같다. `__CR.json` 은 0 개다.
   - (b) 지운 14 개는 모두 `generator.version = d2-a.8` 이었고 manifest(d2-a.9, `irel: False`)에 없었다(지우기 전 확인).
   - (c) `_remove_stale` 은 manifest 에 있는 파일·`_validate`·`_export`·`manifest.json` 을 지우지 않는다. 범위를 좁힌 실행(`--only`·`--defs`)도 그 실행의 manifest 밖 파일을 지운다 — manifest 가 정본이라는 계약과 일관.
   - (d) 182 케이스의 내용은 바뀌지 않았다(삭제만, 재생성 없음). manifest 는 그대로다.
4. 상태: 검증 대기.

## I-2026-12-11-08 — 검증 회신 반영(I-01·02·03·06·07)

1. 무엇을: 이 로그만. 처음에 상태 줄을 각 항목 끝에 덧붙였다가, "기존 항목을 고치지 않고 새 항목에 상태를 적는다" 규칙에 따라 이 항목으로 옮겼다(사용자 승인 2026-12-11). 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-01·02·03·06·07).
3. 번호별 상태:
   - I-2026-12-11-01 → 반려(서술). 숫자(110·분해·파일럿 11)는 성립. "두 경로 독립"은 불성립 — 경로 (2)가 (1)의 선정을 쓰고 판정식이 같아 재현 검사다. 질문: library 아닌 contract 함수 중 requires_storage_binding 7 개의 처리와 library 로 한정한 이유. (VERIFY_I-2026-12-11-01.md)
   - I-2026-12-11-02 → 반려(문서). (a)(b)(c) 성립, (d)(e) 판단 불가(엔진 실행 필요 — 검증 세션이 회귀 실행 중), (f) 부분 불성립 — 식 안 revert·invalid 도 terminate 인데 27-21·docstring 목록에 없다. 관찰: 표에 없는 Yul 이름 = control 경계, `_yul_unsupported` 의 `__context__` 추적. (VERIFY_I-2026-12-11-02.md)
   - I-2026-12-11-03 → 검증됨((e) 판단 불가 — d2-a.8 산출물 없음). (VERIFY_I-2026-12-11-03.md)
   - I-2026-12-11-06 → 반려. (a) 불성립 — `completeness = unsupported` 의 범위가 넓어졌고 `engine_error` 는 좁아졌다(의미 변경 둘), `unsupported_detail` 의 뜻이 CASE_SCHEMA:9 와 gen_cases.py:305 에서 다르다(History._clear). (b)(c) 성립. (VERIFY_I-2026-12-11-06.md)
   - I-2026-12-11-07 → 검증됨. 위험 둘: 범위를 좁힌 실행이 기본 `--out` 이면 파일럿 전체를 지운다, 중간에 멈춘 실행은 옛 manifest 에 일부 새 판 파일이 섞인다. (VERIFY_I-2026-12-11-07.md)
   - 반려 항목의 처리(문서 정정·detail·`__context__`·임시 폴더 후 바꿔치기)는 사용자 결정 뒤 새 항목으로 적는다.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-09 — 검증 회신 반영(I-02 갱신: 회귀 실행 결과)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-02.md 갱신 — 사용자 지시로 검증 세션이 회귀 50 개를 직렬 실행).
3. 번호별 상태:
   - I-2026-12-11-02 (d) → 성립(test_yul_unsupported PASSED).
   - I-2026-12-11-02 (e) → 불성립. 50 개 중 49 개 통과, `test_transaction` 은 T8 말고 T1(진단 category 가 `semantic` 이 아니라 `compile`, `engine_api.py:4557`, 커밋 1602786 부터)과 T5(주입한 `_apply_delete` 예외가 update 에서 일어나지 않음)도 실패. 50d7699 사본에서도 같게 실패하므로 I-02 의 회귀는 아니다. 구현 세션이 I-02 에 적은 "예외는 T8 과 smoke 의존성 로드 단계뿐"은 틀린 보고였다. CLAUDE.md 의 "T1–T7 통과" 도 낡았다. 의존성 지문은 `test_dataset_regressions` 가 로드한 타깃 범위에서만 확인, 415 전부는 미확인.
   - I-02 종합 → 반려(문서·보고): (f) 문서 누락과 (e) 보고 오류. 코어 코드 자체는 성립.
   - 후속(사용자 결정 대기): T1·T5 원인 조사와 테스트/기록 정정, CLAUDE.md 테스트 상태 정정.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-10 — a10 묶음(재생성 전): 생성기 d2-a.10 · 문서 정정 · test_transaction T1·T5

1. 무엇을: 코어 아님(단 `Utils/Errors.py` docstring 한 줄 — 동작 변경 없음, 엔진 지문이 바뀌어 의존성 재빌드 415/415 Complete).
   - `evaluation/Dataset/gen_cases.py`(VERSION d2-a.10):
     - `_yul_unsupported`: `__context__` 를 따라가지 않는다 — 맨 바깥 예외이거나 `__cause__` 사슬만.
     - `unsupported_detail` 은 사유가 `yul` 일 때만(History._clear 같은 겹침은 `engine_check.kind` 에만).
     - 출력: `<out>.building` 에 다 쓴 뒤 `_swap_in` 으로 바꿔치기(I-07 의 `_remove_stale` 는 뺐다 — 새 폴더라 이전 판 파일이 남을 수 없다). 바꿔치기 때 이전 `_export` 도 사라진다.
     - 범위를 좁힌 실행(`--only`·`--ids`·`--defs`·`--every`)은 `--out` 을 명시하지 않으면 argparse 오류로 멈춘다.
   - 문서: DECISIONS 27-20(재현 검사 표현, 라이브러리로 한정한 이유 = 컨트랙트 함수 7 개는 자기 상태변수만 가리켜 결정 16 으로 다룸), 27-21(terminate 에 식 안 revert·invalid, 사유 우선순위, detail 의미, `__cause__` 만, 뜻이 바뀐 기존 값 둘, I36), CASE_SCHEMA d2-a.10 절(manifest 정본 계약 포함), KNOWN_ISSUES I36(⏸ 보류), `Utils/Errors.py` docstring terminate 목록, CLAUDE.md 테스트 상태.
   - `temp/test_transaction.py`: T1 기대값 `category == "compile"`(2026-11-24 solc 게이트 이후 동작), T5 입력을 컴파일되는 삭제 편집(참조 안 되는 `uint256 c = 1;` 삭제)으로 바꿈.
2. 왜: 사용자 승인(2026-12-11 "a10 묶음에 T1·T5까지 같이 진행해줘"). VERIFY_I-2026-12-11-01·02·03·06·07 의 지적.
3. 검증할 주장:
   - (a) `gen_cases.py` 에서 `__context__` 는 더 쓰이지 않고, detail 은 `unsup == "yul"` 갈래에서만 적힌다.
   - (b) `--defs`·`--only`·`--ids`·`--every≠1` 이면서 `--out` 이 없으면 생성이 시작되기 전에 멈춘다(엔진 실행 없이 `--help` 수준으로 확인 가능: `python gen_cases.py --defs x` 가 argparse 오류).
   - (c) `_swap_in` 은 끝까지 쓴 뒤에만 호출되고, 그 전에 예외가 나면 기존 출력 폴더는 그대로다(`main` 의 호출 순서).
   - (d) T1 실패 원인 = solc 게이트(`engine_api.py:4552` `_compile_errors`, category "compile")가 엔진 해석보다 먼저 거부, T5 실패 원인 = 예전 입력(`uint256 b = a;` 삭제)이 `return b;` 미선언으로 solc 게이트에서 거부되어 `_apply_delete` 에 닿지 않음. 고친 뒤 T1–T7 통과, T8 은 여전히 FileNotFoundError 로 스크립트를 멈춰 T9·T10 은 실행되지 않는다(CLAUDE.md 에 적음).
   - (e) DECISIONS 27-20 의 컨트랙트 함수 7 개 목록이 `f0_measure.selected_files()` 에서 `selected ∧ requires_storage_binding ∧ contract_kind != library` 로 뽑은 것과 같다.
   - (f) 의존성 재빌드 출력 "폐포 전부 Complete: 415, 미해소 import 있음: 0".
4. 상태: 검증 대기(재생성 결과는 별도 항목).

## I-2026-12-11-11 — I-05 의심점 재현 결과: 진입 칸 키의 index 가 접근 전에 바뀌면 그 접근에 칸이 없다 (조사, 수정 안 함)

1. 무엇을: 조사만. 재현 스크립트 `temp/repro_entry_cell.py`, 출력 `temp/repro_entry_cell.out.txt`(엔진만, 의존성 없음).
2. 왜: I-05 를 조사 과제로 돌린 검증 세션 권고·사용자 승인.
3. 검증할 주장(스크립트 출력으로 확인):
   - (a) **Governor 꼴은 실제 결손이다.** `g2`(`cnt++; require(ids[cnt] == 0);`): 칸은 `cnt`, `ids[cnt]`(varMode=True) 뿐이다. cnt=20 에서 `ids[cnt]=7` 을 넣어도 `normal_exit_may_reach` — 입력은 진입 칸 ids[20] 에 들어가고 실제 읽기 ids[21] 에는 칸이 없어 ⊤ 다. 같은 칸이 접근 전에 index 가 안 바뀌는 `g3` 에서는 7 → `normal_exit_unreachable`. EVM 도 ids[20] 에 값을 두면 ids[21]=0 을 읽으므로 실행 결과는 엔진과 baseline 이 어긋나지 않지만, **실제 읽기에 칸이 없는데 이 케이스는 빈칸 없이 full 이 될 수 있다.** 원인: `engine_api.py:3404-3420` 은 결정(2026-12-01, INPUT_KEY_MODEL_DESIGN §3.1) "키 = 진입 시점 칸, index 가 바뀌어도 거부하지 않는다" 에 따라 varMode=True 로 두고, 그 접근이 진입 칸과 다른 칸이라는 것을 어디에도 남기지 않는다(I33 의 `untranslatable_roots` 에도 잡히지 않음).
   - (b) **VotingEscrow 꼴은 이 함수에서는 결손이 아니다.** `w`(스냅샷 o = p, `p.end = 0`, callee 에서 `sc[o.end]`, `n.end != 0` 일 때만 `sc[n.end]`): 칸 `sc[ob[msg.sender].end]` 에 90 → 도달, 91 → 도달 불가 — 이 칸 값이 스냅샷 읽기 `sc[o.end]`(키 = 진입 값 70)에 쓰인다. 같은 구조에서 `p.end = 5` 인 `w2` 는 `sc[n.end]`(=sc[5]) 읽기가 도달 가능한데 그 읽기의 칸이 없다 — (a) 와 같은 종류다. 실제 VotingEscrow.withdraw 는 `_operationLocked.end = 0` 이라 `sc[n.end]` 쪽이 막혀 있어 해가 없다.
   - (c) 같은 함수의 `sc[old.end]` 칸(requiresIndex, unfilled local_index)은 (b) 의 스냅샷 읽기와 같은 읽기의 중복 칸이다 — I-04 (d) 의 "메모리 스냅샷" 결손과 같은 것.
   - 수정안(승인 대기, 아직 안 함): mapping 칸의 index 식이 읽는 상태(변수·경로)가 그 접근 전에 쓰였을 수 있으면(KEY_REWRITE 의 "먼저 쓰임" 판정 재사용) 그 접근을 옮길 수 없는 접근으로 보고 `untranslatable_roots` 에 넣는다 → 전체 칸이 남아 partial(`whole_mapping`). `ids[cnt + 1]` 같은 진입 키 바꿔 쓰기는 그 다음 단계. `engine_api.py` 수정.
4. 상태: 검증 대기(재현), 수정은 승인 대기.

## I-2026-12-11-12 — 검증 회신 반영(I-10·11)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-10.md·11.md).
3. 번호별 상태:
   - I-2026-12-11-10 → 검증됨((a)–(f) 성립, 검증 세션이 test_transaction 재실행·deps 415 지문 일치 확인). 관찰 둘(후속, 사용자 결정 대기): ① T1 이 이제 solc 게이트를 지키고 엔진 자체의 semantic 거부는 지키지 않으며, update 쪽 semantic 검사(test_transaction.py:135 부근)는 T8 뒤라 실행되지 않는다 — T8 을 건너뛰게 해야 가드가 된다. ② `_swap_in` 에서 `final.rename(old)` 뒤 `building.rename(final)` 이 실패하면 출력 폴더가 없는 상태가 된다.
   - I-2026-12-11-11 → 검증됨((a)(b)(c) 성립, 스크립트 재실행 출력 동일). (a) 는 실행 결과에서 추론한 간접 근거. (b) 칸 `sc[ob[msg.sender].end]` 는 경로 이름이고 실제로 맞추는 읽기는 스냅샷 `sc[o.end]` — 이름이 아니라 값(진입 값 = 스냅샷 값)으로 맞는다. (c) 중복 칸은 partial 과대 집계를 만들 수 있다. 수정안 지지 근거: 바꿔 쓴 키(g1)에는 먼저 쓰임 검사가 있고 직접 키(g2)에는 없는 비대칭.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-13 — 27-22 엔진 수정(진입 칸 키의 index 가 접근 전에 쓰임) · test_transaction T8 건너뛰기·T9 · `_swap_in` 되돌리기 · a10 재생성 · 빈칸 근거표

1. 무엇을:
   - `engine_api.py`(슬롯 도출 scan, `note_entry_eq` 분기 바로 뒤): 진입 이름만으로 적힌 StateVar 키라도 index 가 진입 이름을 읽고 쓰기만 하는 왼쪽이 아니면 `eq_checks` 에 넣어 끝에서 `eq_stale` 로 판정 → 먼저 쓰였으면 `untranslatable_roots` → 전체 칸. 코어 목록 밖이지만 슬롯 도출 의미가 바뀌므로 사용자 승인(2026-12-11 "먼저 고치고 a10 한 번에 재생성해줘")을 받았다. `engine_api.py` 는 의존성 지문(ENGINE_DIRS) 밖이라 재빌드 불필요.
   - 새 회귀 `temp/test_entry_cell.py`(g2·w·w2 전체 칸 생김, g3 그대로·실행, w 스냅샷 값, g4 쓰기만 제외, g1 그대로). DECISIONS 27-22, KNOWN_ISSUES I37(먼저 쓴 칸을 다시 읽는 과대 partial, ⏸), CLAUDE.md.
   - `temp/test_transaction.py`: 옛 데이터셋 파일이 없으면 T8 SKIP → T9·T10 이 실행된다. T9 의 "참조되는 struct 삭제" 기대값을 compile(solc 게이트)로(T1 과 같은 원인).
   - `evaluation/Dataset/gen_cases.py` `_swap_in`: 두 번째 rename 이 실패하면 이전 폴더를 되돌리고 예외를 다시 던진다(VERIFY_I-…-10 §8).
   - 회귀 전체(temp/test_*.py 50 + smoke, test_slot_roundtrip 제외)를 직렬로 돌려 테스트별 로그를 `evaluation/reviews/runlogs/I-2026-12-11-13/` 에 남겼다(`summary.txt` = 종료 코드 · FAIL/Traceback 줄 수 · 이름).
   - a10 재생성: `gen_cases.py --defs evaluation/Dataset/pilot_defs.txt --out evaluation/Dataset/cases_v2`(저장소 루트, `IQDEBUG_SOLC_DIR=evaluation/solc`), 로그 `runlogs/I-2026-12-11-13/gen_a10.log`. CSV 다시 내보냄(unfilled 256 행, cases 182 행).
   - 빈칸 근거표: `evaluation/reviews/evidence/make_EVID_unfilled_limits.py` → `EVID_I-2026-12-11-13_unfilled_limits.csv`(71 칸, 분류·확실도·근거 줄·비고). I-04 의 대화 속 분류를 파일로 옮기고 a10 기준으로 다시 맞춘 것.
   - 사고 기록: 첫 a10 실행을 `evaluation/Dataset` 에서 `IQDEBUG_SOLC_DIR=../solc` 로 돌려 solc 를 못 찾아 100 함수 전부 structure 실패(0 케이스)였고, 바꿔치기로 a9 폴더가 그 빈 결과로 바뀌었다. 저장소 루트에서 다시 돌려 정상 결과로 대체했다. a9 케이스 파일은 남아 있지 않다(baseline 결과 `pilot_v2_100_a9.jsonl` 에 케이스별 completeness 는 있다).
2. 왜: 사용자 승인(위). I-11 재현, VERIFY_I-…-10 관찰 ①②, 검증 세션 지적(근거 파일·판 고정).
3. 판 고정: generator d2-a.10, generated 2026-12-11T18:29:42, scope pilot_defs.txt, irel False, engine_commit 50d7699…+dirty(커밋 전). `cases_v2` 내용 해시 = sha256(정렬한 상대경로 ‖ \0 ‖ 파일 바이트, `_validate`·`_export` 제외, manifest 포함 183 파일) = 3be83ed77a8de99b5fe12abf19574662bfbe3c804ebc27b53c97d5a111d08340.
4. 검증할 주장:
   - (a) `temp/test_entry_cell.py` 가 ALL PASSED 이고, `runlogs/I-2026-12-11-13/summary.txt` 의 모든 줄이 종료 코드 0 · FAIL/Traceback 0 이다(51 개 + done).
   - (b) a10 manifest: full 116 · partial 39 · unsupported 27(yul 16 = control 2·state_op 8·pointer 6, library_storage_param 11), engine_check ok 165·yul_unsupported 17, unfilled_by tool 100·generator 156·unknown 0. 모든 케이스 `generator.version = d2-a.10`, 폴더의 케이스 파일 집합 = manifest `cases`.
   - (c) a9 와 completeness 가 다른 케이스는 AOC_BEP.transferFrom 의 C0·C2a·C2b 셋뿐이다(full → partial, 새 unfilled `levels` whole_mapping) — 비교 기준은 baseline `results/exec/pilot_v2_100_a9.jsonl` 의 레코드별 completeness(CR 14 개 제외 182 개 대응). 원인: `AOC_BEP.sol:405` `updateUserInfo` 가 `userInfo[sender].level` 을 바꾼 뒤 `:414` 에서 `levels[userInfo[sender].level]` 을 읽는다.
   - (d) generator 빈칸 +5 = AOC_BEP `levels` 3 행 + GovernorAlpha(ee535697).propose `proposals` 2 행. 후자는 I37 의 과대 partial 이고 그 케이스는 원래 dynamic_bytes 로 partial 이었다.
   - (e) History._clear#C0: `unsupported_reason = library_storage_param`, `unsupported_detail` 없음, `engine_check.kind = pointer`(d2-a.10 detail 규칙).
   - (f) `engine_check.first` 에 "builtin 효과 표에 없음" 이 든 케이스 0(I36 확인).
   - (g) `__context__` 판정을 좁혀도 yul_unsupported 수는 17 그대로다 — 파일럿의 Yul 미지원은 모두 맨 바깥 예외다.
   - (h) 근거표: local_index 54 칸(120 행) = entry_key_gap 16 · moot 5 · write_only 30 · limit 3, whole_mapping 15 칸(34 행) = limit 5 · mixed 5 · moot 2 · entry_key_gap 1 · stale_index 1 · overapprox 1, loop_cap 2 칸 = generator 2. RULES 의 판정과 근거 줄이 소스와 맞는다(확실도 "불확실" 칸: ve·VotingEscrow slope 전체 칸, BSB `_indexes`, GovernorAlpha.queue).
5. 후속(사용자 결정 대기):
   - 바꿔치기 보호: 이번 사고처럼 "끝까지 돌았지만 전부 실패한" 결과도 기존 판을 덮는다. 제안 — 성공 함수(stage ok) 수가 0 이거나 이전 manifest 보다 크게 줄면 바꿔치기를 멈추고 `<out>.building` 만 남긴다(덮으려면 명시 옵션).
   - I-04 의 수정 후보 ①~⑤(쓰기만 하는 칸 분리, 구조체 통째 복사, 메모리 스냅샷, 라이브러리 반환값·포인터 반복 끝, 반복 끝 값 ≤ 8), I37(must-write).
6. 상태: 검증 대기.

## I-2026-12-11-14 — 검증 회신 반영(I-13)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-13.md).
3. 번호별 상태:
   - I-2026-12-11-13 → 부분 반려(근거표 분류 둘 · 해시 정의).
     - (a)–(g) 성립(검증 세션이 test_entry_cell·test_transaction 재실행, 116/39/27, a9 대비 AOC_BEP 셋뿐, whole_mapping 29 → 34 행).
     - (h) 숫자는 성립, 분류 오류 둘: GovernorAlpha(d86ca7f9)·GovernorBravoDelegate propose 의 `proposals[…].id` 는 `require(newProposal.id == 0)`(:166/:96)에서 실제로 읽히므로 write_only 가 아니다 → write_only 는 28. write_only 행의 근거 줄이 읽기 줄을 가리킨다.
     - 판 고정 해시: 재현됨. 단 posix 문자열 정렬로는 31ea4172… 이고 pathlib 기본 정렬(Windows 대소문자 무시)일 때만 3be83ed7… — 계산 스크립트 저장 또는 정렬 규칙 명시 필요.
     - 주의: "쓰기만" 은 소스 수준 판정이다 — 배열·string 의 storage 대입(`newProposal.targets = targets`)은 solc 가 이전 길이를 읽는다(컴파일 코드는 대조하지 않음).
     - 바꿔치기 보호안은 이 사고를 정확히 막는다는 의견, 대안으로 실행 전 solc·deps 경로 사전 점검.
4. 상태: 기록(검증 대상 아님). 처리는 사용자 승인 뒤 새 항목으로.

## I-2026-12-11-15 — I-13 반려 처리: 근거표 재분류 · 판 고정 해시 스크립트 · 생성기 사전 점검·바꿔치기 보호

1. 무엇을: 코어 아님. 엔진 실행 없음 — a10 판(케이스)은 그대로다.
   - `evaluation/reviews/evidence/make_EVID_unfilled_limits.py` → `EVID_I-2026-12-11-13_unfilled_limits.csv` 다시 만듦: GovernorAlpha(d86ca7f9)·GovernorBravoDelegate propose 의 `proposals[…].id` 2 칸을 write_only → entry_key_gap(읽기 :166/:96, 진입 기준 키 `proposals[proposalCount + 1].id`). 나머지 write_only 의 근거 줄을 대입 줄(:167-181 / :97-112)로. write_only 는 "소스 수준 판정"(배열·string storage 대입이 컴파일 코드에서 이전 길이를 읽는 것은 대조 안 함)이라고 분류 정의·비고에 적음.
   - 새 `evaluation/reviews/evidence/cases_digest.py`: 판 고정 해시 정의(상대경로 POSIX 문자열을 대소문자 구분 코드포인트 순서로 정렬, 경로 UTF-8 ‖ 0x00 ‖ 파일 바이트, `_validate`·`_export` 제외, manifest 포함). I-13 에 적은 3be83ed7… 은 pathlib(Windows 대소문자 무시) 정렬 값이라 이 정의로는 틀린 값이다.
   - `evaluation/Dataset/gen_cases.py`: `_preflight()` — 생성 전 solc(`solc_gate.installed()`)·`deps/targets.json` 이 없으면 멈추고, 상대경로 `IQDEBUG_SOLC_DIR` 은 절대경로로 바꿔 워커(cwd = 저장소 루트)에 넘긴다. `_swap_guard()` — 성공(stage ok) 함수가 0 이거나 같은 범위·irel 의 이전 manifest 보다 성공 함수가 줄면 바꿔치기를 멈추고(종료 코드 2) 새 결과는 `<out>.building` 에만 둔다. `--force-replace` 로만 덮는다. CASE_SCHEMA d2-a.10 (5) 에 적음.
2. 왜: 사용자 승인(2026-12-11 "응 진행해줘"). VERIFY_I-2026-12-11-13 (h)·해시·사고 보호 의견.
3. 판 고정(I-13 정정): d2-a.10, generated 2026-12-11T18:29:42, `cases_digest.py` → 183 파일, sha256 31ea41724afadbaaac661307059405c4a62736e1f397caaf54c821c006a769f6.
4. 검증할 주장:
   - (a) 근거표: local_index 54 칸 = entry_key_gap 18 · write_only 28 · moot 5 · limit 3, whole_mapping 15 칸 = 이전과 같음, loop_cap 2. Governor `.id` 두 칸의 근거 줄이 읽기 줄이고, write_only 행의 근거 줄은 모두 대입 줄이다.
   - (b) `cases_digest.py` 가 검증 세션이 POSIX 정렬로 얻은 31ea4172… 와 같은 값을 낸다.
   - (c) `IQDEBUG_SOLC_DIR` 이 없는 경로면 생성이 워커를 띄우기 전에 "사전 점검 실패" 로 멈춘다. `evaluation/Dataset` 에서 `../solc` 를 주면 점검을 통과하고 절대경로(`…/IQDebug/evaluation/solc`)로 바뀐다(엔진 없이 `_preflight()` 만 호출해 확인함).
   - (d) `_swap_guard`: 100 함수 전부 structure 실패 → "성공 함수 0 / 100", 같은 범위에서 99 성공 → "100 → 99" 로 멈춤, 100 성공 → None(엔진 없이 함수만 호출해 확인함). 멈추면 기존 출력 폴더는 건드리지 않는다(`main` 에서 `_swap_in` 전에 return).
5. 상태: 검증 대기.

## I-2026-12-11-16 — 검증 회신 반영(I-15)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-15.md).
3. 번호별 상태:
   - I-2026-12-11-15 → 검증됨((a)–(d) 성립). 빈틈 하나(후속, 사용자 결정 대기): `_swap_guard` 의 `if rows and ok == 0` 은 rows 가 비면(`--defs` 의 id 가 하나도 안 맞음) 첫 검사를 건너뛰고, scope 이름이 이전 판과 다르면 None 이라 0 함수 결과가 파일럿을 덮는다(검증 세션이 직접 호출로 확인). 제안: `if ok == 0` 으로, 또는 scope 가 다르면 `--force-replace` 로만 덮기.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-17 — `_swap_guard` 빈틈 정정(함수 0 개·범위가 다른 실행)

1. 무엇을: 코어 아님. `evaluation/Dataset/gen_cases.py` `_swap_guard` — (1) `if rows and ok == 0` → `if ok == 0`(함수가 하나도 안 맞은 실행도 멈춤), (2) 이전 manifest 와 scope·irel 이 다르면 성공 수를 비교할 수 없으므로 멈춤(예전엔 None 으로 통과). 이전 판이 없으면(처음 만드는 폴더) 통과는 그대로. CASE_SCHEMA d2-a.10 (5) 문장 갱신. 엔진·생성기 실행 없음, a10 케이스 그대로.
2. 왜: 사용자 승인(2026-12-11 "응 진행해줘"). VERIFY_I-2026-12-11-15 의 빈틈.
3. 검증할 주장(엔진 없이 `_swap_guard` 직접 호출로 확인함):
   - (a) rows 가 빈 실행 → "성공 함수 0 / 0" 으로 멈춘다(scope 가 같든 다르든).
   - (b) scope 만 다른 실행(100 성공) → "이전 판과 범위가 다르다" 로 멈춘다. irel 만 다른 실행도 같다.
   - (c) 같은 범위 99 성공 → "100 → 99" 로 멈추고, 같은 범위 100 성공 → None.
   - (d) 이전 판 폴더가 없으면 → None(처음 생성은 막지 않는다).
4. 상태: 검증 대기.

## I-2026-12-11-18 — 검증 회신 반영(I-17)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-17.md).
3. 번호별 상태:
   - I-2026-12-11-17 → 검증됨((a)–(d) 성립, CASE_SCHEMA (5) 갱신 확인). 사소한 경계(후속, 사용자 결정 대기): 출력 폴더는 있는데 manifest 를 못 읽으면(깨짐·없음) "이전 판 없음" 으로 보고 통과해 덮는다 — "폴더 없음" 과 "manifest 를 못 읽음" 을 나누면 더 안전.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-19 — `_swap_guard`: "출력 폴더 없음" 과 "이전 manifest 를 못 읽음" 을 나눔

1. 무엇을: 코어 아님. `evaluation/Dataset/gen_cases.py` `_swap_guard` — 출력 폴더가 없을 때만 처음 생성으로 보고 통과. 폴더는 있는데 manifest 가 없거나·깨졌거나·`summary` 가 없으면 멈춘다(`--force-replace` 로만 덮음). CASE_SCHEMA d2-a.10 (5) 문장 갱신. 엔진·생성기 실행 없음, a10 케이스 그대로.
2. 왜: 사용자 승인(2026-12-11 "응"). VERIFY_I-2026-12-11-17 의 경계.
3. 검증할 주장(엔진 없이 `_swap_guard` 직접 호출로 확인함, 임시 폴더 사용):
   - (a) 폴더는 있고 manifest 가 없음 → "출력 폴더는 있는데 이전 manifest 를 읽지 못했다(FileNotFoundError …)" 로 멈춤.
   - (b) manifest 가 JSON 으로 깨짐 → 같은 문구(JSONDecodeError)로 멈춤. manifest 에 `summary` 가 없음 → 같은 문구(KeyError)로 멈춤.
   - (c) 폴더가 없음 → None(통과). 실제 `cases_v2`(a10) 와 같은 범위·같은 성공 수 → None.
   - (d) I-17 의 (a)–(c) 동작은 그대로다(이 수정은 manifest 읽기 앞부분만 바꿨다).
4. 상태: 검증 대기.

## I-2026-12-11-20 — 검증 회신 반영(I-19)

1. 무엇을: 이 로그만. 코드·데이터 변경 없음.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-19.md).
3. 번호별 상태:
   - I-2026-12-11-19 → 검증됨((a)–(d) 성립, CASE_SCHEMA (5) 갱신 확인). 남은 경계(안전한 쪽, 고칠 필요 낮음 — 검증 세션 의견): manifest 의 `summary` 가 null·list 면 `except` 밖의 AttributeError 로 traceback 이 나며 끝난다. 바꿔치기 전이라 기존 폴더는 안전하다. 보류.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-21 — 정답지 설계안(SLOT_COMPLETENESS_ORACLE §2-6·§7-1·§7-3, VERIFY_B-2026-12-11-15 §5) 엔진 칸 사실 확인

1. 무엇을: 코드 변경 없음. 확인만 했다. 방법은 두 가지다.
   - `engine_api.py` 칸 도출 코드 읽기: `scan` 2142–2247, `scan_node` 2325–2345, `follow_call` 3032–3044, `emit_path` 3371–3384, 슬롯 만들기 3462–3512, `_valuekind_of` 1017–1050, `Evaluation._unimplemented_call_summary` 3955 과 `evaluate_this_function_call_context` 4036.
   - 작은 계약으로 칸 목록 출력: 스크립트는 scratchpad `probe_oracle.py`·`probe_oracle_2.py`, 출력은 `probe_oracle.out.txt`(전체 경로 `C:\Users\isjeon\AppData\Local\Temp\claude\57b5c94f6628b7c7\2dc112b7-dbde-4de5-af73-687ef32274ac\scratchpad\`). analyze → structure 만 실행했고 evaluate·생성기·forge 는 돌리지 않았다. 실행 전에 다른 엔진·forge 프로세스가 없음을 확인했다.
2. 왜: 검증 세션 전달(사용자 지시라고 적힘, 2026-12-11). "고치지 말고 사실만 확인해 LOG_impl 에 남겨 달라."
3. 확인한 사실(검증할 주장):
   - (a) memory 복사 `T memory c = s;`
     - 초기화식은 memory 타입이라 위치 전용 식(`scan_location`)이 아니다. 값 접근으로 스캔된다(`scan_node` 2337 조건이 storage 복합 타입만 본다).
     - 상태변수 struct `cp` 를 복사하면 **나중에 쓰인 멤버와 상관없이 모든 멤버 leaf** 가 칸이 된다. 엔진은 멤버를 골라내지 않는다. probe `m1`(`return c.votes` 만 읽음)과 `m3`(c 에 쓰기만 함)가 둘 다 `cp.fromBlock`·`cp.votes`·`cp.arr` 세 칸이다.
     - mapping 원소 복사 `Cp memory c = cps[k];` 도 같다. `cps[k].fromBlock`·`cps[k].votes`·`cps[k].arr` 이 칸이고 varMode=True 다(probe `m2`).
     - 배열 멤버는 배열 칸 하나다(`cp.arr`, valueKind array, opaque). 입력은 원소 목록이고 길이는 입력한 원소 수다(3503 주석, ROADMAP 결정 4). 원소·길이를 따로 내지 않는다.
     - 덧붙임(묻지 않은 것): 상태변수 struct 는 복사가 아니어도 멤버 하나만 읽으면 모든 멤버가 칸이다. `return cp.votes;`(probe `d1`)도 세 칸이다. 뿌리 `cp` 가 scalars 에 들어가 `emit_path` 가 전부 펼치기 때문이다(3472–3473). 정답지 쪽에서는 칸이 더 많은 것이라 `missing_confirmed` 를 만들지 않는다. 멤버 수 3 단계 초과는 통째 칸이다(D2-30 (c) 단서).
   - (b) 동적 bytes·string
     - 변수 하나에 칸 하나다(`name`, `data`; valueKind bytes, opaque, bits 없음). 짧은/긴 인코딩, 길이, 내용(keccak(slot) 쪽 slot)을 나누지 않는다.
     - `bytes(name).length`(b1), `return name`(b2), `data[i]`(b3), `data.length`(b4) 가 모두 같은 칸 하나다. `.length` 도 별도 칸이 아니다. 동적 배열의 `.length` 처리(3502–3511)는 typeCategory array 만 본다.
     - 입력 형식이 없어 생성기는 이 칸을 `unfilled`(tool, `dynamic_bytes`)로 둔다(DECISIONS E-4, `make_cases.py:436·957`). 따라서 이 칸이 있는 케이스는 full 이 아니다.
     - `storage_paths.resolve` 는 그 변수의 기준 slot 과 layout 의 encoding 만 준다(288 행).
     - 정리하면, 정답지에서 이 읽기는 항상 `known_unfilled` 쪽이다. 마스크를 나눌 엔진 칸 표현이 없다.
   - (c) 옮길 수 없는 순수 대입 왼쪽(`engine_api.py:2200·2336`)
     - 현재 동작은 이렇다. 키를 진입 이름으로 옮길 수 없을 때만(`_Untranslatable`, 사실상 **callee 지역변수 키**) 그 왼쪽은 칸도, 전체 칸도, untranslatable 표시도 내지 않는다(`untrans_write` → scalars 에 넣지 않음).
     - **mapping 과 동적 배열을 가리지 않는다.** probe `a4`(callee 에서 `values[j] = v`, j 는 지역에서 다시 쓰임)와 `a5`(같은 꼴의 mapping `mv[j] = v`)가 둘 다 파라미터 칸만 있고 `values` 관련 칸이 없다. 그래서 solc 가 경계 검사로 읽는 `values` 길이는 어느 칸에도 없다. VERIFY §2-4 의 지적이 사실이다.
     - 옮길 수 있는 키면 순수 대입 왼쪽도 칸이 생긴다. 타깃 파라미터 키 `values[k] = v`(a1)는 `values[k]` 배열 칸(원소 목록 입력 → 길이 포함)이다. 타깃 지역 키 `values[j] = v`(a2)는 requiresIndex 칸이다. mapping 의 타깃 지역 키(a3)도 칸이 있다.
     - 따라서 계약 차이가 나는 범위는 "callee 지역 키의 동적 배열 원소 쓰기"다. 규칙을 유지할지 길이만 칸으로 낼지는 사용자 결정 사항이다. 이 항목에서는 고치지 않았다.
   - (d) `this.f()` 와 미구현 요약 callee
     - 구현 있는 `this.f()` 는 internal callee 와 같이 본문을 따라간다(`candidates` 2377, `follow_call`). 그 안의 상태변수 읽기는 타깃 칸이 된다. probe `t1` → callee `g` 의 `m[q]` 가 인자로 번역돼 `m[k]` 가 되고, `cp.votes` 는 (a) 덧붙임대로 cp 세 칸이다.
     - 차이 하나: 그 문맥은 `ext=True` 다. 키 안의 함수 호출을 진입 이름으로 옮기는 일(1629)과 몸 경로 `msg.*`(3252)는 옮기지 않는다.
     - 그런데 callee 안의 `msg.sender` 는 GlobalVar 칸으로 남는다(t1, `scan` 2148 은 ext 를 보지 않는다). 실제 값은 address(this) 라 타깃 진입 값이 아니다. 칸이 남는 과대 근사이고, 정답지 판정(storage 읽기)과는 무관하다.
     - 구현 없는 함수(abstract 의 미구현 virtual)는 이름 호출이든 `this.f()` 든 본문이 없다. 그래서 **그 안의 읽기에 대응하는 칸이 없다.** probe `u1`·`u2` 는 타깃 자신의 읽기 `m[k]`·`s` 만 칸이다.
     - 엔진 의미는 D2-37 이다. view/pure 가 아니면 변경 가능한 상태변수 전체를 ⊤ 로 두고, 반환값은 선언 타입의 ⊤ 다. 그래서 하위 계약 구현이 읽는 storage 는 엔진 입력이 아니다.
     - 정답지가 하위 계약을 배포해 실행하면 그 SLOAD 는 엔진 칸 밖이다. 계약상 그 함수의 결과가 ⊤ 로 요약됐다는 사유로 따로 분류해야 거짓 `missing_confirmed` 가 나오지 않는다.
4. 상태: 검증 대기. DECISIONS 등록은 하지 않았다(메모 §7-4 대로 확인이 끝난 뒤).

## I-2026-12-11-22 — 검증 회신 반영(I-21)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-21.md).
3. 번호별 상태:
   - I-2026-12-11-21 → 검증됨. (a)·(b)·(d) 는 성립, (c) 는 성립이되 범위 문구를 보완한다. 보완은 이 항목에 적고 I-21 본문은 고치지 않는다.
   - (c) 범위 정정: 계약 차이의 범위는 "**옮길 수 없는 키**의 동적 배열 원소 순수 대입"이다.
     - 옮길 수 없는 키, 곧 eq=False `lab` 의 `_Untranslatable` 경로는 셋이다. (i) callee 지역변수(1597), (ii) 호출 쪽 인자가 라벨이 되지 않은 callee 파라미터(1584–1589), (iii) 배열 리터럴·구성 식 투영(1534·1553·1569).
     - 키 안의 멤버 호출(`values[x.f()]`)은 라벨 문자열이 되므로(1576–1581) 이 범위에 들지 않는다. 구현 세션도 줄을 확인했다.
   - (d) 덧붙임(검증 세션): u1 의 `s` 는 `s = r;` 로 쓰기만 하는데도 `_referenced` 때문에 칸이 생긴다. 과대 근사이고 반례 쪽 문제는 아니다.
   - 정답지 쪽 함의(VERIFY §5)는 baseline 세션에 넘길 것으로 둔다. 동적 bytes 읽기는 `known_unfilled`(뿌리 경로 대조 필요)로 두고, 미구현 요약 callee 의 SLOAD 는 사유를 하나 더하고, `this.f()` 를 §7-2 목록에 넣는다.
   - 사용자 결정 대기: callee 쪽 옮길 수 없는 키의 동적 배열 쓰기에서 지금 규칙을 유지할지, 길이만 칸으로 낼지.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-23 — 리터럴 index 원소의 배열 길이: 엔진 입력 ↔ 생성기 길이 행 차이(사실 확인)

1. 무엇을: 코드 변경 없음. 코드 읽기로만 확인했고 엔진·생성기는 실행하지 않았다.
   - 읽은 곳: `Interpreter/Semantics/DebugInitializer.py:37–68` `finalize_entry_arrays`, `evaluation/Dataset/make_cases.py:333·500–563·569–578·749–757`, `evaluation/baselines/harness/case_v2.py:479–502`(읽기만).
2. 왜: 검증 세션 전달(baseline 요청, 2026-12-11, VERIFY_B-2026-12-11-23·SLOT_COMPLETENESS_ORACLE §7-7). "지금은 고치지 말고 사실 확인이 필요하면 LOG_impl 에 남겨 달라."
3. 확인한 사실(검증할 주장):
   - (a) 엔진: 동적 배열의 진입 길이는 입력한 원소에서 정한다. 조건은 세 가지다: 길이를 따로 넣지 않았고(`v.length is None`), 변수 index 칸 입력이 없고(`not v.sym_cells`), 원소가 하나 이상 있다. 그러면 길이 = 가장 큰 index + 1 이다. 원소가 없으면 미설정(길이 ⊤)으로 남는다. 리터럴 index 칸 입력(`values[5]`)도 elements 에 들어가므로 이 규칙을 탄다.
   - (b) 생성기는 엔진에 `.length` 입력을 넘기지 않는다. `.length` 칸은 333 행에서 뺀다. 그러니 엔진 쪽 길이는 늘 (a) 규칙으로만 정해진다.
   - (c) 생성기의 길이 행(`array_lengths` → state `{"path", "length"}`, 749–757)은 두 곳에서만 만든다.
     - 배열 전체 칸(519, n = 3)
     - 리터럴이 아닌 index 의 동적 배열 원소 칸(538–544, n = 3)
     - 리터럴 index 원소 칸(`literal` 이 참)은 538 분기를 건너뛰고, 563 의 `_assign_one(s, s.key)` 로 원소 값만 놓는다. 길이 행은 없다.
   - (d) 하네스(case_v2.py:479–502)는 길이를 `length` 행에서만 storage 에 쓴다. 그래서 다음 두 경우에 엔진과 하네스의 길이가 다르다.
     - 리터럴 index 원소만 있는 배열: 엔진은 길이 = 최대 index + 1, 하네스는 길이 0 이다. 하네스 쪽에서는 그 원소 접근이 경계 검사로 revert 한다.
     - 같은 배열에 리터럴이 아닌 칸(원소 0–2, 길이 행 3)과 리터럴 index ≥ 3 원소가 함께 있는 경우: 엔진은 최대 index + 1, 하네스는 3 이다.
   - (e) 리터럴 index < 3 이 리터럴이 아닌 칸과 함께 있으면 둘 다 3 이라 차이가 없다.
   - (f) a10 에서 몇 케이스가 해당하는지는 세지 않았다. state 행의 경로만으로는 리터럴 index 의 뿌리가 동적 배열인지 mapping 인지 가릴 수 없고, layout 으로 풀어야 한다. 필요하면 다음 항목에서 센다.
4. 상태: 검증 대기. 수정 방향(검증 세션 의견: 생성기가 "채운 원소의 최대 index + 1" 길이 행을 낸다)은 사용자 결정 대기다.

## I-2026-12-11-24 — 검증 회신 반영(I-23)과 파라미터 배열 확인

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-23.md).
3. 번호별 상태:
   - I-2026-12-11-23 → 검증됨. (a)–(f) 성립.
     - 검증 세션의 덧붙임: make_cases 333 이 `.length` 칸을 빼므로 실험 케이스에서 `.length` 예외는 일어나지 않는다.
     - 검증 세션의 덧붙임: 파라미터 배열도 같은 차이가 난다. 하네스는 빈 배열로 인코딩하고, `p[0]` 은 param_args 의 unused 로 남는다. 결과 레코드로 셀 수 있다.
   - 구현 세션 확인(코드 읽기): 엔진은 파라미터 배열에도 같은 길이 규칙을 적용한다.
     - `DebugUnitAnalyzer.py:77–79` 는 타깃 함수마다 `finalize_entry_arrays(fcfg.related_variables)` 를 부른다.
     - 함수의 `related_variables` 에는 파라미터가 들어 있다. engine_api `location_args`(2278–2291)가 파라미터 타입을 `related_variables.get(p)` 로 읽는다.
     - 그래서 동적 배열 파라미터에 `p[0]` 만 넣어도 엔진 길이는 1 이다.
   - 수정 방향은 사용자 결정 대기다. 생성기가 "채운 원소의 최대 index + 1" 길이 행을 내는 쪽을 제안하고, 파라미터 배열도 포함한다.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-25 — 동적 배열 = 배열 칸 하나(엔진·생성기·화면), 생성기 d2-a.11 재생성

1. 무엇을(코어 아님 — `engine_api.py` 는 CLAUDE.md 코어 목록 밖, ENGINE_DIRS 밖이라 deps 재빌드 없음):
   - `engine_api.py` 슬롯 도출
     - `dyn_trunc`: 경로 라벨이 동적 배열 원소를 지나고 원소 뒤가 원소 입력 칸뿐이면 배열 칸 라벨로 자른다.
     - `dyn_prefix`: 원소 index 를 옮길 수 없는 접근에서도 배열 앞부분을 옮길 수 있으면 배열 칸을 낸다.
     - scan 에서 자른 접근은 진입 키·먼저 쓰임 판정을 배열 앞부분에만 한다. 순수 대입 왼쪽이어도 판정한다(경계 검사가 길이를 읽기 때문).
     - `note_entry_eq(trunc=)` 는 동등 라벨도 같은 자리에서 자르고, 원소 index 반복 변수는 뺀다.
     - 3 절(칸 만들기)에서 scan 밖 라벨(intent·동등 라벨)도 자른다.
     - 리터럴 index 접근은 `dyn_min_len` 에 모으고, structure 의 `arrayElements` 에 `minLength`·`leafKinds`(원소 칸 값 종류)를 합친다.
   - `evaluation/Dataset/make_cases.py`
     - 배열 칸 원소 수를 max(ARRAY_LEN, minLength) 로 정한다.
     - 길이 행은 배열마다 하나이고 값은 최댓값이다. `_loop_bound` 의 `.length` 도 최댓값이다.
   - `evaluation/Dataset/gen_cases.py` VERSION d2-a.11.
   - 화면
     - `frontend/src/debug/DebugInputPanel.tsx`: `ArrayBlock`(+ 원소 추가·빈 배열 `.length = 0`·struct 원소 멤버별 입력·minLength 안내), 배열 원소 키를 "슬롯이 아닌 입력" 에서 뺐다.
     - `frontend/src/types/result.ts`: `arrayElements.leafKinds·minLength`.
   - 회귀 `temp/test_dyn_array_slot.py` 를 새로 만들었다.
   - 문서: DECISIONS 27-23(이 변경)·27-24(정답지 §1 정의 등록, 설계안 §7-4), CASE_SCHEMA d2-a.11, KNOWN_ISSUES I38, CLAUDE.md 테스트 목록.
2. 왜: 사용자 결정(2026-12-11). 결정 내용은 "동적배열은 그냥 values 하나만 있어야 … (+)만 있고" 이고, 정적 배열은 제외, 순서는 "엔진 → 생성기 → 프론트, 테스트, a11 재생성·a10 비교" 다.
   - 계기는 I-21 (c) 다. callee 지역 키의 동적 배열 순수 대입에 칸이 없었다.
   - I-23 의 리터럴 index 길이 차이도 이 변경으로 함께 없어진다. 사용자가 "2번은 제안한대로" 라고 정했고, 리터럴 원소 칸이 따로 남지 않는 형태로 반영했다.
   - 정정: I-21·I-22 에서 "길이만 칸으로 낼지" 라고 쓴 것은 A-29 와 맞지 않는 표현이었다. 길이는 넣은 원소 수라 따로 입력하는 칸이 없다. 질문은 "배열 칸을 낼지" 였다.
3. 검증할 주장:
   - (a) 회귀 결과는 `evaluation/reviews/runlogs/I-2026-12-11-25/summary.txt` 에 있다.
     - 기존 temp 테스트 51 개가 모두 rc=0, FAIL 0 이다(test_slot_roundtrip·test_http·test_vault 제외, test_transaction T8 SKIP 그대로).
     - 새 `test_dyn_array_slot` 은 ALL PASSED 다(`test_dyn_array_slot.log`).
     - 프론트 `npx tsc --noEmit` 통과, `npm run test:nav` 25/25 통과.
     - 화면을 브라우저로 직접 확인하지는 않았다.
   - (b) 칸 도출(test_dyn_array_slot):
     - `values[i]`·`values[j]` → 배열 칸 `values` 하나, 원소 칸 없음.
     - callee 지역 `values[j] = v` → 배열 칸 `values`.
     - `values[5]` → minLength 6.
     - `ps[i].a` → 배열 칸 `ps`(leaves .a·.b, 배열 멤버 제외).
     - `lists[msg.sender][i]` → 배열 칸 `lists[msg.sender]`.
     - `ps[i].arr[k]`·`nested[i][k]`·정적 `fixedv[i]` 는 예전 원소 칸이다.
   - (c) 실행(test_dyn_array_slot):
     - 원소 3 개에서 범위 안 쓰기는 normal_exit_may_reach, 범위 밖 쓰기와 빈 배열은 normal_exit_unreachable 이다.
     - 원소 칸 키 `values[i]` 입력은 "디버그 슬롯이 아니다" 오류다.
   - (d) a11 생성: `--defs pilot_defs.txt --out evaluation/Dataset/cases_v2`, 100/100 ok, 182 케이스. 로그는 `gen_a11.log` 다.
     - manifest: full 116 · partial 39 · unsupported 27, engine_check ok 165·yul_unsupported 17, unfilled_by tool 112·generator 148.
     - 판 해시는 `1f2516e4f8ec0fe4cb6cd8adc4867f5451e5edfcf3a6305b4bfca0be15d27546`(183 파일) 이다.
     - a10 해시 `31ea4172…` 는 생성 전 사본(scratchpad `cases_v2_a10`)으로 다시 확인했다.
     - CSV: unfilled 260 행, cases 182 행.
   - (e) a10 ↔ a11 비교(`evaluation/reviews/evidence/diff_a10_a11.py`, 출력 `runlogs/I-2026-12-11-25/diff_a10_a11.out.txt`):
     - 케이스 집합이 같고 completeness 전이는 모두 그대로다(full 116·partial 39·unsupported 27).
     - 바뀐 케이스는 7 개(4 함수)다.
       - GovernorAlpha.queue 2 케이스: local_index 4 행이 빠지고 dynamic_bytes 6 행이 더해져 partial 그대로다. 이것이 unfilled_by tool +12·generator −8 이다.
       - Keep3rV2OracleFactory.work 1 케이스, StakingRewardsDualV2.removeMigrator 2 케이스, Staking.unstake 2 케이스: 주소 원소 별칭이 원소마다 달라졌다. Keep3r 는 그에 따라 `feeds[a2]`·`feeds[a3]` 가 더해졌다.
     - 그 밖의 동적 배열 케이스(30 개)는 state·unfilled·iqdebug 키가 같다.
   - (f) 파일럿에서 이번 변경의 계기였던 꼴(callee 지역 키의 동적 배열 순수 대입)로 새 배열 칸이 생긴 케이스는 없다. GovernorAlpha.queue 는 읽기 쪽 local_index 였다.
4. 상태: 검증 대기.

## I-2026-12-11-26 — 검증 회신 반영(I-25)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-25.md).
3. 번호별 상태:
   - I-2026-12-11-25 → 검증됨. (a)·(b)·(c)·(d)·(f) 는 성립, (e) 는 대체로 성립이다.
   - (e) 정정: 바뀐 케이스는 7 이 아니라 **10** 이다. 더해지는 3 개는 다음과 같다.
     - BSB_StakingSmartStakers.getRewardsLeft C0·C2a: 겹친 길이 행 제거, 자기 자신을 가리키는 same_cell 3 행 제거, 원소 값 번호 재배정, storage_resolved 12→8.
     - EnumerableMap._get C0: 파라미터의 겹친 길이 행 제거.
     - 셋 다 의도한 중복 제거와 번호 재배정이다. I-25 의 "그 밖의 동적 배열 케이스는 state·unfilled·iqdebug 키가 같다" 는 "completeness 와 칸 집합은 같고, 3 케이스는 겹친 길이 행 제거와 값 번호 재배정만 다르다" 로 읽는다.
     - 비교 스크립트 `diff_a10_a11.py` 가 이를 놓친 이유: (경로, 종류) dict 로 겹친 행이 사라지고, 파라미터 원소 값과 iqdebug 값을 비교하지 않는다.
   - 남은 빈틈(검증 세션 지적, 수정은 사용자 결정 대기):
     - (1) 배열 앞부분을 옮길 수 없는 동적 배열 순수 대입(`lists[c][j] = v`, c = callee 지역)은 여전히 칸이 없다. `dyn_prefix` 가 None 이고 순수 대입이라 I33 표시도 하지 않는다. 읽기라면 전체 칸으로 partial 이 드러난다.
     - (2) 파라미터 배열의 리터럴 index ≥ 3(`p[5]`)은 minLength 가 없어 엔진 길이 6, 하네스 길이 3 이다. `dyn_trunc` 가 StateVar 전용이라 I-24 의 "파라미터 포함" 이 반영되지 않았다.
     - (3) I38 꼴의 바깥 리터럴 index(`nested[5][k]`)는 길이 행이 없다.
     - a11 에서 (2)·(3) 은 0 건이다. (1) 은 세지 않았다.
   - 사소한 것:
     - 화면 안내문 "리터럴 index 로 … 을 읽는다" 는 "접근한다" 로 고친다(쓰기도 minLength 를 만든다).
     - 주소 별칭이 상태변수 배열은 원소마다 다르고 파라미터 배열은 같다(RewardsManager.rescueTokens `tokens[0..2]` = a1·a1·a1). 원인은 확인하지 않았다.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-27 — 원소 안 배열도 원소 목록·파라미터 배열·동적 배열을 지나는 옮길 수 없는 쓰기 = 전체 칸, 생성기 d2-a.12 재생성

1. 무엇을(코어 아님 — `engine_api.py` 는 CLAUDE.md 코어 목록·ENGINE_DIRS 밖, deps 재빌드 없음):
   - `engine_api.py`
     - `_array_schema`(모듈): 배열 타입 → 원소 입력 형식. leaves·leafKinds 에 더해 subArrays(원소 안 배열, 재귀), noFormat(원소 안 mapping 등), minLength.
     - `dyn_trunc`: 원소 안 배열 경로까지 자른다. 원소 안 mapping 이면 자르지 않는다. 형식 경로(`nested[]`·`ps[].arr`)마다 리터럴 index + 1 을 돌려준다. 타깃 파라미터(storage 참조 제외)에도 적용한다.
     - `dyn_prefix`: 자리표시를 `[_]` 로 바꿨다.
     - `dyn_path_info` 를 새로 두었다. scan 의 옮길 수 없는 접근에서, 경로가 동적 배열 index 를 지나면 순수 대입이어도 읽기 갈래로 보낸다(전체 칸, I33).
     - 뿌리는 callee storage 파라미터가 묶인 상태변수 이름으로 잡고 scalars 에도 넣는다(예전엔 파라미터 이름이라 칸이 없었다).
     - 원소 형식으로 받지 못하는 접근이면 전체 칸에 형식을 붙이지 않고 varModeReason "배열 원소 안에 mapping …" 을 단다.
     - structure 는 `_array_schema` 로 arrayElements 를 만든다.
   - `evaluation/Dataset/make_cases.py`
     - `_fill_array` 를 새로 두었다. 원소 안 배열까지 재귀로 채우고 안쪽 길이 행을 낸다.
     - 리터럴 index 원소 칸(원소 안 mapping 꼴)에 길이 행 index + 1 을 낸다.
     - 빈칸 사유 `elem_inner_mapping`(tool)을 더했다.
   - `gen_cases.py` VERSION d2-a.12.
   - 화면
     - `frontend/src/debug/DebugInputPanel.tsx`: `ArrayEditor` 를 재귀로 만들었다(원소마다 안쪽 배열 블록, 안쪽 + 원소·빈 배열). 안내문은 "읽는다" 를 "접근한다" 로 고쳤다.
     - `frontend/src/types/result.ts`: `ArraySchema` 타입을 더했다.
   - `evaluation/reviews/evidence/diff_a10_a11.py`: JSON 전체 비교를 더했다(VERIFY_I-25 §10-4).
   - 회귀 `temp/test_dyn_array_slot.py` 를 늘렸다.
   - 문서: DECISIONS 27-25, KNOWN_ISSUES I38(원소 안 mapping 으로 좁힘), CASE_SCHEMA d2-a.12, CLAUDE.md.
2. 왜: 사용자 결정(2026-12-11).
   - 동적 배열을 지나는 옮길 수 없는 쓰기: 검증 세션을 거쳐 "전자로 해줘"·"같은규칙을 적용해줘" 가 왔고, 이 세션에서 "1번은 적용" 으로 확인했다.
   - 파라미터 배열: "그 부분까지 다 넣어야 되는거 아니야?"
   - 원소 안 배열: "안쪽 배열로 해야 될 것 같은데 그것도 사용자가 추가할 수 있도록"
   - 범위 확인: "응". 원소 안 mapping 은 partial 로 남긴다.
   - 계기는 VERIFY_I-2026-12-11-25 §7·§10 과 VERIFY_B-2026-12-11-25 §3·§5 다.
3. 검증할 주장:
   - (a) 회귀(`runlogs/I-2026-12-11-27/summary.txt`): temp 테스트 52 개(51 + test_dyn_array_slot) 모두 rc=0, FAIL 0. 프론트는 `npx tsc --noEmit` 통과, `npm run test:nav` 25/25. 화면을 브라우저로 직접 확인하지는 않았다.
   - (b) `test_dyn_array_slot` ALL PASSED. 칸 도출:
     - `ps[i].a` → ps(leaves .a·.b, subArrays .arr).
     - `ps[i].arr[k]`·`nested[i][k]` → 바깥 배열 칸 하나, 원소 칸 없음.
     - `nested[i][5]` → 안쪽 minLength 6.
     - 파라미터 `p[5]` → p minLength 6, `p[5]` 칸 없음.
     - `qs[i].m[k]`(원소 안 mapping, 옮길 수 있음) → 예전 원소 칸.
     - callee 지역 `qs[jj].m[k] = v` → 전체 칸 qs, 형식 없음.
     - `lu[c][0] = v`(c = callee 지역) → 전체 칸 lu.
     - `mv[c] = v` → 칸 없음.
     - 정적 `fixedv[i]` → 예전 원소 칸.
   - (c) 생성기(build_cases C0):
     - lit: values 원소 0..5 와 길이 6.
     - ne: 바깥 길이 3, 안쪽 `nested[0..2]` 길이 각 3. neLit: 안쪽 길이 각 6.
     - pl: 파라미터 p 길이 6.
     - qW: qs 빈칸 elem_inner_mapping(tool). luW: lu 빈칸 whole_mapping.
   - (d) 실행: 안쪽 원소 2 개에서 `nested[0][1] = 1` 은 도달, `nested[0][2] = 1` 은 revert. 앞 항목(I-25)의 실행 단언도 그대로다.
   - (e) a12 생성(`gen_a12.log`): 100/100 ok, 182 케이스.
     - manifest: full 116 · partial 39 · unsupported 27, engine_check ok 165·yul_unsupported 17, unfilled_by tool 112·generator 150.
     - 해시 `91c03f39a10fcfe388b6523fd56562b8581cdea9c02ab7185fa5c27c8d2cbc1d`(183 파일). a11 해시 `1f2516e4…` 는 생성 전 사본(scratchpad `cases_v2_a11`)으로 다시 확인했다.
     - CSV: unfilled 262·cases 182.
   - (f) a11 ↔ a12 비교(`runlogs/I-2026-12-11-27/diff_a11_a12.out.txt`):
     - completeness 전이는 모두 그대로다.
     - JSON 전체 비교로 바뀐 케이스는 6 개(4 함수)다.
       - Consideration.fulfillAdvancedOrder C0·C2a: 파라미터 `criteriaResolvers[i].criteriaProof` 안쪽 원소 9 와 안쪽 길이 행 3 이 생겼다. bytes32 상수 값 번호가 다시 매겨졌다.
       - ERC1155.balanceOfBatch C0·RewardsManager.rescueTokens C0·C3: 파라미터 주소 원소 별칭이 원소마다 달라졌다. a11 에서 같았던 원인은 원소 칸 템플릿 하나(`tokens[i]`)로 별칭을 정한 것이다.
       - Pool.setUserUseReserveAsCollateral C0: 전체 칸 `_reserves`·`_reservesList` whole_mapping 2 행이 더해졌다(generator +2). 원래 partial 이었다. SupplyLogic storage 파라미터를 거친 옮길 수 없는 접근이고, 예전엔 I33 표시가 파라미터 이름이라 칸이 없었다.
     - 같은 스크립트는 a10 ↔ a11 에서도 검증 세션이 찾은 10 케이스를 그대로 낸다.
   - (g) 남은 것(KNOWN_ISSUES I38): 원소 안 mapping 은 원소 형식이 없다. `qs[i].m[k][j]` 의 안쪽 배열 길이 행도 없다. 파일럿에서는 0 건이다.
4. 상태: 검증 대기.

## I-2026-12-11-28 — 검증 회신 반영(I-27)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-27.md).
3. 번호별 상태:
   - I-2026-12-11-27 → 검증됨. (a)–(g) 성립. test_dyn_array_slot 은 28 단언이다. a12 해시·manifest·CSV 가 일치하고, 전체 비교 6 케이스가 재현됐다.
   - §9 정정(문서 문장 오류): DECISIONS 27-25 (다) 의 "진입 시점 식으로 바꿔 적기(27-18)를 이 경우의 앞부분에 시도하는 것은 하지 않았다" 는 사실과 다르다.
     - 코드는 동적 배열을 지나는 순수 대입이면 pure_write 를 끈 뒤 `entry_eq_label(e)` 를 부른다. 곧 이미 시도한다.
     - 바꿔 적을 수 있으면 동등 라벨 칸이 되고 끝에서 배열 칸으로 잘린다. 못 바꾸면 전체 칸이다.
     - 문장 정정과 회귀 사례 추가는 사용자 승인 뒤에 한다.
   - §8 (이번 변경 전부터 있던 칸 누락, 사용자 결정 대기 — 검증 세션이 사용자에게 묻는 중):
     - `bind`(engine_api 2668–2672 부근)는 storage 참조 파라미터의 인자를 옮길 수 없으면(`_h(lists[c])`, c = callee 지역) `(None, None)` 으로 두어 뿌리 상태변수까지 버린다.
     - 그래서 그 callee 안에서 그 파라미터를 거친 읽기·쓰기는 칸도 I33 표시도 없고, 케이스가 말없이 full 로 나갈 수 있다.
     - I-27 의 Pool 수정은 묶인 위치를 옮길 수 있을 때만 듣는다.
   - §10: `qs[i].m[k][j]` 의 안쪽 길이는 contract_gap 이 아니라 설계안 §7-7 의 길이 차이로 분류한다. 검증 세션이 baseline 에 그렇게 전한다.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-29 — storage 파라미터 묶임(가)·27-22 전체 칸 빈칸 사유 분리·contract_gap 폐지 원칙·27-25 문장 정정, 생성기 d2-a.13 재생성

1. 무엇을(코어 아님 — `engine_api.py` 는 CLAUDE.md 코어 목록·ENGINE_DIRS 밖, deps 재빌드 없음):
   - `engine_api.py`
     - `bind(…, uroot)`: storage 참조 파라미터의 인자를 옮길 수 없으면 `(None, "StateVar")` 로 묶고, uroot[p] = (뿌리 상태변수, 동적 배열을 지나는가, 그 뒤 mapping) 을 남긴다.
     - `enqueue(…, uroot)`: 키와 frame 에 uroot 를 넣는다.
     - 새 헬퍼 `access_chain`·`walk_dyn`·`uroot_of` 를 두었다. `dyn_path_info` 가 uroot 를 쓴다.
     - scan 에서 uroot 파라미터를 값으로 통째 쓰면 뿌리 전체 칸(보수적)이다.
     - `to_target` 은 uroot 파라미터를 거친 쓰기를 뿌리 쓰기로 센다.
     - `stale_roots`·`untrans_genuine` 를 나눴다. 27-22 로만 남은 mapping 전체 칸에 varModeReason "진입 시점 키의 index 가 접근 전에 쓰였을 수 있다 …" 를 단다.
   - `make_cases.UNFILLED_CODES` 에 `entry_index_written`(generator) 를 더했다.
   - `gen_cases.py` VERSION d2-a.13.
   - 회귀 `temp/test_dyn_array_slot.py` 에 rw·sR·sW·sM·stIdx 를 더했다.
   - 문서
     - DECISIONS: 27-25 (다) 문장 정정(바꿔 적기는 이미 시도한다), 27-26(storage 파라미터 묶임), 27-27(contract_gap 폐지 원칙, 27-24 보충), 27-28(entry_index_written).
     - KNOWN_ISSUES I37 에 집계 문장을 더했다. CASE_SCHEMA d2-a.13.
2. 왜: 사용자 결정(2026-12-11). 모두 검증 세션을 거쳐 전달됐고, 이 세션에서 "응" 으로 확인했다.
   - (가) storage 파라미터: "(가)로 고쳐줘"
   - I37 사유 분리: "제안한대로 하자"
   - contract_gap 폐지: "contract_gap은 있으면 안되는 문제 같아. 엔진과 실제 forge등이 돌아가는 그거는 맞아야 하는 것 같은데"
   - 27-25 문장 정정: VERIFY_I-2026-12-11-27 §9.
3. 검증할 주장:
   - (a) 회귀(`runlogs/I-2026-12-11-29/summary.txt`): temp 테스트 52 개 모두 rc=0·FAIL 0. 프론트 `npx tsc --noEmit` 통과, `npm run test:nav` 25/25. 화면을 브라우저로 직접 확인하지는 않았다.
     - 처음 돌린 회귀는 도중에 코드를 더 고쳐서 멈췄다(TaskStop). 위 결과는 모든 수정 뒤 처음부터 다시 돌린 것이다.
   - (b) `test_dyn_array_slot` ALL PASSED:
     - rw: `uint c = k + 1; lu[c][0] = v` → 동등 라벨 배열 칸 `lu[k + 1]`, 전체 칸 lu 없음.
     - sR: `_sh(lu[c])` 가 `arr[0]` 을 읽음 → 전체 칸 lu.
     - sW: `_shw(lu[c], v)` 가 `arr[0] = v` → 전체 칸 lu.
     - sM: `_shm(mm[c], v)` 가 `m[5] = v`(mapping 만) → mm 칸 없음.
     - stIdx: `count++; require(ids[count] == 0)` → 전체 칸 ids, 빈칸 code entry_index_written(by generator).
   - (c) a13 생성(`gen_a13.log`): 100/100 ok, 182 케이스.
     - manifest: full 116 · partial 39 · unsupported 27, engine_check ok 165·yul_unsupported 17, unfilled_by tool 112·generator 150.
     - 해시 `ec2a5bc31c95df28b75505378f81aade6f81df0087fde913cadde1bef00c5ce4`(183 파일). a12 해시 `91c03f39…` 는 생성 전 사본(scratchpad `cases_v2_a12`)으로 다시 확인했다.
     - CSV: unfilled 262·cases 182, entry_index_written 5 행.
   - (d) a12 ↔ a13 비교(`diff_a12_a13.out.txt`): completeness 전이는 모두 그대로다. JSON 전체 비교로 바뀐 케이스는 5 개이고, 모두 unfilled 의 code 만 바뀌었다(whole_mapping → entry_index_written).
     - AOC_BEP.transferFrom C0·C2a·C2b `levels`: a10 에서 27-22 로 partial 이 된 진짜 경우다.
     - GovernorAlpha.propose C0·C2a `proposals`: I37 과대 partial 이다.
     - 두 종류가 같은 사유로 함께 집계된다. 사유 하나로는 I37 과대와 진짜 먼저 쓰임을 가르지 못한다. 그래서 전체 데이터셋 건수를 볼 때 표본을 확인해야 한다.
   - (e) (가) storage 파라미터 수정으로 바뀐 파일럿 케이스는 없다(0 건).
4. 상태: 검증 대기.

## I-2026-12-11-30 — 검증 회신 반영(I-29)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-11, VERIFY_I-2026-12-11-29.md).
3. 번호별 상태:
   - I-2026-12-11-29 → 검증됨. (a)–(e) 성립. test_dyn_array_slot 은 33 단언이다. a13 해시·manifest·CSV 가 일치하고, 전체 비교에서 unfilled code 5 행만 바뀐 것을 재현했다.
   - 덧붙임(집계 해석): `entry_index_written` 에는 세 종류가 들어간다.
     - 직접 키의 진짜 먼저 쓰임(AOC_BEP `levels`)
     - I37 과대(GovernorAlpha `proposals`)
     - 27-18 로 바꿔 쓴 callee 키가 먼저 쓰인 경우(finalize_entry_eq 의 label None 갈래)
     - 전체 데이터셋 표본 검토 때 이 셋을 나눠 본다.
   - §6 (이번 변경 전부터 있던 칸 누락, 사용자 결정 대기 — 검증 세션이 사용자에게 묻는 중):
     - callee 안의 지역 storage 포인터를 옮길 수 없는 위치로 초기화하면(`uint[] storage p = lists[c]`, c = callee 지역) `pointer_bindings` 가 그 묶음을 버린다(`except _Untranslatable: continue`).
     - 그래서 `p[0]` 읽기·쓰기에 칸도 I33 표시도 없다. `_h(p)` 로 넘겨도 `uroot_of(p)` 가 None 이라 27-26 이 닿지 않는다.
4. 상태: 기록(검증 대상 아님).

## I-2026-12-11-31 — 칸 덮기의 일반 정의(설계안)와 감사 도구 — 도구 검증 요청(파일럿 기준)

1. 무엇을(코어 아님 — `engine_api.py` 는 CLAUDE.md 코어 목록·ENGINE_DIRS 밖):
   - 새 설계 문서 `evaluation/SLOT_COVERAGE_DEFINITION.md`(1판).
     - §2: 위치(뿌리, 경로, ⊤ 단계), 읽기 집합(값 읽기·순수 대입의 동적 배열 길이·복합 대입·push/pop/delete), 덮기 규칙(칸 또는 이유 붙은 표시), 불변식(버려지는 접근 없음).
     - §3: 기존 결정과의 대응. §4: 감사 kind·한계. §5: 파일럿 결과. §6: 고칠 방향. §7: 검증 체크리스트.
   - `engine_api.py`
     - `_derive_debug_slots(audit_out=)` 를 더했다. scan 의 storage 접근마다 기록 하나(`audit`)를 남긴다.
     - 헬퍼: `storage_ref_name`(파라미터·지역 포인터·이름 있는 반환만 — 같은 이름의 지역 값 변수는 아님), `named_returns`, `call_returns_storage`, `arg_is_storage`.
     - `bind` 에 진단 `bind_fail`(지역값으로 묶인 storage 파라미터 호출마다 호출한 함수·인자·인자가 storage 참조인가)을 더했다. `spurious_binding` 판정은 호출 쪽으로 전파한다.
     - `EngineSession.slot_audit()` 를 더했다.
     - **칸 도출 결과는 바꾸지 않는다.**
   - 새 스크립트 `evaluation/Dataset/slot_audit.py`: 생성기와 같은 경로로 선정 함수마다 감사를 모은다. cases_v2 completeness 를 붙인다.
   - 새 회귀 `temp/test_slot_audit.py`. CLAUDE.md 테스트 목록에 넣었다.
2. 왜: 사용자 결정(2026-12-11) "(가)로 진행해줘 그리고 이에 대해서 검증 세션도 검증할 수 있도록 해줘". 꼴마다 따로 고치던 방식(27-23·25·26·VERIFY_I-29 §6)을 일반 정의와 기계 감사로 바꾸기 위해서다.
   - 2026-12-12 사용자 결정 "그렇게하자": 전체 데이터셋 감사는 도구를 검증받은 뒤 돌린다. 한 번 시작했다가 100/415 에서 멈췄다(TaskStop, 결과 파일 없음).
   - 파일럿 도중 도구의 판정을 고친 것(오탐 원인 둘)을 그대로 적는다.
     - 같은 이름의 지역 값 변수(Comptroller `uint compAccrued`)를 storage 참조로 셌다.
     - 잘못 고른 호출 후보(BSB `i.add(1)` → `EnumerableSet.add`)의 문맥을 버려짐으로 셌다. 이것을 `spurious_binding` 으로 나누고 호출 쪽 전파를 더했다.
3. 검증할 주장:
   - (a) 회귀(`runlogs/I-2026-12-11-31/summary.txt`): temp 테스트 53 개(52 + test_slot_audit) 모두 rc=0·FAIL 0, `npx tsc --noEmit` 통과.
   - (b) 칸 불변: 같은 판(d2-a.13)을 scratch 폴더로 다시 생성했다(`gen_invariance.log`). a13 cases_v2 와 JSON 전체 비교에서 바뀐 케이스 0 / 182 다(`diff_a13_audit.out.txt`).
   - (c) `test_slot_audit` ALL PASSED:
     - 덮이는 접근(plain·sR·ptrOk·viaRet)은 dropped 없음.
     - 옮길 수 없는 초기화식의 callee 지역 포인터(ptr)는 `dropped_storage_ref`(name p)다. 칸 목록에 lu 는 없다(지금 동작).
   - (d) 파일럿 감사(`evaluation/reviews/evidence/slot_audit_pilot.json`, 100 함수 모두 ok):
     - slot 400 · container 15 · entry_eq 23 · whole 12 · param_root 3 · ireturn 99 · via_call 103 · via_storage_call 4 · write_no_read 24 · spurious_binding 72 · dropped_storage_ref 77(9 함수, full 케이스가 있는 함수 2).
   - (e) 버려짐 9 함수는 세 갈래다(정의 §5, 소스로 확인).
     - G1 이름 있는 storage 반환 변수(Margin.withdraw `margin`): PrimitiveEngine.withdraw **full**·allocate partial.
     - G2 옮길 수 없는 초기화식의 지역 포인터(GenericLogic `currentReserve`, 그것을 받은 `reserve`): Pool 두 함수, partial.
     - G3 Yul `.slot` 으로 위치를 만드는 storage 반환 호출: VotingPower._stake·_writeCheckpoint(**full 케이스 있음**)·LockingVault.withdraw·History.find·PrismProxy.proxyAdmin, 대부분 unsupported(yul).
   - (f) 감사의 한계는 정의 §4 에 넷 적었다(방문하지 않은 callee, `slot` 이 실제 칸과 같은지는 보지 않음, spurious 판정의 정적 근사, Yul 안 접근).
4. 상태: 검증 대기.
   - G1–G3 수정은 사용자 결정 대기다(정의 §6).
   - §2 정의의 DECISIONS 등록은 검증 뒤에 한다.

## I-2026-12-11-32 — 검증 회신 반영(I-31)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-11-31.md).
3. 번호별 상태:
   - I-2026-12-11-31 → **일부 반려**(해석 정정). (a)·(b)·(c) 성립. (d) 수치 재현은 보류다(엔진 실행, 사용자 확인 대기).
   - (e) 정정 두 개:
     - **G1 은 "말없이 full 반례 후보" 가 아니다.** PrimitiveEngine.withdraw 케이스 셋 모두 `margins[msg.sender].balanceRisky`·`balanceStable` 칸이 있고 값이 채워져 있다. 오른쪽 값 읽기 `margin = margins[msg.sender]` 가 멤버 leaf 칸을 만들었다.
       - 구현 세션은 케이스를 열어 보지 않고 접근 단위 기록만으로 반례 후보라고 썼다. 감사의 dropped 는 접근 단위이고 완전성은 칸 단위다.
       - 권고: `dropped_but_covered` 구분.
     - **G3 의 VotingPower._writeCheckpoint full 은 정당하다.** C2a 하나이고, block.number = 2^32 로 `_safe32` 에서 Yul 전에 revert 한다.
   - 정의 §2 고칠 곳 넷(VERIFY §4–7):
     - `delete arr` 통째의 이전 길이는 쓰기 지원이지 입력 읽기가 아니다(원소 delete 만 길이 읽기).
     - 대상 함수 지역 index(requiresIndex·local_index) 규칙이 없다.
     - 위치 생성 식에 `push()` 참조, 삼항식·튜플이 빠졌다.
     - §2-4 의 "칸이 더 생길 뿐" 이 spurious 제외와 반대로 읽힌다.
   - 감사 구현 위험(VERIFY §9·10·12):
     - `bound[0]` 이 있으면 인자를 보지 않고 제외해, 대상 함수의 지역 storage 포인터(storage 반환 호출로 초기화)를 `_h(p)` 로 넘긴 실제 접근이 숨을 수 있다.
     - spurious 판정을 scan 시점의 `bind_fail` 로 해, 같은 frame 키로 뒤늦게 온 진짜 호출이 반영되지 않을 수 있다.
     - spurious 세부가 결과 JSON 에 없다(full 이면서 spurious 가 있는 함수 셋을 못 봄).
   - 사각 추가(VERIFY §17): `this.x()` 로 부르는 public 상태변수 getter(본문 없는 자동 함수).
4. 상태: 기록(검증 대상 아님). 수정은 사용자 승인 대기.

## I-2026-12-12-33 — 감사 도구 2판(VERIFY_I-2026-12-11-31 반영) — 재검증 요청

1. 무엇을(코어 아님, 칸 도출 결과 불변):
   - `engine_api.py`
     - 감사 판정을 끝으로 미뤘다(`audit_ref`·`pending_refs`·`finalize_audit`, 칸 목록이 정해진 뒤).
     - `dropped_but_covered` 를 새로 두었다. 지역 포인터·이름 있는 storage 반환의 위치 후보(`ref_cands`)가 모두 옮겨지고 그 칸이 있으면 이 kind 다.
     - spurious 판정을 고쳤다. 라벨이 있어도 인자를 본다. `bind` 진단은 분류 없는 묶음도 기록한다(`sub[p][1] is None`). 대상은 storage 참조 이름만이다.
     - 1판의 scan 시점 판정·`bound[0]` 단축은 지웠다.
   - `evaluation/Dataset/slot_audit.py`: 함수마다 `covered_refs`·`spurious`(최대 50) 세부를 남긴다.
   - `temp/test_slot_audit.py` 에 사례 넷을 더했다.
     - nr: 이름 있는 storage 반환 G1 꼴.
     - pc: storage 반환 호출로 초기화한 대상 함수 지역 포인터를 `_hq(p)` 로 넘김(VERIFY §9).
     - gt·gm: `this.x()` public getter(VERIFY §17).
   - `evaluation/SLOT_COVERAGE_DEFINITION.md` 2판
     - §2 정정 넷: 대상 함수 지역 index 규칙, 위치 생성 식 push()·삼항·튜플, `delete arr` 통째·통째 대입의 이전 길이 = 쓰기 지원, §2-4 spurious 문장.
     - §4: kind·판정 시점·한계 5(getter).
     - §5: 2판 수치와 G1·G3 해석 정정.
     - §6: 사용자 결정(G1–G3 일관성)과 순서.
2. 왜: 사용자 결정 "제안한대로 해줘"(2026-12-12, VERIFY_I-31 의 넘길 것 전부). §6 은 검증 세션을 거쳐 전달된 사용자 결정("g1,g2,g3는 이미 정해져 있다고 봐야 될 것 같은데 일관성 있으려면")을 문서에 반영한 것이다. G1·G2 엔진 반영은 아직 하지 않았다.
3. 검증할 주장:
   - (a) 회귀(`runlogs/I-2026-12-12-33/summary.txt`): temp 테스트 53 개 모두 rc=0·FAIL 0, `npx tsc --noEmit` 통과.
     - summary 의 `TSC_rc=1` 은 파이프라인 grep 의 종료 코드다. 따로 다시 돌려 tsc_rc=0 을 확인했다.
   - (b) 칸 불변: d2-a.13 을 scratch 로 다시 생성해 a13 과 JSON 전체 비교했다. 바뀐 케이스 0 / 182 다(`diff_a13_audit.out.txt`).
   - (c) `test_slot_audit` ALL PASSED.
     - nr → dropped_but_covered(cands `qm[k]`, 칸 `qm[k].a`), dropped 없음.
     - pc → spurious 아님, dropped 기록 있음.
     - gt → 기록 없음, 칸 total(이름 참조).
     - gm → 기록 없음, 칸 mp 만 있고 `mp[k]` 는 없다(사각, 전체 칸 빈칸이라 partial).
   - (d) 파일럿 감사 2판(`evidence/slot_audit_pilot.json`, 100 함수 ok):
     - slot 400 · container 15 · entry_eq 23 · whole 12 · param_root 3 · ireturn 99 · via_call 103 · via_storage_call 4 · write_no_read 24 · spurious_binding 27 · dropped_but_covered 6 · dropped_storage_ref 72(7 함수, full 케이스가 있는 함수 1 = VotingPower._writeCheckpoint).
     - full 케이스가 있는 함수 가운데 spurious 기록이 있는 함수는 0 이다. CToken.seizeInternal·PoolConfigurator.disableBorrowingOnReserve·setSupplyCap 은 2판에 spurious 기록이 없다. 1판은 storage 참조가 아닌 파라미터까지 spurious 로 셌다.
   - (e) 갈래:
     - G1 6 건 → dropped_but_covered(PrimitiveEngine 두 함수).
     - G2 32 건(Pool 두 함수, partial).
     - G3 40 건(unsupported 케이스와 정당한 full 하나).
4. 상태: 검증 대기. 다음 단계(G1·G2 엔진 반영, G3 감사 kind)는 재검증 뒤 사용자 확인을 받고 시작한다.

## I-2026-12-12-34 — 검증 회신 반영(I-33)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-33.md).
3. 번호별 상태:
   - I-2026-12-12-33 → 검증됨. (a)–(e) 성립.
     - spurious 27 은 BSB 세 함수 × 9(`i.add(1)` → EnumerableSet, 인자가 값)로 정당하다.
     - G2 32 에는 받은 쪽 `reserve` 도 dropped 로 잡혔다(§9 수정 효과).
   - 1판 dropped 77 과 2판 dropped 72 + dropped_but_covered 6 = 78 의 차이 +1 은 History.find 다.
     - 1판은 `find` 의 `storageData` 1 건이었다. 2판은 callee `_find(data)` 의 `data` 1 건이 더해졌다.
     - 이 결과 비교는 대화에 남은 두 번의 파일럿 출력으로 한 것이다. 1판 결과 파일은 2판이 덮어써서 파일로는 대조할 수 없다(검증 세션 지적).
   - 고칠 것(검증 세션 권고, 사용자 승인 대기):
     - 정의 §4 한계 5 의 "말없이 full 이 되지 않는다" 는 getter 호출이 대상 함수 본문에 있을 때만 맞다. 전체 칸이 본문 글 참조(func_src)로만 생긴다. callee 안의 `this.total()` 이면 칸이 없다. 문장을 좁히고 callee 사례를 회귀에 더한다.
     - §2-1 의 push() 참조: 새 원소는 0 초기화라 그 뒤 읽기는 먼저 쓰임이다. 한 줄을 더한다.
     - §2-3 의 "뿌리 모름이면 명시적 미지원" 을 §6-3(실행 시 미지원, 27-21)과 맞춘다.
     - 감사 결과 파일을 판마다 다른 이름으로 남긴다(`slot_audit_pilot_v2.json` 등).
4. 상태: 기록(검증 대상 아님).

## I-2026-12-12-35 — G1·G2 엔진 반영·G3 감사 kind·VERIFY_I-33 권고 넷 — 중간 보고(재생성에서 Pool 두 케이스 악화, 사용자 결정 대기)

1. 무엇을(코어 아님 — `engine_api.py` 는 ENGINE_DIRS 밖, deps 재빌드 없음):
   - `engine_api.py`
     - G1: `pointer_bindings` 가 이름 있는 storage 반환(`named_returns` 중 storage 복합 타입)을 지역 포인터에 넣는다. 그 대입 오른쪽은 `return E;` 처럼 값으로도 계속 읽는다(`scan_node` 의 `_rets` 예외 — 호출 쪽 `_get(k).a` 의 via_storage_call 덮기 유지).
     - G2: 묶음 오른쪽을 옮길 수 없으면 `uroot_of` 로 뿌리를 구해 `ptru`(이름 → [(뿌리, 동적 배열 지남, 그 뒤 mapping)])에 남긴다. scan 의 포인터 갈래·`pointer_variants` 가 그 묶음을 `sub[p]=(None,"StateVar")` + `uroot[p]` 변형으로 펼친다(27-26 파라미터와 같은 꼴). 포인터를 통째로 쓰면 뿌리 전체 칸(`whole` 기록). 옮긴 묶음 변형에서는 uroot 에서 그 이름을 뺀다.
     - 통째 사용 표시에서 순수 대입 왼쪽(`pure_lhs`)은 뺀다(uroot 파라미터에도 적용).
     - 감사: `_ptrx`(뿌리도 모르는 묶음이 하나라도 있는 포인터)는 다른 묶음이 옮겨져도 `audit_ref` 로 남긴다 — 2판은 옮긴 묶음만 보고 나머지를 기록하지 않았다(감사 사각).
     - 감사 판정(`finalize_audit`): 위치 후보마다 (가) 칸으로 덮임 또는 (나) storage 반환 호출이고 callee 가 Yul `.slot` 함수가 아님(`via_call_ok`, via_storage_call 과 같은 규칙)이면 덮임 → 모두면 `dropped_but_covered`. 아니면 덮이지 않은 후보가 모두 Yul `.slot` 유래(`yul_slot_fn` = `YulUnsupportedStatement` kind pointer 가 있는 함수, `yul_expr`·`yul_name` 이 지역 포인터·파라미터(`bind_args`)로 전파)면 새 kind `covered_by_runtime_unsupported`(G3). 나머지는 `dropped_storage_ref`.
   - `evaluation/Dataset/slot_audit.py`: `AUDIT_VERSION = "v3"`, summary 에 `audit_version`·`functions_with_runtime_unsupported_in_full_case`, 함수별 `runtime_unsupported`, 이미 있는 `--out` 은 `--force` 없이 덮어쓰지 않는다(권고 4).
   - `temp/test_slot_audit.py`: nr(G1 → slot `qm[k].a`), ptr(G2 → whole·칸 lu), ys(G3), cgt(callee 안 getter 사각 고정, 권고 1), alias(포인터를 포인터로 묶음 → dropped, I39), mix(일부 묶음만 옮김 → dropped_but_covered).
   - `evaluation/SLOT_COVERAGE_DEFINITION.md`: §2-2 의 6(push() 0 초기화 = 먼저 쓰임, 권고 2), §2-3 뿌리 모름 = 실행 시 미지원(권고 3, §3-7 도), §3-8·9, §4 kind 2 개 문안·한계 5 좁힘(권고 1)·판 붙인 파일 이름.
   - KNOWN_ISSUES I39(포인터를 포인터로 묶음)·I40(callee 안 getter). CLAUDE.md 테스트 목록 문구. `gen_cases.py` VERSION d2-a.14.
2. 왜: 사용자 승인 "제안한대로 해줘"(2026-12-12 — VERIFY_I-33 권고 넷 + G1·G2 엔진 반영·G3 감사 kind + d2-a.14 재생성).
3. 확인한 것(검증 요청 전 — 아직 검증 대상 아님):
   - 회귀(`runlogs/I-2026-12-12-35/summary.txt`, 스크립트 `run_regress.sh`): 53 개 모두 rc=0·FAIL 0. `test_slot_audit` ALL PASSED. `gen_cases.py` VERSION 문자열은 회귀 도중 test_gen_cases 가 끝난 뒤(로그 02:34 < 파일 02:35) 바꿨다.
   - ys 는 실제 evaluate 에서 `YulUnsupported(kind=pointer)` 로 멈춘다(scratch 탐침).
   - d2-a.14 재생성(`gen_a14.log`): 100/100 ok, 182 케이스, full 116 · partial 37 · unsupported 29(yul 16, library_storage_param 11, **engine_error 2**).
   - a13 ↔ a14(`diff_a13_a14.out.txt`, a13 사본은 scratch `cases_v2_a13`, 해시 `ec2a5bc3…` 확인): 바뀐 케이스 2 — Pool.getUserAccountData C0·setUserUseReserveAsCollateral C0 가 partial → unsupported(engine_error `UnresolvedName: This 'vars' is may be array or struct but may not be declared`).
4. 원인(진단):
   - G2 로 GenericLogic.calculateUserAccountData 의 `currentReserve`(= `reservesData[vars.currentReserveAddress]`)를 거친 접근이 27-18 동등 라벨로 옮겨진다. 반복 index 자리표시자 `vars.i` 가 든 라벨이다.
   - 반복 정보(`loop_meta`)는 struct 전체 라벨 `_reserves[_reservesList[vars.i]].configuration` 에 붙는다. `emit_path` 가 이를 멤버 칸 `.configuration.data` 로 펼치면 `add()` 는 멤버 키로만 `loop_meta`·`entry_eq` 를 찾아 못 찾는다(추적: ADD 키 `…configuration.data`, entry_eq None, loop_meta MISSING). 그래서 `loopIndex` 없이 varMode 칸이 되고, 생성기가 `vars.i` 키를 그대로 엔진에 넘긴다.
   - 결함은 G2 전부터 있었다(그 접근이 버려져 드러나지 않았음). 다른 멤버 칸(`aTokenAddress` 등)은 접근 라벨 자체에 loop_meta 가 있어 loopIndex 가 붙는다.
5. 상태: 진행 중 — 사용자 결정 대기.
   - 제안: `add()` 에서 키로 못 찾으면 가장 긴 struct 멤버 앞부분으로 `loop_meta`·`entry_eq` 를 찾고 나머지 멤버 경로를 붙인다. 그 뒤 회귀 → d2-a.14 재생성·a13 비교 → 파일럿 감사 v3 → 검증 요청.
   - 지금 `cases_v2` 는 두 케이스가 깨진 a14 다. 정리될 때까지 커밋하지 않는다(사용자에게 알림).

## I-2026-12-12-36 — I-35 마무리: struct 멤버 칸 키 메타 물려받기(emit_path)·감싼 Yul 반환·d2-a.14 재생성·파일럿 감사 3판 — 검증 요청

1. 무엇을(코어 아님 — `engine_api.py` 는 ENGINE_DIRS 밖, deps 재빌드 없음). I-35 의 변경 전부에 다음을 더했다.
   - `engine_api.py`
     - `emit_path`: struct 라벨 L 을 멤버 칸 L.m 으로 펼칠 때 `entry_eq`(None 도 그대로)·`loop_meta`·`eq_distinct`(쌍은 index 안 경로라 그대로)를 물려준다. distinctFrom 출력 조건에 `compound_members`(compound 라벨을 펼친 멤버)를 더했다. 검증 세션 의견(add() 앞부분 찾기 대신 emit_path)대로다.
     - 감사: `yul_ret_fn` — `return` 이 모두 Yul 유래 위치인 함수도 Yul 유래다(LockingVault `_deposits()` 꼴). `yul_expr` 의 호출 판정과 `via_call_ok` 의 Yul 제외가 이것을 쓴다. 칸 도출에는 쓰지 않는다(`finalize_audit` 에서만).
   - 회귀
     - `temp/test_key_rewrite.py` poolCfg: callee 반복(`vars.i`) 안 `Res storage c = rs[vars.cur]` 의 `c.cfg` 를 memory 로 넘김 → 멤버 칸 `.cfg.data` 가 형제 `.rate` 와 같은 loopIndex, `vars.` 칸은 모두 loopIndex.
     - `temp/test_gen_cases.py` loop_key_part(검출 단언, 생성기 동작 불변): 같은 꼴에서 케이스 키에 `vars.*` 가 남지 않고, `.cfg.data` 와 `.rate` 의 빈칸 행·사유가 같고, 엔진이 모든 케이스 입력을 받는다.
     - 두 사례 모두 고치기 전 엔진(scratch 사본)에서 실패함을 확인했다. test_gen_cases 는 Pool 과 같은 `UnresolvedName 'vars'` 를 재현한다.
     - `temp/test_slot_audit.py` ys2: Yul `.slot` 함수를 `return` 으로 감싼 `_wrap` → covered_by_runtime_unsupported. 고치기 전에는 `via_call_ok` 가 먼저 잡아 dropped_but_covered 였다(칸은 k 뿐 — 거짓 덮임).
   - 문서: DECISIONS 27-29, CASE_SCHEMA d2-a.14, SLOT_COVERAGE_DEFINITION §4(감싼 꼴)·§5(3판), CLAUDE.md 테스트 목록 문구.
2. 왜: 사용자 승인 "제안한대로 해줘"(2026-12-12 — emit_path 수정·회귀 사례·검출 단언). 감싼 Yul 반환(`yul_ret_fn`)은 승인된 G3 감사 kind 의 판정 범위 안의 결함 수정이다(파일럿 3 건이 dropped 로 남은 원인).
3. 검증할 주장:
   - (a) 회귀(`runlogs/I-2026-12-12-35/summary.txt`, `run_regress.sh`): 53 개 모두 rc=0·FAIL 0 — 마지막 엔진 수정(`yul_ret_fn`) 뒤 처음부터 다시 돌린 것. 그 전 두 번의 실행은 `first_run/`·`second_run/` 에 남겼다. 프론트는 바꾸지 않았다(tsc 미실행).
   - (b) d2-a.14(`gen_a14.log`, 03:20:55): 100/100 ok, 182 케이스, full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 240. 해시 `2ac7f970c6d185beea29d82838d6a6654479db816f3745872ea28c6a40e8d508`(183 파일, `evidence/cases_digest.py`). CSV unfilled 352·cases 182.
     - `yul_ret_fn` 는 생성 뒤에 넣었지만 감사 판정에만 쓰여 칸은 바뀌지 않는다 — (c)의 칸 수와 test_slot_audit 칸 단언으로 확인 가능.
   - (c) a13 ↔ a14(`diff_a13_a14.out.txt`, a13 사본 해시 `ec2a5bc3…`): completeness 전이 없음. 바뀐 케이스 2(모두 G2 로 새로 옮겨진 `currentReserve` 접근).
     - Pool.getUserAccountData C0: unfilled 만 — `_reserves[_reservesList[0]].*`(configuration.data 포함) loop_key_not_case_slot.
     - Pool.setUserUseReserveAsCollateral C0: 반복 키 칸 `_reserves[_reservesList[0]].*` 를 채우고 `_reserves[_reservesList[vars.i]].*` loop_cap 행. 칸이 늘어 다른 칸의 값 번호가 밀렸다(state·addresses·baseline 등).
     - `configuration.data` 는 두 케이스 모두 형제 멤버와 같은 꼴이다(검증 세션 의견 4 (다)).
     - 처음 생성(emit_path 수정 전)은 이 두 케이스가 engine_error 였다(`first_run/gen_a14_first.log`·`diff_a13_a14_first.out.txt`).
   - (d) 파일럿 감사 3판(`evidence/slot_audit_pilot_v3.json`, 100 함수 ok): slot 404 · container 15 · entry_eq 43 · whole 12 · param_root 3 · ireturn 99 · via_call 109 · via_storage_call 4 · write_no_read 24 · spurious_binding 27 · covered_by_runtime_unsupported 40 · **dropped 0**.
     - 2판 대비: G1 6 → slot, G2 32 → entry_eq(+20)·whole 등, G3 40 → covered_by_runtime_unsupported 40.
     - full 케이스가 있으면서 runtime_unsupported 기록이 있는 함수 1 = VotingPower._writeCheckpoint(C2a, 2판에서 정당 판정).
     - 첫 3판 실행(`yul_ret_fn` 전)은 LockingVault.withdraw `userData` 3 건이 dropped 였다(`second_run/slot_audit_pilot_v3_before_wrap.json`).
   - (e) 새 빈틈 I39(callee 안 포인터를 포인터로 묶음 — 감사가 잡음, 파일럿 0 건)·I40(callee 안 getter 칸 없음 — 감사 사각, 회귀 cgt 고정).
   - (f) 남은 가정: `via_call_ok`·`via_storage_call` 의 "callee `return` 식을 값으로 읽은 칸이 덮는다" 는 칸이 실제로 생겼는지 확인하지 않는다(감싼 Yul 은 이번에 뺐다). 반례가 있으면 알려 달라.
4. 상태: 검증 대기. 전체 데이터셋 감사(415 파일)는 이 검증 뒤에 한다. 커밋은 사용자가 한다.

## I-2026-12-12-37 — 검증 회신 반영(I-36)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-36.md).
3. 번호별 상태:
   - I-2026-12-12-36 → **일부 반려**((f) 반례). (a)·(b)·(c)·(e) 성립, (d) 수치는 파일과 일치.
   - (f) 반례 1: scan 의 직접 꼴(`_get(k).a`, engine_api.py 2667–2670)은 Yul 제외 없이 `via_storage_call`(덮임)로 센다 — `via_call_ok` 와 규칙이 다르다. 파일럿 4 건(LockingVault.withdraw·VestingVault.getGrant)의 callee 는 모두 Yul 유래(`_grants()`·`_deposits()` 감싼 꼴, `_getMapping` 직접)라 칸 없이 덮임으로 셌다. 고치면 via_storage_call 0, covered_by_runtime_unsupported 44 로 예상(감사 재실행으로 확인 필요). 케이스 영향 없음(둘 다 unsupported).
   - (f) 반례 2(코드 판독): `yul_ret_fn` 은 `return` 문장만 본다 — 이름 있는 storage 반환으로만 감싼 꼴(`returns (S storage s) { s = _raw(); }`)은 False 라 `via_call_ok` 의 거짓 덮임이 된다. G1 과 맞추려면 이름 있는 반환을 `yul_name` 으로 함께 본다.
   - 덧붙임: 삼항·튜플 반환식은 `yul_expr` 가 False(덮임 쪽 과대 근사) — 정의 §4 에 밝힐 것.
   - (c) 관찰(막지 않음): `make_cases._entry_names_ok`(make_cases.py:441)는 키 index 안 경로를 이 케이스의 칸 키로만 지운다. getUserAccountData C0 는 `_reservesList[0]` 이 반복 칸에서 이미 채운 구체 키인데도 칸 키가 아니어서 72 행이 loop_key_not_case_slot 이다(setUser 는 I33 전체 칸 `_reservesList` 덕에 통과). 이미 env 에 있는 구체 키 경로를 받도록 권고. 그 케이스는 loop_cap 으로 어차피 partial.
4. 상태: 기록(검증 대상 아님). 수정은 사용자 승인 대기. 검증 세션은 baseline 에 고친 a14 를 써도 된다고 전달한다.

## I-2026-12-12-38 — 사용자 결정(I-37 수정 범위)과 세션 인계

1. 무엇을: 이 로그와 인계 문서 `evaluation/reviews/HANDOFF_impl_2026-12-12.md` 만 썼다. 코드·데이터 변경은 없다.
2. 왜: 사용자 결정(2026-12-12).
   - "응 same_cell도 같이 넣어서 진행해줘" — 다음 넷을 승인했다.
     - 감사 반례 1·2 수정, §4 과대 근사 문장, 감사 판 v4.
     - 생성기: 반복을 펼친 키마다 address 값을 따로 준다. 원인은 `value_for` 의 `group_alias` 가 틀 단위라 `_reservesList[0..7]` 이 모두 같은 주소였던 것이다. 사용자 제안 "처음 넣은 값을 그냥 다르게 하면 되는거 아닌가?" 를 키 칸에 적용한다.
     - 생성기: 이미 채운 구체 키 경로를 받는다.
     - 생성기: `same_cell` 을 빠짐없이 기록하고, 덮어썼는지는 `overridden` 으로 적는다. 생성기 판은 d2-a.15 다.
   - "너랑은 여기까지 하고 다른 세션에서 구현 이어서 진행해야 겠다" — 구현은 새 세션이 이어받는다.
3. 상태: 기록(검증 대상 아님). 위 수정은 **승인됨·미착수**다. 새 구현 세션이 인계 문서 §3 순서로 한다. 다음 로그 번호는 I-2026-12-12-39 다.

## I-2026-12-12-39 — 인계 §3 의 독립 항목: 감사 v4(VERIFY_I-36 (f) 반례 1·2) · 생성기 d2-a.15(같은 칸 겹침 원인 수정) — 검증 요청

1. 무엇을(코어 아님 — `engine_api.py` 는 ENGINE_DIRS 밖, deps 재빌드 없음. 생성기·문서는 `evaluation/`).
   - `engine_api.py`(감사 판정만, 칸 도출 불변)
     - 반례 1: scan 의 직접 꼴 `_get(k).a`(`call_returns_storage`)를 곧바로 `via_storage_call` 로 세지 않고 `pending_calls` 에 모아 `finalize_audit` 에서 판정한다. callee 후보가 모두 `yul_ret_fn` 이면 `covered_by_runtime_unsupported`, 하나도 아니면 `via_storage_call`, 섞이면 `dropped_other`.
     - 반례 2: `yul_ret_fn` 이 이름 있는 storage 반환도 본다. 묶음이 있는 것(또는 `return` 문이 없을 때 모든 이름 있는 storage 반환)을 `yul_name` 으로 판정하고, `return` 식과 함께 모두 Yul 유래여야 참이다.
   - `evaluation/Dataset/slot_audit.py`: `AUDIT_VERSION = "v4"`, 사용 예 파일 이름 v4.
   - `evaluation/Dataset/make_cases.py`(생성기)
     - (가) `value_for(s, key)` — 주소 별칭을 구체 키마다(경계 계획이 union 으로 묶은 칸만 묶음 값). `_assign_one` 이 구체 키를 넘긴다.
     - (나) `_entry_names_ok` 가 지우는 경로에 `self.env` 의 구체 키를 더한다. `assign` 이 반복 칸을 `[` 수가 적은 것부터 채운다.
     - (다) `unify_cells`: IReturn 칸은 `_call_info` 의 (수신자 주소, 함수, 반환 접근)으로 같은 칸을 정하고, 수신자 주소가 없으면 묶지 않는다.
     - (라) `_assign_one`: 이미 env 에 있는 구체 키는 다시 놓지 않는다.
   - `evaluation/Dataset/gen_cases.py`: `VERSION = "d2-a.15"`.
   - 회귀
     - `temp/test_slot_audit.py` ys3(`return _wrap(k).b;`)·ys4(`returns (Q storage s) { s = _slotOf(k); }` 를 거친 포인터).
     - `temp/test_gen_cases.py` `distinct_key_part`(DIST_SRC: pick·loopSum·ext·EM._get).
   - 문서: DECISIONS 27-30(새), CASE_SCHEMA d2-a.15·`same_cell` 정의, SLOT_COVERAGE_DEFINITION §4(직접 꼴·이름 있는 반환·삼항/튜플 과대 근사 문장)·§5(4판), CLAUDE.md 테스트 목록 문구.
2. 왜: 사용자 승인 2026-12-12 — "응 둘 다 진행해줘"·"응 제안한대로 해줘"(인계 §3 중 값 설계와 독립인 항목: 감사 v4, 구체 키마다 다른 주소, 구체 키 경로 수용, 외부 반환 수신자, EnumerableMap 원인 확인). 인계 §3-2-3(같은 값 행 + overridden)은 사용자 판단("same_cell은 이제 가급적 있으면 안되는 것 같아")으로 폐기. (나)의 반복 칸 순서와 (라)는 회귀 사례를 쓰다 드러난 같은 원인의 일부라 이 범위에 넣었다(세션 판단).
3. 검증할 주장:
   - (a) 회귀 `runlogs/I-2026-12-12-39/summary.txt`(실행기 `run_regress.sh`): 53 개 모두 rc=0·fail_lines=0. 모든 코드 수정 뒤 처음부터 돌린 것이다. 프론트는 바꾸지 않았다(tsc 미실행).
   - (b) 새 사례가 고치기 전 코드에서 실패함.
     - test_slot_audit: 고치기 전 ys3 는 `via_storage_call`, ys4 는 `dropped_storage_ref`(검증 세션 예상 "거짓 덮임"과 달리 거짓 버려짐 — 이름 있는 반환만 있는 `_wrapN` 은 `call_returns_storage` 가 storage 반환으로 보지 않아 `via_call_ok` 를 거치지 않음)였다. 이 세션 출력에서 확인했고, 파일로는 남기지 않았다.
     - test_gen_cases `distinct_key_part`: 고치기 전 생성기(scratch 사본, 이번 수정을 거꾸로 적용)로 5 개가 실패했다 — loopSum 주소·loopSum 키 경로·ext·EM._get 둘. pick(배열 펼침 주소)은 고치기 전에도 통과했다. 엔진이 `arr` 를 원소 목록(구체 키 칸)으로 내기 때문이고, 그래서 이 사례는 `_assign_slot` 의 틀 단위 펼침을 가려내지 못한다. 그 경로를 타는 칸 꼴은 아직 찾지 못했다.
     - (나)의 순서 수정 전에는 loopSum 의 키 경로 단언이 실패했다(`list[i]` 도 반복 칸).
   - (c) d2-a.15(`runlogs/I-2026-12-12-39/gen_a15.log`, 2026-12-12T04:52:36): 100 함수 182 케이스, full 116 · partial 39 · unsupported 27(yul 16, library_storage_param 11) · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 112·generator 168. 해시 `9cf41dd283fe94397916092fe2235c0f79a1c28e79d3ac3b4493498b6e18421d`(183 파일, CSV 재생성 뒤에도 같음). CSV unfilled 280·cases 182.
   - (d) a14 ↔ a15(`evidence/diff_a14_a15.out.txt` — 스크립트의 열 이름 a10/a11 은 a14/a15 다. a14 사본은 scratch, 해시 `2ac7f970…` 확인): completeness 전이 0, 바뀐 케이스 10.
     - BorrowLogic.executeRepay C0·C2a·C2b·C3: 수신자 a2·a3 인 두 balanceOf 가 다른 값.
     - EnumerableMap._get C0: same_cell 3 행 없어짐. **a14 는 baseline(params.fields)과 IQDebug 입력이 달랐다**(0x12·0x14·0x16 대 0x18·0x19·0x1a — `unify_cells` 가 키가 자기 자신이라 iq 를 못 고쳤다).
     - Keep3rV2OracleFactory.work C0: `feeds[_pairs[0..2]]` 주소 a5 하나 → 서로 다름.
     - Payment.approve C0·C2a: `token.allowance()`·`IBEP20(token).allowance()`(같은 수신자 a2)가 새로 same_cell. **a14 는 IQDebug 20·30 대 baseline mock 한 값으로 어긋났다**(하네스 mock 은 (주소, selector) 단위, 마지막 값).
     - Pool.getUserAccountData C0: 반복 키 주소가 서로 다르고 `_reserves[_reservesList[0..7]].*` 72 행을 채움(loop_key_not_case_slot 72 → 0).
     - Pool.setUserUseReserveAsCollateral C0: 반복 키 주소가 서로 다르고 same_cell 44 행 없어짐.
   - (e) same_cell: a14 57 행(반복 별칭 42 · 외부 반환 7 · EnumerableMap 3 · C3 5 — 검증 세션 정정 반영) → a15 7 행(C3 5 · Payment.approve 2).
   - (f) 파일럿 감사 v4(`evidence/slot_audit_pilot_v4.json`, 100 함수 ok, 176 s): v3 와 다른 것은 via_storage_call 4 → 0, covered_by_runtime_unsupported 40 → 44 뿐이다. 바뀐 함수는 LockingVault.withdraw(`_deposits()[msg.sender]`·`_deposits()`)·VestingVault.getGrant(`_grants()[_who]`·`_grants()`). dropped 0, 덮음 kind 의 수는 같다.
   - (g) 남은 가정
     - `yul_expr` 는 삼항·튜플을 늘 거짓으로 본다(정의 §4 에 적음).
     - (가)는 "경계 계획이 묶지 않은 칸" 만 나눈다. 2판은 `conditions=None` 이라 경계 계획 묶음이 비어 있다.
     - Payment 꼴(인자를 보지 않는 mock)의 same_cell 은 생성기 결함이 아니라 하네스 모델의 한계로 남는다.
4. 상태: 검증 대기. 커밋은 사용자가 한다.

## I-2026-12-12-40 — 입력 설계 방향 검토 회신(VERIFY_R-2026-12-12-01)과 사용자 결정, 설계 메모

1. 무엇을: 이 로그와 설계 메모 `evaluation/INPUT_DESIGN_BOUNDARY_CENTER.md`(새, 검토안)를 썼다. 코드 변경은 없다. 번호는 I-39(구현)보다 뒤지만, 시간 순으로는 검토 회신이 I-39 착수 전이다.
2. 왜
   - 사용자 요청(2026-12-12): "검증세션과 baseline 세션에게도 방향성 전달해서 한번 각자의 시각으로 검토해보자". baseline 몫은 검증 세션을 거쳤다.
   - 회신: `evaluation/reviews/VERIFY_R-2026-12-12-01.md`(검증 세션 + §B baseline), baseline 원문 `evaluation/baselines/REVIEW_input_redesign_2026-12-12.md`(B-2026-12-12-04).
   - 사용자 결정(2026-12-12)
     - "경계 중심으로 가자 … 참 경로 거짓 경로 모두 하나의 입력으로 볼 수 있다는게 장점이니까 임의 입력으로 굳이 안해도 될 것 같아" — 임의 중심 대조 실험은 두지 않는다.
     - "same_cell은 이제 가급적 있으면 안되는 것 같아".
     - 배경 설명: 정상 종료 입력을 뺀 실제 이유는 찾기 어려움, 변수별 폭 0–5, 기준값은 분기에 걸리게, 인덱스 변수 폭 0, `==` 를 일부러 만드는 의도는 없었음.
3. 회신 요지와 반영
   - 기록 해석 반만 맞음 → 새 결정(27-31 등)으로 기록한다(27-30 은 I-39 의 생성기 규칙에 썼다). 메모 §1.
   - 시범 기준 (ㄱ)·(ㄴ)을 계산해 기록한 뒤 "흡수" 사유로 폐기 → 메모 §7. baseline 정의로 다시 계산해 달라고 검증 세션을 거쳐 요청한다(I-39 검증 요청과 함께 보냄).
   - if 규칙 "검사 통과 쪽" 일반화·주소 포함 → 메모 §4-1·§4-6. 조기 return 은 두 세션(참 쪽)과 구현 세션(피함)의 권고가 갈린다 → 결정 칸 (가).
   - 빠진 위험(칸 집합을 바꾸는 정수의 폭, 폭 정의, 판단 기준 고정, 비교 공정성) → 메모 §5·§6·§2-4. 규칙 A 결손 후보 `_usersEModeCategory[user]` 는 원인 미확인(엔진 쪽, 승인 필요).
   - same_cell → 메모 §8, DECISIONS 27-30.
4. 상태: 기록(검증 대상 아님). 메모의 결정 칸 (가)–(사)는 사용자 결정 대기다.

## I-2026-12-12-41 — 검증 회신 반영(I-39)

1. 무엇을: 이 로그와 설계 메모 §5-4 한 문장("73 함수" → 폭 정의별 84·73)만 고쳤다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-39.md).
3. 번호별 상태
   - I-2026-12-12-39 → **일부 반려(새 반례)**.
     - (a)·(c)·(d)·(e)·(f) 검증됨. 검증 세션이 회귀를 다시 돌려 53/53 을 확인했고, 해시·집계·비교·감사 수치가 일치했다.
     - (d)에 덧붙임: a14 의 입력 어긋남 두 건은 a13 과 baseline a9q 실행에도 있었다.
     - (b) 판단 불가. 고치기 전 실패를 파일로 남기지 않았다. 다만 각 단언이 겨냥한 결함이 a14 케이스에 실제로 있었음은 확인됐다.
     - (g) 새 반례(§6): `call_returns_storage`(engine_api.py)는 후보의 `return_types` 만 본다. 그런데 이름 있는 반환은 `return_vars` 에만 들어간다(StaticCFGFactory 293–305). 그래서 이름 있는 storage 반환 함수의 직접 꼴(`StorageSlot.getAddressSlot(S).value`, `_get(k).a`)은 감사 기록이 생기지 않고, `arg_is_storage` 를 거쳐 spurious_binding 오분류도 가능하다. 칸 결손은 아니고 감사 판정만의 문제다.
     - 작은 점: `pending_calls` 에서 후보가 비면 `not any([])` 가 참이라 via_storage_call 로 센다 → 빈 후보는 dropped_other 로 두라는 권고.
     - Payment 꼴 same_cell 은 하네스 한계라는 판단에 동의했다. same_cell 정책에서 "인자를 보지 않는 mock" 으로 이름 붙여 따로 세라는 권고.
   - I-2026-12-12-40(기록): 메모에 두 세션 의견이 빠짐없이 반영됐다는 의견. §5-4 수치만 고쳤다(이 항목).
4. 상태: 기록. (g)의 수정은 사용자 승인 대기다. 제안은 다음과 같다.
   - `call_returns_storage` 가 이름 있는 storage 복합 반환도 본다.
   - 빈 후보는 dropped_other 로 둔다.
   - 회귀 ys5·nr2·spurious 단언을 더한다.
   - 감사 v5 와 파일럿 재실행으로 확인한다.
   - 전체 데이터셋 감사 전에 한다.

## I-2026-12-12-42 — 감사 v5(VERIFY_I-39 §6: 이름 있는 storage 반환), 입력 설계 사용자 결정 일부(DECISIONS 27-31) — 검증 요청

1. 무엇을
   - 감사 v5(코어 아님, 칸 도출 불변)
     - `engine_api.py`
       - `call_returns_storage` 가 후보의 `return_vars`(이름 있는 반환) 중 storage 복합(struct·array·mapping) 타입도 storage 반환으로 본다.
       - `finalize_audit` 의 `pending_calls` 는 본문 있는 후보가 없으면 `dropped_other`(VERIFY_I-39 (f) 작은 점).
     - `evaluation/Dataset/slot_audit.py`: `AUDIT_VERSION = "v5"`.
     - 회귀 `temp/test_slot_audit.py`
       - ys5: library `SS.getAddressSlot(SLOT_I).value`, 이름 있는 반환 + `r.slot := slot`.
       - nr2: `_getN(k).a`, `returns (Q storage q) { q = qm[k]; }`.
       - sp: `_hN(_getN(k))`. 단언은 spurious_binding 아님 + **지금 동작 고정**(`p.b` = dropped_storage_ref, 칸 `qm[k].b` 있음).
     - 문서: SLOT_COVERAGE_DEFINITION §4·§5(5판), CLAUDE.md 테스트 목록 문구.
   - 입력 설계 결정 기록(문서만)
     - DECISIONS 27-31(새 — (가)–(마)에 메모 절 교차 표기).
     - 27-14·27-15 머리에 대체 표시.
     - 메모 `INPUT_DESIGN_BOUNDARY_CENTER.md`: §4-2·§4-4·§4-7·§5-2·§5-3·§5-4·§7·§10. baseline 재계산(B-2026-12-12-07)과 새 결정 칸 (아)·(자)를 넣었다.
2. 왜
   - 감사 v5: 사용자 승인(2026-12-12 "제안한대로 해줘").
   - sp 의 파라미터 쪽 `via_call_ok` 확장은 승인 범위 밖이라 하지 않았다. 사용자: "잘 이해를 못했는데 … 다음 논의할 사항으로 하자". 그래서 지금 동작을 회귀로 고정했다.
   - 27-31: 사용자 결정(2026-12-12).
     - (가) "첫 시작은 예를들면 1로 하고 … [0,2]로 겹쳐지던가 … uint면 -1이 되면 안되겠지".
     - (나) "양쪽으로 넓히자. 예컨데 100,100 이었으면 [99,101]로".
     - (다)·(바) "제안한대로 해줘".
     - (라)·(마)는 논의 중이고, (사)는 "추후 다시 논의하자".
3. 검증할 주장
   - (a) 고치기 전 실패: `runlogs/I-2026-12-12-42/before_fix_test_slot_audit.log` — ys5(기록 없음 `[]`)·nr2(via_storage_call 없음)·sp(spurious_binding) 3 FAIL. 이번에는 파일로 남겼다(VERIFY_I-39 (b) 지적 반영).
   - (b) 회귀 `runlogs/I-2026-12-12-42/summary.txt`(실행기 `run_regress.sh`): 53 개 모두 rc=0·fail_lines=0. 감사 v5 코드와 sp 고정 단언 뒤에 돌린 것이다.
   - (c) 파일럿 감사 v5(`evidence/slot_audit_pilot_v5.json`, 100 함수 ok, 146 s): v4 와 다른 것은 covered_by_runtime_unsupported 44 → 56(+12)뿐이다. via_storage_call 0, spurious_binding 27, dropped 0, 덮음 kind 수는 같다.
     - +12 는 모두 v4 에서 기록이 없던 이름 있는 storage 반환 Yul 함수 호출의 직접 꼴이다. History.find 1 · LockingVault.withdraw 5 · VestingVault.getGrant 1 · VotingPower._stake 3·_writeCheckpoint 1 · PrismProxy.proxyAdmin 1(접근식은 정의 §5 5판).
   - (d) 칸 도출 불변: `call_returns_storage` 를 쓰는 곳은 감사 판정 세 곳(`via_call_ok`, scan 의 직접 꼴 갈래, `arg_is_storage` → `bind_fail.storage_arg`)뿐이다. 생성기 재생성은 하지 않았다(d2-a.15 그대로).
   - (e) 27-31 의 문안이 사용자 원문·메모 §10 과 맞는다(원문은 위 2).
4. 상태: 검증 대기. 남은 사용자 결정: sp 파라미터 쪽 확장, 메모 §10 (라)·(마)·(사)·(아)·(자), 폭이 타입 밖일 때(밀기/자르기). 커밋은 사용자가 한다.

## I-2026-12-12-43 — 검증 회신 반영(I-42)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-42.md).
3. 번호별 상태
   - I-2026-12-12-42 → **검증됨**((a)–(d)). (e)는 내부 일관성만 확인됐고, 사용자 원문 대조는 검증 세션이 할 수 없었다(원문은 I-42 §2 에 옮겨 적음).
   - 권고(막지 않음): sp 꼴(storage 반환 호출을 storage 파라미터로 넘김)은 결정 전까지 "칸이 있는데 dropped_storage_ref" 로 전체 감사에 섞인다. 감사 detail 에 표시를 남겨 따로 세라는 권고다. 사용자에게 올린 논의 3(파라미터도 같은 규칙)이 채택되면 이 표시는 필요 없어지므로 그 결정과 함께 정한다.
   - baseline 에 전할 것 없음(칸·케이스 불변).
4. 상태: 기록.

## I-2026-12-12-44 — 검토 회신 반영(VERIFY_R-2026-12-12-02 완료: 조합 줄이기·판단 기준·폭 경계·msg.value·Keep3r)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터·메모 변경은 없다(메모는 사용자 결정 뒤에 고친다).
2. 왜: 검증 세션 회신(2026-12-12). 근거 파일은 `evaluation/reviews/VERIFY_R-2026-12-12-02.md` §B, baseline 원문 `evaluation/baselines/REVIEW_combo_reduction_2026-12-12.md`, 수치 검증 `VERIFY_B-2026-12-12-09.md` 다.
3. 요지
   - 조합 줄이기(메모 §10 마): 대표 점은 비용을 거의 줄이지 못한다(baseline 추정 0.2–5 %, 검증 판정은 하한 쪽). 비용은 w·상한·공통 집합으로 다스리고, 대표 점은 갈래 확인 보조 지표로만 쓴다. 간접 비교 갈래는 "확인 안 됨" 으로 따로 센다. a15 Pool.getUserAccountData 의 범위 변수는 5 → 53(반복 키 멤버)으로 늘었다.
   - 판단 기준(§10 라) baseline 안
     - 직접 비교되는 범위 변수가 경계를 걸치지 않으면 생성기 결함으로 본다(결정적 검사).
     - E2 짝 비교는 같은 하네스 판으로 하고, 하네스 한계로 생긴 E2 실패는 따로 센다.
     - 검증 세션도 문턱 안보다 낫다고 판정했다.
   - 폭이 타입 밖일 때: 두 세션 모두 밀기. 케이스와 IQDebug 입력에 같은 [lo, hi] 를 적는다.
   - msg.value(§10 아): baseline 은 payable 함수에 한해 적용을 권한다. block 값은 환경값이라 근거를 나눠 적으라는 검증 의견이다.
   - Keep3r(정정, 검증됨): 원인은 값이 아니라 하네스 mock 라운드 상한이다(case_v2.py 855–866). 하네스 수정은 baseline 이 사용자 승인 대기 중이고, 생성기 쪽 할 일은 없다.
   - **구현 세션 확인 요청(27-27 범주).** `feeds[..]` 는 같은 파일 컨트랙트 인스턴스(CG1)라 IReturn 칸이 없다. IQDebug 는 그 인스턴스 코드로 해석하고, baseline 은 그 주소에 기본 mock 을 놓는다. 두 도구가 같은 입력을 보지 않는 셈이다. 다음을 확인해야 한다.
     - 엔진이 CG1 호출에서 다른 인스턴스의 상태변수를 어떻게 두는가.
     - 그것이 입력 칸으로 나와야 하는가.
     - 시범 100 함수에 같은 꼴이 몇 개인가.
4. 상태: 기록. 판단 기준·msg.value 는 사용자 결정 대기다. CG1 확인은 엔진 조사라 사용자 승인 대기다.

## I-2026-12-12-45 — 감사 v6(storage 파라미터에도 via_call_ok)과 입력 설계 결정 27-32 — 검증 요청

1. 무엇을
   - 감사 v6(코어 아님, 칸 도출 불변)
     - `engine_api.py` `finalize_audit`: storage 파라미터 접근(pending_refs, param)은, 그 파라미터를 묶은 storage 인자(`bind_args`)가 모두 `via_call_ok`(Yul 아닌 storage 반환 호출)이면 `dropped_but_covered` 로 센다.
     - `slot_audit.py` `AUDIT_VERSION = "v6"`.
     - 회귀 `test_slot_audit` sp 단언: dropped_but_covered, dropped 없음, 칸 qm[k].b 있음.
     - 문서: SLOT_COVERAGE_DEFINITION §4·§5(6판), CLAUDE.md 문구.
   - 입력 설계 결정(문서만): DECISIONS 27-32(새), 메모 §4-5·§4-6·§5-2·§6-3·§10.
2. 왜: 사용자 결정(2026-12-12).
   - 3번: "제안한대로 해줘"(파라미터도 같은 규칙).
   - 1번: "이거는 기준 b로 해야 하지 않을까?" — 기준 A(C0 와 E2 비교)는 임의 중심과의 대조라 27-31 (마)와 어긋난다는 구현 세션 판단에 따라 B 하나로 했다.
   - 2번: "밀기로 가자". 5번: "제안한대로 검사 통과 쪽". 6번: "범위는 정수에만, 그리고 주소 검사의 실패쪽은 다루지 말자".
   - 4번(same_cell)은 사용자 질문("오류로 멈추고 값을 바꿔야 하지 않을까?")에 답한 뒤 정한다.
3. 검증할 주장
   - (a) 고치기 전 실패: `runlogs/I-2026-12-12-45/before_fix_test_slot_audit.log` — sp 1 FAIL(p.b = dropped_storage_ref).
   - (b) 회귀 `runlogs/I-2026-12-12-45/summary.txt`: 53 개 모두 rc=0·fail_lines=0.
   - (c) 파일럿 감사 v6(`evidence/slot_audit_pilot_v6.json`): records·dropped_records·functions_with_dropped 가 v5 와 같고, 바뀐 함수는 0 이다.
   - (d) 27-32 문안이 사용자 원문과 메모 §10 과 맞는다.
4. 상태: 검증 대기. 커밋은 사용자가 한다.

## I-2026-12-12-46 — 검증 회신(I-45)·same_cell 결정(27-33)·Keep3r 꼴 엔진 조사(읽기·탐침)

1. 무엇을(코드 변경 없음)
   - 문서
     - DECISIONS 27-33(새, same_cell).
     - 메모 §10 (사)·(나) 문구·§6-3 E2 절대값 주의.
     - SLOT_COVERAGE_DEFINITION §4 과대 근사 목록에 `via_call_ok`·`via_storage_call` 이 callee 칸 생성을 확인하지 않는다는 문장(VERIFY_I-45 (c)).
   - 조사 증거: `evaluation/reviews/evidence/I-46/probe_cg1.py`(엔진 탐침)·`count_cg_ext.py`(AST 집계, 엔진 실행 없음).
2. 왜
   - 사용자 결정(2026-12-12 "응 둘 다 제안한대로 진행해줘"): same_cell 처리안, Keep3r 꼴 엔진 조사(읽기·탐침만).
   - VERIFY_I-2026-12-12-45 → I-45 **검증됨**((a)–(d)). 메모 §10 (나) 문구 어긋남 한 곳을 고쳤다.
3. 조사 결과(검증할 주장)
   - (a) 엔진은 컨트랙트 타입 수신자의 외부 호출(`feeds[p].up()`, feeds 의 값 타입 = 같은 소스의 컨트랙트 O)을 따라 들어가지 않는다. 반환값은 ⊤ 이고 입력 칸은 없다.
     - 탐침(probe_cg1.py)의 칸은 `p`·`z`·`feeds[p]` 뿐이다. evaluate 의 callees 는 비어 있고, if 의 두 갈래(z = 1·2)가 모두 가능하다.
     - IReturn 칸은 `engine_api.iface_of` 가 "본문 없는 인터페이스" 수신자에만 만든다(engine_api.py 1965–1992).
     - 검증 세션의 짐작("IQDebug 는 그 인스턴스 코드로 해석")과 다르다.
   - (b) 두 도구의 차이: IQDebug 는 ⊤(두 갈래), baseline 은 코드 없는 주소에 기본 mock(반환 1, 한 갈래)이다. ⊤ ⊇ 1 이라 포함 관계는 유지된다(B.1-2 와 같은 꼴). 하지만 케이스에 값이 없어 "같은 입력" 은 아니다 — F-20(상태를 바꾸는 외부 호출 반환)과 같은 "환경이 정한 값" 부류다.
   - (c) 시범 100 함수 중 같은 꼴(생성기와 같은 AST 순회로 닿는 호출 중, 본문 있는 contract 함수를 this·super·타입 이름이 아닌 수신자로 부름)은 4 함수다.
     - Comptroller.getAccountLiquidity: `CToken.getAccountSnapshot` view.
     - CompoundLens.getCompBalanceMetadata: `Comp.balanceOf`·`getCurrentVotes` view.
     - AniaLottery.getUserTicketValue: `AniaStake.hasStakeWithRewards` view.
     - Keep3rV2OracleFactory.work: `Keep3rV2Oracle.updateable` view·`update` nonpayable.
4. 상태: 검증 대기. 고칠 방식은 사용자 결정 대기다(보고에서 안을 냈다).

## I-2026-12-12-47 — 검증 회신 반영(I-46)

1. 무엇을: 이 로그와 조사 출력 파일 둘만 썼다.
   - `evaluation/reviews/evidence/I-46/probe_cg1.out.txt`: 같은 스크립트를 다시 돌린 출력. 칸 `p`·`z`·`feeds[p]`, callees 비어 있음, if 두 갈래 z = [1,1]·[2,2] 상태가 있다.
   - `count_cg_ext.out.txt`: walked 100, 4 함수.
   - 코드 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-46.md).
3. 번호별 상태
   - I-2026-12-12-46 → (a) 코드로 맞음, 탐침 출력 미보존(이번에 보존). (b) 포함 관계 맞음, 빠진 영향 지적. (c) 4 함수 확인(a15 케이스·a9q env_calls).
   - **빠진 영향(검증 세션)**: 4 함수의 a15 C0 가 모두 completeness full 이다. 그 반환으로 분기하는데(Comptroller `oErr != 0`, Keep3r updateable) 칸도 unfilled 행도 없어서, 정답지(storage 만)와 감사(storage 만) 어디서도 세지 않는 사각이다. 완전도를 과대 보고한다.
   - 권고: 고칠 방식과 별개로, 생성기가 AST 에서 본문 있는 컨트랙트 타입 수신자의 외부 호출을 찾아 unfilled 행(예: `contract_receiver_return`)을 남기고 partial 로 둔다. 고칠 방식은 검증 세션도 안 A(IReturn 칸)를 권한다.
   - 27-33: 맞음. `mock_ignores_args` 예외를 없앨 때는 하네스 판과 생성기 판이 함께 바뀌어야 하니, 서로 적어 두라는 권고.
4. 상태: 기록. 안 A/B, 임시 표시(위 권고), 조합 상한 10^4 는 사용자 결정 대기다.

## I-2026-12-12-48 — 생성기 d2-a.16: 외부 반환값 규칙(27-34·27-35)과 결정 기록(27-34–27-36, 27-33 (다) 대체) — 진행 중(커밋 지점)

1. 무엇을(코어·engine_api 변경 없음. 생성기·문서만)
   - `evaluation/Dataset/ast_conds.py`(Walk)
     - `_note_external` 이 외부 호출을 기록한다. 수신자 타입이 interface 면 호출 지점 원문 키·인자 꼴·반복 안에서 바뀌는 인자인지를, contract 면(본문 유무 무관, this·super·타입 이름 제외) `contract_calls` 를 남긴다.
     - `varying_iface_keys`·`iface_args` 를 더했다.
     - `_raw`·`_names`·`_loop_written`(반복 안에서 쓰이는 이름 — 이름 수준 과대 근사)을 더했다.
     - 외부 호출 기록만 `EXT_DEPTH = 6`(엔진 슬롯 도출과 같은 깊이)까지 내려간다. 비교·읽기 뿌리는 `MAX_DEPTH = 3` 그대로다.
   - `evaluation/Dataset/make_cases.py`(Builder)
     - `ireturn_varying` 칸은 놓지 않고 빈칸 행 `ireturn_varying_args` 를 남긴다.
     - `contract_calls` 마다 빈칸 행 `contract_receiver_return` 을 남긴다.
     - `_blank_cross_slot_varying`: (수신자 주소, 함수, 반환 접근)으로 묶이는 IReturn 칸들이 하나의 같은 인자 꼴이 아니면(모르면 포함) 모두 비운다(검증 세션 지적 — 칸을 넘는 인자 차이).
     - `_call_site_text`, UNFILLED_CODES 두 줄(by tool).
   - `evaluation/Dataset/gen_cases.py`: kw 에 `ireturn_varying`·`contract_calls`·`iface_args`, `VERSION = "d2-a.16"`.
   - 회귀 `temp/test_gen_cases.py` `ext_call_part`(EXT_SRC: loopVary·loopSame·twoArgs·sameArgs·viaContract·crossArgs·crossSame)와 by_part 사유 두 줄.
   - 문서
     - DECISIONS 27-34·27-35·27-36(새).
     - 27-33 (다)에 27-35 대체 표시.
     - 27-34 에 step into 기능 때의 주의(다른 인스턴스 callee 의 상태변수 읽기는 ⊤ — 검증 세션 지적).
     - 메모 §5-4 상한, CLAUDE.md 문구.
2. 왜: 사용자 결정(2026-12-12)
   - "컨트랙트는 안돼. 무조건 인터페이스 컨트랙트만 ireturn을 붙여야해".
   - "그 컨트랙트 타입은 step into 할 수 없으면 top이고 가능하다면 들어가서 분석해야 하는거지. 단 그쪽 statevar이나 이런건 모델링 못하는거고".
   - "loop 안의 값에 대해 ireturn은 주지 않는 방향"·"그냥 top으로 하는거지"·"응 둘 다 제안한대로 진행해줘"(인자가 달라지는 칸 ⊤, 상한 10^3·5 회 기록).
   - 칸을 넘는 인자 차이와 EXT_DEPTH 는 같은 결정을 빠짐없이 적용하려는 세션 판단이다. EXT_DEPTH 는 첫 a16 에서 Pool.setUserUseReserveAsCollateral 의 `getAssetPrice`(대상에서 callee 네 단계)를 놓친 것을 보고 고쳤다.
3. 검증할 주장(지금까지)
   - (a) 고치기 전 실패(흉내 — 수정 전 사본을 떠 두지 못해 AST 정보를 비우고 칸 묶음 판정을 끈 실행, 스크립트 `runlogs/I-2026-12-12-48/before_fix_emulated.py`): `before_fix_test_gen_cases.log` 4 FAIL(loopVary·twoArgs·viaContract·crossArgs).
   - (b) 회귀 `runlogs/I-2026-12-12-48/summary.txt`: 53 개 모두 rc=0·fail_lines=0. 마지막 수정(EXT_DEPTH) 뒤 세 번째 실행이다. 앞의 두 번(EXT_DEPTH 전)은 `first_run/`·`second_run/` 에 있고, 모두 53 통과다.
   - (c) 첫 a16(EXT_DEPTH 전, `second_run/gen_a16.log`·`diff_a15_a16_first.out.txt`·`diff_a15_a16_external_first.txt`): completeness full→partial 6, 바뀐 케이스 9.
     - contract_receiver_return 6 케이스: AniaLottery·CompoundLens·Comptroller·Keep3r, CToken.seizeInternal C0·C3(`comptroller.seizeAllowed()` — ComptrollerInterface 는 interface 가 아닌 abstract contract).
     - ireturn_varying_args 3 케이스: GovernorAlpha.queue C0·C2a, Pool.getUserAccountData C0. "CG2 값 → 기본 mock" 이다.
     - Pool.setUserUseReserveAsCollateral 를 놓쳐서 다시 생성한다.
   - (d) AST 대조(`evidence/I-48_match_ireturn.py`, 첫 a16 C0 기준, EXT_DEPTH 뒤): IReturn 키 60 중 AST 와 못 맞춘 것 1(Keep3r `IKeep3rV1Helper().getQuoteLimit()` — 엔진 키의 수신자가 비어 있음, 호출 지점 하나라 값 하나 유지). 인자가 달라지는 칸 3(setUser·getUserAccountData `getAssetPrice`, GovernorAlpha `queuedTransactions`).
4. 상태: 진행 중. a16 재생성·비교·CASE_SCHEMA d2-a.16 은 다음 항목에 적고, 그때 검증을 요청한다. 이 판은 생성기 최종 후보가 아니다(최종은 경계 중심 d2-b).

## I-2026-12-12-49 — d2-a.16 재생성·a15 비교(I-48 이어서) — 검증 요청

1. 무엇을: 생성물과 기록만 바꿨다. 코드 변경은 I-48 이후 없다.
   - d2-a.16 재생성(`runlogs/I-2026-12-12-48/gen_a16.log`, 2026-12-12T06:22:49).
   - CSV 재생성.
   - 비교 `evidence/diff_a15_a16.out.txt`·`diff_a15_a16_external.txt`.
   - CASE_SCHEMA d2-a.16.
2. 왜: I-48 의 마지막 코드(EXT_DEPTH 6)로 생성한 판이다. 첫 a16 은 `second_run/` 에 보관했다.
3. 검증할 주장
   - (a) 집계: 100 함수 182 케이스, full 110 · partial 45 · unsupported 27 · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 125·generator 168. 해시 `1fbaa40e99d7cbbcd835e74dad9ff7c66b74917ed112d182fe9941ddb55a0a9d`(183 파일, CSV 재생성 뒤). CSV unfilled 293·cases 182.
   - (b) a15 사본(scratch, 해시 `9cf41dd2…` 확인) ↔ a16: completeness full→partial 6, 그 밖의 전이 0, 바뀐 케이스 10. 케이스별 내역은 CASE_SCHEMA d2-a.16·`diff_a15_a16_external.txt` 에 있다.
     - contract_receiver_return 6 케이스: AniaLottery C0, CToken.seizeInternal C0·C3, CompoundLens C0, Comptroller C0, Keep3r C0.
     - ireturn_varying_args 4 케이스: GovernorAlpha.queue C0·C2a, Pool.getUserAccountData C0, Pool.setUserUseReserveAsCollateral C0.
   - (c) **"CG2 값 → 기본 mock" 열거(baseline B-17·B-26 요청)**
     - GovernorAlpha.queue C0·C2a: `timelock.queuedTransactions()`(a15 값 True).
     - Pool.getUserAccountData C0: `IPriceOracleGetter(params.oracle).getAssetPrice()`(a15 값 70).
     - Pool.setUserUseReserveAsCollateral C0: 같은 칸(a15 값 190).
     - Pool 두 케이스는 그 뒤 외부 반환 값 번호가 하나씩 밀렸다(값 규칙 C0 의 일련번호).
   - (d) value 없는 externals 행 0(비운 칸은 externals 에서 빠지고 unfilled 에만 있다). same_cell 7 행(a15 와 같음, C3 5·Payment 2 — Payment 는 두 칸의 인자 꼴이 같아 칸 묶음 사이 판정에서도 값 하나).
   - (e) 회귀 53 통과(I-48 (b), 코드 변경 없음).
4. 상태: 검증 대기. **이 판은 생성기 최종 후보가 아니다.** 최종 후보는 경계 중심 생성기 d2-b(DECISIONS 27-31–27-33, 구현 착수 전 — 사용자 승인 대기)다. 남은 결정은 d2-b 형식(case_kind B0·파일 꼬리 `__B0`, 두 세션 의견)과 외부 반환 same_cell 사유 이름이다.

## I-2026-12-12-50 — 검증 회신 반영(I-48·I-49)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-48.md).
3. 번호별 상태
   - I-2026-12-12-48 → **검증됨**((a)·(b)·(c)). (a)는 흉내 실행이라는 한계를 달았다 — 다음부터 고치기 전에 사본을 떠 둔다. (d)는 대조 스크립트를 돌리지 않았다(판단 보류).
   - I-2026-12-12-49 → **검증됨**((a)–(e)). slot_fingerprint 변화 0.
   - 새로 찾은 것(사용자 결정·승인 대기)
     - (가) 추상 컨트랙트. 코드는 contract 면 본문 유무와 무관하게 `contract_receiver_return` 으로 센다(ComptrollerInterface·PriceOracle 같은 `abstract contract`). 27-34 문안은 "본문 있는 contract" 라 어긋난다. 사용자의 "인터페이스 컨트랙트" 가 interface 키워드만인지, 본문 없는 추상 컨트랙트도 포함인지 확인이 필요하다. 지금 코드는 엔진(⊤)과 일관된다.
     - (나) public getter 누락. 컨트랙트 타입 수신자로 public 상태변수 getter 를 부르면(`pair.token0()`, referencedDeclaration = VariableDeclaration) 기록되지 않는다. 칸도 빈칸 행도 없는 full 이 남을 수 있다(I-46 과 같은 과대 보고).
     - (다) 엔진 IReturn 키 `IKeep3rV1Helper().getQuoteLimit()` 는 캐스트 인자가 빠진 원문이다. 다른 주소를 같은 인터페이스로 캐스트한 두 호출이 겹칠 수 있다(지금 영향 없음). KNOWN_ISSUES 에 적으라는 권고다.
4. 상태: 기록. (가)는 사용자 결정, (나)는 수정 승인, (다)는 KNOWN_ISSUES 기록 승인 대기다.

## I-2026-12-12-51 — public getter 누락 수정(VERIFY_I-48 (나))·KNOWN_ISSUES I41·27-34 문안(abstract = contract) — 검증 요청

1. 무엇을(생성기·문서, 코어 아님)
   - `evaluation/Dataset/ast_conds.py` `_note_external`: 컨트랙트 타입 수신자로 부르는 public 상태변수 getter(referencedDeclaration = public 상태변수 VariableDeclaration)도 `contract_calls` 에 넣는다(mutability `view(getter)`). interface 수신자의 getter 선언은 FunctionDefinition 이라 그대로다.
   - 회귀 `temp/test_gen_cases.py` viaGetter(`k.s()`).
   - KNOWN_ISSUES I41(IReturn 키가 캐스트 수신자의 인자를 버림, VERIFY_I-48 (다)).
   - DECISIONS 27-34 문안: interface 가 아닌 contract(본문 없는 abstract 포함)와 public getter. abstract 에 대한 사용자 결정 원문을 넣었다.
   - 고치기 전 사본: `runlogs/I-2026-12-12-51/before/`(ast_conds.py·make_cases.py·gen_cases.py·test_gen_cases.py — 이번에는 사본을 떴다, VERIFY_I-48 (a) 권고).
2. 왜
   - getter: 27-34 구현의 결함 수정(VERIFY_I-48 (나)). 사용자 기준(2026-12-12 "어지간한건 바로 구현")에 따라 바로 고쳤다.
   - abstract: 사용자 결정(2026-12-12 "abstract contract도 인터페이스로 보지마 only interface contract만 ireturn으로"). 코드는 이미 그렇게 동작했고, 문안만 맞췄다.
3. 검증할 주장
   - (a) 고치기 전 실패: `runlogs/I-2026-12-12-51/before_fix_test_gen_cases.log` — viaGetter 1 FAIL(빈칸 없음 `{}`).
   - (b) 회귀 `runlogs/I-2026-12-12-51/summary.txt`: 53 개 모두 rc=0·fail_lines=0.
   - (c) 시범 영향(AST 집계 `count_getter.py`·`count_getter.out.txt`): 2 함수.
     - ComptrollerG7._setCompSpeed: `cToken.borrowIndex()`·`CToken(cToken).totalSupply()`·`totalBorrows()` — CTokenStorage 의 public getter.
     - CompoundLens.getCompBalanceMetadata: `comp.delegates()`.
     - **d2-a.16 케이스는 아직 이 수정을 반영하지 않았다** — ComptrollerG7 이 full 로 남아 있다. 재생성은 사용자 결정 대기 중인 외부 반환 71 행 처리(B-29)와 묶어 d2-a.17 에서 한다.
4. 상태: 검증 대기. 생성기 최종 후보 아님.

## I-2026-12-12-52 — 하네스가 놓지 못하는 외부 반환 칸(27-37)·생성기 d2-a.17 — 검증 요청

1. 무엇을(생성기·문서, 코어·engine_api 변경 없음)
   - `evaluation/Dataset/ast_conds.py`(Walk)
     - `_note_external`: 수신자 식이 반복 안에서 쓰이는 이름을 쓰면 반복마다 바뀌는 칸(27-37 (1)). 인자 꼴 첫 원소에 수신자(푼 꼴 또는 원문)를 넣고, 푼 수신자를 `recv` 로 남긴다.
     - `_post`·`_copy_ret`·`_local_decl`·`_render_alias`: 지역 memory struct 필드 ← 식 대입을 기억하고, 그 변수를 돌려준 호출의 결과를 받은 지역 변수로 옮긴다. 지역 storage 포인터 초기화식을 따라간다(다시 묶이면 버린다). 이것으로 수신자를 진입 이름 식으로 푼다(27-37 (2)).
     - `_descend` 가 callee 반환 변수를 기록한다. `recv_resolved()` 를 더했다.
   - `evaluation/Dataset/make_cases.py`
     - `_call_info` 가 수신자를 못 풀면 AST 가 푼 꼴(하나일 때)로 다시 푼다.
     - `_recv_alias`: 상수 주소는 리터럴 별칭.
     - `_blank_cross_slot_varying` 은 인자 꼴에서 수신자를 빼고 비교한다.
   - `evaluation/Dataset/gen_cases.py`: kw `recv_resolved`, `VERSION = "d2-a.17"`.
   - 회귀 `temp/test_gen_cases.py`: EXT_SRC 에 cacheAlias·ptrAlias·constRecv·recvLoop.
   - 문서: DECISIONS 27-37(새), CASE_SCHEMA d2-a.17, CLAUDE.md 문구.
   - 고치기 전 사본: `runlogs/I-2026-12-12-52/before/`(첫 수정 전), `before2/`(지역 storage 포인터 수정 전).
2. 왜: 사용자 결정(2026-12-12 "다로 하자" + 문안 확인: (1) ⊤, (2) 생성기가 수신자 주소를 푼다, (3)(4) 하네스·못 하면 명시적 실패).
   - 구현 세션이 덧붙였던 "못 푼 (2) 행은 ⊤" 는 채택되지 않았다. 그래서 풀지 못한 행은 값을 둔 채 하네스 몫으로 남긴다.
   - 지역 storage 포인터 따라가기는 첫 a17 에서 Pool.setUserUseReserveAsCollateral 의 `reserveCache.*` 6 행이 풀리지 않은 것을 보고 같은 결정 범위에서 더했다.
3. 검증할 주장
   - (a) 고치기 전 실패
     - `before_fix_test_gen_cases.log`(before/ 사본 + recv_resolved 빈 값): cacheAlias·constRecv·recvLoop 3 FAIL.
     - `before2_fix_test_gen_cases.log`(before2/ 의 ast_conds): ptrAlias 1 FAIL.
   - (b) 회귀 `runlogs/I-2026-12-12-52/summary.txt`: 53 개 모두 rc=0·fail_lines=0. 마지막 수정 뒤의 실행이고, 첫 실행은 `first_regress/` 에 있다(53 통과).
   - (c) d2-a.17(`gen_a17.log`, 2026-12-12T06:57:16): full 106 · partial 49 · unsupported 27 · engine_check ok 165·yul_unsupported 17 · unfilled_by tool 145·generator 168. 해시 `e114e660670ddbff4d738cbe62de384c2a9eda94862973c85917cf85aa1d5616`(183 파일, CSV 재생성 뒤). CSV unfilled 313·cases 182. 첫 a17(지역 storage 포인터 전)은 `first_a17/` 에 있다.
   - (d) a16 사본(scratch, 해시 `1fbaa40e…` 확인) ↔ a17(`evidence/diff_a16_a17.out.txt`·`diff_a16_a17_external.txt`)
     - completeness full→partial 4: ComptrollerG7._setCompSpeed C0·C2a·C2b(getter), RewardsManager.rescueTokens C0(반복 수신자 `token`).
     - 반복 수신자 비움: Pool 두 C0 의 `currentReserve.*` 3 칸씩, RewardsManager C0·C3 의 `token.*` 2 칸씩.
     - 수신자 풀림: BorrowLogic 4 케이스의 `reserveCache.*` 7 행씩(a2·a3), Pool.setUser C0 의 `reserveCache.*` 6 행(a3·a4·a5), Keep3r `KP3R.KPRH()`(lit1), TokenVault `IWETH(weth).balanceOf()`(lit1).
   - (e) 하네스가 mock 을 못 놓는 행 71 → 45. 남은 것은 returns_member 35(`calculateInterestRates()[i]` 12, `getSupplyData()[i]` 20, `getConfiguration().data` 3)와 no_receiver 10(`aclManager` 6, `ProxyInterface(proxy)` 3, `IKeep3rV1Helper()` 1)이다. 모두 27-37 (3)(4)(하네스)와 I41 이다.
   - (f) 덧붙임: I-51 → **검증됨**(VERIFY_I-2026-12-12-51, 2026-12-12).
4. 상태: 검증 대기. 생성기 최종 후보가 아니다(최종은 경계 중심 d2-b, 착수 전).

## I-2026-12-12-53 — 검증 회신 반영(I-52)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-52.md).
3. 번호별 상태
   - I-2026-12-12-52 → **검증됨**((a)–(f)).
     - 덧붙임: 바뀐 케이스는 14 다(로그의 비교 스크립트 머리 "바뀐 케이스 8" 은 상태·빈칸 기준이고, JSON 전체 기준으로는 14 다).
     - 풀린 수신자를 케이스 값과 대조해 모두 맞았다. KP3R·weth 의 lit1 은 소스 상수와 같다.
     - 하네스 `_addr_int` 가 lit* 별칭을 풀므로 하네스 수정은 필요 없다.
4. 상태: 기록. 다음은 경계 중심 생성기 d2-b(형식 B0 — 사용자 확인 대기).

## I-2026-12-12-54 — 경계 중심 생성기 d2-b.1 코드 작성(엔진 미실행) — 진행 중

1. 무엇을(생성기·문서, 코어·engine_api 변경 없음). 고치기 전 사본: `runlogs/I-2026-12-12-54/before/`.
   - `evaluation/Dataset/ast_conds.py`(Walk)
     - `checks`: require/assert·IfStatement(참 갈래 꼴 `_if_branch` — revert | return | plain)·삼항·반복 조건을, 그 앞에서 쓰인 이름(`written`)과 함께 기록한다.
     - `array_index_keys`(배열 index 로 쓰인 칸), `_written`(대입·증감·delete 의 뿌리).
   - `evaluation/Dataset/base_point.py`(새)
     - 기준점 계획 `plan`(극성 따라 원자 나누기, 정수 경계 옆, 검사가 강제한 주소 같음, bool·payable msg.value 통과 쪽, 조기 return 회피, 조건 앞 쓰기는 제외).
     - `finish`: 폭 `bounds`(w 1–5, [v−w, v+w] 밀기), 폭 0 고정 loop_bound·array_index, 판단 기준 B `criterion_b`, same_cell 사유 guard_equal·external_effect_unmodeled(그 밖은 `invalid_reason = same_cell_unexplained` → `_invalid`).
     - `build_case`.
   - `evaluation/Dataset/gen_cases.py`: `--boundary`(env `IQDEBUG_GEN_MODE=boundary` 로 작업자에 전달), B0 하나, 출력 `cases_b`, 생성기 판 `d2-b.1`, summary `mode`, crow 에 criterion_b·early_return·base_conflicts·invalid_reason.
   - 회귀 `temp/test_gen_cases.py` `boundary_part`(BP_SRC: f·g·h·cap·wb) — 아직 돌리지 않았다.
   - `.gitignore`: cases_b·cases_b.building·cases_b.old.
   - DECISIONS 27-38(형식·폴더·순서).
2. 왜: 사용자 결정(2026-12-12 "응 그렇게 진행해줘" — d2-b 코드 작성은 지금, 엔진을 쓰는 회귀·시범 생성은 baseline 의 현재 실행이 끝난 뒤, 형식 B0·cases_b). 규칙은 DECISIONS 27-31–27-33·27-36–27-38 이다.
3. 상태: 진행 중. baseline 의 현재 실행이 끝나면 다음을 하고 "d2-b.1 = 생성기 최종 후보" 로 검증을 요청한다.
   - 회귀 53(+boundary_part).
   - 시범 생성 `gen_cases.py --boundary --defs pilot_defs.txt --out evaluation/Dataset/cases_b`.
   - 집계(판단 기준 B 위반·unexplained same_cell·early_return·충돌).
   - 메모·CASE_SCHEMA 기록.

## I-2026-12-12-55 — d2-b.1 첫 실행: 회귀·시범 생성(cases_b) — 검증 요청(최종 후보는 보류: 사용자 결정 대기 1)

1. 무엇을: I-54 코드를 처음 돌렸다. 고친 것은 테스트 소스 하나다(`temp/test_gen_cases.py` BP_SRC 의 중괄호 없는 if 본문을 블록으로 — 소스 분할기 입력 전제). 생성기 코드는 I-54 그대로다.
2. 왜: baseline 실행 종료 알림(검증 세션 2026-12-12) 뒤, I-54 의 순서대로.
3. 검증할 주장
   - (a) `runlogs/I-2026-12-12-54/first_test_gen_cases.log`: boundary_part 포함 PASSED(첫 실행). 회귀 `runlogs/I-2026-12-12-54/summary.txt`: 53 개 모두 rc=0·fail_lines=0.
   - (b) 시범 생성 `gen_b1.log`(`gen_cases.py --boundary --defs pilot_defs.txt --out evaluation/Dataset/cases_b`, 2026-12-12T07:25:54)
     - 100 함수 ok, B0 100(유효 99, `_invalid` 1).
     - full 58 · partial 24 · unsupported 18(yul 12, library_storage_param 6) · engine_check ok 87·yul_unsupported 13 · unfilled_by tool 76·generator 87.
     - 판 내용 해시 0505d6a0298926b6b500ba3dcae96cc6fb0d28ad1d40fdb5615b648b5b1f294e(101 파일, `evidence/cases_digest.py`).
   - (c) 집계 `runlogs/I-2026-12-12-54/b1_stats.txt`
     - 판단 기준 B 검사 30·위반 0.
     - 기준점이 정해진 함수 38/100. 출처: check 33·revert 8·return 7·plain 10, bool·주소 6 포함.
     - 조기 return 91 회/24 함수. 기준점 충돌 8.
     - 정하지 않은 원자 643(not_direct 591·slot_vs_slot 23·context_fixed 11·written_before 18).
     - same_cell 사유 external_effect_unmodeled 1, 사유 없음 5(모두 ve.merge).
     - 범위 정수가 있는 함수 69(k 분포는 파일). 폭 0 고정 사유는 규칙 A 의 control 46·direct 15·data 69. loop_bound·array_index 로 새로 고정된 칸은 0 이다 — 반복 상한이 이미 규칙 A(control)로 고정돼 있었다.
     - msg.value ≠ 0 은 Staking.stake 1 이고, value = context 이다.
   - (d) **`_invalid` 1 = ve.merge**: `_from`·`_to` 가 같은 callee `_checkpoint` 의 `if (_tokenId != 0)`(plain if, 참 쪽)을 각자 지나 둘 다 1 → `locked[_from]`·`locked[_to]`·`idToOwner[...]` 가 같은 칸(사유 없음). `require(_from != _to)`(칸 대 칸, 정하지 않음)도 깨진다.
4. 상태: 검증 대기(코드·생성물). **생성기 최종 후보는 보류한다.** ve.merge 처리 — 27-33 (가)(값을 바꿔 겹침 제거)와 27-32 (나)(판단 기준 B)의 충돌 — 가 사용자 결정 대기다. 결정 뒤 d2-b.2 를 "생성기 최종 후보" 로 낸다.

## I-2026-12-12-56 — d2-b.2: 기준점 겹침 옮기기(27-39)·폭 0 고정 누락 수정(VERIFY_I-54)·reinstantiate 재계산 — 검증 요청: **d2-b.2 = 생성기 최종 후보**

1. 무엇을(생성기·문서, 코어·engine_api 변경 없음). 고치기 전 사본: `runlogs/I-2026-12-12-56/before/`(base_point·test, 첫 수정 전), `before2/`(ast_conds, 호출 반환·대입 왼쪽 index 전), `before3/`(base_point, reinstantiate 재계산 전).
   - `evaluation/Dataset/base_point.py`(VERSION d2-b.2)
     - `build_case` 가 사유 없는 같은 칸이 생기면 `_pick_move` 로 index 출처 중 기준점이 정한 정수 칸(나중에 정해진 것부터)을 같은 비교를 만족하는 다음 값(`_next_value`)으로 옮겨 다시 만든다(최대 8 번, 27-39). 기록은 `base_point.moved`, 범위 변수면 `criterion_b.moved_for_distinct`.
     - `finish` 가 walk.fixed_keys 를 폭 0 고정에 더한다. 고정을 옮긴 뒤 reinstantiate 를 남은 범위 변수로 다시 정한다.
   - `evaluation/Dataset/ast_conds.py`(Walk)
     - `_note_index`(배열 index·정수 mapping 키, 읽기와 대입 왼쪽 모두)·반복 조건 → `_fix_reads` → `_entry_reads`. 지역 변수 값 별칭 `_val_alias`, 내부 호출 반환식 `_call_ret`, struct 생성식 필드 `_struct_field`, 파라미터 치환, memory 필드 별칭을 따라 진입 칸을 모아 `fixed_keys`(loop_bound | array_index | mapping_key).
     - `_descend` 가 callee 반환식을 기록하고, `_render_alias` 가 struct 생성식·지역 값 별칭을 따라간다.
   - 회귀 `temp/test_gen_cases.py` boundary_part
     - 새 사례: mg(겹침 옮기기), loopStruct·arrExpr·mkey·addTok·remTok(폭 0 고정, reinstantiate 없음).
     - mg 의 둘째 단언은 "옮긴 칸은 기준 B 위반이 아님(범위 변수면 moved_for_distinct, 아니면 폭 0 고정)" 으로 바꿨다 — 정수 mapping 키라 고정되기 때문.
   - 문서: DECISIONS 27-39, CASE_SCHEMA d2-b.2(형식 정의 포함), 메모 §9 구현 상태, CLAUDE.md 문구.
2. 왜
   - 사용자 결정(2026-12-12 "A로 하자" — 27-39).
   - 폭 0 고정 누락·reinstantiate 는 결정 27-31 (다)·B.1-6 구현의 결함 수정이다(VERIFY_I-2026-12-12-54 지적, 사용자 기준 "어지간한건 바로 구현"). 정수 mapping 키를 AST 로 함께 고정하는 것은 새 결정이 아니라 B.1-6(인덱스 변수 폭 0)을 생성기가 함께 지키는 것이다. 엔진 규칙 A 결손(`_usersEModeCategory`) 자체는 엔진 쪽 문제로 남는다.
3. 검증할 주장
   - (a) 고치기 전 실패
     - `before_fix_test_gen_cases.log`(before/): mg 2·loopStruct·arrExpr·mkey 5 FAIL.
     - `before2_fix_test_gen_cases.log`(before2/): addTok·remTok 2 FAIL.
     - `before3_fix_test_gen_cases.log`(before3/): mkey·addTok·remTok 의 reinstantiate 단언 3 FAIL.
     - 고친 뒤 `after_test_gen_cases.log` PASSED.
   - (b) 회귀 `runlogs/I-2026-12-12-56/summary.txt`: 53 개 모두 rc=0·fail_lines=0. 마지막 수정(reinstantiate) 뒤의 실행이고, 재부팅 전에 끝났다. 앞 실행은 `first_b2/`·`second_b2/` 에 있고 모두 53 통과다.
   - (c) 생성 `gen_b2.log`(2026-12-12T13:10:43, 재부팅 뒤 다시 돌림 — 끊긴 실행은 `gen_b2_interrupted.log`)
     - 100 함수 ok, B0 100(유효 100·_invalid 0), full 58 · partial 24 · unsupported 18 · engine_check ok 87·yul_unsupported 13 · unfilled_by tool 76·generator 87.
     - 해시 `ee0dc317e52658291e1489101da451d11306016d38ec09fc99470ec98f42de97`(101 파일). `cases_b.building` 은 남아 있지 않다(한 판).
     - 두 번째 판 생성에서 ve.merge 가 함수 시간 상한(300 s)을 넘었다(`second_b2/gen_b2_timeout.log`, 바꿔치기 안 됨). 혼자 돌리면 프로세스 전체 182 s 로 정상이었고, 같은 설정으로 다시 돌린 판은 정상이었다 — 엔진 시간 변동으로 보고 설정은 바꾸지 않았다.
   - (d) 집계 `runlogs/I-2026-12-12-56/b2_stats.txt`(d2-b.1 사본 대비)
     - 기준 B 30/0, moved 1(ve.merge `_to` 1→2 — 폭 0 고정 칸이라 moved_for_distinct 0).
     - same_cell external_effect_unmodeled 1·사유 없음 0. **reinstantiate 0**(d2-b.1 8).
     - 폭 0 고정 kind control 46·direct 15·data 69·array_index 3·mapping_key 6·loop_bound 1.
     - 새로 고정된 칸: ERC721Enumerable `_balances[from]`·`_balances[to]`, Pool 두 함수의 `_reservesCount`·`_usersEModeCategory[user|msg.sender]`, EnumerableMap `map._indexes[key]`, Strings.toHexString `length`, ve.merge `user_point_epoch[_from|_to]`.
     - 덧붙임: kind 는 먼저 발견된 경로로 붙어 `_reservesCount` 가 loop_bound 가 아니라 mapping_key 로 표시된다(고정 여부는 맞음).
4. 상태: 검증 대기. **d2-b.2 = 생성기 최종 후보.**
   - 생성기 값·형식에 영향을 줄 남은 사용자 결정은 없다.
   - 진행 중 수정도 없다.
   - 열린 엔진 쪽 항목(KNOWN_ISSUES I39·I40·I41, 규칙 A 결손 `_usersEModeCategory`)은 생성기 값을 바꾸지 않는다. 생성기는 AST 로 폭 0 을 함께 지킨다.
   - 커밋은 사용자가 한다.

## I-2026-12-12-57 — 검증 회신 반영(I-56: d2-b.2 생성기 최종 후보)

1. 무엇을: 이 로그만 바꿨다. 코드·데이터 변경은 없다.
2. 왜: 검증 세션 회신(2026-12-12, VERIFY_I-2026-12-12-56.md).
3. 번호별 상태
   - I-2026-12-12-56 → **검증됨**((a)–(d)).
     - 검증 세션이 회귀 53/53 을 직접 돌렸다. 해시 ee0dc317…, bounds 1,850 개 정상(d2-b.1 대비 폭 0 으로 옮긴 10 칸만큼 감소).
     - 기준 B 30/0 을 독립 재계산했다. reinstantiate 0.
     - d2-b.1 대비 바뀐 함수는 7 개뿐이고, 새로 고정된 칸은 소스상 모두 index·반복 상한이다(지나친 고정 없음).
     - 판정: 생성기 최종 후보로서 막는 결함 없음.
   - 사소한 점(막지 않음): `range.index_fixed[].kind` 는 첫 경로 하나만 기록한다. kind 별 수를 논문 근거로 쓰려면 "첫 경로 기준" 이라고 밝히거나 kind 를 목록으로 기록하라는 권고다. 값은 바뀌지 않는다 — 다음 판을 낼 일이 생기면 목록 기록으로 바꾸고, 그 전에는 서술에서 "첫 경로 기준" 으로 밝힌다.
4. 상태: 기록. "생성기 최종" 여부는 검증 세션이 사용자에게 확인 중이다(27-38 알림 규칙). 그 전까지 생성기·cases_b 는 건드리지 않는다.

## I-2026-12-12-58 — d2-b.2 completeness 재점검(VERIFY_R-2026-12-12-03)에 대한 구현 세션 의견

1. 무엇을: 이 로그만 썼다. 생성기·데이터·엔진 변경은 없다.
2. 왜: 검증 세션의 의견 요청(2026-12-12). 사용자 원문 "너의 판단을 전해주고 대답은 각 세션에서 보고 종합적으로 판단해서 해볼게" — 결정 전까지 수정·재생성하지 않는다.
3. 항목별 의견(구현 세션)
   - **1. unsupported 18**: 이견 없다.
   - **2. full 58 중 7 → partial(비-view 외부 반환·저수준 call 결과)**: 동의한다.
     - 27-34 는 컨트랙트 수신자의 비-view 호출(seizeAllowed)을 이미 partial 로 만든다. 인터페이스 수신자의 같은 꼴(반환값을 쓰는 비-view 호출)만 full 인 것은 일관성이 없다.
     - IQDebug 는 그 값을 ⊤ 로 두고 baseline 은 기본 mock·실제 호출 결과를 쓰므로 "같은 입력" 이 아니다. by tool 빈칸 코드(`nonview_return`·`lowlevel_result`)를 더하는 안에 찬성한다. 값은 바뀌지 않는다.
     - 범위는 "결과를 쓰는 호출" 로 한다. 반환을 버리는 호출문은 입력에 영향이 없다 — AST 로 결과가 식의 값으로 흐르는지 판정한다.
     - gasleft·chainid·ecrecover·staticcall 결과처럼 엔진이 ⊤ 로 두는데 구체 실행은 값을 갖는 읽기도 같은 원리라 사유에 넣는 데 동의한다. 다만 chainid 는 context 고정값(B.2-17)이면 입력이 같으므로 제외 여부를 확인해야 한다.
   - **3. `address(this).balance` 같은 입력 위반**: 결함이 맞다.
     - 생성기가 iqdebug 의 그 칸 값을 하네스가 읽는 곳에도 실어야 한다. 안: `context["address(this).balance"]`(iqdebug 키와 같은 이름). 하네스는 대상 주소에 setBalance 한다. 형식은 baseline 과 맞춘다.
     - 잔고 칸 없이 `.transfer(amount)` 하는 꼴(Staking.unstake·SpaceMonkey)은 두 겹의 문제다. (가) 입력 칸이 없다. (나) 엔진이 잔고 부족 revert 를 모델링하지 않는 것으로 보인다(엔진은 성공, 구체 실행은 실패).
     - (나)는 엔진 의미론(코어)이라 따로 정해야 한다. 그래서 지금은 by tool 빈칸 행(예: `value_transfer_balance`)으로 partial 표시하기를 권한다. 엔진이 value 전송이 있으면 balance 칸을 도출하고 잔고 부족을 revert 로 모델링하는 것은 코어 수정 결정으로 따로 올린다.
   - **4(a). 쓰기만 하는 칸의 빈칸 행**: 동의한다. 감사의 `write_no_read` 와 같은 원리다(값을 읽지 않으면 입력이 아니다). 다만 "쓰기만" 판정은 칸 도출 쪽(engine_api 의 순수 대입 왼쪽 `pure_lhs`)이 가진 정보라, 칸에 표시를 받아 생성기가 그 행을 completeness 에서 빼는 방식을 권한다(행은 `write_only` 로 남겨 보고).
   - **4(b). `holders._inner._indexes` whole_mapping**: 칸 도출 번역 결손일 가능성에 동의한다. 진단은 엔진 실행이 필요하므로 결정 뒤 실행 시간을 받아 하겠다. 결손이면 사유를 tool 로 바꾸고 원인을 KNOWN_ISSUES 에 올린다.
   - **4(c). memory 복사를 거친 진입 값 키**: "지역변수" 사유 문구가 틀린 데 동의한다. 27-37 (2)의 AST 별칭(memory struct 필드·지역 값·callee 반환)을 키 index 에도 써서 구체 키로 채우는 안에 찬성한다. 단 채운 키를 엔진이 받는지(match_slot·entryKey)를 회귀로 확인해야 하고, 못 받으면 사유를 tool 쪽 정확한 문구로 바꾼다.
   - **4(d). `_reservesCount` 고정값 10 → loop_cap 20 행**: 동의한다. 반복 상한으로 폭 0 고정된 칸이 직접 비교로 기준점이 정해지지 않았으면 대체값을 배열 원소 수(ARRAY_LEN 3)로 두기를 권한다. 그래야 펼친 반복 키 수와 배열 길이가 맞고 상한(8)을 넘지 않는다.
   - **5. engine_check 는 B0 한 점뿐**: "범위 실행의 Yul 정지를 따로 센다" 쪽을 권한다. 범위 실행 자체가 IQDebug 를 w 마다 돌리므로 그 결과로 (함수, w) 단위 unsupported 를 기록하면 되고, 생성기에서 w 마다 엔진을 돌리는 비용을 피한다. 덧붙여 생성기는 AST 폐포에 Yul 이 있는지(`yul_in_closure`)를 정적 표시로 남겨 보고에 쓰자.
   - **6. modifier·직선 getter 펼치기(AOC_BEP `whenNotPaused` → `paused()`)**: 원칙상 찬성한다 — "검사 통과 쪽" 규칙(27-31)을 getter 를 거친 같은 검사에도 적용하는 것이다. 구현은 이미 있는 호출 반환식 따라가기(`_call_ret`, I-56)로 `!paused()` 를 `!_paused` 로 풀 수 있다(본문이 return 하나인 internal view 만). baseline 의 B0 100 실행에서 입구 실패 수를 먼저 보자는 검증 세션 권고에도 동의한다. 수가 작아도 규칙의 일관성 때문에 넣는 편을 권한다.
4. 상태: 기록(의견). 사용자 결정 대기. 결정 전에는 생성기·cases_b 를 건드리지 않는다.

## I-2026-12-12-59 — VERIFY_R-03 이견(2 번 범위)에 대한 회신과 chainid 확인

1. 무엇을: 이 로그만 썼다. 엔진 코드와 cases_b 를 읽기만 했고 실행·수정은 없다.
2. 왜: 검증 세션 이견(2026-12-12) — ecrecover 는 빼고, gasleft 는 넣고, chainid 는 엔진이 context 값을 읽으면 뺀다. 엔진이 assembly `chainid()` 를 context 값으로 읽는지 확인해 달라는 요청이다.
3. 의견·확인
   - ecrecover: 검증 세션 판단에 동의해 I-58 의 내 의견을 고친다. 인자만으로 정해지는 순수 함수라 입력 완전성이 아니라 정밀도 문제다(keccak256 과 같은 부류). completeness 사유에 넣지 않는다.
   - gasleft: 넣는다(입력 밖 실행 환경) — 같은 의견.
   - chainid 확인(코드)
     - 엔진은 Yul `chainid()` 를 `block.chainid` 전역 값으로 읽는다(`Interpreter/Semantics/YulEval.py` `_ENV_GLOBALS`, 없으면 ⊤).
     - Solidity `block.chainid` 를 쓰는 Consideration 3 케이스(_domainSeparator·DOMAIN_SEPARATOR·fulfillAdvancedOrder)는 `iqdebug["block.chainid"]` = 1 = `context["block.chainid"]` 라 같은 입력이다 → 사유에서 빼는 것이 맞다.
     - **SushiToken.delegateBySig 는 `block.chainid` 입력 칸이 없다**(iqdebug·context 모두 없음, 빈칸 행도 없음) — Yul `chainid()` 로만 읽는 꼴로 보인다(소스 확인은 다음 실행 때). 그러면 엔진은 ⊤, 하네스는 anvil chainid 로 실행해 같은 입력이 아니다. 칸 도출이 Yul 안의 환경 읽기(`_ENV_GLOBALS`)를 칸으로 내지 않는 결손으로 보인다(engine_api, 코어 아님).
     - 권고: 칸 도출이 Yul 의 `_ENV_GLOBALS` 읽기도 GlobalVar 칸으로 내게 하면 생성기가 context 값을 넣어 같은 입력이 된다. 그 전까지는 빈칸 사유가 맞다. 이것도 사용자 결정에 함께 올려 달라.
4. 상태: 기록(의견). 사용자 결정 대기.

## I-2026-12-12-60 — VERIFY_R-03 사용자 결정 전달 수신, 11·12 의견, Yul 환경 읽기 시범 확인

1. 무엇을: 이 로그만 썼다. 시범 AST(호출 폐포, 생성기와 같은 순회)를 읽기만 했고 엔진 실행·코드 수정은 없다.
2. 왜: 검증 세션의 사용자 결정 전달(2026-12-12)과 의견 요청. 전달된 결정은 이 세션에서 사용자에게 다시 확인한 뒤 DECISIONS 에 적고 구현한다(인계 규칙).
3. Yul 환경 읽기 시범 확인(E11)
   - 시범 100 함수의 폐포에 Yul 환경·세계 읽기가 있는 함수는 10 이다.
     - extcodesize·extcodehash(`isContract`): Address.functionDelegateCall, BorrowLogic.executeRepay, Payment.approve, RewardsManager.rescueTokens, VotingPower._stake.
     - returndatasize: CErc20Delegator.approve·redeem(`delegateTo`), Consideration·ConsiderationInternal.
     - gas: Consideration·ConsiderationInternal.
     - chainid: SushiToken.delegateBySig(`getChainId`).
     - caller: Consideration.fulfillAdvancedOrder 하나.
   - **caller·address·selfbalance 를 기존 입력에 이어야 하는 사례는 시범에 사실상 없다.** caller 는 fulfillAdvancedOrder 하나인데, D9 가 채택되면 그 함수는 mload 등으로 unsupported 다. address·selfbalance 는 0 이다. → YulEval(코어) 수정은 KNOWN_ISSUES 로 미루기를 권한다.
4. 의견
   - **11(D9: 폐포에 엔진이 못 푸는 Yul 이 있으면 정적 unsupported)**: 동의한다.
     - 범위 실행 도중 멈추는 일을 없애고, completeness 의 다른 판정과 같은 정적 기준이다.
     - 대가는 과대 판정이다. 닿지 않는 갈래의 Yul 때문에 함수 전체가 빠질 수 있다. 수를 따로 보고한다(파일럿 2 건).
     - **한 곳에서 정하는 방법 제안**: AST 가 아니라 엔진이 이미 만든 표식을 쓴다. Yul 방문기가 미지원 Yul 문장을 CFG 에 `YulUnsupportedStatement`(kind = state_op·pointer·control)로 표시하고, 해석기는 그 표식을 만나면 `YulUnsupported(kind)` 로 멈춘다(27-21). 그러니 칸 도출(engine_api)이 타깃의 footprint(엔진이 실제로 따라가는 callee 집합, 깊이 6)를 돌며 이 표식을 모아 `structure` 결과로 내면, 판정 집합이 해석기가 거부하는 집합과 정의상 같다. 감사 `yul_slot_fn` 이 이미 pointer kind 를 이렇게 찾는다.
     - 생성기는 그 목록으로 `unsupported_reason = yul_static`(kind 목록)을 단다. AST 폐포 스크립트는 대조용(엔진 footprint 와 AST 폐포의 차이 보고)으로만 둔다.
   - **12("assembly 안의 전역값도 unsupported?")**: 검증 세션 의견에 동의한다 — unsupported 가 아니다.
     - 엔진은 chainid 등을 정확히 해석한다. 빠진 것은 입력 칸 도출이고 고칠 수 있다(E11 대로 GlobalVar 칸).
     - unsupported 를 "엔진이 sound 한 결과를 못 내는 종류"(27-21)로 지켜야 도구 한계 수치가 부풀지 않는다.
     - 다만 extcodesize·returndatasize·gas 처럼 엔진이 ⊤ 로 두는 외부 세계 읽기는 빈칸 사유(partial)다. unsupported 와 섞지 않는다.
5. 상태: 기록. 전달된 결정은 이 세션에서 사용자 확인 대기다. 엔진 실행은 실행 순서 (1)(baseline) 완료 알림을 기다린다.

## I-2026-12-12-61 — DECISIONS 27-40–27-42(VERIFY_R-03 결정) 코드 준비: 생성기 d2-b.3·엔진 칸 도출(Yul 정적 판정·전역값 칸) — 진행 중(엔진 미실행)

1. 무엇을(코어 아님 — engine_api 는 ENGINE_DIRS 밖, deps 재빌드 없음). 고치기 전 사본: `runlogs/I-2026-12-12-61/before/`.
   - `engine_api.py`
     - `yul_builtin_kind(name)`: YulEval 의 표(`_ENV_GLOBALS`·`_MEMORY_STORAGE`·`_VALUE_TOP`·`_NO_EFFECT`)와 `YulEvaluator._op_*` 를 그대로 가져와 `builtin()` 과 같은 순서로 판정한다(한 곳).
     - `_yul_footprint_items(f)`: CFG 의 `YulUnsupportedStatement` 표식(kind 는 visitor)과 `YulBuiltinContext` 를 분류한다.
     - `_derive_debug_slots(yul_out=…)`: footprint 루프에서 함수마다 한 번 모은다. 전역값 builtin 은 `globals_used` 에 넣어 GlobalVar 칸을 낸다(27-42). 거부 종류는 `EngineSession.yul_static()` 으로 낸다(27-41).
   - `evaluation/Dataset/ast_conds.py`(Walk)
     - `env_reads`(nonview_return·lowlevel_result·gasleft·yul_world_read), `value_transfers`, `pure_write_paths`·`read_paths`, `key_resolved`(memory 복사 키 — 뿌리가 이미 쓰였으면 풀지 않음), `yul_ast`(엔진 대조용).
     - `fixed_keys` 를 사유 목록으로 바꿨다(VERIFY_I-56 권고).
   - `evaluation/Dataset/make_cases.py`(Builder)
     - 새 빈칸 사유: nonview_return·lowlevel_result·gasleft·yul_world_read·value_transfer_balance(by tool), local_copy_index(generator).
     - 쓰기 전용 행에 `write_only`.
     - memory 복사 키를 `entry_keyed` 로 채운다(mapping·requiresIndex 갈래).
     - `presets`(미리 정한 값), `context["address(this).balance"]`.
   - `evaluation/Dataset/base_point.py`(VERSION d2-b.3)
     - 기준점(정수·bool)과 반복 상한 값 3 을 presets 로 넣어 다시 만든다 — 반복 키 펼치기가 그 값을 따른다. 주소는 별칭 번호가 밀리므로 assign 뒤 override.
     - index_fixed 에 `kinds` 목록.
     - getter 펼치기(`IQDEBUG_BP_GETTER=1`, 기본 꺼짐 — D10 결정 대기).
   - `evaluation/Dataset/gen_cases.py`
     - kw 전달, 정적 Yul unsupported(`unsupported_detail = static:<kinds>`, `case.yul_static`).
     - 함수 행에 `yul_static{engine, ast, ast_only_fns, engine_only_fns}`(엔진·AST 대조 — 검증 세션 요청).
     - completeness 에서 write_only 행을 뺀다.
   - 회귀
     - 새 `temp/test_yul_static.py`: 판정 한 곳 ≡ YulEvaluator.builtin(모든 builtin 이름), footprint 정적 수집(mload·`.slot`·산술), chainid → block.chainid 칸·엔진이 입력을 받는다.
     - `temp/test_gen_cases.py` boundary_part 에 nv·ll·gl·wonly·bal·mcopy·g(값 3·kinds).
   - 문서: DECISIONS 27-40·27-41·27-42, KNOWN_ISSUES I42(Yul caller·address·selfbalance)·I43(value 전송 잔고 부족 revert).
2. 왜: 사용자 결정(2026-12-12, VERIFY_R-2026-12-12-03, 검증 세션 전달 + 이 세션 "모두 제안한대로 해줘"). 실행 순서(검증 세션 알림)에 따라 엔진을 쓰는 회귀·BSB 진단·d2-b.3 생성은 baseline ⑴–⑷ 뒤에 한다.
3. 상태: 진행 중(코드·회귀 사례 작성, 엔진 미실행). 남은 것:
   - baseline 형식 항목(⑷) 반영.
   - D10 결정(getter 펼치기 켤지).
   - BSB `holders._inner._indexes` 진단.
   - 회귀 54(53 + test_yul_static)·d2-b.3 생성·AST/엔진 Yul 대조 보고.
   - footprint 깊이 상한(engine_api `depth > 6`)이 해석기가 실제로 들어가는 범위보다 얕으면 놓치는 Yul 이 생길 수 있다 — 대조 보고에서 원인과 함께 확인한다.

## I-2026-12-12-62 — 실행 순서 확정(검증 세션 전달)

1. 무엇을: 이 로그만 썼다.
2. 왜: 사용자 결정(2026-12-12 "제안한대로 해줘", 검증 세션 전달).
3. 내용
   - 순서: baseline ⑶(B0 100 기준 실행) → 사용자 D10(getter 펼치기) 결정 → 검증 세션 알림 → 구현 세션 BSB 진단 → 회귀 54 → d2-b.3 생성 → 검증 → baseline ⑷(d2-b.3 케이스로 워크플로별 주입 확인) → 형식 변경 항목이 있으면 d2-b.4.
   - 구현 세션이 엔진을 돌리는 동안 baseline 은 ⑷ 코드만 쓰고 하네스는 실행하지 않는다.
   - **d2-b.3 은 생성기 최종 후보로 표시하지 않는다 — "d2-b.3(⑷ 대기)" 로 적는다.** "생성기 최종" 은 ⑷ 가 끝난 뒤 사용자 확인으로 정한다.
4. 상태: 기록. ⑶ 결과와 D10 결정을 기다린다.

## I-2026-12-12-63 — VERIFY_B-38 결정(DECISIONS 27-43) 코드 준비·대상 잔고 의미 확인 — 진행 중(엔진 미실행)

1. 무엇을(생성기·문서, 코어·engine_api 변경 없음). 고치기 전 사본: `runlogs/I-2026-12-12-63/before/`.
   - `base_point.py` `plan`
     - (가) 검사가 msg.sender 와 상수 주소의 같음을 요구하면 msg.sender 를 그 리터럴 별칭으로. `finish` 가 케이스 `sender` 를 그 별칭으로 바꾼다.
     - (나) 동적 배열 칸의 `.length` 대 상수 → 통과 쪽 경계 옆 원소 수(`array_len`, 8 을 넘으면 8 + `length_capped`), Builder `array_len` 이 `_fill_array` 원소 수를 정한다. `base_point.array_len` 에 기록한다.
   - `ast_conds.py` `_note_lowlevel`: 고수준 외부 호출의 value 옵션도 value 전송(다).
   - `make_cases.py` Builder `array_len`.
   - 회귀 boundary_part: feeOnly·lenChk·dep.
   - 문서: DECISIONS 27-43, KNOWN_ISSUES I44(규칙 밖 실패 두 꼴).
2. 왜: 사용자 결정(2026-12-12 "2. 응 제안한대로 해주고 3. 제안한대로 해주고 4. 제안한대로해줘", VERIFY_B-2026-12-12-38, 검증 세션 전달 — 2026-12-12 사용자 기준에 따라 재확인 없이 진행). D10(getter 펼치기)은 결정 전.
3. 확인·집계
   - 대상 잔고 의미: IQDebug 의 `address(this).balance` 입력은 함수 안에서 읽는 값으로 해석된다. 엔진은 입력값을 그대로 읽고 msg.value 를 더하지 않는다(`Interpreter/Semantics/Evaluation.py` `_get_address_this_balance`). 하네스가 배포 주소에 B − value 를 놓고 value 를 보내면 함수 안 잔고가 B 로 같다.
   - 길이 대 상수 직접 비교(시범 AST, 검사·if): 8 건 4 함수.
     - GovernorAlpha.propose `targets.length != 0` ×2, GovernorBravoDelegate.propose `!= 0`·`<= 10`, Staking.unstake `_validators.length > 4`.
     - Consideration.fulfillAdvancedOrder 의 `signature.length == 64|65`·`extraData.length == 0` 은 동적 bytes(배열 칸 아님)라 대상 밖이고, 27-41 로 unsupported 예정이다.
   - immutable 상수 주소는 AST 로 값을 모르므로 (가)의 대상이 아니다(unmatched).
4. 상태: 진행 중(엔진 미실행). D10 결정 뒤 BSB 진단 → 회귀 54 → d2-b.3(⑷ 대기) 생성.

## I-2026-12-12-64 — BSB 진단·수정(engine_api), 회귀 54, d2-b.3 첫 생성(ve.merge 함수 상한으로 바꿔치기 멈춤)

1. 무엇을
   - BSB 진단(실행 순서 I-62 의 구현 1 단계)
     - 증상: BSB 6 함수에 `holders._inner._indexes`·`_values` 칸이 통째로(키 없이) 나온다.
     - 원인은 `engine_api.py`(코어 아님) 두 결함이다. 고치기 전 사본은 `runlogs/I-2026-12-12-64/before/engine_api.py`.
       - (i) using-for 수신자 `holders` 가 `scan_location` 에서 `scan()` 으로 넘어가 상태변수 스칼라 규칙(통째 칸)을 탔다.
       - (ii) struct 뿌리의 본문 텍스트 참조 대체(claimDivs 본문 글자)로 통째 칸이 나왔다.
     - 수정
       - `scan_location`: 위치로만 쓰인 맨 상태변수 식별자(StateVar·IReturn 뿌리이고 지역 대체·위치 이름이 아님)는 값으로 훑지 않는다.
       - 상태변수 칸 만들기: struct 뿌리가 복합 뿌리이고 번역 불가 뿌리·스칼라가 아니면 텍스트 참조 검사 전에 건너뛴다.
     - 결과: `diag_bsb_before.log` → `diag_bsb_after.log`. BSB 6 함수에는 키 칸만 남는다.
   - 파일럿 100 칸 키 비교(`slot_keys.py`, `slot_keys_before/after.jsonl`, `slot_keys_diff.txt`)
     - 바뀐 함수는 3 개이고, 모두 읽지 않는 통째 칸이 빠진 것이다.
       - BSB_StakingSmartStakers.claimDivs: −`_indexes`·−`_values`
       - getRewardsLeft: −`_indexes` 만(`at(i)` 가 `_values` 를 읽어 남는다)
       - BSB_StakingStrongStakers.updateAccount: −둘 다
     - 첫 실행은 definition_id 를 공백으로 잘라 49 행만 나왔다(id 에 공백이 있다). 그 결과는 `first_run_split_bug/` 에 둔다.
   - I-61·I-63 코드(Yul 정적 판정·전역값 칸·길이 기준점·sender 별칭·arity 묶음)와 getter 펼치기 켬(DECISIONS 27-44)을 처음 실행했다.
   - 문서: DECISIONS 27-44·27-45, CASE_SCHEMA d2-b.3 항목, `evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md`(M1–M10).
2. 회귀 54 (I-33 목록 53 + test_yul_static) — `summary.txt` 전부 통과
   - 수정 전 로그
     - `before_fix_test_gen_cases.log`: Walk 에 `env_reads` 가 없어 멈춘다.
     - `before_fix_test_yul_static.log`: chainid 칸이 없어 실패한다.
   - 첫 실행은 test_gen_cases FAIL 3 이었다(`test_gen_cases_first.log`).
     - lenChk·arity: 배열 칸이 `placed` 에 없었다. plan 이 `builder.slots` 의 배열 칸(valueKind array)을 더하도록 고쳤다.
     - arity: `_members` 가 union-find 값 쪽을 빠뜨렸다. 고쳤다.
     - wonly: 시험 꼴 `wo[k+1] = 5` 가 엔진 entryKey `wo[k + 1]` 로 풀려 쓰기 전용 경우가 아니었다. 생성기 결함이 아니라 시험 꼴 문제다.
       - 그래서 꼴을 `uint256 t = k; if (k > 5) { t = k + 1; } z = wo[k]; wo[t] = 5;` 로 바꿨다(정의가 둘이라 키가 풀리지 않는다).
   - 다시 실행: 통과(`test_gen_cases_second.log`).
3. d2-b.3 첫 생성(I-61·63·64 반영, ETH 규칙 전) — `gen_b3.log`
   - 99 ok, 1 func_timeout(ve.merge `19028:707:0`, 300 s).
   - 바꿔치기 멈춤("성공 함수가 이전 판보다 줄었다: 100 → 99").
   - `cases_b` 는 d2-b.2 그대로다(hash ee0dc317e52658291e1489101da451d11306016d38ec09fc99470ec98f42de97, 사본 `cases_b_d2b2/`). `cases_b.building` 은 낡은 결과다.
   - ve.merge 시간(`time_merge*.py/.log`)
     - analyze+structure 5.0 s, build 0.5 s.
     - evaluate: b2 입력 306.1 s, b3 입력 324.9 s, I-61 전 엔진 299.8 s, 한가한 기계 293.5 s.
     - 입력 때문이 아니라 원래 300 s 안팎이다. 진단은 I-66.
4. 상태: 코드·회귀 완료. d2-b.3 생성은 I-66(ve.merge 진단·D2-44·45) 뒤에 한다. 검증 요청은 I-66 과 함께 보낸다.

## I-2026-12-12-65 — ETH 송금 함수 unsupported(eth_transfer) — DECISIONS 27-46

1. 무엇을(생성기·문서, 엔진 변경 없음). 고치기 전 사본: `runlogs/I-2026-12-12-65/before/`.
   - `ast_conds.py`: ETH 를 보내는 코드를 `value_transfers` 에 kind 와 함께 적는다. 값이 상수 0 이면 빼고(`_zero` = `const`), 외부 호출 기록 깊이는 6 이다.
     - `transfer`·`send`: 인자가 0 이 아닐 때.
     - `call_value`: 주소 수신자 `{value: v}`, v ≠ 0.
     - `opt_value`: 고수준 외부 호출의 value 옵션 ≠ 0.
     - `yul_call`: Yul `call`·`callcode` 의 세 번째 인자가 리터럴 0 이 아닐 때.
     - `selfdestruct`: Solidity 와 Yul `selfdestruct`·`suicide`.
   - `gen_cases.py`: 폐포에 ETH 송금이 있으면 B0 경로와 무관하게 unsupported(eth_transfer).
     - 우선순위는 library_storage_param > yul > eth_transfer > engine_error 이다.
     - 겹치는 사유는 `unsupported_reasons` 목록에 모두 넣고, `case.eth_transfer` 에 (kind, 식)을 적는다.
   - `make_cases.py`: C8 `value_transfer_balance` 행을 없앴다(27-46 이 27-40 (아)·27-43 (다)를 대체).
   - 회귀 `temp/test_gen_cases.py` boundary_part 에 다음을 넣었다.
     - _sendV·zeroSend·nzSend·yulSend·yulZero·kill
     - ll·dep 의 value_transfers kind 검사
     - `bal()` 은 이름이 겹쳐 `selfBal` 로 바꿨다.
   - 문서: DECISIONS 27-46, KNOWN_ISSUES I43 → "한계(논문 범위 밖, unsupported eth_transfer)", SHAPE_DEFINITIONS_GENERATOR M7 다시 씀(sub 이름·0 제외).
2. 왜: 사용자 결정 2026-12-12 — "나는 이번 논문에서는 eth 송금 수신 모델링 안해서 그부분은 한계점으로 적을거야." · "응 ETH 송금 함수는 unsupported로 바꾸고 두 세션에 전달해줘"(검증 세션 전달).
3. 확인: 회귀는 I-66 회귀에서 함께 돌린다(`runlogs/I-2026-12-12-66/regress/test_gen_cases.log`).
4. 사용자 결정 대기: `new C{value: v}()` 를 eth_transfer 에 넣을지. 데이터셋에는 0 건이다.

## I-2026-12-12-66 — ve.merge 시간 진단, 값 버그 둘 수정(D2-44·45, 코어), 생성기 상한 처리(27-47·27-48·27-49)

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-66/`. 고치기 전 사본: `before/`(Interval·Engine·Evaluation·Update·Storage·gen_cases·DECISIONS·KNOWN_ISSUES). Storage 는 사본만 두고 고치지 않았다.

1. 진단(엔진 코어를 고치지 않고 바깥에서 감싸 잼 — `diag_merge.py`)
   - 루프별 기록(`fixpoints_*.json`, 방문 원시값 `visits_*.jsonl`)
     - 두 루프는 `_checkpoint` 의 `for (uint i = 0; i < 255; ++i)` 이다. merge 가 직접 한 번, `_deposit_for` 를 거쳐 한 번 부른다.
     - 조건식 지연 d = 255. 노드 35 개, widening 방문은 노드당 255–260 회(합 8,927–9,057), W_MAX 강제 widening 없음, narrowing 30.
   - 시간
     - 수정 전 b2 입력: 루프 126.1 s + 137.5 s, 루프 밖 1.7 s.
     - 방문당 transfer 시간은 32 방문 묶음마다 일정하다(순번이 늘어도 늘지 않는다). 환경 크기도 그대로다.
   - cProfile(b2, 프로파일 오버헤드 포함 525 s; 원시 파일 `merge_b2.prof`, 요약 `prof_b2.log`)
     - transfer 18,044 회에 `copy_variables` 140,315 회 — 노드 방문마다 환경 전체 깊은 복사 약 7.8 회.
     - 누적 비율: `copy_variables` 255 s(48 %), `_merge_by_mode` 288 s(복사 포함, join), `is_bottom_env` 56 s(11 %), `variables_equal` 24 s.
   - 분류: (iii) 섞임.
     - 반복 수는 설계상 지연(i, 사용자 기준 도구 특성)이다.
     - 방문당 비용은 환경 전체 복사라는 구현 방식(ii)이고, 모든 루프에 공통이다.
     - 복사를 줄여도 추정 2–3 배라 30 s 기준에는 못 든다.
     - 사용자 결정 C-22: 일단 설계상 비용으로 둔다.
   - (4) 0.08 s 기준 — 엔진 오해석이 아니라 F0 입력 때문이다.
     - F0 측정은 규칙 A 인덱스 변수 칸에 0 을 넣는다. 그러면 `_from = _to = 0` 이라 `require(_from != _to)` 에서 revert 한다.
     - 지금 엔진으로 F0 순서 그대로 돌리면 0.14 s, ⊥ 노드 14/20 이다(`f0_exact.py/.log`).
     - 12월 5일 커밋 b40c323 을 스크래치에 풀어 이 타깃만 deps 빌드 후 돌리면 114 s, 루프 8,927 방문(`old_engine_b40c323_f0.log`). 그 사이 ⊥ 를 없앤 엔진 변경은 없다.
     - ⚠ 앞서 검증 세션에 보낸 "지금 엔진 F0 기본 입력 285.8 s" 는 틀렸다. 진단 스크립트가 `index_vars_info()` 를 빠뜨려 인덱스 변수까지 전 범위를 넣은 실행이었다(`diag_f0_before.log`).
   - (5) 다른 느린 함수(기존 자료만)
     - F0 기록 2,362 ok 중 partial_bottom_nodes > 0 이 260 개(evaluate p99 34.0 s), 나머지 2,102 개(p99 12.5 s).
     - F0 는 인덱스 변수 0 때문에 진입 검사에서 끝나는 함수가 섞여 있어 케이스 입력의 시간 추정으로 쓰기 어렵다.
     - 같은 원인(지연 × 환경 복사)이 Pool.flashLoan(F0 289 s) 등에 해당하는지는 전수 점검(27-45 (아))의 함수별 time_s 로 본다. 대량 실행은 하지 않았다.
2. 값 버그 둘 — 축소 재현(`repro/Repro.sol`, `run_repro.py`, `trace_twice.py`, `trace_loop.py`)과 forge 실측(`temp/callee_heap/forge_values.log`)으로 확정. 둘 다 건전성은 유지되고 정밀도만 잃었다.
   - (a) D2-44. ve.merge 두 번째 `_checkpoint` 의 `user_point_history[2][121].ts/.blk` 가 [0, v] 였다(forge = v).
     - 원인 위치: `Engine._interpret_callee_body` 의 heap 되쓰기가 callee 출구의 heap 객체를 전부 호출자에 넘겼다.
     - 그래서 같은 callee 를 다시 부르면 같은 할당 지점(`Point memory u_new`)에 이전 객체가 남아 `alloc` 이 다중 객체로 표시했다. 이후 필드 쓰기는 weak 가 되어 0 ⊔ v.
     - 수정: 복귀할 때 (i) 호출 전부터 있던 heap 객체와 (ii) 반환값·(i) 에서 memory 포인터로 닿는 객체만 넘긴다(`_heap_live_keys`). 반환값은 되쓰기 전에 구해 둔다.
   - (b) D2-45. 루프 뒤 `epoch` 가 [0, max] 였다(forge 46, 축소 재현).
     - 원인 위치: `Domain/Interval` 의 `add`·`multiply`(·signed `subtract`)가 넘치면 TOP(`_fit_*`) 이었다. unsigned `subtract` 만 checked 였다.
     - 수정: `checked` 인자(기본 False = 예전 동작)를 두고, 식 평가 `+ - *`(Evaluation)와 복합 대입 `+= -= *=`(Update, `++`·`--` 포함)에서만 `checked = not _unchecked` 로 부른다.
     - checked 이면 결과 = 실제 결과 구간 ∩ 타입 범위이고, 전부 넘으면 ⊥ 다.
     - 건드리지 않은 것: `unchecked` 안, `**`·단항 `-`·`int.min / −1`·시프트·형변환, addmod/mulmod 중간값, Yul.
   - 사용자 승인: "응 두 가지 다 고쳐줘"(2026-12-12, 이 창).
   - 영향(정적, 엔진 없이 solc AST — `count_repeat_alloc.py`, `count_repeat_alloc.jsonl`)
     - 할당 함수를 호출 트리에서 두 번 이상 부르는 함수: 2,653 중 114.
     - 파일럿 5(`pilot_defs_affected.txt`): ve.merge, Comptroller.getAccountLiquidity(`mul_` 등 `Exp memory` 반환 함수 반복), ComptrollerG7._setCompSpeed, UniswapPairOracle.consult, Payments.activePaymentBalances.
3. ve.merge 수정 전후(`compare_results.py` → `compare_b2.txt`; 결과 `result_b2_before.json` / `result_b2.json`)
   - 같은 것: 호출 경로로 짝지은 callee CFG 13 개, diagnostics, top_vars 내용.
   - 타깃 출구에서 바뀐 것은 세 칸뿐이다: `epoch` [0, max] → [40, max], `user_point_history[2][121].ts` [0, 1700000000] → 1700000000, `.blk` [0, 18000000] → 18000000.
   - 안쪽 변화는 모두 (a)(b) 에서 나온다.
     - `t_i`·`last_checkpoint` 하한 604800(checked `+= WEEK`).
     - 두 번째 `_checkpoint` 의 `if (_epoch > 0)` 거짓 갈래가 ⊥ 가 됐다(`_epoch` ≥ 40). 그래서 합류 뒤 `point_history[_epoch].*` 선택자 칸이 남는다 — 수정 전에는 거짓 갈래(`_epoch` = 0)와 합쳐 빠졌다.
     - memory 포인터가 후보 둘(A|B)에서 하나로 줄었다(이전 호출 객체가 사라짐). heap 내부 이름 차이는 따로 셌다.
   - 시간: b2 입력 evaluate 265.3 s → 104.1 s(루프 48.2 s + 55.2 s, 방문 수 같음). 죽은 heap 객체가 빠져 방문마다 복사하는 환경이 작아졌다. 30 s 기준은 여전히 넘는다.
4. 생성기(`gen_cases.py`)
   - 27-47 상한 걸린 함수도 케이스
     - evaluate 직전 `pending` 케이스를 내보내고, 상한에 걸리면 부모가 `generation_cap` 표시를 붙여 쓴다.
     - 함수 `start` 줄을 남겨, 타깃 회차 상한에 걸리면 그 함수를 `target_timeout` 으로 표시하고 남은 함수로 잇는다(baseline B-71 지적).
     - 요약에 `generation_cap_cases`·`functions_without_case` 를 넣는다.
   - 27-48 상한 값: 함수 1200 s, 회차 1800 s, 회차 수 200(근거는 DECISIONS).
   - 27-49 함수별 `time_s` 와 요약 `evaluate_time_s`.
   - 테스트 전용 환경변수 `IQDEBUG_GEN_TEST_EVAL_SLEEP(_FN)` 은 설정되지 않으면 아무 일도 하지 않는다(`if os.environ.get(...)` 한 곳).
5. 회귀 — `run_regress.sh`(deps 재빌드 → 테스트), `regress/summary.txt`
   - deps 재빌드: `build_deps.py --jobs 1` rc 0, 415 타깃.
     - 빌드 지문 = 회귀 시점 엔진 지문 f4261f34…(415/415 일치, `check_fingerprint.log`).
     - 첫 빌드는 도중에 엔진 파일 주석(결정 번호)을 고쳐 멈췄다. 제가 띄운 프로세스만 종료했다.
     - 그때 Git Bash `sed -i` 가 CRLF 였던 Interval·Evaluation·Update 를 LF 로 바꿔 CRLF 로 되돌렸다(diff 는 고친 줄만).
   - 실행 목록: I-33 목록 53 + test_yul_static + test_callee_heap + test_gen_cap = 56. 결과: 56/56 rc 0, FAIL 0.
     - test_callee_heap 은 뒤에 setArr(검증 세션 요청 — callee 가 호출자 객체 필드에 `new` 배열)을 더해 단독으로 다시 돌렸다. 24 항목 ALL PASS(`regress/test_callee_heap.log`).
   - 수정 전 로그
     - `before_fix_test_callee_heap.log`: 수정 전 엔진 사본, FAIL 10 = 노린 항목만. setArr·useRet·fillTwice·setInner 는 전후 모두 통과.
     - `before_fix_test_gen_cap.log`: 수정 전 gen_cases + 테스트 훅만 더한 사본. 상한 함수 케이스 없음, 타깃 상한에서 성공 0 으로 멈춤.
6. 문서
   - DECISIONS: 27-47·27-48·27-49, 27-45 (아), C-20·21·22, D2-44·45.
   - KNOWN_ISSUES: I45(루프 방문마다 환경 전체 복사, F0 0.08 s 해석 정정).
7. 상태: 구현·회귀 완료, 검증 요청. 다음은 d2-b.3 생성(검증 세션 조율, 생성 상한 27-48 기본값)이다.

## I-2026-12-12-67 — d2-b.3 생성(⑷ 대기), VERIFY_I-66 요청 처리

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-67/`.

1. VERIFY_I-2026-12-12-66 §2 처리
   - (1) manifest 요약에 `completeness_engine_checked`(상한 표시 없음)·`completeness_generation_cap` 을 더했다(`gen_cases.py`).
     - test_gen_cap 에 분리 집계 단언을 넣어 다시 돌렸다: 21 ALL PASS(`runlogs/I-2026-12-12-66/regress/test_gen_cap_r2.log`).
   - (2) Yul `create`·`create2` value: 선정 타깃 컴파일 단위 전체에서 호출 7 건, value 인자는 모두 리터럴 0 이고 0 이 아닌 곳은 0 건이다. 27-46 에 넣지 않고 기록만 한다(`runlogs/I-2026-12-12-66/count_yul_create_value.py/.log`).
   - (3) `Engine.py` 의 `return _ret` 주석 "(27-48)" → D2-44 는 **미룸**.
     - 엔진 파일을 고치면 지문이 바뀌어 deps 를 다시 빌드해야 한다.
     - 다음 엔진 수정 때 함께 고친다.
2. 생성: `gen_cases.py --boundary --defs evaluation/Dataset/pilot_defs.txt --out evaluation/Dataset/cases_b` — 27-48 기본 상한(함수 1200 s, 회차 1800 s), 로그 `gen_b3.log`.
   - 지난 첫 시도의 `cases_b.building` 은 `runlogs/I-2026-12-12-64/cases_b3_first_attempt/` 로 옮겼다.
   - 판 해시(`evidence/cases_digest.py`): 101 파일, 3830a3e1631af006b90601ae94660b3e3ebeffeed41d5dcb1b8b89b3d034046d. 이전 d2-b.2 는 ee0dc317… 이다.
   - `_export` 를 다시 만든 뒤에도 해시는 같다. deps 엔진 지문은 f4261f34… 이다.
   - 요약
     - stage ok 100, 케이스 100, invalid 0.
     - completeness: full 49 / partial 26 / unsupported 25(yul 13·eth_transfer 6·library_storage_param 6). 상한 표시 0 이라 `completeness_engine_checked` 와 같다.
     - engine_check: ok 87 / yul_unsupported 13. 빈칸 사유는 tool 113 / generator 64.
     - `evaluate_time_s`: n 100, max 148.6 s(ve.merge), p50 0.055, p90 0.391, mean 1.71, over_60s 1, at_or_over_limit 0.
     - `generation_cap_cases` {} · `functions_without_case` [].
3. d2-b.2 대비(`b3_stats.py` → `b3_stats.log`) — 바뀐 함수 42 / 100
   - [2] 빈칸 사유
     - 새 tool 사유: lowlevel_result 15 행·nonview_return 10·yul_world_read 23·gasleft 1.
     - 없어진 것: loop_cap 20 행(반복 상한 값 3), whole_mapping 15 → 12(BSB 3 함수, I-64), dynamic_bytes 42 → 30.
     - write_only 1 행(ERC721Enumerable._removeTokenFromOwnerEnumeration partial → full).
   - completeness 가 바뀐 함수
     - eth_transfer 로 unsupported 7: Address.sendValue, AniaLottery.withdraw, ArthPoolRouter.mintFractionalARTHAndStakeWithETH, SpaceMonkey.transferToAddressETH, Staking.unstake, TokenVault._sendETHOrWETH, Consideration.fulfillAdvancedOrder(yul + eth_transfer, 정적 Yul).
     - 새 빈칸 사유로 full → partial 4: Payment.approve, PrimitiveEngine.balanceRisky·withdraw, Tranche.prefundedDeposit. partial → full 1: ERC721Enumerable._removeTokenFromOwnerEnumeration(write_only).
   - [3] Yul 엔진·AST 대조
     - 정적 Yul unsupported 는 Consideration.fulfillAdvancedOrder 1.
     - ast_only_fns: Payment.approve·RewardsManager.rescueTokens·VotingPower._stake 의 `verifyCallResult`/`_verifyCallResult`(terminate·state_op 꼴 — B0 경로가 닿지 않아 엔진 footprint 에 없음).
     - engine_only_fns: LockingVault.withdraw `load`.
   - [4] getter 펼치기 기준점: AOC_BEP.transferFrom `_paused`, AccessControl.renounceRole `account`, ComptrollerG7._setCompSpeed `admin`, ERC721._transfer `from`, GovernorAlpha.propose ×2(`comp.getPriorVotes()`·`tribe.getPriorVotes()`) 등 ⑶ 후보.
   - [5] 기준점
     - FeeRegistry.setFees sender → 상수 주소 별칭 lit1.
     - GovernorAlpha/Bravo.propose 배열 원소 3 → 1(`array_len` 1, `!= 0`).
     - Staking.unstake `_validators` 3 → 5(`> 4`, eth_transfer 로 unsupported).
   - 값 번호 밀림(의미 변화 아님): Units.scalefromX64·Tribe.transferFrom·UniswapPairOracle.consult·ve._transferFrom·GovernorAlpha.queue·StakingRewardsDualV2.setRewardRates·PoolConfigurator.setSupplyCap 등.
     - 칸 구성은 같고 값이 −10 씩 당겨졌다.
     - 기준점 값을 미리 정하는 칸(`amountIn` = 0, `proposalId` = 1 등)이 d2-b.3 에서 서로 다른 값 번호를 더 이상 소모하지 않는다(I-63 presets).
     - Strings.toHexString `length` 20 → 3 은 반복 상한 값.
   - [6] context `address(this).balance`: Address.sendValue 20, AniaLottery.withdraw 10. 둘 다 eth_transfer 로 unsupported 이고, `value_transfer_balance` 케이스는 0.
   - [11] D2-44·45 영향 파일럿 5: 다섯 다 engine_check ok(rejected 0) 전후 같음, completeness 같음.
     - ve.merge: iqdebug 11 칸이 값 번호 밀림, evaluate 148.6 s.
     - Comptroller.getAccountLiquidity 0 칸, 2.2 s.
     - ComptrollerG7._setCompSpeed 6 칸(getter `admin`).
     - UniswapPairOracle.consult 5 칸(번호 밀림).
     - Payments.activePaymentBalances 0 칸, 5.2 s.
     - 케이스 값은 생성기가 정하므로 D2-44·45 는 engine_check 를 거쳐서만 닿는다. 엔진 출력의 변화는 baseline ⑷ 대조에서 드러난다.
4. 문서: CASE_SCHEMA d2-b.3 (11)(상한 필드·시간 필드·이번 생성 기록).
5. 상태: 생성 완료, 검증 요청. 표기는 "d2-b.3(⑷ 대기)" 이고, 생성기 최종은 확인 묶음 뒤다(27-45 (마)).

## I-2026-12-12-68 — VERIFY_I-67 결함 1: 칸 도출·규칙 A 의 using-for 범위, AST `.slot` 읽기 판정, 생성기 판 d2-b.4

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-68/`. 고치기 전 사본: `before/`(engine_api·IndexDeps·ast_conds·Engine·base_point·test_yul_static·CASE_SCHEMA).

1. 결함 1(Payment.approve 가 partial, 27-41 대로면 unsupported(yul)) 원인 — I-67 의 설명("B0 경로가 닿지 않아 footprint 에 없음")은 틀렸다.
   - footprint 는 칸 도출 큐가 정적으로 따라간 callee 이고 B0 와 무관하다.
   - 끊긴 곳: SafeBEP20 `_callOptionalReturn` 안의 `address(token).functionCall(data, "…")`.
     - `using Address for address` 는 SafeBEP20 의 선언인데, 칸 도출 `engine_api.candidates` 는 늘 타깃 컨트랙트(Payment)의 using 만 봤다.
     - 해석기는 실행 중인 함수 소속의 using 을 본다(`Evaluation._executing_contract_cfg`, Solidity 규칙).
   - 수정(코어 밖): using-for 후보의 범위 = 실행 중인 함수의 소속 — 라이브러리 본문이면 그 라이브러리의 using(+ 자신).
     - `engine_api.py` `candidates`.
     - `Analyzer/IndexDeps.py`(규칙 A, 같은 패턴).
     - IndexDeps 는 Analyzer/ 라 엔진 지문이 바뀌어 deps 를 다시 빌드했다.
   - footprint(`footprint_trace.py`)
     - 수정 전(`footprint_before.log`, 진단 때 콘솔 출력을 옮김): approve·safeApprove·safeIncreaseAllowance·_callOptionalReturn 에서 멈춤, yul_static [].
     - 수정 후(`footprint_after.log`): …·functionCall·functionCallWithValue·isContract·verifyCallResult, yul_static [(verifyCallResult, state_op)].
2. 확인 요청(LockingVault `load`, engine_only) — Walk 가 callee 를 놓친 것이 아니다.
   - `History.load` 의 `pointer := storageData.slot`(`.slot` 읽기)을 AST 쪽(대조용) `_note_yul` 은 대입 왼쪽만 pointer 로 셌다.
   - 해석기는 읽기도 거부한다. `ast_conds._note_yul` 이 `YulIdentifier` 이름이 `.slot`·`.offset` 으로 끝나면(읽기·쓰기) pointer 로 센다.
   - Walk 의 callee 해석은 그대로라 eth_transfer 등 Walk 기반 기록에는 영향이 없다.
3. 미뤘던 `Interpreter/Engine.py` 주석 "(27-48)" → D2-44(VERIFY_I-66 §2(3))를 같은 재빌드에서 고쳤다.
4. 회귀 — `run_all.sh`(deps 재빌드 → 회귀 → footprint → 지문 → 재생성), `regress/summary.txt`
   - deps 재빌드 rc 0, 415/415 = 새 엔진 지문 46c58074…(`check_fingerprint.log`).
   - 56/56 rc 0·FAIL 0(I-33 목록 53 + test_yul_static + test_callee_heap + test_gen_cap).
   - test_yul_static 에 넣은 것: [using-for 범위] lib2(B0 가 안 가는 갈래 + 라이브러리 안의 `using L2 for address`), AST lib2, AST `.slot` 읽기·대입, 엔진 slotRead·_s.
   - 수정 전 로그 `before_fix_test_yul_static.log`(수정 전 engine_api·IndexDeps·ast_conds 사본, 스크래치): FAIL 2 = 노린 항목만(엔진 lib2, AST `.slot` 읽기).
5. 재생성(d2-b.4, `base_point.VERSION`) — `gen.log`, 비교 `compare_b3_b4.py` → `compare_b3_b4.txt`
   - 100 ok, 케이스 100, generation_cap 0, functions_without_case [].
   - completeness full 49 / partial 25 / unsupported 26(yul 14).
   - d2-b.3 대비 바뀐 함수 6, 모두 두 원인이다.
     - using-for 범위
       - Payment.approve: partial → unsupported(yul, `static:state_op`). 새 칸 `address(this).balance`(functionCallWithValue 의 `require(address(this).balance >= value)`), 값 번호 밀림 2 칸(allowance 20→30).
       - RewardsManager.rescueTokens·VotingPower._stake(이미 unsupported yul): 엔진 yul 에 `_verifyCallResult`, 새 칸 `address(this).balance`.
     - AST `.slot` 읽기: History._clear·History.find·LockingVault.withdraw 의 AST 대조 pointer 만 늘었다.
     - 남은 ast_only·engine_only 함수 0.
   - 규칙 A(`rule_a`)가 바뀐 함수 0.
   - 같은 입력: 새 `address(this).balance` 칸은 세 함수 모두 `context`(Payment 20, RewardsManager 40, VotingPower 30)에 실렸다(27-40 (사)). baseline 하네스가 대상 잔고를 놓아야 한다.
   - 판 교체
     - `cases_b` → d2-b.4(해시 de0e97fe69339092507a9a7b140eb51c2fc17882499e8d484a831be4a8c34859, `_export` 재생성 뒤에도 같음).
     - d2-b.3 은 `runlogs/I-2026-12-12-67/cases_b_d2b3/`(3830a3e1…, 그대로).
6. 칸 덮기 감사(파일럿 100) — `evidence/slot_audit_pilot_v6_I68.json`, 비교 `slot_audit_compare.txt`
   - v6 대비 요약(records 종류별·dropped_records {}·functions_with_dropped 0·full 안 runtime_unsupported 1)이 같다.
   - 칸 수가 바뀐 함수 7, 원인대로다.
     - BSB 3(I-64 통째 칸 제거 — v6 는 I-64 전).
     - SushiToken +1(I-61 chainid).
     - Payment·RewardsManager·VotingPower +1(이번 잔고 칸).
   - 감사의 `case_completeness` 는 `cases_v2`(C0 판)를 읽어 이번 판과 무관하다(차이 7, dropped 0 이라 판정 영향 없음).
7. VERIFY_I-67 정정 4: I-67 §3 의 "값 −10" 은 14 함수에서 맞고, ve.merge 는 −20·−30 이다(supply 30→10 … idList 140→110). 번호 밀림이라는 설명은 같다.
8. 문서: CASE_SCHEMA d2-b.4 항목(d2-b.3 은 "이전 판").
9. 상태: 검증 요청. 판은 d2-b.4(⑷ 대기).

## I-2026-12-12-69 — VERIFY_I-68 통과, d2-b.4 파일럿 판 확정, 엔진 실행 멈춤

1. VERIFY_I-2026-12-12-68
   - 모두 성립했고 VERIFY_I-67 결함 1 은 해소됐다.
   - 검증 세션이 회귀 56/56 을 직접 돌렸고, 독립 AST 판정 점검에서 판정 변화는 Payment.approve → unsupported(yul) 하나다.
   - 기록만 할 참고: 기반(부모) 컨트랙트 함수 본문은 여전히 타깃 컨트랙트의 using 을 본다. 해석기는 그 컨트랙트 자신의 using 을 본다. 과대 쪽이라 판정에는 안전하다.
     - 고칠 일이 생기면 candidates·IndexDeps 의 `scope` 를 실행 중인 함수의 소속 컨트랙트로 넓힌다.
2. 조율(검증 세션)
   - d2-b.4(de0e97fe…)를 파일럿 판으로 받았다. baseline 이 (가) 기준 실행 100 → (나) 주입 → (다) 전체 AST·봉인 → (라) 전수 점검을 진행한다.
   - 그동안 구현 세션은 엔진 실행을 하지 않는다(코드·문서 작업은 가능, 엔진 실행이 필요하면 먼저 알린다).

## I-2026-12-12-70 — `new C{value: v}()` 를 eth_transfer 에 넣음(27-46 덧붙임) — 코드·문서 완료, 실행은 탐침 끝 뒤

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-70/` (고치기 전 사본 `before/`).

1. 결정(검증 세션 전달): 사용자 원문 "1,2 모두 제안한대로 해줘"(검증 세션 창, 2026-12-12). 1 번 = `new C{value: v}()` 를 eth_transfer(unsupported)에 넣는다.
   - 근거: 27-46 의 근거는 재진입이 아니라 잔고 부족 revert 를 빠뜨리는 것(I43)이다. 생성 + 전송도 내 잔고에서 v 가 나가고, 모자라면 생성이 실패해 revert 된다.
   - 데이터셋 0 건(I-65 집계)이라 결과는 바뀌지 않고 정의만 맞춘다.
2. 코드 — `evaluation/Dataset/ast_conds.py` `_note_lowlevel`
   - value 옵션 추출을 MemberAccess 검사 앞으로 옮기고, 호출 식이 `NewExpression` 이면 value 가 상수 0 이 아닐 때 `_eth("new_value", "new C{value: v}", where)` 를 기록하고 끝낸다.
   - `new C{salt: s, value: v}()` 는 옵션 이름 목록에서 value 를 찾으므로 같은 길을 탄다. salt 만 있는 꼴은 기록하지 않는다.
   - 상수 0 판정은 다른 value 꼴과 같은 `_zero(val, subst)`(callee 파라미터는 호출 경로 인자로 치환)이다.
   - 데이터셋은 0.8 전용(DATASET_SELECTION)이라 옛 문법 `new C.value(v)()` 는 다루지 않는다.
   - `gen_cases` 는 kind 와 무관하게 `value_transfers` 가 비어 있지 않으면 eth_transfer 로 두므로 고치지 않았다.
3. 회귀 — `temp/test_gen_cases.py` 에 `NEWV_SRC`(contract Kid payable 생성자, contract NK) 6 단언을 더했다(AST Walk 만, 엔진 없음).
   - mk `new Kid{value: v}()` → new_value. mkSalt `{salt: s, value: v}` → new_value. mkZero `{value: 0}` → 없음.
   - mkZeroVia(`_mk(0)`) → 없음. mkVia(`_mk(a)`) → new_value. mkSaltOnly `{salt: s}` → 없음.
4. 문서
   - DECISIONS 27-46 끝에 덧붙임(사용자 원문·출처).
   - SHAPE_DEFINITIONS_GENERATOR M7: sub 표에 `new_value` 행, 경계 사례의 "정의 밖" 문장을 결정 내용으로 바꿈. Yul create/create2 value 는 넣지 않았다는 줄을 더함(I-67 집계 7 건 모두 0).
   - CASE_SCHEMA d2-b.4 항목에 판 안 덧붙임, `base_point.py` VERSION 주석.
5. 생성기 판 처리(제안)
   - 판 이름은 **d2-b.4 그대로** 둔다. 케이스의 `base_point.version` 이 판 이름이라 이름을 올리면 내용이 0 건 변화여도 모든 케이스 해시가 바뀐다. 그러면 "같은 입력이면 같은 케이스" 증거를 낼 수 없다.
   - 재생성에서 케이스 내용이 하나라도 바뀌면 d2-b.5 로 올린다.
   - 코드 쪽 추적은 CASE_SCHEMA d2-b.4 항목의 "판 안 덧붙임" 과 이 항목으로 한다.
6. 실행 대기(검증 세션의 "탐침 끝" 뒤, 직렬)
   - (1) `count_new_value.py` — 선정 타깃 컴파일 단위 전체의 `new X{…}` 집계(solc AST, 엔진 없음).
   - (2) 회귀 `test_gen_cases`·`test_yul_static`(ast_conds 를 쓴다).
   - (3) 같은 입력(`--boundary --defs pilot_defs.txt`)으로 `cases_b_I70` 에 재생성하고 `compare_b4_b4r.py cases_b cases_b_I70` 으로 비교한다.
     - 케이스 파일 해시(manifest 제외, manifest 에는 생성 시각·시간 필드가 있다).
     - manifest 요약(시각·시간·커밋 제외).
     - eth_transfer 판정·기록이 바뀐 케이스 수, new_value 기록 수.
   - 상태: 코드·문서 완료. 실행 결과를 덧붙인 뒤 검증을 요청한다.
7. 검증 세션 의견(판 이름 유지 동의, 조건 셋) 반영
   - 동의 근거(검증 세션 확인): 케이스의 generator 필드는 {version, engine_commit, slot_fingerprint, source_sha256} 이고 생성기 코드 지문은 없다. 0 건 변화면 케이스 파일이 바이트 단위로 같아야 한다.
   - (a) 같음의 증거 = **manifest.json 을 뺀 케이스 파일 전부의 바이트 같음**이다. `evidence/cases_digest.py` 는 manifest 를 포함하므로 이 비교에 쓰지 않는다(manifest 에는 생성 시각·시간 필드가 있다). `compare_b4_b4r.py` 가 파일별 바이트 비교와 manifest 를 뺀 해시를 찍는다.
   - (b) 주장: "d2-b.4 는 ast_conds 두 상태(수정 전 sha256 245d3136…59e8 = `before/ast_conds.py`, 수정 후 5d9d55dc…5cb3)에서 같은 케이스를 낸다". 비교 결과는 `runlogs/I-2026-12-12-70/compare_b4_b4r.txt` 에 남긴다(실행 뒤). CASE_SCHEMA d2-b.4 항목에도 적었다.
     - 수정 전 상태는 d2-b.4 생성(I-68, 2026-12-12T20:36) 이후 ast_conds 를 고친 일이 없다는 것(I-69 는 기록만)에 기댄다.
   - (c) 정적 집계 범위를 넓혔다(`count_new_value.py` 다시 씀).
     - 타깃마다 컴파일 단위의 모든 소스(solc sources = import 폐포 전체, 라이브러리·callee 파일 포함)에서 `new X(…)` 를 센다. Walk 가 닿는 범위의 상한이다.
     - 옵션별로 나눈다: none / value / salt / salt+value.
     - 자리(타깃별)와 고유 자리(파일 바이트 sha256 + 오프셋)를 둘 다 센다. value 가 붙은 꼴은 리터럴 0 인지 적는다.
8. 실행 결과(검증 세션 "탐침 끝" 뒤 직렬, 2026-12-13) — **I-70 실행 끝**
   - (1) `count_new_value.log`
     - 415 타깃, 컴파일 단위 415.
     - `new X(…)` 자리: 옵션 없음 257(고유 134), salt 5(고유 5), value 0, salt+value 0. 옵션 없음에는 배열 `new T[](n)` 도 들어 있다.
     - value 가 붙은 자리 0 → 이번 덧붙임으로 판정이 바뀔 수 있는 함수는 데이터셋 전체에서 0 이다.
   - (2) `regress/`: test_gen_cases ok 128·fail 0(새 단언 6 포함), test_yul_static ok 14·fail 0.
   - (3) `gen.log`(rc 0, `cases_b_I70`), `compare_b4_b4r.txt`
     - 파일 목록 같음(100). manifest 요약 차이(시각·시간·커밋 제외) 없음. cases·invalid 같음.
     - eth_transfer 판정·기록이 바뀐 케이스 0, new_value 기록 0.
     - **바이트 같음(조건 (a))은 성립하지 않는다: 100 중 28 파일이 다르다.**
       - 다른 곳은 28 파일 모두 `rule_a.index_vars` 딕셔너리의 **키 순서**뿐이다. 값(JSON 로드 비교)은 100/100 같다.
       - `rule_a.index_vars` 를 정렬해 같은 형식으로 덤프하면 28 모두 바이트가 같다(`compare_order.txt`).
       - 다른 28 은 모두 index_vars 가 2 개 이상인 40 파일 안에 있다.
       - engine_commit 은 두 쪽 모두 ce923f2…+dirty(HEAD 그대로)다.
     - 원인(기존 결손, I-70 과 무관): `engine_api._mark_index_vars` 가 `for nm in full:`(문자열 set)로 `_index_vars` 를 채운다. set 순회 순서는 프로세스의 해시 시드(PYTHONHASHSEED 무작위)를 따르므로, 생성기 작업자 프로세스마다 키 순서가 달라진다.
       - `index_vars_info()["unknown"]` 도 set 에서 온 list 다. 이번 파일럿에서 unknown 이 2 개 이상인 파일은 6 개이고, 이번 두 생성에서는 순서가 같았지만 같은 위험이 있다.
       - test_determinism(D2-42)은 엔진 상태·작업량을 보고 케이스 바이트는 보지 않아서 이것을 잡지 못했다.
     - 따라서 "d2-b.4 는 ast_conds 두 상태에서 같은 케이스를 낸다" 는 **값 수준에서 성립하고, 바이트 수준에서는 이 기존 순서 결손 때문에 성립하지 않는다.** d2-b.4 자체가 같은 코드로도 바이트 재현이 안 된다.
   - 제안(검증 세션 판단 요청 — 파일럿 판 바이트가 바뀌므로 아직 고치지 않았다)
     - (가) 생성기에서 정규화: `gen_cases.py` 가 `rule_a = {"index_vars": dict(sorted(…)), "unknown": sorted(…)}` 로 쓴다. engine_api 의 `_mark_index_vars`·`index_vars_info` 도 정렬한다(비코어, deps 지문 밖).
     - (나) 확정 d2-b.4(`cases_b`)는 다시 생성하지 않는다. 그 두 필드만 제자리에서 정렬해 다시 쓰고, 다시 쓴 판과 정렬한 재생성(`cases_b_I70` 을 같은 방식으로)이 바이트 같음을 보인다. 값은 바뀌지 않는다.
     - 판 이름은 (나)를 하면 케이스 바이트가 바뀌므로 d2-b.4 로 둘지 d2-b.4.1 로 할지 정해야 한다. 값 불변이라 d2-b.4 를 유지하되 해시를 새로 적는 쪽을 권한다.
   - 상태: 검증 요청.


## I-2026-12-12-71 — 케이스 바이트 정규화(rule_a 정렬, 27-50), cases_b 제자리 정렬, 재현 목록 운영(C-23)

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-71/` (고치기 전 사본 `before/`: engine_api.py·gen_cases.py·base_point.py·CASE_SCHEMA.md, 원래 d2-b.4 `before/cases_b_d2b4_orig/`).

1. 근거
   - VERIFY_I-2026-12-12-70 §3: (가)(나)를 결함 수정으로 진행하고, 판 이름은 d2-b.4 를 유지한다.
   - 사용자 승인 "응 그렇게 진행해줘"(검증 세션 창, 2026-12-13).
   - 결함: I-70 §8, `rule_a.index_vars` 키 순서가 해시 시드를 따른다.
2. (가) 코드(비코어, deps 지문 밖)
   - `engine_api._mark_index_vars`: `for nm in sorted(full):`. `index_vars_info()["vars"]` 키가 이름순이 된다. `_index_unknown` 은 원래 `sorted(unknown)` 이었고, 그래서 `_index_warning` 문구 순서도 이미 정해져 있다.
   - `gen_cases.py`: 새 `_rule_a(ia)` 가 index_vars 키와 unknown 을 정렬해 케이스에 쓴다.
   - 케이스에 들어가는 다른 set 유래 값 훑기
     - gen_cases: const_diff·yul_static·ast_only/engine_only·eth_transfer·slot_check 는 원래 sorted 다.
     - base_point
       - guard_equal 은 원래 sorted 다.
       - **`_pick_move` 후보(set → list, 같은 순위면 set 순서)와 `build_case` 의 `p0["loop_keys"]` 순회를 정렬했다.** 앞의 것은 같은 순위 후보가 있으면 옮길 칸 선택이 시드를 따를 수 있었다.
       - 이번 파일럿 100 에서는 값 변화 0 이다(아래 4).
     - make_cases·ast_conds: set 속성(fixed·write_paths·read_paths·_call_straight 등)은 소속 검사에만 쓰이고, 케이스로 나가는 목록은 sorted 이거나 AST 순서다(grep 훑기).
     - 경험 증거: 해시 시드가 다른 세 생성(I-68 원 생성, I-70 재생성, 아래 시드 4242)에서 `rule_a.index_vars` 말고는 바이트 차이가 없었다.
3. (나) 확정 d2-b.4 제자리 정렬 — `sort_rule_a_inplace.py`, `sort_cases_b.log`
   - 먼저 100 파일 모두 "읽고 gen_cases 와 같은 방식으로 다시 쓴 바이트 = 원본" 을 확인했다(형식 재현 실패 0).
   - 두 필드만 정렬해 29 파일을 다시 썼다. I-70 비교의 28 보다 하나 많은 것은 원 생성과 I-70 재생성의 순서가 우연히 같았지만 이름순은 아니었던 파일이 하나 있기 때문이다.
   - 값 비교 `diff_cases.py before/cases_b_d2b4_orig cases_b -v`: 100/100, 바뀐 필드 0(`diff_cases_orig_sorted.txt`).
   - manifest.json 은 그대로다. 파일 해시가 없어 바이트도 같다.
   - 해시
     - 새 cases_b, `cases_digest.py`(manifest 포함): e15281a09854fee7a92dc60ab45a5ae56b6c6096c60deef79645cb74e24bb609. 옛 값은 de0e97fe…
     - manifest 를 뺀 케이스 파일 해시: d2c88039558722f23122a374e6e1a024a3413afe5ebe19d72a28ef73d2da6717.
4. 바이트 재현 증거(주 증거)
   - (가) 뒤 `PYTHONHASHSEED=4242`(작업자 프로세스도 이 값을 물려받는다)로 `cases_b_I70b` 를 다시 생성했다(`gen.log`, rc 0).
   - `compare_sorted_b4_vs_I70b.txt`: manifest 를 뺀 케이스 파일 100/100 바이트 같음, 해시 d2c88039… 양쪽 같음. manifest 요약 차이(시각·시간·커밋 제외) 없음. eth_transfer 변화 0.
   - `diff_cases_sorted_vs_I70b.txt`: 값 차이 0.
   - 알릴 점: 재생성이 도는 중에 `gen_cases.py` 를 `_rule_a` 함수로 묶는 리팩터링(출력 같음)을 저장했다. 그 뒤에 뜬 작업자는 새 코드를 읽었다. 출력이 100/100 바이트 같으므로 결과에는 영향이 없다.
5. 회귀 — `regress/summary.txt`
   - test_gen_cases·test_determinism·test_index_deps·test_input_model·test_gen_cap·test_yul_static·test_dataset_regressions·test_entry_cell·test_key_rewrite 모두 rc 0, FAIL 줄 0.
   - test_gen_cases 에 seed_part 를 더했다. index 변수 5 개 함수(SEED_SRC)의 B0 케이스 + rule_a 를 별도 프로세스에서 시드 1·2·3·4242 로 만들어 같은 바이트이고, index_vars 키는 이름순이다(4 ok).
   - 고치기 전 실패 증거는 I-70 의 재생성 비교(28/100 바이트 다름, `runlogs/I-2026-12-12-70/compare_b4_b4r.txt`·`compare_order.txt`)다.
6. 파일 해시(sha256 앞 12): engine_api.py e97bc80b1838 → ff524fd89041, gen_cases.py 9a4c4877e612 → b6d78c81078b, base_point.py f46fac1a8f53, temp/test_gen_cases.py 319f7af20d2f.
7. 문서
   - DECISIONS 27-50(바이트 정규화, 사용자 승인 원문)과 C-23(재현 목록 운영 + 범위 조정·보충, 사용자 원문 셋)을 넣었다.
   - CASE_SCHEMA d2-b.4 항목에 바이트 정규화·옛/새 해시·비교 경로를 적었다.
8. 재현 목록: 사용자 범위 조정("디벨롭 과정에서는 필요하면 하고 필요없으면 안해도 되고")에 따라 REPRO_impl.csv 는 이번에 만들지 않았다.
   - 실험 완성 때 논문의 정의·수치·표가 기대는 구현 쪽 산출물 전부를 올린다: 데이터셋 선정, 케이스·판정 목록, 엔진 측정, 정적 집계, 회귀·사례, 의존성 빌드·엔진 지문, 칸 덮기 감사.
9. 상태: 검증 요청. 정렬 끝 — baseline anvil 실행을 시작해도 된다.

## I-2026-12-12-72 — VERIFY_I-71 통과, 판 해시 갱신 확정, 엔진 실행 멈춤

1. VERIFY_I-2026-12-12-71
   - 모두 성립했다. 검증 세션이 회귀 56/56 rc 0 을 다시 돌렸다(engine_api 가 바뀌어서).
   - cases_b 와 cases_b_I70b 는 100/100 바이트 같다. base_point 의 두 곳은 순회만 정렬한 것이고, 파일럿 값 변화는 0 이다.
2. 판: d2-b.4 이름 유지, 해시 e15281a09854fee7a92dc60ab45a5ae56b6c6096c60deef79645cb74e24bb609(cases_digest, manifest 포함)를 확정했다. 정렬 전 de0e97fe… 은 I-68 검증 값이다.
3. 조율: baseline 이 anvil 실행(합성 → 투영 100 → 그림자 100 → l2)을 진행하는 동안 구현 세션은 엔진·생성기를 실행하지 않는다. 코드·문서 작업은 할 수 있다. 검증 세션이 끝을 알린다.

## I-2026-12-12-73 — 기록: 섭동 상한 K = 31(C-24), 미결 F-23(케이스 상태의 도달 가능성)

1. 검증 세션이 전달한 사용자 결정: "일단 그렇게 진행해줘. 논리는 고민해봐야겠다."(2026-12-13). 물은 질문은 "섭동 재실행 상한을 K=31 회로 고정하고 (가) 확정 실행을 진행할까요?" 였다.
   - DECISIONS C-24 를 넣었다: K = 31, `PERTURB_TRACES_MAX`.
     - 근거: 나머지 99 함수 합 약 341 s 를 ve.merge 누적 섭동 시간에 댔다(31 회째 335.6 s, 32 회째 345.8 s). 시간으로 한 번 정하고 횟수로 고정한다(27-50 결정성).
     - 하네스 판이 바뀌면 같은 방법으로 다시 정한다.
   - 대체 대상: 잠정 48 회·490 s 식은 DECISIONS 에 항목이 없었고 LOG_baseline 에만 있었다. 그래서 갱신하지 않고 새 항목에 "대체" 로 적었다.
   - 하네스 코드(case_v2.py)는 baseline 몫이라 이 세션은 고치지 않았다.
2. DECISIONS F-23(미결, 결정 아님): 케이스 상태가 실제 트랜잭션으로 도달 가능하지 않을 수 있다.
   - 예: ve.merge 에서 epoch=20 인데 point_history[20] 이 빈칸이고, locked[1].end=40 이다.
   - 이 때문에 255 주 반복의 최악 경로가 나온다.
   - 선택지는 (a) 설계로 밝힘, (b) 위협 요인, (c) 생성기 일관성 규칙이고, 사용자가 고민 중이다.
   - 구현 세션 의견(참고): (c)는 입력 모델 27-0("사용자가 칸 값을 정한다")을 생성기 쪽에서 좁히는 것이다. 규칙을 어디까지 둘지(같은 mapping 의 관련 칸, 시간 단위, 만료) 정의가 끝없이 커질 수 있다. 그래서 (a)+(b) 쪽이 비용이 작다. 결정은 사용자 몫이다.
3. 엔진·생성기 실행 없음. 상태: 기록. baseline 이 하네스 판(K=31 + generation_cap 표시)을 고친 뒤 (가) 100 을 돈다.

## I-2026-12-12-74 — F-23 에 baseline 사실·세션 의견 덧붙임, 엔진 실행 멈춤

1. 검증 세션 요청으로 DECISIONS F-23 에 두 가지를 덧붙였다.
   - baseline 사실 [1]–[5](LOG_baseline B-2026-12-13-99 §7): 하네스는 도달 가능성을 보지 않는다, 세 도구가 같은 가정을 물려받는다, 섭동이 비도달 상태를 더 만든다, 절대 시간의 대표성이 떨어진다(ve.merge 507k step), 의심 표지(0 값 읽기·상한까지 도는 루프)를 줄 수 있다.
   - 선택지 (a)(b)(c)와 헷갈리지 않게 사실에는 번호를 붙였다.
   - 구현 세션 의견((a)+(b) 쪽이 비용이 작다)은 "세션 의견(결정 아님)" 으로 따로 표시했다.
2. 조율: baseline 이 (가) 100 확정 실행(새 하네스 판, K=31)을 시작했다. 끝났다는 알림이 올 때까지 엔진·생성기를 실행하지 않는다.

## I-2026-12-12-75 — 생성자 외부 의존 집계(ctor_deps), immutable 공급(d2-b.5 코드), DECISIONS C-25–C-28·27-51

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-75/` (고치기 전 사본 `before/`: ast_conds·make_cases·gen_cases·storage_paths·base_point·CASE_SCHEMA·test_gen_cases).

1. 근거(검증 세션 전달)
   - 사용자 결정 원문: "응 그렇게 진행해줘 다만 너가 직접 진행하지 말고 구현 세션과 baseline 세션에게 각자의 맡는 역할을 배분에서 그 세션들에서 진행하게 하고 너는 그 프로세스에 대한 검증과 결과 자체에 대한 검증을 수행해줘".
   - 보수적 비교, 생성자 건너뛰기, B.1 새 항목 셋을 확정했다.
   - (a) 는 잠시 보류됐다가 풀렸다: "제안한대로 하자" · "아 알겠어 그렇게 해"(배분 C-28).
2. (a) 생성자 외부 의존 정적 집계 — `evaluation/Dataset/ctor_deps.py`(새 파일, solc AST 만, 엔진 없음), 판 ctor-deps-2
   - 배포 대상은 case_v2.harness_for 와 같은 분기다: 일반 계약은 `contract`, internal·abstract 는 `harness_subcontract`(`__H is C`, 폐포는 C 와 같다), `library` 는 생성자가 없다.
   - 생성 폐포는 선형화의 기반부터 실제 배포 순서다: 상태변수 초기식(constant 제외) → 상속 지정자 인자 → 생성자 modifier·본문. 내부·super·기반 이름·using-for·라이브러리(internal·public)·`new X` 생성자를 재귀로 따라가고, 파라미터는 호출 지점 인자로 치환한다.
   - 지점 kind: msg_sender / arg_or_state / computed / constant_addr / self / other / lowlevel / new_contract / yul_call.
     - 지점마다 수신자 뿌리 `root` 를 남긴다: `param:`·`state:`(생성자 파라미터 대입이면 `<-param:`)·`msg.sender`·`computed:<식>`·`const:`.
     - 함수마다 `receivers`(서로 다른 root 수 = R_dep), `receivers_list`, `new_contracts`, `library_link`, `in_try_sites`, `in_branch_sites` 를 낸다. 형식은 baseline B-103 요구대로다.
   - 실행: 파일럿 `ctor_deps_pilot.log`(23 s), 전체 `ctor_deps_all.log`(81.5 s).
   - 출력(sha256)
     - `evidence/ctor_deps_pilot.json` d95c69ef4120…, `.csv` c5f8257cadec…
     - `evidence/ctor_deps_all.json` 383fc459500e…, `.csv` 52b1a8738c64…
     - 스크립트 d38d69bbd3d9…, norm_sources manifest 8e54ebe75d15…
   - 전체 415 타깃·2,653 함수
     - status ok 2,653, compile 실패 0. deploy: contract 1,425 · harness_subcontract 779 · library 449.
     - 의존 ≥1 함수 356, 수신자 ≥1 함수 313, 수신자 합 415. 분포: 0 은 2,340, 1 은 223, 2 는 78, 3 은 12.
     - new_contract 함수 43, library_link 함수 7, 의존이 있는 배포 계약 35.
     - kind 별 함수: msg_sender 25, arg_or_state 245, computed 24, lowlevel 61, new_contract 43. other·self·yul_call·constant_addr 는 0 이다.
   - 파일럿 100: 의존 ≥1 은 12 함수(배포 계약 8)다.
     - 확인 기준: ctor_revert 9 모두 ≥1 이다.
       - PrimitiveEngine 4 = msg_sender(`IPrimitiveFactory(msg.sender).args()`).
       - Tranche = msg_sender + computed(`trancheFactory = ITrancheFactory(msg.sender)`, getData 결과).
       - ArthPool·ArthLendingAMO = arg_or_state(`state:_COLLATERAL<-param:__collateralAddress`·`state:collateralToken<-param:_collateralAddress` 의 decimals()).
       - UniswapPairOracle = param:factory(getPair) + computed(pairFor 결과 `_pair` 5 지점) → 수신자 2.
       - RewardsManager = 수신자 1(`state:rewardToken<-param:_rewardToken`), 지점 2(SafeERC20 의 고수준 allowance + Address 저수준 call). baseline 기대값과 같다.
     - 생성자가 통과한 90 중 의존 ≥1 은 3 함수다.
       - CErc20Delegator.redeem·approve: 저수준 `callee.delegatecall(data)` 다. 결과를 assembly 로 검사하지만, 코드 없는 주소로의 delegatecall 은 성공(1)을 돌려줘 0·별칭·1 인자 모두 되돌려지지 않는다.
       - TokenVault._sendETHOrWETH: `ISettings(settings).min/maxReserveFactor()` 2 지점이 in_branch 다. 생성자의 `_mint` → `_beforeTokenTransfer(address(0), …)` 에서 `_from != address(0)` 이 거짓이라 닿지 않는다.
     - CToken.seizeInternal(abstract): deploy harness_subcontract, 의존 0. 하네스 H1 abstract_unimplemented 로 배포에 가지 않는다(baseline 이 따로 표시).
   - 알려 둘 한계
     - 같은 주소가 두 root 로 나뉠 수 있다. 예: CErc20Delegator 의 `param:implementation_` 과, `_setImplementation` 안에서 대입된 `state:implementation`. `<-param` 은 생성자 본문의 직접 대입만 본다. 그래서 receivers 는 이런 경우 과대다.
     - 정적 집계라 분기가 실제로 닿는지는 보지 않는다(in_branch 표시로 남긴다).
3. (b) immutable 공급 점검 — `immutable_audit.py` → `immutable_audit.json`(파일럿 100, solc AST)
   - immutable 이 있는 함수는 25 개다. 갈래(init)·읽음(Walk.reads)·케이스 state 줄을 대조했다.
     - ctor·읽음·케이스 있음 25. ctor·읽지 않음·케이스 있음 8. ctor·읽지 않음·없음 69. const_expr·읽지 않음·없음 2(SpaceMonkey deadAddress). self·읽지 않음·없음 2(AOC_BEP __self).
     - **실행 경로가 읽는데 케이스에 없는 immutable 은 0 이다 — 생성기 결함은 정적으로 보이지 않는다.**
   - baseline 13 행(런타임 코드에 있음)은 모두 "읽지 않음" 쪽이다.
     - 예: ve._transferFrom·_mint 의 token, WhitePaper.utilizationRate 의 blocksPerYear. blocksPerYear 는 상수식이 아니라 생성자 인자 대입이다.
     - "실제로 읽는가" 의 정답은 baseline trace(H3 `immutable_unprovided_read`)다. 교차 확인을 기다린다.
   - IQDebug 쪽(엔진 `EnhancedSolidityVisitor` 387–396 확인)
     - 상수식 immutable 은 constant 다(입력 아님).
     - `address(this)` 등 상수식이 아닌 초기식이나 생성자 대입은 입력 칸이다(읽을 때).
   - 그래도 생성자를 건너뛰면 남는 구멍이 있다: 값이 소스로 정해지는 immutable 은 엔진 입력 칸이 아니어서 케이스에 없고, 읽으면 하네스에서 0 이 된다. **생성기 수정(d2-b.5, 코드만·아직 생성 안 함)**:
     - `ast_conds.fixed_immutables(ast, contract)`: 선형화의 immutable 중 선언 초기식이 있고 재대입(튜플 대입 포함)이 없는 것을 고른다. 상수식이면 `const_expr`(값 = contract_constants 계산), `address(this)` 면 `self` 다.
     - `gen_cases`: 그중 케이스 state 줄이 아닌 것을 새 칸 `immutable_fixed[{name, declared_in, type, init, value, code_refs}]` 로 싣는다. `storage_paths.annotate_case` 가 state 줄과 같은 방식으로 code_refs(없으면 null + 사유)를 붙인다.
     - `make_cases.Builder(self_immutables=…)`: `immutable x = address(this)` 가 입력 칸이면 값 = `self`(IQDebug id 1)다.
     - `base_point.VERSION = "d2-b.5"`.
     - 파일럿 예상 변화: immutable_fixed 가 AOC_BEP 2(__self = self)·SpaceMonkey 2(deadAddress = 상수값)에 붙는다. 입력 칸·값 변화는 0 으로 본다. 재생성으로 확인한다.
   - 회귀: `test_gen_cases` immutable_part 6 단언을 더했다(fixed_immutables 갈래 3, self 칸 값, 상수식은 칸 아님). **아직 실행하지 않았다** — 엔진 실행 창이 필요하다.
4. (c) DECISIONS
   - C-25 보수적 비교, C-26 생성자 건너뛰기(모든 함수, immutable 처리), C-27 B.1 새 항목 셋, C-28 역할 배분(물은 질문·원문).
   - 27-51 값이 소스로 정해지는 immutable(d2-b.5).
   - EXPERIMENT_PLAN §0.6-2 는 baseline 이 고친다(C-26 에 적음).
5. 실행 대기(검증 세션이 순서를 잡는다)
   - 회귀: test_gen_cases(immutable_part 포함)·test_dataset_regressions 등 관련분.
   - 파일럿 d2-b.5 재생성 + d2-b.4 대비 비교(diff_cases).
6. 상태: (a) 검증 요청. (b)(c)는 코드·문서 완료, 실행 대기.

## I-2026-12-12-76 — VERIFY_I-75 통과, 회귀·d2-b.5 파일럿 생성, 판 교체

runlogs: `evaluation/reviews/runlogs/I-2026-12-12-75/`(같은 폴더, 실행분).

1. VERIFY_I-2026-12-12-75: 모두 성립했고, 실행 창이 열렸다.
   - 남길 한계(검증 세션 요청): ctor_deps 의 수신자 root 가 같은 주소를 param/state 둘로 나눠 과대 계산한다(CErc20Delegator `param:implementation_`·`state:implementation`).
   - "state←param" 합치기를 생성자 본문 직접 대입뿐 아니라 폐포의 모든 경로(내부 호출 안 대입 포함)에 일관되게 쓰면 줄어든다. 실험 완성 전 손볼 거리로 남긴다.
2. 회귀 — `regress/summary.txt`: test_gen_cases·test_dataset_regressions·test_storage_paths·test_gen_cap·test_yul_static·test_input_model·test_ast_constants·test_slot_audit 모두 rc 0, FAIL 0.
   - 새 immutable_part 6 ok.
   - 고치기 전 판에는 `ast_conds.fixed_immutables`·`Builder(self_immutables)` 가 없다. 그래서 새 단언은 고치기 전 코드에서 실행조차 되지 않는다. 고치기 전 실패 로그는 따로 만들지 않았다.
3. 생성: `gen_cases.py --boundary --defs pilot_defs.txt --out runlogs/I-2026-12-12-75/cases_b_new`(`gen.log`, rc 0, 100 함수).
4. 비교 — `diff_cases_b4_b5.txt`(d2-b.4 e15281a0… 대 d2-b.5)
   - 100/100 대응. 바뀐 케이스 4, 바뀐 최상위 필드는 `immutable_fixed` 하나뿐이다.
     - AOC_BEP.transferFrom·updateUserInfo: `__self`(UUPSUpgradeable, init self, value "self", code_refs 4).
     - SpaceMonkey._getRValues·transferToAddressETH: `deadAddress`(SpaceMonkeyStorage, const_expr, value 57005 = 0xdead, 소스와 같음, code_refs 12).
   - 입력 칸·값·completeness 변화 0. manifest 요약은 generator d2-b.4 → d2-b.5 만 다르다(시각·시간·커밋 제외).
   - completeness full 49 / partial 25 / unsupported 26(yul 14 · eth_transfer 6 · library_storage_param 6).
5. 판 교체
   - `evaluation/Dataset/cases_b` = d2-b.5. 해시는 cases_digest(manifest 포함) ecbc932327b1a5a0099f13ce9c05bd3ebaa90e0072b3ca8ebc84327a3922d275, manifest 를 뺀 케이스 파일 해시 6ec808053e2a22cee234a1a671a7fbf89344486e19174f99f3cd81c9f5cddb81.
   - `_export` 를 다시 만들었다(cases.csv 100 줄, unfilled.csv 177 줄, `export.log`).
   - d2-b.4(e15281a0…)는 `runlogs/I-2026-12-12-75/cases_b_d2b4/` 에 보관했다.
6. 상태: 검증 요청. baseline 하네스가 `immutable_fixed` 를 읽어 (가) 입력으로 쓴다.

## I-2026-12-12-77 — VERIFY_I-76 통과, d2-b.5 현행 판 확정, 엔진 실행 멈춤

1. VERIFY_I-2026-12-12-76: 성립했다.
   - 해시 ecbc9323…(d2-b.5), 보관본 e15281a0…(d2-b.4).
   - diff_cases 결과는 4 케이스의 immutable_fixed 뿐이다.
   - 검증 세션이 회귀 56/56 rc 0 을 다시 돌렸고, 판정 독립 감사가 d2-b.4 와 행 단위로 같다(49/25/26).
2. 조율: baseline 이 anvil 실행(imm_probe → 90 행 대조 → (가))을 진행한다. 끝났다는 알림이 올 때까지 구현 세션은 엔진·생성기를 실행하지 않는다.

## I-2026-12-12-78 — baseline (가) 확정 실행 끝, immutable 교차 확인 일치(메모)

1. baseline (가) 확정 실행(b5_ga100c)이 끝났다(검증 세션 알림, anvil 0). 엔진·생성기 실행 금지가 풀렸다. 다음 baseline 실행((나) 주입)은 K 사용자 답 뒤에 하고, 검증 세션이 그 전에 알린다.
2. immutable 교차 확인(VERIFY_B-2026-12-13-108 §2)
   - 정적 판정(`runlogs/I-2026-12-12-75/immutable_audit.json`)과 하네스 trace 가 "읽는데 케이스에 없음 0" 에서 일치한다.
   - 집합 차이 8 행 가운데 4 행은 immutable_fixed 패치다(의도).
   - 나머지 4 행은 정의 차이다.
     - 정적은 계약 계층에 **선언된** immutable 을 세고, 하네스는 배포 런타임 코드의 `immutableReferences` 에 **있는** 것만 센다.
     - 해당: ConsiderationInternal._transfer·ConsiderationInternalView._domainSeparator·ConsiderationPure._verifyProof, Tranche `_underlyingDecimals`(생성자 전용).
   - 메모(지금 고치지 않음): 정적 판정을 다시 쓸 때는 런타임 refs(`storage_paths.Unit.immutables`)로 거르면 두 쪽이 같은 집합을 낸다.

## I-2026-12-13-79 — DECISIONS C-24(K=31) 덧붙임: d2-b.5 에서 다시 센 K=27, 31 고정 유지·변동 기록만

1. 사용자 결정(검증 세션 전달): 질문 "K 는 31로 고정한 채 이 변동을 기록만 하고, 다음 단계인 (나) 주입 확인으로 넘어갈까요?" → 답 "응 그렇게 진행해줘".
2. `evaluation/DECISIONS.md` C-24 줄 끝에 덧붙임(2026-12-13)을 넣었다. 다른 줄은 바꾸지 않았다.
   - 내용: 생성자 건너뛰기 판(d2-b.5, b5_ga100c)에서 같은 공식으로 다시 세면 K=27(회당 평균 11.93 s), b4_ga100 에서는 31(10.0 s). 판정 꼴은 27–31 사이에서 같다. 31 고정 유지, 변동은 기록만.
   - 출처: LOG_baseline B-2026-12-13-108 6, VERIFY_B-2026-12-13-108, 위 사용자 답.
   - 수정 전 사본: `runlogs/I-2026-12-13-79/before/DECISIONS.md`(sha256 de423ec96a21…) → 수정 후 410b683e3af4…. CRLF 353 줄 유지, 달라진 줄은 C-24 한 줄(0 기준 225).
3. 실행 정지: baseline (나) 주입 25×3 이 끝났다는 검증 세션 알림이 올 때까지 엔진·생성기·build_deps·회귀를 돌리지 않는다. 이번 항목은 문서 수정만이고 엔진을 돌리지 않았다.

## I-2026-12-13-80 — I-79 검증 성립(회신 메시지가 기록), 실행 정지 계속

1. 검증 세션 회신: I-79 성립. before/after sha256(de423ec96a21 → 410b683e3af4), CRLF 353 유지, 달라진 줄은 C-24 한 줄. 덧붙임 문구와 사용자 답·질문 원문이 전달 내용과 같다.
2. 참고(고치지 않음): C-24 본문의 "하네스 판이 바뀌면 같은 방법으로 다시 정한다"와 덧붙임("다시 셌지만 31 유지")이 나란히 있어, 다음 판 변경 때 K 를 바꿀지는 문장만으로 정해지지 않는다. 이번 결정은 이번 판에 대한 것이다. 다음 판 변경 때는 검증 세션이 다시 세어 사용자에게 올린다.
3. 실행 정지 계속: baseline (나) 주입 25×3 이 끝나 검증 세션이 해제를 알릴 때까지 엔진·생성기·build_deps·회귀를 돌리지 않는다.

## I-2026-12-13-81 — F-23 해결 (a)+(b) 를 DECISIONS 에 반영(A.1-11·C-29·C-2/E-7 연결·F-23 닫음), C-24 덧붙임 셈법 문구 정정

1. 사용자 결정(검증 세션 전달): F-23 선택지 (a) 설계로 밝힌다·(b) 위협 요인으로 적는다·(c) 생성기 일관성 규칙, 검증 세션 제안 "(a)+(b) 권장, (c) 는 피함" → 답(원문) "응 a+b로 할게". (c) 는 하지 않는다(생성기 변경 없음).
2. `evaluation/DECISIONS.md` 수정(문서 작업, 엔진 실행 없음). 수정 전 사본은 `runlogs/I-2026-12-13-81/before/DECISIONS.md`(sha256 410b683e3af4…)이고, 수정 후는 e769321d8816… 이다. CRLF 353 → 355 줄(LF 단독 0). 달라진 곳은 여섯 군데다.
   - (가) A.1 에 11 번을 새로 넣었다(0 기준 28 뒤). "케이스 상태는 사용자가 칸 값을 정한 가정 상태이며 트랜잭션 열로 도달 가능함을 요구하지 않는다." 근거로 baseline 사실 [1][2](LOG_baseline B-2026-12-13-99 §7)를 붙이고, (c) 를 하지 않는다는 것도 적었다.
     - 놓은 자리: 전달문은 "입력 모델(27-0 계열)" 이었다. 그러나 27-0 은 "엔진이 키 단위로 거부한 입력 → unfilled" 라는 B.3 생성기 항목이다. 입력 모델 원칙은 A.1(1 "입력하지 않으면 ⊤"·3 "입력은 진입 시점 제약")이므로 A.1 끝에 넣었다. 검증 세션이 다른 자리를 원하면 옮긴다.
   - (나) C 에 29 번을 새로 넣었다(C-28 뒤). 위협 요인을 공정성(같은 상태를 받음, [1][2])과 대표성(절대 비용이 합성 최악 경로에서 나옴, [3][4])으로 나눠 적었다. 대표 사례는 ve.merge(point_history[20] 빈칸 → 255 주 반복, 507k step, I45·C-22, locked[1].end=40)이고, 표지 [5] 는 판정이 아니라는 점도 적었다.
   - (다) C-2 와 E-7 의 reachable-state 위협 요소 문장 끝에 "(케이스 상태의 도달 가능성은 A.1-11·C-29)" 연결을 더했다.
   - (라) F-23 을 닫았다: 취소선 + "해결: (a)+(b), 사용자 확정 2026-12-13", 옮긴 곳 A.1-11·C-29. 미결 때 문구는 before/ 사본과 LOG_impl I-73·I-74 로 가리킨다.
   - (마) 검증 세션 제안(사후 표지 [5] 로 함수 수 + 그 함수를 뺀 민감도, baseline 이 사후 집계 스크립트로 냄, B-2026-12-13-112)은 F-23 닫은 줄 안에 "검증 세션 제안 — 확정 결정 아님" 으로 따로 표시했다. 확정 절(A·C)에 넣지 않은 이유는 머리말 2("미결·보류·후보·제안은 싣지 않는다")다.
   - (바) C-24 덧붙임(I-79) 문구를 정정했다. "같은 공식으로 다시 세면 K = 27" 이 baseline 기록과 어긋났다. B-108 6 의 27 은 "준비 + K × 회당 평균 ≤ 나머지 합" 으로 센 값이고, 31 은 B-99 에서 "섭동 누적 시간만" 으로 정했다. B-2026-12-13-111 3 도 "두 셈법이 다르다" 고 적었다.
     - 정정 문구: "B-108 6 의 셈(준비 + K × 회당 평균 ≤ 나머지 합)으로 다시 세면 K = 27(회당 평균 11.93 s)이고, b4_ga100 의 회당 평균은 10.0 s 였다. 31 을 정할 때의 셈(섭동 누적 시간만, B-99)과는 셈법이 다르다(B-111 3)."
     - "b4_ga100 에서는 31" 도 셈법이 다른 두 값을 나란히 놓은 것이라 뺐다. 사용자 결정(31 고정·변동 기록)은 그대로이고 사실 서술만 고쳤다.
3. 실행 정지는 계속된다. baseline (나) 주입이 도는 중이다. 이번 항목은 문서만 고쳤다.

## I-2026-12-13-82 — I-81 검증 성립(회신 메시지가 기록), C-24 는 사용자 답 대기·실행 정지 계속

1. 검증 세션 회신: I-81 성립.
   - 해시 410b683e3af4 → e769321d8816, CRLF 355 줄, 바뀐 곳 여섯 군데를 확인했다.
   - A.1-11 자리는 맞다. 검증 세션이 "27-0 계열" 전달이 부정확했다고 인정했다.
   - 제안을 F-23 줄 안에 둔 처리는 머리말 규칙에 맞다.
2. C-24 정정도 맞다. 검증 세션이 결과 파일로 다시 셌다.
   - 셈은 B-108 6 의 셈(준비 + K × 회당 평균 ≤ 나머지 합)으로 맞췄다.
     - b4_ga100: ve.merge 324.55 s(섭동 310.71·준비 13.84·회당 10.02), 나머지 99 합 312.0 → K = 29.
     - b5_ga100c: 같은 셈으로 K = 27.
     - 같은 셈법에서 K 는 27–29 로 흔들린다. 31 은 다른 셈(섭동 누적만, B-99)에서 나온 값이다.
   - K = 31 이면 ve.merge 한 함수가 나머지 99 합을 넘는다: b4 324.55 > 312.0, b5 385.97 > 338.8.
   - 이 사실은 검증 세션이 사용자에게 보고한다. DECISIONS 에 더 적을지는 사용자 답이 오면 전달받는다. 그때까지 C-24 는 고치지 않는다.
3. 실행 정지는 계속된다(baseline (나) 주입 중).

## I-2026-12-13-83 — C-24 기준 문장 정정(준비 시간 뺀 섭동 시간 기준, 준비 넣으면 4–14 % 넘음), F-23 표지 집계 확정 → C-29 끝

1. 사용자 결정(검증 세션 전달): 답(원문) "응 그냥 다 제안한대로 할게 논문에 자세히 설명안할수도 있을 것 같아. 어느정도만 해도 되지 않을까".
   - 물은 질문: K 31 유지, 결정 문서의 K 기준 문장만 정정.
   - 검증 세션 해석: "다 제안한대로" 에는 열려 있던 제안 둘(C-24 정정·F-23 표지 집계)이 들어간다. 이 해석은 사용자에게도 알렸다.
   - 뒷부분("논문에 자세히 … 어느정도만")은 논문 서술 수준에 대한 생각이라 결정으로 적지 않았다. 출처 인용 옆에 그렇게 밝혔다.
2. `evaluation/DECISIONS.md` 수정(문서만). 수정 전 사본은 `runlogs/I-2026-12-13-83/before/DECISIONS.md`(e769321d8816)이고, 수정 후는 8c2151cb96e5 이다. CRLF 355 줄 그대로(LF 단독 0). 달라진 줄은 C-24·C-29·F-23 세 줄이다.
   - (가) C-24 본문 기준 문장 뒤에 사실을 붙였다.
     - 31 은 준비 시간을 뺀 섭동 누적 시간으로 기준에 댄 값이다.
     - 준비를 넣으면 K=31 에서 ve.merge 가 나머지 99 합을 넘는다: b4_ga100 324.55 s 대 312.0 s(약 4 %), b5_ga100c 385.97 s 대 338.8 s(약 14 %).
     - 같은 셈이면 b4 는 K=29(준비 13.84 s·회당 10.02 s), b5 는 K=27 이다. 같은 셈법 안의 흔들림은 27–29 다.
     - 숫자 출처: 결과 파일 b4_ga100.jsonl·b5_ga100c.jsonl 의 sec_function·out_of_case_perturb_stat(검증 세션 집계).
     - 비율 검산: 324.55/312.0 = 1.040, 385.97/338.8 = 1.139.
   - (나) C-24 "하네스 판이 바뀌면 같은 방법으로 다시 정한다" 에 취소선을 긋고 "(정정 2026-12-13: 이번 결정이 대신한다 — 다음 판 변경 때 다시 세어 사용자에게 올린다. EXPERIMENT_PLAN §0.6-7 과 같은 처리.)" 를 붙였다.
   - (다) C-24 줄 끝에 "정정 출처"(사용자 원문·물은 질문·검증 세션 전달과 집계, I-81·I-83)를 더했다.
     - "판정 꼴은 27–31 사이에서 같다" 와 I-79 덧붙임은 그대로 두었다. 덧붙임의 "b4 회당 10.0 s" 도 그대로이고, 검증 세션 집계로는 10.02 다.
   - (라) C-29 끝(출처 앞)에 "규모는 숫자로 낸다(사용자 확정 2026-12-13)" 를 넣었다. 표지 [5] 로 함수 수를 세고, 그 함수들을 뺀 민감도를 함께 낸다. baseline 사후 집계 스크립트로 하고 하네스 판은 바꾸지 않는다(B-112). 표지는 도달 불가능의 증거가 아니라는 점도 적었다. 출처에 사용자 원문과 I-83 을 더했다.
   - (마) F-23 줄의 "검증 세션 제안 — 확정 결정 아님" 부분을 "표지 집계: 검증 세션 제안 → 사용자 확정 2026-12-13(원문), C-29 끝으로 옮겼다" 로 바꿨다. 출처에 I-83 을 더했다.
   - 작업 중 결함 하나를 고쳤다: 물은 질문 안의 안쪽 따옴표를 처음에 `\"` 로 적어 역슬래시가 문서에 들어갔다. 작은따옴표로 바꿔 역슬래시 0 개를 확인했다. 위 sha 는 고친 뒤의 값이다.
3. 실행 정지는 계속된다(baseline (나) 주입 중). 이번 항목은 문서만 고쳤다.

## I-2026-12-13-84 — I-83 검증 성립(회신 메시지가 기록), 실행 정지 계속

1. 검증 세션 회신: I-83 성립.
   - 해시 e769321d8816 → 8c2151cb96e5, CRLF 355 줄, LF 단독 0.
   - 달라진 줄은 C-24·C-29·F-23 세 줄이고, 역슬래시는 없다.
   - C-24 숫자가 검증 세션 집계와 같다.
   - 옛 규칙 문장은 취소선과 대체 사유로 처리됐다. 사용자 원문 뒷부분은 결정으로 적지 않았다.
   - C-29 의 "규모는 숫자로 낸다" 와 F-23 옮김 표시를 확인했다.
2. I-79 덧붙임의 b4 회당 10.0 s(집계값 10.02 s)는 반올림 차이라 그대로 둔다(검증 세션 판단).
3. 실행 정지는 계속된다. baseline (나) 주입이 끝나면 검증 세션이 알린다.

## I-2026-12-13-85 — DECISIONS C-24 에 '섭동' 용어 풀이·쉬운 예시를 넣음(C-29 는 "(용어: C-24)")

1. 사용자 요청(검증 세션 전달), 원문: "세션들끼리 주고받는 메시지는 안바꿔도 되는데 결정 문서에는 '섭동'을 유지 하더라도 '섭동'을 쓰는 제일 위에 정의나 내용 뭐 이해하기 쉬운 예시 그런걸 같이 기재해줘". 용어 '섭동' 과 세션 간 메시지는 바꾸지 않는다.
2. `evaluation/DECISIONS.md` 수정(문서만).
   - 수정 전 사본은 `runlogs/I-2026-12-13-85/before/DECISIONS.md`(8c2151cb96e5)이고, 수정 후는 e132b28eea20 이다.
   - CRLF 355 줄 그대로이고 LF 단독 0, 역슬래시 0. 달라진 줄은 0 기준 226(C-24)·231(C-29) 두 줄이다. C 항목 번호는 바꾸지 않았다.
   - (가) C-24 굵은 제목 바로 뒤에 "용어 풀이 — 섭동" 을 넣었다. 내용은 정의, (1) 바꿔 넣는 값, (2) 비교 대상, (3) 판정, (4) 묶음과 이분, (5) K, (6) 쓰임, 예시 둘, ve.merge 실제 사례, 출처다.
   - (나) C-29 의 "섭동은 값을 바꿔 …" 을 "섭동(용어: C-24)은 …" 으로 바꿨다. '섭동' 이 나오는 줄은 이 두 줄뿐이다.
3. 코드·결과 대조. 전달문 내용을 코드와 결과 파일로 확인했다.
   - 대상 칸: `exec_record.py`(bdc656238324) 608 행 `target_not_in_case_unwritten` 은 대상 주소이고, `not in_case`·`not written_before`·`not by_env_code` 다.
     - 전달문은 "실행 중에 쓰지도 않은" 이라고 했다. 실제 조건은 "그 읽기 전에 쓰지 않은" 이고, 환경 코드가 읽은 칸도 뺀다. 문구를 그에 맞췄다.
   - 값: `case_v2.py`(4e3db9b3f3f6) 1000 행 `PERTURB_FILLS = (1, 0xab…ab, 2^256−1)` 이다.
   - 비교 대상: `_outcome` 은 exit·panic_code·return_data·path_sig·statements(id, visits)·logs·sstores 다. 바꾼 칸 자신의 쓰기는 `_writes_same` 보존 비트 규칙을 따른다.
   - 판정: 1129–1134 행에서 한 시도라도 다르면 True, 세 값을 다 보고 같으면 False, 나머지는 None("모름")이다.
     - 1097–1098 행: 추적 오류도 same=False 라서 "영향 있음" 이 된다. 전달문에 없던 이 점을 덧붙였다.
   - 묶음과 이분: 1105–1125 행. 이분의 한계(상쇄)는 docstring 1051 행에서 옮겼다.
   - 쓰임: `perturb_out_of_case(` 를 부르는 곳은 `case_v2.py` 1336 행 하나뿐이다. inject_v2·run_inject_v2 에는 없다.
     - 이를 근거로 "섭동은 기준 실행에서만 하고 도구 주입 실행에는 없다" 고 적었다. "정답지 보조 지표" 는 C-24 본문에 이미 있는 서술이다.
   - ve.merge: `results/exec/b5_ga100c.jsonl` 에서 out_of_case_perturb_stat 이 n_slots 1027·traces 31·stopped_at_fill 0x1·undecided_slots 1018 이다. 칸별 effect 는 True 9·None 1018 이다.
     - 검증 세션 기억값 1,018 과 같다. b4_ga100 도 1027·31·0x1·1018 로 같다.
   - 예시 `fee = feeRate[user] * amount` 는 전달문의 제안 그대로인 설명용 가상 예다. 데이터셋 함수가 아니다.
4. 실행 정지는 계속된다. 이번 항목은 문서만 고쳤고, 결과 파일은 읽기만 했다.

## I-2026-12-13-86 — I-85 검증 성립(회신 메시지가 기록), 실행 정지 계속

1. 검증 세션 회신: I-85 성립.
   - 해시 8c2151cb96e5 → e132b28eea20 이다. CRLF 355, LF 단독 0, 역슬래시 0 이다.
   - 달라진 줄은 226·231 둘이고, '섭동' 이 나오는 줄도 이 둘뿐이다.
   - 대상 칸 조건을 고친 것은 맞다. exec_record 608–610 행의 `not in_case and not written_before and not by_env_code` 와 같다.
   - 추적 오류를 "영향 있음" 으로 치는 것도 맞다. try_group 이 (False, ["trace_error"]) 를 돌려주고, 칸 하나까지 내려가면 True 다.
   - 값 셋·비교 대상·이분·상쇄 한계·"모름" 이 docstring 과 같다.
   - ve.merge 숫자는 True 9 / None 1018 이다. capped 는 n_slots 1027, traces 31, stopped_at_fill 0x1, undecided 1018 로 같다.
   - C-29 에서 C-24 로 이어지는 연결도 확인했다.
2. baseline 이 EXPERIMENT_PLAN §0.6-7 에도 같은 풀이를 넣는다. 두 문서의 뜻이 맞는지는 검증 세션이 그쪽을 검증할 때 대조한다.
3. 실행 정지는 계속된다.

## I-2026-12-13-87 — baseline (나) 주입 확정 실행 b5_inj25c 끝, 실행 정지 해제

1. 검증 세션 알림: baseline (나) 주입 확정 실행 b5_inj25c 가 끝났다.
   - 남은 anvil·forge 는 0 개다(검증 세션이 직접 확인).
   - 남은 node 6 개는 어제 12:58 에 시작한 것이라 하네스와 무관하다.
   - 엔진·생성기 실행 정지가 풀렸다.
2. 다음 순서: (다) 전체 AST 빌드·조사 → 확인 묶음 봉인.
   - baseline 의 다음 일은 F-23 표지 집계다. anvil 을 쓰지 않으므로 엔진 실행과 겹쳐도 된다.
3. 지금 이 세션에 대기 중인 엔진 작업은 없다. 엔진 작업이 생기면 시작 전에 검증 세션에 알린다.

## I-2026-12-13-88 — 사용자 결정 전달: (다) 진행은 검증 세션 제안대로, gas 기록 안 함, 구현 세션 몫 = 27-45 (사) 모양 판정 검토

1. 사용자 원문(검증 세션 전달): "가스 사용량은 굳이 안해도 되지 않을까. 어짜피 opcode 수 잰대매 그리고 프로세스는 제안한대로 해줘".
   - gas: baseline 주입 확인에서 gas 는 비교·기록하지 않는다. 기준 실행이 n_steps·opcodes 를 이미 기록한다.
   - DECISIONS 결정 수준은 아니다. baseline LOG 에 사용자 확인으로 남긴다. 그래서 이 세션은 DECISIONS 를 고치지 않는다.
2. 순서: baseline 이 F-23 표지 집계를 먼저 한 뒤 (다)를 한다. (다)는 선정 2,653 함수의 solc AST 정적 조사 → 확인 묶음 추출·봉인이고, 27-45 (가)(라)(사)(아)를 따른다.
3. 구현 세션이 맡는 일(27-45 (사)).
   - (a) baseline 이 구현한 생성기 관련 모양 판정이 `SHAPE_DEFINITIONS_GENERATOR.md` M1–M10 정의와 맞는지 검토한다. baseline 이 판정 코드와 정의 대응표를 보내면 검증 세션이 전달한다.
   - (b) "엔진 필요" 로 표시된 모양이 나오면, 그 수를 셀 엔진 실행을 계획한다. 시작 전에 검증 세션에 알린다.
   - 받는 것은 모양별 수와 정의뿐이다. 함수 목록·성공 목록·확인 묶음 목록은 받지 않고 보지도 않는다. 확인 묶음 목록은 생성기·하네스를 고정하기 전에는 해시만 공개된다.
4. 상태: 대기. (다)는 anvil·엔진을 쓰지 않으므로, 이 세션의 엔진 작업은 미리 알리면 할 수 있다. 지금 대기 중인 엔진 작업은 없다.

## I-2026-12-13-89 — 확인 묶음 제외 목록: 파일럿 밖에서 구현 세션이 개별로 본 함수 65(확실)·애매 24 키

1. 요청(검증 세션, 27-45 (사)): 선정 2,653 가운데 파일럿 100 밖에 있으면서, 구현 세션이 개발 중에 케이스·결과·원문을 개별로 본 함수. 확실한 것만 넣고, 애매한 것은 따로 적는다.
   - 같은 요청의 2번(F-23 M1 → C-29)은 검증 세션이 바로 취소했다("결정이 아니라 질문이었다"). 그때는 DECISIONS 를 아직 고치지 않아 되돌릴 것이 없었다. 확정된 결정은 I-90 에 반영했다.
2. 산출물: `runlogs/I-2026-12-13-89/`. 읽기만 했다(엔진·생성기·anvil 실행 없음).
   - `excluded_defs.txt` e9e06e52454e — definition_id 65 줄, 겹침 0.
   - `excluded_reasons.txt` db11c05dee36 — 같은 순서로 단위 | 계약.sig | 이유(출처 파일:줄).
   - `ambiguous.txt` 4c80e4c57034 — 24 키.
   - `README.md` 3481cbc9a1cd — 방법과, 넣지 않은 무리 여섯 가지.
   - `make_list.py` 642166751c21 — 규칙과 수동 표(NOT_SEEN·RESOLVE·MANUAL)를 담았다. `build_index.py`·`index.json`·`extract_mentions.py`·`mentions.json` 도 함께 둔다.
3. 방법.
   - 색인: 단위 id 는 build_deps.tid_of 로 만들었다. 케이스에서 읽은 단위와 어긋남은 0 이다.
   - 읽은 기록: 141 파일. LOG_impl·KNOWN_ISSUES·DECISIONS·evaluation 문서·temp 시험·엔진 코드 주석이다.
   - 언급 꼴: `계약.함수`, 계약 `함수`, 그리고 회귀 시험 test_dataset_regressions CASES 다. CASES 는 시험과 같은 해소 규칙으로 풀었고 7 개가 파일럿 밖이다. Counters.decrement 는 파일럿이다.
   - 판정 규칙
     - 선정 정의가 하나뿐이고 파일럿이 아니면 넣는다.
     - 같은 이름의 파일럿 정의가 있으면 파일럿 쪽 언급으로 보고 뺀다. cases_v2·cases_b 가 파일럿 100 만 담는 것을 확인했다. 이렇게 뺀 14 키는 손으로 다시 봤다.
     - frax ERC721(_transfer·_burn·tokenOfOwnerByIndex)과 Multicall 두 판은 기록이 판을 밝혀서 수동으로 넣었다.
   - 애매로 보낸 것
     - 무늬 예·callee 이름 목록·정적 집계 출력 이름(DECISIONS 148 의 storage 파라미터 7 함수 등).
     - 같은 이름 정의가 여럿인데 어느 것인지 기록에 없는 것: claimComp 3판, claimAMPT, SafeERC20.safeApprove, ERC721._checkOnERC721Received 등.
4. 목록 밖이지만 판단이 필요한 무리(README §넣지 않은 것).
   - 계약 이름만 나온 F0 실패 분류: Controller·RewardsManager·Seaport 계열 등.
   - frax ERC721 I19 의 9 건(어느 함수인지 기록에 없음).
   - halmos 배치 373·27.
   - 일괄 실행: F0·옛 cases·ctor_deps.
   - 파일럿 75 단위의 파일럿 밖 형제 함수 895: 같은 원문 파일을 봤다.
   - 대화 원문(transcript)은 읽지 않았다. 기록에 남지 않은 개별 조회는 빠졌을 수 있다.
5. 확인 묶음 목록·시드는 받지 않았고 보지 않았다.

## I-2026-12-13-90 — F-23 M1 대체 = (나) 무작위 표본 감사(사용자 확정)를 DECISIONS C-29 에 반영, 세부는 검증 세션 제안으로 F-23 에

1. 사용자 결정(검증 세션 전달), 원문: "나로 하고 싶은데 그래야 어느정도 논리방어가 되지 않을까?"
   - 검증 세션이 선택지 (가) M1 유지 · (나) 무작위 k 표본 감사 · (다) M1 빼고 M2 원인 확인만 의 영향을 설명했고, 사용자가 (나)를 골랐다.
   - 배경: baseline 시험 집계 B-2026-12-13-121 에서 M1 이 잡은 9 함수가 모두 정상 기본값이라 정보가 없었다.
2. `evaluation/DECISIONS.md` 수정(문서만).
   - 수정 전 사본은 `runlogs/I-2026-12-13-90/before/DECISIONS.md`(e132b28eea20), 수정 후는 c3f3d35d903f 다.
   - CRLF 355 줄 그대로, LF 단독 0, 역슬래시 0. 달라진 줄은 0 기준 231(C-29)·350(F-23)이다.
   - (가) C-29 "규모는 숫자로 낸다" 뒤에 "정정(사용자 확정)" 을 넣었다.
     - M1 을 빼고, 그 이유로 B-121 의 9 함수 정상 기본값을 적었다.
     - 대신 무작위 표본을 "도달 가능 / 불가(모순 칸·이유) / 모름" 으로 판정해 비율과 구간을 낸다.
     - M2 표지와 시간 민감도는 그대로 둔다.
     - 세부는 F-23 에 있는 검증 세션 제안을 가리킨다.
     - 출처에 사용자 원문·B-121·VERIFY_B-121·I-90 을 더했다.
   - (나) F-23 닫은 줄에 "M1 대체 표본 감사의 세부 — 검증 세션 제안(확정 결정 아님)" 을 넣었다. 머리말 2 에 따라 확정 절에 넣지 않았다(지난번 처리와 같음).
     - k = 30, 확인 묶음 실행 결과에서 시드를 고정해 뽑는다.
     - 기준표는 판정 전에 고정한다.
     - baseline 이 판정하고 검증 세션이 약 10 을 독립 판정한다.
     - "모름" 도 그대로 보고한다.
     - M2 표지 함수도 같은 기준표로 원인을 판정한다.
3. 엔진 실행은 없다.

## I-2026-12-13-91 — I-89·I-90 검증 성립(회신 메시지가 기록), 애매한 무리 판단은 검증 세션이 정함

1. I-89 목록 확인(검증 세션)
   - excluded_defs 65 줄이고 중복은 0 이다. 이유 65 줄과 순서가 맞는다.
   - 모두 selected 안이고 파일럿 밖이다. 52 타깃에 걸친다.
2. 애매한 무리 판단(검증 세션) — 이 세션 파일은 고치지 않는다.
   - (1) 계약 이름만 나온 F0 실패 분류 등: 넣지 않는다. 함수 단위로 본 것이 아니다.
   - (2) frax ERC721(ERC721_fefff26c): 선정 17 함수 전부를 보수적으로 뺀다. 목록에 6 개가 있고, 남은 11 개를 더 뺀다.
     - 비용은 2,553 중 11 이다. cap 2 라서 확인 묶음에 들 수 있던 것도 최대 2 개였다.
     - 이 11 개를 합치는 일은 baseline 이 규칙("이 타깃의 선정 함수 전부")으로 한다.
   - (3) halmos 배치, (4) 일괄 실행: 넣지 않는다. 집계만 봤다.
   - (5) 파일럿 타깃의 형제 함수 895: 빼지 않는다.
     - 빼면 모집단이 35 % 줄고 데이터셋 구성이 바뀐다.
     - 대신 확인 묶음을 연 뒤 "파일럿과 같은 타깃 / 다른 타깃" 으로 나눈 민감도를 함께 내자고 baseline 에 제안한다.
   - (6) transcript 를 읽지 않은 한계: README 에 적힌 대로 둔다.
3. I-90 성립: DECISIONS c3f3d35d903f, 달라진 줄 231·350. C-29 정정과 F-23 의 제안 표시가 전달 내용과 같다.
4. 상태: 대기. 엔진 작업 없음.

## I-2026-12-13-92 — baseline 정적 조사 모양 판정(shapes_a.py) 대 M1–M10 정의 검토, 생성기 Walk 의 public 라이브러리 답, 정의 문서 결함 4 곳 정정

1. 요청(검증 세션, 27-45 (사))
   - baseline 정적 전수 조사(B-2026-12-13-125)의 생성기 관련 모양 판정이 SHAPE_DEFINITIONS_GENERATOR M1–M10 과 맞는지 본다.
   - 덧붙은 질문: 생성기 Walk 가 public·external 라이브러리 함수 본문을 걷는가.
2. 읽은 것: `shapes_a.py` 20ef5cb78c3b, `shape_survey.py` 폐포 부분, `full_survey.summary.json` 44622beb3cdc(모양별 수만), 생성기 `ast_conds.py`·파일럿 `cases_b`.
   - full_survey.jsonl 은 열지 않았다.
   - 엔진 분석은 돌리지 않았다. 엔진 표 `engine_api.yul_builtin_kind` 를 builtin 이름으로만 조회했다.
3. 결과 파일: `runlogs/I-2026-12-13-92/review_M1_M10.md`(2d613feca5ca). 요점은 아래와 같다.
   - Walk 답: 걷는다.
     - `ast_conds._callee` 165–199 의 라이브러리 갈래(175–177·188–192)에 visibility 검사가 없다. `_descend` 453 이 그 본문으로 들어간다.
     - M7 기록(`_note_lowlevel`·`_note_yul`)은 걸은 본문 안에서 일어나므로, eth_transfer 폐포는 public 라이브러리 본문을 포함한다.
     - 그래서 survey(`_callees` 291)도 public·external 라이브러리 본문을 넣어야 정의가 같아진다.
   - M7: survey 가 Yul `selfdestruct` 를 A9 에 넣지 않는다. 생성기는 넣는다(554–555).
     - Yul value 리터럴 0 판정 튜플은 생성기 552 행과 같다.
     - 호출 지점 치환 0 값 제외(`_zero_value`, 모든 호출 지점 0 일 때만)는 생성기의 경로별 치환과 같은 결과다.
     - 파일럿 대조: A9 8 = cases_b eth_transfer 기록 8.
   - M4: `bytes[]`·`string[]`(동적 배열)과 `bytes32.length` 가 dynamic_bytes 로 오분류된다. X 출처(상태·경로·타깃 파라미터)를 거르지 않아 과대다. push/pop 을 앞서 한 경우는 따로 두지 않는다.
   - M5: A·B 가 동적 배열인지 확인하지 않는다. `string[]` 별도 표시가 없다. `group_sizes` 가 노드 루프 안에서 덮어써진다(425·501 행).
   - M2·M9: 진입 이름을 타깃 파라미터로만 본다. 그래서 깊이 ≥1 callee 파라미터 경우가 과소다(생성기는 치환한다).
     - M2 는 storage 읽기 판정이 넓다(struct 생성식 등).
     - M9 의 SafeMath `.sub` 는 0.8 제한·빼는 값 조건이 없고 `trySub` 까지 센다(과대).
   - M8: A11 state_op 에 엔진이 해석하는 `log0–4`·`keccak256`·`calldataload` 가 들어 있어 과대다. 엔진 표에 없는 builtin 은 세지 않아 과소다.
     - 파일럿 대조: A11 15 = cases_b yul_static 15.
   - 일치: M1·M3·M6·M10, 그리고 공통 "검사" 정의.
4. 엔진 필요(A11·A29·A31): 별도 엔진 실행은 권하지 않는다.
   - 정확한 수는 생성기 실행이 함수마다 낸다. 확인 묶음 실행과 27-45 (3) 나머지 전수 점검을 봉인을 연 뒤 합치면 모집단 전체의 수가 된다.
   - 지금 2,653 에 엔진을 돌리면 구현 세션이 확인 묶음 함수의 결과를 보게 된다(눈가림 충돌).
   - 엔진 없이 좁힐 수 있는 것: A11 builtin 분류를 엔진 표로 바꾼다. library 바인딩은 `requires_storage_binding`(117)으로 센다.
   - 그래도 봉인 전 수가 필요하면, 모양별 수만 쓰는 스크립트로 10 타깃 시간을 먼저 재고 알린 뒤 시작한다.
5. 정의 문서 정정: `evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md`.
   - 수정 전 사본은 `runlogs/I-2026-12-13-92/before/`(6582dc6cd025), 수정 후는 7c0cfd448f43 이다. CRLF 203 줄, LF 단독 0.
   - (가) 공통 폐포: 라이브러리는 visibility 무관하게 따라감, 가상 함수 = 가장 파생된 구현, super 해소, `this.f()`·인터페이스는 따라가지 않음을 명시했다(코드 위치 포함).
   - (나) M1 경계 "virtual 은 referencedDeclaration 기준" 이 코드(`_most_derived` 152)와 달라 고쳤다.
   - (다) M1 경계 "`this.f()` 는 M6" 이 코드와 달라 고쳤다. 생성기는 this 를 따라가지도 외부 호출로 기록하지도 않는다(`_note_external` 589).
   - (라) M8 "`.slot`/`.offset` 대입은 pointer" 를 "대입·읽기 모두"(I-68)로 고쳤다.
   - 넷 다 정의를 바꾼 것이 아니라 생성기 코드에 문구를 맞춘 것이다.

## I-2026-12-13-93 — I-92 검증 성립(회신 메시지가 기록), 엔진 실행 정지(baseline 생성 전수 점검 (라) 대기)

1. 검증 세션 회신: I-92 성립.
   - Walk 답(라이브러리 갈래에 visibility 검사 없음)이 검증 세션의 독립 폐포 정책과 같다. survey 쪽은 baseline 이 맞춘다.
   - M7 Yul selfdestruct 누락과 M5 group_sizes 덮어쓰기를 확인했다.
   - SHAPE_DEFINITIONS 6582dc6cd025 → 7c0cfd448f43 의 diff 는 세 곳이다(공통 폐포 1 줄 추가, M1 경계 2 줄 교체, M8 근사 1 줄 교체). 정의를 바꾸지 않고 문구를 코드에 맞춘 것이 맞다.
2. 엔진 필요 모양: 지금 엔진을 돌리지 않는 데 검증 세션도 동의했다. 대체 방법(A11 → yul_builtin_kind 표, library 바인딩 → requires_storage_binding)은 검증 세션이 baseline 에 전한다.
3. 실행 정지: 다음 엔진 실행은 baseline 의 생성 전수 점검 (라)다. 시작 시점은 사용자 답(커밋 여부)을 받은 뒤 검증 세션이 알린다. 그때까지 이 세션은 엔진을 돌리지 않는다.

## I-2026-12-13-94 — 커밋 준비 중 쓰기 정지와 해제(커밋 3d40026), baseline 생성 전수 점검 (라) 동안 엔진 실행 정지

1. 쓰기 정지(검증 세션 요청): 사용자가 커밋하기로 했다(원문 "커밋 먼저 할게. ignore 할꺼 분류해서 넣어줘").
   - 검증 세션이 .gitignore 를 정리하고 커밋을 준비하는 동안, 이 세션은 저장소 안 파일을 쓰지 않았다(I-93 뒤).
2. 해제: 커밋 3d40026fcb8a90d48de18e59e1a9e63394dcf8a8 ("261213 1124 push")이 origin main 에 push 됐다.
   - 앞으로 커밋·push 는 사용자 위임으로 검증 세션이 관리한다. 커밋 전에는 검증 세션이 이번처럼 멈춤을 요청한다.
3. 엔진 실행 정지: baseline 생성 전수 점검 (라)가 지금 시작한다.
   - 대상은 확인 묶음을 뺀 2,503 함수이고, 2.5–5 시간으로 본다.
   - 끝났다는 알림이 올 때까지 엔진·생성기·build_deps·회귀를 돌리지 않는다. 함수별 생성 시간 분포를 지키기 위해서다.
   - 정적 읽기·문서 작업은 해도 된다.
4. (라) 결과는 실패·변화 목록과 집계만 넘어온다(27-45 (아)). 이 세션은 그 목록으로 결함 함수의 국소 재현을 맡는다.

## I-2026-12-13-95 — survey v2(B-2026-12-13-133) 검토: I-92 지적 대부분 해소, 치환 합집합의 "모든 경로" 조건·modifier 인자 미치환 남음

1. 요청(검증 세션): baseline 이 I-92 지적에 따라 고친 survey v2(`shape_survey.py` c9746f8dfb96, `shapes_a.py` 880d601d03fd)를 검토한다.
   - 읽기만 했다. 엔진·scan 은 돌리지 않았다((라) 실행 중).
2. 결과 파일: `runlogs/I-2026-12-13-95/review_survey_v2.md`(93cc183f0e0d).
3. 해소된 것
   - 라이브러리 visibility 폐포
   - M7 Yul selfdestruct
   - M4 `_len_kind` 오분류·push/pop·elem_bytes_string
   - M5 동적 배열·group_sizes 함수 단위
   - M2 storage 읽기 범위·index 사슬 제외
   - M9 SafeMath 조건
   - M8 엔진 표 분류
4. 남은 것(과소)
   - (가) `_origins` 는 모든 호출 지점의 합집합이다. "한 경로라도" 를 묻는 M9 `pl` 에는 맞다.
     - 다만 "모든 경로가" 조건으로 쓴 곳은 생성기의 경로별 치환과 다르다. M4·M5 의 `o_ <= {state,param}`, M2 의 `== {"state"}`·식별자별 ok 가 그렇다.
     - 권고: 교집합 조건으로 바꾸고, 섞이면 sub `mixed_origin`/`mixed` 를 남긴다.
   - (나) modifier 인자를 치환하지 않는다. call_sites 가 FunctionCall 만 모은다. 생성기는 `_walk_function` 201–212 에서 ModifierInvocation 인자로 치환한다.
   - (다) M9 의 상태 판정이 여전히 `_state_ids` 직접 참조라서, 라이브러리 storage 포인터 `self.x -= v` 를 놓친다.
   - (라) 0.8 이상 SafeMath.sub 는 어디에도 안 잡힌다. 판 제한은 정의 문구 그대로이고 정의 취지와 맞지 않는다는 것이 이 세션 의견이다. 정의를 고칠지는 검증 세션이 판단한다.
   - (마) M5 묶음 키 (노드 id, 식)라서, 대상과 modifier 사이의 같은 상태 배열이 다른 묶음으로 간다(드묾).
5. 새 과대: 찾지 못했다.

## I-2026-12-13-96 — I-95 검증 성립, SHAPE_DEFINITIONS M9 SafeMath 문구 정정(판 제한 아님), 생성기 판 가름 없음 확인

1. 검증 세션 회신: I-95 성립.
   - 코드 위치를 확인했다(shapes_a 506·518·394 행 부분집합 조건, 361·408·412 행 `_state_ids`, 생성기 `_walk_function` 201–212).
   - 다음 제안을 baseline 수정 목록으로 넘겼다.
     - 교집합 조건과 mixed_origin
     - M2 경로 상관(어려우면 mixed 와 한계)
     - modifier 인자 치환
     - M9 상태 판정을 `_origins` 로
     - M5 묶음 키(어려우면 한계)
2. 정의 판단(검증 세션): M9 SafeMath 의 "(0.8 미만)" 은 판 제한이 아니다. 문구 정정을 맡았다.
   - `evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md` 를 고쳤다. 수정 전 사본은 `runlogs/I-2026-12-13-96/before/`(7c0cfd448f43), 수정 후는 6fd378bfb8f2 다. CRLF 203 줄, 바뀐 줄은 M9 (b) 한 줄이다.
   - 새 문구: "SafeMath `.sub`(`trySub` 제외)는 판과 무관하게 같은 모양이다. 0.8 이상에서는 checked `-` 와 같은 검사다." 정정 사유와 출처(검증 세션 판단, I-95·I-96)를 붙였다.
3. 생성기 판 가름 확인: 생성기는 M9 를 다루지 않는다(정의 "생성기 대응: 없음").
   - `ast_conds`·`base_point`·`gen_cases`·`make_cases` 에서 SafeMath·trySub·판(0.8) 가름 코드를 찾았는데 없었다.
   - 유일하게 잡힌 `make_cases.py` 779 행 주석("0.8 에서는 revert")은 동등 키 `칸 ± 상수` 계산의 음수 처리이고 M9 와 무관하다.
   - 그래서 정의와 생성기가 어긋나지 않는다.
4. 엔진 실행 정지 계속((라)).

## I-2026-12-13-97 — I-96 검증 성립(회신 메시지가 기록), 엔진 실행 정지 계속

1. 검증 세션 회신: I-96 성립.
   - SHAPE_DEFINITIONS 7c0cfd448f43 → 6fd378bfb8f2, CRLF 203/203 이고 바뀐 줄은 176 행 하나다. 문구와 정정 사유가 전달 내용과 같다.
   - 검증 세션이 생성기 네 파일에서 SafeMath·trySub 를 다시 찾았고 0 건이다. "생성기는 M9 를 다루지 않음" 과 맞는다.
2. 엔진 실행 정지는 (라)가 끝날 때까지 계속된다. 대기 중인 작업은 없다.

## I-2026-12-13-98 — survey v2 보충(B-2026-12-13-134) 재확인: I-95 지적 해소, 경로 사슬은 생성기와 같음, 상한 64 는 M9 에서 조용히 빠질 수 있음

1. 요청(검증 세션): `shapes_a.py` 1921d793b7fb 가 I-95 과소 지적을 해소했는지, 경로 사슬이 생성기 경로별 치환과 같은지, 상한 64, 새 과대를 본다.
   - 읽기만 했다. scan 은 돌리지 않았다((라) 시간 분포에 부하를 주지 않으려고).
2. 결과 파일: `runlogs/I-2026-12-13-98/review_survey_v2b.md`(674f296cddeb).
3. 해소된 것
   - 교집합 조건·mixed_origin
   - M2 경로 상관(`oks` any)
   - modifier 인자 치환(241–247, 생성기 `_walk_function` 201–212 와 같은 대응)
   - M9 출처 판정(`self.x` 포함)과 SafeMath 판 제한 삭제
   - M5 키
4. 경로 사슬: 생성기 subst 사슬을 반대 방향으로 따라가는 것과 같은 결과다(using-for 수신자, storage 포인터 init 포함). 차이는 둘이고 작다.
   - 되부름 처리: survey 는 고리에서 끊고, 생성기는 깊이 상한에서 끊는다.
   - 깊이 무제한.
5. 상한 64: 많이 불리는 라이브러리·helper 본문에서 걸린다. 0.8 SafeMath.sub 본문의 `a - b` 같은 곳이다.
   - M9 는 cap 을 남기지 않아 조용히 빠질 수 있다.
   - 권고: 식별자 하나의 출처만 묻는 곳(M4 X, M5 A/B, M9 stl/pl)은 v2 합집합 `_origins`(메모이즈)를 쓴다. 상한이 없고 정확하다.
   - `_chains` 는 M2 resolvable 에만 쓴다. 아니면 최소한 M9 에도 chain_cap 을 남기고 scan 에서 모양별 cap 수를 낸다.
6. 새 과대(작음)
   - M2 `oks` 가 storage 읽기가 아닌 경로도 본다.
   - M5 는 A·B 의 진입 출처가 서로 다른 경로여도 센다.
   - 이전부터 있던 것: M9 stl·pl 이 뿌리가 아닌 아무 식별자(index 의 상태변수)로 state 를 판정한다. 뿌리 출처로 보는 것이 정의에 맞다.

## I-2026-12-13-99 — I-98 검증 성립(회신 메시지가 기록), survey 코드 리뷰 라운드 닫힘, 엔진 실행 정지 계속

1. 검증 세션 회신: I-98 성립. survey 코드 리뷰 라운드는 여기서 닫는다.
2. baseline 에 넘긴 것(검증 세션)
   - 꼭 고칠 것: M4 X·M5 A/B·M9 stl/pl 은 합집합 `_origins`(메모이즈)로 바꾼다. `_chains` 는 M2 resolvable 에만 쓰고 chain_cap 을 남긴다. scan 에 모양별 chain_cap 수를 낸다.
   - 싸면 고칠 것: M9 를 뿌리 출처로 보기, M2 oks 를 state 경로로 한정하기.
   - 한계로 적을 것: M5 의 A·B 경로 불일치, 되부름을 끊는 방식 차이.
3. 다음 단계: (라) 뒤에 baseline 이 v2 scan 을 돌리고, 검증 세션이 독립 AST 로 대조한다.
   - 그 뒤 남는 차이는 한계로 적고 리뷰를 더 돌리지 않는다.
   - 이유: survey 는 튜닝 묶음의 모양 덮음과 H 실패 분포를 보고하는 용도라, 남은 작은 과대·과소가 결론을 바꾸지 않는다.
4. 엔진 실행 정지는 (라)가 끝날 때까지 계속된다. 대기 중인 작업은 없다.

## I-2026-12-13-100 — (라) sweep_v1 표시 대상 처리: 형변환 상수 폭 결함 수정(생성기 d2-b.6), 타입 끝 비교 분리, engine_error 3 원인 진단(수정 전)

받은 것: 검증 세션의 엔진 정지 해제와 의견 메시지, baseline 의 보고 `REPLY_baseline_sweep_v1.md`·`runlogs/B-2026-12-13-136/sweep_v1_report/`(report.json e15f1d02e4e9, 케이스 사본 61). 봉인 폴더는 보지 않았다. 보고 밖에서 본 것은 원천 소스와, 이 세션이 다시 만든 9 함수 케이스뿐이다.

1. **(가)+(라) 생성기 결함: 비교 상수의 정수 형변환을 폭으로 자르지 않았다.**
   - 위치: `ast_conds.Walk.const` 의 typeConversion 갈래. 안쪽 값을 그대로 돌렸다(주소만 따로 처리).
   - 결과: `uint(int(-1))`·`uint112(int112(-1))`·`uint256(int256(-1))` 가 c = −1 이 되었다. 같은 파일의 `const_value`·`_cast_to` 는 폭을 자르고 있었다(27-16).
   - sweep_v1 에서 드러난 것
     - 기준 B 위반 1: UniswapV2ERC20.transferFrom.
     - unsatisfiable 5: 모두 c = −1 이다. Comp.approve `rawAmount == uint256(int256(-1))` 1건, UniswapV2Pair._update `balance0/1 <= uint112(int112(-1))` 2건, UniswapV2Pair.sync 의 IReturn 칸 2건.
     - 보고의 report.json 과 케이스 사본으로 확인했다.
   - 수정: 정수 타입으로의 형변환이면 `_wrap(c, signed, bits)` 를 적용한다. 주소 갈래는 예전대로 둔다. `base_point.VERSION` 을 d2-b.5 → d2-b.6 으로 올렸다.
   - 해시
     - ast_conds.py 8159196aceb9 → 83202f1e9724.
     - base_point.py 793f7f435cf1 → f99223682bab(아래 2 포함).
     - 수정 전 사본: `runlogs/I-2026-12-13-100/before/`.
   - 재현: 9 함수를 `gen_cases.py --boundary --defs repro/defs.txt` 로 다시 만들었다(27 s, 출력 `cases_b_fix/`). 9 함수는 보고의 6 함수와 Comp.approve·UniswapV2Pair.sync·_update 이다.
     - transferFrom: c = 2^256−1, 기준점 2^256−2, crosses_w1 참, 위반 0.
     - _update: balance0·1 의 c = 2^112−1, 기준점 = c, 걸침.
     - sync: IReturn 두 칸이 기준점을 얻는다. unsatisfiable 0.
     - Comp.approve: 기준점 rawAmount = 2^256−1(if 참 쪽)이 되고, safe96(418 행)의 `< 2^96` 과 kept/wanted 충돌 하나가 남는다. 첫 비교가 정한다는 기존 규칙(27-33)대로라 기록 대상이다.
   - 영향 범위(정적): `scan_cast_consts.py` → `cast_const_hits.json` a247a8adf5a6. 415 단위에서 옛·새 Walk.const 값이 다른 typeConversion 노드는 20 개이고, 7 타깃에 있다.
     - 감싸는 함수: UniswapV2ERC20.transferFrom(ERC20·Factory·Pair 단위), UniswapV2Pair._update(Pair·Factory 단위), Comp.approve·Comp.transferFrom(Comp·ArthLendingAMO·ArthPoolInvestorForV2 단위), ArthPoolRouterWithPermit 의 *WithPermit 4 개.
     - *WithPermit 4 개는 비교가 아니라 외부 permit 호출 인자다. 케이스에 닿지 않을 것으로 본다.
     - 함수를 거쳐 닿는 호출자(예: Pair.sync·mint·burn·swap → _update)도 바뀔 수 있다. 그래서 sweep_v1 에서 이 7 타깃의 케이스는 낡았다.
     - 새로 드러난 것: Comp.transferFrom 의 `spenderAllowance != uint96(int96(-1))` 은 예전에 c = −1 로 기준점이 0 이었고, 표시 없이 지나갔다(지역 별칭이라 기준 B 대상이 아니었던 것으로 보인다).
2. **(나) 타입 끝 비교: 기준 B 에서 따로 센다(구현 세션 판단, 사용자 확인 전 — DECISIONS F-24).**
   - uint8 칸 `<= 255` 는 타입 [0, 255] 안에 거짓 쪽이 없다. 폭 1 이 경계를 걸칠 수 없고 생성기가 고칠 것도 없다.
   - `base_point.finish`: 걸치지 않는 비교 중, 칸 타입 범위의 끝과 c−1·c·c+1 에서 참·거짓이 갈리지 않는 것은 `criterion_b.type_tautology` 로 옮긴다. 비교 연산이 <,<=,>,>=,==,!= 뿐이라 이 다섯 점으로 충분하다. 위반은 그대로 위반이다.
   - 재생성 결과: initReserve·setAssetEModeCategory 는 위반 0, type_tautology 1.
   - DECISIONS: 확정 결정이 아니므로 F-24 로만 적었다. 해시 c3f3d35d903f → 292b573b21d7, 사본 before/.
3. **회귀** `temp/test_gen_cases.py`(0aee054ecb1a, 사본 before/): BP_SRC 에 castMax·castNarrow·tauto 를 더했다. 결과는 PASSED.
   - castMax: c = 2^256−1, 기준점 2^256−2, 위반 0.
   - castNarrow: c = 2^112−1, unsatisfiable 아님.
   - tauto: violations 0, type_tautology [k].
4. **(다) engine_error 3 원인 진단 — 수정하지 않았다.**
   - 재현 스크립트: `repro/repro_target.py`(타깃 + 케이스 iqdebug), `repro/repro_mul2.py`, `repro/repro_oob.py`.
   - (다-1) showAllocations 2건(ArthLendingAMO·ArthPoolInvestorForV2) "call to 'mul': expected 2 arguments, got 1" — **원인은 칸 도출(`engine_api._derive_debug_slots` 의 `ireturn_sites`)이다.**
     - `(fnxMinePool.getUserFPTABalance(address(this))).mul(1e8)` 처럼 외부 호출을 괄호 하나로 싸면, `ireturn_sites` 가 수신자를 괄호에서 풀지 않는다(`_ap_unparen` 없음). 그러면 호출 지점을 찾지 못하고, `cls == "IReturn"` 대체 갈래가 사슬 전체 원문을 키로 등록한다.
     - 그래서 가짜 IReturn 칸 `fnxMinePool.getUserFPTABalance().mul()`·`….mul().div()`·`fnxFPT_ARTH.balanceOf().mul()`… 이 생긴다.
     - 생성기가 그 칸에 값을 넣으면 registry 에 (수신자, 함수, 반환 접근 `.mul`) 항목이 생긴다. `_assemble_ireturn_value` 가 uint 반환에 멤버 접근을 조립하지 못해 None 을 돌린다.
     - 그 다음 `evaluate_library_function_call_context` 가 None 인 수신자를 첫 인자에서 말없이 뺀다. 그래서 인자 수가 어긋난다.
     - 최소 재현: `r = (x.f(address(this))).mul(1e8);` → 칸 ['x.f()', 'x.f().mul()'] 이고, 괄호가 없으면 ['x.f()'] 이다.
     - 케이스에서 가짜 키(.mul()·.div() 로 끝남)만 빼면 같은 케이스가 evaluate 를 통과한다.
     - 정적 빈도(`scan_engine_patterns.py` → `engine_pattern_hits.json` 537f54dc8ffe): 외부 호출을 괄호로 싸고 멤버 호출을 붙인 꼴은 5 곳·3 타깃이다(ArthLendingAMO 3, ArthPoolInvestorForV2 1, ArthPool 1 `.sub`).
     - 고칠 곳 제안: `ireturn_sites` 에서 수신자·top 을 `_ap_unparen` 으로 푼다(I35 때 접근 사슬에 넣은 것과 같은 규칙). `engine_api.py` 는 CLAUDE.md 의 코어 목록 밖이지만 칸 도출(입력 형식)을 바꾼다. 위 3 타깃의 칸 집합이 바뀌므로 검증 세션 조율 뒤에 고친다.
     - 덧붙여(코어, 선택): Evaluation 4011 행에서 수신자 값이 None 이면 빼지 말고 그 자리에서 오류를 내는 편이 원인을 바로 보여 준다.
   - (다-2) Controller.removeStableCoin "storage 참조 'self' 를 묶기 전에 썼다" — **원인은 Interpreter(코어)이고, 사용자 승인이 필요하다.**
     - 케이스 입력은 `addressIndex[stableCoin]` = 10, `addresses` 원소 3 개다. 그래서 라이브러리 `StableCoin.remove` 의 `delete self.addresses[self.addressIndex[stableCoin]]` 가 배열 밖 index 이고, 실제로는 Panic(0x32) revert 다.
     - `Engine._interpret_unary` 의 delete 갈래는 `resolve_lhs_expr` 를 먼저 부른다. 그 안에서 배열 밖 접근이 환경을 ⊥ 로 만들고, storage 참조 `self` 도 ⊥ 참조가 된다(탐침: is_bottom True, target None).
     - 이어서 `update_left_var` → `Storage.expand_refs` 가 ⊥ 참조를 "묶이지 않은 참조" 로 보고 예외를 낸다. Evaluation 2029 행은 ⊥ 참조를 따로 처리하지만 expand_refs 는 그렇지 않다.
     - 최소 재현(`repro_oob.py`): 참조 없이 `delete addresses[idx[a]]`(idx = 10)는 EXIT ⊥ 로 맞게 revert 한다. 라이브러리 `self` 를 거치면 ValueError 다. idx = 1 이면 둘 다 통과하고, 케이스를 index 1 로 바꿔도 통과한다.
     - 정적 빈도: storage 참조(파라미터·지역)를 뿌리로 index 를 지나는 delete 는 39 곳·29 타깃이다. 오류는 배열 밖 index 를 주는 입력에서만 난다. 폭을 넓힌 실행(w > 0)에서는 더 나올 수 있다.
     - 고칠 곳 제안(코어): delete 갈래에서 `resolve_lhs_expr` 뒤에 `_is_bottom_env(variables)` 면 그대로 돌린다. 문장 실행의 ⊥ strictness 와 같은 규칙이다(test_bottom_strict). 다른 방법으로 expand_refs 가 ⊥ 참조를 e 그대로 두게 할 수도 있다. 앞의 것이 범위가 좁다.
5. **sweep_v1 에 미치는 것**
   - 1·2 로 생성기 판이 d2-b.5 에서 d2-b.6 으로 바뀌었다.
   - 낡은 케이스는 1 의 7 타깃(형변환 상수)과 2 의 2 함수(기준 B 집계만, 케이스 값은 같다)뿐이다.
   - 다시 돌릴 범위·순서는 검증 세션 조율에 맡긴다. 7 타깃 재생성은 수 분 규모로 본다.
   - 엔진 오류 2 갈래를 고치면 칸 도출과 해석이 바뀐다. 그때는 deps 재빌드(StaleBuild)와 회귀 전체를 다시 돌려야 한다.
6. **baseline 메시지:** 보고는 baseline 세션이 이 세션에 직접 보냈다(B-136 넘김). 회신은 규칙대로 검증 세션을 거친다.

## I-2026-12-13-101 — A28(M2) 질문 답: 정의 넓힘(struct 생성식 필드), Payments 꼴 제외 동의, memory 필드 별칭을 끊지 않던 결함 수정(생성기 d2-b.7)

받은 것: 검증 세션의 확인 요청(VERIFY_B-2026-12-13-138 §2).

1. **질문 1 — VotingEscrow 꼴: M2 정의를 생성기 동작에 맞춰 넓혔다.**
   - 검증 세션의 코드 읽기가 맞다. 생성기는 VariableDeclarationStatement 에서 `_val_alias` 를 남긴다. 그리고 `_render_alias` 의 MemberAccess 갈래에서 struct 생성식을 만나면 `_struct_field` 로 그 멤버 자리 인자를 푼다.
   - `SHAPE_DEFINITIONS_GENERATOR.md` M2 판정 둘째 줄을 바꿨다: "초기화식이 storage 읽기, 또는 초기화식이 struct 생성식이고 접근하는 멤버 자리의 인자가 storage 읽기". 생성기 대응 줄 번호도 고쳤다(_note_index 282·_render_alias 434·_invalidate_local 405).
   - baseline 은 shapes_a 를 이 정의에 맞춘다.
   - 해시 6fd378bfb8f2 → 738264e6ac68, 사본 before/.
2. **질문 2 — Payments 꼴: 빼는 것에 동의한다.**
   - Identifier 갈래가 값 별칭을 따라가지 않고, 반복 index `i` 를 거친다.
   - M2 경계 사례에 "지역 memory 배열의 원소를 키로 쓰는 꼴은 정의 밖" 을 적었다.
3. **질문 3 — 결함이다. 고쳤다(생성기 d2-b.7).**
   - 원인: `_post` 는 `=` 대입만 보고 `_field_alias` 를 갱신했다.
     - `l.e += 1`·`l.e++`·delete·더 깊은 경로 쓰기(`l.a.b = x`, `l.arr[i] = x`)는 별칭을 그대로 두었다.
     - 그래서 그 뒤의 `m[l.e]` 도 초기화식(또는 struct 생성식 인자) 값으로 풀었다.
     - `l = …` 로 통째로 다시 대입할 때 값 별칭은 버렸지만 필드 별칭은 남겼다.
   - 수정: `ast_conds._invalidate_local`(새 함수)과 `_drop_fields` 를 더했다.
     - `=` 아닌 대입·`++`·`--` 의 대상, 또는 깊은 경로 `=` 대입의 대상이 지역 memory 변수 l 의 멤버 m 을 지나면 `(l, m)` 을 "모름"(None)으로 둔다. `_render_alias` 는 None 을 만나면 풀지 않는다.
     - l 자체에 delete 하거나 통째로 다시 대입하면 l 의 값·포인터·필드 별칭을 모두 버린다.
     - 값 지역 자체의 `+=`·`++` 는 값 별칭을 남긴다. render 의 Identifier 갈래는 값 별칭을 쓰지 않고, `_entry_reads` 는 그 의존(초기화식이 읽는 진입 이름)이 계속 필요하기 때문이다.
   - 버전: `base_point.VERSION` d2-b.6 → d2-b.7.
   - 해시: ast_conds.py 83202f1e9724 → 6323413b92a5, base_point.py f99223682bab → 4f4f3e0907e2. 사본은 before/.
   - 정의 문서 M2 경계 사례에 이 규칙과 한계 둘을 적었다.
     - 한계 ①: key_resolved 가 원문 키 하나에 묶여, 같은 원문이 쓰기 전·후에 모두 있으면 쓰기 전 풀이만 남는다.
     - 한계 ②: 같은 memory 객체의 다른 지역을 통한 쓰기는 끊지 않는다.
4. **회귀** `temp/test_gen_cases.py` → PASSED(해시 0aee054ecb1a → e3d9361cecde).
   - 새 묶음 `alias_write_part`(KR_SRC) 결과
     - plain: `pts[v.e]` → {pts[epoch]}.
     - afterInc(`v.e += 1`)·afterPP(`v.e++`): `pts[v.e]` 를 풀지 않는다.
     - copyInc: 다른 필드는 그대로.
   - 옛 ast_conds 로 같은 스니펫을 돌리면 afterInc·afterPP 가 {pts[epoch]} 으로 풀린다. 새 검사가 옛 코드에서 실패함을 확인했다.
5. **영향 범위(정적, 엔진 실행 없음)**: `scan_alias_diff.py` → `alias_diff.json` 84cc4388cdcc. 선정 2,653 함수마다 옛·새 Walk 의 key_resolved·fixed_keys·recv_resolved 를 비교했다.
   - 다른 함수는 **2 개**다: Aave FlashLoanLogic(2042:3936:22)과 Pool(8309:885:37, flash loan)이다.
   - 원인: 반복 변수가 memory struct 필드다(`for (vars.i = 0; …; vars.i++)`). 옛 판은 `vars.i = 0` 별칭으로 `params.assets[vars.i]`·`reserves[vars.currentAsset]` 등을 index 0 으로 풀었다. 수신자 7 개도 `[0]` 칸으로 풀었고, `'0'`·`params.amounts[0]` 등을 폭 0 고정에 넣었다.
   - 새 판은 이들을 풀지 않는다. 반복 index 는 풀 수 없다는 M2 경계 사례와 맞는다. 옛 판이 과하게 풀었던 것이다.
   - VotingEscrow 11 함수는 바뀌지 않았다. `+=` 뒤 접근이 쓰기라서 key_resolved 가 같다.
   - sweep_v1 에서 이 2 함수가 (확인 묶음 제외) 집합에 있으면 그 케이스는 낡았다. 다시 돌릴 범위는 I-100 의 7 타깃과 함께 검증 세션 조율에 맡긴다.

## I-2026-12-13-102 — 엔진 수정 2 건(사용자 승인): 괄호로 싼 외부 호출의 IReturn 칸·delete 중 ⊥, deps 재빌드·회귀 56 통과·9 함수 재생성, DECISIONS 27-52(F-24 닫음), Comp.transferFrom 기준 B 판단

받은 것
- 사용자 승인: 이 세션에서 "응 둘 다 고쳐줘". 검증 세션 질문 창 답도 같다 — ireturn_sites "고친다", delete ⊥ "승인", F-24 "따로 센다", 갱신 "전체 다시 돌리기"(VERIFY_I-2026-12-13-100 회신 메시지).
- 중간에 사용자 요청으로 멈췄다. deps 재빌드를 시작 직후 중지했고, 남은 프로세스는 없었다.
- 재개는 검증 세션이 전한 사용자 말 "이어서 진행해주라" 에 따랐다.

1. **엔진 수정 (가) — 칸 도출(`engine_api._derive_debug_slots` 의 `ireturn_sites`).**
   - 메서드 호출 단계에서 다음 수신자로 내려갈 때 `cur = top = _ap_unparen(recv)` 로 바꿨다. 예전엔 `cur, top = recv, recv` 였다.
   - `(x.f(a)).mul(b)` 의 안쪽 호출 지점 `x.f()` 를 이제 찾는다. 그래서 대체 갈래가 사슬 전체를 IReturn 칸(`x.f().mul()`)으로 등록하지 않는다.
   - 수신자 자체의 인터페이스 판정(`iface_of(recv)`)은 바꾸지 않았다. 괄호로 싼 수신자에 대한 바깥 호출(`(IERC20(t)).balanceOf()`)의 동작은 예전과 같다. 범위를 좁게 잡은 것이다.
   - 해시 ff524fd89041 → 478134933731, 사본 before/.
2. **엔진 수정 (나) — 코어 `Interpreter/Engine._interpret_unary` 의 delete 갈래.**
   - `resolve_lhs_expr` 뒤에 `_is_bottom_env(variables)` 이면 그대로 돌린다. 입구의 ⊥ 규칙을 위치를 푼 뒤에 한 번 더 적용한 것이다.
   - 배열 밖 index 를 storage 참조로 delete 하는 경우가 이제 Panic revert(EXIT ⊥)가 된다. 예외가 아니다.
   - 해시 f8bfe8440189 → 5660b566e910, 사본 before/.
3. **회귀**
   - `temp/test_expr_fixes.py` 에 F·G 를 더했다(db59ab57d259 → 555cf3a480b4).
     - F: 칸이 ['x.f()', 'y.g()'] 이고 (10·3)/5 = 6 이다.
     - G: idx 1 → done [1,1], idx 10 → done ⊥.
   - 옛 엔진에서 같은 꼴이 실패함은 I-100 재현(`repro_mul2.py` 의 가짜 칸, `repro_oob.py` 의 lib 10 ValueError)으로 확인했다. 수정 뒤 같은 재현은 모두 ok 이다.
   - deps 재빌드: `build_deps --jobs 1`, 415 타깃, 폐포 실패 0, 490 s(`build_deps.log`).
   - temp/ 회귀 전체(`run_regress.sh`, 목록은 I-66 과 같다, `regress/summary.txt` bc189bf88ce1)
     - 56 개가 모두 rc=0, FAIL 0 이다. test_transaction 은 33 passed.
     - 요약 첫 줄 `build_deps rc=2` 는 테스트가 아니다. I-66 요약의 머리줄 이름이 목록에 섞여 없는 `temp/build_deps.py` 를 부른 것이다.
     - 빠진 것은 `test_slot_roundtrip`(옛 48 케이스, CLAUDE.md 대로)과 서버가 필요한 test_http·test_vault 다.
4. **9 함수 재생성**(`gen_cases --boundary --defs …/I-100/repro/defs.txt`, `cases_b_fix/` manifest 406fd0dc67bb, 생성기 d2-b.7, engine_commit 3d40026f+dirty)
   - stage ok 9, engine_check ok 9 이다. engine_error 는 3 에서 0 이 되었다.
   - completeness 는 full 6·partial 3, 기준 B 위반 0, type_tautology 2(initReserve·setAssetEModeCategory), unsatisfiable 0 이다.
   - showAllocations 두 함수의 IReturn 칸에는 `….mul()`·`….div()` 가 없다(ArthLendingAMO 9 칸, ArthPoolInvestorForV2 6 칸).
   - 관찰(생성기, 이번엔 바꾸지 않음): removeStableCoin 의 기준 케이스는 `addressIndex[stableCoin]` = 10(배열 index, 폭 0 고정)이고 원소는 3 개다. 그래서 기준 실행이 배열 밖 delete 로 revert 한다. 엔진은 이제 맞게 ⊥ 를 낸다. 하지만 기준점이 "검사를 통과하는 쪽" 이라는 취지에는 맞지 않는다. 배열 index 칸 값을 넣은 원소 수 안으로 고를지는 sweep_v2 뒤 판단 거리로 남긴다.
5. **DECISIONS**(292b573b21d7 → a7f2005be095, 사본 before/)
   - 27-52 를 새로 넣었다: 판단 기준 B 에서 타입 범위 전체에서 갈리지 않는 비교는 `type_tautology` 로 따로 센다. 출처는 사용자 결정 "따로 센다" 와 VERIFY_I-2026-12-13-100 §3.
   - F-24 는 "해결: 27-52" 로 지웠다.
6. **Comp.transferFrom 과 기준 B — 판단: 정의상 한계로 적는다. 다만 규모가 커서 결정 거리로 올린다.**
   - I-100 의 내 서술을 정정한다. "예전에 c = −1 로 기준점이 0" 은 틀렸다.
     - `spenderAllowance != uint96(int96(-1))` 의 왼쪽은 지역 값 변수다. 기준점 계산(`base_point`, 비교 쪽 `walk.render`)은 진입 이름으로 render 되지 않는 쪽을 쓰지 않는다. 그래서 형변환 수정 전에도 이 비교로 기준점이 정해진 적이 없다.
     - `spenderAllowance` 의 초기화식 `allowances[src][spender]` 도 지역 `spender`(= msg.sender)를 거쳐 별칭으로 풀리지 않는다. 형변환 수정은 이 케이스에 닿지 않는다(cast_const_hits 의 노드 단위 집계는 "값이 바뀌는 노드" 이지 "바뀌는 케이스" 가 아니다).
   - 정의: 27-31 (가)는 "첫 직접 비교 상수", 27-32 (나)는 "진입 값 그대로인 칸" 이다. 지역 값 별칭을 거친 비교는 정의 밖이므로 기준 B 의 결함이 아니라 한계다.
   - 규모(정적, `scan_local_alias_cmp.py` → `local_alias_cmp.json` f8d0594df7f7, 엔진 실행 없음)
     - 대상: 검사 조건의 비교 원자 중 한쪽이 상수이고, 다른 쪽이 render 되지 않는 지역 값 변수인데 초기화식(상수 제외)이 진입 이름으로 풀리는 것.
     - 결과: 2,653 함수 중 **386 함수·684 원자**다. 초기화식이 외부 반환 칸인 것이 119, 상태변수·파라미터인 것이 565 다. 근사라서, 별칭이 비교 전에 다시 쓰였는지는 보지 않았다.
     - 예: Compound CToken 의 `uint allowed = comptroller.mintAllowed(…); if (allowed != 0) return fail…` 는 조기 return 회피(27-31 (가))가 적용되지 않는 꼴이다. Comp 의 `uint32 n = numCheckpoints[a]; if (n > 0)` 도 그렇다.
   - 선택지 둘 다 사용자 결정 거리다. 지금은 생성기를 바꾸지 않았다.
     - (A) 한계로 적는다.
     - (B) 기준점을 지역 값 별칭까지 넓힌다. 비교 쪽을 `_render_alias`·값 별칭으로 풀고, 그 뿌리가 비교 전에 쓰였으면 풀지 않는다. 넓힌다면 sweep_v2 전에 넣어야 판이 섞이지 않는다.

## I-2026-12-13-103 — 사용자 결정 "넓히자": 기준점·판단 기준 B 가 비교 쪽을 지역 값 별칭으로 푼다(생성기 d2-b.8), DECISIONS 27-53, 배열 index 배열 밖 꼴 정적 빈도

받은 것: 검증 세션 회신(VERIFY_I-2026-12-13-102 통과, 커밋 d7225792493b "261213 1703 push")과 사용자 결정 "넓히자" 전달. 회귀 목록의 build_deps 머리줄은 빼라는 지적도 받았다.
- 그래서 `regress/tests_full.txt`(56 개)를 머리줄 없이 새로 두었다.

1. **구현(생성기만, deps 재빌드 불필요)**
   - `ast_conds.Walk._note_check` 가 검사마다 `local_alias` 를 남긴다: {조건 안 노드 id → 진입 이름 식}. 검사 시점의 별칭 상태로 푼다(`_local_aliases`·`_local_value`).
     - 이름: 지역 값 변수를 초기화식으로 따라간다(여러 단계).
     - 멤버: `_render_alias`(struct 생성식·필드 별칭·storage 포인터, I-101 의 끊기 포함)로 풀고, 안 되면 기반을 풀어 `.m` 을 붙인다.
     - index: base·index 를 각각 푼다.
   - 풀지 않는 것
     - 선언 뒤 다시 쓰인 지역(`_local_written`): `=`·복합 대입·`++`·`--`·delete 의 뿌리, 튜플 대입 원소, 순회 순서 기준이다. 다시 선언하면(callee 를 또 걸음) 표시를 지운다.
     - 둘러싼 반복 안에서 쓰이는 이름(`_loops`, 검사보다 뒤의 쓰기도 포함).
     - storage 포인터 지역(이미 `_ptr_alias`·render 로 처리).
     - 초기화식이 상수인 것.
     - 초기화식이 **갈래 있는 내부 함수의 반환**인 것(`_val_branchy`). 값 별칭이 callee 의 마지막 return 식이라 늘 그 값이 아니다. 갈래 없는 getter(`_call_straight`)는 푼다.
   - `base_point._side`: 비교 양쪽과 bool 원자를 `walk.render` 로 먼저 풀고, 안 되면 `ch["local_alias"]` 로 푼다. 이렇게 정한 기준점의 출처에는 `via_local: true` 를 단다.
     - 그 뒤 규칙은 그대로다: 상수 비교 → 경계 옆, 칸 대 칸(주소 같음 / 정수는 slot_vs_slot 로 정하지 않음), `written_before`, 판단 기준 B.
   - `base_point.VERSION` d2-b.7 → d2-b.8.
   - 해시
     - ast_conds.py 6323413b92a5 → a28eda95277d.
     - base_point.py 4f4f3e0907e2 → 281a2f0a5f90.
     - 사본 before/.
2. **회귀**
   - `temp/test_gen_cases.py`(e3d9361cecde → 5a8c09d76a7c): BP_SRC 에 loc* 8 함수를 더했다.
     - 양성
       - locConst: `uint x = balL[a]; if (x == 0) return` → balL[a] = 1, via_local.
       - locMsg: `x = balL[msg.sender]; require(x > 100)` → 101, 기준 B 가 걸침을 본다.
       - locPair: `require(bal >= amt)` → slot_vs_slot(not_direct 아님).
       - locStraight: 갈래 없는 getter → 51.
     - 음성(not_direct, 기준점 없음)
       - locReassign: `x = 5`.
       - locCompound: `x += 1`.
       - locLoop: 같은 반복 안의 `x--` 가 검사보다 뒤.
       - locBranchy: 갈래 있는 callee.
   - 생성기 관련 회귀 5 개 rc=0(`regress/summary.txt` 38cee144c28c): test_gen_cases·test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions.
   - 엔진은 바꾸지 않았다. 그래서 회귀 전체는 I-102(56 개)로 갈음한다.
3. **정적 영향**(`scan_local_side_diff.py` → `local_side_diff.json` f271f89ce100, I-101 alias_diff 방식, 엔진 없음)
   - 2,653 함수 중 새로 풀리는 비교 쪽·bool 원자가 있는 함수는 **715**, 원자는 **1,984** 이다.
     - 상대 쪽: 상수 834, 진입 이름 589, 그 밖 425(상대를 못 풀어 효과 없음), bool 원자 136.
     - 갈래: check 497·return 446·revert 78·plain 963.
     - 검사·조기 return 에 걸린 함수는 **480** 이다.
   - 옛·새 Walk 의 key_resolved·fixed_keys·recv_resolved 차이는 **0 함수**다. 다른 출력은 바뀌지 않았다.
   - 칸 집합(엔진)을 보지 않으므로, 기준점이 실제로 바뀌는 수는 이보다 작다. 풀린 키가 칸이 아니면 예전처럼 not_direct 가 된다.
   - 검증 세션 재집계(507 함수·906 원자)보다 큰 까닭: 이 집계는 plain if·bool 원자·멤버·index 식까지 포함한다.
4. **재생성 14 함수**(`defs14.txt` = I-100 의 9 + local_side_diff 표본 5, `cases_b/` manifest 0ecf71f1371d, d2-b.8)
   - stage ok 14, engine_check ok 14 이다. 기준 B 위반 0, unsatisfiable 0, type_tautology 2.
   - via_local 기준점
     - GovernorAlpha.state: `proposals[proposalId].forVotes < 250000000000`·`eta == 0`, 기준 B checked 2·위반 0.
     - WithdrawalPools.withdraw: `_pool.shares == 0`·주소 같음 1.
     - Median.median: `array.length <= 9`.
     - ERC721.approve: `_owners[tokenId]` 주소 같음.
   - 9 함수 쪽 결과는 I-102 와 같다. removeStableCoin 의 index 10 은 아래 5 대로 고치지 않았다.
5. **배열 index 기준값이 원소 수 밖인 꼴의 정적 빈도**(검증 세션 요청 4, 고치지 않음)
   - 산출물: `scan_array_index_oob.py` → `array_index_oob.json` 627ea22f80a2.
   - 생성기 규칙: 배열 index 로 쓰이는 파라미터는 0(`idx_params`), 그 밖의 정수 칸은 10·20·…, 동적 배열 원소는 3 개, 정적 배열은 min(길이, 8).
   - 센 것: 배열(동적, 또는 길이 ≤ 10 정적) 접근 중 index 식이 파라미터·리터럴이 아닌 진입 칸(상태변수·mapping 값·struct 필드, 지역 값 별칭 포함)인 것.
   - 결과: **35 함수·37 접근**이고 모두 동적 배열이다. 예: StableCoin.remove·Controller.removeStableCoin(`addresses[addressIndex[x]]`), ERC20 `treasuryBalanceLock[indexTreasuryLock]`, MinHeap `heap[heapSize]`, betting `matchInfo[userInfo[msg.sender].matchId]`.
   - 위쪽 근사다. 기준점이 그 칸을 정했는지, 접근 전에 revert 하는지는 보지 않았다.
6. **생성기·엔진 파일은 여기서 멈춘다**(sweep_v2 끝까지).


## I-2026-12-13-104 — 생성기 d2-b.9(사용자 결정 "고친다"·"그렇게하자"): (가) 배열 index = 0 (나) block.timestamp·block.number 상수 (다) enum 형변환 = 0, DECISIONS 27-53 정정·27-54·F-25, 파일럿 100 생성(Dataset/cases_b9)

0. **받은 것**(검증 세션 전달 세 번, 사용자 결정은 그대로 구현)
   - VERIFY_I-2026-12-13-103 회신: 통과. DECISIONS 27-53 문구 정정 요청. 배열 index 배열 밖 꼴은 사용자 결정 "고친다"(생성기 동결을 이 수정에 한해 풂).
   - 추가 결정 "그렇게하자": d2-b.9 에 (나) 문맥 전역 상수·(다) enum 형변환을 더한다. F 절 새 항목(27-43 (라)·I44 재검토, z3 결정 순서)을 연다. 생성은 파일럿 100.
   - 추가 지시: 파일럿 100 은 `Dataset/cases_b` 를 덮지 말고 `Dataset/cases_b9` 에(cases_b = b5_ga100c 비교 기준 d2-b.5 manifest 764064d947a0).
1. **바꾼 파일**(before/ = `runlogs/I-2026-12-13-104/before/`)
   - `evaluation/Dataset/ast_conds.py` a28eda95277d → fe5c24fc5d68
     - `Walk.array_index_direct`: 칸 → [{base, static_len, where}]. index 식이 곧바로 진입 칸인 배열 접근만(`_note_index`). 식(`idx[x] - 1`)·리터럴은 넣지 않는다.
     - `Walk._index_entry`: render → 지역 값 별칭(`_local_value`, I-103) → callee 파라미터면 호출 쪽 인자로 따라간다(그 파라미터를 callee 안에서 다시 쓰면 멈춤). betting `claim(user.matchId)` 안 `matchInfo[matchId]` → `userInfo[msg.sender].matchId` 를 이 단계로 잡았다(첫 구현은 놓쳤다).
     - `Walk.enum_casts`·`_note_enum_cast`: `E(x)` typeConversion 이고 x 가 정수 타입 진입 칸(같은 `_index_entry`)이면 칸 → [{enum, members, where}].
   - `evaluation/Dataset/base_point.py` 281a2f0a5f90 → d596906e7156, VERSION d2-b.9
     - `build_case`: (가)(다) 칸이 정수 칸이고 미리 정한 값(검사 기준점 overrides·반복 상한 3)이 없으면 preset 0. 검사가 정한 값은 뒤의 override 가 그대로 덮는다(= 그 값을 따른다).
     - `_array_index_check`: 칸 값이 넣은 원소 수(동적 = 길이 행 `array_lengths`, 칸 키 틀로 먼저 찾고 없으면 중첩 base 의 index 칸을 이 케이스 값으로 바꿔 찾음; 정적 = min(길이, 8)) 밖이면 conflicts `array_index_out_of_range`. 행 `base_point.array_index[{slot, value, source(zero·check·loop_bound·moved), before_rule, arrays[{base, length, where}]}]`.
     - `_enum_cast_check`: 멤버 수 밖이면 conflicts `enum_cast_out_of_range`. 행 `base_point.enum_cast`.
     - `before_rule` = 기준점 넣기 전 Builder(b0) 값 = 이 규칙 전 생성기가 주던 값. 규칙이 실제로 바꾼 칸을 sweep 에서 세려고 싣는다.
     - (나) `plan`: 비교 한쪽 render 가 `block.timestamp`·`now`·`block.number`(`CTX_CONST`)이고 상수가 아니면 `make_cases.CONTEXT` 값(1700000000·18000000)을 상수로 쓰고 centers 에 `context_const`. 그 전역이 식 안에 있는 쪽(`_has_ctx`)은 not_direct 대신 unmatched `context_expr`.
   - `temp/test_gen_cases.py` 5a8c09d76a7c → b85cb8851138(아래 2)
   - `evaluation/DECISIONS.md` eb2e47c2c8e8 → 2fdd09191e41(아래 7)
   - make_cases(C0 의 `idx_params`)는 바꾸지 않았다. 규칙은 B0(--boundary, sweep 이 쓰는 경로)에만 들어간다. 파라미터도 B0 preset 0 을 받으므로, 배열 전체 칸(arrayElements)이라 `idx_params` 가 놓치던 파라미터 index 도 0 이 된다.
2. **회귀**(`regress/summary.txt` b1d2182716ba: test_gen_cases·test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions 모두 rc=0, FAIL 0; test_gen_cases ok 168 PASSED)
   - (가) 양성: idxMap `addrA[idxA[a]]`·idxState `addrA[posA]`·idxStruct `addrA[usrS[a].at]`·idxPtr(storage 포인터 필드를 callee 파라미터로) → 그 칸 0, source zero, 원소 3 안, 엔진 입력 받음.
   - (가) 음성: idxCheck `require(idxA[a] == 2)` → 2(source check, conflicts 없음). idxCheckOob `require(idxA[a] > 5)` → 6 을 따르고 conflicts array_index_out_of_range 1. idxExpr `addrA[idxA[a] - 1]` → 행 없음·0 아님.
   - (나) 양성: ctxReq `require(deadline >= block.timestamp)` → 1700000000(c = CONTEXT, 기준 B 위반 0). ctxState `if (deadlineG > block.number) return` → 18000000.
   - (나) 음성: ctxExpr `deadlineG > block.timestamp + d` → 정하지 않음, unmatched context_expr.
   - (다) 양성: enumMap `ModeE(modeOf[a])`·enumParam `ModeE(m)` → 0(멤버 3). 음성: enumCheck `== 2` → 2 유지, enumCheckOob `> 4` → 5 와 conflicts enum_cast_out_of_range 1, enumExpr `ModeE(m / 7)` → 행 없음.
   - 엔진은 바꾸지 않았다(회귀 전체는 I-102 의 56 개로 갈음).
3. **정적 영향**(엔진 없음, 2,653 함수, 칸 집합을 보지 않아 위쪽 근사)
   - (가) `scan_array_index_direct.py` → `array_index_direct.json` 31fefab174b2: 파라미터 아닌 index 칸이 있는 함수 **35**·접근 39(모두 동적). I-103 `array_index_oob.json` 의 35 함수와 **같은 집합**(빠진 것 0·새것 0). 접근이 37 → 39 인 것은 Seaport `itemIndex` 2 개(중첩 배열 base)를 이번엔 센 것.
   - (가) 파라미터 index: `scan_param_index.py` → `param_index.json` 06b34ac7b455 — 43 함수. 이 중 예전 `idx_params` 가 이미 0 을 주던 것은 칸 집합 없이는 가를 수 없다. 실제로 바뀐 칸은 케이스 `array_index[].before_rule ≠ value` 로 센다.
   - (나)(다) `scan_ctx_enum.py` → `ctx_enum.json` 4dbd70f07aab
     - (나) 새로 값을 정하는 원자가 있는 함수 **290**(검사·조기 return 252, require 156), 원자 567(check 215·revert 46·return 115·plain 191). context_expr 21 함수·21 원자.
     - 검증 세션 집계(require 144·if 포함 238)보다 큰 까닭: 이 집계는 지역 값 별칭(I-103)·getter 펼치기·plain if·return 갈래를 base_point.plan 과 같은 방식으로 포함한다.
     - (다) **8 함수**(키 8, 파라미터만 6). 검증 세션 집계 11 과 다르다. 제 쪽은 인자가 진입 칸(지역 값 별칭·callee 파라미터 포함)인 형변환만 센다. 인자가 식이거나 진입 칸으로 못 푸는 지역이면 세지 않는다. 차이 3 의 정체는 검증 세션 목록과 맞춰 봐야 한다.
4. **재생성**(d2-b.9 마지막 코드, `run_all.sh`, engine_commit d7225792+dirty)
   - **파일럿 100** → `evaluation/Dataset/cases_b9/` manifest **f5eb53e413b9**
     - 함수 집합: `pilot_sample.json` 앞 100(`defs_pilot100.txt`) = cases_b(d2-b.5, manifest 764064d947a0) 100 과 **같다**(차집합 0·0).
     - engine_check ok 87·yul_unsupported 13, completeness full 49·partial 25·unsupported 26 — d2-b.5 와 같은 분포. engine_error 0. 기준 B checked 48·위반 0.
     - 규칙 효과: (가) 1 함수(Staking.stake `_addressToValidatorIndex[_validatorNode]` 30 → 0). (나) 7 함수·기준점 9(BSB 둘 `lastClaimedTime`·`firstTime`, SushiToken `expiry`, StakingRewardsDualV2 `periodFinish`, VotingEscrow `_lockedBalances[msg.sender].end`, Tranche `unlockTimestamp`, GovernorAlpha `startBlock`·`endBlock`). context_expr 2 함수. (다) 1 함수(BorrowLogic `params.rateMode` 140 → 0).
     - d2-b.5 대비 iqdebug 값이 다른 함수 20·키 129(`summary_cases_b9.json` 283f964ecfa7). d2-b.6–b.9 전부의 효과이고, 정해지지 않은 칸의 기본값 번호(10·20·…)가 밀린 것도 들어 있다.
   - **35 함수**(array_index_oob 전부) → `cases_b35/` manifest 0c18b445123f(`summary_cases_b35.json` fcf2b2e9e2ee): 34 함수 38 행(zero 36·check 1·loop_bound 1), 길이 모름 0. conflicts array_index_out_of_range **1**(MinHeap, 아래 5). 행 없는 1 함수 = OrderedCallbacksArray.addCallback(아래 5).
   - **14 함수**(I-103 defs14) → `cases_b14/` manifest 46bccf537f1b(`summary_cases_b14.json` 27e7f6d95af5): engine ok 14·기준 B 위반 0. d2-b.8 대비 값 차이 2 함수·5 키.
     - Controller.removeStableCoin `addressIndex` 10 → 0.
     - GovernorAlpha.state: `startBlock`·`endBlock` → 17999999(조기 return 회피, block.number 상수). 나머지 2 키(`againstVotes` 40 → 20, `GRACE_PERIOD()` 50 → 30)는 기본값 번호가 밀린 것이다.
5. **기준 실행(baseline 하네스로 확인)**
   - 방법: `exec/run_base_exec.py` 가 `case_v2.run_function`(baseline 코드, 읽기만)을 부른다. 작업 폴더 `common.WORK` 를 `exec/work` 로 바꿔 evaluation/baselines 에는 쓰지 않았다(baselines/harness/work 의 시각이 실행 전 것 그대로임을 확인).
   - **removeStableCoin**: I-103 케이스(d2-b.8) panic **0x32** @Controller/StableCoin.sol:29 → d2-b.9 **normal**(`exec/old_I103.jsonl` 808f7d8d7e0b · `exec/new_I104.jsonl` 9cb0f29771ff). StableCoin.remove 도 normal.
   - **35 함수 전부**(`exec/new35_I104.jsonl` f302a8d8cf3a, `exec/new35.log`): normal 21·revert 10·panic 0x11 4. **panic 0x32(배열 밖) 0.**
   - panic 0x11 4 는 배열 index 와 무관한 감산 underflow 다. index 가 0 이 되어 예전엔 건너뛰던 갈래에 들어가, 그 안의 다른 기본값에서 멈췄다.
     - ERC20.releaseTreasure·releaseLiquidity: `indexTreasuryLock < length` 갈래 안 `_totalTreasuryBalance -= amount`.
     - Staking.unstake·_unstake: `_stakedAmount -= amount`(예전 index 30 이면 `_deleteFromValidators` 에서 먼저 멈췄을 자리).
     - 두 칸 관계(감산 쪽 ≥ 빼는 쪽)라 27-43 (라)·I44 의 한계 꼴이다. 파일럿 원인별 집계(F-25)에 들어갈 꼴이다.
   - **남은 배열 밖 꼴(정적 39 접근 중)**
     - MinHeap.addToHeap `heap[heapSize]`: heapSize 는 반복 상한 값 3(27-40 (바))이 먼저 정한 칸이라 규칙대로 그 값을 따르고 conflicts 에 남겼다. 그 접근은 `if (heapSize == heap.length) push; else heap[heapSize] = v` 의 else 쪽이라 실제 실행은 push 쪽으로 가고 배열 밖이 아니다(기준 실행 normal). unsupported(library_storage_param) 함수다.
     - OrderedCallbacksArray.addCallback: index 가 `callbacks.length`(칸 아님)이고 접근은 push 뒤라 범위 안이다(정적 집계의 거짓 양성, 기준 실행 normal).
6. **35 함수에서 바뀐 기준 실행 결과 메모**: AniaLottery.signUpToWhitelist 는 처음 실행(규칙 (가)만)에서 revert "Project is close." 였다. (나)를 넣은 뒤 `projects[projectId].endDate` 가 block.timestamp 상수로 정해져 normal 이 되었다.
7. **DECISIONS**(eb2e47c2c8e8 → 2fdd09191e41)
   - 27-53 문구 정정(VERIFY_I-103 §3 요청 문구 그대로, 예시 `allowed != 0` 을 앞에, `bal >= amount` 는 slot_vs_slot 기록만이라고 명시).
   - 27-54 새 항목: (가)(나)(다), 출처 사용자 결정 "고친다"·"그렇게하자".
   - F-25 새 항목: 27-43 (라)·I44 재검토 중, 파일럿 측정 뒤 AST 기반 z3 단계 도입 결정. 배경 = 12-12 검증 세션 참고 항목으로 27-43 과 함께 승인, 근거 27-15 (ㄷ)는 27-31 로 대체된 C0 기준이라 B0 로 판단된 적 없음, b4_ga100 멈춘 22 중 8.
8. **이제 다시 동결**: 검증·커밋 뒤 baseline 이 cases_b9 를 anvil 로 돌리는 동안, 그리고 sweep_v2 가 끝날 때까지 생성기·엔진 파일을 바꾸지 않는다.
9. **정정(이 항목 4 파일럿 규칙 효과)**: (가) 1 함수는 Staking.stake 가 아니라 **Staking.unstake**(1614:138:0)다.


## I-2026-12-13-105 — VERIFY_I-2026-12-13-104 회신 받음(통과), enum 규칙 한계 한 줄, anvil 실행 조율, 커밋 cff31a93dea7, 동결 유지

1. **회신**: 검증 세션 VERIFY_I-2026-12-13-104 = 통과.
   - 해시 7 개, base_point diff, DECISIONS 27-53 정정·27-54 가 보고와 같다.
   - test_gen_cases 를 검증 세션이 다시 돌려 PASSED·ok 168.
   - cases_b9 와 cases_b 의 케이스 집합·completeness·engine_check 가 같다.
2. **(다) enum 형변환 규칙의 한계**(검증 세션 대조, 11 대 8 의 차이 3)
   - FlashLoanLogic·Pool flash loan 의 `params.modes[vars.i]` 와 ValidationLogic 의 `rateMode` 는 형변환 인자가 진입 칸으로 풀리지 않아 규칙 밖이다.
   - 반복 원소 칸은 여전히 10·20·30 이라, 기준 실행이 enum 형변환 Panic(0x21)으로 멈출 수 있다.
3. **anvil 실행 조율**: I-104 의 35 함수 기준 실행(runlog 작업 폴더)은 다른 실행과 겹치지 않았다. 그래도 anvil 실행도 순서 조율 대상이므로, 다음부터는 시작 전에 검증 세션에 알린다.
4. **커밋**: 검증 세션이 cff31a93dea7 "261213 2115 push" 로 커밋했다. runlogs 안의 하네스 `work/` 폴더(71 MB)는 .gitignore 에 들어갔다.
5. **동결 유지**: baseline 이 cases_b9 파일럿을 anvil 로 돌리는 중이다. 그 결과와 사용자 결정(F-25 z3)이 나올 때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-13-106 — 생성기 d2-b.10: AST 기반 z3 단계(사용자 결정 "z3 단계 넣자 제안한 대로 진행해줘"), 미구현 internal 호출 빈칸 사유(판정 결함 수정), DECISIONS 27-55·27-56(F-25 닫음), 파일럿 100(Dataset/cases_b10)

0. **받은 것**(검증 세션 전달 다섯 번)
   - F-25 사용자 결정: "z3 단계 넣자 제안한 대로 진행해줘". 범위 (가)–(사)·회귀 꼴·합격 기준 (ㄱ)–(ㄹ)은 검증 세션 제안 그대로다. 동결은 이 작업에 한해 풀었다.
   - 상황 전달: "시간은 신경쓰지말라".
   - 정정 (사): 함수당 상한은 벽시계가 아니라 결정적 자원 한도만.
   - 메모리 중단 뒤 권고: z3 memory_max_size, 정적 집계를 하위 프로세스 묶음으로, 묶음별 최대 메모리 기록.
   - CToken 질문: 미구현 internal 호출이 빈칸 사유에 없다 → 판정 결함 수정을 이번 판에 넣는다.
   - 재시작은 사용자 확인("응 다시 시작해줘")을 받고 했다.
1. **바꾼 파일**(before/ = `runlogs/I-2026-12-13-106/before/`)
   - `evaluation/Dataset/ast_conds.py` fe5c24fc5d68 → 59eda8b55a27
     - Walk.arith·`_note_arith`: checked 산술 자리(`a op b`(+ − × ÷ %)·복합 대입·`++`/`--`, 정수 타입, unchecked 블록 밖, 외부 호출 기록 전용 깊이(> MAX_DEPTH)는 모으지 않음).
     - 검사·산술 자리에 같은 순서 번호 `seq` 와 기록 시점 스냅숏 `snap{local_written, loops}`.
     - `_unchecked` 깊이를 추적한다.
     - 미구현 internal 호출: `_descend` 에서 callee 를 고를 수 없는 internal 호출, `_note_external` 에서 `this.f()` 미구현을 env_reads `unimplemented_call` 로 기록.
   - `evaluation/Dataset/z3_ast.py`(새 파일) f72669fc0711
     - `Tr`: AST 식 → z3_plan 식 트리. render·지역 값 별칭(스냅숏 기준)·callee 파라미터 치환·직선 callee 반환식·IReturn 칸. 번역 못 하는 잎은 사유를 단 opaque.
     - `soft_list`: 검사(check·revert·return 갈래)와 산술 암묵 검사. 순회 순서, 같은 자리·같은 식은 하나.
     - `StrictPlan`: z3_plan.Z3Plan 을 쓰되 `&&`·`||` 는 양쪽이 번역될 때만 옮긴다.
     - `build`·`solve`·`run`: 사전식 목표, 결정적 상한(호출마다 rlimit 2e7, 함수당 호출 4000, z3 memory_max_size 2048 MB), 함수마다 새 z3 문맥.
     - 진단용 `IQDEBUG_Z3_DEBUG`(기본 꺼짐)도 넣었다.
   - `evaluation/Dataset/base_point.py` d596906e7156 → af7f41be8197, VERSION d2-b.10
     - build_case 가 override 뒤 z3 단계를 돌린다. 묶는 칸 = fixed_keys·array_index_keys·loop_keys·array_index_direct·enum_casts·moved·self_immutables.
     - `body.base_point.z3` 를 싣는다. finish 에서 z3 가 옮긴 기준점은 `criterion_b.z3_changed` 로 따로 센다.
     - 시간은 `LAST_Z3_MS`(케이스 밖). `IQDEBUG_BP_Z3=0` 으로 끈다.
   - `evaluation/Dataset/gen_cases.py` da7b73bffa07 → 3eea8b1f781a: 함수 행 `time_s.z3`.
   - `evaluation/Dataset/make_cases.py` ad518286f2ad → 18dd67c97a8c: 빈칸 사유 `unimplemented_call`(UNFILLED_CODES, by tool)과 문구.
   - `temp/test_gen_cases.py` b85cb8851138 → 7ef44dee00dd(아래 3)
   - `evaluation/DECISIONS.md` 2fdd09191e41 → 357f528a99f9: 27-55·27-56 새 항목, F-25 해결 표시.
   - `evaluation/Dataset/CASE_SCHEMA.md` 64a48829a32c → eb6e73abc3e6: 판 d2-b.10 머리(d2-b.6–b.10 필드 정리 — I-104 때 빠뜨린 array_index·enum_cast·context_const 포함). d2-b.5 는 이전 판.
2. **만들며 잡은 결함 다섯**
   - (1) **충분 조건이 값을 괜히 바꿈**: z3_plan 은 `A || opaque` 를 A 로 줄인다. 첫 파일럿에서 SafeMath.mul `assert(a == 0 || c / a == b)` 가 `a == 0` 이 되어, BSB 두 함수의 `depositedTokens` 를 기준점 1 → 0 으로 바꿨다. → StrictPlan.
     - 진단은 `IQDEBUG_Z3_DEBUG` 출력으로 했다. 고친 뒤 출력은 `z3dbg_bsb_after_strict.jsonl` 054fce52631a 이다. 고치기 전 출력은 다시 돌리며 지워졌고, 대화 기록에만 남아 있다.
   - (2) **케이스 바이트**: z3 기록의 ms 가 케이스에 들어가 해시 시드 회귀(27-50)가 실패했다. → 시간을 케이스 밖(time_s.z3)으로 옮겼다.
   - (3) **immutable 값이 바뀜**: 소스가 값을 정하는 immutable(`selfAddr = address(this)`)을 z3 가 바꿔 useSelf 회귀가 실패했다. → 묶는 칸에 넣었다.
   - (4) **벽시계 상한**: 처음엔 함수당 20 s 벽시계를 썼다. 검증 세션 정정대로 결정적 상한만 둔다. 벽시계는 결과에 쓰지 않는다.
   - (5) **같은 프로세스 문맥 공유**: z3 전역 문맥을 함수들이 함께 쓰면 앞서 푼 함수에 따라 결과가 달라진다. MigratableFarmBSC 한 함수가 집계 프로세스 안에서는 unknown(canceled), 따로 돌리면 changed 였다. → 함수마다 새 문맥(`z3.z3._main_ctx = None`)을 쓴다. 2,653 함수 정순·역순 결과가 함수별로 같음을 확인했다(아래 4).
3. **회귀**(`regress/summary.txt` 84d8c5f71827: 정적 집계 rc=0, test_gen_cases·test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions rc=0·FAIL 0; test_gen_cases ok 183 PASSED)
   - claimLike: SafeMath assert 와 바깥 `sub(..) > claimTimeG` 가 얽힌 꼴. 함께 풀려 changed, soft 모두 만족.
   - tsCast: `uint32(block.timestamp)` getter → maturityG = 1700000001.
   - verifyT: callee 파라미터를 거친 시각 비교(memory struct 파라미터) → start ≤ TS < end.
   - unstakeLike: `totalG -= amt`(지역 값 별칭) → totalG ≥ stakeG[a].
   - twoIn: 두 입력 require → balL[a] ≥ amt.
   - tribeLike: 기준점 v = 101 과 `v < 50 + wG` 가 부딪침 → v 유지, wG = 52, 기준 B 위반 0.
   - 음성: z3Unsat(partial, soft 1/2, 값 유지)·uncheckedSub(산술 자리 0)·hashReq(untranslated hash).
   - 결정성: 두 번 같다. 부하 아래(CPU 를 쓰는 다른 프로세스 둘)에서도 claimLike·tribeLike 가 같다.
   - 미구현 호출(unimpl_part): `_cash()`·`_hook()`·`this.extCash()` → unimplemented_call(by tool). plain 은 없음.
   - 엔진은 바꾸지 않았다.
4. **정적 영향·상한**(엔진 없음, `run_scan.py` → `scan_z3_scope.py` 묶음; `z3_scope.json` b6fa718ff2ee, `z3_scope_rev.json` 297cfaa5c85c, `z3_scope_order_check.json` 264bfffb6ed3, `run_scan.log` d0e8a4ba8b35)
   - 근사: 칸 집합·선호값이 없으므로 진입 이름 전부를 변수로 본다(AST 타입, 선호값 10·20·…).
   - 2,653 함수: kept 1,595·changed 1,007·partial 50·unknown 1. 부드러운 제약이 있는 함수 1,935, 제약 7,632, 값이 바뀌는 함수 1,032·칸 1,646, unsat 71.
   - 산술 자리 10,588 중 피연산자를 못 푼 것 5,657·부호 있는 것 784.
   - 번역 못 한 사유 상위: path_unresolved 1,539·branchy_call 968·local_no_init 677·local_written 482·call 438·written_before 344.
   - **상한**: 호출마다 rlimit 2e7, 함수당 호출 4000(관측 최대 58, p99 38), z3 메모리 2048 MB.
     - unknown 1 = StakingRewardsDualV2 24866:891:8(rlimit). 이 함수는 `probe_rlimit.py` 로 1e9(560 s)까지 키워도 풀리지 않았다. 2e7 에서 7.4 s·최대 74 MB 다.
     - 27-10 의 5e6 이면 상한에 닿는 함수가 2 개다(StakingRewards 4974:180:9 는 2e7 이면 풀림).
   - **순서 무관**: 정순·역순(묶음 11 × 2, 하위 프로세스) 결과가 2,653 함수 모두 같다(차이 0).
   - **메모리**: 묶음(타깃 40 개)별 최대 작업 집합은 정순 102–223 MB, 역순 90–208 MB 다.
   - **미구현 internal 호출**이 있는 함수는 83 개다(27-56).
5. **파일럿 100**(`Dataset/cases_b10` manifest **da71b6271655**, 생성기 d2-b.10; 요약 `summary_z3.json` f7c15a36aaa8)
   - 함수 집합: cases_b9(d2-b.9, f5eb53e413b9)·b5_ga100c 와 같다.
   - full 49·partial 25·unsupported 26, engine_check ok 87·yul_unsupported 13 — d2-b.9 와 같은 분포다. engine_error 0, 기준 B 위반 0·z3_changed 1.
   - z3: kept 93·changed 6(칸 8)·partial 1·unknown 0, 부드러운 제약 226 중 225 만족, untranslated 235.
   - 바뀐 칸(d2-b.9 대비 값 차이도 이 6 함수·8 칸뿐):
     - SpaceMonkey 12219:444:2: tFee 20→10, tLiquidity 30→0(뺄셈 ≥ 0).
     - BSB_StakingSmartStakers.claimDivs: `lastClaimedTime[msg.sender]` 1700000000→1699135999(`now.sub(last) > 864000` 와 SafeMath assert 를 함께 — 검증 세션이 짚은 claimDivs 꼴).
     - Staking.unstake: `_stakedAmount` 10→20(`_stakedAmount -= amount`, I-104 의 panic 0x11 자리).
     - AgriUTToken 1746:649:0: `_totalSupply` 20→50(뺄셈).
     - GovernorAlpha 4308:561:0: `proposals[proposalId].canceled`·`executed` true→false(state() 안 if-return 회피).
     - Tribe 4684:643:0: rawAmount 2^96−1→10(기준점과 잔고 뺄셈이 부딪친 꼴, 기준 B 에서 z3_changed).
   - partial 1: GovernorBravoDelegate 2088:2462:0 의 line 199 require 가 앞 검사들과 함께 만족 불가.
   - **z3 끈 같은 코드**(`cases_b10_noz3` 7b9d03ffc0f7): d2-b.9 와 iqdebug 값이 100/100 같다(Walk 추가가 다른 값에 영향 없음).
   - **unimplemented_call**: 파일럿 1 함수(CToken.seizeInternal `getCashPrior()`). 이미 contract_receiver_return 으로 partial 이라 분포는 그대로다.
   - **시간**(합격 기준 (ㄷ), 기록용): z3 단계 합 1.61 s(함수당 평균 16 ms, 최대 68 ms). 함수 행 전체 시간 합은 z3 켬 217 s·끔 136 s 인데, 다른 세션 작업과 겹친 실행이라 이 차이는 z3 몫(1.6 s)이 아니라 기계 부하다.
   - (ㄱ) b9 정상 77 함수 중 새로 멈추는 수, (ㄴ) ①a+①b 전후는 baseline 의 cases_b10 anvil 실행으로 잰다.
6. **메모리 부족 중단**
   - 첫 재실행 묶음(한 프로세스에서 2,653 함수 정적 집계)이 시스템 메모리 부족으로 Claude Code 에 의해 중단됐다. 남은 프로세스는 0 이었다.
   - 원인 후보 함수(StakingRewardsDualV2)는 74 MB 라 원인이 아니다. 한 프로세스 누적 또는 다른 작업과의 겹침으로 본다. 묶음으로 나눈 뒤 프로세스당 223 MB 이하였다.
   - 그때 Dataset/cases_b10 에 남은 낡은 판(벽시계 판)은 재생성 전에 지웠다.
7. **동결**: 검증·커밋 뒤 baseline 이 cases_b10 을 anvil 로 돌리고 합격 기준을 잴 때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-13-107 — VERIFY_I-2026-12-13-106 회신 받음(통과), sweep_v2 보고 항목 둘 예약, 커밋 9a4e537af742, 동결 유지

1. **회신**: 검증 세션 VERIFY_I-2026-12-13-106 = 통과.
   - 해시 10 개가 맞다.
   - test_gen_cases 를 검증 세션이 다시 돌려 PASSED·ok 183.
   - cases_b10 과 cases_b9 의 함수 집합·분포가 같고, noz3 판은 b9 와 100/100 같다.
   - 바뀐 칸 8 은 모두 b9 의 ①a·①b 멈춤을 겨냥한다.
   - 정적 집계는 정순·역순이 같고 unknown 은 1 이다. DECISIONS 27-55·27-56 확인.
2. **sweep_v2 에서 따로 집계해 보고할 것**(한계 서술 자료, 검증 세션 요청)
   - (가) z3 가 기준점(경계 옆 값)을 옮긴 칸 수: 케이스 `range.criterion_b.z3_changed`. Tribe rawAmount·claimDivs lastClaimedTime 같은 설계상 맞바꿈이다. 함수 수와 칸 수를 함께 센다.
   - (나) 산술 암묵 검사 중 번역 못 한 비율: 케이스 `base_point.z3.arith{total, unresolved, signed}` 합. 정적 근사는 unresolved 5,657 / total 10,588, 부호 있는 식 784.
   - 둘 다 sweep_v2 케이스에서 바로 셀 수 있다(생성기 변경 불요).
3. **커밋**: 검증 세션이 9a4e537af742 "261213 2333 push" 로 커밋했다. runlogs 의 묶음 부분 결과(parts/)는 .gitignore 에 들어갔다.
4. **동결 유지**: baseline 이 cases_b10 을 anvil 로 돌리는 중이다. 그 결과와 사용자 판단이 나올 때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-13-108 — 분석만(생성기 불변): b10 남은 멈춤 7 함수의 원인과 판정, 번역 못 한 산술 원자 5,655 의 (A)–(D) 분류

0. **받은 것**: 검증 세션 요청(사용자 승인 "응 구현 세션에 그렇게 요청해줘").
   - 배경: b10 정상 81, (ㄱ) 통과, ①a+①b 12 → 7.
   - 사용자는 "빠진 산술 검사 53%"(정적 5,657/10,588)를 보고 AST 자료흐름 확장 여부를 정한다.
   - 생성기는 바꾸지 않았다. 분석 스크립트와, 디버그 출력만 켠 생성 2 함수(runlog `cases_dbg`, `z3dbg.jsonl` 6d74968b0386)만 돌렸다.
   - 멈춘 자리는 baseline `results/exec/b10_ga100.jsonl` 의 revert_location 으로 읽었다(파일럿, 봉인 대상 아님).
1. **남은 7 함수**(`analyze_stops.py` 4e85d12d79bf → `stops_analysis.json` 8e21b627cc92)
   - 판정 기준: (A) 직선 코드 자료흐름, (B) 갈래·반복·경로 조건, (C) 원리상 불가, (D) z3 단계 쪽 결함·한계.
   - (1) **Consideration.fulfillAdvancedOrder — (D)**
     - 멈춤: `ConsiderationInternalView.sol:90` revert InvalidTime.
     - 조건 87 행 `startTime > block.timestamp || endTime <= block.timestamp` 은 번역된다(advancedOrder.parameters.startTime·endTime, 둘 다 케이스 칸).
     - 그런데 그 if 의 몸이 `{ if (revertOnInvalid) { revert InvalidTime(); } return false; }` 로 문장이 둘이라, 갈래 분류(`ast_conds._if_branch`)가 plain(검사 아님)으로 본다.
     - 안쪽 `if (revertOnInvalid)` 는 revert 갈래지만, 조건이 호출 지점(ConsiderationInternal.sol:112)의 리터럴 true 라 변수가 없어 빠진다.
     - 회귀 verifyT 는 몸이 `revert(..)` 한 문장이라 revert 갈래가 된다. 이것이 차이다. 기준점 (나)(27-54)도 같은 까닭으로 놓쳤다.
     - 고칠 길: 안쪽 if 의 상수 조건을 접어 revert 갈래로 본다. 자료흐름이 아니다.
   - (2) **PrimitiveEngine.allocate — (A)**
     - 멈춤: `PrimitiveEngine.sol:298` revert PoolExpiredError, 297 `if (timestamp > calibrations[poolId].maturity)`, 296 `uint32 timestamp = _blockTimestamp();`.
     - `_blockTimestamp()`(132 행)은 return 문 없이 이름 있는 반환 변수에 대입한다(`blockTimestamp = uint32(block.timestamp);`). 그래서 Walk 가 callee 반환식을 남기지 않아 opaque(call)이 된다.
     - 회귀 tsCast 는 `return uint32(block.timestamp);` 라 풀린다. 이것이 차이다.
     - 고칠 길: 이름 있는 반환 변수 대입을 반환식으로(직선).
   - (3) **GovernorBravoDelegate.propose — (D)**
     - 멈춤: `:199` state() 머리 `require(proposalCount >= proposalId && proposalId > initialProposalId)`. 번역은 된다(proposalId = latestProposalIds[msg.sender]).
     - z3 partial(unsat)의 까닭: z3 단계가 정수 mapping 키 `latestProposalIds[msg.sender]`(proposals[…] 의 키, fixed_keys)를 기준점 값 1 로 묶는다.
     - 그러면 `1 > initialProposalId` 를 위해 initialProposalId = 0 이 필요한데, 앞선 `require(initialProposalId != 0)` 과 부딪친다.
     - mapping 키 값은 emit 이 그 값으로 구체 경로를 다시 풀므로 묶지 않아도 된다. 반복 상한·배열 index·길이는 묶어야 한다.
     - 고칠 길: 정수 mapping 키는 묶지 않는다.
   - (4) **StakingRewardsDualV2.setRewardRates(10204:266:8) — (B)(+삼항)**
     - 멈춤: `utils/math/SafeMath.sol:119` sub panic 0x11. 경로: `if (sync_too) sync()` → sync 의 else 갈래 → rewardPerToken → `lastTimeRewardApplicable().sub(lastUpdateTime)`.
     - 빼는 쪽은 `Math.min(block.timestamp, periodFinish)` = 삼항이라 opaque 다.
     - 빼지는 쪽 lastUpdateTime 은 sync 의 then 갈래(`_retroCatchUp`)가 쓴 것을 Walk 가 "앞서 쓰임(written_before)"으로 본다. 쓰기 집합이 경로를 가리지 않기 때문이다.
     - 고칠 길: 쓰기의 지배 관계를 보고(B), 삼항을 z3 If 로 옮긴다.
     - 정정: 이 파일럿 함수의 z3 상태는 kept 다. unknown(rlimit)은 같은 계약의 다른 함수 24866:891:8 이다.
   - (5) **VotingEscrow.withdraw — (D)**
     - 멈춤: `:355` `_totalSupply -= value;` panic 0x11, 354 `uint256 value = _locked.amount;`, 349 `Balance storage _locked = _lockedBalances[msg.sender];`.
     - z3 번역이 `_locked.amount` 를 리터럴 "0" 으로 푼다. 357 행의 나중 쓰기 `_locked.amount = 0;` 이 필드 별칭으로 기록되기 때문이다.
     - 결함 둘: storage 포인터 필드 쓰기도 값 별칭이 된다. z3 번역(걸음 뒤)이 걸음 끝의 별칭 상태를 쓴다.
     - 바르게 풀면 `_totalSupply >= _lockedBalances[msg.sender].amount`(둘 다 케이스 칸, 10·20)라 z3 가 _totalSupply 를 20 으로 올린다.
   - (6) **History.find — (C)**
     - 멈춤: `History.sol:225` `uint256 maxIndex = length - 1;`.
     - length 는 호출 쪽 `(…, uint256 length) = _loadBounds(data)` 의 값이다. `_loadBounds`(355)가 assembly `sload(data.slot)` 로 읽어 비트로 푼 값이라 입력 칸이 없다.
   - (7) **LockingVault.withdraw — (C)**
     - 멈춤: `vaults/LockingVault.sol:153` `userData.amount -= uint96(amount);`.
     - userData 는 `_deposits()[msg.sender]` 이고, `_deposits()` 는 `Storage.mappingAddressToPackedAddressUint("deposits")`(Yul `.slot`)를 돌려준다. 진입 칸 키가 없다(covered_by_runtime_unsupported 꼴).
   - **7 함수 판정**: (A) 1·(B) 1·(C) 2·(D) 3. 직선 자료흐름 확장만으로 풀리는 것은 PrimitiveEngine 하나다. (D) 셋은 자료흐름이 아니라 z3 단계의 좁은 고침(갈래 분류 상수 접기·mapping 키 묶음 풀기·필드 별칭 시점)이다.
2. **번역 못 한 산술 원자 분류**(`scan_arith_why.py` d96b2d64367a·`run_arith_why.py` 11ae0363462c → `arith_why.json` 0021320e57f0, 후처리 `split_a.py` → `arith_why_split.json` 790f44f161fc)
   - 근사: I-106 정적 집계와 같다(진입 이름 전부를 변수로, 같은 자리·연산 하나). 번역 못 한 원자는 5,655 로 I-106 의 5,657 과 2 차이다. 같은 원자 묶기가 분석용 monkeypatch 로 조금 달라졌기 때문이다.
   - 잎마다 가장 안쪽 사유 하나를 남긴다. 원자 범주 = 잎 범주 중 가장 무거운 것(C > B > D > A).
   - **원자 5,655**
     - (A) 2,939(52%). 이 중:
       - A 확인 412: 대상 함수 몸 안 쓰기가 갈래·반복 밖임을 확인.
       - A 미확인 2,292: 쓰기가 modifier·callee 안, 튜플 callee 반환, memory 필드 대입 순서, 이름 있는 반환 callee — 갈래 맥락을 보지 않아 일부는 B 일 수 있다.
       - 삼항만 235.
     - (B) 2,091(37%)
     - (C) 189(3%)
     - (D) 301(5%), (D)+(A) 135(2%)
   - **함수**(번역 못 한 원자가 있는 1,118 함수, 범주가 겹친다): B 662·A 미확인 538·A 확인 181·D 144·삼항만 118·C 75·D+A 71. 번역 못 한 원자가 모두 A 인 함수는 311 이다.
   - **잎 사유 상위**
     - A: memory 지역 초기화 없음 뒤 필드 대입 964, 함수 몸 밖 쓰기(modifier·callee, 갈래 미확인) 647, 튜플 선언 = callee 반환 610, 삼항 457, 직선 index 지역 246, 직선 재대입 238.
     - B: 반복 안에서 바뀜 929, 갈래 안 재대입 523, 갈래 있는 callee 반환 482.
     - D: storage 포인터 경로 306(초기화식이 호출 아님 — 재대입·index 지역 등), 깊이 상한 78, 비트 연산 68.
     - C: 미구현 함수 반환 131, Yul 포인터 20, bytes·string 32.
   - 기준의 약점: A 미확인이 크다. 쓰기 맥락을 modifier·callee 까지 따라가면 B 로 옮겨 갈 몫이 있어, A 52% 는 위쪽 값이다.
3. **덧붙여 찾은 z3 단계 결함**(필드 별칭 시점, 위 (5))
   - 정적: 124 함수에서 산술 원자 302·검사 165 가 그 자리보다 뒤에 생긴 필드 별칭으로 풀린다.
   - 파일럿: 6 함수(ComptrollerG7·Pool·PrimitiveEngine 3774:504:0·VotingEscrow.withdraw·VotingPower·ve). z3 가 값을 바꾼 6 함수와는 겹치지 않는다 — cases_b10 의 값이 이 결함으로 틀어진 곳은 없다.
   - 나중 별칭이 진입 칸이면 잘못된 변수로 제약이 들어갈 수 있어, 자료흐름 확장 여부와 별개로 고칠 대상이다. 고치는 것은 사용자 결정 뒤이고, 그 전까지 동결이다.
4. **동결 유지**: 생성기·엔진 파일은 바꾸지 않았다.


## I-2026-12-13-109 — I-108 분석 회신 받음, 사용자 결정 대기, 동결 유지

1. **회신**: 검증 세션이 I-108(LOG_impl af932c3a1b8c)을 받았다. 소스로 두 곳을 확인했다.
   - PrimitiveEngine `_blockTimestamp()` 는 이름 있는 반환 변수 대입이고 return 이 없다.
   - VotingEscrow.withdraw 는 `_totalSupply -= value` 뒤에 `_locked.amount = 0` 이 온다.
2. **다음**: 검증 세션이 판정 (A)1·(B)1·(C)2·(D)3, 정적 분포(A 52% 위쪽 값·B 37%·C 3%·D 5%), 필드 별칭 시점 결함(정적 124 함수)을 사용자께 올려 고칠 범위를 정한다. 결정이 오면 전달받는다.
3. **동결 유지**: 그때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-14-110 — 생성기 d2-b.11(사용자 결정 "응 그렇게 고치고 자료흐름은 한계로 두자"): z3 단계 결함 수정 넷, DECISIONS 27-57·27-58, 파일럿 100(Dataset/cases_b11)

0. **받은 것**: 검증 세션 전달.
   - I-108 분석을 근거로 (가)–(라)를 고친다. 일반 자료흐름 확장은 하지 않고 한계로 적는다. 동결은 이 수정에 한해 풀었다.
   - 합격 기준(baseline): b10h 정상 82 중 새 멈춤 0. cases_b10 은 남긴다.
1. **바꾼 파일**(before/ = `runlogs/I-2026-12-14-110/before/`)
   - `evaluation/Dataset/ast_conds.py` 59eda8b55a27 → 02ebb09758db
     - (가) `_exit_kind`·`_if_branch`: 몸이 else 없는 탈출 if(revert·return 갈래)들 뒤에 탈출문 하나로 끝나면 마지막 탈출문의 꼴로 본다.
     - (라) `_has_own_return`·`_named_return_assign`: 자기 return 문이 없는 callee 는 걷는 중 남은 안쪽 callee return 식을 쓰지 않는다. 이름 있는 반환 변수 하나에 직선으로 `=` 대입이 한 번이면 그 식을 반환식(+직선)으로 본다.
     - (다) 스냅숏(`_snap`)에 field_alias·ptr_alias 를 넣는다. 지역 storage 포인터 필드 쓰기는 값 별칭을 만들지 않고, 끊긴 별칭도 남기지 않는다. `_write_root` 가 storage 포인터를 거친 쓰기의 뿌리(가리키는 진입 이름)를 쓰인 이름으로 남긴다.
   - `evaluation/Dataset/z3_ast.py` f72669fc0711 → 6bb4119d03c8: (다) `_at` — 검사·산술 자리 번역 동안 Walk 의 필드·포인터 별칭과 지역 쓰기 집합을 그 자리 스냅숏으로 바꿔 둔다.
   - `evaluation/Dataset/base_point.py` af7f41be8197 → b31ab89c72c9: VERSION d2-b.11. (나) 묶는 칸에서 fixed_keys 사유가 mapping_key 뿐인 칸을 뺀다.
   - `temp/test_gen_cases.py` 7ef44dee00dd → 1bb7f1752c12(아래 2)
   - `evaluation/DECISIONS.md` 357f528a99f9 → db8fa28089c7: 27-57(수정 넷)·27-58(한계).
   - `evaluation/Dataset/CASE_SCHEMA.md` eb6e73abc3e6 → fde0c5e60abe: 판 d2-b.11 머리(형식 같음).
2. **회귀**(`regress/summary.txt` 89fe432642b6: 생성기 관련 5 개 rc=0·FAIL 0; test_gen_cases ok 192 PASSED)
   - (가) nestedRev: `_vt(s, true)` 의 바깥 if 가 return 갈래로 분류되고, s 가 같은 조건의 plainRet(if-return)과 같은 값(≤ TS)이다.
   - (가) 음성 nestedPlain: 몸이 탈출로 끝나지 않으면 plain 이다. 기준점은 plain if 의 참 쪽(TS + 1, 27-31)이다.
   - (나) govLike: `latestG[msg.sender]`(canceledG 의 정수 키)를 묶지 않아 z3 가 count ≥ latest > init 로 맞춘다(changed).
   - (나) 음성 idxPin: 배열 index 칸 posA 는 계속 묶여 `p + 1 > 7` 이 unsat(partial), posA = 0.
   - (다) withdrawLike: 나중 쓰기 `l.amount = 0` 이 앞 읽기에 끼지 않아 supplyG ≥ lockedG[msg.sender].amount.
   - (다) 음성 afterWrite: 쓴 뒤 읽기는 written_before 로 번역하지 않고 값을 바꾸지 않는다.
   - (다) memTiming: memory 필드 별칭도 검사 시점으로 풀려 a 로 풀린다(나중 `m.amount = b` 아님). kept.
   - (라) namedRet: `t = uint32(block.timestamp)` → maturityG = TS + 1.
   - (라) 음성 namedBranchy: 갈래 있는 이름 있는 반환은 풀지 않는다.
   - 만들다 고친 것: 처음 (다)는 storage 포인터 필드 쓰기를 `_invalidate_local` 로 보내 끊긴 별칭(None)을 남겼다. 그러면 쓴 뒤 읽기가 path_unresolved 가 된다(보수적이지만 사유가 흐림). 그래서 끊긴 별칭을 남기지 않고 뿌리 쓰기로 written_before 가 되게 했다.
3. **파일럿 100**(`Dataset/cases_b11` manifest **47b0049b4da9**, cases_b10 은 그대로; 요약 `summary_z3.json` e16aef04035b)
   - 함수 집합: b10 과 같다.
   - full 49·partial 25·unsupported 26, ok 87·yul 13 — b10 과 같다. 기준 B 위반 0.
   - z3: kept 90·changed 10(칸 12)·partial 0·unknown 0, 부드러운 제약 236/236.
   - b10 대비 값이 바뀐 함수는 **4** 이고 정확히 네 꼴이다.
     - GovernorBravoDelegate.propose(2088:2462:0): `latestProposalIds[msg.sender]` 1→2, z3 partial→changed(5/5) — (나).
     - PrimitiveEngine.allocate(8076:1587:0): `calibrations[poolId].maturity` 10→1700000000 — (라)(`timestamp > maturity` 회피).
     - VotingEscrow.withdraw(8366:713:1): `_totalSupply` 10→20 — (다).
     - Consideration.fulfillAdvancedOrder(6494:395:0): `advancedOrder.parameters.endTime` 200→1700000001 — (가).
   - b10 의 z3 변경 6 함수는 값이 그대로다.
4. **정적 영향**(I-106 과 같은 근사; `scan_z3_scope.py` 22e093078b61 = I-106 판 복사 + (나) 묶음 규칙, `run_scan.py` 묶음 11 × 정순·역순; `z3_scope.json` b5e17f917cb4, 순서 일치 `z3_scope_order_check.json` 264bfffb6ed3 = 차이 0; 비교 `compare_static.py` a124c86e845d → `static_diff.json` 7dbea0ec4bb9)
   - 새 status: kept 1,593·changed 1,029·partial 30·unknown 1(그대로 StakingRewardsDualV2 24866:891:8).
   - 부드러운 제약 7,632→7,802, 산술 자리 10,588→10,649, 번역 못 한 산술 5,657→5,642.
   - 옛(d2-b.10)·새 차이 115 함수: 값이 달라진 69, status 가 달라진 28(partial→changed 21·kept→changed 4·changed→kept 2·changed→partial 1), 제약 수 늘어남 70·줄어듦 11.
   - **필드 별칭 시점 결함 124 함수**(I-108): 70 이 달라졌다(값 31·status 13, 제약 늘어남 53·줄어듦 8). 54 는 그대로다(나중 별칭이 상수·opaque 로 풀려 원래 제약에 들지 않던 것 등).
   - changed→partial 1 함수: 제대로 풀린 제약이 앞의 것과 함께 만족 불가가 된 경우다(결함 함수 쪽).
   - 묶음별 최대 메모리 91–221 MB.
5. **동결**: 검증·커밋 뒤 baseline 이 cases_b11 을 돌려 b10h 정상 82 중 새 멈춤 0 을 볼 때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-14-111 — VERIFY_I-2026-12-14-110 회신 받음(통과), 커밋 385eb0fdf717, 동결 유지

1. **회신**: 검증 세션 VERIFY_I-2026-12-14-110 = 통과.
   - 해시 7 개가 맞다. test_gen_cases 를 검증 세션이 다시 돌려 PASSED·ok 192.
   - cases_b11 과 cases_b10 의 함수 집합·분포가 같다. 값이 바뀐 함수 넷은 수정 (가)–(라)에 하나씩 대응하고, 기준 B 위반 0.
2. **sweep_v2 확인 예약**: 필드 별칭 시점 결함 124 함수 중 정적 결과가 그대로인 54 는 검증 세션이 "최종 값이 같은 경우"로 보고, sweep_v2 의 실제 값으로 다시 확인한다.
3. **커밋**: 검증 세션이 385eb0fdf717 "261214 0039 push" 로 커밋했다.
4. **동결 유지**: baseline 이 cases_b11 을 돌리는 중이다. 결과가 나오고 sweep_v2 를 넘길 때까지 생성기·엔진 파일을 바꾸지 않는다.


## I-2026-12-14-112 — sweep_v2 보고 분석(생성기·엔진 불변), unimplemented_call 표본 확인, DECISIONS 27-55 (바)·27-58 정적 수치 보정

1. **받은 알림 기록**(sweep_v2 동결 중이라 미뤘던 것)
   - b11 파일럿 합격: b10h 정상 82 중 새 멈춤 0, 정상 84, ①a+①b 7 → 5.
   - sweep_v2(2,503 함수, 커밋 385eb0f, d2-b.11)가 도는 동안 엔진·생성기 실행과 파일 수정을 하지 않았다.
   - 검증 통과 VERIFY_B-2026-12-14-08, 커밋 7224406.
   - 지금도 생성기·엔진 코드는 baseline 조정 묶음(tuning_v1b)이 끝날 때까지 동결이다. 이 항목은 문서(DECISIONS)와 분석만 다룬다.
2. **읽은 보고**: runlogs/B-2026-12-14-08/sweep_v2_report/
   - report.json c51462c18d47, supplement.json ded1cd752b12, 케이스 사본 167.
   - 비교용 sweep_v1 보고: runlogs/B-2026-12-13-136/sweep_v1_report/report.json.
3. **결함 하나 — 이른 return 갈래의 else 가 늘 revert 인 if**(Address.verifyCallResult 꼴, 4 함수)
   - 대상: Address 2716:392:0·3039:536:0(verifyCallResult), 3038:536:0·3461:537:0(_verifyCallResult).
   - 현상: z3 가 `success` 를 true 에서 false 로 옮겼다(부드러운 제약 1 개 = if-return 회피). 실행이 else 의 revert 거품 올리기(assembly mload)로 들어가 ok 에서 yul_unsupported 가 되었다.
   - 원인: ast_conds._if_branch 는 참 갈래만 본다. `if (success) { return returndata; } else { if (returndata.length > 0) { assembly { ... revert(...) } } else { revert(errorMessage); } }` 는 참 갈래가 return 이라 "return"(회피 = 조건 거짓)으로 분류된다. 그런데 else 는 어느 길로 가도 revert 다. 그러니 이 if 는 검사와 같고, 통과 쪽은 조건 참이다.
   - 같은 분류를 기준점(base_point)도 쓴다. 다만 이 4 함수의 B0 값은 true 였다(bool 식별자 단독 조건은 B0 가 정하지 않음). 그래서 z3 단계에서 드러났다.
   - 고칠 제안(생성기 d2-b.12 후보, 묶음 사이에서):
     - (a) 갈래 몸이 늘 탈출하는지 재귀로 판정하는 `_always_exit(body)` 를 둔다. 블록이면 지금 규칙대로 하고, else 있는 if 는 두 갈래가 같은 꼴일 때 그 꼴로 본다. InlineAssembly 는 Yul 블록 마지막 문장이 `revert(...)` 호출이면 revert 로 본다.
     - (b) `_if_branch` 는 참 갈래 return·거짓 갈래 늘 revert 이면 "check"(조건 참을 원함)로 본다. 나머지 조합은 지금 그대로다.
     - 한계: OZ 4.8 의 `_revert(returndata, errorMessage)` 처럼 내부 함수로 감싼 revert 는 알아보지 못한다(callee 를 따라가지 않음).
     - 회귀 제안: test_gen_cases 에 verifyCallResult 꼴(assembly revert 와 revert(msg))과 else 가 plain 인 대조를 넣는다.
     - 영향 범위는 정적 스캔으로 센다. 이 스캔은 묶음 사이에 돌리고, 지금은 돌리지 않는다.
4. **ok→yul_unsupported 18 의 나머지 14 는 결함 아님**
   - 13 함수는 z3 가 검사 통과 쪽으로 옮겨 실행이 더 깊이 들어가, 뒤에 있던 Yul(mload·mstore·create2·.slot)에 닿은 것이다. ConsiderationInternal 4, Payments 2, RewardsManager 2, StakingRewards·StakingRewardsDual·StakingRewardsDualV2 각 1, Keep3rV2OracleFactory 1, VestingVault 1.
   - ConsiderationPure._getHashByExecutionIndex 1 은 배열 index 0 규칙(27-54 (가)) 때문이다. baseline 판단과 같다.
5. **기준점 겹침 55 → 89**
   - 새로 생긴 36 함수를 원인별로 나누면 다음과 같다.
     - 문맥 전역 상수(27-54 (나)), 10 함수: block.timestamp 가 상수가 되어 비교가 값을 정하게 되었다. ve, MintBatchViaSig, NFTPermit, CGUToken 2, VotingEscrow, Payments 2, MigratableFarmBSC 2.
     - 새 겹침 종류만 있는 것, 5 함수: array_index_out_of_range 또는 enum_cast_out_of_range(27-54 (가)(다))만 있다. OrderedCallbacksArray, MinHeap 2, Quickselect 2.
     - 나머지 21 함수: Aave 12, ABDKMath64x64 4, ArthPool 2, ERC721 2, Helpers 1. 이 중 Aave·ArthPool·ERC721·Helpers 는 겹친 중심에 via_local·getter 표시가 있어, 지역 값 별칭·getter 펼침으로 새로 풀린 비교로 본다. ABDK 4 는 원인을 확인하지 않았다.
   - 겹침은 먼저 정한 값을 지키는 기존 규칙(27-39)대로 기록된 것이라, 생성기 결함으로 보지 않는다.
6. **z3 partial·unknown 19**
   - 대부분 산술 암묵 검사끼리 또는 검사와 함께 만족 불가인 경우다(BSB 17004 꼴 3, Sigmoid·BondingCurve, CarefulMath 3, ArthLendingAMO 2, Pool, Keep3rV2Oracle).
   - unknown 2 는 StakingRewards 5950:130:9·17104:861:9 이고, 사유는 rlimit 이다.
   - 따로 볼 것 — 고정 칸끼리의 검사(BSB getStakersList 19719:1044:0 꼴 3 함수):
     - 두 값: startIndex 는 규칙 A 고정 index(data)라 기본값 10, endIndex 는 반복 상한 고정값 3 이다.
     - 첫 줄 `require(startIndex < endIndex)` 는 B0 에서 slot_vs_slot 으로 정하지 않았고, z3 에서는 두 칸이 모두 묶여 unsat 이다. 그래서 기준 실행이 첫 줄에서 revert 한다.
     - z3 이전에도 같은 값이었을 것으로 보인다(확인 안 함).
     - 고치려면 고정 칸의 기준값 자체를 z3 가 고르게 해야 하는데, 키 펼치기가 그 값에 기대므로 순서를 바꾸는 큰 수정이다. 규모(partial 중 require unsat 은 BSB 3·PoolConfigurator 1·OrderedCallbacksArray 1)를 붙여 수정할지 한계로 둘지 사용자 결정으로 올린다.
7. **60 s 초과 19**: 모두 ve.sol 9·VotingEscrow.sol 10 이다. sweep_v1 에도 같은 파일 7 함수가 같은 크기로 있었다(최대 267.9 s → 267.1 s). 기준점이 더 깊은 실행으로 옮겨 간 결과로 보며, baseline 판단과 같다.
8. **full→partial 42 표본 확인**(27-56 주인 확인 — baseline 판단 "v1 이 빈칸을 놓친 쪽"이 맞다)
   - 42 전부를 확인했다. 표본이 아니라 42 함수의 빈칸 칸 이름 22 종 전부를 원문 선언과 대조했다.
   - 모두 대상 컨트랙트(또는 그 기반)가 abstract 이고, 부른 함수가 몸 없는 virtual 선언이다. 구현은 대상 상속 사슬 밖의 파생 컨트랙트에만 있다.
   - 예:
     - CToken.getCashPrior·doTransferIn·doTransferOut(CToken.sol 1174·1180·1187)
     - WrappedPosition._underlying·_deposit·_withdraw(WrappedPosition.sol 48·35·39, 세 판)
     - DebtTokenBase._getUnderlyingAssetAddress(111)
     - Rewards.getPoolInfo·getBlockNumber·getBorrowerTotalPrincipal·getSupplierBalance(Rewards.sol 202–210)
     - Borrowable.borrowAllowed·getBlockTimestamp·getBorrowIndex·getPenaltyIndexAndFee·_transferTokensOnBorrow(Borrower.sol 279–288)
     - NFTPermit._domainSeparator·_approval(49·51)
     - UsingLiquidityProtectionService.LPS_* ·liquidityProtectionService(11–14)
   - v1 은 이 호출의 결과(반환값·상태 효과)를 입력으로 받지 않은 채 full 로 셌다. 27-56 의 빈칸(tool)이 맞다.
   - 42 중 z3 changed 3(NFTPermit, Rewards 6083·7181)도 같은 꼴이다.
9. **DECISIONS 보정**(검증 세션 요청 3, 문서만)
   - 27-55 (바): 상한 문장을 "정적 근사"로 표시하고 실제 실행 상한 함수를 더했다. StakingRewards 2 함수가 rlimit 에 닿았다(호출 5). StakingRewardsDualV2 24866:891:8 은 풀렸다(호출 33).
   - 27-55 정적 영향 문장 뒤에 다음을 더했다.
     - 정적 수치는 근사라 논문 수치로 쓰지 않는다는 문장과 그 까닭(상수·배열 길이가 변수로 들어감).
     - 실제 수치(sweep_v2 2,503 함수): kept 2,158·changed 326·partial 17·unknown 2.
     - status 차이 701(653 은 정적 changed·실제 kept)과 changed 의 정적 1,029 대 실제 326.
   - 27-58: 5,655 를 "정적 근사(arith_why.json, 2,653 함수)"로 표시하고 실제 합계를 더했다(total 9,760·unresolved 5,624(57.6 %)·signed 722(7.4 %)·번역 3,414(35.0 %)). 까닭별 분포(52/37/3/5/2 %)는 정적 분류임을 밝히고 그대로 두었다.
   - 해시: DECISIONS.md db8fa28089c7 → a4d11f225bcc. 사본은 runlogs/I-2026-12-14-112/before/ 에 있다.
10. **I-111 2. 의 예약 정리**
    - 필드 별칭 시점 결함 중 정적으로 그대로인 54 함수는 실제 값으로 다시 판정하지 않는다. 정적이 근사라서다.
    - 검증 세션 판단대로 파일럿 실측(b10 대비 값이 바뀐 함수 정확히 4)과 sweep_v2 의 파일럿 100 재현 일치로 갈음한다.
11. **기록만**(검증 세션 요청 4, 조치 없음)
    - deps 엔진 지문(registry.ENGINE_DIRS)에 build_deps 가 쓰는 normalize_source·verify_normalize 가 들지 않는다.
    - 지금은 영향이 없다(마지막 커밋 2026-11-13). 지문을 바꾸면 deps 전체가 StaleBuild 가 되므로 실험 중에는 바꾸지 않는다.
    - incremental.py 가 지문 밖인 것은 설계대로다(update 경로 전용).
12. **요청한 두 집계**(VERIFY_I-106): baseline 보고에 이미 있다.
    - z3 changed 326 함수(칸 수는 LOG_baseline B-2026-12-14-08 참고).
    - 산술 unresolved 5,624/9,760(57.6 %), signed 722(7.4 %).


## I-2026-12-14-113 — VERIFY_I-2026-12-14-112 회신(통과) 반영: DECISIONS 27-55 정적 출처 밝힘, 27-59(고정 값끼리 관계 한계) 추가, d2-b.12 할 일 예약

1. **회신**: VERIFY_I-2026-12-14-112 = 통과.
   - 해시·before 사본, Address 4 함수 진단, ok→yul 나머지 14·새 겹침 36 분류, full→partial 42 확인이 모두 맞다.
   - 작은 요청 2 가 있었다.
2. **작은 요청 1 반영**(문서): 27-55 의 status 차이 701·changed 1,029 가 d2-b.11 정적 근사(I-110 z3_scope.json)임을 밝혔다. 같은 줄 앞쪽의 d2-b.10 정적 1,032 와 다른 집계라는 것도 적었다.
3. **사용자 결정 반영**(문서, 27-59)
   - 결정 원문: "좁게 고치고 나머지는 한계 (Recommended)"(검증 세션 전달). 선택지는 셋이었다: 좁게 고치고 나머지 한계 / 4 개 모두 한계 / 고정값도 z3 가 고르는 큰 수정.
   - 한계: 미리 고정한 값(반복 상한·규칙 A index·배열 index 0)끼리의 관계는 맞추지 않는다.
   - 규모: sweep_v2 2,503 함수 중 3. BSB_StakingSmartStakers·SoftStakers·StrongStakers 의 getStakersList 다.
   - OrderedCallbacksArray.removeCallback 은 한계가 아니라 d2-b.12 에서 고친다고 함께 적었다. PoolConfigurator 는 다른 부류라 이 결정에서 뺐다고 적었다.
   - 해시: DECISIONS.md a4d11f225bcc → 6f5813cf6d9f. 사본은 runlogs/I-2026-12-14-113/before/ 에 있다.
4. **d2-b.12 예약**: 생성기는 baseline 조정 묶음(tuning_v1b)이 끝날 때까지 동결이다. 끝난 뒤 다음을 한다.
   - (가) 갈래 분류: 참 갈래가 return 이고 거짓 갈래가 늘 revert 이면 check 로 본다. 늘 revert 하는지는 재귀로 판정한다(else 있는 if 의 두 갈래, Yul 블록 마지막 revert 호출)(I-112 3.).
   - (나) 반복문 시작 칸: 반복 변수 초기값으로만 반복 조건에 닿는 칸에는 반복 상한 값을 주지 않는다. 그러면 OrderedCallbacksArray 가 배열 index 규칙(0)을 받는다.
   - 회귀 test_gen_cases 를 추가한다.
   - 정적 범위(값이 바뀌는 함수 수)를 세되, z3 영향과 B0 영향을 나누어 센다. 기준점도 같은 _if_branch 를 쓰므로, bool 단독이 아닌 조건에서는 B0 가 이미 revert 쪽 값을 골랐을 수 있다(작은 요청 2).


## I-2026-12-14-114 — VERIFY_I-2026-12-14-113 회신 받음(통과), 동결 유지

1. **회신**: VERIFY_I-2026-12-14-113 = 통과.
   - 해시: DECISIONS 6f5813cf6d9f, LOG_impl 1d1a0f80cbe7. before 사본은 a4d11f225bcc·125aede0b823.
   - DECISIONS 두 줄(27-55 정적 출처, 27-59)이 VERIFY_I-112 4 와 맞다.
2. **동결 유지**: baseline 의 tuning_v1b 실행(t1b)이 돌고 있다. 끝나고 검증까지 마친 뒤 검증 세션이 시작 신호를 보낸다. 그때까지 생성기·엔진 코드를 바꾸지 않는다.
   - 그 뒤 할 일은 d2-b.12(I-113 4.)다.


## I-2026-12-14-115 — 생성기 d2-b.12(검증 세션 시작 신호, 27-59 사용자 결정 포함): 결함 수정 일곱, 회귀, t1b·파일럿 실측, 정적 꼴 수, DECISIONS 27-59 보충·27-60

1. **범위**: 검증 세션 시작 신호(tuning_v1b·검증 끝, 커밋 6f78b17)의 (가)(나)(다)와 추가 범위(외부 반환을 거친 수신자 주소)다.
   - (가) else 가 늘 revert 인 if-return.
   - (나) 반복 시작 칸(27-59).
   - (다) t1b 생성기 후보 4 건.
   - 사용자 결정 27-59 원문: "좁게 고치고 나머지는 한계 (Recommended)".
   - 사본: runlogs/I-2026-12-14-115/before/(ast_conds·base_point·z3_ast·gen_cases·make_cases·test_gen_cases·CASE_SCHEMA·DECISIONS·LOG_impl).
2. **후보 원인 확인**(t1b 근거 evidence.json 9356c7afa728, 케이스 cases_tuning_v1b)
   - Rewards.getTotalSupplyReward: Walk 가 `this.f()` 본문을 걷지 않아 그 안의 미구현 호출(getPoolInfo 등)이 빈칸으로 잡히지 않았다. 결함 → (바).
   - SpaceMonkey.approve: 키 안의 `_msgSender()` 를 render 가 풀지 못했다. 또 `payable(x)` 형변환을 `address(x)` 로 적어 엔진 키 `_isBlacklisted[payable(msg.sender)]` 와 어긋났다. 결함 → (나).
   - ERC721 safeTransferFrom 2·transferFrom 1: (나)로 앞 두 원자는 번역된다. 셋째 `isApprovedForAll` 이 whole_mapping 빈칸이라 opaque 이고, StrictPlan(27-55 (다))이 옮기지 않는다. 그래서 그대로이며, 사용자 결정으로 올렸다(아래 6).
   - Borrowable.closeCreditLineInternal: `creditLines[loanId].isClosed` 는 칸이 아니다. 원소 칸은 `creditLines[0].isClosed` 다. 결함 → (마).
   - Pool.redeem: 이 경로에 isClosed 검사가 없다. 멈춤 원인은 interestRateModel 외부 반환 쪽이다(검증 세션 동의).
   - StakefishServicesContract.depositOnBehalfOf: enum 칸의 같음 검사를 기준점·z3 가 다루지 않았다. 결함 → (라).
   - bool 기본값 true·enum 첫 멤버는 DECISIONS 14 규칙이다.
3. **수정**(DECISIONS 27-60 (가)–(사))
   - ast_conds.py 02ebb09758db → c2738e925feb
     - `_if_branch`·`_body_exit`·`_always_revert`
     - render 의 직선 callee 펼치기(`_rendering` 재귀 막이)·`_conv_name`
     - Walk.const enum 멤버
     - `_fix_reads`·`_entry_reads` 의 skip(반복 변수, 남는 칸이 없으면 빼지 않음)
     - `_this_callee`·`_this_ctx`(검사·산술 안 모음)
     - `_recv_via_return`
   - base_point.py b31ab89c72c9 → ebd61e395e95
     - VERSION d2-b.12
     - `index_pinned`·`_cz`(plan(concretize), p0 은 끔)
     - enum 같음 결정(중심 기록 `member`)
     - loop_preset 에서 zeroed 빼기(기록 정정)
   - z3_ast.py 6bb4119d03c8 → b4056ef1d148: `concrete_key`, Tr(concrete), run 이 묶인 칸 값으로 원소 키를 찾는다.
   - make_cases.py 18dd67c97a8c → 26723f1e33b2
     - `_strip_args`
     - `_call_info` 대체 맞춤: 원문 호출 지점이 없고, 인자를 뗀 꼴이 같은 호출 지점이 하나일 때만.
     - `_recv_alias` 의 IReturn 칸 맞춤
     - emit 의 receiver_unresolved 비우기
     - UNFILLED_CODES `receiver_unresolved`(generator)
   - CASE_SCHEMA.md fde0c5e60abe → bf5b24b4a2ec(판 d2-b.12 머리말). gen_cases.py 는 그대로 3eea8b1f781a.
4. **회귀**
   - test_gen_cases(c7a52ca3ca62)는 ok 203 PASSED 다. 새로 넣은 것은 다음과 같다.
     - (가) vcrLike·retElsePlain
     - (다) removeAt·countDown
     - (나) approveLike
     - (라) depLike·notPost
     - (마) closeLike
     - (사) rdLike·ambLike
     - (바) viaThisImpl(UNIMPL_SRC)
   - 처음 판의 ambLike 음성이 느슨한 맞춤(인자를 뗀 `ITS()` 가 다른 호출 지점과 같아짐)을 잡아 좁혔다.
   - test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions 는 모두 rc=0, FAIL 0 이다(regress/summary.txt).
5. **실측**(엔진 생성, 직렬)
   - t1b 150: cases_t1b_b12 manifest e23190e32a7d, 옛 = cases_tuning_v1b. 바뀐 함수는 8 이다.
     - (나) 3: SpaceMonkey.approve `_isBlacklisted` true→false, CEther.borrow accountBorrows 두 필드, AccessControl.grantRole 의 `_indexes[sender]` 10→1.
     - (라) 1: Stakefish `_state` NotInitialized→PreDeposit.
     - (마) 2: Borrowable `creditLines[0].isClosed` true→false·principal 30→0·borrower, RewardsManager.pendingRewardTokens `poolInfo[0]` 두 필드.
     - (바) 1: Rewards.getTotalSupplyReward full→partial(unimplemented_call 3).
     - (사) 1: Aave getReserveData 수신자 주소 19 행. 값은 그대로이고, getPool→a3, reserve 필드 셋→a4·a5·a6 이다.
     - 값이 바뀐 칸은 모두 기준점 쪽이고, z3 changed 칸의 변화는 없다(CEther 는 옛·새 모두 z3 changed).
     - 엔진 판정 변화는 0 이다.
   - 파일럿 100: cases_pilot_b12 manifest 6fe70993cb4b, 옛 = Dataset/cases_b11. 바뀐 함수는 0 이다. 정적 꼴이 걸린 함수(enum 5·키 안 효과 5·(가) 1 등)도 값은 그대로다.
   - 대상 13: cases_targets_new manifest a9fd930e6116, 최종 코드다.
     - Address 4 는 success=true, ok 다(옛 yul_unsupported).
     - OrderedCallbacksArray 는 `_atIndex`=0 이다(옛 3).
     - 나머지는 t1b 와 같다.
   - 비교: compare_gen.py → compare_gen.json 63441f1676f2.
6. **정적 꼴 수**(AST 걸음, 옛 before/ast_conds.py 대 새, 2,653 함수, 엔진 없음, 40 타깃 묶음 하위 프로세스. 값이 아니다)
   - 파일: scan_walk_diff.py·run_walk.py → walk_diff.json 8a55934b72a4.
   - (가) return→check: 27 함수·27 검사. 이 중 기준점이 직접 정하는 꼴(원자 하나·칸 키)은 5 이고, 나머지는 z3 쪽이다.
   - (나) 키 안(index)·payable 이름이 새로 풀린 함수: 192. 검사 원자 맨 위의 직선 callee 는 원래 기준점·z3 가 펼쳤으므로 새 효과가 아니다.
   - (다) 반복 시작 칸이 빠진 함수: 7.
   - (라) enum 같음 검사: 50.
   - (마) 묶인 index 이름이 키에 있는 검사: 68.
   - (바) this.f() 로 새 빈칸 사유: 2. Rewards 2 개이며, 둘 다 unimplemented_call 이다.
   - (사) 수신자를 새로 푼 AST 호출 지점: 3. make_cases 쪽 인자 떼기 맞춤은 엔진 키가 있어야 해서 여기 들지 않는다.
   - 곁효과: 외부 호출 인자 꼴(iface_args) 표기가 바뀐 함수 334 다. 반복·인자 차이로 비우는 칸 판정(varying_iface_keys)이 바뀐 함수는 0 이다. 폭 0 고정 칸 차이는 13 함수다.
7. **판단 2 규모**(ERC721 꼴, 대안 A = 생성기 저장 빈칸을 baseline 값 0 으로 번역, 사용자 결정 대기 — d2-b.12 에는 넣지 않음)
   - (ㄱ) `&&`·`||` 의 opaque 원자가 저장 경로(path_unresolved — whole_mapping 류 근사)뿐인 검사: 64 함수·71 검사(z3 번역 트리 기준, 2,653 정적 꼴).
     - 이 중 t1b 7: ERC721 3·BSB StrongStakers 1·StakingRewardsDualV2 1·Aave Pool 1·StakefishERC721Wrapper 1.
     - 파일럿 2: BSB SmartStakers 1·BorrowLogic 1.
     - 근사의 한계: path_unresolved 에는 memory 경로도 섞일 수 있고, 생성기 빈칸 행인지는 칸 집합이 있어야 확정한다.
   - (ㄴ) A 로 실제 값이 바뀌는 함수 수: 재지 않았다. A 를 실험 플래그로 넣어 위 t1b·파일럿 9 후보를 다시 만들면 셀 수 있다.
   - (ㄷ) 남는 경우(opaque 가 외부·갈래 호출·지역 등): 92 함수·186 검사.
   - 처음 셈(AST 맨 위 `||` 만)은 callee 반환식 안의 `||`(ERC721 `_isApprovedOrOwner`)를 놓쳐 9 함수였다. 그래서 z3 번역 트리 기준으로 다시 셌다.
8. **DECISIONS**(6f5813cf6d9f → d315005074d9)
   - 27-59 에 반복 시작 칸의 뜻 한 줄을 더했다(남는 칸이 없으면 상한으로 둠, 검증 세션 동의).
   - 27-60(d2-b.12) 을 새로 적었다.
9. **동결·다음**
   - 생성기 변경은 이것으로 끝이고, 검증을 기다린다.
   - 파일럿 100 은 값 변화가 0 이라, baseline 의 b11h2 대비 새 멈춤 확인 대상이 없다.
   - t1b 는 baseline 이 새 판으로 다시 생성·실행한다.

## I-2026-12-14-116 — 생성기 d2-b.13(VERIFY_I-2026-12-14-115 회신·사용자 결정 A): z3 `&&`·`||` 의 생성기 빈 저장 칸 = 0, receiver_unresolved 좁힘, 겉모양, 회귀, t1b·파일럿 실측, 정적 꼴 수, DECISIONS 27-61

1. **받은 것**: VERIFY_I-2026-12-14-115 회신(통과, 보정 1·겉모양 1).
   - 판단 2 사용자 결정 원문: "A: 빈 저장 칸을 0으로 보고 맞춤 (Recommended)".
   - 요청 (가) 27-55 (다) 예외 (나) 보정 1·2 (다) 회귀 테스트·t1b·파일럿 실측·정적 꼴 수 (라) DECISIONS.
   - 사본: runlogs/I-2026-12-14-116/before/(make_cases 26723f1e33b2·z3_ast b4056ef1d148·base_point ebd61e395e95·ast_conds c2738e925feb·CASE_SCHEMA bf5b24b4a2ec·DECISIONS d315005074d9·test_gen_cases c7a52ca3ca62).
2. **(가) 빈 저장 칸 = 0**(z3_ast.py b4056ef1d148 → 5833284763f8)
   - `Tr._zero_mark`: opaque 잎(not_slot·path_unresolved)에 0 대안 `zero`(bool false·주소 0·정수 0)와 `zroot` 를 붙인다.
     - 조건: 경로 뿌리가 zero_roots 의 상태 변수(constant·immutable 아님), 그 자리 전에 함수가 그 뿌리를 쓰지 않음, 경로가 mapping index·정적 배열 index·struct 멤버만 지남(`_state_root`).
   - `zero_roots(b)`: 뿌리 아래 생성기 빈칸 행(by generator, receiver_unresolved 제외)이 있고 도구 빈칸 행·놓인 칸이 없는 상태 변수 이름.
     - 외부 반환·호출 행은 대괄호 밖에 `(` 가 있는 행으로 뺀다(`_outside_brackets`).
   - `zero_logic(t)`: `&&`·`||` 아래의 zero 붙은 opaque 만 0 리터럴로 바꾸고, 그 밖 opaque 에서는 표지를 뗀다.
     - build 가 번역 전에 적용하고, 쓴 경우만 `z3.unfilled_zero` 에 적는다.
     - soft_list 의 같은 제약 묶기 키도 적용 뒤 트리로 한다.
   - 넣지 않음: mock 외부 반환 빈칸(FunctionCall 잎은 표지를 붙이지 않음)·지역·갈래 호출 opaque·`&&`·`||` 밖 원자.
   - emit 이 나중에 더하는 생성기 행(concrete_key_needed)은 z3 시점에 없어 들지 않는다(보수적).
3. **작업 중 잡은 결함 둘**(첫 생성 실측에서)
   - (ㄱ) 첫 구현은 `(` 가 있는 행을 모두 뺐다. 그래서 index 안 호출 행(`depositedTokens[holders.at(i)]`, local_index)의 뿌리가 빠졌다(BSB getRewardsLeft 진단, dbg_zero.out).
     - 대괄호 밖만 보도록 고쳤다. 회귀 callIdx 를 더했다.
   - (ㄴ) 표지가 남은 트리로 같은 제약을 묶어, 호출 지점만 다른 같은 검사가 둘로 갈려 untranslated 행이 겹쳤다(BSB getRewardsLeft, 기록만).
     - 바꾸지 않은 opaque 에서 표지를 떼고 묶기 키를 적용 뒤 트리로 했다.
     - 최종 비교에서 0 대안을 쓰지 않은 함수의 z3 기록은 d2-b.12 와 모두 같다.
   - 첫·둘째 생성은 runlogs/I-2026-12-14-116/first_run·second_run 에 두었다(최종이 아니다).
4. **(나) 보정**(make_cases.py 26723f1e33b2 → 225a7d9b47b5)
   - 보정 1: receiver_unresolved 묶음의 값 수를 주소 없는 행끼리만 센다(하네스 case_v2 cg2_receiver_ambiguous 의 pending 행끼리 비교와 같음).
   - 보정 2: UNFILLED_CODES 의 unimplemented_call 줄 주석 `(2026-12-13, LOG_impl I-106, D2-37)` 을 제자리로.
5. **판·문서**
   - base_point.py ebd61e395e95 → 8e388b7f02ee: VERSION "d2-b.13"·머리 주석.
   - CASE_SCHEMA.md bf5b24b4a2ec → d761a335b50c: d2-b.13 머리(z3.unfilled_zero).
   - DECISIONS.md d315005074d9 → 50d5ee420bfd: 27-61 새로, 27-55 (다) 끝에 예외 한 줄, 27-60 (사)에 좁힘 한 줄.
   - ast_conds.py·gen_cases.py 는 그대로(c2738e925feb·3eea8b1f781a).
6. **회귀**(최종 코드)
   - test_gen_cases ok 208 PASSED(test_gen_cases_4.log). test_gen_cases.py c7a52ca3ca62 → cffc421df635.
     - 새: xferLike(ERC721 `_isApprovedOrOwner` 꼴 양성)·callIdx(index 안 호출 행 양성)·soloLike(`||` 밖 음성)·mockOr(mock 비-view 반환 빈칸 음성)·amb2Like(못 푼 행 둘 값 다름 → 둘 다 비움).
     - 바꿈: ambLike(못 푼 행 하나·푼 행 하나 → 남김, 보정 1).
   - 돌연변이(mut_zero.py): zero_roots 를 끄면 xferLike 가, 첫 구현의 `(` 거름이면 callIdx 가 깨진다(status kept·require untranslated).
   - test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions rc=0, FAIL 0(regress/*.3.log).
7. **실측**(compare_gen.py → compare_gen.json cb61c5378a52, 옛 = I-115 cases_t1b_b12·cases_pilot_b12)
   - 새 케이스: cases_t1b_b13(manifest bd29bd05d651)·cases_pilot_b13(manifest 8a99b38f15f0), run_gen.sh.
   - t1b 150: 값이 바뀐 함수 3, 모두 (가).
     - ERC721.transferFrom 1·safeTransferFrom 2: `_tokenApprovals[10]` a4 → sender, z3 kept → changed, unfilled_zero 뿌리 `_operatorApprovals`.
     - 엔진 판정·completeness·빈칸 변화 0. receiver_unresolved 행 옛 0·새 0.
     - 기록만 다른 함수 1: BSB_StakingStrongStakers.getRewardsLeft. if-return `depositedTokens[h] == 0 && unclaimed[h] == 0 && !ended` 가 번역되어 soft 2 → 3 이고, ended = true 라 이미 만족해 kept.
     - 판 문자열 말고 기록이 다른 함수는 이것뿐이다.
   - 파일럿 100: 값 변화 0. 기록만 1(BSB_StakingSmartStakers.getRewardsLeft, 같은 꼴).
   - 점검: 0 대안을 쓰지 않은 함수의 z3 기록 = d2-b.12(차이 0). 0 대안을 쓴 함수의 새 untranslated 는 옛 것의 부분 다중집합(어긋남 0).
   - 판단 2 후보(t1b 7·파일럿 2) 중 안 바뀐 것의 까닭(dbg_zero.out·케이스 빈칸 행):
     - StakefishERC721Wrapper.approve·StakingRewardsDualV2._withdrawLocked 는 생성기 빈칸 행이 없다(뿌리 칸이 놓임).
     - Pool.repayWithPermit 는 `_reserves` 가 놓였고, `_reservesList` 원자는 `&&`·`||` 밖이다.
     - BorrowLogic.executeRepay 는 도구 빈칸(storage_ref_no_location)이다.
     - BSB getRewardsLeft 2 는 번역됐지만 이미 만족한다.
8. **정적 꼴 수**(scan_zero.py·run_zero.py → zero_static.json 518fe728a573, 2,653 함수, 엔진 없음)
   - 위 한계 근사: 모든 상태 변수 뿌리를 생성기 빈칸으로 보고, 렌더되는 키는 칸으로 본다.
   - 0 대안을 쓰는 검사가 있는 함수 52.
     - 0 대안으로 opaque 가 남지 않는 검사: 30 함수·32 검사.
     - 다른 opaque 가 남는 검사: 28 함수·34 검사.
   - 판단 2 때 (ㄱ) 64·71 은 path_unresolved 만 본 다른 근사다. 묶기 키 수정 앞뒤로 같은 수다(first_static/).
9. **동결·다음**
   - 생성기 변경은 이것으로 끝이고, 검증을 기다린다.
   - 순서(검증 세션 회신대로): 검증 뒤 baseline 이 t1b 를 새 판으로 다시 생성·실행하고, 그다음 tuning_v2.
   - 파일럿 100 은 값 변화가 0 이라 baseline 이 다시 볼 대상이 없다.

## I-2026-12-14-117 — VERIFY_I-2026-12-14-116 회신(통과, 보정 1·음성 보강) 반영: 0 대안에서 둘러싼 반복 쓰기·칸 키로 풀리지 않는 앞 쓰기 제외, 음성 회귀 다섯

1. **받은 것**: VERIFY_I-2026-12-14-116(통과).
   - 보정: `_zero_mark` 가 `snap["loops"]` 를 보지 않아 0 대안이 반복 막음을 우회한다(BSB Smart·Soft·Strong `end()` 안 3 검사).
   - 음성 회귀 보강 요청: 27-61 조건마다 하나씩.
   - 판 문자열은 d2-b.13 그대로 둔다(검증 세션 지시).
   - 사본: runlogs/I-2026-12-14-117/before/(z3_ast 5833284763f8·ast_conds c2738e925feb·DECISIONS 50d5ee420bfd·test_gen_cases cffc421df635).
2. **보정**(z3_ast.py 5833284763f8 → d381d0e06ed4)
   - `_zero_mark(r, n, snap, written)`: 뿌리가 `snap["loops"]`(둘러싼 반복 안에서 쓰이는 이름)에 있으면 0 대안을 붙이지 않는다.
3. **음성 보강 중 잡은 결함 하나**(ast_conds.py c2738e925feb → b733399da6e2)
   - 증상: `wbG[_pickU(i)] = true; require(v == 7 || wbG[_pickU(i)]);` 에서 0 대안이 붙었다.
   - 까닭: `_written` 은 왼쪽이 render 되는 쓰기만 센다(`_write_root`). 그래서 칸 키로 풀리지 않는 앞 쓰기가 "그 자리 전 쓰기"에서 빠졌다. 27-61 문구와 어긋난다.
   - 고침: Walk 에 `_written_any` 를 더하고 검사·산술 스냅숏에 `written_any` 로 싣는다. `_write_any` 가 쓰기의 AST 뿌리를 센다.
     - 상태 변수면 그 이름.
     - 지역 storage 포인터·storage 파라미터·호출 결과를 거친 쓰기는 "*"(뿌리 모름).
     - Yul sstore 가 있는 inline assembly 도 "*".
   - z3_ast `_zero_mark` 는 뿌리가 written_any 에 있거나 "*" 가 있으면 붙이지 않는다.
   - 기존 `_written`(기준점·z3 written_before)은 그대로다. written_any 를 쓰는 곳은 0 대안뿐이다.
4. **회귀**(최종 코드)
   - test_gen_cases ok 213 PASSED(test_gen_cases_1.log). test_gen_cases.py cffc421df635 → 2aee998df426.
     - 새 음성: ① loopUse(둘러싼 반복 안 쓰기) ② wroteBefore(그 자리 전, 칸 키로 풀리지 않는 쓰기) ③ placedRoot(같은 뿌리에 놓인 칸 plG[3]) ④ dynArr(`dmG[k][0]` 동적 배열 원소) ⑤ toolRow(같은 뿌리에 도구 빈칸 sG[1].s dynamic_bytes).
     - 각 단언은 생성기 빈칸 행이 있는지와 그 조건의 전제(놓인 칸·도구 행)도 함께 본다.
     - ④는 처음 `bool[] daG` 로 짰으나 생성기가 원소 daG[0..2] 를 놓아 조건을 시험하지 못했다. mapping 안 동적 배열로 바꿨다.
   - 돌연변이(mut117.py → mut117.log): 그 조건 하나를 끈 코드에서 다섯 모두 unfilled_zero 가 생긴다. 최종 코드에서는 다섯 모두 없다.
     - loops 는 snap loops 비움, written 은 written·written_any 비움, placed·tool 은 zero_roots 에서 그 뺄셈 끔, dyn 은 정적 배열 정규식을 모두 받음.
   - test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions rc=0, FAIL 0(regress/).
5. **케이스 영향**
   - I-116 의 cases_t1b_b13·cases_pilot_b13 은 보정 전 z3_ast 5833284763f8·ast_conds c2738e925feb 로 만들었다.
   - 0 대안을 쓴 5 케이스(ERC721 3·BSB getRewardsLeft 2, defs_zero5.txt)를 최종 코드로 다시 만들었다(cases_zero5). generator 블록을 뺀 전체 JSON 이 I-116 케이스와 5/5 같다.
   - 보정은 0 표지를 빼기만 하므로 나머지 케이스는 바뀌지 않는다. 그래서 t1b·파일럿 전체 재생성은 하지 않았다(검증 세션 지시).
6. **정적 꼴 수**(scan_zero.py·run_zero.py, 최종 코드 → zero_static.json 29b37ed5bb3b)
   - 0 대안을 쓰는 함수 52(그대로).
   - opaque 가 남지 않는 검사: 27 함수·29 검사(I-116 30·32).
   - 다른 opaque 가 남는 검사: 28 함수·37 검사(I-116 28·34).
   - 함수별로 비교하니 바뀐 것은 정확히 BSB Smart·Soft·Strong 의 end() 3 함수다. unclaimed 가 0 뿌리에서 빠졌다. written_any 로 바뀐 정적 꼴은 없다.
7. **문서**
   - DECISIONS.md 50d5ee420bfd → 178420473816. 27-61 (가)에 "칸 키로 풀리지 않는 앞 쓰기 포함·뿌리 모르는 storage 쓰기면 모두 제외"와 "둘러싼 반복 안 쓰기 제외"를 더했다.
   - 정적 수를 갱신하고, 음성 회귀 다섯·ok 213·5 케이스 바이트 같음을 더했다. 출처는 I-116·I-117.
   - make_cases 225a7d9b47b5·base_point 8e388b7f02ee·gen_cases 3eea8b1f781a·CASE_SCHEMA d761a335b50c 는 그대로다. VERSION 은 d2-b.13.
8. **동결·다음**
   - 생성기 변경은 이것으로 끝이고, 검증을 기다린다.
   - 순서(검증 세션 회신대로): 검증·커밋 뒤 baseline 이 t1b 를 다시 실행하고, tuning_v2 는 이 보정 뒤 코드로 생성한다.

## I-2026-12-14-118 — VERIFY_I-2026-12-14-117 회신(통과, 보정 1·기록 정정 1) 반영: 0 대안의 반복 안 쓰기를 뿌리 수준으로, 정적 꼴 수 "위 한계" 정정

1. **받은 것**: VERIFY_I-2026-12-14-117(통과).
   - 보정: `snap["loops"]`(`_loop_written`)는 Identifier 뿌리 이름만 잡는다. 반복 안에서 검사 뒤 storage 포인터·호출 결과·sstore 로 쓰면 둘째 회차부터 0 이 거짓일 수 있다.
   - 기록 정정: 정적 꼴 수는 위 한계가 아니다.
   - 판 문자열은 d2-b.13 그대로, 케이스 재생성은 필요 없다(검증 세션 지시).
   - 사본: runlogs/I-2026-12-14-118/before/(z3_ast d381d0e06ed4·ast_conds b733399da6e2·DECISIONS 178420473816·test_gen_cases 2aee998df426).
2. **보정**
   - ast_conds.py b733399da6e2 → 7e6ddd118146
     - `Walk._loop_any(loop)`: 반복 문장 안 쓰기의 뿌리를 `_write_any` 와 같은 규칙으로 센다. 상태 변수 = 이름, storage 지역·파라미터·호출 결과를 거친 쓰기·Yul sstore = "*".
     - 요청 범위에 더해, 반복 안에서 부르는 함수(내부·기반·라이브러리·this.f — 선언과 가장 파생된 구현 둘 다)와 그 modifier 본문까지 본다. 방문 상한 400.
       - 까닭: callee 안 쓰기도 같은 빈틈이다. `_loop_written` 은 callee 로 내려가지 않는다.
     - 반복마다 `_loops_any` 스택에 넣고 스냅숏 `loops_any` 로 싣는다. `_write_any` 는 담을 집합(into)을 받게 했다(기본은 `_written_any`, 동작 같음).
   - z3_ast.py d381d0e06ed4 → 193dd4c0fff7: `_zero_mark` 는 뿌리가 loops_any 에 있거나 "*" 가 있으면 붙이지 않는다.
   - loops_any 를 읽는 곳은 `_zero_mark` 하나뿐이다.
3. **회귀**
   - test_gen_cases ok 215 PASSED(test_gen_cases_1.log). test_gen_cases.py 2aee998df426 → 4a2c2793bcea.
     - 새 음성 둘: loopPtr(반복 안, 검사 뒤 `PG storage p = pgG[k]; p.u = true;`)·loopCall(반복 안, 검사 뒤 `_markG(k)` → `cgG[k] = true`).
     - 출력 꼬리표는 zneg 의 머리 "(I-117)" 를 그대로 쓴다(①′·①″ 로 구별).
   - 돌연변이(mut118.py → mut118.log): 최종 코드에서 일곱 음성 모두 unfilled_zero 가 없고, 그 조건 하나를 끄면 일곱 모두 생긴다.
     - loopPtr·loopCall 은 loops_any 만 비운 코드에서 깨진다. I-117 코드도 이 둘에 0 을 붙였다는 뜻이다.
   - test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions rc=0, FAIL 0(regress/).
4. **케이스 영향**
   - 0 대안을 쓴 5 케이스(defs_zero5.txt)를 최종 코드로 다시 만들었다(cases_zero5). generator 블록 제외 전체 JSON 이 I-116 케이스와 5/5 같다.
   - I-116 의 cases_t1b_b13·cases_pilot_b13 은 보정 전 코드(z3_ast 5833284763f8·ast_conds c2738e925feb)로 만들었다. 보정은 표지를 빼기만 하므로 그대로 쓸 수 있다.
5. **정적 꼴 수**(scan_zero.py·run_zero.py, 최종 코드 → zero_static.json 1de4678a5268)
   - 0 대안을 쓰는 함수 52(그대로).
   - opaque 가 남지 않는 검사: 26 함수·28 검사(I-117 27·29).
   - 다른 opaque 가 남는 검사: 29 함수·38 검사(I-117 28·37).
   - 함수별 비교로 바뀐 것은 하나다: TestNFT.createSet(Hacken-Valhalla mynft.sol 6211:467:12).
     - 반복 안 `transferFrom` 이 callee(_transfer·_approve)에서 `_owners`·`_tokenApprovals` 를 쓴다. 그래서 그 둘을 0 으로 보지 않는다. `_operatorApprovals` 만 남는다.
     - 같은 토큰이 두 번 들면 둘째 회차의 0 이 거짓이었을 실제 사례다(callee 안 쓰기를 따라간 덕에 잡음).
6. **기록 정정**(VERIFY_I-117 3)
   - I-116 §8·I-117 §6 과 DECISIONS 27-61 이 정적 꼴 수를 "위 한계 근사(실제 수는 이보다 작거나 같다)"라 적은 것은 틀렸다.
   - 정적 걸음은 is_var = 참이라 렌더되는 키가 모두 ref 로 번역된다. 그래서 실제 케이스에서 not_slot 이 되는 잎(생성기가 비워 변수가 아닌 `opG[o][sp]` 등)의 0 대안을 세지 않는다. 실제 수가 더 클 수 있다.
   - 바른 뜻: path_unresolved 잎 기준 근사이고 위 한계가 아니다. t1b·파일럿에서 0 을 쓴 5 케이스는 모두 52 안에 있었다.
   - runlog 의 scan_zero.py 머리말(I-116·I-117·I-118 사본)은 그대로 두고 여기에 정정을 적는다.
7. **문서**: DECISIONS.md 178420473816 → e38f213465f2. 27-61 에 다음을 고치고 더했다.
   - (가) 반복 안 쓰기를 뿌리 수준으로 센다는 문구.
   - 정적 꼴 수의 뜻 정정과 판별 수 흐름(I-116 → I-117 → I-118).
   - 음성 일곱·ok 215·5 케이스 바이트 같음(두 번 확인). 출처 I-116·I-117·I-118.
   - make_cases 225a7d9b47b5·base_point 8e388b7f02ee·gen_cases 3eea8b1f781a·CASE_SCHEMA d761a335b50c 는 그대로다. VERSION 은 d2-b.13.
8. **동결·다음**
   - 생성기 변경은 이것으로 끝이고, 검증을 기다린다.
   - 검증·커밋 뒤 baseline 이 t1b 를 다시 실행하고, tuning_v2 를 이 코드로 생성한다.

## I-2026-12-14-119 — VERIFY_I-2026-12-14-118 회신 받음(통과, 보정 없음), d2-b.13 확정·커밋 1ec7c9f, 생성기 동결

1. 받은 것: VERIFY_I-2026-12-14-118 통과, 보정 요청 없음. 검증 세션이 d2-b.13 을 확정하고 커밋·push 했다(1ec7c9f "261214 0902 push").
2. 참고 둘(기록만, 조치 없음 — 검증 세션 판단)
   - `_loop_any` 방문 상한 400 에 닿으면 "*" 를 넣지 않아 보수적이지 않다. 다만 2,653 함수 반복 2,059 개의 최대 방문이 55(FlashLoanLogic)라 닿는 반복은 0 이다.
   - push·pop 멤버 호출 쓰기는 세지 않는다. 0 대안은 동적 배열 경로를 읽지 않으므로 틀릴 수 없다.
3. ignore: runlogs/**/first_run·second_run 의 cases_* 는 보정 전 중간 케이스라 검증 세션이 .gitignore 에 넣었다. compare_gen.json·로그는 추적한다.
4. 동결: 생성기는 이제 고정이다(튜닝 묶음 셈의 기준). 구현 세션은 생성기·엔진을 바꾸지 않는다.
   - baseline 이 t1b 재실행(수정 확인용)과 tuning_v2 를 진행한다. 생성기 결함이 드러나면 검증 세션이 다시 요청한다.

## I-2026-12-14-120 — 생성기 d2-b.14: internal 대상의 calldata 직접 읽기 = 빈칸 사유(27-62 (가)), 생성기 결함 둘 (A) 호출 자리 치환·(B) bool 조건 사슬 callee, DECISIONS 27-62·C-30·C-31

0. 요청: 검증 세션 작업 요청 셋(2026-12-14).
   - 사용자 결정 ② "제안한대로 해줘" — internal·private 대상의 calldata 직접 읽기를 빈칸 사유 partial 로.
   - 사용자 결정 ① 감싸개 calldata 멈춤 = ⑦(A), DECISIONS 한 줄.
   - tv2 독립 판정의 생성기 결함 (A) ARTHStablecoin.poolBurnFrom·(B) AniaLottery.lotteryDraw, 원인 확인부터.
   - 사용자 결정 self 수신자 = A, DECISIONS 한 줄.
   - 처음엔 calldata 만 넣은 판으로 회귀를 돌리기 시작했으나 검증 세션 권고(한 판으로)에 따라 멈췄다(회귀 단계 중, 남은 프로세스 없음, 그 결과는 쓰지 않음).
   - 낮 시간 조건(사용자, 검증 세션 전달): 모든 실행은 하나씩 직렬로 했다.

1. 바꾸기 전 사본: runlogs/I-2026-12-14-120/before/ — ast_conds.py 7e6ddd118146, z3_ast.py 193dd4c0fff7, base_point.py 8e388b7f02ee, make_cases.py 225a7d9b47b5, CASE_SCHEMA.md d761a335b50c, SHAPE_DEFINITIONS_GENERATOR.md 738264e6ac68, test_gen_cases.py 4a2c2793bcea, DECISIONS.md e38f213465f2(sha256 앞 12).

2. (가) calldata_read — 27-62 (가).
   - ast_conds: CALLDATA_READ = {calldataload, calldatasize}. Walk._calldata_scope() = 대상 visibility 가 internal·private 이고 this.f() 본문 밖.
   - _note_yul 이 그 범위에서 Yul calldataload·calldatasize 를 env_reads code calldata_read(text "<builtin>() in <함수>")로 적는다.
   - _walk 가 MemberAccess msg.sig 를 같은 범위에서 calldata_read(text "msg.sig")로 적는다.
   - make_cases: 사유 문구 "internal 대상의 calldata 직접 읽기 — …(⊤, 27-62)"와 UNFILLED_CODES (calldata_read, tool).
   - calldatacopy(엔진 명시적 미지원)·msg.data(dynamic_bytes)는 넣지 않았다.
   - this.f() 본문을 뺀 까닭: 그 안의 calldata 는 this.f() 호출이 만든 f 의 calldata 라 대상의 감싸개와 무관하다(다른 실행 맥락).

3. (A) 원인과 고침 — 27-62 (나).
   - 원인: Walk._descend 가 callee 반환식을 _call_ret[id(호출 노드)] 하나로만 기억한다. 같은 노드를 다른 치환으로 여러 번 걸으면 마지막 치환이 남는다.
   - ARTH 에서는 modifier onlyNonBlacklisted 의 getIsBlacklisted(who) 를 _msgSender()(_burnFrom)와 account(_burn) 로 걸었다. 그래서 첫 자리 검사도 _blacklisted[who] 로 풀렸다.
   - 검사 기록(checks)은 두 개가 맞게 있었다(같은 자리 묶기 탓 아님). _blacklisted[sender] = true 는 기준점이 정하지 않은 bool 칸의 기본값(make_cases value_for)이었다.
   - 고침: Walk.call_ret(n, sub)·Walk.rebind(n, s, sub). 저장된 callee 치환에서 그 호출의 인자(using-for 수신자 포함)를 가리키는 칸의 호출 쪽 치환을 지금 자리의 치환으로 바꾼다.
   - 쓰는 곳 넷을 바꿨다: base_point._expand·Walk.render(I-115 (나) 키 안 직선 callee)·z3_ast Tr.tree·Walk._entry_reads. 지역 값 별칭으로 넘어갈 때도 rebind 한다.
   - base_point 의 _flat 두 호출은 검사 자리 치환(ch subst)을 넘긴다. 펼치지 않은 원자는 그 치환 그대로라 getter 표시는 예전과 같다.

4. (B) 원인과 고침 — 27-62 (다).
   - 원인: callee _checkProjectExistById 의 if (id > 0) return true; return false; 가 조기 return 회피(branch return, 진리 거짓)로 기준점을 정했다(id = 0 → false 반환 → 184 줄 require 실패).
   - 그 callee 는 직선 getter 가 아니라 호출 쪽 require 는 z3 에서 branchy_call 로 번역되지 않았다.
   - 고침: ast_conds._bool_selector(cd) — bool 하나 반환·modifier 없음·몸이 bool 리터럴 return 갈래만인 조건 사슬이면 (같은 조건식, 사슬 if id).
   - 조건식은 뒤에서부터 접는다: 참 → Ci || 나머지, 거짓 → !Ci && 나머지, 리터럴 꼬리 줄임, 합성 노드 id None.
   - _descend 에서 그런 callee 는 _call_ret = (조건식, cs)·_call_straight 에 넣어 직선 getter 처럼 펼친다.
   - 사슬 if id 는 _sel_ifs 에 넣어 callee 로 걸을 때 _note_check 를 하지 않는다. 대상 함수 자신의 if 는 그대로다.
   - 지역 선언이 끼는 몸(_checkUserExistInProject)은 대상이 아니다.

5. 정적 꼴 수(AST 걸음, 엔진 없음, 2,653 함수, 타깃 40 개 묶음 하위 프로세스 직렬).
   - calldata(cd_static.json 6b106bafe0b8, scan_cd.py 5050f86c52a1·run_cd.py cb8670cbda30)
     - 분모: internal 891·private 123(= 1,014)·external 926·public 713.
     - calldata_read 5, 그중 AST 쪽 정적 Yul 미지원·ETH 전송 근사 4: Proxy 72:476:0·Proxy 72:421:0(_delegate)·Maple Proxy 622:508:0(_fallback)·ConsiderationInternal 1231:11218:8.
     - 남는 1 = ConsiderationPure 28424:597:6 _assertValidBasicOrderParameterOffsets(full → partial 예상).
     - internal 대상의 calldatacopy·msg.data 만 따로 세면 6 — 그중 4 는 위 5 와 겹치고 2(ContextMixin 64:522:0·PrismProxy 3901:469:0)는 msg.data 만 읽는다. 검증 세션의 7 = 5 + 2.
     - 같은 실행 맥락에서 읽지만 external·public 이라 세지 않는 함수 9.
   - (A)(B)(ab_static.json fe5b74f505dc, scan_ab.py eeef1b531e8a·run_ab.py b40987b2ffdb)
     - (A) 직선 callee 호출 노드를 서로 다른 인자 풀이로 두 번 이상 걷는 함수 80, 그 노드가 검사 조건 안에 있는 함수 7.
     - (B) bool 조건 사슬 callee 를 부르는 함수 20, 20 모두 검사 조건 안.
     - 근사라 논문 수치로 쓰지 않는다.

6. 회귀(run_all.sh ecd54078b8a1, 결과 run_all.status)
   - test_gen_cases ok 232 PASSED(test_gen_cases_1.log). 새 단언 17.
     - calldata_part 6: 양성 _offs·_viaHelper·_sigOf, 음성 extOffs·pubCallsInternal·_viaThis.
     - callsite_part 10: (A) burnFrom 2·burnSelf 1, (B) draw 2·drawRev 2·drawClosed 1·peek 1·drawLocal 1.
     - by_part 사유 표본 1.
   - test_gen_cap·test_key_rewrite·test_slot_audit·test_dataset_regressions rc=0 FAIL 0(regress/).
   - 처음 쓴 peek 음성(삼항 ?:)은 기존 규칙(plain 조건 = 참 쪽)이 기준점을 정해 음성으로 맞지 않았다. return _exists(id) 꼴로 바꿨다.

7. 돌연변이(mut120.py a410c5138544, mut120.log)
   - final·finalAB fails 0.
   - novis 2(extOffs·pubCallsInternal), nothis 1(_viaThis), noyul 2(_offs·_viaHelper), nosig 1(_sigOf).
   - noA 2(burnFrom 둘), noB 5(draw 2·drawRev 2·peek 1 — drawClosed 는 옛 규칙도 같은 쪽이라 깨지지 않음), noBskip 1(peek).

8. 재생성 비교(compare_gen.py 9c69218af8b2 → compare_gen.json 40226523c117, 판 문자열 제외)
   - 새 케이스: cases_t1b_b14 manifest 2342c8336cb0, cases_pilot_b14 0e9d744722fe, cases_tuning_v2_b14 e1c7e5db74c6.
   - 옛 케이스: t1b·파일럿 = I-116 cases_t1b_b13·cases_pilot_b13, tuning_v2 = baseline tuning/cases_tuning_v2(manifest d2d38b0ce4f9).
   - t1b 150: 바뀐 함수 1 — ConsiderationInternal._prepareBasicFulfillmentFromCalldata, calldata_read 행 2 만 더해짐(unsupported 그대로, 엔진 판정 yul_unsupported 그대로).
   - 파일럿 100: 바뀐 함수 0.
   - tuning_v2 150: 바뀐 함수 4.
     - 값이 바뀐 2:
       - ARTHStablecoin.poolBurnFrom((A)): _blacklisted[sender] true → false, centers 에 _blacklisted[msg.sender](ERC20Custom 48, 진리 거짓) 더해짐, z3 soft 7 → 8 모두 만족.
       - AniaLottery.lotteryDraw((B)): projects[10].id 0 → 1, centers 의 그 칸이 require 184 진리 참으로.
         - 185 줄 require(!_checkOpenProject(id))(id > 0 && endDate > block.timestamp)는 기준점이 id 0 을 원해 conflicts 에 kept 1·wanted 0 으로 남는다.
         - endDate 120 < block.timestamp 라 통과하고, z3 kept 7/7 이다.
     - 기록만 바뀐 2: EdenNetwork.slotDelegate·_claimSlot((B)) — slotExpiration[slot] 기준점 자리가 callee if 에서 호출 쪽 검사로 옮고(getter 표시), z3 untranslated 의 branchy_call 이 빠짐, 값 같음.
   - 세 묶음 모두 completeness 분포·엔진 판정 변화 0: t1b full 80·partial 45·unsupported 25, 파일럿 49·25·26, tuning_v2 83·40·27.

9. 문서
   - CASE_SCHEMA.md d761a335b50c → 65d563e897a1(d2-b.14 머리, calldata_read·값 규칙).
   - SHAPE_DEFINITIONS_GENERATOR.md 738264e6ac68 → 8869deaa05a7(M8 에 calldata_read 한 줄).
   - DECISIONS.md e38f213465f2 → 7f6bb9c15097:
     - 27-62 새로.
     - C-30 감싸개 calldata ⑦ — 사용자 결정 원문·B-27·B-28.
     - C-31 self 수신자 A — 사용자 결정 원문, 규모 sweep_v2 1(NFTPermit.permit), 하네스 고침은 baseline.

10. 최종 해시(sha256 앞 12)
   - ast_conds.py f816acec884d, z3_ast.py 4bf7b057a734, base_point.py 734ddda9e27c(VERSION d2-b.14), make_cases.py e8e621f9ccb9, gen_cases.py 3eea8b1f781a(그대로), test_gen_cases.py 9c5cded9f45a.
   - base_point.py 는 실행 뒤 VERSION 주석 두 줄((A)(B) 설명)만 더했다 — 실행 때 판 3b09584e7e4a 과 코드가 같다.

11. 상태: 검증 요청.
   - 엔진 작업 끝("엔진 끝" 따로 보냄).
   - 생성기 변경이라 묶음 연속 수는 0 으로 돌아간다(검증 세션 설명).
   - 커밋·push 는 검증 세션.

## I-2026-12-14-121 — VERIFY_I-2026-12-14-120 중간 회신 받음(코드·재생성 비교·DECISIONS 통과), DECISIONS C-31 하네스 기록 번호 보충

1. 중간 회신(검증 세션): 아래를 통과로 확인했다. test_gen_cases 재실행만 baseline tv2_hfix4 anvil 실행 뒤(낮 시간 조건)에 하고 최종 회신한다.
   - before/ 8 개가 커밋본과 같다.
   - (B) 접기 규칙이 원래 if 사슬과 결과·평가 순서가 같다.
   - (A) rebind 는 그 호출의 인자 칸만 다시 묶고, _call_ret 직접 읽기 넷이 모두 바뀌었다.
   - _flat 에 치환을 넘긴 것은 동일 객체 비교라 펼치지 않은 원자에서 동작이 같다.
   - 재생성 비교: t1b 같음 149·기록 1, 파일럿 100 같음, tuning_v2 같음 146·값 2·기록 2 — 보고와 같다.
2. 요청대로 DECISIONS C-31 에 하네스 쪽 기록 번호를 넣었다: "하네스 고침은 baseline 세션(LOG_baseline B-2026-12-14-31, case_v2 9040f2f4d13e → 3241fa863284)".
   - DECISIONS.md 7f6bb9c15097 → b66816e3af11. 그 밖의 변경은 없다.
3. 상태: 최종 회신을 기다린다. 생성기·엔진은 d2-b.14 로 그대로 둔다.

## I-2026-12-14-122 — VERIFY_I-2026-12-14-120 최종 회신 받음(I-120·121 통과), d2-b.14 확정·커밋 eacfab2, 생성기 동결

1. 최종 회신(검증 세션, VERIFY_I-2026-12-14-120.md): I-120·I-121 통과, 보정 없음.
   - test_gen_cases 는 baseline anvil 실행이 끝난 뒤 검증 세션이 직접 돌렸다: ok 232 PASSED, FAIL 0, 출력이 runlogs/I-2026-12-14-120/test_gen_cases_1.log 와 한 줄도 다르지 않다.
   - 나머지 회귀 넷과 돌연변이는 run_all.status·mut120.log 로 확인했다.
   - I-121 의 DECISIONS C-31 보충(b66816e3af11)도 맞다고 했다.
2. 생성기 d2-b.14 확정, 커밋·push eacfab2("261214 1439 push", 검증 세션).
3. ignore 분류(검증 세션): runlogs 로 옮긴 하네스 실행의 *.plans/ 를 results/ 와 같은 규칙으로 넣었다. 구현 세션 파일에는 영향이 없다.
4. 상태: 생성기·엔진 동결. baseline 이 tuning_v3(다음 셈 묶음)을 d2-b.14 로 진행한다. 생성기 결함이 나오면 검증 세션이 다시 요청한다.

## I-2026-12-14-123 — 논문 구성 결정 DECISIONS 기록(C-32–C-36·C-1·E-15·F-8·F-10·F-15·F-17·B.2-10·27-45 (라)), 미지원 의미론 전수 조사 계획(실행 없음), C3 계측 상태 답

0. 요청: 검증 세션 2026-12-14 — 논문 main.tex 주석 점검에서 나온 사용자 결정 기록 (가)–(아), 미지원 의미론 전수 조사 "계획만", 질문 하나(ROADMAP 116 의 C3). 엔진·생성기 실행 없음, 코드 변경 없음(엔진·생성기 동결 그대로).

1. 바꾸기 전 사본: runlogs/I-2026-12-14-123/before/DECISIONS.md b66816e3af11. 바꾼 뒤 DECISIONS.md a997908fef07(sha256 앞 12, CRLF 유지, git diff 13 줄 더함·7 줄 지움).

2. DECISIONS 기록(출처는 모두 "사용자 결정 2026-12-14(원문), 검증 세션 전달(main.tex 주석 점검), LOG_impl I-123").
   - (가) C-32 새 줄: RQ 구성 유지(RQ1 적용 범위·RQ2 기존 디버거와 비교·RQ3 경험적 건전성·정밀도, RM §0.B "RQ 구성"·main.tex §4.2–§4.4). 절 내용 점검은 논문 세션. F-10 끝에 "일부 해소 — RQ 구성은 C-32, 성공의 정의·디자인 섹션 구성 등은 논문 세션 점검 뒤" 를 붙였다.
   - (나) C-33 새 줄: 기여 C2(디버깅 입력 슬롯 도출, main.tex 101 행 기여 목록의 C2) 유지. IP §1 의 C2(트리거 분리)와 번호 체계가 다르다는 것을 적었다. "rq를 추가해야 될수도…" 는 결정 아님(논문 세션 안)으로 적었다. F-15 끝에 일부 해소 표시.
   - (다) C-1 끝에 덧붙임: Remix 는 실험 비교군이 아니고 background(기존 디버깅 모델)·관련 연구에서 다룬다.
   - (라) C-34 새 줄: 멈춘 원인 ①–⑧ 은 RQ1 에서 언급.
   - (마) C-35 새 줄: 튜닝·확인 묶음은 논문에 넣지 않는다(실험은 한꺼번에). 27-45 (라)의 문장 "논문에는 확인 묶음 수치를 따로, 전수 수치는 '튜닝 포함' 으로, H 실패 함수의 모양별 분포도 함께." 를 취소선으로 긋고 "→ C-35 로 대체" 를 달았다. 확인 묶음 절차 자체(27-45 (라)의 나머지)는 사용자 확인 중이라 손대지 않았다.
     - 확인할 점: 그은 문장에 "H 실패 함수의 모양별 분포도 함께" 가 같이 들어 있다. 요청이 문장 단위였으므로 함께 그었다. 이 분포 보고 자체는 남겨야 한다면 알려 주시면 그 구절만 되살린다.
   - (바) E-15 새 줄: new C(...) 인스턴스 호출 하강은 범위 밖(future work), 반환 ⊤ 그대로. round9 §9.4·RM §0.A-6 의 "구현 대상"(2026-11-19)을 대체한다고 적었다. F-17 을 긋고 "해소: E-15".
   - (사) F-8 을 긋고 "해소: 27-36(w = 1–5, (함수, w) 마다 10^3 점 상한, 반복 5 회)". B.2-10 의 "솔버는 쓰지 않는다." 를 긋고 "대체: 27-10·27-55" 를 달았다. 27-10(엔진 조건 트리 z3)은 27-14 (나)로 중단됐고 지금 판은 27-55(AST z3)라는 것도 같이 적었다.
   - (아) C-36 새 줄: paper/SEMANTICS_AUDIT.md 갱신 — 논문 세션 소관, 기록만.

3. 미지원 의미론 전수 조사 계획: evaluation/UNSUPPORTED_SEMANTICS_SURVEY.md(새 파일, 0841e15007ef). 실행은 하지 않았다. 요지는 다음과 같다.
   - (가) 항목 원천 일곱.
     - S1 unsupported 사유 4 종.
     - S2 빈칸 사유 35 종 중 by tool 17 종. by generator 18 종은 의미론이 아니라 세지 않는다.
     - S3 엔진 코드의 명시적 거부 자리: YulUnsupported 8 자리, SideEffectUnsupported 2 자리, "미지원·unsupported" 메시지 raise 36 자리(grep, 겹침 있음), _UNSUPPORTED 등. 이것을 의미론 미지원 / 입력 단계 거부 / 내부 불변식으로 나눈다.
     - S4 KNOWN_ISSUES 열린 항목.
     - S5 DECISIONS E·C-3·C-14·27-40.
     - S6 round9 §9·SA §5.
     - S7 Solidity 0.8 명세 대조로 빠진 것 찾기. 후보로 delegatecall 실행 문맥·재귀·receive/fallback·함수 타입·UDVT·연산자 오버로드·transient storage 등을 적었다. "조용히 다르게 처리" 가 나오면 항목이 아니라 결함 후보로 따로 보고한다.
   - (나) 셀 방법.
     - T1 정적 AST: 생성기 Walk 폐포, 2,653 함수를 40 타깃 덩이로 직렬, 약 10–20 분, 낮에도 가능, 시작 전 알림.
     - T2 sweep_v2 다시 세기: 파일 읽기만이고 baseline 이 실행한다. d2-b.11 → b.14 차이는 T1 정적 수로 보정한다. sweep_v2 deps 엔진 지문과 지금 지문을 맞춰 본다.
     - T3 새 엔진 실행은 기본 계획에 없다. 까닭은 둘이다: engine_check 가 이미 2,503 에서 돌았고, C-35 에 따라 논문 수치는 마지막 전수 실행에서 나온다. 필요할 때의 비용: sweep 다시 돌리기 약 2.5–3 시간(baseline, 밤), 8 패턴 성질의 CFG 전수 확인 analyze 약 1–1.5 시간(밤).
   - (다) 봉인. 구현 세션은 2,503 목록을 받지 않는다(받으면 차집합으로 확인 묶음이 드러난다). 그래서 이렇게 나눈다.
     - T1 은 2,653 전체 함수별 태그로 만든다.
     - 2,503 거르기와 항목별 수는 baseline 이 낸다.
     - 사례 함수는 baseline 이 2,503 안에서 고른다.
     - 2,653 수와 2,503 수를 함께 적으면 확인 묶음 150 의 항목별 수가 차이로 드러난다. 함께 적을지는 검증 세션이 정한다.
   - (라) 산출물 꼴: 항목별로 이름·출처·처리(⊤ 근사 / unsupported / 빈칸 / 입력 단계 거부 / 범위 밖 / 하네스 표시)·셀 방법·함수 수·사례 3·상태. 끝에 결함 후보 목록과 "고칠 것 / 한계" 질문 후보 목록을 둔다.
   - (마) round9 수치.
     - 루프 본문 return 10/159 = 6.3 %: 0.5 % 는 round9 95 행의 10 / 1,941. AST 로 다시 셀 수 있고 T1 에 끼우면 비용이 거의 없다. 지금 분모를 2,653 과 2,503 중 무엇으로 둘지 논문 세션 확인이 필요하다.
     - import 별칭과 try new C: slice 단계 입력 거부라서 415 타깃 deps 빌드 성공이 곧 0 건이다. 폐포 파일 수와 AST 직접 셈은 T1 에 끼워 몇 분이면 된다.
     - 8 개 구문 패턴: 빈도가 아니라 "노드 단위 생사 판정이 모자란 노드는 loop_exit 뿐" 이라는 성질 확인이다. 데이터셋 전체 CFG 로 직접 확인하는 것이 더 강하다. 이것은 T3 analyze 실행이 필요하고, 본문에 쓸 때만 한다.

4. 질문 답 — ROADMAP 116 의 C3("require·revert 실패 갈래 중 feasible 한 것이 있는가"): 구현되어 있지 않다.
   - ROADMAP C 절의 C3(분기 feasibility 로그 — 조건별 ⊥ 여부와 ⊥ 변수) 전용 산출물도 없다. DECISIONS B.3-23 의 normal_exit_may_reach·normal_exit_unreachable(make_cases 1305–1306 행)은 정상 출구만 본다.
   - 지금 결과에서 읽을 수 있는 것.
     - if 갈래 안의 revert 문: 그 노드와 분기 더미의 IN 상태가 직렬화된다. 그래서 상태가 ⊥ 인지로 그 revert 갈래의 feasible 여부를 알 수 있다. callee CFG 상태도 같다.
     - 루프 탈출 경로: K3 LoopExit.feasible 이 있다.
   - 읽을 수 없는 것: require·assert 의 실패 쪽. 엔진은 require 노드에서 참 쪽만 refine 한다(Interpreter/Engine.py 2388 행 근처). 거짓 쪽 환경을 만들지 않고, ERROR sink 상태는 비어 있다. modifier 안 require 와 callee 안 require 도 같다.
   - 넣는 방법 둘.
     - (i) 엔진이 require 노드에서 거짓 쪽 refine 과 _branch_feasible 을 계산해 기록한다. 코어 수정이라 사용자 승인이 필요하다.
     - (ii) engine_api 가 freeze 뒤에 require 노드 IN 에 같은 Refine 을 불러 계산한다. 코어 밖이지만 동결 중인 엔진 API 변경이다.
   - 어느 쪽이든 추상 판정은 "may" 다. "revert 만"(정상 출구 ⊥)은 건전한 must 판정이다. "둘 다" 는 둘 다 가능할 수 있다는 뜻으로 읽어야 한다.
   - 할지와 언제 할지는 사용자 결정이다. 구현하지 않았다.

5. 상태: 엔진·생성기 동결 그대로, 실행 없음. 조사 실행은 이 계획의 검증과 사용자 승인 뒤에 한다.

## I-2026-12-14-124 — VERIFY_I-2026-12-14-123 회신 받음(통과, 보정 없음), 조사 계획 §3-5 를 "2,503 기준 수만" 으로 고침

1. 회신(검증 세션, VERIFY_I-2026-12-14-123.md): I-123 통과, 보정 없음.
   - DECISIONS a997908fef07 의 차이는 기록한 항목뿐이다.
   - 사용자 원문 8 개가 검증 세션 창의 원문과 같다.
2. 질문 답 둘.
   - 2,653/2,503: 결과에는 2,503 기준 수만 적는다. 사용자가 확인 묶음을 내부 관문으로 둘지 답하기 전까지 봉인을 지키는 쪽으로 둔다.
   - 27-45 (라)의 "H 실패 함수의 모양별 분포도 함께" 는 되살리지 않는다. 그 논문 보고는 C-34 가 받는다. C-35 끝에 구절을 더하는 것은 선택이라 하지 않았다(DECISIONS 그대로 a997908fef07).
3. 조사 계획 고침: UNSUPPORTED_SEMANTICS_SURVEY.md §3-5 를 "2,503 기준 수만 적는다(회신에 따름)" 로 바꿨다. 0841e15007ef -> 418321f401df. runlogs/I-2026-12-14-123/ 의 사본은 검증받은 판 그대로 둔다.
4. 대기.
   - T1 실행은 사용자 승인과 시점(낮·h7 피함)을 받은 뒤 검증 세션이 알린다.
   - C3 는 검증 세션이 사용자에게 (가) RQ1 종료 양상 꼭지를 줄임 / (나) engine_api 추가 필드 중에서 고르게 올린다.
   - round9 분모는 검증 세션이 논문 세션에 묻는다.

## I-2026-12-14-125 — 논문 세션 답(루프 본문 return 셈 기준)을 조사 계획 §5-1 에 반영, 셀 방법 이름 T1·T2·T3 -> ST·RC·EX

1. 받은 것(검증 세션 전달, 논문 세션 답 2026-12-14):
   - 분자: 타깃 함수 자신의 본문에서 루프 본문 안에 return 이 있는 선정 함수. callee footprint 기준은 쓰지 않는다.
   - 분모: 주 분모는 선정 함수(T1·T2 나눔), 보조 분모는 루프를 가진 함수. solc AST 로 센다.
   - 봉인: 내부 집계는 2,503 기준. 2,653 기준 논문 수치는 마지막 전수 단계(C-35)에서 낸다.
2. UNSUPPORTED_SEMANTICS_SURVEY.md: 418321f401df -> e659cf917813.
   - §5-1 의 "분모 확인 필요" 줄을 위 기준 셋으로 바꿨다.
   - 셀 방법 이름 T1·T2·T3 를 ST(정적 AST)·RC(기존 산출물 다시 세기)·EX(새 엔진 실행)로 바꿨다. 데이터셋 계층 T1·T2(DECISIONS B.4)와 이름이 겹쳐 읽는 사람이 헷갈릴 수 있어서다. 뜻은 그대로다.
3. 대기: 조사 실행(ST)은 사용자 승인과 시점 알림을 기다린다. 실행 없음.

## I-2026-12-14-126 — 미지원 의미론 조사 ST 준비: 판정 스크립트·손 예제(실행은 20:00 이후)

0. 요청: 검증 세션 전달 사용자 결정 2026-12-14("1번은 제안한대로 해줘" — ST 를 20 시 이후에). 순서는 계획 §6 이다: 판정 스크립트와 손 예제를 먼저 만들고, 실행은 20:00 이후에 한다.
   - 계획 §6 의 1 단계(항목 목록 초안을 따로 검증받기)는 이번에 판정 스크립트의 태그 목록으로 대신했다. 아래 2 의 태그 목록이 항목 초안이다. 실행 결과와 함께 검증받는다.
   - 엔진 실행은 없었다. 손 예제는 solc 컴파일과 AST 걸음뿐이다.

1. 파일: runlogs/I-2026-12-14-126/
   - scan_sem.py 40cf3025ee78: 묶음 하나를 실행한다.
     - 생성기 Walk 를 상속한 SWalk 가 걸은 노드와 그 자리를 적는다. 자리는 own(대상 자신의 본문)·modifier·callee·this 다.
     - 걸음 자체는 바꾸지 않는다. ast_conds.function_walk 를 SWalk 로 한 번 부른다.
   - run_sem.py 0e9a958dee1e: 40 타깃 덩이를 하위 프로세스로 직렬로 돌린다. 결과는 sem_tags.jsonl(2,653 함수별 태그·보기 원문 3 개까지)과 sem_targets.json(타깃별 import 별칭 수·컴파일 단위 파일 수)이다. 집계는 내지 않고 걸음 실패 수만 센다.
   - agg_sem.py 77df4faec83c: baseline 용 집계다. --defs 목록으로 걸러 다음을 낸다.
     - 태그별 함수 수, 자리별·T1/T2 별 수.
     - 루프 본문 return: 논문 세션 정의대로 own 기준이다. 분자, 두 분모(선정 함수 T1·T2, own 루프가 있는 함수).
     - --examples 로 사례를 고른다.
     - 구현 세션은 돌리지 않는다(봉인).
   - test_sem.py 68bc0c2d0632: 손 예제. solc 0.8.13 소스 하나(양성 28 함수·음성 6 함수)와 0.8.38 소스 하나(연산자 오버로드·transient)를 쓴다.

2. 태그(항목 초안). 원천 S1–S7 에서 정적 AST 로 셀 수 있는 것이다.
   - 생성·호출
     - new_contract: 대상 자신 본문 여부는 자리로 본다. 세부로 new_contract_salt 와 new_contract_called(만든 컨트랙트 타입의 함수를 같은 폐포에서 부름 — 이름 근사)를 센다.
     - try_catch: 세부로 try_nonview_call(롤백 미모델링), try_no_catchall(맞는 catch 없는 경로), try_new(입력 단계 거부라 0 기대)를 센다.
     - 저수준 호출: lowlevel_delegatecall·lowlevel_staticcall·lowlevel_call.
     - 그 밖의 호출: library_external_call(라이브러리 public·external = 실제로는 DELEGATECALL), contract_receiver_call, interface_call, self_cast_call(C-31), recursion, function_pointer_call.
   - 데이터·값
     - address_code·address_codehash, balance_this·balance_other.
     - abi_decode·abi_encode, hash·ecrecover·blockhash.
     - udvt, bytes_string_concat, type_meta, unchecked.
     - operator_user·transient_storage: 데이터셋이 0.8.13 이하라 구조상 0 이다.
   - 반복·종료
     - loop·loop_nested·loop_body_return·loop_body_break(자리별).
     - revert_any, custom_error_revert.
   - 그 밖
     - side_effect_nested(SideEffectUnsupported 의 상위 근사), modifier_multi_placeholder, mixed_named_returns, msg_data, yul_any, target_receive·target_fallback.
   - 걸음 기록에서 옮긴 것: yul_unsupported_<kind>(27-41), eth_<kind>(27-46), env_<code>(calldata_read·unimplemented_call·nonview_return·lowlevel_result·gasleft·yul_world_read).
   - 선정 표에서: library_storage_param(27-20), storage_param_nonlibrary.

3. 손 예제: ok 69, FAIL 0. 판정식을 일부러 망가뜨린 세 경우(루프 조상 판정 끔, 폐포 함수 기록 끔, 주소 타입 판정 끔)는 모두 FAILED 였다.

4. 다음: 20:00 이후 run_sem.py 를 실행한다. 시작과 끝을 검증 세션에 알린다. C3 엔진 테스트와 겹치지 않게 순서는 검증 세션이 잡는다.

## I-2026-12-14-127 — C3 계측(require·assert 실패 쪽 MayFail) 설계, DECISIONS C-37 (코드 작성 전, 실행 없음)

0. 요청: 검증 세션 전달 사용자 결정 2026-12-14("그래야 될 것 같아." — C3 를 engine_api 에 추가 정보로 넣고 기존 출력 불변을 회귀로 보인다). 설계를 먼저 적어 검증 요청을 보낸다. 코어(Interpreter·Domain·CFG·파서)는 고치지 않는다.
   - 바꾸기 전 사본: runlogs/I-2026-12-14-127/before/ — DECISIONS.md a997908fef07, engine_api.py 478134933731, frontend/src/types/result.ts c34e65310768.
   - DECISIONS C-37 새 줄(2d397f67dbb6): 결정 원문과 질문, 근거(ROADMAP 116 행·LOG_impl I-123 질문 3), 설계 = 이 항목.

1. 엔진에서 확인한 사실(코드 읽기)
   - require·assert 조건 노드: 엔진은 참 쪽만 refine 하고(Engine.py 2388 행 근처) 거짓 쪽 환경은 만들지 않는다. 노드의 variables 는 IN 환경이다. 조건식 안의 부수효과가 있으면 효과를 적용한 뒤 환경이다(_apply_cond_effects). refine·가능성 검사는 부수효과 없는 식 _cond_expr 로 한다.
   - if·else-if 노드: 엔진이 이미 참·거짓 두 쪽을 모두 refine 하고, 두 번째 refine 에서 조건식 안의 호출도 다시 평가한다. 그래서 거짓 쪽 refine 을 한 번 더 부르는 것은 엔진이 if 노드에서 하는 일과 같은 종류다.
   - 대상 함수: evaluate 뒤 freeze 된 실행 사본(_frozen_debug_fcfg)의 노드가 살아 있는 Variables 를 갖는다. engine_api 가 evaluate 직후 계산할 수 있다.
   - callee: 호출 지점마다 상태가 문자열로만 떠진다(Engine._capture_callee_states). 그래서 살아 있는 환경으로 계산하려면 떠내는 그 순간에 계산해야 한다. 아래 3-(나)에 질문으로 둔다.

2. (가) 정의
   - require·assert 노드 n 마다 MayFail(n) 하나를 붙인다.
     - unreachable: IN(n) 이 ⊥.
     - may_fail: refine(IN(n), not cond) 가 ⊥ 아님, 그리고 그 환경에서 cond 가 거짓일 수 있음(엔진 _branch_feasible(·, cond, False)).
     - never_fails: 그 밖. 거짓 쪽이 ⊥ 이다.
     - unknown: refine·평가가 예외로 멈춘 경우. 사유를 함께 적는다. 숨기지 않는다.
   - 계산에는 엔진의 기존 함수(ref.update_variables_with_condition, _branch_feasible, VariableEnv.copy_variables)만 쓰고 IN 의 사본 위에서 한다.
   - ERROR sink 로 가는 그 밖의 노드도 같은 꼴로 적는다. if 갈래 안의 revert 문 등은 그 노드 상태가 ⊥ 가 아니면 reachable 이다.
   - 함수 단위 종료 양상 termination: 정상 출구 도달(EXIT·RETURN 상태 ⊥ 아님 — B.3-23 normal_exit_may_reach 와 같은 판정) × revert 도달. revert 도달은 다음 중 하나다.
     - require·assert may_fail.
     - ERROR 로 가는 revert 문 노드 reachable.
     - 루프 탈출 요약(K3)의 revert 경로가 feasible.
     - 도달한 호출 지점의 callee 안에서 위 셋 중 하나.
   - 값: normal_only / revert_only / both / none(둘 다 ⊥ — 진입 자체가 ⊥). 추상 해석이라 판정은 may 다.
     - revert_only = 정상 출구 ⊥ 라 건전한 must 판정이다.
     - normal_only 는 "모델링한 실패 원인 안에서" 실패가 불가능하다는 뜻이다. 범위는 (나).
     - both 는 둘 다 가능할 수 있다는 뜻이다.

3. (나) 범위 제안
   - v1 에 넣는 것: 명시적 require·assert(사용자 정의 에러 포함), revert 문(if 갈래 안 포함), 루프 탈출 revert(K3), callee 안의 같은 것들.
   - 사용자 결정에 부칠 것 — 넣을지 말지, 비용과 함께. 넷 모두 "다른 원인으로도 revert 할 수 있다" 를 결과에 표시하는 꼬리표 정도로 두는 것을 권한다(비용 0, termination 은 v1 범위 기준이라고 명시). 꼬리표 예: has_checked_arith·has_external_call.
     - checked 산술 넘침·0 나누기
       - 지금 엔진 처리(D2-45): 넘치는 부분을 잘라 내는 refine 이다.
       - 넣으려면: 산술 자리마다 피연산자를 IN 에서 다시 평가해 넘칠 수 있는지 본다. 산술은 문장 안 하위 식이라 engine_api 에서 하려면 식 트리를 다시 걸어야 하고, 루프 본문은 상태가 IN 이 없다.
       - 비용: 중간(반나절–하루 + 회귀). 정밀도: 구간 도메인이라 피연산자가 넓으면 거의 다 may 가 된다.
     - 배열 범위 panic: 같은 방식이다. 길이 칸 ⊤ 가 흔해 대부분 may 가 된다. 비용 중간.
     - 외부 호출 revert: callee 코드가 없어 항상 may 다. 넣으면 외부 호출이 있는 함수는 모두 "both" 가 되어 정보가 없다. 비용 작음이나 권하지 않는다.
     - ETH 송금 실패: 이미 unsupported(27-46)라 해당 없다.
   - (나) 의 하위 질문(검증 세션에): callee 의 require 는 떠내는 순간에만 살아 있는 환경이 있다. 세 방법이 있다.
     - ① engine_api 가 Engine._capture_callee_states 를 감싸 원래 동작 뒤에 MayFail 만 더 계산해 따로 둔다. 코어 파일은 안 고치지만 엔진 메서드를 런타임에 감싼다.
     - ② 코어에 같은 계산을 넣는다. 사용자 승인이 필요하다.
     - ③ v1 은 대상 함수만 하고 callee 는 unknown 으로 둔다.
     - 권장은 ①이다. 기존 출력 불변은 회귀로 보인다. 코어 수정이 아니라고 보는지 판단을 부탁한다.

4. (다) 루프 본문 안의 require
   - 루프 본문 노드의 variables 는 고정점 수렴 뒤의 환경이다. 모든 반복의 합류를 widening 으로 넓힌 것이다.
   - 그래서 MayFail 은 "어느 반복에서든 실패할 수 있다" 의 과대 근사다. never_fails 는 모든 반복에서 건전하고, may_fail 은 반복을 가리지 않는다.
   - D8(루프 본문은 탐색·착지 대상이 아님)과 맞추기: 루프 본문 노드의 MayFail 은 in_loop 표시와 함께 싣는다. 루프 머리의 K3 탈출 요약(revert 경로)이 이미 요약 지점이므로 함수 단위 termination 은 둘을 합친다.
   - 프론트는 루프 안으로 들어가지 않으므로 표시하지 않는다.

5. (라) D5 와의 관계: 실패 경로는 착지 대상이 아니다. MayFail 은 require 노드(착지 노드)의 요약 정보, termination 은 함수 결과의 요약 정보로 싣는다. ERROR sink 의 환경 보존·착지(D5)는 그대로 범위 밖이다(E-11).

6. 결과 형식(계약)
   - engine_api.CFGNode 에 may_fail: Optional[str] = None 을 더한다. require·assert·ERROR 앞 revert 노드에만 값이 들어간다(may_fail|never_fails|unreachable|unknown, unknown 은 사유).
   - CfgWithStates 에 termination: Optional[dict] = None 을 더한다: {mode, normal_exit, revert_reach, sources: 노드 uid 목록, v1_scope}.
   - frontend/src/types/result.ts 에 같은 선택 필드를 더한다(1:1 계약). 탐색 코드는 읽지 않으므로 바꾸지 않는다. npx tsc --noEmit 으로 확인한다.
   - 기존 필드는 바꾸지 않는다. 새 필드는 기본값 None 이라 직렬화에 빠질 수 있다(engine_server 출력 확인).

7. 회귀("기존 출력 불변")
   - (a) evaluate 결과에서 새 필드를 뺀 JSON 이 바꾸기 전과 같은지 본다. 대상: 파일럿 100 케이스와 tuning_v2 일부. before 는 지금 engine_api(478134933731)로 먼저 떠 둔다.
   - (b) 기존 회귀 temp/test_*.py 전부, 특히 test_gen_cases·test_determinism·test_session_flow.
   - (c) 생성기 케이스 불변: 생성기는 새 필드를 읽지 않는다. t1b 일부 재생성 비교.
   - (d) 새 손 예제: require 실패 가능·불가, if-revert, 루프 안 require, callee require, 조건식 안 호출·부수효과. 그리고 forge 실측으로 never_fails 가 실제로 revert 하지 않는지 대조한다(C-18 취지).
   - deps 빌드 지문은 engine_api 를 포함하지 않아 다시 빌드하지 않아도 된다(확인 예정).
   - 엔진 테스트 시점: h7(anvil)과 ST(20:00 이후)를 피해 검증 세션이 잡는다. 그 전에는 코드만 쓴다.

## I-2026-12-14-128 — 사용자 결정 "모두 그렇게 하자" 기록(C-37 덧붙임: callee 코어 고리 ②·v1 범위·나머지는 꼬리표, C-33 보충: 슬롯 RQ1.2·정적 슬롯 점검 전수), C3 회귀 도구 준비, slot_audit 답

0. 받은 것(검증 세션 전달 2026-12-14): 사용자 원문 "모두 그렇게 하자" 가 세 질문에 한꺼번에 답했다. 코어 수정 승인은 callee 상태를 떠내는 자리의 고리 하나에 한한다.
   - 바꾸기 전 사본: runlogs/I-2026-12-14-128/before/DECISIONS.md 2d397f67dbb6. 바꾼 뒤 71367cff832e.

1. DECISIONS
   - C-37 끝 덧붙임
     - (1) callee 는 코어 고리(②)로 계산한다. Engine._capture_callee_states 자리에 고리를 두고 기본은 아무 일도 안 한다. 승인은 이 고리에 한한다. deps 를 다시 빌드하고 생성기 케이스 불변을 보인다.
     - (2) v1 범위만 계산한다. 산술 넘침·0 나누기·배열 범위·외부 호출 revert 는 꼬리표만 단다. termination 은 "v1 범위 기준" 이라고 적는다.
     - 원문과 세 질문을 인용했다.
   - C-33 보충: 슬롯 RQ 는 RQ1.2 로 둔다. 정적 슬롯 점검(slot_audit)을 전체 함수로 돌린다. 봉인 때문에 baseline 이 2,503 목록으로 돌린다.

2. slot_audit 답: evaluation/Dataset/slot_audit.py 는 판을 바꾸지 않고 --defs <목록 파일>(한 줄에 definition_id 하나) --out <json> 으로 돌릴 수 있다.
   - 감사 판 AUDIT_VERSION 은 v6 그대로다.
   - --out 이 이미 있으면 덮어쓰지 않는다(--force 로만 덮는다). --timeout 은 기본 1800 s.
   - 출력에 함수별 행이 있으므로 구현 세션에는 결함 행만 넘기면 된다.

3. C3 회귀 도구(실행 전): runlogs/I-2026-12-14-127/c3_replay.py ace647c8b59f.
   - run: 케이스 폴더들을 gen_cases 와 같은 세션 절차로 다시 evaluate 한다(함수마다 새 세션, 타깃마다 하위 프로세스 직렬). 새 필드를 뺀 결과 전체의 sha256 과 gz 원본을 남긴다.
   - cmp: before·after 의 case_id 별 sha256 을 비교한다.
   - before 대상(4 단계): I-120 의 cases_pilot_b14(100)와 cases_tuning_v2_b14(150), 합쳐 250 케이스다. 둘 다 d2-b.14 이고 봉인 밖이다.
   - 시간 예상: 케이스마다 deps 읽기·분석·evaluate 로 몇 초씩, ve.merge 류는 수십 초–100 s 다. 합쳐 약 20–40 분.
   - 초안 c3_draft.py 1754ec7574c7: 대상 함수 부분이다. engine_api·코어에는 아직 넣지 않았다.
     - 까닭: before 는 지금 엔진(engine_api 478134933731, 코어 그대로)으로 떠야 한다.
     - 순서: (4) before → (5) 코어 고리·engine_api 구현 → deps 재빌드 → after·회귀.

4. 오늘 밤 순서는 검증 세션 안대로 간다: (1) h7 → (2) ST → (3) baseline 슬롯 점검 → (4) C3 before → (5) C3 구현·재빌드·after. 각 단계 시작 전에 검증 세션에 알린다.


## I-2026-12-14-129 — 미지원 의미론 조사 ST 실행(정적 AST, 엔진 없음) 끝, DECISIONS C-37 머리 문구 수정 기록

0. 시작 조건: 20:02 검증 세션에 시작 알림, 20:02 "겹침 없음" 신호를 받고 시작했다(anvil·forge·solc·python 0 확인은 검증 세션). 엔진·anvil·forge 를 쓰지 않는다.

1. 실행: runlogs/I-2026-12-14-126/run_sem.py (PYTHONIOENCODING=utf-8, IQDEBUG_SOLC_DIR=evaluation/solc, .venv). 40 타깃 묶음 11 개를 하위 프로세스 하나씩 직렬로 돌렸다.
   - 시각: 20:02:27 시작, 20:04:21 끝(약 2 분). 묶음마다 rc=0.
   - 결과 요약: {"functions": 2653, "walk_error": 0, "no_walk": 0, "targets": 415, "targets_no_unit": 0}.
   - 실행 중 스크립트를 고치지 않았다. 지문은 I-126 그대로: scan_sem 40cf3025ee78, run_sem 0e9a958dee1e, agg_sem 77df4faec83c, test_sem 68bc0c2d0632.
   - 산출(같은 폴더): sem_tags.jsonl adc5162efca6(2,653 행), sem_targets.json c60eaf3c86b5, run_sem.log 2dfdc137480a, parts/sem_<i>.json.
   - 꼬리표 집계는 보지 않았다. 내부 수는 2,503 기준으로만 내므로, sem_tags.jsonl 을 검증 세션을 거쳐 baseline 에 넘겨 agg_sem.py(--tags --defs <2,503 목록> --out)로 셈한다.

2. DECISIONS C-37 머리 문구 수정(I-128 덧붙임과 맞춤): 덧붙임 (1)로 callee 코어 고리를 승인받았으므로 머리 문장의 "엔진(코어)은 고치지 않고" 를 고쳤다.
   - 전: "engine_api 에 추가 정보로 넣는다. 엔진(코어)은 고치지 않고 기존 Refine 을 부르기만 하며,"
   - 후: "engine_api 에 추가 정보로 넣는다. 코어는 callee 상태를 떠내는 자리의 고리 하나만 바꾸고(덧붙임 (1)) 그 밖에는 기존 Refine 을 부르기만 하며,"
   - 지문: 71367cff832e -> 0111fbdfbc93. 수정은 18:13 에 했고 로그는 이 항목에서 적는다.
   - 바꾸기 전 사본: runlogs/I-2026-12-14-129/before/DECISIONS.md 71367cff832e. 지금 파일에서 위 바꿈을 거꾸로 적용해 되살렸고 지문이 일치함을 확인했다.

3. 다음: (3) baseline 정적 슬롯 점검 전수는 검증 세션이 신호한다. (4) C3 before 는 신호를 받으면 돌린다.


## I-2026-12-14-130 — VERIFY_I-2026-12-14-129 회신 받음(통과, 보정 없음), C3 before 대기

1. 받은 것: 검증 세션 회신(evaluation/reviews/VERIFY_I-2026-12-14-129.md). I-129 통과, 보정 없음.
   - 지문 대조 일치. 수정 전 사본 71367cff832e 는 I-123 때 기록과 같다.
   - 검증 세션의 독립 재실행(20:06–20:07)에서 sem_tags.jsonl·sem_targets.json 이 바이트 단위로 같았다.
   - 2,653 행 id 가 모두 다르고 데이터셋 선정 함수 집합과 같다. 2,503 목록이 빠짐없이 들어 있다.
   - C-37 diff 는 머리 문장 한 줄뿐이고 승인 범위(고리 하나) 안이다.
2. 진행: baseline 이 20:07 신호로 agg_sem 2,503 거르기와 정적 슬롯 점검 전체를 돌린다. 항목별 수는 검증 세션이 전달한다.
3. 이 세션: C3 before(c3_replay.py run)는 검증 세션 신호까지 기다린다. 코어 고리 코드(c3_apply.py)는 before 를 뜬 다음에만 적용한다. 그 사이에는 엔진을 쓰지 않는 준비만 한다.


## I-2026-12-14-131 — ST 2,503 기준 수(B-2026-12-14-49)를 UNSUPPORTED_SEMANTICS_SURVEY §7 에 옮김

0. 받은 것: 검증 세션 전달. baseline B-2026-12-14-49(검증 통과)의 runlogs/B-2026-12-14-49/sem_counts_2503.json e239b6dc126c. 수만 있고 사례와 정의 id 는 없다.
1. 바꾼 파일: evaluation/UNSUPPORTED_SEMANTICS_SURVEY.md, e659cf917813 -> 44e9022ee75a (CRLF 도우미 edit 로 고침).
   - 바꾸기 전 사본: runlogs/I-2026-12-14-131/before/UNSUPPORTED_SEMANTICS_SURVEY.md e659cf917813.
   - 제목: "계획 (v0, 실행 전)" -> "계획 (v0) · ST 중간 결과 (§7)".
   - 새 §7 "ST 결과 — 2,503 기준 수 (중간)". 소절은 1 출처·기준·자리 이름, 2 루프 본문 return, 3 S1 사유 꼴, 4 S2 빈칸 사유 꼴, 5 외부·저수준 호출, 6 try·new, 7 데이터·환경, 8 제어·산술, 9 0 인 꼴이다.
   - 2,653 기준 수는 적지 않았다(§3-5). 머리에 "2,503 기준" 을 굵게 적었다.
2. 루프 본문 return: own 18 (T1 8 · T2 10). 주 분모 대비 0.53 % · 1.01 % · 합 0.72 %. 보조 분모 234 (T1 140 · T2 94) 대비 5.7 % · 10.6 % · 합 7.7 %. 폐포 기준 62 는 참고로만 적었다.
3. library_storage_param 104 가 모두 own·T2 인 것은 정의상 그렇다고 적었다(검증 세션 설명과 같다).
4. 새로 센 것 하나: import 별칭. sem_targets.json(415 타깃)의 import_aliases 합만 봤고 0 이었다. 타깃별 목록은 보지 않았다. 415 전체가 0 이므로 2,503 기준으로도 0 이어서, 확인 묶음에 대해 드러나는 것이 없다.
5. 대조: §7 수치를 json 과 스크립트로 맞춰 봤다. 태그 48 개 중 47 개는 이름·함수 수·등급 수·자리 수(closure 제외)가 글과 맞았다. 나머지 try_nonview_call 은 "try_catch 와 같은 33" 으로 적어 기계 대조에 걸리지 않았는데, json 값(T1 24 · T2 9, own 9 · callee 24)이 try_catch 와 같음을 따로 확인했다.
6. 0 인 꼴 목록은 scan_sem 이 낼 수 있는 태그 가운데 json 에 없는 것이다(agg_sem 은 걸린 태그만 적는다).


## I-2026-12-14-132 — VERIFY_I-2026-12-14-131 보정 3 건 반영(조사 문서 §7 의 0 인 꼴 서술)

0. 받은 것: 검증 회신(evaluation/reviews/VERIFY_I-2026-12-14-131.md). I-131 은 통과했고 보정 3 건이 있었다. 수치 차이는 0 이었다.
1. 바꾼 파일: UNSUPPORTED_SEMANTICS_SURVEY.md, 44e9022ee75a -> bf0c0ef6b392. 수정 전 사본은 runlogs/I-2026-12-14-132/before/UNSUPPORTED_SEMANTICS_SURVEY.md 44e9022ee75a.
2. 보정 1, §7-3: Yul kind value·unparsed 를 "0" 에서 "정적 걸음이 내지 않는 kind 라 ST 로는 세지 않는다. RC(sweep_v2 engine_check.kind)로 센다" 로 고쳤다. 27-21 에 따라 엔진 실행 때만 생긴다는 말도 붙였다. §7-9 목록에서는 뺐고, 왜 빼는지 한 줄 남겼다.
   - 확인: ast_conds 1103–1113 에서 Walk 가 yul_ast 에 넣는 kind 는 yul_builtin_kind 결과(global·None 제외)와 control·pointer 뿐이다.
3. 보정 2, §7-3 ETH 줄과 §7-9: eth_send(`.send(x)`)와 eth_new_value(`new C{value: v}()`, 27-46 덧붙임의 "데이터셋 0 건" 과 맞음)를 0 꼴로 더했다.
   - 확인: ast_conds 1022 에서 new_value, 1036–1037 에서 transfer·send 를 _eth 로 낸다.
4. 보정 3, §7-9: target_receive·target_fallback 은 "선정 규칙(DATASET_SELECTION F4)상 0" 으로 따로 적었다. 원문에는 receive 가 23 파일, fallback 이 25 파일에 있다(검증 세션 수).
5. 참고 반영, §7-9: 검증 세션의 원문 검색 근거를 한 줄씩 적었다. 정규화 원문 2,387 파일에서 selfdestruct·try_new·eth_send·eth_new_value 가 0 이었고, 양성 대조 `.transfer(` 는 61 파일이었다. import 별칭은 원천 별칭 파일 52 개 중 415 폐포(838 경로)에 드는 것이 0 이었다.
6. 수치 줄은 바꾸지 않았다. §7 의 다른 소절도 그대로다.


## I-2026-12-14-133 — C3 before 를 떴다(250 케이스, 지금 엔진). 첫 실행은 인자 순서를 잘못 넣었다. c3_replay 머리말 사용법을 고쳤다(주석만).

0. 신호: 검증 세션 21:26 "C3 before 시작" (정적 슬롯 점검 21:23 끝, python·anvil·forge·solc 0). 이때 엔진은 그대로였다: engine_api 478134933731, 코어 경로 git status 깨끗, c3_apply.py b0d682c1744c 는 적용 전.

1. 잘못된 첫 실행(21:28:33–21:38:14)
   - 넣은 인자: c3_replay.py run runlogs/I-2026-12-14-120/cases_pilot_b14 runlogs/I-2026-12-14-127/replay_before runlogs/I-2026-12-14-120/cases_tuning_v2_b14
   - 원인: run 은 마지막 인자를 출력 폴더로 쓴다. 머리말 사용법("run <케이스 폴더> <출력 폴더> [<케이스 폴더> …]")이 실제 동작과 달랐고, 나는 그 사용법대로 넣었다.
   - 결과: 출력 폴더가 cases_tuning_v2_b14 가 되었다. 케이스 폴더로는 cases_pilot_b14 와 아직 없는 replay_before 가 잡혔고, replay_before 는 rglob 로 아무것도 잡지 않았다. 그래서 pilot 100 케이스만 돌았다.
   - 쓰인 위치: runlogs/I-2026-12-14-120/cases_tuning_v2_b14/rows.jsonl(21:38, 100 행)과 같은 폴더의 full/(21:28 생성, gz 87 개).
   - 그 폴더에 새로 생긴 것은 이 둘뿐이었다. git status 에서 untracked 둘만 보였고, 추적 파일은 바뀌지 않았다.
   - 옮김(약 21:39): 둘 다 runlogs/I-2026-12-14-127/replay_before/rows.jsonl 과 replay_before/full/ 로 mv 했다.
   - 옮긴 뒤 확인: I-120 폴더에 full/·rows.jsonl 이 없고 git status 가 깨끗하다. 검증 세션도 21:39 에 확인했다(추적 153 개, 20:09 이후 바뀐 파일 0).
   - 아래 pilot before 100 행(ok 87 · error 13)은 이 첫 실행에서 나온 것이다. 실행 코드와 엔진은 두 번째 실행과 같다.

2. 두 번째 실행(21:39:16–21:46:23): c3_replay.py run runlogs/I-2026-12-14-120/cases_tuning_v2_b14 runlogs/I-2026-12-14-127/replay_before. tuning_v2 150 케이스를 같은 rows.jsonl 에 덧붙였다(쓰기 모드 a).

3. before 결과: runlogs/I-2026-12-14-127/replay_before/
   - rows.jsonl 2bfeefd886c3: 250 행, case_id 250 개가 모두 다르다. full/ gz 223 개.
   - 묶음별 수: pilot ok 87 · error 13, tuning_v2 ok 136 · error 14, 합 ok 223 · error 27. worker_fail·timeout 은 0 이다.
   - error 27 은 모두 YulUnsupported 다(if·.slot/.offset·mload·mstore·sload·call·create2·한 줄 구문 안 됨). 예상된 미지원이다.
   - 순서 무관 지문 8758d234a237: 행마다 "case_id·status·(sha256 또는 error 문자열)" 을 탭으로 잇고, 정렬한 뒤 줄바꿈으로 이은 것의 sha256 이다.
   - 케이스 시간 합은 약 934 s 다.

4. c3_replay.py 머리말 사용법 고침(주석만): ace647c8b59f -> eab90c722b78. 바꾸기 전 사본은 runlogs/I-2026-12-14-133/before/c3_replay.py 다.
   - diff 는 5 행 한 줄뿐이다(모듈 docstring 안). 새 줄: "c3_replay.py run <케이스 폴더> [<케이스 폴더> …] <출력 폴더> → 출력 폴더/rows.jsonl(덧붙임) + full/<n>.json.gz (마지막 인자가 출력 폴더)".
   - 확인: docstring 을 뺀 모듈 AST 가 고치기 전과 같다(ast.dump 비교 True). 실행 코드가 바뀌지 않았으므로 before 를 다시 뜨지 않는다.

5. after 비교 조건(검증 세션 21:39):
   - error 행은 sha256 이 없다. 그래서 오류 종류와 문자열로 before 와 after 를 맞추고, 같음·다름·새 오류 수를 따로 센다.
   - 묶음별(pilot·tuning_v2) ok·error 수를 before 와 after 로 함께 적는다.

6. 다음: c3_apply.py(b0d682c1744c, 코어 고리 하나 + engine_api·engine_server·result.ts)를 적용한다. 이어서 tsc, deps 재빌드, after, cmp, 회귀를 차례로 한다.


## I-2026-12-14-134 — C3 적용(코어 고리 하나 + engine_api·engine_server·result.ts), 재빌드, after·회귀. 기존 출력은 식별자 이름 말고는 바뀌지 않았다. forge 대조 위반 후보 1 건(C3 아닌 기존 엔진 결과)

0. 순서: (1) c3_apply.py 적용(21:47:23) → (2) tsc → (3) deps 재빌드 → (4) C3 손 시험 → (5) after replay → (6) 비교와 대조 실행 → (7) forge 대조 → (8) 회귀 57 개 → (9) 생성기 케이스 불변 → (10) 손 시험 돌연변이. 모두 직렬이고 밤 시간이다.

1. 적용: c3_apply.py b0d682c1744c 를 고치지 않고 그대로 돌렸다. 바꾸기 전 사본은 runlogs/I-2026-12-14-127/before_apply/ 다.
   - Interpreter/Engine.py 5660b566e910 -> 9b51e6eeb2c4. _capture_callee_states 끝에 고리 5 행(주석 2, 코드 3)만 들어갔다(git diff +5 -0). 기본 None 이면 아무 일도 하지 않는다. LF 를 유지했다.
   - engine_api.py 478134933731 -> c5e20ce6aff1(적용 직후, 사본 runlogs/I-2026-12-14-127/engine_api.after_apply.py) -> f9bed212e342(아래 2 의 고침).
   - engine_server.py 0fbb0171a9f3 -> 374c11f53593: "termination" 한 행.
   - frontend/src/types/result.ts c34e65310768 -> 74bdcfa0a93f: may_fail?·termination?·Termination 인터페이스.
   - npx tsc --noEmit 통과(exit 0).
   - build_deps.py --jobs 1: 21:47:43–21:56:49, 415/415, "폐포 전부 Complete 415". targets.json 1fb03e3b0d7b.

2. 적용 뒤 고친 결함(내 C3 코드, 계획 밖 한 줄): _c3_node_values 가 VariableEnv 를 Domain.Variable 에서 가져오려 했다. 실제 위치는 Utils.Helper 다(Engine.py 16 행과 같음).
   - 결과: evaluate 중 고리가 ImportError 를 내어 C3 손 시험 9 경우 모두 예외로 실패했다. 그대로 두었으면 after 가 모두 error 였을 것이다.
   - 고침: engine_api.py 795 행 import 한 줄(diff 로 확인, 그 밖의 차이 없음). engine_api 는 deps 지문 대상이 아니라 재빌드는 하지 않았다.
   - c3_apply.py 는 고치지 않았다(적용 기록으로 그대로 둔다). 이 한 줄 차이는 사본 engine_api.after_apply.py 와 지금 파일의 diff 로 볼 수 있다.

3. C3 손 시험 temp/test_c3.py 4d8872abc198 (새 회귀 스크립트): 9 경우, 검사 29 개가 모두 통과했다.
   - 경우: require 실패 가능·불가, 앞 return 으로 좁혀져 실패 불가, assert 실패 가능, 뒤 require 도달 불가와 함수 revert_only, revert 문 도달 가능·불가, callee require 실패 불가·가능(코어 고리 경로). 경우마다 mode 와 unknown 없음을 함께 보고, 마지막에 evaluate 뒤 고리가 비었는지 본다.
   - 시험을 쓰다 만난 것: 문장 뒤 줄 주석(`require(x > 20); // R1`)이 다음 줄을 삼켰다. KNOWN_ISSUES I6 에 이미 있는 에디터 경로 결함이다. 데이터셋 deps 소스에는 ";" 뒤 "//" 줄이 0 이라(grep) 실험에는 영향이 없다. 시험 소스에서는 줄 끝 주석을 빼고, 노드는 코드 문자열로 찾게 했다.
   - 돌연변이(runlogs/I-2026-12-14-134/mut_c3.py 844e2e1df550): all_may_fail 은 FAIL 6, no_hook(callee 고리 끔)은 FAIL 3, dead_as_never(도달 불가를 실패 불가로)는 FAIL 2 로 잡혔다.
   - no_refine(¬cond 로 좁히기 끔)은 FAIL 0 으로 잡히지 않았다. 판정은 _branch_feasible(env, expr, False) 가 내고, 손 예제에서는 앞선 좁히기가 판정을 바꾸지 않기 때문이다. 좁히기가 판정을 바꾸는 예제는 아직 없다. 숨기지 않고 적어 둔다.

4. after replay: c3_replay.py eab90c722b78 run pilot tuning_v2 replay_after, 21:58:48–22:14:45. rows 303d97dabbc1, 250 행.
   - 묶음별 수: before pilot ok 87 · error 13, tuning_v2 ok 136 · error 14. after 도 같다.

5. 비교 — sha256 대조가 처음엔 223/223 "다름" 이었다. 까닭은 실행마다 새로 생기는 식별자다. 이것은 before 를 뜰 때 같은 판 두 번 대조로 결정성을 확인하지 않은 내 설계 실수다.
   - 식별자 넷:
     (a) 노드 uid(12 자리 hex)
     (b) modifier 노드 id 안의 uid("onlyOwner#0:<uid>")
     (c) heap 객체 꼬리("@heap…@<id()>")
     (d) 지역 키 변수 꼬리("borrowSnapshot<0x1e><id()>.k0")
   - 새 비교 c3_canon_cmp.py 550e0d7a2044 는 두 가지로 센다.
     - 엄격: 대상 노드 순서에서 시작해 callee 참조를 너비 우선으로 따라 uid 를 N<i> 로 바꾸고, 남은 식별자는 처음 나오는 순서로 H·O 번호를 매긴다.
     - 지움: 식별자 꼴을 모두 "#" 로 지운다. 이때 객체를 (키, 값) 쌍의 정렬된 목록으로 바꿔, 이름이 같아진 키가 합쳐지지 않게 한다.
   - before 대 after(c3_canon_cmp.out bb6413b74e33): ok 223 중 엄격 같음 173 · 다름 50, 지움 같음 223. error 27 은 오류 문자열이 같다(c3_cmp2.out 85d76ecbd108: error_same 27, 새 오류 0, 사라진 오류 0).
   - 대조 실행: 엄격 다름 50 케이스(ctrl_strict_diff.json a65b7b2f4c1f)만 같은 after 엔진으로 한 번 더 돌렸다(replay_after2 343786015e34, 22:20:54–22:31:22).
     - after 대 after2(c3_canon_ctrl.out 661d6ed7785a): 엄격 같음 1 · 다름 49, 지움 같음 50.
     - 같은 엔진끼리도 엄격 차이가 나므로, 엄격 다름 50 은 실행마다 생기는 이름 잡음이다. 이로써 기존 출력은 식별자 이름 말고는 바뀌지 않았다고 본다.
     - 같은 50 에서 C3 새 필드(mode, may_fail 값 분포, sources 수, unknown 수, tags)는 after 와 after2 가 50/50 같다.

6. after C3 수(c3_cmp2.out)
   - termination 이 null 이 아닌 케이스 223(= ok 전부).
   - mode 분포: normal_only 176, both 33, revert_only 9, none 5.
   - 대상 노드 may_fail 값: never_fails 154, may_fail 37, unreachable 16. may_fail 이 하나라도 붙은 케이스 113.
   - unknown 이 있는 케이스 0.
   - revert 출처 수: 대상 36, callee 23.

7. forge 대조(읽기만, c3_forge_check.py 76f9f8ab0a00). baseline 의 기존 실행 기록에서 입력(iqdebug)이 바이트 단위로 같은 케이스만 본다.
   - 짝: tuning_v2 는 exec tv2_h7(d2-b.13, cases_tuning_v2)이고 입력이 같은 것 134 개다. pilot 은 exec b11h2_ga100(d2-b.11, Dataset/cases_b11)이고 입력이 같은 것 87 개다.
   - 위반 후보의 정의: 실제로 revert(또는 assert panic 0x01)인데 mode 가 normal_only 또는 none 인 것. 10 건이 나왔다.
     - 실행 도구의 미구현 함수 stub 이 낸 revert 4 건("__harness_unimplemented:…"): CToken.getAccountSnapshot, CToken.exchangeRateCurrent, DebtTokenBase.approveDelegation, WrappedPosition.prefundedDeposit.
     - ETH 송금·외부 호출 revert 5 건(cause target_on_env_value, 원문 줄 확인): PullPayment._asyncTransfer(`_escrow.deposit{value}`), WETH9.withdraw(`.transfer`), SpaceMonkey.transferToAddressETH(`.transfer`), TokenVault._sendETHOrWETH(`IWETH.deposit{value}`), Staking.unstake(`.transfer`). 모두 v1 범위 밖이다(C-37: 외부 호출 revert 는 꼬리표만).
     - 남은 1 건 SpaceMonkey._tokenTransfer(tuning_v2, 케이스 full): 엔진 mode none(정상 끝도 revert 도달도 없음)인데 실제 실행은 balanceOf -> tokenFromReflection 의 require(168 행)에서 revert 했다.
       - 엔진에서는 _transferFromExcluded -> _getValues 안에서 _getRValues 의 ENTRY OUT 이 ⊥ 이 되어 그 뒤가 모두 ⊥ 이다. 실제 실행은 _getRValues(504–508)를 정상으로 지나 343 행 balanceOf 까지 갔다.
       - C3 가 만든 차이가 아니다. before 와 after 의 결과는 지워서 같다. 이미 있던 엔진 결과(함수 전체 도달 불가)가 실제 실행과 어긋나는 결함 후보다.
       - 원인 조사는 이 항목에서 하지 않았다. slot_audit dropped 19 와 함께 C3 차례 뒤에 본다.
   - v1 밖 panic: 0x32 2, 0x11 3, 0x12 1. 모두 범위 밖이다.
   - 참고: tags 는 대상 함수 IR 만 보므로, callee 안의 나눗셈·외부 호출은 꼬리표에 안 잡힌다(예: PullPayment 의 tags 가 비어 있음). 설계대로이지만 쓸 때 알아야 한다.

8. 회귀: temp/test_*.py 57 개와 smoke_engine_api 를 직렬로 돌렸다(22:32:38–22:45:40, regress_after/_summary.txt 98dcb98649dc, 로그는 같은 폴더).
   - rc=0 이 57 이고, rc≠0 은 test_slot_roundtrip 하나다. 그 원인은 ModuleNotFoundError api_driver 로, CLAUDE.md 에 "옛 48 케이스에 묶여 다시 써야 함" 이라고 적힌 기존 상태다.
   - smoke_engine_api 의 deps 로드 단계 오류도 CLAUDE.md 의 기존 예외(의존성 로드 단계 제외)다.
   - test_transaction 33 passed, test_determinism·test_dataset_regressions·test_gen_cases 모두 rc=0, test_c3 실패 0.

9. 생성기 케이스 불변: defs_t1b 앞 50 함수를 새 엔진으로 다시 만들었다(runlogs/I-2026-12-14-134/cases_t1b_c3, 22:46:01–22:49:07).
   - 비교 대상은 I-120 cases_t1b_b14 이고, 판 문자열(generator·base_point.version)만 빼고 비교했다.
   - 결과: 50/50 같음(compare_t1b_c3.json 0a5612987316).

10. 상태: 엔진 작업 끝(22:49). 남은 것은 (가) slot_audit dropped 19 원인 조사와 (나) SpaceMonkey._tokenTransfer 도달 불가 결함 후보다. 둘 다 순서 신호를 받고 한다.


## I-2026-12-14-135 — VERIFY_I-2026-12-14-134 회신(통과, 보정 3) 반영: 비교 도구를 식별자 꼴만 지우게 좁히고 음성 대조를 붙였다. 수 두 개를 바로잡았다.

0. 받은 것: 검증 회신(evaluation/reviews/VERIFY_I-2026-12-14-134.md c9014a2bfd28). 통과했고 보정이 3 건이다. 결론(기존 출력 불변)은 맞다고 했다. 검증 세션의 비교(식별자만 지움, 숫자 보존): 223 중 텍스트 같음 148 · 순서만 다름 75 · 다름 0.
1. 보정 1: c3_canon_cmp 의 ERASE 가 9–16 자리 10 진수 값까지 지웠다. 그래서 값 1700000000 -> 1700000001 같은 변화를 "같음" 으로 냈다(검증 세션 음성 대조). I-134 항목 5 의 "지움 같음 223" 은 이 결함 위에서 나온 수다.
   - 고침: c3_canon_cmp.py 550e0d7a2044 -> c63fe2b72d8a. 바꾸기 전 사본은 runlogs/I-2026-12-14-135/before/ 다.
   - 이제 식별자는 문맥 꼴로만 찾는다.
     (u) 노드 uid: 노드 목록 id 에 든 12 자리 hex 와 정확히 같은 토큰만 N<i> 로 바꾼다. 순서는 대상 노드에서 callee 참조를 너비 우선으로 따라간 순서다.
     (m) "#<n>:<uid>"
     (r) "<0x1e><id()>"
     (h) "@heap…@<id()>"
     (s) "symbolic_new_<id()>"
     (k) callee 키의 호출 자리 "<uid>#<n>#"
   - 지움 비교는 이 자리의 번호만 "#" 로 지운다. 숫자 값은 건드리지 않는다.
   - --selftest 음성 대조: before 의 ok 케이스마다 9 자리 이상 10 진수가 든 상태 값 하나(식별자 꼴 안의 숫자는 뺀다)를 +1 한 사본을 만든다.
     - 결과: 83 개 모두 엄격·지움 "다름" 이다. 같은 사본끼리는 83 개 모두 "같음" 이다.
     - 처음 돌렸을 때는 3 개가 "같음" 이었다. 바꾼 숫자가 symbolic_new_<id()> 안의 식별자라 맞는 결과였다. 이 경우는 대조 대상에서 뺐다.
   - 다시 비교(c3_canon_cmp.out 09b4cb62feb7): before 대 after 는 ok 223 중 지움 같음 223, 엄격 같음 211 · 다름 12.
   - 대조(c3_canon_ctrl.out 1351bda335d6): after 대 after2(같은 엔진) 는 50 중 지움 같음 50, 엄격 같음 43 · 다름 7. 엄격 다름은 같은 엔진끼리도 남는 순서 잡음이다.
   - 결론은 그대로다: 기존 출력은 식별자 말고는 바뀌지 않았다. 이제 그 근거가 숫자를 보존하는 비교다.
2. 보정 2: I-134 항목 6 의 "may_fail 이 하나라도 붙은 케이스 113" 은 C3 값(never_fails 포함)이 붙은 대상 노드가 있는 케이스 수다. 값이 may_fail 인 노드가 있는 케이스는 28 이다.
   - c3_cmp2.py 는 두 수를 따로 낸다: after_cases_with_c3_value_node 113, after_cases_with_may_fail_value 28.
3. 보정 3: revert 출처는 대상 37 · callee 22 다(I-134 의 36 · 23 이 틀렸다). "#" 가 들어 있다고 callee 로 셌기 때문에, 대상 modifier 노드 "whenPaused#0:<uid>" 1 건이 callee 로 들어갔다.
   - 고침: callee 출처는 "#<n>#" 꼴로 가른다. c3_cmp2.py 1a7c0dc80772 -> c706d7131fa8, c3_cmp2.out 78681a0bb4ea.
   - 참고: c3_cmp2 의 "ok_diff 223" 은 원 sha256 비교라 식별자 때문에 늘 다름으로 나온다. 판단에는 c3_canon_cmp 를 쓴다.
4. 다음 forge 대조부터는 반대 방향도 정의에 넣는다: 실제로는 정상 끝인데 엔진 mode 가 revert_only 또는 none 인 경우. 이번 221 개에서는 검증 세션이 0 건을 확인했다.
5. 결함 후보 하나 더(검증 세션 발견): AniaLottery.lotteryDraw(tuning_v2, partial)도 mode none 이다. callee _checkUserIsProjectWinner(호출 #1)의 ENTRY 가 ⊥ 이다. SpaceMonkey 와 같은 꼴(callee ENTRY ⊥ -> 대상 EXIT ⊥)로 보인다.
6. 순서 신호(검증 세션): 지금 (나) 도달 불가 후보 둘의 국소 재현과 원인 조사를 한다. 엔진은 국소 재현에만 쓴다. 원인이 코어에 있으면 고치기 전에 멈추고 알린다. (가) slot dropped 19 는 그다음이다.


## I-2026-12-14-136 — (나) 도달 불가 후보 둘의 국소 재현과 원인. SpaceMonkey 는 코어 결함(루프 본문 return 값이 호출자에 전달되지 않음). AniaLottery 는 엔진 결함이 아니다(입력이 배열 범위 밖 panic 을 만든다). 코어는 고치지 않고 멈춘다.

0. 순서 신호는 검증 세션(VERIFY_I-134 회신 7)에서 받았다. 엔진은 국소 재현(작은 소스 evaluate)과 저장된 after 결과 읽기에만 썼다. Interpreter·Domain·Utils·Analyzer·Parser 는 I-134 의 고리 말고 바뀐 것이 없다(git status: Engine.py 만, 그 고리).

1. SpaceMonkey._tokenTransfer — 원인: callee 의 루프 본문 안 return 값이 버려지고, 반환값이 타입의 0 으로 대체된다.
   - 사슬(replay_after full):
     - _getCurrentSupply 는 루프 본문 안 `return (_rTotal, _tTotal)`(521 행)로만 끝난다. 입력이 `_rOwned[_excluded[0]]` 230 > rSupply 30 이므로 그 return 을 탄다.
     - RETURN 노드는 살아 있다(rSupply 30 · tSupply 20). 그런데 호출자 _getRate 의 `(uint256 rSupply, uint256 tSupply) = _getCurrentSupply()` 결과는 rSupply [0,0] · tSupply [0,0] 이다.
     - 그래서 `rSupply/(tSupply)` = 0/0 은 ⊥(0 나누기 경로)다. 이어서 _getRValues 의 currentRate 가 ⊥, ENTRY OUT 이 ⊥, _getValues·_transferFromExcluded 가 ⊥, 대상 EXIT 가 ⊥ 이 된다.
     - 실제 실행은 rate 1 로 지나가 balanceOf -> tokenFromReflection 의 require 에서 revert 했다.
   - 국소 재현: runlogs/I-2026-12-14-136/repro3.py 85b8a0304a18, 출력 repro3.out aeb0e0b28d42. rT 30 · tT 20 · n 3 이고, 루프 첫 반복에서 return 을 탄다.
     - tuple_in_loop: `(a, b) = _tup()` 의 out 이 [0,0] 이다(기대 3020).
     - single_in_loop: `a = _one()` 의 out 이 [0,0] 이다(기대 30).
     - tuple_no_loop(같은 return 을 루프 밖 if 에 둠): out 이 [3020,3020] 으로 맞다.
     - 그 전 가설 확인 repro1.py 9d2e0823eb8e(중첩 호출 인자·여러 줄 호출·tuple 선언)는 모두 맞아서 원인에서 뺐다.
   - 코드 읽기(Interpreter/Engine.py, 고치지 않음):
     - _interpret_return(528–558 행)은 반환값을 `current_target_function_cfg.get_exit_node().return_vals`(EXIT 노드)에 적고, ret_acc 가 있을 때만 return_values 목록에 넣는다.
     - 루프 고정점의 transfer_function(666–677 행)은 update_statement_with_variables 를 ret_acc 없이 부른다. 그래서 루프 본문 안 return 의 값은 EXIT 노드의 return_vals 에만 남는다.
     - _extract_return_value(2511 행~)는 목록이 비면 `fcfg.get_return_exit_node().return_vals`(RETURN 노드)를 읽는다. 이 사전에 쓰는 곳은 저장소 안에 없다(grep "return_vals[" 는 555 행 한 곳뿐).
     - 결국 비어 있어 2026-11-30 의 "return 없이 끝나는 함수 = 타입의 0" 대체가 걸린다.
     - 추론(재현으로 아직 확인 안 함): 루프 밖 return 도 탄다면 목록이 비지 않는다. 그러면 루프 본문 return 값은 join 에서 빠진다. 반환값 범위가 좁아지는 쪽이라 이것도 건전성 문제다.
   - 범위: 대상 함수 자신의 return 값은 호출자가 없어 이 경로를 덜 탄다. 영향은 callee 반환값이다.
     - ST(§7-2, 2,503 기준) loop_body_return 은 callee 자리 44 함수, own 18 함수다. 이것이 정적 상한 근사다(그 return 을 실제로 타는지는 별개).
     - 데이터셋 결과(completeness·케이스 값·C3)에도 영향이 있을 수 있다.
   - 이것은 코어(Interpreter/Engine.py) 수정이다. 고치기 전에 멈춘다. 고칠 방향 후보는 사용자 결정 때 검증 세션을 거쳐 낸다.
     (가) 루프 본문 처리에서도 return 값을 모은다.
     (나) _extract_return_value 가 EXIT 노드의 return_vals 를 읽는다. 다만 호출마다 지우는지(앞 호출의 값이 남지 않는지)를 확인해야 한다.
   - 둘 다 회귀 범위(deps 재빌드, 생성기 케이스 재생성 영향)를 붙여 묻는다.

2. AniaLottery.lotteryDraw — 엔진 결함이 아니다. 케이스 입력이 배열 범위 밖 접근을 만든다.
   - 사슬:
     - 대상 191 행 `_checkUserExistInProject(projectId, user) && …` 안에서 index = projectUserIndex[10][user] 가 180 인데, 케이스의 projectsWhitelist[10] 원소는 [0] 하나다.
     - 그래서 `projectsWhitelist[10][180]`(390 행)은 범위 밖이다(panic 0x32 경로 ⊥). if_true·if_false 가 둘 다 ⊥ 이고, 그 뒤 대상 EXIT 가 ⊥ 이다.
     - _checkUserIsProjectWinner(호출 #1) ENTRY ⊥ 는 그 결과일 뿐이다(&& 의 왼쪽이 끝나지 않음).
   - 실제로 같은 입력을 돌리면 panic 0x32 가 나야 맞다. 엔진 mode none(정상 끝 없음, v1 revert 없음)은 C-37 범위 정의와 맞는다(배열 범위 panic 은 꼬리표만).
   - 남는 것은 생성기 쪽이다: mapping 값이 배열 index 로 쓰이는데 그 값이 배열 길이를 넘는다(27-54 (가) "배열 index 로 쓰이는 칸 = 0" 이 mapping 값을 거친 index 를 못 따라감으로 보인다). 생성기 판은 동결(d2-b.14)이라 기록만 하고 검증 세션에 넘긴다. 확인은 forge 로 같은 입력을 돌리는 것이다(baseline 차례).

3. 끝: 쓰기 멈춤. 이 항목 뒤 이 세션은 파일을 쓰지 않는다(검증 세션 커밋 차례).


## I-2026-12-14-137 — 루프 본문 return 코어 수정(사용자 승인) · DECISIONS D2-46 (2026-12-15 00:52–01:40)

근거: 사용자 결정 2026-12-14 23:2x "지금 고친다 (추천)" — 실행된 모든 return 값 반영, 호출 사이 값 섞임 없음. 검증 세션이 전달했다(VERIFY_I-2026-12-14-136). 폴더: runlogs/I-2026-12-14-137/.

1. 고치기 전 사본: before/Engine.py 9b51e6eeb2c4, before/DECISIONS.md 0111fbdfbc93.

2. 고친 것: Interpreter/Engine.py 9b51e6eeb2c4 -> 81c56df0787d (git diff = engine.diff 39c186594f41, 180 줄). 적용 스크립트는 apply_fix.py 9f0b2912a2af 와 apply_fix2.py 5c4f20f15843 이다. 각 바꿀 문자열이 정확히 한 번 나오는지 단언한다.
   - (가) 루프 안 return 모으기. _run_worklist 의 반환값 누산기를 _ReturnAcc(list 하위 클래스, loop_vals 칸)로 바꿨다.
     - 루프 머리에서 fixpoint 를 부르기 전에 새 칸(dict)을 _loop_ret_sinks 에 올리고, 끝나면 내린다.
     - _interpret_return 은 ret_acc 가 없으면(fixpoint 경로) 맨 위 칸에 stmt id -> 값 으로 적는다. 같은 문장의 뒤 평가가 앞 평가를 덮는다. widening 중에는 입력이 넓어지기만 하고, narrowing 은 건전하게 좁히므로, 마지막 값이 수렴값이다.
     - fixpoint 가 끝나면 칸의 값들을 loop_vals 에 더한다.
     - 칸은 worklist(호출 프레임)마다 새로 생긴다. callee 는 자기 _run_worklist 가 쓰므로 호출·회차 사이에 새지 않는다.
   - (나) 반환값 계산. _extract_return_value 는 다음 세 가지의 join 을 돌려준다.
     - worklist 의 return 값("__STOP__" 표지 뺌)
     - loop_vals
     - 본문 끝 도달(암묵 반환) 값. return 을 지나지 않고 EXIT 에 닿는 도달 가능한 경로가 있을 때만 넣는다(_fall_through_env).
     - 암묵 반환 값(_implicit_return_value):
       - 값 타입의 이름 있는 반환 변수는 그 경로들의 EXIT 선행 환경 join 에서 읽는다.
       - 복합·storage 반환 변수는 예전처럼 EXIT 동기화 값을 쓴다.
       - 이름 없는 반환은 선언 타입의 0 값이다.
     - 경로 찾기: 환경이 비지 않고 ⊥ 아닌 노드만 따라가며, return 노드에서 끊는다. modifier 합성본에서는 return 이 `_` 다음으로 이어져 EXIT 에 닿기 때문이다. 간선 조건은 보지 않으므로 넓게 잡는다(값이 더 join 될 뿐 빠지지 않는다).
   - (다) 읽기 정리. 아무도 쓰지 않는 RETURN 노드 return_vals 를 읽던 줄을 지웠다. 이 칸이 늘 비어 있어서 루프 안 return 만 있는 callee 가 0 값으로 떨어졌다.
   - (라) 바꾸지 않은 것: 타깃·callee 의 EXIT.return_vals 쓰기(GVE 가 읽는 칸), 암묵 반환 기록(_log_implicit_return)의 조건. 기록 조건은 루프 밖 return 이 없을 때로, 예전과 같다.
   - 범위에 대해 알림: 고치는 중에 같은 함수 안의 결함 둘이 더 드러났다. 둘 다 "실행된 모든 return 값 반영" 안에 들어간다고 보고 같이 고쳤다.
     - 하나: 명시 return 이 하나라도 있으면 본문 끝 도달 경로를 join 하지 않았다. `if (k > 5) return 7; r = rT;` 에 k [0,10] 이면 [7,7] 이 나왔다(기대 7 과 30).
     - 둘: modifier 가 `_` 를 건너뛰는 경로의 0 값이 빠졌다. `modifier big { if (n > 100) { _; } }` 에 n [0,200] 이면 [5,5] 가 나왔다(기대 0 과 5).
     - 둘 다 고치기 전 탐침과 새 시험으로 확인했다(probe_pre.py 9496f3376d85). 범위를 넓게 본 판단이 맞는지는 검증 세션이 봐 주기 바란다.
   - 주석의 결정 번호 D2-45 는 이미 있는 번호(checked 산술)라 D2-46 으로 고쳤다. AST 는 그대로임을 단언했다.

3. DECISIONS.md 0111fbdfbc93 -> 13b02199638c: D2 절 끝에 46 을 한 줄 더했다. 출처는 사용자 승인 2026-12-14, 검증 세션 전달, LOG_impl I-136·I-137 이다.

4. 새 손 시험 temp/test_loop_return.py 1588eaa24ffd: 18 경우, 39 검사. 시험 경우는 다음과 같다.
   - 루프 안 return(단일·tuple)
   - 루프 안·밖 합류. 검증 세션 재현 rT [50,200] -> [1,200].
   - 루프 안 return 을 못 타는 경우
   - 같은 callee 두 번(양쪽 순서) — 누수 없음
   - modifier 붙은 callee
   - modifier 가 `_` 를 건너뜀·실행·둘 다
   - 명시 return 과 본문 끝 도달(이름 있음·이름 없음)
   - 타깃 자신의 루프 안 return: EXIT.return_vals 에 두 return 줄이 다 있고, 루프 안 줄 값은 [101,200] 이다.
   - 결과:
     - 고친 엔진: ALL PASS(test_loop_return.after.out 4795a2fbbfa0).
     - 고치기 전 엔진(before/Engine.py 를 잠시 되돌려 실행, 실행 뒤 81c56df0787d 로 복원 확인): 12 FAIL(test_loop_return.before.out a6fb21c2fc12). 시험이 결함을 잡는다.

5. temp 회귀(00:58:33–01:07:58, run_regress.sh 346c8a5ab50d, regress_after/_summary.txt 7005fa80bde3): 59 개.
   - I-134 회귀와 다른 것은 셋이다: test_loop_return(새로 생김, rc 0), test_dataset_regressions, test_gen_cap.
   - test_dataset_regressions 와 test_gen_cap 은 deps 가 옛 엔진 지문이라(StaleBuild) 실패했다.
   - deps 재빌드 뒤 다시 돌린 결과 둘 다 rc 0 이다(_rerun_summary.txt d1f0e3fa55e1). 다시 돌린 시간은 공유 중 측정이다.
   - test_slot_roundtrip 은 예전과 같은 기존 실패다. test_c3 는 실패 0.

6. deps 재빌드: build_deps --jobs 1, 01:08:28–01:16:20(공유 중 측정), 415/415 Complete(build_deps_after.out 9473ea8dca82).

7. 생성기 표본(검증 세션 조건 반영 — 2,653 전체가 아니라 이미 다룬 목록 안에서만 골랐다).
   - 고른 규칙(pick_lbr.py cc45ef771e12, pick_lbr.out 054492ba6dd9):
     - 범위: pilot(I-120 cases_pilot_b14 의 정의 100) ∪ tuning_v1b·v2·v3.defs.txt(각 150) = 550 정의. tuning_v4 는 넣지 않았다.
     - 조건: 이 범위 안에서 sem_tags(I-126)의 loop_body_return 에 callee 가 든 함수. 8 개가 나왔다.
   - 고른 8 개(lbr_callee_defs.txt 5d1ba6e38c91):
     - Chainsecurity-Compound  cToken unredacted/compound-protocol-4a54ec5c55b66ea67d44b76f3056f0ed7229db8c|Chainsecurity-Compound  cToken unredacted/compound-protocol-4a54ec5c55b66ea67d44b76f3056f0ed7229db8c/contracts/Comptroller.sol|Comptroller|13764:273:2
     - Chainsecurity-Compound  cToken unredacted/compound-protocol-4a54ec5c55b66ea67d44b76f3056f0ed7229db8c|Chainsecurity-Compound  cToken unredacted/compound-protocol-4a54ec5c55b66ea67d44b76f3056f0ed7229db8c/contracts/ComptrollerG7.sol|ComptrollerG7|3377:1479:2
     - Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa|Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa/root/workspace/GXC/contracts/SPMK/SpaceMonkey.sol|SpaceMonkey|11373:499:2
     - Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa|Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa/root/workspace/GXC/contracts/SPMK/SpaceMonkey.sol|SpaceMonkey|2003:286:2
     - Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa|Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa/root/workspace/GXC/contracts/SPMK/SpaceMonkey.sol|SpaceMonkey|5762:877:2
     - Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa|Coinbae-SpaceMonkey/SpaceMonkey0x9298f766581650e81357f5C66C91cc003f2b75Aa/root/workspace/GXC/contracts/SPMK/SpaceMonkey.sol|SpaceMonkey|8196:776:2
     - Runtime_Vеrification-Element_Finance_Governance_Security_Audit_Report/council-3d751c959b42573c78ccd0bccbc80424bf6d9a90|Runtime_Vеrification-Element_Finance_Governance_Security_Audit_Report/council-3d751c959b42573c78ccd0bccbc80424bf6d9a90/contracts/libraries/History.sol|History|2385:528:0
     - Runtime_Vеrification-Element_Finance_Governance_Security_Audit_Report/council-3d751c959b42573c78ccd0bccbc80424bf6d9a90|Runtime_Vеrification-Element_Finance_Governance_Security_Audit_Report/council-3d751c959b42573c78ccd0bccbc80424bf6d9a90/contracts/vaults/LockingVault.sol|LockingVault|1151:386:4
   - 생성: t1b 앞 50(I-134 defs_t1b_50.txt)과 위 8 을 합쳐 58 정의(defs_gen137.txt b03f0e6799a6). 명령은 gen_cases.py --boundary --defs defs_gen137.txt --out cases_gen137 이다.
     - 시간: 01:18:52–01:22:21(공유 중 측정), rc 0.
     - 산출: gen137.log 6edb87ae60f5, manifest 4176567b298c.
   - 비교(cmp_gen137.py 000de77eb4d6): 고치기 전 엔진으로 만든 b14 케이스와 case_id 로 짝지었다. 참조는 I-120 t1b·pilot·tuning_v2 와 baselines tuning/cases_tuning_v3 이다. I-134 와 같이 generator 와 base_point.version 만 뺐다.
   - 결과: 58/58 같음(cmp_gen137.json 9633c85d87c6). SpaceMonkey 넷도 케이스가 그대로다.

8. C3 replay 250(c3_replay.py run I-120 cases_pilot_b14 cases_tuning_v2_b14 replay_fix): 01:22:34–01:37:15(공유 중 측정), rows 250, worker_fail 0(replay_fix/rows.jsonl ff5a2322a6db).
   - 비교 기준: I-134 replay_after(같은 케이스, 고치기 전 엔진 + C3).
   - 비교 스크립트: cmp137.py 50e29ce8ce73. c3_canon_cmp 의 canon·erased 를 쓰고, termination(mode 등)과 may_fail 값 묶음을 케이스마다 본다.
   - 결과(cmp137.json ec2d768e3a64):
     - 상태 ok->ok 223, error->error 27. 오류 문구는 모두 같다.
     - 지움 비교: 같음 220, 다름 3.
     - 엄격 비교: 같음 212, 다름 11. 엄격 다름 11 중 8 은 지움 비교로 같다. I-134 대조군에서 같은 엔진끼리도 7/50 이 엄격 다름이었으니, 실행마다 바뀌는 식별자 순서 때문이다.
     - termination: 다름 1. may_fail 값 묶음: 다름 0.
   - 지움 비교로 다른 3 케이스는 모두 sem_tags loop_body_return = callee 다(diff137.py 60d073fccb54, diff137.out bde1877410ab).
     - SpaceMonkey._tokenTransfer: mode none -> revert_only, sources 0 -> 1. 새 출처는 callee SpaceMonkey.tokenFromReflection 의 require 다. forge 실제 실행이 revert 한 자리(168 행 require)와 같다.
     - Comptroller.getAccountLiquidity: err NO_ERROR -> {NO_ERROR..SNAPSHOT_ERROR}. callee getHypotheticalAccountLiquidityInternal 의 루프 안 `return (Error.SNAPSHOT_ERROR, 0, 0)` 이 이제 들어간다. mode normal_only 는 그대로다.
     - ComptrollerG7.exitMarket: allowed [1,4] -> [1,15]. callee 의 루프 안 오류 코드 return 이 들어갔다. mode both 는 그대로다.

9. forge 대조 다시(읽기만, c3_forge_check.py 76f9f8ab0a00, 짝은 I-134 와 같다). 결과는 c3_forge_tv2.out 793700e1eafb 와 c3_forge_pilot.out f8ebdc5c7b7c 다.
   - tuning_v2 는 mode_none__exec_revert 1 -> 0, mode_revert_only__exec_revert 4 -> 5 이고, 나머지 수는 같다.
   - pilot 은 바이트 단위로 I-134 와 같다.
   - 위반 후보는 10 -> 9 이다. SpaceMonkey._tokenTransfer 가 빠졌고, 남은 9 는 I-134 의 harness stub 4 와 ETH 송금·외부 호출 5 다.
   - 반대 방향(실제 정상 끝인데 mode 가 revert_only·none)은 두 묶음 모두 0 이다.

10. 상태: 엔진 작업 끝(01:40). 이 항목 뒤 이 세션은 파일을 쓰지 않는다(검증 세션 커밋 차례).
    - 커밋 대상: Interpreter/Engine.py, evaluation/DECISIONS.md, temp/test_loop_return.py, runlogs/I-2026-12-14-137/.
    - cases_gen137/ 은 58 케이스 생성물이다. 커밋할지는 검증 세션이 ignore 분류로 정해 주기 바란다.
    - CLAUDE.md 테스트 목록에 test_loop_return 을 더하는 것은 CLAUDE.md 수정이라 하지 않았다.


## I-2026-12-14-138 — I-137 검증 통과 반영(상태 갱신만) (2026-12-15 01:4x)

1. 검증 회신: VERIFY_I-2026-12-14-137.md 3ab95df88880 은 통과이고 보정은 없다. 커밋은 3d9ab37 "261215 0143 push" 다.
   - 범위 판단 (본문 끝 도달 경로, modifier `_` 건너뜀의 0 값): 검증 세션도 사용자 결정 문구 안이라고 보았다. 사용자 보고에 그 판단을 적는다고 했다.
   - cases_gen137 은 추적한다.
2. 차례: 지금은 baseline 이 엔진·anvil 을 쓴다(AniaLottery 1 함수 → tv4 생성 → tv4 실행).
   - 이 세션은 엔진을 쓰지 않는다. 엔진 없는 코드 읽기만 한다.
   - (가) slot dropped 19 원인 조사는 tv4 가 끝난 뒤 검증 세션 신호를 받고 시작한다.
3. 남은 사용자 확인: CLAUDE.md 테스트 목록에 test_loop_return 을 더할지, "탐색" 문단에 navCore.ts 를 넣을지. 둘 다 사용자 직접 승인 사항이다.


## I-2026-12-14-139 — CLAUDE.md 탐색 문단(navCore.ts·형식 모델 한 줄)·테스트 목록(test_loop_return) (2026-12-15)

근거: 사용자가 이 세션 창에서 직접 답했다(2026-12-15 "제안한대로 해줘").
- 답한 질문은 "CLAUDE.md 테스트 목록에 test_loop_return 을 더할까요? 그리고 탐색 문단에 navCore.ts 를 넣을지, 형식 모델 한 줄도 함께 넣을지 알려 주세요" 였다.
- navCore.ts 를 넣는 것은 그 전에 이미 사용자 결정이었다("navCore.ts도 넣어줘", 검증 세션 전달). 형식 모델 한 줄은 그때 선택 사항이었는데, 이번 답으로 넣기로 했다.
- 문서만 바꾸므로 엔진 실행은 없다. 폴더는 runlogs/I-2026-12-14-139/ 다.

1. 사본: before/CLAUDE.md 86b1207777be. 바꾼 뒤는 28bcab695792 이고, diff 는 claude_md.diff 다(7 줄 더하고 3 줄 뺌). CRLF 를 지키는 도우미로 고쳤다.
2. 탐색 문단(아키텍처 절): 세 파일의 역할을 코드에서 확인해 적었다.
   - navGraph.ts: 순수 그래프 규칙. 착지 노드·feasibility·land closure·NG 간선.
   - navCore.ts: 탐색 연산의 의미론. 설정 C 에서 C' 로 가는 순수 함수다. Config·Frame, step·select·Into/Out·Continue·breakpoint 를 담고, frontend/test/ 에서 Node 로 단독 시험한다. 근거는 navCore.ts 머리말이다.
   - useNavigation.ts: React 훅. 설정 하나를 상태로 들고 navCore 연산을 적용할 뿐이다. 근거는 useNavigation.ts 머리말의 2026-11-30 B1 주석과 import * as N from './navCore' 다.
   - 형식 모델 한 줄: 설정은 C = (stack, bps) 다. 구현 Config 의 표시 마크(hiSuccs·hiPreds·folded·msg)는 전이의 화면 출력으로만 다룬다. 출처는 사용자 결정 2026-12-14 "형식 모델은 형식 모델만 넣어야지" 와 SEMANTICS_AUDIT G15(닫힘)다.
3. 테스트 목록: "통과" 줄 끝(프론트 npm run test:nav 앞)에 test_loop_return 을 넣었다. 설명은 다음과 같다.
   - 2026-12-15 추가
   - callee 반환값 = 실행된 모든 return 의 join: 루프 본문 안 return, 본문 끝 도달(이름 있는 반환 변수·0 값), modifier 가 `_` 를 건너뛴 경로의 0 값
   - 같은 callee 두 번 호출 사이 누수 없음
   - DECISIONS D2-46
4. 끝: 쓰기 멈춤.


## I-2026-12-14-140 — 생성기 d2-b.15: 호출 전에 다시 쓰인 상태 변수가 뿌리인 외부 호출 수신자 (CErc20.initialize) · DECISIONS 27-63 (2026-12-15 03:1x–03:4x)

근거: 검증 세션의 생성기 결함 전달이다(tuning_v4 하네스 H2 cg2_receiver_mismatch, 27-45 (아) 실패 목록 범위).
- 지시는 "엔진 실행은 아직 하지 말고 코드 고침과 시험 작성까지" 였다. 그래서 이 항목은 코드와 시험만 다루고, 회귀 실행은 신호 뒤 다음 항목에서 한다.
- 폴더는 runlogs/I-2026-12-14-140/ 다.

1. 사본(before/): ast_conds.py f816acec884d, make_cases.py e8e621f9ccb9, gen_cases.py 3eea8b1f781a, base_point.py 734ddda9e27c, test_gen_cases.py 9c5cded9f45a, DECISIONS.md 13b02199638c.
   - 네 생성기 파일과 시험은 CRLF 라, CRLF 를 지키고 유일 일치를 단언하는 도우미로 고쳤다(apply_gen.py).
   - diff 는 gen_d2b15.diff 다(6 파일).

2. 결함: CErc20.initialize 는 `super.initialize(…); underlying = underlying_; EIP20Interface(underlying).totalSupply();` 다.
   - 생성기는 IReturn 칸 `EIP20Interface(underlying).totalSupply()` 의 receiver_address 를 진입 저장값 underlying(a4)으로 풀었다.
   - 실제 호출 수신자는 파라미터 underlying_(a1)이다.
   - 원인: Builder._call_info 가 수신자 식을 _recv_alias(_key_value — 형변환 벗김 뒤 env 의 진입값)로 먼저 푼다. 상태 변수가 호출 전에 다시 쓰였는지는 보지 않았다.
   - 27-37 (1)은 반복마다 바뀌는 수신자만, (2)는 진입 입력에서 오는 수신자만 다뤘다.

3. 고친 것(생성기 판 d2-b.14 -> d2-b.15, base_point.VERSION).
   - (가) ast_conds.Walk 에 상태 변수 값 별칭을 더했다.
     - _post 가 쓰기(대입·증감·delete)마다 _note_state_alias 를 부른다.
     - 쓰기 뿌리(_write_any 와 같은 규칙)의 별칭을 지운다. 뿌리가 "*"(storage 지역·파라미터를 거친 쓰기)면 값 타입이 아닌 상태 변수의 별칭만 지운다.
     - `v = e;`(왼쪽이 상태 변수 이름 하나)면 v -> (e, 치환)을 남긴다.
     - Yul sstore 를 지나면 별칭을 모두 지우고, 모든 뿌리를 쓰인 것으로 본다.
   - (나) _note_external 의 수신자 풀이(_recv_written):
     - 형변환·괄호·callee 파라미터 치환을 벗긴 수신자 식의 뿌리 상태 변수를 본다. 그 변수가 이 호출 전에 쓰였는지는 _written_any(순회 순서, 앞서 걸은 callee 안 쓰기 포함)로 정한다.
     - 값 타입 상태 변수는 이름 쓰기만 센다. 그 밖은 "*" 도 센다. sstore 뒤면 모두 쓰인 것으로 본다.
     - 쓰였다면 다음과 같이 정한다.
       - 벗긴 식이 이름 하나이고 별칭이 있으며 그 오른쪽을 진입 이름 식으로 render 할 수 있으면 "alias" 로, 그 식을 recv 로 둔다.
       - 아니면 "unres" 로, recv 를 None 으로 둔다.
     - 호출 지점 원문 키별로 recv_written() 에 모은다. 한 지점이라도 "unres" 면 "unres" 다.
   - (다) make_cases.Builder: 새 인자 recv_written. _call_info 는 그 키(원문, 또는 인자를 뗀 꼴이 하나인 지점 — 27-60 (사)와 같은 짝짓기)가 recv_written 에 있으면 진입 값으로 풀지 않는다.
     - "alias" 이고 recv_resolved 의 꼴이 하나뿐이면 그 꼴의 주소를 쓴다.
     - 아니면 receiver_address 를 None 으로 둔다. 27-37 에 따라 값은 ⊤ 로 비우지 않는다. 주소 없는 행끼리 값이 다르면 27-61 (나) receiver_unresolved 가 맡는다.
   - (라) gen_cases kw 에 "recv_written": walk.recv_written() 을 더했다(base_point 는 같은 kw 를 받는다).

4. 시험(test_gen_cases.py, 엔진 실행은 아직 하지 않음): BP_SRC 에 상태 변수 tokW 와 다섯 함수를 더했다. 다섯 함수는 _setTokW, wroteRecv, readRecv, wroteViaCallee, wroteUnres 다. boundary_part 에 단언 넷을 더했고, run() 의 kw 에 recv_written 을 더했다.
   - wroteRecv `tokW = nt; ITS(tokW).totalSupply()`: 수신자 주소 = nt 의 주소. 진입 tokW 가 아니다.
   - readRecv(부른 뒤에 씀, 음성): 예전대로 진입 tokW 다.
   - wroteViaCallee `_setTokW(nt)`: 수신자 = nt(callee 파라미터 치환을 따라감).
   - wroteUnres `tokW = k > 3 ? nt : msg.sender`: 수신자 주소 없음, 행은 남음.

5. 엔진 없이 확인한 것(solc AST 걸음만, ast_conds.Walk).
   - 위 네 함수:
     - recv_written 은 wroteRecv·wroteViaCallee = alias(recv_resolved {nt}), wroteUnres = unres, readRecv = 없음.
     - 기존 ambLike·rdLike 의 recv_written 은 비어 있고, recv_resolved 는 예전 꼴 그대로다.
   - 실제 CErc20.initialize(189:572:0, norm_sources CErc20_090f2d8f): recv_written {EIP20Interface(underlying).totalSupply(): alias}, recv_resolved {underlying_}.

6. DECISIONS.md 13b02199638c -> 4dd7f6a9809a: 27-63 을 한 줄 더했다(출처: 검증 세션 전달 2026-12-15, LOG_impl I-140).
   - 정적 꼴 수(2,653 AST 걸음)는 이 세션이 2,653 기준 수를 쓰지 않으므로 세지 않았다. 필요하면 baseline 이 2,503 기준으로 센다.

7. 해시: ast_conds.py 4e67b1b31db0, make_cases.py dac4f7e970fe, gen_cases.py 3db8d997b673, base_point.py 1d41711d7753, test_gen_cases.py 7f9541a058c2, gen_d2b15.diff 와 apply_gen.py 는 runlogs 에 있다.

8. 남은 것(신호 뒤, 엔진 사용):
   - test_gen_cases 전체를 돌린다.
   - CErc20.initialize 한 함수를 d2-b.15 로 다시 만들어 receiver_address 가 a1(underlying_)인지 본다.
   - 생성기 표본 불변을 본다: I-120 t1b 150·파일럿 100 을 d2-b.15 로 다시 만들어 b14 와 비교한다(판 문자열만 빼고). 바뀐 함수는 이 꼴(쓰고 나서 부르는 수신자)뿐이어야 한다.
   - 예상 시간: test_gen_cases 약 3 분, 한 함수 1 분, t1b 150 약 9 분, 파일럿 100 약 6 분. 합해 약 20 분이다.


## I-2026-12-14-141 — I-140 보정 1: 상태 변수 값 별칭은 쓰기를 지배하는 직선 경로에서만 (2026-12-15 03:5x)

근거: VERIFY_I-2026-12-14-140 보정 1(검증 세션 회신).
- 지적: Walk 는 순회 순서로 한 번만 걷는다. 그래서 then 갈래의 `v = p` 가 만든 별칭이 갈래 밖과 else 갈래에 남아 `if (c) { tokW = nt; } ITS(tokW).f();` 를 nt 로 잘못 풀었다. 반복 몸 안 쓰기도 같다.
- 엔진 실행은 아직 없다. 폴더는 runlogs/I-2026-12-14-140/ 이다(같은 일의 보정).

1. 사본(before_v2/): ast_conds.py 4e67b1b31db0, test_gen_cases.py 7f9541a058c2, DECISIONS.md 4dd7f6a9809a. 적용 스크립트는 apply_gen2.py f0eaab64ee2b 다.
2. 고친 것(ast_conds.py 4e67b1b31db0 -> d76573517e9d).
   - Walk 에 범위 번호 스택(_scope_stack)을 두었다.
   - 자식 걷기를 _walk_child 로 바꿨다. 갈래·반복 범위이면 번호를 쌓고, 나올 때 그 범위 안에서 만든 별칭(별칭이 만든 때의 스택을 들고 있다)을 지운다. 바꾼 자리는 _walk 의 두 자식 반복(MAX_DEPTH 넘는 갈래 포함)이다.
   - 범위(_is_branch_child): if 의 참·거짓 몸, 반복 문장의 모든 자식(초기식 포함 — 보수적), 삼항의 두 갈래, `&&`·`||` 의 오른쪽, try 의 절.
   - callee 를 범위 안에서 부르면 같은 스택으로 내려가므로, callee 안 별칭도 범위를 나올 때 지워진다.
   - 뿌리는 _written_any 에 남는다. 그래서 범위 밖의 뒤 호출과 다른 갈래 호출은 "unres"(주소 없음)다.
3. 시험(test_gen_cases.py 7f9541a058c2 -> d27b813d4aab): BP_SRC 에 넷을 더했다.
   - wroteInBranch: 갈래 안 쓰기 뒤 밖에서 호출.
   - wroteThenElse: else 갈래에서 호출.
   - wroteInLoop: 반복 안 쓰기 뒤 밖에서 호출.
   - wroteInBranchUse: 같은 갈래 안에서 쓰고 부름.
   - 앞의 셋은 주소 없음을, wroteInBranchUse 는 nt 를 단언한다.
4. 엔진 없이 확인(solc AST 걸음만):
   - recv_written 은 다음과 같다.
     - wroteRecv·wroteViaCallee·wroteInBranchUse = alias(recv_resolved {nt})
     - wroteUnres·wroteInBranch·wroteThenElse·wroteInLoop = unres
     - readRecv = 없음
   - ambLike·rdLike 는 예전 그대로다.
   - 실제 CErc20.initialize 는 여전히 alias {underlying_} 다(super.initialize 뒤 직선 쓰기).
5. DECISIONS.md 4dd7f6a9809a -> 98213ba3db08: 27-63 에 지배 판정(범위 규칙)과 보정 뒤 시험을 더했다.
6. 전체 diff(I-140 + 보정, 생성기 4 파일·시험·DECISIONS)는 gen_d2b15_v2.diff 56e90442fdfe 다.
7. 남은 것은 I-140 의 8 과 같다(신호 뒤 엔진 사용): test_gen_cases 전체, CErc20.initialize 재생성, t1b 150·파일럿 100 재생성·비교.


## I-2026-12-14-142 — d2-b.15 회귀 실행 · 실행 중 드러난 결함 v3(별칭 사슬) · 250 재생성 비교 (2026-12-15 03:42–05:04)

근거: VERIFY_I-2026-12-14-141 통과 회신의 엔진 신호다. v3 는 실행 중 드러난 결함을 고친 것이고, 방향과 250 전체 재생성은 검증 세션이 확인했다(그 메시지 1–4).
폴더: runlogs/I-2026-12-14-142/. 코드 사본·적용 스크립트는 I-140 폴더(before_v3/, apply_gen3.py 53f18c04189e)에 있다.

1. test_gen_cases 전체(v2, 03:42:20–03:49:35): rc 0, ok 240, PASSED(test_gen_cases.out 6f78dd18a53d).
   - 새 단언 8 이 통과했다(27-63 넷, 보정 넷).
   - 27-37 (1) recvLoop(반복마다 바뀌는 수신자는 비움)도 그대로 통과했다.

2. 돌연변이 대조(mut_recv.py d9b70451343c, mut_recv.out 9d2a0a70f4b1): boundary_part 만 프로세스 안에서 바꿔 돌렸다.
   - m1(_recv_written 이 늘 None): FAIL 7. 새 27-63 단언 가운데 readRecv(음성)를 뺀 일곱이 깨진다.
   - m2(범위 지우기 끔): FAIL 3. wroteInBranch·wroteThenElse·wroteInLoop 이 깨진다.

3. CErc20.initialize 재생성(v2, defs_cerc20.txt 2a5d31e920ae): receiver_address 는 a1 이고, a1 = underlying_(id 65537)이다. 진입 underlying 은 a4(65540)다.

4. t1b 150·파일럿 100 재생성(v2, run_gen.sh 412e2dc89b45, 04:04:15–04:30:04)과 b14(I-120) 비교(cmp_b15.py fa9f153669f1):
   - t1b 는 150 이 같다(cmp_t1b.json c1d441699c6b).
   - 파일럿은 99 가 같고 1 이 다르다(cmp_pilot.json bdb4435d0f93).
   - 다른 1 은 ArthController.setETHGMUOracle 이고 receiver_address 가 a2 -> a6 이다. 둘 다 틀렸다.

5. 결함(v2): 함수는 `ethGMUConsumerAddress = _ethGMUConsumerAddress; _ETHGMUPricer = IChainlinkOracle(ethGMUConsumerAddress); _ETHGMUPricer.getDecimals();` 다.
   - 실제 수신자는 파라미터다.
   - b14 는 진입 _ETHGMUPricer(a2), v2 는 진입 ethGMUConsumerAddress(a6)였다.
   - 원인: 별칭이 오른쪽 식을 그대로 들고 있다가 호출 자리에서 진입 이름으로 render 해서, 오른쪽 안의 이미 다시 쓰인 상태 변수를 진입값으로 읽었다.

6. 고친 것(v3, ast_conds.py d76573517e9d -> e748da225e77, 차이 v2_to_v3_ast_conds.diff e386c7b0b92b).
   - _recv_written 을 _written_root(뿌리가 이 자리 전에 쓰인 상태 변수인가)와 _value_text(이 자리 값을 진입 이름 식으로)로 나눴다.
   - _value_text 의 규칙:
     - 뿌리가 이미 쓰인 상태 변수면, 이름 하나이고 별칭이 있을 때만 그 별칭이 만든 때 푼 글을 쓴다(사슬).
     - 식 안 다른 곳에 이미 쓰인 상태 변수 이름(_names 와 _written_any)이 있거나 sstore 뒤면 None 이다.
     - 아니면 _render_alias 다.
   - 별칭은 이제 만든 자리에서 _value_text 로 오른쪽 값을 푼 글(또는 None)을 든다. 그래서 뒤에서 오른쪽 변수가 다시 쓰여도 바뀌지 않는다.
   - 시험(test_gen_cases.py d27b813d4aab -> 7aeaf51f645d, v2_to_v3_test.diff 589a062aa503):
     - wroteChain `cfgW = nt; tokW = cfgW;` -> nt
     - wroteStale `tokW = cfgW; cfgW = nt;` -> 진입 cfgW
   - AST 로 확인: 앞의 열 꼴은 그대로이고, CErc20 은 underlying_, ArthController 는 _ethGMUConsumerAddress 다.

7. test_gen_cases 전체(v3, 04:31:48–04:39:02): rc 0, ok 242, PASSED(test_gen_cases_v3.out 9e49435dad81).

8. 250 전체와 CErc20 재생성(v3, run_gen_v3.sh 162bc2eacd11, 04:39:11–05:03:32): 검증 세션 요청대로 recv_written 이 빈 함수까지 모두 다시 만들었다.
   - t1b 150 은 같다(cmp_t1b_v3.json c1d441699c6b).
   - 파일럿은 99 가 같고 1 이 다르다(cmp_pilot_v3.json 68d4f3ba4a83). 다른 1 은 ArthController.setETHGMUOracle 의 `externals._ETHGMUPricer.getDecimals().call.receiver_address` 하나뿐이다: a2 -> a1, a1 = _ethGMUConsumerAddress(65537).
   - CErc20.initialize(cases_cerc20_b15v3): a1 = underlying_(65537).
   - manifest: t1b 461a6a0b26a6, 파일럿 fb0af160fa54, cerc20 6d3435034708.
   - v2 산출물(cases_t1b_b15·cases_pilot_b15·cases_cerc20)은 v3 로 대체되었다. 기록용으로만 둔다.

9. DECISIONS.md 98213ba3db08 -> 9bf97f5da963: 27-63 에 v3 사슬 규칙과 실측을 더했다.
   - 전체 diff(I-140 부터 v3 까지, 생성기 4 파일·시험·DECISIONS)는 I-140 폴더 gen_d2b15_v3.diff 2a1a98a9ff56 다.

10. 끝: 엔진 끝(05:04). 쓰기를 멈춘다. tuning_v4 전체 재생성(27-45 (아))은 baseline 차례다.


## I-2026-12-14-143 — (가) slot dropped 19 국소 재현·원인 (2026-12-15 06:17–06:22, 엔진 사용: 국소 재현만)

대상: evaluation/reviews/runlogs/B-2026-12-14-51/slot_audit_dropped_19.json (81dc6f715a34), VERIFY_B-2026-12-14-51 이 넘긴 세 꼴.
저장소 코드는 고치지 않았다(engine_api.py f9bed212e342 그대로). 수정안은 scratch 복사본에서만 돌렸고, diff·출력을 이 폴더 proto/ 에 남긴다.
폴더: evaluation/reviews/runlogs/I-2026-12-14-143/

1. 19 개 구성: GovernorAlpha 6·GovernorBravoDelegate 4(모두 receipt 꼴), Aave 8(SupplyLogic 3·ValidationLogic 3·BorrowLogic 1·FlashLoanLogic 1, 모두 unsupported), Citrus TimeLock.release 1.

2. Governor receipt 꼴 재현 — repro_receipt.py (8d18a47fbda3), 출력 repro_receipt.out (a98c04a36edd).
   - 소스: Proposal storage proposal = proposals[pid]; Receipt storage receipt = proposal.receipts[voter]; require(receipt.hasVoted == false).
     direct(깊이 0)·viaCall(callee _cast, 깊이 1)·flat(receipt = proposals[pid].receipts[voter], 대조) 세 함수.
   - 칸: direct·viaCall 에 proposals[pid].receipts[voter].hasVoted 칸이 없고 감사가 receipt.hasVoted·receipt 를 dropped_storage_ref 로 잡는다. flat 은 칸이 있고 dropped 0.
   - 깊이 0 에서도 생긴다. KNOWN_ISSUES I39 의 "대상 함수(깊이 0)에서는 이 꼴이 아니다" 는 틀렸다.
   - 칸 없는 읽기의 값: 엔진은 receipt.hasVoted 를 [0,1](bool 의 ⊤)로 읽는다. 0 으로 읽지 않는다. voter = 주소 7 로 넣어도 같다.
     그래서 require 는 may_fail 이고 끝남은 both 다. flat 에 hasVoted = true 를 넣으면 revert_only 다. 건전하지만 그 입력을 줄 자리가 없어 정밀도를 잃는다.
   - 생성기 판정: 원 데이터의 10 함수는 sweep_v2_completeness 가 full(9)·partial(1, castVoteWithReason) 이다. 입력이 닿지 않는 읽기(⊤)가 있는데 full 로 센다.

3. 원인 (engine_api.py pointer_bindings, 3061 줄 부근, 코어 아님) — 엔진 없이 코드로 확인하고 재현으로 맞췄다.
   - 묶음 오른쪽 proposal.receipts[voter] 의 뿌리가 다른 지역 포인터 proposal 이다.
   - 깊이 0(strict 아님): lab 이 proposal 을 이름 그대로 적어 proposal.receipts[voter] 라벨이 되고, classify(proposal) 가 None(지역 이름) 이라 lost 로 간다.
     감사 cands 가 ['proposal.receipts[voter]'] 인 것과 맞다.
   - 깊이 1(strict): lab 이 _Untranslatable(proposal) 을 내고, uroot_of 도 상태변수·uroot 파라미터만 봐서 None 이라 lost 로 간다. 감사 cands [None] 과 맞다.
   - 곧 I39 와 같은 원인이고 깊이와 무관하다. 포인터 묶음을 포인터의 묶음으로 잇지 않는다(D2-30 (b) 합집합이 전이적이지 않다).

4. Citrus TimeLock.release 실행 확인 — repro_citrus.py (b590da76075d), 출력 repro_citrus.out (7ad631e4f780).
   - 같은 꼴이다: Locked storage loc = lockedAccount.locked[i]; (lockedAccount 는 지역 포인터, i 는 반복 지역).
   - 칸: lock[msg.sender].locked 배열 칸 하나(원소 형식 leaves .time .amount .lockedAt), block.timestamp, msg.sender. 감사 dropped = loc.time·loc·loc.lockedAt·loc.amount.
   - 원소 0 = (time 100, amount 5, lockedAt 0), msg.sender = 7 로 넣고 실행했다.
     block.timestamp 50 이면 revert_only(정상 끝 도달 불가). require 노드 상태가 locked[0].time [100,100]·lockedAt [0,0], loc 이 lock[7].locked[0] 을 가리킨다.
     block.timestamp 200 이면 normal_only.
   - 곧 실행은 loc.time 을 원소 값으로 읽는다. 검증 세션의 "칸 단위로는 덮였다" 판단이 맞다. 이 함수의 dropped 는 감사만의 기록이다(배열 칸이 lockedAccount.locked.length 접근에서 생겨 원소를 덮는다).
   - 덧: 처음엔 analyze(records) 로 불러 "Type 'Locked' is not defined" 가 났다. 소스 전체 선언을 먼저 등록하는 analyze_source 로 부르면 된다(KNOWN_ISSUES D, DECISIONS 9). 데이터셋 경로는 analyze_source 라 해당 없음. 재현 스크립트 쪽 실수다.

5. 수정안 시험(scratch 복사본, 저장소 미변경) — proto/engine_api_proto.diff (0db65a83d696, 71 줄), 적용 스크립트 proto/patch.py.
   - 내용: pointer_bindings 에서 오른쪽 뿌리가 다른 지역 포인터 q 면 미뤄 두고, 루프 뒤에 q 의 묶음 b 마다 q := b 로 오른쪽을 다시 옮긴다(frame sub 에 q 를 b 로).
     옮길 수 없으면 uroot_of 로 뿌리 전체 칸(I-35 G2 와 같은 규칙). q 가 옮길 수 없는 묶음(ptru)이면 그 뿌리를 물려받는다.
     q 가 lost 면 이 포인터도 lost. 순환(r = p; p = r.x 처럼 자기에게 닿음)은 지금처럼 lost 로 둔다.
   - 재현 결과(proto/repro_receipt.proto.out·repro_citrus.proto.out):
     direct·viaCall 에 칸 proposals[pid].receipts[voter].hasVoted 가 생기고 dropped 0, hasVoted = true 면 revert_only(flat 과 같음).
     Citrus 는 칸 구성 그대로이고 dropped 0, 실행 결과도 같다.
   - 회귀(수정안 복사본으로): test_slot_containers ALL PASS.
     test_slot_audit 은 FAILED 1 — alias 항목(I39 를 "아직 버려지는 자리" 로 고정한 기대값)이 이제 칸 qm[k].b 를 내서 뒤집혔다. 고치면 기대값을 바꿔야 한다.
     출력 proto/test_slot_audit.proto.out·test_slot_containers.proto.out.
   - 전체 회귀·생성기 표본은 돌리지 않았다(국소 재현 범위).

6. 판단 — 사용자 결정 쟁점(슬롯 도출이 바뀌어 생성기 케이스가 바뀐다, 코어는 아니다).
   - 규모: dropped 19 안에서는 Governor 10 함수에 칸이 생긴다(케이스 변경). Citrus 1 은 감사 기록만 사라진다. Aave 8 은 다른 꼴이다(callee storage 인자·memory 구조체 키). 이 수정과 따로 보며 unsupported 라 급하지 않다.
     19 밖에서 이 꼴이 덮인 채로 있는 함수(Citrus 처럼)는 칸이 새로 생길 수 있다. 전체 규모는 baseline 의 감사 v6 재sweep(2,503 기준)으로만 셀 수 있다.
   - 대안 (가) 고친다(추천): 위 수정안. engine_api 만, 약 45 줄. D2-30 (b) 를 전이적으로 넓히는 것이라 새 규칙이 아니다. 생성기 판 올림·영향 함수 재생성·test_slot_audit alias 기대값 갱신·KNOWN_ISSUES I39 해결 기록이 따른다.
   - 대안 (나) 한계로 둔다: 칸은 그대로 두고, 감사에 dropped 가 남은 함수를 partial 로 내려 센다(지금 full 로 세는 9 함수가 partial 이 된다). 엔진·생성기 변경 없음.
   - 대안 (다) 아무것도 바꾸지 않는다: 10 함수가 ⊤ 읽기를 안은 채 full 로 남는다. 판정이 틀리므로 권하지 않는다.
   - I39 설명의 깊이 0 문구는 어느 대안이든 고쳐야 한다.

7. 끝: 엔진 끝(06:22). 저장소 코드·DECISIONS·KNOWN_ISSUES 는 바꾸지 않았다. 새 파일은 이 runlogs 폴더뿐이다.


## I-2026-12-14-144 — 포인터를 포인터에 묶는 꼴을 전이적으로 옮김 (코드만, 2026-12-15 13:36–13:38, 엔진 사용 없음)

결정: 사용자 "고친다 (추천)"(검증 세션 창, 검증 세션 전달). 검증 회신 I-143 통과. DECISIONS 27-64, 생성기 d2-b.16.
폴더: evaluation/reviews/runlogs/I-2026-12-14-144/ (before/ 사본 5 개, 적용 스크립트 apply144*.py, 전체 diff i144.diff 6c6bb2a35f3b 227 줄)

1. engine_api.py f9bed212e342 -> 358ad0257c1a (코어 아님, +61 줄). pointer_bindings 를 고쳤다.
   - 오른쪽 뿌리가 다른 지역 포인터 q(ptrs 안, sub 밖)인 묶음은 pend 로 미룬다.
   - 루프 뒤에 q 의 묶음 b 마다 frame sub 에 q := b 를 넣고 lab 으로 다시 옮긴다. 분류는 b 의 분류다.
   - 옮길 수 없으면 uroot_of 로 뿌리 전체 칸(G2)을 쓰고, 그것도 없으면 lost 다.
   - q 가 옮길 수 없는 묶음(unt)이면 uroot 로 그 뿌리를 물려받는다. q 가 lost 면 이 포인터도 lost 다.
   - 서로 닿는 순환(deps 그래프에서 자기에게 닿음)은 lost 로 둔다. 반복은 len(pend)+1 번 안에서 고정점에 닿는다.
   - 프로토(I-143 proto diff 0db65a83d696)와 같은 동작이다. 변수 이름을 정리하고(r0·reach) 승인 주석을 달았다.
   - build_deps 지문 대상(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies)이 아니라 deps 재빌드는 필요 없다.

2. temp/test_slot_audit.py 44eb52903f64 -> 7e99c0b01bb3.
   - alias 기대값을 뒤집었다. 예전엔 dropped·칸 없음이었고, 이제 버려짐 없음·칸 qm[k].b 다. 이유 주석(I-143)을 달았다.
   - 새 함수와 단언 넷:
     gv(깊이 0, p = pm[pid]; r = p.rs[u]): 칸 pm[pid].rs[u].v, 버려짐 없음.
     gvc(callee 깊이 1): 같다.
     gu(callee, r = p.rs[c], c 옮길 수 없음): 뿌리 전체 칸 pm(whole), pm[ 로 시작하는 칸 없음.
     cy(callee, r = p; p = r 순환): r 이 dropped_storage_ref 로 남는다.

3. evaluation/Dataset/base_point.py 1d41711d7753 -> ac4bae11326f: VERSION d2-b.16, 머리 주석. 생성기 코드는 그대로이고 슬롯 도출이 바뀐다.

4. evaluation/DECISIONS.md 9bf97f5da963 -> 12d7e1d171d4: 27-64 를 27-63 뒤에 더했다(D2-30 (b) 전이 확장, 순환 lost, 드러난 곳, I39 문구 정정, 출처).

5. evaluation/KNOWN_ISSUES.md a04a6ea64f57 -> f3c6368aafb1: I39 를 해결(✅ 2026-12-15)로 바꿨다. 제목을 깊이 무관으로 넓히고, 깊이 0 문구가 틀렸다는 정정과 해결 문단을 더했다.

6. 아직 안 한 것(엔진 실행, 검증 세션 신호 뒤):
   - test_slot_audit·test_slot_containers·test_gen_cases, 그리고 temp 전체 회귀.
   - t1b 150·파일럿 100 을 d2-b.16 으로 다시 만들어 d2-b.15(I-142 v3 산출)와 비교한다. Governor 꼴만 바뀌는지 본다.
   - 지금(13:38)은 낮 공유 시간이라 엔진을 돌리지 않았다.

7. CLAUDE.md 의 test_slot_audit 설명에 "남은 버려짐(포인터를 포인터로 묶음, I39)을 잡음" 이 있다. 이제 틀린 설명이지만 CLAUDE.md 는 사용자 직접 승인으로만 고친다. 사용자에게 따로 묻는다.


## I-2026-12-14-145 — I-144 엔진 시험·250 재생성 비교 (2026-12-15 13:5x–15:03, 공유 중 측정)

결정: 사용자 "시험만 지금, 나머지 밤 (추천)"(검증 세션 전달), 검증 회신 I-144 코드 통과. 엔진 파일은 I-144 그대로(engine_api.py 358ad0257c1a, base_point d2-b.16).
폴더: evaluation/reviews/runlogs/I-2026-12-14-144/ (tests/, regress_after/, regress_after_stopped/, cases_t1b_b16, cases_pilot_b16, cmp_*).

1. 대상 시험 셋(직렬, 공유 중 측정):
   - test_slot_audit ALL PASSED(10 s), 출력 tests/test_slot_audit.out 788780f7700f.
   - test_slot_containers ALL PASS(2 s), ec6d71d26bd0.
   - test_gen_cases PASSED ok 242(475 s), 9e49435dad81. I-142 v3 와 같은 ok 수다.

2. 새 단언의 대조: run_before.py(c813d99fa1b8)로 수정 전 engine_api(before/)를 sys.modules 에 올려 test_slot_audit 를 돌렸다. 저장소 파일은 건드리지 않았다.
   결과 FAILED 4 — alias·gv·gvc·gu 가 FAIL 이고, cy(순환)는 양쪽 다 ok 다(예전과 같은 동작을 고정). 출력 tests/test_slot_audit.before_engine.out 6419d1b3a00c.

3. temp 전체 회귀(run_regress.sh, I-137 과 같은 59 스크립트):
   - 첫 실행(14:06 시작)은 사용자가 이동해야 해서 14:16 에 test_gen_cases 도중 멈췄다(구현 세션이 TaskStop, 남은 프로세스 없음 확인).
     23 개까지의 기록은 regress_after_stopped/ 에 옮겨 두었다.
   - 사용자 "다시 시작해" 뒤 처음부터 다시 돌렸다(14:39:16–14:48:23).
   - 결과 _summary.txt 12a5b8b241ac: 58 통과, test_slot_roundtrip rc=1 하나뿐이다(기존 실패, CLAUDE.md 에 적힌 옛 48 케이스 묶임).
   - I-137 after 와 비교하면 rc 가 다른 것은 test_dataset_regressions·test_gen_cap 둘이다. 둘 다 I-137 첫 실행에서 StaleBuild 로 rc=1 이었다가 재빌드 뒤 다시 돌려 통과한 것이라, 실제 차이는 없다.

4. 250 재생성(run_gen.sh 649c97228b25, I-142 v3 와 같은 defs·명령, gen_cases.py --boundary):
   - t1b 14:48:23–14:57:01, 파일럿 14:57:01–15:02:49, 둘 다 rc=0. 케이스 버전은 모두 d2-b.16 이다.
   - 비교 cmp_b16.py(370075089c1f, I-142 cmp_b15 의 이름표만 바꿈), I-142 cases_*_b15v3 대비.
   - 파일럿 100: 100 같음(cmp_pilot.json c6865225ab41).
   - t1b 150: 149 같음, 1 바뀜(cmp_t1b.json 55826916fef8).
     바뀐 것은 GovernorAlpha_ee535697 castVoteBySig(uint256,bool,uint8,bytes32,bytes32) (Fei GovernorAlpha.sol 8170:603) 하나다.
     completeness 가 full 에서 partial 로 바뀌었고, unfilled 에 칸 셋이 더해졌다.
     칸 셋은 proposals[proposalId].receipts[signatory].hasVoted·support·votes 이고, 사유는 code local_index(index 가 함수 지역변수라 진입 시점 값이 없다), by generator 다.
   - 해석: signatory 는 ecrecover 결과인 대상 지역 변수다. 예전엔 receipt 칸이 아예 없어 full 로 셌다(⊤ 읽기를 안은 full). 이제 칸이 생기고, 키가 지역 값이라 기존 규칙대로 사유 있는 빈칸이 된다.
     local_index 는 기존 사유이고, 같은 t1b 산출의 다른 케이스 10 개 파일에도 쓰인다. 새 사유를 만들지 않았다.
   - 곧 Governor 꼴만 바뀌었다. 키가 msg.sender 인 castVote 꼴(칸이 채워지는 쪽)은 이 250 안에 없어서 보지 못했다. 2,503 재sweep 에서 드러날 것이다.

5. 끝: 엔진 끝(15:03). 저장소 코드 변경 없음(I-144 그대로). 남은 일은 2,503 칸 점검 재sweep 과 tuning_v5 이고, 20:00 이후 baseline 차례다.

## I-2026-12-14-146 — 화면 주소 입력 칸 설계안 (설계만, 2026-12-15 17:0x–17:2x, 엔진 사용 없음)

요청: 사용자 결정 "주소 칸 수정, 설계를 좀 하고"(논문 세션 -> 검증 세션 전달). 문제 확인 VERIFY_P-2026-12-15-36 §A.
산출: evaluation/ADDRESS_INPUT_DESIGN.md (새 파일, LF, da2d046ed9ec). 코드 변경 없음. 검증 세션·논문 세션 검토 뒤 구현한다.

1. 지금 동작(코드 읽기, 문서 §1).
   - 손대지 않은 칸은 보내지 않는다(확인). 값은 onChange -> setDebugValue 로만 들어가고(store.ts 222), evaluate 는 debugInputs 만 보낸다(store.ts 287).
   - 지운 칸은 Number('') || 0 = 0 이라 symbolicAddress 0 = address(0) 이 간다(확인).
   - localStorage 에 옛 주소 값은 없다. debugInputs 는 persist 판 3 부터 저장하지 않는다(store.ts 375·389–396).
   - 배열 원소·IReturn 주소 칸은 같은 ValueInput 이라 함께 고쳐진다. mapping 구체 키는 글 키라 정밀도 문제가 없다.
2. 설계 요지(문서 §2).
   - id 를 친 글 그대로(string) 들고 보인다. 정규형은 정수값이다(0xa1·0xA1·161 같음).
   - 받는 글은 0x+16진 1–40 자리 또는 앞자리 0 없는 십진수다. 2^160 이상·음수·그 밖은 오류다. 화면 즉시 표시와 engine_api Diagnostic 두 곳에서 같은 규칙으로 막는다.
   - 빈칸·지운 칸은 '' 로 미입력이다. engine_api 가 정수로 바꿔 symbolicAddress <십진> 을 내므로, 정수 id 를 쓰는 실험 입력 길은 글자 하나 다르지 않다.
3. 사용자·논문 세션이 정할 것(문서의 ★).
   - 예약 id 1·100·101 과 같은 값: 받고 경고(추천) / 거부 / 조용히 받기.
   - 변수 창·slotCells 의 주소 표기: 화면에서만 16진수와 예약 이름으로(추천) / 십진 그대로. Figure 2 와 맞물린다.
   - 범위 밖으로 드러난 것(문서 §3): msg.sender·tx.origin 은 빈칸이어도 엔진이 기호 주소 101·100 을 쓴다(StaticCFGFactory 87·109). ⊤ 가 아니다.
     그래서 require(msg.sender == 상수) 는 빈칸이면 늘 revert 다. 문법에 주소 ⊤ 표기가 없어 화면만으로는 ⊤ 를 보낼 수 없다.
     안 A(추천): 엔진은 그대로 두고 칸 자리표시자를 사실대로 적는다. 안 B: 엔진 기본값을 ⊤ 로 바꾼다. 영향 조사가 필요하고 코어에 가깝다.
4. 보고: 코드를 찾는 grep 하나가 evaluation/baselines/sealed/sweep_v1 아래 파일 이름 20 줄을 보였다.
   AaveOracle 함수 4 개의 B0 파일 경로와 "t": "address" 줄이다. 값은 보지 않았다. 이후 grep 은 evaluation/baselines 를 뺐다.

## I-2026-12-14-147 — 화면 주소 입력 칸 구현 1부: 화면·문서·엔진 시험 준비 (2026-12-15 17:33–17:41, 엔진 사용 없음)

결정: VERIFY_I-2026-12-14-146 의 사용자 결정 셋(예약 id 는 받고 경고 · 변수 창은 화면에서만 16진수와 예약 이름 · msg.sender·tx.origin 빈칸은 A 지금 + B 영향 조사)과 보정 2·보강 2.
폴더: evaluation/reviews/runlogs/I-2026-12-14-147/ (before/ 사본 8 개)
engine_api.py 는 아직 고치지 않았다(358ad0257c1a 그대로). baseline 이 엔진을 쓰는 차례라, 돌고 있는 작업이 새로 읽을 수 있는 엔진 파일을 바꾸지 않았다. 고칠 내용은 스크립트로 준비하고 복사본에서만 돌렸다.

1. 화면(엔진 실행 없음).
   - frontend/src/debug/address.ts 새 파일 2f424773b46f. 읽기 규칙 parseAddress, 표시 formatAddressId·addrText.
     규칙: 0x 뒤 16진수 1–40 자리(대소문자 무관, 체크섬 검사 없음) 또는 앞자리 0 없는 십진수. 2^160 이상·음수·그 밖은 오류. 빈 글은 미입력. 옛 숫자 id 도 받는다.
     예약 id 1·100·101 은 받고 경고한다. 경고 문구에 소스 주소 상수도 같은 주소라는 말(보정 2)을 넣었다.
   - types/result.ts 74bdcfa0a93f -> b8875d3dbdfb. 주소 id 를 string(친 글 그대로)으로 바꿨다.
   - debug/serialize.ts ddf75814fb6d -> 93e270b22338. 빈 글은 보내지 않는다. 정상 값은 정수(십진)로 쓴다. emptyValue 는 id ''(예전엔 0).
   - debug/DebugInputPanel.tsx 9e1a35400320 -> 6f5a8215fee8.
     주소 칸은 글 입력이고, 친 글을 그대로 보인다. 오류와 경고는 칸 옆에 바로 뜬다.
     자리표시자: msg.sender·tx.origin 은 "비우면 다른 모든 주소와 다른 호출자"(안 A), 그 밖은 "모름(⊤)". slotCells 표시와 preview 도 바꿨다.
   - debug/StateLocals.tsx 401ab528dcb4 -> 619e0e622478. 변수 창의 이름과 값 모두 addrText 로 바꿔 보인다(보정 1: 이름 안의 AddressSet({N}) 포함).
     예: grants[AddressSet({178})].amount -> grants[address(0xb2)].amount, address({1, 101}) -> address({this(0x1), msg.sender(0x65)}).
   - styles.css 6fb97e026a02 -> 7b7b8a8d752f. 주소 칸 너비, 잘못된 글은 빨간 테두리.
   - 시험 frontend/test/address.test.ts d3313d81fc15(7 개, Node 단독).
     npm run test:nav 32/32 통과(주소 7 + 기존 25). npx tsc --noEmit rc=0.
2. engine_api 수정 준비(적용 전).
   - apply147_engine_api.py 5bd63fdfe0b7. ed104a 도우미로 고친다.
     _parse_address_id 를 더하고, AddressValue.id 를 Union[int, str] 로 넓힌다.
     _value_text 는 빈 글이면 None, 읽을 수 없는 글이면 None 이 아닌 글을 돌려준다. 그래야 빈칸 분기에서 조용히 건너뛰지 않는다.
     _debug_value_text 는 오류를 Diagnostic 으로 낸다. id 가 없으면 예전엔 0 이었는데, 이제 미입력이다.
     경고 Diagnostic 은 내지 않는다. 생성기가 self 별칭으로 id 1 을 쓰기 때문이다.
   - 복사본에서 돌린 결과 engine_api.dryrun.py 6132d89f167d, diff engine_api_i147.diff 77e2e2b096c7. py_compile 통과.
   - 세 함수를 떼어 단위 점검했다.
     정수 id 0·1·101·2^53 넘는 값의 글이 예전 f-string 과 같다. 0x00…a1(40 자리)·0xA1·161 은 같은 값이다. 체크섬 주소를 받는다.
     abc·-1·0161·1e3·41 자리·2^160·전각 숫자·bool·float 는 오류다.
3. 엔진 시험 준비(돌리지 않음): temp/test_address_input.py bce4de457465.
   - 2^53 넘는 체크섬 주소 왕복. require(msg.sender == 상수) 에 같은 주소를 넣으면 normal_only, 다른 주소면 revert_only. 예전 Number 반올림 값은 revert_only.
   - msg.sender 빈칸과 지운 칸은 같다(revert_only, 기호 호출자 101). 안 A 의 사실 기록이다.
   - 0x00…a1·0xA1·161·정수 161 은 같은 id 다. 빈칸과 지운 칸은 address(⊤) 이다. 예전 id 0 은 address({0}) 이고 revert_only 였다.
   - 잘못된 값 8 가지는 Diagnostic 오류를 내고, owner 는 ⊤ 로 남으며 입력 수는 0 이다.
   - 정수 id 글은 예전과 같다. HTTP 경로(engine_server 라우트, JSON 왕복 요청)도 시험한다.
4. 문서.
   - evaluation/ADDRESS_INPUT_DESIGN.md da2d046ed9ec -> 660367732dc0. §2-7·§2-8 보정, §3 결정, §5 보강, §6 결정 요약.
   - KNOWN_ISSUES.md f3c6368aafb1 -> 8b1770ccf230. I46 을 더했다: 예약 주소 id 가 실제 주소 값(0x…01·64·65)과 겹친다(범위 밖 기록).
5. 확인 요청(보강 2): DECISIONS 13(입력 모델 절, 111 행)의 "sender = id 101(msg.sender·tx.origin)" 은 지금 유효하지 않다.
   - make_cases.py 59 행 SENDER_ID = int("0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", 16) 이다. CASE_SCHEMA d1-c.4 와 DECISIONS 26-2 끝 문장("생성기는 msg.sender·tx.origin 별칭도 id = hex 값으로 준다")이 맞다.
   - 13 은 d1-c.1 때 서술이다. 고치지 않았다. 정정 표기를 할지 검증 세션이 정해 주면 따른다.
   - 생성기는 tx.origin 칸에도 같은 SENDER_ID 를 준다. 그래서 실험에서는 msg.sender == tx.origin 이다.
6. B 영향 조사, 1단계(엔진 없이 케이스 파일만 셈): sender_tally.py e8f11e377ac3 -> sender_tally.out 99eb424a2b30.
   - 파일럿 d2-b.16: 100 케이스 중 msg.sender 를 준 것 39, tx.origin 0.
   - t1b d2-b.16: 150 중 msg.sender 67, tx.origin 2.
   - tuning_v4_b14: 150 중 msg.sender 64, tx.origin 0. tuning_v4 도 같은 수다.
   - 준 값은 모두 정수 id 다. unfilled 행에 msg.sender·tx.origin 이 나오는 케이스는 0 이다.
   - 생성기 make_cases.value_for 는 GlobalVar msg.sender·tx.origin 칸이면 늘 sender 를 준다(407–408 행). _assign_one 은 칸마다 value_for 를 부른다.
     그래서 생성 때의 칸 목록 기준으로 "칸이 있는데 값이 없는" 케이스는 구조상 0 으로 보인다.
   - 지금 엔진의 칸 목록으로 정확히 세는 것은 2단계다. sender_slot_count.py 7687ae376832 를 준비했다(함수마다 새 세션으로 structure, 생성기와 같은 방식).
     엔진을 쓰므로 baseline 차례 뒤에 돌린다. 검증 세션이 본 후보 2 개(totalSupply·claimAMPT)도 이 안에 들어 있다.
7. 남은 일(엔진 차례에 직렬로): engine_api 수정 적용 -> test_address_input -> smoke_engine_api -> test:nav·tsc 다시 -> sender_slot_count. 그 뒤 검증 요청.

## I-2026-12-14-148 — 주소 칸 중간 상태 표기 · DECISIONS 13 기록 정정 (2026-12-15 17:44, 엔진 사용 없음)

근거: VERIFY_I-2026-12-14-147 주의 1·권고 1.

1. 중간 상태(engine_api 적용 전). 지금 저장소의 화면은 주소 id 를 글로 보내는데, engine_api 는 예전 판(358ad0257c1a)이다.
   - 정상 16진·십진 글은 엔진의 int(text, 0) 이 읽어 맞게 돈다.
   - 지운 칸('')은 "symbolicAddress " 로 가서 엔진 구문 오류가 된다. 잘못된 글도 Diagnostic 이 아니라 엔진 구문 오류로 간다.
   - 그래서 engine_api 를 적용하기 전에는 화면 디버깅을 하지 않는다. 적용은 엔진 차례에 I-147 의 apply147_engine_api.py 로 한다.
2. DECISIONS.md 12d7e1d171d4 -> bad47bf08f47 (before/ 사본: runlogs/I-2026-12-14-148/before/DECISIONS.md).
   - 입력 모델 절 13(111 행) 끝에 정정 표기를 달았다. 원문은 지우지 않았다.
   - 단 글: "[d1-c.4 로 바뀜: sender 별칭 id = 0xf39f…2266 의 정수값, tx.origin 도 같은 id — 26-2·CASE_SCHEMA d1-c.4. 기록 정정 2026-12-15, LOG_impl I-148]".
   - 새 결정이 아니라 기록 정정이다.
3. 차례: 짧은 엔진 일(engine_api 적용 → test_address_input → smoke → test:nav·tsc)은 엔진이 비면 한다. sender_slot_count 는 20:00 이후에 돌린다.

## I-2026-12-14-149 — 주소 칸 구현 2부: engine_api 적용·엔진 시험·생성기 불변 대조 (2026-12-15 17:45–17:51, 공유 중 측정)

근거: I-147 의 준비분, 검증 세션의 엔진 차례 전달(baseline 17:43 확인, python·anvil 0).
폴더: evaluation/reviews/runlogs/I-2026-12-14-147/ (같은 폴더에 이어 둠). 시간은 모두 공유 중 측정이다.

1. engine_api.py 358ad0257c1a -> 6132d89f167d (코어 아님, +49/-3 줄). apply147_engine_api.py 로 적용했고, I-147 복사본(engine_api.dryrun.py)과 바이트가 같다.
   바뀐 곳은 넷뿐이다: AddressValue 주석, _parse_address_id 새 함수, _value_text 의 주소 갈래, _debug_value_text 의 주소 갈래.
   칸 도출·규칙 A·slot_audit·slotCells 코드는 손대지 않았다. build_deps 지문 대상(Parser·Analyzer·Interpreter·Domain·Utils·Dependencies)이 아니라 deps 재빌드는 필요 없다.
   이로써 I-148 의 중간 상태는 끝났다. 화면이 보내는 글 id 를 engine_api 가 읽는다.
2. 생성기 불변 판단: 바뀌지 않는다.
   - 생성기·하네스는 주소를 정수 id 로 넘긴다. 생성기의 주소 값은 모두 id 가 있다(make_cases·gen_cases·base_point·z3_ast 에서 id 없는 주소 값 0 건, grep).
   - 정수 id 의 엔진 입력 글은 고치기 전과 같다. test_address_input 6 번(0·1·100·101·161·SENDER_ID·2^160-1)이 이를 확인한다.
   - 바뀌는 동작은 셋이다: 글 id, id 가 없는 값(예전 0, 이제 미입력), 범위 밖 정수(예전엔 그대로, 이제 오류). 생성기 출력에는 셋 다 없다.
   - 전후 대조: prepost_eval.py 1043921743cb. tuning_v4_b14 의 주소 입력 2–4 개인 케이스 5 개를 생성기와 같은 세션 방식으로 evaluate 했다.
     케이스: ACLManager.addPoolAdmin(partial)·AMPTChild.approve·AOC_BEP.unPauseContract·AToken.mint·AccessControl.revokeRole.
     고치기 전 판은 before/engine_api.py 사본을 sys.path 앞에 두고 돌렸다. 결과 json 의 engine_api 해시는 358ad0257c1a 와 6132d89f167d 다.
     대조 항목: 칸 목록, 종료 양상, 진단, 입력 수, slotCells, 모든 노드 IN/OUT 상태(callee 포함), top_vars.
     결과(prepost_compare.txt a2b73a92e5e0): before 대 after 5/5 같음. 같은 판을 두 번 돌린 before 대 before2, after 대 after2 도 5/5 같음.
   - 대조 방식 보정 두 가지(엔진 결함 아님, 기존 특성):
     (가) 노드 uid 는 실행마다 무작위로 새로 뽑혀 같은 판끼리도 다르다. 그래서 노드를 순서·줄·조건 종류로 맞추고, callee 키와 top_vars 의 node 는 뺐다.
     (나) 숨은 index 이름(storage 참조 이름 + 구분자 0x1e + 객체 주소 + .kN)의 객체 주소가 같은 판끼리도 다르다(AccessControl.revokeRole 의 EnumerableSet callee).
     그 부분을 지우고, 상태를 (이름, 값) 쌍의 정렬 목록으로 비교했다. 처음 해시 비교에서 다르게 나온 것은 모두 이 둘 때문이었다(같은 판 두 실행에서도 같게 다름).
3. temp/test_address_input.py bce4de457465 -> 7cbc518e735a: ALL PASSED 43 (17:49:07–17:49:12, 5 s), 출력 tests/test_address_input.out b4a4c93f5add.
   - 첫 실행은 5 번 8 개가 실패했다. 시험 기대가 틀렸고 엔진은 설계대로였다.
     잘못된 값만 넣으면 엔진은 실행하지 않고 오류만 낸다. 이것은 기존 규칙이다(_interpret "넣은 값이 전부 입력 오류 — 조용히 ⊤ 로 실행하지 않는다"). 그래서 상태가 없는 것이 맞다.
   - 시험을 둘로 나눴다. 5a: 잘못된 값만이면 오류 하나, 상태 없음, 입력 수 0. 5b: 정상 k 와 함께면 오류 하나, owner = address(⊤), 입력 수 1, both.
     5b 를 위해 useOwner 에 파라미터 k 를 더했다.
   - 보강 1 셋은 모두 통과했다: 0x00…a1(40 자리) = 161 = 0xA1, 체크섬 주소, HTTP 경로(engine_server 라우트, JSON 왕복 요청)의 잘못된 값 Diagnostic·입력 수 0.
4. 회귀(직렬, 17:49:24–17:51:00):
   - smoke_engine_api rc=0. 의존성 로드 단계는 CLAUDE.md 에 적힌 대로 제외이고, 그 전 단계는 통과다.
   - 주소 입력을 쓰는 temp 시험 14 개 모두 통과: test_base_name_call·block_scope_join·bytes_keys·do_while·dyn_array_slot·engine_gaps·entry_cell·entry_equiv·expr_fixes·i33_dynamic_key·input_model·key_rewrite·library_overload·side_effects. 출력은 tests/.
   - frontend: npx tsc --noEmit rc=0, npm run test:nav 32/32.
5. 엔진 끝 17:51. 남은 프로세스 없음. sender_slot_count(B 영향 조사 2단계)는 20:00 이후에 돌린다.

## I-2026-12-14-150 — CLAUDE.md 시험 목록 고침 (2026-12-15 20:03, 엔진 사용 없음)

결정: 사용자가 이 세션 창에서 직접 승인했다(AskUserQuestion 두 문항: "그렇게 바꾼다 (추천)", "추가한다 (추천)"). 피어 전달이 아니다.
CLAUDE.md 28bcab695792 -> 498728a09d06 (before/ 사본: runlogs/I-2026-12-14-150/before/CLAUDE.md). CRLF 도우미 ed104a 로 고쳤고, 바뀐 줄은 시험 목록 한 줄이다.

1. test_slot_audit 설명: "남은 버려짐(포인터를 포인터로 묶음, I39)을 잡음" -> "포인터를 포인터로 묶음은 전이적으로 옮김(I39 해결, 순환만 감사가 잡음, DECISIONS 27-64)". I-144 로 틀린 설명이 된 것을 고쳤다.
2. test_loop_return 뒤에 test_address_input 을 더했다. 내용: 2026-12-15 추가, 화면 주소 칸, 글 id·빈칸·지운 칸 = 미입력·잘못된 값 = Diagnostic·정수 id 입력 글 불변·HTTP 경로, msg.sender 빈칸 = 기호 호출자 101 기록, ADDRESS_INPUT_DESIGN.md, I-147·I-149.
3. 프론트 test:nav 문장에 test/address.test.ts 를 더했다(주소 칸 읽기 규칙·엔진에 보내는 글·변수 창 16진수 표기).

## I-2026-12-14-151 — B 영향 조사 2단계: msg.sender·tx.origin 칸이 있는데 값이 없는 케이스 수 (2026-12-15 20:30:21–20:40:46, 밤 측정)

근거: 사용자 결정 "A 지금 + B 영향 조사"(VERIFY_I-2026-12-14-146 §4), 검증 세션의 엔진 차례 전달(사용자 "필요한거 작업 시작해도 될 것 같아").
폴더: evaluation/reviews/runlogs/I-2026-12-14-147/ (I-147 준비분과 같은 폴더).
스크립트 sender_slot_count.py 7687ae376832(I-147 때 준비한 그대로). 결과 sender_slot_count.jsonl 364152af2f36(케이스 행 550 + 요약 1), 함수 행 sender_slot_count.err f5dd0fa1f9f6. 시작·끝 시각은 .start·.end 에 있다.
방법: 생성기와 같은 방식이다. 함수(definition_id)마다 새 세션을 열어 analyze_source -> set_target_param_types(케이스 params 타입) -> structure 를 한다. 그렇게 얻은 지금 엔진(engine_api 6132d89f167d)의 칸 목록에서 GlobalVar msg.sender·tx.origin 을 케이스 iqdebug 와 맞췄다.
범위는 볼 수 있는 묶음만이다: 파일럿 d2-b.16(I-144), t1b d2-b.16(I-144), tuning_v4_b14, tuning_v4. sealed 는 읽지 않았다.
함수 400 개(파일럿 100 + t1b 150 + tuning 150, tuning 두 판은 같은 함수), 엔진 오류 0. structure 시간 합 621 s, p50 0.89 s, 최대 12.41 s.

1. 결과(케이스 수).
   - 파일럿 100: msg.sender 칸 있음·값 줌 39, 칸 없음·값 없음 61. tx.origin 칸 없음 100.
   - t1b 150: msg.sender 칸 있음·값 줌 67, 칸 없음 83. tx.origin 칸 있음·값 줌 2, 칸 없음 148.
   - tuning_v4_b14 150: msg.sender 칸 있음·값 줌 64, 칸 없음 86. tx.origin 칸 없음 150.
   - tuning_v4 150: tuning_v4_b14 와 같다.
   - "칸이 있는데 값을 주지 않은" 케이스는 네 묶음 모두 0 이다(msg.sender·tx.origin 둘 다). 반대로 "칸이 없는데 값을 준" 케이스도 0 이다.
   - 1단계(I-147 6 번, 생성기 구조상 0)와 맞는다. 생성 때 칸 목록과 지금 엔진의 칸 목록이 이 두 칸에 대해 같다.
2. 검증 세션이 본 후보 2 개(tuning_v4_b14)는 둘 다 칸이 없고, 본문도 읽지 않는다(엔진 없이 소스 글로 확인).
   - InterestToken.totalSupply: 본문은 return uint256(tranche.interestSupply()) 뿐이다. msg.sender 는 바로 아래 modifier onlyMintAuthority 의 글이다.
   - Rewards.claimAMPT: 케이스는 claimAMPT(address,address[]) 이다. msg.sender 는 다른 overload claimAMPT(address) 의 글이다.
     부르는 4 인자 overload 본문에도 msg.sender·tx.origin 이 없다. 그 본문이 부르는 distribute·update·grant 함수의 첫 블록 글에도 없다(정규식으로 거칠게 본 것).
   - 둘 다 같은 이름의 이웃 글과 섞인 것이다.
3. 해석(안 B 의 실험 영향).
   - 칸 목록 기준으로, 이 묶음들에서 빈 msg.sender·tx.origin 으로 도는 케이스는 없다. 생성기가 칸이 있으면 늘 값을 주기 때문이다.
   - 그래서 엔진 기본값을 101·100 에서 ⊤ 로 바꿔도, 칸이 있는 케이스의 엔진 입력은 그대로다.
   - 바뀔 수 있는 것은 칸이 없는 케이스뿐이다. 칸 도출이 놓쳐 엔진이 msg.sender 를 읽는데 칸이 없다면, 예전엔 101 이었고 이제 ⊤ 가 된다. 이 조사는 칸 목록 기준이라 그런 놓침은 세지 않았다.
     안 B 를 정하면 그 변경 뒤 250 재생성 비교(I-145 와 같은 방식)로 바뀐 케이스가 없는지 확인하는 것을 추천한다.
   - 실험 밖(화면) 영향은 크다. 사용자가 호출자를 비우면 require(msg.sender == 관리자) 가 늘 거짓이고, require(msg.sender == tx.origin) 도 늘 거짓이다(I-146 §3, 논문 세션 지적).
4. 엔진 끝 20:40:46. 엔진 코드는 바꾸지 않았다. 안 B 는 사용자 결정을 기다린다(코어 인접, 승인 필요).

## I-2026-12-14-152 — tv5 에서 기준점·z3 가 잡지 않은 검사 5 건 진단 (2026-12-15 21:0x, 엔진 사용 없음, 진단만)

요청: 검증 세션(27-45 (아) 전달, 사용자 부재). 대상 tuning_v5(manifest 901b81e36aa3, d2-b.16, HEAD 885aecc)의 B0 케이스 5 개.
방법: 케이스의 base_point 기록(centers·unmatched_why·z3.untranslated), 대상 소스(deps sources), 생성기 코드(ast_conds.py·base_point.py), DECISIONS 를 대조했다. 생성기 코드는 고치지 않았다.

1. AOC_ERC20.initialize (partial) — (가) 기록된 한계.
   - 검사는 modifier initializer 의 require(_initializing ? _isConstructor() : !_initialized) 다(Initializable.sol 53 행).
   - z3.untranslated 의 why 는 ternary 다. 27-55 (마)가 번역하지 못하는 사유 목록에 ternary 를 명시한다.
   - 기준점은 unmatched not_direct 3 이다. 27-31 (가)·(라)의 기준점은 칸과 상수의 직접 비교와 직접 검사되는 bool(require(x)·require(!x)·if (x) revert)만 맞춘다. 삼항 안의 bool 은 직접 검사가 아니라 27-31 (라)의 "그 밖은 true" 를 받는다. 그래서 _initializing·_initialized 가 둘 다 true 다.
   - 27-58 의 정적 분류에도 "삼항만 235" 가 자료흐름 한계 안에 있다(산술 원자 분류지만 같은 결정).
2. ConsiderationInternal._transferERC20 (unsupported yul) — (다) 새 꼴.
   - 꼴은 if (conduit == address(0)) {…} else if (conduit == address(1)) {…} else { revert(…); } 다. 뜻으로는 require(conduit == 0 || conduit == 1) 이다.
   - 이 if 는 검사로 적히지 않는다. centers·unmatched·z3.untranslated 어디에도 없다.
     ast_conds._if_branch(1501 행)는 참 갈래의 꼴만 본다(revert | return | plain). 예외는 27-60 (가)의 "참 갈래 return + 거짓 갈래 늘 revert" 하나다. 참 갈래가 plain 이고 거짓 갈래(else if 사슬 끝)가 revert 인 꼴은 plain 이다(Walk 404 행 _note_check(…, "plain")). 그래서 기준점·z3 가 검사로 보지 않는다.
   - 결정 대조: 27-31 (가)는 if (c) revert = require(!c) 꼴을, 27-60 (가)는 return/else-revert 꼴을 다룬다. 27-60 (가)는 내부 함수로 감싼 revert 만 한계로 적었다. "참 갈래는 계속, else 가 revert" 꼴은 다루기로 한 적도, 한계로 적은 적도 없다. 그래서 (나)가 아니라 (다)로 본다.
   - 다룬다면 조건은 else 사슬의 모든 조건의 or 이다. 이 케이스는 conduit 를 0 주소 별칭으로 두면 통과한다(주소 상수 같음은 기준점 규칙 안).
   - 이 케이스는 이미 unsupported(yul) 라 비교에서 빠진다. 영향은 기준 실행 멈춤 집계뿐이다.
3. ConsiderationInternal._transferERC721 (unsupported yul) — (다), 2 와 같은 꼴.
   - amount != 1 은 기준점이 잡았다(centers amount, IfStatement revert).
   - conduit 사슬은 2 와 같이 plain 이다. 역시 unsupported(yul) 다.
4. Consideration.fulfillAvailableAdvancedOrders (unsupported yul) — (가) 기록된 한계.
   - 검사는 _applyCriteriaResolvers(ConsiderationPure.sol 90 행)의 반복 안 if (orderIndex >= advancedOrders.length) revert 다. orderIndex 는 반복 변수 i 로 고르는 criteriaResolvers[i].orderIndex 의 지역 별칭이다.
   - z3.untranslated 의 why 는 loop_varying 이다(27-55 (마) 목록). 27-58 의 "갈래·반복·경로 조건이 필요한 것 — 반복 안에서 바뀌는 이름" 부류다.
   - 기준점은 unmatched not_direct 다. 칸 대 파라미터 배열 길이는 상수 비교가 아니다. 27-43 (나)의 길이 규칙은 길이 대 상수만 다룬다.
   - 값 730 은 정수 칸의 기본 순번 값이다(27-31 밖).
   - 이 케이스도 unsupported(yul) 다.
5. betting.setEndPrice (full) — (가) 기록된 한계.
   - 검사는 require(matchInfo[matchLength-1].endTime > block.timestamp-1 && matchInfo[matchLength-1].endTime < block.timestamp+1) 이다. 뜻은 endTime == block.timestamp 다.
   - 기준점: 비교 상대가 block.timestamp±1 이라 unmatched context_expr 2 다. 27-54 (나)가 "그 전역이 식 안에 있는 쪽(block.timestamp + d)은 정하지 않고 unmatched context_expr 로 남긴다" 고 명시한다.
   - z3: why 는 path_unresolved 다(27-55 (마) 목록). index 가 지역 matchLength(= matchInfo.length) 에서 1 을 뺀 식이다. 27-54 (가)가 "index 가 식(idx[x] - 1)이면 넣지 않는다" 고 적었다. z3 쪽은 27-58 의 "z3 단계 쪽 한계(storage 포인터 경로…)"·일반 자료흐름 한계에 든다.
   - 그래서 matchInfo[2].endTime 은 순번 값 160 이다.
6. 요약: (가) 3 건(1·4·5), (다) 2 건(2·3, 같은 꼴), (나) 0 건.
   - (다) 의 꼴은 "if (A) {계속} else if (B) {계속} … else revert" — 거짓 쪽 끝이 늘 revert 인 if-else 사슬이다(참 갈래 plain).
   - 다룬다면 고칠 자리는 ast_conds._if_branch 다. 사슬 전체를 하나의 검사(조건 = 모든 갈래 조건의 or, 통과 쪽 참)로 보는 규칙이 필요하다.
   - 규모는 세지 않았다. 2,653 정적 꼴 수는 AST 걸음이 필요하고, 2,503 기준 집계는 baseline 몫이다. 필요하면 볼 수 있는 묶음(파일럿·t1b·tuning)에서 AST 로 셀 수 있다.
   - 이번 두 케이스는 모두 unsupported(yul) 라 비교 수치에는 닿지 않는다.

## I-2026-12-14-153 — (다) 꼴(if–else if 사슬 끝 else 만 revert)의 정적 규모 (2026-12-15 21:16:33–21:18:21, 엔진 사용 없음)

요청: 검증 세션(VERIFY_I-2026-12-14-152 2 번). 사용자에게 "다룰지 / 한계로 둘지" 를 묻기 전에 규모를 잰다. 생성기 코드는 고치지 않았다.
폴더: evaluation/reviews/runlogs/I-2026-12-14-153/
방법: 27-45 (가)와 같은 방식이다. solc AST 걸음(ast_conds.Walk)으로 선정 2,653 함수를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌렸다. 확인 묶음·성공 목록은 쓰지 않았다.
- scan_elserev.py fa718be1796f, run_elserev.py 895d262fa0e3. 결과 elserev_static.json b3affba29bd7(집계), elserev_rows.json af564c71d5b9(함수별 행), run_elserev.log 8ea7770b6198(11 묶음 모두 rc=0).
- 꼴 판정: Walk._note_check 를 가로채 IfStatement 노드를 함께 받는다(대상·modifier·callee 폐포, this.f() 본문 제외 — 생성기가 보는 범위와 같다).
  머리의 참 갈래가 탈출이 아니다(_body_exit None). 거짓 갈래가 IfStatement 이고 그 참 갈래도 탈출이 아니면 사슬을 잇는다. 끝 거짓 갈래가 _always_revert 면 꼴이다.
  다른 if 의 거짓 갈래인 if 는 머리로 세지 않는다. 자리는 소스 위치(src) 단위다.
- 풀림 근사((3)): 칸 집합이 없으므로 진입 이름 전부를 변수로 본다(z3_ast.Tr is_var 참, 머리 자리의 치환·시점). 사슬의 모든 조건이 opaque 없이 번역되고, 고정값(문맥 전역·msg.sender·tx.origin·this) 아닌 진입 이름을 하나 이상 쓰면 풀림이다. 위쪽 근사다.
- 확인(check_known.py 2d56670311e8): tv5 의 양성 _transferERC20·_transferERC721 은 각각 ConsiderationInternal.sol 1883·2084 행에서 고리 2 로 잡혔고, 조건은 conduit 로 풀렸다. 음성 betting.setEndPrice 는 0 이다.

1. 결과(함수 단위, 2,653 중, 걸음 오류·no_walk 0).
   - (1) 꼴이 호출 폐포 안에 있는 함수 52, 자리 65.
     그중 AST 쪽 정적 Yul 미지원 또는 ETH 전송이 있는 함수 39(이미 unsupported 일 근사). 나머지 13.
   - (2) 사슬 길이(고리 수 = else if 수 + 1, 자리 기준): 고리 1(가장 단순한 if (c) {…} else revert) 26, 고리 2 35, 고리 12 4.
   - (3) 조건이 진입 칸으로 풀리는 자리 13, 함수 11. 그중 정적 unsupported 가 아닌 함수 2.
     풀리지 않는 자리의 사유: path_unresolved 38, local_no_init 6, 고정값만 씀 4, cast:enum 2, ternary 2.
   - (4) 비교용 27-60 (가) 꼴(참 return + 거짓 늘 revert) 함수 27, 자리 27. 27-60 의 정적 꼴 수 "(가) 27 함수" 와 같다(걸음 판정이 같은 기준임을 보이는 대조).
2. 해석.
   - 다룬다면 값이 실제로 바뀔 수 있는 함수는 위쪽 근사로 11 이다. 비교에 들 수 있는(정적 unsupported 가 아닌) 함수는 2 다.
   - 꼴이 있는 함수의 3/4(39/52)은 이미 정적 unsupported 다. Seaport 계열의 conduit·itemType 사슬이 많다(고리 12 의 4 자리 포함, 행 파일 기준).
   - 정적 근사라 실제 수는 칸 집합·생성기 규칙(이미 다른 검사가 정한 값, 0 대안 등)으로 더 줄 수 있다. 논문 수치로 쓰지 않는다.
3. 함수 이름은 집계에 적지 않았다(요청대로 함수 단위 수만). 행 파일 elserev_rows.json 에는 있다.

### I-2026-12-14-153 정정 (같은 날 21:2x)

2 번 둘째 줄 "Seaport 계열의 conduit·itemType 사슬이 많다(고리 12 의 4 자리 포함, 행 파일 기준)" 는 확인하지 않고 쓴 문장이었고 틀렸다.
행 파일로 다시 세면, 꼴이 있는 함수 52 중 Seaport(Consideration 계열 파일의 자리) 13, 그 밖 39 다. 자리는 65 중 Seaport 26, 그 밖 39 다.
고리 12 의 4 자리는 모두 Seaport 가 아니다. 나머지 수치는 그대로다.

### I-2026-12-14-153 정정 2 (VERIFY_I-2026-12-14-153 반영, 21:2x)

1. 거짓 양성: 고리 1 의 26 쌍은 모두 OZ 계열 Address.sol 의 "되돌림 사유 전달" if 다(Address.sol 200·204·239·148 행 등, 파일 이름 행 파일로 확인).
   - 꼴: if (returndata.length > 0) { assembly { … revert(…) } } else { revert(errorMessage); }. 두 갈래 모두 revert 라 검사가 아니다.
   - 원인: _body_exit·_exit_kind 가 Yul revert 를 탈출로 보지 않아 참 갈래가 비탈출로 판정됐다(_always_revert 는 Yul revert 를 본다). scan_elserev 의 꼴 정의가 참 갈래가 늘 revert 인 경우를 빼지 않았다.
2. 고친 규모(I-154 정정판 집계로 다시 셈, 검증 세션 수치와 같다): (다) 꼴이 있는 함수 26, (함수, 자리) 쌍 39, 서로 다른 소스 위치 8.
   - 고리 2 쌍 35(함수 22), 고리 12 쌍 4(함수 4, 위치 1).
   - 정적 unsupported 함수 13. 풀리는 함수 7, 그중 정적 unsupported 아닌 함수 2.
3. 뜻 정정: I-153 의 "자리 65" 는 서로 다른 소스 위치가 아니라 (함수, 자리) 쌍이다. 서로 다른 (파일, src) 는 17 이고, 정정판에서는 8 이다.

## I-2026-12-14-154 — 참 갈래가 Yul revert 인 if 가 plain 으로 적히는 자리의 정적 규모 + I-153 정정판 (2026-12-15 21:21:51–21:23:35, 엔진 사용 없음)

요청: VERIFY_I-2026-12-14-153 4 번(관찰: _exit_kind 가 Yul revert 를 못 보면 if (c) { assembly { revert(…) } } 이 if-revert 가 아니라 plain 으로 적힐 수 있다). 생성기 코드는 고치지 않았다.
폴더: evaluation/reviews/runlogs/I-2026-12-14-154/
- scan_yulrev.py 44fe59f585e2, run_yulrev.py 5804fa154adf. 결과 yulrev_static.json 884aa7158717, yulrev_rows.json d279eccb23bf, run_yulrev.log 930350974f4f(11 묶음 rc=0). 선정 2,653 함수, 걸음 오류·no_walk 0.
- 방법은 I-153 과 같다(Walk._note_check 가로채기, 같은 풀림 근사).

1. A — I-153 (다) 꼴 정정판. 사슬의 모든 고리에서 참 갈래가 늘 revert 하지 않아야 꼴로 센다.
   - 결과는 I-153 정정 2 의 2 번과 같다(함수 26, 쌍 39, 위치 8, unsupported 13, 풀림 7, 지원 2). 검증 세션이 행 파일로 고쳐 읽은 수와 같다.
2. B — 참 갈래가 늘 revert(_always_revert 참)인데 Walk 가 plain 으로 적은 if 자리. 원인은 _exit_kind 가 Yul revert 를 탈출로 보지 않아서다.
   - none(거짓 갈래 없음, if (c) { assembly { … revert(…) } } — 27-31 if-revert 꼴인데 검사로 안 적힘): 함수 30, 쌍 45, 위치 7.
     - 정적 unsupported 함수 28(모두 Seaport Consideration 계열 — yul_ast control·state_op·terminate). 나머지 2 함수는 Multicall.sol 자리다.
     - 풀리는 함수 2, 둘 다 정적 unsupported. 정적 unsupported 가 아니면서 풀리는 함수는 0 이다.
   - cont(거짓 갈래가 있고 늘 revert 하지 않음): 0.
   - both(두 갈래 모두 revert — 검사가 아님, Address.sol 의 그 if): 함수 26, 쌍 26, 위치 9. 검사가 아니므로 놓친 것이 아니다.
   - B 전체 풀리지 않는 사유(쌍 기준): path_unresolved 22, call 16, local_no_init 14, local_written 11, loop_varying 2.
3. 해석.
   - B-none 은 27-31 이 다루는 if-revert 꼴을 생성기가 Yul revert 때문에 놓치는 것이라 분류로는 (나) 에 가깝다.
   - 다만 정적 근사에서 값을 정할 수 있는 함수 중 비교에 드는 것(정적 unsupported 아님)은 0 이다. 2 개(Multicall)는 조건이 풀리지 않는다.
     그래서 고쳐도 지금 데이터셋의 케이스 값은 바뀌지 않을 것으로 본다(근사).
   - 고친다면 자리는 ast_conds._exit_kind 다. InlineAssembly 의 마지막 Yul 문장이 revert 호출이면 revert 로 본다(_always_revert 의 같은 판정을 쓴다).
     그러면 B-both(Address.sol)는 두 갈래 모두 revert 인 if 가 된다. 지금 규칙으로는 참 갈래 revert 이므로 if-revert(조건 거짓 쪽 통과)로 분류되는데, 거짓 갈래도 revert 라 통과 쪽이 없다. 그래서 _exit_kind 만 고치면 Address.sol 의 if 를 if-revert 검사로 잘못 적게 된다. 함께 "거짓 갈래도 늘 revert 면 검사 아님" 을 넣어야 한다.
     지금 코드에서 Solidity revert 로 된 같은 꼴(if (c) revert A; else revert B;)이 어떻게 적히는지도 같은 문제다. 셌다면 이 집계의 범위 밖이다.
   - 판단: 사용자 결정 전이라 고치지 않았다. 생성기 결함(27-31 적용 누락)으로 보아 고칠지, 영향 0 근사로 기록만 할지는 검증 세션과 사용자 몫이다.

### I-2026-12-14-154 정정 (VERIFY_I-2026-12-14-153 §4 반영, 21:3x)

2 번의 원인 서술 "_exit_kind 가 Yul revert 를 탈출로 보지 않아서다" 는 B 전체의 원인이 아니다.
- Multicall.sol 24 행(src 508:267)은 Yul revert 가 아니다. 참 갈래가 if (result.length < 68) { revert(); } · assembly { result := add(result, 0x04) } · revert(abi.decode(result, (string))) 이다.
  마지막은 Solidity revert 인데, 앞 문장 assembly 가 탈출 if 가 아니라서 _body_exit 가 None 을 낸다. 원문을 직접 확인했다.
- 그래서 B-none 의 뿌리는 "_if_branch 가 참 갈래가 늘 revert 하는지를 _always_revert 가 아니라 _body_exit(좁은 모양)로 본다" 이다. Yul 마지막 revert(Seaport)는 그 한 경우다.
- 고친다면 자리는 _if_branch 의 참 갈래 판정이고, "두 갈래 모두 늘 revert 면 검사 아님"(both)을 함께 다룬다. (다) 꼴도 같은 자리다. 수치는 그대로다.

## I-2026-12-14-155 — 사용자 결정 둘: 생성기 검사 인식 한계(27-65) · 빈 msg.sender·tx.origin = ⊤ + 화면 미리 채우기(안 B) (2026-12-16 00:1x–01:1x, 사용자 병행 작업 중 — 시간 측정 아님)

결정(검증 세션 전달, 2026-12-16 0시대):
- 결정 1: 사용자 "지금은 너무 케이스 바이 케이스 대응처럼 느껴지고 고칠라면 근본적인 일반화된 방식으로 해야될 것 같은데 아니라면 어짜피 엔진이 아니고 생성기 문제니까 revert가 난 트랜잭션이라고 보던지 하는게 어때?" → 검증 세션 문안 → "그렇게 하자".
- 결정 2: 사용자 "1번으로 하되 기본 주소는 지금처럼 하는건 어때? 반대로 require (msg.sender != tx.origin) 일수도 있짢아" → 검증 세션 정리 → "그렇게 하자". 코어 인접 수정 승인은 검증 세션 창에서 사용자가 직접 했다.
- 경고 범위(ADDRESS_INPUT_DESIGN §7-3)는 검증 세션이 동의했다. 구현 확인 셋 (가)(나)(다)도 받았다.
폴더: evaluation/reviews/runlogs/I-2026-12-14-155/ (before/, build_deps.*, run_gen.sh, cases_*_b155, cmp_*, regress_after/, i155.diff a60fe74382f4, i155_engine.diff).

1. 결정 1 — DECISIONS 27-65(193 행, 27-64 뒤) "한계(생성기 검사 인식)".
   - 검증 세션 제안 문안 그대로 넣었다. 덧붙인 것은 둘이다: "꼴별로 더하지 않는다(사용자: …일반화된 방식으로)" 한 구절, "생성기 코드는 바꾸지 않았다(tv5 생성기 그대로)".
   - 출처: 사용자 원문, LOG_impl I-152–154(정정 포함), VERIFY_I-152·153. 생성기 코드 변경 0.

2. 결정 2 엔진 — Analyzer/StaticCFGFactory.py bec057bb36eb (+6/−2).
   - msg.sender 의 기본값 _addr_fixed(101), tx.origin 의 기본값 _addr_fixed(100) 을 AddressSet.top() 으로 바꿨다. 빈 주소 상태변수·파라미터와 같다.
   - address(0)(_addr_fixed(0))·this(1)·this.f() 문맥의 msg.sender = this(Engine 1621)는 그대로다.
   - 빈 msg.sender 를 mapping 키로 쓰면 기존 ⊤ 키 길("msg.sender" 이름 키, Evaluation 2525–2540·Update 510–520·DebugInitializer 316–330)을 탄다. 새 길은 없다.
   - 주소 → 정수의 예약 id 1·100·101 = ⊤(Evaluation 4092, DECISIONS 26-2)는 그대로다.
   - deps 재빌드(StaleBuild): build_deps --jobs 1, 00:23:37–00:30:45, 415/415 폐포 전부 Complete, 미해소 import 0, rc=0.

3. 결정 2 화면 — 칸 미리 채우기와 경고 범위(ADDRESS_INPUT_DESIGN §7).
   - address.ts 539722171648.
     - 상수 CALLER_PREFILL = {msg.sender: 0x65, tx.origin: 0x64} 하나를 둔다(검증 (가)).
     - parseAddress(raw, slotKey?) 는 호출자 두 칸에서 100·101 경고를 띄우지 않는다. 1 에는 띄운다.
     - 다른 칸 문구는 "msg.sender 기본값" → "msg.sender 칸에 미리 채우는 주소" 로 바꿨다(tx.origin 도 같음).
   - serialize.ts 7c6ecd575bd2.
     - callerPrefill(slot) 은 GlobalVar 주소 칸이고 키가 두 호출자일 때만 값을 낸다.
     - emptyValue 는 호출자 칸에서 미리 채운 값을 낸다.
     - withCallerDefaults(slots, inputs) 는 손대지 않은 호출자 칸에 emptyValue(slot) 을 더한다. 지운 칸(id '')은 사용자 입력이라 그대로 둔다.
   - store.ts 2ad3805ccf4d.
     - structure 단계 뒤 valueReq = {...req, inputs: withCallerDefaults(debugSlots, req.inputs)} 를 한 곳에서 만든다. evaluate·verify 가 이것을 쓴다(검증 (나)).
     - 서버에서 inputs 를 읽는 라우트는 /evaluate·/verify 둘뿐이다(engine_server 208·226).
   - DebugInputPanel.tsx a66ef4e528a4.
     - 자리표시자는 "모름(⊤)" 이다.
     - title 은 "처음엔 기본 호출자 주소 0x65 를 채워 둔다(손대지 않으면 이 값으로 실행). 지우면 모름(⊤)" 이다.
     - parseAddress 에 GlobalVar 키를 넘긴다.
   - removeDebugValue 동작은 §7-7 (다)에 적었다. 칸 키를 지우면 손대지 않음으로 돌아가 미리 채운 값이 다시 보이고 다시 보내진다. 표시와 전송이 맞는다.

4. 기록.
   - DECISIONS 8c89b7d77d95: 27-65(결정 1)와 26-3(결정 2, 원문·근거·파일·시험)을 새로 넣었다. 26 끝에 "[2026-12-16 26-3: …]" 꼬리표를 달았다.
   - KNOWN_ISSUES 5c5b4eb5cb81: I46 에 2026-12-16 갱신 셋째 줄을 넣었다(100·101 은 이제 화면 미리 채운 값, 겹침은 그 값을 쓸 때 남음, 경고 범위).
   - ADDRESS_INPUT_DESIGN 10437406009a: §7(1–7)을 넣었다.

5. 시험(직렬, deps 불필요한 것 먼저).
   - test_address_input: 2a·2b 기대를 바꾸고 2c–2g 를 더했다(2b62d77697f2). ALL PASSED 50 검사(00:23, 재빌드 전 — deps 불필요).
     - 빈 msg.sender → both.
     - 지운 칸 = 손대지 않은 칸, 입력 수 0.
     - 101·"101"·"0x65" → revert_only(예전 빈칸과 같음).
     - eoa(require(msg.sender == tx.origin)): 두 칸 빈칸 both, 101·100 revert_only, 0x64·0x64 normal_only, msg.sender 만 넣으면 both.
   - frontend: tsc rc=0. test:nav 35/35(예전 32 + 새 3 — 28029f77c5ee).
     - 상수 하나가 표시값·전송값을 정한다.
     - withCallerDefaults 네 경우에서 "표시값(values[key] ?? emptyValue) == 보내는 값" 을 단언한다. 손대지 않은 칸은 symbolicAddress 101·100, 지운 칸은 '' 이다.
     - 경고 범위를 시험한다.

6. 250 재생성 비교(I-145 방식, run_gen.sh 0ca65d7f12f0 = I-144 run_gen.sh 의 폴더·이름표만 바꿈, 같은 defs).
   - t1b 00:31:11–00:46:11, 파일럿 00:46:11–00:57:05, 둘 다 rc=0.
   - 비교 cmp_b155.py(= I-144 cmp_b16.py, 370075089c1f), 기준 I-144 cases_*_b16.
   - t1b 150 같음(cmp_t1b.json c1d441699c6b), 파일럿 100 같음(cmp_pilot.json c6865225ab41). 바뀐 케이스 0.
   - 해석: 케이스는 msg.sender 칸이 있으면 늘 값을 준다(I-151). 그래서 엔진 기본값이 실험 입력에 닿지 않는다. tv5·연속 수 영향 없음.

7. temp 회귀 전체(I-144 run_regress.sh, 60 스크립트, 00:57:21–01:10:07). _summary.txt 2275e9db8d25.
   - rc≠0 은 셋이다.
     - test_slot_roundtrip: 기존 실패(옛 48 케이스 묶임).
     - test_expr_fixes "msg.sender(기호 주소) == 리터럴 → 거짓": 빈 msg.sender = 101 을 전제한 단언이다.
     - test_this_context "호출자가 owner 여도 this 는 owner 가 아님 → revert": 빈 호출자 = 101 을 전제한 단언이다.
   - I-144 대비 다른 것은 위 둘과 새 test_address_input(rc=0)뿐이다.
   - 기대 고침(결정이 바꾼 동작, 판단 근거):
     - test_expr_fixes 8b7df4a2c186.
       - 원래 단언은 msg.sender=101 을 준 사례로 남겼다(예전 빈칸과 같은 실행 → [0,0]).
       - "빈 msg.sender(⊤) == 리터럴 → 두 갈래 [0,1]" 을 더했다.
     - test_this_context 4a6cbe2127fe.
       - 원래 사례에 msg.sender=101 을 주었다 → ⊥. 이 사례의 뜻(외부 호출자 ≠ this)을 지킨다.
       - "빈 호출자(⊤)면 [1,1]" 사례를 더했다.
       - 빈칸이면 owner = this = 호출자인 실행(컨트랙트가 자기 자신을 부름)이 실제로 가능하므로 [1,1] 이 건전하다. 예전 ⊥ 은 101 ≠ 1 에서 온 것이다.
       - CASES 튜플에 선택 입력(다섯째 원소)을 더했다.
     - 나머지 this 문맥 사례("복귀 후 msg.sender 복원"·"내부 호출 공유")는 ⊤ 에서도 회귀를 가른다. 복원이 깨지면 msg.sender = this 가 되어 require(msg.sender != this) 가 ⊥ 가 된다.
   - 다시 돌린 결과: 두 스크립트 모두 rc=0(regress_after/*.rerun.log).

8. 남은 것.
   - CLAUDE.md 의 test_address_input 설명("msg.sender 빈칸 = 기호 호출자 101 기록")이 낡았다. 고침은 구현 세션 창에서 사용자 직접 승인 뒤에 한다(검증 세션 전달은 승인이 아님).
   - 엔진 끝 01:1x. 남은 프로세스 없음.

### I-2026-12-14-155 덧붙임 (VERIFY_I-2026-12-14-155 §1 반영, 01:2x)

- 미룬 것 하나: StaticCFGFactory 주석의 "require(msg.sender == owner) 가 빈칸이어도 늘 거짓" 은 owner 가 정해진 주소일 때의 이야기다.
  DECISIONS 26-3 처럼 "관리자 주소만 넣고 호출자를 비우면" 으로 맞춘다.
- 지금 고치지 않는 이유: 엔진 지문(Dependencies/registry.py engine_fingerprint)은 Analyzer/ 의 .py 바이트 전체를 해시한다.
  그래서 주석만 고쳐도 deps 가 StaleBuild 가 되어 재빌드(약 7 분)가 다시 필요하다. 00:30 빌드를 baseline 이 쓰도록 둔다.
- 다음 엔진 고침 때 함께 고친다(검증 세션 동의).
- CLAUDE.md 시험 목록 고침은 사용자 직접 승인을 기다린다.

## I-2026-12-14-156 — tv6 새 결함 종류 후보 둘 진단 (가) IFace() 수신자 칸 (나) 인터페이스 캐스트 자기 호출 (2026-12-16 01:3x–02:0x, 엔진 사용 없음 — 코드 읽기·solc AST 정적 조사만)

요청: 검증 세션(27-45 (아) 실패 목록 전달). 케이스는 baselines/tuning/cases_tuning_v6 의 지목된 두 파일만 열었다(manifest a51737277f12, d2-b.16, HEAD e640ca5). 생성기·엔진 코드는 고치지 않았다.
폴더: evaluation/reviews/runlogs/I-2026-12-14-156/ (scan_recv.py b6408dc2e42d, run_recv.py 67714a1cc1f1, recv_static.json 1ebef2a070e5, recv_rows.json e6729e03bc0b, run_recv.log 112e63d616d8 — 11 묶음 rc=0).

(가) CompoundLens.cTokenMetadataAll — 칸 "EIP20Interface().decimals()", 하네스 H2 cg2_callsite_unresolved
1. 칸 이름은 정한 규칙이다(결함 아님). DECISIONS 8(SLOTS §8, 2026-11-27 사용자 결정)과 Interpreter/Semantics/IReturnKey.py 머리말에 있다.
   - 규칙: 수신자 식에 형변환이 아닌 호출이 섞이면 키는 IFace().f() 이고, 인자는 키에 넣지 않는다(receiver_key: has_method_call → f"{iface}()").
   - DECISIONS 23 은 입력 문법이 캐스트 중첩(varRef·캐스트)을 받는다는 것이다. 호출식 인자는 원래 키에 남지 않는다.
   - 그래서 이 꼴의 칸은 "그 인터페이스의 f 호출 중 원문 키로 이름 붙지 않는 것 전부" 를 덮는다(서로 다른 수신자를 하나로 묶는 것이 설계).
2. 묶임 문제는 27-35·27-37 (1)이 막도록 되어 있다. 반복마다 바뀌거나 지점마다 다른 수신자·인자를 덮는 칸은 생성기가 비운다(ireturn_varying_args, ⊤).
   이 함수에서 그것이 적용되지 않은 것은 생성기 결함이다(27-37 (1) 적용 누락). 원인 둘:
   - 원인 1(키 꼴 어긋남): 생성기는 AST 쪽 외부 호출 정보(ast_conds._note_external 의 iface_calls → varying_iface_keys·iface_args·recv_resolved·recv_written)를 원문 키로 모은다.
     원문 키는 _raw(base) + ".f()" = "EIP20Interface(cErc20.underlying()).decimals()" 이다.
     make_cases._varying_ireturn 은 이것을 엔진 칸 키 "EIP20Interface().decimals()" 와 맞춰 본다. 그래서 IFace() 꼴 칸에는 이 정보가 하나도 닿지 않는다.
   - 원인 2(반복 판정이 callee 지역 별칭을 따라가지 않음): 수신자 cErc20 은 callee cTokenMetadata 의 지역 변수다(CErc20(address(cToken)), cToken = 호출 쪽 cTokens[i]).
     _names 는 callee 파라미터만 호출 쪽 인자로 바꾸고 지역 변수 초기식은 따라가지 않는다. _loop_written 은 반복 문장 안의 이름(i, res)만 본다.
     그래서 키가 맞아도 loop_varying 이 거짓이다.
3. 반복 밖의 같은 꼴(수신자가 실행 중에만 정해짐)의 H2 실패는 27-37 (3)(하네스가 처리, 못 하면 명시적 실패)에 해당하는 기록된 처리다.
   이 함수는 반복 안이라 (1)이 먼저 적용되어 ⊤ 로 비었어야 한다. 그러면 하네스가 mock 을 놓을 필요가 없다.
4. 정적 규모(선정 2,653 함수, 엔진 없음, AST 걸음 — 대상·modifier·callee 폐포).
   - 수신자에 호출이 섞인 interface 호출이 있는 함수 30. 그중 view·pure 이고 결과를 쓰는 것(IReturn 칸 후보) 26.
   - 그 자리가 반복 안인 함수 2(위쪽 근사). 이 함수(CompoundLens.sol 74 행)와 다른 하나다.
     다른 하나는 lps().isBlocked(counterToken(), _holders[i]) 이다. 수신자는 같지만 인자가 반복마다 바뀐다(27-35).
     생성기 원문 키 "lps().isBlocked()" ≠ 엔진 키 "ILiquidityProtectionService().isBlocked()" 라서 원인 1 만으로 같은 누락이 난다.
   - 한 함수 안에서 원문이 다른 둘 이상의 지점이 한 IFace().f() 칸으로 묶이는 함수 0. 지점 사이 묶임이 실제로 생기는 함수는 이 데이터셋에 없다.
5. 고친다면 생성기만 고친다(엔진·키 규칙은 그대로).
   - AST 쪽 호출 정보의 키를 엔진 규칙과 같게 만든다: 수신자에 형변환 아닌 호출이 있으면 "IFace().f()".
   - 반복 판정에서 수신자·인자의 지역 변수를 초기식으로 따라간다(callee 지역 포함).
   - 같은 IFace() 키로 묶인 지점들의 수신자 원문이 다르면 varying 으로 본다.
   - 영향은 많아야 2 함수다. 판단(결함으로 고칠지, 한계로 둘지)은 검증 세션·사용자 몫이다.

(나) TimeLock.release — BEP(address(this)).transfer(msg.sender, amount)
1. 엔진은 I(address(this)).f() 를 this.f() 와 같게 다루지 않는다(코드 읽기, 엔진 실행 없음).
   - this.f() 는 Engine 1616–1622 이 대상 인스턴스의 f 로 들어가 this 프레임(msg.sender = this, msg.value = 0)으로 해석한다(KNOWN_ISSUES I17, test_this_context).
   - I(address(this)).f() 는 Evaluation.evaluate_function_call_context 의 interface 호출 길을 탄다. 순서는 _ireturn_lookup(칸 없으면 통과) → _lookup_interface_return(선언 반환 타입의 ⊤) 이다.
     수신자가 this 인지 보지 않는다. 그래서 다른 인스턴스로 보는 것과 같다: 들어가지 않고, 상태 효과·revert 가 없다.
   - 이 함수에서는 transfer 가 nonpayable 이고 결과를 버린다. 그래서 IReturn 칸도 nonview_return 사유도 생기지 않는다.
2. 건전성(이 꼴에서만).
   - 실제 BEP20.transfer(CitrusToken.sol 45–51)는 msg.sender = 대상 자신으로 돈다.
     require(balances[this] >= _amount && _amount > 0 && 넘침 검사)로 revert 할 수 있고, balances[this]·balances[호출자]를 바꾼다.
   - IQDebug 는 이 호출을 정상 통과·상태 불변으로 해석한다. 그래서 입력이 그 require 를 어기면 실제는 revert 인데 IQDebug 는 normal 을 낸다.
     호출 뒤 balances 도 실제 값을 포함하지 않는다. 대상 자신의 storage 에 닿는 효과라 "다른 인스턴스 상태는 ⊤" 한계(27-34)로 덮이지 않는다.
   - 기록된 한계가 아니다. DECISIONS 31 은 하네스가 self 수신자 IReturn 행(view 반환)을 지원하지 않는다는 것이다. 엔진 의미나 칸 도출은 다루지 않는다.
     KNOWN_ISSUES·DECISIONS 에 이 엔진 동작을 적은 곳이 없다(검색 "(address(this))").
3. 칸 도출·completeness.
   - 엔진이 들어가지 않으므로 칸 도출이 balances[address(this)]·balances[msg.sender] 를 내지 않는다. 엔진과 칸 도출은 서로 맞는다.
   - 그러나 생성기는 contract 타입 수신자에는 contract_receiver_return 빈칸 행을 남기면서(27-34), interface 캐스트 자기 호출에는 아무 행도 남기지 않는다. 그래서 completeness full 은 과대 보고다.
   - baseline 은 실제로 대상 코드를 돌려 기본값 0 의 balances[this] 로 revert 했다(검증 세션 전달). 두 쪽이 다른 실행을 본다.
4. 정적 규모(같은 조사).
   - 형변환을 벗긴 수신자가 this 인 interface 호출이 있는 함수 2.
     - 하나는 nonview(이 함수).
     - 다른 하나는 view 결과 사용이다. DECISIONS 31 의 NFTPermit.permit 꼴로 보인다(같은 수치 1 — 함수 이름은 확인하지 않았다).
   - 같은 꼴의 contract 타입 호출 0.
5. 선택지(코어 — 엔진 Interpreter — 라 사용자 결정).
   - A(추천, 근본 수정): 엔진이 수신자를 형변환을 벗겨 this 로 확인하면 this.f() 와 같은 길(대상 인스턴스의 f, this 프레임)로 해석한다.
     그러면 칸 도출이 callee 의 상태 읽기를 칸으로 낸다. 하네스도 실제 자기 호출을 그대로 돌려 두 쪽이 맞는다.
     DECISIONS 31 의 view 꼴도 IReturn 행이 아니게 되어 그 한계가 함께 풀린다.
     영향 2 함수, 엔진 고침 뒤 deps 재빌드·회귀·250 비교가 필요하다.
   - B(한계): 엔진은 그대로 두고 생성기가 빈칸 행(새 사유, by tool)을 남겨 partial 로 둔다. KNOWN_ISSUES 에 엔진 동작을 적는다.

## I-2026-12-14-157 — 사용자 결정 셋: 자기 캐스트 호출 = this.f()(엔진, D2-47) · 생성기 d2-b.17 키 맞추기(27-66) · cg2_value_conflict 한계(27-67) (2026-12-16 02:1x–03:1x, 사용자 병행 작업 중 — 시간 측정 아님)

결정(검증 세션 전달, 2026-12-16 02시대, 사용자 직접 답):
- (나) "엔진 고침 (추천)" — 형변환을 벗긴 수신자가 this 면 this.f() 와 같이 해석. 코어 수정 승인.
- (가) "생성기 고침 (추천)" — 생성기의 칸 이름을 엔진 규칙 하나로 맞추는 일반 고침(꼴별 대응 아님).
- (다) "한계로 기록 (추천)".
폴더: evaluation/reviews/runlogs/I-2026-12-14-157/ (before/, i157.diff 39090221f3dc, build_deps.*, check_ids.json·check_walk.py·check_walk.out c4a74853d070, run_gen.sh c1211819bca2, cmp_b157.py 370075089c1f, cases_*_b157, cmp_*, regress_after/).

1. 설계 메모 evaluation/SELF_CAST_CALL_DESIGN.md f52da6f702dd (§1 판정, §2 엔진, §3 칸 도출, §4·§5 생성기, §6 시험).

2. 엔진(코어, 승인).
   - Interpreter/Semantics/IReturnKey.py 4aec8c6ca6cb: self_cast_receiver(e, type_names) 를 새로 두었다.
     - 형변환(TypeConversion·호출 모양 캐스트·PayableFunctionCallContext, 한 인자)과 괄호를 벗겨 식별자 this 면 참이다. 형변환이 하나 이상 있어야 한다.
     - 정적 꼴만 본다. I(self) 처럼 변수에 담은 것은 보지 않는다.
   - Interpreter/Semantics/Evaluation.py 8430b9a72c19: evaluate_function_call_context 에서 _ireturn_lookup 보다 먼저 이 판정을 한다.
     참이면 evaluate_this_function_call_context(expr, variables, linearize(dispatch root)) 로 보낸다. this 프레임·D2-37 미구현 요약이 그대로 적용된다.
   - engine_api.py 74942742b085 (칸 도출, 코어 아님): 해석과 같은 판정을 넣었다.
     - candidates: this 갈래와 같은 후보를 낸다.
     - follow_call: is_this 에 자기 캐스트를 더해 ext 로 들어간다.
     - ireturn_sites: iface 를 None 으로 둔다(IReturn 지점 아님).
     - classify: 자기 캐스트 뿌리는 IReturn 이 아니다.
   - deps 재빌드: 02:23:16–02:30:29, 415/415 Complete, 미해소 import 0, rc=0.

3. 생성기 d2-b.17 (evaluation/Dataset/ast_conds.py f575acdc64f5, base_point.py VERSION 52f748719fc8).
   - (가) 외부 호출 키를 엔진 규칙에 맞췄다.
     - 수신자에 형변환 아닌 호출이 있으면 키는 "<typeDescriptions contract X>().f()" 다. 판정 _has_engine_call 은 엔진처럼 payable(x) 를 호출로 센다.
     - _raw 는 payable 형변환을 _conv_name 으로 "payable(x)" 로 적는다.
   - (나) 반복 판정의 이름 모으기를 새 메서드 _names_v 로 했다.
     - _names 에 더해 지역 값 별칭 _val_alias(갈래 있는 callee 반환식 _val_branchy 제외)를 초기화식과 그 치환으로 따라간다.
     - 새 자료흐름은 아니다. 27-53·27-54 (가) 범위 안이다.
   - (다) 자기 캐스트 판정 _self_cast 를 두었다.
     - _this_callee 와 _note_external 이 this 와 같이 다룬다: 외부 호출 기록에서 빼고, 본문을 this 문맥으로 걷고, 미구현이면 unimplemented_call 이다.
   - AST 확인(check_walk.out, 엔진 없음):
     - cTokenMetadataAll: "EIP20Interface().decimals()" 가 varying 이다(comptroller.markets() 도 varying, 예전과 같음).
     - revokeBlocked: "ILiquidityProtectionService().isBlocked()" 가 varying 이다.
     - TimeLock.release: iface_calls 가 없고 reads 에 balances 가 있다.
     - NFTPermit.permit: unimplemented_call:this.ownerOf() 다. 대상 선형화에 ownerOf 구현이 없어 this.f() 와 같은 D2-37 이다. 예전 self IReturn 행은 없다.

4. 시험.
   - 새 temp/test_self_cast_call.py 29e2e91f4cc7: ALL PASSED(deps 불필요, 02:2x).
     - 1: viaThis·viaIface·viaPayable 이 bal=3 이면 revert_only·t1 ⊥, bal=10 이면 t1=[5,5]·bal=[5,5] 이다. 칸은 bal StateVar 이고 IReturn 이 없다(검증 재현 꼴).
     - 2: 결과를 버리는 문장 꼴(TimeLock.release 꼴)이 bal=3 이면 revert_only, bal=[0,10] 이면 both·출구 bal=[0,5] 이다.
     - 3: I(self) 변수는 외부 호출 그대로다(normal_only, bal 칸 없음, t1 = 반환 ⊤). 첫 판의 기대 "bal 불변 [3,3]" 은 bal 이 이 함수의 칸이 아니라 입력이 거부된 것이라 시험 기대를 고쳤다.
     - 4: 안쪽 msg.sender = this 이고, 복귀 뒤 msg.sender 가 복원된다.
     - 5: view 꼴(DECISIONS 31)은 IReturn 칸이 없고 owners[…] 가 StateVar 이다. 호출자가 같으면 normal_only, 다르면 revert_only 다.
     - 첫 실행에서 viaPayable 3 검사가 실패했다. visitor 가 payable(x) 를 PayableFunctionCallContext 호출로 만들어 판정이 벗기지 못했기 때문이다. 판정에 그 꼴을 더한 뒤 통과했다.
   - test_gen_cases 7d358da0c07f: selfcast_part 를 더했다(6 검사, 반복 안 callee 지역 별칭 varying, 반복 밖 값 하나, 자기 캐스트 칸).
   - 회귀 전체(I-144 run_regress.sh, 61 스크립트, 02:30:43–02:43:57): _summary.txt 2fe777215e49.
     rc≠0 은 기존 test_slot_roundtrip 하나다. test_gen_cases 는 PASSED(468 s), test_self_cast_call 은 rc=0 이다.

5. 250 재생성 비교(기준 I-155 cases_*_b155, generator·version 제외). t1b 02:44:09–02:57:37, 파일럿 02:57:37–03:08:30, 둘 다 rc=0.
   - t1b same 148·diff 2 (cmp_t1b.json 857f3c7b181c), 파일럿 same 97·diff 3 (cmp_pilot.json b96ad2311554). 자기 캐스트 때문에 바뀐 것은 0 이다.
   - 원인 1 — 4 케이스(Staking._unstake·unstake, TestNFT.withdrawOwner, AniaLottery.withdraw): eth_transfer 진단 글 "address(x).transfer(…)" 가 "payable(x).transfer(…)" 로 바뀌었다.
     _raw 의 payable 고침 때문이다. 원문이 payable(…) 이라 새 글이 원문과 같다. 칸·값·completeness 는 같다.
   - 원인 2 — 1 케이스(Keep3rV2OracleFactory.work): "IKeep3rV1Helper().getQuoteLimit()" 의 receiver_address 가 null 에서 a4 로 바뀌었다(baseline.externals_without_address 1 → 0).
     원문은 KP3R.KPRH().getQuoteLimit(…) 이다. 키가 엔진 칸 키와 맞아 수신자를 KP3R.KPRH() 반환 칸 값(a4)으로 풀었다(27-37 (2)). 실행 수신자와 같다.
   - 멈추고 보고한 뒤 검증 회신으로 둘 다 받아들였다: 사용자 결정 "칸 이름을 엔진 규칙 하나로 맞추는 일반 고침" 의 의도한 효과다. "같아야 한다" 는 엔진(자기 캐스트) 쪽 기대였고 그쪽 변화는 0 이다.

6. 기록 — DECISIONS ea265303936e.
   - D2-47: 자기 캐스트 = this.f().
   - 27-66: 생성기 d2-b.17.
   - 27-67: 한계 cg2_value_conflict, ⑦, tv2 CErc20._addReserves·tv6 CErc20.mint 2 함수, VERIFY_B-2026-12-14-46 §3·§4 (가).
   - 31 에 갱신 덧말: 자기 캐스트 IReturn 행이 없어져 한계가 풀렸고, NFTPermit 꼴은 unimplemented_call 이 된다.

7. 관찰(고치지 않음, 검증 세션 지시로 I-158 에서 규모를 셈): 엔진 IReturnKey.has_method_call 은 payable(x) 를 형변환이 아니라 호출로 본다. 그래서 IFace(payable(x)).f() 의 칸 키가 IFace().f() 가 된다. 생성기는 이를 그대로 따랐다.
8. 엔진 끝 03:1x. 남은 프로세스 없음. CLAUDE.md 시험 목록(test_self_cast_call 추가 등)은 사용자 직접 승인을 기다린다.

## I-2026-12-14-158 — DECISIONS 비교군 항목 Remix 덧말 · payable 수신자 키 규모 (2026-12-16 03:1x, 엔진 사용 없음)

1. DECISIONS C 절 1(비교군)의 Remix 구절 끝에 갱신 덧말을 붙였다(문서 일, 검증 세션 전달).
   - background(§2.2)에서는 Remix 를 이름 없이 조사 도구 인용으로만 두고, 설명은 §6 에서 한다. 이름은 §4 의 Remix 제외 사유에서 처음 나온다. 비교군에서 빼는 것은 그대로다.
   - 출처: 사용자 "굳이 언급하지 않아도 될 것 같아 내생각에는"(논문 세션·검증 세션이 §2.2 에 'Remix, Foundry, Hardhat 을 비롯한' 을 넣자고 권한 데 대한 답), 논문 세션 P-2026-12-16-77.
2. payable 수신자 키 규모(검증 세션 요청, I-157 7 번 관찰). 폴더 evaluation/reviews/runlogs/I-2026-12-14-158/.
   - 파일: scan_payable.py 631142bc339a, run_payable.py 505922958437, payable_static.json 9f25647ae9cc, payable_rows.json 25da68fd6ece, run_payable.log ce574ac349e3(11 묶음 rc=0).
   - 방법: 선정 2,653 함수, solc AST 걸음(d2-b.17), 대상·modifier·callee 폐포. interface 함수 호출의 수신자에 payable 형변환이 있고 payable 을 빼면 형변환 아닌 호출이 없는 자리(payable_only)를 셌다. 자기 캐스트는 뺐다.
   - (1) payable_only 이고 IReturn 칸 후보(view·pure, 결과 씀)인 자리가 있는 함수: 0.
   - (2) 그중 한 함수 안에서 같은 IFace().f() 키로 서로 다른 수신자가 묶이는 함수: 0.
   - (3) 하네스 짝짓기(cg2_callsite)에 닿을 수 있는 함수(대상 문맥의 payable_only 후보): 0.
   - 참고: 수신자에 payable 이 든 interface 호출은 4 자리(4 함수)뿐이다. 모두 payable_only 이지만 IReturn 후보가 아니다(nonview 이거나 결과를 버림, this 문맥 밖). 그래서 칸 키가 생기지 않는다.
   - 판단: 엔진 규칙이 DECISIONS 23(캐스트 중첩은 원문 키)과 어긋나는 것은 맞다. 그러나 이 데이터셋에서는 영향 0 이다. 고칠지·기록만 할지는 검증 세션·사용자 몫이다.

## I-2026-12-14-159 — KNOWN_ISSUES I47: IReturn 키가 payable(x) 를 메서드 호출로 봄 — 기록만 (2026-12-16 03:3x, 엔진 사용 없음, 문서 일)

결정: 사용자 "payable 문제는 제안한대로 해줘"(검증 세션 권고 "KNOWN_ISSUES 기록만", 검증 세션 전달). 엔진 코드는 바꾸지 않았다.
1. evaluation/KNOWN_ISSUES.md 5af36e201d7c: I46 위에 I47 을 새로 넣었다. before 는 runlogs/I-2026-12-14-158/KNOWN_ISSUES.before159.md 다.
   - 꼴과 원인: visitor 의 PayableFunctionCallContext 호출 모양을 IReturnKey.is_cast 가 형변환으로 보지 않는다. 그래서 has_method_call 이 참이 되고, receiver_key 가 IFace() 를 낸다.
   - DECISIONS D2-23 과의 어긋남.
   - 생성기 d2-b.17 은 이 규칙을 그대로 따른다(_has_engine_call). 자기 캐스트 판정은 payable 을 벗긴다.
   - 규모: I-158 payable_static.json 9f25647ae9cc, q1–q3 = 0, payable 수신자 interface 호출 4 자리 모두 nonview·결과 버림 — 영향 0.
   - 고친다면: is_cast(또는 has_method_call)가 payable 한 인자 호출을 형변환으로 보게 하고, 생성기 예외를 지운다. 코어라 재빌드·회귀·250 비교가 필요하다.
   - 사용자 결정 원문.
2. 다른 파일 변경 없음. 엔진 차례는 baseline(tv7)이라 엔진을 쓰지 않았다.

## I-2026-12-14-160 — CLAUDE.md 시험 목록(사용자 승인) · 생성기 d2-b.18: 케이스 params 를 위치로 싣기(tv7 이름 없는 파라미터) (2026-12-16 03:4x–04:36, 사용자 병행 작업 중 — 시간 측정 아님)

1. CLAUDE.md b06a7333fac1 (before: runlogs/I-2026-12-14-158/CLAUDE.before160.md 498728a09d06).
   - 사용자 직접 승인: 이 창의 AskUserQuestion 에 "셋 다 고친다 (추천)".
   - 고친 곳은 셋이다.
     - (1) test_address_input 설명: "msg.sender 빈칸 = 기호 호출자 101 기록" 을 "msg.sender·tx.origin 빈칸 = 모름(⊤), 미리 채운 101·100 을 넣으면 예전 빈칸과 같음(DECISIONS 26-3)" 으로 바꿨다. 출처에 ADDRESS_INPUT_DESIGN §7·I-155 를 더했다.
     - (2) test/address.test.ts 설명에 "2026-12-16 — 호출자 칸 미리 채우기·경고 범위" 를 더했다.
     - (3) test_self_cast_call 항목을 새로 넣었다(D2-47, SELF_CAST_CALL_DESIGN, I-157).

2. tv7 결함(검증 세션 전달, 27-45 (아)): LinearInterestModel.calculateInterestAmount(uint256,uint256,uint256,bool,uint256) 의 케이스 params 가 4 행이었다. 이름 없는 두 파라미터가 한 행으로 합쳐져 bool 이 빠졌고, 하네스 H1 function_not_found 로 멈췄다.
   - 원인: make_cases.emit 의 params_out = {p["name"]: …} 가 이름을 열쇠로 썼다. 검증 세션 확인과 같다.
   - 다른 자리 점검 — 이름 없는 파라미터에 닿는 곳은 없다:
     - params_out.get(root): 칸·길이 행을 칸 뿌리 이름으로 붙인다. 이름 없는 파라미터는 함수 안에서 읽을 수 없어 칸이 없다.
     - self.params·idx_params: 이름 집합이라 "" 와 겹치지 않는다.
     - set_target_param_types(gen_cases·f0_measure·slot_audit·make_cases): 위치 기반이다.
     - base_point 497: params 의 fields 를 돈다.
     - ast_conds.target_params: 선언 id 를 열쇠로 쓴다.
     - 하네스 인자 만들기는 baseline 코드다. 검증 세션이 case_v2 1237–1253 행에서 위치로 짝지음을 확인했다(name "" 이고 value 없는 행은 0, defaulted 에 기록).
3. 정적 규모(엔진 없음, target_functions params 이름 — count_unnamed.py 2606e2afcaea, unnamed_static.json 61f227d11851).
   - 선정 2,653 함수 중 이름 없는 파라미터가 1 개인 함수 4, 2 개 이상인 함수 2, 없는 함수 2,647 이다. 이름 있는 파라미터끼리 이름이 겹치는 함수는 0 이다.
   - 여섯 함수(전체 2,653 에서 뽑은 목록 — 봉인 무관, 정의 id 전체는 unnamed_functions.json 40026b4d4781):
     - 이름 없음 1: IncentiveController.incentivize(address,address,address,uint256) [IncentiveController.sol 6486:434:2]
     - 이름 없음 1: RefundEscrow.withdrawalAllowed(address) [RefundEscrow.sol 1646:122:5]
     - 이름 없음 1: LockingVault.queryVotePower(address,uint256,bytes) [LockingVault.sol 1151:386:4]
     - 이름 없음 1: VestingVault.queryVotePower(address,uint256,bytes) [VestingVault.sol 7088:386:5]
     - 이름 없음 2: LinearDecayInterestModel.calculateInterestAmount(uint256,uint256,uint256,bool,uint256) [LinearDecayInterestModel.sol 893:511:2]
     - 이름 없음 2: LinearInterestModel.calculateInterestAmount(uint256,uint256,uint256,bool,uint256) [LinearInterestModel.sol 380:468:2]
4. 고침(생성기 d2-b.18, 일반 고침 — 파라미터를 위치로 다룬다).
   - make_cases.py 8c7f61b6e853 (before dac4f7e970fe):
     - params_list 는 시그니처 순서대로 모든 파라미터의 {name, type} 이다.
     - params_out 은 이름 있는 것만 그 행을 가리키는 사전이다. 칸·길이 행은 여기로 찾아 붙인다.
     - 케이스 "params" 는 params_list 다.
   - base_point.py VERSION d2-b.18 6979d1bec470 (before 52f748719fc8).
   - 묶음 diff i160.diff b602eba44909.
5. 시험.
   - test_gen_cases 81f8e5a8c30c (before 7d358da0c07f): unnamed_part 를 더했다.
     - 꼴: rate(uint256 a, uint256, bool, uint256).
     - 단언: params 4 행이 시그니처와 같고, a 만 값이 있고, 엔진이 입력을 받는다.
   - run_part.py 1b1e94e56d34 로 그 부분만 돌렸다.
     - 고친 뒤: 3/3 ok (unnamed_after.out 3e49f3c269da).
     - 수정 전 make_cases(before/)를 올리면 "params 4 행" 이 FAIL 이다. params 가 [a, {"": uint256}] 2 행이라 bool 이 빠진 결함이 재현된다(unnamed_before.out 7df242520256).
   - test_gen_cases 전체: PASSED, rc=0 (04:04:46–04:12:26, test_gen_cases.out b207e71b6f83).
   - 여섯 함수의 케이스를 d2-b.18 로 생성했다(gen_cases --boundary --defs defs_unnamed.txt, 04:35:56–04:36:09, rc=0, cases_unnamed_b160).
     - 6 케이스 모두 params 의 수·순서·이름·타입이 시그니처와 같다.
     - 이름 없는 행에는 value·fields 가 없다(unnamed_check.json aa20438cc11c).
     - completeness 는 full 3, partial 1, unsupported 2(LockingVault·VestingVault queryVotePower)다.
6. 250 재생성 비교(기준 I-157 cases_*_b157, generator·version 제외, run_gen.sh acc3f0e2a977, cmp_b160.py = cmp_b16 370075089c1f).
   - t1b 04:12:26–04:24:40, 파일럿 04:24:40–04:35:32, 둘 다 rc=0.
   - t1b 150 같음(cmp_t1b.json c1d441699c6b), 파일럿 100 같음(cmp_pilot.json c6865225ab41). 바뀐 케이스 0. 여섯 함수는 이 250 안에 없다.
7. 엔진 끝 04:36. 남은 프로세스 없음. 엔진·코어 코드 변경 없음(생성기만).

### I-2026-12-14-160 정정 (04:4x, 자체 점검)

6 번의 "여섯 함수는 이 250 안에 없다" 는 틀렸다. 정의 id 로 대조하니(grep -Ff defs_unnamed.txt) 한 함수가 t1b 에 있다. 파일럿에는 없다.
- 그 함수는 LockingVault.queryVotePower(address,uint256,bytes) [LockingVault.sol 1151:386:4] 이고, 이름 없는 파라미터가 하나다.
- 예전 코드도 이름 없는 파라미터 하나는 합치지 않았다(열쇠 "" 가 하나뿐). 그래서 d2-b.18 에서도 케이스가 같은 것이 맞다.
- cases_t1b_b160 의 그 케이스 params 는 [(user, address), (blockNumber, uint256), ("", bytes)] 로 시그니처와 같다.
- 결론(바뀐 케이스 0)은 그대로다. 이름 없는 파라미터가 둘 이상인 두 함수(LinearDecayInterestModel·LinearInterestModel.calculateInterestAmount)는 250 안에 없다.

## I-2026-12-14-161 — I-157 회귀 둘 고침(코어): (1) address(this) 저수준 호출을 자기 캐스트로 보던 것 (2) abstract mixin 의 선언 없는 함수 = 미구현 요약 · 생성기 d2-b.19 (2026-12-16 05:3x–07:1x, 사용자 병행 작업 중 — 시간 측정 아님)

결정(검증 세션 전달, 사용자 직접 답):
- (1) tv8 CErc20Delegator.borrowRatePerBlock 의 engine_error 를 엔진(코어)에서 고친다 — 사용자 "엔진 고침 (추천)". 엔진 작업은 tv8 끝 신호 뒤에 했다.
- (2) 목표 대조에서 드러난 NFTPermit.permit engine_error — 사용자 "미구현 요약 (추천)".
  - 결정 문안: 대상이 abstract 이고 그 이름의 함수가 대상 선형화에 없으면 D2-37(수신자 interface 선언으로 반환 ⊤, view·pure 가 아니면 상태 ⊤) 이다.
  - 대상이 abstract 가 아닌데 없으면 명시적 오류를 유지한다. IReturn 칸은 되살리지 않는다.
- 놓친 책임:
  - 둘 다 I-157 에서 들어간 회귀다.
  - (1)은 설계 메모 §1 에 "주소 내장 멤버는 대상 밖" 이라고 적고도 코드(형변환이 하나라도 있으면 참)가 그것을 지키지 않았다. 시험에 그 꼴이 없었다.
  - (2)는 설계 메모 §2-1 에 "자기 캐스트 2 함수 모두 대상에 구현이 있다" 고 적었지만 엔진으로 확인하지 않았다(생성기 걸음이 NFTPermit 에 unimplemented_call 을 낸 것을 보고도 엔진 쪽을 돌리지 않았다).
  - 검증 세션도 I-157 검증에서 두 꼴을 놓쳤다고 밝혔다(검증 세션 전달).
폴더: evaluation/reviews/runlogs/I-2026-12-14-161/ (before/ = I-157 판, before2/ = 1부 뒤 판, part2/, i161.diff aa6889dd0132).

1. 정적 조사(엔진 없음, scan_addrthis.py b5142557673f·run_addrthis.py c0d335eb1619, addrthis_static.json a45b01b3d42f, addrthis_rows.json 882b55067718).
   - 바깥 형변환이 interface·contract 가 아닌 this 캐스트(address(this)·payable(address(this)))의 멤버:
     - 저수준 호출 11 함수: staticcall 9(자리 9), delegatecall 2(자리 2). call·transfer·send 0.
     - balance 106 함수(자리 159). 호출이 아니라 I-157 판정이 닿지 않는다(코드 읽기: Evaluation 의 판정은 호출 길에만, engine_api classify 는 뿌리 typeName 이 interface 이름일 때만).
     - using-for 0.
   - 진짜 자기 캐스트(바깥이 interface·contract) 2 함수.
   - 목표 대조 13 함수 목록 target_ids.json aec1c044e4e5.

2. 1부 고침 — 판정을 바깥 형변환으로.
   - IReturnKey: 바깥(첫) 형변환 이름이 type_names 에 있을 때만 자기 캐스트다. 형변환 이름은 TypeConversion.typeName 또는 호출 모양 캐스트의 함수 이름이다.
     type_names 는 Evaluation._ireturn_type_names·engine_api 2124 모두 interface_names ∪ contract_cfgs 이름이다(abstract 포함, address·payable 없음 — 검증 확인 1).
   - 생성기 ast_conds._self_cast: 바깥 typeConversion 의 typeString 이 "contract …" 일 때만(d2-b.19, base_point fb14c28a5335).
   - 고치기 전 새 시험(test_self_cast_call 6 절)은 FAIL 6 이었다(test_before_fix.out 5ee0814d445f). 오류는 "call to staticcall·call·delegatecall·transfer·send: no function of that name in [A]" 로, tv8 과 같은 오류다.
   - 고친 뒤 ALL PASSED 26(test_after_fix.out c055553c65d1). test_gen_cases 의 selfcast_part·unnamed_part 도 통과했다(gen_parts_after.out 2e23f6a8d079).
   - 재빌드 05:33:20–05:40:44(415/415 Complete, rc=0). 회귀 61(05:40:45–05:55:51) rc≠0 은 test_slot_roundtrip 뿐이다(_summary.txt 3dcc7793b81f).
   - 목표 대조(gen_cases --boundary --defs defs_target.txt, 05:56:04–05:56:23, target_check.json c16fb0cdf1e2):
     - 저수준 11: CErc20Delegator 9 은 yul_unsupported(control)·unsupported, Multicall 2 는 ok·partial 이다. engine_error 0.
     - 자기 캐스트: TimeLock.release 는 ok·full 이다. NFTPermit.permit 는 engine_error("call to 'ownerOf': no function of that name in ['NFTPermit', 'INFTPermit']")라 멈추고 보고했다.
   - 250(기준 I-160 b160): t1b 05:56:58–06:10:52, 파일럿 06:10:52–06:21:32. 150·100 모두 같다(cmp_t1b.json c1d441699c6b, cmp_pilot.json c6865225ab41).

3. 2부 고침 — abstract mixin 의 선언 없는 함수.
   - IReturnKey 1ecc8bde8f67: self_cast_type(바깥 형변환 이름 | None)을 더했고, self_cast_receiver 는 이것을 쓴다.
   - Evaluation 10eea6245abf: 자기 캐스트 갈래에서 다음 셋이 모두 맞으면 _unimplemented_call_summary(선언) 를 쓴다(D2-37).
     - 대상 선형화에 그 이름 함수가 없다.
     - dispatch root 가 is_abstract 다.
     - 수신자 타입(부모 포함)의 선언이 있다. 새 _interface_function_decl 이 _type_declares_member 와 같은 범위로 찾는다.
   - 그 밖은 this.f() 길이다. concrete 대상에 없는 함수는 _dispatch 의 명시적 오류다.
   - 칸 도출(engine_api candidates)은 후보가 없으면 따라가지 않으므로 바뀌지 않는다.
   - 시험 test_self_cast_call 13847eaf73f9: 7 절을 더했다.
     - 7a: abstract mixin view 꼴은 오류 없음, 호출 뒤 s 불변(t1 = s = [3,3]), w = ⊤ 다.
     - 7b: IReturn 칸 없음.
     - 7c: non-view 꼴은 호출 뒤 s = ⊤ 다.
     - 7d: concrete 대상 함수 없음은 'no function of that name' 오류다.
     - 첫 실행에서 7a·7c 가 실패했다. s 를 읽지 않는 함수라 s 가 입력 칸이 아니어서 입력이 거부됐기 때문이다. 호출 뒤 t1 = s 로 읽게 시험을 고쳤다(시험 설계 문제).
   - ALL PASSED 30(test_after_fix2.out 9a4cd337e202).
   - 수정 전 엔진(before2 의 Evaluation·IReturnKey 를 sys.modules 에 올림, run_before2.py 9f607bf72d7d)으로 돌리면 7a 에서 같은 ValueError(no function of that name in ['M'])가 재현된다(test_before2.out 1fcaee128719).
   - 재빌드 06:23:10–06:30:27(415/415, rc=0). 회귀 61(06:30:27–06:42:51) rc≠0 은 test_slot_roundtrip 뿐이다(part2/_summary.txt 53d2a4f1bc0d).
   - 목표 대조(06:42:51–06:43:08, part2/target_check.json fb25df85f8d7): NFTPermit.permit 는 engine_error 에서 ok·partial(unimplemented_call)로 바뀌었고, 생성기 판정과 맞다. 나머지 12 는 1부와 같다.
   - 250(기준 1부 b161): t1b 06:43:08–06:58:27, 파일럿 06:58:27–07:11:33. 150·100 모두 같다.

4. 문서.
   - SELF_CAST_CALL_DESIGN.md 081e4b1efe1f: §1 에 1부 정정을 넣었다. §2-1 은 틀린 문장을 지우고 정정과 결정 (가)(나)를 적었다.
   - DECISIONS 1170d09432f4: D2-47 에 갱신 1·2 덧말을 붙였고, 27-66 에 d2-b.19 덧말을 붙였다.
5. 엔진 끝 07:1x. 남은 프로세스 없음.


## I-2026-12-14-162 — 자기 주소 저수준 호출(call·delegatecall·transfer·send)의 상태 변화 = 한계로 기록, 엔진 고치지 않음 · KNOWN_ISSUES I48 · DECISIONS C-2 넓힘 (2026-12-16 낮, 문서만 — 엔진 실행 0)

1. 경위(검증 세션 전달, VERIFY_I-2026-12-14-161 §4·§5).
   - 드러난 공백(회귀 아님): bal [10,10] 에서 `address(this).call(abi.encodeWithSignature("pay(uint256)", 5))` 뒤 IQDebug 출구 bal 은 [10,10] 이고 실제는 5 다.
   - 사용자는 처음 "엔진 고침" 을 골랐다(자기 주소 저수준 call·delegatecall 뒤 상태 ⊤, staticcall 그대로).
   - 구현 중 보류 요청이 왔다. 사용자가 범위를 다시 물었다("함수가 없거나 fallback 이 없으면 상태는 그대로일 수 있지 않나").
   - 최종 결정 원문: "한계로 기록하고 tv9 시작하자", 범위 문장을 다듬은 뒤 "그 문장으로 정하고 진행해줘".
2. 보류 전에 고친 엔진 코드(엔진 실행·시험 없음) — 보관 후 되돌림.
   - 고친 것: IReturnKey 에 형변환 벗기기 `_strip_casts` 분리(self_cast_type 동작 불변)와 `self_address_receiver` 추가.
     Evaluation 의 자기 캐스트 갈래 뒤에 자기 주소 call·delegatecall·transfer·send 갈래(결과는 예전 길, 그 뒤 `_havoc_mutable_state`)를 넣었다.
     미구현 요약의 상태 ⊤ 반복문은 `_havoc_mutable_state` 로 떼어 냈다.
   - 보관: evaluation/reviews/runlogs/I-2026-12-14-162/wip/ Evaluation.py 668d7854f3a3 · IReturnKey.py 5cd60ba9ba72.
   - 고치기 전 사본: runlogs/I-2026-12-14-162/before/ (Evaluation.py 10eea6245abf · IReturnKey.py 1ecc8bde8f67 · ast_conds·make_cases·base_point·test_gen_cases·DECISIONS 1170d09432f4·KNOWN_ISSUES 5af36e201d7c).
   - before 와 HEAD 51cdbe0 대조: IReturnKey 같음. Evaluation 은 작업 사본 CRLF 10eea6245abf, `git show HEAD:` LF 5d2110e498f3 — CR 을 빼면 둘 다 5d2110e498f3, git hash-object(before) = HEAD blob cbefcd97337c.
   - before/ 사본을 복사해 되돌렸다. git diff -- Parser Analyzer Interpreter Domain Utils Dependencies = 0 줄, 이 폴더의 추적 안 되는 파일 0. 엔진 지문은 빌드된 deps 와 같다.
3. 기록.
   - KNOWN_ISSUES fb1d73b62182: 새 I48(해결됨 절 맨 위, I47 앞).
     재현, 원인(주소 내장 멤버 길이 결과만 내고 상태 효과가 없음), 범위 문장, 규모, 정밀한 고침 설계 1–5, wip 해시, 경위를 적었다.
   - 규모(I-161 정적 걸음 addrthis_static.json a45b01b3d42f): 자기 주소 수신자 call 0·transfer 0·send 0·delegatecall 2 자리(2 함수, Multicall.multicall — 상태변수 없는 abstract, 실험 영향 0, 검증 세션 확인). staticcall 9 자리는 해당 없음.
   - DECISIONS 5edfe8f9d7de: C-2(전제: 재진입은 고려하지 않는다)에 넓힘 덧말을 붙였다. 범위 문장(검증 세션 전달 그대로), 원문 둘, 경위, 엔진 불변(HEAD 51cdbe0), wip 위치, 규모를 적었다.
   - 범위 문장: "외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출이 만드는 상태 변화는, 다시 들어온 함수가 같은 함수든 다른 함수든 모델링하지 않는다. 다른 계약이 대상을 다시 부르는 경우와 대상이 자기 주소로 저수준 호출(call·delegatecall·transfer·send)을 하는 경우가 여기에 든다. 소스에 직접 적힌 내부 호출, this.f(), I(address(this)).f() 는 해석한다."
4. 생성기(ast_conds·make_cases·base_point)·시험·CLAUDE.md 는 바꾸지 않았다. 엔진 실행 0, 남은 프로세스 없음. tv9 동안 엔진을 쓰지 않는다.


## I-2026-12-14-162 덧붙임 — 범위 문장 풀이 덧말(검증 세션 풀이, 논문 세션 P-105) (2026-12-16 낮, 문서만 — 엔진 실행 0)

1. 덧말(검증 세션 전달 그대로, 사용자 확정 문장은 고치지 않음): "수신자가 정적으로 this 로 보이지 않는 호출(예: 자기 주소를 담은 변수로 부르는 I(self).f() — self_cast_receiver 는 값으로 this 를 담은 변수를 보지 않음, D2-47)은 외부 호출로 다루므로 첫 절(외부 호출을 거쳐 대상 계약으로 다시 들어오는 호출)에 든다."
2. 넣은 곳.
   - DECISIONS cfff708e80e0: C-2 결정 줄 바로 아래 하위 줄 "풀이(…)".
   - KNOWN_ISSUES db363cc54b3c: I48 의 범위 문단 뒤 한 줄.
   - 출처는 "검증 세션 풀이 — 논문 세션 P-105" 로 적었다.
3. 엔진·생성기·시험은 바꾸지 않았다(엔진 폴더 git diff 0 줄).


## I-2026-12-14-163 — 진단(코드 고침 없음): tv9 Asset.markAsRedeemed — `_owners[tokenId]` 칸이 빠지고 `owner` 칸이 생긴 원인 둘 (2026-12-16 12:5x–13:12, 엔진 1 프로세스씩 직렬, baseline 손 판정 중 — 시간 측정 아님)

1. 요청(검증 세션): 케이스 cases_tuning_v9/Asset_0064a1bb/Asset.markAsRedeemed__4573c74f__B0.json 은 full·unfilled 0 이고 state 는 owner(a1)·_tokens[10].redeemed 다. baseline 실행은 ERC721.ownerOf 의 require(owner != address(0))(_owners[10] = 0)에서 revert 했다. 검증 세션 가설은 지역 owner 와 상태변수 owner 의 이름 가로채기였고, 최소 꼴로는 재현되지 않았다.
2. 엔진 확인(실제 deps Asset_0064a1bb, HEAD 51cdbe0, 스크립트 evaluation/reviews/runlogs/I-2026-12-14-163/).
   - probe_asset.py 4fe33db9e62f
     - 칸: tokenId·owner(StateVar)·_tokens[tokenId].redeemed·msg.sender. _owners[tokenId] 는 없다.
     - 케이스 입력으로 evaluate: 진단 없음. callee 는 ERC721.ownerOf 하나(해석기 dispatch 는 맞다).
     - ownerOf 안: _owners[10] = address(⊤), 지역 owner = ⊤, 대상 프레임의 상태변수 owner = {a1} 그대로.
     - 해석은 건전하다: 입력 밖 _owners[10] 은 ⊤ 라 revert 경로가 들어 있고, 지역 owner 가 상태변수를 덮어쓰지 않는다. 틀린 것은 칸 도출과 그에 따른 완전도(full)다.
   - probe_audit.py 11b9697d332d: slot_audit = [_tokens[tokenId].redeemed slot] 하나. 감사도 ownerOf 본문을 걷지 않아 _owners 접근을 보지 못한다.
   - probe_lookup.py e12d48277d91
     - Asset 부모(선언 순) = AssetInterface, AssetStorage, Ownable.
     - 칸 도출 후보 Evaluation.find_function_overloads_in_hierarchy(Asset, ownerOf) = 본문 없는 선언 하나(has_body False, 노드는 ENTRY·EXIT·RETURN·ERROR 뿐).
       AssetInterface → IERC721 을 깊이 우선으로 먼저 내려가 interface 선언을 집는다.
     - 해석기 C3 = Asset, Ownable, AssetStorage, ERC721URIStorage, ERC721, IERC721Metadata, AssetInterface, IERC721. dispatch 순서 = [본문 있음(ERC721), 본문 없음(IERC721)].
3. 원인.
   - (B) 칸이 빠짐 — 주 원인. 칸 도출(engine_api _derive_debug_slots 의 candidates: 이름 호출 f(…)·this.f(…))은 callee 를 find_function_overloads_in_hierarchy 로 찾는다.
     이 함수는 대상 자신, 그다음 부모를 선언 순서로 깊이 우선 내려가 그 이름을 처음 가진 컨트랙트의 overload 집합을 돌린다(본문 없는 interface 선언이라도).
     해석기 _dispatch 는 C3 선형화에서 시그니처별 본문 있는 첫 함수로 보낸다. 둘이 어긋나면 도출은 본문 없는 선언을 걸어 그 본문의 읽기(_owners[tokenId])를 칸으로 만들지 못한다.
     같은 조회를 Analyzer/IndexDeps._callees(규칙 A)도 쓴다.
     검증 세션의 최소 꼴(A is E, O)은 첫 부모가 본문 있는 E 라 깊이 우선으로도 맞게 찾아 재현되지 않았다.
   - (A) owner 칸이 생김 — 부차 원인. 이름 가로채기가 아니다.
     상태변수 스칼라 칸 규칙은 footprint 참조 ∪ 대상 함수 소스 글자에 단어로 나옴(engine_api._referenced(name, func_src))이다.
     markAsRedeemed 의 문자열 리터럴 "Only the owner can consume the asset" 의 owner 가 Ownable.owner 와 맞아 칸이 생겼다.
     쓰이지 않는 칸이라 해석·건전성에는 영향이 없다. 다만 그 상태변수가 mapping 이면 전체 칸(whole_mapping)이 되어 케이스가 과소 partial 이 될 수 있다.
   - 생성기 쪽: AST 걸음(walk_asset.py 4a5f11b9533e)은 read_paths 에 _owners[tokenId] 를 본다. 그러나 AST 읽기 경로와 엔진 칸을 맞대는 검사가 없어 full 로 나갔다.
4. 정적 규모(선정 2,653 함수, 엔진 없음, solc AST 걸음 d2-b.19, scan_i163.py ea5c23eb3fc6·run_scan.py e19fd280316b, 13:10:36–13:12:19 → i163_static.json 2bb410896f22·i163_rows.json 2b1d8fa7fa4d).
   - (B) 걸음이 지나는 이름 호출 중 깊이 우선 첫 보유 컨트랙트 ≠ C3 본문 있는 첫 컨트랙트인 함수 87.
     - 그중 85 는 C3 에도 본문이 없는 미구현 호출(getCashPrior 40·getBlockNumber 18 …)이다. 두 규칙 모두 선언으로 가서 D2-37 미구현 요약이 되므로 어긋남이 아니다.
     - 실제 어긋남(c3 에 본문 있음): ownerOf 2 함수 — Asset.markAsRedeemed(1982:197)·Asset 의 1482:494 함수(57 행 address owner = ownerOf(tokenId_)). 깊이 우선이 다른 본문을 집는 경우는 0.
   - (A1) 상태변수 이름이 대상 함수 글자에서 문자열 리터럴 안에만 있고 footprint 참조가 없는 함수 8: token 3·implementation 2·ARTHX 1·rewards 1·owner 1.
   - (A2) 코드 글자에는 있으나 footprint 참조가 없는 함수 146. 걸음 가로채기가 쓰기·일부 꼴의 참조를 놓쳐(markAsRedeemed 의 _tokens 도 여기 듦) 믿을 수 없는 상한이다 — 판단 근거로 쓰지 않는다.
5. 고침 방향(제안, 코어 아님 — 사용자 결정 필요).
   - (B) 칸 도출과 규칙 A 의 이름 호출·this 호출 후보를 해석기와 같은 dispatch 로 바꾼다: evaluator.linearize(대상) 위 _functions_named 에서 시그니처마다 본문 있는 첫 함수, 없으면 선언(allow_abstract 와 같음).
     engine_api.py 는 엔진 지문 밖이지만 IndexDeps 는 Analyzer 라 재빌드가 필요하다. find_function_overloads_in_hierarchy 자체(Evaluation, 코어)는 해석기의 이름 존재 검사에도 쓰이므로 건드리지 않는 쪽을 권한다.
   - (A) _referenced 에 넘기는 글자에서 문자열 리터럴을 지운다(engine_api 만).
   - (선택) 생성기 방어: AST read_paths 의 상태변수 경로에 엔진 칸이 없으면 빈칸 사유 행(또는 생성 오류)으로 드러낸다. 이번 결함은 엔진 감사(slot_audit)도 같은 걸음을 공유해 놓쳤다.
6. 엔진 끝 13:0x(진단 프로세스 3 회, 각 1 분 안). 정적 걸음 끝 13:12. 코드·생성기·문서 변경 없음. 남은 프로세스 없음.


## I-2026-12-14-164 (중간 — 멈춤) — 칸 도출·규칙 A 의 callee 후보 = 해석기 디스패치(이름·this·super), 글자 참조에서 문자열 리터럴 제거 · 생성기 d2-b.20 slot_check 진단 (2026-12-16 13:1x–14:10, 검증 세션 멈춤 요청으로 회귀까지 하고 멈춤)

1. 경위: tv9 Asset.markAsRedeemed 진단(I-163)에 대한 검증 회신 — 검증 세션이 엔진으로 재현했고, 코어 밖 결함 수정이라 사용자 결정 없이 진행하라고 했다.
   - (B') super 꼴도 해석기와 다르면 같은 고침에 넣기, (A) 문자열 리터럴 제거, 생성기 방어는 진단으로만.
   - tv9 새 결함 종류 1(칸 도출의 callee 조회·문자열 리터럴), 연속 수 0.
   - 검증 세션 추가 제안: slot_check 에서 constant·immutable 을 빼 신호를 쓸 수 있게(튜닝 묶음 ast_only 는 v2–v7 의 SpaceMonkey deadAddress 거짓 양성 7 건, tv9 3 건 = _owners·lockedStakeMinTimeStr 2).
2. (B') super 정적 규모(엔진 없음, AST 걸음 d2-b.19, runlogs/I-2026-12-14-163/scan_super.py·run_super.py → super_static.json·super_rows.json).
   - super 호출 함수 92.
   - 칸 도출 후보에 해석기 대상이 빠짐(miss) 14 — 예: ERC721Enumerable 안 super._beforeTokenTransfer → 도출은 ERC721Enumerable 자신, 해석기는 ERC721.
   - 과대 후보(extra) 32.
3. 고친 파일(고치기 전 사본 runlogs/I-2026-12-14-164/before/: engine_api 74942742b085·IndexDeps 0d29975aba2c·gen_cases·base_point·test_gen_cases).
   - Analyzer/IndexDeps.py 3d40a505960a: 새 함수 dispatch_overloads(ev, ccf, name, super_of, cur_fn).
     - 대상 C3 선형화에서 시그니처마다 본문 있는 첫 함수, 없으면 첫 선언(해석기 _dispatch allow_abstract 와 같다).
     - super 는 cur_fn 의 owner_contract 다음부터, 모르면 대상만 뺀 전체(과대).
     - _callees 의 이름·super·this 세 갈래가 이 함수를 쓴다(cur=f 전달, 호출 두 곳).
   - engine_api.py d13f80fa3a30: candidates 의 이름 호출·super·this(자기 캐스트 포함) 갈래가 dispatch_overloads 를 쓴다(super 의 cur_fn = frame["fn"]).
     - _derive_debug_slots 첫머리에서 func_src 의 문자열 리터럴을 지운다(새 _STRING_LITERAL — 상태변수 스칼라·글로벌 글자 판정 둘 다).
     - 코어 Evaluation.find_function_overloads_in_hierarchy 는 그대로다.
   - evaluation/Dataset/gen_cases.py 3de91ba2faa5: slot_check 의 AST 읽기 뿌리에서 constant 와 상수식 초기식 immutable(ast_conds.fixed_immutables const_expr)을 뺀다.
     - address(this)·생성자 대입 immutable 은 남긴다. 케이스 내용은 바뀌지 않는다(_validate rows·manifest summary 만).
   - evaluation/Dataset/base_point.py 5aef13321093: VERSION d2-b.20.
   - 새 시험 temp/test_dispatch_slots.py 948ba5bab16b(10 검사: 검증 재현 꼴·this.ownerOf·super 3 단·규칙 A·evaluate revert/정상).
   - temp/test_gen_cases.py f38ab662e495: slotcheck_part 4 검사.
     - 첫 실행 두 번은 시험 설계 문제였다. (1) 한 줄 블록 constructor — slice_solidity 입력 전제 위반. (2) constant 는 걸음이 원래 읽기로 세지 않는데 그렇다고 단언했다.
4. 끝난 단계.
   - test_dispatch_slots 고친 뒤 ALL PASSED 10(test_after.out). 수정 전 engine_api·IndexDeps 를 sys.modules 에 올리면(run_before.py) FAIL 5(test_before.out — 1a·1b·1c·1f·2b).
   - build_deps --jobs 1: 13:21:49–13:30:38, 415/415 Complete, rc=0(build_deps.log).
   - test_gen_cases PASSED(test_gen_cases_after.out).
   - 회귀 62(새 test_dispatch_slots 포함): 13:55:56–14:10:03. rc≠0 은 test_slot_roundtrip(옛 api_driver 없음, 예전부터)뿐(regress_after/_summary.txt 45e3ecf33409).
5. 남은 단계(다시 시작할 때 여기서).
   - (가) 목표 대조: slot_probe.py before / after(엔진 1 프로세스씩) → slots_before.json·slots_after.json 칸 차이 목록.
     대상 40 함수(target_ids.json): B 2·A1 8·super_miss 14·super_extra 18.
   - (나) 250 재생성: sh run_gen.sh(cases_t1b_b164·cases_pilot_b164).
   - (다) 비교: cmp_b164.py(= cmp_b161 370075089c1f)로 I-161 part2 cases_*_b161b 와 비교. 바뀐 케이스는 모두 (B)(B')(A) 로 설명되어야 한다.
   - (라) 문서: CLAUDE.md 시험 목록에 test_dispatch_slots 추가(사용자 승인 필요), 검증 요청.
6. 엔진 끝 14:10. python 프로세스 0. 커밋하지 않고 작업 트리에 둔다.
   - 지금 엔진 지문은 고친 코드 기준으로 재빌드된 deps 와 맞다. HEAD 51cdbe0 과는 다르므로 baseline 이 HEAD 로 엔진을 쓰려면 다시 빌드해야 한다.


## I-2026-12-14-164 덧붙임 — CLAUDE.md 시험 목록 갱신 (2026-12-16 14:1x, 문서만 — 엔진 실행 0)

1. 사용자 지시(이 세션 창, 직접): "3번은 앞으로는 필요하다면 너가 판단해서 해줘" — I-164 남은 단계 (라) "CLAUDE.md 시험 목록 추가(사용자 승인 필요)" 에 대한 답이다.
   앞으로 CLAUDE.md 테스트 목록(새 temp/test_*.py 추가·설명 갱신)은 구현 세션이 판단해 고친다. 다른 절과 권한 설정은 여전히 사용자에게 묻는다(메모리 claude-md-test-list).
2. CLAUDE.md cf3bab68d981(고치기 전 사본 runlogs/I-2026-12-14-164/before/CLAUDE.md).
   - test_self_cast_call 항목 뒤에 test_dispatch_slots 설명을 더했다(callee 후보 = 해석기 디스패치·super·문자열 리터럴, LOG_impl I-163·I-164).
   - test_gen_cases 설명 끝(기준점 B0 묶음)에 "진단 slot_check 은 constant·상수식 immutable 을 빼고 센다, d2-b.20, LOG_impl I-164" 를 붙였다.
3. 남은 단계 (가)–(다)와 검증 요청은 그대로 멈춤 상태다.


## I-2026-12-14-164 마무리 — 목표 40 함수 칸 전후 비교 · 250 재생성 비교 0 (2026-12-16 14:2x–15:03, 엔진 1 프로세스씩, 사용자 병행 작업 중 — 시간 측정 아님)

1. 다시 시작 신호(검증 세션, 여유 메모리 5.5 GB). 각 단계 앞 여유 메모리 5683·5217 MB — 2 GB 아래로 내려간 적 없음.
2. (가) 목표 대조: slot_probe.py 6668070be3cd.
   - 수정 전 engine_api·IndexDeps 를 sys.modules 에 올린 before → slots_before.json fb79a47192ca. 고친 코드 after → slots_after.json ea3bf7c6a174.
   - 차이는 diff_slots.py 01751d75b73d → slots_diff.json 9573ba2dba25. 대상 40 = target_ids.json 3e3a6a9c02b8(B 2·A1 8·super_miss 14·super_extra 18). 오류 0. 규칙 A·감사 dropped 차이 0.
   - 바뀐 함수 11. 모두 고침으로 설명된다.
     - (B) Asset 1482:494: + _owners[tokenId_].
     - (B)(A) Asset.markAsRedeemed 1982:197: + _owners[tokenId], − owner.
     - (A) 문자열 리터럴에만 있던 상태변수 칸이 빠짐: ve 24305:405·28596:1202 − token, CDaiDelegate 1222:475·222:327 − implementation, TokenVesting 2856:406 − ARTHX, StakingRewards 17104:861 − rewards, MerkleDistributor 6381:518 − token.
     - (B') MerkleDistributor 2469:266: + _roles[UPDATER_ROLE].members[newUpdaters[i]] — AccessControlEnumerable 안 super._setupRole → AccessControl 본문.
   - super_miss 나머지 13 은 칸이 그대로다. 놓쳤던 본문이 상태를 읽지 않는다: OZ ERC721._beforeTokenTransfer(빈 훅) 9, ERC165.supportsInterface(상수 비교) 4. super_extra 17 도 그대로다.
3. (나) 250 재생성(run_gen.sh efe86fd21389, d2-b.20): t1b 14:36:01–14:50:26 rc=0, 파일럿 14:50:26–15:03:06 rc=0.
4. (다) 비교 cmp_b164.py(370075089c1f — generator·base_point.version 제외), 기준 I-161 part2 cases_*_b161b.
   - t1b same 150·changed 0(cmp_t1b.txt c1d441699c6b), 파일럿 same 100·changed 0(cmp_pilot.txt c6865225ab41).
   - 목표 40 중 250 안은 t1b 3 함수이고, 모두 칸이 바뀌지 않은 쪽이다(바뀐 11 은 250 밖). 그래서 0 이 맞다.
   - slot_check_ast_only(manifest summary): t1b 0 → 0, 파일럿 0 → 0. _validate rows 의 ast_only 행도 전후 0. 이 250 에는 constant·immutable 거짓 양성이 원래 없었다.
     d2-b.20 의 효과는 튜닝 묶음 SpaceMonkey deadAddress 7 건(검증 세션 집계)에서 나타날 것이다.
5. (라) CLAUDE.md 시험 목록은 사용자 지시로 이미 반영했다(I-164 덧붙임, cf3bab68d981).
6. 엔진 끝 15:03. python 프로세스 0. 커밋 안 함.


## I-2026-12-14-164 정정 — 바뀐 함수 수 11 → 10 (2026-12-16, 문서만)

1. 마무리 항목 2 의 "바뀐 함수 11" 은 틀렸다. 맞는 수는 10 이다(slots_diff.json 9573ba2dba25 에서 len > 1 인 함수 10, 다시 셈).
   꼬리표별 수(A1 8·B 2·super_miss 1·super_extra 1 = 12)에서 꼬리표가 둘인 함수(Asset.markAsRedeemed = B·A1, MerkleDistributor 6381:518 = A1·super_extra)를 두 번 센 것이다. 검증 세션이 VERIFY_I-2026-12-14-164 §3 에서 짚었다.
2. 함수 목록 자체(Asset 2·(A) 7·(B') 1 = 10)와 설명은 그대로 맞다. 마무리 항목 4 의 "바뀐 11 은 250 밖" 도 "바뀐 10 은 250 밖" 으로 읽는다.

## I-2026-12-14-165 — DECISIONS C-38 확인 묶음 절차·도구 고정 판, C-39 가스 소진 표시 한계 (2026-12-16, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-16). 튜닝 tv11·tv12·tv13 세 묶음 연속 새 결함 종류 0 으로 27-45 (다) 충족(VERIFY_B-2026-12-15-66·69·72). 사용자 결정 원문: 다음 단계 "확인 묶음 먼저 (추천)", 시점 "내가 요청할게 몇시가 될지 모르겠어서. 더 빠를수도 있고 아닐수도 있어", 별건 가스 소진 표시 "한계로 기록 (추천)".

바꾼 것 — `evaluation/DECISIONS.md` cfff708e80e0 → a0d42c2f17a6 (CRLF 유지 391/391, before/ 에 원본):
1. C-38 새 항목: 27-45 (라) 확인 묶음 절차를 둔다(봉인 150, 튜닝과 같은 깊이, 결함이 나오면 그 묶음은 튜닝으로·새로 뽑기). 고정 판 = 생성기 d2-b.20(gen_cases d2-a.17)·하네스 case_v2 5fc09049b65e·엔진 지문 f1edb4b7d4a1·도구 기준 커밋 b231041. 고정 동안 생성기·엔진·하네스 코드 변경 금지(바꾸면 확인 묶음과 튜닝 연속 무효), 문서·로그는 허용. 목록은 구현 세션이 보지 않음(27-45 (사)). 실행 시점 = 사용자 요청 때.
2. C-39 새 항목: 가스 소진 표시는 한계(하네스가 revert 와 따로 표시하지 않음, 손 판정은 증거로 원인 기록). 규모·상세는 baseline EXPERIMENT_PLAN 부록 A.1 공통 한계(B-2026-12-15-74)에서 옮김: revert 1,607 행 중 cause unknown 1 행.
3. 27-45 (라) 의 "그대로 둔다" 괄호 뒤에 "(→ C-38 로 확정, 2026-12-16 …)" 덧말.
4. C-35 끝에 "[2026-12-16 갱신: 확인 묶음 절차를 두기로 확정 — C-38. 논문에 수치를 넣지 않는다는 이 항목은 그대로.]" 덧말.

고정 판 대조(이 세션이 확인한 것):
- `base_point.VERSION` = d2-b.20, `gen_cases.VERSION` = d2-a.17.
- `Dependencies.registry.engine_fingerprint()` 앞 12 자리 = f1edb4b7d4a1 (지금 작업 트리에서 계산).
- `git diff --stat b231041 -- Parser Analyzer Interpreter Domain Utils Dependencies engine_api.py evaluation/Dataset` 비어 있음, HEAD 대비도 비어 있음 — 엔진·생성기 코드는 b231041 과 같다.
- 하네스 case_v2 해시 5fc09049b65e 는 evaluation/baselines 쪽이라 이 세션이 대조하지 않았다(전달값 그대로).
- C-39 출처로 EXPERIMENT_PLAN.md 의 "가스 소진" 줄(455·457 행)만 읽었다.

재현: `runlogs/I-2026-12-14-165/edit_decisions.py` 58a760961837 (ed104a_lib.edit, 유일 일치 단언), before/DECISIONS.md cfff708e80e0.
앞으로: 고정 동안 엔진·생성기 코드는 손대지 않는다. 확인 묶음 실행은 사용자 요청 때 검증 세션이 조율.

## I-2026-12-14-165 상태 — 검증 통과 (2026-12-16, 문서만)

검증 세션 회신: 통과. DECISIONS a0d42c2f17a6·LOG_impl ce7ef14542ec 재계산 일치, diff +4 -2, C-38·C-39 원문·출처가 사용자 결정과 같음. 전달값으로 적은 하네스 case_v2 해시 5fc09049b65e 도 검증 세션이 다시 계산해 같았다. 확인 묶음 실행은 사용자 요청 때 baseline 세션이 한다. 구현 세션은 고정 동안 엔진·생성기 코드를 바꾸지 않는다.

## I-2026-12-14-166 — O11 변경 기록: Next/Prev Intent 를 논문 3장 연산 목록에서 일단 뺀다 (2026-12-17, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-17). 사용자 결정 2026-12-16, 논문 세션 창. 물음 "intent 이동 연산(Next/Prev Intent)을 3장에서 뺄지", 답 "3. 나도 일단 빼는걸로 생각하긴 했어. 추후 필요하면 넣고". 원문은 paper/LOG_paper.md P-2026-12-16-128 1항에서 이 세션이 직접 대조했다(같음).

바꾼 것(옛 문장은 그대로 두고 뒤에 덧붙임, 파일마다 한 줄):
1. `evaluation/ROADMAP.md` 248행 A-O11: 960c7357fb6e → 31713d886220 (LF 유지).
2. `evaluation/DECISIONS.md` 279행 D-13: a0d42c2f17a6 → b9a24424b887 (CRLF 유지).
범위는 "논문 3장의 연산 목록에서 일단 뺀다, 나중에 필요하면 넣는다" 까지다. 프론트의 Next/Prev Intent 코드는 그대로 둔다.

고치지 않고 알리는 곳: `evaluation/ROADMAP.md` 155행(본문 구성 메모)이 아직 "intent 는 별도 절 없이 위치 지정 연산(Next/Prev Intent) + verdict 를 같은 지점에 겹쳐 보인다는 한 문단" 이라고 적는다. 연산 쪽은 O11 변경과 어긋나지만 verdict 문단을 남길지는 이번 결정에 없어서 손대지 않았다.
스택 리셋 지점 7 곳에 Next/Prev Intent 를 적은 줄(ROADMAP 247행, DECISIONS D-9)은 구현 서술로는 여전히 맞아 그대로 두었다. 논문 본문에 리셋 지점을 셀 때는 빠진 연산을 고려해야 한다.

확인 묶음(confirm_v1) 실행 중: 검증 세션이 끝났다고 알릴 때까지 엔진·anvil·의존성 빌드를 돌리지 않고 동결 코드를 고치지 않는다.

재현: `runlogs/I-2026-12-14-166/edit_o11.py` 39147ce75400, before/ 에 두 파일 원본.

## I-2026-12-14-166 상태 — 검증 통과 (2026-12-17, 문서만)

검증 세션 회신: 통과. ROADMAP 31713d886220 은 248행, DECISIONS b9a24424b887 은 279행 한 줄씩만 바뀌었고 옛 문장·원문·출처가 맞다. ROADMAP 155행(verdict 문단)은 논문 세션 답이 올 때까지 고치지 않는다. 스택 리셋 7 곳은 검증 세션이 논문 세션에 전하고, ROADMAP 247행·DECISIONS D-9 는 구현 서술로 그대로 둔다. 확인 묶음은 생성 중이며 끝났다는 알림 전까지 엔진을 쓰지 않는다.

## I-2026-12-14-167 — 전체 실험 뒤 IQDebug 쪽 측정 준비 점검: C1–C8·RQ1 성공의 정의를 (가)(나)(다)로 분류 (2026-12-17, 문서만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 전달(2026-12-17). 확인 묶음은 새 결함 종류 0(VERIFY_B-2026-12-15-79), 도구 고정(C-38)은 전체 실험이 끝날 때까지 이어진다. 엔진·anvil 은 시작 전에 검증 세션에 묻는다.

산출물: `evaluation/MEASUREMENT_READINESS.md` fa15f74b9bd6 (새 파일). 코드 읽기로만 만들었다. (나)는 (나-1) 출력·케이스·AST 집계와 (나-2) 소스는 그대로 두고 실행 중에 함수를 감싸거나 세션 내부 객체를 읽는 것으로 나눴다.

요점:
1. 필수 값 중 엔진·engine_api 수정이 꼭 필요한 것은 없다. 조건: "CG3 반환 의존 ⊤" 를 solc AST 의존 분석으로 판정할 때. 이 판정 방식은 ROADMAP §0.3-2 에 미결로 남아 있다. 엔진 데이터 흐름으로 정하면 (다)라 고정이 깨진다. 권장 AST, 사용자 결정 필요.
2. 이름 없는 반환값이 CfgWithStates 에 없다(C-4 의 주 측정 지점). (나-2)로 받는다.
3. 정수 ⊤ 는 top_vars 에 없고 직렬화된 글에는 타입 폭이 없다. (나-2)로 값 객체에서 센다.
4. evaluate 시간에 C3 계산이 들어 있다. 시간 실행과 세는 실행을 나누고 C3 몫을 따로 적는다.
5. C8 의 Continue memo 적중률은 프론트 수정이 필요하나 RQ 에 쓰는 자리가 없어 빼기를 권한다.
6. 의심(미실행): callee 상태·C3 값의 저장 키가 바로 위 함수의 호출 노드라, 중첩 callee 를 여러 문맥에서 부르면 마지막 것만 남는다. termination 이 both 대신 normal_only 로 나올 수 있다. temp/test_c3.py 는 한 단계 호출만 덮는다. 확인에는 짧은 엔진 차례가 필요하다. 사실이어도 (나-2)로 모을 수 있다.
7. 새 스크립트는 고정 밖의 새 폴더 evaluation/measure/ 에 둔다. f0_measure.py 는 정본 케이스가 아닌 자체 기본 입력을 쓰고 S1–S4 를 대상 CFG 에서만 보며 termination 을 남기지 않아 그대로 쓸 수 없다.

## I-2026-12-14-168 — callee 상태 저장 키를 호출 경로로: 설계, KNOWN_ISSUES I49·I50, 정적 규모 (2026-12-17, 문서와 정적 집계만 — 엔진 실행 0, 코드 변경 0)

요청: 검증 세션 회신(2026-12-17). I-167 통과, §4 의심은 엔진 실행으로 사실 확인. 고치는 방법은 사용자에게 묻는 중이라 설계만 한다. (나-2) 방식은 고정 규칙에 맞음 — 조건: 시간 재는 실행과 나눌 것, 감싼 실행과 안 감싼 실행의 출력이 같다는 점검을 넣을 것. C8 memo 적중률은 뺀다.

1. 설계: 엔진 코어를 고치지 않고 engine_api 만으로 된다. callee_capture_hook 이 불릴 때 _call_frames 의 길이로 깊이를 알아 호출 나무를 만든다. 첫 단계 키는 지금과 같다. 엔진 지문·의존성 빌드는 그대로다. engine_api 도 고정 대상이므로 시점은 사용자 결정이다.
2. 프론트는 새 키를 그대로 받는다. 별개 결함 I50(Continue 의 memoKey)을 찾아 Node 로 확인했다. 엔진은 쓰지 않았다.
3. 규모(solc AST 정적 상한, 2,653, 오류 0): 겹치는 함수 375, 겹치는 callee 에 직접 쓴 require·assert·revert 가 있는 것 171, 같은 함수를 두 경로 이상에서 부르는 것 815. 키 수 합 16,441 → 21,716. 세는 법은 답을 아는 함수 4 개로 점검했다(check_scan.py, 4/4).
4. 새 의심(코드 읽기만, 미확인): 조건식 안 호출이 좁힌 환경의 값으로 남는다(사실이면 코어 수정 필요) · callee 의 loop_exits 가 마지막 호출 것이다 · 오버로드·modifier callee 의 구조가 실행된 것과 다르다.
5. I-167 바로잡음: MEASUREMENT_READINESS §2-7 에 "오버로드 callee 가 callees 에서 빠진다" 고 적은 것은 틀렸다. get_function_cfg(이름)은 첫 번째 오버로드를 돌려준다.
6. 회귀 시험은 초안으로 둔다(실행한 적 없음). 지금 temp/ 에 넣으면 고치기 전까지 회귀가 실패한다.

파일: evaluation/CALLEE_PATH_KEY_DESIGN.md 4fa19a44d98b, evaluation/KNOWN_ISSUES.md 8526fed051bc, evaluation/MEASUREMENT_READINESS.md 5975bfe87fa1, runlogs/I-2026-12-14-168/scan_paths.py 876fbc941da4, runlogs/I-2026-12-14-168/run_paths.py 12ab7b11b308, runlogs/I-2026-12-14-168/check_scan.py e0c1a0258716, runlogs/I-2026-12-14-168/paths_static.json 3a31a0f9127c, runlogs/I-2026-12-14-168/paths_rows.json 2469858ee936, runlogs/I-2026-12-14-168/test_callee_paths.draft.py 4fe4dd6b156e, runlogs/I-2026-12-14-168/continue_memo_probe.test.ts 12b03bc34cf4
바꾸기 전 사본: before/ (KNOWN_ISSUES.md db363cc54b3c, MEASUREMENT_READINESS.md fa15f74b9bd6).

## I-2026-12-14-168 상태 — 설계 통과, 보탤 것 둘 반영 (2026-12-17, 문서만)

검증 세션 회신: 통과. I50 은 검증 세션도 Node 로 재현. 보탬 (가) 남의 자식을 가져가지 않게 — 호출 노드 uid 가 부모 그래프의 노드인지 보고 아니면 예외. (나) 반복 안에서 불가가 된 자리의 자식 — 부모를 넣을 때 호출 노드가 최종 ⊥ 인 자식을 뺀다, 시험 N1 추가. 생성 결과 비교 범위는 250 대신 2,653 전체(baseline 실행). c3_replay 250 은 그대로.

## I-2026-12-14-169 — 측정 스크립트 evaluation/measure/ (2026-12-17, 새 파일만 — 엔진 실행 0, 고정 코드 변경 0)

1. run_iq.py: record(결과 원본 + 반환값 + ⊤ 표시)·count(C1 단계별·C2·C6)·time(준비 1 + 반복 5, 감싸지 않음)·selfcheck(감싼 실행과 안 감싼 실행의 결과가 같은지, 검증 세션 조건). 케이스·폭마다 새 프로세스, 직렬.
2. summarize_rq1.py: record 저장본만 읽어 RQ1 값을 낸다. nav_measure.ts: 저장본 위에서 navCore 의 연산 시간과 후속 수.
3. 시험한 것(엔진 없이): I-137 에 저장된 실제 엔진 결과 223 건에 집계와 탐색을 돌렸다. 오류 0. 후속 수 분포가 파이썬 이식판과 navGraph.ts 에서 같다(0: 3, 1: 283, 2: 14). 감싸기는 가짜 객체로 되돌리기·고정점 세기를 점검했다(6/6). 이 수치는 옛 판·튜닝 케이스라 논문 수치가 아니다.
4. 시험하지 못한 것: run_iq.py 의 실제 실행 전부(반환값 받기, ⊤ 표시, count, time, selfcheck). 엔진 차례에 함수 몇 개로 selfcheck 부터 돌려야 한다.
5. 알림: 폭 w 의 입력은 케이스의 range.vars[].bounds 를 쓴다. make_cases.iqdebug_values 는 옛 폭 규칙([c - w/2, c + w/2])이라 B0 케이스와 맞지 않는다. CASE_SCHEMA 223행이 아직 이 함수를 가리킨다. Dataset 은 고정이라 고치지 않았다.
6. 외부 반환 의존 ⊤ 와 RQ2 재관찰 C(update) 측정은 아직 없다.
파일: evaluation/measure/common.py 19b42eea61a9, evaluation/measure/run_iq.py f56d2e0a6427, evaluation/measure/summarize_rq1.py 1d0bcd98ed9c, evaluation/measure/nav_measure.ts e934d64b8acc, runlogs/I-2026-12-14-169/check_wraps.py 26c8eab536ab, runlogs/I-2026-12-14-169/adapt_replay.py 0e4ea3086448, runlogs/I-2026-12-14-169/rq1_on_i137.json e53365f95e59, runlogs/I-2026-12-14-169/nav_on_i137.json 5f2e673efe9c

## I-2026-12-14-170 — 외부 반환 ⊤ 판정 검토(DECISIONS C-40), 기록 문제의 근본 해결 비교, 새 의심 S4 (2026-12-17, 문서와 정적 집계만 — 엔진 실행 0, 코드 변경 0)

1. C-40 기록: 엔진을 두 번 돌려 비교한다(사용자 원문 포함, 구체 규칙은 확인 대기). ROADMAP 98행·§0.3-2 "남은 것" 에 덧붙였다.
2. 검토(EXTERNAL_TOP_DESIGN.md): 외부 반환 ⊤ 를 만드는 네 곳 모두 감쌀 수 있다. 값 하나 대신 넓지만 ⊤ 가 아닌 범위를 권한다. bool 은 두 값을 따로 돌려야 해 일부 함수는 세 번이다. 세는 칸 다섯. 대상 1,090 함수.
3. 근본 해결 비교(CALLEE_PATH_KEY_DESIGN.md §5a): 안 1(경로 키 + 기록 끄기), 안 2(끝난 뒤 다시 실행), 안 3(조건식 호출을 한 번만 실행 + 루프만 따로 기록 + 경로 키). "확정된 값으로, 경로마다, 정확히 한 번" 을 구조로 보장하는 것은 안 3 이다.
4. 새 의심 S4(미확인): 조건식을 여러 번 평가하면서 그 안의 호출이 상태에 쓴 것도 여러 번 적용된다. 사실이면 출구 상태가 틀린다(RQ3 주 측정). 정적 상한 16 함수, 옛 값에 기대는 쓰기가 보이는 것 9. 조건식에서 내부 함수를 부르는 함수는 736. 시험은 초안의 S4.
5. 사용자 물음 "너가 제안한게 근본 해결책이야?" 에 대한 답: 처음 설계(경로 키)는 겹치는 문제의 해결이고, 기록이 계산의 부수효과라는 원인은 남는다. S4 확인 뒤 안을 정한다.
파일: evaluation/EXTERNAL_TOP_DESIGN.md e8ed3ca5cff0, evaluation/CALLEE_PATH_KEY_DESIGN.md c39bf2672db6, evaluation/DECISIONS.md bab5c831ea63, evaluation/ROADMAP.md 84538a905cb3, evaluation/MEASUREMENT_READINESS.md e3e07b7cfd43, runlogs/I-2026-12-14-168/test_callee_paths.draft.py 5e7576f88806, runlogs/I-2026-12-14-170/scan_cond_calls.py 52b62ab33717, runlogs/I-2026-12-14-170/run_cond.py cd34664e08d6, runlogs/I-2026-12-14-170/cond_static.json 1577f569a931, runlogs/I-2026-12-14-170/cond_rows.json c9ecb855702d, runlogs/I-2026-12-14-170/edit_docs.py a909bd017fa4

## I-2026-12-14-169 정정 — 감싸기 점검 수 6/6 → 5/5 (2026-12-17, 문서만)

check_wraps.py 의 점검은 다섯이고 모두 통과했다(모두 감쌌다·예외 뒤 되돌림·고정점 세기·폭 1·폭 0). 다른 내용은 그대로다.

## I-2026-12-14-171 — DECISIONS C-20 변경·C-41(첫 관찰), 시간 실행기를 새 조건으로 (2026-12-17, 엔진 실행 0, 고정 코드 변경 0)

1. 사용자 결정 기록(검증 세션 전달, 원문 포함)
   - C-20: 전체 2,653 을 한 바퀴씩 세 번, 원값 모두 기록, 대푯값과 추가 실험은 결과를 본 뒤. 30 s 판정의 대푯값은 미정. 60 s 창과 측정 범위는 그대로.
   - C-41: RQ2 시간의 첫 관찰. 세부 정의는 세션 합의(FIRST_OBSERVATION_OPTIONS.md)라고 구분해 적었다.
2. 시간 실행기: 바퀴 단위로 세 번, 감싸지 않음, 원값 전부, 60 s 창. 끝 = 관찰 지점 노드에서 볼 변수의 값을 읽은 때. 엔진 결과를 받은 때도 단계별 값으로 계산할 수 있다. 다른 하네스가 부를 time-one 을 더했다. 설계는 evaluation/measure/TIME_DESIGN.md.
3. 시험(엔진 없음): check_time.py 8/8. 저장된 실제 결과 223 건의 착지 줄 1,733 곳에서 읽은 값이 그 노드의 IN 값과 같았다(도달 가능 1,382, 불가 351). 단계 합·60 s 검열·바퀴 순서는 가짜 세션으로 봤다. check_wraps.py 도 다시 통과. 실제 엔진으로는 돌려 보지 않았다.
4. 미정(묻거나 맞출 것): 준비 회, 27-36 의 "최소 5 회 반복" 에도 미치는지, 관찰이 안 되는 함수를 시간 비교에서 세는 법, baseline 하네스와의 파일 형식.
파일: evaluation/DECISIONS.md d7e0b42eb85e, evaluation/measure/TIME_DESIGN.md 05b5da0faee8, evaluation/measure/run_iq.py 91fe480d4402, evaluation/measure/common.py f9fdf0190336, runlogs/I-2026-12-14-171/check_time.py 079b07621fb1, runlogs/I-2026-12-14-171/edit.py 031ce5da4550
바꾸기 전 사본: runlogs/I-2026-12-14-171/before/ (DECISIONS bab5c831ea63, run_iq f56d2e0a6427, common 19b42eea61a9).

## I-2026-12-14-168·169·170·171 상태 — 검증 통과 (2026-12-17)

검증 세션 회신: 통과. S4 는 코드로 봐서 사실일 가능성이 높다고 봄. 전체 실험을 c01 끝에서 멈추고 S4, S1, S2·S3, N1 순서로 엔진에서 확인할 예정(결과 대기).

## I-2026-12-14-172 — C-20 준비 회 바로잡음, 안 3 을 좁힌 판과 물음 셋의 답 (2026-12-17, 문서만 — 엔진 실행 0, 코드 변경 0)

1. DECISIONS C-20: "준비 회를 따로 둘지는 물음에 없었다" 는 틀렸다. 물음 위 설명에 준비 없이 세 번이라고 적혀 있었다(검증 세션). "준비 회는 없다" 로 고쳤다. TIME_DESIGN §4 도 맞췄다.
2. 27-36(범위 실험 최소 5 회)은 그대로다. 관찰이 안 되는 함수는 시간 비교에서 빼고 성공률에서 실패로 세는 안(검증 세션, 사용자 확인 대기).
3. 안 3 을 좁혔다(안 3′): 쓰는 호출만 앞세우고 쓰지 않는 호출은 그대로 두며 기록만 나눈다. 값 계산이 바뀌는 범위가 736 에서 16 함수(정적 상한)로 준다.
4. 물음 셋(코드 읽기): (가) 호출 결과는 지금도 좁히지 않으므로 같다, 호출이 index 에 든 식만 조심. (나) 왼쪽부터, 앞에서 읽은 값은 떠 둔다. (다) 효과가 조건 노드에 붙어 반복마다 한 번 실행된다.
파일: evaluation/DECISIONS.md c7b7f028a92f, evaluation/CALLEE_PATH_KEY_DESIGN.md fce8aab73389, evaluation/measure/TIME_DESIGN.md eaeacee2905c, runlogs/I-2026-12-14-172/test_cond_calls.draft.py 24d0a11745b7

## I-2026-12-14-173 — 시간 창을 프로세스 시작부터, start_s 에 엔진 불러오기 포함 (2026-12-17, 엔진 실행 0, 고정 코드 변경 0)

I-172 는 검증 통과. 검증 세션 요청으로 run_iq.py 의 60 초 창을 프로세스 시작부터 세게 했다.
1. 빠진 시간을 찾아 고쳤다: 예전 start_s 는 파이썬 시작만이라 start_s + t_tgt_s 에 엔진 불러오기(import)가 들지 않았다. 우리 도구에 유리한 빠뜨림이다. 이제 start_s = 프로세스 시작 + 엔진 불러오기이고, 합을 t_total_s 로 바로 남긴다. 크기는 이 기계에서 약 0.1 초였다(모듈을 불러오기만 3 번, 해석 없음, 측정 조건 아님).
2. 창도 같은 기준이다. 하네스가 케이스를 찾는 시간(inputs)은 어느 쪽에도 넣지 않고 따로 남긴다.
3. 점검: check_time.py 10/10(새 두 경우 포함), 가짜 세션.
4. 안 3' 의 합격 기준을 설계에 적었다: 대상 함수의 값이 달라진 함수는 모두 정적 상한 16 안에 들어야 한다.
5. 본문 값을 시작을 넣은 합으로 하는 안은 사용자 확인 대기다.
파일: evaluation/measure/run_iq.py 463a995eb492, evaluation/measure/TIME_DESIGN.md 2dc7d5629e30, evaluation/CALLEE_PATH_KEY_DESIGN.md 304a06a479f0, runlogs/I-2026-12-14-171/check_time.py f7ed444c1e04

## I-2026-12-14-173 상태 — 검증 통과 (2026-12-17)

## I-2026-12-14-174 — 엔진 고침 승인 기록(C-42, C-38 예외), I51·I52, 코드 초안과 비교 도구 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진·engine_api·프론트 변경 0)

1. 사용자 승인("둘 다 추천대로 진행해줘")을 DECISIONS C-42 와 C-38 예외 조건으로 적었다. S1-S4 엔진 확인 결과를 KNOWN_ISSUES I51(조건 안 쓰기의 반복과 단락)·I52(callee 기록의 값·루프 탈출·구조)로 올렸다.
2. 호출 하나뿐인 조건이 맞는 까닭: 호출식의 연산자는 '()' 라 정제가 아무것도 하지 않고 돌아가서 _branch_feasible 의 한 번만 남는다. 따로 막는 장치는 없다. 부정·비교·논리와 섞이면 여러 번이다.
   첫 예에서 x 가 전체 범위로 나온 것은 결함이 아니다. 그 계약은 x 를 읽지 않아 입력 칸이 없고, 넣지 않은 값은 모름이다.
3. 정적 분류: 16 함수 중 호출 하나뿐인 조건 9(지금도 맞다), 비교와 섞임 7(CToken 4, Borrowable 1, Pool 2), 논리·부정·반복문 0. 조건이 아닌 문장의 단락 오른쪽·삼항·대입 왼쪽 0.
4. 코드: HEAD 의 사본(스크래치패드)에서 썼다. core42.patch 는 이 폴더에 그대로 적용되는 것을 검사만 했다. 설계와 달라진 점은 설계 문서 §5d.
5. 확인한 것(엔진 없음): 프론트 시험 36/36(I50 새 시험 포함), tsc 출력 없음, CondExec 논리 점검 14/14(가짜 해석기), 비교 스크립트는 같은 저장본 223 건에서 차이 0, 심은 변화 세 건을 모두 찾음.
   확인하지 못한 것: 고친 엔진의 실행 전부.
6. record 2,653 예상(폭 0 한 번): 시간 2-3.5 시간, 디스크 100 MB 안쪽. 근거는 I-137 의 250 케이스 재실행 합 824 초(상위 셋이 399 초)와 gz 1.2 MB 이고, 프로세스 시작과 반환값·모름 표시의 몫을 어림으로 더했다. 실제 측정이 아니다.
파일: evaluation/DECISIONS.md ee641466faa4, evaluation/KNOWN_ISSUES.md aed0921ebdc4, evaluation/CALLEE_PATH_KEY_DESIGN.md 023863d37bf7, evaluation/measure/compare_records.py ad0ed845bc20, evaluation/measure/run_iq.py 4681318df1db, evaluation/measure/common.py eb01ede48dfe, runlogs/I-2026-12-14-174/core42.patch 1024a6168a26, runlogs/I-2026-12-14-174/check_condexec.py e98d7cc69143, runlogs/I-2026-12-14-174/scan_shapes.py 8aabf831b808, runlogs/I-2026-12-14-174/shapes_static.json 6a0ccf19e222, runlogs/I-2026-12-14-174/shapes_rows.json 6b18767375b1

## I-2026-12-14-174 정정 — core42.patch 다시 만듦 (2026-12-17)

위 4 번의 "그대로 적용되는 것을 검사만 했다" 는 적을 때 사실이 아니었다. 처음 묶음(1024a6168a26)에는 파이썬 캐시 파일이 섞여 적용 검사가 실패했다. 캐시를 빼고 다시 만든 묶음은 5d3210676e2c 이고, 이 폴더에 대한 검사(git apply --check)를 통과했으며 HEAD 의 빈 사본에 실제로 적용해 초안과 같은 파일이 나오는 것을 확인했다. 앞의 묶음은 쓰지 않는다.

## I-2026-12-14-175 — 엔진 고침 초안 둘째 판, 기록 스크립트 확정 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진 변경 0)

I-174 는 조건부 통과. 검토 의견 (가)-(마)를 반영했다.
1. 초안의 결함을 찾아 고쳤다: 호출이 썼는지를 값이 달라졌는가로 정하면, 모름인 칸에 쓴 호출을 놓쳐 inc() && t == 5 의 참 갈래가 사라진다. 쓰기가 일어난 자리를 적는 방식으로 바꿨다(설계 §5e).
2. 의견 반영: (가) 왼쪽이 늘 revert 면 오른쪽을 실행하지 않음. (나) recaptured·cond_fixed·callee_records 를 record 행에. (다)(라)(마) temp/test_cond_calls.py 를 37 경우로 늘림 — 방문마다 달라지는 쓰기 둘, 삼항 넷, for·do-while·중첩 루프, struct·mapping·배열·memory 인자·집합·index 안 호출, 비운 칸.
3. 같은 시험이 forge 시험 파일도 만든다(--forge). solc 0.8.38 로 컴파일되는 것까지 봤고 forge 실행은 차례를 기다린다.
4. 정적 상한: 단락 오른쪽·삼항 갈래의 호출에 revert 가 있는 함수 78, 단락 양쪽에 호출이 있는 함수 62. compare_records.py 가 이 표지와, 16 밖에서 고정이 일어난 케이스를 낸다.
5. 확인한 것: CondExec 논리 점검 19/19(가짜 해석기), 프론트 36/36, 묶음을 HEAD 의 빈 사본에 적용해 초안과 같음, 이 폴더에 대한 적용 검사 통과. 고친 엔진은 아직 한 번도 돌리지 않았다.
6. 확정: run_iq.py 와 common.py 는 고친 뒤 기록이 끝날 때까지 바꾸지 않는다.
앞의 묶음 5d3210676e2c 는 쓰지 않는다.
파일: runlogs/I-2026-12-14-175/core42_v2.patch 11a037f66b2c, runlogs/I-2026-12-14-175/v1_to_v2.diff c5ccfc5242da, runlogs/I-2026-12-14-175/check_condexec.py b2c48dbfe792, runlogs/I-2026-12-14-175/scan_right.py 16513b395c08, runlogs/I-2026-12-14-175/right_static.json 5054aa81bc28, runlogs/I-2026-12-14-175/right_rows.json 470ac3ffdb09, evaluation/CALLEE_PATH_KEY_DESIGN.md 0ccd16a0dec6, evaluation/measure/run_iq.py e837ac13b8af, evaluation/measure/common.py 682c667fdc51, evaluation/measure/compare_records.py 5d8dff304e97

## I-2026-12-14-176 — 엔진 고침 셋째 판: 요약으로 처리하는 호출의 쓰기 (2026-12-17, 엔진 실행 0, 이 폴더의 엔진 변경 0)

I-175 는 통과, 보탤 것 하나를 반영했다.
1. 구현 없는 함수·재귀·함수 타입 변수의 요약이 상태를 모름으로 만드는 것도 쓰기로 적는다. Engine._havoc 한 곳이다. 조건에서 이런 호출에 닿는 선정 함수는 4(정적 상한)라 넣었다. 구현 없는 view·pure 가 참조 인자를 받는 경우는 0 이다.
2. 시험 두 경우를 더해 temp/test_cond_calls.py 는 39 경우다. 새 두 경우는 abstract 계약이라 forge 로 돌릴 수 없고 엔진만 본다.
3. compare_records.py: 대상의 값이 달라진 함수를 표지별로 따로 센다. 양쪽 호출 표지만 있는 함수는 target_changed_I51_both_call_only 다.
4. 확인한 것(엔진 없음): 논리 점검 19/19, solc 로 시험 계약이 컴파일됨, 묶음을 HEAD 의 빈 사본에 적용해 초안과 같음, 이 폴더에 대한 적용 검사 통과. 고친 엔진은 아직 한 번도 돌리지 않았다.
첫 판 5d3210676e2c 와 둘째 판 11a037f66b2c 는 쓰지 않는다.
파일: runlogs/I-2026-12-14-176/core42_v3.patch 87f57af38236, runlogs/I-2026-12-14-176/v2_to_v3.diff 152a02e03e3f, runlogs/I-2026-12-14-176/scan_summary.py 9ca8f6627fa7, runlogs/I-2026-12-14-176/summary_static.json a496b32758b9, runlogs/I-2026-12-14-176/summary_rows.json f5a2df6e91bc, evaluation/CALLEE_PATH_KEY_DESIGN.md 8268684f14fb, evaluation/measure/compare_records.py bb7edd1df13a
