"""(LOG_impl I-127·I-128) C3 적용 스크립트 — (5) 단계에서 한 번 실행한다(before 를 뜬 뒤). 모든 바꿈은 유일한 자리 찾기 + 단언.
바꾸는 파일: Interpreter/Engine.py(고리 하나 — C-37 덧붙임 (1) 승인), engine_api.py, engine_server.py, frontend/src/types/result.ts.
바꾸기 전 사본은 runlogs/I-2026-12-14-127/before/ 와 이 스크립트가 만드는 before_apply/ 에 둔다."""
import pathlib, shutil, sys
REPO = pathlib.Path(__file__).resolve().parents[4]
D = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit as edit_crlf  # noqa: E402


def edit_lf(path, pairs):
    p = REPO / path
    t = p.read_text(encoding="utf-8")
    assert "\r\n" not in t, path
    for a, b in pairs:
        assert t.count(a) == 1, (path, a[:70], t.count(a))
        t = t.replace(a, b)
    p.write_text(t, encoding="utf-8", newline="\n")


def eol(path):
    return "\r\n" in (REPO / path).read_bytes().decode("utf-8")


def edit_any(path, pairs):
    """줄 끝(CRLF·LF)을 그대로 지키며 바꾼다."""
    if eol(path):
        edit_crlf(str(REPO / path), pairs)
    else:
        edit_lf(path, pairs)


FILES = ["Interpreter/Engine.py", "engine_api.py", "engine_server.py", "frontend/src/types/result.ts"]
(D / "before_apply").mkdir(exist_ok=True)
for f in FILES:
    shutil.copy2(REPO / f, D / "before_apply" / pathlib.Path(f).name)

# ── 1. 코어 고리 ──
edit_any("Interpreter/Engine.py", [(
    """        store[(site, ordinal, cname, fname)] = {"state": states, "in_state": in_states}\n""",
    """        store[(site, ordinal, cname, fname)] = {"state": states, "in_state": in_states}
        # (2026-12-14 사용자 결정 DECISIONS C-37 덧붙임 (1), LOG_impl I-128) callee 상태를 떠내는 자리의 명시적 고리 — 기본 None 이면 아무 일도 하지 않는다.
        #   engine_api 가 evaluate 동안만 C3(require·assert 실패 쪽 MayFail) 계산 함수를 단다. 살아 있는 callee 환경은 이 순간에만 있다.
        hook = getattr(an, "callee_capture_hook", None)
        if hook is not None:
            hook(self, fcfg, (site, ordinal, cname, fname))
""")])

