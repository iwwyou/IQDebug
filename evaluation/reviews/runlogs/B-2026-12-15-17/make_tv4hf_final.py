"""B-2026-12-15-17: tv4hf(case_v2 c48b4f24ebe4) 최종 판정 — stop_causes --evidence --carry(labels_tv4b15_final) --carry-run tv4b15 결과에서
carried 22·inputs_changed 0·n_to_judge 0 을 확인하고, 이어 쓴 판정(carried_label)이 labels_tv4b15_final 의 class·why 와 같은지 본 뒤
그 판정을 그대로 쓴다(carried_from "tv4b15"). 분포는 stop_causes.status 로 센다.
사용: python make_tv4hf_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
src = os.path.join(RL, "B-2026-12-15-13", "labels_tv4b15_final.json")
evp = os.path.join(RL, "B-2026-12-15-17", "tv4hf_evidence", "evidence.json")
L = json.load(open(src, encoding="utf-8"))["labels"]
ev = json.load(open(evp, encoding="utf-8"))
assert ev["run"] == "tv4hf" and ev["carry"]["run"] == "tv4b15", (ev["run"], ev["carry"])
assert ev["n"] == ev["n_carried"] == len(L) and ev["n_carried_inputs_changed"] == 0 and ev["n_to_judge"] == 0, ev
for c in ev["cases"]:
    lab = L[c["case_id"]]
    assert c["carried"] and not c["inputs_changed"], c["case_id"]
    assert c["carried_label"] == {"class": lab["class"], "why": lab.get("why")}, c["case_id"]
for v in L.values():
    v["carried_from"] = "tv4b15"
jl = os.path.join(H, "results", "exec", "tv4hf.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv4hf", "jsonl_sha256_12": sha(jl),
        "from": {"labels": ["labels_tv4b15_final.json", sha(src)], "evidence_tv4hf_carry": sha(evp)},
        "n": len(L), "n_new_labels": 0, "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
