import collections, json, pathlib, subprocess, sys
D = pathlib.Path(__file__).resolve().parent
for i in range(11):
    p = subprocess.run([sys.executable, str(D / "scan_shapes.py"), str(i), "40"], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    if p.returncode:
        sys.exit("chunk %d: %s" % (i, p.stderr[-800:]))
rows = [r for f in sorted((D / "parts").glob("h_*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
cond = [r for r in rows if r["cond"]]
multi = [r for r in cond if any(s != "single" for s, *_ in r["cond"])]
out = {"cond_functions": len(cond), "only_single": len(cond) - len(multi), "repeated": len(multi),
       "shapes": dict(collections.Counter(s for r in cond for s in {x[0] for x in r["cond"]})),
       "stmt_functions": sum(1 for r in rows if r["stmt"]), "stmt_shapes": dict(collections.Counter(s for r in rows for s in {x[0] for x in r["stmt"]}))}
(D / "shapes_static.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
(D / "shapes_rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
print(json.dumps(out, indent=1))
for r in rows: print(r["name"], r["cond"], r["stmt"])
