"""ve.merge evaluate 시간 — I-61 전 engine_api 사본 vs 현재 (I-64). 사용: time_merge_old_engine.py <engine_api 파일>"""
import contextlib, glob, importlib.util, io, json, os, sys, time
ROOT = os.getcwd(); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
sp = importlib.util.spec_from_file_location("engine_api", sys.argv[1]); m = importlib.util.module_from_spec(sp)
sys.modules["engine_api"] = m; sp.loader.exec_module(m)
import f0_measure as F
did = open("evaluation/reviews/runlogs/I-2026-12-12-64/merge_def.txt", encoding="utf-8").read().strip()
rec = next(r for r in F.selected_files() if any(f["definition_id"] == did for f in r["functions"]))
f = next(f for f in rec["functions"] if f["definition_id"] == did)
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = m.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=f["name"])
old = next(json.load(open(p, encoding="utf-8")) for p in glob.glob("evaluation/reviews/runlogs/I-2026-12-12-64/cases_b_d2b2/*/ve.merge*.json"))
t = time.time()
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s.evaluate(old["iqdebug"], contract=f["contract"], func=f["name"])
print(os.path.basename(os.path.dirname(sys.argv[1])), "evaluate(b2 input) %.1fs" % (time.time() - t))
