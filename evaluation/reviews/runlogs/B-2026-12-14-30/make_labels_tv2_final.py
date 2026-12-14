"""tv2(튜닝 묶음 2) 최종 판정(B-2026-12-14-30). baseline 판정(B-25 baseline_labels_tv2.json)을 바탕으로, 독립 판정 대조
(B-2026-12-14-29, 검증 회신 통과)에서 정한 대로 #1 AniaLottery.lotteryDraw 만 ③ → ⑧(생성기 결함 후보 (B))로 바꾼다.
#18 Pool.repayWithATokens 는 ③ 그대로(검증 세션이 ③ 으로 맞춤, 비트 연산 = 27-58 한계). 자동 판정은 stop_causes.status.
사용: python make_labels_tv2_final.py <baseline_labels_tv2.json> <verify_labels_tv2.json> <출력>"""
import collections, hashlib, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
base_p, ver_p, out_p = sys.argv[1:4]
base = json.load(open(base_p, encoding="utf-8"))
ver = json.load(open(ver_p, encoding="utf-8"))
labels = {k: dict(v) for k, v in base["labels"].items()}
keys = list(labels)
ver_by_i = {x["i"]: x for x in ver["labels"]}
assert len(keys) == len(ver_by_i) == 27
ANIA = keys[1]
assert ANIA.split("::")[1].startswith("AniaLottery.lotteryDraw(") and labels[ANIA]["class"] == "③"
labels[ANIA]["class"] = "⑧"
labels[ANIA]["why"] = ("require(_checkProjectExistById(projectId)): callee 는 if (projects[id].id > 0) return true; return false; 이고 "
                       "기준점이 조기 return 회피로 projects[id].id = 0 을 골라 false 를 돌려받는다. 저장 칸 하나의 비교라 ③(상태 계산 함수)이 아니고, "
                       "생성기가 기준점을 반대쪽에 잡은 단일 입력 검사 — 생성기 결함 후보 (B)(조기 return 회피가 반환값을 require 하는 호출자를 보지 않음)")
labels[ANIA]["src"] = "독립 판정 대조(B-2026-12-14-29): baseline ③ → 검증 ⑧ 에 동의"
mism = [i for i, k in enumerate(keys) if labels[k]["class"] != ver_by_i[i]["class"] and i != 18]
assert not mism, mism                      # #18 은 검증 세션이 ③ 으로 맞춤(회신), 나머지는 두 판정이 같아야 한다
assert labels[keys[18]]["class"] == "③"
labels[keys[18]]["src"] = "독립 판정 대조(B-2026-12-14-29): baseline ③, 검증 ⑧ → ③ 으로 맞춤(t1b repayWithPermit 선례, 비트 연산 = 27-58 한계)"
jl = os.path.join(H, "results", "exec", "tv2.jsonl")
rows = [json.loads(l) for l in open(jl, encoding="utf-8")]
st = [s for r in rows for s in S.status([r], labels)]
assert not [s for s in st if s.get("by") == "needs_label" or s.get("stale_label")]
dist = collections.Counter(s["class"] if s["state"] == "stopped" else s["state"] for s in st)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
body = {"tool": S.TOOL_VERSION, "run": "tv2", "jsonl_sha256_12": sha(jl),
        "from": {"baseline": [os.path.basename(base_p), sha(base_p)], "verify": [os.path.basename(ver_p), sha(ver_p)]},
        "n": len(labels), "distribution": dict(sorted(dist.items())), "labels": labels}
with open(out_p, "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(json.dumps({k: body[k] for k in ("n", "jsonl_sha256_12", "distribution")}, ensure_ascii=False))
