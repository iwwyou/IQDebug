import contextlib, io, json, os, sys, traceback
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = r"C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug"
sys.path[:0] = [ROOT, ROOT + "/evaluation/Dataset"]; os.chdir(ROOT)
import engine_api, f0_measure as F
target, contract, func = sys.argv[1], sys.argv[2], sys.argv[3]
case = json.load(open(sys.argv[4], encoding="utf-8")) if len(sys.argv) > 4 else {"iqdebug": {}}
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
rec = next(r for r in F.selected_files() if r["target"] == target)
f = next(x for x in rec["functions"] if x["contract"] == contract and x["name"] == func)
root = F.DEPS / info["deps"]
source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
with contextlib.redirect_stdout(io.StringIO()):
    s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
    s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=contract, func=func)
import Interpreter.Semantics.Evaluation as EV
_orig = EV.Evaluation.evaluate_library_function_call_context if hasattr(EV, "Evaluation") else None
cls = next(v for v in vars(EV).values() if isinstance(v, type) and hasattr(v, "evaluate_library_function_call_context"))
_o = cls.evaluate_library_function_call_context
def _w(self, expr, variables, imp, cfg):
    if imp is None and cfg is not None and len(getattr(cfg, "parameters", []) or []) != len(expr.arguments or []):
        fr = getattr(expr, "function", None)
        sys.__stdout__.write("IMPLICIT None: fn=%s base=%r args=%d\n" % (getattr(cfg, "function_name", None), getattr(getattr(fr, "base", None), "__dict__", fr), len(expr.arguments or [])))
    return _o(self, expr, variables, imp, cfg)
cls.evaluate_library_function_call_context = _w
try:
    with contextlib.redirect_stdout(io.StringIO()):
        s.evaluate(case["iqdebug"], contract=contract, func=func)
    print("ok")
except Exception:
    traceback.print_exc(limit=-14)
