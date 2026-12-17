"""(2026-12-17 사용자 승인, DECISIONS C-42 — KNOWN_ISSUES I51, 설계 evaluation/CALLEE_PATH_KEY_DESIGN.md §5b) 조건식을 실제 실행처럼 한 번 실행한다.

해석기는 조건식 하나를 여러 자리에서 평가한다(정제·가능성 검사·간선마다 다시·루프 지연값). 그 안의 호출이 상태를 바꾸면 쓰기가 평가
횟수만큼 적용되고, `&&`·`||` 의 오른쪽은 실행되지 않을 때도 쓰였다. 여기서는 조건 노드를 방문할 때 들어온 환경의 **사본**에서 조건식을
정해진 순서(CallOnce 의 표)로, 단락을 지키며 **한 번** 실행한다. callee 기록(Step Into)도 이 한 번에서만 남는다.

    execute(cond, env) → (cond′, env′)

  · 아무 호출도 상태·memory 에 쓰지 않았고 늘 revert 하는 오른쪽도 없으면 cond′ = cond, env′ = env(같은 객체) — 값 계산은 예전 그대로다.
  · 쓴 호출은 임시 값 `TMP…`(그 호출의 반환)으로 바꾸고 쓰기는 env′ 에 한 번 들어간다. 그 뒤의 정제·가능성 검사는 임시 값만 본다.
  · 임시 값으로 바뀐 호출보다 먼저 실행되고 그 호출이 바꾼 것을 읽는 부분식은 쓰기 전 값을 임시 값으로 떠 둔다(`t == 0 && inc()`).
  · 실행될 수 없는 오른쪽이 정제 때 쓰기나 ⊥ 를 만들면 버린다 — 왼쪽이 이미 결과를 정한다(`x > 5 && inc()`, x = 1).
  · 실행되면 늘 revert 하는 오른쪽이면 왼쪽이 단락시키는 경로만 남는다(`x == 0 || fail()`).

썼는가는 정적 추측도 값의 비교도 아니라 이 실행에서 **쓰기가 일어났는가**(Engine._write_log)로 정한다. 값 비교로는 모자란다: t = ⊤ 이면
`t += 1` 뒤에도 ⊤ 라 달라지지 않지만, `inc() && t == 5` 처럼 정제가 t 를 좁힌 뒤 다시 실행하면 6 이 되어 참 갈래가 사라진다.
좁힌 환경에서 일어날 수 있는 쓰기는 넓은 환경에서도 일어나므로, 여기서 쓰지 않은 호출은 정제가 다시 실행해도 쓰지 않는다.
"""
from __future__ import annotations

from Domain.IR import Expression
from Domain.Variable import StorageRef, Variables
from Interpreter.Semantics.CallOnce import BINARY, ORDER, active, effect, number
from Interpreter.Semantics.SideEffects import _derive, _one
from Utils.Helper import VariableEnv

TMP = "\x1d"                # 임시 값 이름의 앞 글자 — SHADOW_SEP(\x1f)·REF_SEP(\x1e) 와 다르다. 조건 노드의 환경에만 있고 간선에서 지운다
_LOGIC = ("&&", "||")
LOCAL = "\x1c"              # 쓰기 기록에서 지역변수 이름의 앞 글자 — callee 에서 돌아올 때 버린다(Engine.interpret_function_cfg)


def is_tmp(name) -> bool:
    return isinstance(name, str) and name.startswith(TMP)


def strip_tmps(env):
    """간선으로 나가는 환경에서 임시 값을 지운다(제자리)."""
    if env:
        for k in [k for k in env if is_tmp(k)]:
            del env[k]
    return env


def has_call(e) -> bool:
    """식 안에 호출 모양이 있는가(형변환·생성자 포함, 보수적). 식마다 한 번만 센다."""
    if not isinstance(e, Expression):
        return False
    c = e.__dict__.get("_has_call")
    if c is None:
        from Interpreter.Semantics.Evaluation import _expr_has_call
        c = e.__dict__["_has_call"] = _expr_has_call(e)
    return c


