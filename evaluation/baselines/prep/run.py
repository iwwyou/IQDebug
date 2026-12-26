# -*- coding: utf-8 -*-
"""준비 파일을 만들고(gen.py, castgen.py) 컴파일하고 실행해서(project.py), 기준 실행과 같은 것만 "되는 길"로 남기고 가장 짧은 것을 고른다(정의 baselines/PREPARATION_DEFINITION.md 1 절).
usage(저장소 뿌리, IQDEBUG_SOLC_DIR=evaluation/solc): run.py [--w2 [--w2cmd]] [--w3b] [--all] [--again] [--keep] [--work DIR] [--out DIR] <타깃 id> …  |  … --list 파일
  --w2 / --w3b  cast call 디버거와 Hardhat 의 준비도 만들고 실행한다.   --w2cmd  고른 명령 목록을 명령 그대로도 돌려 본다.   --all  짧은 길에서 멈추지 않고 모든 길을 해 보고, 멈춘 결과와 같은지 본다(점검용)   --keep  작업 폴더를 지우지 않는다
  작업 폴더 DIR/<타깃>/ (기본 harness/work/_prep). 결과 DIR/<타깃>.jsonl(기본 prep/out, 첫 줄은 머리, 함수마다 한 줄, 시간은 적지 않음), 시간 DIR/<타깃>.time.json, 고른 파일 DIR/files/<타깃>/
  이미 끝난 타깃은 결과에 적힌 코드의 해시와 고른 도구가 지금과 같으면 건너뛴다(--again 이면 다시). 물리나 커밋 여유가 2 GB 밑이거나 DIR/STOP 이 있으면 타깃 사이에서 멈춘다(종료 코드 2).
두 판: "읽음" = 기준 실행이 읽은 slot 의 값을 모두 넣은 것, "뺌" = 거기서 정한 차례(손으로 계산하는 값 먼저, 그 안에서는 케이스의 차례, 그다음 환경·외부 응답·보낸 사람)로 하나씩 빼 보아 끝의 결과가 같으면 뺀 것.
고르는 차례: 손으로 자리를 계산한 값이 적은 것 → 문장(W2 는 문장 + 명령)이 적은 것 → 길의 차례. 모두 실행하기 전에 글에서 정해지므로 짧은 것부터 해 보고 처음 되는 것에서 멈춘다."""
import collections, copy, ctypes, glob, json, pathlib, shutil, sys, threading, time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen as G, shape as SH, vary as VV      # noqa: E402
from project import B, V, Proj, count, make, masks, quick, sha      # noqa: E402
import harness_sel as HS      # noqa: E402  (B-436 — values.py 가 sys.path 에 baselines 를 넣었다)
CODE = ("values.py", "gen.py", "castgen.py", "vary.py", "shape.py", "project.py", "run.py", "cast_run.py", "log_run.py",
        "../timing/time_points.py", f"../{HS.NAME}/case_v2.py", f"../{HS.NAME}/exec_record.py", "../../Dataset/storage_paths.py")      # 결과에 닿는 코드 모두(B-2026-12-15-292: W3b 의 지점은 time_points 가 정한다)


# ── 자료 ──
def load(tids):
    """타깃마다 [(케이스, 기준 실행의 행)]."""
    out, by = collections.defaultdict(list), {}
    for f in sorted(glob.glob(str(B / "full/cases/c[0-9][0-9]/*/*.json"))):
        if pathlib.Path(f).parent.name in tids:
            c = json.loads(open(f, encoding="utf-8").read())
            by[c["case_id"]] = (pathlib.Path(f).parent.name, c)
    for f in sorted(glob.glob(str(HS.HARNESS / "results/exec/full_v1_c[0-9][0-9].jsonl"))):
        for l in open(f, encoding="utf-8"):
            if any(t in l[:200] for t in tids):
                r = json.loads(l)
                if r["case_id"] in by:
                    t, c = by[r["case_id"]]
                    out[t].append((c, r))
    for v in out.values():
        v.sort(key=lambda x: x[0]["case_id"])
    return out


