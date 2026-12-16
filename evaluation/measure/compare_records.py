# -*- coding: utf-8 -*-
"""고치기 전·후 record 저장본 비교 (LOG_impl I-174, DECISIONS C-42 합격 기준). 엔진을 돌리지 않는다.
사용: compare_records.py <before DIR> <after DIR> --out <json> [--w 0]

함수마다 부분별로 견준다(실행마다 바뀌는 식별자는 정규화).
  target   대상 CFG 의 구조·state·in_state·loop_exits, top_vars, 진단, 놓인 입력, 반환값, ⊤ 표시 — 달라지면 I51 상한(조건식 안 쓰는 호출 16) 안이거나 단락 오른쪽(TARGET_OK)이어야 한다
  exit     그중 출구 상태와 반환값만
  mayfail  대상 노드의 may_fail
  callees  경로별 callee 기록 — 함수 이름 경로로 짝짓는다
  mode     종료 양상
달라진 것마다 정적 상한 표지(I-168 paths_rows, I-170 cond_rows, I-174 shapes_rows)를 붙이고, 표지가 없으면 unexplained 로 낸다."""
import argparse, collections, gzip, json, pathlib
import common as M
R = M.REPO / "evaluation/reviews/runlogs"


# 대상 함수의 값이 달라져도 되는 표지 — 조건식 안 쓰기(16), 단락·삼항 오른쪽의 revert(78)·양쪽 호출(62), 조건에서 요약되는 호출(4). 달라진 것은 모두 실제 실행과 하나씩 맞춘다
TARGET_OK = {"I51_cond_write", "I51_summary", "I51_right_revert", "I51_both_call"}


def canon(d):
    M.canon_sha({"cfg": {"nodes": []}, "callees": {}})
    return M._CANON.canon(json.loads(json.dumps(d, ensure_ascii=False)))[0]


def bare(cfg):
    """호출 표시와 may_fail 을 뺀 CFG."""
    return {**cfg, "nodes": [{k: v for k, v in n.items() if k not in ("callees", "may_fail")} for n in cfg["nodes"]]}


def exit_of(full):
    c = full["result"]["cfg"]
    return next((n["state"] for n in c["nodes"] if n["id"] == c["exit"]), {})


def callee_paths(res):
    """{함수 이름 경로: [정규화한 callee CFG, …]} — 대상에서 refs 를 따라간다. 옛 저장본은 같은 키가 여러 경로에 나온다."""
    out = collections.defaultdict(list)

    def walk(cfg, path):
        for n in cfg["nodes"]:
            for i, r in enumerate(n.get("callees") or []):
                c = res["callees"].get(r["key"]) if r["enterable"] else None
                if c is not None and len(path) < 16:
                    p = path + ("L%s.%d:%s" % (n["display_line"], i, r["label"]),)
                    out[" > ".join(p)].append((canon({"cfg": bare(c), "callees": {}}), canon({"cfg": {"nodes": [{"id": n["id"]} for n in c["nodes"]]},
                                              "callees": {}, "mf": [n.get("may_fail") for n in c["nodes"]]})))
                    walk(c, p)
    walk(res["cfg"], ())
    return dict(out)


def parts(full):
    r = full["result"]
    tops = {u: {k: dict(sorted((v or {}).items())) for k, v in x.items()} for u, x in full["tops"].items()}
    term = r.get("termination") or {}
    return {"target": canon({"cfg": bare(r["cfg"]), "callees": {}, "top": r["top_vars"], "diag": r["diagnostics"], "cells": r["slotCells"],
                             "applied": r["appliedInputs"], "ret": full["ret"], "tops": tops}),
            "exit": canon({"cfg": {"nodes": []}, "callees": {}, "x": exit_of(full), "ret": full["ret"]}),
            "mayfail": canon({"cfg": {"nodes": [{"id": n["id"]} for n in r["cfg"]["nodes"]]}, "callees": {}, "mf": [n.get("may_fail") for n in r["cfg"]["nodes"]]}),
            "mode": term.get("mode"), "callees": callee_paths(r)}


