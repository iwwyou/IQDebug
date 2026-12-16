"""tv9(튜닝 묶음 9) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv9.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv8.py(B-2026-12-15-50)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).

사용: python make_baseline_labels_tv9.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("AccessControl.grantRole", "⑧", "onlyRole(getRoleAdmin(role)) → _checkRole: _roles[getRoleAdmin(role)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), tv8 AccessControl.grantRole 과 같은 판정)"),
    1: ("ArthPool.borrow", "⑧", "onlyAMOS 의 require(hasRole(_AMO_ROLE, _msgSender())): _roles[_AMO_ROLE].members[_msgSender()] 칸이 빈칸(call_index, 생성기 — 키가 _msgSender() 호출을 거침)이라 sload 0 → forbidden. 저장 칸 빈칸(판정 기준 보충 (다), #0 과 같은 꼴)"),
    2: ("Asset.markAsRedeemed", "⑧", "ownerOf(tokenId) 의 require(owner != address(0)): 지역변수 owner = _owners[10] 인데 케이스에 _owners[tokenId] 칸이 없고(sload ERC721.sol 34 줄 0, in_case false), 대신 Ownable 의 상태변수 owner(slot 8) 칸이 a1 로 들어 있다. completeness full·빈칸 0 — 칸 도출이 상속 상태변수와 같은 이름의 callee 지역변수에 가려 읽는 칸을 빠뜨린 것으로 보인다(새 결함 종류 후보, 교환 뒤 따로 보고). 멈춤은 케이스가 그 칸을 갖지 못한 탓이라 저장 칸 누락(판정 기준 보충 (다), tv6 TimeLock.release 의 '케이스 full 인데 칸 없음' 판정과 같은 꼴)"),
    3: ("CErc20Delegator.balanceOf", "⑧", "delegateToViewImplementation: address(this).staticcall 결과가 빈칸(lowlevel_result, tool), 그 안에서 읽는 implementation 칸이 케이스 밖(sload 438 줄 0, in_case false) → 빈 반환 → abi.decode(data, (uint)) revert. 케이스가 표현하지 못하는 칸(자기 자신 저수준 호출 안 저장 칸, 판정 기준 보충 (다), tv8 CErc20Delegator.borrowRatePerBlock 과 같은 판정). 케이스 unsupported(yul)"),
    4: ("CEther.repayBorrow", "②", "repayBorrowFresh: comptroller.repayBorrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → RepayBorrowComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv8 CEther.mint 와 같은 꼴)"),
    5: ("CompoundLens.getAccountLimits", "⑧", "require(errorCode == 0): errorCode = comptroller.getAccountLiquidity()[0] 은 케이스가 채운 외부 반환 10(판정 기준 보충 (가) — 입력)이다. 생성기가 이 외부 반환 같음 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv4 Pool.dropReserve 와 같은 꼴)"),
    6: ("ConsiderationInternal._callProxy", "①a", "ProxyInterface(proxy).implementation() != _REQUIRED_PROXY_IMPLEMENTATION: 왼쪽은 케이스가 채운 외부 반환 a5(판정 기준 보충 (가) — 입력, mock 이 그대로 돌려줌 sload 0x10005), 오른쪽은 저장 입력 a4 — 두 입력의 관계"),
    7: ("ConsiderationPure._assertValidBasicOrderParameterOffsets", "⑦", "assembly 로 calldataload(0x04)==0x20·calldataload(0x224)==0x240 등 원래 외부 입구 fulfillBasicOrder 의 calldata 배치를 검사한다. internal 대상이라 하네스 감싸개로 부르므로 calldata 배치가 달라 거짓 — 원인은 입력이 아니라 하네스의 호출 방식이다(t1b ConsiderationInternal._prepareBasicFulfillmentFromCalldata 와 같은 검사·같은 판정)"),
    8: ("DepositSecurityModule.depositBufferedEther", "①a", "require(depositRoot == onchainDepositRoot): depositRoot 는 파라미터 0x11…, onchainDepositRoot 는 케이스가 채운 외부 반환 get_deposit_root() 0x1a…(판정 기준 보충 (가) — 입력) — 두 입력의 관계"),
    9: ("Genesis._distributeToUniswapPair", "②", "_ROUTER.addLiquidityETH{value: amount 10}: 대상 ETH 잔고가 없어 value 를 보내지 못함 — ETH 보내기(케이스 unsupported eth_transfer, tv8 Genesis._distributeToWETHPool 과 같은 꼴)"),
    10: ("Governable.claimGovernance", "⑧", "require(msg.sender == _pendingGovernor()): _pendingGovernor() 가 assembly sload(pendingGovernorPosition)(Yul 로 읽는 이름 있는 저장 칸)라 케이스 밖(sload 73 줄 0, in_case false) — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv8 MixOracle onlyGovernor 판정과 같은 꼴). 케이스 unsupported(yul)"),
    11: ("Governable.transferGovernance", "⑧", "onlyGovernor 의 require(isGovernor()): _governor() 가 assembly sload(governorPosition)라 케이스 밖(sload 59 줄 0, in_case false) → msg.sender 와 같지 않음 — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), #10 과 같은 꼴). 케이스 unsupported(yul)"),
    12: ("IncentiveController.getBuyIncentive", "①b", "SafeMath.sub 의 a − b panic 0x11: 피연산자는 케이스가 채운 외부 반환(getReserves·가격·decimals, 판정 기준 보충 (가))과 저장값 targetPrice 에서 계산한 가격 편차라 입력 산술의 넘침(tv7 IncentiveController._incentivizeBuy 와 같은 꼴)"),
    13: ("MigratableFarmBSC.getReward", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 MigratableFarmBSC 와 같은 꼴)"),
    14: ("Payments.claimAllAvailableTokens", "①a", "require(claimableAmount > 0): claimableBalance(10) 은 stopTime 80 < block.timestamp 라 elapsedTime = stopTime − startTime = 30 s, elapsedDays 0 < cliffDurationInDays 110 → 0. 저장 일정 칸들과 시각(상수) 사이 관계(tv3 Payments.claimAvailableTokenAmounts 의 elapsedDays < cliff 판정과 같은 꼴)"),
    15: ("PrimitiveEngine.create", "①a", "if (cal.lastTimestamp > cal.maturity) revert PoolExpiredError: lastTimestamp = block.timestamp 1700000000, maturity = 파라미터 10 — 입력과 시각(상수)의 비교"),
    16: ("PrimitiveEngine.deposit", "②", "checkRiskyBalance: balanceRisky() = risky.staticcall(balanceOf) 결과가 빈칸(lowlevel_result, tool) → actualRisky = mock 반환 < 기대값 → RiskyBalanceError — 판정 기준 보충 (나)(tv6 PrimitiveEngine.checkRiskyBalance 와 같은 꼴)"),
    17: ("MooMonsterTimelock.setPendingAdmin", "⑧", "if (admin_initialized) 의 require(msg.sender == address(this)): 생성기는 else 갈래의 require(msg.sender == admin) 을 기준점으로 잡아 admin = sender 로 맞췄지만 갈래를 정하는 bool 칸 admin_initialized 는 true(반대쪽)로 두었다. 그래서 대상 자신만 부를 수 있는 갈래로 들어가 멈춤 — 생성기가 기준점을 반대쪽에 잡은 단일 입력 검사(tv2 AniaLottery.lotteryDraw 판정과 같은 꼴)"),
    18: ("UniswapV2Pair.swap", "①b", "require(balance0Adjusted − balance1Adjusted >= …) 의 뺄셈이 panic 0x11: balance0·balance1 은 케이스가 채운 외부 반환 60·70(판정 기준 보충 (가) — 입력)이라 59898 − 69898 이 넘침 — 입력 산술의 암묵 넘침(원문 K 검사가 곱 대신 뺄셈인 소스 그대로)"),
    19: ("TestNFT.createFromERC20", "⑧", "_safeMint → _mint 의 require(!_exists(tokenId)): tokenId = _currentTokenId 20 + 1 = 21 이고 케이스가 _owners[21] 칸에 a3 을 놓았다. 생성기가 구체 키 [21] 칸은 만들었지만 그 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv4 MerkleDistributor.updateMerkleRoot 와 같은 꼴)"),
    20: ("zAuctionAccountant.Withdraw", "②", "payable(msg.sender).transfer(10): 대상 ETH 잔고가 없어 보내지 못함 — ETH 보내기(케이스 unsupported eth_transfer)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 9 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
