"""B-2026-12-15-46: tv7(생성기 d2-b.17, case_v2 c48b4f24ebe4) 최종 판정 — 두 판정을 합쳐 --labels 파일을 새로 만든다.
baseline 판정(baseline_labels_tv7.json)과 검증 세션 판정(verify_labels_tv7.json)이 28 건 모두 같다(불일치 0).
이 스크립트는 그것을 assert 로 확인한다 — 두 판정의 케이스 짝(증거 순서·function_id)이 맞고 갈린 곳이 없다.
H1 실패 #136 LinearInterestModel·#141 Pausable 은 stop_causes 가 ⑦ 자동으로 센다. 분포는 stop_causes.status 로 센다.
사용: python make_tv7_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv7"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-44", "baseline_labels_tv7.json")
src_v = os.path.join(EVR, "verify_labels_tv7.json")
ev = os.path.join(RL, "B-2026-12-15-44", "tv7_evidence", "evidence.json")
assert sha(src_b) == "a529d0c7945c" and sha(src_v) == "60906af4d69c" and sha(ev) == "7d5922cd9f9b", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 28
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [], diff
for k, v in L.items():
    v["src"] = "agree"
jl = os.path.join(H, "results", "exec", "tv7.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv7", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv7.json", sha(src_b)], "verify": ["verify_labels_tv7.json", sha(src_v)],
                 "evidence": sha(ev), "resolved": "B-2026-12-15-46 (불일치 0)"},
        "n": len(L), "n_agree": len(L) - len(diff), "n_verify": len(diff), "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
