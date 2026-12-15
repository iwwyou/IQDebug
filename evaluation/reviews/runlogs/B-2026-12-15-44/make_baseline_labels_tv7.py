"""tv7(튜닝 묶음 7) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv7.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv6.py(B-2026-12-15-38)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv7.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("AMPT._delegate", "⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 0(sload 288 줄 in_case false) → safeSub 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv6 AMPTChild._delegate 와 같은 꼴)"),
    1: ("AnyswapV4Token.transferWithPermit", "④", "require(_verifyEIP712(…) || _verifyPersonalSign(…)): 두 서명 검증(ecrecover)이 모두 target a1 과 다름 — 서명 검사(앞 묶음 permit 판정과 같은 꼴)"),
    2: ("BSB_StakingSoftStakers.getStakersList", "①a", "require(startIndex < endIndex): startIndex 10(규칙 A 고정 index 기본값)·endIndex 3(반복 상한) — 미리 고정한 두 칸의 관계. DECISIONS 27-59 한계에 이름이 오른 BSB getStakersList 꼴(tv3 BSB_StakingSmartStakers 와 같은 판정, 새 결함 종류 아님)"),
    3: ("BSB_StakingStrongStakers.getStakersList", "①a", "#2 와 같은 꼴: startIndex 10·endIndex 3 — 미리 고정한 두 칸의 관계(27-59 기록된 한계)"),
    4: ("BytesLib.toUint128", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 16) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv3 BytesLib.toAddress 와 같은 꼴). 케이스 unsupported(yul)"),
    5: ("CErc20.borrow", "②", "borrowFresh: comptroller.borrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → BorrowComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), t1b CEther.borrow 와 같은 꼴)"),
    6: ("CErc20.doTransferIn", "②", "assembly switch returndatasize(): token.transferFrom 을 받은 mock 의 반환 길이가 0·32 가 아니라 default revert(0,0) — 수신자(mock) 동작(판정 기준 보충 (나), returndatasize 빈칸 yul_world_read, tv2 CErc20._addReserves 의 같은 문장 판정과 같은 꼴). 케이스 unsupported(yul)"),
    7: ("ConsiderationInternalView._applyFulfillment", "①a", "execution.item(offer 쪽 모은 항목)과 considerationItem 의 itemType·token·identifier 가 같지 않아 MismatchedFulfillmentOfferAndConsiderationComponents. 두 항목은 advancedOrders 의 서로 다른 원소 필드 입력이라 통과하려면 그 필드들이 같아야 한다 — 두 입력의 관계(반복 원소 안 필드라 기준점이 잡지 않음, 앞 묶음 Consideration 판정과 같은 꼴). 케이스 unsupported(yul)"),
    8: ("ConsiderationInternal._transferEth", "②", "assembly call(gas(), to, amount 1, …): 대상 ETH 잔고 0 으로 value 를 보내지 못해 EtherTransferGenericFailure — ETH 보내기(케이스 unsupported eth_transfer·yul)"),
    9: ("Consideration.cancel", "①a", "msg.sender != offerer && msg.sender != zone → InvalidCanceller: orders[0].offerer a1·zone a2 가 sender 가 아니다. 통과하려면 sender 가 offerer 나 zone 이어야 한다 — sender 와 입력 주소 사이 관계(반복 원소 안 필드라 기준점이 잡지 않음, 앞 묶음 EdenNetwork·IndexERC721 판정과 같은 꼴). 케이스 unsupported(yul)"),
    10: ("DepositSecurityModule._verifySignatures", "④", "ECDSA.recover 의 ecrecover(msgHash, v, r, s) 결과 address(0) → 'ECDSA: invalid signature' — 서명 검사"),
    11: ("GovernorAlpha.castVote", "③", "_castVote 의 require(state(1) == Active): state() 가 갈래로 상태를 계산하고 기준점이 조기 return 들을 피해 endBlock 17999999 < block.number → Active 가 아님 — Governor state() 류(tv4 GovernorAlpha.castVote 와 같은 꼴)"),
    12: ("GovernorBravoDelegate.castVote", "③", "castVoteInternal 의 require(state(21) == Active): 기준점이 state() 의 조기 return 을 피해 endBlock 17999999 < block.number → Active 가 아님 — Governor state() 류(tv6 GovernorBravoDelegate.castVoteInternal 과 같은 꼴)"),
    13: ("IncentiveController._incentivizeBuy", "①b", "getBuyIncentive 안 SafeMath.sub 의 a − b panic 0x11. 피연산자는 케이스가 채운 외부 반환(getReserves·가격·decimals, 빈칸 0 — 판정 기준 보충 (가))과 저장값 targetPrice 에서 계산한 가격 편차라 입력 산술의 넘침이다(매수 쪽에서 finalDeviation < initialDeviation 이면 denominator = finalDeviation.sub(initialDeviation) 가 넘친다 — 어느 sub 인지는 증거에 줄이 없어 후보로 적음). SafeMath 류 함수 안 암묵 산술(tv5 StakingRewards._retroCatchUp 과 같은 꼴)"),
    14: ("Pool.setUserEMode", "②", "validateHealthFactor: healthFactor < 1e18. calculateUserAccountData 가 쓰는 부채·담보 잔고와 가격(scaledBalanceOf·balanceOf·getAssetPrice)이 모두 빈칸(ireturn_varying_args, tool)이라 mock 반환이 healthFactor 를 정한다(_usersConfig[sender].data = 1 로 reserve 0 을 빌린 상태) — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    15: ("PrimitiveEngine.checkStableBalance", "②", "balanceStable() = stable.staticcall(balanceOf) 결과가 빈칸(lowlevel_result, tool) → actualStable = mock 반환 < 10 → StableBalanceError — 판정 기준 보충 (나)(tv6 checkRiskyBalance 와 같은 꼴)"),
    16: ("PrismProxy.setPendingProxyAdmin", "⑧", "require(msg.sender == s.admin) — s 는 proxyStorage() 의 Yul .slot 저장 위치라 케이스가 표현하지 못함(unsupported yul, sload 104 줄 0, in_case false). 케이스가 표현하지 못하는 칸 때문에 멈춤(tv6 PrismProxy.setPendingProxyImplementation 합의 ⑧ 과 같은 꼴)"),
    17: ("RewardsManager.depositWithPermit", "①b", "_deposit 의 user.amount × pool.accRewardsPerShare / 1e12 − user.rewardTokenDebt 가 panic 0x11: 케이스 저장값(accRewardsPerShare 80, sload 560 줄 in_case true)으로 곱·나눗셈 결과가 rewardTokenDebt 보다 작다. updatePool 은 totalStaked 0 으로 일찍 끝나 env 값이 이 뺄셈에 닿지 않는다 — 저장 입력의 암묵 산술(넘침). 케이스 unsupported(yul)"),
    18: ("SafeToken.safeTransferETH", "②", "to.call{value: 10}: 대상 ETH 잔고 0 으로 보내지 못함 → '!safeTransferETH' — ETH 보내기(케이스 unsupported eth_transfer, tv3 TransferHelper.safeTransferETH 와 같은 꼴)"),
    19: ("SpaceMonkey._transferBothExcluded", "①a", "balanceOf(recipient a2, 제외 아님) → tokenFromReflection(_rOwned[a2] 130): rAmount <= _rTotal(30) 실패 — 저장값끼리의 관계(앞 묶음 SpaceMonkey 판정과 같은 꼴)"),
    20: ("SpaceMonkey._transferStandard", "①a", "#19 와 같은 꼴: tokenFromReflection(_rOwned[a2] 120) 의 rAmount <= _rTotal(30) 실패 — 저장값끼리의 관계"),
    21: ("StakefishERC721Wrapper.safeTransferFrom", "②", "_checkOnERC721Received: to = a2 는 env mock(isContract 의 extcodesize 빈칸 yul_world_read), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), tv6 StakefishERC721Wrapper 와 같은 꼴)"),
    22: ("TimelockController.execute", "⑧", "_beforeCall 의 require(isOperationReady(id)): id = hashOperation(…) 이라 _timestamps[id] 가 빈칸(local_index, 생성기)이고 sload 83 줄 0(in_case false) → 준비 안 됨. 저장 칸 빈칸(판정 기준 보충 (다), t1b Keep3rV2OracleFactory.quote 의 해시 계산 지역 키 판정과 같은 꼴). 케이스 unsupported(eth_transfer)"),
    23: ("Timelock.executeTransaction", "⑧", "require(queuedTransactions[txHash]): txHash = keccak256(abi.encode(…)) 지역 값이라 그 칸이 빈칸(local_index, 생성기)이고 sload 176 줄 0(in_case false) — 저장 칸 빈칸(판정 기준 보충 (다), #22 와 같은 꼴). 케이스 unsupported(eth_transfer)"),
    24: ("ValidationLogic.validateSupply", "③", "reserveCache.reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false(파라미터 필드) — 비트 묶음 설정 풀기(tv4 ValidationLogic.validateWithdraw 와 같은 꼴, 27-58 한계)"),
    25: ("VestingVault.removeGrant", "⑧", "onlyManager 의 require(msg.sender == _manager().data): _manager() 는 Storage.Address 이름 있는 저장 칸(Yul .slot)이라 케이스 밖(sload in_case false, 0) — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv5 VestingVault.withdraw 와 같은 꼴). 케이스 unsupported(yul)"),
    26: ("Vesting.createEntries", "①a", "_createEntry 의 require(entry.unlocked <= entry.amount): _entries[0].unlocked 50 > amount 10. 두 입력 필드의 관계(반복 원소 안 필드라 기준점이 잡지 않음, tv4 Consideration.validate 와 같은 꼴)"),
    27: ("VotingPower._withdraw", "⑧", "require(ss.stakes[voter][token].amount >= tokenAmount): ss = VotingPowerStorage.stakeStorage()(Yul .slot 저장 위치)라 칸이 케이스 밖(sload 347 줄 0, in_case false) — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv6 VotingPower 합의 ⑧ 과 같은 꼴). 케이스 unsupported(yul)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 7 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
