# -*- coding: utf-8 -*-
"""IQDebug 측정 공용 부분 (LOG_impl I-169). 엔진·생성기 소스는 고치지 않는다(DECISIONS C-38).

- values(case, w): 폭 w 의 입력. B0 케이스는 `range.vars[].bounds[w]`(점 2w+1 개, 타입 경계에서는 민다)를 쓴다.
  make_cases.iqdebug_values 는 옛 폭 규칙([c − w/2, c + w/2])이라 쓰지 않는다.
- open_session(case): gen_cases 와 같은 절차로 새 세션을 연다.
- 실행 중 감싸기(ReturnTap·Counters): 속성만 바꾸고 끝나면 되돌린다. 결과가 같은지는 run_iq.py selfcheck 가 본다."""
import collections, contextlib, hashlib, importlib.util, io, json, pathlib, sys, time

REPO = pathlib.Path(__file__).resolve().parents[2]
for p in (str(REPO), str(REPO / "evaluation" / "Dataset"), str(REPO / "temp")):
    if p not in sys.path:
        sys.path.insert(0, p)


def load_case(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def case_files(dirs):
    """케이스 폴더들 → B0 케이스 파일 경로(정렬). manifest·검증 산출물(_ 로 시작하는 폴더)은 뺀다."""
    out = []
    for d in dirs:
        for p in sorted(pathlib.Path(d).rglob("*__B0.json")):
            if not any(x.startswith("_") for x in p.relative_to(d).parts[:-1]):
                out.append(p)
    return out


def widths_of(case):
    """이 케이스에서 돌릴 폭. 0 은 항상, 범위 변수가 있으면 케이스가 적은 폭(1–5)까지."""
    r = case.get("range") or {}
    return [0] + ([int(w) for w in r.get("widths") or []] if r.get("vars") and not r.get("excluded") else [])


def values(case, w):
    out = dict(case["iqdebug"])
    if w == 0:
        return out
    for v in case["range"]["vars"]:
        lo, hi = v["bounds"][str(w)]                # 없으면 KeyError — 옛 판 케이스를 조용히 다른 규칙으로 돌리지 않는다
        if v["slot"] not in out:
            raise KeyError("range slot not in iqdebug input: %s" % v["slot"])
        out[v["slot"]] = {"t": "interval", "lo": str(lo), "hi": str(hi)}
    return out


def out_name(case_id, w):
    return "%s_w%d.json.gz" % (hashlib.sha1(case_id.encode("utf-8")).hexdigest()[:16], w)


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def open_session(case, lap=lambda name: None):
    """(세션, 함수 기록, Structure). lap(이름) 은 단계가 끝날 때마다 불린다(시간 실행용)."""
    import engine_api, f0_measure as F
    rec = next(r for r in F.selected_files() if r["target"] == case["target"])
    f = next(x for x in rec["functions"] if x["definition_id"] == case["definition_id"])
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][case["target"]]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    lap("inputs")
    s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
    lap("deps_read")
    s.analyze_source(source)
    lap("analyze")
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=f["name"])
    lap("slots")
    return s, f, st


# ── 첫 관찰(DECISIONS C-41) ─────────────────────────────────────────
# T_tgt 에 드는 단계. 파이썬 시작·엔진 import·케이스 읽기는 따로 남기고 여기 넣지 않는다.
TGT_LAPS = ("deps_read", "analyze", "slots", "evaluate", "observe")


def load_points(path):
    """관찰 지점 파일(jsonl): {"case_id", "point": {"file", "line", "vars": [이름…]} | null, "reason"}. case_id → point."""
    out = {}
    for r in map(json.loads, open(path, encoding="utf-8")):
        if r["case_id"] in out:
            raise ValueError("관찰 지점이 두 번 있다: %s" % r["case_id"])
        out[r["case_id"]] = r["point"]
    return out


def warm_observe():
    import test_nav_symmetry                          # noqa: F401


def observe(cfg, point):
    """대상 함수 CFG 에서 point 의 줄에 멈춰 실행 직전(IN) 값을 읽는다. 화면의 줄 기준 착지 규칙(navGraph.anchorsAt)과 같다.
    status: ok | no_point | not_landable(그 줄에 멈출 수 없음) | unreachable(⊥) | var_missing(일부 변수의 값이 없음)"""
    from test_nav_symmetry import NG
    if point is None:
        return {"status": "no_point"}
    g = NG(cfg)
    ns = [n for n in cfg.nodes if n.display_line == point["line"] and n.origin is None and g.is_landable(n)
          and not (n.modifier_site is not None and n.modifier_site.index > 0)]
    if not ns:
        return {"status": "not_landable"}
    n = ns[0]
    if g.is_dead(n.id):
        return {"status": "unreachable", "node": n.id}
    env = n.in_state or n.state
    vals = {v: {k: x for k, x in env.items() if k == v or k.startswith((v + ".", v + "["))} for v in point["vars"]}
    miss = sorted(v for v, x in vals.items() if not x)
    return {"status": "var_missing" if miss else "ok", "node": n.id, "values": vals, "missing": miss}


