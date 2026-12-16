"""B-2026-12-15-96 엔진 고치기 전·후의 결과 기록 — 구현 세션의 measure/run_iq.py record 를 묶음마다 부르고 이어 돌린다. 폭 0 만.
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일>
  check pre                       시작 점검만(엔진 없음)
  trial pre                       10 함수: selfcheck, record 두 번, 두 기록 비교(모두 같아야 한다)
  run pre                         전체 2,653 (고치기 전)
  run post <도구 커밋> <엔진 지문>  전체 2,653 (고친 뒤, 같은 케이스)
  compare <출력 json>             pre 와 post 를 묶음마다 measure/compare_records.py 로 견주고 합친다
  kill                            이 스크립트의 trial·run 과 그 자손만 바로 끝낸다(B-2026-12-15-95/stop_now.py 의 kill)
  simtest                         흐름 시험(엔진 없음)
- 결과는 baselines/sealed/records/<이름>/<cNN>/ (커밋 안 함). 순회·STOP·메모리 2 GB·done 해시는 B-2026-12-15-82/full_run.py 의 Run 을 그대로 쓴다.
  STOP 파일은 sealed/records/<이름>/state/STOP. 끊긴 묶음은 run_iq.py --resume 으로 묶음 안의 끝난 함수부터 잇는다(쓰다 만 마지막 줄은 버린다).
- run_iq.py·common.py 의 해시를 처음에 적어 두고, 달라지면 잇지 않는다. post 는 pre 와 같은 해시여야 한다.
- 화면과 로그에는 개수만 나온다. 구현 세션에는 compare 출력(달라진 함수와 집계)만 준다.
"""
import collections, hashlib, importlib.util, json, pathlib, shutil, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("full_run", HERE.parent / "B-2026-12-15-82" / "full_run.py")
F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)
M = F.ROOT / "evaluation" / "measure"
REC = F.B / "sealed" / "records"
TRIAL = HERE.parent / "B-2026-12-15-88" / "trial10.jsonl"


class Rec(F.Run):
    """full 의 묶음 목록·케이스를 읽고 상태와 산출물은 root 아래에 둔다."""
    def __init__(self, full, root, cmd, min_gb=F.MIN_GB):
        root.mkdir(parents=True, exist_ok=True)
        super().__init__(full, None, None, None, min_gb)
        self.root, self.exec_cmd, self.st = root, cmd, root / "state"
        self.st.mkdir(exist_ok=True)

    def outputs(self, stage, n):
        return self.root / n / "rows.jsonl"

    def verify(self, stage, c):
        n, o = c["name"], self.outputs(stage, c["name"])
        if not o.exists():
            return ["산출물 없음"], {}
        rows = [json.loads(l) for l in o.read_text(encoding="utf-8").splitlines()]
        want = set(json.loads((self.full / "cases" / n / "manifest.json").read_text(encoding="utf-8"))["cases"].values())
        have = collections.Counter(pathlib.Path(r["file"]).name for r in rows)
        e = []
        if have != collections.Counter(pathlib.PurePosixPath(w).name for w in want):
            e.append(f"행 {len(rows)} != 케이스 {len(want)} 또는 겹침")
        st = collections.Counter(r["status"] for r in rows)
        files = len(list((self.root / n / "full").glob("*.json.gz")))
        if files < st["ok"]:
            e.append(f"저장본 {files} < ok 행 {st['ok']}")
        return e, {"rows": len(rows), "status": dict(st), "errors": dict(collections.Counter(r.get("error_type") for r in rows if r["status"] == "error"))}


def trim(fp):
    if fp.exists():
        b = fp.read_bytes()
        if b and not b.endswith(b"\n"):
            fp.write_bytes(b[:b.rfind(b"\n") + 1])


def iq(mode, out, dirs, log, *extra):
    out.mkdir(parents=True, exist_ok=True); trim(out / "rows.jsonl")
    with open(log, "a", encoding="utf-8") as lf:
        return subprocess.run([str(F.PY), str(M / "run_iq.py"), mode, "--widths", "0", "--resume", "--out", str(out), *extra, *map(str, dirs)], cwd=str(M),
                              env=F.env(IQDEBUG_SOLC_DIR=str(F.ROOT / "evaluation" / "solc")), stdout=lf, stderr=subprocess.STDOUT).returncode


