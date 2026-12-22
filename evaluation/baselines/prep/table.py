# -*- coding: utf-8 -*-
"""준비 작업의 표. run.py 의 결과(타깃마다 jsonl)에서 (1) 함수마다 한 줄인 표를 쓰고, (2) 합계는 그 표를 다시 읽어 거기서만 계산한다. 정의 baselines/PREPARATION_DEFINITION.md 2·3 절.
usage(저장소 뿌리): table.py <결과 폴더> [--to DIR]   → DIR/functions.jsonl(함수마다), DIR/totals.json, DIR/TOTALS.md (기본 DIR = 결과 폴더/table)
네 수: (ㄱ) 새로 쓰는 문장, (ㄴ) 흉내 낼 외부 계약이 있는 함수, (ㄷ) 이름으로 바로 넣을 수 없는 값, (ㄹ) 입력 하나를 바꿀 때 고칠 곳. 첫머리에 세지 못한 함수의 수와 까닭을 둔다."""
import collections, glob, hashlib, json, pathlib, re, statistics, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
B = HERE.parent
sha = lambda b: hashlib.sha256(b).hexdigest()[:16]
LV = ("읽음", "뺌")


def reuse(rows):
    """한 타깃의 함수를 이름의 차례로 보며, 앞의 함수들을 위해 쓴 파일에 글자까지 같은 문장이 있으면 다시 쓰는 몫 → {case_id: {도구: {판: [모두, 새로 쓰는 것, 이 계약의 몇 번째 함수]}}}."""
    out, seen, nth = collections.defaultdict(dict), collections.defaultdict(collections.Counter), collections.Counter()
    for r in sorted(rows, key=lambda r: r["case_id"]):
        if "세지 못함" in r:
            continue
        nth[r["case_id"].split("::")[1].split(".")[0]] += 1
        for t in ("W1", "W2"):
            for lv in LV:
                x = (r.get(t) or {}).get(lv) or {}
                if not x.get("길"):
                    continue
                mine = collections.Counter(x["문장의 글"] + x.get("명령의 글", []))
                new = sum(n for s, n in mine.items() if not seen[t, lv][s])      # 앞에 같은 것이 있으면 모두 다시 쓴다
                out[r["case_id"]].setdefault(t, {})[lv] = [sum(mine.values()), new, nth[r["case_id"].split("::")[1].split(".")[0]]]
                seen[t, lv].update(mine)
    return out


def line(r, use, body):
    """함수 하나의 줄."""
    out = {"case_id": r["case_id"], "본문": body.get(r["case_id"]), "갈래": r.get("갈래"), "세지 못함": r.get("세지 못함")}
    if "우리" in r:
        out["우리 칸"], out["우리: 칸으로 적을 수 없는 값"] = r["우리"]["모두"], r["우리"]["칸으로 적을 수 없는 것(도구 때문)"]
    w = r.get("private 변수에 쓰는 것") or {}
    kind = {v["경로"]: v for v in r.get("값") or []}
    out["값의 꼴"] = [[v["꼴"], v["표지"], v["읽음"]] for v in r.get("값") or []]
    out["묶음 인자"] = [x["꼴"] for x in r.get("묶음 인자") or []]
    out["private 함수를 엶"] = r.get("private 함수를 엶", 0)
    for t in ("W1", "W2"):
        for lv in LV:
            x = (r.get(t) or {}).get(lv)
            if not x:
                continue
            c = x.get("셈") or {}
            out[f"{t} {lv}"] = {"길": x["길"], **{k: v for k, v in c.items() if v}, **({"뺀 것": len(x["뺀 것"])} if x.get("뺀 것") else {}), **({"적어 둠": x["적어 둠"][:120]} if x.get("적어 둠") else {}),
                                "자리를 적은 값의 쓰는 함수": dict(collections.Counter(w.get(p.split("[")[0].split(".")[0], "아무도") for p, h in (x.get("넣은 법") or {}).items() if h == "자리를 적음")),
                                "넣은 법과 꼴": [[kind.get(p, {}).get("꼴", "?"), h] for p, h in sorted((x.get("넣은 법") or {}).items())]}
            if r["case_id"] in use and lv in use[r["case_id"]].get(t, {}):
                a, b, n = use[r["case_id"]][t][lv]
                out[f"{t} {lv}"].update({"새로 쓰는 것": b, "이 계약의 몇 번째": n})
        v = (r.get(t) or {}).get("입력 바꾸기")
        if v:
            out[f"{t} 바꾸기"] = {"행": [[q["갈래"], q["리터럴"], q["변수"], q["우리 칸"]] for q in v["행"] if "변수" in q], "못 바꾼 입력": sum("변수" not in q for q in v["행"]), "늘어난 선언": v["늘어난 선언"], "변수로 뺀 꼴": v.get("변수로 뺀 꼴") or "해당 없음"}
    if (r.get("W2") or {}).get("명령 그대로"):
        out["W2 명령 그대로"] = {k: ("같음" if v.startswith("같음") and not v.endswith(" 0") else v) for k, v in r["W2"]["명령 그대로"].items()}
    if r.get("W3b"):
        out["W3b"] = {k: r["W3b"].get(k) for k in ("까닭", "찍는 값", "찍을 방법이 없는 변수", "셈", "확인") if r["W3b"].get(k) is not None}
    if r.get("모든 길"):
        out["모든 길과 같음"] = r["모든 길"]["같음"]
    return out


