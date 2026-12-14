"""(LOG_impl I-126) scan_sem.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 sem_tags.jsonl(2,653 함수별 태그)·sem_targets.json 을 쓴다.
집계 수는 내지 않는다(봉인 — 2,503 거르기와 집계는 baseline 이 agg_sem.py 로). 여기서는 걸음 실패 수만 센다."""
import json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_sem.log", "a", encoding="utf-8")
log.write("start %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_sem.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows, targets = [], []
for fp in sorted((D / "parts").glob("sem_*.json")):
    j = json.loads(fp.read_text(encoding="utf-8"))
    rows += j["rows"]; targets += j["targets"]
with open(D / "sem_tags.jsonl", "w", encoding="utf-8", newline="\n") as f:
    for r in sorted(rows, key=lambda r: r["definition_id"]):
        f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
(D / "sem_targets.json").write_text(json.dumps(sorted(targets, key=lambda t: t["target"]), ensure_ascii=False, indent=1), encoding="utf-8")
summ = {"functions": len(rows), "walk_error": sum(1 for r in rows if "error" in r), "no_walk": sum(1 for r in rows if r.get("no_walk")),
        "targets": len(targets), "targets_no_unit": sum(1 for t in targets if t.get("error"))}
log.write("end %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), json.dumps(summ)))
print(json.dumps(summ))