def marks():
    """definition_id → 정적 상한 표지."""
    out = collections.defaultdict(set)
    for r in json.loads((R / "I-2026-12-14-168/paths_rows.json").read_text(encoding="utf-8")):
        for k, name in (("clash", "I49_path"), ("loop2", "I52_loop"), ("over", "I52_overload"), ("mod", "I52_modifier")):
            if r.get(k):
                out[r["definition_id"]].add(name)
    for r in json.loads((R / "I-2026-12-14-170/cond_rows.json").read_text(encoding="utf-8")):
        if r["cond_call"]:
            out[r["definition_id"]].add("I52_cond_call")
        if r["cond_write"]:
            out[r["definition_id"]].add("I51_cond_write")
    for r in json.loads((R / "I-2026-12-14-174/shapes_rows.json").read_text(encoding="utf-8")):
        if any(s != "single" for s, *_ in r["cond"]):
            out[r["definition_id"]].add("I51_repeated")
    for r in json.loads((R / "I-2026-12-14-175/right_rows.json").read_text(encoding="utf-8")):
        out[r["definition_id"]] |= ({"I51_right_revert"} if r["right_revert"] else set()) | ({"I51_both_call"} if r["both_call"] else set())
    for r in json.loads((R / "I-2026-12-14-176/summary_rows.json").read_text(encoding="utf-8")):
        out[r["definition_id"]].add("I51_summary")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before"); ap.add_argument("after"); ap.add_argument("--out", required=True); ap.add_argument("--w", type=int, default=0)
    a = ap.parse_args()

    def rows(d):
        return {r["case_id"]: r for r in map(json.loads, open(pathlib.Path(d) / "rows.jsonl", encoding="utf-8"))
                if r.get("case_id") and r["w"] == a.w and r["mode"] == "record"}

    def full(d, cid):
        return json.load(gzip.open(pathlib.Path(d) / "full" / M.out_name(cid, a.w), "rt", encoding="utf-8"))
    A, B, mk = rows(a.before), rows(a.after), marks()
    c, out, times = collections.Counter(), [], []
    for cid in sorted(set(A) & set(B)):
        x, y = A[cid], B[cid]
        if x.get("laps", {}).get("evaluate") and y.get("laps", {}).get("evaluate"):
            times.append((x["laps"]["evaluate"], y["laps"]["evaluate"]))
        if x["status"] != "ok" or y["status"] != "ok":
            same = x["status"] == y["status"] and x.get("error_type") == y.get("error_type") and x.get("error") == y.get("error")
            c["error_same" if same else "error_diff"] += 1
            if not same:
                out.append({"case_id": cid, "diff": ["status"], "before": [x["status"], x.get("error")], "after": [y["status"], y.get("error")], "marks": []})
            continue
        fa, fb = full(a.before, cid), full(a.after, cid)
        pa, pb = parts(fa), parts(fb)
        diff = [k for k in ("target", "exit", "mayfail", "mode", "callees") if pa[k] != pb[k]]
        c["compared"] += 1
        c["same"] += not diff
        if not diff:
            continue
        m = mk.get(M.load_case(x["file"])["definition_id"], set())
        bad = [k for k in diff if not (TARGET_OK & m if k in ("target", "exit", "mayfail") else m)]
        for k in diff:
            c["diff_" + k] += 1
        c["unexplained"] += bool(bad)
        if {"target", "exit", "mayfail"} & set(diff):       # 대상의 값이 달라진 함수 — 표지마다 따로(모두 하나씩 대조할 것). 앞 표지가 먼저
            why = next((k for k in ("I51_cond_write", "I51_summary", "I51_right_revert", "I51_both_call") if k in m), "none")
            c["target_changed_" + why + ("_only" if why == "I51_both_call" else "")] += 1
        row = {"case_id": cid, "diff": diff, "unexplained": bad, "marks": sorted(m), "mode": [pa["mode"], pb["mode"]]}
        if "exit" in diff:
            ea, eb = exit_of(fa), exit_of(fb)
            row["exit"] = {k: [ea.get(k), eb.get(k)] for k in sorted(set(ea) | set(eb)) if ea.get(k) != eb.get(k)}
            row["ret"] = [fa["ret"], fb["ret"]] if fa["ret"] != fb["ret"] else None
        out.append(row)
    cap = {"after_recaptured": sum(bool(r.get("recaptured")) for r in B.values()),
           "after_cond_fixed": sum(bool(r.get("cond_fixed")) for r in B.values()),
           "callee_records": [sum(r.get("callee_records") or 0 for r in X.values()) for X in (A, B)]}
    med = lambda v: sorted(v)[len(v) // 2] if v else None
    s = {"before": len(A), "after": len(B), "only_before": len(set(A) - set(B)), "only_after": len(set(B) - set(A)), "counts": dict(sorted(c.items())),
         "mode_change": dict(collections.Counter("%s -> %s" % tuple(r["mode"]) for r in out if "mode" in r["diff"])),
         "capture": cap, "cond_fixed_outside_16": sorted(k for k, r in B.items() if r.get("cond_fixed") and "I51_cond_write" not in
                                                            mk.get(M.load_case(r["file"])["definition_id"], set())), "recaptured_cases": sorted(k for k, r in B.items() if r.get("recaptured"))[:50],
         "evaluate_s": {"n": len(times), "sum": [round(sum(t[i] for t in times), 2) for i in (0, 1)], "median": [med([t[i] for t in times]) for i in (0, 1)]}}
    pathlib.Path(a.out).write_text(json.dumps({"summary": s, "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
