"""B-2026-12-15-82 전체 실험 첫 단계(2,653 함수): 케이스 생성(gen) → 기준 실행(exec). 묶음(chunk) 단위로 이어 돌린다.
usage(저장소 뿌리):
  .venv/Scripts/python.exe <이 파일> check                판·목록·출력 점검만(엔진·anvil 없음)
  .venv/Scripts/python.exe <이 파일> gen                  생성(끝난 묶음은 건너뜀)
  .venv/Scripts/python.exe <이 파일> exec                 기준 실행(모든 묶음의 생성이 끝나 있어야 함, 끝난 묶음은 건너뜀)
  .venv/Scripts/python.exe <이 파일> simtest              모의 시험(가짜 명령, 임시 폴더 — 중단·재시작·멈춤 파일·실패 흐름)
명령은 gen_confirm.sh·exec_confirm.sh(B-2026-12-15-76)와 같은 꼴이다(목록·출력만 다름, --no-perturb). 한 프로세스씩 직렬.

이어 돌리기:
- 묶음이 끝나면 full/state/<cNN>.<단계>.done.json(산출물 sha256·입력 sha256·행 수)을 쓴다. 다시 부르면 이 파일이 있고 산출물 해시가 맞는
  묶음만 건너뛴다. 해시가 다르면 조용히 다시 돌지 않고 멈춘다. done 이 없는 묶음은 처음부터 다시 돈다(생성기는 끝까지 성공해야 출력
  폴더를 바꿔 넣고, 하네스는 그 묶음 jsonl 을 새로 쓴다).
- 케이스의 engine_commit 은 첫 시작 때의 HEAD(full/state/commit.txt) 하나로 고정한다. 다시 시작할 때 HEAD 가 달라도 도구 경로가
  기준 커밋 b231041 과 같고 작업 트리 변경이 없으면 이어 간다(문서 커밋만 허용).
- 멈추기: full/state/STOP 파일을 만들면 지금 묶음을 끝내고 멈춘다(exit 3). 묶음 사이 여유 메모리가 2 GB 아래면 멈춘다(exit 4).
- 묶음 하나가 실패하면 기록하고 다음 묶음으로 간다. 이어서 두 묶음이 실패하면 멈춘다(exit 5). 실패가 남았으면 끝에 exit 6.
"""
import ctypes, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parents[4]
EV = ROOT / "evaluation"
B = EV / "baselines"
PY = ROOT / ".venv" / "Scripts" / "python.exe"
MIN_GB = 2.0
FIXED = {"base_point.py": "d2-b.20", "gen_cases.py": "d2-a.17",
         "engine_fingerprint": "f1edb4b7d4a139f631d3e55949a9ae440e88d0533a0b25b953967a2e4de442fb",
         "harness": {"case_v2.py": "5fc09049b65e", "common.py": "141a284dc6ba", "exec_record.py": "fd48c6a9be79", "run_exec_v2.py": "551b76eb9e10"},
         "tool_base": "b2310419a111ccfb4e5ccf86d7117c7c691cb6bc"}
DEFS_SHA = "972ecf9f9bbc0f7788f593ff3db7c0d1df707a0b0c97158859a087a8fc63075e"
CHUNKS_SHA = "6f6e5b2ff888508a8ac7460f3a4d1b8f84a87f7dd1e130d6a6763717d276b837"


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def free_gb():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tf", "af", "tv", "av", "ae")]
    m = M(); m.l = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ap / 2 ** 30


