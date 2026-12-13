import json, sys, collections
res = json.load(open(sys.argv[1], encoding="utf-8"))
mode = sys.argv[2] if len(sys.argv) > 2 else "summary"
by = collections.defaultdict(list)
for r in res:
    by[r["completeness"]].append(r)
print({k: len(v) for k, v in by.items()})


def ext_status(r, h):
    fn = h["fn"]
    slot_hit = [s for s in r["ext_slots"] if s.split("(")[0].endswith("." + fn) or s.split("(")[0].split(".")[-1] == fn]
    unf_hit = [u for u in r["unfilled"] if u[1] and (u[1].split("(")[0].split(".")[-1] == fn)]
    return slot_hit, unf_hit


for comp in (["full", "partial", "unsupported"] if mode == "summary" else [mode]):
    print("\n########", comp, len(by[comp]))
    kinds = collections.Counter()
    for r in by[comp]:
        ks = collections.Counter(h[0] for h in r["hits"])
        kinds.update(ks.keys())
        flags = []
        for h in r["hits"]:
            if h[0] == "EXT":
                x = h[1]
                sl, uf = ext_status(r, x)
                tag = "slot" if sl else ("unf:" + ",".join(sorted({u[0] for u in uf})) if uf else "NONE")
                flags.append("EXT[%s %s.%s %s used=%s recv=%s → %s]" % (x["kind"], x["contract"], x["fn"], x["mut"], x["used"], x["recv"], tag))
            else:
                flags.append("%s[%s]" % (h[0], h[1] if isinstance(h[1], str) else h[1]))
        extra = []
        if r["iq_tops"]:
            extra.append("iq_tops=%s" % r["iq_tops"])
        if comp == "unsupported":
            extra.append("reason=%s lib_sp_ast=%s ec=%s" % (r["unsupported_reason"], r["lib_storage_param_ast"], r["engine_check"]))
        if flags or extra or comp != "full":
            print("==", r["fn"], "|", r["file"].split("\\")[-1][-14:], "|", " ".join(extra))
            for fl in dict.fromkeys(flags):
                print("     ", fl)
            if comp != "full":
                print("      unfilled codes:", dict(collections.Counter(u[0] for u in r["unfilled"])))
    print("hit kinds (cases):", dict(kinds))
