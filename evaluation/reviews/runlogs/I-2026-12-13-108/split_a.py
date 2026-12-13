"""(I-108) arith_why.json 후처리 — (A) 를 '확인'(쓰기가 대상 함수 몸 안에서 직선임을 확인)과 '미확인'(쓰기·callee 의 갈래 맥락을 보지 않음)으로 나누고,
필드 별칭 시점 결함이 걸린 함수가 파일럿 z3 변경 함수와 겹치는지 본다."""
import json, pathlib, collections
D = pathlib.Path(__file__).resolve().parent
d = json.loads((D / "arith_why.json").read_text(encoding="utf-8"))
CONF = {"local_written:straight_writes", "local_no_init:straight_writes", "written_before:straight_writes", "path:index_local_straight", "assign_in_expr"}
SEV = {"C": 3, "B": 2, "D": 1, "A": 0, "A2": 0}
c, fns = collections.Counter(), collections.defaultdict(set)
for r in d["rows"]:
    for a in r["atoms"]:
        if "leaves" not in a:
            continue
        cs = {x[0] for x in a["leaves"]} or {"D"}
        top = max(cs, key=lambda k: SEV[k])
        if top in ("A", "A2"):
            subs = {x[1] for x in a["leaves"] if x[0] == "A"}
            lab = "A2 삼항만" if not subs else ("A 확인" if subs <= CONF else "A 미확인")
            if subs and "A2" in cs:
                lab += "(+삼항)"
        else:
            lab = top if not (top == "D" and ({"A", "A2"} & cs)) else "D+A"
        c[lab] += 1
        fns[lab].add(r["definition_id"])
late_fns = {r["definition_id"] for r in d["rows"] if r["late_alias_checks"] or any(a["late_alias"] for a in r["atoms"])}
s = json.loads((D.parent / "I-2026-12-13-106" / "summary_z3.json").read_text(encoding="utf-8"))
changed = {r["definition_id"] for r in s["rows"] if r["changed"] or r["unsat"]}
pilot = {r["definition_id"] for r in s["rows"]}
out = {"atoms": dict(c.most_common()), "functions": {k: len(v) for k, v in fns.items()},
       "late_alias_functions": len(late_fns), "late_alias_in_pilot": sorted(x.split("|")[-2] + "|" + x.split("|")[-1] for x in late_fns & pilot),
       "late_alias_in_pilot_z3_changed": sorted(x.split("|")[-2] for x in late_fns & changed)}
(D / "arith_why_split.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