def reference(T, r):
    """기준 실행의 행 → 생성기가 쓰는 것. 대역 계약이 실제로 불린 selector 는 대역이 읽은 자리(keccak(selector))로 안다."""
    plan = json.loads((HS.HARNESS / "results/exec" / r["inject_plan"]["file"]).read_text(encoding="utf-8"))
    m, read = r["materialize"], collections.defaultdict(dict)
    for s in r["sloads"]:
        if s["address"] is None:                        # 만들어지는 중인 계약의 읽기
            continue
        read[s["address"].lower()][int(s["slot"], 16)] = int(s["value"] or "0x0", 16)
    if not hasattr(T, "kec"):
        T.kec = {sel: int.from_bytes(G.SP.keccak256(bytes.fromhex(sel[2:]).ljust(32, b"\0")), "big") for sel in [*T.sel, *T.low]}
    mocks = {a.lower(): {sel: [read[a.lower()].get(k + 1 + i, 1) for i in range(read[a.lower()][k])] for sel, k in T.kec.items() if k in read[a.lower()]} for a in list(m.get("cg2_mocks") or {}) + (m.get("env_mocks_default") or [])}
    for a, keys in (m.get("cg2_mocks") or {}).items():          # (B-2026-12-15-302) 인자까지 정한 행: 열쇠 = keccak(calldata), 기록의 글 "cd:0x…"
        rd = read[a.lower()]
        for kt in keys:
            k = int.from_bytes(G.SP.keccak256(bytes.fromhex(kt[5:])), "big") if kt.startswith("cd:") else None
            if k is not None and rd.get(k):                     # 읽혔으면 그 calldata 로 불린 것이다
                mocks[a.lower()][kt] = [rd.get(k + 1 + i, 1) for i in range(rd[k])]
    t = plan["target"].lower()
    pre = next((v for k, v in plan["prestate"].items() if k.lower() == t), {})
    writes = [(int(s, 16), int(v, 16)) for a, s, v in r["sstore_seq"] if v is not None and a not in mocks]
    return {"writes": writes, "opcodes": r["opcodes"], "exec_env": plan["exec_env"], "mocks": mocks, "sized": set(mocks), "target": t, "read": set(read[t]), "pre": {int(k, 16): int(v, 16) for k, v in (pre.get("storage") or {}).items()}}


def unread(fn):
    """기준 실행이 읽지 않은 slot 의 값(넣지 않는다). 자리를 모르는 값은 남긴다."""
    return set() if fn.lib else {("v", r["path"]) for r in fn.rows() if r["st"] and int(r["st"]["slot"], 16) not in fn.ref["read"]}


# ── 고르기 ──
STEP = (1, 4)


def score(x, order):
    return (x["info"].get("자리를 계산한 값", 0), quick(x["test"], x["host"]), order)


def candidates(fn, solc, tried, ways=(*G.WAYS, *G.LATE)):
    """만들 수 있는 길을 짧은 것부터 → [(차례를 정하는 값, 길)]. 만들 수 없는 까닭은 tried 에."""
    out = []
    for i, w in enumerate(ways):
        try:
            out.append((score(make(fn, w, solc, "x"), i), w))
        except (G.Cannot, V.Stage) as e:
            tried[w] = str(e)
    return sorted(out)


def best(P, fns, drops, every=False):
    """함수마다 짧은 길부터 해 보고 처음 되는 것 → {열쇠: {way, x, seen, tried, ok}}. fns = {열쇠: (fn, ref, r)}, drops = {열쇠: 뺀 것}."""
    st = {}
    for k in drops:
        fn = fns[k][0]
        fn.drop = set(drops[k])
        st[k] = {"tried": {}, "ok": []}
        st[k]["left"] = candidates(fn, P.solc, st[k]["tried"])
    n = 0
    while todo := {(k, j): (*fns[k], w, masks(fns[k][0], drops[k])) for k, s in st.items() if every or not s["ok"] for j, (_, w) in enumerate(s["left"][:STEP[min(n, 1)]])}:      # 첫 판에서 안 되면 다음부터는 넷씩 한꺼번에(짧은 것이 이긴다)
        n += 1
        got = P.try_many(todo)
        for k, j in todo:
            why, seen, x = got[k, j]
            sc, w = st[k]["left"][0]
            st[k]["left"] = st[k]["left"][1:]
            if why:
                st[k]["tried"][w] = why
            else:
                st[k]["ok"].append((sc, w, x, seen))
    for s in st.values():
        s.update(zip(("score", "way", "x", "seen"), min(s["ok"], key=lambda y: y[0]) if s["ok"] else (None,) * 4))
        s["tried"].update({w: "더 길어서 해 보지 않음" for _, w in s["left"]})
    return st


