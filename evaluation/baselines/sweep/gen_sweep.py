"""생성 전수 점검 감싸개 (baseline 세션, 2026-12-12 확정 — LOG_baseline B-2026-12-12-70·71·72).

생성기(evaluation/Dataset/gen_cases.py)를 고치지 않고 그대로 부른다. 확인 묶음을 뺀 목록으로 돌리고,
목록·출력 폴더는 봉인 위치에 둔다(여집합으로 확인 묶음이 드러나므로 구현 세션은 읽지 않는다).

부명령
  run      전제(deps 엔진 지문) 확인 → gen_cases.py --boundary 실행. <out>.meta.json · <out>.log(첫 줄 meta:) 를 남긴다.
  report   실패 보고(구현 세션에 넘길 것)만 따로 쓴다. 성공 함수 목록은 쓰지 않는다.
  compare  이전 판과 비교: 케이스 내용 바뀜 / completeness·unsupported_reason 바뀜 / 빈칸 사유 바뀜 / 새로 생김·없어짐.

전제 실패(지문 불일치 등)는 멈춘다 — 옛 빌드로 돌리지 않는다.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
DS = ROOT / "evaluation" / "Dataset"
PY = ROOT / ".venv" / "Scripts" / "python.exe"
GEN_FILES = ("gen_cases.py", "make_cases.py", "base_point.py", "ast_conds.py", "storage_paths.py", "f0_measure.py",
             "z3_ast.py")   # z3_ast.py: d2-b.10 z3 단계(B-2026-12-14-05 에서 더함)
# (B-2026-12-14-09) GEN_FILES 는 폐포의 뿌리다. 기록·확인 대상은 _gen_closure() 가 import 를 따라 정한다 —
# 손 목록은 z3_plan.py 등 4 개를 빠뜨렸다(B-2026-12-14-06).
# 커밋·작업 트리 일치 확인 대상(B-2026-12-14-05): 엔진 경로 + 생성기 폐포
ENGINE_PATHS = ("Parser", "Analyzer", "Interpreter", "Domain", "Utils", "Dependencies", "engine_api.py")
# 생성기 모듈이 sys.path 에 넣는 폴더(gen_cases·make_cases: Dataset·저장소 뿌리, f0_measure: 뿌리·Dataset·temp,
# compile_survey: Dataset·DAppSCAN). import 이름은 이 폴더들에서 찾는다.
MODULE_DIRS = (DS, ROOT, ROOT / "temp", ROOT / "evaluation" / "DAppSCAN")
LABEL = "확인 묶음 제외 집합"
SEALED = ROOT / "evaluation" / "baselines" / "sealed"
BAD_ENGINE_CHECK = {"engine_error", "diagnostic_error", "func_timeout", "memory_cap", "target_timeout", "timeout", "worker_error"}
SLOW_S = 60


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _version(name: str) -> str:
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', (DS / name).read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit(f"{name}: VERSION 문자열을 찾지 못했다")
    return m.group(1)


def _deps_check() -> dict:
    """모든 deps/<tid> 의 현재 빌드가 지금 엔진 지문으로 만들어졌는지. 하나라도 어긋나면 멈춘다."""
    sys.path.insert(0, str(ROOT))
    from Dependencies import registry
    fp = registry.engine_fingerprint()
    stale, missing = [], []
    for root in sorted((DS / "deps").iterdir()):
        if not root.is_dir():
            continue
        try:
            registry.current_build(root)
        except registry.StaleBuild:
            stale.append(root.name)
        except Exception as ex:                                   # noqa: BLE001 — 빌드 없음도 전제 실패로 알린다
            missing.append(f"{root.name}: {type(ex).__name__}: {str(ex)[:80]}")
    if stale or missing:
        raise SystemExit(f"deps 전제 실패 — 엔진 지문 {fp[:12]} 과 어긋난 빌드 {len(stale)} 개, 읽지 못한 빌드 {len(missing)} 개\n"
                         + "\n".join(stale[:20] + missing[:20]))
    return {"engine_fingerprint": fp, "targets_checked": sum(1 for p in (DS / "deps").iterdir() if p.is_dir())}


def _gen_closure() -> list[pathlib.Path]:
    """(B-2026-12-14-09) GEN_FILES 에서 시작해 import 문(함수 안 import 포함)을 따라간 .py 파일(정렬된 절대 경로).
    - 이름의 첫 마디가 MODULE_DIRS 의 `<이름>.py` 하나로 풀리면 그 파일을 넣고 다시 따라간다.
    - 폴더(패키지)로 풀리면 ENGINE_PATHS 안이어야 한다 — 엔진 쪽은 deps 지문과 디렉터리 단위 _git_check 가 덮는다. 밖이면 멈춘다.
    - 둘 이상으로 풀리면(파일 둘, 파일과 폴더) 어느 것이 실릴지 sys.path 순서에 달리므로 멈춘다.
    - 어디에도 없으면 표준·외부 라이브러리다. 상대 import 는 다루지 않으므로 멈춘다.
    하위 프로세스는 모두 자기 파일(`__file__ --worker`)을 다시 부르므로 import 폐포가 실행 코드 전체다."""
    todo, seen = [DS / f for f in GEN_FILES], set()
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"), filename=str(p))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    raise SystemExit(f"{p.relative_to(ROOT)}:{node.lineno}: 상대 import 는 폐포 계산이 다루지 않는다")
                names = [node.module]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                hits = [d / f"{top}.py" for d in MODULE_DIRS if (d / f"{top}.py").is_file()] \
                    + [d / top for d in MODULE_DIRS if (d / top).is_dir()]
                if not hits:
                    continue
                if len(hits) > 1:
                    raise SystemExit(f"{p.relative_to(ROOT)}:{node.lineno}: import {name} 이 여러 곳으로 풀린다: "
                                     + ", ".join(h.relative_to(ROOT).as_posix() for h in hits))
                h = hits[0]
                if h.is_dir():
                    if h.relative_to(ROOT).as_posix() not in ENGINE_PATHS:
                        raise SystemExit(f"{p.relative_to(ROOT)}:{node.lineno}: import {name} 이 ENGINE_PATHS 밖 패키지 {h.relative_to(ROOT)} 로 풀린다")
                    continue
                todo.append(h)
    return sorted(seen, key=lambda x: x.relative_to(ROOT).as_posix())


def _git_check(commit: str, closure: list[pathlib.Path]) -> dict:
    """(B-2026-12-14-05) --commit 이 지금 HEAD 이고, 엔진 경로·생성기 폐포 파일에 커밋되지 않은 변경(추적·미추적)이 없는지.
    어긋나면 멈춘다 — 케이스의 engine_commit 이 실제로 돈 코드와 다르게 남지 않게 한다.
    (B-2026-12-14-09) 생성기 파일은 손 목록 대신 _gen_closure() 결과를 쓴다."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True, check=True).stdout.strip()
    head = git("rev-parse", "HEAD")
    if not head.startswith(commit.lower()):
        raise SystemExit(f"--commit {commit} 이 HEAD {head} 와 다르다")
    paths = list(ENGINE_PATHS) + [r for r in (p.relative_to(ROOT).as_posix() for p in closure) if r not in ENGINE_PATHS]
    untracked = [r for r in paths if not git("ls-files", "--", r)]
    if untracked:
        raise SystemExit("엔진·생성기 경로 중 git 이 추적하지 않는 것이 있다(커밋과 대조할 수 없다):\n  " + "\n  ".join(untracked))
    dirty = [l for l in git("status", "--porcelain", "--untracked-files=all", "--", *paths).splitlines() if l.strip()]
    if dirty:
        raise SystemExit("엔진·생성기 경로에 커밋되지 않은 변경이 있다:\n  " + "\n  ".join(dirty[:20]))
    return {"head": head, "paths_checked": paths, "dirty": []}


