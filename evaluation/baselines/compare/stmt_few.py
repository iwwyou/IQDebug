# -*- coding: utf-8 -*-
"""몇 개의 입력만 실행했을 때 문장마다의 값을 얼마나 보는가 — 정의는 baselines/FEW_INPUTS.md 5 절. 엔진·anvil 없음, 저장된 기록만 읽는다.
usage(저장소 뿌리, IQDEBUG_SOLC_DIR=evaluation/solc):
  stmt_few.py all            조각 셋을 함께 돌리고 표까지 → baselines/stmt_few_v22.json(수만)과 화면
  stmt_few.py run <i> <n>    조각 하나 → sealed/records/stmt_few22/part_i_n.jsonl
  stmt_few.py table          표만
판정은 stmt_compare.one 을 글에서 세 곳만 바꿔(조합마다의 값을 함께 남기게) 부르고, 그 판정이 저장된 행(stmt_cmp/v22)과 같은지 함수마다 본다. 고르는 법은 range_few.picks 그대로."""
import collections, gzip, hashlib, json, math, os, pathlib, subprocess, sys, types
sys.stdout.reconfigure(encoding="utf-8"); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); import stmt_metrics as X, range_few as RF      # noqa: E402
C = collections.Counter; B = X.B; S = B / "sealed/records"; OUT = S / "stmt_few22"; V22 = S / "stmt_cmp/v22/rows_0_1.jsonl"; RAND = (1, 3, 5, 10, 20, 50)


def patched():
    """stmt_compare 의 사본(메모리에서만): 값 5 개의 지점마다 RAW[지점] = {js, in·out: {변수: (형식, 판정, {조합: 값})}, miss: 견줄 수 없는 것}."""
    p = HERE / "stmt_compare.py"; t = p.read_text(encoding="utf-8")
    for a, b in (('W = {"n": len(js), "dead": dead, "in": {}, "out": {}}; P["w"][w] = W', 'W = {"n": len(js), "dead": dead, "in": {}, "out": {}}; P["w"][w] = W; Z = RAW.setdefault(k, {"js": js, "in": {}, "out": {}, "miss": []}) if w == 2 else None'),
                 ('if q not in sts: no["엔진에 이름이 없음(%s)" % side] += 1; continue', 'if q not in sts:\n                        no["엔진에 이름이 없음(%s)" % side] += 1\n                        if Z is not None: Z["miss"].append((side, typ(q), len({u.get(q) for u in acts.values() if u.get(q) is not None})))\n                        continue'),
                 ('jj = judge(v, [fit(v, u.get(q))', 'jj = judge(v, LST := [fit(v, u.get(q))'),
                 ('                    W[side][q] = jj + [', '                    if Z is not None: Z[side][q] = (typ(q), jj, dict(zip(acts, LST)))\n                    W[side][q] = jj + [')):
        assert t.count(a) == 1, a; t = t.replace(a, b)
    m = types.ModuleType("stmt_compare_raw"); m.__file__ = str(p); m.RAW = {}; exec(compile(t, str(p), "exec"), m.__dict__); return m


def integer(t, jj):
    """정수 형식인가(배열 길이 포함). 형식의 글이 먼저이고, 없으면(배열 길이 등) 판정의 종류를 본다."""
    return t[0] in ("uint", "int") if t else jj[5] not in ("bool", "addr", "bytes", "text", "참조", "")


