"""그림자 100(B-2026-12-13-88, 사용자 결정 2026-12-13 "응 제안한대로 해줘" — VERIFY_B-2026-12-13-86 §5 (e)) — 측정 도구, 하네스 판에 넣지 않는다.

두 방식:
  run : run_exec_v2.main() 을 그대로 부르되 X.trace_call 을 "그림자" 로 바꾼다. trace 마다(기준·mock 라운드·섭동 모두)
        structLog(옛 trace_call 과 같은 선택)와 투영(X.PROJ_TRACER = 하네스가 쓰는 것)을 같은 tx 로 받아
        L1(step 마다 pc·op·depth·투영 stack 정수, 맨 위 gas·failed·returnValue)을 대조하고, 옛 방식대로 structLog dict 를 돌려준다.
        → 이 실행의 jsonl 은 "옛 방식 행" 이다. 같은 인자로 그림자 없이 돈 run_exec_v2(투영 방식 행)와 l2 로 비교한다.
        trace 마다 <out>.shadow.jsonl 한 줄: 함수 번호·호출 자리(run_case/try_group)·step 수·차이·바이트·anvil 처리 시간(RPC)·기능 수.
        anvil 처리 시간 30 s 초과 trace 는 over30 표시. 이 python + 이 실행의 anvil 작업 집합 합이 --limit-gb 를 넘으면 anvil 만 죽이고 종료 코드 3.
  l2  : 두 jsonl 의 행을 case_id 로 맞춰 시간·판 해시·시각·출력 이름을 뺀 전체가 같은지 본다 → <out>.json.
사용:
  .venv/Scripts/python.exe -u evaluation/baselines/harness/shadow_run.py run --limit-gb 4 -- --first 100 --cases ../../Dataset/cases_b --out <이름>
  .venv/Scripts/python.exe -u evaluation/baselines/harness/shadow_run.py l2 --new <투영 실행 이름> --old <그림자 실행 이름> --out <이름>
"""
import collections
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402
import case_v2 as V         # noqa: E402
from mem_probe import mem_of, avail_phys                               # noqa: E402
from proj_probe import raw_rpc, expect_from_struct, proj_rows, STRUCT, _hex   # noqa: E402

FEATURE_OPS = ("CALL", "CALLCODE", "DELEGATECALL", "STATICCALL", "CREATE", "CREATE2", "REVERT", "INVALID",
               "SELFDESTRUCT", "EXTCODESIZE", "SLOAD", "SSTORE")
NORMAL_HALT = {"STOP", "RETURN", "REVERT", "SELFDESTRUCT"}
EXEC = os.path.join(C.RESULTS, "exec")


def features(exp):
    """trace 하나의 기능 수: 관심 op 수, 최대 depth, 비정상 종료(그 depth 의 마지막 step 이 정상 종료 op 가 아님) op."""
    ops = collections.Counter(r[1] for r in exp if r[1] in FEATURE_OPS)
    abn = collections.Counter()
    for i, r in enumerate(exp):
        nxt = exp[i + 1] if i + 1 < len(exp) else None
        if (nxt is None or nxt[2] < r[2]) and r[1] not in NORMAL_HALT:
            abn[r[1]] += 1
    return {"ops": dict(ops), "max_depth": max((r[2] for r in exp), default=0), "abnormal_halt": dict(abn)}