_CANON = None


def canon_sha(result):
    """실행마다 바뀌는 식별자(노드 uid 등)를 정규화한 결과 해시. 규칙은 I-127 의 c3_canon_cmp.canon 을 그대로 쓴다."""
    global _CANON
    if _CANON is None:
        p = REPO / "evaluation/reviews/runlogs/I-2026-12-14-127/c3_canon_cmp.py"
        spec = importlib.util.spec_from_file_location("c3_canon_cmp", p)
        _CANON = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_CANON)
    return _CANON.canon(json.loads(json.dumps(result, ensure_ascii=False, default=str)))[0]


# ── 실행 중 감싸기 ───────────────────────────────────────────────
class Patches:
    """객체 속성을 바꿔 끼우고 빠짐없이 되돌린다."""

    def __init__(self):
        self._old = []

    def wrap(self, obj, name, make):
        orig = obj.__dict__[name] if isinstance(obj, type) else getattr(obj, name)
        self._old.append((obj, name, orig))
        setattr(obj, name, make(orig))

    def undo(self):
        while self._old:
            setattr(*self._old.pop())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.undo()


class ReturnTap:
    """대상 함수의 반환값(모든 return 의 join). 엔진이 계산하지만 받는 곳이 없어 해석 함수의 반환에서 받는다."""

    def __init__(self, patches):
        from Interpreter.Engine import Engine
        self.value, self.seen = None, 0

        def make(orig):
            def w(eng, *a, **k):
                self.value = orig(eng, *a, **k)
                self.seen += 1
                return self.value
            return w
        patches.wrap(Engine, "interpret_function_cfg_for_debug", make)


def top_recorder():
    """RecordManager 와 같은 평탄화를 하되 값 글 대신 (글, ⊤ 여부)를 내는 기록기."""
    from Analyzer.RecordManager import RecordManager

    class TopRec(RecordManager):
        def _serialize_val(self, v):
            txt = super()._serialize_val(v)
            t = getattr(v, "is_top", None)
            return _T(txt, bool(t() if callable(t) else t) if t is not None else None)
    return TopRec()


class _T(str):
    """글이면서 ⊤ 표시를 갖는 값. top = True/False, 판정할 수 없는 값(길이 글 등)은 None."""

    def __new__(cls, s, top):
        o = super().__new__(cls, s)
        o.top = top
        return o


def env_tops(node, env):
    """{경로: ⊤ 여부} — 경로 이름은 결과의 state·in_state 와 같다."""
    import engine_api
    flat = engine_api._serialize_node_state(node, top_recorder(), env)
    return {k: v.top for k, v in flat.items() if getattr(v, "top", None) is not None}


def flat_return(sess, value, frozen):
    """반환값 → {"ret" 경로: (글, ⊤ 여부)}. 여러 값이면 ret[i]. memory 포인터는 출구 환경에서 값으로 푼다."""
    rec, out = top_recorder(), {}
    env = frozen.get_exit_node().variables or {}
    st = sess._ca.storage

    def one(v, name):
        if isinstance(v, (list, tuple)):
            for i, x in enumerate(v):
                one(x, "%s[%d]" % (name, i))
            return
        if st.is_memory_ref(v):
            v = st.materialize(v, env)
        if hasattr(v, "identifier"):
            rec._flatten_var(v, name, out)
        elif v is not None:
            out[name] = rec._serialize_val(v)
    one(value, "ret")
    return {k: [str(v), getattr(v, "top", None)] for k, v in out.items()}


def callee_count(store):
    """저장된 callee 기록 수. C-42 뒤의 엔진은 호출 나무(항목의 children)로 둔다."""
    return sum(1 + callee_count(e.get("children") or {}) for e in store.values())


