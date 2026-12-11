"""실행 기록 장치(exec_record.py)를 합성 계약(cases/synthetic/src/Synth.sol)으로 맞춘다 — S0 Vault 에 없는 경로.

사용: .venv/Scripts/python.exe evaluation/baselines/harness/run_exec_synth.py
출력: harness/results/exec/synthetic.jsonl, 검사 결과는 콘솔.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C          # noqa: E402
import exec_record as X     # noqa: E402

SENDER = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
OTHER = "0x0000000000000000000000000000000000001234"
DEAD = "0x000000000000000000000000000000000000dEaD"
MAXU = 2 ** 256 - 1
SRC_LINES = open(os.path.join(HERE, "cases", "synthetic", "src", "Synth.sol"), encoding="utf-8").read().splitlines()


def line_of(text, nth=1):
    """Synth.sol 에서 text 를 담은 nth 번째 줄 번호 (기대값을 줄 번호로 하드코딩하지 않으려고)."""
    hits = [i + 1 for i, l in enumerate(SRC_LINES) if text in l]
    return hits[nth - 1]


def cast(*args):
    rc, out, _ = C.run([C.CAST, *args])
    if rc != 0:
        raise RuntimeError(out)
    return out.strip().splitlines()[-1]


# (이름, 함수 시그니처, 인자, Synth storage 덮어쓰기, mock storage 덮어쓰기, 기대값)
# Synth 기본 storage: owner = SENDER, token = mock, logic = Logic, arr = [7].  mock 기본: ret = 50, fail = false.
CASES = [
    ("setX_owner", "setX(uint256)", ["3"], {}, {}, {"exit": "normal", "E1": True, "modifier_min": 1}),
    ("setX_nonowner", "setX(uint256)", ["3"], {"owner": OTHER}, {},
     {"exit": "revert", "E1": False, "msg": "owner", "line": line_of('require(msg.sender == owner'), "cause": "target"}),
    ("guarded_ok", "guarded(uint256)", ["5"], {}, {}, {"exit": "normal", "E1": True, "E2": True, "gp": 1}),
    ("guarded_zero", "guarded(uint256)", ["0"], {}, {},
     {"exit": "revert", "E1": True, "E2": False, "gp": 1, "msg": "zero", "line": line_of('require(a > 0'),
      "cause": "target", "guard_revert": True}),
    ("inc_overflow", "inc(uint256)", [str(MAXU)], {}, {},
     {"exit": "panic", "panic": "0x11", "line": line_of("return a + 1"), "cause": "target"}),
    ("div_zero", "div(uint256)", ["0"], {}, {},
     {"exit": "panic", "panic": "0x12", "line": line_of("return 10 / a"), "cause": "target"}),
    ("at_oob", "at(uint256)", ["5"], {}, {},
     {"exit": "panic", "panic": "0x32", "line": line_of("return arr[i]"), "cause": "target"}),
    ("bal_mock_reverts", "bal()", [], {}, {"fail": 1},
     {"exit": "revert", "msg": "mock", "line": line_of('require(!fail, "mock")', 1), "cause": "environment"}),
    ("bal_codeless", "bal()", [], {"token": DEAD}, {},
     {"exit": "revert", "line": line_of("return token.balanceOf(msg.sender)"), "cause": "environment"}),
    ("need_low", "need(uint256)", ["100"], {}, {},
     {"exit": "revert", "msg": "low", "line": line_of('require(b >= amt'), "cause": "target_on_env_value",
      "env_calls": 1}),
    ("need_ok", "need(uint256)", ["10"], {}, {}, {"exit": "normal", "env_calls": 1}),
    ("needFirst_big", "needFirst(uint256)", ["200"], {}, {},
     {"exit": "revert", "msg": "big", "line": line_of('require(amt < 100'), "cause": "target", "env_calls": 0}),
    ("take_zero", "take(uint256)", ["1"], {}, {"ret": 0},
     {"exit": "revert", "msg": "pull", "line": line_of('require(ok, "pull")'), "cause": "target_on_env_value",
      "env_calls": 1}),
    ("delegate", "del()", [], {}, {}, {"exit": "normal", "outside_min": 1, "sload_slot0_at_target": True}),
    ("same_cell", "same()", [], {"m_owner": 5, "m_sender": 5}, {}, {"exit": "normal", "ret": 10, "merged": 1}),
    ("same_cell_conflict", "same()", [], {"m_owner": 5, "m_sender": 6}, {}, {"inject_error": True}),
    ("origin_is_sender", "who()", [], {}, {}, {"exit": "normal", "ret": 1}),
    ("poke_codeless", "poke()", [], {"token": DEAD}, {},
     {"exit": "revert", "line": line_of("IVoid(address(token)).ping()"), "cause": "environment", "codeless_via": "EXTCODESIZE"}),
    ("context", "ctx()", [], {}, {}, {"exit": "normal", "context": {"block.timestamp": 1700000000, "block.number": 18000000,
                                                                     "block.chainid": 1},
                                       "words": [1700000000, 18000000, 1]}),
]


def main():
    case = {"case_id": "synthetic", "solc": "0.8.38"}
    b = X.build(case, {"dir": os.path.join(HERE, "cases", "synthetic")})
    if not b["ok"]:
        print(b["log"])
        sys.exit(1)
    idx, cmap = X.AstIndex(b), X.CodeMap(b)
    key = lambda n: next(k for k, a in b["arts"].items() if a["name"] == n)
    out_path = os.path.join(C.RESULTS, "exec", "synthetic.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    allok = True
    with C.Anvil(chain_id=1, manual_mining=True) as anvil, open(out_path, "w", encoding="utf-8") as fo:
        synth, _ = X.deploy(anvil, b, key("Synth"))
        mock, _ = X.deploy(anvil, b, key("MockToken"))
        logic, _ = X.deploy(anvil, b, key("Logic"))
        arr0 = int(cast("keccak", "0x" + format(5, "064x")), 16)
        for name, sig, args, s_over, m_over, e in CASES:
            print(f"\n######## {name}  {sig} {args}")
            owner = s_over.get("owner", SENDER)
            slot_vals = {"x": (0, 0), "owner": (1, int(owner, 16)), "token": (2, int(s_over.get("token", mock), 16)),
                         "logic": (3, int(logic, 16)), "arr.length": (5, 1), "arr[0]": (arr0, 7)}
            if "m_owner" in s_over:
                slot_vals["m[owner]"] = (int(cast("index", "address", owner, "4"), 16), s_over["m_owner"])
                slot_vals["m[msg.sender]"] = (int(cast("index", "address", SENDER, "4"), 16), s_over["m_sender"])
            writes = [(synth, sl, v, n) for n, (sl, v) in slot_vals.items()]
            writes += [(mock, 0, m_over.get("ret", 50), "mock.ret"), (mock, 1, m_over.get("fail", 0), "mock.fail")]
            snap = C.rpc(anvil.url, "evm_snapshot", [])
            ok = True

            def c(label, got, want):
                nonlocal ok
                good = got == want
                ok &= good
                print(f"  [{'OK' if good else 'FAIL'}] {label}: got={got} want={want}")

            try:
                merged = X.inject(anvil, writes)
            except ValueError as ex:
                c("inject stops on same-cell conflict", True, e.get("inject_error", False))
                print("   ", ex)
                C.rpc(anvil.url, "evm_revert", [snap])
                allok &= ok
                continue
            if e.get("inject_error"):
                c("inject stops on same-cell conflict", False, True)
            fname = sig.split("(")[0]
            ptypes = [t for t in sig[len(fname) + 1:-1].split(",") if t]
            fd = idx.target_function("Synth", fname, ptypes)
            tx = {"from": SENDER, "to": synth, "data": cast("calldata", sig, *args), "gas": hex(30_000_000)}
            ov, unsup = X.block_overrides(e.get("context"))
            assert not unsup, unsup
            tr = X.trace_call(anvil, tx, ov)
            r = X.analyze_trace(tr, b, idx, cmap, anvil, synth, {sl for sl, _ in slot_vals.values()}, fd,
                                mock_addrs=[mock])
            C.rpc(anvil.url, "evm_revert", [snap])
            r["same_cell_merged"] = merged
            fo.write(json.dumps({"case_id": name, **r}, ensure_ascii=False) + "\n")
            ex = r["exit"]
            print("  stmts:", [(s["file"], s["line"], s["kind"], s["visits"]) for s in r["statements"]])
            print("  exit:", {k: v for k, v in ex.items() if k not in ("return_data", "revert_at_top")})
            c("exit", ex["kind"], e["exit"])
            for k_e, k_r in (("E1", "E1"), ("E2", "E2"), ("gp", "guard_prefix_len"), ("guard_revert", "guard_revert")):
                if k_e in e:
                    c(k_r, r.get(k_r), e[k_e])
            if "msg" in e:
                c("error string", ex.get("error_string"), e["msg"])
            if "panic" in e:
                c("panic code", ex.get("panic_code"), e["panic"])
            if "line" in e:
                c("revert line", (ex.get("revert_location") or {}).get("line"), e["line"])
            if "cause" in e:
                c("cause", ex.get("cause"), e["cause"])
            if "env_calls" in e:
                c("env calls", len(r["env_calls"]), e["env_calls"])
            if "modifier_min" in e:
                c("modifier statements ≥", r["depth"]["modifier_distinct"] >= e["modifier_min"], True)
            if "outside_min" in e:
                c("statements outside target contract ≥", r["depth"]["distinct_outside"] >= e["outside_min"], True)
            if "sload_slot0_at_target" in e:
                c("SLOAD slot 0 at Synth storage (delegatecall)",
                  any(s["address"] == synth.lower() and s["slot"] == "0x0" for s in r["sloads"]), True)
            if "ret" in e:
                c("return", int(ex["return_data"], 16), e["ret"])
            if "codeless_via" in e:
                c("codeless detected via", [x["via"] for x in r["codeless_calls"]], [e["codeless_via"]])
            if "words" in e:
                rv = ex["return_data"][2:]
                c("return words", [int(rv[i:i + 64], 16) for i in range(0, len(rv), 64)], e["words"])
            if "merged" in e:
                c("same-cell merges", len(merged), e["merged"])
            allok &= ok
    print(f"\n{'PASS' if allok else 'FAIL'} → {out_path}")
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
