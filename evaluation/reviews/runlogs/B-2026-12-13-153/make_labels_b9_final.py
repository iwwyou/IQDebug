"""b9 최종 판정 파일 만들기(B-2026-12-13-154 의 인라인 합치기를 파일로 옮김, B-2026-12-13-159).
이어 쓴 판정(evidence 의 carried 이고 inputs_changed 가 빈 것, 판정은 carried_label) + 새 합의 판정(baseline_labels_b9_new.json).
사용: python make_labels_b9_final.py  (이 폴더에서) → labels_b9_final.json"""
import json, hashlib
ev = json.load(open("b9_evidence/evidence.json", encoding="utf-8"))
new = json.load(open("baseline_labels_b9_new.json", encoding="utf-8"))["labels"]
lab = dict(new)
for e in ev["cases"]:
    if e["carried"] and not e["inputs_changed"]:
        ex = e["exit"]
        lab[e["case_id"]] = {"class": e["carried_label"]["class"], "why": e["carried_label"]["why"], "carried_from": "b5_ga100c",
                             "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"], "error_string": ex["error_string"],
                                      "loc": ex["revert_location"]["id"]}}
assert len(lab) == 17
body = json.dumps({"tool": "stop-causes-3", "run": "b9_ga100", "by": "baseline+verify 합의",
                   "sources": {"carried": "baseline_labels_b5.json 57768c79…(inputs_changed 빈 9)",
                               "new": "baseline_labels_b9_new.json 3252a729…(verify b626b3bf… 와 8/8 일치)"},
                   "labels": lab}, ensure_ascii=False, indent=1).encode("utf-8")
open("labels_b9_final.json", "wb").write(body)
print(hashlib.sha256(body).hexdigest()[:12])
