"""(나) 주입 확인 결과 요약 (B-2026-12-13-113). run_inject_v2 결과(results/inject/<이름>.jsonl, .a_proj.json, .meta.json)만 읽는다.
하네스 실행 파일이 아니다(HARNESS_FILES 밖) — anvil·forge 를 쓰지 않는다.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/inject_summary.py <이름> [--vs <다른 이름>]
출력(표준 출력, 로그로 남긴다):
  1. 표본(케이스 id 순서)과 판(meta harness_version).
  2. 도구별 행 분포: setup · setup_stage · cause · manual_check · dep_mode · termination · goal_reached, setup_stage 가 harness/timeout 인 행.
  3. 도구별 B.1 워크플로 층(prep)과 기준 층(prep_base) 수치 잎의 합·최소·중앙값·최대, 문자열 잎의 분포.
  4. 도구 × 입력 종류 항목 상태, '넣음' 이 아닌 항목 목록과 그 종류가 TOOL_NO_MEANS 에 있는지(없으면 하네스 부족).
  5. 결과 대조(outcome · post_same)와 A_proj(target_build + additional) 합계.
  6. --vs: 같은 (케이스, 도구) 행끼리 항목 상태·outcome·post_same·prep 이 같은지(두 실행 사이 차이).
"""
import argparse
import collections
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inject_v2 as J       # noqa: E402

OD = os.path.join(HERE, "results", "inject")


def load(name):
    with open(os.path.join(OD, name + ".jsonl"), encoding="utf-8") as f:
        rows = [json.loads(l) for l in f]
    with open(os.path.join(OD, name + ".meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    with open(os.path.join(OD, name + ".a_proj.json"), encoding="utf-8") as f:
        a_proj = json.load(f)
    return rows, meta, a_proj


def leaves(d, pre=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from leaves(v, f"{pre}.{k}" if pre else k)
    else:
        yield pre, d


def summarize_layer(rows, field):
    num, other = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for r in rows:
        for k, v in leaves(r.get(field) or {}):
            if isinstance(v, bool) or v is None or isinstance(v, str):
                other[k][json.dumps(v, ensure_ascii=False)] += 1
            elif isinstance(v, (int, float)):
                num[k].append(v)
            else:
                other[k][json.dumps(v, ensure_ascii=False)[:60]] += 1
    for k in sorted(set(num) | set(other)):
        if k in num:
            vs = num[k]
            print(f"    {k:42s} n={len(vs):2d} sum={sum(vs):g} min={min(vs):g} med={statistics.median(vs):g} max={max(vs):g}"
                  + (f" (+비수치 {dict(other[k])})" if k in other else ""))
        else:
            print(f"    {k:42s} {dict(other[k])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--vs")
    a = ap.parse_args()
    rows, meta, a_proj = load(a.name)
    tools = meta["tools"]
    print(f"# 1. 표본 {len(meta['chosen'])} (eligible {meta['eligible_records']}), 판 {meta['harness_version']}")
    for i, cid in enumerate(meta["chosen"]):
        r = next(x for x in rows if x["case_id"] == cid)
        print(f"  [{i}] {cid}  group={r['case_group']}")
    print("  덮은 표지:", ", ".join(meta["covered_features"]))
    by_tool = {t: [r for r in rows if r["tool"] == t] for t in tools}

    print("\n# 2. 도구별 행 분포")
    for t in tools:
        print(f"  {t} ({len(by_tool[t])} 행)")
        for k in ("setup", "setup_stage", "cause", "manual_check", "dep_mode", "termination", "goal_reached"):
            print(f"    {k:14s} {dict(collections.Counter(json.dumps(r['prep'].get(k), ensure_ascii=False) for r in by_tool[t]))}")
        bad = [r for r in by_tool[t] if r["prep"].get("setup_stage") in ("harness", "timeout")]
        for r in bad:
            print(f"    !! {r['case_id']} stage={r['prep']['setup_stage']} {str(r.get('setup_error'))[:200]}")

    print("\n# 3. B.1 수치 — 워크플로 층(prep)")
    for t in tools:
        print(f"  {t}")
        summarize_layer(by_tool[t], "prep")
    print("  기준 층(prep_base, 도구와 무관 — W1 행 기준)")
    summarize_layer(by_tool[tools[0]], "prep_base")

    print("\n# 4. 항목 상태 (도구 × 종류)")
    for t in tools:
        tally = collections.defaultdict(collections.Counter)
        off = []
        for r in by_tool[t]:
            for x in r["items"]:
                tally[x["kind"]][x["status"]] += 1
                if x["status"] != "넣음":
                    off.append((r["case_id"], x))
        print(f"  {t}: " + "; ".join(f"{k} {dict(c)}" for k, c in sorted(tally.items())))
        kinds = collections.Counter((x["kind"], x["status"], x["kind"] in J.TOOL_NO_MEANS[t]) for _, x in off)
        for (k, s, nm), n in sorted(kinds.items()):
            print(f"    '넣음' 아님: {k} {s} × {n} → {'TOOL_NO_MEANS 항목' if nm else '하네스 부족(수단 있음)'}")
        for cid, x in off:
            if x["kind"] not in J.TOOL_NO_MEANS[t]:
                print(f"      {cid} {x['kind']} {x['status']} key={x.get('key')} why={str(x.get('why'))[:120]}")

    print("\n# 5. 결과 대조와 A_proj")
    for t in tools:
        c = collections.Counter(f"outcome={r.get('outcome')}|post_same={r.get('post_same')}" for r in by_tool[t])
        print(f"  {t} {dict(c)}")
        for r in by_tool[t]:
            if r.get("outcome") not in ("same",) or r.get("post_same") is False:
                print(f"    !! {r['case_id']} outcome={r.get('outcome')} exit_ref={r.get('exit_ref')} post_same={r.get('post_same')} "
                      f"post_diff={str(r.get('post_diff'))[:160]} err={str(r.get('setup_error'))[:120]}")
    for t in tools:
        ap_ = a_proj[t]
        print(f"  A_proj {t}: projects={ap_['projects']} target_build={ap_['target_build']} additional={ap_['additional']} total={ap_['total']}")

    if a.vs:
        rows2, meta2, _ = load(a.vs)
        print(f"\n# 6. {a.name} 대 {a.vs} (같은 (케이스, 도구) 행)")
        if meta2["chosen"] != meta["chosen"]:
            print("  !! 표본이 다르다")
        idx = {(r["case_id"], r["tool"]): r for r in rows2}
        diff = collections.Counter()
        for r in rows:
            o = idx.get((r["case_id"], r["tool"]))
            if o is None:
                diff[(r["tool"], "missing")] += 1
                continue
            st = [(x["kind"], json.dumps(x["key"]), x["status"]) for x in r["items"]]
            st2 = [(x["kind"], json.dumps(x["key"]), x["status"]) for x in o["items"]]
            for k, same in (("items", st == st2), ("outcome", r.get("outcome") == o.get("outcome")),
                            ("post_same", r.get("post_same") == o.get("post_same")), ("prep", r["prep"] == o["prep"])):
                if not same:
                    diff[(r["tool"], k)] += 1
                    if k == "prep":
                        pk = [kk for kk, vv in leaves(r["prep"]) if dict(leaves(o["prep"])).get(kk) != vv]
                        print(f"  {r['tool']} {r['case_id'].split('::')[-1][:50]} prep 다른 잎 {pk}")
        print("  차이 수:", dict(diff) if diff else "없음")


if __name__ == "__main__":
    main()
