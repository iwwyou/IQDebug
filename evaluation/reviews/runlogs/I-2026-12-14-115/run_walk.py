"""(LOG_impl I-115) scan_walk_diff.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 walk_diff.json 을 쓴다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_walk.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_walk_diff.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("walk_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
fns = collections.defaultdict(list)
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    for k in ("ga_return_to_check", "na_new_render", "da_loop_start_dropped", "da_loop_bound_added", "ra_enum_eq", "ma_pinned_index_keys",
              "ba_env_new", "ba_calls_new", "ba_value_transfers", "sa_recv_new", "or_storage_only", "or_other",
              "na_key_effect", "fk_diff", "iface_args_diff", "varying_iface_diff", "key_resolved_diff", "idx_enum_diff"):
        if r.get(k):
            c["fn_" + k] += 1
            fns[k].append(r["definition_id"])
    c["checks_ga_return_to_check"] += r.get("ga_return_to_check", 0)
    c["checks_ga_b0_direct"] += r.get("ga_b0_direct", 0)
    c["fn_ga_b0_direct"] += bool(r.get("ga_b0_direct"))
    c["checks_or_storage_only"] += r.get("or_storage_only", 0)
    c["checks_or_other"] += r.get("or_other", 0)
    c["fn_ba_unimplemented_new"] += any(x.startswith("unimplemented_call:") for x in r.get("ba_env_new") or [])
    c["sites_sa_recv_new"] += r.get("sa_n", 0)
    c["sites_recv_none"] += r.get("sa_recv_none", 0)
    c["fn_recv_none"] += bool(r.get("sa_recv_none"))
out = {"note": "d2-b.11(before/ast_conds.py) 대 d2-b.12 AST 걸음 꼴 수 — 값이 아니다. 2,653 함수(전체), 엔진 없음.",
       "counts": dict(sorted(c.items())), "functions": {k: sorted(v) for k, v in fns.items()}}
(D / "walk_diff.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False, indent=1))
