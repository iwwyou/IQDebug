"""네 묶음의 시간 결과를 결과 폴더 하나로 합친다(사용자 결정 2026-12-22 "그렇게 하자", 검증 세션 전달 — 네 묶음을 밤마다 하나씩 재고 합친다). 표는 이 폴더로 make_xlsx.py 가 만든다.
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/timing/merge_groups.py --out DIR --ids FILE --lists DIR --group 1 DIR[,DIR…] --group 2 DIR[,DIR…] --group 3 … --group 4 …
                    .venv/Scripts/python.exe evaluation/baselines/timing/merge_groups.py simtest SRC_DIR WORK_DIR
  --ids   합친 함수가 이것과 같아야 한다(본 실험 = sealed/records/timing/ids850.txt).   --lists  미리 나눈 묶음 목록의 폴더(본 실험 = sealed/records/timing/groups, gN.txt).   --group N DIR,…  묶음 N 을 잰 폴더들, 잰 차례대로(다시 잰 묶음은 뒤에).
단계(하나라도 어긋나면 아무것도 쓰지 않고 멈춘다, 끝 코드 1):
  1. 묶음마다 마지막 폴더를 쓴다. 그 폴더가 group_check.py 를 통과해야 한다(끝 코드 0). 앞의 폴더들은 모두 통과하지 못했어야 한다(다시 재는 것은 앞이 실패했을 때만,
     통과한 판 가운데서 고르는 것을 막는다, 검증 B-2026-12-15-292). 앞의 폴더들의 판정도 함께 적는다.
  2. 묶음 안: 함수 × 도구 × 바퀴가 정확히 한 줄씩(빠짐·겹침 0), 함수의 모음이 그 묶음 폴더의 ids 해시(meta.ids_sha256)와 같고, 그 해시가 미리 나눈 목록 gN.txt 의 해시와 같다(검증 B-292).
  3. 묶음 사이: meta 의 지점 파일 해시, 바퀴 수, git 모드, 코드 파일의 해시, 도구의 판, 기준 함수, 섞는 시드가 같다(묶음마다 다른 것은 ids_sha256 뿐).
  4. 묶음의 함수 모음끼리 겹침 0, 합집합 = --ids.
  5. 쓰기: DIR/rows.jsonl(묶음 차례로 잇고 줄마다 group 을 더함), probes.jsonl·checks.jsonl(같은 방식), meta.json(같은 meta + 합집합 ids 해시 + 묶음마다 폴더 이름·ids 해시·줄 수·group_check 결과).
     DIR 가 이미 있으면 멈춘다. 봉인: 함수 이름이 든 것은 모두 DIR(sealed 아래)에만 쓰고, 화면에는 수와 해시만 낸다.
"""
import contextlib, hashlib, io, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import group_check as GC      # noqa: E402

TOOLS, LAPS = GC.TOOLS, (1, 2, 3)
SAME = ("points_sha256", "laps", "probe", "seed", "tools", "git", "git_ceiling", "files")      # 묶음 사이에 같아야 하는 meta
DIFF = ("ids_sha256",)                                                                          # 묶음마다 다른 것
h = lambda b: hashlib.sha256(b).hexdigest()


def ids_hash(ids):
    """run_time.py 가 meta.ids_sha256 에 적는 것과 같은 꼴(정렬해 줄바꿈으로 이음, 끝 줄바꿈 없음)."""
    return h("\n".join(sorted(ids)).encode())


