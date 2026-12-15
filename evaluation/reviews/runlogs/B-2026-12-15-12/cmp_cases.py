"""(B-2026-12-15-12) 같은 정의 목록으로 만든 두 판의 케이스 폴더를 케이스 단위로 비교한다.
사용: cmp_cases.py <옛 폴더> <새 폴더> <출력 json>
- 케이스 파일은 폴더 안 상대 경로로 짝짓는다(manifest.json 제외).
- 판 표시(generator.version·generator.engine_commit·base_point.version)는 비교에서 뺀다. 나머지 최상위 키는 모두 비교한다.
- 다른 키마다 옛 값·새 값을 그대로 적는다(값이 길어도 자르지 않는다).
- manifest summary 는 generator·engine_commit·generated·evaluate_time_s 를 빼고 비교한다."""
import json, pathlib, sys, hashlib

old, new, out = (pathlib.Path(x) for x in sys.argv[1:4])
VOL_GEN = ("version", "engine_commit")
VOL_SUM = ("generator", "engine_commit", "generated", "evaluate_time_s")


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def norm(d):
    d = dict(d)
    g = dict(d.get("generator") or {})
    for k in VOL_GEN:
        g.pop(k, None)
    d["generator"] = g
    if isinstance(d.get("base_point"), dict):
        d["base_point"] = {k: v for k, v in d["base_point"].items() if k != "version"}
    return d


def files(root):
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*.json") if p.name != "manifest.json"}


fo, fn = files(old), files(new)
res = {"old": str(old), "new": str(new), "only_old": sorted(set(fo) - set(fn)), "only_new": sorted(set(fn) - set(fo)),
       "same": 0, "changed": []}
for rel in sorted(set(fo) & set(fn)):
    a, b = norm(load(fo[rel])), norm(load(fn[rel]))
    keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    if not keys:
        res["same"] += 1
        continue
    res["changed"].append({"file": rel, "case_id": b.get("case_id"), "keys": keys,
                           "diff": {k: {"old": a.get(k), "new": b.get(k)} for k in keys}})
mo, mn = load(old / "manifest.json"), load(new / "manifest.json")
so = {k: v for k, v in mo["summary"].items() if k not in VOL_SUM}
sn = {k: v for k, v in mn["summary"].items() if k not in VOL_SUM}
res["manifest_summary_diff"] = {k: {"old": so.get(k), "new": sn.get(k)} for k in sorted(set(so) | set(sn)) if so.get(k) != sn.get(k)}
res["manifest_other_diff"] = sorted(k for k in ("cases", "invalid") if mo.get(k) != mn.get(k))
res["manifest_sha256"] = {"old": hashlib.sha256((old / "manifest.json").read_bytes()).hexdigest(),
                          "new": hashlib.sha256((new / "manifest.json").read_bytes()).hexdigest()}
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(f"same {res['same']}  changed {len(res['changed'])}  only_old {len(res['only_old'])}  only_new {len(res['only_new'])}")
for c in res["changed"]:
    print(" ", c["case_id"], c["keys"])
print("summary diff:", list(res["manifest_summary_diff"]), " other:", res["manifest_other_diff"])