def cmd(run, n, _):
    return iq("record", run.root / n, [run.full / "cases" / n], run.st / f"{n}.log")


def pins():
    return {f: F.sha(M / f) for f in ("run_iq.py", "common.py")}


def start(name, args):
    if name == "post":
        F.FIXED.update(tool_base=args[0], engine_fingerprint=args[1])
    rep = F.precheck(F.B / "full")
    root = REC / name
    meta = {"engine_fingerprint": F.FIXED["engine_fingerprint"], "tool_base": F.FIXED["tool_base"], "measure": pins(), "width": 0}
    mp = root / "meta.json"
    if mp.exists() and json.loads(mp.read_text(encoding="utf-8")) != meta:
        rep["errors"].append("기록을 시작할 때와 엔진 지문·실행기 해시가 다르다")
    pre = REC / "pre" / "meta.json"
    if name == "post" and (not pre.exists() or json.loads(pre.read_text(encoding="utf-8"))["measure"] != meta["measure"]):
        rep["errors"].append("pre 기록이 없거나 실행기 해시가 pre 와 다르다")
    miss = [c["name"] for c in json.loads((F.B / "full/chunks.json").read_text(encoding="utf-8"))["chunks"] if not (F.B / "full/state" / f"{c['name']}.gen.done.json").exists()]
    if miss:
        rep["errors"].append(f"생성이 안 끝난 묶음 {len(miss)}")
    print(json.dumps({**rep, "measure": {k: v[:12] for k, v in meta["measure"].items()}}, ensure_ascii=False, indent=1), flush=True)
    return rep["errors"], root, meta


def trial(root):
    t = root / "trial"; t.mkdir(parents=True, exist_ok=True)
    (t / "defs.txt").write_bytes("\n".join(json.loads(l)["definition_id"] for l in open(TRIAL, encoding="utf-8")).encode())
    dirs = sorted((F.B / "full" / "cases").glob("c[0-9][0-9]")); ex = ("--defs", str(t / "defs.txt"))
    rc = {"selfcheck": iq("selfcheck", t / "self", dirs, t / "log.txt", *ex), "record A": iq("record", t / "A", dirs, t / "log.txt", *ex), "record B": iq("record", t / "B", dirs, t / "log.txt", *ex)}
    s = compare(t / "A", t / "B", t / "cmp.json") if not any(rc.values()) else None
    print(json.dumps({"종료 코드": rc, "비교": s}, ensure_ascii=False, indent=1))
    return 0 if s and s["counts"].get("compared") and s["counts"].get("same") == s["counts"]["compared"] and not s["counts"].get("error_diff") else 1


def compare(a, b, out):
    p = subprocess.run([str(F.PY), str(M / "compare_records.py"), str(a), str(b), "--out", str(out)], cwd=str(M), env=F.env(), capture_output=True)
    if p.returncode:
        raise SystemExit("compare_records 실패: " + p.stderr.decode("utf-8", "replace")[-800:])
    return json.loads(pathlib.Path(out).read_text(encoding="utf-8"))["summary"]


def compare_all(out):
    c, mode, rows, miss = collections.Counter(), collections.Counter(), [], 0
    for ch in json.loads((F.B / "full/chunks.json").read_text(encoding="utf-8"))["chunks"]:
        n = ch["name"]
        if not all((REC / x / "state" / f"{n}.record.done.json").exists() for x in ("pre", "post")):
            raise SystemExit(f"{n} 의 기록이 안 끝났다")
        t = REC / "cmp" / f"{n}.json"; t.parent.mkdir(exist_ok=True)
        s = compare(REC / "pre" / n, REC / "post" / n, t)
        c.update(s["counts"]); mode.update(s["mode_change"]); miss += s["only_before"] + s["only_after"]
        rows += json.loads(t.read_text(encoding="utf-8"))["rows"]
    d = {"summary": {"counts": dict(sorted(c.items())), "mode_change": dict(mode), "only_one_side": miss, "changed": len(rows)}, "rows": sorted(rows, key=lambda r: r["case_id"])}
    pathlib.Path(out).write_bytes(json.dumps(d, ensure_ascii=False, indent=1).encode()); print(json.dumps(d["summary"], ensure_ascii=False, indent=1))


