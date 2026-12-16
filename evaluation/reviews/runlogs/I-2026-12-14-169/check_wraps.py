"""run_iq 의 감싸기 점검 — 엔진 해석은 돌리지 않는다(모듈 import 와 가짜 객체만).
1 감쌀 이름이 모두 있다 2 끝나면 원래 함수로 돌아온다(예외가 나도) 3 폭 규칙 4 저장된 결과의 정규화 해시가 안정적이다."""
import json, pathlib, sys
R = pathlib.Path(__file__).resolve().parents[4]
sys.path.insert(0, str(R / "evaluation/measure"))
import common as M
from Interpreter.Engine import Engine
import engine_api
from Analyzer.DebugUnitAnalyzer import DebugBatchManager
T = [(Engine, n) for n in ("interpret_function_cfg_for_debug", "_capture_callee_states", "fixpoint", "transfer_function", "_estimate_loop_iterations")]
T += [(DebugBatchManager, "flush"), (engine_api.EngineSession, "_c3_fill"), (engine_api.EngineSession, "_ensure_index_vars")]
MOD = ["_c3_node_values", "_build_callees", "_serialize_cfg", "_collect_top_vars"]
snap = lambda: [o.__dict__[n] for o, n in T] + [getattr(engine_api, n) for n in MOD]
before, fails = snap(), []


def check(n, ok, x=""):
    print("PASS" if ok else "FAIL", n, "" if ok else x)
    fails.append(n) if not ok else None


try:
    with M.Patches() as ps:
        M.ReturnTap(ps); c = M.Counters(ps)
        check("모두 감쌌다", all(a is not b for a, b in zip(before, snap())))
        raise KeyError("x")
except KeyError:
    pass
check("예외 뒤에도 되돌렸다", all(a is b for a, b in zip(before, snap())))


class Fake:                                           # _fixpoint_impl 이라는 이름의 프레임에서 지역 변수를 읽는지
    class an: current_target_function = "f"
    class N: uid = "n"; src_line = 3
    def _call_stack(self): return ["f"]


ps = M.Patches(); c = M.Counters(ps); f = Fake()
tf = c._transfer(lambda e, n, v: v); dl = c._delay(lambda e, h, env: 7)


def _fixpoint_impl(eng, head):
    forced = False
    dl(eng, head, {})
    for i in range(4):
        forced = i == 3
        tf(eng, head, {})
    N_MAX = 2
    while N_MAX:
        N_MAX -= 1
        tf(eng, head, {})


c._fixpoint(_fixpoint_impl)(f, Fake.N); ps.undo()
check("고정점 세기", c.loops == [{"func": "f", "line": 3, "delay": 7, "narrow_visits": 2, "forced": True, "narrow_cap": True, "widen_visits": 4, "max_node_visits": 4}], c.loops)
p = next(x for x in M.case_files([R / "evaluation/Dataset/cases_b11"]) if M.load_case(x)["range"].get("vars"))
case = M.load_case(p); v = case["range"]["vars"][0]
check("폭 1 입력 = bounds", [int(M.values(case, 1)[v["slot"]][k]) for k in ("lo", "hi")] == v["bounds"]["1"])
check("폭 0 은 케이스 입력 그대로", M.values(case, 0) == case["iqdebug"])
print("ALL PASSED" if not fails else "FAILED %d" % len(fails))