def dist(xs):
    xs = sorted(xs)
    if not xs:
        return {"함수": 0}
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]
    return {"함수": len(xs), "합": sum(xs), "가운데": statistics.median(xs), "평균": round(sum(xs) / len(xs), 2), "90 %": q(0.9), "최대": xs[-1]}


def reason(s):
    s = re.sub(r"\(.*", "", s).strip()
    return s if s.startswith("기준 실행이 없음") else s


def totals(rows):
    """함수마다의 표에서만."""
    T = {"함수": len(rows)}
    bad = [r for r in rows if r["세지 못함"]]
    ok = [r for r in rows if not r["세지 못함"]]
    T["세지 못함"] = {"함수": len(bad), "까닭": dict(collections.Counter(reason(r["세지 못함"]) for r in bad).most_common())}
    T["우리 쪽: 칸으로 적을 수 없는 값이 있는 함수(도구 때문)"] = sum(bool(r.get("우리: 칸으로 적을 수 없는 값")) for r in rows)
    T["센 함수"] = len(ok)
    T["우리 쪽: 적는 칸"] = dist([r["우리 칸"] for r in ok])
    for t in ("W1", "W2"):
        got = [r for r in ok if (r.get(f"{t} 읽음") or {}).get("길")]
        if not got:
            continue
        D = T[t] = {"센 함수": len(got), "되는 길이 없는 함수": len(ok) - len(got)}
        hand = "자리를 계산한 값" if t == "W1" else "자리를 적은 값"
        for lv in LV:
            X = [(r, r[f"{t} {lv}"]) for r in got]
            g = lambda x, k: x.get(k, 0)
            cmd = lambda x: g(x, "문장") + (g(x, "명령") if t == "W2" else 0)
            E = D[lv] = {"길": dict(collections.Counter(x["길"] for _, x in X).most_common())}
            E["(ㄱ) 문장" + ("과 명령" if t == "W2" else "")] = dist([cmd(x) for _, x in X])
            if t == "W2":
                E["(ㄱ) 문장"], E["(ㄱ) 명령"] = dist([g(x, "문장") for _, x in X]), dist([g(x, "명령") for _, x in X])
            E["(ㄱ) 그 가운데 값을 넣는 문장"] = dist([g(x, "값을 넣는 문장") for _, x in X])
            E["(ㄱ) 그 밖의 문장" + ("과 명령" if t == "W2" else "")] = dist([cmd(x) - g(x, "값을 넣는 문장") for _, x in X])
            for name, f in (("계약의 첫 함수", lambda n: n == 1), ("계약의 둘째 함수부터", lambda n: n > 1)):
                Y = [x for _, x in X if f(x["이 계약의 몇 번째"])]
                E[f"(ㄱ) {name}: 모두"], E[f"(ㄱ) {name}: 앞의 것을 다시 쓰고 남는 새 문장"] = dist([cmd(x) for x in Y]), dist([x["새로 쓰는 것"] for x in Y])
            E["새로 쓰는 계약·함수·생성자"] = [sum(g(x, k) for _, x in X) for k in ("계약", "함수", "생성자")]
            E["(ㄴ) 흉내 낼 외부 계약이 있는 함수"] = sum(bool(g(x, "외부 계약") or g(x, "생성자를 위한 외부 함수") or g(x, "코드만 놓는 주소")) for _, x in X)
            E["(ㄴ) 정해 줄 외부 함수와 반환값(부를 때, 생성자)"] = [sum(g(x, k) for _, x in X) for k in ("외부 함수", "정한 반환값", "생성자를 위한 외부 함수", "생성자를 위한 반환값")]
            E["(ㄷ) 이름으로 바로 넣을 수 없어 자리를 적은 값이 있는 함수"] = sum(bool(g(x, hand)) for _, x in X)
            E["(ㄷ) 그 값의 수"] = sum(g(x, hand) for _, x in X)
            ws = collections.Counter()
            fs = collections.Counter()
            for _, x in X:
                ws.update(x["자리를 적은 값의 쓰는 함수"])
                fs.update(x["자리를 적은 값의 쓰는 함수"].keys())
            E["(ㄷ) 그 변수에 쓰는 것(값의 수)"], E["(ㄷ) 그 변수에 쓰는 것(함수의 수)"] = dict(ws), dict(fs)
            if t == "W2":
                for k in ("옮겨 적은 값", "손으로 더하거나 합친 값"):
                    E[f"(ㄷ) {k}"] = {"값": sum(g(x, k) for _, x in X), "함수": sum(bool(g(x, k)) for _, x in X)}
            E["넣는 값과 법"] = {"값": sum(g(x, "값") for _, x in X), **{k: sum(g(x, k) for _, x in X) for k in ("이름으로 넣은 값", "도구가 찾은 값", hand, "해시", "자리 더하기", "나눠 쓰는 값의 합치기")}}
            E["빼도 되는 것이 있던 함수"] = sum(bool(g(x, "뺀 것")) for _, x in X)
        V, P = collections.defaultdict(lambda: collections.defaultdict(list)), collections.Counter()
        per = []
        for r in got:
            v = r.get(f"{t} 바꾸기")
            if not v:
                continue
            P[v["변수로 뺀 꼴"] if v["변수로 뺀 꼴"] in ("같음", "해당 없음") else "다름"] += 1
            per.append(v["늘어난 선언"])
            for k, a, b, o in v["행"]:
                V[k]["리터럴"].append(a)
                V[k]["변수"].append(min(a, b))           # 변수로 빼는 것이 나을 때만 뺀다
                V[k]["우리"].append(o)
        D["(ㄹ) 입력 하나를 바꿀 때 고칠 곳"] = {k: {n: dist(xs) for n, xs in v.items()} for k, v in V.items()}
        for k in D["(ㄹ) 입력 하나를 바꿀 때 고칠 곳"].values():
            for d in k.values():
                d["입력"] = d.pop("함수")
        D["(ㄹ) 변수로 빼느라 늘어난 선언"], D["(ㄹ) 변수로 뺀 꼴을 실행한 결과"], D["(ㄹ) 다시 컴파일"] = dist(per), dict(P), "예(Solidity 파일이 바뀔 때)"
    S = collections.defaultdict(collections.Counter)
    for r in ok:
        for k, fl, rd in r["값의 꼴"]:
            S[k]["값"] += 1
            S[k]["읽은 값"] += rd
            for f in fl:
                S["표지: " + f]["값"] += 1
        for k in {k for k, *_ in r["값의 꼴"]}:
            S[k]["함수"] += 1
        for k in {"표지: " + f for _, fl, _ in r["값의 꼴"] for f in fl}:
            S[k]["함수"] += 1
        for t in ("W1", "W2"):
            for k, h in (r.get(f"{t} 읽음") or {}).get("넣은 법과 꼴") or []:
                S[k][f"{t} {h}"] += 1
    T["자료구조별(저장 값)"] = {k: dict(v) for k, v in sorted(S.items(), key=lambda x: (x[0].startswith("표지"), -x[1]["값"]))}
    A = collections.Counter(k for r in ok for k in r["묶음 인자"])
    T["자료구조별(인자)"] = {k: {"인자": n, "함수": sum(k in r["묶음 인자"] for r in ok)} for k, n in A.most_common()}
    L = [r["W3b"] for r in ok if r.get("W3b")]
    if L:
        y = [x for x in L if x.get("셈")]
        T["W3b"] = {"함수": len(L), "console.log 를 넣은 함수": len(y), "넣지 못한 까닭": dict(collections.Counter(x["까닭"][:60] for x in L if not x.get("셈"))), "원본에 넣은 문장": dist([x["셈"]["원본에 넣은 문장"] for x in y]), "찍는 값": dist([x["찍는 값"] for x in y]),
                    "읽을 식이 없는 변수가 있는 함수": sum(bool(x.get("찍을 방법이 없는 변수")) for x in y), "확인": dict(collections.Counter(re.sub(r":.*", "", x["확인"]) for x in y))}
    T["원본의 private 함수를 여는 함수"] = sum(r["private 함수를 엶"] for r in ok)
    c = [r["W2 명령 그대로"] for r in ok if r.get("W2 명령 그대로")]
    if c:
        T["점검: W2 를 명령 그대로 돌린 것"] = {"함수": len(c), "모두 같음": sum(all(v == "같음" for v in x.values()) for x in c)}
    c = [r["모든 길과 같음"] for r in ok if "모든 길과 같음" in r]
    if c:
        T["점검: 모든 길을 해 본 것과 같음"] = {"함수": len(c), "같음": sum(c)}
    u = {}
    for r in ok:
        u.setdefault(r["본문"], r)
    T["본문마다 한 번씩 셀 때"] = {"함수": len(u), **{f"{t} {lv} 문장": dist([r[f"{t} {lv}"].get("문장", 0) for r in u.values() if (r.get(f"{t} {lv}") or {}).get("길")]) for t in ("W1", "W2") for lv in LV}}
    return T


