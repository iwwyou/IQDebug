"""(LOG_impl I-158) scan_payable.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 payable_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_payable.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_payable.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("pp_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    ss = r["sites"]
    c["fn_has_payable_recv_any"] += any(s["has_payable"] for s in ss)
    po = [s for s in ss if s["payable_only"] and s["cand"]]
    if po:
        c["q1_fn_payable_only_candidate"] += 1
        c["q3_fn_payable_only_candidate_target_ctx"] += any(not s["this_ctx"] for s in po)
        groups = collections.defaultdict(set)
        for s in ss:
            if s["cand"]:
                groups[s["key"]].add((s["raw"].replace(" ", ""), s["payable_only"]))
        c["q2_fn_merge_distinct_receivers"] += any(len({x for x, _ in g}) > 1 and any(p for _, p in g) for g in groups.values())
out = {"note": "엔진 IReturn 키가 payable(x) 때문에만 IFace().f() 로 묶이는 꼴의 정적 규모 — 선정 2,653 함수, 엔진 없음, AST 걸음(d2-b.17) 근사. "
               "q1 = payable_only IReturn 후보(view·pure, 결과 씀) 자리가 있는 함수, q2 = 그중 한 함수 안에서 같은 IFace().f() 키 후보 자리의 수신자 원문이 둘 이상, "
               "q3 = 대상 문맥(this 문맥 밖)의 payable_only 후보가 있는 함수(하네스 cg2_callsite 짝짓기에 닿을 수 있는 위쪽 근사). 자기 캐스트(D2-47)는 뺐다.",
       "counts": dict(sorted(c.items()))}
(D / "payable_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "payable_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
