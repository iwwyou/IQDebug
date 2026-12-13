# I-56 두 번째 수정(호출 반환·대입 왼쪽 index) 전 실행: before2/ast_conds.py 로 새 boundary_part 를 돌린다.
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
sp = importlib.util.spec_from_file_location("ast_conds", os.path.join(HERE, "before2", "ast_conds.py"))
m = importlib.util.module_from_spec(sp); sys.modules["ast_conds"] = m; sp.loader.exec_module(m)
src = open(os.path.join(ROOT, "temp", "test_gen_cases.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
g = {"__file__": os.path.join(ROOT, "temp", "test_gen_cases.py"), "__name__": "t"}
exec(compile(src, "test_gen_cases.py", "exec"), g)
g["boundary_part"]()
print("fails", g["fails"])