# ── 2. engine_api ──
HELPERS = '''
# ─────────────────────────────────────────────────────────────────────────────
# (2026-12-14, DECISIONS C-37 — LOG_impl I-127·I-128) C3 계측: require·assert 실패 쪽 MayFail + 함수 단위 종료 양상.
#   추가 정보일 뿐 기존 출력에 끼어들지 않는다 — 대상 쪽은 직렬화가 끝난 뒤, callee 쪽은 엔진 고리(callee_capture_hook)에서
#   상태를 떠낸 뒤에 계산하고, 계산이 건드릴 수 있는 엔진 상태(_frozen_callee_states·analysis_per_line·호출 지점·기록 스위치)는 되돌린다.
#   값: unreachable(IN ⊥) | may_fail(refine(IN, ¬cond) ≠ ⊥ ∧ cond 가 거짓일 수 있음) | never_fails | unknown:<사유>.
#   ERROR 직전의 revert 문 노드는 도달하면 may_fail. 범위 v1(C3_SCOPE) — 다른 revert 원인은 꼬리표(tags)만.
# ─────────────────────────────────────────────────────────────────────────────
C3_SCOPE = ("v1: require·assert·revert 문·루프 탈출 revert(K3)·callee 안의 같은 것. "
            "checked 산술 넘침·0 나누기·배열 범위·외부 호출 revert 는 계산하지 않고 tags 로만 표시")


def _c3_iter_ir(x, depth=0, seen=None):
    """IR(Statement·Expression·목록·dict) 안의 Expression 을 모두 낸다(기록용 꼬리표·호출 검사)."""
    from Domain.IR import Expression
    if seen is None:
        seen = set()
    if x is None or depth > 80 or id(x) in seen:
        return
    if isinstance(x, (list, tuple)):
        for v in x:
            yield from _c3_iter_ir(v, depth + 1, seen)
        return
    if isinstance(x, dict):
        for v in x.values():
            yield from _c3_iter_ir(v, depth + 1, seen)
        return
    if not hasattr(x, "__dict__") or isinstance(x, (str, int, float, bool)):
        return
    mod = type(x).__module__ or ""
    if not mod.startswith("Domain.IR"):
        return
    seen.add(id(x))
    if isinstance(x, Expression):
        yield x
    for k, v in vars(x).items():
        if k.startswith("_"):
            continue
        yield from _c3_iter_ir(v, depth + 1, seen)


def _c3_has_call(expr) -> bool:
    return any(getattr(e, "function", None) is not None for e in _c3_iter_ir(expr))


def _c3_node_values(engine, ca, fcfg, frozen_ctx=None) -> dict:
    """fcfg(살아 있는 환경) → {노드 uid: 값}. 루프 탈출 요약의 revert 경로는 "<헤더 uid>>loop_exit" 로.
    frozen_ctx 를 주면(대상 함수, evaluate 뒤) 그 동안 current_target_function_cfg 를 frozen 으로 둔다."""
    from Domain.Variable import VariableEnv
    saved = (getattr(ca, "current_target_function_cfg", None), engine._record_enabled,
             getattr(engine, "_call_site_node", None), getattr(ca, "callee_capture_hook", None))
    saved_store = dict(getattr(ca, "_frozen_callee_states", None) or {})
    led = ca.analysis_per_line
    saved_led = {k: (list(v) if isinstance(v, list) else v) for k, v in led.items()}
    if frozen_ctx is not None:
        ca.current_target_function_cfg = frozen_ctx
    engine._record_enabled = False
    ca.callee_capture_hook = None
    G = fcfg.graph
    err = fcfg.get_error_exit_node()
    out = {}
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
                fv = VariableEnv.copy_variables(env)
                engine._call_site_node = n
                try:
                    engine.ref.update_variables_with_condition(fv, expr, False)
                    ok = engine._branch_feasible(fv, expr, False)
                except Exception as ex:                      # noqa: BLE001 — 숨기지 않고 사유로 남긴다
                    out[n.uid] = "unknown:%s" % type(ex).__name__
                    continue
                out[n.uid] = "may_fail" if ok else "never_fails"
            elif err is not None and n is not err and G.has_edge(n, err) and not getattr(n, "condition_node", False):
                out[n.uid] = "unreachable" if dead else "may_fail"
            for d in getattr(n, "loop_exits", None) or []:
                if d.get("kind") == "revert" and d.get("feasible"):
                    out["%s>loop_exit" % n.uid] = "may_fail"
    finally:
        ca.current_target_function_cfg, engine._record_enabled, engine._call_site_node, ca.callee_capture_hook = saved
        ca._frozen_callee_states = saved_store
        led.clear()
        led.update(saved_led)
    return out


def _c3_tags(fcfgs, cfgs) -> list:
    """다른 revert 원인 꼬리표(사용자 결정: 계산하지 않고 표시만)."""
    tags = set()
    for fc in fcfgs:
        for n in fc.graph.nodes():
            unchecked = bool(getattr(n, "unchecked_block", False))
            for e in _c3_iter_ir(list(getattr(n, "statements", None) or []) + [getattr(n, "condition_expr", None)]):
                op = getattr(e, "operator", None)
                if op in ("+", "-", "*", "**", "++", "--", "+=", "-=", "*=") and not unchecked:
                    tags.add("has_checked_arith")
                elif op in ("/", "%", "/=", "%="):
                    tags.add("has_div_mod")
                if getattr(e, "index", None) is not None:
                    tags.add("has_index_access")
    for c in cfgs:
        for n in c.nodes:
            if any(not r.enterable for r in (n.callees or [])):
                tags.add("has_external_call")
    return sorted(tags)

'''
edit_any("engine_api.py", [
    ("""    modifier_site: Optional["ModifierSite"] = None\n\n\n@dataclass\nclass NodeOrigin:""",
     """    modifier_site: Optional["ModifierSite"] = None
    # (2026-12-14, DECISIONS C-37) C3 — require·assert 노드와 ERROR 직전 revert 문 노드만: may_fail | never_fails | unreachable | unknown:<사유>
    may_fail: Optional[str] = None


@dataclass
class NodeOrigin:"""),
    ("""    appliedInputs: int = 0\n\n\n# ─────""",
     """    appliedInputs: int = 0
    # (2026-12-14, DECISIONS C-37) C3 — 함수 단위 종료 양상(v1 범위 기준): {mode, normal_exit, revert_reach, sources, unknown, tags, scope}
    termination: Optional[dict] = None


# ─────"""),
    ("""def _serialize_cfg(fcfg, recorder, with_states: bool, states_override=None,""",
     HELPERS.lstrip("\n") + """

def _serialize_cfg(fcfg, recorder, with_states: bool, states_override=None,"""),
    # evaluate: 고리 달기·떼기
    ("""        self._last_debug_values = debug_values

        fcfg, frozen = self._interpret()
        # 값 입력 오류(Fix A)""",
     """        self._last_debug_values = debug_values

        # (C-37) callee 상태를 떠낼 때마다 그 callee 의 MayFail 을 계산해 둔다 — 기존 출력에는 끼어들지 않는다(_c3_node_values)
        self._c3_callee, _eng = {}, self._ca.engine

        def _c3_hook(engine, cfcg, key):
            self._c3_callee[key] = _c3_node_values(engine, self._ca, cfcg)
        self._ca.callee_capture_hook = _c3_hook
        try:
            fcfg, frozen = self._interpret()
        finally:
            self._ca.callee_capture_hook = None
        # 값 입력 오류(Fix A)"""),
    ("""        top_vars = _collect_top_vars(frozen, scope=self._scope.function)
        return CfgWithStates(scope=self._scope, cfg=cfg, callees=callee_cfgs,
                             top_vars=top_vars, diagnostics=diags, slotCells=cells,
                             appliedInputs=getattr(self, "_last_applied", 0))""",
     """        top_vars = _collect_top_vars(frozen, scope=self._scope.function)
        termination = self._c3_fill(frozen, cfg, callee_cfgs)
        return CfgWithStates(scope=self._scope, cfg=cfg, callees=callee_cfgs,
                             top_vars=top_vars, diagnostics=diags, slotCells=cells,
                             appliedInputs=getattr(self, "_last_applied", 0), termination=termination)

    def _c3_fill(self, frozen, cfg, callee_cfgs) -> dict:
        \"\"\"(C-37) 직렬화가 끝난 뒤 — 대상 노드 MayFail 계산, callee 값(고리에서 모은 것)과 함께 노드에 싣고 termination 을 만든다.\"\"\"
        engine = self._ca.engine
        sc = self._scope
        _, _, live = self._resolve_fcfg(sc.contract or None, sc.function or None)
        if live is not None:
            self._set_context(live, sc.contract, sc.function)
        vals = _c3_node_values(engine, self._ca, frozen, frozen_ctx=frozen)
        for n in cfg.nodes:
            n.may_fail = vals.get(n.id)
        sources = sorted(u for u, v in vals.items() if v == "may_fail")
        unknown = sorted(u for u, v in vals.items() if v.startswith("unknown"))
        for (site, ordinal, cname, fname), cv in sorted((getattr(self, "_c3_callee", None) or {}).items(), key=str):
            key = "%s#%d#%s.%s" % (site, ordinal, cname or "?", fname)
            c = callee_cfgs.get(key)
            if c is not None:
                for n in c.nodes:
                    n.may_fail = cv.get(n.id)
            sources += ["%s:%s" % (key, u) for u, v in sorted(cv.items()) if v == "may_fail"]
            unknown += ["%s:%s" % (key, u) for u, v in sorted(cv.items()) if v.startswith("unknown")]

        def live_exit(x):
            v = getattr(x, "variables", None) if x is not None else None
            return bool(v) and not engine._is_bottom_env(v)
        err = frozen.get_error_exit_node()
        normal = any(live_exit(x) for x in (frozen.get_exit_node(), frozen.get_return_exit_node())
                     if x is not None and x is not err)
        rev = bool(sources)
        mode = "both" if normal and rev else "normal_only" if normal else "revert_only" if rev else "none"
        return {"mode": mode, "normal_exit": normal, "revert_reach": rev, "sources": sources, "unknown": unknown,
                "tags": _c3_tags([frozen], [cfg] + list(callee_cfgs.values())), "scope": C3_SCOPE}"""),
])

