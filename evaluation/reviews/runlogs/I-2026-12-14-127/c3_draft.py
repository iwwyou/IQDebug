"""(LOG_impl I-127, 초안 — 아직 engine_api 에 넣지 않음) C3 계측: require·assert 실패 쪽 MayFail + 함수 단위 종료 양상.
대상 함수 부분만. callee 부분은 사용자 결정(코어 고리 ① / ②) 뒤.

engine_api 에 넣을 자리:
  - CFGNode 에 `may_fail: Optional[str] = None` (마지막 필드 뒤 — 위치 인자 순서를 바꾸지 않게)
  - CfgWithStates 에 `termination: Optional[dict] = None` (마지막 필드 뒤)
  - evaluate(): cfg·callees·top_vars 직렬화가 **끝난 뒤** `mf, term = self._c3(frozen)` 를 부르고
    cfg.nodes 의 may_fail 을 채운다 — 기존 출력이 이미 만들어진 뒤라 그 값에 끼어들 수 없다.
    _frozen_callee_states·analysis_per_line 은 계산 전후로 되돌린다(조건식 안 호출이 callee 를 다시 해석해도 다음 호출에 남지 않게).
엔진(코어)은 고치지 않는다 — 기존 함수만 부른다: engine._cond_expr, engine.ref.update_variables_with_condition,
engine._branch_feasible, engine._is_bottom_env, VariableEnv.copy_variables.
"""
from typing import Optional

C3_SCOPE = "v1: require·assert·revert 문·루프 탈출 revert(K3), 대상 함수만(callee 미계산). " \
           "checked 산술·0 나누기·배열 범위·외부 호출 revert 는 넣지 않음"


def _has_call(e, depth=0) -> bool:
    """IR Expression 안에 함수 호출이 있는가(기록용 — 조건식 안 호출은 다시 평가된다)."""
    if e is None or depth > 64:
        return False
    if "FunctionCall" in str(getattr(e, "context", "") or ""):
        return True
    for f in ("left", "right", "function", "base", "index", "start_index", "end_index", "expression",
              "condition", "true_expr", "false_expr"):
        if _has_call(getattr(e, f, None), depth + 1):
            return True
    for f in ("arguments", "elements"):
        for x in getattr(e, f, None) or []:
            if _has_call(x, depth + 1):
                return True
    return False


def c3_target(self, frozen) -> tuple[dict, dict]:
    """EngineSession 메서드로 붙인다. → ({노드 uid: 값}, termination).
    값: unreachable | may_fail | never_fails | unknown:<사유>. revert 문(ERROR 직전 문장 노드)은 reachable 이면 may_fail."""
    from Domain.Variable import VariableEnv  # noqa: F401  (engine_api 안에서는 이미 import 된 이름을 쓴다)
    engine, ca = self._ca.engine, self._ca
    sc = self._scope
    _, _, live = self._resolve_fcfg(sc.contract or None, sc.function or None)
    if live is not None:
        self._set_context(live, sc.contract, sc.function)
    saved_cfg = getattr(ca, "current_target_function_cfg", None)
    saved_rec = engine._record_enabled
    saved_site = getattr(engine, "_call_site_node", None)
    saved_callee = dict(getattr(ca, "_frozen_callee_states", None) or {})
    saved_lines = {k: (list(v) if isinstance(v, list) else v) for k, v in (ca.analysis_per_line or {}).items()}
    ca.current_target_function_cfg = frozen
    engine._record_enabled = False
    G = frozen.graph
    err = frozen.get_error_exit_node()
    out, calls = {}, []
    try:
        for n in G.nodes():
            env = getattr(n, "variables", None)
            dead = (not env) or engine._is_bottom_env(env)
            if getattr(n, "condition_node", False) and getattr(n, "condition_node_type", None) in ("require", "assert"):
                if dead:
                    out[n.uid] = "unreachable"
                    continue
                expr = engine._cond_expr(n)
                if expr is None:
                    out[n.uid] = "unknown:no_condition"
                    continue
                if _has_call(expr):
                    calls.append(n.uid)
                fv = VariableEnv.copy_variables(env)
                engine._call_site_node = n
                try:
                    engine.ref.update_variables_with_condition(fv, expr, False)
                    ok = engine._branch_feasible(fv, expr, False)
                except Exception as ex:          # noqa: BLE001 — 숨기지 않고 사유로 남긴다
                    out[n.uid] = "unknown:%s" % type(ex).__name__
                    continue
                out[n.uid] = "may_fail" if ok else "never_fails"
            elif err is not None and n is not err and G.has_edge(n, err) and not getattr(n, "condition_node", False):
                out[n.uid] = "unreachable" if dead else "may_fail"
    finally:
        ca.current_target_function_cfg = saved_cfg
        engine._record_enabled = saved_rec
        engine._call_site_node = saved_site
        ca._frozen_callee_states = saved_callee
        ca.analysis_per_line.clear()
        ca.analysis_per_line.update(saved_lines)

    def live_exit(x):
        v = getattr(x, "variables", None) if x is not None else None
        return bool(v) and not engine._is_bottom_env(v)
    exits = [frozen.get_exit_node(), frozen.get_return_exit_node()]
    normal = any(live_exit(x) for x in exits if x is not None and x is not err)
    sources = sorted(u for u, v in out.items() if v == "may_fail")
    for n in G.nodes():
        for d in getattr(n, "loop_exits", None) or []:
            if d.get("kind") == "revert" and d.get("feasible"):
                sources.append("%s>loop_exit" % n.uid)
    unknown = sorted(u for u, v in out.items() if v.startswith("unknown"))
    rev = bool(sources)
    mode = ("both" if normal and rev else "normal_only" if normal else "revert_only" if rev else "none")
    term = {"mode": mode, "normal_exit": normal, "revert_reach": rev, "sources": sources,
            "unknown": unknown, "cond_with_call": sorted(calls), "callee": "not_computed", "scope": C3_SCOPE}
    return out, term