def capture_facts(ca):
    """callee 기록의 성질(전후 비교용). recaptured·cond_fixed 는 C-42 로 고친 엔진에만 있다 — 고치기 전 엔진은 None.
    callee_records = 남은 기록 수, recaptured = 같은 자리를 두 번 기록한 횟수(0 이어야 한다),
    cond_fixed = 호출을 한 번 실행한 값으로 고정한 조건 [함수, 줄] 목록(대상·callee, 중복 없음)."""
    fixed = getattr(ca, "_cond_fixed", None)
    return {"callee_records": callee_count(getattr(ca, "_frozen_callee_states", None) or {}),
            "recaptured": getattr(ca, "_callee_recaptured", None),
            "cond_fixed": None if fixed is None else sorted([str(f), int(ln or -1)] for f, ln in fixed)}


class Counters:
    """C1 단계별 시간(자기 몫만), C2 고정점, C6 하강. 시간 실행에는 쓰지 않는다."""
    STAGES = (("input_flush", "Analyzer.DebugUnitAnalyzer", "DebugBatchManager", "flush"),
              ("interpret", "Interpreter.Engine", "Engine", "interpret_function_cfg_for_debug"),
              ("capture_callee", "Interpreter.Engine", "Engine", "_capture_callee_states"),
              ("c3_values", "engine_api", None, "_c3_node_values"), ("c3_fill", "engine_api", "EngineSession", "_c3_fill"),
              ("rule_a", "engine_api", "EngineSession", "_ensure_index_vars"),
              ("build_callees", "engine_api", None, "_build_callees"), ("serialize_cfg", "engine_api", None, "_serialize_cfg"),
              ("top_vars", "engine_api", None, "_collect_top_vars"))

    def __init__(self, patches):
        from Interpreter.Engine import Engine
        self.stage, self.calls = collections.Counter(), collections.Counter()
        self._clock = []                             # [이름, 시작, 안쪽이 쓴 시간]
        self.loops, self._fix = [], []
        self.descents, self.max_depth = 0, 0
        for name, mod, cls, attr in self.STAGES:
            m = importlib.import_module(mod)
            patches.wrap(getattr(m, cls) if cls else m, attr, self._timed(name))
        patches.wrap(Engine, "_capture_callee_states", self._descent)
        patches.wrap(Engine, "fixpoint", self._fixpoint)
        patches.wrap(Engine, "transfer_function", self._transfer)
        patches.wrap(Engine, "_estimate_loop_iterations", self._delay)

    def reset(self):
        """세션을 여는 동안 쌓인 것을 버린다 — evaluate 의 몫만 남긴다."""
        self.stage.clear(), self.calls.clear(), self.loops.clear()
        self.descents = self.max_depth = 0

    def _timed(self, name):
        def make(orig):
            def w(*a, **k):
                fr = [name, time.perf_counter(), 0.0]
                self._clock.append(fr)
                try:
                    return orig(*a, **k)
                finally:
                    dt = time.perf_counter() - fr[1]
                    self._clock.pop()
                    self.stage[name] += dt - fr[2]
                    self.calls[name] += 1
                    if self._clock:
                        self._clock[-1][2] += dt
            return w
        return make

    def _descent(self, orig):
        def w(eng, *a, **k):
            self.descents += 1
            self.max_depth = max(self.max_depth, len(eng._call_stack()) - 1)
            return orig(eng, *a, **k)
        return w

    def _fixpoint(self, orig):
        def w(eng, head):
            row = {"func": getattr(eng.an, "current_target_function", None), "line": getattr(head, "src_line", None),
                   "delay": None, "widen": collections.Counter(), "narrow_visits": 0, "forced": False, "narrow_cap": False}
            self._fix.append(row)
            try:
                return orig(eng, head)
            finally:
                self._fix.pop()
                c = row.pop("widen")
                row.update(widen_visits=sum(c.values()), max_node_visits=max(c.values(), default=0))
                self.loops.append(row)
        return w

    def _transfer(self, orig):
        def w(eng, node, in_vars):
            fr = sys._getframe(1)
            if self._fix and fr.f_code.co_name == "_fixpoint_impl":
                loc, row = fr.f_locals, self._fix[-1]
                if "N_MAX" in loc:
                    row["narrow_visits"] += 1
                    row["narrow_cap"] = row["narrow_cap"] or loc["N_MAX"] == 0
                else:
                    row["widen"][node.uid] += 1
                    row["forced"] = row["forced"] or bool(loc["forced"])
            return orig(eng, node, in_vars)
        return w

    def _delay(self, orig):
        def w(eng, head, env):
            d = orig(eng, head, env)
            if self._fix:
                self._fix[-1]["delay"] = d
            return d
        return w

    def result(self):
        return {"stage_s": {k: round(v, 6) for k, v in sorted(self.stage.items())}, "stage_calls": dict(self.calls),
                "loops": self.loops, "descents": self.descents, "max_depth": self.max_depth}
