"""B-2026-12-14-41: 재실행 h6(case_v2 0c7737ffb7f9)에서 멈춘 자리가 바뀐 손 판정 대상(옛 판정을 이어 쓰지 못한 것) baseline 독립 판정.
대상: t1b_b13_h6 Pool.redeem, tv3_h6 Pool.redeemUnderlying(근거 = t1b_h6_evidence·tv3_h6_evidence 의 carried 아닌 케이스).
사용: python make_baseline_labels_h6.py <t1b_h6 evidence> <tv3_h6 evidence> <출력>"""
import hashlib, json, sys
J = {
    "Pool.redeem(uint256)#B0": ("②", "redeemInternal 의 require(allowed == 0): allowed = redeemAllowed → controller.redeemAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 1 → '1' 로 revert — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나)). 앞 자리(getBorrowRate 가 0x…01 로 가던 곳)는 기본 주소 0xD0001 로 지나감"),
    "Pool.redeemUnderlying(uint256)#B0": ("②", "redeemInternal 의 require(allowed == 0): allowed = redeemAllowed → controller.redeemAllowed() 반환이 빈칸(contract_receiver_return, tool) → mock 기본 반환 1 → '1' 로 revert — 빈 외부 반환을 mock 이 정함(판정 기준 보충 (나)). 앞 자리(getBorrowRate)는 기본 주소 0xD0001 로 지나감"),
}
labels, src = {}, []
for p in sys.argv[1:3]:
    ev = json.load(open(p, encoding="utf-8")); src.append([ev["run"], hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]])
    for c in ev["cases"]:
        if c.get("carried"):
            continue
        cls, why = J[c["case_id"].split("::")[1]]
        ex = c["exit"]
        labels[c["case_id"]] = {"class": cls, "why": why, "run": ev["run"],
                                "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"], "error_string": ex["error_string"],
                                         "loc": (ex.get("revert_location") or {}).get("id")}}
assert len(labels) == len(J)
json.dump({"by": "baseline", "evidence": src, "labels": labels}, open(sys.argv[3], "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print(len(labels))
