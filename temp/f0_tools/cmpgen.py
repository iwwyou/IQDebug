import json, glob, os, sys, collections
S = os.path.dirname(os.path.abspath(__file__))


def load(d):
    o = {}
    for f in glob.glob(os.path.join(S, d, "*.jsonl")):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            o[(os.path.basename(f), r.get("name"), r.get("sig"))] = r
    return o


a, b = load(sys.argv[1]), load(sys.argv[2])
print("functions", len(a), len(b))
print("stage", dict(collections.Counter(r["stage"] for r in a.values())), "->",
      dict(collections.Counter(r["stage"] for r in b.values())))
common = [k for k in a if k in b]
moves = collections.Counter((a[k]["stage"], b[k]["stage"]) for k in common if a[k]["stage"] != b[k]["stage"])
print("moves", dict(moves))
print("\nok -> fail")
for k in common:
    if a[k]["stage"] == "ok" and b[k]["stage"] != "ok":
        print("  ", k[0][:28], k[1], "|", str(b[k].get("reason"))[:110])
print("\nfail -> ok")
for k in common:
    if a[k]["stage"] != "ok" and b[k]["stage"] == "ok":
        print("  ", k[0][:28], k[1], "| was:", str(a[k].get("reason"))[:100])
both = [k for k in common if a[k]["stage"] == b[k]["stage"] == "ok"]
agg = lambda d, f: sum((d[k].get("states") or {}).get(f, 0) for k in both)
print("\nok in both:", len(both))
for f in ("exit_vars", "exit_top_vars", "exit_bottom_vars", "partial_bottom_nodes", "empty_in_state_nodes"):
    print("  %-22s %6d -> %6d" % (f, agg(a, f), agg(b, f)))
fb = lambda d: sum(1 for k in both if (d[k].get("states") or {}).get("exit_bottom_vars", 0) > 0)
print("  functions with exit ⊥ vars %d -> %d" % (fb(a), fb(b)))
ve = lambda d: sum(1 for r in d.values() if (r.get("slots") or {}).get("value_errors"))
print("functions with value errors", ve(a), "->", ve(b))
w = json.load(open(os.path.join(S, sys.argv[2], "workers.json"), encoding="utf-8"))
print("workers not ok", [(v["id"], v["status"], v["sec"]) for v in w.values() if v.get("status") != 0])
