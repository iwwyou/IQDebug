# -*- coding: utf-8 -*-
"""문장마다의 값 — 표의 판 b. 판 a(stmt_metrics.py)를 고치지 않고 부른 뒤, 까닭 "조건이 다른 변수를 읽음" 의 자리를 더해 까닭의 두 칸만 다시 낸다(cond_other.py).
usage(저장소 뿌리): stmt_metrics_b.py <stmt_compare 의 결과 폴더> <낼 이름.json> <판 a 의 이름.json>
판 a 의 표와 까닭 두 칸 말고 모두 같은지를 찍는다. 자리의 이름은 그 폴더의 places_b.json 에."""
import json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import cond_other as O, stmt_metrics as X      # noqa: E402
C = O.C


def main(d, name, base):
    d = pathlib.Path(d); R = [json.loads(l) for f in sorted(d.glob("rows_*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(R) == len({r["case_id"] for r in R})
    H = {x["case_id"]: x["body"] for x in map(json.loads, open(X.B / "body_hash.jsonl", encoding="utf-8"))}; n = C(H[r["case_id"]] for r in R); wt = {r["case_id"]: 1 / n[H[r["case_id"]]] for r in R}
    res = {"함수": len(R), "건너뜀": dict(C(r["skip"] for r in R if r.get("skip"))), "쓰지 않은 것": dict(sum((C(r["no"]) for r in R), C())), "하네스의 점검": dict(sum((C(r.get("evn") or {}) for r in R), C()))}; places, added = {}, {}
    each = {t["case_id"]: json.loads((X.B / t["file"]).read_bytes()) for t in json.loads(O.M.R.TARGETS.read_text(encoding="utf-8"))}; fn = O.host_fn(each)
    for w in X.NAME:
        out, hits = X.table([r for r in R if not r.get("skip")], w, wt)
        res[X.NAME[w]], places[w], added[X.NAME[w]] = O.redo(out, hits, [r for r in R if not r.get("skip")], w, fn)
    (d / "places_b.json").write_text(json.dumps(places, ensure_ascii=False), encoding="utf-8"); (X.B / name).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    a = json.loads((X.B / base).read_text(encoding="utf-8")); diff = O.same_but_causes(a, res)
    print("판 a(%s)와 까닭 두 칸 말고 다른 칸: %d %s" % (base, len(diff), diff[:5]))
    for w in X.NAME.values(): print("==", w, "| 더한 자리", dict(added[w])); print("   모든 자리의 까닭", json.dumps(res[w]["넓어진 자리의 까닭(모든 자리)"], ensure_ascii=False)); print("   함수마다 처음", json.dumps(res[w]["함수마다 처음 넓어진 자리의 까닭"], ensure_ascii=False)); print("   (판 a)", json.dumps(a[w]["함수마다 처음 넓어진 자리의 까닭"], ensure_ascii=False))
    return 0 if not diff else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
