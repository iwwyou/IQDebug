"""B-2026-12-15-10: tv4(case_v2 a20436478afe) 최종 판정 — baseline 손 판정(B-2026-12-15-08, 검증 세션과 22/22 같음)을 그대로 쓰고
MerkleDistributor why 에 27-58 기록된 한계를 덧붙인다(VERIFY_B-2026-12-15-08 2·3, class 그대로). 분포는 stop_causes.status 로 센다.
사용: python make_tv4_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
src = os.path.join(RL, "B-2026-12-15-08", "baseline_labels_tv4.json")
L = json.load(open(src, encoding="utf-8"))["labels"]
for k, v in L.items():
    v["src"] = "agree"
    if "MerkleDistributor.updateMerkleRoot" in k:
        v["why"] += ". 키 distributionNumber = distributionCount + 1 은 직선 자료흐름이라 27-58 기록된 한계다(VERIFY_B-2026-12-15-08 3)"
jl = os.path.join(H, "results", "exec", "tv4.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv4", "jsonl_sha256_12": sha(jl), "from": ["baseline_labels_tv4.json", sha(src)],
        "n": len(L), "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
