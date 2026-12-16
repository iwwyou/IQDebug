"""(LOG_impl I-161) scan_addrthis.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 addrthis_static.json 을 쓴다. 함수 단위 수만 집계한다."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_addrthis.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_addrthis.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("at_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]
c = collections.Counter(); members = collections.Counter()
for r in rows:
    if r.get("error") or r.get("no_walk"):
        c["error" if r.get("error") else "no_walk"] += 1
        continue
    c["functions"] += 1
    ss = r["sites"]
    for k in ("lowlevel", "usingfor", "other", "selfiface"):
        c["fn_" + k] += any(s["kind"] == k for s in ss)
    c["fn_lowlevel_or_usingfor"] += any(s["kind"] in ("lowlevel", "usingfor") for s in ss)
    for s in ss:
        if s["kind"] != "selfiface":
            members["%s:%s" % (s["kind"], s["member"])] += 1
out = {"note": "tv8 회귀 정적 규모 — 선정 2,653 함수, 엔진 없음, AST 걸음(d2-b.18) 근사, 대상·modifier·callee 폐포. 바탕 식이 형변환을 벗기면 this 이고 "
               "바깥 형변환이 interface·contract 가 아닌(address(this)·payable(address(this))) 멤버 접근: lowlevel = 주소 내장 멤버, usingfor = using-for 라이브러리 함수, "
               "other = 그 밖. selfiface = 비교용 바깥 형변환이 interface·contract 인 자기 캐스트. members = 자리 수(함수 아님).",
       "counts": dict(sorted(c.items())), "members": dict(members.most_common())}
(D / "addrthis_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "addrthis_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
