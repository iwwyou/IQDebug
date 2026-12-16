"""B-2026-12-15-68: tv11(생성기 d2-b.20, case_v2 5fc09049b65e) 최종 판정 — 두 판정을 합쳐 --labels 파일을 새로 만든다.
baseline 판정(baseline_labels_tv11.json)과 검증 세션 판정(verify_labels_tv11.json)이 22 건 중 21 건 같고 #12 하나가 갈렸다.
#12 Escrow.withdraw 는 baseline ①a ↔ 검증 ② 이고, 검증 판정 ② 로 정했다. 판례: eth_transfer unsupported 함수에서 ETH 양
(msg.value·계약 잔고)과 금액의 관계로 멈춘 것은 ② 다. 케이스 context 에 잔고나 msg.value 값이 있어도 같다(DECISIONS 27-46 이
잔고 맞추기 C8 을 대체) — 판정 기준 보충 (가)(케이스가 채운 값은 입력)는 ETH 양에는 적용하지 않는다. 앞 묶음 #8·TokenVault.bid 와 같은 갈래.
이 스크립트는 갈린 곳이 [12] 뿐이고 값 짝이 ①a/② 인지 assert 로 확인한다. BAD 6(H3 5·H2 1)은 stop_causes 가 ⑦ 자동으로 센다.
분포는 stop_causes.status 로 센다.
사용: python make_tv11_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv11"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-66", "baseline_labels_tv11.json")
src_v = os.path.join(EVR, "verify_labels_tv11.json")
ev = os.path.join(RL, "B-2026-12-15-66", "tv11_evidence", "evidence.json")
assert sha(src_b) == "b50fc827c1ec" and sha(src_v) == "6bc1a5d10d84" and sha(ev) == "992230406a3f", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 22
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [12], diff
WANT = {12: ("①a", "②")}
for k, v in L.items():
    v["src"] = "agree"
for i in diff:
    k = E[i]["case_id"]
    assert (L[k]["class"], V[i]["class"]) == WANT[i], (i, L[k]["class"], V[i]["class"])
    L[k]["class"] = V[i]["class"]
    L[k]["why"] = (V[i]["why"] + ". baseline ①a(케이스 잔고 10 과 예치금 20 의 관계) ↔ 검증 ② → 검증 판정 ②: eth_transfer unsupported 함수에서 ETH 양"
                   "(msg.value·계약 잔고)과 금액의 관계로 멈춘 것은 ② 다. 케이스 context 에 잔고나 msg.value 값이 있어도 같다(DECISIONS 27-46 이 잔고 맞추기 C8 을 대체) — "
                   "판정 기준 보충 (가)는 ETH 양에는 적용하지 않는다. 앞 묶음 _transferEthAndFinalize·TokenVault.bid 와 같은 갈래(B-2026-12-15-68)")
    L[k]["src"] = "verify"
jl = os.path.join(H, "results", "exec", "tv11.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv11", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv11.json", sha(src_b)], "verify": ["verify_labels_tv11.json", sha(src_v)],
                 "evidence": sha(ev), "resolved": "B-2026-12-15-68 (#12 = ②, 검증 판정)"},
        "n": len(L), "n_agree": len(L) - len(diff), "n_verify": len(diff), "n_baseline": 0, "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