def run(i, n):
    OUT.mkdir(exist_ok=True); M = patched(); R = M.R; E = R.extract(); D = {0: sorted((S / "post22").glob("c[0-9][0-9]")), 1: sorted((S / "range_iq22").glob("c[0-9][0-9]"))}; D[2] = D[1]; F = {w: R.engine_records(D[w], w)[1] for w in D}; K = M.read_cells("range_cmp22")
    ts = json.loads(R.TARGETS.read_text(encoding="utf-8")); fix = {l.strip() for l in open(S / "stmt_src/fix.txt", encoding="utf-8")}; old = {r["case_id"]: r for r in map(json.loads, open(V22, encoding="utf-8"))}
    with open(OUT / f"part_{i}_{n}.jsonl", "w", encoding="utf-8", newline="\n") as z:
        for t in ts[i::n]:
            cid = t["case_id"]; ex = S / "range_exec" / ("stmt_fix" if cid in fix else "stmt_main"); M.RAW.clear()
            r = M.one(t, E, {w: R.load(F[w], cid) for w in F}, K[cid], types.SimpleNamespace(exec=str(ex), shift=None)); r["no"] = dict(r["no"]); assert json.loads(json.dumps(r)) == old[cid], "판정이 저장된 행과 다름: " + cid
            with gzip.open(ex / (hashlib.sha1(cid.encode()).hexdigest()[:16] + ".jsonl.gz"), "rt", encoding="utf-8") as g: head, _, *rows = map(json.loads, g)
            N = len(rows); pk = RF.picks({"i": [x["i"] for x in rows], "base": head["base"], "size": [len(c["values"]) for c in head["cells"]]}); rnd = [(f"무작위 {q}", q) for q in RAND] + [("무작위, 한 칸씩과 같은 수", len(pk["한 칸씩"])), ("무작위, 모든 구석과 같은 수", len(pk["모든 구석"]))]
            miss = lambda m, q: math.comb(N - m, min(q, N)) / math.comb(N, min(q, N)); out = {"case_id": cid, "k": t["k"], "N": N, "runs": {**{a: len(s) for a, s in pk.items()}, **{a: min(q, N) for a, q in rnd}}, "stmt": [], "pos": [], "no": C()}
            for P in r["points"]:
                Z = M.RAW[P["at"]]; js = set(Z["js"]); out["stmt"].append({**{a: float(bool(js & s)) for a, s in pk.items()}, **{a: 1 - miss(len(js), q) for a, q in rnd}}); W = P["w"][2] if 2 in P["w"] else P["w"]["2"]; new = X.made(P, W)
                for side, ty, d in Z["miss"]:
                    if ty and ty[0] in ("uint", "int") and d > 1: out["no"]["엔진에 이름이 없음(%s)" % side] += 1
                for g, side in (("보이는 모든 변수", "in"), ("새로 만든 값", "out")):
                    for q, (ty, jj, vals) in Z[side].items():
                        if side == "out" and q not in new: continue
                        if ty and ty[0] == "enum" and jj[3] > 1: out["no"]["enum 이라 뺌(%s)" % side] += 1
                        if not integer(ty, jj) or jj[3] < 2: continue
                        if jj[0] == "na": out["no"]["견줄 수 없음(%s)" % side] += 1; continue
                        v = {j: int(x[1]) for j, x in vals.items() if x is not None}; lo, hi = min(v.values()), max(v.values()); L, H = {j for j in v if v[j] == lo}, {j for j in v if v[j] == hi}; assert lo < hi
                        out["pos"].append([g, "top" if jj[0] == "top" else int(jj[1] == jj[2]), {**{a: float(bool(L & s and H & s)) for a, s in pk.items()}, **{a: 1 - miss(len(L), q2) - miss(len(H), q2) + miss(len(L) + len(H), q2) for a, q2 in rnd}}])
            z.write(json.dumps(out, ensure_ascii=False) + "\n")
    print(i, n, "ok", flush=True)


def row(R, g, a, wt):
    """한 묶음, 한 고르는 법 → 교차와 비율. wt = 함수마다의 무게."""
    q = [0.0] * 4; per = []
    for r in R:
        P = [(p[1] == 1, p[2][a]) for p in r["pos"] if p[0] == g]
        if not P: continue
        c = [sum(s for t, s in P if t), sum(s for t, s in P if not t), sum(1 - s for t, s in P if t), sum(1 - s for t, s in P if not t)]; q = [x + wt[r["case_id"]] * y for x, y in zip(q, c)]; per.append((sum(s for _, s in P) / len(P), sum(t for t, _ in P) / len(P)))
    n = sum(q); return {"자리": round(n, 1), "실행이 양 끝을 다 봄": round((q[0] + q[1]) / n, 4) + 0.0, "해석이 똑같음": round((q[0] + q[2]) / n, 4), "둘 다": round(q[0], 1), "실행만": round(q[1], 1) + 0.0, "해석만": round(q[2], 1), "둘 다 아님": round(q[3], 1), "함수": len(per), "함수마다 평균": [round(sum(x[j] for x in per) / len(per), 4) for j in (0, 1)]} if n else None


