"""B-2026-12-15-63: tv10(생성기 d2-b.20, case_v2 a27d30fb182d) 최종 판정 — 두 판정을 합쳐 --labels 파일을 새로 만든다.
baseline 판정(baseline_labels_tv10.json)과 검증 세션 판정(verify_labels_tv10.json)이 26 건 중 23 건 같고 #8·#17·#23 셋이 갈렸다.
셋 모두 검증 세션이 baseline 판정에 따르기로 했다: #8 ②(TokenVault.bid 판례, msg.value 0 = eth_transfer unsupported),
#17 ①b(subUInt INTEGER_UNDERFLOW 3, tv8 Controller.repayAllowed 꼴), #23 ③(파라미터 reserveCache 의 getFlags 비트 풀기).
이 스크립트는 갈린 곳이 [8, 17, 23] 뿐이고 그 값 짝이 위와 같은지 assert 로 확인한다. BAD 4(H3 2·H2 1·H1 1)는 stop_causes 가 ⑦ 자동으로 센다.
분포는 stop_causes.status 로 센다.
사용: python make_tv10_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVR = os.path.abspath(os.path.join(RL, "..", "evidence", "verify", "stop_causes_tv10"))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src_b = os.path.join(RL, "B-2026-12-15-61", "baseline_labels_tv10.json")
src_v = os.path.join(EVR, "verify_labels_tv10.json")
ev = os.path.join(RL, "B-2026-12-15-61", "tv10_evidence", "evidence.json")
assert sha(src_b) == "7c8684370c75" and sha(src_v) == "fe726e84ecee" and sha(ev) == "856e47e509f0", (sha(src_b), sha(src_v), sha(ev))
L = ld(src_b)["labels"]
V = ld(src_v)["labels"]
E = ld(ev)["cases"]
assert [c["case_id"] for c in E] == list(L), "baseline 판정 순서가 증거 순서와 다르다"
assert len(V) == len(E) == 26
diff = []
for i, (c, v) in enumerate(zip(E, V)):
    assert v["i"] == i and c["case_id"].split("#")[0] == v["function_id"], (i, c["case_id"], v["function_id"])
    if L[c["case_id"]]["class"] != v["class"]:
        diff.append(i)
assert diff == [8, 17, 23], diff
WANT = {8: ("②", "①a"), 17: ("①b", "②"), 23: ("③", "⑧")}
for k, v in L.items():
    v["src"] = "agree"
for i in diff:
    k = E[i]["case_id"]
    assert (L[k]["class"], V[i]["class"]) == WANT[i], (i, L[k]["class"], V[i]["class"])
    L[k]["why"] += f". baseline {WANT[i][0]} ↔ 검증 {WANT[i][1]} → baseline 판정(검증 세션 동의, B-2026-12-15-63)"
    L[k]["src"] = "baseline"
jl = os.path.join(H, "results", "exec", "tv10.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv10", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": ["baseline_labels_tv10.json", sha(src_b)], "verify": ["verify_labels_tv10.json", sha(src_v)],
                 "evidence": sha(ev), "resolved": "B-2026-12-15-63 (#8 ②·#17 ①b·#23 ③, baseline 판정)"},
        "n": len(L), "n_agree": len(L) - len(diff), "n_verify": 0, "n_baseline": len(diff), "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
