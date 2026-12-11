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