def judge(d):
    """group_check 의 판정 → (끝 코드, 요약). 화면에 내지 않고 받아 둔다."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = GC.main(d)
    txt = buf.getvalue()
    j = json.loads(txt[:txt.rindex("}") + 1])
    return code, {"code": code, "ratio": {k: v["median"] for k, v in j["ratio"].items()}, "rows": j["rows"], "laps": j["laps"]}


def load(d):
    d = pathlib.Path(d)
    rd = lambda n: [json.loads(l) for l in open(d / n, encoding="utf-8")] if (d / n).exists() else []
    return rd("rows.jsonl"), rd("probes.jsonl"), rd("checks.jsonl"), json.loads((d / "meta.json").read_text(encoding="utf-8"))


def merge(groups, want_ids, out, lists):
    """groups = {N: [폴더, …]} → 문제 목록(비면 씀). 화면에는 수와 해시만."""
    bad, use, info = [], {}, []
    for g in sorted(groups):
        ds = [pathlib.Path(x) for x in groups[g]]
        js = [judge(d) for d in ds]
        for d, (c, _) in zip(ds, js):
            print(f"묶음 {g} 폴더 {d.name}: group_check 끝 코드 {c}")
        if js[-1][0] != 0:
            bad.append(f"묶음 {g}: 마지막 폴더가 기준을 통과하지 못함(끝 코드 {js[-1][0]})")
            continue
        early = [d.name for d, (c, _) in zip(ds[:-1], js[:-1]) if c == 0]
        if early:
            bad.append(f"묶음 {g}: 앞 폴더 가운데 기준을 통과한 것이 있음 {len(early)} — 다시 잰 까닭이 없다")
        rows, probes, checks, meta = load(ds[-1])
        seen, dup = set(), 0
        for r in rows:
            k = (r["case_id"], r["tool"], r["lap"])
            dup += k in seen
            seen.add(k)
        ids = {r["case_id"] for r in rows}
        miss = sum((c, t, l) not in seen for c in ids for t in TOOLS for l in LAPS)
        extra = sum(r["tool"] not in TOOLS or r["lap"] not in LAPS for r in rows)
        if dup or miss or extra:
            bad.append(f"묶음 {g}: 겹친 줄 {dup}, 빠진 칸 {miss}, 도구·바퀴 밖의 줄 {extra}")
        if meta.get("ids_sha256") != ids_hash(ids):
            bad.append(f"묶음 {g}: 줄의 함수 모음이 meta.ids_sha256 과 다름")
        lf = pathlib.Path(lists) / f"g{g}.txt"
        if not lf.exists() or meta.get("ids_sha256") != ids_hash({l.strip() for l in open(lf, encoding="utf-8") if l.strip()}):
            bad.append(f"묶음 {g}: meta.ids_sha256 이 미리 나눈 목록 g{g}.txt 와 다름")
        use[g] = (ds[-1], rows, probes, checks, meta, ids)
        info.append({"group": g, "dir": ds[-1].name, "earlier": [[d.name, c] for d, (c, _) in zip(ds[:-1], js[:-1])], "ids_sha256": meta.get("ids_sha256"), "functions": len(ids), "rows": len(rows), "group_check": js[-1][1]})
        print(f"묶음 {g}: 함수 {len(ids)}, 줄 {len(rows)}, ids {str(meta.get('ids_sha256'))[:16]}, 겹친 줄 {dup}, 빠진 칸 {miss}")
    if len(use) == len(groups) and use:
        base = use[min(use)][4]
        for g, u in use.items():
            diff = sorted(k for k in set(base) | set(u[4]) if k not in DIFF and base.get(k) != u[4].get(k))
            if diff:
                bad.append(f"묶음 {g}: meta 가 묶음 {min(use)} 과 다른 열쇠 {diff}")
        allids = [i for u in use.values() for i in u[5]]
        over = len(allids) - len(set(allids))
        print(f"합집합 {len(set(allids))}, 묶음 사이 겹침 {over}, 기대 {len(want_ids)}, 합집합 = 기대 {set(allids) == want_ids}, 합집합 ids {ids_hash(set(allids))[:16]}")
        if over:
            bad.append(f"묶음 사이에 겹친 함수 {over}")
        if set(allids) != want_ids:
            bad.append(f"합집합이 --ids 와 다름(빠짐 {len(want_ids - set(allids))}, 더함 {len(set(allids) - want_ids)})")
    if bad:
        print("멈춤 — 쓰지 않음:")
        for b in bad:
            print("  " + b)
        return bad
    out = pathlib.Path(out)
    out.mkdir(parents=True)
    w = lambda n, xs: (out / n).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in xs), encoding="utf-8", newline="\n")
    w("rows.jsonl", [dict(r, group=g) for g in sorted(use) for r in use[g][1]])
    w("probes.jsonl", [dict(p, group=g) for g in sorted(use) for p in use[g][2]])
    w("checks.jsonl", [dict(c, group=g) for g in sorted(use) for c in use[g][3]])
    meta = {k: v for k, v in use[min(use)][4].items() if k not in DIFF}
    meta.update({"ids_sha256": ids_hash(want_ids), "merged_from": info, "merge_tool_sha256": h(pathlib.Path(__file__).read_bytes())[:16]})
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"씀: {out.name} — rows.jsonl {h((out / 'rows.jsonl').read_bytes())[:16]}, 줄 {sum(len(u[1]) for u in use.values())}")
    return []


def simtest(src, work):
    """short_v2(한 바퀴) 의 줄로 묶음 넷을 지어 합치기를 시험한다. 바퀴 2·3 은 1 바퀴의 t_s 에 정해진 비를 곱해 만든다. 모든 파일은 WORK(sealed 아래)에만 쓴다."""
    src, work = pathlib.Path(src), pathlib.Path(work)
    if work.exists():
        sys.exit("WORK 가 이미 있다")
    rows, probes, checks, meta = load(src)
    ids = sorted({r["case_id"] for r in rows})
    parts = [ids[i::4] for i in range(4)]

    def make(name, part, ratio=1.0, meta_change=None, drop=0):
        d = work / name
        d.mkdir(parents=True)
        rs = []
        for r in rows:
            if r["case_id"] in part and r["lap"] == 1:
                for l in LAPS:
                    rs.append(dict(r, lap=l, t_s=r["t_s"] * (ratio if l > 1 else 1) if r.get("t_s") is not None else None))
        rs = rs[:len(rs) - drop]
        (d / "rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rs), encoding="utf-8", newline="\n")
        (d / "probes.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in probes), encoding="utf-8", newline="\n")
        m = dict(meta, laps=3, ids_sha256=ids_hash(set(part)), **(meta_change or {}))
        (d / "meta.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        return str(d)
    good = [make(f"g{i + 1}", p) for i, p in enumerate(parts)]
    lists = work / "lists"
    lists.mkdir()
    for i, p in enumerate(parts):
        (lists / f"g{i + 1}.txt").write_text("".join(x + "\n" for x in p), encoding="utf-8", newline="\n")
    want = set(ids)
    cases = [("다 좋음", {1: [good[0]], 2: [good[1]], 3: [good[2]], 4: [good[3]]}, want, True),
             ("다시 잰 묶음: 앞은 기준 밖, 뒤는 통과", {1: [make("g1_bad", parts[0], 1.1), good[0]], 2: [good[1]], 3: [good[2]], 4: [good[3]]}, want, True),
             ("앞 판도 통과(통과한 판 가운데 고름)", {1: [make("g1_again", parts[0]), good[0]], 2: [good[1]], 3: [good[2]], 4: [good[3]]}, want, False),
             ("미리 나눈 목록과 다른 함수로 잼", {1: [make("g1_swap", parts[0][:-1] + parts[1][:1])], 2: [make("g2_swap", parts[1][1:] + parts[0][-1:])], 3: [good[2]], 4: [good[3]]}, want, False),
             ("마지막 판이 기준 밖", {1: [good[0], make("g1_bad2", parts[0], 1.1)], 2: [good[1]], 3: [good[2]], 4: [good[3]]}, want, False),
             ("meta 의 git 모드가 다름", {1: [good[0]], 2: [make("g2_own", parts[1], meta_change={"git": "own"})], 3: [good[2]], 4: [good[3]]}, want, False),
             ("줄 하나가 빠짐", {1: [good[0]], 2: [make("g2_drop", parts[1], drop=1)], 3: [good[2]], 4: [good[3]]}, want, False),
             ("묶음 사이 겹침", {1: [good[0]], 2: [make("g2_over", parts[1] + parts[0][:1])], 3: [good[2]], 4: [good[3]]}, want, False),
             ("합집합이 모자람", {1: [good[0]], 2: [good[1]], 3: [good[2]]}, want, False)]
    res = []
    for i, (name, gs, w, ok) in enumerate(cases):
        print(f"── 시험 {i + 1}: {name}")
        o = work / f"out{i + 1}"
        got = not merge(gs, w, o, lists)
        if got:
            m = [json.loads(l) for l in open(o / "rows.jsonl", encoding="utf-8")]
            got = len(m) == len(rows) * 3 and {r["case_id"] for r in m} == want
        res.append(got == ok)
        print(f"   기대 {'씀' if ok else '멈춤'}, 결과 {'씀' if got else '멈춤'} → {'맞음' if got == ok else '틀림'}")
    print(f"시험 {sum(res)}/{len(res)} 맞음")
    return 0 if all(res) else 1


def main(a):
    if a[:1] == ["simtest"] and len(a) == 3:
        return simtest(a[1], a[2])
    o, groups, i = {}, {}, 0
    while i < len(a):
        if a[i] == "--group":
            groups[int(a[i + 1])] = a[i + 2].split(",")
            i += 3
        else:
            o[a[i]] = a[i + 1]
            i += 2
    if set(o) != {"--out", "--ids", "--lists"} or not groups:
        sys.exit(__doc__)
    if pathlib.Path(o["--out"]).exists():
        sys.exit("--out 이 이미 있다(덮어쓰지 않는다)")
    want = {l.strip() for l in open(o["--ids"], encoding="utf-8") if l.strip()}
    return 1 if merge(groups, want, o["--out"], o["--lists"]) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
