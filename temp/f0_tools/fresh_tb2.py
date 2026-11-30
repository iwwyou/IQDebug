import sys, json, io, contextlib, traceback
sys.path.insert(0, r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug\evaluation\Dataset")
sys.path.insert(0, r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug")
import f0_measure as F, engine_api
needle, names = sys.argv[1], sys.argv[2:]
tf = json.loads((F.DS / "target_functions.json").read_text(encoding="utf-8"))
rec = next(r for r in tf["files"] if r["stage"] == "selected" and needle in r["target"])
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
fns = {f["name"]: f for f in rec["functions"] if f["selected"]}
print("TARGET", rec["target"], "DEPS", root)
for name in names:
    f = fns[name]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
            st = s.structure(contract=f["contract"], func=name)
            vals, sk = F.default_values(st.debug_slots)
            ev = s.evaluate(vals, contract=f["contract"], func=name)
        print(name, "ok")
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)
        print(name, "FAIL", type(e).__name__, str(e)[:200])
        for fr in tb[-30:]:
            if "IQDebug" in fr.filename and ".venv" not in fr.filename:
                print("   ", fr.filename.split("IQDebug\\")[-1], fr.lineno, fr.name, "|", (fr.line or "")[:90])
