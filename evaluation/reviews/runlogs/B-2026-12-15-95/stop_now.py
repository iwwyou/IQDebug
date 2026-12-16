"""B-2026-12-15-95 전체 실행을 바로 멈춘다(컴퓨터를 당장 써야 할 때). 급하지 않으면 full/state/STOP 파일을 쓴다(지금 묶음을 끝내고 멈춤).
usage(저장소 뿌리): .venv/Scripts/python.exe <이 파일> show | kill | simtest
- 대상: 명령줄에 "B-2026-12-15-82/full_run.py gen|exec" 가 있는 python 프로세스와 그 자손(gen_cases·run_exec_v2·forge·anvil·solc)뿐이다. 이름으로 찾아 죽이지 않으므로
  다른 세션의 python·anvil 은 건드리지 않는다.
- 끝난 묶음의 산출물과 done 파일은 그대로다. 끊긴 묶음은 done 이 없어 다음에 같은 명령을 부르면 처음부터 다시 돈다(생성의 .building 폴더와 쓰다 만 jsonl 은 그때 새로 쓴다).
"""
import importlib.util, json, pathlib, re, shutil, subprocess, sys, tempfile, time
HERE = pathlib.Path(__file__).resolve().parent
PAT = re.compile(r"B-2026-12-15-82[\\/]full_run\.py[\"']?\s+(gen|exec)\s*$")


def procs():
    q = "Get-CimInstance Win32_Process | Select ProcessId,ParentProcessId,Name,CommandLine,@{n='T';e={$_.CreationDate.Ticks}} | ConvertTo-Json -Compress"
    o = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + q], capture_output=True).stdout.decode("utf-8", "replace")
    return {p["ProcessId"]: p for p in json.loads(o)}


def tree(ps, match):
    """match 에 맞는 python 과 자손. 번호가 재사용된 가짜 부모를 거르려고 자식이 부모보다 늦게 생긴 것만 잇는다."""
    roots = [i for i, p in ps.items() if p["Name"].lower().startswith("python") and match(p["CommandLine"] or "")]
    out, todo = {}, list(roots)
    while todo:
        i = todo.pop()
        if i in out: continue
        out[i] = ps[i]
        todo += [j for j, p in ps.items() if p["ParentProcessId"] == i and (p["T"] or 0) >= (ps[i]["T"] or 0)]
    return out


def kill(match):
    """위에서부터 죽인다(부모가 먼저 죽어야 다음 묶음을 시작하거나 실패를 적지 않는다). 남은 것이 없을 때까지 세 번 본다."""
    total = {}
    for _ in range(3):
        ps = procs(); t = {i: p for i, p in ps.items() if i in tree(ps, match) or (i in total and total[i]["T"] == p["T"]) or (p["ParentProcessId"] in total and (p["T"] or 0) >= (total[p["ParentProcessId"]]["T"] or 0))}
        if not t: break
        total.update(t)
        for i, p in sorted(t.items(), key=lambda x: x[1]["T"] or 0):
            subprocess.run(["taskkill", "/PID", str(i), "/F"], capture_output=True)
        time.sleep(1)
    left = [i for i, p in procs().items() if i in total and total[i]["T"] == p["T"]]
    return total, left


CHILD = '''import subprocess, sys, time, pathlib
d, n, slow = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "1"
b = d / "cases" / (n + ".building")
import shutil
if b.exists(): shutil.rmtree(b)                 # gen_cases.py 540-542 행과 같은 동작
b.mkdir(parents=True); (b / "half.json").write_text("x")
if slow:
    g = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])   # anvil·워커 자리의 손자
    (d / "grandchild.txt").write_text(str(g.pid)); time.sleep(120)
(b / "half.json").unlink(); (b / "manifest.json").write_text('{"summary": {"functions": 1, "cases": 1}}'); b.rename(d / "cases" / n)
'''
DRIVER = '''import importlib.util, json, pathlib, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
d = pathlib.Path(sys.argv[1]); s = importlib.util.spec_from_file_location("f", sys.argv[2]); F = importlib.util.module_from_spec(s); s.loader.exec_module(F)
slow = sys.argv[3]
def g(run, n, c): (d / "cases").mkdir(exist_ok=True); return subprocess.run([sys.executable, str(d / "child.py"), str(d), n, "1" if n == slow else "0"]).returncode
def e(run, n, c):
    with open(run.ex / f"full_v1_{n}.jsonl", "w") as f:
        f.write(json.dumps({"case_id": n, "H": {"a": {"ok": True, "reason": None}}, "harness_version": {}}) + "\\n"); f.flush()
        if n == slow: f.write('{"case_id": "ha'); f.flush(); import time; time.sleep(120)
    return 0
sys.exit(F.Run(d, d / "ex", g, e, 0).stage(sys.argv[4], "X"))
'''