def w1(P, fns, every=False):
    """두 판 → ({열쇠: 읽음}, {열쇠: 뺌}, {열쇠: 읽지 않은 값}). 빼면 더 짧은 길이 열릴 수 있으므로 고른 길이 바뀌지 않을 때까지 되풀이한다(많아야 네 번)."""
    base = {k: unread(f[0]) for k, f in fns.items()}
    read = best(P, fns, base, every)
    cur, low, note = {k: s["way"] for k, s in read.items() if s["way"]}, {k: dict(s, drop=base[k]) for k, s in read.items()}, {}
    for _ in range(4):
        if not cur:
            break
        for k in cur:
            fns[k][0].drop = set(low[k]["drop"])
        got = P.drop_many({k: (*fns[k], w) for k, w in cur.items()})
        note.update({k: v for k, v in got.items() if isinstance(v, str)})
        more = {k: low[k]["drop"] | v for k, v in got.items() if not isinstance(v, str) and v}
        if not more:
            break
        cur = {}
        for k, s in best(P, fns, more, every).items():
            if s["way"] and s["score"] <= low[k]["score"]:
                if s["way"] != low[k]["way"]:
                    cur[k] = s["way"]
                low[k] = dict(s, drop=more[k])
            else:
                note[k] = "뺀 판의 파일이 확인을 통과하지 못해 앞의 판을 그대로 씀"
    for k, v in note.items():
        low[k]["note"] = v
    return read, low, base


def all_ways(P, fns, base):
    """점검: 읽음 판으로 모든 길을 해 보고, 되는 길마다 따로 빼 본 다음, 그 뺀 것마다 다시 모든 길을 해 본다 → {열쇠: (읽음의 값, 뺌의 값, 뺌의 길, 된 길의 수)}."""
    def every(drops):                                   # {(k, 판): 뺀 것} → {(k, 판): [(값, 길)] 된 것만}
        todo, sc = {}, {}
        for (k, m), d in drops.items():
            f = copy.copy(fns[k][0])                    # 한 번에 여러 판을 놓으므로 뺀 것을 따로 지닌다
            f.drop = set(d)
            for j, (s, w) in enumerate(candidates(f, P.solc, {})):
                todo[k, j, m], sc[k, j, m] = (f, *fns[k][1:], w, masks(f, d)), (s, w)
        out = {q: [] for q in drops}
        for q, (why, _, _) in P.try_many(todo).items():
            if not why:
                out[q[0], q[2]].append(sc[q])
        return out
    r = {k: sorted(v) for (k, _), v in every({(k, 0): base[k] for k in fns}).items()}
    out = {k: [v[0][0] if v else None, v[0][0] if v else None, v[0][1] if v else None, len(v)] for k, v in r.items()}
    todo = {}
    for k, v in r.items():
        for j, (_, w) in enumerate(v):
            f = copy.copy(fns[k][0])
            f.drop = set(base[k])
            todo[k, j, j] = (f, *fns[k][1:], w)
    sets = {}
    for (k, j, _), d in P.drop_many(todo).items():
        if not isinstance(d, str) and frozenset(d) not in sets.setdefault(k, []):
            sets[k].append(frozenset(d))
    for (k, _), v in every({(k, m): base[k] | d for k, ds in sets.items() for m, d in enumerate(ds) if d}).items():
        if v and min(v)[0] < out[k][1]:
            out[k][1:3] = min(v)
    return out


# ── 지켜보기 ──
def free():
    """(물리 여유, 커밋 여유) GB."""
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in "abcdefg"]
    s = S(n=ctypes.sizeof(S))
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.b / 2 ** 30, s.d / 2 ** 30


class Watch(threading.Thread):
    """돌아가는 동안 가장 적었던 여유(0.5 초마다)."""
    def __init__(self):
        super().__init__(daemon=True)
        self.first = free()
        self.low, self.go = list(self.first), True
        self.start()

    def run(self):
        while self.go:
            self.low = [min(a, b) for a, b in zip(self.low, free())]
            time.sleep(0.5)


def code_hash():
    return sha(b"".join((HERE / f).read_bytes() for f in CODE))      # 없는 파일은 건너뛰지 않고 멈춘다