def main():
    X_ = [json.loads(l) for f in sorted(OUT.glob("part_*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(X_) == len({r["case_id"] for r in X_}) == 850; H = {x["case_id"]: x["body"] for x in map(json.loads, open(B / "body_hash.jsonl", encoding="utf-8"))}; n = C(H[r["case_id"]] for r in X_); one = {r["case_id"]: 1 for r in X_}; body = {r["case_id"]: 1 / n[H[r["case_id"]]] for r in X_}; ways = list(X_[0]["runs"]); G = ("새로 만든 값", "보이는 모든 변수")
    few = json.loads((B / "few_inputs.json").read_text(encoding="utf-8")); runs = {a: sum(r["runs"][a] for r in X_) for a in ways}; bad = [a for a in ways if few["모든 함수"][a]["실행"] != runs[a]]; assert not bad and sum(r["N"] for r in X_) == few["모든 조합"], bad      # 5 절 7 의 점검
    J = json.loads((B / "range_results_v22.json").read_text(encoding="utf-8")); rng = next(v for k, v in J.items() if k == "값 5 개")
    st = lambda R, a, wt: {"지나지 않음": round(1 - sum(wt[r["case_id"]] * sum(x[a] for x in r["stmt"]) for r in R) / sum(wt[r["case_id"]] * len(r["stmt"]) for r in R), 4), "함수마다 평균": round(sum(1 - sum(x[a] for x in r["stmt"]) / len(r["stmt"]) for r in R if r["stmt"]) / sum(bool(r["stmt"]) for r in R), 4)}
    out = {"함수": 850, "모든 조합": sum(r["N"] for r in X_), "실행의 수": runs, "뺀 자리": dict(sum((C(r["no"]) for r in X_), C())), "모름이라 똑같지 않음으로 센 자리": {g: sum(p[0] == g and p[1] == "top" for r in X_ for p in r["pos"]) for g in G},
           "문장": {"실제로 지난 문장(견준 지점)": sum(len(r["stmt"]) for r in X_), "모든 문장": {a: st(X_, a, one) for a in ways}, "본문마다 한 번": {a: st(X_, a, body)["지나지 않음"] for a in ways}, "해석": {"놓친 문장(지났는데 갈 수 없다고 함)": json.loads((B / "stmt_results_v22.json").read_text(encoding="utf-8"))["값 5 개"]["틀린 답"]["갈 수 없다고 함"], "범위 실험의 셈": rng["문장"]}}}
    for g in G: out[g] = {"모든 함수": {a: row(X_, g, a, one) for a in ways}, f"본문마다 한 번({len(n)})": {a: row(X_, g, a, body) for a in ways}, **{f"범위 칸 {k} 개": {a: row([r for r in X_ if r["k"] == k], g, a, one) for a in ways if not a.startswith("무작위")} for k in (1, 2, 3, 4)}, "범위 칸 2–4 개": {a: row([r for r in X_ if r["k"] > 1], g, a, one) for a in ways if not a.startswith("무작위")}}
    (B / "stmt_few_v22.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    def show(k, v, d=0):
        if isinstance(v, dict) and any(isinstance(x, dict) for x in v.values()):
            print("  " * d + "== " + str(k)); [show(a, b, d + 1) for a, b in v.items()]
        else: print("  " * d + str(k), json.dumps(v, ensure_ascii=False))
    [show(k, v) for k, v in out.items()]


if __name__ == "__main__":
    if sys.argv[1] == "run": run(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == "table": main()
    else:
        P = [subprocess.Popen([sys.executable, __file__, "run", str(i), "3"], env={**os.environ, "PYTHONIOENCODING": "utf-8"}) for i in range(3)]; assert not any([p.wait() for p in P]); main()