def run(limit_gb, rest):
    import run_exec_v2 as R
    out = rest[rest.index("--out") + 1]
    base = os.path.join(EXEC, out)
    f_sh = open(base + ".shadow.jsonl", "w", encoding="utf-8")
    f_mem = open(base + ".shadow_mem.jsonl", "w", encoding="utf-8")
    limit = limit_gb * 1024 ** 3
    anvils, me = [], os.getpid()
    state = {"fn": None, "trace": 0, "peak_sum": 0}
    t0 = time.perf_counter()
    lock = threading.Lock()

    orig_enter = C.Anvil.__enter__

    def enter(self):
        r = orig_enter(self)
        anvils.append(self.p)
        return r
    C.Anvil.__enter__ = enter

    orig_rf = V.run_function

    def run_function(tid, cases, key):
        state["fn"] = [tid, key, cases[0].get("definition_id") if cases else None]
        state["trace"] = 0
        return orig_rf(tid, cases, key)
    V.run_function = run_function

    def write_row(row):
        with lock:
            f_sh.write(json.dumps(row, ensure_ascii=False, default=str) + "\n"); f_sh.flush()

    def flush_pend():
        """analyze_trace 로 이어지지 않은 trace(예외 경로)의 행을 L1.5 없이 쓴다."""
        pend = state.get("pend")
        if pend is not None:
            state["pend"] = None
            pend[2]["l15"] = "not_analyzed"
            write_row(pend[2])

    orig_an = X.analyze_trace

    def analyze(tr, *a, **k):
        """L1.5(VERIFY_B-2026-12-13-88 §4 권고 1): 같은 trace 의 structLog 와 투영(X.proj_to_struct)을 각각 analyze_trace 에 넣어
        결과 r 이 같은지 본다. 하네스에는 structLog 쪽 r 을 돌려준다(옛 방식 행)."""
        r1 = orig_an(tr, *a, **k)
        pend = state.get("pend")
        if pend is not None and pend[0] is tr:
            state["pend"] = None
            _sl, ps, row = pend
            if ps is None:
                row["l15"] = "no_proj"
            else:
                try:
                    r2 = orig_an(ps, *a, **k)
                    d = _diff_paths(r1, r2)
                    row["l15"] = "same" if not d else "diff"
                    row["l15_paths"] = d[:10]
                except Exception as e:
                    row["l15"] = "error"
                    row["l15_error"] = f"{type(e).__name__}: {str(e)[:200]}"
            write_row(row)
        return r1
    X.analyze_trace = analyze

    def shadow(anvil, tx, overrides=None):
        flush_pend()
        where = sys._getframe(1).f_code.co_name
        state["trace"] += 1
        opt_s, opt_p = dict(STRUCT), {"tracer": X.PROJ_TRACER}
        if overrides:
            opt_s["blockOverrides"] = opt_p["blockOverrides"] = overrides
        row = {"fn": state["fn"], "trace": state["trace"], "where": where, "gas_limit": tx.get("gas")}
        try:
            pr, row["proj_io"] = raw_rpc(anvil.url, "debug_traceCall", [tx, "latest", opt_p], timeout=60)
        except Exception as e:
            pr, row["proj_error"] = None, f"{type(e).__name__}: {str(e)[:200]}"
        try:
            sl, row["struct_io"] = raw_rpc(anvil.url, "debug_traceCall", [tx, "latest", opt_s], timeout=60)
        except Exception as e:
            row["struct_error"] = f"{type(e).__name__}: {str(e)[:200]}"
            row["both_error"] = pr is None
            write_row(row)
            raise          # 옛 trace_call(C.rpc)과 같은 예외를 그대로 올린다 — RPC 오류 = RuntimeError, 시간 초과 = urllib 예외
        exp = expect_from_struct(sl)
        row["steps_struct"] = len(exp)
        row["features"] = features(exp)
        if pr is not None:
            p = proj_rows(pr)
            diffs = [i for i in range(min(len(exp), len(p))) if exp[i] != p[i]]
            row["steps_proj"] = len(p)
            row["l1_step_diffs"] = len(diffs) + abs(len(exp) - len(p))
            row["l1_first"] = [{"k": i, "struct": exp[i], "proj": p[i]} for i in diffs[:3]]
            row["l1_top"] = {"gas": sl.get("gas") == pr.get("gasUsed"),
                             "failed": bool(sl.get("failed")) == (pr.get("error") is not None),
                             "ret": _hex(sl.get("returnValue")) == _hex(pr.get("output"))}
            row["over30"] = row["proj_io"]["sec_rpc"] > 30
        ps = X.proj_to_struct(pr) if pr is not None else None
        del exp, pr
        state["pend"] = (sl, ps, row)      # 행은 analyze_trace(L1.5) 뒤에 쓴다
        return sl
    X.trace_call = shadow

    def sampler(stop):
        while not stop.is_set():
            py = (mem_of(me) or {}).get("ws", 0)
            an = sum((mem_of(p.pid) or {}).get("ws", 0) for p in anvils if p.poll() is None)
            tot = py + an
            state["peak_sum"] = max(state["peak_sum"], tot)
            with lock:
                f_mem.write(json.dumps({"t": round(time.perf_counter() - t0, 1), "fn": (state["fn"] or [None])[0],
                                        "python": py, "anvil": an, "avail_phys": avail_phys()}) + "\n")
                f_mem.flush()
            if tot > limit:
                for p in anvils:
                    if p.poll() is None:
                        p.kill()
                print(f"KILLED: ws_sum {tot / 1024 ** 3:.2f} GiB > limit, fn={state['fn']}", flush=True)
                os._exit(3)
            stop.wait(1.0)

    stop = threading.Event()
    th = threading.Thread(target=sampler, args=(stop,), daemon=True)
    th.start()
    sys.argv = [os.path.join(HERE, "run_exec_v2.py")] + rest
    try:
        R.main()
    finally:
        flush_pend()
        stop.set()
        th.join(timeout=3)
        f_sh.close()
    summarize(base, state["peak_sum"])


