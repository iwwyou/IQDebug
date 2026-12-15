"""(LOG_impl I-153) scan_elserev.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 elserev_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_elserev.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_elserev.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("er_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter(); links = collections.Counter(); whys = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    if r.get("check60"):
        c["fn_check60"] += 1; c["pos_check60"] += r["check60"]
    er = r.get("elserev") or []
    if not er:
        continue
    c["fn_elserev"] += 1
    c["pos_elserev"] += len(er)
    c["fn_elserev_resolved_any"] += any(x["resolved"] for x in er)
    c["pos_elserev_resolved"] += sum(x["resolved"] for x in er)
    c["fn_elserev_static_unsupported"] += bool(r["yul_ast"] or r["eth"])
    c["fn_elserev_resolved_and_not_static_unsupported"] += any(x["resolved"] for x in er) and not (r["yul_ast"] or r["eth"])
    for x in er:
        links[x["links"]] += 1
        for y in x["whys"]:
            whys[y] += 1
out = {"note": "tv5 진단 (다) 꼴(참 갈래 비탈출 if/else-if 사슬, 끝 else 늘 revert) 정적 규모 — 선정 2,653 함수, 엔진 없음, AST 걸음 근사. "
               "resolved = 사슬 모든 조건이 진입 이름 전부를 변수로 본 번역에서 opaque 없이 풀리고 고정값 아닌 진입 이름을 씀(위쪽 근사). "
               "static_unsupported = AST 쪽 정적 Yul 미지원 또는 ETH 전송(근사). 자리 = 소스 위치(src) 단위.",
       "counts": dict(sorted(c.items())), "chain_links": dict(sorted(links.items())), "unresolved_whys": dict(whys.most_common())}
(D / "elserev_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "elserev_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
