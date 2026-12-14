"""(LOG_impl I-116) d2-b.12 케이스(I-115 cases_t1b_b12·cases_pilot_b12) 대 d2-b.13 케이스 실측 비교 — t1b 150·파일럿 100.
함수마다 바뀐 입력 값·빈칸·판정·z3 상태를 모으고 원인을 붙인다: (가) 새 케이스 z3.unfilled_zero 가 있음, (나) receiver_unresolved 행이 바뀜.
값은 같고 기록만 다른 함수(record_only)는 따로 센다(generator 판 문자열 제외). → compare_gen.json"""
import collections, glob, json, pathlib
D = pathlib.Path(__file__).resolve().parent
OLD = D.parent / "I-2026-12-14-115"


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


def strip(c):
    c = json.loads(json.dumps(c))
    c.pop("generator", None)
    c["base_point"].pop("version", None)                   # 판 문자열(d2-b.12 → d2-b.13)은 기록 차이로 세지 않는다
    return c


def cmp(old_dir, new_dir, name):
    old, new = load(old_dir), load(new_dir)
    rows, c = [], collections.Counter()
    zero_any = []
    for did in sorted(new):
        n, o = new[did], old.get(did)
        if o is None:
            c["missing_old"] += 1
            continue
        zn = n["base_point"].get("z3") or {}
        zo = o["base_point"].get("z3") or {}
        zn_cmp = {k: v for k, v in zn.items() if k != "unfilled_zero"}
        if not zn.get("unfilled_zero") and zn_cmp != zo:
            c["fn_z3_record_diff_without_zero"] += 1          # 0 대안을 쓰지 않은 함수의 z3 기록은 d2-b.12 와 같아야 한다
        if zn.get("unfilled_zero"):
            # 0 대안을 쓴 함수: 새 untranslated 는 옛 것의 부분 다중집합이어야 한다(번역된 것만 빠지고 새로 생기는 행은 없다)
            _k = lambda u: json.dumps(u, sort_keys=True)
            if collections.Counter(map(_k, zn.get("untranslated") or [])) - collections.Counter(map(_k, zo.get("untranslated") or [])):
                c["fn_zero_untranslated_not_subset"] += 1
            zero_any.append({"fn": "%s.%s" % (n["contract"], n["function"]), "definition_id": did, "unfilled_zero": zn["unfilled_zero"],
                             "z3": [zo.get("status"), zn.get("status")]})
        vo, vn = vals(o), vals(n)
        diff = {k: [vo.get(k), vn.get(k)] for k in sorted(set(vo) | set(vn)) if vo.get(k) != vn.get(k)}
        uo = sorted("%s|%s" % (u.get("code"), u.get("slot")) for u in o["unfilled"])
        un = sorted("%s|%s" % (u.get("code"), u.get("slot")) for u in n["unfilled"])
        ec = [o["engine_check"]["status"], n["engine_check"]["status"]]
        cp = [o["completeness"], n["completeness"]]
        zs = [zo.get("status"), zn.get("status")]
        if not diff and uo == un and ec[0] == ec[1] and cp[0] == cp[1] and zs[0] == zs[1]:
            if strip(o) != strip(n):
                c["fn_record_only"] += 1
                ks = sorted(k for k in set(strip(o)) | set(strip(n)) if strip(o).get(k) != strip(n).get(k))
                c.update("record_only_key:" + k for k in ks)
            continue
        causes = set()
        if zn.get("unfilled_zero"):
            causes.add("가")
        if [u for u in uo if u.startswith("receiver_unresolved")] != [u for u in un if u.startswith("receiver_unresolved")]:
            causes.add("나")
        z3k = {x["slot"] for x in zn.get("changed") or []} | {x["slot"] for x in zo.get("changed") or []}
        row = {"definition_id": did, "fn": "%s.%s" % (n["contract"], n["function"]), "diff": diff,
               "unfilled_added": sorted(set(un) - set(uo)), "unfilled_removed": sorted(set(uo) - set(un)),
               "engine_check": ec, "completeness": cp, "z3": zs, "z3_changed_slots": sorted(z3k),
               "unfilled_zero": zn.get("unfilled_zero"), "causes": sorted(causes)}
        rows.append(row)
        c["fn_changed"] += 1
        c["fn_values_changed"] += bool(diff)
        c["fn_unfilled_changed"] += bool(row["unfilled_added"] or row["unfilled_removed"])
        c["fn_engine_check_changed"] += ec[0] != ec[1]
        c["fn_completeness_changed"] += cp[0] != cp[1]
        c["fn_z3_status_changed"] += zs[0] != zs[1]
        for x in causes:
            c["fn_cause_" + x] += 1
        if not causes:
            c["fn_cause_unattributed"] += 1
    c["functions"] = len(new)
    c["fn_with_unfilled_zero"] = len(zero_any)
    c["receiver_unresolved_rows_new"] = sum(1 for x in new.values() for u in x["unfilled"] if u.get("code") == "receiver_unresolved")
    c["receiver_unresolved_rows_old"] = sum(1 for x in old.values() for u in x["unfilled"] if u.get("code") == "receiver_unresolved")
    return {"set": name, "counts": dict(sorted(c.items())), "rows": rows, "unfilled_zero_fns": zero_any}


res = [cmp(OLD / "cases_t1b_b12", D / "cases_t1b_b13", "t1b150"),
       cmp(OLD / "cases_pilot_b12", D / "cases_pilot_b13", "pilot100")]
(D / "compare_gen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for r in res:
    print(r["set"], json.dumps(r["counts"], ensure_ascii=False))
    for x in r["rows"]:
        print("  ", x["fn"], x["causes"], x["z3"], x["engine_check"], x["completeness"], x["diff"], x["unfilled_added"][:3], x["unfilled_removed"][:3])
    for x in r["unfilled_zero_fns"]:
        print("  zero:", x["fn"], x["z3"], [(u["roots"], u["kind"], u["where"]["src"]) for u in x["unfilled_zero"]])
