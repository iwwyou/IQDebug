"""(B-2026-12-15-17) tv4b15 대 tv4hf 함수별 차이를 나눈다.
- 새 기록 필드(block_harness_default, deploy 의 base_block_timestamp·genesis_timestamp·hardfork)만 다른 함수 = new_fields_only.
- 그 밖 차이가 있으면 키 목록과, 멈춤 꼴(H 첫 실패·exit.kind·panic_code·error_string·revert_location·cause) 변화 여부.
- 시각 읽기: 두 실행 중 하나라도 opcode TIMESTAMP 가 있고 케이스 context 에 block.timestamp 가 없는 함수(기준 시각 변화의 영향 후보).
사용: classify_tv4hf.py <옛 jsonl> <새 jsonl> <케이스 폴더> <출력 json>"""
import json, sys, glob, os

old, new, cdir, out = sys.argv[1:5]
ld = lambda p: {json.loads(l)["function_id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()}
a, b = ld(old), ld(new)
ctx = {}
for p in glob.glob(os.path.join(cdir, "*", "*.json")):
    d = json.load(open(p, encoding="utf-8"))
    ctx[d["case_id"]] = d.get("context") or {}
SKIP = {"sec_function", "harness_version", "inject_plan", "block_harness_default"}
NEW_DEPLOY = {"base_block_timestamp", "genesis_timestamp", "hardfork"}


def shape(r):
    h = next(((k, v.get("reason")) for k, v in (r.get("H") or {}).items() if not v.get("ok")), None)
    ex = r.get("exit") or {}
    return {"H": h, **{k: ex.get(k) for k in ("kind", "panic_code", "error_string", "revert_location", "cause")}}


def reads_ts(r):
    return any(isinstance(v, dict) and v.get("TIMESTAMP") for v in (r.get("opcodes") or {}).values())


res = {"new_fields_only": [], "changed": [], "time_readers_unset": []}
for f in sorted(a):
    x, y = a[f], b[f]
    keys = [k for k in (set(x) | set(y)) - SKIP if x.get(k) != y.get(k)]
    if "deploy" in keys:
        dx = {k: v for k, v in (x.get("deploy") or {}).items() if k not in NEW_DEPLOY}
        dy = {k: v for k, v in (y.get("deploy") or {}).items() if k not in NEW_DEPLOY}
        if dx == dy:
            keys.remove("deploy")
    tr = (reads_ts(x) or reads_ts(y)) and "block.timestamp" not in ctx.get(y["case_id"], {})
    if tr:
        res["time_readers_unset"].append(f)
    if not keys:
        res["new_fields_only"].append(f)
        continue
    so, sn = shape(x), shape(y)
    res["changed"].append({"function_id": f, "keys": sorted(keys), "shape_changed": so != sn, "old_shape": so, "new_shape": sn,
                           "reads_timestamp_unset": tr, "old_steps": x.get("n_steps"), "new_steps": y.get("n_steps"),
                           "old_path": x.get("path_sig"), "new_path": y.get("path_sig")})
json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("new_fields_only", len(res["new_fields_only"]), "changed", len(res["changed"]),
      "shape_changed", sum(c["shape_changed"] for c in res["changed"]), "time_readers_unset", len(res["time_readers_unset"]))
for c in res["changed"]:
    print(("SHAPE " if c["shape_changed"] else "      ") + ("TS " if c["reads_timestamp_unset"] else "   ") + c["function_id"].split("::")[1][:70], c["keys"])
    if c["shape_changed"]:
        print("        old", c["old_shape"]); print("        new", c["new_shape"])
