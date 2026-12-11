# -*- coding: utf-8 -*-
"""(2026-12-11 사용자 승인, LOG_impl I-31) 칸 덮기 감사 — `evaluation/SLOT_COVERAGE_DEFINITION.md` §4.

선정 함수마다 엔진 칸 도출(analyze_source → structure, 입력 생성기 `gen_cases.worker` 와 같은 경로)을 돌리고
`EngineSession.slot_audit()` 기록을 모은다. 기록 kind 가 `dropped_` 로 시작하면 정의 §3 의 덮기 규칙을 어긴 자리 —
칸도 빈칸 표시도 없는 storage 접근이다. 엔진 값 해석(evaluate)은 하지 않는다.

사용(저장소 루트에서):
  PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/Dataset/slot_audit.py \
      --defs evaluation/Dataset/pilot_defs.txt --out evaluation/reviews/evidence/slot_audit_pilot_v6.json
  (--defs 를 빼면 선정 함수 전체 — 415 파일)
출력 JSON: {"summary": {...}, "functions": [{target, definition_id, contract, name, sig, status, kinds{kind: n}, dropped[...]}]}
"""
import argparse, collections, contextlib, io, json, os, pathlib, subprocess, sys, time

DS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(DS))
sys.path.insert(0, str(DS.parent.parent))
import f0_measure as F                    # noqa: E402

PY = sys.executable
# 감사 판(엔진 판정 규칙 판). 결과 파일 이름에 판을 넣고, 이미 있는 파일은 덮어쓰지 않는다(VERIFY_I-2026-12-12-33 권고 4).
#   v2 = I-33(finalize_audit·dropped_but_covered), v3 = I-35(G1·G2 엔진 반영, covered_by_runtime_unsupported, 일부 묶음만 옮긴 포인터 기록),
#   v4 = I-39(직접 꼴 `_get(k).a` 도 callee Yul 유래 판정 — 끝에서, 이름 있는 storage 반환 묶음도 Yul 유래 판정, VERIFY_I-36 (f)),
#   v5 = I-42(이름 있는 storage 반환도 storage 반환 호출 — call_returns_storage 가 return_vars 를 본다, 빈 후보 = dropped_other, VERIFY_I-39 §6),
#   v6 = I-45(storage 파라미터를 묶은 인자가 모두 Yul 아닌 storage 반환 호출이면 지역 포인터와 같은 via_call_ok 규칙으로 dropped_but_covered)
AUDIT_VERSION = "v6"


def worker(target):
    import engine_api
    rec = next(r for r in F.selected_files() if r["target"] == target)
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    skip = {x for x in os.environ.get("IQDEBUG_AUDIT_SKIP", "").split("\x1f") if x}
    only = {x for x in os.environ.get("IQDEBUG_AUDIT_DEFS", "").split("\x1f") if x}
    for f in [f for f in rec["functions"] if f["selected"] and f["definition_id"] not in skip
              and (not only or f["definition_id"] in only)]:
        row = {"target": target, "definition_id": f["definition_id"], "contract": f["contract"], "name": f["name"],
               "sig": f["sig"], "status": None}
        t0 = time.time()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(source)
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                st = s.structure(contract=f["contract"], func=f["name"])
            if not st.cfg.nodes:
                row["status"] = "no_cfg"
            else:
                a = s.slot_audit()
                row["status"] = "ok"
                row["kinds"] = dict(collections.Counter(r["kind"] for r in a))
                row["dropped"] = [r for r in a if r["kind"] == "dropped_storage_ref" or r["kind"] == "dropped_other"]
                row["covered_refs"] = [r for r in a if r["kind"] == "dropped_but_covered"]   # 접근 단위로는 버려졌지만 칸 단위로는 덮임
                row["spurious"] = [r for r in a if r["kind"] == "spurious_binding"][:50]      # 잘못 고른 호출 문맥(검증용 세부)
                row["runtime_unsupported"] = [r for r in a if r["kind"] == "covered_by_runtime_unsupported"]   # Yul .slot 유래(G3)
                row["slots"] = len(st.debug_slots)
        except Exception as e:                  # noqa: BLE001 — 함수 하나의 실패는 그 행에 남긴다
            row["status"] = "error"
            row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        row["sec"] = round(time.time() - t0, 2)
        print(json.dumps({"row": row}, ensure_ascii=False), flush=True)


