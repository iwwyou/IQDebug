"""B-2026-12-15-35: tv5(생성기 d2-b.16, case_v2 c48b4f24ebe4) 최종 판정 — 합의 판정 30 건으로 --labels 파일을 새로 만든다.
합의(VERIFY_B-2026-12-15-32 3): baseline 판정(B-2026-12-15-32 baseline_labels_tv5.json)과 검증 세션 판정(verify_labels_tv5.json)이
29 건 같고, 갈린 #10 _verifySignature 는 ② 로 합의(검증 세션 ④ 철회). 그래서 class 는 baseline 판정과 같다.
이 스크립트는 그것을 assert 로 확인한다 — 두 판정의 케이스 짝(증거 순서·function_id)이 맞고, 갈린 곳이 #10 하나뿐이며 baseline 이 ② 다.
분포는 stop_causes.status 로 센다.
사용: python make_tv5_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv5"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-32", "baseline_labels_tv5.json")
src_v = os.path.join(EVR, "verify_labels_tv5.json")
ev = os.path.join(RL, "B-2026-12-15-32", "tv5_evidence", "evidence.json")
assert sha(src_b) == "4087ffdb6c1e" and sha(src_v) == "f887d9cf03c8" and sha(ev) == "595a3220e75c", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 30
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [10], diff
k10 = E[10]["case_id"]
assert "_verifySignature" in k10 and L[k10]["class"] == "②"
for k, v in L.items():
    v["src"] = "agree"
L[k10]["src"] = "consensus"
L[k10]["why"] += ". 합의 ②(VERIFY_B-2026-12-15-32 3: 검증 세션 ④ 철회 — 멈춘 검사는 isValidSignature mock 반환, magic 값 수신자 검사 #16 과 같은 꼴)"
jl = os.path.join(H, "results", "exec", "tv5.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv5", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv5.json", sha(src_b)], "verify": ["verify_labels_tv5.json", sha(src_v)],
                 "evidence": sha(ev), "consensus": "VERIFY_B-2026-12-15-32 3 (#10 = ②)"},
        "n": len(L), "n_agree": len(L) - 1, "n_consensus": 1, "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
