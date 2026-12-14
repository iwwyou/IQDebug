"""(LOG_impl I-137) 생성기 표본 비교 — 새 케이스(case_id 별)를 고치기 전 엔진으로 만든 b14 케이스와 비교한다.
빼는 것: generator(판·엔진 커밋·지문) 전체와 base_point.version (I-134 와 같은 규칙). 참조 폴더에서 case_id 로 찾는다.
사용: cmp_gen137.py <새 케이스 폴더> <참조 폴더> [<참조 폴더> …]"""
import collections, json, pathlib, sys


def load(d):
    out = {}
    for cp in pathlib.Path(d).rglob("*.json"):
        if cp.name == "manifest.json":
            continue
        c = json.loads(cp.read_text(encoding="utf-8"))
        if "case_id" in c:
            out[c["case_id"]] = c
    return out


def norm(c):
    c = dict(c)
    c.pop("generator", None)
    c.pop("file", None) if False else None
    bp = dict(c.get("base_point") or {})
    bp.pop("version", None)
    c["base_point"] = bp
    return c


new = load(sys.argv[1])
ref = {}
for d in sys.argv[2:]:
    for k, v in load(d).items():
        ref.setdefault(k, (d, v))
res = collections.Counter()
diff = []
for k in sorted(new):
    if k not in ref:
        res["no_ref"] += 1
        diff.append({"case_id": k, "why": "no_ref"})
        continue
    a, b = norm(ref[k][1]), norm(new[k])
    if a == b:
        res["same"] += 1
        continue
    res["diff"] += 1
    keys = sorted(x for x in set(a) | set(b) if a.get(x) != b.get(x))
    diff.append({"case_id": k, "ref": pathlib.Path(ref[k][0]).name, "keys": keys,
                 "completeness": [a.get("completeness"), b.get("completeness")],
                 "engine_check": [a.get("engine_check"), b.get("engine_check")] if "engine_check" in keys else None})
newdefs = {c["definition_id"] for c in new.values()}
print(json.dumps({"new_cases": len(new), "new_defs": len(newdefs), "counts": dict(res), "diff": diff}, ensure_ascii=False, indent=1, default=str))
