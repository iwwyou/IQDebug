# -*- coding: utf-8 -*-
"""준비 작업을 처음부터 표까지 명령 하나로 만든다(정의 baselines/PREPARATION_DEFINITION.md 7 절).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/prep/make.py --out DIR [--work DIR] [--list 파일] [--deep 파일]
  --list  셀 타깃(기본 415 타깃 모두).   --deep  그 가운데 점검을 더 하는 타깃(고른 W2 명령 목록을 명령 그대로 실행, 모든 길을 해 본 것과 견줌)
  차례: --deep 의 타깃 → 나머지 → table.py → DIR/table/meta.json(도구의 판과 입력의 해시). 멈췄다가 같은 명령으로 이으면 끝난 타깃은 건너뛴다. 종료 코드 2 = 메모리나 STOP 으로 멈춤.
  메모리 감시(B-2026-12-15-297): 도는 동안 0.5 초마다 빈 물리·빈 커밋 가운데 작은 쪽을 본다. 2 GB 밑이면 이 프로그램이 띄운 run.py·table.py 와 그 아래 프로세스(anvil·forge·node 등)만
  끄고(taskkill /T), 남은 프로세스와 결과의 .tmp 가 없는지 본 뒤 끝 코드 2 로 끝낸다. 끊긴 타깃은 이을 때 처음부터 다시 한다(그 타깃의 files/·작업 폴더를 시작할 때 지움).
  DIR/MEM 파일에 수를 적으면 그 수(GB)를 기준으로 쓴다(시험용. 지우면 2).
내려받아야 하는 것(저장소에는 올리지 않음): Foundry 1.9.0(baselines/forge/install.ps1), forge-std 1.16.2(baselines/playground/forge/lib, forge install foundry-rs/forge-std@v1.16.2)와 1.13.0(github.com/foundry-rs/forge-std 태그 v1.13.0 → baselines/forge/forge-std-1.13.0/),
  Hardhat 3.21.1(baselines/harness/work/node_modules, npm install hardhat@3.21.1), solc(evaluation/solc, build_deps 가 쓰는 것과 같은 실행 파일), Git Bash."""
import collections, ctypes, glob, hashlib, json, os, pathlib, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
B = HERE.parent
E = B.parent
os.environ.setdefault("IQDEBUG_SOLC_DIR", str(E / "solc"))
os.environ["PYTHONIOENCODING"] = "utf-8"
h = lambda b: hashlib.sha256(b).hexdigest()
LIMIT = 2.0


def free():
    """(빈 물리, 빈 커밋) GB. run.py 의 free 와 같다."""
    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in "abcdefg"]
    s = S(n=ctypes.sizeof(S))
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.b / 2 ** 30, s.d / 2 ** 30


def procs():
    """{pid: (부모 pid, 이름)} — 이 컴퓨터의 프로세스 목록."""
    q = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name | ConvertTo-Json -Compress"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {x["ProcessId"]: (x["ParentProcessId"], x["Name"]) for x in json.loads(q.stdout)}


def ptree(root, ps):
    """root 와 그 아래 프로세스 [(pid, 이름)]."""
    kids = collections.defaultdict(list)
    for pid, (pp, _) in ps.items():
        kids[pp].append(pid)
    out, todo = [], [root]
    while todo:
        x = todo.pop()
        if x in ps:
            out.append((x, ps[x][1]))
        todo += [k for k in kids[x] if k != x]
    return out


def watched(cmd, out):
    """cmd 를 돌리며 메모리를 본다. 기준 밑이면 그 프로세스 나무만 끄고 끝 코드 2 로 끝낸다."""
    p = subprocess.Popen(cmd)
    while p.poll() is None:
        m = out / "MEM"
        lim = float(m.read_text().strip()) if m.exists() else LIMIT
        f = free()
        if min(f) < lim:
            mine = ptree(p.pid, procs())                 # 끄기 바로 앞의 이 프로그램이 띄운 나무
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
            p.wait()
            time.sleep(2)
            now = procs()
            left = [(x, n) for x, n in mine if x in now and now[x][1] == n]
            tmp = sorted(out.glob("*.tmp"))
            for t in tmp:
                t.unlink()
            print(f"멈춤(메모리): 빈 물리 {f[0]:.2f}, 빈 커밋 {f[1]:.2f} GB, 기준 {lim} GB. 끈 프로세스 {len(mine)} {dict(collections.Counter(n for _, n in mine))}, "
                  f"남은 것 {len(left)} {dict(collections.Counter(n for _, n in left))}, 지운 .tmp {len(tmp)}", flush=True)
            sys.exit(2 if not left else 3)
        time.sleep(0.5)
    return p.returncode


