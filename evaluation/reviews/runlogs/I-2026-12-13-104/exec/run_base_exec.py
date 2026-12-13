"""(LOG_impl I-104) 케이스 폴더의 지정 함수들을 baseline 하네스(case_v2.run_function, 읽기 전용 코드)로 기준 실행한다.
하네스 작업 폴더(common.WORK)를 이 runlog 아래로 바꿔 evaluation/baselines 에는 아무것도 쓰지 않는다.
사용: run_base_exec.py <cases 폴더> <defs 파일> <출력 jsonl>"""
import json, os, sys, glob, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[".."] * 5))
sys.path.insert(0, os.path.join(ROOT, "evaluation", "baselines", "harness"))
import common as C
C.WORK = os.path.join(HERE, "work")
import case_v2 as V
cases_dir, defs_fp, out_fp = sys.argv[1:4]
defs = [l.strip() for l in open(defs_fp, encoding="utf-8") if l.strip()]
man = json.load(open(os.path.join(cases_dir, "manifest.json"), encoding="utf-8"))
by_def = {}
for cid, rel in sorted(man["cases"].items(), key=lambda kv: kv[1]):
    fp = os.path.join(cases_dir, rel)
    c = json.load(open(fp, encoding="utf-8"))
    by_def.setdefault(c["definition_id"], []).append((fp, c))
with open(out_fp, "w", encoding="utf-8") as fo:
    for d in defs:
        items = by_def.get(d) or []
        if not items:
            print("NO CASE", d[-60:]); continue
        fp0 = items[0][0]
        tid = os.path.basename(os.path.dirname(fp0))
        key = os.path.basename(fp0).rsplit("__", 1)[0].replace(".", "_")
        t = time.perf_counter()
        for r in V.run_function(tid, [c for _, c in items], key):
            r.pop("_inject_plan", None)
            fo.write(json.dumps(r, ensure_ascii=False) + "\n"); fo.flush()
            ex = r.get("exit") or {}
            loc = ex.get("revert_location") or {}
            bad = [f"{k}:{v['reason']}" for k, v in r["H"].items() if not v["ok"]]
            print(f"{r['case_id'].split('::')[-1][:50]:50s} {'OK ' if not bad else 'BAD'} {','.join(bad)[:50]} | {ex.get('kind')} "
                  f"{ex.get('panic_code') or ''}{(ex.get('error_string') or '')[:30]} @{loc.get('file')}:{loc.get('line')} {time.perf_counter()-t:.1f}s")
