"""분류 이동과 실행 깊이(B-2026-12-13-156) — 옛 실행에서 멈춘 함수마다 새 실행의 상태·분류와 n_steps·방문 문장 수 변화를 낸다.
사용: depth_shift.py <새 실행> <새 classes.jsonl> <옛 실행> <옛 classes.jsonl> <출력 json>
  - 방문 문장 수 = len(statements)(서로 다른 문장, 하네스 H.sol 문장 제외), depth.distinct 도 함께 싣는다.
  - group: from_①_to_other(옛 ①a·①b → 새 다른 멈춤), still_①(옛 ① → 새 ①), from_①_to_normal, other(옛 ① 밖 멈춤)."""
import json, os, sys
H = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness", "results", "exec"))
NEW, NCL, OLD, OCL, OUT = sys.argv[1:6]

def rows(n):
    return {json.loads(l)["function_id"]: json.loads(l) for l in open(os.path.join(H, n + ".jsonl"), encoding="utf-8")}

def cls(fp):
    return {json.loads(l)["function_id"]: json.loads(l)["cases"][0] for l in open(fp, encoding="utf-8")}

def depth(r):
    st = [s for s in r.get("statements") or [] if not (s.get("file") or "").startswith("__harness__")]
    return {"n_steps": r.get("n_steps"), "statements": len(st), "distinct": (r.get("depth") or {}).get("distinct"),
            "loc": ((r.get("exit") or {}).get("revert_location") or {}).get("id")}

rn, ro, cn, co = rows(NEW), rows(OLD), cls(NCL), cls(OCL)
ONE = {"①a", "①b"}
out = []
for fn, c in sorted(co.items()):
    if c["state"] != "stopped":
        continue
    n = cn[fn]
    oc, nc = c.get("class"), n.get("class")
    if oc in ONE:
        g = "from_①_to_normal" if n["state"] == "normal" else ("still_①" if nc in ONE else "from_①_to_other")
    else:
        g = "other"
    do, dn = depth(ro[fn]), depth(rn[fn])
    out.append({"function_id": fn, "group": g, "old_class": oc, "new_state": n["state"], "new_class": nc, "old": do, "new": dn,
                "d_n_steps": (dn["n_steps"] or 0) - (do["n_steps"] or 0), "d_statements": dn["statements"] - do["statements"]})
json.dump(out, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
for x in out:
    print(f"{x['group']:18s} {x['function_id'].split('::')[-1][:42]:42s} {x['old_class']}→{x['new_class'] or x['new_state']} "
          f"n_steps {x['old']['n_steps']}→{x['new']['n_steps']} ({x['d_n_steps']:+d}) stmts {x['old']['statements']}→{x['new']['statements']} ({x['d_statements']:+d})")
