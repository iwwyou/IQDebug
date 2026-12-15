"""B-2026-12-15-13: tv4b15(생성기 d2-b.15·case_v2 fb3868453d09) 최종 판정 — tv4 최종 판정(B-2026-12-15-10 labels_tv4_final.json)을 이어 쓴다.
이어 쓰는 근거: stop_causes --carry-run tv4 는 tv4 meta 의 케이스 경로(../tuning/cases_tuning_v4)에 이제 d2-b.15 판이 있어 manifest 검사로 멈춘다.
그래서 같은 판단을 직접 확인한다 — (1) 두 실행의 손 판정 증거 evidence.json 의 케이스 목록·내용이 같고(run·manifest·generator·jsonl 표시만 다름),
(2) 그 케이스들의 입력이 b14 판과 같다(cmp_cases_b14_b15.json 에서 바뀐 케이스가 이 목록에 없음). 하나라도 어긋나면 멈춘다.
분포는 stop_causes.status 로 센다.
사용: python make_tv4b15_final.py <출력 json>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
RL = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, H)
import stop_causes as S
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
ld = lambda p: json.load(open(p, encoding="utf-8"))
src = os.path.join(RL, "B-2026-12-15-10", "labels_tv4_final.json")
ev_old = os.path.join(RL, "B-2026-12-15-08", "tv4_evidence", "evidence.json")
ev_new = os.path.join(RL, "B-2026-12-15-13", "tv4b15_evidence", "evidence.json")
cmp_cases = os.path.join(RL, "B-2026-12-15-12", "cmp_cases_b14_b15.json")
L = ld(src)["labels"]
eo, en = ld(ev_old), ld(ev_new)
assert eo["run"] == "tv4" and en["run"] == "tv4b15", (eo["run"], en["run"])
co, cn = {c["case_id"]: c for c in eo["cases"]}, {c["case_id"]: c for c in en["cases"]}
assert set(co) == set(cn) == set(L), "증거 케이스 목록·판정 목록이 다르다"
diff = [k for k in co if co[k] != cn[k]]
assert not diff, diff
changed_inputs = {c["case_id"] for c in ld(cmp_cases)["changed"]}
assert not (changed_inputs & set(L)), changed_inputs & set(L)
for k, v in L.items():
    v["carried_from"] = "tv4"
jl = os.path.join(H, "results", "exec", "tv4b15.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], L)]
bad = [s["case_id"] for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
assert not bad, bad
dist = dict(sorted(collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st).items()))
body = {"tool": S.TOOL_VERSION, "run": "tv4b15", "jsonl_sha256_12": sha(jl),
        "from": {"labels": ["labels_tv4_final.json", sha(src)], "evidence_tv4": sha(ev_old), "evidence_tv4b15": sha(ev_new),
                 "cmp_cases": sha(cmp_cases)},
        "n": len(L), "n_new_labels": 0, "distribution": dist, "labels": L}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(len(L), dist)
