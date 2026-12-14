"""(LOG_impl I-117) scan_zero.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 zero_static.json 을 쓴다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_zero.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_zero.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("zero_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
fns = collections.defaultdict(list)
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    for k in ("zero_full", "zero_rest"):
        if r.get(k):
            c["fn_" + k] += 1
            c["checks_" + k] += r[k]
            fns[k].append(r["definition_id"])
    c["fn_any"] += bool(r.get("zero_full") or r.get("zero_rest"))
out = {"note": "d2-b.13 정적 꼴 수(위 한계 근사 — 모든 상태 변수 뿌리를 생성기 빈칸으로 봄). 2,653 함수, 엔진 없음.",
       "counts": dict(sorted(c.items())), "functions": {k: sorted(v) for k, v in fns.items()}}
(D / "zero_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False, indent=1))
