"""(I-108) scan_arith_why 를 타깃 40 개 묶음 하위 프로세스로 직렬 실행하고 합친다 → arith_why.json."""
import json, pathlib, subprocess, sys, collections
D = pathlib.Path(__file__).resolve().parent
SIZE, N = 40, 415
import os
MERGE_ONLY = os.environ.get("MERGE_ONLY") == "1"
log = open(D / "run_arith_why.log", "a" if MERGE_ONLY else "w", encoding="utf-8")
for i in ([] if MERGE_ONLY else range((N + SIZE - 1) // SIZE)):
    p = subprocess.run([sys.executable, str(D / "scan_arith_why.py"), str(i), str(SIZE)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL)
    log.write("%d rc=%d %s %s\n" % (i, p.returncode, p.stdout.strip(), p.stderr.strip()[-600:])); log.flush()
    if p.returncode:
        sys.exit("chunk %d failed" % i)
rows, mems = [], []
for fp in sorted((D / "parts_arith").glob("*.json")):
    d = json.loads(fp.read_text(encoding="utf-8")); rows += d["rows"]; mems.append(d["mem_mb"]["peak"])
SEV = {"C": 3, "B": 2, "D": 1, "A": 0, "A2": 0}
st, cat, sub, fcat = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(set)
leafcat = collections.Counter()
fn_all_A, fn_any_unres, late_a, late_c, fn_late = 0, 0, 0, 0, 0
for r in rows:
    unres = [a for a in r["atoms"] if "leaves" in a]
    for a in r["atoms"]:
        st[a.get("status", "unresolved")] += 1
        late_a += a["late_alias"]
    late_c += r["late_alias_checks"]
    fn_late += bool(r["late_alias_checks"] or any(a["late_alias"] for a in r["atoms"]))
    if unres:
        fn_any_unres += 1
    cats_fn = set()
    for a in unres:
        a["leaves"] = [tuple(x) for x in a["leaves"]]
        cs = {c for c, _s in a["leaves"]} or {"D"}
        top = max(cs, key=lambda c: SEV[c])
        label = "A" if top in ("A", "A2") else top
        if label == "A" and "A2" in cs:
            label = "A(+삼항)" if "A" in cs else "A2(삼항만)"
        if top == "D" and ({"A", "A2"} & cs):
            label = "D+A"
        cat[label] += 1
        fcat[label].add(r["definition_id"])
        cats_fn.add(top if top not in ("A2",) else "A")
        for c, s in set(a["leaves"]):
            leafcat[c] += 1
            sub["%s %s" % (c, s)] += 1
    if unres and cats_fn <= {"A"}:
        fn_all_A += 1
out = {"functions": len(rows), "arith_atoms_by_status": dict(st), "unresolved_atoms_by_category": dict(cat.most_common()),
       "functions_by_category": {k: len(v) for k, v in fcat.items()}, "functions_with_unresolved": fn_any_unres,
       "functions_all_unresolved_are_A": fn_all_A, "leaf_reasons": dict(sub.most_common()), "leaf_categories": dict(leafcat),
       "late_field_alias": {"arith_atoms": late_a, "checks": late_c, "functions": fn_late}, "chunk_peak_mb": mems}
(D / "arith_why.json").write_text(json.dumps({**out, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
