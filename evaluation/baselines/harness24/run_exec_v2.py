"""시범 표본(evaluation/Dataset/pilot_sample.json) 순서대로 새 형식 케이스(cases_v2 또는 --cases 폴더)를 실행 기록 장치로 돌린다.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/run_exec_v2.py [--first N] [--skip K] [--out 이름] [--cases 폴더]
출력: harness/results/exec/<이름>.jsonl (케이스당 한 줄)과 <이름>.meta.json (실행 판 정보 한 번).
함수는 직렬로 하나씩 돌린다. 엔진(IQDebug)을 쓰지 않으므로 engine_check 와 무관하게 모든 케이스를 실행한다.

판 기록(B-2026-12-12-38): 각 기록의 `harness_version` = 하네스 파일 sha256 앞 12 자리.
기존 `harness` 필드(case_v2)는 Solidity 감싸개를 썼는지의 bool 이다 — 판이 아니다.
meta.json·로그 첫 줄 = 하네스 판, 케이스 폴더·생성기 판·manifest sha256, forge·anvil 판, 시각, 인자.
엔진 커밋은 넣지 않는다(하네스는 엔진을 쓰지 않는다). solc 는 타깃마다 evaluation/solc 의 고정 바이너리다.
"""
import argparse
import collections
import datetime
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import case_v2 as V         # noqa: E402

HARNESS_FILES = ("case_v2.py", "exec_record.py", "run_exec_v2.py", "common.py")