def _z3_version() -> str | None:
    r = subprocess.run([str(PY), "-c", "import z3; print(z3.get_version_string())"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def cmd_run(a) -> None:
    out = pathlib.Path(a.out).resolve()
    defs = pathlib.Path(a.defs).resolve()
    if out.exists():
        raise SystemExit(f"출력 폴더가 이미 있다: {out} — 판마다 새 폴더를 쓴다")
    # 목록·출력(그리고 gen_cases 가 옆에 만드는 <out>.building·<out>.old)은 봉인 폴더 안에 있어야 한다(.gitignore 됨)
    for what, path in (("--defs", defs), ("--out", out)):
        if SEALED not in path.parents:
            raise SystemExit(f"{what} 는 봉인 폴더 {SEALED} 안쪽이어야 한다: {path}")
    n_defs = sum(1 for x in defs.read_text(encoding="utf-8").splitlines() if x.strip())
    closure = _gen_closure()
    git_info = _git_check(a.commit, closure)
    deps = _deps_check()
    cmd = [str(PY), "-u", str(DS / "gen_cases.py"), "--boundary", "--defs", str(defs), "--out", str(out),
           "--commit", a.commit, "--timeout", str(a.target_timeout)]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", IQDEBUG_SOLC_DIR=str(ROOT / "evaluation" / "solc"),
               IQDEBUG_GEN_FUNC_TIMEOUT=str(a.func_timeout))
    meta = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "argv": sys.argv, "command": cmd,
            "env": {k: env[k] for k in ("PYTHONIOENCODING", "IQDEBUG_SOLC_DIR", "IQDEBUG_GEN_FUNC_TIMEOUT")},
            "commit": a.commit, "func_timeout_s": a.func_timeout, "target_timeout_s": a.target_timeout,
            "defs_sha256": _sha(defs), "n_defs": n_defs, "population_label": LABEL,
            "generator_files_sha256": {f: _sha(DS / f) for f in GEN_FILES},
            # (B-2026-12-14-09) 생성기 import 폐포 전체(저장소 상대 경로) — 위 뿌리 7 개를 포함한다
            "generator_closure_sha256": {p.relative_to(ROOT).as_posix(): _sha(p) for p in closure},
            "version": {"gen_cases": _version("gen_cases.py"), "base_point": _version("base_point.py")},
            "deps": deps, "python": sys.version.split()[0], "git": git_info, "z3": _z3_version()}
    log = out.with_name(out.name + ".log")
    mpath = out.with_name(out.name + ".meta.json")
    mpath.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    t0 = time.perf_counter()
    with log.open("w", encoding="utf-8") as lf:
        lf.write("meta: " + json.dumps(meta, ensure_ascii=False) + "\n")
        lf.flush()
        rc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT).returncode
    meta.update({"ended": time.strftime("%Y-%m-%dT%H:%M:%S"), "wall_s": round(time.perf_counter() - t0, 1), "returncode": rc})
    mpath.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("wall_s", "returncode", "n_defs")}, ensure_ascii=False))
    if rc != 0:
        raise SystemExit(f"gen_cases.py 종료 코드 {rc} — {log}")


