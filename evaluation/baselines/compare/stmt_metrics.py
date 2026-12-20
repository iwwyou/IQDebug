# -*- coding: utf-8 -*-
"""문장마다의 값 — 표(정의 baselines/STATEMENT_VALUES_DESIGN.md 3·4 절). 읽는 것은 stmt_compare.py 의 결과뿐이다.
usage(저장소 뿌리): stmt_metrics.py <stmt_compare 의 결과 폴더> <낼 이름.json>   수는 baselines/ 에, 틀린 답과 넓어진 자리의 이름은 그 폴더의 places.json 에"""
import collections, json, math, pathlib, re, sys
sys.stdout.reconfigure(encoding="utf-8"); B = pathlib.Path(__file__).resolve().parents[1]; C = collections.Counter; BINS = ((0, "0"), (2, "1–2"), (5, "3–5"), (10, "6–10"), (20, "11–20"), (10 ** 9, "21 이상")); NAME = {"0": "값 1 개", "1": "값 3 개", "2": "값 5 개"}; root = lambda q: re.match(r"[\w$]+", q)[0]; bn = lambda n: next(g for m, g in BINS if n <= m)


def size(j):
    """판정 → 배수(정수), 또는 글: 모름 · 틀림 · 참·거짓 · 집합(주소·bytes·글) · 견줄 수 없음."""
    if j[0] in ("top", "wrong", "na"): return {"top": "모름", "wrong": "틀림", "na": "견줄 수 없음"}[j[0]]
    if j[5] == "bool": return "참·거짓 맞음" if j[1] == j[2] else "참·거짓 넓음"
    if j[5] in ("addr", "bytes", "text", ""): return "집합 맞음" if j[1] == j[2] else "집합 넓음"
    return int(j[1]) / int(j[2])


tight = lambda j: (s := size(j)) == 1 or isinstance(s, str) and s.endswith("맞음")
loose = lambda j: (s := size(j)) == "모름" or isinstance(s, str) and s.endswith("넓음") or not isinstance(s, str) and s > 1


