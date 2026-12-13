"""(LOG_impl I-115) d2-b.11 케이스 대 d2-b.12 케이스 실측 비교 — t1b 150(옛 = baselines/tuning/cases_tuning_v1b)·파일럿 100(옛 = Dataset/cases_b11).
함수마다 바뀐 입력 값·빈칸·판정을 모으고, 바뀐 칸을 기준점(B0 중심이 있는 칸)·z3(z3 changed 칸)·그 밖으로 나눈다. 원인 꼴 (가)–(사)는
walk_diff.json(AST 걸음 꼴)의 함수 목록과 케이스 기록으로 붙인다. → compare_gen.json"""
import collections, glob, json, pathlib
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
WD = json.loads((D / "walk_diff.json").read_text(encoding="utf-8")) if (D / "walk_diff.json").exists() else {"functions": {}}
TAG = {"ga_return_to_check": "가", "na_new_render": "나", "da_loop_start_dropped": "다", "ra_enum_eq": "라", "ma_pinned_index_keys": "마",
       "ba_env_new": "바", "ba_calls_new": "바", "sa_recv_new": "사"}
by_fn = collections.defaultdict(set)
for k, ids in WD["functions"].items():
    if k in TAG:
        for i in ids:
            by_fn[i].add(TAG[k])


def load(d):
    out = {}
    for f in glob.glob(str(d / "**" / "*__B0.json"), recursive=True):
        c = json.loads(pathlib.Path(f).read_text(encoding="utf-8"))
        out[c["definition_id"]] = c
    return out


def vals(c):
    v = {"sender": c["sender"], "value": c.get("value")}
    for p in c["params"]:
        v["P:" + p["name"]] = p.get("value")
        for fl in p.get("fields") or []:
            v["P:" + fl["path"]] = fl.get("value")
    for s in c["state"]:
        v["S:" + s["path"]] = s.get("value", s.get("length"))
    for x in c["externals"]:
        v["E:" + x["slot"]] = (x.get("value"), (x.get("call") or {}).get("receiver_address"))
    return v


def cmp(old_dir, new_dir, name):
    old, new = load(old_dir), load(new_dir)
    rows, c = [], collections.Counter()
    for did in sorted(new):
        n, o = new[did], old.get(did)
        if o is None:
            c["missing_old"] += 1
            continue
        vo, vn = vals(o), vals(n)
        diff = {k: [vo.get(k), vn.get(k)] for k in sorted(set(vo) | set(vn)) if vo.get(k) != vn.get(k)}
        uo = sorted("%s|%s" % (u.get("code"), u.get("slot")) for u in o["unfilled"])
        un = sorted("%s|%s" % (u.get("code"), u.get("slot")) for u in n["unfilled"])
        ec = [o["engine_check"]["status"], n["engine_check"]["status"]]
        cp = [o["completeness"], n["completeness"]]
        if not diff and uo == un and ec[0] == ec[1] and cp[0] == cp[1]:
            continue
        bpn, bpo = n["base_point"], o["base_point"]
        z3k = {x["slot"] for x in (bpn.get("z3") or {}).get("changed") or []} | {x["slot"] for x in (bpo.get("z3") or {}).get("changed") or []}
        b0k = set(bpn.get("centers") or {}) | set(bpo.get("centers") or {})
        part = collections.Counter()
        for k in diff:
            key = k.split(":", 1)[-1]
            hit = [s for s in (b0k | z3k) if key == s or key.startswith(s) or s.endswith(key)]
            part["z3" if any(s in z3k for s in hit) else "b0" if hit else "other"] += 1
        causes = set(by_fn.get(did, ()))
        if any(u.startswith("receiver_unresolved") for u in un):
            causes.add("사")
        if any(u.startswith("unimplemented_call") for u in set(un) - set(uo)):
            causes.add("바")
        row = {"definition_id": did, "fn": "%s.%s" % (n["contract"], n["function"]), "diff": diff,
               "unfilled_added": sorted(set(un) - set(uo)), "unfilled_removed": sorted(set(uo) - set(un)),
               "engine_check": ec, "completeness": cp, "by": dict(part), "causes": sorted(causes),
               "z3": [(bpo.get("z3") or {}).get("status"), (bpn.get("z3") or {}).get("status")]}
        rows.append(row)
        c["fn_changed"] += 1
        c["fn_values_changed"] += bool(diff)
        for k in part:
            c["fn_by_" + k] += 1
        c["fn_unfilled_changed"] += bool(row["unfilled_added"] or row["unfilled_removed"])
        c["fn_engine_check_changed"] += ec[0] != ec[1]
        c["fn_completeness_changed"] += cp[0] != cp[1]
        for x in causes:
            c["fn_cause_" + x] += 1
        if not causes:
            c["fn_cause_unattributed"] += 1
    c["functions"] = len(new)
    return {"set": name, "counts": dict(sorted(c.items())), "rows": rows}


res = [cmp(REPO / "evaluation/baselines/tuning/cases_tuning_v1b", D / "cases_t1b_b12", "t1b150"),
       cmp(REPO / "evaluation/Dataset/cases_b11", D / "cases_pilot_b12", "pilot100")]
(D / "compare_gen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for r in res:
    print(r["set"], json.dumps(r["counts"], ensure_ascii=False))
    for x in r["rows"]:
        print("  ", x["fn"], x["causes"], x["by"], x["engine_check"], x["completeness"], list(x["diff"])[:4], x["unfilled_added"][:3])