def _load(out: pathlib.Path):
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    rows = [json.loads(x) for x in (out / "_validate" / "rows.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    crows = [json.loads(x) for x in (out / "_validate" / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return man, rows, crows


def _case_def(out: pathlib.Path, man: dict) -> dict:
    """case_id → (definition_id, 케이스 파일 경로). manifest 의 cases·invalid 가 이 판의 정본 목록이다."""
    res = {}
    for cid, rel in list(man["cases"].items()) + list(man.get("invalid", {}).items()):
        p = out / rel
        res[cid] = (json.loads(p.read_text(encoding="utf-8"))["definition_id"], p)
    return res


def cmd_report(a) -> None:
    out, dst = pathlib.Path(a.out).resolve(), pathlib.Path(a.dst).resolve()
    if dst.exists():
        raise SystemExit(f"보고 폴더가 이미 있다: {dst}")
    man, rows, crows = _load(out)
    cdef = _case_def(out, man)
    bad_rows = [r for r in rows if r["stage"] != "ok"]
    bad_cases = [c for c in crows if c.get("engine_check") in BAD_ENGINE_CHECK or c.get("invalid_reason")
                 or (c.get("criterion_b_violations") or 0) > 0 or (c.get("base_conflicts") or 0) > 0]
    for c in bad_cases:
        c["definition_id"] = cdef[c["case_id"]][0]
    def _ev(r):
        return ((r.get("time_s") or {}).get("evaluate")) or []
    # evaluate 는 입력 거부가 있으면 두 번 돈다 — 합(sum)과 한 번 해석의 최댓값(max)을 함께 남긴다(VERIFY_B-2026-12-12-73 §4)
    slow = [{"definition_id": r["definition_id"], "evaluate_sum_s": round(sum(_ev(r)), 3), "evaluate_max_s": max(_ev(r)),
             "evaluate_runs": len(_ev(r)), "time_s": r.get("time_s")} for r in rows if sum(_ev(r)) > SLOW_S]
    (dst / "cases").mkdir(parents=True)
    copied = []
    for c in bad_cases:
        src = cdef[c["case_id"]][1]
        rel = src.relative_to(out)
        (dst / "cases" / rel.parent).mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst / "cases" / rel)
        copied.append(rel.as_posix())
    meta_p = out.with_name(out.name + ".meta.json")
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.is_file() else None
    if meta:
        meta = {k: v for k, v in meta.items() if k not in ("argv", "command")}   # 경로에 목록 파일 위치가 드러나지 않게
    rep = {"population_label": LABEL, "run_meta": meta, "manifest_summary": man["summary"],
           "failed_rows": bad_rows, "flagged_cases": bad_cases, "case_files": copied,
           f"evaluate_over_{SLOW_S}s": slow}
    (dst / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"failed_rows": len(bad_rows), "flagged_cases": len(bad_cases), "slow": len(slow),
                      "functions_without_case": len(man["summary"].get("functions_without_case") or [])}, ensure_ascii=False))


