# 시범 기준 (ㄱ)·(ㄴ) 재계산 — a9q 실행 기록, baseline 정의

2026-12-12, baseline 세션. 검증 세션 요청(구현 I-2026-12-12-39 전달 (C))에 대한 답이다.

목적은 C2·C3 를 폐기하는 사유를 "기준점·범위 규칙으로 흡수됨" 으로 적고, 흡수되지 않는 부분을 밝히는 것이다. 설계 메모는 `evaluation/INPUT_DESIGN_BOUNDARY_CENTER.md` §7 이고, 검토안이며 사용자 결정 대기다.

## 0. 자료와 정의

1. **자료.**
   - 실행 기록: `harness/results/exec/pilot_v2_100_a9q.jsonl`(182 기록, 100 함수). 새로 실행하지 않았다.
   - 비교 조건 분류: 지금 `cases_v2`(d2-a.15)의 `variant`(cond·op·slot·from·to)와 `range`.
     - a9q 를 돌린 케이스와 생성기 판이 다르다. 다만 C2·C3 를 고르는 규칙(27-15)은 그 사이 바뀌지 않았다.
     - 값만 바뀐 케이스는 §3 에 적는다.
2. **H 성공.** 그 기록의 H1–H4 가 모두 ok 인 경우다. 비교하는 두 기록(C0 과 C2, C0 과 C3)이 모두 H 성공이어야 센다.
3. **경로가 다름((ㄱ)).** 다음 둘 중 하나가 다르면 경로가 다르다고 본다. 27-15 의 "종료 양상·방문 문장 집합" 이다.
   - `exit.kind`.
   - 방문 문장 id 집합(`statements[].id`).
4. **더 깊이 감((ㄴ)).** `depth.distinct`(방문한 서로 다른 문장 수)가 C3 쪽이 더 큰 경우다.

## 1. (ㄱ) C2 가 C0 와 다른 경로를 만든 함수

1. **결과.**
   - 분모를 셋으로 둘 수 있다.
     - 시범 함수 100.
     - C2 케이스가 있는 함수 48. C2 1 개인 함수가 29, 2 개인 함수가 19 이고, 나머지 52 함수에는 C2 가 없다.
     - C0 이 H 성공이고 C2 중 하나 이상이 H 성공인 함수 44(§0-2 정의, VERIFY_B-2026-12-12-07 문구 정정).
   - 경로가 다른 함수는 25 다. 그래서 25/44 = 56.8 %, 25/48 = 52.1 %, 25/100 = 25 % 다.
   - 종료 양상만 다른 함수는 14/44 다.
   - 검증 세션 근사(25/44)와 같다.
   - 27-15 문턱 ≥30 % 는 분모를 44 나 48 로 두면 넘고, 100 으로 두면 넘지 못한다. 27-15 문구("C2 가 C0 와 다른 경로를 만든 함수")에는 분모가 적혀 있지 않다.
