"""tv2(튜닝 묶음 2) 손 판정(baseline 쪽, 독립 판정 — 검증 세션 판정을 보기 전에 쓴다). 증거 파일 순서(#i)대로 class·why 를 적고
exit 꼴을 증거에서 옮겨 baseline_labels_tv2.json 을 만든다. 판정 기준은 stop_causes 머리말 분류표와 판정 기준 보충 (가)(나)(다).

사용: python make_baseline_labels_tv2.py <evidence.json> <출력>
"""
import collections
import hashlib
import json
import sys

J = {
    0: ("⑧", "grantRole → onlyRole(getRoleAdmin(role)) → _checkRole: _roles[adminRole].members[msg.sender] 칸이 빈칸(call_index, 생성기 — 키가 저장값 getRoleAdmin 을 거침)이라 0 → missing role. 저장 칸 빈칸(판정 기준 보충 (다), t1b #2 와 같은 꼴)"),
    1: ("③", "require(_checkProjectExistById(10)): callee 가 if (projects[id].id > 0) return true; return false; 이고 기준점이 그 if 를 조기 return 회피로 보아 projects[10].id = 0 으로 두었다 → false. 갈래 있는 상태 계산 callee 의 반환값을 거친 검사(GovernorAlpha state() 와 같은 꼴)"),
    2: ("⑧", "_burnFrom 의 onlyNonBlacklisted(_msgSender()) → require(!getIsBlacklisted(who)): 케이스 _blacklisted[sender] = true. 기준점은 같은 modifier 의 다른 호출 onlyNonBlacklisted(account)(_burn)만 맞춰 _blacklisted[a1] = false 로 두었다(centers 키 _blacklisted[who] 하나) — 생성기가 같은 검사의 두 번째 인자 묶음을 맞추지 않음"),
    3: ("②", "require(address(dai) == underlying): dai = daiJoin.dai() 반환이 빈칸(nonview_return, tool)이라 mock 기본 반환 → underlying a6 과 다름 — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    4: ("②", "doTransferIn 의 assembly switch returndatasize(): token.transferFrom 를 받은 mock 의 반환 길이가 0·32 가 아니라 default revert(0,0) — 수신자(mock) 동작(판정 기준 보충 (나), returndatasize 빈칸 yul_world_read)"),
    5: ("⑧", "_moveDelegates(srcRep = delegates[a1] = a3): numCheckpoints[currentDelegate] 가 빈칸(local_index, 생성기)이라 0 → srcRepOld 0 → sub96(0, 10) underflow. 저장 칸 빈칸(판정 기준 보충 (다))"),
    6: ("④", "ecrecover(digest, v 20, r, s) 결과 address(0) → invalid signature — 서명 검사"),
    7: ("②", "underlying = cErc20.underlying() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 주소로 balanceOf 호출이 revert — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나))"),
    8: ("②", "comptroller = cToken.comptroller() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환이 주소 0x…01 → comptroller.oracle() STATICCALL 이 코드 없는 주소에서 반환 디코드 실패 — 빈 외부 반환을 mock 이 정함"),
    9: ("②", "cToken.getAccountSnapshot() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 oErr != 0 → getAccountSnapshot failed — 빈 외부 반환을 mock 이 정함"),
    10: ("⑧", "_rewardSchedule 이 빈칸(dynamic_bytes, tool — 동적 bytes 상태변수)이라 길이 0 → toUint64 의 _bytes.length >= start + 8 실패 — 케이스가 표현하지 못하는 칸(판정 기준 보충 (다))"),
    11: ("②", "msg.sender == Ownable(settings).owner(): owner() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 → 같지 않음 — 빈 외부 반환을 mock 이 정함"),
    12: ("②", "try IERC721Receiver(to).onERC721Received: to = a2 가 env 기본 mock 주소(extcodesize 빈칸), 반환 빈칸(nonview_return) → mock 응답으로 revert — 수신자 동작(t1b_b13 ERC721.safeTransferFrom 과 같은 꼴)"),
    13: ("④", "_validateSignedData: ecrecover 결과가 signer(from a1)와 다름 → invalid signature — 서명 검사"),
    14: ("⑧", "validateFlashloan: reservesData[assets[i]].configuration.getActive() 거짓. reserves 는 storage 참조 파라미터(storage_ref_no_location, tool — 케이스 unsupported library_storage_param)라 configuration 칸을 둘 곳이 없다 — 케이스가 표현하지 못하는 칸"),
    15: ("③", "require(state(1) == Succeeded): state() 가 갈래로 상태를 계산하고 기준점이 그 조기 return 들을 피해 eta = 1(≠ 0) → Succeeded 가 아님 — Governor state() 류"),
    16: ("⑧", "code 가 빈칸(dynamic_bytes, tool)이라 빈 initcode → create2 결과 코드 없음 → extcodesize 0 → revert — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다))"),
    17: ("②", "require(Address.isContract(asset)): asset a1 에 코드가 없다(extcodehash 빈칸 yul_world_read, tool — 계정 코드는 케이스 입력이 아님) — 외부 환경(계정 코드 유무)"),
    18: ("③", "validateRepay 의 getFlags() 비트 풀기 결과 isActive = false(_reserves[a1].configuration.data = 30) — 비트 묶음 설정 풀기(t1b #18 과 같은 꼴)"),
    19: ("①a", "getInverseCDF(p): p 가 (0, ONE) 밖 → InverseOutOfBounds. p 는 calcInvariant 안에서 reserveRisky·liquidity(getAmounts)·strike·sigma·tau 를 고정소수점 연산으로 합친 값 — 산술을 거친 입력끼리 관계(27-58 자료흐름 한계 쪽)"),
    20: ("②", "_escrow.deposit{value: 10}(dest): 대상 ETH 잔고 0 으로 value 를 보내지 못함 — ETH(케이스 unsupported eth_transfer)"),
    21: ("①a", "tokenFromReflection: rAmount <= _rTotal(30) 실패. rAmount 는 amount 10 × currentRate(_getRate = rSupply/tSupply, _excluded 반복으로 계산) — 산술을 거친 저장값·입력 사이 관계"),
    22: ("④", "ecrecover 결과가 owner a1 과 다름 → INVALID_SIGNATURE — 서명 검사"),
    23: ("⑧", "msg.sender == app.lockManager: app = VotingPowerStorage.appStorage()(Yul 로 정한 storage 위치, 케이스 unsupported yul)라 lockManager 칸이 케이스에 없어 0 — 케이스가 표현하지 못하는 칸(t1b #21 과 같은 꼴)"),
    24: ("②", "payable(msg.sender).transfer(10): 대상 ETH 잔고 0 — ETH(케이스 unsupported eth_transfer)"),
    25: ("④", "withdrawalRequestIdToParameters[id](0x12…) == keccak256(airnode, sponsor, msg.sender) 실패 — 해시 같음 검사"),
    26: ("⑧", "splitSignature: sig 가 빈칸(dynamic_bytes, tool)이라 길이 0 → require(sig.length == 65) 실패 — 파라미터 칸을 표현하지 못함(판정 기준 보충 (다))"),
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
body = {"tool": ev["tool"], "run": ev["run"], "evidence_sha256_12": hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:12],
        "by": "baseline", "scope": f"n_to_judge {len(J)} (튜닝 묶음 2 새 함수 전부)", "labels": labels}
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(dict(sorted(collections.Counter(v[0] for v in J.values()).items())))
