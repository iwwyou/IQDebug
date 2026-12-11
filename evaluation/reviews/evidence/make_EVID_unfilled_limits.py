# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-04 정정 · I-13) 파일럿 빈칸 중 local_index·whole_mapping·loop_cap 칸별 분류 근거표를 만든다.
세는 단위: unfilled.csv 에서 (케이스 종류를 뗀 케이스 id, 칸)을 중복 없이 — 행 수는 rows 열.
분류는 이 파일의 RULES(사람이 소스를 읽고 정한 판정)이고, 근거 줄은 norm_sources 기준이다. RULES 에 없는 칸이 있으면 멈춘다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe evaluation/reviews/evidence/make_EVID_unfilled_limits.py
출력: evaluation/reviews/evidence/EVID_I-2026-12-11-13_unfilled_limits.csv (UTF-8 BOM)"""
import collections, csv, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CASES = os.path.join(ROOT, "evaluation", "Dataset", "cases_v2")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "EVID_I-2026-12-11-13_unfilled_limits.csv")
NS = "evaluation/Dataset/norm_sources/"

# (함수 표기 접두, 칸 정규식) → (분류, 확실도, 근거, 비고)
#   분류: moot(미지원 케이스 안) · limit(진입 시점 입력만으로 키를 정할 수 없다) · write_only(소스 수준에서 쓰기만 — 입력 불필요. 컴파일 코드의 SLOAD 는 대조하지 않음) ·
#         entry_key_gap(진입 키로 옮길 수 있는데 엔진이 못 옮김) · mixed(읽기·쓰기 섞임) · overapprox(27-22 의 보수 — 먼저 쓴 칸을 다시 읽음) ·
#         stale_index(27-22 — index 가 접근 전에 쓰임, 맞게 잡음) · generator(생성기 값 선택 문제)
RULES = [
    ("BorrowLogic.executeRepay", r".*", "moot", "확실", "", "library_storage_param 미지원 케이스"),
    ("UserConfiguration.getIsolationModeState", r".*", "moot", "확실", "", "library_storage_param 미지원 케이스"),
    ("WithdrawalLocks.unlock", r".*", "moot", "확실", "", "library_storage_param 미지원 케이스"),
    ("EnumerableMap._get", r".*", "moot", "확실", "", "library_storage_param 미지원 케이스"),
    ("SushiToken.delegateBySig", r"^(nonces|_delegates|_balances)\[signatory\]$", "limit", "확실",
     NS + "SushiToken_7d9b9f28/ERC20/Variants/SushiToken.sol:120", "signatory = ecrecover(...)"),
    ("SushiToken.delegateBySig", r"^(checkpoints|numCheckpoints)$", "limit", "확실",
     NS + "SushiToken_7d9b9f28/ERC20/Variants/SushiToken.sol:120", "_delegates[signatory] 에서 이어지는 키"),
    ("Consideration.fulfillAdvancedOrder", r"^_orderStatus$", "limit", "확실",
     NS + "Consideration_5c49ff12/Consideration.sol:735", "키 = 주문 해시 orderHash(_assertConsiderationLengthAndGetNoncedOrderHash)"),
    ("ve.merge", r"^slope_changes$", "limit", "불확실",
     NS + "ve_82ab93af/ve.sol:837", "대부분 t_i += WEEK 로 계산한 키(최대 255 회). old/new_locked.end 키 읽기도 섞여 있을 수 있음"),
    ("VotingEscrow.withdraw", r"^slopeChanges$", "limit", "불확실",
     NS + "VotingEscrow_02ba21bc/Governance/VotingEscrow.sol:546", "대부분 timeIndex 계산 키. d2-a.10 부터 27-22 의 n 쪽 읽기(sc[newLocked.end], 분기로 막힘)도 이 전체 칸을 만든다"),
    ("ve.merge", r"^point_history$", "mixed", "확실",
     NS + "ve_82ab93af/ve.sol:812", "반복 안 point_history[_epoch] 쓰기 + 반복 앞 읽기(_epoch = epoch → point_history[epoch] 로 옮길 수 있음)"),
    ("VotingEscrow.withdraw", r"^pointHistory$", "mixed", "확실",
     NS + "VotingEscrow_02ba21bc/Governance/VotingEscrow.sol:528", "ve 와 같은 구조(lastPoint = pointHistory[currentEpoch])"),
    ("BSB_Staking", r"^holders\._inner\._indexes$", "mixed", "불확실",
     NS + "BSB_StakingSmartStakers_c1079bac/BSB_StakingSmartStakers.sol:98", "remove 의 쓰기 set._indexes[lastvalue] 에서 나왔다고 추정 — 출처 미확인"),
    # (VERIFY_I-2026-12-11-13 (h)) .id 는 require(newProposal.id == 0) 에서 실제로 읽힌다 — write_only 가 아니라 진입 키로 옮길 수 있는 칸
    ("GovernorAlpha.propose", r"^proposals\[proposalId\]\.id$", "entry_key_gap", "확실",
     NS + "GovernorAlpha_d86ca7f9/GovernorAlpha.sol:166", "require(newProposal.id == 0) 에서 읽음. proposalCount++; proposalId = proposalCount 뒤라 진입 기준 키는 proposals[proposalCount + 1].id"),
    ("GovernorBravoDelegate.propose", r"^proposals\[newProposalID\]\.id$", "entry_key_gap", "확실",
     NS + "GovernorBravoDelegate_a9457620/GovernorBravoDelegate.sol:96", "GovernorAlpha(d86ca7f9) 와 같음"),
    ("GovernorAlpha.propose", r"^proposals\[proposalId\]\.|^latestProposalIds\[proposals\[proposalId\]", "write_only", "확실",
     NS + "GovernorAlpha_d86ca7f9/GovernorAlpha.sol:167-181", "소스 수준 판정: .id 말고는 :167-179 에서 먼저 쓰고, latestProposalIds 는 :181 대입(키·값이 방금 쓴 칸). 배열·string 대입은 컴파일 코드에서 이전 길이를 읽는다(대조 안 함)"),
    ("GovernorBravoDelegate.propose", r"^proposals\[newProposalID\]\.|^latestProposalIds\[", "write_only", "확실",
     NS + "GovernorBravoDelegate_a9457620/GovernorBravoDelegate.sol:97-112", "GovernorAlpha(d86ca7f9) 와 같음(소스 수준 판정)"),
    ("GovernorAlpha.propose", r"^proposals$", "overapprox", "확실",
     NS + "GovernorAlpha_ee535697/GovernorAlpha.sol:168", "d2-a.10 새 칸: proposalCount++ 뒤 proposals[proposalCount] 를 먼저 쓰고 다시 읽음(return/emit newProposal.id) — 27-22 의 보수(KNOWN_ISSUES I37). 케이스는 원래 dynamic_bytes 로 partial"),
    ("ERC721Enumerable._removeTokenFromOwnerEnumeration", r"^_ownedTokensIndex\[lastTokenId\]$", "write_only", "확실",
     NS + "ERC721Enumerable_60ece1e3/erc721/ERC721Enumerable.sol:127", "대입뿐(소스 수준 판정)"),
    ("Payments.activePaymentBalances", r"^tokenPayments\[receiverPaymentIds\[i\]\]\.(token|receiver|payer)$", "entry_key_gap", "확실",
     NS + "Payments_cdfa9f0b/Payments.sol:392", "구조체 통째 복사(balance.payment = tokenPayments[paymentId])로만 읽힘 — 다른 6 필드는 tokenPayments[paymentIds[receiver][k]] 로 옮겨짐"),
    ("ve.merge", r"^slope_changes\[_locked0\.end\]$", "entry_key_gap", "확실",
     NS + "ve_82ab93af/ve.sol:983", "메모리 스냅샷 _locked0 = locked[_from] 은 원본 쓰기(locked[_from] = …) 전 — 진입 키 slope_changes[locked[_from].end]"),
    ("VotingEscrow.withdraw", r"^slopeChanges\[_oldOperationLocked\.end\]$", "entry_key_gap", "확실",
     NS + "VotingEscrow_02ba21bc/Governance/VotingEscrow.sol:354", "ve 와 같음"),
    ("BSB_StakingSmartStakers.getRewardsLeft", r"\[holders\.at\(i\)|holders\.at\(i\)\)\)\)\]$", "entry_key_gap", "확실",
     NS + "BSB_StakingSmartStakers_c1079bac/BSB_StakingSmartStakers.sol:417", "holders.at(i) = _values[i] 를 돌려주는 라이브러리 함수, _values[0..2] 는 채워짐"),
    ("GovernorAlpha.queue", r"^proposals\[proposalId\]\.(targets|values|signatures|calldatas)\[i\]$", "entry_key_gap", "불확실",
     NS + "GovernorAlpha_ee535697/GovernorAlpha.sol:189", "반복 끝이 지역 포인터를 거친 proposal.targets.length 라 loopIndex 가 없다고 추정. targets 는 배열 원소로 채워짐, values 는 빠짐, signatures·calldatas 는 dynamic_bytes"),
    ("Pool.getUserAccountData", r"^_reserves$", "entry_key_gap", "확실",
     NS + "Pool_ed7a711b/protocol/libraries/logic/GenericLogic.sol:120", "반복의 reservesData[reservesList[vars.i]] — Payments 와 같은 꼴"),
    ("AOC_BEP.transferFrom", r"^levels$", "stale_index", "확실",
     NS + "AOC_BEP_5f9c6dc0/AOC_BEP.sol:414", "d2-a.10 새 칸: updateUserInfo(:405)가 userInfo[sender].level 을 바꾼 뒤 levels[userInfo[sender].level] 읽기 — 27-22 가 맞게 잡음(a9 까지 full 로 잘못 표시)"),
    ("Pool.", r"^_reservesList\[vars\.i\]$", "generator", "확실",
     NS + "Pool_ed7a711b/protocol/libraries/logic/GenericLogic.sol:103", "생성기가 반복 끝 _reservesCount = 10 을 넣어 키 10 개 > 상한 8"),
]


def classify(fn, slot):
    for pre, rx, cls, cert, ev, note in RULES:
        if fn.startswith(pre) and re.search(rx, slot):
            return cls, cert, ev, note
    return None


def main():
    man = json.load(open(os.path.join(CASES, "manifest.json"), encoding="utf-8"))["summary"]
    rows = list(csv.DictReader(open(os.path.join(CASES, "_export", "unfilled.csv"), encoding="utf-8-sig")))
    grp = collections.OrderedDict()
    for r in rows:
        if r["code"] not in ("local_index", "whole_mapping", "loop_cap"):
            continue
        k = (r["case_id"].rsplit("#", 1)[0], r["slot"], r["code"])
        grp.setdefault(k, []).append(r["case_id"].rsplit("#", 1)[1] + "/" + r["completeness"])
    out, missing = [], []
    for (base, slot, code), kinds in grp.items():
        fn = base.split("::", 1)[1].split("(", 1)[0]
        c = classify(fn, slot)
        if c is None:
            missing.append((base, slot, code))
            continue
        out.append([base, fn, slot, code, len(kinds), " ".join(kinds), *c])
    if missing:
        print("RULES 에 없는 칸:", *missing, sep="\n  ")
        return 1
    with open(OUT, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["# generator=%s generated=%s scope=%s" % (man["generator"], man["generated"], man["scope"])])
        w.writerow(["case_base", "function", "slot", "code", "rows", "kinds", "class", "certainty", "evidence", "note"])
        w.writerows(out)
    C = collections.Counter
    for code in ("local_index", "whole_mapping", "loop_cap"):
        s = [o for o in out if o[3] == code]
        print(code, "칸", len(s), "행", sum(o[4] for o in s), dict(C(o[6] for o in s)))
    print("→", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
