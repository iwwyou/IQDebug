"""(LOG_impl I-160) test_gen_cases 의 unnamed_part 만 돌린다. 인자 before 면 수정 전 make_cases(before/)를 올려 대조한다."""
import importlib.util, pathlib, runpy, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset"), str(REPO / "temp")]
if len(sys.argv) > 1 and sys.argv[1] == "before":
    spec = importlib.util.spec_from_file_location("make_cases", D / "before" / "make_cases.py")
    m = importlib.util.module_from_spec(spec); sys.modules["make_cases"] = m; spec.loader.exec_module(m)
sys.argv = ["x"]
g = runpy.run_path(str(REPO / "temp" / "test_gen_cases.py"), run_name="tg")
g["unnamed_part"]()
print("fails", g["fails"])
