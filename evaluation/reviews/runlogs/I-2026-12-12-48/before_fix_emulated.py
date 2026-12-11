# I-48 고치기 전 동작 흉내: AST 외부 호출 정보를 비우고 칸을 넘는 인자 판정을 꺼(varying_iface_keys = set(), contract_calls = []) test_gen_cases.ext_call_part 를 돌린다.
#   수정 전 생성기는 이 정보가 없었으므로 같은 결과다(수정 전 사본을 떠 두지 못함 — LOG_impl I-48).
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import ast_conds as AC
AC.Walk.varying_iface_keys = lambda self: set()
_orig = AC.Walk.__init__
def _init(self, *a, **k):
    _orig(self, *a, **k); self.contract_calls = []
AC.Walk.__init__ = _init
AC.Walk.iface_args = lambda self: {}
import make_cases as MC
MC.Builder._blank_cross_slot_varying = lambda self: None   # 칸을 넘는 인자 판정도 끈다
src = open(os.path.join(ROOT, "temp", "test_gen_cases.py"), encoding="utf-8").read().split('\nif __name__ == "__main__":')[0]
g = {"__file__": os.path.join(ROOT, "temp", "test_gen_cases.py"), "__name__": "t"}
exec(compile(src, "test_gen_cases.py", "exec"), g)
g["ext_call_part"]()
print("fails", g["fails"])