def _sha256(fp):
    with open(fp, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def harness_version():
    return {n: _sha256(os.path.join(HERE, n))[:12] for n in HARNESS_FILES}


def tool_version(exe):
    out = subprocess.run([exe, "--version"], capture_output=True, text=True, check=True).stdout
    return out.strip().splitlines()[0]


def load_cases(cases_dir):
    """케이스 정본 = <cases_dir>/manifest.json 의 cases 목록(구현 세션 계약, I-2026-12-11-07).
    폴더의 다른 파일은 읽지 않고 개수만 알린다. 목록의 파일이 없거나, 케이스의 generator.version 이
    manifest summary.generator 와 다르면 멈춘다(섞인 판으로 조용히 돌지 않는다).
    돌려주는 값: (definition_id → [(경로, 케이스)], 생성기 판, manifest sha256)."""
    man_fp = os.path.join(cases_dir, "manifest.json")
    with open(man_fp, encoding="utf-8") as f:
        man = json.load(f)
    ver = man["summary"]["generator"]
    listed = man["cases"]                                   # case_id → 상대 경로
    paths = {os.path.normcase(os.path.join(cases_dir, p)) for p in listed.values()}
    stray = [fp for fp in glob.glob(os.path.join(cases_dir, "*", "*.json")) if os.path.normcase(fp) not in paths]
    by_def = collections.defaultdict(list)
    bad = []
    for cid, rel in sorted(listed.items(), key=lambda kv: kv[1]):
        fp = os.path.join(cases_dir, rel)
        if not os.path.exists(fp):
            bad.append(f"missing {rel}")
            continue
        with open(fp, encoding="utf-8") as f:
            c = json.load(f)
        cv = (c.get("generator") or {}).get("version")
        if c.get("case_id") != cid:
            bad.append(f"case_id mismatch {rel}: {c.get('case_id')}")
        elif cv != ver:
            bad.append(f"version {cv} != manifest {ver}: {rel}")
        by_def[c["definition_id"]].append((fp, c))
    if bad:
        raise SystemExit("manifest 와 케이스 파일이 맞지 않는다:\n  " + "\n  ".join(bad[:20]))
    print(f"cases: manifest {ver}, {len(listed)} 케이스, manifest 밖 파일 {len(stray)} 개 무시")
    return by_def, ver, _sha256(man_fp)


def ctor_entry(ctor_deps, def_id):
    """ctor_deps 출력의 함수 한 행 → prep.R_dep.ctor. 하네스는 (A)로 생성자를 돌리지 않으므로, 이 수는 도구가 실제 배포 경로를
    쓸 때의 준비 요구량이다. 시간은 etch 경로로 재고, 이 수는 준비 요구량으로만 보고한다(VERIFY_B-2026-12-13-103 4).
    집계를 넘기지 않았으면 "not_loaded", 그 함수가 없으면 "missing" — 조용히 0 으로 두지 않는다."""
    if ctor_deps is None:
        return "not_loaded"
    x = ctor_deps.get(def_id)
    if x is None:
        return "missing"
    keys = ("status", "deploy", "deploy_contract", "deps", "receivers", "kinds", "receivers_list", "new_contracts",
            "library_link", "in_try_sites", "in_branch_sites")
    return {k: x.get(k) for k in keys}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=int, default=10)
    ap.add_argument("--skip", type=int, default=0)
    ap.add_argument("--out", default="pilot_v2_first10")
    ap.add_argument("--only", default=None, help="이 파일의 definition_id 들만 (한 줄에 하나) — 실패 함수 재확인용")
    ap.add_argument("--cases", default=V.CASES_V2, help="케이스 폴더(manifest.json 이 있는 곳). 기본 = Dataset/cases_v2")
    ap.add_argument("--ctor-deps", default=None,
                    help="생성자 외부 의존 정적 집계 JSON(구현 세션 evaluation/Dataset/ctor_deps.py 출력) — prep.R_dep.ctor 에 싣는다")
    ap.add_argument("--no-perturb", action="store_true",
                    help="케이스 밖 칸 점검(섭동)을 끈다(B-2026-12-13-146). meta.perturb = false 로 남는다")
    ap.add_argument("--sample", default=None,
                    help="(B-2026-12-14-11) 돌릴 함수 목록 JSON(\"functions\": definition_id 문자열 또는 {definition_id} 목록). "
                         "기본 = Dataset/pilot_sample.json. meta.sample 에 경로·sha256 이 남는다")
    a = ap.parse_args()
    V.PERTURB_ENABLED = not a.no_perturb
    cases_dir = os.path.abspath(a.cases)
    only = None
    if a.only:
        with open(a.only, encoding="utf-8") as f:
            only = {l.strip() for l in f if l.strip()}
    sample_fp = os.path.abspath(a.sample) if a.sample else os.path.join(V.DATASET, "pilot_sample.json")
    with open(sample_fp, "rb") as f:
        sample_body = f.read()
    sample = [x if isinstance(x, dict) else {"definition_id": x} for x in json.loads(sample_body)["functions"]]
    if len({x["definition_id"] for x in sample}) != len(sample):
        raise SystemExit(f"함수 목록에 같은 definition_id 가 두 번 있다: {sample_fp}")
    hv = harness_version()
    by_def, gen_ver, man_sha = load_cases(cases_dir)
    ctor_deps, ctor_meta = None, None
    if a.ctor_deps:
        with open(a.ctor_deps, "rb") as f:
            body = f.read()
        cd = json.loads(body)
        ctor_deps = {x["definition_id"]: x for x in cd["functions"]}
        ctor_meta = {"file": os.path.relpath(os.path.abspath(a.ctor_deps), V.DATASET).replace(os.sep, "/"),
                     "sha256": hashlib.sha256(body).hexdigest(), "version": (cd.get("summary") or {}).get("version")}
    meta = {
        "started": datetime.datetime.now().isoformat(timespec="seconds"),
        "argv": sys.argv[1:],
        "harness_version": hv,
        "cases_dir": os.path.relpath(cases_dir, V.DATASET).replace(os.sep, "/"),
        "generator": gen_ver,
        "manifest_sha256": man_sha,
        "forge": tool_version(C.FORGE),
        "anvil": tool_version(C.ANVIL),
        "ctor_deps": ctor_meta,
        "perturb": V.PERTURB_ENABLED,
        "sample": {"file": os.path.relpath(sample_fp, V.DATASET).replace(os.sep, "/"),
                   "sha256": hashlib.sha256(sample_body).hexdigest(), "n": len(sample)},
    }
    print("meta: " + json.dumps(meta, ensure_ascii=False))
    out = os.path.join(C.RESULTS, "exec", a.out + ".jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(C.RESULTS, "exec", a.out + ".meta.json"), "w", encoding="utf-8") as fm:
        json.dump(meta, fm, ensure_ascii=False, indent=1)
    t0 = time.perf_counter()
    with open(out, "w", encoding="utf-8") as fo:
        for i, fn in enumerate(sample[a.skip:a.skip + a.first], start=a.skip):
            if only is not None and fn["definition_id"] not in only:
                continue
            items = by_def.get(fn["definition_id"], [])
            if not items:
                rec = {"function_id": fn["definition_id"], "case_id": None, "H": {"H0_case": {"ok": False, "reason": "no_case"}},
                       "harness_version": hv}
                fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"[{i}] NO CASE {fn['definition_id'][-60:]}")
                continue
            fp0 = items[0][0]
            tid = os.path.basename(os.path.dirname(fp0))
            key = os.path.basename(fp0).rsplit("__", 1)[0].replace(".", "_")
            ts = time.perf_counter()
            recs = V.run_function(tid, [c for _, c in items], key)
            by_cid = {c["case_id"]: c for _, c in items}
            for r in recs:
                r["sec_function"] = round(time.perf_counter() - ts, 2)
                r["harness_version"] = hv
                r["build_key"] = [tid, key]          # 빌드 폴더 = harness/work/<tid>/exec_v2/<key> (W2 의 --with-local-artifacts)
                # (B-2026-12-12-78) 케이스 판정을 기록에 옮겨 집계가 따로 셀 수 있게 한다 — 상한 표시(27-47, kind 5 가지)·
                #   completeness·unsupported 사유(B-51: eth_transfer 도 하네스는 돌리고 집계에서 가른다)
                cs = by_cid.get(r.get("case_id")) or {}
                r["case_completeness"] = cs.get("completeness")
                r["case_unsupported_reasons"] = cs.get("unsupported_reasons") or (
                    [cs["unsupported_reason"]] if cs.get("unsupported_reason") else [])
                r["generation_cap"] = cs.get("generation_cap")
                # (B-2026-12-13-103) 준비 요구량(B.1) 기준 실행 층. 빌드·배포 전에 멈춘 행은 케이스 명세 몫만 센다(layout 없음).
                if r.get("prep") is None and cs:
                    r["prep"] = V.base_prep(cs, r, None, None, False)
                if r.get("prep") is not None:
                    r["prep"]["R_dep"]["ctor"] = ctor_entry(ctor_deps, fn["definition_id"])
                    ce = r["prep"]["R_dep"]["ctor"]
                    if r["prep"]["A_env"] is not None:
                        r["prep"]["A_env"]["ctor_dep_config_required"] = ce.get("receivers") if isinstance(ce, dict) else None
                plan = r.pop("_inject_plan", None)
                if plan is not None:            # 워크플로 주입 계획(⑷) — 기록에는 경로·해시만
                    pdir = os.path.join(C.RESULTS, "exec", a.out + ".plans")
                    os.makedirs(pdir, exist_ok=True)
                    pname = hashlib.sha256(r["case_id"].encode()).hexdigest()[:16] + ".json"
                    body = json.dumps({"case_id": r["case_id"], **plan}, ensure_ascii=False, sort_keys=True).encode()
                    with open(os.path.join(pdir, pname), "wb") as fp:
                        fp.write(body)
                    r["inject_plan"] = {"file": a.out + ".plans/" + pname, "sha256": hashlib.sha256(body).hexdigest()}
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
                fo.flush()
                h = r["H"]
                bad = [f"{k}:{v['reason']}" for k, v in h.items() if not v["ok"]]
                ex = r.get("exit") or {}
                loc = ex.get("revert_location") or {}
                print(f"[{i}] {r['case_id'].split('::')[-1][:58]:58s} "
                      f"{'OK ' if not bad else 'BAD'} {','.join(bad)[:60]} | {ex.get('kind')} {ex.get('panic_code') or ''}"
                      f"{(ex.get('error_string') or '')[:30]} @{loc.get('file')}:{loc.get('line')} {ex.get('cause') or ''} "
                      f"E1={r.get('E1')} E2={r.get('E2')} stmts={((r.get('depth') or {}).get('distinct'))} "
                      f"miss={len((r.get('sload_summary') or {}).get('target_not_in_case_unwritten', []))} "
                      f"mocks={len((r.get('materialize') or {}).get('env_mocks_default', []))}")
    print(f"done {time.perf_counter() - t0:.1f}s → {out}")


if __name__ == "__main__":
    main()
