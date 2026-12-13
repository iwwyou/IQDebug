"""b11 최종 판정 파일 만들기(B-2026-12-14-04). 이어 쓴 판정(evidence 의 carried 이고 inputs_changed 가 빈 것) + 새 합의 판정.
사용: python make_labels_b11_final.py  (이 폴더에서) → labels_b11_final.json"""
import json, hashlib
ev = json.load(open("b11_evidence/evidence.json", encoding="utf-8"))
new = json.load(open("baseline_labels_b11_new.json", encoding="utf-8"))["labels"]
lab = dict(new)
for e in ev["cases"]:
    if e["carried"] and not e["inputs_changed"]:
        ex = e["exit"]
        lab[e["case_id"]] = {"class": e["carried_label"]["class"], "why": e["carried_label"]["why"], "carried_from": "b10h_ga100",
                             "exit": {"kind": ex["kind"], "panic_code": ex["panic_code"], "error_string": ex["error_string"],
                                      "loc": ex["revert_location"]["id"]}}
assert len(lab) == 14
body = json.dumps({"tool": "stop-causes-3", "run": "b11_ga100", "by": "baseline+verify 합의",
                   "sources": {"carried": "labels_b10h_final.json 81b348a8…(inputs_changed 빈 12)",
                               "new": "baseline_labels_b11_new.json 4dd8b0b1…(verify fc6188e1… 와 2/2 일치)"},
                   "labels": lab}, ensure_ascii=False, indent=1).encode("utf-8")
open("labels_b11_final.json", "wb").write(body)
print(hashlib.sha256(body).hexdigest()[:12])