def dist(J):
    """판정들 → 표 한 줄."""
    S = [size(j) for j in J]; x = sorted(v for v in S if not isinstance(v, str)); many = [v for v, j in zip(S, J) if not isinstance(v, str) and j[3] > 1]; nb = [v for v in S if not (isinstance(v, str) and (v.startswith("참·거짓") or v == "견줄 수 없음"))]
    return {"값": len(J), "배수를 낸 값": len(x), "1 배": round(sum(v == 1 for v in x) / len(x), 4) if x else None, "가운데": x[len(x) // 2] if x else None, "90 %": round(x[int(.9 * len(x))], 3) if x else None, "가장 큼": ("%.3g" % x[-1]) if x else None, "실제 값이 둘 이상인 것": [len(many), round(sum(v == 1 for v in many) / len(many), 4) if many else None], "모름": [sum(v == "모름" for v in nb), len(nb)], "그 밖": dict(C(v for v in S if isinstance(v, str) and v != "모름"))}


def made(P, W):
    """새로 만든 값: 문장이 쓴 변수를 바로 이어진 다음 지점에서 본 것. 상태변수의 칸과 struct 의 멤버는 실제로 바뀐 조합이 있을 때만(소스의 쓰기는 뿌리 이름까지만 알므로)."""
    return {q: j for q, j in W["out"].items() if (q == root(q) and q in P["writes"]) or j[6] and ("[" in q or "." in q or q not in P["writes"])}


def cause(P, W, q):
    """넓어진 자리의 까닭(4 절 2 의 차례). reads 는 이미 모두 1 배이다."""
    f = set(P["feat"])
    if "부른 함수" in f: return "부른 함수"
    if f & {"외부 호출", "엔진이 값을 정하지 않는 내장"}: return "외부 호출이나 정하지 않는 식"
    if "삼항" in f: return "삼항"
    for k in ("나머지", "나눗셈", "비트", "거듭제곱"):
        if k in f: return k
    if "같은 변수를 두 번 읽음" in f or W["joint"][0] < math.prod(W["joint"][1] or [1]): return "관계를 잃음"
    return "그 밖"


def table(R, w, weight=None):
    out = {}; pts = [(r, P, P["w"][w]) for r in R for P in r["points"] if w in P["w"]]; live = [x for x in pts if not x[2]["dead"]]; G = collections.defaultdict(list); by = collections.defaultdict(lambda: collections.defaultdict(list)); fn = {}; seen = {}; origin, first, hits = C(), {}, []
    for r, P, W in live:
        g = {"새로 만든 값": made(P, W), "조건을 지난 값": {q: j for q, j in W["in"].items() if root(q) in P["gov"]}, "읽는 변수": {q: j for q, j in W["in"].items() if root(q) in P["reads"]}, "보이는 모든 변수": W["in"]}
        for k, v in g.items(): G[k] += v.values(); by[k][bn(P["before"])] += v.values()
        fn.setdefault(r["case_id"], []).extend(v for v in g["새로 만든 값"].values())
    for r in R:                                               # 처음 넓어진 자리
        Q = {P["at"]: (P, P["w"][w]) for P in r["points"] if w in P["w"] and not P["w"][w]["dead"]}; got = []
        for at, (P, W) in Q.items():
            rd = [j for q, j in W["in"].items() if root(q) in P["reads"]]; clean = all(tight(j) or size(j) == "견줄 수 없음" for j in rd)
            for q, j in made(P, W).items():
                if loose(j): got.append((P["before"] + .5, cause(P, W, q) if clean else "물려받음", at, q))
            for q, j in W["in"].items():
                if not loose(j): continue
                pv = [Q[a][1]["out"].get(q) for a in P["prev"] if a in Q]; before = [Q[a][1]["in"].get(q) for a in P["prev"] if a in Q]
                if P["gap"]:
                    if root(q) in P.get("loop_writes", []): got.append((P["before"], "반복문", at, q))
                elif root(q) in P["gov"] and before and all(b and tight(b) for b in before): got.append((P["before"], "조건으로 좁히지 못함", at, q))
                elif len(pv) > 1 and all(b and tight(b) for b in pv): got.append((P["before"], "합쳐짐", at, q))
        own = sorted(x for x in got if x[1] != "물려받음"); origin.update(x[1] for x in got); hits += [[r["case_id"], *x] for x in got]
        if own: first[r["case_id"]] = own[0][1]
        elif got: first[r["case_id"]] = "물려받음만(견주지 못한 자리에서 넓어짐)"
    for k, v in G.items(): out[k] = dist(v); out[k]["닿기 전에 실행한 문장의 수별"] = {g: dist(by[k][g]) for _, g in BINS if by[k][g]}
    pair = [[], []]
    for r in R:
        ps = sorted((P["before"], i, P["w"][w]) for i, P in enumerate(r["points"]) if w in P["w"] and not P["w"][w]["dead"])
        if len(ps) >= 3: pair[0] += ps[0][2]["in"].values(); pair[1] += ps[-1][2]["in"].values()
    num = {k: [j for j in v if size(j) != "견줄 수 없음"] for k, v in fn.items()}; num = {k: v for k, v in num.items() if v}
    out.update({"지점": len(pts), "틀린 답": {"값": sum(j[0] == "wrong" for _, _, W in live for s in ("in", "out") for j in W[s].values()), "어긋난 조합": sum(j[4] for _, _, W in live for s in ("in", "out") for j in W[s].values()), "갈 수 없다고 함": len(pts) - len(live), "함수": len({r["case_id"] for r, _, W in pts if W["dead"] or any(j[0] == "wrong" for s in ("in", "out") for j in W[s].values())})},
                "같은 함수의 첫 지점과 마지막 지점(지점 셋 이상)": {"첫": dist(pair[0]), "마지막": dist(pair[1])}, "함수 단위": {"새로 만든 값이 있는 함수": len(num), "그것이 모두 정확": sum(all(tight(j) for j in v) for v in num.values()), "모름이 있음": sum(any(size(j) == "모름" for j in v) for v in num.values())}, "넓어진 자리의 까닭(모든 자리)": dict(origin.most_common()), "함수마다 처음 넓어진 자리의 까닭": dict(C(first.values()).most_common())})
    if weight: k = [c for c in num]; out["함수 단위"]["본문마다 한 번"] = [round(sum(weight[c] for c in k if all(tight(j) for j in num[c])), 1), round(sum(weight[c] for c in k), 1)]
    return out, hits


def main(d, name):
    d = pathlib.Path(d); R = [json.loads(l) for f in sorted(d.glob("rows_*.jsonl")) for l in open(f, encoding="utf-8")]; assert len(R) == len({r["case_id"] for r in R}); H = {x["case_id"]: x["body"] for x in map(json.loads, open(B / "body_hash.jsonl", encoding="utf-8"))}; n = C(H[r["case_id"]] for r in R); wt = {r["case_id"]: 1 / n[H[r["case_id"]]] for r in R}; res, places = {"함수": len(R), "건너뜀": dict(C(r["skip"] for r in R if r.get("skip"))), "쓰지 않은 것": dict(sum((C(r["no"]) for r in R), C())), "하네스의 점검": dict(sum((C(r.get("evn") or {}) for r in R), C()))}, {}
    for w in NAME: res[NAME[w]], places[w] = table([r for r in R if not r.get("skip")], w, wt)
    places["틀림"] = [[r["case_id"], w, P["at"], s, q, j] for r in R for P in r["points"] for w, W in P["w"].items() for s in ("in", "out") for q, j in W[s].items() if j[0] == "wrong"] + [[r["case_id"], w, P["at"], "갈 수 없음"] for r in R for P in r["points"] for w, W in P["w"].items() if W["dead"]]
    (d / "places.json").write_text(json.dumps(places, ensure_ascii=False), encoding="utf-8"); (B / name).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"); return res


if __name__ == "__main__":
    for k, v in main(sys.argv[1], sys.argv[2]).items():
        print("==", k, "" if isinstance(v, dict) and len(str(v)) > 400 else json.dumps(v, ensure_ascii=False))
        if isinstance(v, dict) and len(str(v)) > 400:
            for a, b in v.items(): print("  ", a, json.dumps(b, ensure_ascii=False)[:700])
