"""(I-117·I-118) 27-61 조건마다 음성 회귀의 돌연변이 확인 — 조건 하나를 끈 코드로 케이스를 만들어 unfilled_zero 가 생기는지(생겨야 그 음성 단언이 그 조건을 지킨다).
사용: mut118.py <final|loops|loopsany|written|placed|dyn|tool> <fn>  (loopsany = I-118 뿌리 수준 반복 쓰기만 끔, loops = 이름·뿌리 둘 다 끔)"""
import sys, os, io, re, contextlib
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset"), os.path.join(ROOT, "temp")]
mode, fn = sys.argv[1], sys.argv[2]
sys.argv = ["x"]
import z3_ast as Z3A
import make_cases as MC
import test_gen_cases as T
_zm = Z3A.Tr._zero_mark
if mode == "loops":
    Z3A.Tr._zero_mark = lambda self, r, n, snap, written: _zm(self, r, n, {**snap, "loops": [], "loops_any": frozenset()}, written)
elif mode == "loopsany":
    Z3A.Tr._zero_mark = lambda self, r, n, snap, written: _zm(self, r, n, {**snap, "loops_any": frozenset()}, written)
elif mode == "written":
    Z3A.Tr._zero_mark = lambda self, r, n, snap, written: _zm(self, r, n, {**snap, "written_any": frozenset()}, set())
elif mode == "dyn":
    Z3A._STATIC = re.compile(r".*")
elif mode in ("placed", "tool"):
    def zr(b):
        st = {Z3A._root(s.key) for s in b.slots if s.kind == "StateVar"}
        placed = {Z3A._root(k) for _s, k, _v in b.placed}
        gen, tool = set(), set()
        for u in b.unfilled:
            k = str(u.get("slot") or "").replace(" ", "")
            if not k or "(" in Z3A._outside_brackets(k):
                continue
            r = Z3A._root(k)
            if r not in st:
                continue
            code, by = MC.classify_unfilled(u.get("reason"))
            (gen if by == "generator" and code != "receiver_unresolved" else tool).add(r)
        return gen - placed if mode == "tool" else gen - tool
    Z3A.zero_roots = zr
import engine_api, base_point as BPm
from Dependencies.main import slice_solidity
params = {"loopUse": ["v"], "loopPtr": ["v"], "loopCall": ["v"]}.get(fn, ["v", "i"])
params = [{"name": x, "type": "uint256"} for x in params]
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(); s.analyze(slice_solidity(T.BP_SRC), contract="BP", func=fn)
    s.set_target_param_types([p["type"] for p in params]); st = s.structure(contract="BP", func=fn)
w = T.walk_of(T.BP_SRC, "BP", fn)
kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "BP"), "index_kind": s._index_kind_of,
      "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
      "recv_resolved": w.recv_resolved(), "env_reads": w.env_reads, "value_transfers": w.value_transfers,
      "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
body, inv = BPm.build_case({"params": params, "contract": "BP", "name": fn, "sig": fn}, st.debug_slots, kw, w)
MC.annotate_unfilled(body)
z = body["base_point"]["z3"]
print(mode, fn, "| zero", z.get("unfilled_zero"), "| status", z["status"], "| untr", [(u["kind"], u["why"]) for u in z["untranslated"]],
      "| unfilled", [(u["slot"], u["code"], u["by"]) for u in body["unfilled"]], "| placed", sorted(k for k in body["iqdebug"] if not k.startswith(("v", "i", "msg"))))
