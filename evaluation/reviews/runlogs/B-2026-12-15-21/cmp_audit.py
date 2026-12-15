"""B-2026-12-15-21 정적 슬롯 점검: v6 sweep 결과와 재sweep 결과 비교(엔진 없음, json 만 읽음).

usage (저장소 뿌리에서):
  .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-21/cmp_audit.py \
      --old evaluation/baselines/sealed/slot_audit_v6_sweep.json --new evaluation/baselines/sealed/<재sweep>.json \
      --dropped19 evaluation/reviews/runlogs/B-2026-12-14-51/slot_audit_dropped_19.json \
      --out-sealed evaluation/baselines/sealed/<비교>.json --out-counts evaluation/reviews/runlogs/<B번호>/<비교_counts>.json

- 함수 짝은 definition_id 로 맞춘다. 두 쪽 정의 id 집합이 다르면 멈춘다(같은 2,503 이어야 한다).
- 함수마다 status·slots(칸 수)·kinds(kind 별 기록 수)·dropped/covered_refs/spurious/runtime_unsupported 기록 집합을 비교한다.
  기록 열쇠 = (kind, fn, text) — detail 은 판끼리 필드가 늘 수 있어 열쇠에서 뺀다(바뀐 detail 은 따로 센다).
- --out-sealed: 바뀐 함수별 세부(정의 id 포함, sealed/ 에 둔다).
- --out-counts: 정의 id 없는 수만(구현 세션에 넘길 수 있는 사본).
"""
import argparse, collections, hashlib, json, pathlib, sys

LISTS = ("dropped", "covered_refs", "spurious", "runtime_unsupported")


def load(p):
    b = pathlib.Path(p).read_bytes()
    return json.loads(b), hashlib.sha256(b).hexdigest()


def rkey(r):
    return (r.get("kind"), r.get("fn"), r.get("text"))


def rset(rows):
    c = collections.Counter(rkey(r) for r in rows or [])
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--dropped19", required=True)
    ap.add_argument("--out-sealed", required=True)
    ap.add_argument("--out-counts", required=True)
    a = ap.parse_args()
    for p in (a.out_sealed, a.out_counts):
        if pathlib.Path(p).exists():
            sys.exit(f"{p} 가 이미 있다")
    old, osha = load(a.old)
    new, nsha = load(a.new)
    d19, dsha = load(a.dropped19)
    O = {f["definition_id"]: f for f in old["functions"]}
    N = {f["definition_id"]: f for f in new["functions"]}
    if len(O) != len(old["functions"]) or len(N) != len(new["functions"]):
        sys.exit("정의 id 중복")
    if set(O) != set(N):
        sys.exit(f"정의 id 집합이 다르다: old 만 {len(set(O) - set(N))}, new 만 {len(set(N) - set(O))}")
    d19ids = [x["definition_id"] for x in (d19 if isinstance(d19, list) else d19.get("functions", []))]
    d19comp = {x["definition_id"]: x.get("sweep_v2_completeness") or x.get("completeness")
               for x in (d19 if isinstance(d19, list) else d19.get("functions", []))}

    changed, cnt = [], collections.Counter()
    kind_delta = collections.Counter()
    for did in sorted(O):
        o, n = O[did], N[did]
        diff = {}
        if o.get("status") != n.get("status"):
            diff["status"] = [o.get("status"), n.get("status")]
            cnt["status_changed"] += 1
        if o.get("slots") != n.get("slots"):
            diff["slots"] = [o.get("slots"), n.get("slots")]
            cnt["slots_changed"] += 1
            cnt["slots_up" if (n.get("slots") or 0) > (o.get("slots") or 0) else "slots_down"] += 1
        ok_, nk = o.get("kinds") or {}, n.get("kinds") or {}
        kd = {k: [ok_.get(k, 0), nk.get(k, 0)] for k in sorted(set(ok_) | set(nk)) if ok_.get(k, 0) != nk.get(k, 0)}
        if kd:
            diff["kinds"] = kd
            cnt["kinds_changed"] += 1
            for k, (x, y) in kd.items():
                kind_delta[k] += y - x
        for L in LISTS:
            so, sn = rset(o.get(L)), rset(n.get(L))
            gone, came = so - sn, sn - so
            if gone or came:
                diff[L] = {"gone": [list(k) + [v] for k, v in sorted(gone.items(), key=str)],
                           "came": [list(k) + [v] for k, v in sorted(came.items(), key=str)]}
                cnt[f"{L}_changed"] += 1
            elif [r.get("detail") for r in o.get(L) or []] != [r.get("detail") for r in n.get(L) or []]:
                cnt[f"{L}_detail_only_changed"] += 1
        od, nd = bool(o.get("dropped")), bool(n.get("dropped"))
        if od and not nd:
            cnt["dropped_cleared"] += 1
        if nd and not od:
            cnt["dropped_new"] += 1
        if diff:
            changed.append({"definition_id": did, "target": o.get("target"), "contract": o.get("contract"),
                            "name": o.get("name"), "in_dropped19": did in d19ids, "diff": diff})
    cnt["functions"] = len(O)
    cnt["functions_changed"] = len(changed)
    cnt["changed_outside_dropped19"] = sum(1 for c in changed if not c["in_dropped19"])

    d19 = []
    for did in d19ids:
        o, n = O.get(did), N.get(did)
        d19.append({"definition_id": did, "sweep_v2_completeness": d19comp.get(did),
                    "dropped_old": len(o.get("dropped") or []) if o else None,
                    "dropped_new": len(n.get("dropped") or []) if n else None,
                    "slots_old": o.get("slots") if o else None, "slots_new": n.get("slots") if n else None})
    d19_counts = {"functions": len(d19), "cleared": sum(1 for x in d19 if x["dropped_new"] == 0),
                  "reduced": sum(1 for x in d19 if x["dropped_new"] and x["dropped_new"] < x["dropped_old"]),
                  "same_or_more": sum(1 for x in d19 if x["dropped_new"] and x["dropped_new"] >= x["dropped_old"]),
                  "dropped_records_old": sum(x["dropped_old"] or 0 for x in d19),
                  "dropped_records_new": sum(x["dropped_new"] or 0 for x in d19),
                  "by_completeness": dict(collections.Counter(
                      f'{x["sweep_v2_completeness"]}:{"cleared" if x["dropped_new"] == 0 else "left"}' for x in d19))}

    so, sn = old["summary"], new["summary"]
    summ = {k: [so.get(k), sn.get(k)] for k in ("audit_version", "functions", "status", "functions_with_dropped", "dropped_records")}
    summ["records"] = {k: [so["records"].get(k, 0), sn["records"].get(k, 0)]
                       for k in sorted(set(so["records"]) | set(sn["records"]))}
    inputs = {"old": [a.old, osha], "new": [a.new, nsha], "dropped19": [a.dropped19, dsha]}
    counts = {"inputs": inputs, "summary_old_new": summ, "per_function": dict(sorted(cnt.items())),
              "kind_record_delta": dict(sorted(kind_delta.items())), "dropped19": d19_counts}
    pathlib.Path(a.out_sealed).write_text(json.dumps({**counts, "dropped19_rows": d19, "changed": changed},
                                                     ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    pathlib.Path(a.out_counts).write_text(json.dumps(counts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(counts, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
