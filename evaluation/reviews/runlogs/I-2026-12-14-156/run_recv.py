"""(LOG_impl I-156) scan_recv.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 recv_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_recv.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_recv.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("rv_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    ss = r["sites"]
    cr = [s for s in ss if s["kind"] == "callrecv"]
    vr = [s for s in cr if s["mut"] in ("view", "pure")]
    if cr:
        c["a_fn_callrecv"] += 1
        c["a_fn_callrecv_view"] += bool(vr)
        c["a_fn_callrecv_view_used"] += any(s["used"] for s in vr)
        c["a_fn_callrecv_view_used_in_loop"] += any(s["used"] and s["loop"] for s in vr)
        keys = collections.defaultdict(set)
        for s in vr:
            if s["used"]:
                keys[(s["iface"], s["member"])].add(s["text"].replace(" ", ""))
        c["a_fn_callrecv_merge_distinct_texts"] += any(len(v) > 1 for v in keys.values())
    for k in ("selfiface", "selfcontract"):
        sk = [s for s in ss if s["kind"] == k]
        if sk:
            c["b_fn_" + k] += 1
            c["b_fn_" + k + "_nonview"] += any(s["mut"] not in ("view", "pure") for s in sk)
            c["b_fn_" + k + "_view_used"] += any(s["mut"] in ("view", "pure") and s["used"] for s in sk)
            c["b_fn_" + k + "_outside_this_ctx"] += any(not s["this_ctx"] for s in sk)
out = {"note": "tv6 진단 두 꼴의 정적 규모 — 선정 2,653 함수, 엔진 없음, AST 걸음 근사(대상·modifier·callee 폐포). "
               "(가) callrecv = 수신자 식에 형변환 아닌 호출이 있는 interface 호출(엔진 IReturn 키 IFace().f()), view_used = view·pure 이고 결과를 씀(IReturn 칸 후보), "
               "in_loop = 걸음이 반복 안(위쪽 근사), merge_distinct_texts = 한 함수에서 원문이 다른 둘 이상의 지점이 같은 IFace().f() 키로 묶임. "
               "(나) selfiface = 형변환을 벗긴 수신자가 this 인 interface 호출, selfcontract = 같은 꼴의 contract 타입 호출(비교용).",
       "counts": dict(sorted(c.items()))}
(D / "recv_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "recv_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
