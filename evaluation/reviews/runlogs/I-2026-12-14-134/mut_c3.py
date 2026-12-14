"""(LOG_impl I-134) test_c3 돌연변이: 판정식을 일부러 망가뜨려 손 시험이 잡는지 본다. 사용: mut_c3.py <이름>"""
import runpy, sys, os
sys.path.insert(0, os.getcwd())
import engine_api
m = sys.argv[1]
orig = engine_api._c3_node_values
if m == "all_may_fail":          # 실패 쪽 판정을 늘 "가능" 으로
    def f(engine, ca, fcfg, frozen_ctx=None):
        return {k: ("may_fail" if v in ("never_fails",) else v) for k, v in orig(engine, ca, fcfg, frozen_ctx).items()}
    engine_api._c3_node_values = f
elif m == "no_refine":            # ¬cond 로 좁히지 않음
    import Interpreter.Engine as E
    def f(engine, ca, fcfg, frozen_ctx=None):
        saved = engine.ref.update_variables_with_condition
        engine.ref.update_variables_with_condition = lambda *a, **k: None
        try:
            return orig(engine, ca, fcfg, frozen_ctx)
        finally:
            engine.ref.update_variables_with_condition = saved
    engine_api._c3_node_values = f
elif m == "no_hook":              # callee 고리 없음
    orig_eval = engine_api.EngineSession.evaluate
    def ev(self, *a, **k):
        import types
        cls = type(self._ca)
        had = "callee_capture_hook" in cls.__dict__
        prop = property(lambda s: None, lambda s, v: None)
        setattr(cls, "callee_capture_hook", prop)
        try:
            return orig_eval(self, *a, **k)
        finally:
            delattr(cls, "callee_capture_hook")
    engine_api.EngineSession.evaluate = ev
elif m == "dead_as_never":        # 도달 불가를 실패 불가로
    def f(engine, ca, fcfg, frozen_ctx=None):
        return {k: ("never_fails" if v == "unreachable" else v) for k, v in orig(engine, ca, fcfg, frozen_ctx).items()}
    engine_api._c3_node_values = f
sys.argv = ["test_c3.py"]
runpy.run_path("temp/test_c3.py", run_name="__main__")
