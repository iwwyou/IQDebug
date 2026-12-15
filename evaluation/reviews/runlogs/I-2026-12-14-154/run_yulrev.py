"""(LOG_impl I-154) scan_yulrev.py 를 타깃 40 개 묶음 하위 프로세스로 직렬로 돌리고 합쳐 yulrev_static.json 을 쓴다. 함수 단위 수와 (함수, 자리) 쌍·서로 다른 소스 위치 수."""
import collections, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
SIZE, N_TARGETS = 40, 415
log = open(D / "run_yulrev.log", "a", encoding="utf-8")
for i in range((N_TARGETS + SIZE - 1) // SIZE):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(D / "scan_yulrev.py"), str(i), str(SIZE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    log.write("%s rc=%d %.0fs %s %s\n" % (i, p.returncode, time.time() - t0, p.stdout.strip(), p.stderr.strip()[-300:]))
    log.flush()
    if p.returncode != 0:
        sys.exit("chunk failed: %s" % i)
rows = []
for fp in sorted((D / "parts").glob("yr_*.json")):
    rows += json.loads(fp.read_text(encoding="utf-8"))["rows"]


def agg(key, sub_key):
    c = collections.Counter(); subs = collections.Counter(); whys = collections.Counter(); places = set(); places_by = collections.defaultdict(set)
    fn_by = collections.Counter(); fnres_by = collections.Counter(); fnsup_by = collections.Counter()
    for r in rows:
        hs = r.get(key) or []
        if not hs:
            continue
        unsup = bool(r["yul_ast"] or r["eth"])
        c["fn"] += 1; c["pairs"] += len(hs)
        c["fn_static_unsupported"] += unsup
        c["fn_resolved_any"] += any(h["resolved"] for h in hs)
        c["pairs_resolved"] += sum(h["resolved"] for h in hs)
        c["fn_resolved_and_not_static_unsupported"] += any(h["resolved"] for h in hs) and not unsup
        for s in sorted({h[sub_key] for h in hs}):
            fn_by[s] += 1
            fnres_by[s] += any(h["resolved"] for h in hs if h[sub_key] == s)
            fnsup_by[s] += any(h["resolved"] for h in hs if h[sub_key] == s) and not unsup
        for h in hs:
            subs[h[sub_key]] += 1
            places.add((h["file"], h["src"])); places_by[h[sub_key]].add((h["file"], h["src"]))
            for y in h["whys"]:
                whys[y] += 1
    c["distinct_places"] = len(places)
    return {"counts": dict(sorted(c.items())), "pairs_by_" + sub_key: dict(sorted(subs.items(), key=str)),
            "distinct_places_by_" + sub_key: {str(k): len(v) for k, v in sorted(places_by.items(), key=str)},
            "fn_by_" + sub_key: dict(sorted(fn_by.items(), key=str)), "fn_resolved_by_" + sub_key: dict(sorted(fnres_by.items(), key=str)),
            "fn_resolved_supported_by_" + sub_key: dict(sorted(fnsup_by.items(), key=str)), "unresolved_whys": dict(whys.most_common())}


err = sum(1 for r in rows if r.get("error") or r.get("no_walk"))
out = {"note": "선정 2,653 함수, 엔진 없음, AST 걸음 근사. pairs = (함수, 자리) 쌍, distinct_places = 서로 다른 (파일, src). "
               "A elserev = I-153 (다) 꼴 정정판(고리의 참 갈래가 늘 revert 면 제외). B yulrev_plain = 참 갈래가 늘 revert 인데 plain 으로 적힌 if — "
               "sub none(거짓 갈래 없음, if-revert 꼴)·cont(거짓 갈래가 늘 revert 아님, 검사 꼴)·both(두 갈래 모두 revert, 검사 아님). "
               "resolved = 진입 이름 전부를 변수로 본 번역에서 opaque 없음 + 고정값 아닌 진입 이름(위쪽 근사). static_unsupported = AST 쪽 정적 Yul 미지원 또는 ETH 전송.",
       "functions": len(rows), "error_or_no_walk": err,
       "A_elserev": agg("elserev", "links"), "B_yulrev_plain": agg("yulrev_plain", "sub")}
(D / "yulrev_static.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(D / "yulrev_rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1))
