# -*- coding: utf-8 -*-
"""범위 실험의 표 — 정의는 baselines/RANGE_METRICS.md (엔진의 결과를 보기 전에 고정). 읽는 것은 range_compare.py 의 결과뿐이다(엔진·anvil·solc 없음).
usage(저장소 뿌리): range_metrics.py [0,1,2]      → baselines/first_experiment 가 아니라 baselines/range_results.json(수만, 함수 이름 없음)과 화면. 폭 이름 0·1·2 = 값 1·3·5 개
틀린 답의 자리와 함수는 이름이 드러나므로 sealed/records/range_cmp/wrong.json 에만 쓴다."""
import collections, gzip, json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8"); B = pathlib.Path(__file__).resolve().parents[1]; S = B / "sealed/records"; W = S / "range_cmp"; C = collections.Counter; NAME = {0: "값 1 개", 1: "값 3 개", 2: "값 5 개"}; BINS = ((2, "2 이하"), (5, "3–5"), (10, "6–10"), (20, "11–20"), (10 ** 9, "21 이상"))


def steps():
    """함수마다 실행한 문장의 수: 부른 함수와 되풀이를 넣고 실험 장치의 문장은 뺌. 조합들 가운데 가장 큰 값(값 5 개의 실행)."""
    f = W / "steps.json"
    if f.exists(): return json.loads(f.read_text(encoding="utf-8"))
    out = {}
    for p in (S / "range_exec/main").glob("*.jsonl.gz"):
        with gzip.open(p, "rt", encoding="utf-8") as z: h, P = json.loads(z.readline()), json.loads(z.readline())
        out[h["case_id"]] = max(sum(s["visits"] for s in q["statements"] if not s["file"].startswith("__harness__")) for q in P)
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8"); return out


def made(k, s):
    """만든 칸인가(3 (가) 5): 반환값, 실제로 바뀐 칸, 엔진의 값에 들어올 때 값 밖의 것이 생긴 칸."""
    if k.startswith(("ret ", "rest ")) or s["moved"] or s["engine_grew"]: return True
    iv = s["engine"].get("iv"); return s["engine_grew"] is None and not s["n"].get("top") and bool(iv) and s["start"] is not None and (int(iv[0]) < int(s["start"][0]) or int(iv[1]) > int(s["start"][1]))


def ratio(k, s, combos):
    """→ (배수, 서로 다른 값의 수로 나눈 것, 실제 값이 하나인가) 또는 낼 수 없는 까닭의 글(3 (가) 7)."""
    e, n = s["engine"], s["n"]
    if n.get("wrong"): return "틀린 답이 있음"
    if k.startswith("rest "): return "묶음 칸"
    if sum(n.values()) < combos: return "일부 조합에서만 견줄 수 있음"
    if e.get("kind") == "bool": return ("참·거짓: 나온 것만 가능하다고 함" if (2 if e.get("iv") and e["iv"][0] != e["iv"][1] else 1) == s["distinct"] else "참·거짓: 하나만 나왔는데 둘 다 가능하다고 함")
    if n.get("top"): return "모름"
    if not e.get("iv") or "min" not in s: return "정수가 아님"
    w, a = int(e["iv"][1]) - int(e["iv"][0]) + 1, int(s["max"]) - int(s["min"]) + 1; return w / a, w / s["distinct"], a == 1