# ── 왼쪽 식이 읽는 것 ──────────────────────────────────────────────
def _reads(e, acc: set) -> bool:
    """식이 읽는 이름을 acc 에 모은다. 호출이 있으면 True(무엇을 읽는지 모른다)."""
    if not isinstance(e, Expression):
        return False
    call = getattr(e, "context", None) in ("FunctionCallContext", "FunctionCallOptionContext")
    if getattr(e, "context", None) == "IdentifierExpContext" and e.identifier:
        acc.add(e.identifier)
    for f in ("left", "right", "function", "base", "index", "expression", "condition", "true_expr", "false_expr"):
        call = _reads(getattr(e, f, None), acc) or call
    if getattr(e, "context", None) == "MemberAccessContext" and getattr(e.base, "identifier", None) and e.member:
        acc.add("%s.%s" % (e.base.identifier, e.member))            # msg.sender 같은 전역
    for x in (getattr(e, "arguments", None) or []) + (getattr(e, "elements", None) or []):
        call = _reads(x, acc) or call
    return call


def run_tracked(eng, expr, env, call_ctx=None, caller=None):
    """식을 정해진 순서(CallOnce)로 실행하고 평가한다(env 제자리). (값, ⊥ 가 됐나, 쓴 이름들)."""
    return track(eng, env, lambda: eng.eval.run(expr, env, caller, call_ctx))


def track(eng, env, run):
    """run() 을 하며 env 에 일어난 쓰기를 지켜본다 → (값, ⊥ 가 됐나, 쓴 이름들). 이름 = 상태변수 이름 · 전부터 있던 memory 객체 키 ·
    "*"(무엇인지 모름) · 이 프레임의 지역변수 이름(대입식). 안의 호출이 새로 만든 memory 객체에 쓴 것은 세지 않는다 — 밖에서 볼 수 없다."""
    heap = eng.an.storage.HEAP + eng.an.storage.REF_SEP
    had = {k for k in env if k.startswith(heap)}
    outer, eng._write_log = eng._write_log, set()
    try:
        v = run()
        log = eng._write_log
    finally:
        if outer is not None:
            outer |= eng._write_log
        eng._write_log = outer
    return v, eng._is_bottom_env(env), {n.lstrip(LOCAL) for n in log if not n.startswith(heap) or n in had}


def replace_env(env: dict, new: dict) -> None:
    """env 의 내용을 new 로 바꾼다 — dict 도 그 안의 변수 객체도 그대로 두고 내용만(제자리). new 는 버릴 환경이어야 한다(안쪽을 나눠 가진다).
    식을 평가하는 자리는 객체를 먼저 잡아 두고 평가한 뒤 거기에 쓴다(`uint256 y = c ? dec() : 3` 의 y, `m[c ? dec() : 3] = 1` 의 m).
    callee 복귀 되쓰기(Engine._interpret_callee_body)가 상태변수 객체를 제자리에서 바꾸는 것과 같은 약속이다."""
    if env is new:
        return
    items, used = dict(new), set()
    for k, v in items.items():
        cur = env.get(k)
        if cur is None or cur is v or type(cur) is not type(v) or id(cur) in used:
            continue
        used.add(id(cur))
        d = dict(v.__dict__)
        cur.__dict__.clear()
        cur.__dict__.update(d)
        items[k] = cur
    env.clear()
    env.update(items)


def detached(v):
    """환경을 바꾼 뒤에도 쓸 식의 값 — 환경 안의 객체(struct·배열 등)면 사본."""
    if isinstance(v, (list, tuple)):
        return [detached(x) for x in v]
    return VariableEnv.copy_single_variable(v) if isinstance(v, Variables) else v


