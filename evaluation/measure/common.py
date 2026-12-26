# -*- coding: utf-8 -*-
"""IQDebug 측정 공용 부분 (LOG_impl I-169). 엔진·생성기 소스는 고치지 않는다(DECISIONS C-38).

- values(case, w): 폭 w 의 입력. B0 케이스는 `range.vars[].bounds[w]`(점 2w+1 개, 타입 경계에서는 민다)를 쓴다.
  make_cases.iqdebug_values 는 옛 폭 규칙([c − w/2, c + w/2])이라 쓰지 않는다.
- open_session(case): gen_cases 와 같은 절차로 새 세션을 연다.
- 실행 중 감싸기(ReturnTap·Counters): 속성만 바꾸고 끝나면 되돌린다. 결과가 같은지는 run_iq.py selfcheck 가 본다."""
import collections, contextlib, gzip, hashlib, importlib.util, io, json, pathlib, re, sys, time

REPO = pathlib.Path(__file__).resolve().parents[2]
for p in (str(REPO), str(REPO / "evaluation" / "Dataset"), str(REPO / "temp")):
    if p not in sys.path:
        sys.path.insert(0, p)
from api_hash import engine_api_hash                  # noqa: E402,F401 — (2026-12-27, LOG_impl 이어서 209) engine_api 해시 규칙(CRLF → LF 뒤 sha256 앞 12 자)은 api_hash.py 하나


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
    from engine_values import for_engine                # (I46) 케이스의 번호 1(self) → 이 엔진의 this 번호
    out = for_engine(case["iqdebug"])
    if w == 0:
        return out
    for v in case["range"]["vars"]:
        lo, hi = v["bounds"][str(w)]                # 없으면 KeyError — 옛 판 케이스를 조용히 다른 규칙으로 돌리지 않는다
        slot = next(iter(for_engine({v["slot"]: None})))
        if slot not in out:
            raise KeyError("range slot not in iqdebug input: %s" % v["slot"])
        out[slot] = {"t": "interval", "lo": str(lo), "hi": str(hi)}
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
    lap("inputs")                                     # 여기까지는 하네스가 케이스를 찾는 일
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    lap("source_read")                                # 여기부터 도구의 일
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
TGT_LAPS = ("source_read", "deps_read", "analyze", "slots", "evaluate", "observe")
AFTER_LAPS = TGT_LAPS + ("observe_after",)            # 문장을 실행한 직후의 값까지(직전 값을 읽는 시간도 든다)


def load_points(path):
    """관찰 지점 파일(jsonl): {"case_id", "point": {"file", "line", "vars": [이름…], "after_vars": [이름…](선택)} | null, "reason"}. case_id → point."""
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
    r = _read_vars(n.in_state or n.state, point["vars"])
    return {"status": r["status"], "node": n.id, "values": r["values"], "missing": r["missing"]}


def _read_vars(env, names):
    vals = {v: {k: x for k, x in env.items() if k == v or k.startswith((v + ".", v + "["))} for v in names}
    miss = sorted(v for v, x in vals.items() if not x)
    return {"status": "var_missing" if miss else "ok", "values": vals, "missing": miss}


def observe_after(cfg, point, before):
    """observe 가 멈춘 지점(before["node"])의 문장을 실행한 **직후**(OUT) 값. 읽을 이름은 after_vars(그 문장이 선언한 변수까지), 없으면 vars.
    한 문장 = 지점 하나이고 문장 안의 호출·삼항은 그 지점 안에서 끝난다. require·assert 만 통과한 쪽이 다른 지점이라 그 지점의 값을 읽는다
    (조건으로 좁혀진 값). if 는 조건을 계산한 뒤 갈라지기 전, try 는 두 길을 합친 것, 반복문 머리는 모든 도착을 합친 것이다 — cond_type 으로 가른다.
    status: ok | var_missing | ends_here(그 문장을 지난 실행이 없음 — 늘 되돌린다) | 직전이 no_point·not_landable·unreachable 이면 그대로"""
    if "node" not in before or before["status"] == "unreachable":
        return {"status": before["status"]}
    n = next(x for x in cfg.nodes if x.id == before["node"])
    at = n
    if n.cond_type in ("require", "assert"):
        (to,) = [e.to for e in cfg.edges if e.from_ == n.id and e.kind == "true"]
        at = next(x for x in cfg.nodes if x.id == to)
    out = {"node": at.id, "cond_type": n.cond_type}
    outs = [e.to for e in cfg.edges if e.from_ == at.id]
    if any("⊥" in x for x in at.state.values()) or (outs and all(t == cfg.error_exit for t in outs)):   # 뒤는 revert 문(OUT 이 IN 과 같다)
        return {"status": "ends_here", **out}
    return {**out, **_read_vars(at.state, point["after_vars"] if point.get("after_vars") is not None else point["vars"])}