def simtest():
    """가짜 묶음 세 개를 실제 프로세스로 돌리다 둘째에서 끊고 다시 부른다. 순회·done·이어 돌리기는 진짜 full_run.Run 이다."""
    import hashlib
    d = pathlib.Path(tempfile.mkdtemp(prefix="stopsim_")); (d / "ex").mkdir(); res = {}
    cs = []
    for n in ("c01", "c02", "c03"):
        (d / f"{n}.defs.txt").write_bytes(b"a\n"); cs.append({"name": n, "n": 1, "defs_sha256": hashlib.sha256(b"a\n").hexdigest()})
    (d / "chunks.json").write_text(json.dumps({"chunks": cs})); (d / "child.py").write_text(CHILD, encoding="utf-8"); (d / "driver.py").write_text(DRIVER, encoding="utf-8")
    fr = HERE.parent / "B-2026-12-15-82" / "full_run.py"
    by = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])          # 상관없는 python — 살아 있어야 한다
    m = lambda c: str(d / "driver.py") in c
    run = lambda slow, st: subprocess.Popen([sys.executable, str(d / "driver.py"), str(d), str(fr), slow, st], stdout=subprocess.DEVNULL)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    run("c02", "gen")
    for _ in range(60):
        if (d / "grandchild.txt").exists(): break
        time.sleep(0.5)
    h = sha(d / "state/c01.gen.done.json"), sha(d / "cases/c01/manifest.json")
    got, left = kill(m); g = int((d / "grandchild.txt").read_text())
    res["1 생성: 나무가 손자까지 다 끝남"] = not left and g in got and g not in procs()
    res["2 상관없는 python 은 그대로"] = by.poll() is None
    res["3 끝난 묶음은 그대로, 끊긴 묶음은 done 없음"] = h == (sha(d / "state/c01.gen.done.json"), sha(d / "cases/c01/manifest.json")) and not (d / "state/c02.gen.done.json").exists() and (d / "cases/c02.building").exists()
    rc = run("-", "gen").wait()
    res["4 다시 부르면 c02 부터 깨끗이"] = rc == 0 and not (d / "cases/c02.building").exists() and not (d / "cases/c02/half.json").exists() and h[1] == sha(d / "cases/c01/manifest.json") and (d / "state/progress.log").read_text(encoding="utf-8").count("c01 건너뜀") == 1
    run("c02", "exec")
    for _ in range(60):
        p = d / "ex/full_v1_c02.jsonl"
        if p.exists() and b'"ha' in p.read_bytes(): break
        time.sleep(0.5)
    h = sha(d / "ex/full_v1_c01.jsonl"); _, left = kill(m); half = (d / "ex/full_v1_c02.jsonl").read_bytes()
    rc = run("-", "exec").wait(); new = (d / "ex/full_v1_c02.jsonl").read_bytes()
    res["5 기준 실행: 쓰다 만 jsonl 을 새로 씀"] = not left and half.endswith(b'"ha') and rc == 0 and len(new.splitlines()) == 1 and json.loads(new) and h == sha(d / "ex/full_v1_c01.jsonl")
    by.kill(); shutil.rmtree(d, ignore_errors=True); print(json.dumps(res, ensure_ascii=False, indent=1)); return 0 if all(res.values()) else 1


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8")
    c = sys.argv[1] if len(sys.argv) == 2 else sys.exit(__doc__)
    M = lambda x: bool(PAT.search(x))
    if c == "simtest": sys.exit(simtest())
    if c == "show":
        for i, p in sorted(tree(procs(), M).items(), key=lambda x: x[1]["T"] or 0): print(i, p["Name"], (p["CommandLine"] or "")[-110:])
    elif c == "kill":
        got, left = kill(M); print(f"끝낸 프로세스 {len(got)}, 남은 것 {left}"); sys.exit(1 if left else 0)
    else: sys.exit(__doc__)
