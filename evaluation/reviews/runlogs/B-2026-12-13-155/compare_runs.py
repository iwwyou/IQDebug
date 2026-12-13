"""두 기준 실행 비교(B-2026-12-13-155, B-153 compare_b9_b5.py 를 인자화). 사용: compare_runs.py <새 실행> <옛 실행> <출력 json>
추가: (ㄱ) 옛 실행에서 정상인 함수 중 새 실행에서 멈춘 함수 목록(new_stops_from_normal). 실행 기록과 케이스 파일만 읽는다.
1) exit 분포(두 실행) 2) 정상↔멈춤 바뀐 함수 3) 케이스 입력이 같은 함수(stop_causes.inputs_changed == [])의 exit 꼴·path_sig 동일 여부
4) 케이스 JSON 에서 입력 밖으로 바뀐 최상위 키(generator 판 정보 제외) 집계 — "입력 같음" 정의의 범위를 보이기 위해."""
import collections, json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, H)
import stop_causes as S
NEW, OLD, OUT = sys.argv[1], sys.argv[2], sys.argv[3]

def rows(n):
    return {json.loads(l)["case_id"]: json.loads(l) for l in open(os.path.join(H, "results", "exec", n + ".jsonl"), encoding="utf-8")}

def state(r):
    h = r.get("H") or {}
    if any(not v["ok"] for v in h.values()):
        return "H:" + ",".join(f"{k}:{v.get('reason')}" for k, v in h.items() if not v["ok"])
    ex = r.get("exit") or {}
    return ex.get("kind") + ((" " + ex["panic_code"]) if ex.get("panic_code") else "")

def dist(rs):
    return dict(sorted(collections.Counter(state(r) for r in rs.values()).items()))

n, o = rows(NEW), rows(OLD)
_, mn, _ = S.load_run(NEW); _, mo, _ = S.load_run(OLD)
cdn, ln = S.load_cases(mn); cdo, lo = S.load_cases(mo)
out = {"new": NEW, "old": OLD, "dist": {NEW: dist(n), OLD: dist(o)}, "only_in_one": sorted(set(n) ^ set(o))}
flip, same_in, diff_in, nonin_keys = [], [], [], collections.Counter()
for cid in sorted(set(n) & set(o)):
    sn, so = state(n[cid]), state(o[cid])
    if (sn == "normal") != (so == "normal"):
        flip.append({"case_id": cid, "old": so, "new": sn})
    cn = json.load(open(os.path.join(cdn, ln[cid]), encoding="utf-8"))
    co = json.load(open(os.path.join(cdo, lo[cid]), encoding="utf-8"))
    ch = S.inputs_changed(co, cn)
    for k in set(cn) | set(co):
        if k not in ("generator", "params", "state", "externals", "unfilled", "context", "sender", "value") and cn.get(k) != co.get(k):
            nonin_keys[k] += 1
    if ch:
        diff_in.append({"case_id": cid, "inputs_changed": ch[:12], "n_changed": len(ch)})
        continue
    en = S.exit_shape(n[cid]); eo = S.exit_shape(o[cid])
    same_in.append({"case_id": cid, "exit_same": en == eo and sn == so, "path_sig_same": n[cid].get("path_sig") == o[cid].get("path_sig"),
                    "old": so, "new": sn, "path_sig": [o[cid].get("path_sig"), n[cid].get("path_sig")]})
out["flip"] = flip
out["inputs_same"] = {"n": len(same_in), "exit_same": sum(x["exit_same"] for x in same_in),
                      "path_sig_same": sum(x["path_sig_same"] for x in same_in),
                      "mismatch": [x for x in same_in if not (x["exit_same"] and x["path_sig_same"])]}
out["inputs_differ"] = {"n": len(diff_in), "cases": diff_in}
out["non_input_keys_changed"] = dict(nonin_keys)
out["new_stops_from_normal"] = [x for x in flip if x["old"] == "normal"]
out["criterion_g_pass"] = len(out["new_stops_from_normal"]) == 0
json.dump(out, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("(ㄱ) 정상→멈춤", len(out["new_stops_from_normal"]), "통과" if out["criterion_g_pass"] else "불통과")
print(json.dumps({k: out[k] for k in ("dist", "only_in_one")}, ensure_ascii=False))
print("flip", len(flip)); [print("  ", x["case_id"].split("::")[-1][:60], x["old"], "->", x["new"]) for x in flip]
print("inputs_same", {k: v for k, v in out["inputs_same"].items() if k != "mismatch"}, "mismatch", len(out["inputs_same"]["mismatch"]))
print("inputs_differ", len(diff_in), "non_input_keys_changed", dict(nonin_keys))
