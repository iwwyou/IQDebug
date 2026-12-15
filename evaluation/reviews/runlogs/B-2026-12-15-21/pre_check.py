"""B-2026-12-15-21 정적 슬롯 점검 재sweep 사전 점검(엔진 실행 없음, 파일·git 만 읽음).

usage (저장소 뿌리에서):
  .venv/Scripts/python.exe evaluation/reviews/runlogs/B-2026-12-15-21/pre_check.py --out <재sweep 출력 json> [--commit <HEAD 앞자리>]

멈추는 경우(exit 1):
  - --out 이 이미 있다(slot_audit 도 멈추지만 미리 알린다)
  - --commit 이 HEAD 와 다르다
  - 엔진 경로·slot_audit 폐포 .py 가 git 추적 밖이거나 커밋되지 않은 변경이 있다
  - deps 빌드 중 지금 엔진 지문과 어긋나거나 읽지 못한 것이 있다(StaleBuild)
출력: JSON 한 덩이(HEAD, slot_audit sha·AUDIT_VERSION, 폐포 파일 sha, 엔진 지문, deps 타깃 수).
"""
import argparse, ast, hashlib, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[4]
DS = ROOT / "evaluation" / "Dataset"
ENGINE_PATHS = ("Parser", "Analyzer", "Interpreter", "Domain", "Utils", "Dependencies", "engine_api.py")
MODULE_DIRS = (DS, ROOT, ROOT / "temp")          # slot_audit 가 sys.path 에 넣는 곳(DS·뿌리) + f0_measure 의 temp


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*a):
    return subprocess.run(["git", *a], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout.strip()


def closure(start):
    """start 에서 import 를 따라간 .py(MODULE_DIRS 의 <이름>.py 로 풀리는 것만). 엔진 패키지는 ENGINE_PATHS 가 덮는다."""
    seen, todo = [], [start]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.append(p)
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = []
            if isinstance(n, ast.Import):
                names = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names = [n.module]
            for nm in names:
                head = nm.split(".")[0]
                hits = [d / f"{head}.py" for d in MODULE_DIRS if (d / f"{head}.py").is_file()]
                if len(hits) > 1:
                    raise SystemExit(f"import {head} 가 둘 이상으로 풀린다: {hits}")
                if hits:
                    rel = hits[0].relative_to(ROOT).as_posix()
                    if rel not in ENGINE_PATHS:
                        todo.append(hits[0])
    return sorted(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--commit")
    a = ap.parse_args()
    errs = []
    out = (ROOT / a.out) if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out)
    if out.exists():
        errs.append(f"--out {a.out} 이 이미 있다")
    head = git("rev-parse", "HEAD")
    if a.commit and not head.startswith(a.commit.lower()):
        errs.append(f"--commit {a.commit} 이 HEAD {head} 와 다르다")
    sa = DS / "slot_audit.py"
    m = re.search(r'^AUDIT_VERSION\s*=\s*"([^"]+)"', sa.read_text(encoding="utf-8"), re.M)
    clo = closure(sa)
    rels = [p.relative_to(ROOT).as_posix() for p in clo]
    paths = list(ENGINE_PATHS) + [r for r in rels if r not in ENGINE_PATHS]
    untracked = [r for r in paths if not git("ls-files", "--", r)]
    if untracked:
        errs.append("git 추적 밖: " + ", ".join(untracked))
    dirty = [l for l in git("status", "--porcelain", "--untracked-files=all", "--", *paths).splitlines() if l.strip()]
    if dirty:
        errs.append("커밋되지 않은 변경: " + "; ".join(dirty[:20]))
    sys.path.insert(0, str(ROOT))
    from Dependencies import registry
    fp = registry.engine_fingerprint()
    stale, missing, n = [], [], 0
    for root in sorted((DS / "deps").iterdir()):
        if not root.is_dir():
            continue
        n += 1
        try:
            registry.current_build(root)
        except registry.StaleBuild:
            stale.append(root.name)
        except Exception as ex:                       # noqa: BLE001 — 빌드 없음도 전제 실패
            missing.append(f"{root.name}: {type(ex).__name__}")
    if stale or missing:
        errs.append(f"deps: 지문 {fp[:12]} 과 어긋남 {len(stale)}, 읽지 못함 {len(missing)} — " + ", ".join((stale + missing)[:10]))
    rep = {"head": head, "slot_audit_sha256": sha(sa), "audit_version": m.group(1) if m else None,
           "closure": {r: sha(ROOT / r)[:12] for r in rels}, "engine_api_sha256": sha(ROOT / "engine_api.py"),
           "engine_fingerprint": fp, "deps_targets": n, "deps_stale": len(stale), "deps_missing": len(missing),
           "out": a.out, "errors": errs}
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