def run_one(target, timeout, defs):
    items, done = [], set()
    for _round in range(50):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "IQDEBUG_AUDIT_SKIP": "\x1f".join(sorted(done)),
               "IQDEBUG_AUDIT_DEFS": "\x1f".join(sorted(defs or ()))}
        try:
            p = subprocess.run([PY, __file__, "--worker", target], capture_output=True, timeout=timeout,
                               cwd=str(F.REPO), env=env)
            out, status = p.stdout.decode("utf-8", "replace"), p.returncode
        except subprocess.TimeoutExpired as e:
            out, status = (e.stdout or b"").decode("utf-8", "replace"), "timeout"
        before = len(done)
        for line in out.splitlines():
            if line.startswith("{"):
                try:
                    it = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if "row" in it:
                    items.append(it["row"])
                    done.add(it["row"]["definition_id"])
        if status == 0 or len(done) == before:
            if status != 0:
                items.append({"target": target, "status": "worker_%s" % status})
            break
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker")
    ap.add_argument("--defs")
    ap.add_argument("--out", required=False)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--force", action="store_true", help="이미 있는 --out 을 덮어쓴다")
    a = ap.parse_args()
    if a.worker:
        worker(a.worker)
        return 0
    if not a.out:
        ap.error("--out 이 필요하다")
    if pathlib.Path(a.out).exists() and not a.force:
        ap.error("%s 가 이미 있다 — 판마다 다른 이름으로 남긴다(덮어쓰려면 --force)" % a.out)
    defs = None
    files = F.selected_files()
    if a.defs:
        defs = {x.strip() for x in pathlib.Path(a.defs).read_text(encoding="utf-8").splitlines() if x.strip()}
        files = [r for r in files if any(f["definition_id"] in defs for f in r["functions"])]
    rows, t0 = [], time.time()
    for i, r in enumerate(files, 1):
        rows += run_one(r["target"], a.timeout, defs)
        if i % 10 == 0 or i == len(files):
            print("  %d/%d (%ds)" % (i, len(files), time.time() - t0), flush=True)
    # 케이스 completeness(생성기 판 cases_v2) — 버려짐이 full 케이스에 있는지(말없이 full 의 후보) 가른다
    comp = {}
    man = DS / "cases_v2" / "manifest.json"
    if man.exists():
        for cid, rel in (json.loads(man.read_text(encoding="utf-8")).get("cases") or {}).items():
            try:
                c = json.loads((DS / "cases_v2" / rel).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            comp.setdefault(c.get("definition_id"), set()).add(c.get("completeness") if isinstance(c.get("completeness"), str)
                                                              else json.dumps(c.get("completeness")))
    for x in rows:
        if x.get("definition_id") in comp:
            x["case_completeness"] = sorted(comp[x["definition_id"]])
    ok = [x for x in rows if x.get("status") == "ok"]
    kinds = collections.Counter()
    for x in ok:
        kinds.update(x.get("kinds") or {})
    dk = collections.Counter(d["kind"] for x in ok for d in x.get("dropped") or [])
    summary = {"audit_version": AUDIT_VERSION, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "scope": os.path.basename(a.defs) if a.defs else "all",
               "functions": len(rows), "status": dict(collections.Counter(x.get("status") for x in rows)),
               "records": dict(sorted(kinds.items())), "dropped_records": dict(dk),
               "functions_with_dropped": sum(1 for x in ok if x.get("dropped")),
               "functions_with_dropped_in_full_case": sum(1 for x in ok if x.get("dropped") and "full" in (x.get("case_completeness") or [])),
               "functions_with_runtime_unsupported_in_full_case": sum(
                   1 for x in ok if x.get("runtime_unsupported") and "full" in (x.get("case_completeness") or [])),
               "sec": round(time.time() - t0)}
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "functions": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
