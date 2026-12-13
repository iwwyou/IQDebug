# I-61·I-63·I-64 고치기 전 실행: runlogs/I-2026-12-12-61/before 의 사본(engine_api·ast_conds·base_point·make_cases)으로
# 새 boundary_part(test_gen_cases)와 test_yul_static 을 돌린다. 사용: before_fix_run.py gen|yul
import importlib.util, os, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
B = os.path.join(ROOT, "evaluation", "reviews", "runlogs", "I-2026-12-12-61", "before")
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
for name in ("engine_api", "ast_conds", "make_cases", "base_point"):
    sp = importlib.util.spec_from_file_location(name, os.path.join(B, name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules[name] = m; sp.loader.exec_module(m)
which = sys.argv[1]
path = os.path.join(ROOT, "temp", "test_gen_cases.py" if which == "gen" else "test_yul_static.py")
src = open(path, encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
g = {"__file__": path, "__name__": "t"}
try:
    exec(compile(src, os.path.basename(path), "exec"), g)
    if which == "gen":
        g["boundary_part"]()
    else:
        for k in ("single_source_part", "footprint_part", "chainid_part"):
            try:
                g[k]()
            except Exception:
                traceback.print_exc()
    print("fails", g.get("fails"))
except Exception:
    traceback.print_exc()
    print("crashed before/while running (고치기 전 코드에 새 기능이 없음)")
