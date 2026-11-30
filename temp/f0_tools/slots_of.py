import sys, json, io, contextlib
sys.path.insert(0, r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug\evaluation\Dataset")
sys.path.insert(0, r"C:\Users\isjeon\PycharmProjects\pythonProject\IQDebug")
import f0_measure as F, engine_api
needle, name = sys.argv[1], sys.argv[2]
tf = json.loads((F.DS / "target_functions.json").read_text(encoding="utf-8"))
rec = next(r for r in tf["files"] if r["stage"] == "selected" and needle in r["target"])
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
f = {f["name"]: f for f in rec["functions"] if f["selected"]}[name]
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=name)
vals, sk = F.default_values(st.debug_slots)
for d in st.debug_slots:
    print(d.kind, d.key, d.valueKind, "req" if d.requiresIndex else "", d.containerKind or "", d.varMode, d.varModeReason or "", "IN" if d.key in vals else "")
print("EXTRA", [k for k in vals if k not in {d.key for d in st.debug_slots}])
