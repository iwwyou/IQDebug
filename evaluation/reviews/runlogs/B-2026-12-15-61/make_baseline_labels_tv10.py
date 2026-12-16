"""tv10(튜닝 묶음 10) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv10.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv9.py(B-2026-12-15-55)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).
판례는 최신 labels_*_final(같은 함수가 여러 판이면 가장 새 판)에서만 찾았다.

사용: python make_baseline_labels_tv10.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ACLManager.removeEmergencyAdmin", "⑧", "revokeRole → onlyRole(getRoleAdmin(EMERGENCY_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), 앞 묶음 ACLManager 와 같은 꼴)"),
    1: ("AToken.transferUnderlyingTo", "②", "SafeERC20 의 require(address(token).isContract()): token = _underlyingAsset a3 에 코드가 없다(extcodehash 빈칸 yul_world_read, tool — 계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무, tv8 Address._functionCallWithValue 와 같은 꼴)"),
    2: ("AniaLottery.checkBuy", "①a", "getLotteryWinner(projectId, msg.sender) 의 require(lotteryWinners[1][index].userAddress == userAddress): index = projectWinnerIndex[1][sender] 0, lotteryWinners[1][0].userAddress a2 ≠ sender — sender 와 저장 주소 사이 관계(index 가 저장값이라 기준점이 잡지 않음, tv6 EdenNetwork.setSlotDelegate 와 같은 꼴)"),
    3: ("AnyswapV4Token.permit", "④", "require(_verifyEIP712(…) || _verifyPersonalSign(…)): ecrecover 결과가 target 과 다름 — 서명 검사"),
    4: ("ArthPool.mintFractionalARTH", "②", "require(_COLLATERAL.balanceOf(this).sub(unclaimedPoolCollateral)…) 의 SafeMath.sub panic 0x11: balanceOf 반환이 빈칸(ireturn_varying_args, tool)이라 mock 반환 0 − 70 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv3 RewardsManager.add 의 mock 반환 넘침 판정과 같은 꼴)"),
    5: ("CEther.doTransferOut", "②", "to.transfer(10): 대상 ETH 잔고가 없어 보내지 못함 — ETH 보내기(케이스 unsupported eth_transfer)"),
    6: ("CToken.repayBorrowFresh", "②", "comptroller.repayBorrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → RepayBorrowComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv9 CEther.repayBorrow 와 같은 꼴)"),
    7: ("ConsiderationInternal._transferERC1155", "⑧", "conduit 이 address(0)·address(1) 이 아니면 revert('Not yet implemented'): conduit 파라미터 a4 이고 기준점이 없다(amount 만 잡음) — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv5 _transferERC20·_transferERC721 과 같은 판정). 케이스 unsupported(yul)"),
    8: ("ConsiderationInternal._transferEthAndFinalize", "②", "etherRemaining = msg.value 0 이라 additionalRecipient.amount > etherRemaining → InsufficientEtherSupplied — 통과하려면 ETH(msg.value)를 보내야 한다(케이스 unsupported eth_transfer, tv5 TokenVault.bid 와 같은 꼴)"),
    9: ("Controller.createCreditLineAllowed", "②", "require(vars.owner == pool): vars.owner 는 assetsFactory.getTokenInfo() 반환인데 빈칸(contract_receiver_return, tool)이라 mock 이 정함 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    10: ("DebtTokenBase.delegationWithSig", "④", "require(delegator == ecrecover(digest, v, r, s)) — 서명 검사"),
    11: ("ERC1155._mintBatch", "②", "_doSafeBatchTransferAcceptanceCheck: to = a1 env mock(isContract 의 extcodesize 빈칸), onERC1155BatchReceived 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), tv8 ERC1155.safeBatchTransferFrom 과 같은 꼴)"),
    12: ("ERC20Permit.permit", "④", "require(signer == owner): ECDSA.recover 결과가 owner 와 다름 — 서명 검사"),
    13: ("ERC20.recoverSigner", "⑧", "require(sig.length == 65): sig 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv2 TestNFT.create splitSignature 와 같은 꼴). 케이스 unsupported(yul)"),
    14: ("EdenToken.receiveWithAuthorization", "④", "validateSig 의 require(recoveredAddress != 0 && recoveredAddress == signer) — 서명 검사"),
    15: ("GovernorBravoDelegate.castVoteBySig", "④", "require(signatory != address(0)): ecrecover 결과 0 — 서명 검사"),
    16: ("MigratableFarmBSC.stakeLocked", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 MigratableFarmBSC 와 같은 꼴)"),
    17: ("Pool.getBorrowIndex", "①b", "기준점이 조기 return(accrualBlockNumber == block.number)을 피해 accrualBlockNumber = 18000001 > block.number 18000000 으로 잡아 CarefulMath.subUInt(blockNumber, accrualBlockNumber) 가 INTEGER_UNDERFLOW(3) → ErrorReporter.check revert '3'. 저장 입력과 상수가 된 블록 번호의 SafeMath 류 함수 안 넘침 검사(tv8 Controller.repayAllowed 의 sub_ 판정과 같은 꼴)"),
    18: ("ReplicationMath.calcInvariant", "①b", "ABDKMath64x64.div 의 require(y != 0): 고정소수점 연산 안의 0 나누기 검사 — SafeMath 류 함수 안 검사(tv3 같은 함수 판정과 같음)"),
    19: ("SpaceMonkey._takeLiquidityReflectAndEmitTransfers", "①a", "tokenFromReflection 의 require(rAmount <= _rTotal(70)) 실패 — 저장값끼리의 관계(앞 묶음 SpaceMonkey 판정과 같은 꼴)"),
    20: ("StakefishERC721Wrapper.mint", "②", "_safeMint → _checkOnERC721Received: 수신자(sender) 쪽 onERC721Received 반환 빈칸(nonview_return)·isContract extcodesize 빈칸 → 응답이 맞지 않아 revert — 수신자 동작(판정 기준 보충 (나), tv8 ERC721._checkOnERC721Received 와 같은 꼴)"),
    21: ("StakingRewardsDual.withdrawLocked", "①a", "반복으로 _lockedStakes[sender][i].kekId == kekId 를 찾는다: 파라미터 kekId 0x11… 이 저장 kekId 어느 것과도 같지 않아 Stake not found — 파라미터와 저장 배열 원소 사이 관계(tv8 StakingRewardsDualV2.migratorWithdrawLocked 와 같은 꼴). 케이스 unsupported(yul)"),
    22: ("StakingRewards.renewIfApplicable", "①b", "crBoostMultiplier() 의 crBoostMaxMultiplier.sub(_MULTIPLIER_BASE): 케이스 crBoostMaxMultiplier 60 < 1e6 → SafeMath.sub panic 0x11. 저장 입력과 상수의 암묵 산술(넘침, tv5 StakingRewards._retroCatchUp 과 같은 꼴)"),
    23: ("ValidationLogic.validateBorrow", "③", "require(vars.isActive): reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false → '2' — 비트 묶음 설정 풀기(tv8 Pool.borrow 의 validateBorrow 와 같은 꼴, 27-58 한계). 케이스 unsupported(library_storage_param)"),
    24: ("betting.doBetting", "①a", "require(matchInfo[matchLength − 1].betEndTime > block.timestamp − 1): 저장값이 상수가 된 시각보다 커야 한다 — 입력과 시각(상수)의 비교(index 가 길이에서 계산돼 기준점이 잡지 않음, tv5 betting.setEndPrice 와 같은 꼴). 케이스 unsupported(eth_transfer)"),
    25: ("TestNFT.safeTransferToken", "①a", "_transfer 의 require(ERC721.ownerOf(10) == from): _owners[10] = a4, from = 파라미터 _seller a2 — 저장 주소와 파라미터 두 입력의 관계"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 10 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
