"""(LOG_impl I-120) scan_ab.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 ab_static.json 을 쓴다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_ab.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_ab.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("ab_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
fa, fb = [], []
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    if r.get("a_any"):
        c["fn_a_any"] += 1
        c["fn_a_check"] += bool(r["a_check"])
        fa.append(r)
    if r.get("b_any"):
        c["fn_b_any"] += 1
        c["fn_b_check"] += bool(r["b_check"])
        c["fn_b_not_in_check"] += not r["b_check"]
        fb.append(r)
out = {"note": "d2-b.14 (A)·(B) 정적 꼴 수 — 2,653 함수, 엔진 없음. 근사(값 아님) — 실제 값 변화는 t1b·파일럿·tuning_v2 재생성으로 잰다.",
       "counts": dict(sorted(c.items())), "a": fa, "b": fb}
(D / "ab_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False, indent=1))
