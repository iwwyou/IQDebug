"""(I-144) 수정 전 engine_api(before/)로 시험 하나를 돌린다 — 새 단언이 수정을 잡는지 대조. 저장소 파일은 건드리지 않는다."""
import os, sys, runpy, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd())
spec = importlib.util.spec_from_file_location("engine_api", os.path.join(here, "before", "engine_api.py"))
m = importlib.util.module_from_spec(spec); sys.modules["engine_api"] = m; spec.loader.exec_module(m)
script = sys.argv[1]; sys.argv = [script]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    print("[before engine_api]", sys.modules["engine_api"].__file__)
