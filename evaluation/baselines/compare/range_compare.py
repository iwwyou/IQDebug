# -*- coding: utf-8 -*-
"""범위 실험: 구간 하나로 해석한 엔진 기록과 그 안의 모든 조합을 실제로 실행한 결과의 비교 (설계 baselines/RANGE_EXPERIMENT_HARNESS.md 7 절).

  range_compare.py run --exec DIR --records DIR… --width 2|1|0 --out DIR [--part i n]    range_exec.py 의 결과와 견준다(폭 0 은 기준점 조합만)
  range_compare.py first --records DIR… [--part i n]     확인용: 첫 실험의 기준 실행을 같은 길로 견줘 첫 실험의 결과와 같은지 본다
  range_compare.py total --out DIR                       조각을 합쳐 수만 낸다

판정은 compare_values.one 을 조합마다 그대로 부른다(새 판정 규칙이 없다). 함수의 준비(배치·엔진 기록)만 한 번 한다. 더한 것:
  reverts   모든 조합이 되돌림(all) · 일부(some) · 없음(none). 값은 정상 종료한 조합에서만 견주므로 견준 조합의 수를 함께 둔다
  cells     칸마다 견준 조합 수, 판정의 수, 실제 값의 수·가장 작은 값·가장 큰 값, 엔진 구간
  lines/br  서로 다른 길마다 first_experiment/extract.actual 로 본 문장과 분기. br = 자리마다 실제로 나온 결과와 엔진이 가능하다고 한 결과
결과에는 성공한 함수가 드러난다 — sealed/ 아래에만 쓴다."""
import argparse, collections, gzip, hashlib, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_values as V          # noqa: E402
import selfid                       # noqa: E402

B = HERE.parent
sys.path.insert(0, str(B)); import harness_sel as HS      # noqa: E402  (B-436 — IQ_HARNESS, 기본 harness/)
SEALED = B / "sealed" / "records"
TARGETS = SEALED / "range_exec" / "targets.json"
TRACK = {}                          # put 이 판정한 칸 "자리 경로" → (엔진 값, 실제 값, 실제 값이 시작 값과 다른가, 시작 값). 견줄 수 없는 값은 na 로만 센다
_put = V.put


def put(out, where, path, v, act, old, self_addr):
    _put(out, where, path, v, act, old, self_addr)
    if where + " " + path in out["v"]:
        TRACK[where + " " + path] = v, act, old is not None and act != old, old


V.put = put


def extract():
    """first_experiment/extract.py 는 명령으로 도는 파일이라 인자를 비우고 부른다."""
    argv, sys.argv = sys.argv, ["extract.py"]
    sys.path.insert(0, str(B / "first_experiment"))
    try:
        import extract as E
    finally:
        sys.argv = argv
    return E


def number(act):
    return act[1] if act[0] in ("int", "addr", "bytes") else None


