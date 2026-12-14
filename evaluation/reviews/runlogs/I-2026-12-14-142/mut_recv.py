"""(LOG_impl I-142) 돌연변이 대조 — test_gen_cases.boundary_part 를 (m1) _recv_written 끔(늘 None), (m2) 범위 지우기 끔(_is_branch_child 늘 False) 으로 돌린다."""
import contextlib, io, sys
sys.path[:0] = ["temp", "evaluation/Dataset", "."]
import test_gen_cases as T
import ast_conds as AC
mode = sys.argv[1]
if mode == "m1":
    AC.Walk._recv_written = lambda self, base, subst: None
elif mode == "m2":
    AC.Walk._is_branch_child = staticmethod(lambda n, ch: False)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    T.boundary_part()
out = buf.getvalue().splitlines()
fails = [l for l in out if l.startswith("  FAIL")]
print(mode, "FAIL", len(fails))
for l in fails:
    print(l[:150])