_CANON = None


def canon_text(result):
    """실행마다 바뀌는 식별자(노드 uid, memory 객체·숨은 index 이름의 주소)를 지운 결과의 글. 규칙은 I-127 의 c3_canon_cmp 를 쓴다.
    (LOG_impl I-182) canon 의 번호 매기기만으로는 모자란다 — 번호를 붙이기 전에 이름을 주소째 정렬해, 주소의 크기 순서가 바뀌면 같은 결과도
    해시가 달랐다(memory 객체가 많은 함수). 그래서 번호까지 지우고(그 파일의 erased 와 같은 규칙) 정렬한다. 서로 다른 객체의 이름이 뒤바뀐 것은 구별하지 못한다."""
    global _CANON
    if _CANON is None:
        p = REPO / "evaluation/reviews/runlogs/I-2026-12-14-127/c3_canon_cmp.py"
        spec = importlib.util.spec_from_file_location("c3_canon_cmp", p)
        _CANON = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_CANON)
    t = _CANON.ERASE_NODE.sub("#", _CANON.canon(json.loads(json.dumps(result, ensure_ascii=False, default=str)))[1])
    for c, rx in zip(_CANON.PFX, _CANON.CTX):
        t = re.sub(rx.pattern.replace("[0-9a-f]{12}", c + r"\d+").replace("[0-9a-f]{8,16}", c + r"\d+"), lambda x: x.group(1) + "#", t)
    flat = lambda ps: sorted(([k, v] for k, v in ps), key=lambda kv: (kv[0], json.dumps(kv[1], ensure_ascii=False, sort_keys=True)))
    return json.dumps(json.loads(t, object_pairs_hook=flat), ensure_ascii=False)


def canon_sha(result):
    return hashlib.sha256(canon_text(result).encode("utf-8")).hexdigest()


def first_diffs(a, b, n=6):
    """canon_text 둘에서 처음 다른 자리 몇 개 — [경로, 앞, 뒤]."""
    out = []

    def walk(x, y, path):
        if len(out) >= n or x == y:
            return
        if isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for i, (p, q) in enumerate(zip(x, y)):
                walk(p, q, path + [x[0] if i == 1 and len(x) == 2 and isinstance(x[0], str) else i])
        else:
            out.append(["/".join(map(str, path))[-160:], str(x)[:160], str(y)[:160]])
    walk(json.loads(a), json.loads(b), [])
    return out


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
    """{경로: ⊤ 여부} — 경로 이름은 결과의 state·in_state 와 같다. 닿지 않는 지점의 ⊥ 칸은 적지 않는다."""
    import engine_api
    flat = engine_api._serialize_node_state(node, top_recorder(), env)
    return {k: v.top for k, v in flat.items() if getattr(v, "top", None) is not None and v != "⊥"}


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


# ── 실제 EVM 값과 견줄 출구 값 (LOG_impl I-178) ───────────────────────
#   화면 글(state)에는 바뀌지 않은 요약 칸·원소가 있는 배열의 길이·주소 ⊤ 만 든 배열의 원소·선택자 칸의 열쇠 값이 없다. 여기서는 모두 남긴다.
def typed(v):
    """추상값 하나 → JSON. iv = 구간(끝값은 글), addr = 주소 id 집합, bytes = bytesN 값 집합(16진), text = 그 밖(심볼·문자열)."""
    from Domain.AddressSet import AddressSet
    from Domain.BytesSet import BytesSet
    from Domain.Interval import BoolInterval, IntegerInterval
    if isinstance(v, AddressSet):
        return {"addr": sorted(v.ids), "top": bool(v.is_top)}
    if isinstance(v, BytesSet):
        return {"bytes": [hex(x) for x in sorted(v.values)], "size": v.byte_size, "top": bool(v.is_top)}
    if isinstance(v, bool) or isinstance(v, int):
        return {"iv": [str(int(v))] * 2}
    if hasattr(v, "min_value"):
        bot = v.is_bottom()
        return {"iv": None if bot else [str(x) if isinstance(x, float) else str(int(x)) for x in (v.min_value, v.max_value)], "kind": "bool" if isinstance(v, BoolInterval) else
                "int" if isinstance(v, IntegerInterval) else "uint", "bits": getattr(v, "type_length", None), "bottom": bot}
    return {"text": None if v is None else str(v)}


