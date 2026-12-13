"""(I-106) 정적 집계에서 unknown 인 함수 하나를 rlimit 을 바꿔 다시 푼다 — 상한 값 정하기. 사용: probe_rlimit.py <definition_id> <rlimit>..."""
import json, sys, pathlib, time
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC
did, lims = sys.argv[1], [int(x) for x in sys.argv[2:]]
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
FIX = {k: v for k, v in MC.CONTEXT.items() if isinstance(v, int)}
FIX.update({"msg.sender": MC.SENDER_ID, "tx.origin": MC.SENDER_ID, "this": MC.SELF_ID})
for r in F.selected_files():
    if not any(f["definition_id"] == did for f in r["functions"]):
        continue
    t = r["target"]; man = man_all[t]; u = SP.unit_of(t)
    root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    w = AC.function_walk(ast, did, rel_of)
    fx = dict(FIX) if w.fn.get("stateMutability") != "payable" else {k: v for k, v in FIX.items() if k != "msg.value"}
    tr0 = ZA.Tr(w, lambda k: True, set(fx)); ZA.soft_list(w, tr0)
    vars_, ni, na = {}, 0, 0
    for k, ts in sorted(tr0.types.items()):
        if k in fx or k in ZA.CTX:
            continue
        b = AC._int_bits(ts.split(" ")[0])
        if b:
            ni += 1; vars_[k] = {"kind": "int", "signed": b[0], "bits": b[1], "pref": min(10 * ni, (1 << (b[1] - (1 if b[0] else 0))) - 1)}
        elif ts == "bool":
            vars_[k] = {"kind": "bool", "pref": True}
        elif ts.startswith("address") or ts.startswith("contract "):
            na += 1; vars_[k] = {"kind": "addr", "pref": MC.ALIAS_HEX_BASE + na}
    for lim in lims:
        ZA.RLIMIT = lim
        rec = {"untranslated": []}
        tr = ZA.Tr(w, lambda k: k in vars_, set(fx))
        zp, forms = ZA.build(w, tr, vars_, fx, sorted({0, MC.SELF_ID, MC.SENDER_ID} | {v["pref"] for v in vars_.values() if v["kind"] == "addr"}), rec)
        pinned = set(w.fixed_keys) | set(w.array_index_keys) | set(w.array_index_direct) | set(w.enum_casts)
        t0 = time.perf_counter()
        out, info = ZA.solve(zp, forms, vars_, pinned)
        sys.path.insert(0, str(pathlib.Path(__file__).parent))
        from scan_mem import mem
        ws, peak = mem()
        print(lim, info["status"], info.get("unknown_reason"), info["calls"], len(out), "%.1fs" % (time.perf_counter() - t0),
              "ws %d MB peak %d MB" % (ws, peak), flush=True)
    break
