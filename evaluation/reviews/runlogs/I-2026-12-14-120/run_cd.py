"""(LOG_impl I-120) scan_cd.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 cd_static.json 을 쓴다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_cd.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_cd.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("cd_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter()
hits, other, oth = [], [], []
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    c["vis_" + str(r["vis"])] += 1
    if r.get("other_read"):
        c["other_read_internal"] += 1
        c["other_read_internal_also_calldata_read"] += bool(r.get("calldata_read"))
        oth.append(r)
    if r.get("calldata_read"):
        c["calldata_read"] += 1
        c["calldata_read_static_unsupported"] += bool(r["yul_ast"] or r["eth"])
        hits.append(r)
    elif r.get("any_read"):
        c["any_read_not_counted_" + str(r["vis"])] += 1
        other.append(r)
out = {"note": "d2-b.14 정적 꼴 수 — calldata_read(27-62) 빈칸 사유가 생기는 함수. 2,653 함수, 엔진 없음. static_unsupported = AST 쪽 정적 Yul 미지원 또는 ETH 전송(근사).",
       "counts": dict(sorted(c.items())), "calldata_read": hits, "any_read_excluded": other, "other_read_internal": oth}
(D / "cd_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out["counts"], ensure_ascii=False, indent=1))
