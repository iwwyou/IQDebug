"""⑷ 워크플로별 입력 주입 확인 구동부 (B-2026-12-12-41). 기준 실행 결과(run_exec_v2 의 jsonl + .plans/)를 읽어
고른 케이스마다 W1·W2·W3b 로 같은 주입 계획을 넣고 대조한다(inject_v2.py). 시간 측정이 아니다.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/run_inject_v2.py --exec <기준 결과 이름> --cases <케이스 폴더>
        [--sample auto|<case_id 목록 파일>] [--n 25] [--tools W1,W2,W3b] [--out 이름]
출력: results/inject/<이름>.jsonl ((케이스, 도구) 당 한 줄), <이름>.meta.json, 표준 출력 집계(로그로 남긴다).
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import inject_v2 as J       # noqa: E402
import run_exec_v2 as R     # noqa: E402

FILES = ("case_v2.py", "exec_record.py", "run_exec_v2.py", "common.py", "inject_v2.py", "run_inject_v2.py")


def _h(n):
    with open(os.path.join(HERE, n), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def _file_sha(fp):
    with open(fp, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def forge_std_version():
    """forge-std 는 저장소 안 사본이라 git 판이 없다 — package.json 판 + W1 이 쓰는 파일(Test·Vm·console) 해시."""
    root = os.path.dirname(C.FORGE_STD)
    with open(os.path.join(root, "package.json"), encoding="utf-8") as f:
        ver = json.load(f)["version"]
    h = hashlib.sha256()
    for n in ("Test.sol", "Vm.sol", "console.sol"):
        h.update(bytes.fromhex(_file_sha(os.path.join(C.FORGE_STD, n))))
    return {"version": ver, "sha256": h.hexdigest()[:12]}


def case_features(case, rec, plan):
    """표본 고르기용 입력 종류 표지."""
    f = set()
    for it in J.plan_items(plan, rec):
        if it["kind"] in ("storage", "cg2_mock", "env_mock", "immutable", "other_code") and it["expected"] not in (0, "0x"):
            f.add(it["kind"])
        if it["kind"] == "target_balance" and it["expected"]:
            f.add("target_balance")
        if it["kind"] == "msg_value" and it["expected"]:
            f.add("msg_value")
        if it["kind"].startswith("block."):
            f.add("context")
    for s in case.get("state") or []:
        p = s.get("path", "")
        if "length" in s:
            f.add("storage_array_length")
        elif "[" in p and "." in p:
            f.add("storage_mapping_struct")
        elif "[" in p:
            f.add("storage_mapping_or_array")
        elif "." in p:
            f.add("storage_struct")
    m = rec.get("materialize") or {}
    if any(len(v) > 1 for v in (m.get("cg2_mocks") or {}).values()):
        f.add("cg2_tuple")
    if rec.get("harness"):
        f.add("inherit_harness")
    if rec.get("private_patched"):
        f.add("private")
    if any("chainid" in str(k).lower() for k in (case.get("iqdebug") or {})):
        f.add("chainid_read")
    if "address(this).balance" in (case.get("iqdebug") or {}):
        f.add("target_balance_read")
    f.add("completeness:" + str(rec.get("completeness")))
    return f


_NORM_MANIFEST = None


def project_facts(tid, rec):
    """프로젝트 사실(VERIFY_B-2026-12-13-104 2(e) — 상수표 대신 사실에서 계산): remappings = norm_sources manifest 의 그 타깃
    nonrelative_import_roots 수, libraries = 기준 실행이 링크한 외부 라이브러리 수(deploy.libraries_linked)."""
    global _NORM_MANIFEST
    if _NORM_MANIFEST is None:
        with open(os.path.join(C.EVAL, "Dataset", "norm_sources", "manifest.json"), encoding="utf-8") as f:
            _NORM_MANIFEST = {v["id"]: v for v in json.load(f)["targets"].values()}
    m = _NORM_MANIFEST.get(tid)
    if m is None:
        raise SystemExit(f"norm_sources manifest 에 타깃이 없다: {tid}")
    return {"remappings": len(m.get("nonrelative_import_roots") or []),
            "libraries": ((rec.get("deploy") or {}).get("libraries_linked")) or 0}


CAP_KINDS = ("func_timeout", "memory_cap", "target_timeout", "timeout", "worker_error")   # DECISIONS 27-47·48·49


def case_group(rec):
    """집계 묶음 표지(B-2026-12-13-99, B-69 합의 — 상한 표시는 표본 고르기에 쓰지 않고 집계에서만 가른다).
    completeness, eth_transfer 사유(B-51: 하네스는 돌리고 집계에서 가른다), 생성 상한 kind(5 가지, 없으면 none).
    모르는 kind 는 조용히 넘기지 않고 멈춘다."""
    cap = rec.get("generation_cap")
    kind = (cap or {}).get("kind") if cap else None
    if kind is not None and kind not in CAP_KINDS:
        raise SystemExit(f"모르는 generation_cap kind: {kind!r} ({rec.get('case_id')})")
    eth = "eth_transfer" in (rec.get("case_unsupported_reasons") or [])
    return f"{rec.get('case_completeness')}|{'eth' if eth else '-'}|cap={kind or 'none'}"


def pick(cands, n):
    """탐욕 덮기: 아직 덮지 않은 표지를 가장 많이 더하는 케이스부터, 그다음은 표지 수가 많은 순."""
    chosen, covered = [], set()
    pool = list(cands)
    while pool and len(chosen) < n:
        pool.sort(key=lambda x: (-len(x[1] - covered), -len(x[1]), x[0]))
        cid, feats = pool.pop(0)
        chosen.append(cid)
        covered |= feats
    return chosen, covered


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exec", required=True, help="기준 실행 결과 이름(results/exec/<이름>.jsonl)")
    ap.add_argument("--cases", required=True, help="케이스 폴더(기준 실행과 같은 것)")
    ap.add_argument("--sample", default="auto")
    ap.add_argument("--n", type=int, default=25)
    ap.add_argument("--tools", default="W1,W2,W3b")
    ap.add_argument("--out", default="inject_pilot")
    a = ap.parse_args()
    tools = a.tools.split(",")
    ex = os.path.join(C.RESULTS, "exec")
    with open(os.path.join(ex, a.exec + ".meta.json"), encoding="utf-8") as f:
        ref_meta = json.load(f)
    by_def, gen_ver, man_sha = R.load_cases(os.path.abspath(a.cases))
    if man_sha != ref_meta["manifest_sha256"]:
        raise SystemExit(f"케이스 폴더 manifest {man_sha[:12]} != 기준 실행 {ref_meta['manifest_sha256'][:12]} — 섞인 판")
    cases = {c["case_id"]: c for items in by_def.values() for _, c in items}
    recs = []
    with open(os.path.join(ex, a.exec + ".jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("case_id") and all(v["ok"] for v in r["H"].values()) and r.get("inject_plan"):
                recs.append(r)
    plans = {}
    for r in recs:
        fp = os.path.join(ex, r["inject_plan"]["file"])
        with open(fp, "rb") as f:
            body = f.read()
        if hashlib.sha256(body).hexdigest() != r["inject_plan"]["sha256"]:
            raise SystemExit("주입 계획 해시가 다르다: " + fp)
        plans[r["case_id"]] = json.loads(body)
    by_id = {r["case_id"]: r for r in recs}
    if a.sample == "auto":
        cands = [(cid, case_features(cases[cid], by_id[cid], plans[cid])) for cid in sorted(by_id)]
        chosen, covered = pick(cands, a.n)
    else:
        with open(a.sample, encoding="utf-8") as f:
            chosen = [l.strip() for l in f if l.strip()]
        covered = set()
        missing = [c for c in chosen if c not in by_id]
        if missing:
            raise SystemExit("기준 실행에서 H 가 모두 ok 인 기록이 없다: " + ", ".join(missing[:10]))
    hh_pkg = os.path.join(C.WORK, "node_modules", "hardhat", "package.json")
    meta = {"started": datetime.datetime.now().isoformat(timespec="seconds"), "argv": sys.argv[1:],
            "harness_version": {n: _h(n) for n in FILES}, "reference_exec": a.exec,
            "reference_meta": ref_meta, "generator": gen_ver, "manifest_sha256": man_sha,
            "forge": R.tool_version(C.FORGE), "anvil": R.tool_version(C.ANVIL),
            "hardhat": json.load(open(hh_pkg, encoding="utf-8"))["version"] if os.path.exists(hh_pkg) else None,
            # 외부 도구 판도 하네스 판처럼 연속 판단에 쓴다(B-2026-12-12-47, 검증 세션 덧붙임)
            "node": R.tool_version("node"),
            "w1_solc": {"version": J.W1_SOLC, "sha256": _file_sha(C.solc_path(J.W1_SOLC))[:12]},
            "forge_std": forge_std_version(),
            # 코드 크기 한도(EIP-170) 설정 — 기준 실행과 같아야 한다(VERIFY_B-2026-12-12-48 6). optimizer off 빌드는 한도를 넘을 수 있다.
            "code_size_limit": {"reference": "anvil --disable-code-size-limit (case_v2)",
                                "W1": "vm.etch 로 코드를 놓으므로 배포 한도 검사가 없다(배포 안 함)",
                                "W2": "anvil --disable-code-size-limit (inject_v2.w2)",
                                "W3b": "Hardhat allowUnlimitedContractSize: true, 코드는 hardhat_setCode 로 놓음(배포 안 함)"},
            "tools": tools, "chosen": chosen, "covered_features": sorted(covered),
            "eligible_records": len(recs)}
    print("meta: " + json.dumps({k: v for k, v in meta.items() if k != "reference_meta"}, ensure_ascii=False))
    od = os.path.join(C.RESULTS, "inject")
    os.makedirs(od, exist_ok=True)
    with open(os.path.join(od, a.out + ".meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    tally = collections.defaultdict(collections.Counter)
    outc = collections.defaultdict(collections.Counter)
    by_group = collections.defaultdict(collections.Counter)   # (도구, 케이스 묶음) → 결과 대조 (B-2026-12-13-99)
    projects = collections.defaultdict(set)                    # 도구 → 타깃(프로젝트) 집합 — A_proj 는 프로젝트마다 1 회 (B-2026-12-13-103)
    facts = {}                                                 # 타깃 → 프로젝트 사실(비상대 import 뿌리 수·외부 라이브러리 수)
    t0 = time.perf_counter()
    with open(os.path.join(od, a.out + ".jsonl"), "w", encoding="utf-8") as fo:
        for i, cid in enumerate(chosen):
            rec, plan = by_id[cid], plans[cid]
            tid, key = rec["build_key"]
            build_dir = os.path.join(C.WORK, tid, "exec_v2", key)
            for tool in tools:
                d = C.fresh_dir("inject", hashlib.sha256(cid.encode()).hexdigest()[:16], tool.lower())
                try:
                    if tool == "W1":
                        got = J.w1(plan, d)
                    elif tool == "W2":
                        got = J.w2(plan, build_dir)
                    elif tool == "W3b":
                        got = J.w3b(plan, d)
                    else:
                        raise SystemExit("모르는 도구: " + tool)
                except subprocess.TimeoutExpired:        # C.run 의 시간 제한(900 s) — 도구 실행 시간 초과
                    got = {"setup_error": "timeout: " + traceback.format_exc()[-300:], "setup_stage": "timeout"}
                except Exception:
                    got = {"setup_error": "harness_error: " + traceback.format_exc()[-800:], "setup_stage": "harness"}
                cmp_ = J.compare(plan, rec, got)
                prep = J.tool_prep(plan, rec, tool, d, got, cmp_)
                projects[tool].add(tid)
                facts.setdefault(tid, project_facts(tid, rec))
                grp = case_group(rec)
                row = {"case_id": cid, "tool": tool, "completeness": rec.get("completeness"),
                       "case_unsupported_reasons": rec.get("case_unsupported_reasons") or [],
                       "generation_cap": rec.get("generation_cap"), "case_group": grp,
                       "prep": prep, "prep_base": rec.get("prep"),
                       "harness_version": meta["harness_version"], "dir": os.path.relpath(d, C.WORK),
                       **{k: v for k, v in got.items() if k not in ("readback", "injected_fail", "post")},
                       **cmp_}
                fo.write(json.dumps(row, ensure_ascii=False) + "\n")
                fo.flush()
                st = collections.Counter(x["status"] for x in cmp_["items"])
                for x in cmp_["items"]:
                    tally[(tool, x["kind"])][x["status"]] += 1
                # 종료(정상/비정상)와 반환 데이터(revert 데이터 포함)를 함께 센다(VERIFY_B-2026-12-12-40 3)
                for k in ("outcome", "post_same"):
                    outc[tool][f"{k}={cmp_.get(k)}"] += 1
                    by_group[(tool, grp)][f"{k}={cmp_.get(k)}"] += 1
                print(f"[{i}] {tool:3s} {cid.split('::')[-1][:55]:55s} items {dict(st)} outcome={cmp_.get('outcome')} "
                      f"(ref {cmp_.get('exit_ref')}) post={cmp_.get('post_same')} "
                      f"{('ERR ' + got['setup_error'][:80]) if got.get('setup_error') else ''}")
    print(f"done {time.perf_counter() - t0:.1f}s")
    print("\n# 도구 × 입력 종류")
    for (tool, kind), c in sorted(tally.items()):
        print(f"{tool:3s} {kind:16s} {dict(c)}")
    print("\n# 도구별 결과 대조")
    for tool, c in sorted(outc.items()):
        print(f"{tool:3s} {dict(c)}")
    # 프로젝트 단위 1 회 준비(A_proj): 도구별 프로젝트 수 × 프로젝트당 동작. 함수별 비용과 나눠 보고한다.
    csum = lambda vs: dict(sum((collections.Counter(v) for v in vs), collections.Counter()))
    a_proj = {}
    for tool, ts in sorted(projects.items()):
        tb = {t: J.project_actions("target_build", facts[t]) for t in sorted(ts)}
        add = {t: J.project_actions(tool, facts[t]) for t in sorted(ts)}
        a_proj[tool] = {"projects": len(ts), "target_build": csum(tb.values()), "additional": csum(add.values()),
                        "total": csum(list(tb.values()) + list(add.values())),
                        "by_project": {t: {"target_build": tb[t], "additional": add[t]} for t in sorted(ts)}}
    a_proj["facts"] = facts
    with open(os.path.join(od, a.out + ".a_proj.json"), "w", encoding="utf-8") as f:
        json.dump(a_proj, f, ensure_ascii=False, indent=1)
    print("\n# 프로젝트 단위 1 회 준비(A_proj)")
    for tool, v in a_proj.items():
        if tool == "facts":
            continue
        print(f"{tool:3s} projects={v['projects']} total={v['total']} = target_build {v['target_build']} + additional {v['additional']}")
    print("\n# 도구 × 케이스 묶음(completeness · eth_transfer · 생성 상한 kind) 결과 대조")
    for (tool, grp), c in sorted(by_group.items()):
        print(f"{tool:3s} {grp:40s} {dict(c)}")


if __name__ == "__main__":
    main()
