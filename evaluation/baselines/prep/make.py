# -*- coding: utf-8 -*-
"""준비 작업을 처음부터 표까지 명령 하나로 만든다(정의 baselines/PREPARATION_DEFINITION.md 7 절).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/prep/make.py --out DIR [--work DIR] [--list 파일] [--deep 파일]
  --list  셀 타깃(기본 415 타깃 모두).   --deep  그 가운데 점검을 더 하는 타깃(고른 W2 명령 목록을 명령 그대로 실행, 모든 길을 해 본 것과 견줌)
  차례: --deep 의 타깃 → 나머지 → table.py → DIR/table/meta.json(도구의 판과 입력의 해시). 멈췄다가 같은 명령으로 이으면 끝난 타깃은 건너뛴다. 종료 코드 2 = 메모리나 STOP 으로 멈춤.
내려받아야 하는 것(저장소에는 올리지 않음): Foundry 1.9.0(baselines/forge/install.ps1), forge-std 1.16.2(baselines/playground/forge/lib, forge install foundry-rs/forge-std@v1.16.2)와 1.13.0(github.com/foundry-rs/forge-std 태그 v1.13.0 → baselines/forge/forge-std-1.13.0/),
  Hardhat 3.21.1(baselines/harness/work/node_modules, npm install hardhat@3.21.1), solc(evaluation/solc, build_deps 가 쓰는 것과 같은 실행 파일), Git Bash."""
import glob, hashlib, json, os, pathlib, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
B = HERE.parent
E = B.parent
os.environ.setdefault("IQDEBUG_SOLC_DIR", str(E / "solc"))
os.environ["PYTHONIOENCODING"] = "utf-8"
h = lambda b: hashlib.sha256(b).hexdigest()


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
            q = subprocess.run([sys.executable, str(HERE / "run.py"), "--w2", "--w3b", *more, "--out", str(out), *(["--work", a["--work"]] if "--work" in a else []), "--list", str(out / f"{name}.txt")])
            if q.returncode:
                sys.exit(q.returncode)
    q = subprocess.run([sys.executable, str(HERE / "table.py"), str(out)])
    if q.returncode:
        sys.exit(q.returncode)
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
