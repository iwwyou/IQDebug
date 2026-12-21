# -*- coding: utf-8 -*-
"""부른 함수 안의 값 — 표(CALLEE_VALUES_DESIGN.md 3 절 2). 대상 본문의 표(stmt_metrics.table)를 고치지 않고 그대로 부른다. 엔진 없음.
usage(저장소 뿌리): callee_metrics.py <callee_compare 의 결과 폴더> <낼 이름.json>
다른 점은 둘: (1) 한 줄 = 부른 길 하나(대상 본문의 표는 한 줄 = 대상 함수 하나). (2) "본문마다 한 번" 의 무게는 부른 함수의 본문(fn)마다 1.
수는 baselines/<이름> 에, 틀린 답과 넓어진 자리의 이름은 그 폴더의 places.json 에. 대상 본문의 표와 합치지 않는다(3 절 2)."""
import collections, json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import stmt_metrics as M      # noqa: E402
C = collections.Counter


def main(d, name):
    d = pathlib.Path(d); R = [json.loads(l) for f in sorted(d.glob("rows_*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(R) == len({r["case_id"] for r in R})
    n = C(r["fn"] for r in R); wt = {r["case_id"]: 1 / n[r["fn"]] for r in R}
    res = {"길": len(R), "대상 함수": len({r["host"] for r in R}), "부른 함수(본문)": len(n), "건너뜀": dict(C(r["skip"] for r in R if r.get("skip"))), "쓰지 않은 것": dict(sum((C(r["no"]) for r in R), C()))}; places = {}
    for w in M.NAME: res[M.NAME[w]], places[w] = M.table([r for r in R if not r.get("skip")], w, wt)
    places["틀림"] = [[r["case_id"], w, P["at"], s, q, j] for r in R for P in r["points"] for w, W in P["w"].items() for s in ("in", "out") for q, j in W[s].items() if j[0] == "wrong"] + [[r["case_id"], w, P["at"], "갈 수 없음"] for r in R for P in r["points"] for w, W in P["w"].items() if W["dead"]]
    (d / "places.json").write_text(json.dumps(places, ensure_ascii=False), encoding="utf-8"); (M.B / name).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"); return res


if __name__ == "__main__":
    for k, v in main(sys.argv[1], sys.argv[2]).items():
        print("==", k, "" if isinstance(v, dict) and len(str(v)) > 400 else json.dumps(v, ensure_ascii=False))
        if isinstance(v, dict) and len(str(v)) > 400:
            for a, b in v.items(): print("  ", a, json.dumps(b, ensure_ascii=False)[:600])
