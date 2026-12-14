"""tv4(튜닝 묶음 4) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv4.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv3.py(B-2026-12-14-37)와 같은 꼴이다. 각 항목 앞 주석은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv4.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ABDKMath64x64.exp", "①b", "exp 의 require(x < 2^70) 는 기준점 x = 2^70 − 1 로 통과하고, exp_2(x·log2(e) >> 128) 에 넘긴 값(약 1.44·2^70)이 exp_2 의 같은 꼴 require(x < 2^70)에 걸린다. 고정소수점 수학 라이브러리 안의 범위 검사(넘침 막기) — SafeMath 류 함수 안 검사(tv3 #22 ABDKMath64x64.div 와 같은 판정, 피연산자는 파라미터 산술, 27-58 한계 범위)"),
    1: ("ABDKMath64x64.inv", "①b", "inv 의 require(x != 0) 는 기준점 x = 1 로 통과하고, result = 2^128 / 1 이 require(result <= MAX_64x64) 에 걸린다. 고정소수점 수학 라이브러리의 넘침 범위 검사 — SafeMath 류 검사(위와 같은 꼴)"),
    2: ("ACLManager.addPoolAdmin", "⑧", "grantRole → onlyRole(getRoleAdmin(role)) → _checkRole: _roles[getRoleAdmin(POOL_ADMIN_ROLE)].members[msg.sender] 칸이 빈칸(call_index, 생성기 — 키가 저장값 getRoleAdmin 을 거침)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), tv3 #0 ACLManager.revokeRole 와 같은 꼴)"),
    3: ("ACLManager.removeBridge", "⑧", "revokeRole → onlyRole(getRoleAdmin(BRIDGE_ROLE)) → _checkRole: 같은 call_index 빈칸(생성기)이라 missing role. 저장 칸 빈칸(판정 기준 보충 (다), 위와 같은 꼴)"),
    4: ("AniaLottery.buy", "②", "require(getUserTicketValue(msg.sender) == pay): getUserTicketValue 는 tokenStaking.hasStakeWithRewards() 반환(빈칸 contract_receiver_return, tool)을 tier 문턱과 비교해 ticket 값을 고른다. mock 반환이 userStake 를 정해 ticket 0 ≠ pay 1 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    5: ("ArthPool.redeemFractionalARTH", "①a", "require(collateralOutMin <= collateralAmount): collateralOutMin 20 은 파라미터, collateralAmount 는 arthAmount 1 과 케이스가 채운 외부 반환(가격·CR, 판정 기준 보충 (가))으로 계산한 값이다. 파라미터와 계산 값의 관계(ArthPool·Payments 판례와 같은 꼴)"),
    6: ("CDaiDelegate._becomeImplementation", "⑧", "abi.decode(data, (address, address)): data 가 빈칸(dynamic_bytes, tool)이라 길이 0 → decode revert — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다))"),
    7: ("CToken.transferFrom", "②", "comptroller.transferAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → TransferComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv3 #7 liquidateBorrowAllowed 와 같은 꼴)"),
    8: ("Comptroller._become", "②", "require(msg.sender == unitroller.admin()): admin() 반환이 빈칸(contract_receiver_return, tool) → mock 반환이 sender 가 아님 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    9: ("ConsiderationInternal._validateOrderAndUpdateStatus", "①a", "numerator < denominator && _doesNotSupportPartialFills(FULL_OPEN) → PartialFillsNotEnabledForOrder. 통과하려면 numerator == denominator(앞 검사 numerator ≤ denominator 와 함께) — 두 입력의 관계(tv3 #11 같은 함수와 같은 판정). 케이스 unsupported(yul)"),
    10: ("Consideration.matchAdvancedOrders", "①a", "_verifyTime(startTime 10, endTime 20, revertOnInvalid true): block.timestamp 1700000000 이 [startTime, endTime) 밖이라 InvalidTime. 입력과 상수가 된 시각의 비교(반복 원소 advancedOrders[i] 안 필드라 기준점이 잡지 않음). 케이스 unsupported(yul·eth_transfer)"),
    11: ("Consideration.validate", "①a", "_assertConsiderationLengthIsNotLessThanOriginalConsiderationLength: consideration 길이 3 < totalOriginalConsiderationItems 40 → MissingOriginalConsiderationItems. 배열 길이 입력과 필드 입력의 관계. 케이스 unsupported(yul)"),
    12: ("ERC1155PresetMinterPauser.mint", "②", "_doSafeTransferAcceptanceCheck: to = a1 은 env mock(extcodesize 빈칸 yul_world_read), onERC1155Received 반환 빈칸(nonview_return) → mock 응답이 selector 가 아니라 revert — 수신자 동작(판정 기준 보충 (나), t1b ERC721.safeTransferFrom 과 같은 꼴)"),
    13: ("ERC1155.safeTransferFrom", "②", "_doSafeTransferAcceptanceCheck: to = a2 env mock, onERC1155Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), 위와 같은 꼴)"),
    14: ("GovernorAlpha.castVote", "③", "require(state(1) == Active): state() 가 갈래로 상태를 계산하고 기준점이 조기 return 들을 피해 endBlock 17999999 < block.number → Active 가 아님 — Governor state() 류(tv3 #14 GovernorAlpha._castVote 와 같은 꼴)"),
    15: ("MerkleDistributor.updateMerkleRoot", "⑧", "require(_updaterVotes[sender][21] == 0): 케이스가 그 칸에 0x13… 을 놓았다. 키 distributionNumber = distributionCount + 1 은 지역 값이라 생성기가 구체 키 [21] 칸은 만들었지만 그 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv3 #17 isUpgraded 와 같은 판정)"),
    16: ("MigratableFarmBSC.sync", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv3 #16 같은 꼴)"),
    17: ("MixOracle.priceMax", "⑧", "require(price >= minDrift): configs[keccak256(symbol)] 의 ethOracles·usdOracles 칸이 빈칸(call_index, 생성기 — symbol 도 dynamic_bytes 빈칸)이라 두 반복이 돌지 않아 price 0 < minDrift 20. price 가 비운 저장 칸에서 나온다 — 저장 칸 빈칸(판정 기준 보충 (다))"),
    18: ("Pool.dropReserve", "⑧", "validateDropReserve 의 require(IERC20(stableDebtTokenAddress).totalSupply() == 0): 케이스가 채운 외부 반환 130(판정 기준 보충 (가) — 입력)이 0 이 아니다. 생성기가 callee 안 외부 반환 같음 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv3 #17 과 같은 판정)"),
    19: ("SupplyLogic.executeSupply", "③", "validateSupply 의 getFlags() 비트 풀기 결과 isActive = false(reserves[a1].configuration.data = 30) — 비트 묶음 설정 풀기(tv3 #20·#21 validateRepay·validateSwapRateMode 와 같은 꼴, 27-58 한계). 케이스 unsupported(library_storage_param)"),
    20: ("Tribe._delegate", "⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 srcRep 쪽 0 → srcRepOld 0 → sub96(0, 10) 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv3 #9 Comp._delegate 와 같은 꼴)"),
    21: ("ValidationLogic.validateWithdraw", "③", "getFlags() 비트 풀기 결과 isActive = false(reserveCache.reserveConfiguration.data 파라미터 필드) — 비트 묶음 설정 풀기(위와 같은 꼴, 27-58 한계)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 4 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