def cells_of(v, out, path=()):
    """변수 하나 → [[경로, 값], …]. 경로 = {"m": struct 멤버} · {"k": 열쇠, "at": 열쇠의 값, "sym": 선택자 칸인가} · {"len": 1} · {"rest": 1}(그 밖의 모든 칸).
    rest 의 값이 {"unwritten": 1} 이면 이 함수가 건드리지 않은 칸이라 입력에서 모름인 그대로다."""
    from Domain.Variable import ArrayVariable, MappingVariable, StructVariable, StorageRef, array_length, rest_untouched, rest_value
    from Interpreter.Semantics.Storage import Storage
    path = list(path)
    if isinstance(v, StorageRef):
        out.append([path, {"ref": str(v.value)}])
    elif isinstance(v, StructVariable):
        for m, x in v.members.items():
            cells_of(x, out, path + [{"m": m}])
    elif isinstance(v, (ArrayVariable, MappingVariable)):
        if isinstance(v, ArrayVariable):
            out.append([path + [{"len": 1}], typed(array_length(v))])
        for kind, key, x, at in Storage.cells(v):
            cells_of(x, out, path + [{"k": str(key), "at": typed(at), "sym": kind == "sym"}])
        if rest_untouched(v):
            out.append([path + [{"rest": 1}], {"unwritten": 1}])
        else:                                             # 요약이 비었어도 건드렸으면 모름이다(KNOWN_ISSUES I105)
            cells_of(rest_value(v), out, path + [{"rest": 1}])
    else:
        out.append([path, typed(getattr(v, "value", v))])
    return out


def exit_values(sess, frozen, value):
    """출구의 상태변수·전역과 반환값. bottom = 정상 출구에 닿지 않는다(늘 되돌림). 정상 출구와 되돌림의 구분은 result.termination."""
    env = frozen.get_exit_node().variables or {}
    vars_ = []
    for name, v in env.items():
        if any(c in name for c in "\x1d\x1e\x1f") or not ("." in name or getattr(v, "scope", None) == "state"):
            continue
        t = getattr(v, "typeInfo", None)
        vars_.append({"name": name, "type": getattr(t, "elementaryTypeName", None) or getattr(t, "typeCategory", None),
                      "const": bool(getattr(v, "isConstant", False)), "cells": cells_of(v, [])})
    st, ret = sess._ca.storage, []
    n = len(getattr(frozen, "return_types", None) or []) or len(getattr(frozen, "return_vars", None) or [])
    vals = list(value) if isinstance(value, (list, tuple)) and n > 1 else [value]
    for x in (vals if n else []):
        if st.is_memory_ref(x):
            x = st.materialize(x, env)
        ret.append(None if x is None else cells_of(x, []))
    return {"reached": bool(env), "bottom": bool(env) and sess._ca.engine._is_bottom_env(env), "vars": vars_, "ret_count": n, "ret": ret}


def slots_of(sess, st, vals):
    """입력 칸마다 값을 줬는가. given = 이 칸(또는 이 칸의 열쇠만 바꾼 칸, 이 배열·mapping 의 원소)에 준 입력 열쇠들 — 비었으면 비운 칸(모름).
    elements = 칸 목록에 없는 원소 열쇠(`accountAssets[a][0]`)로 들어간 입력 → 그 입력을 받은 칸(목록에 뿌리 칸이 없으면 None).
    unmatched = 엔진의 어느 칸과도 맞지 않는 열쇠(들어가지 않은 입력)."""
    own, given, elements, unmatched = {s.key for s in st.debug_slots}, collections.defaultdict(list), {}, []
    for k in vals:
        s = sess.match_slot(k)
        if s is None:
            unmatched.append(k)
            continue
        key = s.key
        if key not in own:                            # 원소 칸은 받을 때 만들어진다 — 앞부분이 같은 칸(배열·mapping 전체)에 준 것으로 센다
            txt = k
            while key not in own and txt:
                txt = txt[:-1]
                key = txt if txt in own and k[len(txt)] in "[." else None if not txt else key
            elements[k] = key
        if key is not None:
            given[key].append(k)
    out = [{"key": s.key, "kind": s.kind, "opaque": bool(s.opaque), "given": given.get(s.key, [])} for s in st.debug_slots]
    return {"slots": out, "blank": [s["key"] for s in out if not s["given"]], "elements": elements, "unmatched": sorted(unmatched)}