# ── 타깃 하나 ──
def show(s, solc, base):
    """고른 것 하나 → 행에 적을 것."""
    if not s["way"]:
        return {"길": None, "해 본 길": s["tried"]}
    n, st = count(solc, {"test/P.t.sol": s["x"]["test"], **({"src/prep/H.sol": s["x"]["host"]} if s["x"]["host"] else {})})
    if n["문장"] != s["score"][1]:
        raise SystemExit(f"문장의 수가 어긋남: 글에서 {s['score'][1]}, AST 에서 {n['문장']}")
    out = {"길": s["way"], "셈": {**n, **s["x"]["info"]}, "문장의 글": st, "넣은 법": s["x"]["how"], "확인": s["seen"], "해 본 길": s["tried"]}
    if "drop" in s:
        out["뺀 것"] = sorted("·".join(map(str, i)) for i in s["drop"] - base)
    if s.get("note"):
        out["적어 둠"] = s["note"]
    return out


def one(tid, items, opt):
    t0, watch = time.perf_counter(), Watch()
    T = G.Target(items[0][0]["target"])
    P = Proj(tid, T, opt["work"])
    rows, fns, sec = [], {}, {}
    for i, (c, r) in enumerate(items):
        rows.append({"case_id": c["case_id"]})
        if not r.get("inject_plan") or not all(x["ok"] for k, x in r["H"].items() if k in ("H1_build", "H2_materialize", "H3_execute")):
            rows[i]["세지 못함"] = "기준 실행이 없음: " + ", ".join(f"{k}:{x['reason']}" for k, x in r["H"].items() if not x["ok"])
            continue
        try:
            ref = reference(T, r)
            fn = G.Fn(T, c, ref)
            fn.rows() if not fn.lib else None
            fns[i] = (fn, ref, r)
            w = SH.writers(fn)
            rows[i].update({"갈래": "라이브러리" if fn.lib else "public·external" if fn.pub else "internal·private", "값": SH.values(fn), "묶음 인자": SH.args(fn), "우리": SH.ours(fn), "private 변수에 쓰는 것": {n: w.get(n, "아무도") for n, v in sorted(fn.vars.items()) if v["visibility"] == "private"},
                            "private 함수를 엶": int(fn.fd["visibility"] == "private")})
        except G.Cannot as e:
            rows[i]["세지 못함"] = str(e)
    P.open_private([f[0].fd for f in fns.values() if f[0].fd["visibility"] == "private"])
    read, low, base = w1(P, fns)
    sec["W1"] = time.perf_counter() - t0
    if opt["all"]:
        t1 = time.perf_counter()
        for i, (a, b, w, n) in all_ways(P, fns, base).items():
            mine = (read[i]["score"], low[i]["score"])
            rows[i]["모든 길"] = {"멈춘 결과": mine, "모두 해 본 결과": (a, b), "길": w, "된 길의 수": n, "같음": mine == (a, b)}
        sec["모든 길"] = time.perf_counter() - t1
    keep = opt["out"] / "files" / tid
    shutil.rmtree(keep, ignore_errors=True)
    keep.mkdir(parents=True)

    def save(row, tag, files):
        for n, t in files.items():
            if t:
                (keep / f"{tag}{n}").write_bytes(t.encode())
                row.setdefault("파일", {})[f"{tag}{n}"] = sha(t.encode())
    todo = {}
    for i, (fn, ref, r) in fns.items():
        row = rows[i]
        row["W1"] = {"읽음": show(read[i], P.solc, base[i]), "뺌": show(low[i], P.solc, base[i])}
        if not read[i]["way"]:
            row["세지 못함"] = "되는 길을 찾지 못함"
            continue
        for lv, s in (("읽음", read[i]), ("뺌", low[i])):
            save(row, f"F{i}_{lv}", {".t.sol": s["x"]["test"], ".H.sol": s["x"]["host"]})
        fn.drop = set(base[i])
        vr, xv = VV.study(fn, lambda g, w=read[i]["way"], i=i: make(g, w, P.solc, f"F{i}"))
        row["W1"]["입력 바꾸기"] = {"행": vr, "늘어난 선언": (xv or {"info": {}})["info"].get("변수로 뺀 선언", 0)}
        if xv:
            fn.mark = VV.marks(fn, [c for (c, _), q in zip(fn.inputs(), vr) if q.get("리터럴", 0) >= 2])
            todo[i] = (fn, ref, r, read[i]["way"], {})
    t1 = time.perf_counter()
    if todo:                                            # 변수로 뺀 꼴도 같은 결과인가
        for i, (why, seen, x) in P.try_many(todo).items():
            rows[i]["W1"]["입력 바꾸기"]["변수로 뺀 꼴"] = why or "같음"
            save(rows[i], f"F{i}_변수", {".t.sol": x["test"], ".H.sol": x["host"]})
            fns[i][0].mark = {}
    P.clear()
    sec["변수로 뺀 꼴"] = time.perf_counter() - t1
    for name, mod in (("W2", "cast_run"), ("W3b", "log_run")):
        if opt[name]:
            t1 = time.perf_counter()
            __import__(mod).target(P, fns, rows, read, low, base, save, *([opt["w2cmd"]] if name == "W2" else []))
            sec[name] = time.perf_counter() - t1
    head = {"타깃": tid, "solc": P.solc, "코드": code_hash(), "하네스": HS.NAME, "도구": [n for n in ("W2", "w2cmd", "W3b", "all") if opt[n]], "forge-std": "1.16.2" if P.new else "1.13.0", "함수": len(rows)}
    tmp = opt["out"] / f"{tid}.jsonl.tmp"
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [head, *rows]), encoding="utf-8", newline="\n")
    tmp.replace(opt["out"] / f"{tid}.jsonl")
    watch.go = False
    sec["모두"] = time.perf_counter() - t0
    used = [round(a - b, 1) for a, b in zip(watch.first, watch.low)]
    (opt["out"] / f"{tid}.time.json").write_text(json.dumps({"타깃": tid, "함수": len(rows), "초": {k: round(v, 1) for k, v in sec.items()}, "도구의 초": {k: round(v, 1) for k, v in P.sec.items()}, "컴파일하고 실행한 판": P.n, "가장 적었던 여유(물리, 커밋) GB": [round(x, 1) for x in watch.low], "가장 많이 줄어든 여유(물리, 커밋) GB": used}, ensure_ascii=False), encoding="utf-8")
    tally = lambda st: dict(collections.Counter(str(s["way"]) for s in st.values()))
    print(tid, P.solc, "함수", len(rows), "된 함수", sum("세지 못함" not in x for x in rows), "| 읽음", tally(read), "| 뺌", tally(low), "| 판", P.n, {k: round(v, 1) for k, v in sec.items()}, "| 여유 %.1f %.1f" % tuple(watch.low), flush=True)
    if not opt["keep"]:
        shutil.rmtree(P.d, ignore_errors=True)


