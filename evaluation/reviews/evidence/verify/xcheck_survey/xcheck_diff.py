import json, sys, collections, pathlib, importlib.util
SP = "C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug/evaluation/reviews/evidence/verify/xcheck_survey/"
spec = importlib.util.spec_from_file_location("xs", SP + "xcheck_survey.py")
src = open(SP + "xcheck_survey.py", encoding="utf-8").read().split("tf = json.load")[0]
ns = {}; exec(compile(src, "xs", "exec"), ns)
A, C2 = ns["A"], ns["C2"]
X = json.load(open(SP + "xcheck_survey.json", encoding="utf-8"))["rows"]
S = {json.loads(l)["definition_id"]: json.loads(l) for l in open(str(A.ROOT / "evaluation/baselines/survey/results/full_survey.jsonl"), encoding="utf-8")}
def det(did, kinds):
    tgt = did.split("|")[1]; u = A.U(tgt); fd, tc = A.find_fn(u, did); cl = C2(u, fd, tc)
    # VALUE/NEWC 텍스트: hits 에 텍스트가 없으니 FunctionCall 원문을 다시 모은다
    return [(k, d, w) for (k, d), w in zip(cl.hits, cl.where) if k in kinds]
out = collections.defaultdict(list)
for mk, sk in (("NEWC", "A35_new_contract"), ("VALUE", "A9_value_transfer")):
    a = {d for d, v in X.items() if v[mk]}; b = {d for d, r in S.items() if r["flags"].get(sk)}
    for d in sorted(a - b): out[(mk, "only_mine")].append(d)
    for d in sorted(b - a): out[(mk, "only_survey")].append(d)
for (mk, side), ds in out.items():
    print("==", mk, side, len(ds))
    for d in ds[:int(sys.argv[1]) if len(sys.argv) > 1 else 6]:
        r = S[d]; sk = "A35_new_contract" if mk == "NEWC" else "A9_value_transfer"
        print("  ", r["contract"] + "." + r["name"], "| survey:", json.dumps(r["flags"].get(sk), ensure_ascii=False)[:220])
        if side == "only_mine":
            for k, dd, w in det(d, {mk})[:3]: print("      mine:", k, dd, w)

if "--all" in sys.argv:
    cnt = collections.Counter(); bad = []
    for d in out[("VALUE", "only_mine")]:
        ws = {(dd, w[0]) for k, dd, w in det(d, {"VALUE"})}
        for dd, fn in ws: cnt[(dd, fn)] += 1
        if any(fn != "Address.functionCallWithValue" and not fn.endswith("functionCallWithValue") for dd, fn in ws): bad.append((S[d]["contract"] + "." + S[d]["name"], sorted(ws)))
    print("VALUE only_mine where:", cnt.most_common(10)); print("not fCWV:", bad[:10])
    print("VALUE only_survey subs:", collections.Counter(tuple(S[d]["flags"]["A9_value_transfer"]["sub"]) for d in out[("VALUE", "only_survey")]))
    d = out[("NEWC", "only_mine")][0]; f = S[d]["flags"]
    print("PoolConfigurator flags:", {k: (v if not isinstance(v, dict) else v.get("sub")) for k, v in f.items() if k[0] in "AB"})

if "--depth" in sys.argv:
    dd = collections.Counter()
    for d in out[("VALUE", "only_mine")]:
        dd[min(w[1] for k, x, w in det(d, {"VALUE"}))] += 1
    print("VALUE only_mine min depth:", dict(dd))