2. **경로가 다른 C2 케이스 28 개(25 함수)를 새 규칙이 흡수하는지.**
   - 전제가 있다. 각 정수 범위 변수는 자기의 첫 직접 비교 상수에 기준점을 두고, 범위가 그 상수의 양쪽을 덮는다(폭 w ≥ 1, 점 수 2w+1 또는 그에 맞춘 배치). 설계 메모 §5-2 정의면 이 전제는 성립한다(검증 세션 확인).
   - (가) **기준점으로 흡수 — 3 케이스.** C2 값이 바로 검사를 통과하는 쪽 값이라 기준점 규칙(검사 통과 쪽)과 같다.
     - ve._mint C2b: assert `idToOwner[_tokenId] == 0` 을 통과한다. 4 → 13 문장, panic → normal.
     - Staking.stake C2a: require `msg.value >= c` 를 통과한다. 1 → 7, revert → normal.
     - Consideration.fulfillAdvancedOrder C2a: revert 전용 if `_reentrancyGuard != 1` 를 통과한다. 5 → 12.
     - 이 중 msg.value 와 `_reentrancyGuard` 는 지금 `range.vars` 에 없다. 그래서 (가)의 3 건 중 2 건은 조건부 흡수다.
       - `_reentrancyGuard`: Consideration 의 `range.excluded`(rule_a_unknown)에 있다.
       - msg.value: B.2-17 의 고정값이다.
       - 기준점 규칙이 이런 칸에도 값을 정할지는 설계 메모가 아직 정하지 않았다(msg.value 는 사용자 결정 항목). 정하지 않으면 이 2 건은 (마)로 옮겨 가서, 흡수 함수는 8 이 되고 흡수 안 됨은 17 이 된다.
   - (나) **범위(w ≥ 1)로 흡수 — 8 케이스.** C2 값이 상수 c 나 0 이다. 그 변수가 `range.vars` 에 있으므로 범위 점 하나가 그 값을 갖는다.
     - GovernorBravoDelegate.propose(`initialProposalId` → 0).
     - VotingEscrow.withdraw(`_status` → 2).
     - Equation.fx(`x` → 1e8).
     - ComptrollerG7.redeemVerify(`redeemTokens` → 0).
     - BSB_StakingSmartStakers.claimDivs(`depositedTokens[msg.sender]` → 0).
     - WhitePaperInterestRateModel.utilizationRate(`borrows` → 0).
     - WadRayMath.wadMul C2a·C2b(`a`·`b` → 0). `range.vars` 가 [a, b] 라 둘 다 범위 변수다(검증 세션 확인).
     - 조건이 하나 있다. (나)는 C2 가 바꾼 비교가 그 변수의 **첫** 비교일 때만 흡수다. 0 으로 바꾼 건은 첫 비교 상수가 0 근처여야 한다. 8 건 중 7 건은 C2a 다. 27-15 의 C2a 는 소스 위치 순 첫 직접 비교이므로 대개 성립할 것이다. 남은 1 건(WadRayMath C2b)은 C2a 와 다른 변수 `b` 의 비교다. 다만 메모 §5-2 의 "첫 비교" 를 고르는 순서(callee 경유 등)가 27-15 순서와 같은지 확인하지 않았다. 그래서 건마다 확인은 생성기 구현 뒤로 남긴다.
   - (다) **흡수 안 됨, 주소 실패 쪽 — 12 케이스.** C2 가 주소를 0 으로 바꿔 `!= address(0)` 검사에서 revert 시킨 것이다. 주소에는 폭이 없고(B.1-4), 기준점은 통과 쪽(0 이 아닌 값)이다. 그래서 새 규칙으로는 이 실패 경로가 생기지 않는다.
     - ERC20.transfer(두 정의).
     - ERC20.decreaseAllowance.
     - ERC721Enumerable 의 `_addTokenToOwnerEnumeration`·`tokenOfOwnerByIndex`·`_removeTokenFromOwnerEnumeration`.
     - AgriUTToken._transfer·burnFrom.
     - DepositSecurityModule._addGuardian.
     - Tribe.transferFrom C2b.
     - ModuleGlobals._setTreasury(revert 전용 if `== 0`).
     - ve._mint C2a(assert `!= 0`).
   - (라) **흡수 안 됨, 정수가 폭 0 으로 고정 — 2 케이스.** 범위 변수가 아니라 `index_fixed`(규칙 A)에 있다.
     - GovernorAlpha.queue: `proposalId` > 0 → 0. 고정 종류는 direct.
     - Tribe.transferFrom C2a: `rawAmount` < 2^96 → 2^96. 고정 종류는 control.
   - (마) **흡수 안 됨, 범위 변수가 아닌 정수 칸·문맥값의 실패 쪽 — 3 케이스.**
     - VotingPower._writeCheckpoint·_stake: `block.number` < 2^32 → 2^32.
     - ConsiderationInternal._transfer: if `item.amount == 0` → 0. `item.amount` 는 `range.vars` 에 없다.
3. **함수 단위 흡수.**
   - 경로가 다른 25 함수 중, 다른 경로를 만든 C2 가 하나라도 흡수되는 함수는 10 개다((가) 3, (나) 7).
   - 흡수되지 않는 함수는 15 개다. 주소 실패 쪽만 가진 함수가 10, 폭 0 고정이 GovernorAlpha.queue 와 Tribe(Tribe 는 C2b 도 주소 실패 쪽), 문맥값·범위 밖 칸이 VotingPower 두 함수와 ConsiderationInternal 이다.
   - 그래서 "C2 효과는 기준점·범위로 흡수" 는 10/25 함수에만 맞다.
   - 나머지 15 개 중 11 개(주소 실패 쪽만 10 + Tribe)는 **주소 검사 실패 쪽 경로**를 잃는다. 새 규칙은 설계상 통과 쪽을 고르고 주소에 폭이 없으므로, 이 경로는 일부러 버리는 것이다. 폐기 사유에 "검사 실패 쪽 주소 입력은 다루지 않음" 을 따로 적어야 한다.

## 2. (ㄴ) 주소 비교가 있는 함수 중 C3 가 C0 보다 깊이 간 함수

1. **결과.**
   - 분모가 셋이다.
     - C3 케이스가 있는 함수 15. 생성기가 C3 를 만든 함수이고, AST 에 주소 비교가 있는 모든 함수는 아니다. 생성기가 "함수당 최대 1 개" 로 고르므로 그보다 적거나 같다. AST 전체로 다시 세지는 않았다.
     - C0·C3 모두 H 성공인 함수 11.
     - 더 깊이 간 함수 6. 그래서 6/11 = 54.5 %, 6/15 = 40 % 다.
   - 더 얕아진 함수는 2, 같은 함수는 3 이다.
   - 검증 세션 근사(6/11)와 같다. 27-15 문턱 ≥20 % 는 어느 분모로도 넘는다.
