"""B-2026-12-14-39: (1) tv3 최종 판정 — baseline 판정(B-37)에서 #18 Payments 를 ③ → ①a 로 바꾼다(독립 판정 대조 B-38, 검증 통과).
#15 LossProvisionPool 은 ⑦ 그대로(검증 세션 동의). 나머지 27 은 두 판정이 같아야 한다(단언).
(2) tv2 최종 판정 정정 — CompoundLens.cTokenUnderlyingPrice 를 ② → ⑦ (프리컴파일 0x…01 수신자 하네스 결함, B-38 4, 검증 세션 지시).
사용: python make_final_labels.py <tv3 baseline> <tv3 verify> <tv2 final(B-30)> <tv3 out> <tv2 out>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
b3, v3, f2, o3, o2 = sys.argv[1:6]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
def dist(run, labels):
    rows = [json.loads(l) for l in open(os.path.join(H, "results", "exec", run + ".jsonl"), encoding="utf-8")]
    st = [s for r in rows for s in S.status([r], labels)]
    assert not [s for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
    return dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
# (1) tv3
base = json.load(open(b3, encoding="utf-8")); ver = json.load(open(v3, encoding="utf-8"))
L = {k: dict(v) for k, v in base["labels"].items()}; keys = list(L); V = {x["i"]: x for x in ver["labels"]}
k18 = keys[18]; assert k18.split("::")[1].startswith("Payments.claimAvailableTokenAmounts(") and L[k18]["class"] == "③"
L[k18]["class"] = "①a"
L[k18]["why"] = ("require(claimableBalance(payments[i]) >= amounts[i]): 한쪽이 파라미터 amounts[i](40), 다른 쪽이 claimableBalance 가 tokenPayments 일정·시각으로 "
                 "계산한 값(elapsedDays 0 < cliff 140 → 0) — 산술을 거친 저장값과 입력의 관계(t1b ArthPool.mintAlgorithmicARTH 와 같은 꼴)")
L[k18]["src"] = "독립 판정 대조(B-2026-12-14-38): baseline ③ → 검증 ①a 에 동의"
k15 = keys[15]; assert "LossProvisionPool.balanceOfAMPT" in k15 and L[k15]["class"] == "⑦"
L[k15]["src"] = "독립 판정 대조(B-2026-12-14-38): baseline ⑦, 검증 ② → ⑦ 으로 맞춤(검증 세션이 materialize 로 확인)"
assert not [i for i, k in enumerate(keys) if L[k]["class"] != V[i]["class"] and i != 15]
d3 = dist("tv3", L)
json.dump({"tool": S.TOOL_VERSION, "run": "tv3", "jsonl_sha256_12": sha(os.path.join(H, "results", "exec", "tv3.jsonl")),
           "from": {"baseline": [os.path.basename(b3), sha(b3)], "verify": [os.path.basename(v3), sha(v3)]},
           "n": len(L), "distribution": d3, "labels": L}, open(o3, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("tv3", d3)
# (2) tv2 정정
t2 = json.load(open(f2, encoding="utf-8")); L2 = {k: dict(v) for k, v in t2["labels"].items()}
kc = [k for k in L2 if "CompoundLens.cTokenUnderlyingPrice(" in k]; assert len(kc) == 1 and L2[kc[0]]["class"] == "②"
L2[kc[0]]["class"] = "⑦"
L2[kc[0]]["why"] = ("하네스: cToken.comptroller() 반환이 빈칸(contract_receiver_return)이라 mock 기본 word 1 → comptroller = 0x…01(ecrecover 프리컴파일). "
                    "케이스가 준 comptroller.oracle() 행을 하네스가 실행 중 수신자 0x…01 에 EnvMock 으로 놓았지만(cg2_runtime_resolved) 프리컴파일이 먼저 실행되어 "
                    "빈 반환 → 디코드 revert. 케이스 값이 전달되지 않은 하네스 탓(H 단계는 통과). 옛 판정 ② 의 '코드 없는 주소' 는 틀림")
L2[kc[0]]["src"] = "정정 B-2026-12-14-39(검증 세션 지시, 프리컴파일 수신자 하네스 결함 B-38) — 옛 판정 ②(B-30)"
# tv2 는 tv2(9040f2f4d13e) 실행에 대한 판정이고, NFTPermit 만 다른 tv2_hfix4 에서도 같은 분포다(B-33). 두 실행 모두 센다.
d2a, d2b = dist("tv2", L2), dist("tv2_hfix4", L2)
json.dump({"tool": S.TOOL_VERSION, "run": "tv2", "jsonl_sha256_12": t2["jsonl_sha256_12"], "from": t2["from"],
           "corrected_from": [os.path.basename(f2), sha(f2)], "n": len(L2), "distribution": d2a, "distribution_tv2_hfix4": d2b,
           "labels": L2}, open(o2, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("tv2", d2a, d2b == d2a)
