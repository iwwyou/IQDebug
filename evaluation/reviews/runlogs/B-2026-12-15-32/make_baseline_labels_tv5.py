"""tv5(튜닝 묶음 5) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv5.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv4.py(B-2026-12-15-08)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv5.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("AOC_ERC20.initialize", "⑧", "modifier initializer 의 require(_initializing ? _isConstructor() : !_initialized): 케이스가 _initializing·_initialized 를 모두 true 로 두었고(sload 0x101) 기준점이 없다. _initializing 참 갈래는 _isConstructor()(자기 주소 extcodesize, 빈칸 yul_world_read tool — 배포 뒤라 늘 코드 있음)라 거짓. 통과하려면 두 저장 칸을 false 로 두면 된다 — 생성기가 기준점을 잡지 않은 저장 입력 검사(tv3 #17·tv4 #15 와 같은 판정)"),
    1: ("AToken.permit", "④", "require(owner == ecrecover(digest, v, r, s)): 서명 검사"),
    2: ("ArthLendingAMO.creamWithdraw_ARTH", "②", "require(crARTH.redeemUnderlying(ARTH_amount) == 0): 반환이 빈칸(nonview_return, tool) → mock 반환 ≠ 0 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    3: ("BSB_StakingSoftStakers.deposit", "③", "require(getRewardsLeft() > 0): getRewardsLeft 는 holders 를 돌며 getPendingRewards 를 더하고 totalRewards(상수 5e22) > totalClaimedRewards + totalPending 일 때만 남은 값을 준다. 기준점이 SafeMath.sub 의 assert(b <= a) 경계로 totalClaimedRewards = 5e22 를 골라 남은 값 0. 저장값을 조합해 상태를 계산하는 함수(반복 합)의 결과에 달린 검사"),
    4: ("BytesLib.slice", "⑧", "require(_bytes.length >= _start + _length): _bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 < 30 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv4 #6 과 같은 꼴). 케이스 unsupported(yul)"),
    5: ("CErc20Delegator.allowance", "⑧", "delegateToViewImplementation: address(this).staticcall 결과가 빈칸(lowlevel_result, tool), 그 안에서 읽는 implementation 칸이 케이스 밖(sload 0, in_case false) → delegatecall 대상 0 → 빈 반환 → abi.decode(data, (uint)) revert. 케이스가 표현하지 못하는 칸(자기 자신 저수준 호출 안 저장 칸, 판정 기준 보충 (다), 앞 묶음 CErc20Delegator 판정과 같은 꼴). 케이스 unsupported(yul)"),
    6: ("CToken.mintFresh", "②", "comptroller.mintAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → MintComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv4 #7 같은 꼴)"),
    7: ("Comp.delegateBySig", "④", "signatory = ecrecover(digest, v, r, s) 가 0 → invalid signature. 서명 검사"),
    8: ("Comp._delegate", "⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 0 → srcRepOld 0 → sub96(0, 10) 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv4 #20 Tribe._delegate 와 같은 꼴)"),
    9: ("ConfiguratorLogic._initTokenWithProxy", "②", "new 로 만든 프록시의 initialize(implementation = a1) 안에서 'Cannot set a proxy implementation to a non-contract address': a1 에 코드가 없다(계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무, 앞 묶음 require(Address.isContract(asset)) 판정과 같은 꼴). 되돌림이 만든 컨트랙트 안이라 증거의 원문 자리(revert_location)는 없다"),
    10: ("ConsiderationInternalView._verifySignature", "②", "signature 가 빈칸(dynamic_bytes, tool)이라 길이 0 → _verifySignatureViaERC1271: offerer a1(env mock) staticcall 결과·returndatasize 가 빈칸(lowlevel_result·yul_world_read, tool) → result ≠ isValidSignature.selector → InvalidSigner. 멈춘 검사는 mock 이 정한 외부 반환(판정 기준 보충 (나)). 케이스 unsupported(yul)"),
    11: ("ConsiderationInternal._transferERC20", "⑧", "conduit == address(0) / address(1) 이 아니면 revert('Not yet implemented'): conduit 파라미터 a4 이고 기준점이 없다(amount 만 잡음). 생성기가 기준점을 잡지 않은 단일 입력 검사(tv3 #17·tv4 #15 와 같은 판정). 케이스 unsupported(yul)"),
    12: ("ConsiderationInternal._transferERC721", "⑧", "amount == 1 은 기준점으로 통과, conduit == address(0) / address(1) 이 아니면 revert('Not yet implemented'): conduit a4, 기준점 없음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(위와 같은 꼴). 케이스 unsupported(yul)"),
    13: ("Consideration.fulfillAvailableAdvancedOrders", "⑥", "_applyCriteriaResolvers: criteriaResolvers[0].orderIndex 730 >= advancedOrders.length 3 → OrderCriteriaResolverOutOfRange. orderIndex 는 advancedOrders 의 index 라 index 범위 검사(반복 원소 안 필드라 기준점이 잡지 않음). 케이스 unsupported(yul·eth_transfer)"),
    14: ("Controller.whitelistLender", "②", "assert(poolI._lend(...) == 0) panic 0x01: _lend() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    15: ("ECDSA.recover", "⑧", "signature.length != 65 → revert: signature 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다)). 케이스 unsupported(yul)"),
    16: ("ERC1155._mint", "②", "_doSafeTransferAcceptanceCheck: account = a1 은 env mock(isContract 의 extcodesize 빈칸 yul_world_read), onERC1155Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), tv4 #12·#13 과 같은 꼴)"),
    17: ("ERC20Permit.permit", "④", "require(owner == ecrecover(digest, v, r, s)): 서명 검사"),
    18: ("TokenVault.bid", "②", "require(msg.value >= livePrice * increase / 1000): msg.value 0(케이스 eth_transfer unsupported), increase 는 minBidIncrease() 빈칸(nonview_return) mock 반환 + 1000. 통과하려면 ETH(msg.value)를 보내야 한다 — ETH·외부 환경"),
    19: ("MigratableFarmBSC._stake", "②", "updateReward → retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv4 #16 같은 꼴)"),
    20: ("MigratableFarmBSC._stakeLocked", "②", "위와 같은 retroCatchUp 검사, balance0 = rewardsToken0.balanceOf() 빈칸(contract_receiver_return, tool) mock 반환 — 판정 기준 보충 (나)"),
    21: ("Pool.repayBehalf", "②", "repayInternal 의 require(allowed == 0): repayAllowed → controller.repayAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    22: ("Pool.backUnbacked", "②", "SafeERC20.callOptionalReturn 의 require(address(token).isContract()): token = asset a1 에 코드가 없다(extcodehash 빈칸 yul_world_read, tool — 계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무, 앞 묶음 같은 꼴)"),
    23: ("StakingRewards._retroCatchUp", "①b", "crBoostMultiplier() 의 crBoostMaxMultiplier.sub(_MULTIPLIER_BASE): 케이스 crBoostMaxMultiplier 60 < 1e6 → SafeMath.sub 의 a − b panic 0x11. 저장 입력과 상수의 암묵 산술(넘침), getGlobalCollateralRatio 70 은 케이스가 채운 외부 반환(판정 기준 보충 (가))이고 이 뺄셈과 무관"),
    24: ("Tribe.delegate", "⑧", "_delegate → _moveDelegates(srcRep = delegates[sender] = a2): numCheckpoints[a2] 가 빈칸(entry_index_written, 생성기)이라 0 → sub96(0, 10) 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv4 #20 과 같은 꼴)"),
    25: ("Tribe.permit", "④", "signatory = ecrecover(digest, v, r, s) 가 0 → invalid signature. 서명 검사"),
    26: ("ValidationLogic.validateRebalanceStableBorrowRate", "③", "reserveCache.reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false — 비트 묶음 설정 풀기(tv4 #19·#21 과 같은 꼴, 27-58 한계). 케이스 unsupported(library_storage_param, reserve 는 storage_ref_no_location 빈칸)"),
    27: ("VestingVault.withdraw", "⑧", "require(unassigned.data >= _amount): unassigned 는 Storage.Uint256 이름 있는 저장 칸(_unassigned(), Yul .slot) — 케이스 밖이라 0(sload in_case false) < 10. 케이스가 표현하지 못하는 칸(판정 기준 보충 (다)). 케이스 unsupported(yul)"),
    28: ("betting.claim", "②", "payable(msg.sender).transfer(userBalance) 실패: 컨트랙트 ETH 잔고가 없다 — ETH 보내기(케이스 eth_transfer unsupported)"),
    29: ("betting.setEndPrice", "①a", "require(endTime > block.timestamp − 1 && endTime < block.timestamp + 1): matchInfo[matchLength − 1].endTime(= matchInfo[2].endTime 160)이 상수가 된 시각 1700000000 과 같아야 한다. 입력과 상수가 된 시각의 비교(index 가 길이에서 계산돼 기준점이 잡지 않음, tv4 #10 과 같은 판정)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 5 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
