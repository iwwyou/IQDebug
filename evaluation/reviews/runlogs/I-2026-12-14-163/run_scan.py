"""(LOG_impl I-161) scan_i163.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 addrthis_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_scan.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_i163.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("s_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
rows = []
for fp in sorted((D / "parts").glob("s_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter(); bk = collections.Counter(); a1n = collections.Counter(); a2n = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    if r["b"]:
        c["fn_B"] += 1
        c["fn_B_dfs_bodyless"] += any(not x["dfs_impl"] for x in r["b"])
        c["fn_B_dfs_other_impl"] += any(x["dfs_impl"] for x in r["b"])
        for x in r["b"]:
            bk["%s: dfs=%s(%s,impl=%s) c3=%s" % (x["name"], x["dfs"], x["dfs_kind"], x["dfs_impl"], x["c3"])] += 1
    c["fn_A1"] += bool(r["a1"]); c["fn_A2"] += bool(r["a2"])
    a1n.update(r["a1"]); a2n.update(r["a2"])
out = {"note": open(D / "scan_i163.py", encoding="utf-8").read().split('"""')[1],
       "counts": dict(sorted(c.items())), "B_kinds": dict(bk.most_common()), "A1_names": dict(a1n.most_common(40)), "A2_names": dict(a2n.most_common(40))}
(D / "i163_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "i163_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False))
