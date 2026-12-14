"""(LOG_impl I-127) C3 회귀 (a) "기존 출력 불변" — 케이스를 gen_cases 와 같은 세션 절차로 다시 evaluate 해 결과 전체를 떠 둔다.
새 필드(CFGNode.may_fail·CfgWithStates.termination)는 빼고 비교한다. 함수마다 새 세션(gen_cases·F0 와 같음), 타깃마다 하위 프로세스 직렬.

사용:
  c3_replay.py run  <케이스 폴더> [<케이스 폴더> …] <출력 폴더>   → 출력 폴더/rows.jsonl(덧붙임) + full/<n>.json.gz  (마지막 인자가 출력 폴더)
  c3_replay.py cmp  <before 출력> <after 출력>                      → 차이 요약(case_id 별 sha256)
  c3_replay.py worker <타깃> <케이스 목록 json> <출력 폴더>          (내부용)"""
import contextlib, dataclasses, gzip, hashlib, io, json, pathlib, subprocess, sys, time
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
NEW_NODE, NEW_TOP = ("may_fail",), ("termination",)


def _strip(x):
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k not in NEW_NODE + NEW_TOP}
    if isinstance(x, list):
        return [_strip(v) for v in x]
    return x


def worker(target, case_list, out):
    import engine_api, f0_measure as F
    rec = next(r for r in F.selected_files() if r["target"] == target)
    fmap = {f["definition_id"]: f for f in rec["functions"]}
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    out = pathlib.Path(out)
    for cp in json.loads(case_list):
        case = json.loads(pathlib.Path(cp).read_text(encoding="utf-8"))
        f = fmap[case["definition_id"]]
        row = {"case_id": case["case_id"], "file": cp}
        t0 = time.time()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(source)
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                s.structure(contract=f["contract"], func=f["name"])
                ev = s.evaluate(case["iqdebug"], contract=f["contract"], func=f["name"])
            d = dataclasses.asdict(ev)
            row["new_fields"] = {"termination": d.get("termination"),
                                 "may_fail": {n["id"]: n.get("may_fail") for n in d["cfg"]["nodes"] if n.get("may_fail") is not None}}
            body = json.dumps(_strip(d), ensure_ascii=False, sort_keys=True, default=str)
            row["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
            row["status"] = "ok"
            n = hashlib.sha1(case["case_id"].encode("utf-8")).hexdigest()[:16]
            with gzip.open(out / "full" / (n + ".json.gz"), "wt", encoding="utf-8") as g:
                g.write(body)
        except Exception as e:                      # noqa: BLE001
            row["status"] = "error"
            row["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
        row["time_s"] = round(time.time() - t0, 2)
        print(json.dumps(row, ensure_ascii=False), flush=True)


def run(dirs, out):
    out = pathlib.Path(out)
    (out / "full").mkdir(parents=True, exist_ok=True)
    by_t = {}
    for d in dirs:
        for cp in sorted(pathlib.Path(d).rglob("*.json")):
            if cp.name == "manifest.json":
                continue
            c = json.loads(cp.read_text(encoding="utf-8"))
            if "iqdebug" not in c:
                continue
            by_t.setdefault(c["target"], []).append(str(cp))
    log = open(out / "rows.jsonl", "a", encoding="utf-8")
    for t, cps in sorted(by_t.items()):
        try:
            p = subprocess.run([sys.executable, __file__, "worker", t, json.dumps(cps), str(out)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=1800)
            lines = [l for l in p.stdout.splitlines() if l.startswith("{")]
            for l in lines:
                log.write(l + "\n")
            if p.returncode != 0 or len(lines) != len(cps):
                log.write(json.dumps({"target": t, "status": "worker_fail", "rc": p.returncode,
                                      "stderr": p.stderr[-400:]}, ensure_ascii=False) + "\n")
        except subprocess.TimeoutExpired:
            log.write(json.dumps({"target": t, "status": "timeout"}) + "\n")
        log.flush()


def cmp(a, b):
    def load(p):
        return {r["case_id"]: r for r in (json.loads(l) for l in open(pathlib.Path(p) / "rows.jsonl", encoding="utf-8"))
                if "case_id" in r}
    A, B = load(a), load(b)
    same = [k for k in A if k in B and A[k].get("sha256") and A[k].get("sha256") == B[k].get("sha256")]
    diff = sorted(k for k in A if k in B and A[k].get("sha256") != B[k].get("sha256"))
    print(json.dumps({"before": len(A), "after": len(B), "same": len(same), "diff": len(diff),
                      "only_before": sorted(set(A) - set(B)), "only_after": sorted(set(B) - set(A)),
                      "diff_cases": diff[:50],
                      "status_before": dict(__import__("collections").Counter(r["status"] for r in A.values())),
                      "status_after": dict(__import__("collections").Counter(r["status"] for r in B.values()))},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        worker(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == "run":
        run(sys.argv[2:-1], sys.argv[-1])
    elif sys.argv[1] == "cmp":
        cmp(sys.argv[2], sys.argv[3])
