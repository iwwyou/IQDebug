"""(LOG_impl I-161) 수정 전(before2 = I-161 1부 뒤, 미구현 요약 전) Evaluation·IReturnKey 를 sys.modules 에 올려 test_self_cast_call 을 돌린다 — 저장소 파일은 건드리지 않는다."""
import importlib.util, pathlib, runpy, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path.insert(0, str(REPO))
import Interpreter.Semantics as S  # noqa: E402
for name in ("IReturnKey", "Evaluation"):
    spec = importlib.util.spec_from_file_location("Interpreter.Semantics." + name, D / "before2" / (name + ".py"))
    m = importlib.util.module_from_spec(spec); sys.modules["Interpreter.Semantics." + name] = m
    setattr(S, name, m); spec.loader.exec_module(m)
sys.argv = ["x"]
runpy.run_path(str(REPO / "temp" / "test_self_cast_call.py"), run_name="__main__")
