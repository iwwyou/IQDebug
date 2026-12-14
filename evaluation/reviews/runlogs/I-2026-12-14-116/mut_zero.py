# (I-116) 돌연변이 확인: 인자 off = zero_roots 를 끔 / brackets = 첫 구현의 `(` 거름(괄호 밖만 보지 않음). 함수 이름·파라미터를 인자로.
# 사용: mut_zero.py <off|brackets> <fn> <param,...>
import sys, os, io, contextlib
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset"), os.path.join(ROOT, "temp")]
sys.argv_ = list(sys.argv)
sys.argv = ["x"]
import z3_ast as Z3A
import test_gen_cases as T
if sys.argv_[1] == "off":
    Z3A.zero_roots = lambda b: set()
else:
    Z3A._outside_brackets = lambda k: k
import engine_api, make_cases as MC, base_point as BPm
from Dependencies.main import slice_solidity
fn = sys.argv_[2]; params = [{"name": x, "type": "uint256"} for x in sys.argv_[3].split(",")]
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(); s.analyze(slice_solidity(T.BP_SRC), contract="BP", func=fn)
    s.set_target_param_types([p["type"] for p in params]); st = s.structure(contract="BP", func=fn)
w = T.walk_of(T.BP_SRC, "BP", fn)
kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "BP"), "index_kind": s._index_kind_of,
      "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
      "recv_resolved": w.recv_resolved(), "env_reads": w.env_reads, "value_transfers": w.value_transfers,
      "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
body, inv = BPm.build_case({"params": params, "contract": "BP", "name": fn, "sig": fn}, st.debug_slots, kw, w)
z = body["base_point"]["z3"]
print("status", z["status"], "unfilled_zero", z.get("unfilled_zero"), "untranslated", [(u["kind"], u["why"]) for u in z["untranslated"]])
