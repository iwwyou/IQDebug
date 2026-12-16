"""tv8(튜닝 묶음 8) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv8.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv7.py(B-2026-12-15-44)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv8.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ABDKMath64x64.exp_2", "①b", "기준점 x = 2^70 − 1 로 앞 범위 검사 require(x < 2^70) 는 통과하고, 비트별 곱으로 만든 result 가 끝의 require(result <= MAX_64x64) 에 걸린다 — 고정소수점 수학 라이브러리 안의 넘침 범위 검사(SafeMath 류, tv4 ABDKMath64x64.exp·inv 와 같은 판정)"),
    1: ("ACLManager.removeAssetListingAdmin", "⑧", "revokeRole → onlyRole(getRoleAdmin(ASSET_LISTING_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기 — 키가 저장값 getRoleAdmin 을 거침)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), 앞 묶음 ACLManager 와 같은 꼴)"),
    2: ("AMPTChild.deposit", "⑧", "depositData 가 빈칸(dynamic_bytes, tool)이라 빈 bytes → abi.decode(depositData, (uint256)) 디코드 실패로 revert — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), t1b AMPTChild.deposit 과 같은 꼴)"),
    3: ("AToken._transfer", "①b", "IncentivizedERC20._transfer 의 oldSenderBalance(1) − amount.rayDiv(index) 가 panic 0x11: index = _pool.getReserveNormalizedIncome() 는 케이스가 채운 외부 반환 30(판정 기준 보충 (가) — 입력)이라 rayDiv(10, 30) 이 저장 잔고 1 보다 크다. 입력 산술의 암묵 넘침"),
    4: ("AccessControl.grantRole", "⑧", "onlyRole(getRoleAdmin(role)) → _checkRole: _roles[getRoleAdmin(role)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), #1 과 같은 꼴)"),
    5: ("Address._functionCallWithValue", "②", "require(isContract(target)): target a1 에 코드가 없다(extcodehash 빈칸 yul_world_read, tool — 계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무, 앞 묶음 isContract 판정과 같은 꼴). 케이스 unsupported(yul·eth_transfer)"),
    6: ("ArthPool.buyBackARTHX", "①a", "require(collateralOutMin(20) <= collateralPrecision): collateralPrecision 은 케이스가 채운 외부 반환(가격·담보율, 판정 기준 보충 (가))과 저장값(buybackFee 30, _missingDeciamls 60 → 10^60 으로 나눠 0)으로 계산한 값 — 파라미터와 계산 값의 관계(앞 묶음 ArthPool 판정과 같은 꼴)"),
    7: ("ArthPool.redeem1t1ARTH", "①a", "require(collateralOutMin(10) <= collateralNeeded): collateralNeeded 는 arthAmount 1 / 10^_missingDeciamls(50) = 0 에서 계산돼 0 — 파라미터와 계산 값의 관계(#6 과 같은 꼴)"),
    8: ("BytesLib.toUint96", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 12) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv7 BytesLib.toUint128 과 같은 꼴). 케이스 unsupported(yul)"),
    9: ("CErc20Delegator.borrowRatePerBlock", "⑧", "delegateToViewImplementation: address(this).staticcall(delegateToImplementation) 결과가 빈칸(lowlevel_result, tool), 그 안에서 읽는 implementation 칸이 케이스 밖(sload 438 줄 0, in_case false) → delegatecall 대상 0 → 빈 반환 → abi.decode(data, (uint)) revert. 케이스가 표현하지 못하는 칸(자기 자신 저수준 호출 안 저장 칸, 판정 기준 보충 (다), tv3·tv5 CErc20Delegator 판정과 같은 꼴). 케이스 unsupported(yul·engine_error) — 생성 때 엔진 오류는 이 판정과 별개(B-15-51 3)"),
    10: ("CEther.mint", "②", "mintFresh: comptroller.mintAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → MintComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv5 CToken.mintFresh 와 같은 꼴)"),
    11: ("ConsiderationInternal._fulfillAvailableOrders", "⑥", "_aggregateAvailable: fulfillmentComponents[i].orderIndex ≥ advancedOrders.length(3) → FulfilledOrderIndexOutOfRange. orderIndex 는 advancedOrders 의 index 라 index 범위 검사(반복 원소 안 필드라 기준점이 잡지 않음, tv5 Consideration.fulfillAvailableAdvancedOrders 와 같은 꼴). 케이스 unsupported(yul·eth_transfer)"),
    12: ("Controller.repayAllowed", "①b", "distributeBorrowerTokens → getBorrowerAccruedAmount 의 sub_(poolIndex, borrowerState.index) 'subtraction underflow': updateBorrowIndexInternal 에서 speed 1 / 2 = 0 이라 tokensAccrued 0·ratio 0 이고 borrowIndex 는 저장값 20 그대로(mock 반환 totalPrincipal 은 결과를 정하지 않음), borrowerState[a3][a1].index 40 보다 작다 — 저장 입력끼리의 SafeMath 류 함수 안 검사(tv3 CEther.redeem 의 '정하지 않는 env 값' 판정과 같은 꼴)"),
    13: ("CumulativeNormalDistribution.getInverseCDF", "①b", "기준점 p = 2^64 − 1 로 범위 검사는 통과, p > HIGH_TAIL 이라 tail(ONE_INT.sub(p)) 안 ABDKMath64x64.div 의 require(y != 0) 에 걸린다 — 고정소수점 라이브러리 안 0 나누기 검사(tv6 같은 함수 판정과 같은 꼴)"),
    14: ("ERC1155.safeBatchTransferFrom", "②", "_doSafeBatchTransferAcceptanceCheck: to = a2 는 env mock(isContract 의 extcodesize 빈칸 yul_world_read), onERC1155BatchReceived 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), 앞 묶음 ERC1155 와 같은 꼴)"),
    15: ("ERC721._checkOnERC721Received", "②", "to = a2 env mock, onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), 앞 묶음 같은 꼴)"),
    16: ("ERC721.safeTransferFrom", "②", "_checkOnERC721Received: to = a2 는 env mock(extcodesize 빈칸), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), #15 와 같은 꼴)"),
    17: ("FeeModuleBase._validateDataIsExpected", "⑧", "data 가 빈칸(dynamic_bytes, tool)이라 빈 bytes → abi.decode(data, (address, uint256)) 디코드 실패로 revert — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), #2 와 같은 꼴)"),
    18: ("Genesis._distributeToWETHPool", "②", "_WETH.deposit{value: 10}(): 대상 ETH 잔고가 없어 value 를 보내지 못함 — ETH 보내기(케이스 unsupported eth_transfer)"),
    19: ("MixOracle.unregisterEthUsdOracle", "⑧", "onlyGovernor 의 require(isGovernor()): _governor() 가 assembly sload(governorPosition)(Yul 로 읽는 이름 있는 저장 칸)라 케이스 밖(sload 59 줄 0, in_case false) → msg.sender 와 같지 않음. 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), 앞 묶음 Yul .slot 저장 칸 판정과 같은 꼴). 케이스 unsupported(yul)"),
    20: ("Pool.borrow", "②", "borrowInternal 의 require(allowed == 0): borrowAllowed → controller.borrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 1 → '1' 로 revert — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 Pool.redeem·repayBehalf 와 같은 꼴)"),
    21: ("Pool.borrow", "③", "validateBorrow 의 reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 40) → '2' — 비트 묶음 설정 풀기(앞 묶음 Pool.repay·validateSupply 와 같은 꼴, 27-58 한계)"),
    22: ("RBAC.checkRole", "⑧", "Roles.check 의 require(has(_role, _addr)): roles[_role].bearer[_operator] 칸이 빈칸(engine_rejected, tool — _role 은 dynamic_bytes 빈칸 string 키)이라 0(sload 54 줄 in_case false) → false. 케이스가 표현하지 못하는 칸(판정 기준 보충 (다))"),
    23: ("StakefishServicesContract.createValidator", "⑧", "require(validatorPubKey.length == 48): validatorPubKey 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다)). 케이스 unsupported(eth_transfer)"),
    24: ("StakingRewardsDualV2.migratorWithdrawLocked", "①a", "_withdrawLocked: 반복으로 _lockedStakes[a1][i].kekId == kekId 를 찾는다. 파라미터 kekId 0x11… 이 저장 kekId(0x12… 등) 어느 것과도 같지 않아 Stake not found — 파라미터와 저장 배열 원소 사이 관계(t1b StakingRewardsDualV2._withdrawLocked 와 같은 꼴). 케이스 unsupported(yul)"),
    25: ("TravelCare.withdrawBNB", "②", "payable(msg.sender).transfer(10): 대상 ETH 잔고가 없어 보내지 못함 — ETH 보내기(케이스 unsupported eth_transfer)"),
    26: ("ValidationLogic.validateFlashloan", "③", "require(reservesData[assets[i]].configuration.getActive()): storage 참조 파라미터 행으로 놓인 configuration.data = 40(sload 465 줄 in_case true)의 비트를 풀면 active 가 아님 → '2' — 비트 묶음 설정 풀기(tv3 FlashLoanLogic.executeFlashLoanSimple 과 같은 꼴, 27-58 한계; 칸을 놓지 못한 tv2 executeFlashLoan ⑧ 과는 다름). 케이스 unsupported(library_storage_param)"),
    27: ("ValidationLogic.validateLiquidationCall", "③", "collateralReserve.configuration.getFlags() 비트 풀기 결과 collateralReserveActive = false(data 20, sload 501 줄 in_case true) → '2' — 비트 묶음 설정 풀기(tv5 validateRebalanceStableBorrowRate 와 같은 꼴, 27-58 한계). 케이스 unsupported(library_storage_param)"),
    28: ("VotingPower.stake", "⑧", "app = VotingPowerStorage.appStorage()(Yul .slot 저장 위치)라 app.tokenRegistry 칸이 케이스 밖 → 주소 0 의 tokenFormulas() 호출 → 빈 반환 분해 실패. 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv6 VotingPower.stake 와 같은 꼴). 케이스 unsupported(yul)"),
}
ev = json.load(open(sys.argv[1], encoding="utf-8"))
cases = ev["cases"]
assert len(cases) == len(J) == ev["n_to_judge"], (len(cases), len(J))
labels = {}
for i, c in enumerate(cases):
    name, cls, why = J[i]
    assert c["case_id"].split("::")[1].split("(")[0] == name, (i, c["case_id"], name)
    ex = c["exit"]
    labels[c["case_id"]] = {"class": cls, "why": why,
                            "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"],
                                     "error_string": ex["error_string"], "loc": (ex.get("revert_location") or {}).get("id")}}
body = {"tool": ev["tool"], "run": ev["run"], "evidence_sha256_12": hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:12],
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 8 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
