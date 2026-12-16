"""B-2026-12-15-86 주입 재확인 25×3 표본 계획(도구 실행 없음 — 기록된 기준 실행과 케이스만 읽는다).
대상 풀 = 지금 하네스 판(case_v2 5fc09049b65e)으로 돈 tv11·tv12·tv13 의 H 모두 ok 행. run_inject_v2 의 표지·탐욕 덮기(pick)에 파일럿(b5_inj25c) 뒤에
바뀐 길의 표지를 더해 고른다: 라이브러리 감싸개(B-15-65), 외부 라이브러리 링크, ETH 값, revert·panic 종료, Yul·ETH unsupported, storage 참조 파라미터.
묶음마다 실행이 따로라 목록도 묶음별 파일로 쓴다(한 줄에 case_id). 화면 출력은 개수·표지뿐이다.
"""
import collections, hashlib, json, os, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent
H = HERE.parents[2] / "baselines" / "harness"
os.chdir(H); sys.path.insert(0, str(H))
import run_inject_v2 as RI, run_exec_v2 as R, contextlib, io
cands, src = [], {}
for run in ("tv11", "tv12", "tv13"):
    with contextlib.redirect_stdout(io.StringIO()):
        by_def, _, _ = R.load_cases(os.path.abspath(f"../tuning/cases_tuning_v{run[2:]}"))
    cases = {c["case_id"]: c for it in by_def.values() for _, c in it}
    for l in open(f"results/exec/{run}.jsonl", encoding="utf-8"):
        r = json.loads(l)
        if not (r.get("case_id") and all(v["ok"] for v in r["H"].values()) and r.get("inject_plan")):
            continue
        fp = pathlib.Path("results/exec") / r["inject_plan"]["file"]
        b = fp.read_bytes(); assert hashlib.sha256(b).hexdigest() == r["inject_plan"]["sha256"]
        c, p = cases[r["case_id"]], json.loads(b)
        f = RI.case_features(c, r, p)
        assert r["harness_version"]["case_v2.py"] == "5fc09049b65e"
        ctx = pathlib.Path("work") / r["build_key"][0] / "exec_v2" / r["build_key"][1] / "src" / "__harness__" / "H.sol"
        if r.get("harness") and ctx.exists() and "contract __H {" in ctx.read_text(encoding="utf-8"):
            f.add("library_wrapper")
        if (r.get("deploy") or {}).get("libraries_linked"):
            f.add("external_library_link")
        if (r.get("materialize") or {}).get("storage_ref_params"):
            f.add("storage_ref_param")
        f.add("exit:" + str((r.get("exit") or {}).get("kind")) + str((r.get("exit") or {}).get("panic_code") or ""))
        f.update("unsup:" + x for x in r.get("case_unsupported_reasons") or [])
        cands.append((r["case_id"], f)); src[r["case_id"]] = run
chosen, cov = RI.pick(cands, 25)
allf = set().union(*(f for _, f in cands)); by = collections.defaultdict(list)
for c in chosen:
    by[src[c]].append(c)
for run, v in by.items():
    (HERE / f"recheck25_{run}.txt").write_bytes(("\n".join(v) + "\n").encode())
print(json.dumps({"pool": len(cands), "chosen": len(chosen), "per_run": {k: len(v) for k, v in sorted(by.items())},
                  "covered": f"{len(cov)}/{len(allf)}", "not_covered": sorted(allf - cov), "features": sorted(cov)}, ensure_ascii=False, indent=1))
