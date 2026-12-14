"""(LOG_impl I-137) 생성기 표본 고르기 — 이미 다룬 목록(pilot = I-120 cases_pilot_b14 의 정의 ∪ tuning_v1b·v2·v3.defs.txt) 안에서
sem_tags(I-126)의 loop_body_return 에 "callee" 가 든 함수. 출력: lbr_callee_defs.txt(정의 id 정렬)·요약 한 줄."""
import json, pathlib
R = pathlib.Path("evaluation/reviews/runlogs")
T = pathlib.Path("evaluation/baselines/tuning")
src = {}
for cp in sorted((R / "I-2026-12-14-120/cases_pilot_b14").rglob("*.json")):
    if cp.name == "manifest.json":
        continue
    c = json.loads(cp.read_text(encoding="utf-8"))
    if "definition_id" in c:
        src.setdefault(c["definition_id"], set()).add("pilot")
for v in ("v1b", "v2", "v3"):
    for l in (T / ("tuning_%s.defs.txt" % v)).read_text(encoding="utf-8").splitlines():
        l = l.strip()
        if l and not l.startswith("#"):
            src.setdefault(l, set()).add(v)
tags = {}
for l in open(R / "I-2026-12-14-126/sem_tags.jsonl", encoding="utf-8"):
    r = json.loads(l)
    tags[r["definition_id"]] = r.get("tags", {}).get("loop_body_return", [])
missing = [d for d in src if d not in tags]
pick = sorted(d for d in src if "callee" in tags.get(d, []))
(pathlib.Path(__file__).parent / "lbr_callee_defs.txt").write_text("".join(d + "\n" for d in pick), encoding="utf-8")
print(json.dumps({"universe": len(src), "by_src": {k: sum(1 for s in src.values() if k in s) for k in ("pilot", "v1b", "v2", "v3")},
                  "no_tag_row": len(missing), "picked": len(pick),
                  "picked_src": {d: sorted(src[d]) for d in pick}}, ensure_ascii=False, indent=1))
