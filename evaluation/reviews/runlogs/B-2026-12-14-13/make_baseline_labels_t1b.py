"""t1b 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(#i)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_t1b.json 을 만든다.

사용: python make_baseline_labels_t1b.py <evidence.json> <출력>
"""
import json
import sys

J = {
    0: ("④", "ecrecover(digest, v 20, r, s) 결과 address(0) → invalid signature — 서명 검사"),
    1: ("⑧", "depositData 는 빈칸(dynamic_bytes: 동적 bytes 입력 형식 없음)이라 빈 bytes → 104 줄 abi.decode(depositData, (uint256)) 가 디코드 실패로 revert. 검사문이 아니라 표현 못 하는 입력 칸 때문"),
    2: ("①a", "onlyRole(getRoleAdmin(role)) → _checkRole: _roles[adminRole].members[msg.sender] 가 false. adminRole 은 _roles[role].adminRole(저장값, 0) 이고 그 칸은 생성기가 call_index 로 비웠다 — sender 와 역할 구성원 저장값 사이 관계"),
    3: ("①a", "arthOutMin(20) <= arthAmountD18 실패: arthAmountD18 = calcMintAlgorithmicARTH(getARTHXPrice 40(케이스 외부 반환), arthxAmountD18 10)·(1e6 − mintingFee 30)/1e6 = 0. 통과하려면 arthOutMin ≤ price·amount/1e6·… — 산술을 거친 입력끼리 관계(PrimitiveEngine.allocate 와 같은 꼴)"),
    4: ("⑧", "modifier onlyIfActive → _isActive 52 줄 require(creditLines[0].isClosed == false): 케이스가 isClosed = true 로 두었고 기준점(centers)이 없다 — 입력 칸 하나와 상수 비교인데 생성기가 이 검사(modifier 안 internal 함수)를 기준점으로 잡지 않음"),
    5: ("②", "583 줄 comptroller.borrowAllowed() 반환이 빈칸(contract_receiver_return)이라 mock 기본 반환 → allowed != 0 → BorrowComptrollerRejection — mock 이 정한 외부 반환값(CToken.seizeInternal 과 같은 꼴)"),
    6: ("②", "70 줄 comptroller.transferAllowed() 반환이 빈칸(contract_receiver_return)이라 mock 기본 반환 → allowed != 0 → TransferComptrollerRejection — mock 이 정한 외부 반환값"),
    7: ("②", "_doSafeBatchTransferAcceptanceCheck: to 가 mock 코드 주소라 isContract 참, onERC1155BatchReceived 반환이 빈칸(nonview_return) → mock 응답이 selector 가 아니거나 호출 실패로 revert — 외부 환경(mock)"),
    8: ("②", "#7 과 같은 문장: IERC1155Receiver(to).onERC1155BatchReceived 반환 빈칸(nonview_return) → mock 응답으로 revert — 외부 환경(mock)"),
    9: ("①a", "require(_isApprovedOrOwner(msg.sender, tokenId)): owner = _owners[10] = a3, _tokenApprovals[10] = a4, _operatorApprovals 는 빈칸(whole_mapping) → false. 통과하려면 sender 가 owner·approved·operator 중 하나 — sender 와 저장 주소 사이 관계"),
    10: ("①a", "#9 와 같은 검사(lib/ERC721.sol 183 줄): sender ≠ owner a3·approved a4, operator 칸 빈칸 — sender 와 저장 주소 사이 관계"),
    11: ("①a", "transferFrom 158 줄 _isApprovedOrOwner: sender ≠ owner a3·approved a4, operator 칸 빈칸 — sender 와 저장 주소 사이 관계"),
    12: ("②", "state() == Queued 는 통과한 뒤 208 줄 timelock.executeTransaction{value: proposal.values[i] (20)} — 대상 ETH 잔고·msg.value 0 으로 value 를 보내지 못하거나 mock 호출 실패 — ETH·외부 환경(케이스 unsupported)"),
    13: ("④", "ecrecover(digest, v 10, r, s) 결과 address(0) → GovernorAlpha: invalid signature — 서명 검사"),
    14: ("②", "#12 와 같은 꼴(206 줄): timelock.executeTransaction{value: values[i]} — ETH·외부 환경(케이스 unsupported)"),
    15: ("②", "429 줄 feeds[_pair].quote(): _pair 는 pairForSushi 의 keccak 계산 주소라 feeds[_pair] 칸이 빈칸(local_index) → address(0) → 코드 없는 주소 호출에서 revert — 외부 호출 수신자(외부 환경)"),
    16: ("①a", "stopTime 0 → block.timestamp(1700000000) 로 바뀐 뒤 stopTime < startTime(30) + paymentDurationInSecs(40) 실패 — 입력과 시각(상수) 사이 관계"),
    17: ("②", "getBorrowIndex 191 줄 controller.interestRateModel().getBorrowRate(): interestRateModel() 반환이 빈칸(contract_receiver_return) → mock 기본 반환 주소로 getBorrowRate 호출이 revert — mock 이 정한 외부 반환값"),
    18: ("③", "validateRepay 의 getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 50) — 저장값을 조합해 상태를 계산하는 함수(BorrowLogic.executeRepay 와 같은 꼴)"),
    19: ("⑧", "84 줄 riskyDecimals > 18 || riskyDecimals < 6 → DecimalsError: IERC20(risky).decimals() 는 케이스 외부 반환 칸 값 40(mock 기본값 아님). 입력 칸 하나와 상수 범위 비교인데 기준점이 없다 — 생성기가 `||` 로 묶인 revert 조건을 기준점으로 잡지 않음"),
    20: ("②", "13 줄 msg.sender == prism.proxyAdmin(): proxyAdmin() 반환이 빈칸(contract_receiver_return)이라 mock 기본 반환 → 같지 않음 — mock 이 정한 외부 반환값"),
    21: ("①a", "78 줄 msg.sender == s.pendingImplementation && != 0: s = proxyStorage()(Yul 로 정한 storage 위치, 케이스 unsupported yul) 라 pendingImplementation 칸이 케이스에 없어 0 — sender 와 저장 주소 사이 관계(칸을 표현 못 함)"),
    22: ("⑧", "_approve 203 줄 require(!_isBlacklisted[_msgSender()]): 케이스가 _isBlacklisted[sender] = true 로 두었고 기준점이 없다 — 입력 칸 하나(bool)와 상수 비교인데 생성기가 private 함수 안 검사를 기준점으로 잡지 않음"),
    23: ("⑤", "require(_state == State.PreDeposit): 케이스 _state = NotInitialized, 기준점 없음 — enum 값 검사 revert"),
    24: ("①a", "loop 로 _lockedStakes[a1][i].kekId == kekId 를 찾는다: 파라미터 kekId 0x11… 이 저장 kekId(0x12·0x13·0x14…) 어느 것과도 같지 않아 thisStake.kekId(0) != kekId → Stake not found — 파라미터와 저장 배열 원소 사이 관계"),
    25: ("②", "_unstake 115 줄 payable(delegator).transfer(20) — 대상 ETH 잔고 부족(Staking.unstake 와 같은 꼴, 케이스 unsupported)"),
    26: ("②", "687 줄 try IERC721Receiver(_to).onERC721Received: _to 가 mock 코드 주소, 반환 빈칸(nonview_return) → mock 응답·실패로 catch 에서 revert — 외부 환경(mock)"),
}

ev = json.load(open(sys.argv[1], encoding="utf-8"))
cases = ev["cases"]
assert len(cases) == len(J) == ev["n_to_judge"], (len(cases), len(J))
labels = {}
for i, c in enumerate(cases):
    cls, why = J[i]
    ex = c["exit"]
    labels[c["case_id"]] = {"class": cls, "why": why,
                            "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"],
                                     "error_string": ex["error_string"], "loc": ex["revert_location"]["id"]}}
import hashlib
body = {"tool": ev["tool"], "run": ev["run"], "evidence_sha256_12": hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:12],
        "by": "baseline", "scope": f"n_to_judge {len(J)} (조정 묶음 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
import collections
print(collections.Counter(v[0] for v in J.values()))