def main():
    a, opt = sys.argv[1:], {"w2cmd": False, "W2": False, "W3b": False, "all": False, "again": False, "keep": False, "work": HS.HARNESS / "work" / "_prep", "out": HERE / "out"}
    tids = []
    while a:
        x = a.pop(0)
        if x in ("--work", "--out"):
            opt[x[2:]] = pathlib.Path(a.pop(0)).absolute()
        elif x == "--list":
            tids += [l.strip() for l in open(a.pop(0), encoding="utf-8") if l.strip()]
        elif x.startswith("--"):
            x = {"--w2": "W2", "--w3b": "W3b"}.get(x, x[2:])
            assert x in opt, x
            opt[x] = True
        else:
            tids.append(x)
    mine, done = code_hash(), []
    for t in tids:
        f = opt["out"] / f"{t}.jsonl"
        if f.exists() and not opt["again"]:
            h = json.loads(open(f, encoding="utf-8").readline())
            if h.get("코드") == mine and h["도구"] == [n for n in ("W2", "w2cmd", "W3b", "all") if opt[n]]:
                done.append(t)
    tids = [t for t in tids if t not in done]
    print(f"코드 {mine}, 할 것 {len(tids)}, 이미 끝난 것 {len(done)}", flush=True)
    L = load(set(tids))
    for t in tids:
        f = free()
        if min(f) < 2 or (opt["out"] / "STOP").exists():
            print("멈춤: 물리 %.1f, 커밋 %.1f GB%s" % (*f, ", STOP 이 있음" if (opt["out"] / "STOP").exists() else ""), flush=True)
            sys.exit(2)
        one(t, L[t], opt)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
