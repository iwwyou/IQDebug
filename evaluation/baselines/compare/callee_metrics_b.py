# -*- coding: utf-8 -*-
"""부른 함수 안의 값 — 표의 판 b. callee_metrics.py(판 a)와 같은 표에 까닭 "조건이 다른 변수를 읽음" 의 자리를 더해 까닭의 두 칸만 다시 낸다(cond_other.py).
usage(저장소 뿌리): callee_metrics_b.py <callee_compare 의 결과 폴더> <낼 이름.json> <판 a 의 이름.json>
조건의 식은 부른 함수의 AST 에서 읽는다(callee_compare 와 같이 callee_pair.holder 로 함수를 찾는다). 자리의 이름은 그 폴더의 places_b.json 에."""
import json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import callee_pair as P, cond_other as O, stmt_metrics as X      # noqa: E402
C = O.C


def callee_fn(each):
    memo = {}
    def get(r):
        k = (r["host"], r["fn"])
        if k not in memo:
            case = each[r["host"]]; P.V.function_of(case); u = P.unit(case["target"]); h = P.holder(u, r["fn"])
            by = {n["id"]: n for q in P.V.unit(case["target"])[0].out["sources"].values() for n in O.M.walk(q["ast"]) if "id" in n}
            memo[k] = O.Fn(h[1], by) if h else None
        return memo[k]
    return get


def main(d, name, base):
    d = pathlib.Path(d); R = [json.loads(l) for f in sorted(d.glob("rows_*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(R) == len({r["case_id"] for r in R})
    n = C(r["fn"] for r in R); wt = {r["case_id"]: 1 / n[r["fn"]] for r in R}
    res = {"길": len(R), "대상 함수": len({r["host"] for r in R}), "부른 함수(본문)": len(n), "건너뜀": dict(C(r["skip"] for r in R if r.get("skip"))), "쓰지 않은 것": dict(sum((C(r["no"]) for r in R), C()))}; places, added = {}, {}
    each = {t["case_id"]: json.loads((X.B / t["file"]).read_bytes()) for t in json.loads(O.M.R.TARGETS.read_text(encoding="utf-8"))}; fn = callee_fn(each)
    for w in X.NAME:
        out, hits = X.table([r for r in R if not r.get("skip")], w, wt)
        res[X.NAME[w]], places[w], added[X.NAME[w]] = O.redo(out, hits, [r for r in R if not r.get("skip")], w, fn)
    (d / "places_b.json").write_text(json.dumps(places, ensure_ascii=False), encoding="utf-8"); (X.B / name).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    a = json.loads((X.B / base).read_text(encoding="utf-8")); diff = O.same_but_causes(a, res)
    print("판 a(%s)와 까닭 두 칸 말고 다른 칸: %d %s" % (base, len(diff), diff[:5]))
    for w in X.NAME.values(): print("==", w, "| 더한 자리", dict(added[w])); print("   길마다 처음", json.dumps(res[w]["함수마다 처음 넓어진 자리의 까닭"], ensure_ascii=False)); print("   (판 a)", json.dumps(a[w]["함수마다 처음 넓어진 자리의 까닭"], ensure_ascii=False))
    return 0 if not diff else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
