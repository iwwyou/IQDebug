"""B-2026-12-15-86 주입 전수(W1·W2·W3b) — 기준 실행 묶음(full_v1_cNN)마다 run_inject_v2.py 를 부르고 묶음 단위로 이어 돌린다.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> check | run | simtest
- 이어 돌리기·멈춤(STOP 파일·메모리 2 GB)·실패 규칙은 B-2026-12-15-82/full_run.py 의 Run 을 그대로 물려받는다(상태 폴더만 full/state_inject).
- 대상 = 기준 실행에서 H 단계가 모두 ok 이고 주입 계획이 있는 행 전부(--sample auto --n 100000 은 그 전부를 고른다). 시간 측정이 아니다.
- 묶음이 끝나면 행 수 = 대상 × 3, (케이스, 도구) 중복 0, 하네스 판 하나를 점검한다. 도구별 실패·불일치 수는 done 파일에 적는다(멈추지 않음).
- 앞 조건: 그 묶음의 기준 실행이 끝나 있고(done·해시), 하네스 파일이 고정 해시여야 한다. W2 는 기준 실행의 빌드 폴더를 쓴다.
"""
import collections, hashlib, importlib.util, json, pathlib, shutil, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("full_run", HERE.parent / "B-2026-12-15-82" / "full_run.py")
F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)
INJ_FIXED = {"inject_v2.py": "d3f481643c1a", "run_inject_v2.py": "c1514524bdb6"}
TOOLS = ("W1", "W2", "W3b")


