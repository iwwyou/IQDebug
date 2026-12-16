"""B-2026-12-15-69 tuning_v12 생성 전 점검(엔진 실행 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-69/pre_gen.py --commit <HEAD 전체>
- gen_sweep 의 _git_check(HEAD 일치·엔진·생성기 폐포 dirty 0)·_deps_check(엔진 지문, 415) 를 그대로 부른다.
- tuning_v12.json·defs sha256 이 B-2026-12-15-69 에서 만든 값과 같은지, defs 줄 수 150·LF 인지, 출력 폴더가 아직 없는지 본다.
- base_point·gen_cases VERSION 을 남긴다. 하나라도 어긋나면 exit 1.
"""
import argparse, hashlib, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "evaluation" / "baselines" / "sweep"))
import gen_sweep as G  # noqa: E402

EXP = {"evaluation/baselines/tuning/tuning_v12.json": "2af63d13ba2ead741508fdd4bc14e96be38621ca22976c57880925d410259bde",
       "evaluation/baselines/tuning/tuning_v12.defs.txt": "d46d9ef883ec318718c7aa24f12825ea7aab72317b01e1a4a743d8f0011b5893"}
OUT = "evaluation/baselines/tuning/cases_tuning_v12"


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
    b = (ROOT / "evaluation/baselines/tuning/tuning_v12.defs.txt").read_bytes()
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
