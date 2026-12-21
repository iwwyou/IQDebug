# -*- coding: utf-8 -*-
"""몇 개의 입력만 실행했을 때 보는 것 — 정의는 baselines/FEW_INPUTS.md. 엔진·anvil 없음.
usage(저장소 뿌리): range_few.py run <i> <n>   조각. 함수마다 {조합의 수, 경로·분기마다 그것이 나온 조합, 칸마다 조합의 값} → sealed/records/range_few/part_i_n.jsonl.gz
                    range_few.py table         → baselines/few_inputs.json(수만)과 화면"""
import collections, gzip, hashlib, itertools, json, math, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import range_compare as R, range_metrics as M      # noqa: E402
B, S = R.B, R.SEALED; OUT = S / "range_few"; exe = lambda cid: S / "range_exec/main" / (hashlib.sha1(cid.encode()).hexdigest()[:16] + ".jsonl.gz")


def outcomes(E, case, rec, paths, exits):
    """길마다 {분기 자리:결과}. range_compare.code_side 와 같은 부름을 길 하나씩 한다."""
    return {k: sorted({f"{q}={o}" for q, (act, _) in R.code_side(E, case, rec, paths, {k: exits[k]})[2].items() for o in act}) for k in exits}


def run(i, n):
    OUT.mkdir(exist_ok=True); E = R.extract(); rows, fulls = R.engine_records(sorted((S / "range_iq").glob("c[0-9][0-9]")), 2); old = {r["case_id"]: r for f in (S / "range_cmp").glob("rows_w2*.jsonl") for r in map(json.loads, open(f, encoding="utf-8"))}; T = json.loads(R.TARGETS.read_text(encoding="utf-8"))
    with gzip.open(OUT / f"part_{i}_{n}.jsonl.gz", "wt", encoding="utf-8") as z:
        for t in T[i * len(T) // n:(i + 1) * len(T) // n]:
            cid = t["case_id"]; o = old[cid]
            with gzip.open(exe(cid), "rt", encoding="utf-8") as g: head, paths, *combos = map(json.loads, g)
            case = json.loads((B / t["file"]).read_bytes()); rec, sid = R.load(fulls, cid); want = [k for k, s in o["cells"].items() if M.made(k, s) and not isinstance(q := M.ratio(k, s, (o.get("combos") or {}).get("values", 0)), str) and not q[2]]; at = []
            for c in head["cells"]:
                hit = [x for x in case["state"] if x.get("slot") == c["slot"]] + [x for p in case["params"] for x in [p] + list(p.get("fields") or []) if c["slot"] in (x.get("slot"), x.get("name"))]; assert len(hit) == 1; at.append((hit[0], c["values"]))
            F = R.Function(case, rec, sid, R.ONES); exits, vals = {}, {k: [] for k in want}
            for x in combos:
                assert "na" not in x; exits.setdefault(x["path"], x["exit"])
                if not want: continue
                for (row, v), j in zip(at, x["i"]): row["value"] = v[j]
                _, tr = F.compare({"exit": x["exit"], "sstore_seq": x["sstore_seq"], "opcodes": paths[x["path"]]["opcodes"]}, head["target"], x["pre"])
                for k in want: vals[k].append(str(R.number(tr[k][1])) if x["exit"]["kind"] == "normal" else None)
            oc = outcomes(E, json.loads((B / t["file"]).read_bytes()), rec, paths, exits); assert {q for v in oc.values() for q in v} == {f"{k}={a}" for k, (act, _) in o["br"].items() for a in act}, cid
            for k in want: v = [int(y) for y in vals[k] if y is not None]; assert (str(min(v)), str(max(v)), len(set(v))) == (o["cells"][k]["min"], o["cells"][k]["max"], o["cells"][k]["distinct"]), cid
            z.write(json.dumps({"case_id": cid, "k": t["k"], "base": head["base"], "size": [len(c["values"]) for c in head["cells"]], "i": [x["i"] for x in combos], "path": [x["path"] for x in combos], "out": oc, "vals": vals, "can": sum(len(c) for _, c in o["br"].values()), "wide": sum(M.ratio(k, o["cells"][k], o["combos"]["values"])[0] > 1 for k in want)}, ensure_ascii=False) + "\n")
    print(i, n, "ok", flush=True)


def picks(r):
    """고르는 법 1–4 → 조합의 번호들. "가운데" = 기준 값(head 의 base): 생성기가 검사를 통과하도록 고른 값이고 범위의 한가운데가 아닐 수 있다."""
    at = {tuple(x): j for j, x in enumerate(r["i"])}; b = tuple(r["base"]); ends = [(0, s - 1) for s in r["size"]]; put = lambda j, v: b[:j] + (v,) + b[j + 1:]
    return {"하나": {at[b]}, "셋": {at[b], at[tuple(e[0] for e in ends)], at[tuple(e[1] for e in ends)]}, "한 칸씩": {at[b]} | {at[put(j, v)] for j, e in enumerate(ends) for v in e}, "모든 구석": {at[b]} | {at[q] for q in itertools.product(*ends)},
            "구석만(기준 값 없이)": {at[q] for q in itertools.product(*ends)}, "모두 최소와 모두 최대만(기준 값 없이)": {at[tuple(e[0] for e in ends)], at[tuple(e[1] for e in ends)]}}      # 뒤의 둘은 결과를 본 뒤 더함(FEW_INPUTS.md 7 절)


def one(r):
    """함수 하나 → {법: {runs, path, out, ends, share}}."""
    N = len(r["i"]); P = collections.defaultdict(set); O = collections.defaultdict(set)
    for j, p in enumerate(r["path"]):
        P[p].add(j)
        for q in r["out"].get(str(p), []): O[q].add(j)
    V = []
    for v in r["vals"].values(): w = {j: int(x) for j, x in enumerate(v) if x is not None}; V.append((w, min(w.values()), max(w.values())))
    res, pk = {}, picks(r)
    for nm, s in pk.items():
        e, sh = [], []
        for w, a, b in V: g = [w[j] for j in s if j in w]; e.append(float(bool(g) and min(g) == a and max(g) == b)); sh.append((max(g) - min(g) + 1) / (b - a + 1) if g else 0.0)
        res[nm] = {"runs": len(s), "path": [float(bool(x & s)) for x in P.values()], "out": [float(bool(x & s)) for x in O.values()], "ends": e, "share": sh}
    for nm, n in [(f"무작위 {n}", n) for n in (1, 3, 5, 10, 20, 50)] + [("무작위, 한 칸씩과 같은 수", len(pk["한 칸씩"])), ("무작위, 모든 구석과 같은 수", len(pk["모든 구석"]))]:
        n = min(n, N); T = math.comb(N, n); miss = lambda m: math.comb(N - m, n) / T; e, sh = [], []
        for w, a, b in V:
            c = sorted(collections.Counter(w.values()).items()); lo = sum(m for v, m in c if v == a); hi = sum(m for v, m in c if v == b); e.append(1 - miss(lo) - miss(hi) + miss(lo + hi)); tot = sum(m for _, m in c); x, below, pany = 0.0, 0, 1 - miss(tot)
            for v, m in c: pmax = miss(tot - below - m) - miss(tot - below); pmin = miss(below) - miss(below + m); below += m; x += (v - a) / (b - a + 1) * (pmax - pmin)
            sh.append(x + pany / (b - a + 1))
        res[nm] = {"runs": n, "path": [1 - miss(len(x)) for x in P.values()], "out": [1 - miss(len(x)) for x in O.values()], "ends": e, "share": sh}
    return res


def table(R_, wt):
    out = {}
    for nm in next(iter(R_))["res"]:
        q = {"실행": round(sum(wt[r["case_id"]] * r["res"][nm]["runs"] for r in R_), 1)}
        for a, b in (("path", "경로"), ("out", "분기"), ("ends", "양 끝을 다 본 칸"), ("share", "본 범위의 몫(평균)")): s = sum(wt[r["case_id"]] * sum(r["res"][nm][a]) for r in R_); d = sum(wt[r["case_id"]] * len(r["res"][nm][a]) for r in R_); q[b] = [round(s, 1), round(d, 1), round(s / d, 4) if d else None]
        if not nm.startswith("무작위"): q["경로를 모두 본 함수"] = round(sum(wt[r["case_id"]] * all(r["res"][nm]["path"]) for r in R_) / sum(wt[r["case_id"]] for r in R_), 4); sh = sorted(x for r in R_ for x in r["res"][nm]["share"]); q["본 범위의 몫(가운데 값)"] = round(sh[len(sh) // 2], 4) if sh else None
        out[nm] = q
    return out


def main():
    X = [json.loads(l) for f in sorted(OUT.glob("part_*.jsonl.gz")) for l in gzip.open(f, "rt", encoding="utf-8")]; assert len(X) == len({r["case_id"] for r in X}) == 850; H = {x["case_id"]: x["body"] for x in map(json.loads, open(B / "body_hash.jsonl", encoding="utf-8"))}; n = collections.Counter(H[r["case_id"]] for r in X)
    for r in X: r["res"] = one(r)
    one1 = {r["case_id"]: 1 for r in X}; body = {r["case_id"]: 1 / n[H[r["case_id"]]] for r in X}; out = {"함수": 850, "모든 조합": sum(len(r["i"]) for r in X), "모든 함수": table(X, one1), **{f"범위 칸 {k} 개": table([r for r in X if r["k"] == k], one1) for k in (1, 2, 3, 4)}, f"본문마다 한 번({len(n)})": table(X, body), "해석 한 번": {"실행": 850, "놓친 경로의 분기·문장·값": 0, "가능하다고 한 분기 결과": sum(r["can"] for r in X), "그 가운데 실제로 나온 것": sum(len({q for v in r["out"].values() for q in v}) for r in X), "값 칸 가운데 넓게 낸 것": [sum(r["wide"] for r in X), sum(len(r["vals"]) for r in X)]}}
    (B / "few_inputs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in out.items():
        print("==", k, "" if isinstance(v, dict) else v)
        if isinstance(v, dict):
            for a, b in v.items(): print("  ", a, json.dumps(b, ensure_ascii=False))


if __name__ == "__main__": run(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "run" else main()
