"""tv12(튜닝 묶음 12) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(0 부터)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv12.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)–(마),
B-2026-12-15-68 의 ETH 양 판례(eth_transfer unsupported 함수에서 ETH 양과 금액·경로의 관계로 멈춘 것은 ②, (가)는 ETH 양에 적용하지 않음).
make_baseline_labels_tv11.py(B-2026-12-15-66)와 같은 꼴이다. 각 항목 앞 이름은 증거의 함수 이름이다(순서 확인용, 아래 assert).
판례는 최신 labels_*_final(같은 함수가 여러 판이면 가장 새 판)에서만 찾았다.

사용: python make_baseline_labels_tv12.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("ABDKMath64x64.exp", "①b", "exp 의 require(x < 2^70) 는 기준점 x = 2^70 − 1 로 통과하고, exp_2 에 넘긴 값(약 1.44·2^70)이 exp_2 의 같은 꼴 require(x < 2^70) 에 걸린다 — 고정소수점 수학 라이브러리 안의 범위 검사(tv4 같은 함수 판정과 같음)"),
    1: ("ACLManager.addEmergencyAdmin", "⑧", "grantRole → onlyRole(getRoleAdmin(EMERGENCY_ADMIN_ROLE)) → _checkRole: _roles[getRoleAdmin(…)].members[msg.sender] 칸이 빈칸(call_index, 생성기)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), 앞 묶음 ACLManager 와 같은 꼴)"),
    2: ("AMPTChild.delegate", "⑧", "_delegate → _moveDelegates(srcRep = delegates[sender] = a2): numCheckpoints[a2] 가 빈칸(entry_index_written, 생성기)이라 0(sload 349 줄 in_case false) → 'vote amount underflows'. 저장 칸 빈칸(판정 기준 보충 (다), tv11 AMPTChild.delegate 와 같은 판정)"),
    3: ("AMPTChild.delegateBySig", "④", "require(signatory != address(0)): ecrecover 결과 0 — 서명 검사"),
    4: ("ArthPool.redeemAlgorithmicARTH", "①a", "require(arthxOutMin(10) <= arthxAmount): arthxAmount 는 arthAmount 1 과 케이스가 채운 외부 반환(가격, 판정 기준 보충 (가))으로 계산한 값 — 파라미터와 계산 값의 관계(앞 묶음 ArthPool 판정과 같은 꼴)"),
    5: ("BytesLib.toBytes32", "⑧", "_bytes 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(_bytes.length >= _start + 32) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv11 BytesLib 판정과 같은 꼴). 케이스 unsupported(yul)"),
    6: ("BytesLib.toUint16", "⑧", "#5 와 같은 꼴: _bytes 빈칸(dynamic_bytes)이라 길이 0 → require(_bytes.length >= _start + 2) 실패. 케이스 unsupported(yul)"),
    7: ("CToken.borrowFresh", "②", "comptroller.borrowAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 ≠ 0 → BorrowComptrollerRejection — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), tv7 CErc20.borrow 와 같은 꼴)"),
    8: ("ConsiderationInternalView._verifySignatureViaERC1271", "②", "offerer a1(env mock)의 staticcall 결과·returndatasize 가 빈칸(lowlevel_result·yul_world_read, tool) → result ≠ isValidSignature.selector → InvalidSigner — mock 이 정한 외부 반환(판정 기준 보충 (나), tv5 ConsiderationInternalView._verifySignature 와 같은 꼴). 케이스 unsupported(yul)"),
    9: ("Consideration.fulfillBasicOrder", "②", "correctPayableStatus = (route > 1) == (msg.value == 0) 가 거짓 → InvalidMsgValue(0): basicOrderType 이 ETH 를 받는 경로(route ≤ 1)인데 msg.value 0 — eth_transfer unsupported 함수에서 ETH 양과 경로의 관계로 멈춤 → ②(B-2026-12-15-68 ETH 양 판례, 판정 기준 보충 (가)는 ETH 양에 적용하지 않음). 케이스 unsupported(yul·eth_transfer)"),
    10: ("Keep3rV2OracleFactory.current", "⑧", "feeds[_pair].current(...) — 수신자 칸 feeds[_pair] 가 빈칸(local_index, _pair 는 pairFor 해시 계산 지역 값)이라 0 주소(코드 없음) 호출로 revert. 저장 칸 빈칸(t1b Keep3rV2OracleFactory.quote 와 같은 판정)"),
    11: ("MigratableFarmBSC.migrator_stake_for", "②", "retroCatchUp: rewardRate0·rewardsDuration·(n+1) <= balance0 실패. balance0 = rewardsToken0.balanceOf() 반환이 빈칸(contract_receiver_return, tool) → mock 반환 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나), 앞 묶음 MigratableFarmBSC 와 같은 꼴)"),
    12: ("MixOracle.priceMin", "⑧", "require(price <= maxDrift): configs[keccak256(symbol)] 의 ethOracles·usdOracles 칸이 빈칸(call_index, 생성기 — symbol 도 dynamic_bytes 빈칸)이라 두 반복이 돌지 않아 price = MAX_INT > maxDrift 10. price 가 비운 저장 칸에서 나온다 — 저장 칸 빈칸(판정 기준 보충 (다), tv4 MixOracle.priceMax 와 같은 꼴)"),
    13: ("PrimitiveFactory.deploy", "⑧", "riskyDecimals > 18 || riskyDecimals < 6 → DecimalsError: IERC20(risky).decimals() 는 케이스가 채운 외부 반환 40(판정 기준 보충 (가) — 입력). 입력 칸 하나와 상수 범위 비교인데 기준점이 없다 — 생성기가 기준점을 잡지 않은 단일 입력 검사(t1b PrimitiveFactory.deploy 와 같은 판정)"),
    14: ("TimelockController._call", "②", "target.call{value: 20}(data) 의 success 거짓 → 'underlying transaction reverted': 대상 ETH 잔고가 없어 value 를 보내지 못하거나 저수준 호출 결과 빈칸(lowlevel_result, tool) — ETH 보내기·외부 환경(B-2026-12-15-68 ETH 양 판례와 같은 갈래). 케이스 unsupported(eth_transfer)"),
    15: ("TimelockController.executeBatch", "⑧", "require(isOperationReady(id)): id = hashOperationBatch(…) 라 _timestamps[id] 가 빈칸(local_index, 생성기)이고 sload 83 줄 0(in_case false) → 준비 안 됨. 저장 칸 빈칸(판정 기준 보충 (다), tv7 TimelockController.execute 와 같은 꼴). 케이스 unsupported(eth_transfer)"),
    16: ("Timelock.executeTransaction", "⑧", "require(queuedTransactions[txHash]): txHash = keccak256(abi.encode(…)) 지역 값이라 그 칸이 빈칸(local_index, 생성기)이고 sload 104 줄 0(in_case false) — 저장 칸 빈칸(판정 기준 보충 (다), tv7 Timelock.executeTransaction 과 같은 판정). 케이스 unsupported(eth_transfer)"),
    17: ("TestNFT.redeemSet", "⑧", "splitSignature 의 require(sig.length == 65): sig 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다), tv11 TestNFT.recoverSigner 와 같은 꼴). 케이스 unsupported(yul)"),
    18: ("zAuction.acceptBid", "⑧", "ECDSA.recover 의 서명 길이 검사 'invalid signature length': signature 가 빈칸(dynamic_bytes, tool)이라 길이 0 — 서명 값 자체가 아니라 파라미터 칸을 표현하지 못해 멈춤(판정 기준 보충 (다), #17 과 같은 꼴). 케이스 unsupported(yul)"),
    19: ("zAuction.acceptWethBid", "⑧", "#18 과 같은 꼴: signature 빈칸(dynamic_bytes)이라 길이 0 → 'ECDSA: invalid signature length'. 케이스 unsupported(yul)"),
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
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 12 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[1] for v in J.values()).items())))