def dist(x):
    x = sorted(x); return {"칸": len(x), "1 배인 비율": round(sum(v == 1 for v in x) / len(x), 4), "가운데": round(x[len(x) // 2], 3), "90 %": round(x[int(.9 * len(x))], 3), "가장 큼": x[-1] if x[-1] < 1e6 else "%.3g" % x[-1]} if x else {"칸": 0}


def table(R):
    """한 폭의 행들 → 표."""
    out = {"함수": len(R), "견주지 못함": dict(C(r["skip"] for r in R if r["skip"]))}; R = [r for r in R if not r["skip"]]; cells = collections.defaultdict(list); fn = []
    for r in R:
        cb = (r.get("combos") or {}).get("values", 0); mk = []
        for k, s in r["cells"].items():
            m = made(k, s); x = ratio(k, s, cb); g = "만든 칸" if m else "읽기만 한 칸" if s["read"] else "그 밖"; cells[g].append(x); mk += [x] if m else []
        fn.append((r, cb, mk))
    for nm, gs in (("만든 칸", ["만든 칸"]), ("읽기만 한 칸", ["읽기만 한 칸"]), ("읽거나 쓴 칸", ["만든 칸", "읽기만 한 칸"]), ("모든 칸", list(cells))):
        x = [v for g in gs for v in cells[g]]; ok = [v for v in x if not isinstance(v, str)]; nb = [v for v in x if not (isinstance(v, str) and v.startswith("참·거짓"))]
        out[nm] = {"칸": len(x), "배수": dist([v[0] for v in ok]), "서로 다른 값의 수로 나눔": dist([v[1] for v in ok]), "실제 값이 하나": dist([v[0] for v in ok if v[2]]), "실제 값이 둘 이상": dist([v[0] for v in ok if not v[2]]), "배수를 낼 수 없음": dict(C(v for v in x if isinstance(v, str))), "모름의 비율(참·거짓 뺌)": [sum(v == "모름" for v in nb) + sum(v == "묶음 칸" for v in nb), len(nb)]}
    num = [(max(v[0] for v in mk if not isinstance(v, str))) for _, cb, mk in fn if cb and any(not isinstance(v, str) for v in mk)]
    out["함수 단위"] = {"정상으로 끝난 조합이 없는 함수": sum(not cb for _, cb, _ in fn), "만든 칸이 없는 함수": sum(bool(cb) and not mk for _, cb, mk in fn), "배수를 낼 수 있는 만든 칸이 있는 함수": len(num), "그 칸이 모두 1 배인 함수": sum(v == 1 for v in num), "가장 넓은 칸의 배수": dist(num), "만든 칸에 모름이 있는 함수": [sum(any(v in ("모름", "묶음 칸") for v in mk) for _, cb, mk in fn if cb and mk), sum(bool(cb) and bool(mk) for _, cb, mk in fn)]}
    br = [(set(a), set(c)) for r in R for a, c in r["br"].values()]; out["분기"] = {"지나간 조건": len(br), "가능하다고 한 결과": sum(len(c) for _, c in br), "그 가운데 나오지 않은 것": sum(len(c - a) for a, c in br), "세지 않은 조건": dict(sum((C(r["br_skip"]) for r in R), C()))}
    out["문장"] = {"갈 수 있다고 한 문장": sum(r["reach"][0] for r in R), "그 가운데 아무도 지나지 않은 것": sum(r["reach"][1] for r in R), "반복문이라 뺀 것": sum(r["reach"][2] for r in R)}
    out["종료"] = {"조합": sum(r["combos"]["all"] for r in R), "실제": dict(sum((C(r["exit"]) for r in R), C())), "판정": dict(sum((C(r["term"]) for r in R), C())), "되돌림(함수)": dict(C(str(r["reverts"]) for r in R))}
    v = {(r["case_id"], q["where"], q["path"]) for r in R for q in r["wrong"] if "path" in q} | {(r["case_id"], *k.split(" ", 1)) for r in R for k, s in r["cells"].items() if s["n"].get("wrong")}; t = [(r["case_id"], q["term"]) for r in R for q in r["wrong"] if "term" in q]
    out["틀린 답"] = {"값(칸)": len(v), "값(조합을 합친 수)": sum(s["n"].get("wrong", 0) for r in R for s in r["cells"].values()), "문장": sum(len(r["dead"]) for r in R), "분기": sum(len(a - c) for a, c in br), "종료(함수)": len({x[0] for x in t}), "함수": len({x[0] for x in v} | {x[0] for x in t} | {r["case_id"] for r in R if r["dead"] or any(set(a) - set(c) for a, c in r["br"].values())})}
    return out, {"값": sorted(v), "종료": sorted(set(t)), "문장": [(r["case_id"], r["dead"]) for r in R if r["dead"]], "분기": [(r["case_id"], k, a, c) for r in R for k, (a, c) in r["br"].items() if set(a) - set(c)]}


def main(ws):
    st = steps(); X = {}; T = {t["case_id"]: t for t in json.loads((S / "range_exec/targets.json").read_text(encoding="utf-8"))}; out, wr = {}, {}
    for w in ws:
        R = [json.loads(l) for f in sorted(W.glob(f"rows_w{w}*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(R) == len({r["case_id"] for r in R}) == 850 and {r["case_id"] for r in R} == set(T), (w, len(R)); X[w] = R; o, wr[NAME[w]] = table(R); brief = lambda t: {"함수": t["함수"], "만든 칸": {k: t["만든 칸"][k] for k in ("칸", "배수", "실제 값이 둘 이상", "모름의 비율(참·거짓 뺌)")}, "읽기만 한 칸": {k: t["읽기만 한 칸"][k] for k in ("칸", "배수")}, "함수 단위": t["함수 단위"], "분기": t["분기"], "문장": t["문장"], "틀린 답": t["틀린 답"]}
        o["범위를 넣은 칸의 수별"] = {k: brief(table([r for r in R if T[r["case_id"]]["k"] == k])[0]) for k in (1, 2, 3, 4)}; bn = lambda n: next(g for m, g in BINS if n <= m); o["실행한 문장의 수별"] = {g: brief(table([r for r in R if bn(st[r["case_id"]]) == g])[0]) for _, g in BINS}; out[NAME[w]] = o
    if len(ws) > 1:
        D = {w: {(r["case_id"], k): (made(k, s), ratio(k, s, (r.get("combos") or {}).get("values", 0))) for r in X[w] if not r["skip"] for k, s in r["cells"].items()} for w in ws}; every = [q for q in D[ws[-1]] if all(q in D[w] and not isinstance(D[w][q][1], str) for w in ws) and D[ws[-1]][q][0]]; mk = {w: sum(m and not isinstance(x, str) for m, x in D[w].values()) for w in ws}
        bn = lambda q: next(g for m, g in BINS if st[q[0]] <= m); out["같은 칸으로 나란히(만든 칸)"] = {"칸": len(every), "폭마다 배수를 낼 수 있는 만든 칸": {NAME[w]: n for w, n in mk.items()}, **{NAME[w]: dist([D[w][q][1][0] for q in every]) for w in ws}, "문장의 수별": {g: {NAME[w]: dist([D[w][q][1][0] for q in every if bn(q) == g]) for w in ws} for _, g in BINS}}
    (W / "wrong.json").write_text(json.dumps(wr, ensure_ascii=False, indent=1), encoding="utf-8"); (B / "range_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"); return out


if __name__ == "__main__":
    for k, v in main([int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "0,1,2").split(",")]).items():
        print("=====", k)
        for a, b in v.items(): print("  ", a, json.dumps(b, ensure_ascii=False))
