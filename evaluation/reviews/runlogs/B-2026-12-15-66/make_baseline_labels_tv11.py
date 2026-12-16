"""tv11(튜닝 묶음 11) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv11.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마).
make_baseline_labels_tv10.py(B-2026-12-15-61)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).
판례는 최신 labels_*_final(같은 함수가 여러 판이면 가장 새 판)에서만 찾았다.

사용: python make_baseline_labels_tv11.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ACLManager.removePoolAdmin", "⑧", "revokeRole → onlyRole(getRoleAdmin(POOL_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), 앞 묶음 ACLManager 와 같은 꼴)"),
    1: ("AMPTChild._delegate", "⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 0(sload 349 줄 in_case false) → safeSub 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv6 AMPTChild._delegate 와 같은 판정)"),
    2: ("AMPTChild.delegate", "⑧", "_delegate → _moveDelegates(srcRep = delegates[sender] = a2): numCheckpoints[a2] 가 빈칸(entry_index_written, 생성기)이라 0(sload 341 줄 in_case false) → 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv5 Tribe.delegate 와 같은 꼴)"),
    3: ("BytesLib.toUint64", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 8) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv8 BytesLib.toUint96 과 같은 꼴). 케이스 unsupported(yul)"),
    4: ("BytesLib.toUint8", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 1) 실패 — 파라미터 칸을 표현하지 못함(#3 과 같은 꼴). 케이스 unsupported(yul)"),
    5: ("CEther.redeemUnderlying", "②", "redeemFresh: comptroller.redeemAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → RedeemComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv9 CEther.repayBorrow 와 같은 꼴). 케이스 unsupported(eth_transfer)"),
    6: ("Comp.delegate", "⑧", "_delegate → _moveDelegates(srcRep = delegates[sender] = a2): numCheckpoints[a2] 가 빈칸(entry_index_written, 생성기)이라 0(sload 247 줄 in_case false) → sub96 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), #2 와 같은 꼴)"),
    7: ("Comptroller.exitMarket", "②", "cToken.getAccountSnapshot() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 oErr != 0 → getAccountSnapshot failed — 빈 외부 반환을 mock 이 정함(tv2 ComptrollerG7.exitMarket 과 같은 판정)"),
    8: ("ConfiguratorLogic.initReserve", "②", "_initTokenWithProxy: new 로 만든 프록시의 initialize(implementation = input.aTokenImpl a2) 안에서 'Cannot set a proxy implementation to a non-contract address': a2 에 코드가 없다(계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무, tv5 ConfiguratorLogic._initTokenWithProxy 와 같은 판정). 되돌림이 만든 컨트랙트 안이라 원문 위치 없음, 새 하네스 판의 라이브러리 감싸개 길로 실행"),
    9: ("DepositSecurityModule._verifySignatures", "④", "ECDSA.recover 의 ecrecover 결과 address(0) → 'ECDSA: invalid signature' — 서명 검사(tv7 같은 함수 판정과 같음)"),
    10: ("ERC721.safeTransferFrom", "②", "_checkOnERC721Received: to = a2 env mock(isContract 의 extcodesize 빈칸), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), 앞 묶음 ERC721 판정과 같은 꼴)"),
    11: ("EdenToken._validateSignedData", "④", "require(recoveredAddress != 0 && recoveredAddress == signer) — 서명 검사(tv10 EdenToken.receiveWithAuthorization 과 같은 검사)"),
    12: ("Escrow.withdraw", "①a", "Address.sendValue 의 require(address(this).balance >= amount): 케이스가 대상 ETH 잔고를 10 으로 놓았고(context address(this).balance, 하네스 target_balance_set 10 — 판정 기준 보충 (가)의 케이스 입력) amount = _deposits[a1] 20 이다. 케이스가 채운 두 값(잔고·저장 예치금)의 관계라 ①a — 잔고를 놓지 않아 0 이던 앞 묶음의 ETH 보내기 ② 판례와 갈린다. 케이스 unsupported(eth_transfer)"),
    13: ("GovernorBravoDelegate.execute", "②", "timelock.executeTransaction{value: proposal.values[i]}: 대상 ETH 잔고가 없어 value 를 보내지 못하거나 mock 호출 실패 — ETH·외부 환경(t1b GovernorAlpha.execute 와 같은 꼴). 케이스 unsupported(eth_transfer)"),
    14: ("MigratableFarmBSC.stake", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 MigratableFarmBSC 와 같은 꼴)"),
    15: ("PoolConfigurator._checkNoDepositors", "⑧", "require(totalATokens == 0): totalATokens = getATokenTotalSupply() 는 케이스가 채운 외부 반환 10(판정 기준 보충 (가) — 입력)이다. 생성기가 이 외부 반환 같음 검사를 기준점으로 맞추지 않음 — 생성기가 기준점을 잡지 않은 단일 입력 검사(tv4 Pool.dropReserve·tv9 CompoundLens.getAccountLimits 와 같은 꼴)"),
    16: ("Pool.deposit", "③", "executeSupply → validateSupply 의 getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 40) → '2' — 비트 묶음 설정 풀기(tv8 Pool.borrow 와 같은 꼴, 27-58 한계)"),
    17: ("Pool.supply", "③", "#16 과 같은 꼴: validateSupply 의 getFlags() 비트 풀기 결과 isActive = false(configuration.data = 40) → '2'"),
    18: ("StakefishERC721Wrapper.safeTransferFrom", "②", "_checkOnERC721Received: to = a2 env mock(isContract 의 extcodesize 빈칸), onERC721Received 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(판정 기준 보충 (나), tv10 StakefishERC721Wrapper.mint 와 같은 꼴)"),
    19: ("VestingVault.changeUnvestedMultiplier", "⑧", "require(msg.sender == _timelock().data): _timelock() 이 Yul 로 이름 있는 저장 칸(Storage.addressPtr)을 돌려주는 꼴이라 케이스 밖(sload 77 줄 0, in_case false) — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다), tv9 Governable 판정과 같은 꼴). 케이스 unsupported(yul)"),
    20: ("YVaultAssetProxy._deposit", "②", "panic 0x11 at localShares + shares − neededShares: shares = vault.deposit() 반환이 빈칸(nonview_return, tool) → mock 반환이 작아 넘침 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv6 같은 함수 판정과 같음)"),
    21: ("TestNFT.recoverSigner", "⑧", "require(sig.length == 65): sig 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv10 ERC20.recoverSigner 와 같은 꼴). 케이스 unsupported(yul)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 11 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
