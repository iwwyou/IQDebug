"""B-2026-12-15-76 확인 묶음 confirm_v1 생성 전 점검(엔진 실행 없음).
usage(저장소 뿌리): .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-76/pre_gen_confirm.py --commit <HEAD 전체>
- gen_sweep 의 _git_check(HEAD 일치·엔진·생성기 폐포 dirty 0)·_deps_check(엔진 지문, 415) 를 그대로 부른다(튜닝 pre_gen 과 같음).
- 고정 판(27-45 (라), 사용자 결정 "확인 묶음 먼저 (추천)" — 튜닝 tv11–tv13 과 같은 도구)이 맞는지 본다:
  생성기 base_point d2-b.20·gen_cases d2-a.17, 엔진 지문 f1edb4b7d4a1…, 하네스 case_v2 5fc09049b65e…,
  도구 기준 커밋 b231041 과 HEAD 사이에 엔진 폴더·engine_api·생성기 폐포·하네스 .py 의 차이 0.
- confirm_v1.json(봉인)·sealed/confirm_v1.defs.txt sha256 이 B-2026-12-15-76 값과 같은지, defs 150 줄·LF 인지, 출력 폴더가 아직 없는지 본다.
- 정의 id·확인 묶음 seed 는 출력하지 않는다. 하나라도 어긋나면 exit 1.
"""
import argparse, hashlib, json, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "evaluation" / "baselines" / "sweep"))
import gen_sweep as G  # noqa: E402

EXP = {"evaluation/baselines/sealed/confirm_v1.json": "3f5a66bc93ea19af80eec90889212a51af26a0e94d9c6aabeb959daf00ee2cb6",
       "evaluation/baselines/sealed/confirm_v1.defs.txt": "d0d939775f268424916a168fd0143a5a39f5d4c40f5c5ad394ccf4f5f1afb388"}
OUT = "evaluation/baselines/confirm/cases_confirm_v1"
FIXED = {"base_point.py_VERSION": "d2-b.20", "gen_cases.py_VERSION": "d2-a.17",
         "engine_fingerprint": "f1edb4b7d4a139f631d3e55949a9ae440e88d0533a0b25b953967a2e4de442fb",
         "case_v2.py": "5fc09049b65eee9d54c7f41bc2067908f53f53694b1fa59de046dab1ad13864b",
         "tool_base_commit": "b2310419a111ccfb4e5ccf86d7117c7c691cb6bc"}
HARN = ["evaluation/baselines/harness/" + f for f in
        ("case_v2.py", "common.py", "exec_record.py", "inject_v2.py", "run_exec_v2.py", "stop_causes.py")]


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
    b = (ROOT / "evaluation/baselines/sealed/confirm_v1.defs.txt").read_bytes()
    rep["defs_lines"] = len([x for x in b.decode("utf-8").splitlines() if x.strip()])
    if b"\r" in b or rep["defs_lines"] != 150:
        errs.append("defs: CR 있음 또는 150 줄 아님")
    for p in (OUT, OUT + ".gen.log", OUT + ".gen.start", OUT + ".gen.end"):
        if (ROOT / p).exists():
            errs.append(f"{p} 가 이미 있다")
    for f in ("base_point.py", "gen_cases.py"):
        m = re.search(r'^VERSION\s*=\s*"([^"]+)"', (G.DS / f).read_text(encoding="utf-8"), re.M)
        rep[f"{f}_VERSION"] = m.group(1) if m else None
        if rep[f"{f}_VERSION"] != FIXED[f"{f}_VERSION"]:
            errs.append(f"{f} VERSION {rep[f'{f}_VERSION']} != 고정 {FIXED[f'{f}_VERSION']}")
    h = hashlib.sha256((ROOT / HARN[0]).read_bytes()).hexdigest()
    rep["case_v2.py"] = h[:12]
    if h != FIXED["case_v2.py"]:
        errs.append(f"case_v2 {h[:12]} != 고정 {FIXED['case_v2.py'][:12]}")
    clo = []
    try:
        clo = G._gen_closure()
        g = G._git_check(a.commit, clo)
        rep["git"] = {"head": g["head"], "paths_checked": len(g["paths_checked"]), "dirty": g["dirty"]}
    except SystemExit as e:
        errs.append(f"_git_check: {e}")
    paths = list(G.ENGINE_PATHS) + [p.relative_to(ROOT).as_posix() for p in clo] + HARN
    paths = sorted(set(paths))
    r = subprocess.run(["git", "diff", "--name-only", FIXED["tool_base_commit"], "HEAD", "--", *paths],
                       cwd=str(ROOT), capture_output=True, text=True)
    changed = [x for x in r.stdout.splitlines() if x.strip()]
    rep["tool_diff_vs_b231041"] = {"paths_checked": len(paths), "changed": changed, "rc": r.returncode}
    if r.returncode != 0 or changed:
        errs.append(f"도구 기준 커밋 b231041 과 다른 도구 파일: {changed[:10]} (rc {r.returncode})")
    try:
        rep["deps"] = G._deps_check()
        if rep["deps"]["engine_fingerprint"] != FIXED["engine_fingerprint"]:
            errs.append(f"엔진 지문 {rep['deps']['engine_fingerprint'][:12]} != 고정 {FIXED['engine_fingerprint'][:12]}")
    except SystemExit as e:
        errs.append(f"_deps_check: {e}")
    rep["errors"] = errs
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
