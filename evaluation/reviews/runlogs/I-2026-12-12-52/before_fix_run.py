# I-52 고치기 전 실행: runlogs/I-2026-12-12-52/before/ 의 사본(ast_conds·make_cases·gen_cases)을 먼저 올리고 새 test_gen_cases.ext_call_part 를 돌린다.
#   사본에는 recv_resolved 가 없으므로 그 키만 빈 값으로 맞춘다(수신자 풀기 없음 = 고치기 전 동작).
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
for name in ("ast_conds", "make_cases", "gen_cases"):
    sp = importlib.util.spec_from_file_location(name, os.path.join(HERE, "before", name + ".py"))
    m = importlib.util.module_from_spec(sp); sys.modules[name] = m; sp.loader.exec_module(m)
import ast_conds as AC, make_cases as MC
AC.Walk.recv_resolved = lambda self: {}
_init = MC.Builder.__init__
def _i(self, *a, **k):
    k.pop("recv_resolved", None); _init(self, *a, **k)
MC.Builder.__init__ = _i
src = open(os.path.join(ROOT, "temp", "test_gen_cases.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
g = {"__file__": os.path.join(ROOT, "temp", "test_gen_cases.py"), "__name__": "t"}
exec(compile(src, "test_gen_cases.py", "exec"), g)
g["ext_call_part"]()
print("fails", g["fails"])
