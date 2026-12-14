"""(LOG_impl I-126) baseline 용 집계 — sem_tags.jsonl 을 정의 id 목록(--defs, 한 줄에 하나)으로 걸러 태그별 함수 수를 낸다.
구현 세션은 이 스크립트를 쓰기만 하고 돌리지 않는다(봉인: 2,503 목록은 baseline 것). 사례는 baseline 이 --examples 로 고른다.
나오는 것: 태그별 함수 수(전체·자리별 own/modifier/callee/this/closure), 데이터셋 계층(T1·T2)별 수,
루프 본문 return(논문 세션 정의 — 대상 자신의 본문: own) 분자와 두 분모(선정 함수 T1·T2, 그중 own 루프가 있는 함수), 걸음 실패 수.
사용: agg_sem.py --tags sem_tags.jsonl --defs <목록> --out <json> [--examples 3]"""
import argparse, collections, json
ap = argparse.ArgumentParser()
ap.add_argument("--tags", required=True); ap.add_argument("--defs", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--examples", type=int, default=0)
a = ap.parse_args()
keep = {l.strip() for l in open(a.defs, encoding="utf-8") if l.strip()}
rows = [r for r in (json.loads(l) for l in open(a.tags, encoding="utf-8")) if r["definition_id"] in keep]
by_tag, by_lab, by_tier, ex = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(list)
tier_n, fail = collections.Counter(), collections.Counter()
lr = {"num": collections.Counter(), "den_selected": collections.Counter(), "den_own_loop": collections.Counter()}
for r in rows:
    tier = r.get("tier") or "?"
    tier_n[tier] += 1
    lr["den_selected"][tier] += 1
    if "error" in r or r.get("no_walk"):
        fail["error" if "error" in r else "no_walk"] += 1
        continue
    tg = r.get("tags") or {}
    for t, labs in tg.items():
        by_tag[t] += 1
        by_tier[(t, tier)] += 1
        for l in labs:
            by_lab[(t, l)] += 1
        if a.examples and len(ex[t]) < a.examples:
            ex[t].append({"definition_id": r["definition_id"], "ex": (r.get("ex") or {}).get(t, [])})
    if "own" in tg.get("loop", []):
        lr["den_own_loop"][tier] += 1
    if "own" in tg.get("loop_body_return", []):
        lr["num"][tier] += 1
out = {"functions": len(rows), "defs_given": len(keep), "defs_missing_in_tags": len(keep) - len(rows), "walk_fail": dict(fail),
       "tier_functions": dict(tier_n),
       "tags": {t: {"functions": n, "by_where": {l: c for (tt, l), c in sorted(by_lab.items()) if tt == t},
                    "by_tier": {ti: c for (tt, ti), c in sorted(by_tier.items()) if tt == t}} for t, n in sorted(by_tag.items())},
       "loop_body_return_own": {k: dict(v) for k, v in lr.items()}}
if a.examples:
    out["examples"] = dict(ex)
open(a.out, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
print("functions", len(rows), "tags", len(by_tag))