def git(*a):
    return subprocess.run(["git", *a], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout.strip()


def precheck(full):
    """튜닝·확인 묶음의 pre_gen 과 같은 점검. 하나라도 어긋나면 멈춘다."""
    sys.path.insert(0, str(B / "sweep"))
    import gen_sweep as G
    errs, rep = [], {}
    if sha(full / "full_v1.defs.txt") != DEFS_SHA or sha(full / "chunks.json") != CHUNKS_SHA:
        errs.append("목록 해시가 다르다")
    for c in json.loads((full / "chunks.json").read_text(encoding="utf-8"))["chunks"]:
        if sha(full / f"{c['name']}.defs.txt") != c["defs_sha256"] or sha(full / f"{c['name']}.sample.json") != c["sample_sha256"]:
            errs.append(f"{c['name']} 목록 해시가 다르다")
    for f in ("base_point.py", "gen_cases.py"):
        v = re.search(r'^VERSION\s*=\s*"([^"]+)"', (G.DS / f).read_text(encoding="utf-8"), re.M).group(1)
        rep[f] = v
        if v != FIXED[f]:
            errs.append(f"{f} {v} != {FIXED[f]}")
    for f, h in FIXED["harness"].items():
        if sha(B / "harness" / f)[:12] != h:
            errs.append(f"harness/{f} 가 고정 판과 다르다")
    head = git("rev-parse", "HEAD")
    clo = G._gen_closure()
    g = G._git_check(head, clo)
    paths = sorted(set(g["paths_checked"]) | {"evaluation/baselines/harness/" + f for f in
                   (*FIXED["harness"], "inject_v2.py", "stop_causes.py")})
    ch = [x for x in git("diff", "--name-only", FIXED["tool_base"], "HEAD", "--", *paths).splitlines() if x]
    dirty = [x for x in git("status", "--porcelain", "--untracked-files=all", "--", *paths).splitlines() if x.strip()]
    rep.update(head=head, tool_paths=len(paths), tool_changed=ch, dirty=dirty)
    if ch or dirty:
        errs.append("도구 파일이 기준 커밋과 다르거나 커밋되지 않은 변경이 있다")
    rep["deps"] = G._deps_check()
    if rep["deps"]["engine_fingerprint"] != FIXED["engine_fingerprint"] or rep["deps"]["targets_checked"] != 415:
        errs.append("엔진 지문 또는 deps 수가 다르다")
    rep["free_gb"], rep["free_disk_gb"] = round(free_gb(), 2), round(shutil.disk_usage(ROOT).free / 2 ** 30, 1)
    if rep["free_disk_gb"] < 30:
        errs.append("디스크 여유 30 GB 아래")
    rep["errors"] = errs
    return rep


class Run:
    def __init__(self, full, exec_dir, gen_cmd, exec_cmd, min_gb=MIN_GB):
        self.full, self.ex, self.gen_cmd, self.exec_cmd, self.min_gb = full, exec_dir, gen_cmd, exec_cmd, min_gb
        self.st = full / "state"; self.st.mkdir(exist_ok=True)
        self.chunks = json.loads((full / "chunks.json").read_text(encoding="utf-8"))["chunks"]

    def log(self, msg):
        line = time.strftime("%m-%d %H:%M:%S ") + msg
        print(line, flush=True)
        with (self.st / "progress.log").open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")

    def outputs(self, stage, n):
        return self.full / "cases" / n / "manifest.json" if stage == "gen" else self.ex / f"full_v1_{n}.jsonl"

    def is_done(self, stage, c):
        p = self.st / f"{c['name']}.{stage}.done.json"
        if not p.exists():
            return False
        d, o = json.loads(p.read_text(encoding="utf-8")), self.outputs(stage, c["name"])
        if d["defs_sha256"] != c["defs_sha256"] or not o.exists() or sha(o) != d["output_sha256"]:
            raise SystemExit(f"{p.name} 이 있는데 산출물이 없거나 해시가 다르다 — 사람이 확인할 것")
        return True

    def verify(self, stage, c):
        """끝난 묶음의 산출물 점검. 돌려주는 값 = (오류 목록, done 에 적을 요약)."""
        want, o = (self.full / f"{c['name']}.defs.txt").read_text(encoding="utf-8").split("\n")[:-1], self.outputs(stage, c["name"])
        if not o.exists():
            return ["산출물 없음"], {}
        if stage == "gen":
            s = json.loads(o.read_text(encoding="utf-8"))["summary"]
            info = {k: s.get(k) for k in ("functions", "cases", "invalid_cases", "stage", "slot_check_ast_only", "engine_check", "completeness")}
            info["functions_without_case"] = len(s.get("functions_without_case") or [])
            return ([] if s.get("functions") == len(want) else [f"함수 수 {s.get('functions')} != {len(want)}"]), info
        rows = [json.loads(l) for l in o.read_text(encoding="utf-8").splitlines() if l.strip()]
        vers = {json.dumps(r.get("harness_version"), sort_keys=True) for r in rows}
        e = []
        if len(rows) != len(want):
            e.append(f"행 수 {len(rows)} != {len(want)}")
        if len({r.get("case_id") or r["function_id"] for r in rows}) != len(rows):
            e.append("같은 케이스가 두 번 있다")
        if len(vers) > 1:
            e.append("하네스 판이 섞였다")
        bad = {}
        for r in rows:
            b = next((f"{k}:{v['reason']}" for k, v in r["H"].items() if not v["ok"]), None)
            if b:
                bad[b] = bad.get(b, 0) + 1
        return e, {"rows": len(rows), "bad": bad}

    def stage(self, stage, commit):
        if stage == "exec" and not all(self.is_done("gen", c) for c in self.chunks):
            raise SystemExit("생성이 안 끝난 묶음이 있다 — gen 을 먼저 끝낼 것")
        failed, streak = [], 0
        for c in self.chunks:
            n = c["name"]
            if self.is_done(stage, c):
                self.log(f"{stage} {n} 건너뜀(끝나 있음)"); continue
            if (self.st / "STOP").exists():
                self.log(f"{stage} STOP 파일 — {n} 앞에서 멈춤"); return 3
            if free_gb() < self.min_gb:
                self.log(f"{stage} 여유 메모리 {free_gb():.2f} GB — {n} 앞에서 멈춤"); return 4
            self.log(f"{stage} {n} 시작(함수 {c['n']}, 여유 {free_gb():.2f} GB)")
            t0 = time.time()
            rc = (self.gen_cmd if stage == "gen" else self.exec_cmd)(self, n, commit)
            errs, info = self.verify(stage, c) if rc == 0 else ([f"종료 코드 {rc}"], {})
            dt = round(time.time() - t0, 1)
            if errs:
                failed.append(n); streak += 1
                self.log(f"{stage} {n} 실패({dt} s): {'; '.join(errs)}")
                if streak == 2:
                    self.log(f"{stage} 두 묶음이 이어서 실패 — 멈춤"); return 5
                continue
            streak = 0
            o = self.outputs(stage, n)
            tmp = self.st / f"{n}.{stage}.done.tmp"
            tmp.write_text(json.dumps({"chunk": n, "stage": stage, "defs_sha256": c["defs_sha256"], "output_sha256": sha(o), "sec": dt,
                                       "ended": time.strftime("%Y-%m-%dT%H:%M:%S"), **info}, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.st / f"{n}.{stage}.done.json")
            self.log(f"{stage} {n} 끝({dt} s) {json.dumps(info, ensure_ascii=False)}")
        self.log(f"{stage} 전체 끝 — 실패 묶음 {failed}")
        return 6 if failed else 0


def env(**kw):
    import os
    return dict(os.environ, PYTHONIOENCODING="utf-8", **kw)


def gen_cmd(run, n, commit):
    (run.full / "cases").mkdir(exist_ok=True)
    with (run.st / f"{n}.gen.log").open("w", encoding="utf-8") as lf:
        return subprocess.run([str(PY), "evaluation/Dataset/gen_cases.py", "--boundary", "--defs", str(run.full / f"{n}.defs.txt"),
                               "--out", str(run.full / "cases" / n), "--commit", commit, "--timeout", "1800"], cwd=str(ROOT),
                              env=env(IQDEBUG_SOLC_DIR="evaluation/solc", IQDEBUG_GEN_FUNC_TIMEOUT="1200"), stdout=lf, stderr=subprocess.STDOUT).returncode


def exec_cmd(run, n, commit):
    with (run.ex / f"full_v1_{n}.log").open("w", encoding="utf-8") as lf:
        return subprocess.run([str(PY), "run_exec_v2.py", "--sample", f"../full/{n}.sample.json", "--cases", f"../full/cases/{n}",
                               "--first", "1000", "--no-perturb", "--out", f"full_v1_{n}"], cwd=str(B / "harness"),
                              env=env(IQDEBUG_SOLC_DIR="../../solc"), stdout=lf, stderr=subprocess.STDOUT).returncode


def simtest():
    """가짜 명령으로 흐름만 시험한다(엔진·anvil·forge 없음, 임시 폴더)."""
    d = pathlib.Path(tempfile.mkdtemp(prefix="fullsim_")); full, ex = d / "full", d / "ex"; full.mkdir(); ex.mkdir()
    cs = []
    for i in range(1, 6):
        b = "".join(f"r|t{i}|C|{j}:1:0\n" for j in range(3)).encode()
        (full / f"c{i:02d}.defs.txt").write_bytes(b)
        cs.append({"name": f"c{i:02d}", "n": 3, "defs_sha256": hashlib.sha256(b).hexdigest()})
    (full / "chunks.json").write_text(json.dumps({"chunks": cs}), encoding="utf-8")
    calls, act = [], {}

    def g(run, n, commit):
        calls.append(("gen", n, commit))
        if act.get(n) == "crash":
            raise KeyboardInterrupt                      # 컴퓨터가 꺼진 것처럼 done 없이 끊김
        if act.get(n) == "fail":
            return 1
        o = run.full / "cases" / n; o.mkdir(parents=True, exist_ok=True)
        (o / "manifest.json").write_text(json.dumps({"summary": {"functions": 3, "cases": 3}}), encoding="utf-8")
        if act.get(n) == "stop":
            (run.st / "STOP").write_text("")
        return 0

    def e(run, n, commit):
        calls.append(("exec", n, commit))
        k = 2 if act.get(n) == "short" else 3
        (run.ex / f"full_v1_{n}.jsonl").write_text("".join(json.dumps({"case_id": f"{n}{j}", "H": {"a": {"ok": True, "reason": None}}, "harness_version": {}}) + "\n" for j in range(k)), encoding="utf-8")
        return 0
    R = lambda: Run(full, ex, g, e, min_gb=0)
    names = lambda: [c[1] for c in calls]
    res = {}
    def step(name, cond):
        res[name] = bool(cond)
        calls.clear()
    act["c03"] = "crash"
    try:
        R().stage("gen", "X")
    except KeyboardInterrupt:
        pass
    step("1 끊긴 묶음은 done 없음", names() == ["c01", "c02", "c03"] and not (full / "state/c03.gen.done.json").exists())
    act["c03"] = "stop"
    rc = R().stage("gen", "X"); step("2 이어 돌리기 = 끝난 둘 건너뛰고 c03 부터, STOP 에서 멈춤(3)", rc == 3 and names() == ["c03"])
    (full / "state/STOP").unlink(); act.clear(); act["c04"] = "fail"
    rc = R().stage("gen", "X"); step("3 실패 하나는 기록하고 다음으로(6)", rc == 6 and names() == ["c04", "c05"])
    try:
        R().stage("exec", "X"); ok = False
    except SystemExit:
        ok = True
    step("4 생성이 안 끝나면 exec 거부", ok and not names())
    act.clear(); rc = R().stage("gen", "X"); step("5 실패한 묶음만 다시(0)", rc == 0 and names() == ["c04"])
    act["c02"] = "short"; rc = R().stage("exec", "X"); step("6 행 수가 모자라면 실패로(6)", rc == 6 and names() == ["c01", "c02", "c03", "c04", "c05"])
    act.clear(); rc = R().stage("exec", "X"); step("7 그 묶음만 다시(0)", rc == 0 and names() == ["c02"])
    with (ex / "full_v1_c01.jsonl").open("a") as f:
        f.write("\n")
    try:
        R().stage("exec", "X"); ok = False
    except SystemExit:
        ok = True
    step("8 끝난 산출물이 바뀌면 멈춤", ok and not names())
    for p in (full / "state").glob("*.gen.done.json"):
        p.unlink()
    act.update(c01="fail", c02="fail"); rc = R().stage("gen", "X"); step("9 두 묶음 이어 실패면 멈춤(5)", rc == 5 and names() == ["c01", "c02"])
    r = R(); r.min_gb = 10 ** 6; rc = r.stage("gen", "X"); step("10 메모리 하한에서 멈춤(4)", rc == 4 and not names())
    shutil.rmtree(d)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if all(res.values()) else 1


def main():
    cmd = sys.argv[1] if len(sys.argv) == 2 else sys.exit(__doc__)
    if cmd == "simtest":
        return simtest()
    full = B / "full"
    rep = precheck(full)
    print(json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
    if rep["errors"]:
        return 1
    if cmd == "check":
        return 0
    assert cmd in ("gen", "exec"), cmd
    run = Run(full, B / "harness" / "results" / "exec", gen_cmd, exec_cmd)
    cf = run.st / "commit.txt"
    if not cf.exists():
        cf.write_text(rep["head"], encoding="utf-8")
    commit = cf.read_text(encoding="utf-8").strip()
    run.log(f"{cmd} 부름 — HEAD {rep['head'][:7]}, engine_commit {commit[:7]}")
    return run.stage(cmd, commit)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):                  # cp949 콘솔·리다이렉트에서 '—' 로 멈추지 않게(B-2026-12-15-84)
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
