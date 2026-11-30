import json, glob, collections, re, os, sys
S = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1]
c = collections.Counter(); ex = {}
for f in glob.glob(os.path.join(S, d, "*.jsonl")):
    for x in map(json.loads, open(f, encoding="utf-8")):
        if x["stage"] != "ok":
            r = str(x.get("reason"))
            k = re.sub(r"0x[0-9A-Fa-f]+|\d+", "N", r)[:100]
            c[k] += 1
            ex.setdefault(k, (os.path.basename(f)[:28], x["name"]))
print("total fail", sum(c.values()))
for k, n in c.most_common(45):
    print(n, k, "|", ex[k])
