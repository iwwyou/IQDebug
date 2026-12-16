"""(LOG_impl I-161) scan_super.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 addrthis_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_super.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_super.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("sup_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter(); kinds = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    c["fn_super"] += bool(r["b"])
    c["fn_super_miss"] += any(x["miss"] for x in r["b"])
    c["fn_super_extra"] += any(x["extra"] for x in r["b"])
    for x in r["b"]:
        if x["miss"] or x["extra"]:
            kinds["%s in %s: c3=%s der=%s" % (x["name"], x["in"], x["c3"], x["der"])] += 1
out = {"note": open(D / "scan_super.py", encoding="utf-8").read().split('"""')[1], "counts": dict(sorted(c.items())), "kinds": dict(kinds.most_common())}
(D / "super_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "super_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False))
print(json.dumps(out["kinds"], ensure_ascii=False, indent=0)[:3000])
