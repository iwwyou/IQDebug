"""B-2026-12-15-41: tv6(생성기 d2-b.16, case_v2 c48b4f24ebe4) 최종 판정 — 두 판정을 합쳐 --labels 파일을 새로 만든다.
baseline 판정(baseline_labels_tv6.json)과 검증 세션 판정(verify_labels_tv6.json)이 27 건 같고, 갈린 #19 PrismProxy.setPendingProxyImplementation·
#26 VotingPower.setTokenRegistry 는 baseline 이 검증 판정 ⑧ 을 따른다(칸이 Yul .slot 저장 위치 뒤에 있어 케이스가 표현하지 못함 — t1b #21
PrismProxy.acceptProxyImplementation 합의 ⑧, B-2026-12-14-14 2 와 같은 꼴. baseline 은 합의 전 판정을 선례로 잘못 끌어왔다).
이 스크립트는 그것을 assert 로 확인한다 — 두 판정의 케이스 짝(증거 순서·function_id)이 맞고, 갈린 곳이 #19·#26 뿐이며 검증 판정이 ⑧ 이다.
분포는 stop_causes.status 로 센다.
사용: python make_tv6_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv6"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-38", "baseline_labels_tv6.json")
src_v = os.path.join(EVR, "verify_labels_tv6.json")
ev = os.path.join(RL, "B-2026-12-15-38", "tv6_evidence", "evidence.json")
assert sha(src_b) == "1b678de066e6" and sha(src_v) == "3e0ab79dbb51" and sha(ev) == "1f8fc4be80ed", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 29
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [19, 26], diff
for k, v in L.items():
    v["src"] = "agree"
for i in diff:
    k = E[i]["case_id"]
    assert V[i]["class"] == "⑧" and L[k]["class"] == "①a", (i, V[i]["class"], L[k]["class"])
    L[k]["class"] = "⑧"
    L[k]["why"] = V[i]["why"] + ". baseline ①a → 검증 판정 ⑧(t1b #21 PrismProxy 합의 ⑧ 과 같은 꼴, B-2026-12-15-41)"
    L[k]["src"] = "verify"
jl = os.path.join(H, "results", "exec", "tv6.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv6", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv6.json", sha(src_b)], "verify": ["verify_labels_tv6.json", sha(src_v)],
                 "evidence": sha(ev), "resolved": "B-2026-12-15-41 (#19·#26 = ⑧, 검증 판정)"},
        "n": len(L), "n_agree": len(L) - len(diff), "n_verify": len(diff), "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
