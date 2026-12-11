"""시범 표본(evaluation/Dataset/pilot_sample.json) 순서대로 새 형식 케이스(cases_v2)를 실행 기록 장치로 돌린다.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/run_exec_v2.py [--first N] [--skip K] [--out 이름]
출력: harness/results/exec/<이름>.jsonl (케이스당 한 줄). 함수는 직렬로 하나씩 돌린다.
엔진(IQDebug)을 쓰지 않으므로 engine_check 와 무관하게 모든 케이스를 실행한다.
"""
import argparse
import collections
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import case_v2 as V         # noqa: E402


def load_cases():
    """케이스 정본 = cases_v2/manifest.json 의 cases 목록(구현 세션 계약, I-2026-12-11-07).
    폴더의 다른 파일은 읽지 않고 개수만 알린다. 목록의 파일이 없거나, 케이스의 generator.version 이
    manifest summary.generator 와 다르면 멈춘다(섞인 판으로 조용히 돌지 않는다)."""
    with open(os.path.join(V.CASES_V2, "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)
    ver = man["summary"]["generator"]
    listed = man["cases"]                                   # case_id → 상대 경로
    paths = {os.path.normcase(os.path.join(V.CASES_V2, p)) for p in listed.values()}
    stray = [fp for fp in glob.glob(os.path.join(V.CASES_V2, "*", "*.json")) if os.path.normcase(fp) not in paths]
    by_def = collections.defaultdict(list)
    bad = []
    for cid, rel in sorted(listed.items(), key=lambda kv: kv[1]):
        fp = os.path.join(V.CASES_V2, rel)
        if not os.path.exists(fp):
            bad.append(f"missing {rel}")
            continue
        with open(fp, encoding="utf-8") as f:
            c = json.load(f)
        cv = (c.get("generator") or {}).get("version")
        if c.get("case_id") != cid:
            bad.append(f"case_id mismatch {rel}: {c.get('case_id')}")
        elif cv != ver:
            bad.append(f"version {cv} != manifest {ver}: {rel}")
        by_def[c["definition_id"]].append((fp, c))
    if bad:
        raise SystemExit("manifest 와 케이스 파일이 맞지 않는다:\n  " + "\n  ".join(bad[:20]))
    print(f"cases: manifest {ver}, {len(listed)} 케이스, manifest 밖 파일 {len(stray)} 개 무시")
    return by_def


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, default=10)
    ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--out", default="pilot_v2_first10")
    ap.add_argument("--only", default=None, help="이 파일의 definition_id 들만 (한 줄에 하나) — 실패 함수 재확인용")
    a = ap.parse_args()
    only = None
    if a.only:
        with open(a.only, encoding="utf-8") as f:
            only = {l.strip() for l in f if l.strip()}
    with open(os.path.join(V.DATASET, "pilot_sample.json"), encoding="utf-8") as f:
        sample = json.load(f)["functions"]
    by_def = load_cases()
    out = os.path.join(C.RESULTS, "exec", a.out + ".jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.perf_counter()
    with open(out, "w", encoding="utf-8") as fo:
        for i, fn in enumerate(sample[a.skip:a.skip + a.first], start=a.skip):
            if only is not None and fn["definition_id"] not in only:
                continue
            items = by_def.get(fn["definition_id"], [])
            if not items:
                rec = {"function_id": fn["definition_id"], "case_id": None, "H": {"H0_case": {"ok": False, "reason": "no_case"}}}
                fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"[{i}] NO CASE {fn['definition_id'][-60:]}")
                continue
            fp0 = items[0][0]
            tid = os.path.basename(os.path.dirname(fp0))
            key = os.path.basename(fp0).rsplit("__", 1)[0].replace(".", "_")
            ts = time.perf_counter()
            recs = V.run_function(tid, [c for _, c in items], key)
            for r in recs:
                r["sec_function"] = round(time.perf_counter() - ts, 2)
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
                fo.flush()
                h = r["H"]
                bad = [f"{k}:{v['reason']}" for k, v in h.items() if not v["ok"]]
                ex = r.get("exit") or {}
                loc = ex.get("revert_location") or {}
                print(f"[{i}] {r['case_id'].split('::')[-1][:58]:58s} "
                      f"{'OK ' if not bad else 'BAD'} {','.join(bad)[:60]} | {ex.get('kind')} {ex.get('panic_code') or ''}"
                      f"{(ex.get('error_string') or '')[:30]} @{loc.get('file')}:{loc.get('line')} {ex.get('cause') or ''} "
                      f"E1={r.get('E1')} E2={r.get('E2')} stmts={((r.get('depth') or {}).get('distinct'))} "
                      f"miss={len((r.get('sload_summary') or {}).get('target_not_in_case_unwritten', []))} "
                      f"mocks={len((r.get('materialize') or {}).get('env_mocks_default', []))}")
    print(f"done {time.perf_counter() - t0:.1f}s → {out}")


if __name__ == "__main__":
    main()