def simtest():
    d = pathlib.Path(tempfile.mkdtemp(prefix="recsim_")); full = d / "full"; (full / "state").mkdir(parents=True); cs, calls, act, res = [], [], {}, {}
    for n in ("c01", "c02", "c03"):
        (full / f"{n}.defs.txt").write_bytes(b"x\n"); cs.append({"name": n, "n": 2, "defs_sha256": F.sha(full / f"{n}.defs.txt")})
        (full / "cases" / n).mkdir(parents=True); (full / "cases" / n / "manifest.json").write_text(json.dumps({"cases": {f"{n}{k}": f"t/{n}{k}__B0.json" for k in "ab"}}))
    (full / "chunks.json").write_text(json.dumps({"chunks": cs}))

    def fake(run, n, _):
        calls.append(n); o = run.root / n; (o / "full").mkdir(parents=True, exist_ok=True); trim(o / "rows.jsonl")
        done = (o / "rows.jsonl").read_text().count("\n") if (o / "rows.jsonl").exists() else 0
        for i, k in list(enumerate("ab"))[done:]:
            if act.get(n) == "cut" and i == 1:
                with open(o / "rows.jsonl", "a") as f: f.write('{"file": "ha')
                raise KeyboardInterrupt
            if act.get(n) == "short" and i == 1: return 0
            (o / "full" / f"{n}{k}.json.gz").write_bytes(b"")
            with open(o / "rows.jsonl", "a", newline="\n") as f: f.write(json.dumps({"file": f"x/{n}{k}__B0.json", "status": "ok"}) + "\n")
        return 0
    R = lambda: Rec(full, d / "rec" / "pre", fake, 0)
    act["c02"] = "cut"
    try: R().stage("record", "")
    except KeyboardInterrupt: pass
    res["1 끊긴 묶음은 done 없음"] = calls == ["c01", "c02"] and not (d / "rec/pre/state/c02.record.done.json").exists(); calls.clear(); act["c02"] = None; act["c03"] = "short"
    rc = R().stage("record", ""); rows = (d / "rec/pre/c02/rows.jsonl").read_text().splitlines()
    res["2 쓰다 만 줄은 버리고 그 묶음 안에서 이음"] = calls == ["c02", "c03"] and len(rows) == 2 and all(json.loads(r) for r in rows)
    res["3 행이 모자라면 실패로"] = rc == 6; calls.clear(); act.clear()
    res["4 그 묶음만 다시"] = R().stage("record", "") == 0 and calls == ["c03"]; calls.clear()
    (d / "rec/pre/state/c03.record.done.json").unlink(); (d / "rec/pre/state/STOP").write_text(""); res["5 STOP"] = R().stage("record", "") == 3 and not calls
    res["6 full 쪽 상태 폴더에는 쓰지 않음"] = not list((full / "state").iterdir())
    shutil.rmtree(d); print(json.dumps(res, ensure_ascii=False, indent=1)); return 0 if all(res.values()) else 1


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a == ["simtest"]: sys.exit(simtest())
    if a == ["kill"]:
        import re
        sp = importlib.util.spec_from_file_location("stop_now", HERE.parent / "B-2026-12-15-95" / "stop_now.py"); S = importlib.util.module_from_spec(sp); sp.loader.exec_module(S)
        got, left = S.kill(lambda c: bool(re.search(r"B-2026-12-15-96[\\/]record_full\.py[\"']?\s+(trial|run)\b", c)))
        print(f"끝낸 프로세스 {len(got)}, 남은 것 {left}"); sys.exit(1 if left else 0)
    if a[:1] == ["compare"] and len(a) == 2: sys.exit(compare_all(a[1]))
    if not (len(a) >= 2 and a[0] in ("check", "trial", "run") and ((a[1] == "pre" and len(a) == 2) or (a[1] == "post" and len(a) == 4))): sys.exit(__doc__)
    errs, root, meta = start(a[1], a[2:])
    if errs or a[0] == "check": sys.exit(1 if errs else 0)
    root.mkdir(parents=True, exist_ok=True)
    if a[0] == "trial": sys.exit(trial(root))
    if not (root / "meta.json").exists(): (root / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    sys.exit(Rec(F.B / "full", root, cmd).stage("record", ""))
