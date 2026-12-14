"""(B-2026-12-14-22) t1b 재실행(d2-b.13 케이스 + 하네스 9040f2f4d13e) 대 옛 t1b 함수별 대조.
옛 기준 = t1b(d2-b.11 케이스, 하네스 bded6a525043) 위에 t1b_hfix3(같은 케이스, 하네스 9040f2f4d13e) 3 행을 덮어쓴 것.
함수마다: 케이스 입력 바뀜(stop_causes.inputs_changed), 케이스 기록(completeness·unfilled·unsupported) 바뀜,
상태(H 실패 이유 또는 exit 꼴), exit_shape, path_sig, depth, n_steps 를 비교한다. 사용: compare_t1b_b13.py <새 실행> <출력 json>"""
import collections, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
NEW, OUT = sys.argv[1], sys.argv[2]


def rows(n):
    return {json.loads(l)["case_id"]: json.loads(l) for l in open(os.path.join(H, "results", "exec", n + ".jsonl"), encoding="utf-8")}


def state(r):
    h = r.get("H") or {}
    if any(not v["ok"] for v in h.values()):
        return "H:" + ",".join(f"{k}:{v.get('reason')}" for k, v in h.items() if not v["ok"])
    ex = r.get("exit") or {}
    return ex.get("kind") + ((" " + ex["panic_code"]) if ex.get("panic_code") else "")


def rec(c):
    return {"completeness": c.get("completeness"), "unsupported_reasons": sorted(c.get("unsupported_reasons") or []),
            "unfilled": sorted(f"{u.get('code')}|{u.get('slot')}" for u in c.get("unfilled") or [])}


n, o, fx = rows(NEW), rows("t1b"), rows("t1b_hfix3")
o.update(fx)
_, mn, _ = S.load_run(NEW); _, mo, _ = S.load_run("t1b")
cdn, ln = S.load_cases(mn); cdo, lo = S.load_cases(mo)
res = {"new": NEW, "old": "t1b + t1b_hfix3(%d)" % len(fx), "only_in_one": sorted(set(n) ^ set(o)),
       "dist": {"new": dict(sorted(collections.Counter(state(r) for r in n.values()).items())),
                "old": dict(sorted(collections.Counter(state(r) for r in o.values()).items()))},
       "functions": []}
for cid in sorted(set(n) & set(o)):
    cn = json.load(open(os.path.join(cdn, ln[cid]), encoding="utf-8"))
    co = json.load(open(os.path.join(cdo, lo[cid]), encoding="utf-8"))
    rn, ro = n[cid], o[cid]
    x = {"case_id": cid, "hfix3": cid in fx,
         "inputs_changed": S.inputs_changed(co, cn),
         "record_changed": {k: [rec(co)[k], rec(cn)[k]] for k in rec(cn) if rec(cn)[k] != rec(co)[k]},
         "state": [state(ro), state(rn)],
         "exit_same": S.exit_shape(rn) == S.exit_shape(ro),
         "path_sig_same": rn.get("path_sig") == ro.get("path_sig"),
         "depth_same": rn.get("depth") == ro.get("depth"),
         "n_steps": [ro.get("n_steps"), rn.get("n_steps")]}
    x["run_same"] = x["state"][0] == x["state"][1] and x["exit_same"] and x["path_sig_same"] and x["depth_same"] and x["n_steps"][0] == x["n_steps"][1]
    res["functions"].append(x)
F = res["functions"]
res["summary"] = {
    "n": len(F),
    "inputs_same": sum(not x["inputs_changed"] for x in F),
    "inputs_same_run_differs": [x["case_id"] for x in F if not x["inputs_changed"] and not x["run_same"]],
    "inputs_changed": [x["case_id"] for x in F if x["inputs_changed"]],
    "record_changed_only": [x["case_id"] for x in F if not x["inputs_changed"] and x["record_changed"]],
    "state_changed": [{"case_id": x["case_id"], "old": x["state"][0], "new": x["state"][1]} for x in F if x["state"][0] != x["state"][1]],
    "new_H_fail": [x["case_id"] for x in F if x["state"][1].startswith("H:") and not x["state"][0].startswith("H:")],
    "normal_to_stop": [x["case_id"] for x in F if x["state"][0] == "normal" and x["state"][1] != "normal"],
}
json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
s = res["summary"]
print(json.dumps({"only_in_one": res["only_in_one"], "dist": res["dist"]}, ensure_ascii=False))
print("n", s["n"], "inputs_same", s["inputs_same"], "inputs_same_run_differs", len(s["inputs_same_run_differs"]),
      "inputs_changed", len(s["inputs_changed"]), "record_changed_only", len(s["record_changed_only"]))
for x in F:
    if x["inputs_changed"] or x["record_changed"] or not x["run_same"]:
        print(" ", x["case_id"].split("::")[-1][:70], "| in", len(x["inputs_changed"]), "| rec", list(x["record_changed"]),
              "|", x["state"][0], "->", x["state"][1], "| exit", x["exit_same"], "path", x["path_sig_same"], "depth", x["depth_same"], "steps", x["n_steps"])
print("state_changed", s["state_changed"]); print("new_H_fail", s["new_H_fail"]); print("normal_to_stop", s["normal_to_stop"])
