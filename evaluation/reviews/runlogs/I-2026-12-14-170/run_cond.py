import json, pathlib, subprocess, sys
D = pathlib.Path(__file__).resolve().parent
for i in range(11):
    p = subprocess.run([sys.executable, str(D / "scan_cond_calls.py"), str(i), "40"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    if p.returncode:
        sys.exit("chunk %d: %s" % (i, p.stderr[-800:]))
rows = [r for f in sorted((D / "parts").glob("c_*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
out = {"functions": len(rows), **{k: sum(1 for r in rows if r[k]) for k in ("cond_call", "cond_write", "cond_accum")}}
(D / "cond_static.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
(D / "cond_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(out)
import collections
for w, n in collections.Counter(x for r in rows for x in r["where"]).most_common(14): print(n, w)
