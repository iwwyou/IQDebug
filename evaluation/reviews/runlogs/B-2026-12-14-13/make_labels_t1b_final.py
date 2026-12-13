"""t1b 최종 판정(B-2026-12-14-14). 양쪽 독립 판정(baseline 602605ccf075 · 검증 707b4fb561cf)을 대조한 뒤 만든다.
일치 24 는 baseline 판정(class·why)을 쓰고, 다른 3(#2·#15·#21)은 검증 세션 기준("케이스 빈칸 때문에 멈춘 것은 ⑧,
비어 있는 외부 반환을 mock 기본값이 정한 경우만 ②")을 baseline 이 받아들여 검증 판정을 쓴다. 출처는 칸 src 에 남긴다.

사용: python make_labels_t1b_final.py <evidence.json> <baseline_labels> <verify_labels> <출력>
"""
import hashlib
import json
import sys

ev_p, b_p, v_p, out_p = sys.argv[1:5]
ev = json.load(open(ev_p, encoding="utf-8"))
b = json.load(open(b_p, encoding="utf-8"))
v = json.load(open(v_p, encoding="utf-8"))
V = {x["i"]: x for x in v["labels"]}
ACCEPT_VERIFY = {2, 15, 21}
labels = {}
agree = 0
for i, c in enumerate(ev["cases"]):
    cid = c["case_id"]
    bl, vl = b["labels"][cid], V[i]
    assert vl["fn"].split("(")[0] in cid, (i, vl["fn"], cid)
    same = bl["class"] == vl["class"]
    agree += same
    if not same and i not in ACCEPT_VERIFY:
        raise SystemExit(f"정하지 않은 불일치 #{i} {cid}: baseline {bl['class']} / 검증 {vl['class']}")
    if same:
        lab = {"class": bl["class"], "why": bl["why"], "src": "agree"}
    else:
        lab = {"class": vl["class"], "why": vl["why"], "src": f"verify (baseline {bl['class']} 에서 바꿈)"}
    lab["exit"] = bl["exit"]
    labels[cid] = lab
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:12]
body = {"tool": ev["tool"], "run": ev["run"], "evidence_sha256_12": sha(ev_p),
        "sources": {"baseline": sha(b_p), "verify": sha(v_p)}, "agree": agree, "n": len(labels), "labels": labels}
with open(out_p, "w", encoding="utf-8", newline="\n") as f:
    json.dump(body, f, ensure_ascii=False, indent=1)
print(json.dumps({"agree": agree, "n": len(labels)}))