class Function:
    """한 함수의 준비 — 배치, 반환 형식, 엔진 기록."""
    def __init__(self, case, rec, sid, ones):
        self.case, self.rec, self.sid, self.one1 = case, rec, sid, case["definition_id"] in ones
        self.fd, self.rel = V.function_of(case)
        self.lay = V.layout_of(case, self.fd, self.rel)
        self.rets = V.returns_of(case, self.fd)

    def compare(self, row, target, storage):
        """조합 하나. row = {exit, sstore_seq, opcodes}, storage = 그 조합이 건드린 slot 의 시작 값. case 의 값은 이미 그 조합의 것이다."""
        case, rec = self.case, self.rec
        rd = (row["exit"].get("return_data") or "0x")[2:]
        rec["_keys"] = V.case_keys(case) + [int(rd[i:i + 64], 16) for i in range(0, min(len(rd) // 64, 64) * 64, 64)]
        TRACK.clear()
        start = V.start_storage(case, self.lay, {"target": target, "prestate": {target: {"storage": storage}}})
        c = V.one(self.lay, self.rets, {**row, "_target": target}, start, rec, self.one1, self.sid)
        if c["term"] == "never_reverts" and (why := V.unmodelled(V.unit(case["target"])[1], row["exit"], row.get("opcodes"))):
            c["term"], c["term_why"] = "not_modelled", why
        if row["exit"]["kind"] == "revert" and c["term"] == "ok":
            try:
                c["revert_at"] = V.revert_at(V.engine_sites(rec, self.fd.get("name")), V.revert_site(case, row["exit"].get("revert_location")))
            except V.Na as x:
                c["revert_at"] = str(x)
        return c, dict(TRACK)


def part(xs, a):
    """조각 i/n. 같은 타깃이 흩어지지 않게 이어진 덩어리로 나눈다(타깃마다 한 번 컴파일한다)."""
    i, n = a.part or (0, 1)
    return xs[i * len(xs) // n:(i + 1) * len(xs) // n]


def engine_records(dirs, w):
    """(case_id → 행, case_id → (기록 파일, 자기 번호))."""
    rows, fulls = {}, {}
    for d in map(pathlib.Path, dirs):
        sid = selfid.of(d)
        for l in open(d / "rows.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r.get("w") == w and r.get("mode") == "record":
                cid = r["case_id"]
                rows[cid] = r
                fulls[cid] = (d / "full" / ("%s_w%d.json.gz" % (hashlib.sha1(cid.encode("utf-8")).hexdigest()[:16], w)), sid)
    return rows, fulls


def load(fulls, cid):
    f, sid = fulls[cid]
    with gzip.open(f, "rt", encoding="utf-8") as z:
        rec = json.load(z)
    if rec["case_id"] != cid or selfid.seen(rec, sid) is False:
        sys.exit("기록이 다른 케이스의 것이거나 자기 주소의 번호가 다르다")
    return rec, sid


ONES = set((HERE / "addr1_defs.txt").read_text(encoding="utf-8").split("\n"))
C = collections.Counter


def code_side(E, case, rec, paths, exits):
    """서로 다른 길마다 문장과 분기. → (문장 수의 합, 갈 수 없다고 한 문장 [(줄, 종류)], {분기 자리: [나온 결과, 가능하다고 한 결과]}, 뺀 까닭)."""
    g = E.S.ns(rec["result"]).cfg
    ng = E.S.NG(g)
    ast, rel_of = E.S.ast_of(case["target"])
    p = case["definition_id"].split("|")
    st, ln, _ = (int(x) for x in p[-1].split(":"))
    fd = ast.find_function(rel_of[p[-3]], st, ln)
    ran, dead, br, skip = C(), set(), {}, C()
    for k, q in enumerate(paths):
        if k not in exits or not q["statements"]:
            continue
        a = E.actual(case, g, ng, {"statements": q["statements"], "exit": exits[k]}, ast, fd)
        ran.update(a["ran"])
        skip.update(a["br_skip"])
        dead |= {(str(d[0]), str(d[1]), str(d[3])) for d in a["dead"]}
        for kind, line, act, can in a["br"]:
            x = br.setdefault(f"{kind}:{line}", [set(), set(can)])
            x[0] |= set(act)
    return dict(ran), sorted(dead), {k: [sorted(x) for x in v] for k, v in br.items()}, dict(skip)


def reach(E, case, rec, paths, exits):
    """대상 본문의 문장 가운데 [엔진이 갈 수 있다고 한 것, 그 가운데 어느 조합도 지나지 않은 것, 반복문이라 뺀 것]. 값 없는 return·continue·break 는 뺀다(RANGE_METRICS.md 3 (다) 2)."""
    g = E.S.ns(rec["result"]).cfg
    ng = E.S.NG(g)
    ast, rel_of = E.S.ast_of(case["target"])
    p = case["definition_id"].split("|")
    st, ln, _ = (int(x) for x in p[-1].split(":"))
    fd, rel = ast.find_function(rel_of[p[-3]], st, ln), case["file"].split("/", 2)[2]
    key = lambda n: (ast.where(n)["line"], n["nodeType"], int(n["src"].split(":")[1]))
    seen = {(s["line"], s["kind"], int(s["id"].rsplit(":", 1)[1])) for k, q in enumerate(paths) if k in exits for s in q["statements"] or [] if s["file"] == rel}
    at = collections.defaultdict(list)
    for n in g.nodes:
        if n.origin is None and n.id != g.entry:
            at[n.display_line].append(n)
    live = idle = loop = 0
    for n, lp in E.stmts((fd.get("body") or {}).get("statements") or []):
        if n["nodeType"] in ("Continue", "Break") or n["nodeType"] == "Return" and not n.get("expression"):
            continue
        ns = at[key(n)[0]]
        if lp:
            loop += 1
        elif any(not ng.is_dead(x.id) for x in ns):
            live += 1
            idle += key(n) not in seen
    return [live, idle, loop]


def grew(x, y):
    """값의 글 x(들어올 때) → y(나갈 때)에서 x 밖의 것이 생겼는가."""
    if x == y or "⊤" in x or x.startswith("symbol_"):
        return False
    iv = lambda s: re.fullmatch(r"(?:array\(len=)?\[(-?\d+),(-?\d+)\]\)?", s)
    st = lambda s: re.fullmatch(r"(\w+)\(\{(.*?)\}(.*)\)", s)
    if iv(x) and iv(y):
        return int(iv(y)[1]) < int(iv(x)[1]) or int(iv(y)[2]) > int(iv(x)[2])
    if st(x) and st(y) and st(x)[1] == st(y)[1]:
        return not set(st(y)[2].split(", ")) <= set(st(x)[2].split(", "))
    return True


def cell_side(E, case, rec, keys):
    """칸마다 [함수가 읽는 칸인가, 엔진의 나갈 때 값에 들어올 때 값 밖의 것이 생겼는가(좁아지기만 했으면 아님. 들어올 때의 이름이 없으면 None)]. RANGE_METRICS.md 3 (가) 5."""
    cfg = rec["result"]["cfg"]
    s0, s1 = (next(n for n in cfg["nodes"] if n["id"] == cfg[k])["state"] or {} for k in ("entry", "exit"))
    read = {wh + " " + p: rd == "read" for wh, p, _, rd in E.UC.classify(case, rec, {"v": {k: "x" for k in keys if not k.startswith("rest ")}}, ("x",)) if wh in ("cell", "len")}
    out = {}
    for k in keys:
        wh, p = k.split(" ", 1)
        if wh == "len":
            q = p[:-7] if p.endswith(".length") else p
            f = lambda s: str(s[q]) if str(s.get(q, "")).startswith("array(len") else (lambda m: "[%d,%d]" % (m, m) if m else None)(sum(1 for x in s if x.startswith(q + "[") and x[len(q):].split("]")[0][1:].isdigit() and "]" not in x[len(q):].split("]", 1)[1].replace("[", "")))
            ch = None if f(s0) is None or f(s1) is None else grew(f(s0), f(s1))
        else:
            ch = grew(str(s0[p]), str(s1[p])) if p in s0 and p in s1 else None
        out[k] = [read.get(k, False), ch]
    return out


def width(a):
    out = pathlib.Path(a.out).resolve()
    if B / "sealed" not in out.parents:
        sys.exit("결과에는 성공한 함수의 목록이 든다 — baselines/sealed/ 아래에만 쓴다")
    out.mkdir(parents=True, exist_ok=True)
    E, (rows, fulls) = extract(), engine_records(a.records, a.width)
    res = []
    for t in part(json.loads(TARGETS.read_text(encoding="utf-8")), a):
        cid = t["case_id"]
        r = {"case_id": cid, "k": t["k"]}
        res.append(r)
        fp = pathlib.Path(a.exec) / (hashlib.sha1(cid.encode()).hexdigest()[:16] + ".jsonl.gz")
        w = rows.get(cid)
        r["skip"] = "실제 실행 없음" if not fp.exists() else "엔진 기록 없음" if w is None else "엔진 %s:%s" % (w["status"], w.get("error_type")) if w["status"] != "ok" else None
        if r["skip"]:
            continue
        with gzip.open(fp, "rt", encoding="utf-8") as z:
            head, paths, *combos = map(json.loads, z)
        body = (B / t["file"]).read_bytes()
        if hashlib.sha256(body).hexdigest()[:12] != head["case_sha"] or len(combos) != head["n"]:
            sys.exit("실행 결과와 케이스가 맞지 않거나 줄이 모자라다")
        case = json.loads(body)
        rec, sid = load(fulls, cid)
        cells = []
        for c in head["cells"]:
            hit = [x for x in case["state"] if x.get("slot") == c["slot"]] + [x for p in case["params"] for x in [p] + list(p.get("fields") or []) if c["slot"] in (x.get("slot"), x.get("name"))]
            if len(hit) != 1:
                sys.exit("범위 칸의 행이 하나가 아님")
            cells.append((hit[0], c["values"]))
        if a.width == 0:
            combos = [x for x in combos if x["i"] == head["base"]]
        elif a.width == 1:
            combos = [x for x in combos if x["in1"]]
        F = Function(case, rec, sid, ONES)
        n, seen, wrong, exits = collections.defaultdict(C), {}, [], {}
        for x in combos:
            n["combos"]["all"] += 1
            if x.get("gas_cap"):
                n["combos"]["gas_cap"] += 1
            if "na" in x:
                n["na"][x["na"]] += 1
                continue
            for (row, vals), i in zip(cells, x["i"]):
                row["value"] = vals[i]
            exits.setdefault(x["path"], x["exit"])
            c, track = F.compare({"exit": x["exit"], "sstore_seq": x["sstore_seq"], "opcodes": paths[x["path"]]["opcodes"]}, head["target"], x["pre"])
            n["exit"][x["exit"]["kind"]] += 1
            n["term"][c["term"] + ("" if c["term"] == "ok" else " " + str(c["term_why"] or ""))] += 1
            n["v"].update(c["n"])
            n["na_values"].update(c["na"])
            n["inner_revert"][str(c["inner_revert"])] += 1
            if "revert_at" in c:
                n["revert_at"][c["revert_at"]] += 1
            if x["exit"]["kind"] == "normal" and c["term"] == "ok":
                n["combos"]["values"] += 1
            for q in c["wrong"][:3] if len(wrong) < 20 else []:
                wrong.append({"i": x["i"], **q})
            if c["term"] in ("unreachable", "never_reverts") and len(wrong) < 20:
                wrong.append({"i": x["i"], "term": c["term"], "why": c["term_why"]})
            for key, (v, act, moved, old) in track.items():
                s = seen.setdefault(key, {"n": C(), "act": set(), "engine": v, "moved": False, "start": set()})
                s["moved"] |= moved
                s["start"].add(None if old is None else number(old))
                s["n"][c["v"].get(key)] += 1
                s["act"].add(number(act) if number(act) is not None else repr(act))
        if a.width == 0 and len(combos) == 1 and "na" not in combos[0]:
            r["first"] = {k: (dict(v) if isinstance(v, C) else v) for k, v in c.items()}
        r.update({k: dict(v) for k, v in n.items()})
        bad = n["exit"]["revert"] + n["exit"]["panic"]
        r["reverts"] = None if not sum(n["exit"].values()) else "all" if not n["exit"]["normal"] else "some" if bad else "none"
        r["wrong"] = wrong
        case0 = json.loads(body)
        side = cell_side(E, case0, rec, list(seen))
        r["reach"] = reach(E, case0, rec, paths, exits)
        r["cells"] = {k: {"moved": s["moved"], "read": side[k][0], "engine_grew": side[k][1], "start": [str(min(s["start"])), str(max(s["start"]))] if all(isinstance(x, int) for x in s["start"]) else None, "n": {str(x): y for x, y in s["n"].items()}, "distinct": len(s["act"]),
                          **({"min": str(min(s["act"])), "max": str(max(s["act"]))} if all(isinstance(x, int) for x in s["act"]) else {}),
                          "engine": {q: s["engine"].get(q) for q in ("iv", "bits", "kind", "top", "unwritten") if q in (s["engine"] or {})}} for k, s in seen.items()}
        r["ran"], r["dead"], r["br"], r["br_skip"] = code_side(E, json.loads(body), rec, paths, exits)
        r["paths"] = len(exits)
    name = "rows_w%d%s.jsonl" % (a.width, "_%d_%d" % tuple(a.part) if a.part else "")
    (out / name).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8", newline="\n")
    print(name, len(res), "함수, 건너뜀", sum(1 for r in res if r["skip"]), flush=True)


def first(a):
    """첫 실험의 기준 실행(full_v1 의 행과 그 prestate)을 같은 길로 견준다 — 대상 850 함수 모두 첫 실험의 저장된 결과(v20, 2,653 을 모두 견준 것)와 같아야 한다. 기록도 v20 의 것(post20)을 준다."""
    rows, fulls = engine_records(a.records, 0)
    ts = part(json.loads(TARGETS.read_text(encoding="utf-8")), a)
    want = {t["case_id"] for t in ts}
    old = {r["case_id"]: r for r in map(json.loads, open(SEALED / "first_experiment20" / "values.jsonl", encoding="utf-8")) if r["case_id"] in want}
    ex = {}
    for ch in sorted({t["chunk"] for t in ts}):
        for l in open(HS.HARNESS / "results" / "exec" / f"full_v1_{ch}.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r["case_id"] in want:
                ex[r["case_id"]] = {k: r[k] for k in ("exit", "sstore_seq", "opcodes", "inject_plan", "statements")}
    E, n, bad = extract(), C(), C()
    for t in ts:
        cid = t["case_id"]
        case, e = json.loads((B / t["file"]).read_bytes()), ex[cid]
        plan = json.loads((HS.HARNESS / "results" / "exec" / e["inject_plan"]["file"]).read_text(encoding="utf-8"))
        store = next((x.get("storage") for k, x in plan["prestate"].items() if k.lower() == plan["target"].lower()), None) or {}
        rec, sid = load(fulls, cid)
        F = Function(case, rec, sid, ONES)
        for again in (False, True):                     # 같은 기록으로 두 번 — 준비를 여러 조합이 같이 써도 결과가 바뀌지 않는가
            c, track = F.compare(e, plan["target"].lower(), store)
            c = json.loads(json.dumps(c, ensure_ascii=False))
            d = [k for k in c if c[k] != old[cid].get(k)]
            n["같음" if not d else "다름"] += 1
            bad.update(d)
            if set(track) != set(c["v"]):
                bad["모은 칸과 판정한 칸이 다름"] += 1
        got = code_side(E, case, rec, [e], {0: e["exit"]})
        n["문장"] += got[0].get("ran", 0)
        n["갈 수 없다고 한 문장"] += len(got[1])
        n["분기"] += len(got[2])
        n["분기에서 안 맞음"] += sum(1 for x, y in got[2].values() if not set(x) <= set(y))
    print(len(ts), "함수", dict(n), "다른 항목", dict(bad), flush=True)


def total(a):
    for w in (0, 1, 2):
        R, seen = [], set()
        for f in sorted(pathlib.Path(a.out).glob("rows_w%d*.jsonl" % w)):
            for r in map(json.loads, open(f, encoding="utf-8")):
                if r["case_id"] in seen:
                    sys.exit("같은 함수가 두 조각에 있다")
                seen.add(r["case_id"])
                R.append(r)
        if not R:
            continue
        S = [r for r in R if not r["skip"]]
        add = lambda k: dict(sum((C(r.get(k) or {}) for r in S), C()))
        print("폭", w, "| 함수", len(R), "견줌", len(S), "건너뜀", dict(C(r["skip"] for r in R if r["skip"])))
        for k in ("combos", "exit", "term", "v", "na", "na_values", "revert_at", "inner_revert", "ran", "br_skip"):
            print("  ", k, add(k))
        print("   되돌림: 함수", dict(C(str(r["reverts"]) for r in S)), "| 일부만 되돌린 함수에서 값을 견준 조합", sum(r["combos"].get("values", 0) for r in S if r["reverts"] == "some"), "/", sum(r["combos"]["all"] for r in S if r["reverts"] == "some"))
        print("   틀림이 있는 함수", sum(1 for r in S if r["wrong"]), "| 갈 수 없다고 한 문장이 실행된 함수", sum(1 for r in S if r["dead"]))
        can, act, out_ = (sum(f(x, y) for r in S for x, y in r["br"].values()) for f in (lambda x, y: len(y), lambda x, y: len(set(x) & set(y)), lambda x, y: len(set(x) - set(y))))
        print("   분기 결과: 가능하다고 함", can, "그중 실제로 나옴", act, "| 가능하지 않다고 했는데 나옴", out_)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("run", "first", "total"))
    ap.add_argument("--exec")
    ap.add_argument("--records", nargs="+")
    ap.add_argument("--width", type=int, choices=(0, 1, 2))
    ap.add_argument("--out")
    ap.add_argument("--part", type=int, nargs=2)
    a = ap.parse_args()
    {"run": width, "first": first, "total": total}[a.mode](a)