def tree(files):
    """파일들의 이름과 내용의 해시 하나."""
    x = hashlib.sha256()
    for f in sorted(files):
        x.update(pathlib.Path(f).relative_to(E).as_posix().encode() + b"\0" + h(pathlib.Path(f).read_bytes()).encode())
    return x.hexdigest()[:16]


def main():
    a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
    out = pathlib.Path(a["--out"]).absolute()
    read = lambda f: [l.strip() for l in open(f, encoding="utf-8") if l.strip()]
    tids = read(a["--list"]) if "--list" in a else sorted({pathlib.Path(f).parent.name for f in glob.glob(str(B / "full/cases/c[0-9][0-9]/*/*.json"))})
    deep = [t for t in read(a["--deep"]) if t in tids] if "--deep" in a else []
    out.mkdir(parents=True, exist_ok=True)
    for name, ts, more in (("deep", deep, ["--w2cmd", "--all"]), ("rest", [t for t in tids if t not in deep], [])):
        if ts:
            (out / f"{name}.txt").write_text("\n".join(ts) + "\n", encoding="utf-8", newline="\n")
            q = watched([sys.executable, str(HERE / "run.py"), "--w2", "--w3b", *more, "--out", str(out), *(["--work", a["--work"]] if "--work" in a else []), "--list", str(out / f"{name}.txt")], out)
            if q:
                sys.exit(q)
    q = watched([sys.executable, str(HERE / "table.py"), str(out)], out)
    if q:
        sys.exit(q)
    ver = lambda *c: subprocess.run(c, capture_output=True, text=True, encoding="utf-8").stdout.split("\n")[0].strip()
    F = B / "forge/bin"
    solcs = sorted({json.loads(open(out / f"{t}.jsonl", encoding="utf-8").readline())["solc"] for t in tids})
    meta = {"타깃": len(tids), "도구": {**{n: ver(str(F / f"{n}.exe"), "--version") for n in ("forge", "cast", "anvil")}, "node": ver("node", "--version"),
                                    "hardhat": json.loads((B / "harness/work/node_modules/hardhat/package.json").read_text(encoding="utf-8"))["version"], "python": sys.version.split()[0]},
            "실행 파일의 해시": {n: h((F / f"{n}.exe").read_bytes())[:16] for n in ("forge", "cast", "anvil")}, "solc": {v: h((E / f"solc/solc-{v}.exe").read_bytes())[:16] for v in solcs},
            "forge-std": {"1.16.2": tree(glob.glob(str(B / "playground/forge/lib/forge-std/src/**/*.sol"), recursive=True)), "1.13.0": tree(glob.glob(str(B / "forge/forge-std-1.13.0/forge-std-1.13.0/src/**/*.sol"), recursive=True))},
            "케이스": tree(glob.glob(str(B / "full/cases/c[0-9][0-9]/*/*.json"))), "기준 실행의 기록": tree(glob.glob(str(B / "harness/results/exec/full_v1_c[0-9][0-9].jsonl"))), "기준 실행의 계획": tree(glob.glob(str(B / "harness/results/exec/full_v1_c[0-9][0-9].plans/*.json"))),
            "정규화한 소스": tree(f for f in glob.glob(str(E / "Dataset/norm_sources/**/*"), recursive=True) if os.path.isfile(f)), "정의 문서": h((B / "PREPARATION_DEFINITION.md").read_bytes())[:12],
            "결과(함수마다의 표)": h((out / "table/functions.jsonl").read_bytes())[:16], "만든 파일": hashlib.sha256("".join(f"{p.relative_to(out).as_posix()} {h(p.read_bytes())}\n" for p in sorted((out / "files").rglob("*")) if p.is_file() and p.parent.name in set(tids)).encode()).hexdigest()[:16]}
    (out / "table/meta.json").write_bytes((json.dumps(meta, ensure_ascii=False, indent=1) + "\n").encode())
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