class HeldTap:
    """KNOWN_ISSUES I53 의 점검(LOG_impl I-178) — 엔진을 바꾸지 않고 밖에서 감싼다. 고치기 전·후 엔진에 같이 쓴다.
    lost    호출이 든 대입이 쓴 칸의 바탕(배열·mapping·memory 객체)이 지금 환경에 달려 있지 않다 — 쓰기가 사라졌다. push 는 인자의 호출 앞뒤로 배열 객체가 바뀐 것
    repeat  한 문장 실행에서 같은 호출식이 두 번 이상 실행됐다
    sites   [갈래, 함수, 줄] 목록. probes = 실제로 감싼 자리(엔진에 그 이름이 없으면 빠진다)
    (LOG_impl I-193) v19 의 push·pop 은 delete 와 같은 쓰기 길을 지난다 — 인자를 다 계산한 뒤 칸을 찾으므로 사라졌는지는 _finish 가 본다(lost_write).
    looked  갈래마다 실제로 들여다본 횟수. 감싼 자리가 있어도 엔진의 안쪽이 바뀌면 조용히 아무것도 보지 않을 수 있다 — 기록에는 넣지 않고
            temp/test_measure_tap.py 가 0 이 아님을 본다. v18 의 기록에서 lost_pointer 는 보지 않은 것이다(deref 가 _memory_cell 로 옮겨짐)."""

    def __init__(self, patches):
        from Interpreter.Engine import Engine
        from Interpreter.Semantics.Evaluation import Evaluation
        from Interpreter.Semantics.Update import Update
        self.lost, self.repeat, self.sites, self.probes = 0, 0, collections.Counter(), []
        self.looked = collections.Counter()
        self.gen, self._at, self._stmts, self._line = 0, [None], [], [None]     # _at = 왼쪽 자리를 찾기 시작한 때의 gen
        for cls, name, make in ((Engine, "_dispatch_statement", self._stmt), (Engine, "invoke_callee", self._call),
                                (Update, "update_left_var", self._enter), (Update, "_finish_write", self._finish),
                                (Engine, "_store_memory_pointer", self._pointer), (Evaluation, "evaluate_member_access_context", self._push)):
            if name in cls.__dict__:
                patches.wrap(cls, name, make)
                self.probes.append(name)

    def _note(self, kind, an):
        if kind == "repeat":
            self.repeat += 1
        else:
            self.lost += 1
        self.sites[(kind, str(getattr(an, "current_target_function", None)), int(self._line[-1] or -1))] += 1

    def _stmt(self, orig):
        def w(eng, stmt, *a, **k):
            self._stmts.append({})
            self._line.append(getattr(stmt, "src_line", None))
            try:
                return orig(eng, stmt, *a, **k)
            finally:
                self._stmts.pop()
                self._line.pop()
        return w

    def _call(self, orig):
        def w(eng, fcfg, args, env, *, kind, call_expr=None):
            top = self._stmts[-1] if self._stmts else None
            if top is not None and call_expr is not None:
                self.looked["repeat"] += 1
                top[id(call_expr)] = top.get(id(call_expr), 0) + 1
                if top[id(call_expr)] > 1:
                    self._note("repeat", eng.an)
            self._stmts.append(None)                  # callee 의 조건식은 문장이 아니다
            self._at.append(None)
            try:
                return orig(eng, fcfg, args, env, kind=kind, call_expr=call_expr)
            finally:
                self._stmts.pop()
                self._at.pop()
                self.gen += 1
        return w

    def _enter(self, orig):
        def w(up, *a, **k):
            self._at.append(self.gen)
            try:
                return orig(up, *a, **k)
            finally:
                self._at.pop()
        return w

    @staticmethod
    def _attached(env, objs):
        want, seen, todo = {id(o) for o in objs}, set(), list(env.values())
        while todo and want:
            v = todo.pop()
            if id(v) in seen:
                continue
            seen.add(id(v))
            want.discard(id(v))
            for f in ("members", "elements", "mapping", "sym_cells", "gone"):      # gone = 배열에서 빠진 칸(v19)
                todo.extend((getattr(v, f, None) or {}).values())
            if getattr(v, "summary", None) is not None:
                todo.append(v.summary)
        return not want

    @staticmethod
    def _stored(pending, storage):
        """쓴 칸의 바탕 가운데 환경에 달려 있어야 하는 것. v19 에서 어느 칸인지 하나로 정해지지 않는 단계를 지나면 그 아래는 사본이고, 쓴 값은 전파가
        실제 칸들에 나눠 준다 — 사본이 달려 있지 않은 것은 사라진 쓰기가 아니다. v18 의 KeyRes 에는 bound 가 없어 예전처럼 모두 본다."""
        out = []
        for c, res, *_rest in pending:
            out.append(c)
            if hasattr(res, "bound") and (res.kind == "range" or storage.undecided(c, res)):
                break
        return out

    def _finish(self, orig):
        def w(up, pending, variables, *rest):
            # _at 의 끝이 None = delete(자리를 먼저 찾고 쓰기를 따로 마친다, v19 는 push·pop 도) — 그사이를 모르므로 늘 본다
            if pending and self._at[-1] != self.gen:
                self.looked["lost_write"] += 1
                if not self._attached(variables, self._stored(pending, up.an.storage)):
                    self._note("lost_write", up.an)
            return orig(up, pending, variables, *rest)
        return w

    def _pointer(self, orig):
        def w(eng, lexp, rexpr, variables, stmt):
            st, g, got = eng.an.storage, self.gen, []
            deref, nested = st.deref, "deref" in st.__dict__      # 오른쪽에서 부른 함수 안에 또 포인터 대입이 있으면 바깥의 것이 이미 끼워져 있다

            def tap(v, env):
                r = deref(v, env)
                if env is variables and sys._getframe(1).f_code.co_name in ("_store_memory_pointer", "_memory_cell"):     # 뒤의 것은 v18 부터
                    got.append(r)
                return r
            st.deref = tap
            try:
                done = orig(eng, lexp, rexpr, variables, stmt)
            finally:
                if nested:
                    st.deref = deref
                else:
                    del st.deref
            self.looked["lost_pointer"] += bool(done and got)
            if done and got and self.gen != g and not eng._is_bottom_env(variables) and not self._attached(variables, got[-1:]):
                self._note("lost_pointer", eng.an)
            return done
        return w

    def _push(self, orig):
        from Domain.Variable import ArrayVariable
        from Interpreter.Semantics.Evaluation import _expr_has_call

        def w(ev, expr, variables, callerObject=None, callerContext=None):
            if getattr(expr, "member", None) != "push" or callerContext != "functionCallContext" or not getattr(ev, "_call_args", None) \
                    or hasattr(ev.an.storage, "resize") \
                    or _expr_has_call(expr.base):     # v19 는 _finish 가 본다 · 바탕에 호출이 있으면 미리 읽지 않는다(호출이 늘어난다)
                return orig(ev, expr, variables, callerObject, callerContext)
            g, args = self.gen, ev._call_args
            ev._call_args = None                      # 바탕만 읽는다 — push 가 잡을 객체와 같은 것
            try:
                old = ev.evaluate_expression(expr.base, variables, None, None)
            finally:
                ev._call_args = args
            old = ev.an.storage.deref(old, variables)
            self.looked["lost_push"] += isinstance(old, ArrayVariable)
            r = orig(ev, expr, variables, callerObject, callerContext)
            if isinstance(old, ArrayVariable) and self.gen != g and not ev.engine._is_bottom_env(variables) and not self._attached(variables, [old]):
                self._note("lost_push", ev.an)
            return r
        return w

    def result(self):
        return {"lost": self.lost, "repeat": self.repeat, "sites": [[*k, n] for k, n in sorted(self.sites.items())][:40], "probes": self.probes}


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
            "order_unknown": len(getattr(ca, "_order_unknown", None) or ()),        # 이름 붙인 인자·emit 의 선언을 못 찾아 적은 순서로 실행한 자리(C-43 뒤의 엔진)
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