class Inj(F.Run):
    def __init__(self, full, exec_dir, inj_dir, cmd, min_gb=F.MIN_GB):
        super().__init__(full, exec_dir, None, None, min_gb)
        self.base_st, self.inj, self.cmd = self.st, inj_dir, cmd
        self.st = full / "state_inject"; self.st.mkdir(exist_ok=True)
        self.gen_cmd = self.exec_cmd = cmd

    def outputs(self, stage, n):
        return self.inj / f"full_v1_inj_{n}.jsonl"

    def base_ok(self, c):
        p, o = self.base_st / f"{c['name']}.exec.done.json", self.ex / f"full_v1_{c['name']}.jsonl"
        return p.exists() and o.exists() and F.sha(o) == json.loads(p.read_text(encoding="utf-8"))["output_sha256"]

    def eligible(self, n):
        rows = [json.loads(l) for l in (self.ex / f"full_v1_{n}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        return {r["case_id"] for r in rows if r.get("case_id") and all(v["ok"] for v in r["H"].values()) and r.get("inject_plan")}

    def verify(self, stage, c):
        o = self.outputs(stage, c["name"])
        if not o.exists():
            return ["산출물 없음"], {}
        rows, want = [json.loads(l) for l in o.read_text(encoding="utf-8").splitlines() if l.strip()], self.eligible(c["name"])
        keys, e = [(r["case_id"], r["tool"]) for r in rows], []
        if set(keys) != {(x, t) for x in want for t in TOOLS} or len(keys) != len(set(keys)):
            e.append(f"행 {len(keys)} — 대상 {len(want)} × 3 과 다름")
        if len({json.dumps(r["harness_version"], sort_keys=True) for r in rows}) > 1:
            e.append("하네스 판이 섞였다")
        t = collections.defaultdict(collections.Counter)
        for r in rows:
            t[r["tool"]][f"outcome={r.get('outcome')}"] += 1
            t[r["tool"]][f"post={r.get('post_same')}"] += 1
            if r.get("setup_error"):
                t[r["tool"]][f"setup_stage={r.get('setup_stage')}"] += 1
        return e, {"eligible": len(want), "rows": len(rows), "tools": {k: dict(v) for k, v in t.items()}}

    def go(self):
        bad = [c["name"] for c in self.chunks if not self.base_ok(c)]
        if bad:
            raise SystemExit(f"기준 실행이 안 끝났거나 해시가 다른 묶음: {bad}")
        return self.stage("gen", "")                    # 부모의 묶음 순회를 쓴다(단계 이름은 로그에서 gen = 주입)


def cmd(run, n, _):
    with (run.inj / f"full_v1_inj_{n}.log").open("w", encoding="utf-8") as lf:
        return subprocess.run([str(F.PY), "run_inject_v2.py", "--exec", f"full_v1_{n}", "--cases", f"../full/cases/{n}", "--sample", "auto",
                               "--n", "100000", "--tools", ",".join(TOOLS), "--out", f"full_v1_inj_{n}"], cwd=str(F.B / "harness"),
                              env=F.env(IQDEBUG_SOLC_DIR="../../solc"), stdout=lf, stderr=subprocess.STDOUT).returncode


def simtest():
    d = pathlib.Path(tempfile.mkdtemp(prefix="injsim_")); full, ex, inj = d / "full", d / "ex", d / "inj"
    for p in (full / "state", ex, inj):
        p.mkdir(parents=True)
    ok, no = {"a": {"ok": True, "reason": None}}, {"a": {"ok": False, "reason": "x"}}
    cs = []
    for n in ("c01", "c02", "c03"):
        (full / f"{n}.defs.txt").write_text("x\n"); cs.append({"name": n, "n": 1, "defs_sha256": F.sha(full / f"{n}.defs.txt")})
        (ex / f"full_v1_{n}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in (
            {"case_id": n + "a", "H": ok, "inject_plan": {}}, {"case_id": n + "b", "H": ok, "inject_plan": {"f": 1}}, {"case_id": n + "c", "H": no})))
        (full / "state" / f"{n}.exec.done.json").write_text(json.dumps({"output_sha256": F.sha(ex / f"full_v1_{n}.jsonl")}))
    (full / "chunks.json").write_text(json.dumps({"chunks": cs}))
    calls, act, res = [], {}, {}

    def fake(run, n, _):
        calls.append(n)
        if act.get(n) == "crash":
            raise KeyboardInterrupt
        tools = TOOLS[:2] if act.get(n) == "short" else TOOLS
        (inj / f"full_v1_inj_{n}.jsonl").write_text("".join(json.dumps({"case_id": n + "b", "tool": t, "harness_version": {}, "outcome": "same", "post_same": True}) + "\n" for t in tools))
        return 0
    R = lambda: Inj(full, ex, inj, fake, 0)
    act["c02"] = "crash"
    try:
        R().go()
    except KeyboardInterrupt:
        pass
    res["1 끊긴 묶음만 남음"] = calls == ["c01", "c02"]; calls.clear(); act["c02"] = "short"
    rc = R().go(); res["2 도구 한 줄이 빠지면 실패로 기록하고 다음으로"] = rc == 6 and calls == ["c02", "c03"]; calls.clear(); act.clear()
    rc = R().go(); res["3 그 묶음만 다시"] = rc == 0 and calls == ["c02"]; calls.clear()
    (full / "state" / "c03.exec.done.json").unlink()
    try:
        R().go(); r = False
    except SystemExit:
        r = True
    res["4 기준 실행이 안 끝났으면 거부"] = r and not calls
    shutil.rmtree(d); print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if all(res.values()) else 1


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    c = sys.argv[1] if len(sys.argv) == 2 else sys.exit(__doc__)
    if c == "simtest":
        sys.exit(simtest())
    full = F.B / "full"
    rep = F.precheck(full)
    for f, h in INJ_FIXED.items():
        g = F.sha(F.B / "harness" / f)[:12]; rep[f] = g
        if h and g != h:
            rep["errors"].append(f"{f} {g} != {h}")
    print(json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
    if rep["errors"] or c == "check":
        sys.exit(1 if rep["errors"] else 0)
    assert c == "run"
    (F.B / "harness" / "results" / "inject").mkdir(exist_ok=True)
    sys.exit(Inj(full, F.B / "harness" / "results" / "exec", F.B / "harness" / "results" / "inject", cmd).go())