# ── 3. engine_server ──
srv = [("""        "appliedInputs": ev.appliedInputs,  # 0 = 입력 없이 적용(모든 진입 값 ⊤)\n""",
        """        "appliedInputs": ev.appliedInputs,  # 0 = 입력 없이 적용(모든 진입 값 ⊤)
        "termination": ev.termination,  # (2026-12-14, DECISIONS C-37) C3 종료 양상(v1 범위 기준)
""")]
edit_any("engine_server.py", srv)

# ── 4. result.ts (CRLF) ──
edit_any("frontend/src/types/result.ts", [
    ("""  callees?: CalleeRef[]\n  /**\n   * (2026-11-30) 펼쳐 넣은""",
     """  callees?: CalleeRef[]
  /** (2026-12-14, DECISIONS C-37) C3 — require·assert 노드와 ERROR 직전 revert 문 노드만: may_fail | never_fails | unreachable | unknown:<사유> */
  may_fail?: string | null
  /**
   * (2026-11-30) 펼쳐 넣은"""),
    ("""  appliedInputs?: number\n}""",
     """  appliedInputs?: number
  /** (2026-12-14, DECISIONS C-37) C3 함수 단위 종료 양상 — v1 범위 기준(scope 참고). 착지 대상이 아니라 요약 정보다(D5) */
  termination?: Termination | null
}

export interface Termination {
  mode: 'normal_only' | 'revert_only' | 'both' | 'none'
  normal_exit: boolean
  revert_reach: boolean
  sources: string[]
  unknown: string[]
  tags: string[]
  scope: string
}"""),
])
print("applied")
