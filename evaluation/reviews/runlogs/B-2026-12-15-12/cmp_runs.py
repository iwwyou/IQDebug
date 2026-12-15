"""(B-2026-12-15-12) 같은 표본의 두 실행 결과(jsonl)를 함수별로 비교한다.
사용: cmp_runs.py <옛 jsonl> <새 jsonl> <출력 json>
- function_id 로 짝짓는다. 한쪽에만 있는 함수는 따로 적는다.
- 비교에서 빼는 키: sec_function(시간), harness_version(판 표시), inject_plan(계획 파일 이름·해시 — 계획 내용 차이는 materialize·prep 등으로 드러난다).
- 다른 키는 모두 적는다. 요약 줄에는 처음 실패한 H 단계·이유, exit.kind·panic_code, n_steps, path_sig 를 옛→새 로 보인다."""
import json, pathlib, sys

old, new, out = (pathlib.Path(x) for x in sys.argv[1:4])
SKIP = {"sec_function", "harness_version", "inject_plan"}


def load(p):
    return {r["function_id"]: r for r in (json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip())}


def brief(r):
    hf = next((f"{k}:{v.get('reason')}" for k, v in (r.get("H") or {}).items() if not v.get("ok")), "H ok")
    ex = r.get("exit") or {}
    return f"{hf} | {ex.get('kind')} {ex.get('panic_code') or ''} | steps {r.get('n_steps')} | path {r.get('path_sig')}"


a, b = load(old), load(new)
res = {"old": str(old), "new": str(new), "only_old": sorted(set(a) - set(b)), "only_new": sorted(set(b) - set(a)),
       "same": 0, "changed": []}
for fid in sorted(set(a) & set(b)):
    x, y = a[fid], b[fid]
    keys = sorted(k for k in (set(x) | set(y)) - SKIP if x.get(k) != y.get(k))
    if not keys:
        res["same"] += 1
        continue
    res["changed"].append({"function_id": fid, "keys": keys, "old_brief": brief(x), "new_brief": brief(y),
                           "diff": {k: {"old": x.get(k), "new": y.get(k)} for k in keys}})
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"same {res['same']}  changed {len(res['changed'])}  only_old {len(res['only_old'])}  only_new {len(res['only_new'])}")
for c in res["changed"]:
    print(" ", c["function_id"], c["keys"])
    print("     old:", c["old_brief"])
    print("     new:", c["new_brief"])
