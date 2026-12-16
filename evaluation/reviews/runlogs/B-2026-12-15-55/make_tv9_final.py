"""B-2026-12-15-57: tv9(생성기 d2-b.19, case_v2 a27d30fb182d) 최종 판정 — 두 판정을 합쳐 --labels 파일을 새로 만든다.
baseline 판정(baseline_labels_tv9.json)과 검증 세션 판정(verify_labels_tv9.json)이 21 건 중 20 건 같고 #7 하나가 갈렸다.
#7 ConsiderationPure._assertValidBasicOrderParameterOffsets 는 baseline ⑦ ↔ 검증 ⑧ 이고, 검증 세션이 baseline ⑦ 에 따르기로 했다
(검증 세션이 쓴 B-2026-12-14-24 ⑧ 판례는 사용자 결정으로 B-2026-12-14-27·14-46 최종에서 ⑦ 로 바뀌었다). 이 스크립트는 갈린 곳이 [7] 뿐이고
그 값이 ⑦/⑧ 인지 assert 로 확인한다. BAD 6(H3 5·H1 1)은 stop_causes 가 ⑦ 자동으로 센다. 분포는 stop_causes.status 로 센다.
사용: python make_tv9_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv9"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-55", "baseline_labels_tv9.json")
src_v = os.path.join(EVR, "verify_labels_tv9.json")
ev = os.path.join(RL, "B-2026-12-15-55", "tv9_evidence", "evidence.json")
assert sha(src_b) == "8d05e831a5c2" and sha(src_v) == "0ff6f562920d" and sha(ev) == "9c0a7aedeaec", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 21
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [7], diff
for k, v in L.items():
    v["src"] = "agree"
for i in diff:
    k = E[i]["case_id"]
    assert L[k]["class"] == "⑦" and V[i]["class"] == "⑧", (i, L[k]["class"], V[i]["class"])
    L[k]["why"] += ". baseline ⑦ ↔ 검증 ⑧ → baseline 판정(최신 final 판례 B-2026-12-14-27·14-46 의 사용자 결정 ⑦, B-2026-12-15-57)"
    L[k]["src"] = "baseline"
jl = os.path.join(H, "results", "exec", "tv9.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv9", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv9.json", sha(src_b)], "verify": ["verify_labels_tv9.json", sha(src_v)],
                 "evidence": sha(ev), "resolved": "B-2026-12-15-57 (#7 = ⑦, baseline 판정)"},
        "n": len(L), "n_agree": len(L) - len(diff), "n_verify": 0, "n_baseline": len(diff), "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
