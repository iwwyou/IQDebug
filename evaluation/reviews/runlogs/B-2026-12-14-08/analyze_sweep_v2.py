"""sweep_v2 집계(B-2026-12-14-08). 봉인 폴더를 읽고 집계와 실패·변화 목록만 낸다(성공 목록은 내지 않는다).

사용: python analyze_sweep_v2.py <baselines 폴더> <출력 json>
"""
import collections
import json
import pathlib
import sys

B = pathlib.Path(sys.argv[1]).resolve()
DST = pathlib.Path(sys.argv[2])


def cases(v):
    out = B / "sealed" / v
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    res = {}
    for cid, rel in m["cases"].items():
        res[cid] = json.loads((out / rel).read_text(encoding="utf-8"))
    crow = {}
    for x in (out / "_validate" / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        if x.strip():
            r = json.loads(x)
            crow[r["case_id"]] = r
    return res, crow


v1, r1 = cases("sweep_v1")
v2, r2 = cases("sweep_v2")
assert set(v1) == set(v2), "케이스 id 집합이 다르다"

rep = {}
# (나) z3 상태와 기준 B 의 z3_changed
st = collections.Counter(c["base_point"]["z3"]["status"] for c in v2.values())
rep["z3_status"] = dict(st)
rep["z3_unknown_reason"] = [{"definition_id": c["definition_id"], "unknown_reason": c["base_point"]["z3"].get("unknown_reason")}
                            for c in v2.values() if "unknown_reason" in c["base_point"]["z3"]]
zchg_f = [c for c in v2.values() if c["base_point"]["z3"]["changed"]]
rep["z3_changed_functions"] = len(zchg_f)
rep["z3_changed_slots"] = sum(len(c["base_point"]["z3"]["changed"]) for c in zchg_f)
cbz = [c for c in v2.values() if c["range"]["criterion_b"].get("z3_changed")]
rep["criterion_b_z3_changed_functions"] = len(cbz)
rep["criterion_b_z3_changed_rows"] = sum(len(c["range"]["criterion_b"]["z3_changed"]) for c in cbz)
rep["criterion_b_z3_changed_slots"] = sum(len({x["slot"] for x in c["range"]["criterion_b"]["z3_changed"]}) for c in cbz)
rep["z3_soft"] = {"total": sum(c["base_point"]["z3"]["soft_total"] for c in v2.values()),
                  "sat": sum(c["base_point"]["z3"]["soft_sat"] for c in v2.values())}
rep["z3_calls"] = sum(c["base_point"]["z3"]["calls"] for c in v2.values())
rep["z3_unsat"] = [{"definition_id": c["definition_id"], "unsat": c["base_point"]["z3"]["unsat"]}
                   for c in v2.values() if c["base_point"]["z3"]["unsat"]]
utr = collections.Counter()
for c in v2.values():
    for u in c["base_point"]["z3"]["untranslated"]:
        utr.update(u["why"])
rep["z3_untranslated_why"] = dict(utr.most_common())
rep["z3_untranslated_total"] = sum(len(c["base_point"]["z3"]["untranslated"]) for c in v2.values())
rep["z3_untranslated_functions"] = sum(1 for c in v2.values() if c["base_point"]["z3"]["untranslated"])

# (다) 산술 암묵 검사
ar = [c["base_point"]["z3"]["arith"] for c in v2.values()]
rep["arith"] = {"total": sum(a["total"] for a in ar), "unresolved": sum(a["unresolved"] for a in ar),
                "signed": sum(a["signed"] for a in ar),
                "functions_with_total": sum(1 for a in ar if a["total"]),
                "functions_with_unresolved": sum(1 for a in ar if a["unresolved"])}

# (라) unimplemented_call 빈칸
ui = [c for c in v2.values() if any(u.get("code") == "unimplemented_call" for u in c["unfilled"])]
rep["unimplemented_call"] = {"functions": len(ui), "slots": sum(sum(1 for u in c["unfilled"] if u.get("code") == "unimplemented_call") for c in ui),
                             "targets": len({c["target"] for c in ui})}
ui1 = [c for c in v1.values() if any(u.get("code") == "unimplemented_call" for u in c["unfilled"])]
rep["unimplemented_call_v1"] = {"functions": len(ui1), "slots": sum(sum(1 for u in c["unfilled"] if u.get("code") == "unimplemented_call") for c in ui1)}

# (마) 상한·오류·기준 B·unsatisfiable
rep["criterion_b"] = {
    "checked": sum(c["range"]["criterion_b"]["checked"] for c in v2.values()),
    "violation_functions": sum(1 for c in v2.values() if c["range"]["criterion_b"]["violations"]),
    "violations": sum(len(c["range"]["criterion_b"]["violations"]) for c in v2.values()),
    "type_tautology_functions": sum(1 for c in v2.values() if c["range"]["criterion_b"].get("type_tautology")),
    "type_tautology": sum(len(c["range"]["criterion_b"].get("type_tautology") or []) for c in v2.values()),
    "violation_list": [{"definition_id": c["definition_id"], "completeness": c["completeness"], "violations": c["range"]["criterion_b"]["violations"]}
                       for c in v2.values() if c["range"]["criterion_b"]["violations"]],
    "type_tautology_list": [{"definition_id": c["definition_id"], "type_tautology": c["range"]["criterion_b"]["type_tautology"]}
                            for c in v2.values() if c["range"]["criterion_b"].get("type_tautology")],
}


def conflicts(cs):
    kw, un, f = 0, 0, 0
    for c in cs.values():
        cf = c["base_point"]["conflicts"]
        if cf:
            f += 1
        for x in cf:
            if x.get("why") == "unsatisfiable":
                un += 1
            else:
                kw += 1
    return {"functions": f, "kept_wanted": kw, "unsatisfiable": un}


rep["base_conflicts_v1"] = conflicts(v1)
rep["base_conflicts_v2"] = conflicts(v2)
rep["unsatisfiable_list_v2"] = [{"definition_id": c["definition_id"], "conflicts": [x for x in c["base_point"]["conflicts"] if x.get("why") == "unsatisfiable"]}
                                for c in v2.values() if any(x.get("why") == "unsatisfiable" for x in c["base_point"]["conflicts"])]
rep["generation_cap_cases"] = sum(1 for c in v2.values() if c.get("generation_cap"))

# (가) 변화의 원인 — 빈칸 코드별 증감, full→partial 의 새 빈칸 코드, yul 로 바뀐 함수의 z3 변경 여부
def ucount(cs):
    return collections.Counter((u.get("code"), u.get("by")) for c in cs.values() for u in c["unfilled"])


u1, u2 = ucount(v1), ucount(v2)
rep["unfilled_code_delta"] = {f"{k[0]}/{k[1]}": [u1.get(k, 0), u2.get(k, 0)] for k in sorted(set(u1) | set(u2), key=str) if u1.get(k, 0) != u2.get(k, 0)}
fp = []
for cid in v2:
    a, b = v1[cid], v2[cid]
    if a["completeness"] != b["completeness"]:
        sa = collections.Counter((u.get("code"), u.get("by")) for u in a["unfilled"])
        sb = collections.Counter((u.get("code"), u.get("by")) for u in b["unfilled"])
        fp.append({"definition_id": b["definition_id"], "prev": [a["completeness"], a.get("unsupported_reason")],
                   "cur": [b["completeness"], b.get("unsupported_reason")],
                   "unfilled_added": [f"{k[0]}/{k[1]}" for k in (sb - sa).elements()],
                   "unfilled_removed": [f"{k[0]}/{k[1]}" for k in (sa - sb).elements()],
                   "engine_check": [a["engine_check"]["status"], b["engine_check"]["status"]],
                   "z3_status": b["base_point"]["z3"]["status"]})
rep["completeness_changed"] = fp
rep["completeness_changed_added_codes"] = dict(collections.Counter(x for r in fp for x in r["unfilled_added"]))
ec = []
for cid in v2:
    a, b = v1[cid]["engine_check"]["status"], v2[cid]["engine_check"]["status"]
    if a != b:
        ec.append({"definition_id": v2[cid]["definition_id"], "prev": a, "cur": b, "z3_status": v2[cid]["base_point"]["z3"]["status"],
                   "z3_changed_slots": len(v2[cid]["base_point"]["z3"]["changed"]),
                   "first": (v2[cid]["engine_check"].get("first") or "")[:160]})
rep["engine_check_changed"] = ec

# 내용 변화: z3 블록·base_point.version·generator 를 빼고도 바뀐 케이스 수
def core(c):
    c = json.loads(json.dumps(c))
    c.pop("generator", None)
    c.pop("generation_cap", None)
    c["base_point"].pop("z3", None)
    c["base_point"].pop("version", None)
    c["range"]["criterion_b"].pop("z3_changed", None)
    if isinstance(c.get("engine_check"), dict):
        c["engine_check"].pop("first", None)
    return json.dumps(c, sort_keys=True, ensure_ascii=False)


same_core = sum(1 for cid in v2 if core(v1[cid]) == core(v2[cid]))
rep["content_same_without_z3_version"] = same_core
rep["content_changed_without_z3_version"] = len(v2) - same_core
# 바뀐 최상위 칸 분포
top = collections.Counter()
for cid in v2:
    a, b = json.loads(core(v1[cid])), json.loads(core(v2[cid]))
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
                for kk in sorted(set(a[k]) | set(b[k])):
                    if a[k].get(kk) != b[k].get(kk):
                        top[f"{k}.{kk}"] += 1
            else:
                top[k] += 1
rep["changed_fields"] = dict(top.most_common())
# z3 이 값을 바꾼 함수 중 내용 변화가 z3 칸에서 온 것과 그 밖
rep["changed_core_with_z3_changed"] = sum(1 for cid in v2 if core(v1[cid]) != core(v2[cid]) and v2[cid]["base_point"]["z3"]["changed"])

DST.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
small = {k: v for k, v in rep.items() if not isinstance(v, list)}
print(json.dumps(small, ensure_ascii=False, indent=1))
print("lists:", {k: len(v) for k, v in rep.items() if isinstance(v, list)})