def _content_sha(c: dict) -> str:
    """실행마다 바뀌는 값을 뺀 케이스 내용 해시 — 판이 바뀌어도 값이 같으면 같다.
    뺀 것: generator(판·커밋), generation_cap 전체(measured·stage 는 기계 부하로 바뀐다 — 있음/없음·kind 는 cap_status 로 따로 비교),
    engine_check.first(예외 문구 — 상태 status 는 남긴다, 문구 변화는 engine_check_first_changed 로 따로)."""
    c = json.loads(json.dumps(c))
    c.pop("generator", None)
    c.pop("generation_cap", None)
    if isinstance(c.get("engine_check"), dict):
        c["engine_check"].pop("first", None)
    return hashlib.sha256(json.dumps(c, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _snap(out: pathlib.Path) -> dict:
    man, rows, crows = _load(out)
    cdef = _case_def(out, man)
    crow = {c["case_id"]: c for c in crows}
    snap = {}
    for cid, (did, p) in cdef.items():
        c = json.loads(p.read_text(encoding="utf-8"))
        cap = c.get("generation_cap") or {}
        snap[cid] = {"definition_id": did, "sha": _content_sha(c), "completeness": c.get("completeness"),
                     "unsupported_reason": (crow.get(cid) or {}).get("unsupported_reason"),
                     "unsupported_reasons": sorted(c.get("unsupported_reasons") or []),
                     "cap": [cap.get("kind"), cap.get("stage")] if cap else None,
                     "engine_check": (c.get("engine_check") or {}).get("status"),
                     "engine_check_first": (c.get("engine_check") or {}).get("first"),
                     "unfilled": sorted((u.get("slot"), u.get("code"), u.get("by")) for u in c.get("unfilled") or []),
                     "valid": cid in man["cases"]}
    return snap


def cmd_compare(a) -> None:
    prev, cur = _snap(pathlib.Path(a.prev).resolve()), _snap(pathlib.Path(a.cur).resolve())
    res = {"population_label": LABEL, "added": [], "removed": [], "content_changed": [],
           "completeness_or_unsupported_changed": [], "unfilled_reason_changed": [], "validity_changed": [],
           "cap_status_changed": [], "engine_check_changed": [], "engine_check_first_changed": []}
    for cid in sorted(set(prev) | set(cur)):
        p, c = prev.get(cid), cur.get(cid)
        if p is None or c is None:
            res["added" if p is None else "removed"].append({"case_id": cid, "definition_id": (c or p)["definition_id"]})
            continue
        row = {"case_id": cid, "definition_id": c["definition_id"]}
        # 상한 표시(있음/없음·kind·stage)와 예외 문구는 내용 해시 밖이라 해시가 같아도 따로 본다
        if p["cap"] != c["cap"]:
            res["cap_status_changed"].append(dict(row, prev=p["cap"], cur=c["cap"]))
        if p["engine_check_first"] != c["engine_check_first"]:
            res["engine_check_first_changed"].append(dict(row, prev=p["engine_check_first"], cur=c["engine_check_first"]))
        if p["sha"] == c["sha"]:
            continue
        # 상한 도달 여부가 바뀌면 status·입력 거부 빈칸도 바뀐다 — 내용 변화의 원인으로 겹쳐 표시한다(VERIFY_B-2026-12-12-74 §2)
        res["content_changed"].append(dict(row, cap_status_changed=p["cap"] != c["cap"]))
        pk = [p["completeness"], p["unsupported_reason"], p["unsupported_reasons"]]
        ck = [c["completeness"], c["unsupported_reason"], c["unsupported_reasons"]]
        if pk != ck:
            res["completeness_or_unsupported_changed"].append(dict(row, prev=pk, cur=ck))
        if p["engine_check"] != c["engine_check"]:
            res["engine_check_changed"].append(dict(row, prev=p["engine_check"], cur=c["engine_check"]))
        if p["unfilled"] != c["unfilled"]:
            res["unfilled_reason_changed"].append(dict(row, prev=p["unfilled"], cur=c["unfilled"]))
        if p["valid"] != c["valid"]:
            res["validity_changed"].append(dict(row, prev=p["valid"], cur=c["valid"]))
    pathlib.Path(a.dst).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: len(v) for k, v in res.items() if isinstance(v, list)}, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--defs", required=True, help="definition_id 한 줄에 하나(봉인 위치, 이름은 중립적으로)")
    r.add_argument("--out", required=True, help="출력 폴더(봉인 위치, 판마다 새 폴더)")
    r.add_argument("--commit", required=True, help="git 커밋 해시(생성기 engine_commit 에 들어간다)")
    r.add_argument("--func-timeout", type=int, required=True, help="IQDEBUG_GEN_FUNC_TIMEOUT(함수당 생성 상한 초)")
    r.add_argument("--target-timeout", type=int, required=True, help="gen_cases.py --timeout(타깃당 상한 초)")
    p = sub.add_parser("report")
    p.add_argument("--out", required=True)
    p.add_argument("--dst", required=True, help="보고 폴더(봉인 밖, 구현 세션에 넘김)")
    c = sub.add_parser("compare")
    c.add_argument("--prev", required=True)
    c.add_argument("--cur", required=True)
    c.add_argument("--dst", required=True, help="비교 결과 JSON(봉인 밖에 둘 때는 실패·변화 목록만 들어 있음을 확인)")
    a = ap.parse_args()
    {"run": cmd_run, "report": cmd_report, "compare": cmd_compare}[a.cmd](a)


if __name__ == "__main__":
    main()
