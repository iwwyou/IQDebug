# I-56 고치기 전 실행: before/ 의 ast_conds.py·base_point.py(d2-b.1)를 먼저 올리고 새 test_gen_cases.boundary_part 를 돌린다.
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
for name in ("ast_conds", "base_point"):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, "before", name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules[name] = m; sp.loader.exec_module(m)
src = open(os.path.join(ROOT, "temp", "test_gen_cases.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
g = {"__file__": os.path.join(ROOT, "temp", "test_gen_cases.py"), "__name__": "t"}
exec(compile(src, "test_gen_cases.py", "exec"), g)
g["boundary_part"]()
print("fails", g["fails"])