def md(T, d=0):
    out = []
    for k, v in T.items():
        if isinstance(v, dict) and v and all(not isinstance(x, (dict, list)) for x in v.values()):
            out.append("  " * d + f"- {k}: " + ", ".join(f"{a} {b}" for a, b in v.items()))
        elif isinstance(v, dict):
            out.append("  " * d + f"- {k}")
            out += md(v, d + 1)
        else:
            out.append("  " * d + f"- {k}: {v}")
    return out


def main():
    src = pathlib.Path(sys.argv[1])
    to = pathlib.Path(sys.argv[sys.argv.index("--to") + 1]) if "--to" in sys.argv else src / "table"
    body = {j["case_id"]: j["body"] for l in open(B / "body_hash.jsonl", encoding="utf-8") for j in [json.loads(l)]}
    rows, codes = [], collections.Counter()
    for f in sorted(glob.glob(str(src / "*.jsonl"))):
        head, *rs = [json.loads(l) for l in open(f, encoding="utf-8")]
        codes[head["코드"]] += 1
        use = reuse(rs)
        rows += [line(r, use, body) for r in rs]
    if len(codes) != 1:
        sys.exit(f"다른 판의 코드로 만든 결과가 섞여 있음: {dict(codes)}")
    to.mkdir(parents=True, exist_ok=True)
    (to / "functions.jsonl").write_bytes("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(rows, key=lambda r: r["case_id"])).encode())
    T = totals([json.loads(l) for l in open(to / "functions.jsonl", encoding="utf-8")])
    T = {"코드": next(iter(codes)), "타깃": sum(codes.values()), **T}
    (to / "totals.json").write_bytes((json.dumps(T, ensure_ascii=False, indent=1) + "\n").encode())
    (to / "TOTALS.md").write_bytes(("# 준비 작업의 합계 (table.py 가 functions.jsonl 에서 씀)\n\n" + "\n".join(md(T)) + "\n").encode())
    print("\n".join(md(T)))
    for f in ("functions.jsonl", "totals.json", "TOTALS.md"):
        print(sha((to / f).read_bytes()), f)


if __name__ == "__main__":
    main()
