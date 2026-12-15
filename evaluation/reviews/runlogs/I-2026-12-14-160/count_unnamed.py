"""(LOG_impl I-160) 이름 없는 파라미터 정적 규모 — 엔진 없음, 선정 2,653 함수의 target_functions 기록(params 이름)만. 함수 단위 수만."""
import collections, json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import f0_measure as F
c = collections.Counter()
for r in F.selected_files():
    for f in r["functions"]:
        if not f["selected"]:
            continue
        c["functions"] += 1
        n = sum(1 for p in f["params"] if not (p.get("name") or "").strip())
        c["unnamed_%s" % ("0" if n == 0 else "1" if n == 1 else "2+")] += 1
        names = [p.get("name") for p in f["params"] if (p.get("name") or "").strip()]
        c["dup_named"] += len(names) != len(set(names))
out = {"note": "선정 2,653 함수의 파라미터 이름(target_functions) — 이름 없는 파라미터 수별 함수 수. dup_named = 이름 있는 파라미터끼리 같은 이름(검사용).",
       "counts": dict(sorted(c.items()))}
(D / "unnamed_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False))
