"""scalars 에 holders 가 들어가는 지점 추적 (I-64)."""
import contextlib, io, json, os, sys, traceback
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, engine_api
_orig_add = set.add
class TSet(set):
    def add(self, x):
        if x == "holders" or str(x).startswith("holders"):
            st = traceback.extract_stack(limit=6)[:-1]
            print("  add", repr(x), "stack", [z.lineno for z in st])
        return super().add(x)
import builtins
rec = next(r for r in F.selected_files() if "BSB_StakingSmartStakers" in r["target"])
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]
source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
f = next(f for f in rec["functions"] if f["selected"] and f["name"] == "claimDivs")
src = open(engine_api.__file__, encoding="utf-8").read()
# set() 리터럴 대신 TSet 을 쓰도록 _derive_debug_slots 안의 지역 집합만 바꿔 다시 정의
import re
code = src.replace("scalars: set[str] = set()", "scalars: set[str] = TSet()").replace("untranslatable_roots: set = set()", "untranslatable_roots: set = TSet()")
assert code != src
ns = dict(engine_api.__dict__); ns["TSet"] = TSet
exec(compile(code, engine_api.__file__, "exec"), ns)
_DS = ns["DebugSlot"]
def DS(*a, **k):
    if k.get("key") in ("holders._inner._indexes", "holders._inner._values"):
        print("  slot", k.get("key"), "stack", [z.lineno for z in traceback.extract_stack(limit=6)[:-1]])
    return _DS(*a, **k)
ns["DebugSlot"] = DS
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = ns["EngineSession"](str(root), tuple(info["exclude"]))
    s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    st = s.structure(contract=f["contract"], func=f["name"])
print("\n".join(l for l in buf.getvalue().splitlines() if l.startswith(("  add", "  slot")))[:3000])
print([x.key for x in st.debug_slots if "holders" in x.key])
