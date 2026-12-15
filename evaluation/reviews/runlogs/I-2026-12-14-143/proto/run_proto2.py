import os, sys, runpy, importlib.util
proto = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())
spec = importlib.util.spec_from_file_location("engine_api", os.path.join(proto, "engine_api.py"))
m = importlib.util.module_from_spec(spec); sys.modules["engine_api"] = m; spec.loader.exec_module(m)
script = sys.argv[1]; sys.argv = [script]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    import engine_api; print("[proto engine_api]", engine_api.__file__)
