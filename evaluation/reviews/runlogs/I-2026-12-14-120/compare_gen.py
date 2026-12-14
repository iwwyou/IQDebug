"""(LOG_impl I-120) d2-b.13 케이스 대 d2-b.14 케이스 실측 비교 — t1b 150·파일럿 100(옛 = I-116)·tuning_v2 150(옛 = baseline tuning/cases_tuning_v2, d2-b.13).
함수마다 입력 값·빈칸 행·completeness·엔진 판정·z3 상태를 비교한다. 기대: 값 변화 0, 바뀌는 것은 빈칸 calldata_read 행이 더해진 함수뿐(27-62).
판 문자열(generator·base_point.version)은 기록 차이로 세지 않는다. → compare_gen.json"""
import collections, glob, json, pathlib
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]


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


def strip(c, drop_cd=False):
    c = json.loads(json.dumps(c))
    c.pop("generator", None)
    c["base_point"].pop("version", None)
    if drop_cd:
        c["unfilled"] = [u for u in c["unfilled"] if u.get("code") != "calldata_read"]
        c.pop("completeness", None)
    return c


def cmp(old_dir, new_dir, name):
    old, new = load(old_dir), load(new_dir)
    rows, c = [], collections.Counter()
    for did in sorted(set(new) | set(old)):
        n, o = new.get(did), old.get(did)
        if o is None or n is None:
            c["missing_old" if o is None else "missing_new"] += 1
            continue
        if strip(o) == strip(n):
            continue
        cd = [u for u in n["unfilled"] if u.get("code") == "calldata_read"]
        row = {"definition_id": did, "fn": "%s.%s" % (n["contract"], n["function"]),
               "completeness": [o["completeness"], n["completeness"]], "engine_check": [o["engine_check"]["status"], n["engine_check"]["status"]],
               "values_changed": vals(o) != vals(n), "calldata_read": [u["slot"] for u in cd],
               "only_calldata_rows": strip(o, True) == strip(n, True) and bool(cd)}
        rows.append(row)
        c["fn_changed"] += 1
        c["fn_values_changed"] += row["values_changed"]
        c["fn_completeness_changed"] += row["completeness"][0] != row["completeness"][1]
        c["fn_engine_check_changed"] += row["engine_check"][0] != row["engine_check"][1]
        c["fn_only_calldata_rows"] += row["only_calldata_rows"]
        c["fn_other_diff"] += not row["only_calldata_rows"]
    c["functions_new"], c["functions_old"] = len(new), len(old)
    c["completeness_new"] = dict(collections.Counter(x["completeness"] for x in new.values()))
    c["completeness_old"] = dict(collections.Counter(x["completeness"] for x in old.values()))
    return {"set": name, "counts": dict(sorted(c.items(), key=lambda kv: kv[0])), "rows": rows}


I116 = D.parent / "I-2026-12-14-116"
res = [cmp(I116 / "cases_t1b_b13", D / "cases_t1b_b14", "t1b150"),
       cmp(I116 / "cases_pilot_b13", D / "cases_pilot_b14", "pilot100"),
       cmp(REPO / "evaluation" / "baselines" / "tuning" / "cases_tuning_v2", D / "cases_tuning_v2_b14", "tuning_v2")]
(D / "compare_gen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for r in res:
    print(r["set"], json.dumps(r["counts"], ensure_ascii=False))
    for x in r["rows"]:
        print("  ", x["fn"], x["completeness"], x["engine_check"], "values_changed" if x["values_changed"] else "", x["calldata_read"],
              "only_cd" if x["only_calldata_rows"] else "OTHER")
