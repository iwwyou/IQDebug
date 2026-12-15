"""tv6(튜닝 묶음 6) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv6.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv5.py(B-2026-12-15-32)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv6.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ACLManager.addRiskAdmin", "⑧", "grantRole → onlyRole(getRoleAdmin(RISK_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기 — 키가 저장값 getRoleAdmin 을 거침)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), tv4 ACLManager.addPoolAdmin 과 같은 꼴)"),
    1: ("AMPTChild._delegate", "⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 0(sload 341 줄 in_case false) → safeSub 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv5 #8 Comp._delegate 와 같은 꼴)"),
    2: ("AccessControlEnumerable.grantRole", "⑧", "super.grantRole → onlyRole(getRoleAdmin(role)) → _checkRole: _roles[getRoleAdmin(role)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), #0 과 같은 꼴)"),
    3: ("AccessControlEnumerable.revokeRole", "⑧", "super.revokeRole → onlyRole(getRoleAdmin(role)) → _checkRole: 같은 call_index 빈칸(생성기)이라 missing role. 저장 칸 빈칸(판정 기준 보충 (다), #0 과 같은 꼴)"),
    4: ("TimeLock.release", "⑧", "반복 0 번째: 시각 검사는 통과(1700000000 ≥ 10 + 30), BEP(address(this)).transfer(msg.sender, 20) 로 자기 자신을 외부 호출 → CitrusToken.transfer 의 require(balances[msg.sender] >= _amount …) 에서 msg.sender = 대상 자신, balances[대상 주소] 가 케이스 밖(sload 48 줄 0, in_case false). 케이스 completeness full 이고 빈칸 목록에도 그 칸이 없다 — 자기 자신 외부 호출이 읽는 저장 칸을 케이스가 표현하지 못함(판정 기준 보충 (다)). 칸 덮음 누락 후보로 따로 적는다"),
    5: ("CompoundLens.getGovProposals", "②", "setProposal 의 governor.proposals(proposalId) 9 값 분해에서 revert: governor a1 은 env mock, proposals() 반환이 빈칸(contract_receiver_return, tool) → mock 반환을 분해하지 못함 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    6: ("Comptroller.liquidateCalculateSeizeTokens", "②", "panic 0x12 at div_(a, b): ratio = div_(numerator, denominator), denominator = priceCollateral × exchangeRateStored() / 1e18. 두 값 모두 빈 외부 반환(contract_receiver_return, tool: oracle.getUnderlyingPrice·CToken(cTokenCollateral).exchangeRateStored)이고 257 줄 0 검사는 통과했으므로 분모 0 은 mock 반환이 정한다 — 판정 기준 보충 (나)"),
    7: ("CumulativeNormalDistribution.getInverseCDF", "①b", "기준점 p = 2^64 − 1 로 범위 검사(p >= ONE_INT) 는 통과, p > HIGH_TAIL 이라 tail(ONE_INT.sub(p)) 안 ABDKMath64x64.div 의 require(y != 0) 에 걸린다 — 고정소수점 라이브러리 안 0 나누기 검사(SafeMath 류, 앞 묶음 ABDK div 판정과 같은 꼴)"),
    8: ("TokenVault.updateAuctionLength", "②", "require(_length >= ISettings(settings).minAuctionLength() && _length <= …maxAuctionLength()): 두 반환이 빈칸(nonview_return, tool) → mock 반환이 범위를 정함 — 판정 기준 보충 (나)"),
    9: ("TokenVault.updateFee", "②", "require(_fee <= ISettings(settings).maxCuratorFee()): 반환이 빈칸(nonview_return, tool) → mock 반환 < 10 — 판정 기준 보충 (나)"),
    10: ("ERC721.safeTransferFrom", "②", "_checkOnERC721Received: to = a2 는 env mock(isContract 의 extcodesize 빈칸 yul_world_read), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert(add(32, reason), …) — 수신자 동작(판정 기준 보충 (나), tv5 #16 과 같은 꼴)"),
    11: ("ERC721.safeTransferFrom", "②", "#10 과 같은 _checkOnERC721Received(erc721/ERC721.sol 344 줄): 수신자 a2 env mock 의 onERC721Received 응답으로 revert — 판정 기준 보충 (나)"),
    12: ("EdenNetwork.setSlotDelegate", "①a", "onlySlotOwner: require(msg.sender == slotOwner(slot)). 기준점이 slotExpiration[10] = 1700000001 로 만료 갈래를 피해 slotOwner = _slotOwner[10] = a3 ≠ sender — sender 와 저장 주소 사이 관계(앞 묶음 _isApprovedOrOwner 판정과 같은 꼴)"),
    13: ("GovernorAlpha.castVoteBySig", "④", "ecrecover(digest, v 10, r, s) 결과 address(0) → invalid signature — 서명 검사(앞 묶음 GovernorAlpha.castVoteBySig 와 같은 판정)"),
    14: ("GovernorAlpha.cancel", "③", "require(state == Active || state == Pending): state() 가 갈래로 상태를 계산하고 기준점이 조기 return 들을 피해 startBlock·endBlock 17999999 < block.number 로 두어 Active·Pending 이 아님 — Governor state() 류(앞 묶음 같은 꼴)"),
    15: ("GovernorBravoDelegate.castVoteInternal", "③", "require(state(proposalId) == Active): 기준점이 state() 의 조기 return 을 피해 endBlock 17999999 < block.number → Active 가 아님 — Governor state() 류"),
    16: ("IndexERC721.withdrawETH", "①a", "require(_isApprovedOrOwner(msg.sender, 0)): owner = _tokenOwners 의 값 0x12…, _tokenApprovals[0] = a1, _operatorApprovals 는 빈칸(whole_mapping) → false. 통과하려면 sender 가 owner·approved·operator 중 하나 — sender 와 저장 주소 사이 관계(앞 묶음 같은 꼴). 케이스 unsupported(eth_transfer)"),
    17: ("MerkleDistributor.claim", "④", "require(MerkleProof.verify(merkleProof, merkleRoot, node)): 증명 해시 사슬이 merkleRoot 와 같아야 한다 — 해시 같음 검사(앞 묶음 해시 같음 판정과 같은 꼴)"),
    18: ("PrimitiveEngine.checkRiskyBalance", "②", "balanceRisky() = risky.staticcall(balanceOf) 결과가 빈칸(lowlevel_result, tool) → actualRisky = mock 반환 < 10 → RiskyBalanceError — 판정 기준 보충 (나)"),
    19: ("PrismProxy.setPendingProxyImplementation", "①a", "require(msg.sender == s.admin): s = proxyStorage()(Yul 로 정한 storage 위치, 케이스 unsupported yul)라 admin 칸이 케이스에 없어 0 — sender 와 저장 주소 사이 관계(칸을 표현 못 함, 앞 묶음 PrismProxy pendingImplementation 판정과 같은 꼴)"),
    20: ("PublishingLogic.createProfile", "⑧", "_validateHandle: vars.handle 이 빈칸(dynamic_bytes, tool)이라 길이 0 → HandleLengthInvalid — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv5 #4 와 같은 꼴). 케이스 unsupported(library_storage_param)"),
    21: ("ReplicationMath.getStableGivenRisky", "①b", "ABDKMath64x64.div 의 require(y != 0): scaleToX64·getInverseCDF 등 고정소수점 연산 안 0 나누기 검사 — SafeMath 류 함수 안 검사(앞 묶음 getStableGivenRisky 판정과 같은 꼴)"),
    22: ("SpaceMonkey._transferToExcluded", "①a", "balanceOf(recipient a2, 제외 아님) → tokenFromReflection(_rOwned[a2] 120): rAmount <= _rTotal(30) 실패 — 저장값끼리의 관계(앞 묶음 SpaceMonkey 판정과 같은 꼴)"),
    23: ("StakefishERC721Wrapper._checkOnERC721Received", "②", "to = a2 env mock, onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), #10 과 같은 꼴)"),
    24: ("VVET9.withdraw", "②", "payable(msg.sender).transfer(wad 10) 실패: 대상 ETH 잔고가 없다 — ETH 보내기(케이스 eth_transfer unsupported, tv5 #28 과 같은 꼴)"),
    25: ("ValidationLogic.validateSetUseReserveAsCollateral", "③", "reserveConfiguration.getFlags() 비트 풀기 결과 isActive = false(data 150) — 비트 묶음 설정 풀기(tv5 #26 과 같은 꼴, 27-58 한계)"),
    26: ("VotingPower.setTokenRegistry", "①a", "onlyOwner: require(msg.sender == app.owner), app = VotingPowerStorage.appStorage()(Yul storage 위치, 케이스 unsupported yul)라 owner 칸이 케이스에 없어 0 — sender 와 저장 주소 사이 관계(칸을 표현 못 함, #19 와 같은 꼴)"),
    27: ("VotingPower.stake", "⑧", "require(app.edenToken.balanceOf(msg.sender) >= amount): app = appStorage()(Yul storage 위치)라 edenToken 칸이 케이스 밖(sload 152 줄 0, in_case false) → 주소 0 호출 → 빈 반환 분해 실패. 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv5 #27 VestingVault 와 같은 꼴). 케이스 unsupported(yul)"),
    28: ("YVaultAssetProxy._deposit", "②", "panic 0x11 at shares − neededShares: neededShares = (19 × 50) / 40 = 23(케이스가 채운 외부 반환), shares = vault.deposit() 반환이 빈칸(nonview_return, tool) → mock 반환 < 23 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 6 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
