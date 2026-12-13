"""ve.merge 단계별 시간 (I-64) — d2-b.3 에서 func_timeout(300 s)."""
import contextlib, glob, io, json, os, sys, time
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
os.environ["IQDEBUG_GEN_MODE"] = "boundary"
import f0_measure as F, gen_cases as G, ast_conds as AC, make_cases as MC, base_point as BP, engine_api
did = open(os.path.join(ROOT, "evaluation/reviews/runlogs/I-2026-12-12-64/merge_def.txt"), encoding="utf-8").read().strip()
rec = next(r for r in F.selected_files() if any(f["definition_id"] == did for f in r["functions"]))
f = next(f for f in rec["functions"] if f["definition_id"] == did)
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
T = time.time
t = T()
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=f["name"]); ia = s.index_vars_info()
print("analyze+structure %.1fs" % (T() - t)); t = T()
ast, rel_of = G._ast_for(rec["target"], man); walk = AC.function_walk(ast, did, rel_of)
kw = {"elem_slot": s.match_slot, "index_kind": s._index_kind_of, "rule_a_unknown": ia["unknown"],
      "constants": AC.contract_constants(ast, walk.tc), "ireturn_varying": walk.varying_iface_keys(), "contract_calls": walk.contract_calls,
      "iface_args": walk.iface_args(), "recv_resolved": walk.recv_resolved(), "env_reads": walk.env_reads, "value_transfers": walk.value_transfers,
      "write_paths": (walk.pure_write_paths, walk.read_paths), "key_resolved": walk.key_resolved}
body, inv = BP.build_case(f, st.debug_slots, kw, walk)
print("ast+build_case %.1fs" % (T() - t)); t = T()
old = next(json.load(open(p, encoding="utf-8")) for p in glob.glob("evaluation/reviews/runlogs/I-2026-12-12-64/cases_b_d2b2/*/ve.merge*.json"))
diff = {k: (old["iqdebug"].get(k), body["iqdebug"].get(k)) for k in sorted(set(old["iqdebug"]) | set(body["iqdebug"])) if old["iqdebug"].get(k) != body["iqdebug"].get(k)}
print("iqdebug diff vs d2-b.2:", json.dumps(diff, ensure_ascii=False)[:1500])
print("loop_bound_value", body["base_point"].get("loop_bound_value"), "array_len", body["base_point"].get("array_len"))
for name, iq in (("b2", old["iqdebug"]), ("b3", body["iqdebug"])):
    t = T()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s.evaluate(iq, contract=f["contract"], func=f["name"])
    print("evaluate(%s) %.1fs" % (name, T() - t))
