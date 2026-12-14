"""tv3(튜닝 묶음 3) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(#i)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv3.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(라).

사용: python make_baseline_labels_tv3.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("⑧", "revokeRole → onlyRole(getRoleAdmin(role)) → _checkRole: _roles[adminRole].members[msg.sender] 칸이 빈칸(call_index, 생성기 — 키가 저장값 getRoleAdmin 을 거침)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), tv2 #0 ACLManager.addFlashBorrower 와 같은 꼴)"),
    1: ("①a", "require(startIndex < endIndex): startIndex 10(규칙 A 고정 index 기본값)·endIndex 3(반복 상한) — 미리 고정한 두 칸의 관계. DECISIONS 27-59 한계에 이름이 오른 BSB getStakersList 3 함수 중 하나(새 결함 종류 아님)"),
    2: ("③", "require(getRewardsLeft() > 0): getRewardsLeft 는 holders 반복으로 getPendingRewards 를 더하고 갈래(totalRewards > totalClaimedRewards + totalPending)로 남은 보상을 계산한다. 기준점이 SafeMath sub assert 경계로 totalClaimedRewards = 4e23(= totalRewards)을 두어 남은 보상 0 — 저장값을 조합해 상태를 계산하는 함수의 결과"),
    3: ("②", "safeTransferFrom → Address.functionCall 의 isContract(asset) 거짓 → 'SafeERC20: call to non-contract'(revert 자리 원문 못 찾음 — Address 라이브러리 안). asset 에 코드가 없다(extcodehash 빈칸 yul_world_read, tool — 계정 코드는 케이스 입력이 아님). 외부 환경(계정 코드 유무), tv2 #17 Pool.initReserve 와 같은 꼴"),
    4: ("⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 20) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다))"),
    5: ("⑧", "delegateToViewImplementation: address(this).staticcall(delegateToImplementation) 결과가 빈칸(lowlevel_result, tool). 그 안에서 implementation(slot 0x12, 케이스 밖 → 0)로 delegatecall → 빈 반환 → abi.decode(data, (uint,uint,uint,uint)) revert. 케이스가 표현하지 못하는 칸(자기 자신 저수준 호출 안 저장 칸, 판정 기준 보충 (다))"),
    6: ("①b", "panic 0x12 at div_: redeemFresh 의 redeemTokens = div_(redeemAmountIn, exchangeRate) 에서 exchangeRate = (cash 10(잔고) + totalBorrows 50 − totalReserves 60)·1e18 / totalSupply = 0. cause 는 target_on_env_value 지만 env 값(getBorrowRate mock)은 이자 0 이라 결과를 정하지 않음 — 입력 산술의 0 나누기"),
    7: ("②", "comptroller.liquidateBorrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 1 ≠ 0 → LiquidateComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    8: ("①a", "require(total == modulo): total = Σ _splits[i](10+20+30 = 60) — 반복으로 더한 입력들과 상수의 관계(27-58 반복 자료흐름 한계 범위)"),
    9: ("⑧", "_delegate → _moveDelegates(srcRep = delegates[sender] = a2): numCheckpoints 가 빈칸(entry_index_written, 생성기)이라 srcRep 쪽 0 → srcRepOld 0 → sub96(0, 10) underflow. 저장 칸 빈칸(판정 기준 보충 (다), tv2 #5 Comp._delegate 와 같은 꼴)"),
    10: ("⑥", "_aggregateValidFulfillmentConsiderationItems(Yul): orderIndex 730 ≥ totalOrders 3 → invalidFulfillment → InvalidFulfillmentComponentData. index 범위 검사(Yul 안이라 생성기가 index 로 보지 않음, 케이스 unsupported yul)"),
    11: ("①a", "_validateOrderAndUpdateStatus: numerator 230 < denominator 240 && _doesNotSupportPartialFills(FULL_OPEN) → PartialFillsNotEnabledForOrder. 통과하려면 numerator == denominator(앞 검사 numerator ≤ denominator 와 함께) — 두 입력의 관계. && 의 한쪽이 Yul callee 라 z3 가 옮기지 않음"),
    12: ("②", "solo.getMarketTokenAddress(i) 반환이 빈칸(ireturn_varying_args, tool) → mock 기본 반환이 token a2 와 같지 않아 반복을 다 돌고 'No marketId found' — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    13: ("③", "validateFlashloanSimple 의 getActive() 거짓: reserve.configuration.data = 10(storage 참조 파라미터 행으로 놓임 — storage_ref_rows 15) 의 비트를 풀면 active 가 아님 — 비트 묶음 설정 풀기(Pool.repayWithPermit·repayWithATokens 와 같은 꼴, 비트 연산 = 27-58 한계). tv2 #14 executeFlashLoan(⑧)은 mapping 참조라 칸을 놓지 못한 경우로 다르다"),
    14: ("③", "require(state(1) == Active): state() 가 갈래로 상태를 계산하고 기준점이 조기 return 들을 피해 endBlock 17999999 < block.number → Active 가 아님 — Governor state() 류(tv2 #15 GovernorAlpha.queue 와 같은 꼴)"),
    15: ("⑦", "하네스: controller.amptToken() 반환이 빈칸(contract_receiver_return)이라 mock 기본 반환 1 → amptToken = 0x…01(ecrecover 프리컴파일). 케이스가 준 amptToken.balanceOf() = 10 을 하네스가 실행 중 수신자 0x…01 에 EnvMock 으로 놓았지만(cg2_runtime_resolved) 프리컴파일이 먼저 실행되어 빈 반환 → 반환 디코드 revert. 케이스 값이 전달되지 않은 하네스 탓(H 단계는 통과)"),
    16: ("②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    17: ("⑧", "require(isUpgraded[account] == 0): account = accounts[0] = a1, 케이스 isUpgraded[a1] = 10. 생성기가 반복 원소 키의 구체 칸(isUpgraded[a1..a3])을 만들었지만 그 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사"),
    18: ("③", "require(claimableBalance(payments[i]) >= amounts[i]): claimableBalance 는 시각·startTime·stopTime·cliffDurationInDays·amount·amountClaimed 를 갈래로 조합해 계산한다. elapsedDays 0 < cliff 140 → 0 < 40 — 저장값을 조합해 상태를 계산하는 함수의 결과"),
    19: ("②", "getBorrowIndex 191 줄 controller.interestRateModel().getBorrowRate(): 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환으로 호출이 revert — 빈 외부 반환을 mock 이 정함(t1b Pool.redeem 과 같은 꼴)"),
    20: ("③", "validateRepay 의 getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 30) — 비트 묶음 설정 풀기(t1b repayWithPermit·tv2 repayWithATokens 와 같은 꼴, 27-58 한계)"),
    21: ("③", "validateSwapRateMode 의 getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 20) — 비트 묶음 설정 풀기(위와 같은 꼴, 27-58 한계)"),
    22: ("①b", "ABDKMath64x64.div 의 require(y != 0): getStableGivenRisky·scaleToX64·getInverseCDF 고정소수점 연산 안의 0 나누기 검사 — SafeMath 류 함수 안 검사(피연산자는 파라미터 산술, 27-58 한계 범위)"),
    23: ("②", "safeIncreaseAllowance: token.allowance() 반환이 빈칸(ireturn_varying_args, tool) → mock 기본 반환 + type(uint256).max → panic 0x11 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    24: ("①a", "balanceOf(recipient a2, 제외 아님) → tokenFromReflection(_rOwned[a2] 130): rAmount <= _rTotal(30) 실패 — 저장값끼리의 관계(tv2 #21 SpaceMonkey._tokenTransfer 와 같은 꼴)"),
    25: ("②", "_safeMint → _checkOnERC721Received: try IERC721Receiver(to).onERC721Received, to = a2 는 env mock(extcodesize 빈칸), 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), t1b ERC721.safeTransferFrom 과 같은 꼴)"),
    26: ("②", "to.call{value: 10}: 대상 ETH 잔고 0 으로 보내지 못함 → ETF — ETH(케이스 unsupported eth_transfer)"),
    27: ("④", "ecrecover(digest, v 20, r, s) 결과 address(0) → invalid signature — 서명 검사"),
    28: ("②", "msg.sender.call{value: 10}: 대상 ETH 잔고 0 으로 보내지 못함 → Withdraw failed — ETH(케이스 unsupported eth_transfer, tv2 #24 WETH9.withdraw 와 같은 꼴)"),
}

ev = json.load(open(sys.argv[1], encoding="utf-8"))
cases = ev["cases"]
assert len(cases) == len(J) == ev["n_to_judge"], (len(cases), len(J))
labels = {}
for i, c in enumerate(cases):
    cls, why = J[i]
    ex = c["exit"]
    labels[c["case_id"]] = {"class": cls, "why": why,
                            "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"],
                                     "error_string": ex["error_string"], "loc": (ex.get("revert_location") or {}).get("id")}}
body = {"tool": ev["tool"], "run": ev["run"], "evidence_sha256_12": hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:12],
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 3 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[0] for v in J.values()).items())))
