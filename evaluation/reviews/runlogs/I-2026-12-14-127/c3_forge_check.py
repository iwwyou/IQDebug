"""(LOG_impl I-134) C3 회귀 (d) forge 대조 — 읽기만(anvil·forge 를 새로 돌리지 않는다).
baseline 의 기존 실행 기록(exec jsonl)에서 실제로 revert(또는 assert panic 0x01)로 끝난 B0 케이스가 있으면,
같은 입력(iqdebug 가 바이트 단위로 같은 케이스)의 C3 after 결과가 그 revert 를 놓치지 않았는지 본다.
위반 후보 = 실제 revert ∧ termination.mode ∈ {normal_only, none}(엔진이 v1 범위의 revert 도달이 없다고 함).
v1 밖의 원인(checked 산술 panic 0x11·0 나누기 0x12·배열 범위 0x32 등)은 C-37 범위 밖이라 따로 센다.
사용: c3_forge_check.py <after 출력> <exec jsonl> <실행 때 케이스 폴더> <replay 케이스 폴더>"""
import collections, json, pathlib, sys


def cases(d):
    out = {}
    for p in pathlib.Path(d).rglob("*.json"):
        if p.name == "manifest.json":
            continue
        c = json.loads(p.read_text(encoding="utf-8"))
        if "iqdebug" in c and "case_id" in c:
            out[c["case_id"]] = c
    return out


after = {r["case_id"]: r for r in (json.loads(l) for l in open(pathlib.Path(sys.argv[1]) / "rows.jsonl", encoding="utf-8"))
         if "case_id" in r}
ex = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
ce, cr = cases(sys.argv[3]), cases(sys.argv[4])
c = collections.Counter()
viol, outside = [], []
for r in ex:
    k = r.get("case_id")
    e = r.get("exit") or {}
    kind = e.get("kind")
    c["exec_" + str(kind)] += 1
    if k not in after or after[k].get("status") != "ok":
        c["no_after_ok"] += 1
        continue
    if k not in ce or k not in cr or json.dumps(ce[k]["iqdebug"], sort_keys=True) != json.dumps(cr[k]["iqdebug"], sort_keys=True):
        c["input_differs"] += 1
        continue
    c["same_input"] += 1
    t = (after[k].get("new_fields") or {}).get("termination") or {}
    mode = t.get("mode")
    c["mode_%s__exec_%s" % (mode, kind)] += 1
    rev = kind == "revert" or (kind == "panic" and str(e.get("panic_code")) in ("1", "0x01", "0x1"))
    if kind == "panic" and not rev:
        outside.append((k, e.get("panic_code"), mode))
    if rev and mode in ("normal_only", "none"):
        viol.append({"case_id": k, "exit": {x: e.get(x) for x in ("kind", "panic_code", "error_string", "revert_location", "cause")},
                     "mode": mode, "unknown": t.get("unknown"), "tags": t.get("tags")})
print(json.dumps({"counts": dict(c), "violations": viol, "outside_v1_panics": outside}, ensure_ascii=False, indent=1))