def summarize(base, peak_sum):
    rows = [json.loads(l) for l in open(base + ".shadow.jsonl", encoding="utf-8")]
    s = {"traces": len(rows), "peak_ws_sum_gib": round(peak_sum / 1024 ** 3, 2),
         "l1_compared": sum(1 for r in rows if "l1_step_diffs" in r),
         "l1_step_diff_traces": [[r["fn"], r["trace"], r["l1_step_diffs"]] for r in rows if r.get("l1_step_diffs")],
         "l1_top_diff_traces": [[r["fn"], r["trace"], r["l1_top"]] for r in rows if r.get("l1_top") and not all(r["l1_top"].values())],
         "proj_error_n": sum(1 for r in rows if r.get("proj_error") and not r.get("struct_error")),   # 새 하네스라면 trace_error 가 되었을 자리
         "proj_error": [[r["fn"], r["trace"], r["proj_error"]] for r in rows if r.get("proj_error")],
         "l15": dict(collections.Counter(r.get("l15") for r in rows)),
         "l15_diff_traces": [[r["fn"], r["trace"], r.get("l15_paths") or r.get("l15_error")] for r in rows
                             if r.get("l15") in ("diff", "error")],
         "struct_error": [[r["fn"], r["trace"], r["struct_error"], r.get("both_error")] for r in rows if r.get("struct_error")],
         "over30": [[r["fn"], r["trace"], r["proj_io"]["sec_rpc"]] for r in rows if r.get("over30")],
         "proj_sec_rpc_max": max((r["proj_io"]["sec_rpc"] for r in rows if r.get("proj_io")), default=None),
         "struct_sec_rpc_max": max((r["struct_io"]["sec_rpc"] for r in rows if r.get("struct_io")), default=None),
         "proj_bytes_max": max((r["proj_io"]["bytes"] for r in rows if r.get("proj_io")), default=None),
         "struct_bytes_max": max((r["struct_io"]["bytes"] for r in rows if r.get("struct_io")), default=None)}
    feat = {"traces_with_op": collections.Counter(), "abnormal_halt_traces": collections.Counter(),
            "max_depth_traces": collections.Counter(), "fns_with_op": collections.defaultdict(set)}
    for r in rows:
        f = r.get("features")
        if not f:
            continue
        for op in f["ops"]:
            feat["traces_with_op"][op] += 1
            feat["fns_with_op"][op].add(tuple(r["fn"][:2]))
        for op in f["abnormal_halt"]:
            feat["abnormal_halt_traces"][op] += 1
        feat["max_depth_traces"][f["max_depth"]] += 1
    s["features"] = {"traces_with_op": dict(feat["traces_with_op"]),
                     "functions_with_op": {k: len(v) for k, v in feat["fns_with_op"].items()},
                     "abnormal_halt_traces": dict(feat["abnormal_halt_traces"]),
                     "max_depth_traces": {str(k): v for k, v in sorted(feat["max_depth_traces"].items())},
                     "zero_ops": [op for op in FEATURE_OPS if op not in feat["traces_with_op"]]}
    with open(base + ".shadow_summary.json", "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    print("shadow summary: " + json.dumps({k: v for k, v in s.items() if k != "features"}, ensure_ascii=False)[:1500], flush=True)
    print("features: " + json.dumps(s["features"], ensure_ascii=False), flush=True)


# ------------------------------------------------------------------ l2

DROP_KEYS = {"sec_function", "harness_version", "sec", "max_trace_sec", "started"}
# 실행마다 바뀌는 실행 환경 값(VERIFY_B-2026-12-13-88 §4): 벽시계 시각·anvil 인스턴스마다 다른 prevrandao — plan 내용에서 빼고 따로 보고한다
ENV_FIELDS = (("exec_env", "block.timestamp"), ("exec_env", "block.prevrandao"), ("latest_block", "timestamp"))


def _norm(x, path=""):
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if k in DROP_KEYS or k.startswith("sec_") or k.endswith("_sec"):
                continue
            if path.endswith("inject_plan") and k in ("file", "sha256"):   # 파일 이름·해시 대신 plan 내용을 따로 비교한다(l2)
                continue
            out[k] = _norm(v, path + "/" + k)
        return out
    if isinstance(x, list):
        return [_norm(v, path + "[]") for v in x]
    return x


def _diff_paths(a, b, path="", acc=None):
    acc = [] if acc is None else acc
    if type(a) is not type(b):
        acc.append(path)
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                acc.append(path + "/" + k)
            else:
                _diff_paths(a[k], b[k], path + "/" + k, acc)
    elif isinstance(a, list):
        if len(a) != len(b):
            acc.append(path + f"[len {len(a)}≠{len(b)}]")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _diff_paths(x, y, path + f"[{i}]", acc)
    elif a != b:
        acc.append(path)
    return acc


def l2(new, old, out):
    def load(n):
        d = collections.OrderedDict()
        for l in open(os.path.join(EXEC, n + ".jsonl"), encoding="utf-8"):
            r = json.loads(l)
            d[r.get("case_id") or ("no_case", r.get("function_id"))] = r
        return d
    def plan(r):
        f = (r.get("inject_plan") or {}).get("file")
        if not f:
            return None, {}
        with open(os.path.join(EXEC, f), encoding="utf-8") as fp:
            d = json.load(fp)
        env = {}
        for sec, key in ENV_FIELDS:
            if key in (d.get(sec) or {}):
                env[f"{sec}.{key}"] = d[sec].pop(key)
        return d, env

    a, b = load(new), load(old)
    res = {"new": new, "old": old, "rows_new": len(a), "rows_old": len(b),
           "dropped_keys": sorted(DROP_KEYS) + ["sec_*", "*_sec", "inject_plan.file", "inject_plan.sha256 (내용으로 비교)"],
           "env_fields": [f"{s}.{k}" for s, k in ENV_FIELDS],
           "only_new": [str(k) for k in a if k not in b], "only_old": [str(k) for k in b if k not in a],
           "env_differed": [], "mismatch": [], "same_env_diff_only": []}
    same = 0
    for k in a:
        if k not in b:
            continue
        p = _diff_paths(_norm(a[k]), _norm(b[k]))
        pa, ea = plan(a[k])
        pb, eb = plan(b[k])
        p += ["/inject_plan_content" + x for x in _diff_paths(pa, pb)]
        env_keys = sorted(x for x in set(ea) | set(eb) if ea.get(x) != eb.get(x))
        if not p:
            same += 1
            if env_keys:
                res["same_env_diff_only"].append({"case_id": str(k), "env": env_keys})
            continue
        item = {"case_id": str(k), "paths": p[:20], "n_paths": len(p), "env": env_keys}
        (res["env_differed"] if env_keys else res["mismatch"]).append(item)
    res["same_rows"] = same
    with open(os.path.join(EXEC, out + ".json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: (v[:10] if isinstance(v, list) else v) for k, v in res.items()}, ensure_ascii=False)[:3000])


def main():
    argv = sys.argv[1:]
    if argv[0] == "run":
        sep = argv.index("--")
        run(float(argv[argv.index("--limit-gb") + 1]), argv[sep + 1:])
    elif argv[0] == "l2":
        g = lambda k: argv[argv.index(k) + 1]
        l2(g("--new"), g("--old"), g("--out"))
    else:
        raise SystemExit("run | l2")


if __name__ == "__main__":
    main()
