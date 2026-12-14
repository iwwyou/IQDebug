"""(LOG_impl I-142) b14 ↔ b15 케이스 비교 — case_id 로 짝짓고 generator·base_point.version 을 뺀 뒤 바뀐 자리를 경로 단위로 적는다.
externals 는 slot 으로 짝지어 비교한다. 사용: cmp_b15.py <b14 폴더> <b15 폴더>"""
import collections, json, pathlib, sys


def load(d):
    out = {}
    for cp in pathlib.Path(d).rglob("*.json"):
        if cp.name != "manifest.json":
            c = json.loads(cp.read_text(encoding="utf-8"))
            if "case_id" in c:
                out[c["case_id"]] = c
    return out


def norm(c):
    c = json.loads(json.dumps(c))
    c.pop("generator", None)
    (c.get("base_point") or {}).pop("version", None)
    c["externals"] = {x.get("slot"): x for x in c.get("externals") or []}
    return c


def diff(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            diff(a.get(k, "<없음>"), b.get(k, "<없음>"), path + [str(k)], out)
    elif a != b:
        out.append((".".join(path), a, b))


A, B = load(sys.argv[1]), load(sys.argv[2])
res, changed = collections.Counter(), []
for k in sorted(set(A) | set(B)):
    if k not in A or k not in B:
        res["only_" + ("b14" if k in A else "b15")] += 1
        continue
    d = []
    diff(norm(A[k]), norm(B[k]), [], d)
    if not d:
        res["same"] += 1
        continue
    res["diff"] += 1
    changed.append({"case_id": k, "definition_id": B[k].get("definition_id"),
                    "paths": [{"path": p, "b14": a, "b15": b} for p, a, b in d][:20],
                    "only_receiver_address": all(p.endswith(".call.receiver_address") for p, _, _ in d)})
print(json.dumps({"counts": dict(res), "changed": changed}, ensure_ascii=False, indent=1, default=str))
