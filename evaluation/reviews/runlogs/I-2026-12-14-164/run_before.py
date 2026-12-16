"""(LOG_impl I-164) 수정 전 engine_api·Analyzer/IndexDeps(before/)를 sys.modules 에 올려 test_dispatch_slots 를 돌린다 — 저장소 파일은 건드리지 않는다."""
import importlib.util, pathlib, runpy, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path.insert(0, str(REPO))
import Analyzer  # noqa: E402
for mod, fn in (("Analyzer.IndexDeps", "IndexDeps.py"), ("engine_api", "engine_api.py")):
    spec = importlib.util.spec_from_file_location(mod, D / "before" / fn)
    m = importlib.util.module_from_spec(spec); sys.modules[mod] = m
    if mod.startswith("Analyzer."):
        setattr(Analyzer, "IndexDeps", m)
    spec.loader.exec_module(m)
sys.argv = ["x"]
runpy.run_path(str(REPO / "temp" / "test_dispatch_slots.py"), run_name="__main__")