2. **비교 꼴별(15 함수).**
   - **require — 9.**
     - 깊이 간 함수가 6 이다. 모두 `owner == msg.sender` 꼴이다.
       - Whitelist.addAddressToWhitelist: 1 → 5, normal.
       - AniaLottery.withdraw: 1 → 2, normal.
       - Staking.unstake: 1 → 3.
       - ArthController.setETHGMUOracle: 1 → 4, normal.
       - StakingRewardsDualV2.setRewardRates: 1 → 14.
       - StakingRewardsDualV2.removeMigrator: 1 → 7, normal.
     - 같은 함수가 1 이다. BorrowLogic.executeRepay 는 22 = 22 이고, C0 도 이미 E2 를 통과했다.
     - H 실패가 2 다. ArthLendingAMO.fnxInputCFNXForUnwinding, RewardsManager.rescueTokens.
   - **assert — 2.** ve._transferFrom 과 ve.merge 는 깊이가 같다(2 = 2, 1 = 1). 두 함수 모두 C0·C3 가 그 assert 보다 앞에서 revert 한다(E2 false).
   - **revert 전용 if — 1.** CToken.seizeInternal 의 `if (borrower == liquidator) revert …;` 이고 H 실패다. C3 는 이 검사를 실패시키는 쪽이다.
   - **그 밖의 if — 3.**
     - IncentivizedERC20.transferFrom 은 `if (sender != recipient) { handleAction }` 이다. 같게 두면 본문을 건너뛰어 20 → 19 로 얕아진다.
     - Tribe.transferFrom 은 `_moveDelegates` 의 `if (srcRep != dstRep && amount > 0)` 이다. 40 → 23 으로 얕아진다.
     - UniswapPairOracle.consult 는 `if (token == token0) … else require(token == token1)` 이고 H 실패다.
3. **흡수.**
   - 깊이 간 6 함수는 모두 require 의 주소 `==` 를 같게 둔 것이다. 그래서 기준점 규칙("주소 require/assert 의 `==` 는 같게")으로 모두 흡수된다.
   - 흡수되지 않는 것은 그 밖의 if 꼴 3 함수다. 구현 세션 안은 "if 의 주소 비교로 값을 같게 두지는 않는다" 이므로 이 갈래는 생기지 않는다.
     - H 성공 2 함수(IncentivizedERC20, Tribe)에서는 같게 두면 오히려 얕아졌다.
     - 그래서 잃는 것은 "더 깊은 경로" 가 아니라 "다른 갈래" 다. 이것은 (ㄱ)의 경로 다양성 쪽 손실로 적는 것이 맞다.
   - revert 전용 if 1 함수(CToken)는 기준점 규칙상 통과 쪽(다르게)이 C0 과 같다. 잃는 것은 실패 쪽 경로다.

## 3. 입력 어긋남과 a15 에서 바뀐 값

1. **입력 어긋남(VERIFY_I-2026-12-12-39 (A)).** 아래 a9q 기록은 IQDebug 입력과 다른 값으로 돌았다. 위 집계에서 이 기록을 표시한다.
   - EnumerableMap._get C0: C3 가 없고 C2 도 없어서 (ㄱ)·(ㄴ) 집계에 들지 않는다.
   - Payment.approve C0·C2a: a9q 에서 둘 다 normal 이고 방문 문장이 2 개로 같았다. 그래서 (ㄱ)에서 "같은 경로" 로 셌다.
2. **a15 실행 확인(B-2026-12-12-07).** Payment.approve C2a 는 a15 값으로 21 문장을 돌아 C0 과 경로가 다르다. 그래서 a15 입력 기준으로 다시 세면 (ㄱ)은 26/44 가 된다.
   - Payment 의 a15 C2a 가 경로를 바꾼 원인이 allowance 정렬인지 다른 값 변화인지는 나누지 않았다.
   - 흡수 분류는 하지 않았다.
3. **나머지 a15 변경.** a15 에서 값이 바뀐 다른 케이스는 다음과 같다.
   - BorrowLogic.executeRepay ×4, Pool.setUserUseReserveAsCollateral C0, EnumerableMap._get C0: 경로가 a9q 와 같다.
   - Pool.getUserAccountData C0: C0 만 있다.
   - Keep3rV2OracleFactory.work C0: C0 만 있다.
   - 그래서 (ㄱ)·(ㄴ) 수치는 바뀌지 않는다.
