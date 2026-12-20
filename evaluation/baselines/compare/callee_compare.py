# -*- coding: utf-8 -*-
"""부른 함수의 안을 문장마다 견준다(정의 baselines/CALLEE_VALUES_DESIGN.md). 판정은 stmt_compare.one 을 그대로 부르고, 짝은 callee_pair.pairs 가 정한다. 엔진·anvil 없음.
usage(저장소 뿌리): callee_compare.py run <낼 폴더> <i> <n> [--shift var|node|width|path] [--post post20 --range range_iq --cells range_cmp]   (path = 차례로 맞춘 짝을 일부러 바꿔 맞추기)
줄 = {case_id: "함수 >> 부른 길", fn, depth, how(짝지은 까닭), points …}. 표는 stmt_metrics.py 가 그대로 읽는다"""
import argparse, collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import stmt_compare as M, callee_pair as P      # noqa: E402
R, S, V = M.R, M.S, M.V; C = collections.Counter


def idents(acts, top):
    """활성 → 실제 쪽의 길 [(부른 문장, 함수, 차례) …]. 폭마다 엔진의 열쇠가 달라도 같은 이름으로 모으려고 쓴다."""
    out, k = {top: ()}, C()
    for i, (f, up, st) in enumerate(acts):
        if i > top and up in out: j = k[up, st, f]; k[up, st, f] += 1; out[i] = out[up] + ((st, f, j),)
    return out


def function(t, case, head, rows, recs, E, read, a):
    """한 대상 함수 → 부른 길마다 한 줄."""
    P.V.function_of(case); u = P.unit(case["target"]); sig = [json.dumps([x["acts"], x["exit"]["kind"] == "normal"]) if "na" not in x else None for x in rows]; key = collections.defaultdict(dict); how = {}; lost = C(); tops = collections.defaultdict(dict); fid = {}; body = {}
    for v in head["tab"].values(): body.setdefault(v["fn"], v["at"])
    shape = {}
    for j, x in enumerate(rows):
        if sig[j] is None or sig[j] in shape: continue
        top = next((i for i, q in enumerate(x["acts"]) if q[0] == head["fd"]), None); shape[sig[j]] = {} if top is None else {i: q for i, q in idents(x["acts"], top).items() if q}
        for i, q in shape[sig[j]].items(): fid[q] = x["acts"][i][0]
    for w, (rec, _) in recs.items():
        mp, why = P.pairs(case, head, rows, rec["result"])
        if w == 2: lost.update(r for r, _ in why)
        for s, m in mp.items():
            for i, k in m.items():
                q = shape[s][i]; assert key[q].setdefault(w, k) == k, "한 길이 두 열쇠와 짝지어짐"
    for j, s in enumerate(sig):
        for i, q in (shape.get(s) or {}).items(): tops[q][j] = i
    sib = collections.defaultdict(list)
    for q in key: sib[q[:-1], q[-1][:2]].append(q)
    out = []
    for q in sorted(key, key=str):
        f = fid[q]
        if f not in body: lost["견줄 지점이 없는 함수의 길"] += 1; continue
        at, fd = P.holder(u, body[f]); mates = [z for z in sib[q[:-1], q[-1][:2]] if z != q]
        for z in (mates if a.shift == "path" else [q]):
            ws = {w: recs[w][0]["result"]["callees"][key[z][w]] for w in key[q] if w in key[z]}; r = M.one(t, E, recs, read, a, {"data": (head, rows), "fd": fd, "rel": at.rsplit(":", 2)[0], "cfg": ws, "top": tops[q]}); r.pop("evn", None)
            r.update(case_id="%s >> %s" % (t["case_id"], json.dumps(q)), host=t["case_id"], fn=at, depth=len(q), ordered=len(mates) > 0, no=dict(r["no"]))
            if a.shift == "path": own = {w: recs[w][0]["result"]["callees"][key[q][w]] for w in ws}; strip = lambda c: [(n["name"], n["display_line"], n["in_state"], n["state"]) for n in c["nodes"]]; r.update(mate=json.dumps(z), same=all(strip(own[w]) == strip(ws[w]) for w in ws))
            out.append(r)
    return out, lost


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=("run",)); ap.add_argument("out"); ap.add_argument("i", type=int); ap.add_argument("n", type=int); ap.add_argument("--shift", choices=("var", "node", "width", "path")); ap.add_argument("--post", default="post20"); ap.add_argument("--range", default="range_iq"); ap.add_argument("--cells", default="range_cmp"); a = ap.parse_args(); a.exec = ""; o = pathlib.Path(a.out).resolve(); assert M.B / "sealed" in o.parents; o.mkdir(parents=True, exist_ok=True)
    E = R.extract(); D = {0: sorted((S / a.post).glob("c[0-9][0-9]")), 1: sorted((S / a.range).glob("c[0-9][0-9]"))}; D[2] = D[1]; F = {w: R.engine_records(D[w], w)[1] for w in D}; K = M.read_cells(a.cells); n = C(); lost = C()
    with open(o / f"rows_{a.i}_{a.n}.jsonl", "w", encoding="utf-8", newline="\n") as z, open(o / f"lost_{a.i}_{a.n}.json", "w", encoding="utf-8") as y:
        for m, (t, case, head, rows) in enumerate(P.each()):
            if m % a.n != a.i: continue
            got, l = function(t, case, head, rows, {w: R.load(F[w], t["case_id"]) for w in F}, E, K[t["case_id"]], a); lost.update(l); n["대상 함수"] += 1; n["부른 함수가 있는 대상"] += bool(got); n["길"] += len(got)
            for r in got: z.write(json.dumps(r, ensure_ascii=False) + "\n")
        json.dump(lost, y, ensure_ascii=False)
    print(a.i, dict(n), flush=True)


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
