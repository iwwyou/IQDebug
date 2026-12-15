"""B-2026-12-15-30 tuning_v5 생성 전 점검(엔진 실행 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-30/pre_gen.py --commit <HEAD 전체>
- gen_sweep 의 _git_check(HEAD 일치·엔진·생성기 폐포 dirty 0)·_deps_check(엔진 지문, 415) 를 그대로 부른다.
- tuning_v5.json·defs sha256 이 B-2026-12-15-18 과 같은지, defs 줄 수 150·LF 인지, 출력 폴더가 아직 없는지 본다.
- base_point·gen_cases VERSION 을 남긴다. 하나라도 어긋나면 exit 1.
"""
import argparse, hashlib, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "evaluation" / "baselines" / "sweep"))
import gen_sweep as G  # noqa: E402

EXP = {"evaluation/baselines/tuning/tuning_v5.json": "52c016adad4b21904a1aff7feed6c341f9e08d04b2656d5503b3d4d78d3fe16d",
       "evaluation/baselines/tuning/tuning_v5.defs.txt": "657a47749fe3920e5b5aa185d401a420cc9714ff8274e5403a03d0b71e6191c4"}
OUT = "evaluation/baselines/tuning/cases_tuning_v5"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", required=True)
    a = ap.parse_args()
    errs, rep = [], {}
    for rel, h in EXP.items():
        got = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        rep[rel] = got[:12]
        if got != h:
            errs.append(f"{rel} sha {got[:12]} != {h[:12]}")
    b = (ROOT / "evaluation/baselines/tuning/tuning_v5.defs.txt").read_bytes()
    rep["defs_lines"] = len([x for x in b.decode("utf-8").splitlines() if x.strip()])
    if b"\r" in b or rep["defs_lines"] != 150:
        errs.append("defs: CR 있음 또는 150 줄 아님")
    for p in (OUT, OUT + ".gen.log", OUT + ".gen.start", OUT + ".gen.end"):
        if (ROOT / p).exists():
            errs.append(f"{p} 가 이미 있다")
    for f in ("base_point.py", "gen_cases.py"):
        m = re.search(r'^VERSION\s*=\s*"([^"]+)"', (G.DS / f).read_text(encoding="utf-8"), re.M)
        rep[f"{f}_VERSION"] = m.group(1) if m else None
    try:
        clo = G._gen_closure()
        g = G._git_check(a.commit, clo)
        rep["git"] = {"head": g["head"], "paths_checked": len(g["paths_checked"]), "dirty": g["dirty"]}
    except SystemExit as e:
        errs.append(f"_git_check: {e}")
    try:
        rep["deps"] = G._deps_check()
    except SystemExit as e:
        errs.append(f"_deps_check: {e}")
    rep["errors"] = errs
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