class CondExec:
    """조건식 한 번의 실행. 엔진마다 하나, 실행마다 임시 이름 번호를 새로 센다."""

    def __init__(self, engine):
        self.eng = engine

    # ── 입구 ──
    def execute(self, cond, env):
        """조건식 cond 를 env 의 사본에서 한 번 실행한다. (cond′, env′) — 바뀐 것이 없으면 (cond, env) 그대로."""
        if not active(cond) or not env or self.eng._is_bottom_env(env):
            return cond, env
        self._hoisted, self._pos, self._wrote = False, {}, set()
        self._number(cond)
        number(cond)
        e, out = self._exec(cond, VariableEnv.copy_variables(env))
        if not self._hoisted:
            return cond, env
        return e, out

    # ── 한 걸음 ──
    def _exec(self, e, env):
        """e 를 env 에서 실행한다(env 는 이 함수의 것 — 제자리에서 바뀐다). (e′, 실행 뒤 환경)."""
        if not active(e):
            return e, env
        if effect(e):
            return self._effect(e, env)
        ctx, op = getattr(e, "context", None), getattr(e, "operator", None)
        if ctx == "TupleExpressionContext" and len(getattr(e, "elements", None) or []) == 1:
            x, env = self._exec(e.elements[0], env)
            return self._with(e, elements=[x]), env
        if op == "!" and isinstance(getattr(e, "expression", None), Expression):
            x, env = self._exec(e.expression, env)
            return self._with(e, expression=x), env
        if isinstance(getattr(e, "left", None), Expression) and isinstance(getattr(e, "right", None), Expression):
            if op in _LOGIC:
                return self._logic(e, env)
            if ctx in BINARY:
                return self._binary(e, env)
        return self._unit(e, env)

    def _effect(self, e, env):
        """(C-43) 조건식 안의 `x++`·`(x = e)` — 제 차례에 쓰고 식에는 자리를 남긴다(후위는 쓰기 전 값 = x ∓ 1). 정제가 x 를 그대로 좁힌다.
        자리 안에 실행할 것이 있으면 값을 임시 값으로."""
        place = e.left if e.context == "AssignmentOpContext" else e.expression
        v, bottom, wrote = run_tracked(self.eng, e, env)
        self._hoisted = True
        self._wrote |= wrote
        if bottom:
            return e, env
        if active(place):
            return self._tmp(v, env, e), env
        if e.context != "UnarySuffixOpContext":
            return place, env
        return Expression(left=place, operator="-" if e.operator == "++" else "+", right=_one(), context="AdditiveOpContext"), env

    def _binary(self, e, env):
        # 두 자식의 순서는 CallOnce 의 표 — 먼저 실행한 쪽이 읽은 값을 나중 쪽이 바꾸면 쓰기 전 값을 떠 둔다
        one = ORDER[e.context](self.eng.eval, e, env)[0][1]
        a, b = ("right", "left") if one is e.right else ("left", "right")
        first, env = self._exec(getattr(e, a), env)
        if not active(getattr(e, b)) or self.eng._is_bottom_env(env):      # 먼저 실행한 쪽이 늘 revert 면 나중 쪽은 실행되지 않는다
            return self._with(e, **{a: first}), env
        pre = VariableEnv.copy_variables(env)
        mark, self._wrote = self._wrote, set()
        second, env = self._exec(getattr(e, b), env)
        if self._wrote and not self.eng._is_bottom_env(env):
            first, env = self._keep(first, pre, env, getattr(e, a))
        self._wrote |= mark
        return self._with(e, **{a: first, b: second}), env

    def _logic(self, e, env):
        eng, go = self.eng, e.operator == "&&"
        left, env = self._exec(e.left, env)
        if not active(e.right) or eng._is_bottom_env(env):
            return self._with(e, left=left), env
        # 오른쪽은 왼쪽이 참(||: 거짓)인 환경에서만 실행된다
        run = VariableEnv.copy_variables(env)
        eng.ref.update_variables_with_condition(run, left, go)
        if not eng._branch_feasible(run, left, go):
            if self._harmless(e.right, env):
                return self._with(e, left=left), env
            self._hoisted = True                    # 실행되지 않는다 — 결과는 왼쪽이 정한다
            return left, env
        pre = VariableEnv.copy_variables(run)
        mark, self._hoisted = self._hoisted, False
        before, self._wrote = self._wrote, set()
        right, run = self._exec(e.right, run)
        changed, self._hoisted = self._hoisted, self._hoisted or mark      # 오른쪽 식이나 환경이 달라졌나
        here, self._wrote = self._wrote, self._wrote | before
        skip = VariableEnv.copy_variables(env)
        can_skip = eng._branch_feasible(skip, left, not go)
        if eng._is_bottom_env(run):                 # 실행되면 늘 revert — 단락시키는 경로만 남는다
            if not can_skip:                        # 조건 전체가 늘 revert — 정제가 같은 환경에서 ⊥ 를 만든다(예전 그대로)
                self._hoisted = mark
                return self._with(e, left=left), run
            self._hoisted = True
            eng.ref.update_variables_with_condition(skip, left, not go)
            return left, skip
        if not changed:
            if self._harmless(e.right, env):
                return self._with(e, left=left), env
            # 왼쪽이 막아 주던 ⊥·쓰기를 정제가 다시 만들지 않게 실행한 값으로 고정한다
            with eng._no_callee_capture():
                v = eng.eval.evaluate_expression(e.right, VariableEnv.copy_variables(pre), None, None)
            self._hoisted = True
            return self._with(e, left=left, right=self._tmp(v, env, e.right)), env
        if here:
            self._wrote, all_ = here, self._wrote
            left, run = self._keep(left, pre, run, e.left, also=env)
            self._wrote = all_
        if can_skip:
            run = VariableEnv.join_variables_simple(skip, run)
        return self._with(e, left=left, right=right), run

    def _unit(self, e, env):
        """호출이 든 식 하나를 통째로 실행한다. 바뀐 것이 있으면 값 전체를 임시 값으로."""
        start = VariableEnv.copy_variables(env)
        v, bottom, wrote = run_tracked(self.eng, e, env)
        if bottom:
            # 늘 revert 면 정제도 같은 환경에서 ⊥ 를 만든다(예전 그대로). 정제가 실행하지 않는 호출(외부 호출의 인자 등)이 되돌렸으면 여기서 ⊥
            with self.eng._no_callee_capture():
                self.eng.eval.evaluate_expression(e, start, None, None)
            self._hoisted = self._hoisted or not self.eng._is_bottom_env(start)
            return e, env
        if not wrote:
            return e, env
        self._hoisted = True
        self._wrote |= wrote
        return self._tmp(v, env, e), env

    # ── 보조 ──
    def _with(self, e, **kw):
        if all(getattr(e, k) is v or (isinstance(v, list) and len(v) == 1 and getattr(e, k)[0] is v[0]) for k, v in kw.items()):
            return e
        out = _derive(e)
        out.__dict__.pop("_has_call", None)
        for k, v in kw.items():
            setattr(out, k, v)
        return out

    def _number(self, e):
        """식마다 번호(앞에서부터) — 같은 자리의 임시 값은 방문마다 같은 이름이라 고정점의 join 이 맞는 것끼리 합친다."""
        if isinstance(e, Expression) and id(e) not in self._pos:
            self._pos[id(e)] = len(self._pos)
            for f in ("expression", "left", "right"):
                self._number(getattr(e, f, None))
            for x in getattr(e, "elements", None) or []:
                self._number(x)

    def _tmp(self, value, env, e, kind="c"):
        name = "%s%s%d" % (TMP, kind, self._pos[id(e)])
        if isinstance(value, Variables):
            v = VariableEnv.copy_single_variable(value)
            if not isinstance(v, StorageRef):
                v.identifier = name
        else:
            v = Variables(identifier=name, value=VariableEnv._copy_value(value), scope="local")
        env[name] = v
        return Expression(identifier=name, context="IdentifierExpContext")

    def _keep(self, left, pre, env, orig, also=None):
        """나중에 실행한 쪽이 먼저 실행한 식 left(원래 식 orig)가 읽는 것을 바꿨으면, 쓰기 전 환경(pre)에서의 값을 임시 값으로 떠 둔다.
        also = 나중 쪽을 실행하지 않은 경로의 환경 — 값은 그 경로 것까지 담아야 한다."""
        if isinstance(left, Expression) and getattr(left, "identifier", None) and is_tmp(left.identifier):
            return left, env
        names = set()
        call = _reads(left, names)
        # 호출이 있거나 참조(storage 위치·memory 객체)를 거쳐 읽으면 무엇을 읽는지 이름으로 알 수 없다 — 겹친다고 본다
        loose = call or any(isinstance(pre.get(n), StorageRef) for n in names)
        if not names and not call or not (loose or "*" in self._wrote or names & self._wrote
                                          or any(n.startswith(self.eng.an.storage.HEAP) for n in self._wrote)):
            return left, env
        with self.eng._no_callee_capture():
            v = self.eng.eval.evaluate_expression(left, VariableEnv.copy_variables(also if also is not None else pre), None, None)
        return self._tmp(v, env, orig, "k"), env

    def _harmless(self, e, env) -> bool:
        """정제가 하듯 오른쪽을 왼쪽 조건 없이 평가해도 쓰기도 ⊥ 도 없는가."""
        with self.eng._no_callee_capture():
            _v, bottom, wrote = run_tracked(self.eng, e, VariableEnv.copy_variables(env))
        return not bottom and not wrote
