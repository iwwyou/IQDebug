"""실행 기록 장치(exec_record.py)를 S0 세 케이스로 맞춘다.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/run_exec_s0.py
출력: harness/results/exec/s0.jsonl (케이스당 한 줄), 검사 결과는 콘솔.
기대값은 손 실행(케이스 expected_*)과 Vault.sol 을 손으로 센 문장 수다.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402
import workflows as W       # noqa: E402

# Vault.sol 손 계산: withdraw 본문 5 문장(15–19). _afterFee: 23 선언, for, i=0, i++, 25 대입, 27 return = 6 문장.
# 반복 3 회 → for 헤더(조건) 4 회, 25 줄 3 회, i++ 3 회.
EXPECT = {
    "s0_vault_withdraw": {"exit": "normal", "distinct": 11, "E1": True, "E2": True, "guard_prefix_len": 2,
                          "line_visits": {25: 3}},
    "s0_vault_withdraw_revert": {"exit": "revert", "revert_line": 16, "distinct": 2, "E1": True, "E2": False,
                                 "guard_prefix_len": 2, "error_string": "insufficient"},
    "s0_vault_afterfee": {"exit": "normal", "distinct": 6, "E1": True, "E2": True, "guard_prefix_len": 0,
                          "line_visits": {25: 3}},
}


def stage(rec, name, ok, reason=None):
    rec["H"][name] = {"ok": ok, "reason": reason}
    return ok


def run_case(path):
    case = C.load_case(path)
    rec = {"function_id": f"{case['contract']}.{case['function']}", "case_id": case["case_id"],
           "case_kind": case.get("case_kind", "S0"), "H": {}}
    t0 = time.perf_counter()
    base = C.prepare_base(case)
    b = X.build(case, base)
    if not stage(rec, "H1_build", b["ok"], b.get("reason")):
        return rec, case
    idx = X.AstIndex(b)
    cmap = X.CodeMap(b)
    fname = case["function"].split("(")[0]
    target_fd = idx.target_function(case["contract"], fname, [p["type"] for p in case["params"]])
    key = next((k for k, a in b["arts"].items() if a["name"] == base["deploy"]), None)
    with C.Anvil(manual_mining=True) as anvil:
        addr, why = X.deploy(anvil, b, key) if key else (None, "artifact_not_found")
        if not stage(rec, "H2_materialize", addr is not None, why):
            return rec, case
        snap = C.rpc(anvil.url, "evm_snapshot", [])
        for s in base["slots"]:
            C.rpc(anvil.url, "anvil_setStorageAt", [addr, C.u256_hex(int(s["slot"], 16)), C.u256_hex(s["value"])])
        tx = {"from": case["sender"], "to": addr, "data": W._calldata(case, base), "gas": hex(30_000_000)}
        tr = X.trace_call(anvil, tx)
        r = X.analyze_trace(tr, b, idx, cmap, anvil, addr, {int(s["slot"], 16) for s in base["slots"]}, target_fd)
        C.rpc(anvil.url, "evm_revert", [snap])
    stage(rec, "H3_execute", r["n_steps"] > 0 and r["E1"] is not None, None if target_fd else "target_not_found")
    stage(rec, "H4_observe", any(s["file"] == case["file"] for s in r["statements"]), None)
    rec.update(r)
    rec["sec"] = round(time.perf_counter() - t0, 3)
    return rec, case


def check(rec, cid):
    e = EXPECT[cid]
    ok = True

    def c(label, got, want):
        nonlocal ok
        good = got == want
        ok &= good
        print(f"  [{'OK' if good else 'FAIL'}] {label}: got={got} want={want}")

    c("H1–H4", all(v["ok"] for v in rec["H"].values()), True)
    if "exit" not in rec:
        return False
    c("exit", rec["exit"]["kind"], e["exit"])
    c("distinct statements in target contract", rec["depth"]["distinct_in_target_contract"], e["distinct"])
    c("E1", rec["E1"], e["E1"])
    c("E2", rec["E2"], e["E2"])
    c("guard prefix", rec["guard_prefix_len"], e["guard_prefix_len"])
    for line, n in e.get("line_visits", {}).items():
        c(f"line {line} visits", sum(s["visits"] for s in rec["statements"] if s["line"] == line), n)
    if "revert_line" in e:
        c("revert line", (rec["exit"]["revert_location"] or {}).get("line"), e["revert_line"])
        c("revert cause", rec["exit"]["cause"], "target")
        c("error string", rec["exit"]["error_string"], e["error_string"])
    c("SLOAD not in case (unwritten)", rec["sload_summary"]["target_not_in_case_unwritten"], [])
    return ok


def main():
    out_dir = os.path.join(C.RESULTS, "exec")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "s0.jsonl")
    allok = True
    with open(out, "w", encoding="utf-8") as f:
        for cid in EXPECT:
            print(f"\n######## {cid}")
            rec, _ = run_case(os.path.join(HERE, "cases", cid + ".json"))
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print("  statements:", [(s["line"], s["kind"], s["visits"]) for s in rec.get("statements", [])])
            print("  depth:", rec.get("depth"), "exit:", {k: v for k, v in rec.get("exit", {}).items() if k != "return_data"})
            print("  sloads:", [(s["slot"][:10], s["value"], s["written_before"], s["in_case"]) for s in rec.get("sloads", [])])
            allok &= check(rec, cid)
    print(f"\n{'PASS' if allok else 'FAIL'} → {out}")
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
