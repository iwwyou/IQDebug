"""tv13(튜닝 묶음 13) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv13.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마),
B-2026-12-15-68 의 ETH 양 판례. make_baseline_labels_tv12.py(B-2026-12-15-69)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다
(순서 확인용, 아래 assert). 판례는 최신 labels_*_final(같은 함수가 여러 판이면 가장 새 판)에서만 찾았다.

사용: python make_baseline_labels_tv13.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ACLManager.addAssetListingAdmin", "⑧", "grantRole → onlyRole(getRoleAdmin(ASSET_LISTING_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), 앞 묶음 ACLManager 와 같은 꼴)"),
    1: ("ArthLendingAMO.creamDeposit_ARTH", "②", "require(crARTH.mint(ARTH_amount) == 0): 반환이 빈칸(nonview_return, tool) → mock 반환 ≠ 0 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv5 ArthLendingAMO.creamWithdraw_ARTH 와 같은 꼴)"),
    2: ("ArthPool.mint1t1ARTH", "②", "poolCeiling 검사의 _COLLATERAL.balanceOf(this).sub(unclaimedPoolCollateral) 에서 SafeMath.sub panic 0x11: balanceOf 반환이 빈칸(ireturn_varying_args, tool)이라 mock 반환 0 − 60 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv10 ArthPool.mintFractionalARTH 와 같은 꼴)"),
    3: ("ArthPool.recollateralizeARTH", "①a", "require(arthxOutMin(20) <= arthxPaidBack): arthxPaidBack 은 collateralAmount 와 케이스가 채운 외부 반환(가격·totalSupply·balanceOf, 판정 기준 보충 (가))으로 계산한 값 — 파라미터와 계산 값의 관계(앞 묶음 ArthPool 판정과 같은 꼴)"),
    4: ("BorrowLogic.rebalanceStableBorrowRate", "③", "revert '2'(VL_NO_ACTIVE_RESERVE): validateRebalanceStableBorrowRate 의 reserve.configuration.getFlags() 비트 풀기 결과 isActive = false(storage 참조 파라미터 행으로 놓인 configuration.data = 10) — 비트 묶음 설정 풀기(tv5 ValidationLogic.validateRebalanceStableBorrowRate 와 같은 꼴, 27-58 한계). 되돌림 자리 원문 못 찾음(tv3 BridgeLogic.backUnbacked 와 같은 라이브러리 감싸개 꼴)이라 error_string 으로 판정. 케이스 unsupported(library_storage_param)"),
    5: ("BorrowLogic.swapBorrowRateMode", "③", "revert '2'(VL_NO_ACTIVE_RESERVE): validateSwapRateMode 의 getFlags() 비트 풀기 결과 isActive = false(configuration.data = 10) — 비트 묶음 설정 풀기(tv3 Pool.swapBorrowRateMode 와 같은 꼴, 27-58 한계). 원문 못 찾음은 #4 와 같은 꼴. 케이스 unsupported(library_storage_param)"),
    6: ("BytesLib.toUint256", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 32) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), 앞 묶음 BytesLib 판정과 같은 꼴). 케이스 unsupported(yul)"),
    7: ("CErc20Delegator.supplyRatePerBlock", "⑧", "delegateToViewImplementation: address(this).staticcall 결과가 빈칸(lowlevel_result, tool), 그 안에서 읽는 implementation 칸이 케이스 밖(sload 438 줄 0, in_case false) → 빈 반환 → abi.decode(data, (uint)) revert. 케이스가 표현하지 못하는 칸(자기 자신 저수준 호출 안 저장 칸, 판정 기준 보충 (다), tv9 CErc20Delegator.balanceOf 와 같은 판정). 케이스 unsupported(yul)"),
    8: ("CErc20.doTransferOut", "②", "assembly switch returndatasize(): token.transfer 를 받은 mock 의 반환 길이가 0·32 가 아니라 default revert(0,0) — 수신자(mock) 동작(판정 기준 보충 (나), returndatasize 빈칸 yul_world_read, tv7 CErc20.doTransferIn 과 같은 꼴). 케이스 unsupported(yul)"),
    9: ("CEther.repayBorrowBehalf", "②", "repayBorrowFresh: comptroller.repayBorrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → RepayBorrowComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv9 CEther.repayBorrow 와 같은 꼴)"),
    10: ("CompoundLens.setProposal", "②", "governor.proposals(proposalId) 9 값 분해에서 revert: proposals() 반환이 빈칸(contract_receiver_return, tool) → mock 반환을 분해하지 못함 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv6 CompoundLens.getGovProposals 와 같은 판정)"),
    11: ("ComptrollerG7._setMarketBorrowCaps", "①a", "require(numMarkets != 0 && numMarkets == numBorrowCaps): cTokens 길이 1(기준점이 != 0 만 잡음)과 newBorrowCaps 길이 3 — 두 파라미터 배열 길이의 관계"),
    12: ("ConsiderationInternalView._getOrderHash", "①a", "consideration 해시 assembly 반복이 orderParameters.totalOriginalConsiderationItems(220)까지 도는데 consideration 배열 길이는 3 이라, 배열 끝 너머 memory 를 원소 포인터로 읽어 엉뚱한 큰 주소로 memory 를 늘리다 가스 소진으로 되돌려진 것으로 본다(대상 opcode 에 REVERT·INVALID 0, return 0x, cause unknown, 원문 못 찾음). 케이스가 채운 두 값(220 과 길이 3)의 관계 — Seaport 는 바깥 입구에서 이 관계를 검사하고 이 internal 함수는 전제한다. 가스 소진 표시 문제는 B-2026-12-15-73 쟁점으로 따로. 케이스 unsupported(yul)"),
    13: ("ConsiderationPure._applyFraction", "①a", "exact = iszero(mulmod(value, numerator 30, denominator 40)) 가 거짓 → InexactFraction: 파라미터들(금액·분자·분모)이 나누어떨어지지 않는 관계 — 입력끼리의 관계"),
    14: ("Consideration.matchOrders", "①a", "_verifyTime: orders[i].parameters 의 startTime·endTime 이 상수가 된 block.timestamp 1700000000 을 감싸지 않아 InvalidTime — 입력과 시각(상수)의 비교(반복 원소 안 필드라 기준점이 잡지 않음, tv4 Consideration.matchAdvancedOrders 와 같은 판정). 케이스 unsupported(yul·eth_transfer)"),
    15: ("CumulativeNormalDistribution.tail", "①b", "ABDKMath64x64.div 의 require(y != 0): 고정소수점 연산 안의 0 나누기 검사 — SafeMath 류 함수 안 검사(tv6 같은 라이브러리 판정과 같은 꼴)"),
    16: ("CumulativeNormalDistribution.tail", "①b", "#15 와 같은 꼴(다른 타깃의 같은 함수): ABDKMath64x64.div 의 require(y != 0)"),
    17: ("FraxBond_NFT.redeemBond", "①a", "require(msg.sender == ownerOf(serial_number)): owner = _tokenOwners 의 값 0x12…(케이스 저장값) ≠ sender — sender 와 저장 주소 사이 관계(tv6 IndexERC721 판정과 같은 꼴)"),
    18: ("GovernorAlpha._castVote", "③", "require(state(1) == Active): state() 가 갈래로 상태를 계산하고 기준점이 조기 return 들을 피해 endBlock < block.number → Active 가 아님 — Governor state() 류(tv7 GovernorAlpha.castVote 와 같은 판정)"),
    19: ("GovernorBravoDelegate.castVoteWithReason", "③", "castVoteInternal 의 require(state(21) == Active): state() 갈래 계산 결과 Active 아님 — Governor state() 류(#18 과 같은 꼴)"),
    20: ("IndexERC721.withdrawERC20", "①a", "require(_isApprovedOrOwner(msg.sender, 0)): owner = _tokenOwners 의 값 0x12…, _tokenApprovals[0] = a2, _operatorApprovals 는 빈칸(whole_mapping) → false. 통과하려면 sender 가 owner·approved·operator 중 하나 — sender 와 저장 주소 사이 관계(tv6 IndexERC721.withdrawETH 와 같은 판정)"),
    21: ("MigratableFarmBSC.migrator_withdraw_locked", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 MigratableFarmBSC 와 같은 꼴). 케이스 unsupported(yul)"),
    22: ("PoolConfigurator.deactivateReserve", "⑧", "_checkNoDepositors 의 require(totalATokens == 0): getATokenTotalSupply() 는 케이스가 채운 외부 반환 10(판정 기준 보충 (가) — 입력). 생성기가 이 외부 반환 같음 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv11 PoolConfigurator._checkNoDepositors 와 같은 판정)"),
    23: ("PoolConfigurator.setAssetEModeCategory", "②", "_pool.getEModeCategoryData(categoryId) 반환이 빈칸(nonview_return, tool) → mock 반환을 EModeCategory memory 로 분해하지 못해 revert — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    24: ("Pool.liquidationCall", "③", "validateLiquidationCall 의 require(collateralReserveActive && principalReserveActive): getFlags() 비트 풀기 결과 active 가 아님(_reserves[…].configuration.data 케이스 값) → '2' — 비트 묶음 설정 풀기(앞 묶음 Pool 판정과 같은 꼴, 27-58 한계)"),
    25: ("SpaceMonkey._transfer", "①a", "tokenFromReflection 의 require(rAmount <= _rTotal(20)) 실패 — 저장값끼리의 관계(앞 묶음 SpaceMonkey 판정과 같은 꼴)"),
    26: ("SupplyLogic.executeWithdraw", "①a", "validateWithdraw 의 require(amount <= userBalance): userBalance = 케이스가 채운 외부 반환 scaledBalanceOf 130 × 저장 liquidityIndex(rayMul) — 파라미터 amount 와 계산 값의 관계(판정 기준 보충 (가)). 케이스 unsupported(library_storage_param)"),
    27: ("Timelock.executeTransaction", "⑧", "require(queuedTransactions[txHash]): txHash = keccak256(abi.encode(…)) 지역 값이라 그 칸이 빈칸(local_index, 생성기)이고 sload 85 줄 0(in_case false) — 저장 칸 빈칸(판정 기준 보충 (다), tv12 Timelock.executeTransaction 과 같은 판정). 케이스 unsupported(eth_transfer)"),
    28: ("TransferHelper.safeTransferETH", "②", "to.call{value: 10}: 대상 ETH 잔고가 없어 보내지 못함 → ETH_TRANSFER_FAILED — ETH 보내기(케이스 unsupported eth_transfer, tv3 같은 함수 판정과 같음)"),
    29: ("ValidationLogic.validateRepay", "③", "require(isActive): reserveCache.reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false(파라미터 필드) → '2' — 비트 묶음 설정 풀기(tv10 ValidationLogic.validateBorrow 와 같은 꼴, 27-58 한계)"),
    30: ("VestingVault.deposit", "⑧", "require(msg.sender == _manager().data): _manager() 가 Yul 로 이름 있는 저장 칸을 돌려주는 꼴이라 케이스 밖(sload 70 줄 0, in_case false) — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv11 VestingVault.changeUnvestedMultiplier 와 같은 판정). 케이스 unsupported(yul)"),
    31: ("DepositContract.deposit", "⑧", "require(pubkey.length == 48): pubkey 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv8 StakefishServicesContract.createValidator 와 같은 꼴)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 13 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
