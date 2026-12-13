"""F0 측정(f0_measure.worker)과 같은 순서로 ve.merge 를 한 번 — index_vars_info() 를 먼저 불러 규칙 A 인덱스 변수 칸을 값 하나로 (I-66 (4))."""
import contextlib, io, json, os, sys, time
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset"); sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, engine_api
did = open(os.path.join(ROOT, "evaluation/reviews/runlogs/I-2026-12-12-64/merge_def.txt"), encoding="utf-8").read().strip()
rec = next(r for r in F.selected_files() if any(f["definition_id"] == did for f in r["functions"]))
f = next(f for f in rec["functions"] if f["definition_id"] == did)
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=f["name"]); s.index_vars_info()
vals, _ = F.default_values(st.debug_slots)
print("index-var slots:", sorted(x.key for x in st.debug_slots if getattr(x, "indexVar", None)))
print("_from/_to input:", vals.get("_from"), vals.get("_to"))
t = time.time()
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    ev = s.evaluate(vals, contract=f["contract"], func=f["name"])
print("evaluate %.2fs" % (time.time() - t))
cfg = ev.cfg
bot = sum(1 for n in cfg.nodes if any(str(v).strip() in ("⊥",) or "⊥" in str(v) for v in (n.state or {}).values()))
print("nodes", len(cfg.nodes), "nodes with ⊥ value", bot, "callees", len(ev.callees or {}))
for n in sorted(cfg.nodes, key=lambda n: n.src_line or -1):
    if n.src_line in (975, 976, 977):
        print(" ", n.src_line, n.name, "_from", (n.state or {}).get("_from"), "_to", (n.state or {}).get("_to"))
