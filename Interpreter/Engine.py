# engine.py (SolDebug 통합 버전)

from __future__ import annotations
from typing import TYPE_CHECKING, Optional
if TYPE_CHECKING:
    from Analyzer.ContractAnalyzer import ContractAnalyzer

from Interpreter.Semantics import Removed
from Domain.Variable import hit_rest, StorageRef, Variables, MappingVariable, ArrayVariable, StructVariable, EnumVariable
from Domain.IR import Expression
from Domain.Interval import UnsignedIntegerInterval, IntegerInterval, BoolInterval
from Domain.AddressSet import THIS_ADDRESS, AddressSet
from Domain.BytesSet import BytesSet
from Domain.FunctionRef import FunctionRef
from Domain.Annotation import CompoundDuringAnnotation, CompoundPostAnnotation
from Utils.CFG import CFGNode, FunctionCFG
from Utils.Helper import VariableEnv
from Interpreter.Semantics.Evaluation import coerce_to_declared
from Interpreter.Semantics.CondExec import LOCAL, CondExec, has_call, is_tmp, strip_tmps
from Interpreter.Semantics.CallOnce import active, number, root_name
import copy
import re
from collections import deque
from typing import cast


class _OrderedNodes(dict):
    """(2026-12-05) 발견 순서를 지키는 노드 집합 — `add`·`in`·순회·`len`. 순회는 그 시점 사본(순회 중 add 해도 안전).
    `traverse_loop_nodes` 가 쓴다: 루프 fixpoint 의 작업 순서가 실행마다 같아야 한다(DECISIONS D2-42)."""
    __slots__ = ()

    def add(self, x):
        self[x] = None

    def __iter__(self):
        return iter(list(self.keys()))



class _ReturnAcc(list):
    """(2026-12-14, D2-46) worklist 의 반환값 누산기. 리스트 = 루프 밖 return(+ "__STOP__" 표지), loop_vals = 루프 fixpoint 안 return."""
    def __init__(self):
        super().__init__()
        self.loop_vals = []


_NO_PRE = object()      # (2026-12-25, KNOWN_ISSUES I134) _interpret_var_decl 의 shadow_pre "계산하지 않음" 표시


class Engine:
    def __init__(self, an: "ContractAnalyzer"):
        self.an = an
        # ── 기록 제어 플래그(기존 Runtime 것이 여기로 이동) ───────────────
        self._record_enabled: bool = True
        self._suppress_stmt_records: bool = False  # 고정점 중 문장 기록 억제
        self._in_widening_mode: bool = False  # widening 중에는 side-effect 억제
        # (2026-12-17 사용자 승인, DECISIONS C-42) 조건식 한 번 실행(CondExec)과 callee 기록 나무 — 아래 `_capture_callee_states`
        self._write_log: set | None = None    # 지켜보는 동안(CondExec.run_tracked) 일어난 상태·memory 쓰기의 뿌리 이름
        self._alloc_merged: bool = False      # (C-43) 같은 할당 지점의 memory 객체가 합쳐졌나 — 합쳐지면 먼저 읽은 값이 넓어진다(CallOnce._finish)
        self._capture_stack: list = []        # 기록 중인 프레임마다 {자리: 항목} — 맨 아래 = 대상 함수
        self._in_message = False                # 오류 문구(require 의 글, revert·사용자 오류의 인자)를 평가하는 중
        self._call_value = None                 # (2026-12-18, I81) 지금 부르는 자기 호출의 `{value: v}` — _interpret_callee_body 가 msg.value 로 쓴다
        self._try_run = None                    # (2026-12-18, I76) 실행 중인 try 의 바깥 호출 — {pid, pre, entered, node}
        self._skipped_call = None               # 그래서 본문을 실행하지 않은 호출 (호출식, 이름) — 화면의 호출 목록이 이유를 적는다
        self._trace_stack: list = []          # (C-44) 기록 중인 프레임마다 실행이 끝난 호출 [(노드, 순번, 외부 호출 이름|None)] — calls(n) 의 순서
        self._unchecked: bool = False  # (Phase 2) 지금 해석 중인 문장이 `unchecked { }` 안인가 → unsigned 뺄셈 wrap

    # ── lazy properties (그대로 유지) ──────────────────────────────────
    @property
    def ref(self):
        return self.an.refiner
    @property
    def rec(self):
        return self.an.recorder
    @property
    def eval(self):
        return self.an.evaluator
    @property
    def up(self):
        return self.an.updater


    # =================================================================
    #  (통합) 문장 해석기 – 기존 Runtime.* 가 여기로 이동
    # =================================================================
    def update_statement_with_variables(self, stmt, current_variables, ret_acc=None, node=None):
        # ★ N4/S1. "지금 해석 중인 노드" = callee 로 하강할 때의 **호출 지점**.
        #   여기에 두는 이유: `_run_worklist` 는 평문 노드에 `transfer_function` 을 쓰지 않고
        #   이 함수를 직접 부른다. 두 경로(`transfer_function` / `_run_worklist`)가 모두
        #   `node=` 를 넘기므로 이 한 곳이 유일한 공통 지점이다.
        #   callee 해석 중에는 callee 자신의 노드로 덮이지만, `interpret_function_cfg` 가
        #   **진입 시점에 로컬로 받아두므로** 중첩 호출에서도 각 프레임이 자기 호출 지점을 쥔다.
        if node is not None:
            self._call_site_node = node
        # (2026-11-27, 4단계) 도달 불가가 된 환경(⊥ 참조 = 후보 없음)에서는 문장을 실행하지 않는다 — 같은 노드의 앞 문장이
        #   범위 밖 쓰기 등으로 경로를 ⊥ 로 만든 뒤, 다음 문장이 후보 없는 참조를 펼치다 오류가 났다(BSB getStakersList)
        #   memory 참조는 선언 때 항상 묶이므로 후보가 비었으면 ⊥ 다(⊥ 끼리 합치면 표시가 "(unbound)" 가 되어 값으로는 못 가린다)
        #   (2026-12-03 사용자 승인) 일반화: 도달 불가 환경(변수 하나라도 ⊥ — ⊥ 참조 포함)에서는 문장을 실행하지 않는다(불변식).
        if self._is_bottom_env(current_variables):
            return current_variables
        # (Phase 2) unchecked 문맥은 문장 단위로 켜고, callee 해석이 끝나면 되돌린다.
        _old_unchecked = self._unchecked
        self._unchecked = bool(getattr(node, "unchecked_block", False)) if node is not None else _old_unchecked
        try:
            if self._stmt_has_call(stmt):           # (2026-12-17, C-43) 호출과 함께 있는 부수효과는 순서 표의 제 차례에 실행한다
                return self._dispatch_statement(stmt, current_variables, ret_acc, node)
            # (2026-11-30) 식 안의 부수효과(`x++`·`(x = e)` …) — 효과를 먼저 실행하고 부수효과 없는 문장을 해석한다(SideEffects.py)
            effects, stmt = self._purified_statement(stmt)
            for eff in effects:
                current_variables = self._run_effect(eff, current_variables, node)
            return self._dispatch_statement(stmt, current_variables, ret_acc, node)
        finally:
            self._unchecked = _old_unchecked

    # ── (2026-11-30) 식 안의 부수효과 ─────────────────────────────────────
    @staticmethod
    def _purified_statement(stmt):
        from Interpreter.Semantics.SideEffects import purify_statement
        c = stmt.__dict__.get("_se_stmt")
        if c is None:
            c = purify_statement(stmt)
            stmt.__dict__["_se_stmt"] = c
        return c

    @staticmethod
    def _cond_of(node):
        """조건 노드의 (원래 식, 부수효과 없는 식, 효과 문장들). 조건이 바뀌면(증분 modify) 다시 만든다."""
        from Interpreter.Semantics.SideEffects import purify_expr
        from Interpreter.Semantics.CondExec import has_call
        e = getattr(node, "condition_expr", None)
        if e is None:
            return None
        c = node.__dict__.get("_se_cond")
        if c is None or c[0] is not e:
            # (2026-12-17, C-43) 호출과 함께 있는 부수효과는 정리하지 않는다 — CondExec 가 순서 표의 제 차례에 쓴다
            pure, effs = (e, []) if has_call(e) else purify_expr(e, getattr(node, "src_line", None))
            c = (e, pure, effs)
            node.__dict__["_se_cond"] = c
        return c

    def _cond_expr(self, node):
        """정제·가능성 검사가 보는 조건식. (C-42) 이번 방문에서 한 번 실행하며 호출을 임시 값으로 바꿨으면 그 식."""
        c = self._cond_of(node)
        if c is None:
            return None
        r = node.__dict__.get("_cond_run")
        return r[1] if r is not None and r[0] is c[1] else c[1]

    def _execute_cond(self, node, env):
        """(2026-12-17, C-42) 조건식을 들어온 환경에서 한 번 실행한다 → 노드의 출력 환경. 바뀐 것이 없으면 env 그대로(같은 객체)."""
        node.__dict__.pop("_cond_run", None)
        c, msg = self._cond_of(node), getattr(node, "message_expr", None)
        if c is None or not (has_call(c[1]) or active(msg)):
            return env
        old_unchecked, self._unchecked = self._unchecked, bool(getattr(node, "unchecked_block", False))
        self._call_site_node = node
        try:
            e, out = CondExec(self).execute(c[1], env)
            if active(msg) and not self._is_bottom_env(out):
                # (C-43) require 의 글은 조건이 참이어도 조건 다음에 평가된다 — 글의 값은 쓰지 않고 안의 호출만 실행한다
                out = VariableEnv.copy_variables(out) if out is env else out
                with self.eval.call_scope(fresh=True):
                    number(msg)
                    self._in_message = True
                    try:
                        self.eval.settle(msg, out)
                    finally:
                        self._in_message = False
        finally:
            self._unchecked = old_unchecked
        if e is not c[1]:
            node._cond_run = (c[1], e)
            f = getattr(self.an, "_cond_fixed", None)
            if f is not None:                    # 점검·측정용 — 어느 조건의 호출을 고정했나
                f.add((getattr(self.an, "current_target_function", None), getattr(node, "src_line", None)))
        return out

    def _apply_cond_effects(self, node, env):
        """조건식 안의 부수효과를 노드의 출력 상태에 한 번 적용한다(정제·가능성 검사는 부수효과 없는 식으로)."""
        c = self._cond_of(node)
        if c is None or not c[2] or not env or self._is_bottom_env(env):
            return env
        old_unchecked = self._unchecked
        self._unchecked = bool(getattr(node, "unchecked_block", False))
        self._call_site_node = node             # 조건식 안의 호출도 호출 지점 = 이 조건 노드
        try:
            for eff in c[2]:
                env = self._run_effect(eff, env, node)
        finally:
            self._unchecked = old_unchecked
        return env

    def _run_effect(self, eff, env, node):
        """효과 문장 하나 실행. 조건부 효과(Guarded)는 '조건이 실행 극성인 env 에 효과 적용' ⊔ '효과 없는 env'."""
        if getattr(eff, "statement_type", None) != "guarded":
            return self._dispatch_statement(eff, env, None, node)
        if not env or self._is_bottom_env(env):
            return env
        run = VariableEnv.copy_variables(env)
        self.ref.update_variables_with_condition(run, eff.cond, eff.when)
        if not self._branch_feasible(run, eff.cond, eff.when) or self._is_bottom_env(run):
            return env                          # 효과가 실행되는 경로가 없다
        for sub in eff.effects:
            run = self._run_effect(sub, run, node)
        if self._is_bottom_env(run):
            return env
        skip = VariableEnv.copy_variables(env)
        if self._branch_feasible(skip, eff.cond, not eff.when):
            return VariableEnv.join_variables_simple(skip, run)
        return run                              # 조건이 항상 실행 극성 — 효과가 항상 실행된다

    def _dispatch_statement(self, stmt, current_variables, ret_acc=None, node=None):
        """(2026-12-17 사용자 승인, DECISIONS C-43) 호출이 든 문장은 안의 호출을 정해진 순서로 먼저 한 번씩 실행하고(CallOnce), 그 결과로 해석한다."""
        if not self._stmt_has_call(stmt):
            return self._dispatch_by_type(stmt, current_variables, ret_acc, node)
        number(stmt)
        with self.eval.call_scope(getattr(stmt, "src_line", None), fresh=True):
            if stmt.statement_type == "functionCall":
                self._snapshot_before(stmt, current_variables, node)
            if not self.eval.settle_statement(stmt, current_variables):
                # 안의 호출이 늘 되돌려진다 — 이 문장은 실행되지 않는다(⊥ 환경의 규칙과 같다). 선언한 이름만 ⊥ 로 남긴다(예전과 같은 표시)
                if stmt.statement_type == "variableDeclaration":
                    self._interpret_var_decl(stmt, current_variables, declare_only=True)
                    self._set_bottom_env(current_variables)
                return current_variables
            return self._dispatch_by_type(stmt, current_variables, ret_acc, node)

    def _snapshot_before(self, stmt, variables, node) -> None:
        """(2026-10-23, M1) 호출 직전 상태 — 인자 intent(`@During transfer.arg[0] …`)는 인자가 평가되는 이 상태로 검증한다
        (예전엔 호출 **후** 상태로 인자식을 다시 평가했다). 대입문의 before_envs 와 같은 장치."""
        line_num = getattr(stmt, 'src_line', None)
        if self._record_enabled and not self._suppress_stmt_records and line_num is not None and node is not None:
            node.before_envs[line_num] = VariableEnv.copy_variables(variables)

    def _dispatch_by_type(self, stmt, current_variables, ret_acc=None, node=None):
        typ = stmt.statement_type
        if   typ == 'variableDeclaration':
            return self._interpret_var_decl(stmt, current_variables)
        elif typ == 'assignment':
            return self._interpret_assignment(stmt, current_variables, node=node)
        elif typ == 'unary':
            return self._interpret_unary(stmt, current_variables)
        elif typ == 'functionCall':
            return self._interpret_func_call(stmt, current_variables, node=node)
        elif typ == 'return':
            return self._interpret_return(stmt, current_variables, ret_acc)
        elif typ == 'revert':
            return self._interpret_revert(stmt, current_variables)
        elif typ == 'break':
            return self._interpret_break(stmt, current_variables)
        elif typ == 'continue':
            return self._interpret_continue(stmt, current_variables)
        elif typ == 'assembly':
            return self._interpret_assembly(stmt, current_variables)
        elif typ == 'emit':
            return self._interpret_emit(stmt, current_variables)
        elif typ == 'expression':
            if not self._is_bottom_env(current_variables):
                self._used(self.eval.evaluate_expression(stmt.expression, current_variables, None, None), current_variables)
            return current_variables
        else:
            raise ValueError(f"Statement '{typ}' is not implemented.")

    def _interpret_emit(self, stmt, variables):
        """emit 문(Phase 2): 인자 식만 평가한다(호출 부수효과). 이벤트 로그 자체는 추상 상태가 아니다."""
        if self._is_bottom_env(variables):
            return variables
        for arg in stmt.arguments:
            self._used(self.eval.evaluate_expression(arg, variables, None, None), variables)
        return variables

    def _used(self, value, variables) -> None:
        """(2026-12-18 사용자 승인, KNOWN_ISSUES I84) 문장이 변수에 담지 않고 쓰는 값 — ⊥ 이면 그것을 계산하다 늘 되돌려진 것이므로 문장 뒤는 도달하지 않는다.
        올 수 없음의 판정은 환경의 변수만 본다. 예전엔 `return a - 10;`(a = 5)·`emit E(a - 10);` 뒤가 정상 종료로 남았다."""
        if self.eval.is_dead_value(value) and not self._is_bottom_env(variables):
            self._set_bottom_env(variables)

    def _interpret_var_decl(self, stmt, variables, declare_only=False):
        var_type = stmt.type_obj
        var_name = stmt.var_name
        init_expr = None if declare_only else stmt.init_expr

        # (Phase 3b, D8) 바깥 이름을 가리는 선언 — 바깥 binding 을 보관(블록 종료 시 `_restrict_scope` 가 복원)
        if getattr(stmt, "shadow_unsupported", False):
            raise ValueError(f"line {stmt.src_line}: declaration of '{var_name}' shadows an outer name inside a "
                             f"block without a scope-exit node (bare/unchecked/do/try block) — not supported")
        if getattr(stmt, "shadows", False) and var_name in variables:
            variables[f"{var_name}{self.SHADOW_SEP}shadow@{id(stmt)}"] = variables[var_name]
        # (2026-12-25, KNOWN_ISSUES I134) 가리는 선언의 초기화식은 바깥 이름을 읽는다(Solidity — 이름은 선언 문장 뒤부터 보인다). 새 바인딩 전에 한 번
        #   계산해 두고 아래 2 에서 쓴다. memory 는 _bind_memory 가 먼저 풀고, storage 는 아래에서 바깥 환경으로 묶는다
        loc_ = getattr(var_type, "dataLocation", None)
        ref_kind = var_type.typeCategory in ("struct", "array", "mapping") and loc_ in ("memory", "storage")
        shadow_pre = _NO_PRE
        if getattr(stmt, "shadows", False) and init_expr is not None and not ref_kind:
            shadow_pre = self.eval.evaluate_expression(init_expr, variables, None, None)
        # (2026-10-23) 새 바인딩 — 이 이름을 읽던 선택자 셀(`m[i]`)은 이제 다른 위치를 가리킨다
        self.an.storage.on_assign(variables, var_name)
        if getattr(stmt, "unknown", False):                 # (2026-12-18, I80) catch 의 파라미터
            variables[var_name] = v = VariableEnv.top_from_soltype(var_type, var_name)
            v.scope = "local"
            return variables

        # ──────────────────────────────────────────────────────────────
        # 1. 선언 = 매 실행마다 새 변수
        #   ★ (Phase 3a, D2) 예전엔 "이미 있으면 건너뜀" 이라, 루프 안 선언이 다시 실행될 때 이전 반복 값이
        #     남았다(back-edge 로 들어온 같은 이름). 선언은 실행될 때마다 새 바인딩을 만든다.
        # ──────────────────────────────────────────────────────────────
        if var_type.typeCategory in ("struct", "array") and getattr(var_type, "dataLocation", None) == "memory":
            # (2026-11-27, 4단계) memory struct·배열 = heap 객체를 가리키는 참조
            self._bind_memory(variables, var_name, var_type, init_expr, stmt)
            return variables
        if var_type.typeCategory in ("struct", "array", "mapping") and getattr(var_type, "dataLocation", None) == "storage":
            # (2026-11-26) storage 참조 — 값을 복사하지 않고 위치에 묶는다(Storage.bind_ref)
            if getattr(stmt, "shadows", False) and init_expr is not None:
                # (I134) 가리는 참조는 새 참조를 넣기 전에 바깥 환경에서 풀어 묶는다(`P storage sp = sp;`)
                self.an.storage.bind_ref(variables, var_name, init_expr, type_info=var_type)
                return variables
            variables[var_name] = StorageRef(identifier=var_name, typeInfo=var_type)
            if init_expr is not None:
                self.an.storage.bind_ref(variables, var_name, init_expr)
            return variables
        if var_type.typeCategory in ("struct", "array", "mapping", "enum"):
            # (2026-11-27) enum 도 — 예전엔 일반 Variables 로 만들어 값이 `symbol_z` 문자열이었다(초기화식 없으면 아래 1-b 가 첫 멤버로)
            # ★ F29. 선언 statement 의 `type_obj` 로 매번 새로 만든다(프로토타입을 저장해 clone 하지 않는다). 만드는 방법은
            #   `ContractAnalyzer._create_variable_object` 하나뿐이다. (2026-11-25) struct·enum 정의는 타입이 들고 있다.
            variables[var_name] = self.an._create_variable_object(var_type, var_name, None)
        else:
            # Elementary / interface 타입 처리
            vobj = Variables(identifier=var_name, scope="local")
            vobj.typeInfo = var_type
            if var_type.typeCategory == "interface":
                ifc_name = getattr(var_type, 'interfaceName', None)
                vobj.value = AddressSet.top()
                if ifc_name:
                    vobj.value._cast_interface = ifc_name
            elif var_type.typeCategory == "function":     # (2026-10-23) 함수 포인터 = ⊤ (Domain/FunctionRef.py)
                vobj.value = FunctionRef.top()
            else:
                et = var_type.elementaryTypeName
                if et and et.startswith("uint"):
                    bits = var_type.intTypeLength or 256
                    vobj.value = UnsignedIntegerInterval.top(bits)
                elif et and et.startswith("int"):
                    bits = var_type.intTypeLength or 256
                    vobj.value = IntegerInterval.top(bits)
                elif et == "bool":
                    vobj.value = BoolInterval.top()
                elif et == "address":
                    vobj.value = AddressSet.top()
                else:
                    vobj.value = f"symbol_{var_name}"
            variables[var_name] = vobj

        # 1-b. 초기화식이 없으면 Solidity 기본값(0 / false / address(0) / 빈 동적 배열 / 0 으로 채운 struct·정적 배열).
        #   ★ (Phase 3a, D2) 예전엔 ⊤ 로 두었다(건전하지만 부정확). 파라미터·상태변수(⊤)와 달리 지역변수는 값이 정해져 있다.
        if init_expr is None:
            self.zero_init(variables[var_name])

        # ──────────────────────────────────────────────────────────────
        # 2. 초기화식이 있으면 항상 평가 (변수가 이미 있어도)
        # ──────────────────────────────────────────────────────────────
        if init_expr is not None:
            if var_type.typeCategory in ("struct", "array", "mapping"):
                # 구조체/배열/매핑: 초기화식 평가 결과로 변수 대체
                eval_result = shadow_pre if shadow_pre is not _NO_PRE else self.eval.evaluate_expression(init_expr, variables, None, None)
                if isinstance(eval_result, (StructVariable, ArrayVariable, MappingVariable)):
                    eval_result.identifier = var_name
                    variables[var_name] = eval_result
                    vobj = eval_result
                else:
                    if eval_result is None and not self._is_bottom_env(variables):
                        raise ValueError(f"initializer of '{var_name}' (`{init_expr}`) has no value")
                    vobj = variables[var_name]
            else:
                # Elementary 타입: 값 평가 후 업데이트
                vobj = variables[var_name]
                eval_result = shadow_pre if shadow_pre is not _NO_PRE else self.eval.evaluate_expression(init_expr, variables, None, None)

                # 평가 결과가 Variables 객체면 그 value를 추출
                if isinstance(eval_result, Variables) and not isinstance(eval_result, (ArrayVariable, StructVariable, MappingVariable)):
                    eval_result = getattr(eval_result, 'value', eval_result)
                if eval_result is None and not self._is_bottom_env(variables):
                    raise ValueError(f"initializer of '{var_name}' (`{init_expr}`) has no value")
                # (Phase 4b) 선언 타입으로 암묵 변환 — `coerce_to_declared` 주석 참고
                vobj.value = coerce_to_declared(eval_result, var_type, f"initializer of '{var_name}'")

                if self._record_enabled and not self._suppress_stmt_records:
                    self.rec.record_variable_declaration(
                        line_no=stmt.src_line,
                        var_name=var_name,
                        var_obj=vobj
                    )
                    # ★ assign_env에 선언 시점 값 기록 (During assignCurrent용)
                    fcfg = self.an.current_target_function_cfg
                    if fcfg is not None:
                        fcfg.assign_env[var_name] = VariableEnv.copy_single_variable(vobj)

        return variables

    def _bind_memory(self, variables, name, var_type, expr, site):
        """(2026-11-27, 4단계) memory 변수 name 을 expr 이 가리키는 객체에 묶는다. expr 이 이미 있는 memory 객체를 가리키면 별칭,
        아니면(새 할당·storage/calldata 복사·초기화 없음) 지점 site 의 새 heap 객체."""
        if self._is_bottom_env(variables):
            return
        if expr is None:
            obj = self.an._create_variable_object(var_type, name, None)
            self._delete_composite(obj)                     # 초기화 없는 memory 변수 = 0 으로 채운 새 객체(동적 배열 길이 0)
            ref = self.an.storage.alloc(variables, site, obj, var_type, name)
        else:
            ref = self.an.storage.to_memory(expr, variables, site, var_type, name)
        out = VariableEnv.copy_single_variable(ref)
        out.identifier = name
        out.typeInfo = var_type
        variables[name] = out
        self.an.storage.on_assign(variables, name)

    def _tuple_value(self, x, v, e, variables, stmt, k):
        """튜플의 원소 하나 — memory struct·배열 자리가 받는 struct·배열은 내용이 아니라 참조다(`(p, q) = (q, p)`). 이미 있는 객체면 그 객체,
        생성자·storage 에서 온 값이면 새 객체. 오른쪽이 호출 하나라 원소의 식이 없으면(외부 호출·abi.decode) 지점 = 문장의 k 째 자리 —
        원소마다 다른 객체다(문장 하나를 같이 쓰면 서로 다른 배열이 한 객체로 합쳐진다, CompoundLens.getGovProposals). (KNOWN_ISSUES I58)"""
        st = self.an.storage
        if not isinstance(v, (StructVariable, ArrayVariable)) or not st.is_memory_ref(variables.get(root_name(x))):
            return v
        ptr = self.eval.memory_pointer(e, variables) if e is not None else None
        if ptr is not None:
            return ptr
        return st.alloc(variables, e if e is not None else f"tuple:{k}@{id(stmt):x}", v, getattr(v, "typeInfo", None), "@elem")

    def _store_returned_ref(self, x, v, variables, stmt) -> bool:
        """튜플 대입의 원소 값이 memory 참조일 때(`(q[1], y) = f()`, `(p, y) = f()`) — 값 복사가 아니라 참조를 넣는다."""
        st = self.an.storage
        if not st.is_memory_ref(v):
            return False
        if getattr(x, "context", None) == "IdentifierExpContext":
            cur = variables.get(x.identifier)
            if not st.is_memory_ref(cur):
                return False
            out = VariableEnv.copy_single_variable(v)
            out.identifier, out.typeInfo = x.identifier, cur.typeInfo
            variables[x.identifier] = out
            st.on_assign(variables, x.identifier)
            return True
        return self._store_memory_pointer(x, v, variables, stmt)

    def _memory_paths(self, lexp, variables):
        """칸 식 → (참조를 푼 경로, 후보마다 나눈 경로 | None). 뿌리가 모두 memory 객체가 아니면 (None, None)."""
        from Interpreter.Semantics.Storage import expand_refs, split_choice
        if self._is_bottom_env(variables):
            return None, None
        path = self.an.storage.expand_pointers(expand_refs(self.an.storage.place_root(lexp, variables), variables), variables)
        if getattr(path, "context", None) not in ("MemberAccessContext", "IndexAccessContext"):
            return None, None
        if self.up._heap_rooted(path):
            return path, None
        alts = split_choice(path.base)
        if not alts:
            return None, None
        out = []
        for a in alts:
            out.append(copy.copy(path))
            out[-1].base = a
        return (path, out) if all(self.up._heap_rooted(a) for a in out) else (None, None)

    def _memory_cell(self, path, variables):
        """memory 객체의 칸 하나 → (담은 객체, 칸의 본보기). 복합 칸이 아니면 (None, None)."""
        st = self.an.storage
        container = st.deref(self.eval.evaluate_expression(path.base, variables, None, None), variables)
        if path.context == "MemberAccessContext":
            proto = container.members.get(path.member) if isinstance(container, StructVariable) else None
        else:
            proto = container.fresh_element("_") if isinstance(container, ArrayVariable) else None
        ok = isinstance(proto, (StructVariable, ArrayVariable)) or st.is_memory_ref(proto)
        return (container, proto) if ok else (None, None)

    def _memory_value(self, rexpr, proto, variables):
        st = self.an.storage
        return rexpr if st.is_memory_ref(rexpr) else \
            st.to_memory(rexpr, variables, rexpr, getattr(proto, "typeInfo", None), getattr(proto, "identifier", None) or "@elem")

    def _delete_memory_cell(self, operand, variables, stmt) -> bool:
        """`delete a[i]`·`delete o.items`(memory 객체의 복합 칸) = 그 칸이 새 0 객체를 가리킨다(원래 객체·다른 별칭은 그대로, forge 실측)."""
        if not self.an.storage.is_memory_ref(variables.get(root_name(operand))):
            return False
        path, alts = self._memory_paths(operand, variables)
        proto = self._memory_cell(alts[0] if alts else path, variables)[1] if path is not None else None
        if proto is None:
            return False
        obj = VariableEnv.top_from_soltype(proto.typeInfo, "@del")
        self._delete_composite(obj)
        return self._store_memory_pointer(operand, self.an.storage.alloc(variables, stmt, obj, proto.typeInfo, "@elem"), variables, stmt)

    def _store_memory_pointer(self, lexp, rexpr, variables, stmt) -> bool:
        """(M3b) memory 객체 안의 복합 멤버·원소에 memory 값 대입 = 포인터 저장(복사 아님). 해당 없으면 False."""
        st = self.an.storage
        path, alts = self._memory_paths(lexp, variables)
        if path is None:
            return False
        container, proto = self._memory_cell(alts[0] if alts else path, variables)
        if proto is None:
            return False                        # 값 타입 칸 — 일반 대입
        if alts:
            # (2026-12-17, KNOWN_ISSUES I59) 후보가 여럿인 참조를 지나는 칸 — 일반 쓰기와 같은 정의: ⊔_후보 (그 후보에 저장한 환경). 예전엔 이
            #   꼴이 일반 쓰기로 넘어갔는데, 그 칸은 참조라 객체를 값으로 덮어쓸 수 없다.
            ptr = self._memory_value(rexpr, proto, variables)
            acc = None
            for alt in alts:
                env = VariableEnv.copy_variables(variables)
                if not self._store_memory_pointer(alt, ptr, env, stmt):
                    raise ValueError(f"memory `{lexp}`: 후보 `{alt}` 에 참조를 저장할 수 없다")
                acc = VariableEnv._merge_by_mode(acc, env, "join")
            variables.clear()
            variables.update(acc)
            return True
        # (2026-12-03 사용자 승인) memory 객체 안의 복합 칸 = 항상 포인터 — 오른쪽이 이미 있는 객체면 그 객체(별칭), 새 값(생성자·new·
        #   storage/calldata 복사)이면 이 지점의 새 객체(Storage.to_memory). 예전엔 새 값을 칸에 인라인으로 덮어써 그 칸을 먼저 가리키던
        #   별칭까지 바뀌었다(`e = arr[1]; arr[1] = S(..)` 뒤 e.v — c23). 칸이 다중 객체 안이면 "옛 객체 또는 새 객체"(weak).
        ptr = VariableEnv.copy_single_variable(self._memory_value(rexpr, proto, variables))
        if VariableEnv.is_bottom_var(container) or (path.context == "IndexAccessContext"
                                                    and st.out_of_bounds(container, st.resolve(container, path.index, variables))):
            self._set_bottom_env(variables)     # 길이 밖에 쓰기 = revert (Update._update_indexed 와 같은 규칙)
            return True
        root = path.base
        while getattr(root, "context", None) in ("MemberAccessContext", "IndexAccessContext"):
            root = root.base
        multi = st.is_multi(variables, getattr(root, "identifier", "") or "")
        if self._write_log is not None:                     # (C-42) memory 객체의 칸을 바꾼다 — update_left_var 를 지나지 않는 쓰기
            self._write_log.add(getattr(root, "identifier", "") or "*")
        if path.context == "MemberAccessContext":
            ptr.identifier = path.member
            old = container.members.get(path.member)
            container.members[path.member] = st.join_refs(old, ptr) if multi and st.is_memory_ref(old) else ptr
            return True
        res = st.resolve(container, path.index, variables)
        if res.kind == "bottom":
            return True
        if res.kind == "concrete":
            key = int(res.key)
            if hasattr(container, "in_static_range") and not container.in_static_range(key):
                raise ValueError(f"memory 배열 `{lexp}`: index {key} 는 길이 밖이다")
            ptr.identifier = f"{container.identifier}[{key}]"
            old = container.elements.get(key)
            container.elements[key] = st.join_refs(old, ptr) if multi and st.is_memory_ref(old) else ptr
            return True
        # 확정되지 않은 index — 고를 수 있는 칸마다 "옛 객체 또는 새 객체"(후보 모음, storage 참조의 합류와 같은 규칙). 구체화되지 않은
        #   칸이 있으면 요약 원소도.
        from Interpreter.Semantics.Storage import _may_equal
        for kind, k, obj, vals in st.cells(container):
            if kind == "con" and _may_equal(res.vals, vals):
                if not st.is_memory_ref(obj):
                    raise ValueError(f"memory 배열 `{lexp}`: 원소 {k} 가 포인터가 아니다(표현 불변식 위반)")
                container.elements[int(k)] = st.join_refs(obj, ptr)
        if st._has_unmaterialized(container, res):
            s0 = container.summary
            if s0 is not None and not st.is_memory_ref(s0):
                raise ValueError(f"memory 배열 `{lexp}`: 요약 원소가 포인터가 아니다(표현 불변식 위반)")
            container.summary = st.join_refs(s0, ptr) if s0 is not None else ptr
        return True

    def _interpret_assignment(self, stmt, variables, node=None):
        lexp, rexpr, op = stmt.left, stmt.right, stmt.operator
        if (op == "=" and getattr(lexp, "context", None) == "IdentifierExpContext"
                and self.an.storage.is_memory_ref(variables.get(lexp.identifier))):
            # (2026-11-27, 4단계) `b = a` / `b = new T[](n)` — 참조를 다시 묶는다(다른 별칭은 그대로)
            cur = variables[lexp.identifier]
            self._bind_memory(variables, lexp.identifier, cur.typeInfo, rexpr, stmt)
            return variables
        if op == "=" and getattr(lexp, "context", None) in ("MemberAccessContext", "IndexAccessContext") \
                and self._store_memory_pointer(lexp, rexpr, variables, stmt):
            return variables
        if (op == "=" and getattr(lexp, "context", None) == "IdentifierExpContext"
                and isinstance(variables.get(lexp.identifier), StorageRef)):
            self.an.storage.bind_ref(variables, lexp.identifier, rexpr)     # (2026-11-26) `d = s[y]` = 다시 묶기
            return variables
        r_val = (self.eval.evaluate_expression(rexpr, variables, None, None)
                 if isinstance(rexpr, Expression) else rexpr)
        if self._is_bottom_env(variables):
            # (2026-12-01) 오른쪽의 호출이 정상 출구 없이 끝났다(callee 가 늘 revert) — 이 경로는 도달 불가라 쓸 것이 없다.
            #   예전엔 ⊥ env 에 왼쪽을 써 memory 변수 `vars` 를 "묶기 전에 쓴 storage 참조" 로 보고 죽었다(Pool.unlockAsset).
            return variables

        if r_val is None:
            # (2026-12-17, I69) 값이 없는 오른쪽 — 예전엔 None 이 "객체 찾기" 로 읽혀 대입이 조용히 사라졌다
            raise ValueError(f"right-hand side of `{lexp} {op} {rexpr}` has no value")
        should_record = self._record_enabled and not self._suppress_stmt_records
        line_num = getattr(stmt, 'src_line', None)

        # ★ before_envs: 대입 직전 스냅샷 (동적 재해석 시 During beforeAfter용)
        if should_record and line_num is not None and node is not None:
            node.before_envs[line_num] = VariableEnv.copy_variables(variables)

        targets = None
        if getattr(lexp, "context", None) == "TupleExpressionContext" and len(lexp.elements or []) > 1 and isinstance(r_val, (list, tuple)):
            parts = list(getattr(rexpr, "elements", None) or []) if getattr(rexpr, "context", None) == "TupleExpressionContext" else []
            parts = parts if len(parts) == len(r_val) else [None] * len(r_val)
            targets = [(x, self._tuple_value(x, v, e, variables, stmt, k)) for k, (x, v, e) in enumerate(zip(lexp.elements, r_val, parts)) if x is not None]
        if targets:
            # (2026-12-17 사용자 승인, C-43, KNOWN_ISSUES I56) 자리는 쓰기 전에 앞에서부터 모두 정해지고, 쓰기는 뒤에서부터다(forge 실측:
            #   `(m[1], m[1]) = (3, 4)` 뒤 3, `(t, m[t]) = (1, 7)` 은 옛 t 의 칸). 예전엔 앞에서부터 쓰면서 자리를 찾았다.
            with self.eval.call_scope(line_num):
                for x, _v in targets:
                    self.eval._hold(x, variables, "place")
                for x, v in reversed(targets):
                    if self._is_bottom_env(variables):
                        break
                    if v is None:
                        raise ValueError(f"value for `{x}` in `{lexp} {op} {rexpr}` is missing")
                    if not self._store_returned_ref(x, v, variables, stmt):
                        self.up.update_left_var(x, v, op, variables, None, None, should_record, line_num, lexp)
                    root = root_name(x)
                    self.eval.wrote({"*"} if root is None or isinstance(variables.get(root), StorageRef) else {root})
            return variables
        # stmt.src_line을 line_no로 전달
        self.up.update_left_var(lexp, r_val, op, variables, None, None, should_record, line_num)
        return variables

    def _interpret_unary(self, stmt, variables):
        op = stmt.operator
        operand = stmt.operand

        if op == '++':
            self.up.update_left_var(operand, 1, '+=', variables, None, None, False)
            return variables
        if op == '--':
            self.up.update_left_var(operand, 1, '-=', variables, None, None, False)
            return variables
        if op == 'delete':
            if self._is_bottom_env(variables):
                return variables
            if getattr(operand, "context", None) == "IdentifierExpContext" and \
                    self.an.storage.is_memory_ref(variables.get(operand.identifier)):
                # (2026-11-27, 4단계) memory 변수 delete = 새 0 객체를 가리킨다(원래 객체·다른 별칭은 그대로)
                cur = variables[operand.identifier]
                self._bind_memory(variables, operand.identifier, cur.typeInfo, None, stmt)
                return variables
            if getattr(operand, "context", None) in ("MemberAccessContext", "IndexAccessContext") and self._delete_memory_cell(operand, variables, stmt):
                return variables
            target = self.up.resolve_lhs_expr(operand, variables)
            # (2026-12-13 사용자 승인, LOG_impl I-102) 위치를 푸는 중에 환경이 ⊥ 가 될 수 있다(배열 밖 index = Panic revert) — 그 뒤 쓰기는
            #   하지 않는다(입구의 ⊥ 규칙과 같다). 예전엔 이어진 update_left_var 의 expand_refs 가 ⊥ storage 참조(`self`)를
            #   "묶기 전에 썼다" 로 읽어 예외를 냈다(sweep_v1 Controller.removeStableCoin).
            if self._is_bottom_env(variables):
                return variables
            if isinstance(target, (ArrayVariable, StructVariable, MappingVariable)):
                # ★ (Phase 3a) 예전엔 구성 시점(`ContractAnalyzer.handle_delete._wipe`)에만 타입별 0 초기화가 있었고,
                #   해석기는 피연산자에 정수 0 을 대입했다(복합 타입이면 틀린 결과). 의미를 해석기로 옮긴다.
                wipe = None
                if self.up._heap_rooted(self.up._resolved[2]):
                    self._delete_composite(target)
                    self.an.storage.refill(variables, target)
                else:                               # (2026-12-19, I90) 배열의 칸은 길이 밖에 남는다
                    place = self.up._resolved[2]

                    def wipe(v):
                        Removed.clear(v)
                        self.an.storage.loosen(v, place)
                    wipe(target)
                self.up.flush_resolved_write(wipe)  # (2026-10-23) `delete m[a]` 도 쓰기 — alias 전파
            else:
                self.up.update_left_var(operand, self._zero_of(target), '=', variables, None, None,
                                        (self._record_enabled and not self._suppress_stmt_records))
            return variables
        if op in ('unary_prefix', 'unary_suffix'):
            # Phase 2 이전에 빌드된 pkl 의 IR — ++/-- 구분이 없어 의미를 복원할 수 없다.
            raise ValueError(f"stale IR: unary operator token '{op}' (pkl built before 2026-10-21 Phase 2) "
                             f"— rebuild the dependency pkl")
        # ★ (Phase 2) 모르는 단항 연산자를 조용히 무시하지 않는다(D4).
        raise ValueError(f"unary statement operator '{op}' is not supported")

    @staticmethod
    def zero_init(var) -> None:
        """var 를 Solidity 의 기본값으로(제자리) — 초기화식 없는 지역변수와 이름 있는 반환이 함께 쓴다.
        (2026-12-19 사용자 승인, KNOWN_ISSUES I86) 예전엔 반환 변수가 타입마다 따로 0 을 만들어 memory struct·동적 배열의 길이·주소 등을 담은
        고정 배열·interface 타입이 모름에서 시작했다. mapping 과 함수 포인터는 모름 그대로다."""
        if isinstance(var, (ArrayVariable, StructVariable)):
            Engine._delete_composite(var)
        elif isinstance(var, EnumVariable):
            var.set_zero()                  # (2026-11-27) 첫 멤버 [0,0]
        # (2026-12-04 사용자 승인) 값이 심볼 문자열인 선언(bytesN·string·bytes)도 0 값으로 — 예전엔 문자열이면 건너뛰어
        #   `bytes32 node;` 가 0 이 아니라 `symbol_node` 로 남았다(deposit_contract `get_deposit_root`).
        elif not isinstance(var, MappingVariable):
            zero = Engine._zero_of(var)
            if isinstance(zero, AddressSet) and isinstance(getattr(var, "value", None), AddressSet):
                zero._cast_interface = getattr(var.value, "_cast_interface", None)
            var.value = zero

    @staticmethod
    def _zero_of(var):
        """`delete x` 의 결과 = 타입의 0 값 (uint/int/bool/address/enum/bytesN)."""
        from Domain.BytesSet import BytesSet
        if isinstance(var, EnumVariable):
            return UnsignedIntegerInterval(0, 0, EnumVariable.BITS)     # (2026-11-27) 첫 멤버
        val = getattr(var, "value", None)
        if isinstance(val, FunctionRef):
            return val                      # 함수 포인터의 값은 모름 하나만 표현한다(Domain/FunctionRef.py)
        ti = getattr(var, "typeInfo", None)
        et = getattr(ti, "elementaryTypeName", "") or ""
        bits = getattr(ti, "intTypeLength", None) or 256
        if isinstance(val, UnsignedIntegerInterval) or et.startswith("uint"):
            return UnsignedIntegerInterval(0, 0, bits)
        if isinstance(val, IntegerInterval) or et.startswith("int"):
            return IntegerInterval(0, 0, bits)
        if isinstance(val, BoolInterval) or et == "bool":
            return BoolInterval(0, 0)
        if isinstance(val, AddressSet) or et == "address":
            return AddressSet(ids={0})
        if et in ("string", "bytes"):
            return ""                       # (2026-11-27) 빈 문자열·빈 bytes — 문자열 리터럴과 같은 표현(Evaluation 의 리터럴 평가)
        if isinstance(val, BytesSet):
            return BytesSet(values={0}, byte_size=val.byte_size)
        if et.startswith("bytes") and et[5:].isdigit():
            # (2026-11-30) 값이 아직 BytesSet 이 아닌 bytesN(새로 만든 객체의 심볼 값) — 빈 virtual 함수의 bytes32 반환 등
            return BytesSet(values={0}, byte_size=int(et[5:]))
        raise ValueError(f"delete: zero value of type '{et or type(val).__name__}' is not modeled")

    @staticmethod
    def _delete_composite(obj):
        """동적 배열 → 길이 0, 정적 배열·struct → 원소/멤버 재귀 0, mapping 은 영향 없음. storage 의 `delete` 는 Removed.clear(빠진 칸이 남는다)."""
        if isinstance(obj, MappingVariable):
            return
        if isinstance(obj, ArrayVariable):
            # (2026-10-23) 선택자 셀은 바인딩만 버린다(원소가 다시 정해졌으므로 원소들에서 다시 만들어진다)
            obj.sym_cells.clear()
            obj.sym.clear()
            if obj.typeInfo.isDynamicArray:
                obj.elements.clear()
                obj.length = UnsignedIntegerInterval(0, 0, 256)
                obj.summary = None
            else:
                # (2026-10-23, 희소 배열) 모든 원소 = 0 → 구체 셀을 버리고 D(summary) = 0 셀. 초기화식 없는 지역 정적 배열도
                #   이 경로로 0 이 된다(예전엔 원소 list 가 비어 있어 아무것도 안 했고, 이후 접근이 범위 오류였다).
                z = obj.fresh_default()
                Engine._delete_composite(z) if isinstance(z, (ArrayVariable, StructVariable, MappingVariable)) \
                    else setattr(z, "value", Engine._zero_of(z))
                obj.elements = {}
                obj.summary = z
            return
        if isinstance(obj, StructVariable):
            for m in obj.members.values():
                if isinstance(m, (ArrayVariable, StructVariable, MappingVariable)):
                    Engine._delete_composite(m)
                elif isinstance(m, EnumVariable):
                    m.set_zero()
                else:
                    m.value = Engine._zero_of(m)

    def _interpret_func_call(self, stmt, variables, node=None):
        # ★ infeasible branch(BOTTOM env)에서는 함수 호출 스킵
        #   → caller_env 반영이 BOTTOM 값을 TOP으로 오염시키는 것을 방지
        if self._is_bottom_env(variables):
            return variables
        fe = stmt.function_expr
        if str(getattr(fe, "context", "")).startswith("Yul"):   # (2026-10-23) Yul 문장(builtin 호출·미지원 구문)
            self._snapshot_before(stmt, variables, node)
            self.eval.evaluate_expression(fe, variables, None, None)
            return variables
        self.eval.evaluate_function_call_context(fe, variables, None, None)
        return variables

    def _end_execution(self, variables) -> None:
        """selfdestruct 는 메시지 호출 전체를 끝낸다 — 안쪽 함수에서 끝나면 부른 쪽의 나머지도 실행되지 않는다. 그 종료는 표현하지 못하므로 거부한다."""
        if len(self._call_stack()) > 1:
            raise ValueError("selfdestruct inside a called function is not supported (it ends the whole execution, not only that function)")

    def _interpret_return(self, stmt, variables, ret_acc=None):
        rexpr = stmt.return_expr
        if rexpr is None:
            # bare return; (값 없는 리턴)
            r_val = None
        else:
            rt = self._storage_return_type()
            if rt is not None:
                # (2026-11-26) storage 반환 = 위치 — 호출자가 그 위치에 묶는다
                saved, self.eval._keep_ref = getattr(self.eval, "_keep_ref", False), False
                try:
                    r_val = self.an.storage.returned_ref(rexpr, rt, variables)
                finally:
                    self.eval._keep_ref = saved
            else:
                r_val = self._memory_return(rexpr, variables)
                if r_val is None:
                    r_val = self.eval.evaluate_expression(rexpr, variables, None, None)
                    r_val = self._coerce_return(r_val)
        if self._record_enabled and not self._suppress_stmt_records:
            self.rec.record_return(
                line_no=stmt.src_line,
                return_expr=rexpr,
                return_val=r_val,
                fn_cfg=self.an.current_target_function_cfg
            )
        self._used(r_val, variables)
        exit_node = self.an.current_target_function_cfg.get_exit_node()
        exit_node.return_vals[stmt.src_line] = r_val
        if ret_acc is not None:
            ret_acc.append(r_val); ret_acc.append("__STOP__")
        elif self._loop_ret_sinks:
            # (2026-12-14, D2-46) 루프 fixpoint 안의 return — 같은 문장의 뒤 평가가 앞 평가를 덮는다(입력 환경이 넓어지기만 하거나
            #   narrowing 으로 좁아진 수렴값). 호출된 callee 는 자기 _run_worklist 가 새 칸을 쓴다.
            self._loop_ret_sinks[-1][id(stmt)] = r_val
        return variables

    @staticmethod
    def _is_memory_composite_type(t) -> bool:
        return getattr(t, "typeCategory", None) in ("struct", "array") and getattr(t, "dataLocation", None) == "memory"

    def _memoryize_frame(self, env, fcfg, tag=""):
        """(2026-11-27, 4단계) 함수 진입 — 아직 값으로 든 memory struct·배열 파라미터와 named return 을 heap 객체로 옮기고 참조로.
        타깃의 memory 파라미터는 서로 다른 객체(ROADMAP 결정 7 의 가정). 지점 = 함수·이름·호출 지점."""
        names = list(getattr(fcfg, "parameters", []) or []) + \
            [getattr(rv, "identifier", None) for rv in (getattr(fcfg, "return_vars", None) or [])]
        for n in names:
            v = env.get(n)
            if v is None or self.an.storage.is_memory_ref(v) or isinstance(v, StorageRef):
                continue
            if isinstance(v, (StructVariable, ArrayVariable)) and self._is_memory_composite_type(getattr(v, "typeInfo", None)):
                env[n] = self.an.storage.alloc(env, f"frame:{fcfg.function_name}:{n}{tag}", v, v.typeInfo, n)

    def _memory_return(self, rexpr, variables):
        """(2026-11-27, 4단계) memory struct·배열 반환 = 참조(호출자가 같은 객체를 본다). 해당 없으면 None."""
        fc = self.an.current_target_function_cfg
        rts = list(self.eval.declared_return_types(fc))
        if not any(self._is_memory_composite_type(t) for t in rts):
            return None

        def one(e, t):
            if not self._is_memory_composite_type(t):
                v = self.eval.evaluate_expression(e, variables, None, None)
                if isinstance(v, Variables) and not isinstance(v, (ArrayVariable, StructVariable, MappingVariable)):
                    v = v.value
                return coerce_to_declared(v, t, f"return value of '{fc.function_name}'")
            return self.an.storage.to_memory(e, variables, e, t, "@ret")

        if len(rts) == 1:
            return one(rexpr, rts[0])
        elems = list(getattr(rexpr, "elements", None) or [])
        if getattr(rexpr, "context", None) == "TupleExpressionContext" and len(elems) == len(rts):
            return [one(e, t) for e, t in zip(elems, rts)]
        return None                             # 다중 반환을 호출로 넘기는 형태 — 값 경로 그대로

    def _storage_return_type(self):
        """반환값 하나가 storage 위치인 함수면 그 타입(아니면 None). 여러 값 반환의 storage 원소는 아직 값으로 다룬다."""
        fc = self.an.current_target_function_cfg
        types = list(getattr(fc, "return_types", None) or []) or [getattr(v, "typeInfo", None) for v in (fc.return_vars or [])]
        if len(types) == 1 and getattr(types[0], "dataLocation", None) == "storage" \
                and getattr(types[0], "typeCategory", None) in ("struct", "array", "mapping"):
            return types[0]
        return None

    def _coerce_return(self, r_val):
        """(Phase 4b) 반환값 → 선언 반환 타입 암묵 변환. 다중 반환은 리스트(슬롯 위치 보존)."""
        fc = self.an.current_target_function_cfg
        # (2026-11-27) 이름 있는 반환(`returns (uint[] memory a, ...)`)의 타입은 return_vars 에 있다 — 예전엔 return_types 만 봐
        #   `return (a, b, c, d)` 가 "4 values for 0 return types" 로 실패했다(BSB getStakersList)
        rtypes = list(self.eval.declared_return_types(fc))
        fname = getattr(fc, "function_name", "?")
        if isinstance(r_val, list):
            if len(r_val) != len(rtypes):
                raise ValueError(f"return: {len(r_val)} values for {len(rtypes)} return types")
            return [coerce_to_declared(v, t, f"return value #{i} of '{fname}'") for i, (v, t) in enumerate(zip(r_val, rtypes))]
        if isinstance(r_val, Variables) and not isinstance(r_val, (ArrayVariable, StructVariable, MappingVariable)):
            r_val = r_val.value
        return coerce_to_declared(r_val, rtypes[0], f"return value of '{fname}'") if len(rtypes) == 1 else r_val

    def _interpret_revert(self, stmt, variables):
        return variables
    def _interpret_break(self, stmt, variables):
        return variables
    def _interpret_continue(self, stmt, variables):
        return variables

    def _interpret_assembly(self, stmt, variables):
        """
        Assembly 블록 내 변수 할당 처리:
        - 해당 변수를 Top으로 설정 (assembly에서 정확한 값 추적 불가)
        """
        var_name = getattr(stmt, 'variable_name', None)
        if var_name and var_name in variables:
            var_obj = variables[var_name]
            # 변수 타입에 따라 적절한 Top 값 설정
            if hasattr(var_obj, 'typeInfo') and var_obj.typeInfo:
                et = getattr(var_obj.typeInfo, 'elementaryTypeName', None)
                if et:
                    if et.startswith("uint"):
                        bits = var_obj.typeInfo.intTypeLength or 256
                        var_obj.value = UnsignedIntegerInterval.top(bits)
                    elif et.startswith("int"):
                        bits = var_obj.typeInfo.intTypeLength or 256
                        var_obj.value = IntegerInterval.top(bits)
                    elif et == "bool":
                        var_obj.value = BoolInterval.top()
                    elif et == "address":
                        var_obj.value = AddressSet.top()
                    elif et.startswith("bytes") and len(et) > 5:
                        byte_size = int(et[5:])
                        var_obj.value = BytesSet.top(byte_size)
                    else:
                        var_obj.value = f"assembly_top_{var_name}"
                else:
                    var_obj.value = f"assembly_top_{var_name}"
            else:
                # 타입 정보 없으면 기본적으로 uint256 Top
                var_obj.value = UnsignedIntegerInterval.top()
        return variables

    # =================================================================
    #  Transfer (엔진 내부에서 바로 호출하도록 수정)
    # =================================================================
    def transfer_function(self, node: CFGNode, in_vars: Optional[dict[str, Variables]]) -> dict[str, Variables]:
        env_in = in_vars or {}
        if getattr(node, "fixpoint_evaluation_node", False):
            node.variables = VariableEnv.copy_variables(env_in)
            return env_in
        env_out = VariableEnv.copy_variables(env_in)
        if getattr(node, "condition_node_type", None) == "try":
            env_out = self._run_try(node, env_out)
        elif getattr(node, "statements", None):
            for st in node.statements:
                env_out = self.update_statement_with_variables(st, env_out, node=node)
        if getattr(node, "condition_node", False):
            env_out = self._apply_cond_effects(node, env_out)     # (2026-11-30) 조건식 안의 부수효과
            env_out = self._execute_cond(node, env_out)           # (2026-12-17, C-42) 조건식 안의 호출 — 방문마다 한 번
        node.variables = VariableEnv.copy_variables(env_out)
        return env_out

    # =================================================================
    #  Loop Condition Convergence Check & Iteration Estimation
    # =================================================================
    # ── (2026-12-18 사용자 승인, KNOWN_ISSUES I76) try 의 두 길 ─────────────────
    #   성공 쪽 = 호출한 뒤의 상태. 실패 쪽 = 인자까지 계산하고 **부르기 직전**의 상태 — 불린 함수가 쓴 것은 되돌려지고 인자 계산이 쓴 것은 남는다.
    #   예전엔 호출한 뒤의 상태 하나를 두 쪽에 넘겨, 본문을 실행하는 호출(this.f(), 자기 캐스트, 라이브러리 public 함수)에서 늘 되돌리면 catch 도 ⊥,
    #   되돌릴 수도 있으면 catch 가 성공한 실행의 상태를 봤다. 실패 쪽은 호출에 이르면 늘 갈 수 있다(gas 부족은 세지 않으므로 좁힐 근거가 없다).
    def _run_try(self, node, env, return_values=None) -> dict:
        """try 노드를 실행한다. 두 길은 node._try_out = (성공 쪽, 실패 쪽), 돌려주는 값 = 노드의 OUT = 둘을 합친 것."""
        from Interpreter.Semantics.CallOnce import number, pid
        node._try_keys, node._try_out = set(env), None      # 블록을 닫을 때 남길 이름 = 실행하기 전의 이름(returns 로 선언한 이름은 성공 쪽 것)
        if self._is_bottom_env(env):
            return env
        last = node.statements[-1]
        number(last)
        call = {"variableDeclaration": "init_expr", "assignment": "right", "functionCall": "function_expr"}[last.statement_type]
        run = {"pid": pid(getattr(last, call)), "pre": None, "entered": False, "node": node}
        saved, self._try_run = self._try_run, run
        try:
            for st in node.statements:
                env = self.update_statement_with_variables(st, env, return_values, node=node)
        finally:
            self._try_run = saved
        dead = self._is_bottom_env(env)
        if dead:                                            # 한 이름만 ⊥ 이면(`returns (uint256 r)` 의 r) 블록이 닫히며 지워져 되살아난다
            self._set_bottom_env(env)
        if dead and not run["entered"]:                     # 인자를 계산하다 되돌렸다 — 호출에 이르지 않아 catch 가 잡지 않는다
            return env
        if run["pre"] is None:
            raise ValueError(f"interpreter invariant: the call of try node '{node.name}' was not executed")
        fail = self._restrict_scope(run["pre"], node._try_keys)
        node._try_out = (env, fail)
        if dead:
            return VariableEnv.copy_variables(fail)
        seen = VariableEnv.copy_variables(fail)             # 합칠 때 returns 의 이름은 성공 쪽 것 — 가려진 바깥 이름은 보관 키로 옮겨 견준다
        for k in [k for k in env if self.SHADOW_SEP in k and k not in seen]:
            name = k.split(self.SHADOW_SEP, 1)[0]
            if name in seen:
                seen[k] = seen.pop(name)
        return VariableEnv.join_variables_simple(VariableEnv.copy_variables(env), seen)

    def _note_try_call(self, e, env, entered=False, args=()) -> None:
        """실행 중인 try 의 바깥 호출을 지금 부른다 — 부르기 직전의 상태를 떠 둔다."""
        run = self._try_run
        if run is None or env is None or getattr(e, "_pid", None) != run["pid"]:
            return
        # 인자가 ⊥ (`100 / a` 에서 a = 0)면 인자를 계산하다 되돌린 것이다
        entered = entered and not any(callable(getattr(v, "is_bottom", None)) and v.is_bottom() for v in args)
        run["pre"], run["entered"] = VariableEnv.copy_variables(env), entered

    @staticmethod
    def _try_side(node, edge, pair=None):
        """try 노드에서 나가는 간선의 상태. 두 길로 나뉘지 않으면(도달 불가, 인자에서 되돌림) None."""
        pair = pair if pair is not None else getattr(node, "_try_out", None)
        if getattr(node, "condition_node_type", None) != "try" or pair is None:
            return None
        return pair[0] if (edge or {}).get("condition") is True else pair[1]

    def _check_loop_condition_converged(self, cond_expr: Expression,
                                       prev_env: dict[str, Variables],
                                       curr_env: dict[str, Variables]) -> bool:
        """
        루프 조건식을 평가하여 조건이 수렴했는지 체크

        조건식의 좌변과 우변을 각각 평가하여 둘 다 singleton으로 수렴했는지 확인

        Args:
            cond_expr: 루프 조건식
            prev_env: 이전 iteration의 변수 환경
            curr_env: 현재 iteration의 변수 환경

        Returns:
            True if 조건식의 좌변/우변이 모두 singleton으로 수렴
        """
        if cond_expr is None or not prev_env or not curr_env:
            return False

        # Binary expression이 아니면 판단 불가
        if not (hasattr(cond_expr, 'left') and hasattr(cond_expr, 'right')):
            return False

        try:
            # 좌변 평가
            prev_left = self.eval.evaluate_expression(cond_expr.left, prev_env, None, None)
            curr_left = self.eval.evaluate_expression(cond_expr.left, curr_env, None, None)

            # 우변 평가
            prev_right = self.eval.evaluate_expression(cond_expr.right, prev_env, None, None)
            curr_right = self.eval.evaluate_expression(cond_expr.right, curr_env, None, None)

            # 좌변 수렴 체크
            left_converged = False
            if VariableEnv.is_interval(prev_left) and VariableEnv.is_interval(curr_left):
                prev_left_singleton = (not prev_left.is_bottom() and
                                      prev_left.min_value == prev_left.max_value)
                curr_left_singleton = (not curr_left.is_bottom() and
                                      curr_left.min_value == curr_left.max_value)
                if prev_left_singleton and curr_left_singleton:
                    left_converged = (prev_left.min_value == curr_left.min_value)

            # 우변 수렴 체크
            right_converged = False
            if VariableEnv.is_interval(prev_right) and VariableEnv.is_interval(curr_right):
                prev_right_singleton = (not prev_right.is_bottom() and
                                       prev_right.min_value == prev_right.max_value)
                curr_right_singleton = (not curr_right.is_bottom() and
                                       curr_right.min_value == curr_right.max_value)
                if prev_right_singleton and curr_right_singleton:
                    right_converged = (prev_right.min_value == curr_right.min_value)

            # 좌변과 우변이 모두 수렴하면 true
            return left_converged and right_converged

        except Exception:
            return False

    # (2026-10-23, 사용자 결정) widening 지연(delayed widening):
    #   d(L) = 조건에서 반복 규모 N̂ 를 얻으면 min(N̂, LOOP_DELAY_MAX), 얻지 못하면 LOOP_DELAY_UNKNOWN.
    #   N̂ 는 최소 실행 횟수가 아니라 "widening 을 허용하기 전 최대 지연" 이다 — 그 전에 수렴하면 바로 끝난다.
    #   예전엔 [1,20] 으로 잘라, 길이가 ⊤ 인 `i < tokens.length - 1` 이 20(지연 최대)이 되고 `i < 1000` 은 20 으로 줄었다.
    LOOP_DELAY_MAX = 300
    LOOP_DELAY_UNKNOWN = 2

    def _estimate_loop_iterations(self, head: CFGNode, start_env: dict) -> int:
        """루프 widening 지연 d(L). 조건 `a < b`(<=, >, >=) 를 진입 환경에서 평가해 N̂ = 상한 − 하한 (+1).
        평가할 수 없거나(이항 비교 아님·구간 아님·⊥·예외), 경계가 정보가 없는 구간(폭이 타입 범위의 절반 이상 — ⊤ 에서
        유도된 `tokens.length - 1` 등)이거나 `!=` 이면 "모름" → LOOP_DELAY_UNKNOWN."""
        unknown = self.LOOP_DELAY_UNKNOWN
        if not getattr(head, 'condition_node', False):
            return unknown
        cond_expr = self._cond_expr(head)       # (2026-11-30) 부수효과 없는 식
        if cond_expr is None or getattr(cond_expr, 'operator', None) not in ('<', '<=', '>', '>='):
            return unknown
        try:
            left_val = self.eval.evaluate_expression(cond_expr.left, start_env, None, None)
            right_val = self.eval.evaluate_expression(cond_expr.right, start_env, None, None)
        except Exception:
            return unknown
        if not (VariableEnv.is_interval(left_val) and VariableEnv.is_interval(right_val)):
            return unknown
        if left_val.is_bottom() or right_val.is_bottom():
            return unknown

        def uninformative(iv):
            bits = getattr(iv, "type_length", 256) or 256
            return iv.max_value - iv.min_value >= (1 << (bits - 1))

        if uninformative(left_val) or uninformative(right_val):
            return unknown
        if cond_expr.operator in ('<', '<='):
            n = right_val.max_value - left_val.min_value + (1 if cond_expr.operator == '<=' else 0)
        else:
            n = left_val.max_value - right_val.min_value + (1 if cond_expr.operator == '>=' else 0)
        return max(1, min(int(n), self.LOOP_DELAY_MAX))

    # =================================================================
    #  Fixpoint (루프 중 문장기록 억제)
    # =================================================================
    def fixpoint(self, head: CFGNode) -> CFGNode:
        # ★ (Phase 1a) 루프 해석 중 예외가 나도 기록 억제·widening 플래그를 복원한다.
        # (2026-12-17, C-42) 반복하는 동안은 callee 를 기록하지 않는다 — 수렴한 뒤 루프 노드를 한 번 돌며 기록한다(_record_loop).
        old_sup, old_widening = self._suppress_stmt_records, self._in_widening_mode
        try:
            with self._no_callee_capture():
                out, visits = self._fixpoint_impl(head)
            self._record_loop(visits)
            return out
        finally:
            self._suppress_stmt_records = old_sup
            self._in_widening_mode = old_widening

    def _record_loop(self, visits) -> None:
        """(2026-12-17, C-42) 수렴한 루프의 노드를 마지막 계산과 같은 입력·같은 방식으로 한 번씩 실행해 그 안의 호출을 기록한다.
        계산한 값은 버린다(노드 상태는 고정점의 것). visits = [(노드, 마지막 입력, widening 방식이었나)]."""
        if not getattr(self.an, "_capture_debug_fcfg", False):
            return
        self._suppress_stmt_records = True
        for node, env_in, widening in visits:
            c = self._cond_of(node)
            if not (any(self._stmt_has_call(st) for st in getattr(node, "statements", None) or [])
                    or (c is not None and (has_call(node.condition_expr) or active(getattr(node, "message_expr", None))))):
                continue
            kept = node.variables, node.__dict__.get("_cond_run"), node.__dict__.get("_try_out")
            self._in_widening_mode = widening
            try:
                self.transfer_function(node, env_in)
            finally:
                node.variables = kept[0]
                if kept[2] is not None:
                    node._try_out = kept[2]
                if kept[1] is not None:
                    node._cond_run = kept[1]
                else:
                    node.__dict__.pop("_cond_run", None)
        self._in_widening_mode = False

    @staticmethod
    def _stmt_has_call(st) -> bool:
        def walk(v):
            if isinstance(v, Expression):
                return has_call(v) or any(walk(x) for k, x in vars(v).items()
                                          if k != "_se_orig" and isinstance(x, (Expression, list, tuple, dict)))
            if isinstance(v, dict):
                return any(walk(x) for x in v.values())
            return isinstance(v, (list, tuple)) and any(walk(x) for x in v)
        r = st.__dict__.get("_has_call")
        if r is None:
            r = st.__dict__["_has_call"] = any(walk(v) for v in list(vars(st).values()) if isinstance(v, (Expression, list, tuple, dict)))
        return r

    def _fixpoint_impl(self, head: CFGNode):
        G = self.an.current_target_function_cfg.graph
        last_mode: dict = {}                 # (C-42) 노드 → 마지막 계산이 widening 방식이었나
        ref = self.ref; rec = self.rec

        inner_loop_nodes = {}       # 루프 join → 그 루프의 노드 집합 (이 루프 안의 중첩 루프 포함)

        def _loop_nodes_of(j):
            if j is join_node_ref:
                return loop_nodes
            if j not in inner_loop_nodes:
                ih = next((s for s in G.successors(j) if getattr(s, "condition_node", False)), None)
                if ih is None:
                    raise ValueError(f"loop join '{j.name}' has no loop condition successor")
                inner_loop_nodes[j] = self.traverse_loop_nodes(ih)
            return inner_loop_nodes[j]

        def _nested_entry_join(j) -> bool:
            """j 가 이 루프 안의 **중첩 루프 진입 join**(while/for — 루프 밖에서 들어오는 간선이 있다)인가.
            do-while 의 φ 는 진입 간선이 본문으로 가서 해당하지 않는다."""
            return (getattr(j, "fixpoint_evaluation_node", False) and j is not join_node_ref and j in loop_nodes
                    and any(p not in _loop_nodes_of(j) for p in G.predecessors(j)))

        def _entry_keys(j):
            """루프 join j 의 진입 시점 이름(for-init 변수 포함 — 반복 사이에 살아 있다). 이 루프 = baseline.
            (2026-12-04) 중첩 루프는 fixpoint 가 따로 돌지 않아 baseline 이 없다 — 그 루프 밖에서 들어오는 간선들의 환경 이름."""
            if j is join_node_ref:
                return set(j.join_baseline_env or {})
            own = _loop_nodes_of(j)
            keys = set()
            for p in G.predecessors(j):
                if p not in own:
                    e = out_vars.get(p) if p in loop_nodes else getattr(p, "variables", None)
                    keys |= set(e or {})
            return keys

        def _anchor_keys(anchor):
            """블록을 닫을 때 남길 이름. 분기 anchor·이 루프 = `_scope_keys`(transfer 가 node.variables 를 채운다).
            중첩 루프의 출구 = 그 진입 이름 − for-init 변수(루프 블록 소속)."""
            if not _nested_entry_join(anchor):
                return self._scope_keys(G, anchor)
            keys = _entry_keys(anchor)
            for pp in G.predecessors(anchor):
                if getattr(pp, "name", "").startswith("for_init_"):
                    keys -= {st.var_name for st in pp.statements if st.statement_type == "variableDeclaration"}
            return keys

        def _edge_flow_from_node_out(node, succ, node_out_env):
            side = self._try_side(node, G.get_edge_data(node, succ, default=None), try_out.get(node))
            base = VariableEnv.copy_variables(node_out_env or {}) if side is None else VariableEnv.copy_variables(side)
            # (Phase 3b, D8) back-edge(본문 → 루프 join): 본문에서 선언된 이름은 다음 반복으로 넘어가지 않는다.
            #   (2026-12-04) 이 루프만이 아니라 중첩 while/for 의 back-edge 도 — 예전엔 안쪽 루프 본문의 지역변수가 다음 반복으로 넘어갔다.
            if base and ((succ is join_node_ref and node in loop_nodes)
                         or (_nested_entry_join(succ) and node in _loop_nodes_of(succ))):
                base = self._restrict_scope(base, _entry_keys(succ))
            if getattr(node, "condition_node", False):
                ed = G.get_edge_data(node, succ, default=None)
                cond_expr = self._cond_expr(node)       # (2026-11-30) 부수효과 없는 식
                if ed and "condition" in ed and cond_expr is not None:
                    want_true = bool(ed["condition"])
                    self._call_site_node = node   # (2026-10-22) 조건식 안의 호출도 호출 지점 = 이 조건 노드 (예전엔 직전 문장 노드가 남아 엉뚱한 노드에 캡처됐다)
                    ref.update_variables_with_condition(base, cond_expr, want_true)
                    if not self._branch_feasible(base, cond_expr, want_true):
                        return None
                strip_tmps(base)                # (C-42) 조건의 임시 값은 조건 노드에만 있다
            # (2026-12-04 사용자 승인) 블록을 빠져나가는 간선(분기 합류·루프 출구)이면 이 간선에서 닫는다 — 합류 전(`_exit_block_on_edge`)
            if getattr(succ, "scope_anchor", None) is not None and base:
                base = self._exit_block_on_edge(G, succ, base, _anchor_keys(succ.scope_anchor))
            return base

        def _pred_src(p):
            """predecessor p의 out-flow로 쓸 env를 계산.
            p가 loop_nodes 밖에 있고 아직 한 번도 (outer worklist에서) 방문돼
            `.variables`가 채워진 적 없으면 None을 반환해서 호출자가 이
            predecessor를 join에서 완전히 제외하게 한다 — 그러지 않고 빈
            `{}`를 "이 predecessor를 지나면 모든 변수가 사라진다"는 뜻으로
            잘못 취급하면, 그 predecessor가 condition_node일 때
            (`require(sumNative...)`처럼) 빈 env로 조건을 refine하려다가
            크래시하거나(변수를 못 찾음) 값이 조용히 비어버림 — 루프 안팎의
            require/revert가 하나의 공유 ERROR sink로 수렴하는 구조에서
            루프 밖 predecessor(함수 뒷부분, 아직 outer worklist가 도달
            안 함)가 이 경로를 타면서 발생(web3bugs_52_H_04/52_H_34에서 발견).
            """
            if p in loop_nodes:
                # (2026-11-26) 아직(또는 끝내) 도달하지 않은 루프 본문 노드도 같다 — 빈 env 로 조건을 refine 하면 변수를 못 찾는다
                #   (`for (i < arr.length) require(arr[i] != c);` 에서 길이 0 → 본문 도달 불가 → 탈출 요약이 빈 env 로 require 를 평가).
                #   상태변수·전역이 늘 들어 있으므로 도달한 노드의 env 는 비지 않는다.
                return out_vars.get(p) or None
            p_vars = getattr(p, "variables", None)
            if not p_vars:
                return None
            return p_vars

        loop_nodes = self.traverse_loop_nodes(head)          # 발견 순서 집합(D2-42)
        from collections import defaultdict
        visit_cnt: defaultdict[CFGNode, int] = defaultdict(int)
        in_vars: dict[CFGNode, dict[str, Variables] | None] = {n: None for n in loop_nodes}
        out_vars: dict[CFGNode, dict[str, Variables] | None] = {n: None for n in loop_nodes}
        try_out: dict = {}                  # (I76) try 노드 → (성공 쪽, 실패 쪽) — out_vars 와 같은 방식으로 쌓고 견준다

        # ★ fixpoint 시작 전에 join 노드의 cached fixpoint vars 초기화
        for n in loop_nodes:
            if getattr(n, "fixpoint_evaluation_node", False):
                if hasattr(n, "fixpoint_evaluation_node_vars"):
                    delattr(n, "fixpoint_evaluation_node_vars")

        # ★ start_env 계산: join 노드의 경우 back edge를 제외하고 초기 진입 edge만 사용
        start_env = None
        join_node_ref = None
        for p in G.predecessors(head):
            # join 노드인 경우: 그 predecessor 중 loop 내부가 아닌 것만 사용
            if getattr(p, "fixpoint_evaluation_node", False):
                join_node_ref = p
                for pp in G.predecessors(p):
                    # back edge (증감식)는 제외: loop_nodes에 속하는 predecessor는 skip
                    if pp in loop_nodes:
                        continue
                    pp_vars = getattr(pp, "variables", {}) or {}
                    if not pp_vars:
                        continue               # (2026-12-04) 방문하지 않은(도달 불가) 선행 = ⊥ — 합류에서 뺀다
                    # (2026-12-04 사용자 승인) 진입 간선도 다른 간선처럼 — 그 간선이 블록을 빠져나가면(join.scope_anchor: do-while 의
                    #   루프 앞 사본 B′) 닫은 환경으로. 예전엔 선행 노드 env 그대로라 B′ 지역변수가 루프 진입 환경에 남았다.
                    if getattr(p, "scope_anchor", None) is not None and pp_vars:
                        pp_vars = self._exit_block_on_edge(G, p, VariableEnv.copy_variables(pp_vars))
                    start_env = VariableEnv.join_variables_simple(start_env, pp_vars)
            else:
                # 일반 predecessor
                p_vars = getattr(p, "variables", {}) or {}
                start_env = VariableEnv.join_variables_simple(start_env, p_vars)
        in_vars[head] = start_env or {}

        # ★ join 노드를 loop_nodes에 추가하고 초기값 설정
        # 이렇게 하면 첫 iteration에서 i=1부터 시작됨
        if join_node_ref is not None:
            loop_nodes.add(join_node_ref)
            in_vars[join_node_ref] = VariableEnv.copy_variables(start_env or {})
            # (2026-12-19, KNOWN_ISSUES I97) 합류 노드는 문장이 없어 출력이 입력과 같다 — 처음부터 채운다. 이 노드는 본문에서 돌아온 값이 들어올 때와
            #   달라야 계산되므로, 본문에 안 들어가거나 값이 그대로인 반복문에서는 출력이 빈 채로 남았다. 좁히기가 그 빈 출력으로 조건 노드의 입력을
            #   비워, 조건에 든 호출과 그 안의 되돌린 자리가 기록되지 않았다(_record_loop 는 입력이 있는 노드만 돈다). 값은 달라지지 않는다.
            out_vars[join_node_ref] = VariableEnv.copy_variables(start_env) if start_env else None
            join_node_ref.join_baseline_env = VariableEnv.copy_variables(start_env or {})

        # ── 루프 내부 문장 기록 억제 on
        old_sup = self._suppress_stmt_records
        self._suppress_stmt_records = True

        # Loop 반복 횟수 추정 (조건식 기반)
        # (C-42) 조건에 호출이 있으면 사본에서 한 번 실행한 뒤의 조건으로 잰다 — 예전엔 진입 환경을 바꾸며 평가했다
        est_env = in_vars[head]
        head.__dict__.pop("_cond_run", None)
        if has_call(getattr(head, "condition_expr", None)):
            ran = self._execute_cond(head, self._apply_cond_effects(head, VariableEnv.copy_variables(in_vars[head])))
            if "_cond_run" in head.__dict__:
                est_env = ran
        widening_threshold = (self._estimate_loop_iterations(head, est_env))

        # ★ widening - 초기 WL은 head만 (join 노드는 predecessor가 준비되면 자동으로 추가됨)
        # (2026-10-23) 자원 상한 W_MAX 에 닿아도 수렴 전 상태를 결과로 내지 않는다(예전엔 작업 목록이 남은 채 빠져나와 narrowing 으로
        #   넘어갔다 — 고정점이 아닌 환경 = unsound). 상한에 닿으면 모든 루프 join 에서 강제 widening 으로 바꿔 수렴할 때까지 계속하고,
        #   그래도 W_FORCED_MAX 를 넘기면 명시적 오류.
        W_MAX = 300
        W_FORCED_MAX = 2 * W_MAX
        forced = False
        WL = deque([head])
        iteration = 0

        while WL:
            top_visits = max(visit_cnt.values(), default=0)
            if top_visits >= W_FORCED_MAX:
                raise ValueError(f"loop fixpoint at '{head.name}' did not converge within {W_FORCED_MAX} visits "
                                 f"even with forced widening")
            if not forced and top_visits >= W_MAX:
                forced = True
            node = WL.popleft()
            visit_cnt[node] += 1
            iteration += 1

            # ★ in_vars[node]가 None인 경우 처리
            if in_vars[node] is None:
                # None이면 predecessor들의 out을 join해서 계산
                in_new = None
                for p in G.predecessors(node):
                    if p in loop_nodes and out_vars[p] is not None:
                        flow = _edge_flow_from_node_out(p, node, out_vars[p])
                        if flow is not None:
                            in_new = VariableEnv.join_variables_simple(in_new, flow)
                if in_new is not None:
                    in_vars[node] = in_new

            out_old = out_vars[node]

            # ★ widening 모드 설정 (후속 노드들도 widening threshold 넘으면 추상화)
            old_widening = self._in_widening_mode
            if forced or visit_cnt[node] > widening_threshold:
                self._in_widening_mode = True

            last_mode[node] = self._in_widening_mode
            out_raw = self.transfer_function(node, in_vars[node])

            # ★ widening 모드 복원
            self._in_widening_mode = old_widening

            # ★ out_vars에서는 widening 적용하지 않음
            #    표준 abstract interpretation에서 widening은 loop header의 in_vars에서만 적용
            #    out_vars에서 widening하면 loop body로 전파되어 불필요한 over-approximation 발생
            out_joined = VariableEnv.join_variables_simple(out_old, out_raw)

            if getattr(node, "fixpoint_evaluation_node", False):
                node.fixpoint_evaluation_node_vars = VariableEnv.copy_variables(out_joined)

            equal = VariableEnv.variables_equal(out_old, out_joined)
            if getattr(node, "_try_out", None) is not None:
                # OUT 이 그대로여도 한쪽만 바뀌었을 수 있다(성공 쪽이 계속 ⊥ 등)
                old = try_out.get(node) or (None, None)
                new = tuple(VariableEnv.join_variables_simple(o, n) for o, n in zip(old, node._try_out))
                equal = equal and all(o is not None and VariableEnv.variables_equal(o, n) for o, n in zip(old, new))
                try_out[node] = node._try_out = new

            if equal:
                out_vars[node] = out_joined; continue
            out_vars[node] = out_joined

            for succ in G.successors(node):
                if succ not in loop_nodes:  # 루프 밖은 고정점 후 reinterpret에서 처리
                    continue
                flow = _edge_flow_from_node_out(node, succ, out_joined)
                if flow is None:
                    continue
                if getattr(succ, "fixpoint_evaluation_node", False):
                    succ_widen = forced or (visit_cnt[succ] > widening_threshold)
                else:
                    succ_widen = False

                # ★ fixpoint_evaluation_node (join 노드)의 경우:
                #    모든 predecessor의 최신 flow를 먼저 join한 후 widening 적용
                if getattr(succ, "fixpoint_evaluation_node", False):
                    # 모든 predecessor의 flow를 join
                    all_pred_flows = None
                    for pred in G.predecessors(succ):
                        if pred in loop_nodes:
                            # (2026-12-04 사용자 승인) 아직 계산되지 않은 루프 안 선행 = ⊥ — 합류에서 뺀다(`_pred_src` 와 같은 규칙).
                            #   예전엔 노드에 남은 이전 env(없으면 빈 env)를 썼다. back-edge 선행이 조건 노드인 do-while 에서
                            #   빈 env 로 조건을 refine 하다 "may not be declared"(중첩 do-while), 일반적으로도 지난 평가의 낡은 env.
                            pred_out = out_vars.get(pred)
                            if pred_out is None:
                                continue
                        else:
                            # 루프 밖 predecessor (initial entry) - 현재 variables 사용
                            pred_out = getattr(pred, "variables", {}) or {}
                        pred_flow = _edge_flow_from_node_out(pred, succ, pred_out)
                        if pred_flow is not None:
                            all_pred_flows = VariableEnv.join_variables_simple(all_pred_flows, pred_flow)

                    # 이제 old in_vars와 새로 join된 값을 비교하여 widening
                    if all_pred_flows is not None:
                        in_new = (VariableEnv.join_variables_with_widening(in_vars[succ], all_pred_flows)
                                  if succ_widen
                                  else VariableEnv.join_variables_simple(in_vars[succ], all_pred_flows))
                    else:
                        in_new = in_vars[succ]
                else:
                    in_new = (VariableEnv.join_variables_with_widening(in_vars[succ], flow)
                              if succ_widen
                              else VariableEnv.join_variables_simple(in_vars[succ], flow))

                changed_succ = not VariableEnv.variables_equal(in_vars[succ], in_new)

                if changed_succ:
                    in_vars[succ] = VariableEnv.copy_variables(in_new)
                    WL.append(succ)

        # narrowing — widening에서 도달한(reachable) node만 대상
        #   계산된 적 있는 노드만 — 처음에 채워 두기만 한 합류 노드(I97)는 넣지 않는다(걸음 수와 그 노드의 상태가 예전과 같다)
        reachable = [n for n in loop_nodes if n in last_mode and out_vars.get(n) is not None]
        WL = deque(reachable); N_MAX = 30
        while WL and N_MAX:
            N_MAX -= 1
            node = WL.popleft()

            new_in = None
            for p in G.predecessors(node):
                src = _pred_src(p)
                if src is None:
                    continue  # 아직 계산 안 된 loop 밖 predecessor — join 에서 제외
                flow = _edge_flow_from_node_out(p, node, src)
                if flow is None:
                    continue
                new_in = VariableEnv.join_variables_simple(new_in, flow)

            if not VariableEnv.variables_equal(in_vars[node], new_in):
                in_vars[node] = VariableEnv.copy_variables(new_in or {})

            # ★ unreachable 노드 처리: in_vars가 빈 딕셔너리면 skip
            if not in_vars[node]:
                # 이 노드는 unreachable (모든 predecessor의 flow가 None)
                continue

            last_mode[node] = self._in_widening_mode
            tmp_out = self.transfer_function(node, in_vars[node])
            narrowed = (VariableEnv.narrow_variables(out_vars[node], tmp_out)
                        if getattr(node, "fixpoint_evaluation_node", False)
                        else tmp_out)

            same = VariableEnv.variables_equal(out_vars[node], narrowed)
            if getattr(node, "_try_out", None) is not None:
                old, try_out[node] = try_out.get(node), node._try_out
                same = same and old is not None and all(VariableEnv.variables_equal(o, n) for o, n in zip(old, node._try_out))
            if same:
                continue
            out_vars[node] = narrowed

            for succ in G.successors(node):
                if succ in loop_nodes:
                    WL.append(succ)


        # 루프 내부 문장 기록 억제 off
        self._suppress_stmt_records = old_sup

        # (Phase 3c, D2) 수렴 후에도 값이 한 번도 흘러 들어오지 않은 루프 노드.
        #   들어오는 흐름이 전부 infeasible 엣지이거나 ⊥ 노드에서 오는 경우에만 명시적 ⊥ (바깥 worklist 와 같은 의미).
        #   도달한 선행에서 feasible 한 흐름이 있는데도 해석되지 않았다면 해석기 결함 → 예외(⊥ 로 덮지 않는다).
        pending = [n for n in loop_nodes if out_vars.get(n) is None and not n.variables]
        # (2026-11-26) 수렴한 뒤이므로 "도달한 노드" 집합은 feasible 흐름에 대해 닫혀 있다 — 도달한 선행에서 feasible 흐름이 오는
        #   미해석 노드만 결함이고, 나머지는 서로 순환하더라도(도달하지 않은 안쪽 루프) 전부 도달 불가다. 예전엔 선행이 먼저 판정되기를
        #   기다려, 안쪽 루프 전체가 도달 불가이면(바깥 루프 길이 0) 서로를 기다리다 "not interpreted" 로 멈췄다.
        for n in pending:
            for p in G.predecessors(n):
                if p in loop_nodes and out_vars.get(p) is not None                         and _edge_flow_from_node_out(p, n, out_vars[p]) is not None:
                    raise ValueError(f"interpreter invariant: loop node '{n.name}' has a feasible flow "
                                     f"from '{p.name}' but was not interpreted")
        for n in pending:
            bot = VariableEnv.copy_variables(start_env or {})
            self._set_bottom_env(bot)
            n.variables = bot

        # exit env
        exit_node = self.find_loop_exit_node(head)
        if not exit_node:
            raise ValueError("loop without exit-node")

        exit_env = None
        for p in G.predecessors(exit_node):
            src = _pred_src(p)
            if src is None:
                continue  # 아직 계산 안 된 loop 밖 predecessor — join 에서 제외
            flow = _edge_flow_from_node_out(p, exit_node, src)
            if flow is None:
                continue
            exit_env = VariableEnv.join_variables_simple(exit_env, flow)
        if exit_env is None:
            # (2026-12-01) 루프를 빠져나오는 feasible 흐름이 없다(본문이 늘 revert — 길이 0 배열의 원소 읽기 등) → 출구 = ⊥.
            #   예전엔 빈 env `{}` 를 넣어 ⊥ 로 판정되지 않았고, 뒤 문장이 변수 없는 env 에서 해석돼 "may not be declared" 로 죽었다.
            exit_env = VariableEnv.copy_variables(start_env or {})
            self._set_bottom_env(exit_env)
        exit_node.variables = VariableEnv.copy_variables(exit_env)

        # ── (K3, 라운드10 §3) 루프 탈출 경로 요약 ─────────────────────────────
        #   루프 본문은 navigation 에서 블랙박스다(양방향 모두 진입 금지, 사용자 결정).
        #   그러면 **루프 헤더가 "이 루프가 어떻게 끝날 수 있는가" 의 유일한 요약 지점**이
        #   되어야 한다. 위 join 루프는 선행별 flow 를 계산해 쓰고 버리는데, 그걸 남긴다
        #   — 새로 계산하는 것은 없다.
        #
        #   왜 필요한가: `while_exit` 는 **착지 가능한 유일한 분기 더미**다(`isLandable`).
        #   그래서 혼자서 두 역할을 겸한다 — 헤더 false 간선의 refine 을 담는 분기 더미이면서
        #   break 들이 모이는 merge. 프론트의 생사 판정이 노드 단위라, `while(true)` 처럼
        #   false 간선이 ⊥ 인데도 노드가 break 덕에 살아 있으면 **불가능한 전이를
        #   "조건 실패로 탈출" 로 보여줬다**(엔진은 그 간선을 이미 ⊥ 로 알고 제외한다).
        #
        #   kind: normal = 헤더 false 간선 / break = 본문의 break / return·revert = 본문에서
        #         함수 종료(loop exit 를 거치지 않는다) / other = 그 밖(중첩 루프 등)
        def _has_stmt(node, kind: str) -> bool:
            return any(getattr(st, "statement_type", None) == kind
                       for st in (getattr(node, "statements", None) or []))

        summaries: list[dict] = []
        for p in G.predecessors(exit_node):
            src = _pred_src(p)
            if src is None:
                continue
            flow = _edge_flow_from_node_out(p, exit_node, src)
            kind = "normal" if p is head else ("break" if _has_stmt(p, "break") else "other")
            summaries.append({
                "kind": kind, "from": p.uid, "to": exit_node.uid,
                "feasible": flow is not None,
                "env": VariableEnv.copy_variables(flow) if flow is not None else None,
            })
        # 본문에서 함수를 빠져나가는 경로 — loop exit 의 선행이 아니다. 되돌림은 ERROR 로 간다. return 은 RETURN 으로 가지만, modifier 를 펼치면
        #   그 간선이 `_` 뒤의 지점이나 함수의 끝으로 바뀌므로(_inline_modifiers) 도착점이 아니라 **return 문에서 나와 이 루프 밖으로 가는가**로 본다.
        #   `_` 가 modifier 의 반복문 안에 있으면 return 의 다음이 이 루프 안이다 — 끝나는 길이 아니다(traverse_loop_nodes 와 같은 기준).
        for p in loop_nodes:
            if p is exit_node:
                continue
            for s in G.successors(p):
                sink = any(getattr(s, f, False) for f in ("return_exit_node", "error_exit_node", "function_exit_node"))
                if not sink and (s in loop_nodes or s is exit_node):
                    continue
                src = _pred_src(p)
                if src is None:
                    continue
                flow = _edge_flow_from_node_out(p, s, src)
                kind = "revert" if getattr(s, "error_exit_node", False) else "return"
                summaries.append({
                    "kind": kind, "from": p.uid, "to": s.uid,
                    "feasible": flow is not None,
                    "env": VariableEnv.copy_variables(flow) if flow is not None else None,
                })
        head.loop_exits = summaries

        # loopDelta: 헤더(조건) 라인에 기록
        # ★ fixpoint evaluation node(join)의 고정점 상태를 사용 (false edge 정제 전)
        join_node = None
        for p in G.predecessors(head):
            if getattr(p, "fixpoint_evaluation_node", False):
                join_node = p
                break

        if join_node is not None:
            base_env = getattr(join_node, "join_baseline_env", None)
            # ★ join 노드의 **최종**(narrowing 이후) 상태를 쓴다 = `join_node.variables`.
            #   narrowing 패스의 `transfer_function` 이 매 방문마다 써 주며, join 노드의
            #   transfer 는 identity 라 in == out 이다.
            #   ⚠ `fixpoint_evaluation_node_vars` 는 **widening 루프 안에서만** 갱신되므로
            #     narrowing 전 스냅샷이고, 그 안에는 widening 이 넣은 `INFINITY` 가 그대로
            #     남아 `[0,inf]` 로 직렬화된다. 같은 변수를 노드 state 로 보면
            #     `[0,2^256-1]` 이라 **한 화면에 두 표기가 섞였다**(N3 에서 발견).
            #     narrowing 이 join 노드에 도달하지 못한 경우 `.variables` 는 마지막
            #     widening 값이라 예전 동작과 같아진다 — 별도 폴백이 필요 없다.
            fixpoint_env = getattr(join_node, "variables", None) or getattr(
                join_node, "fixpoint_evaluation_node_vars", None)

            if base_env is not None and fixpoint_env is not None:
                changed_flat = VariableEnv.diff_changed(base_env, fixpoint_env)

                if changed_flat:
                    ln_head = getattr(head, "src_line", None)
                    if ln_head is not None:
                        # loopDelta 기록: diff_changed는 이미 직렬화된 딕셔너리를 반환하므로
                        # _append_or_replace를 직접 호출
                        rec._append_or_replace(
                            ln_head,
                            {"kind": "loopDelta", "vars": changed_flat},
                            replace_rule=lambda old, new: old.get("kind") == new["kind"],
                        )

        # (C-42) 기록할 것 = 도달한 노드의 마지막 입력. 좁힌 뒤 도달 불가가 된 노드(입력 없음)는 빠진다
        visits = [(n, in_vars[n], last_mode.get(n, False)) for n in loop_nodes if n in last_mode and in_vars.get(n)]
        return exit_node, visits

    # =================================================================
    #  interpret_function_cfg (Case B: 내부 함수 호출용)
    #  - evaluate_function_call_context 등에서 호출
    #  - 기록 비활성화, caller env의 state/global을 callee에 공유
    # =================================================================
    @staticmethod
    def _is_shared_storage(name: str, var) -> bool:
        """caller ↔ callee 가 **같은 것을 가리키는** 변수인가 (F36).

        Solidity 에서 caller 와 callee 가 공유하는 것은
          · **state 변수/상수** — 같은 storage
          · **block/msg/tx 전역** — 같은 트랜잭션 컨텍스트
        뿐이다. 지역변수·파라미터·named return 은 각 프레임의 것이므로 공유하면 안 된다.

        판정: `Variables.scope == 'state'` 또는 이름에 `.` 이 있으면(전역) 공유 대상.
        (실측 분포 — `related_variables`: scope='state' = state 변수·상수,
         scope=None + `block.*`/`msg.*`/`tx.*` = 전역, scope='local' = 지역·파라미터·named return)
        """
        if "." in name:                      # block.timestamp, msg.sender, tx.origin …
            return True
        return getattr(var, "scope", None) == "state"

    def _state_place(self, env, name: str):
        """(2026-12-18, I78) 상태변수 name 이 env 의 어느 칸에 있는가 — 지역 이름에 가려졌으면 보관 키(`이름␟…`), 아니면 이름. 없으면 None."""
        kept = [k for k in env if k.startswith(name + self.SHADOW_SEP) and getattr(env[k], "scope", None) == "state"]
        if len(kept) > 1:
            raise ValueError(f"interpreter invariant: state variable '{name}' has {len(kept)} hidden cells")
        if kept:
            return kept[0]
        return name if getattr(env.get(name), "scope", None) == "state" else None

    def _own_names(self, fcfg) -> set:
        """(2026-12-18, I78) 부른 쪽의 상태변수와 이름이 같아도 다른 것인 이름 — 파라미터·이름 있는 반환, 라이브러리면 자기 상수까지."""
        lib = getattr(fcfg, "owner_contract", None) in (self.an.library_cfgs or {})
        return {n for n, v in (fcfg.related_variables or {}).items() if "." not in n and (lib or getattr(v, "scope", None) == "local")} \
            | set(getattr(fcfg, "parameters", None) or [])

    # ── (2026-10-23) 재귀 호출 요약 ─────────────────────────────────────────
    #   내부 호출은 callee 본문을 매번 펼쳐 해석하므로, 재귀는 깊이에 끝이 없다(n=⊤ 이면 Python RecursionError).
    #   이미 실행 중인 함수를 다시 부르면 본문을 펼치지 않고 그 호출의 **효과를 요약**한다:
    #     · 그 함수(와 그 함수가 부를 수 있는 함수들, 전이적으로)가 대입하는 상태변수 → ⊤ (쓰지 않는 상태변수는 유지)
    #       매핑·배열 원소에 쓰면 그 컨테이너 전체 ⊤ — 재귀 프레임마다 인덱스가 달라 "같은 셀" 이라는 근거가 없다.
    #     · 그 함수가 대입하는 복합 타입 파라미터에 넘긴 인자(참조 의미) → ⊤
    #     · 반환값 = 선언 반환 타입의 ⊤
    #   어느 경로가 실행될지 모르므로 쓰기 집합은 모든 경로의 합집합이다(sound 에 필요한 만큼).
    _ASSIGN_OPS = frozenset({"=", "+=", "-=", "*=", "/=", "%=", "|=", "&=", "^=", "<<=", ">>="})

    def _call_stack(self) -> list:
        st = getattr(self, "_call_frames", None)
        if st is None:
            st = self._call_frames = []
        return st

    @staticmethod
    def _func_key(fcfg) -> tuple:
        f = getattr(fcfg, "_live_origin", fcfg)
        return (getattr(f, "owner_contract", None), f.function_name,
                tuple(getattr(f, "parameter_types", None) or ()))

    @staticmethod
    def _lhs_roots(e) -> set:
        """대입 좌변 식의 루트 변수 이름들 (`a[i].b` → a, `(x, y)` → x, y)."""
        if e is None:
            return set()
        elems = getattr(e, "elements", None)
        if isinstance(elems, (list, tuple)):
            out = set()
            for x in elems:
                out |= Engine._lhs_roots(x)
            return out
        while e is not None:
            if getattr(e, "context", None) == "IdentifierExpContext":
                return {e.identifier}
            e = getattr(e, "base", None) if getattr(e, "base", None) is not None else getattr(e, "expression", None)
        return set()

    def _scan_writes(self, fcfg) -> tuple[set, set, set]:
        """함수 하나의 (대입 루트 이름, 호출하는 함수 이름, 한정 라이브러리 호출 (lib, 이름))."""
        writes, calls, lib_calls = set(), set(), set()
        seen = set()

        def walk(e):
            if isinstance(e, (list, tuple)):
                for x in e:
                    walk(x)
                return
            if isinstance(e, dict):
                for x in e.values():
                    walk(x)
                return
            if not isinstance(e, Expression) or id(e) in seen:
                return
            seen.add(id(e))
            op = getattr(e, "operator", None)
            if op in self._ASSIGN_OPS and getattr(e, "left", None) is not None:
                writes.update(self._lhs_roots(e.left))
            if op in ("++", "--", "delete"):
                writes.update(self._lhs_roots(getattr(e, "expression", None)))
            fn = getattr(e, "function", None)
            if isinstance(fn, Expression):
                if fn.context == "IdentifierExpContext":
                    calls.add(fn.identifier)
                elif fn.context == "MemberAccessContext":
                    calls.add(fn.member)
                    if fn.member in ("push", "pop"):
                        writes.update(self._lhs_roots(fn.base))
                    b = getattr(fn, "base", None)
                    if getattr(b, "context", None) == "IdentifierExpContext":
                        lib_calls.add((b.identifier, fn.member))
            for v in vars(e).values():
                if isinstance(v, (Expression, list, tuple, dict)):
                    walk(v)

        for n in fcfg.graph.nodes:
            for st in getattr(n, "statements", None) or []:
                if st.statement_type == "assignment":
                    writes.update(self._lhs_roots(st.left))
                elif st.statement_type == "unary" and st.operator in ("++", "--", "delete"):
                    writes.update(self._lhs_roots(st.operand))
                for v in vars(st).values():
                    if isinstance(v, (Expression, list, tuple, dict)):
                        walk(v)
            if getattr(n, "condition_expr", None) is not None:
                walk(n.condition_expr)
        for name, _args in getattr(fcfg, "modifier_invocations", None) or []:
            calls.add(name)
        return writes, calls, lib_calls

    def _callee_pool(self, fcfg) -> list:
        """`fcfg` 안의 이름 호출이 갈 수 있는 함수들이 있는 곳: 소유 컨트랙트·타깃 컨트랙트의 상속 체인 + 그들의 using 라이브러리."""
        an = self.an
        cfgs = {**(an.library_cfgs or {}), **(an.contract_cfgs or {})}
        pool, seen = [], set()

        def add(c):
            if c is None or id(c) in seen:
                return
            seen.add(id(c))
            pool.append(c)
            for p in (getattr(c, "parent_cfgs", None) or {}).values():
                add(p)
            for libs in (getattr(c, "using_libraries", None) or {}).values():
                for lib in libs:
                    add(lib)
            for lib in getattr(c, "using_all_libraries", None) or []:
                add(lib)

        add(cfgs.get(getattr(getattr(fcfg, "_live_origin", fcfg), "owner_contract", None)))
        add(cfgs.get(an.current_target_contract))
        return pool

    def _write_set(self, fcfg) -> tuple[set, set]:
        """(전이적 대입 루트 이름 전체, `fcfg` 자신이 대입하는 루트 이름)."""
        an = self.an
        cfgs = {**(an.library_cfgs or {}), **(an.contract_cfgs or {})}
        own, _, _ = self._scan_writes(fcfg)
        allw, todo, done = set(), [fcfg], set()
        while todo:
            f = todo.pop()
            if id(f) in done:
                continue
            done.add(id(f))
            w, calls, lib_calls = self._scan_writes(f)
            allw |= w
            for c in self._callee_pool(f):
                for name in calls:
                    subs = (getattr(c, "functions", None) or {}).get(name)
                    if subs:
                        todo.extend(subs.values() if isinstance(subs, dict) else [subs])
            for lib, name in lib_calls:
                subs = (getattr(cfgs.get(lib), "functions", None) or {}).get(name) if lib in cfgs else None
                if subs:
                    todo.extend(subs.values() if isinstance(subs, dict) else [subs])
        return allw, own

    def _owner_cfg(self, fcfg):
        owner = getattr(getattr(fcfg, "_live_origin", fcfg), "owner_contract", None)
        return (self.an.contract_cfgs or {}).get(owner) or (self.an.library_cfgs or {}).get(owner)

    def _havoc(self, v, owner_cfg) -> None:
        """변수 v 를 제자리에서 ⊤ 로 (복합 타입은 모든 위치)."""
        if self._write_log is not None:         # (C-42) 요약으로 처리한 호출(구현 없음·재귀·함수 타입 변수)의 쓰기
            self._write_log.add("*")
        if isinstance(v, MappingVariable):
            v.mapping.clear()
            v.sym.clear()
            v.summary = None                      # None = 선언 기본값(⊤, D5)
            hit_rest(v)
            Removed.unknown(v)
            return
        if isinstance(v, ArrayVariable):
            v.elements = {}                       # 모든 원소 ⊤ = 구체 셀 없음 + D 기본값(⊤)
            v.sym_cells.clear()
            v.sym.clear()
            v.summary = None
            hit_rest(v)
            if v.typeInfo.isDynamicArray:
                v.length = None                   # 미지 길이(⊤)
            if not self.an.storage.heap_object(v):
                Removed.unknown(v)                # (2026-12-19, I90) 안에서 칸을 빼고 참조로 썼을 수 있다
            return
        if isinstance(v, StructVariable):
            for m in v.members.values():
                self._havoc(m, owner_cfg)
            return
        if isinstance(v, EnumVariable):
            v.set_top()                         # (2026-11-27) enum ⊤ = 모든 멤버
            return
        v.value = self.eval._top_of_type(v.typeInfo, owner_cfg, v.identifier)

    @staticmethod
    def _composite_key(t):
        """memory struct·배열 타입이 같은가를 가리는 열쇠. 값 타입이면 None."""
        if getattr(t, "typeCategory", None) == "struct":
            return "struct", t.structTypeName
        if getattr(t, "typeCategory", None) != "array":
            return None
        b = t.arrayBaseType
        return ("array", None if t.isDynamicArray else t.arrayLength,
                Engine._composite_key(b) or (getattr(b, "typeCategory", None), getattr(b, "elementaryTypeName", None) or str(getattr(b, "enumTypeName", None) or getattr(b, "interfaceName", None))))

    @staticmethod
    def _key_text(key) -> str:
        return "-".join(Engine._key_text(x) if isinstance(x, tuple) else str(x) for x in key)

    def _arg_places(self, values, exprs, env) -> list:
        """인자 값 대신 그것이 가리키는 memory 객체 — 후보가 여럿인 변수의 값은 합친 사본이라 사본을 바꿔도 객체는 그대로다."""
        exprs = list(exprs or []) + [None] * len(values)
        out = []
        for v, e in zip(values, exprs):
            ptr = self.eval.memory_pointer(e, env) if e is not None and env is not None and isinstance(v, (StructVariable, ArrayVariable)) else None
            out.append(ptr if ptr is not None else v)
        return out

    def _havoc_args(self, args, owner_cfg, env, site) -> dict:
        """(2026-12-17, KNOWN_ISSUES I60) 본문을 펼치지 않는 호출에 넘긴 복합 인자 — 부른 함수가 바꿀 수 있는 것 모두를 모름으로.
        memory 인자는 참조로 닿는 객체까지다. 객체 안의 참조는 부른 함수가 다시 묶을 수 있으므로, 닿는 객체와 새 객체 가운데 타입이 같은 것
        아무거나를 가리킨다. 돌려주는 것 = {타입 열쇠: 그 참조} (반환값도 이 가운데 하나일 수 있다)."""
        if env is not None:
            self.eval._forget_balance(env)                          # (I68) 본문을 펼치지 않으니 ETH 를 보냈을 수 있다
        st = self.an.storage
        args = [a for a in args if isinstance(a, (StructVariable, ArrayVariable, MappingVariable)) or st.is_memory_ref(a)]
        roots = {k for k, v in (env or {}).items() if any(v is a for a in args)}
        for a in args:
            if not st.is_memory_ref(a) and not any(str(k).startswith(st.HEAP + st.REF_SEP) and env[k] is a for k in roots):
                self._havoc(a, owner_cfg)                       # storage 위치·값
        heap = st.HEAP + st.REF_SEP
        marks = tuple(st.REF_SEP + m for m in (st.MULTI, st.SHARED))
        live = {k for k in roots if str(k).startswith(heap)} | (self._heap_live_keys(args, env) if env is not None else set())
        if not live:
            return {}
        if self._write_log is not None:
            self._write_log.add("*")
        group = {}
        todo = [k for k in env if k in live and not k.endswith(marks)]
        while todo:                                                 # 닿는 객체의 안쪽 타입마다 새 객체 하나(부른 함수가 만든 것)
            for k in todo:
                group.setdefault(self._composite_key(env[k].typeInfo), []).append(k)
            need = {}
            for k in todo:
                o = env[k]
                for t in ([getattr(m, "typeInfo", None) for m in o.members.values()] if isinstance(o, StructVariable) else [o.typeInfo.arrayBaseType]):
                    key = self._composite_key(t)
                    if key is not None:
                        need.setdefault(key, t)
            #   이름 = `summary:<타입>@<호출 자리>` — 주소가 `@` 바로 뒤에 온다(기록의 정규화 규칙이 지우는 꼴, frame·arg 와 같다)
            here = re.compile(re.escape(f"{heap}summary:") + "[^@]*@" + re.escape(site) + r"(?![0-9A-Za-z])")
            seen = {k for ks in group.values() for k in ks}
            for key, t in need.items():
                if not any(here.match(k) for k in group.get(key, [])):
                    st.alloc(env, f"summary:{self._key_text(key)}@{site}", VariableEnv.top_from_soltype(t, "_summary"), t, multi=True)
            #   같은 호출이 반복문에서 다시 돌면 앞 반복의 객체가 이미 있다 — 이름으로 찾는다(새로 생긴 것만 보지 않는다)
            todo = [k for k in env if here.match(str(k)) and k not in seen and not k.endswith(marks)]
        refs = {}
        for key, ks in group.items():
            r = StorageRef(identifier="@summary", typeInfo=env[ks[0]].typeInfo, targets=[Expression(identifier=k, context="IdentifierExpContext") for k in ks])
            r.memory = True
            refs[key] = r
            for k in ks:
                env[st.shared_key(k)] = Variables(identifier=st.shared_key(k), value=BoolInterval(1, 1), scope="local")

        def ref_to(t, name):
            out = VariableEnv.copy_single_variable(refs[self._composite_key(t)])
            out.identifier, out.typeInfo = name, t
            return out
        for ks in group.values():
            for k in ks:
                o = env[k]
                if isinstance(o, StructVariable):
                    for m, mv in o.members.items():
                        if self._composite_key(getattr(mv, "typeInfo", None)) is not None:
                            o.members[m] = ref_to(mv.typeInfo, m)
                        else:
                            self._havoc(mv, owner_cfg)
                else:
                    n = o.length                                    # memory 배열의 길이는 바뀌지 않는다
                    self._havoc(o, owner_cfg)
                    o.length = n
                    if self._composite_key(o.typeInfo.arrayBaseType) is not None and st._max_length(o) > 0:
                        o.summary = ref_to(o.typeInfo.arrayBaseType, f"{k}[*]")
        return refs

    def _summary_returns(self, rts, owner_cfg, name, refs):
        """요약한 호출의 반환값 — 선언 타입의 ⊤. memory struct·배열이고 같은 타입의 객체를 인자로 넘겼으면 그 객체일 수도 있다(별칭)."""
        out = []
        for i, t in enumerate(rts):
            r = refs.get(self._composite_key(t)) if self._is_memory_composite_type(t) else None
            if r is not None:
                r = VariableEnv.copy_single_variable(r)
                r.identifier, r.typeInfo = f"{name}_ret{i}", t
            out.append(r if r is not None else self.eval._top_of_type(t, owner_cfg, f"{name}_ret{i}"))
        return None if not out else out[0] if len(out) == 1 else out

    def _recursive_call_summary(self, fcfg, arg_values, caller_env, kind, call_expr=None):
        owner_cfg = self._owner_cfg(fcfg)
        allw, own = self._write_set(fcfg)
        if caller_env is not None:
            for name in sorted(allw):
                v = caller_env.get(self._state_place(caller_env, name) or name)
                if v is not None and "." not in name and getattr(v, "scope", None) == "state":
                    self._havoc(v, owner_cfg)
        if kind != "this":                        # this.f() 는 외부 호출 — 인자는 ABI 복사라 호출자 객체가 바뀌지 않는다
            params = list(getattr(fcfg, "parameters", []) or [])
            mem = lambda n: getattr(getattr((fcfg.related_variables or {}).get(n), "typeInfo", None), "dataLocation", None) == "memory"
            #   memory 파라미터는 다른 함수에 넘기거나 안쪽 객체에 별칭을 두고도 바꿀 수 있다 — 직접 대입하는 이름만 보지 않는다
            vals = self._arg_places(arg_values, self.an.storage.arg_exprs(fcfg, call_expr, kind), caller_env)
            refs = self._havoc_args([v for n, v in zip(params, vals) if n in own or mem(n)], owner_cfg, caller_env, f"{id(call_expr):x}")
        else:
            refs = {}
            if caller_env is not None:
                self.eval._forget_balance(caller_env)
        return self._summary_returns(self.eval.declared_return_types(fcfg), owner_cfg, fcfg.function_name, refs)

    def _message_only(self, fcfg, call_expr, kind, env) -> bool:
        """오류 문구 안의 이 호출은 본문을 실행하지 않아도 되는가 — 글의 값은 쓰지 않으므로, 부른 함수가 남기는 것이 없으면 된다: 상태를 바꾸지
        않고(view·pure), memory 파라미터에 부른 쪽의 memory 변수가 닿지 않는다(pure 인 함수도 memory 로 받은 것은 바꿀 수 있다)."""
        if getattr(fcfg, "mutability", None) not in ("view", "pure"):
            return False

        def touches(e):
            if isinstance(e, (list, tuple)):
                return any(touches(x) for x in e)
            if isinstance(e, dict):
                return any(touches(x) for x in e.values())
            if not isinstance(e, Expression):
                return False
            v = (env or {}).get(e.identifier) if e.identifier is not None else None
            t = getattr(v, "typeInfo", None)
            if v is not None and (self.an.storage.is_memory_ref(v) or getattr(t, "dataLocation", None) == "memory" or
                                  getattr(t, "elementaryTypeName", None) in ("string", "bytes") and getattr(v, "scope", None) != "state"):
                return True
            return any(touches(x) for k, x in e.__dict__.items() if not k.startswith("_"))
        for p, a in zip(getattr(fcfg, "parameters", []) or [], self.an.storage.arg_exprs(fcfg, call_expr, kind)):
            t = getattr((fcfg.related_variables or {}).get(p), "typeInfo", None)
            if (getattr(t, "dataLocation", None) == "memory" or getattr(t, "elementaryTypeName", None) in ("string", "bytes")) and (a is None or touches(a)):
                return False
        return True

    def invoke_callee(self, fcfg: FunctionCFG, arg_values: list, caller_env: dict | None, *, kind: str, call_expr=None):
        """내부 호출의 입구 — 오류 문구 안의 호출은 _message_only 면 선언한 반환 타입의 모름이다. 들어간 본문은 다시 보통의 실행이다."""
        msg, self._in_message = self._in_message, False
        self._note_try_call(call_expr, caller_env, entered=True, args=arg_values)        # (I76) 본문에 들어가기 직전
        try:
            if msg and self._message_only(fcfg, call_expr, kind, caller_env):
                owner, name = self._fcfg_owner(fcfg)
                self._skipped_call = (call_expr, "message", f"{owner}.{name}")
                return self._summary_returns(self.eval.declared_return_types(fcfg), self._owner_cfg(fcfg), name, {})
            return self._invoke_callee(fcfg, arg_values, caller_env, kind=kind, call_expr=call_expr)
        finally:
            self._in_message = msg

    def _invoke_callee(self, fcfg: FunctionCFG, arg_values: list, caller_env: dict | None, *, kind: str,
                      call_expr=None):
        """(Phase 4, D3) 모든 내부 호출(일반·library·super·this)의 공통 진입점.

        - 인자는 callee 의 `related_variables` 를 고치지 않고 **바인딩**으로 넘긴다(예전엔 4 개 binder 가 callee CFG 의
          파라미터 객체를 제자리에서 덮어썼다 → 실행 간 누수, super/this 는 caller env 전체를 영구 병합).
        - 값 타입 인자 = 사본. 복합 타입(memory struct/array, storage 참조) 인자 = 내부 호출(`kind != "this"`)에서는
          **참조 의미** — callee 종료 시 파라미터의 최종 내용을 caller 의 원래 객체에 되쓴다.
          `this.f()` 는 외부 호출이므로 ABI 복사(되쓰기 없음).
        """
        params = list(getattr(fcfg, "parameters", []) or [])
        if len(arg_values) != len(params):
            raise ValueError(f"call to '{fcfg.function_name}': expected {len(params)} arguments, got {len(arg_values)}")
        # (2026-10-23) 재귀 — 이미 실행 중인 함수를 다시 부르면 본문을 펼치지 않고 요약한다(예전엔 Python RecursionError)
        if self._func_key(fcfg) in self._call_stack():
            self._skipped_call = (call_expr, "recursion", "%s.%s" % self._fcfg_owner(fcfg))     # (2026-12-18, C-45) 화면의 호출 목록에 이름과 까닭
            return self._recursive_call_summary(fcfg, arg_values, caller_env, kind, call_expr)
        bindings, sources = {}, {}
        storage = self.an.storage
        arg_exprs = storage.arg_exprs(fcfg, call_expr, kind)
        for pname, val, aexpr in zip(params, arg_values, arg_exprs):
            proto = (fcfg.related_variables or {}).get(pname)
            if proto is None:
                raise ValueError(f"call to '{fcfg.function_name}': parameter '{pname}' has no declaration")
            if storage.is_memory_ref(val):
                # (2026-11-27, 4단계) 인자 값이 memory 포인터(객체 안 멤버 등) — memory 파라미터면 그 객체(별칭), 아니면 푼 사본
                ploc0 = getattr(getattr(proto, "typeInfo", None), "dataLocation", None)
                if ploc0 == "memory" and kind != "this" and isinstance(proto, (StructVariable, ArrayVariable)):
                    nb = VariableEnv.copy_single_variable(val)
                    nb.identifier, nb.typeInfo = pname, proto.typeInfo
                    bindings[pname] = nb
                    continue
                val = storage.materialize(val, caller_env or {})
            if isinstance(val, (StructVariable, ArrayVariable, MappingVariable)):
                # (2026-11-26) 인자가 상태변수의 위치인가 — 뿌리가 호출자·callee 가 공유하는 storage 변수
                roots = storage.ref_roots(aexpr, caller_env) if aexpr is not None and caller_env is not None else None
                in_state = bool(roots) and all(r in caller_env and self._is_shared_storage(r, caller_env[r]) for r in roots)
                ploc = getattr(getattr(proto, "typeInfo", None), "dataLocation", None)
                if ploc == "storage" and roots is None and kind != "this" and aexpr is not None and caller_env is not None:
                    # (2026-12-19, KNOWN_ISSUES I101) 호출이 돌려준 참조(`f(pick(0), 5)`)나 삼항식(`f(c ? a : b, 5)`) — 글이 경로가 아닐 뿐 넘기는 것은
                    #   위치다. 예전엔 값의 사본을 넘겨 부른 함수가 쓴 것이 조용히 사라졌다
                    ref, hidden = storage.freeze_ref(pname, proto.typeInfo, aexpr, caller_env)
                    if ref.is_bottom():
                        bindings[pname] = ref
                        continue
                    roots = [r for x in ref.targets for r in storage.ref_roots(x, {**caller_env, **hidden}) or [None]]
                    if roots and all(r in caller_env and self._is_shared_storage(r, caller_env[r]) for r in roots):
                        bindings[pname] = ref
                        bindings.update(hidden)
                        continue
                if ploc == "storage" and in_state and kind != "this":
                    # storage 파라미터 = 호출자 인자의 위치(index 는 호출 시점 값). callee 의 쓰기가 상태변수에 바로 간다 — 되쓰기 없음
                    ref, hidden = storage.freeze_ref(pname, proto.typeInfo, aexpr, caller_env)
                    bindings[pname] = ref
                    bindings.update(hidden)
                    continue
                if ploc == "memory" and kind != "this" and isinstance(val, (StructVariable, ArrayVariable)):
                    # (2026-11-27, 4단계) memory 파라미터 = 인자가 가리키는 같은 memory 객체(별칭) — 복사·되쓰기 없음.
                    #   인자가 memory 객체가 아니면(상태변수·calldata·새 값) 호출 지점에 새 객체(복사 의미)
                    ptr = self.eval.memory_pointer(aexpr, caller_env) if (aexpr is not None and caller_env is not None) else None
                    if ptr is None:
                        ptr = storage.alloc(bindings, f"arg:{fcfg.function_name}:{pname}@{id(call_expr):x}",
                                            val, proto.typeInfo, pname)
                    nb = VariableEnv.copy_single_variable(ptr)
                    nb.identifier, nb.typeInfo = pname, proto.typeInfo
                    bindings[pname] = nb
                    continue
                b = VariableEnv.copy_single_variable(val)
                b.identifier = pname
                # 되쓰기(참조 의미)는 memory → memory 만. 예전의 '별도 칸(타깃 자신의 storage 파라미터)' 은 지웠다 — 대상 함수 자신의 storage 참조
                #   파라미터는 미지원이라(DECISIONS 27-73) 그것을 넘기면 쓰는 것이고 engine_api 가 해석 전에 StorageParamUnbound 로 멈춘다(2026-12-26).
                #   상태변수를 memory·calldata 파라미터로 넘기면 사본이다(callee 가 바꿔도 상태변수는 그대로).
                if kind != "this" and not in_state:
                    if ploc == "storage" and aexpr is not None and caller_env is not None and self.eval.moved(aexpr) is not None:
                        val = self.eval.live_place(aexpr, caller_env)       # (C-43) 위치를 넘긴다 — 나중 인자가 바꾼 값을 본다
                        b = VariableEnv.copy_single_variable(val)
                        b.identifier = pname
                    sources[pname] = val
            elif isinstance(proto, (StructVariable, ArrayVariable, MappingVariable)):
                raise ValueError(f"call to '{fcfg.function_name}': argument for composite parameter '{pname}' "
                                 f"is not a composite value ({type(val).__name__})")
            else:
                b = VariableEnv.copy_single_variable(proto)
                if isinstance(val, Variables):
                    val = val.value
                # (Phase 4b) 인자 → 파라미터 타입 암묵 변환
                b.value = coerce_to_declared(VariableEnv._copy_value(val), getattr(proto, "typeInfo", None),
                                             f"argument for '{pname}' of '{fcfg.function_name}'")
            bindings[pname] = b
        # (2026-10-22) 이 호출의 식 — callee 상태 캡처 키(호출 지점 노드 안의 몇 번째 호출인가)에 쓴다.
        #   같은 노드에서 같은 함수를 두 번 부르면(`half(a) + half(a + 1)`) 예전 키 (노드, 함수) 가 겹쳐 앞 호출이 사라졌다.
        self._pending_call_expr = call_expr
        # (2026-10-23) 호출자 선택자 ↔ 파라미터 대응 — 호출자 프레임에서 계산 (Storage.callee_aliases)
        self._pending_aliases = self.an.storage.callee_aliases(fcfg, call_expr, kind)
        writes_before = getattr(self.an, "memory_bytes_writes", 0)
        out = self.interpret_function_cfg(fcfg, caller_env, param_bindings=bindings, param_sources=sources,
                                          frame_kind=kind)
        if kind != "this" and caller_env is not None and getattr(self.an, "memory_bytes_writes", 0) != writes_before and \
                any(self._may_hold_caller_bytes(v) for v in bindings.values()):
            # (2026-11-30) callee 가 memory bytes 원소를 썼다 — 인자로 넘긴 버퍼일 수 있으니 호출자의 memory bytes·string 도 ⊤
            self.up.havoc_memory_bytes(caller_env)
        return out

    @staticmethod
    def _may_hold_caller_bytes(v) -> bool:
        """(2026-12-17, C-43) 이 파라미터로 호출자의 memory bytes·string 에 닿을 수 있는가 — memory 참조(그 객체 안의 bytes 포함)나 memory 의 bytes·string
        자신. 값 타입·calldata·storage 로는 닿지 않는다. `toString(uint256)` 이 자기 버퍼에 쓴 것 때문에 호출자의 글이 모름이 되지 않게."""
        t = getattr(v, "typeInfo", None)
        if isinstance(v, StorageRef):
            return bool(getattr(v, "memory", False))
        if getattr(t, "dataLocation", None) in ("calldata", "storage"):
            return False
        return isinstance(v, (StructVariable, ArrayVariable)) or getattr(t, "elementaryTypeName", None) in ("bytes", "string")

    def interpret_function_cfg(self, fcfg: FunctionCFG, caller_env: dict[str, Variables] | None = None,
                               param_bindings: dict | None = None, param_sources: dict | None = None,
                               frame_kind: str | None = None):
        fcfg = self._composed_callee(fcfg)   # (Phase 4, D6) modifier 합성본
        an = self.an
        _old_func = an.current_target_function
        _old_fcfg = an.current_target_function_cfg
        _old_record_enabled = self._record_enabled
        # ★ N4/S1. 호출 지점을 **진입 시점에** 로컬로 받아둔다 — callee 해석이
        #   `self._call_site_node` 를 자기 노드로 덮으므로, 중첩 호출에서도 각 프레임이
        #   자기 호출 지점을 유지한다.
        _call_site_node = getattr(self, "_call_site_node", None)
        _call_expr = getattr(self, "_pending_call_expr", None)
        self._pending_call_expr = None
        _aliases = getattr(self, "_pending_aliases", None) or {}
        self._pending_aliases = None

        an.current_target_function = fcfg.function_name
        an.current_target_function_cfg = fcfg
        self._record_enabled = False
        an._seen_stmt_ids.clear()

        # caller의 ireturn_registry를 callee에 전파 (sub-function에서도 IReturn 적용)
        _saved_ireturn = dict(fcfg.ireturn_registry)
        if _old_fcfg and _old_fcfg.ireturn_registry:
            for key, val in _old_fcfg.ireturn_registry.items():
                fcfg.ireturn_registry.setdefault(key, val)

        _saved_node_vars = self._reset_node_vars(fcfg)
        _iq_path = getattr(self, "_iq_path", None)
        if _iq_path is not None:
            _iq_path.append((getattr(_call_site_node, "_iq_node", None), getattr(_call_expr, "_iq_site", None),
                             getattr(fcfg, "_iq_fn", None)))
        an.storage.push_frame(fcfg.function_name, _aliases)
        self._call_stack().append(self._func_key(fcfg))
        capturing = bool(getattr(an, "_capture_debug_fcfg", False)) and bool(self._capture_stack)
        if capturing:
            self._capture_stack.append({})               # (C-42) 이 호출 안에서 일어난 호출들
            self._trace_stack.append([])
        _saved_scope, self.eval._scope = self.eval._scope, None     # (C-43) callee 의 문장은 자기 Scope 를 연다
        _outer_log = self._write_log
        self._write_log = set() if _outer_log is not None else None
        # ★ (Phase 1a) 해석 중 예외가 나도 callee 노드·컨텍스트·플래그를 반드시 복원한다.
        #   예전엔 복원이 정상 경로에만 있어서, 예외 한 번이면 `_record_enabled=False` 와
        #   callee 컨텍스트가 남아 이후 기록·During 검증이 조용히 꺼졌다.
        try:
            return self._interpret_callee_body(fcfg, caller_env, _call_site_node, param_bindings, param_sources,
                                               _call_expr, frame_kind)
        finally:
            self.eval._scope = _saved_scope
            if _outer_log is not None:                   # (C-43) callee 의 지역변수 쓰기는 호출자의 기록에 남기지 않는다
                _outer_log |= {n for n in self._write_log or () if not n.startswith(LOCAL)}
            self._write_log = _outer_log
            if capturing:
                self._capture_stack.pop()
                self._trace_stack.pop()
            self._call_stack().pop()
            if _iq_path is not None:
                _iq_path.pop()
            an.storage.pop_frame()
            for blk, saved_vars in _saved_node_vars.items():
                blk.variables = saved_vars
                blk.in_variables = None       # live callee 는 구성 결과로 되돌린다(IN 은 캡처본에만)
            an.current_target_function = _old_func
            an.current_target_function_cfg = _old_fcfg
            fcfg.ireturn_registry = _saved_ireturn
            self._record_enabled = _old_record_enabled
            # (2026-10-22) 호출 지점 복원 — callee 해석이 자기 노드로 덮어 둔 채 돌아오면, 같은 caller 문장의
            #   **다음** 호출(`half(a) + half(a + 1)` 의 두 번째)이 callee 의 마지막 노드를 호출 지점으로 잡았다.
            self._call_site_node = _call_site_node

    def _interpret_callee_body(self, fcfg: FunctionCFG, caller_env, _call_site_node,
                               param_bindings=None, param_sources=None, _call_expr=None, frame_kind=None):
        """interpret_function_cfg 의 본체(진입 env 구성 → worklist → exit 처리 → caller 되쓰기).
        노드/컨텍스트 복원은 호출자(interpret_function_cfg)의 finally 가 맡는다."""
        an = self.an
        # (2026-10-23) 진입 환경은 ENTRY 에 둔다. 예전엔 ENTRY 의 후속 노드에 두어 ENTRY 가 빈 채였고, 빈 본문 함수
        #   (ENTRY → EXIT)는 `_force_join_before_exit` 가 유일한 정상 종료 선행인 ENTRY 를 "도달 불가"로 보고 EXIT 를 ⊥ 로 만들었다
        #   → 호출자의 상태변수가 전부 ⊥ (47_H_02·78_H_02).
        start_block = fcfg.get_entry_node()

        # callee env 초기화: callee 자체 정의(파라미터, 로컬) 기반
        start_block.variables = VariableEnv.copy_variables(fcfg.related_variables)

        # caller env의 state variable / global을 callee에 공유 (같은 storage)
        # - callee에 이미 있는 key도 caller 값으로 덮어씀 (단, 파라미터는 제외)
        #
        # ★ F36. 공유 대상을 **state 변수 + global 로 한정**한다.
        #   예전 코드는 `if k in param_names: continue` 하나만 걸러 **caller 의 지역변수까지
        #   전부** callee 에 밀어넣었다. 주석은 원래부터 "state variable / global" 이라고
        #   써 있었으니(Guardian 46c497e, 2026-04-02) **의도는 처음부터 이것이었고 필터만
        #   구현되지 않았다.**
        #
        #   왜 "덮어쓰기" 자체는 필요한가: callee 의 `related_variables` 에는 이미 state
        #   변수가 들어 있지만 그것은 **선언 시점 스냅샷**이다. caller 가 `balance -= amount`
        #   를 한 뒤 callee 를 부르면 callee 는 낡은 `balance` 를 본다 — Solidity 에서
        #   state 변수는 caller/callee 가 같은 storage 이므로 오류다. 그래서 46c497e 가
        #   "없는 것만 채우기" → "덮어쓰기" 로 바꿨다.
        #
        #   그런데 지역변수까지 넘기면 **이름이 겹칠 때 callee 의 값을 덮어쓰고**, 복귀 시
        #   write-back 이 그 값을 caller 에 되써서 caller 가 오염된다. 실측:
        #     `PRBMathSD59x18.powu` 의 `uint256 absX = uint256(abs(x));` 한 줄이
        #     **파라미터 `y` 를 ⊥ 로 만들었다**(`y` 는 그 줄에 등장조차 하지 않는다).
        #     함수 ENTRY 노드까지 오염되고, 이어서 루프 조건의 양쪽 분기가 도달불가로
        #     판정되어 `for_exit` env 가 `{}` 가 되고 뒤 문장이 "미선언" 으로 터졌다.
        #
        #   판정 기준은 `Variables.scope` 가 이미 제공한다(실측 분포):
        #     scope='state' → state 변수·상수  · scope=None + 이름에 '.' → block/msg/tx 전역
        #     scope='local' → 지역변수·파라미터·named return  ← 공유 금지
        if caller_env is not None:
            _heap = an.storage.HEAP + an.storage.REF_SEP
            own = self._own_names(fcfg)
            for k, v in caller_env.items():
                if not self._is_shared_storage(k, v) and not k.startswith(_heap):   # (2026-11-27) heap = 같은 memory
                    continue
                if "." not in k and not k.startswith(_heap):
                    # (2026-12-18 사용자 승인, KNOWN_ISSUES I78) 이름이 아니라 **상태변수**로 잇는다 — 부른 쪽에서 가려져 보관 키에 있으면 그것이
                    #   상태변수이고, 이름 그대로의 칸은 부른 라이브러리 자신의 상수다. 예전엔 보관 키를 그대로 넘겨, 끝날 때 되돌린 값이
                    #   부른 쪽의 같은 이름(지역변수·파라미터)을 덮었다.
                    if self.SHADOW_SEP not in k and self._state_place(caller_env, k) != k:
                        continue
                    k = k.split(self.SHADOW_SEP, 1)[0]
                if k in own:
                    # (2026-12-03 사용자 승인) 파라미터 이름이 상태변수를 가린다 — 이름으로는 못 쓰지만 storage 는 같다. 보관 키에 두어
                    #   storage 참조(상태변수 뿌리)가 찾고, 함수 종료 때 _restore_all_shadows 가 이름으로 되돌려 호출자에게 되쓴다.
                    #   (2026-12-18) 라이브러리의 이름 있는 반환과 상수도 같다
                    start_block.variables[k + self.SHADOW_SEP + "state"] = VariableEnv.copy_single_variable(v)
                    continue
                start_block.variables[k] = VariableEnv.copy_single_variable(v)

        # (2026-11-16) `this.f()` 는 메시지 호출 — callee 프레임의 호출 컨텍스트가 바뀐다.
        #   msg.sender = 현재 컨트랙트(THIS_ADDRESS), msg.value = 0 (`{value: …}` 옵션은 미지원).
        #   예전엔 호출자의 msg.sender 를 그대로 넘겨 `require(msg.sender == address(this))` 가 거짓 → EXIT ⊥ (unsound).
        if frame_kind == "this":
            _ms = start_block.variables.get("msg.sender")
            if _ms is not None:
                _ms = VariableEnv.copy_single_variable(_ms)
                _ms.value = an.addr_mgr.make_symbolic_address(THIS_ADDRESS, "this")
                start_block.variables["msg.sender"] = _ms
            _mv = start_block.variables.get("msg.value")
            if _mv is not None:
                _mv = VariableEnv.copy_single_variable(_mv)
                _mv.value = UnsignedIntegerInterval(0, 0, 256) if self._call_value is None else \
                    coerce_to_declared(getattr(self._call_value, "value", self._call_value), getattr(_mv, "typeInfo", None), "msg.value")
                start_block.variables["msg.value"] = _mv

        # (Phase 4) 인자 바인딩 — invoke_callee 가 만든 새 파라미터 객체
        for pname, b in (param_bindings or {}).items():
            start_block.variables[pname] = b
        self._memoryize_frame(start_block.variables, fcfg, f"@{id(_call_expr):x}")
        # (2026-10-23) 이 함수 프레임의 선택자 셀은 이 호출에서 새로 묶인다 — 이전 호출(같은 함수)이 남긴 셀을 쓰지 않는다
        an.storage.purge_scope(start_block.variables, fcfg.function_name)

        _value, self._call_value = self._call_value, None        # 이 안의 호출은 자기 것을 쓴다
        try:
            return_values = self._run_worklist(fcfg, start_block)
        finally:
            self._call_value = _value

        self._force_join_before_exit(fcfg)
        _named = self._named_return_values(fcfg)

        # exit env를 node 복원 전에 캡처
        _exit_env = VariableEnv.copy_variables(fcfg.get_exit_node().variables) if caller_env is not None else None
        if _exit_env is not None:
            # (2026-12-18, I78) 가린 상태변수를 되돌리는 것은 부른 쪽에 되쓸 사본에서만 — 출구 자신에는 이 함수의 이름(이름 있는 반환·파라미터)이 남는다
            _hidden_state = {k.split(self.SHADOW_SEP, 1)[0] for k in _exit_env if self.SHADOW_SEP in k}
            self._restore_all_shadows(_exit_env)
            # (2026-10-23) callee 프레임의 선택자(파라미터·지역변수)는 복귀하면 사라진다 — 바인딩만 버린다(쓰기 효과는 남는다)
            an.storage.purge_scope(_exit_env, fcfg.function_name)

        # (Phase 4) 복합 타입 인자의 참조 의미 — callee 가 바꾼 내용을 caller 의 원래 객체에 되쓴다.
        #   exit 가 ⊥(항상 revert)면 이후 caller 경로는 도달 불가이므로 되쓰지 않는다.
        _exit_vars = fcfg.get_exit_node().variables or {}
        if param_sources and _exit_vars and not self._is_bottom_env(_exit_vars):
            for pname, src in param_sources.items():
                final = _exit_vars.get(pname)
                if final is None:
                    continue
                if isinstance(src, StructVariable) and isinstance(final, StructVariable):
                    src.members = VariableEnv.copy_variables(final.members)
                elif isinstance(src, (ArrayVariable, MappingVariable)) and type(src) is type(final):
                    VariableEnv.adopt_storage(src, final)

        # ★ N4/S1. restore 로 baseline 이 복원되기 **전에** callee 노드 상태를 떠낸다.
        #   아래 restore 루프가 `_reset_node_vars` 의 백업(= 선언 시점 스냅샷)으로 되돌려
        #   놓으므로, 이 지점을 놓치면 이 호출의 계산 결과는 **어디에도 남지 않는다**.
        #   (실측: 같은 callee 를 4회 호출해도 복귀 후 상태가 4회 모두 동일 = 전부 baseline)
        if getattr(an, "_capture_debug_fcfg", False):
            self._capture_callee_states(fcfg, _call_site_node, _call_expr)

        # callee의 exit env를 caller에 반영 (state variable 변경 전파)
        # callee 파라미터가 caller의 동명 변수를 오염시키지 않도록 제외
        # ★ F36. 진입 쪽과 **대칭으로** state 변수 + global 만 되쓴다.
        #   되쓰기의 목적은 "callee 가 바꾼 storage 를 caller 에 반영" 이므로 지역변수는
        #   애초에 대상이 아니다. 필터가 없으면 callee 안에서 ⊥ 이 된 동명 지역변수가
        #   caller 를 오염시킨다(위 진입 쪽 주석의 `powu`/`abs` 사례).
        _ret = self._extract_return_value(fcfg, return_values, _named)
        if caller_env is not None and _exit_env is not None:
            # (2026-11-27, 4단계) memory heap 객체 — callee 가 바꾸거나 새로 만든 객체를 호출자도 본다(같은 memory)
            # (2026-12-12 사용자 승인, DECISIONS D2-44) 단, callee 가 새로 만든 객체는 복귀 뒤 호출자가 닿을 수 있는 것만 넘긴다 —
            #   반환값, 또는 호출 전부터 있던 객체(인자로 넘긴 memory 객체 등)에서 포인터를 따라 닿는 것. 닿지 않는 객체(callee 지역
            #   memory 변수만 가리키던 것)는 복귀와 함께 죽는다. 예전엔 그것까지 넘겨서, 같은 callee 를 다시 부르면 같은 할당 지점에
            #   이전 호출의 객체가 남아 있어 새 객체가 다중 객체(weak)가 됐다 — ve.merge 두 번째 `_checkpoint` 의 `u_new.ts = block.timestamp`
            #   가 0 과 합쳐져 [0, ts] (forge 실측 ts, temp/test_callee_heap.py).
            _heap = self.an.storage.HEAP + self.an.storage.REF_SEP
            _marks = tuple(self.an.storage.REF_SEP + m for m in (self.an.storage.MULTI, self.an.storage.SHARED))
            _pre = {k for k in caller_env if k.startswith(_heap) and not k.endswith(_marks)}
            _live = self._heap_live_keys([_ret, return_values] + [_exit_env[k] for k in _pre if k in _exit_env], _exit_env)
            for k, v in _exit_env.items():
                if k.startswith(_heap):
                    _base = next((k[:-len(m)] for m in _marks if k.endswith(m)), k)
                    if _base in _pre or _base in _live:
                        caller_env[k] = v
            _callee_params = set(getattr(fcfg, 'parameters', []))
            for k, v in _exit_env.items():
                # (2026-12-03) 파라미터 이름이라도 함수 종료 때 되돌린 상태변수(파라미터에 가려졌던 것, `이름␟state`)면 되쓴다 — 거르는 것은
                #   파라미터 바인딩(scope local) 자신이다(아래 공유 storage 판정이 거른다)
                if k in _callee_params and not self._is_shared_storage(k, v):
                    continue
                if not self._is_shared_storage(k, v):
                    continue
                # (2026-11-16) `this.f()` 프레임의 msg.* 는 callee 의 것 — 호출자 컨텍스트에 되쓰지 않는다
                if frame_kind == "this" and k.startswith("msg."):
                    continue
                place = k
                if "." not in k:
                    if k in own and k not in _hidden_state:
                        continue                            # 라이브러리 자신의 상수 — 부른 쪽의 것이 아니다
                    place = self._state_place(caller_env, k) or k
                if place in caller_env:
                    cv = caller_env[place]
                    if isinstance(v, (MappingVariable, ArrayVariable)) and type(cv) is type(v):
                        VariableEnv.adopt_storage(cv, v)
                    elif isinstance(v, StructVariable) and isinstance(cv, StructVariable):
                        cv.members = v.members
                    elif isinstance(v, EnumVariable) and isinstance(cv, EnumVariable):
                        cv.value = v.value
                        cv.valueIndex = v.valueIndex
                    elif hasattr(cv, "value"):
                        cv.value = v.value
                    else:
                        caller_env[place] = v
                elif isinstance(v, (MappingVariable, ArrayVariable)):
                    caller_env[k] = v

        # (2026-11-27) callee 의 출구에 어떤 경로도 닿지 않으면(전부 revert) 이 호출 뒤 caller 경로도 도달하지 않는다.
        #   반환값이 없으므로(None) 그 값을 쓰는 문장은 ⊥ 경로에서 아무것도 하지 않는다(Update 튜플 대입 등).
        if caller_env is not None and ((_exit_vars and self._is_bottom_env(_exit_vars))
                                       or (not _exit_vars and not return_values)):
            self._set_bottom_env(caller_env)

        # (D2-44) 되쓰기 전에 구해 둔 값.
        return _ret

    def _heap_live_keys(self, roots, env) -> set:
        """(2026-12-12, DECISIONS D2-44) roots(값·리스트) 에서 memory 포인터를 따라 닿는 heap 객체 키(env 안의 것). 포인터 대상 식은
        뿌리 이름(heap 키)까지 거슬러 그 객체 전체를 산 것으로 본다."""
        st = self.an.storage
        live, seen, stack = set(), set(), list(roots)
        while stack:
            v = stack.pop()
            if v is None or id(v) in seen:
                continue
            seen.add(id(v))
            if isinstance(v, (list, tuple)):
                stack.extend(v)
                continue
            if st.is_memory_ref(v):
                for t in (v.targets or []):
                    for e in (getattr(t, "elements", None) or [t]):           # RefChoice = 후보 여럿
                        while getattr(e, "base", None) is not None:
                            e = e.base
                        hk = getattr(e, "identifier", None)
                        if hk and hk in env and hk not in live:
                            live.add(hk)
                            stack.append(env[hk])
                continue
            if isinstance(v, StructVariable):
                stack.extend((v.members or {}).values())
            elif isinstance(v, ArrayVariable):
                stack.extend((v.elements or {}).values())
                stack.extend((getattr(v, "sym_cells", None) or {}).values())
                if getattr(v, "summary", None) is not None:
                    stack.append(v.summary)
        return live

    # =================================================================
    #  interpret_function_cfg_for_debug (Case A: debug batch flush용)
    #  - ContractAnalyzer.flush에서 호출
    #  - 기록 활성화, assign_env/entry_env 갱신, annotation 처리
    # =================================================================
    def interpret_function_cfg_for_debug(self, fcfg: FunctionCFG, caller_env: dict[str, Variables] | None = None):
        """디버깅 입력 1회 해석.

        ★ (리팩터링 Phase 1a, REFACTOR_PLAN.md) 실행 격리: live fcfg 를 직접 해석하지 않고
          **실행용 사본(run)** 을 만들어 그 위에서 해석한다. live CFG 는 구성 결과로서 불변으로 남고,
          계산된 states 는 사본에만 남는다 → 노드 reset/restore 가 필요 없고, 이전 회차의
          before_envs / return_vals / ireturn_registry 가 다음 회차에 새지 않는다.
          사본은 그대로 freeze 결과가 된다(예전의 해석 후 pickle 과 같은 비용).
        """
        import pickle as _pickle
        an = self.an; rec = self.rec
        _old_func = an.current_target_function
        _old_fcfg = an.current_target_function_cfg
        _old_record_enabled = self._record_enabled

        # 실행용 사본 — debug 지시자가 패치한 related_variables·ireturn_registry 를 그대로 싣는다.
        run = _pickle.loads(_pickle.dumps(fcfg))
        # 줄 좌표(sa.line_info 의 cfg_nodes)는 live 노드 identity 로 기록돼 있다 → 원본 참조를 단다.
        run._live_origin = fcfg
        self._composed_cache = {}            # (Phase 4) callee modifier 합성본 — 실행마다 새로
        self._compose_modifiers(run)         # (Phase 4, D6) modifier 를 실행 사본 위에서 합성
        # @IReturn 지시자는 이번 회차 입력이다 → 사본으로 넘긴 뒤 live 에서 비운다(다음 회차 누수 방지).
        fcfg.ireturn_registry = {}
        # 이전 해석 흔적 제거: 노드 env·before_envs·return_vals 는 이번 실행이 새로 만든다.
        for blk in run.graph.nodes:
            blk.variables = {}
            blk.in_variables = None
            blk.before_envs = {}
            blk.return_vals = {}
            for st in blk.statements:
                ln = getattr(st, "src_line", None)
                if ln is not None and ln in an.analysis_per_line:
                    an.analysis_per_line[ln].clear()

        # (2026-11-20) 타깃 = 바닥 프레임 — 호출 지점이 없다. worklist 가 노드마다 덮어쓰는 `_call_site_node` 가
        #   해석이 끝난 뒤에도 남아, 다음 회차의 프레임 밖 호출이 이전 회차의 노드를 호출 지점으로 잡았다.
        self._call_site_node = None
        # (v23 IReturn, 설계 3 절 4) 실행 때 찾기 표 — 칸 도출이 대상 CFG 에 실은 것(사본이 그대로 옮김). 문맥 사슬은 내부 호출로 들어갈 때마다
        #   (호출 지점 노드 번호, 호출식 번호, callee 번호)를 쌓는다. 입력(registry)은 대상의 것 하나를 쓴다(callee 의 이름도 시작 식이다).
        self._iq_table = getattr(run, "_v23_ireturn_table", None)
        self._iq_path = []
        self._iq_registry = run.ireturn_registry
        # (2026-12-23 검증 요청) 두 방향 셈 — 실행이 평가한 표 지점(_iq_seen)과 IReturn 으로 물은 지점(_iq_asked). 끝에 iq_check 로 남긴다
        self._iq_seen = set() if self._iq_table is not None else None
        self._iq_asked = set() if self._iq_table is not None else None
        self.iq_check = None                    # 앞 실행의 셈이 남아 헛통과하지 않게
        try:
            an.current_target_function = run.function_name
            an.current_target_function_cfg = run
            self._record_enabled = True
            an._seen_stmt_ids.clear()
            # ★ N4/S1. 이번 해석에서 떠낼 callee 상태를 새로 모은다(이전 회차 잔류 방지).
            #   역색인도 무효화 — 의존성이 추가됐을 수 있다.
            an._frozen_callee_states = {}
            an._callee_recaptured = 0
            an._cond_fixed = set()
            an._order_unknown = set()
            self._capture_stack = [an._frozen_callee_states]
            an._call_trace = []
            self._trace_stack = [an._call_trace]
            an._fcfg_owner_index = None

            # debug-patched related_variables로 assign_env / entry_env 갱신
            run.assign_env = VariableEnv.copy_variables(run.related_variables)
            run.entry_env = VariableEnv.copy_variables(run.related_variables)

            start_block = run.get_entry_node()     # (2026-10-23) 진입 환경 = ENTRY (_interpret_callee_body 주석 참조)

            start_block.variables = VariableEnv.copy_variables(run.related_variables)

            if caller_env is not None:
                for k, v in caller_env.items():
                    if k not in start_block.variables:
                        start_block.variables[k] = VariableEnv.copy_single_variable(v)

            # (2026-11-27, 4단계) 타깃의 memory 파라미터·named return = 서로 다른 heap 객체(결정 7 의 가정)
            self._memoryize_frame(start_block.variables, run, ":target")

            # (2026-12-26 사용자 결정 — LOG_impl I-2026-12-24-218 이어서 190, 승인된 코어 고침) 타깃 storage 파라미터의 위치 입력 묶기를 지웠다 —
            #   대상 함수 자신의 storage 참조 파라미터를 쓰면 engine_api 가 해석 전에 멈추므로(StorageParamUnbound) 여기까지 오는 것은 쓰지 않는 파라미터뿐이다.

            an.storage.open_params = {p: v.typeInfo for p in (run.parameters or []) for v in [start_block.variables.get(p)]
                                      if v is not None and not isinstance(v, StorageRef) and getattr(v.typeInfo, "dataLocation", None) == "storage"}
            self._call_frames = [self._func_key(run)]     # (2026-10-23) 재귀 감지 — 타깃 함수가 바닥 프레임
            try:
                return_values = self._run_worklist(run, start_block)
            finally:
                self._call_frames = []

            self._force_join_before_exit(run)
            self._restore_all_shadows(run.get_exit_node().variables)   # (Phase 3b, D8)
            _named = self._named_return_values(run)
            self._classify_unvisited(run)                               # (Phase 3c, D2)

            # ═══ Post Annotation 처리 ═══
            self._process_post_annotations(run)

            # engine_api(IQDebug): 계산된 states 를 가진 사본을 freeze 결과로 넘긴다.
            if getattr(an, "_capture_debug_fcfg", False):
                an._frozen_debug_fcfg = run
        finally:
            self._capture_stack, self._trace_stack = [], []
            self._call_site_node = None
            if self._iq_table is not None:
                # unasked = 평가했지만 IReturn 으로 묻지 않은 표 지점(0 이어야 한다 — StartFlow 와 해석기의 판정 어긋남),
                # unseen = 한 번도 평가하지 않은 표 지점(죽은 코드·늘 앞에서 되돌림이면 0 이 아닐 수 있다 — 따로 센다)
                self.iq_check = {"table": len(self._iq_table), "asked": len(self._iq_asked),
                                 "keys": sorted(self._iq_table.values(), key=repr),
                                 # missing = IReturn 으로 물었는데 표에 없는 지점(첫 방향 — 조회가 오류로 멈추므로 보통 하나)
                                 "missing": sorted((s for s in self._iq_asked if s not in self._iq_table), key=repr),
                                 "unasked": sorted(((s, self._iq_table[s]) for s in self._iq_seen - self._iq_asked), key=repr),
                                 "unseen": sorted(((s, self._iq_table[s]) for s in set(self._iq_table) - self._iq_seen), key=repr),
                                 # (2026-12-23 검증 25 절 (2)) 칸 도출의 열쇠 안 IReturn — 출처 판정과 옛 글 찾기의 견주기
                                 #   idxir_mismatch = 있음/없음 판정이 다른 칸(0 이어야 한다), idxir_diff = 모음만 다른 칸(중첩 안쪽 키 등)
                                 "idxir_mismatch": [x for x in (getattr(run, "_v23_idxir_cmp", None) or []) if x["decision"]],
                                 "idxir_diff": [x for x in (getattr(run, "_v23_idxir_cmp", None) or []) if not x["decision"]]}
            self._iq_table, self._iq_path, self._iq_registry = None, None, None   # (v23 IReturn) 이 실행 밖으로 표가 새지 않게
            self._iq_seen, self._iq_asked = None, None
            an.current_target_function = _old_func
            an.current_target_function_cfg = _old_fcfg
            self._record_enabled = _old_record_enabled

        # 반환값 (기록 포함)
        self._record_enabled = True
        try:
            return self._extract_return_value(run, return_values, _named, log_implicit=True)
        finally:
            self._record_enabled = _old_record_enabled

    # =================================================================
    #  공통 헬퍼
    # =================================================================
    # ── N4/S1. callee 상태 보존 ─────────────────────────────────────────
    def _fcfg_owner(self, fcfg) -> tuple:
        """`fcfg` 가 속한 (컨트랙트명, 함수명).

        (2026-10-23) 등록 시점에 `ContractCFG/LibraryCFG.add_function_cfg` 가 단 `owner_contract` 를 읽는다.
          예전엔 `contract_cfgs` 를 훑어 **객체 identity 역색인**을 만들었는데, 의존성 pkl 은 컨트랙트마다 따로 저장돼
          부모(`parent_cfgs`)·using 라이브러리 CFG 가 **사본으로 중복** 로드되므로, 그 사본으로 실행되는 callee 는
          색인에 없어 조용히 (None, 함수명) 이 됐다(callee Step Into 누락, library 안 using-for 조회 실패 — 31_H_01).
        """
        fcfg = getattr(fcfg, "_live_origin", fcfg)
        owner = getattr(fcfg, "owner_contract", None)
        if owner is None:
            raise ValueError(f"function '{getattr(fcfg, 'function_name', '?')}' has no owner_contract "
                             f"(의존성 pkl 이 2026-10-23 이전 빌드 — build_project_deps 로 다시 빌드)")
        return owner, fcfg.function_name

    def _trace_call(self, e, env) -> None:
        """(2026-12-17 사용자 결정, DECISIONS C-44·C-45) 실행이 끝난 호출을 이 프레임의 목록에 남긴다 — 기록을 켠 한 번의 실행에서만(callee 기록과 같다).
        화면의 호출 목록은 이 순서다. 외부 호출은 들어갈 수 없는 항목으로 제자리에 놓인다."""
        node = self._call_site_node
        if not getattr(self.an, "_capture_debug_fcfg", False) or not self._trace_stack or node is None:
            return
        k = self._call_ordinal(node, e, missing=None)
        if k is not None:
            sk = self._skipped_call
            label = sk[1:] if sk is not None and sk[0] is e else self.eval.external_label(e, env)
            self._trace_stack[-1].append((getattr(node, "uid", None) or "?", k, label))

    @staticmethod
    def _call_ordinal(site, call_expr, missing="raise"):
        """호출 지점 노드 안에서 `call_expr` 가 몇 번째 호출 식인가(전위 순회, 0부터). pickle 사본 사이에서도 같은 값이라
        실행 회차가 달라도 안정적이다. 노드에서 찾지 못하면 오류 — 캡처 키가 엉뚱한 호출에 붙는 것을 막는다(missing=None 이면 None)."""
        calls: list = []
        seen: set = set()

        def walk(e):
            if isinstance(e, (list, tuple)):
                for x in e:
                    walk(x)
                return
            if isinstance(e, dict):
                for x in e.values():
                    walk(x)
                return
            if not isinstance(e, Expression) or id(e) in seen:
                return
            seen.add(id(e))
            if getattr(e, "function", None) is not None:
                calls.append(e)
            for k, v in vars(e).items():
                if k != "_se_orig" and isinstance(v, (Expression, list, tuple, dict)):
                    walk(v)

        # (2026-12-03) 부수효과 정리로 만든 사본이면 원래 식으로 — 순번은 노드의 원래 문장 기준(SideEffects._derive)
        from Interpreter.Semantics.SideEffects import origin_of
        call_expr = origin_of(call_expr)
        for st in getattr(site, "statements", []) or []:
            for v in vars(st).values():
                if isinstance(v, (Expression, list, tuple, dict)):
                    walk(v)
        if getattr(site, "condition_expr", None) is not None:
            walk(site.condition_expr)
        walk(getattr(site, "message_expr", None))
        p = call_expr.__dict__.get("_pid")          # storage 참조를 펼친 사본은 같은 번호를 갖는다(CallOnce.pid)
        for i, c in enumerate(calls):
            if c is call_expr or (p is not None and c.__dict__.get("_pid") == p):
                return i
        if missing is None:
            return None
        raise ValueError(f"callee capture: call expression not found in call-site node '{getattr(site, 'name', '?')}'")

    def _capture_callee_states(self, fcfg, call_site_node, call_expr=None) -> None:
        """callee 노드 상태를 `{노드명: {변수: 직렬화값}}` 으로 떠내 analyzer 에 적재한다.

        ★ fcfg 를 pickle 하지 않는다 — 프론트가 필요한 건 이 dict 뿐이고, 구조(노드·엣지)는
          호출 횟수와 무관하게 한 번만 직렬화하면 된다(`engine_api` 가 live fcfg 에서 읽는다).
          전수 pickle 은 측정상 evaluate 의 2%·1.5MB 였지만 호출 수에 선형으로 늘어난다.

        ★ (2026-12-17 사용자 승인, DECISIONS C-42, KNOWN_ISSUES I49·I52) 기록은 **호출 경로마다** 하나다. 호출한 프레임의 칸에
          자리(호출 노드·순번·callee) → 항목으로 넣고, 항목은 그 안에서 일어난 호출들(`children`)을 갖는 나무다. 예전엔 자리만으로
          키를 잡아 `g(x); g(7);` 안의 `h` 가 마지막 호출의 것 하나만 남았다.
          기록은 확정된 입력에서 한 번만 한다: 루프 밖 문장은 한 번 실행되고, 조건식은 `_execute_cond` 의 한 번, 루프는 `_record_loop` 의
          한 번이다. 정제·가능성 검사·고정점 반복 중에는 꺼져 있다.
          구조(`fcfg`)는 실제로 실행한 그래프다 — 오버로드가 정해지고 modifier 가 합쳐진 것. 루프 탈출 요약도 이 호출의 것을 떠낸다.
        """
        an = self.an
        if len(self._capture_stack) < 2:
            return                          # 대상 함수를 해석하는 중이 아니다
        store, children = self._capture_stack[-2], self._capture_stack[-1]
        cname, fname = self._fcfg_owner(fcfg)
        # (2026-10-22) 노드 식별 = uid (이름은 줄 이동 시 중복될 수 있다) + 노드 안 호출 순번
        site = getattr(call_site_node, "uid", None) or "?"
        ordinal = self._call_ordinal(call_site_node, call_expr) if (call_site_node is not None
                                                                     and call_expr is not None) else 0

        def _flat(env) -> dict[str, str]:
            flat: dict[str, str] = {}
            for k, var in (env or {}).items():
                if self.SHADOW_SEP in k or is_tmp(k) or "\x1etup" in k:      # (Phase 3b) 보관된 바깥 binding · (C-42) 조건의 임시 값 · (I134) 튜플 가림의 숨은 임시 — 내부용
                    continue
                self.rec._flatten_var(var, k, flat)
            return {kk: ("⊥" if vv == "[None,None]" else vv) for kk, vv in flat.items()}

        states: dict[str, dict[str, str]] = {}
        in_states: dict[str, dict[str, str]] = {}
        for n in fcfg.graph.nodes():
            out = _flat(getattr(n, "variables", {}))
            if out:
                states[n.uid] = out
            inn = getattr(n, "in_variables", None)
            if inn is not None:
                in_states[n.uid] = _flat(inn)
        exits = {n.uid: [dict(d, env=None, state=(_flat(d["env"]) if d.get("env") is not None else {})) for d in n.loop_exits]
                 for n in fcfg.graph.nodes() if getattr(n, "loop_exits", None) and n.uid in states}
        run = self._try_run                 # (I76) 모든 되돌림을 잡는 try 의 바깥 호출인가 — 그 안의 되돌림은 부른 함수의 되돌림이 아니다
        caught = run is not None and getattr(call_expr, "_pid", None) == run["pid"] and bool(getattr(run["node"], "catches_all", False))
        entry = {"state": states, "in_state": in_states, "loop_exits": exits, "fcfg": fcfg, "children": children, "c3": None, "caught": caught,
                 "trace": self._trace_stack[-1]}
        seg = (site, ordinal, cname, fname)
        if seg in store:
            an._callee_recaptured = getattr(an, "_callee_recaptured", 0) + 1     # 한 번만 기록한다는 성질의 점검용(시험이 본다)
            del store[seg]
        store[seg] = entry
        # (2026-12-14 사용자 결정 DECISIONS C-37 덧붙임 (1), LOG_impl I-128) callee 상태를 떠내는 자리의 명시적 고리 — 기본 None 이면 아무 일도 하지 않는다.
        #   engine_api 가 evaluate 동안만 C3(require·assert 실패 쪽 MayFail) 계산 함수를 단다. 살아 있는 callee 환경은 이 순간에만 있다.
        hook = getattr(an, "callee_capture_hook", None)
        if hook is not None:
            entry["c3"] = hook(self, fcfg)

    def _reset_node_vars(self, fcfg: FunctionCFG) -> dict:
        """node variables 백업 및 초기화. 백업 dict 반환."""
        an = self.an
        saved = {blk: dict(blk.variables) for blk in fcfg.graph.nodes}
        for blk in fcfg.graph.nodes:
            blk.variables = {}
            blk.in_variables = None
            blk.loop_exits = None               # (C-42) 이번 호출에서 닿지 않은 루프에 앞 호출의 요약이 남지 않게
            for st in blk.statements:
                ln = getattr(st, "src_line", None)
                if ln is not None and ln in an.analysis_per_line:
                    an.analysis_per_line[ln].clear()
        return saved

    # ── (Phase 4, D6) modifier 합성 ─────────────────────────────────────────
    #   구성 시점엔 `fcfg.modifier_invocations = [(이름, [인자 식])]` 만 있다. 디버깅 해석 때 실행 사본 위에서
    #   f() M1 M2 { B }  →  M1( M2( B ) ) 로 그래프를 합성한다:
    #     ENTRY → [Mi 인자 바인딩] → Mi 본문 … `_` 자리에 안쪽(B 또는 안쪽 modifier) … Mi 나머지 → EXIT
    #   안쪽의 정상 종료(EXIT/RETURN 으로 가던 엣지)는 `_` 다음으로, Mi 의 require 실패는 함수 ERROR 로.
    #   modifier 파라미터·지역변수는 `이름$변수` 로 바꿔 함수 쪽 이름과 섞이지 않게 한다.
    def _compose_modifiers(self, fcfg: FunctionCFG) -> None:
        import pickle as _pickle
        invs = list(getattr(fcfg, "modifier_invocations", None) or [])
        if not invs:
            return
        an = self.an
        ccf = an.contract_cfgs.get(an.current_target_contract)
        G = fcfg.graph
        fn_entry, fn_exit = fcfg.get_entry_node(), fcfg.get_exit_node()
        fn_ret, fn_err = fcfg.get_return_exit_node(), fcfg.get_error_exit_node()

        for k_app, (name, args) in enumerate(reversed(invs)):
            if name in an.contract_cfgs:            # 생성자의 기반 생성자 호출 — modifier 아님 (Phase 7)
                continue
            mod = ccf.get_function_cfg(name) if ccf is not None else None
            owner = ccf if mod is not None else None
            if mod is None and ccf is not None:
                owner, mod = an._find_in_ancestors(ccf, name, with_owner=True)
            if mod is None or getattr(mod, "function_type", None) != "modifier":
                raise ValueError(f"modifier '{name}' is not defined")
            params = list(getattr(mod, "parameters", []) or [])
            if len(args) != len(params):
                raise ValueError(f"modifier '{name}': expected {len(params)} arguments, got {len(args)}")

            clone = _pickle.loads(_pickle.dumps(mod))
            CG = clone.graph
            m_entry, m_exit = clone.get_entry_node(), clone.get_exit_node()
            m_ret, m_err = clone.get_return_exit_node(), clone.get_error_exit_node()
            placeholders = [n for n in CG.nodes if n.name.startswith("MOD_PLACEHOLDER")]
            if len(placeholders) != 1:
                raise ValueError(f"modifier '{name}': {len(placeholders)} placeholders '_' — only exactly one is supported")
            ph = placeholders[0]

            # 이름 바꾸기: 파라미터 + modifier 안에서 선언된 지역변수
            local_names = set(params)
            for n in CG.nodes:
                for st in n.statements:
                    if st.statement_type == "variableDeclaration":
                        local_names.add(st.var_name)
            mapping = {v: f"{name}${v}" for v in local_names}
            # (2026-11-30) 탐색이 modifier 본문을 **그 정의 파일의 줄**로 보이게 하는 출처 — 다른 파일(의존성) 부모의 modifier 는
            #   줄 번호가 그 파일 기준이라 타깃 파일 줄과 섞인다(KNOWN_ISSUES I20-9). 노드 단위로 파일을 따라간다.
            m_lines = [x.src_line for x in CG.nodes if (getattr(x, "src_line", None) or 0) > 0]
            origin = {"contract": getattr(owner, "contract_name", None), "name": name,
                      "dependency": bool(getattr(owner, "from_dependency", False)),
                      "start_line": min(m_lines) if m_lines else None, "end_line": max(m_lines) if m_lines else None}
            for n in CG.nodes:
                n.name = f"{name}::{n.name}"
                n.modifier_origin = origin
                n.uid = f"{name}#{k_app}:{n.uid}"     # (2026-10-22) 적용 회차별로 구분되는 결정적 ID
                for st in n.statements:
                    self._rename_in_statement(st, mapping)
                if getattr(n, "condition_expr", None) is not None:
                    self._rename_in_expr(n.condition_expr, mapping)
                if getattr(n, "message_expr", None) is not None:
                    self._rename_in_expr(n.message_expr, mapping)

            # 인자 바인딩 노드: `uint v$gt = <인자 식>` (함수 진입 env 에서 평가된다)
            # 인자는 함수 헤더(modifier 호출 위치)에서 평가된다 → 그 줄로 기록
            hdr_line = self._function_start_line(fcfg)
            bind = CFGNode(f"{name}::ARGS", src_line=hdr_line)
            bind.uid = f"{name}#{k_app}:ARGS"        # 실행마다 새로 만들어지는 노드 — ID 는 결정적으로
            #   헤더의 몇 번째 modifier 호출인가(왼쪽부터 0) — 한 헤더 줄의 ARGS 들을 구별하는 위치(탐색 S2, 2026-11-30)
            bind.modifier_site = {"name": name, "index": len(invs) - 1 - k_app}
            for pname, a in zip(params, args):
                ptype = mod.related_variables[pname].typeInfo
                bind.add_variable_declaration_statement(ptype, mapping[pname], a, hdr_line)

            # 안쪽(현재 함수 몸체) 경계
            (inner_start,) = list(G.successors(fn_entry))
            G.graph.setdefault("body_entries", []).append(inner_start)
            inner_exits = [(u, v) for v in (fn_exit, fn_ret) for u in list(G.predecessors(v)) if not getattr(u, "ends_execution", False)]
            (ph_succ,) = list(CG.successors(ph)) if CG.out_degree(ph) == 1 else (None,)
            if ph_succ is None:
                raise ValueError(f"modifier '{name}': placeholder must have exactly one successor")

            # (2026-12-20 사용자 승인, KNOWN_ISSUES I108) `_` 가 modifier 의 반복문 안이면 지금까지 펼친 것(본문과 안쪽 modifier)은 모두 그 반복문의
            #   본문이다 — 반복문 본문에는 서지 않는다(OPERATION_RULES 2.1). 예전엔 표시가 없어 걸어서는 갈 수 없는 줄에 breakpoint 가 걸렸다
            if ph.is_loop_body:
                for n in G.nodes:
                    if n not in (fn_entry, fn_exit, fn_ret, fn_err):
                        n.is_loop_body = True

            # modifier 노드 편입
            for n in CG.nodes:
                if n in (m_entry, m_exit, m_ret, m_err, ph):
                    continue
                G.add_node(n)
            G.add_node(bind)
            G.remove_edge(fn_entry, inner_start)
            G.add_edge(fn_entry, bind)

            def _map(n):
                if n is m_exit or n is m_ret:
                    return fn_exit
                if n is m_err:
                    return fn_err
                return n
            # (2026-11-30) 몸체가 빈 함수(`function f() internal m {}`, AOC_BEP `__Context_init_unchained`) — 안쪽 시작이 곧 출구다.
            #   `_` 앞은 바로 `_` 다음으로 잇고, 출구로 가는 간선(fn_entry → fn_exit)은 위에서 이미 bind 로 바꿨으니 다시 지우지 않는다
            #   (예전엔 같은 간선을 두 번 지워 NetworkXError).
            empty_body = inner_start is fn_exit or inner_start is fn_ret
            after = _map(ph_succ)
            for u, v, data in list(CG.edges(data=True)):
                if v is ph:
                    G.add_edge(_map(u) if u is not m_entry else bind, after if empty_body else inner_start)
                    continue
                if u is ph:
                    continue
                src = bind if u is m_entry else _map(u)
                G.add_edge(src, _map(v), **data)
            # 안쪽의 정상 종료 → `_` 다음 (`_` 가 modifier 의 마지막이면 곧 함수 종료)
            for u, v in inner_exits:
                if u is bind or u is fn_entry:
                    continue
                G.remove_edge(u, v)
                G.add_edge(u, after)

    def _rename_in_statement(self, st, mapping: dict) -> None:
        if getattr(st, "statement_type", None) == "variableDeclaration" and st.var_name in mapping:
            st.var_name = mapping[st.var_name]
        for attr in ("left", "right", "init_expr", "return_expr", "function_expr", "operand"):
            e = getattr(st, attr, None)
            if e is not None:
                self._rename_in_expr(e, mapping)
        for e in (getattr(st, "arguments", None) or []):
            self._rename_in_expr(e, mapping)

    def _rename_in_expr(self, e, mapping: dict, _seen=None) -> None:
        if _seen is None:
            _seen = set()
        if isinstance(e, (list, tuple)):
            for x in e:
                self._rename_in_expr(x, mapping, _seen)
            return
        if isinstance(e, dict):
            for x in e.values():
                self._rename_in_expr(x, mapping, _seen)
            return
        if not isinstance(e, Expression) or id(e) in _seen:
            return
        _seen.add(id(e))
        if getattr(e, "context", None) == "IdentifierExpContext" and getattr(e, "identifier", None) in mapping:
            e.identifier = mapping[e.identifier]
        for v in vars(e).values():
            if isinstance(v, (Expression, list, tuple, dict)):
                self._rename_in_expr(v, mapping, _seen)

    def _composed_callee(self, fcfg: FunctionCFG) -> FunctionCFG:
        """modifier 가 붙은 callee 의 합성본(실행 1 회 동안 캐시). 원본은 건드리지 않는다."""
        if not getattr(fcfg, "modifier_invocations", None):
            return fcfg
        import pickle as _pickle
        cache = getattr(self, "_composed_cache", None)
        if cache is None:
            cache = self._composed_cache = {}
        hit = cache.get(id(fcfg))
        if hit is None:
            hit = _pickle.loads(_pickle.dumps(fcfg))
            hit._live_origin = fcfg
            self._compose_modifiers(hit)
            cache[id(fcfg)] = hit
        return hit

    def _classify_unvisited(self, fcfg: FunctionCFG) -> None:
        """(Phase 3c, D2) 해석 종료 후 "값이 없는" 노드 정리 — 사용자에게 '평가 안 됨' 이 ⊥ 처럼 보이지 않게.

        - ENTRY 에서 그래프상 경로가 없는 노드(`return`/`revert` 뒤 dead code 등) → 명시적 ⊥ (도달 불가).
        - 경로가 있는데 해석되지 않은 노드 → 해석기 버그이므로 예외(조용히 빈 상태로 내보내지 않는다).
        sink(EXIT/RETURN/ERROR)·ENTRY 는 상태를 따로 다루므로 제외한다.
        """
        G = fcfg.graph
        entry = fcfg.get_entry_node()

        def _sink(n):
            return (getattr(n, "function_exit_node", False) or getattr(n, "return_exit_node", False)
                    or getattr(n, "error_exit_node", False))

        # 도달성은 sink 에서 멈춘다 — sink 는 해석의 종착점이다(그 뒤에 붙은 노드는 해석 대상이 아니다).
        reach, stack = set(), [entry]
        while stack:
            u = stack.pop()
            for v in G.successors(u):
                if v not in reach:
                    reach.add(v)
                    if not _sink(v):
                        stack.append(v)
        for n in G.nodes:
            if n is entry or n.variables or _sink(n):
                continue
            if n in reach:
                raise ValueError(f"interpreter invariant: node '{n.name}' is reachable from ENTRY "
                                 f"but was not interpreted")
            bottom = VariableEnv.copy_variables(fcfg.related_variables)
            self._set_bottom_env(bottom)
            n.variables = bottom

    # ── (Phase 3b, D8) 블록 스코프 ─────────────────────────────────────────
    #   env 는 이름 → Variables 이므로, 블록이 끝나는 노드(분기 join, 루프 exit, 루프 back-edge)에서
    #   "블록에 들어가기 전에 있던 이름" 만 남긴다. 블록 안에서 바깥 이름을 다시 선언(shadowing)한 경우엔
    #   선언 시점에 바깥 binding 을 `name␟shadow@<id>` 키로 보관해 두었다가 여기서 되돌린다.
    SHADOW_SEP = "\x1f"

    def _scope_keys(self, G, anchor) -> set:
        """블록 진입 시점의 이름 집합. anchor = if/else-if cond(그 env = 분기 직전) 또는 루프 join(진입 baseline)."""
        if anchor not in G:
            raise ValueError(f"scope anchor '{anchor.name}' is not in the CFG (stale structure after edit)")
        if getattr(anchor, "fixpoint_evaluation_node", False):
            base = getattr(anchor, "join_baseline_env", None)
            if base is None:
                raise ValueError(f"loop scope anchor '{anchor.name}' has no entry baseline (fixpoint not run)")
            keys = set(base)
            # for-init 에서 선언된 변수(`for (uint i …)`)는 루프 블록 소속
            for pp in G.predecessors(anchor):
                if getattr(pp, "name", "").startswith("for_init_"):
                    keys -= {st.var_name for st in pp.statements if st.statement_type == "variableDeclaration"}
            return keys
        # (2026-10-29) try 의 `returns (…)` 는 try_cond 의 **선언 statement** 로 만들어진다.
        #   그 이름은 try 성공 블록 소속이라 join 에서 사라져야 하는데, anchor(= try_cond)의
        #   `variables` 는 statement 실행 **후** 환경이라 이미 그 이름을 담고 있다.
        #   for-init 과 같은 처리로 자기 선언문 이름을 뺀다.
        #   (2026-12-18) 선언문 이름을 빼는 대신 **실행하기 전의 이름**을 쓴다 — `returns (uint256 s)` 가 바깥 `s` 를 가리면 바깥 것까지
        #   지워 "선언되지 않은 이름" 으로 멈췄다.
        if getattr(anchor, "condition_node_type", None) == "try":
            return set(anchor._try_keys)
        return set(anchor.variables or {})

    def _restrict_scope(self, env: dict, keep: set) -> dict:
        """블록 종료: 보관된 바깥 binding 복원 → keep 밖의 이름(블록 지역변수·이 블록의 보관 키) 제거."""
        if not env:
            return env
        if self._is_bottom_env(env):
            # (2026-12-18 사용자 승인, KNOWN_ISSUES I79) ⊥ 인 이름만 지우면 살아 있는 환경이 된다 — 닫기 전에 전체를 ⊥ 로
            self._set_bottom_env(env)
        sep = self.SHADOW_SEP
        for k in [k for k in env if sep in k and k not in keep]:
            env[k.split(sep, 1)[0]] = env.pop(k)
        # (2026-11-26) storage 참조의 숨은 index 변수는 그 참조가 남으면 남는다 — 블록 안에서 다시 묶은 바깥 참조
        rsep = self.an.storage.REF_SEP
        heap = self.an.storage.HEAP + rsep
        # (2026-11-27, 4단계) memory heap 객체는 블록이 끝나도 남는다 — 블록 밖 참조가 가리킬 수 있다(함수 안에서 해제하지 않는다)
        for k in [k for k in env if k not in keep and not k.startswith(heap)
                  and not (rsep in k and k.split(rsep, 1)[0] in keep)]:
            del env[k]
        return env

    def _exit_block_on_edge(self, G, succ, env: dict, anchor_keys=None) -> dict:
        """(2026-12-04 사용자 승인) 간선 하나가 블록을 빠져나가는 곳(succ 에 scope_anchor)이면 **그 간선의 환경에서** 블록을 닫는다
        — 블록 지역변수 제거·가린 바깥 binding 복원. 블록을 나가는 것은 간선마다 일어나는 일이라 합류(⊔) **전**이어야 한다.
        예전엔 갈래를 먼저 합친 뒤 닫아서, 한 갈래만 바깥 이름을 가린 블록(`if (…) { uint acc = …; }` 와 상태변수 mapping `acc`)이
        합류에서 서로 다른 종류의 변수로 만났다(Comptroller `updateCompSupplyIndex`). 루프 안의 if 합류는 아예 닫지 않았다.
        anchor_keys: 블록 진입 시점의 이름 집합을 호출자가 아는 경우(fixpoint 의 루프 안 anchor — 그 노드 env 는 in_vars 에 있다)."""
        anchor = getattr(succ, "scope_anchor", None)
        if anchor is None or not env:
            return env
        keep = anchor_keys if anchor_keys is not None else self._scope_keys(G, anchor)
        return self._restrict_scope(env, keep)

    def _restore_all_shadows(self, env: dict) -> None:
        """함수 종료: 함수 최상위 블록에서 상태변수 등을 가린 지역변수가 있으면 바깥 binding 복원."""
        if not env:
            return
        sep = self.SHADOW_SEP
        for k in sorted([k for k in env if sep in k], reverse=True):
            env[k.split(sep, 1)[0]] = env.pop(k)

    @property
    def _loop_ret_sinks(self) -> list:
        """(2026-12-14, D2-46) 진행 중인 루프 fixpoint 마다 return 값 칸(stmt id → 값). 맨 위 = 지금 해석 중인 루프."""
        s = self.__dict__.get("_loop_ret_sinks_")
        if s is None:
            s = self.__dict__["_loop_ret_sinks_"] = []
        return s

    def _run_worklist(self, fcfg: FunctionCFG, start_block) -> list:
        """CFG worklist 순회. return_values 리스트 반환."""
        G = fcfg.graph

        def _is_sink(n: CFGNode) -> bool:
            if getattr(n, "function_exit_node", False): return True
            if getattr(n, "error_exit_node", False):    return True
            if getattr(n, "return_exit_node", False):   return True
            nm = getattr(n, "name", "")
            return nm in {"EXIT", "ERROR", "RETURN"}

        def _edge_env_from_pred(pred: CFGNode, succ: CFGNode):
            base = _edge_env_inner(pred, succ)
            # (2026-12-04) 블록을 빠져나가는 간선이면 이 간선에서 닫는다(합류 전). 루프 출구는 fixpoint 가 같은 방식으로 닫는다.
            anchor = getattr(succ, "scope_anchor", None)
            if base is not None and anchor is not None and not getattr(anchor, "fixpoint_evaluation_node", False):
                base = self._exit_block_on_edge(G, succ, base)
            return base

        def _edge_env_inner(pred: CFGNode, succ: CFGNode):
            side = self._try_side(pred, G.get_edge_data(pred, succ, default=None))
            base = VariableEnv.copy_variables((getattr(pred, "variables", {}) if side is None else side) or {})
            # BOTTOM env는 refine 불필요 (BOTTOM ⊓ cond = BOTTOM)
            if self._is_bottom_env(base):
                return strip_tmps(base)
            if getattr(pred, "condition_node", False):
                cond_expr = self._cond_expr(pred)       # (2026-11-30) 부수효과 없는 식
                ed = G.get_edge_data(pred, succ, default=None)
                if cond_expr is not None and ed and "condition" in ed:
                    want_true = bool(ed["condition"])
                    self._call_site_node = pred   # (2026-10-22) 조건식 안의 호출도 호출 지점 = 이 조건 노드 (예전엔 직전 문장 노드가 남아 엉뚱한 노드에 캡처됐다)
                    self.ref.update_variables_with_condition(base, cond_expr, want_true)
                    if not self._branch_feasible(base, cond_expr, want_true):
                        return None
                strip_tmps(base)                # (C-42) 조건의 임시 값은 조건 노드에만 있다
            return base

        work = deque([start_block])
        visited: set[CFGNode] = set()
        return_values = _ReturnAcc()

        # (2026-11-30) 합류 노드는 도달 **가능한** 선행만 기다린다. revert 로 끝나는 catch 의 `catch_join` 처럼 들어오는 간선이 없는
        #   노드는 영원히 방문되지 않는데, 예전엔 그것까지 기다렸다 — 기다리는 합류 노드가 둘 이상이면(try/catch 를 `if` 안에 둠,
        #   ERC1155 `_doSafeTransferAcceptanceCheck`) 서로 미루며 끝나지 않았다.
        reachable, stack = {start_block}, [start_block]
        while stack:
            u = stack.pop()
            for v in G.successors(u):
                if v not in reachable:
                    reachable.add(v)
                    stack.append(v)
        deferred_streak = 0
        below = {}                     # 루프 join → 그 노드에서 닿는 노드(= back-edge 선행 판정)

        def _below(n):
            if n not in below:
                seen_, st_ = set(), [n]
                while st_:
                    u_ = st_.pop()
                    for v_ in G.successors(u_):
                        if v_ not in seen_:
                            seen_.add(v_)
                            st_.append(v_)
                below[n] = seen_
            return below[n]

        def _feed(n, env):
            """후속 노드에 들어갈 환경을 주고 대기열에 넣는다. 이미 실행한 노드의 결과는 덮지 않는다."""
            if n in visited:
                if self._is_bottom_env(env):
                    return                  # 도달하지 않는 루프의 되돌아가는 간선 — 보태는 것이 없다
                raise ValueError(f"interpreter invariant: node '{getattr(n, 'name', '?')}' was interpreted before all of its predecessors")
            n.variables = env
            work.append(n)

        while work:
            node = work.popleft()
            if node in visited: continue

            preds = list(G.predecessors(node))
            # (2026-12-04 사용자 승인) 루프 join(φ)도 루프 밖에서 들어오는 도달 가능한 선행을 모두 기다린다 — 여기서 루프 머리로 넘어가
            #   fixpoint 를 시작하므로, 먼저 온 선행 하나(⊥ 인 continue 갈래 등)만으로 시작하면 루프 전체가 ⊥ 다. back-edge 선행
            #   (join 에서 다시 닿는 노드)은 기다리지 않는다. while·for 는 밖 선행이 하나라 예전과 같고, do-while 의 루프 앞 사본 B′
            #   (본문 끝·continue 여럿)에서 필요해졌다.
            # (2026-12-17, KNOWN_ISSUES I62) 기다릴지는 만든 쪽의 표시가 아니라 그래프가 정한다 — 도달 가능한 선행이 둘 이상이면 합류다.
            #   예전엔 `join_point_node` 표시가 있는 노드만 기다려, 여러 return 이 모이는 modifier 의 `_` 다음 노드를 먼저 온 길 하나로
            #   실행하고 나중에 온 길이 그 결과를 실행 전 값으로 덮었다(Pool.createCreditLine 의 nonReentrant).
            if preds:
                unvisited_preds = [p for p in preds if p not in visited and p in reachable and p not in _below(node)]
                if unvisited_preds and len(work) > 0:
                    deferred_streak += 1
                    if deferred_streak > 2 * (len(work) + 1):
                        # 대기열 전체가 서로를 기다린다 — 조용히 멈추거나 일부 선행을 빼고 합치지 않는다
                        raise ValueError(f"interpreter invariant: join nodes wait for each other "
                                         f"({', '.join(sorted(getattr(w, 'name', '?') for w in work))})")
                    work.append(node)
                    continue
            deferred_streak = 0

            visited.add(node)

            if preds:
                joined = None
                for p in preds:
                    if p not in visited:
                        continue
                    flow = _edge_env_from_pred(p, node)
                    if flow is None: continue
                    joined = (VariableEnv.copy_variables(flow) if joined is None
                              else VariableEnv.join_variables_simple(joined, flow))
                if joined is not None:
                    node.variables = joined

            # (Phase 3b, D8) 분기 블록이 끝나는 join 의 블록 닫기는 (2026-12-04) 간선마다 `_edge_env_from_pred` 에서 한다(합류 전).

            # (2026-10-22) 실행 전 상태(IN) — 프론트 커서의 "이 줄 실행 직전" 표시용.
            #   문장 노드는 아래에서 node.variables 를 제자리에서 갱신(→ OUT)하므로 사본을 둔다.
            #   루프 헤더·φ 는 fixpoint 가 node.variables 를 수렴값으로 바꾸므로 역시 사본 — 이 시점의
            #   값은 back-edge 선행이 아직 미방문이라 **루프 밖에서 들어오는 상태**다(사용자 결정 F2).
            #   문장 없는 join/분기 노드는 IN == OUT 이라 None.
            node.in_variables = (VariableEnv.copy_variables(node.variables)
                                 if (node.statements
                                     or getattr(node, "fixpoint_evaluation_node", False)
                                     or (node.condition_node
                                         and node.condition_node_type in ("while", "for", "do_while")))
                                 else None)

            cur_vars = node.variables
            node.evaluated = True
            if getattr(node, "condition_node_type", None) == "try":
                node._try_keys, node._try_out = set(cur_vars), None          # 앞 방문(같은 함수의 앞 호출)의 것이 남지 않게

            if node.condition_node and self._cond_of(node) and self._cond_of(node)[2] \
                    and not self._is_bottom_env(cur_vars):
                # (2026-11-30) 조건식 안의 부수효과 — 노드 출력 상태에 한 번 적용(IN 은 적용 전)
                if node.in_variables is None:
                    node.in_variables = VariableEnv.copy_variables(cur_vars)
                if node.condition_node_type in ("while", "for", "do_while"):
                    with self._no_callee_capture():          # (C-42) 루프 조건 안의 호출은 _record_loop 가 기록한다
                        cur_vars = self._apply_cond_effects(node, cur_vars)
                else:
                    cur_vars = self._apply_cond_effects(node, cur_vars)
                node.variables = cur_vars

            if node.condition_node and node.condition_node_type in ("if", "else if", "require", "assert") \
                    and not self._is_bottom_env(cur_vars):
                # (2026-12-17, C-42) 조건식 안의 호출 — 들어온 환경에서 한 번 실행한다(루프 조건은 고정점이 방문마다 실행)
                ran = self._execute_cond(node, cur_vars)
                if ran is not cur_vars:
                    if node.in_variables is None:
                        node.in_variables = VariableEnv.copy_variables(cur_vars)
                    cur_vars = node.variables = ran

            if self._is_bottom_env(cur_vars):
                for nxt in list(G.successors(node)):
                    if _is_sink(nxt): continue
                    _feed(nxt, strip_tmps(VariableEnv.copy_variables(cur_vars)))
                continue

            if node.condition_node:
                condition_expr = self._cond_expr(node)   # (2026-11-30) 부수효과 없는 식

                if node.condition_node_type in ["if", "else if"]:
                    true_succs  = [s for s in G.successors(node) if G.edges[node, s].get('condition') is True]
                    false_succs = [s for s in G.successors(node) if G.edges[node, s].get('condition') is False]
                    if len(true_succs) != 1 or len(false_succs) != 1:
                        raise ValueError("if/else-if node must have exactly one true and one false successor.")

                    true_variables  = VariableEnv.copy_variables(cur_vars)
                    false_variables = VariableEnv.copy_variables(cur_vars)
                    self._call_site_node = node   # (2026-10-22) 조건식 안의 호출도 호출 지점 = 이 조건 노드 (예전엔 직전 문장 노드가 남아 엉뚱한 노드에 캡처됐다)
                    self.ref.update_variables_with_condition(true_variables,  condition_expr, True)
                    self.ref.update_variables_with_condition(false_variables, condition_expr, False)

                    can_true  = self._branch_feasible(true_variables,  condition_expr, True)
                    can_false = self._branch_feasible(false_variables, condition_expr, False)

                    # (2026-11-30) 두 갈래가 모두 불가(조건식 평가가 ⊥ — 예: 0 으로 나누는 경로뿐)여도 후속 노드에 ⊥ 를 넣어
                    #   전파한다. 예전엔 여기서 `continue` 해 후속 노드가 해석되지 않은 채 남았다(불변식 오류, FullMath).

                    strip_tmps(true_variables), strip_tmps(false_variables)
                    t = true_succs[0]; f = false_succs[0]
                    if can_true:
                        _feed(t, true_variables)
                    else:
                        dead = strip_tmps(VariableEnv.copy_variables(cur_vars))
                        self._set_bottom_env(dead)
                        _feed(t, dead)
                    if can_false:
                        _feed(f, false_variables)
                    else:
                        dead = strip_tmps(VariableEnv.copy_variables(cur_vars))
                        self._set_bottom_env(dead)
                        _feed(f, dead)
                    continue

                elif node.condition_node_type in ["require", "assert"]:
                    (t,) = [s for s in G.successors(node) if G.edges[node, s].get('condition') is True]
                    true_variables = VariableEnv.copy_variables(cur_vars)
                    self._call_site_node = node   # (2026-10-22) 조건식 안의 호출도 호출 지점 = 이 조건 노드 (예전엔 직전 문장 노드가 남아 엉뚱한 노드에 캡처됐다)
                    self.ref.update_variables_with_condition(true_variables, condition_expr, True)
                    can_true = self._branch_feasible(true_variables, condition_expr, True)
                    strip_tmps(true_variables)

                    if can_true:
                        _feed(t, true_variables)
                    else:
                        # ★ 가드가 통과 불가 = 이후 경로 전체가 도달 불가.
                        #   위 if/else-if 분기와 동일한 3단 패턴으로 맞춘다:
                        #     ① cur_vars 로 seed  ② BOTTOM 으로  ③ worklist 전파.
                        #   ①이 없으면 t.variables 가 아직 {} 라 _set_bottom_env 가
                        #   no-op(빈 dict 를 순회) 이고, ③이 없으면 BOTTOM 이 downstream
                        #   으로 전혀 퍼지지 않아 이후 노드·EXIT 가 전부 빈 {} 로 남는다.
                        #   빈 {} 는 _is_bottom_env 가 False 를 주므로 도달불가를 놓치고,
                        #   @Post 는 "internal error: ... may not be declared" 로 둔갑했다.
                        dead = strip_tmps(VariableEnv.copy_variables(cur_vars))
                        self._set_bottom_env(dead)
                        _feed(t, dead)

                    self._process_node_intents(node, cur_vars, getattr(node, 'src_line', None))
                    continue

                elif node.condition_node_type in ["while", "for", "do_while"]:
                    # (2026-12-14 사용자 승인, DECISIONS D2-46) 루프 본문의 return — fixpoint 는 ret_acc 없이 문장을 돌리므로 그 값이 반환값
                    #   join 에서 빠졌다(호출자는 0 값 폴백, SpaceMonkey._tokenTransfer). fixpoint 동안 실행된 return 문마다 마지막 값
                    #   (수렴한 입력 환경에서 계산한 값)을 이 프레임의 누산기에 더한다. 프레임마다 새 칸이라 호출·회차 사이에 새지 않는다.
                    _sink = {}
                    self._loop_ret_sinks.append(_sink)
                    try:
                        exit_node = self.fixpoint(node)
                    finally:
                        self._loop_ret_sinks.pop()
                    return_values.loop_vals.extend(_sink.values())
                    # (Phase 3b, D8) 루프 블록(본문·for-init) 변수는 루프 밖에서 사라진다 — (2026-12-04) fixpoint 가 출구로 가는
                    #   간선마다(합류 전) 닫는다(`_edge_flow_from_node_out`).
                    # ★ loop-exit 도 **처리 완료**로 표시한다. `fixpoint` 가 그 env 를 이미
                    #   확정했으므로(`exit_node.variables`) 뒤의 join 이 그대로 쓰면 된다.
                    #
                    # ⚠ 이게 없으면 루프 **뒤에 join 노드가 오는 모양**에서 무한 루프가 된다.
                    #   위 join 지연 로직(`unvisited_preds and len(work) > 0` → 재큐잉)이
                    #   loop-exit 를 영원히 "미방문 선행" 으로 보기 때문이다. work 에 같은
                    #   join 이 두 개 쌓이면 서로 `len(work) > 0` 을 만족시켜 빠져나오지 못한다.
                    #   ⑭ 이전에는 `for` 가 블록 안에서 열릴 때 loop-exit 가 join 의 선행이
                    #   **아니었기 때문에**(배선이 끊겨 있었다) 이 결함이 가려져 있었다.
                    #   `for`-in-`if` 로 재현됨 — decision #49.
                    visited.add(exit_node)
                    _succs = list(G.successors(exit_node))
                    for nxt in _succs:
                        if _is_sink(nxt): continue
                        _feed(nxt, VariableEnv.copy_variables(exit_node.variables))
                    # (2026-12-17, I62) 본문의 return 이 modifier 의 `_` 뒤로 가는 길 — 본문 노드는 fixpoint 가 끝냈으니 처리 완료로 두고
                    #   (뒤의 합류가 그 OUT 을 쓴다), 그 길의 다음 노드를 대기열에 넣는다.
                    inside = self.traverse_loop_nodes(node)
                    visited.update(n for n in inside if not _is_sink(n))
                    for u in inside:
                        for nxt in G.successors(u):
                            if nxt is not exit_node and nxt not in inside and not _is_sink(nxt):
                                _feed(nxt, VariableEnv.copy_variables(u.variables or {}))
                    continue

                elif node.condition_node_type in ("try", "catch"):
                    # (2026-10-29) try/catch 의 분기는 호출의 **반환값**이 아니라 **revert 여부**로
                    #   갈리고, 외부 호출의 revert 는 모델링하지 않는다 → 두 분기가 **항상**
                    #   feasible 하다. 그래서 refine·feasibility 판정을 하지 않고 후속을 그대로
                    #   전파한다(`condition_expr` 도 None 이라 간선 flow 계산도 조건 처리를 건너뛴다).
                    #
                    # ★ 조건 노드는 이 분기에서 `continue` 하므로 아래 평문 노드 경로의 statement
                    #   실행을 타지 않는다. try 노드는 **호출을 statement 로** 들고 있으므로
                    #   여기서 직접 돌려야 한다 — 평문 경로와 **같은 함수**를 쓴다(Engine 머리말:
                    #   두 statement 실행 경로가 어긋나면 안 된다).
                    #   (2026-12-18, I76) try 는 성공 쪽과 실패 쪽의 상태가 다르다 — `_run_try`. catch 는 문장이 없다.
                    if node.condition_node_type == "try":
                        cur_vars = self._run_try(node, cur_vars, return_values)
                    node.variables = cur_vars       # (2026-12-04) 반환값이 노드 OUT — 아래 일반 문장 경로 주석
                    # false 간선은 마지막 절에는 없다(맞는 catch 가 없으면 예외가 전파된다) —
                    #   있는 후속만 전파한다.
                    t_succs = [s for s in G.successors(node) if G.edges[node, s].get('condition') is True]
                    f_succs = [s for s in G.successors(node) if G.edges[node, s].get('condition') is False]
                    for s in (t_succs + f_succs):
                        if _is_sink(s): continue
                        side = self._try_side(node, G.edges[node, s])
                        _feed(s, VariableEnv.copy_variables(cur_vars if side is None else side))
                    continue

                else:
                    raise ValueError(f"Unknown condition node type: {node.condition_node_type}")

            elif getattr(node, "is_for_increment", False):
                for stmt in node.statements:
                    cur_vars = self.update_statement_with_variables(stmt, cur_vars, return_values, node=node)
                node.variables = cur_vars           # (2026-12-04) 반환값이 노드 OUT — 아래 일반 문장 경로 주석
                for succ in G.successors(node):
                    if _is_sink(succ): continue
                    _feed(succ, VariableEnv.copy_variables(node.variables))
                continue

            else:
                if "__STOP__" in return_values:
                    return_values.remove("__STOP__")

                for stmt in node.statements:
                    cur_vars = self.update_statement_with_variables(stmt, cur_vars, return_values, node=node)

                    # ═══ During Annotation 처리 ═══
                    self._process_during_annotations(stmt, node, cur_vars)

                    if "__STOP__" in return_values:
                        break
                # (2026-12-04 사용자 승인) 문장 처리의 **반환값**이 노드 OUT 이다 — fixpoint 경로(`transfer_function`)와 같은 계약.
                #   예전엔 문장이 node.variables 를 제자리에서 바꾼다고 가정해 반환값을 노드에 넣지 않았고, 새 환경을 돌려주는 처리
                #   (조건부 부수효과 `_run_effect` — `x = c ? (b = 3) : 4`, `ok = p && (q = f())`)의 결과가 후속(간선 env 는
                #   `node.variables` 에서 읽는다)·노드 상태에서 사라졌다(KNOWN_ISSUES I29, 예외 없음).
                node.variables = cur_vars

                for nxt in list(G.successors(node)):
                    if _is_sink(nxt): continue
                    _feed(nxt, VariableEnv.copy_variables(cur_vars))

        return return_values

    def _zero_value_of_type(self, t):
        """(2026-11-30) 타입 t 의 0 값 — 값 타입은 값(구간 등), 복합 타입은 0 으로 채운 객체."""
        obj = self.an._create_variable_object(t, "_ret", None)
        if isinstance(obj, (StructVariable, ArrayVariable)):
            self._delete_composite(obj)
            return obj
        if isinstance(obj, MappingVariable):
            return obj
        return self._zero_of(obj)

    def _extract_return_value(self, fcfg: FunctionCFG, return_values: list, named: dict[str, Variables], log_implicit: bool = False):
        """return_values 리스트에서 최종 반환값을 추출. named = 이번 호출의 이름 있는 반환(`_named_return_values`)."""
        rec = self.rec

        def _log_implicit_return():
            if not log_implicit or not self._record_enabled:
                return
            ln = self._last_executable_line(fcfg)
            if ln is None: return
            if len(named) == 1:
                rec.record_return(line_no=ln, return_expr=None, return_val=None, fn_cfg=fcfg, named=named)
            else:
                self.rec.add_env_record(ln, "implicitReturn", named)

        # (2026-12-14 사용자 승인, D2-46) 반환값 = 실행된 모든 return 의 join — worklist 의 return(루프 밖) ∪ 루프 fixpoint 의
        #   return ∪ 본문 끝 도달(암묵 반환: 이름 있는 반환 변수 또는 0 값). 예전엔 (1) 루프 안 return 이 빠졌고 (2) 명시 return 이
        #   하나라도 있으면 본문 끝 도달 경로를 보지 않았다(`if (k > 5) return 7; r = rT;` 가 7 만 반환).
        explicit = [rv for rv in return_values if not (isinstance(rv, str) and rv == "__STOP__")]
        if not explicit and fcfg.return_vars and getattr(return_values, "loop_vals", None):
            _log_implicit_return()                      # 기록은 예전과 같게(루프 밖 return 이 없으면 암묵 반환 기록)
        explicit += list(getattr(return_values, "loop_vals", None) or [])
        if explicit:
            if getattr(fcfg, "return_types", None) or fcfg.return_vars:
                fall_env = self._fall_through_env(fcfg)
                if fall_env is not None:
                    implicit = self._implicit_return_value(fcfg, fall_env, named)
                    if implicit is not None:
                        explicit.append(implicit)
            joined_ret = explicit[0]
            for rv in explicit[1:]:
                joined_ret = self._join_return_value(joined_ret, rv, fcfg)
            return joined_ret
        if len(return_values) == 0:
            if fcfg.return_vars:
                _log_implicit_return()
                # ★ composite(Array/Struct/Mapping) named return 은 `.value` 가 아니라
                # 객체 자체를 리턴해야 함 — 실제 데이터는 `.elements`/`.members`/`.mapping`
                # 에 있고 `.value` 는 기본값 None 그대로다. 예전엔 무조건 `.value` 라서
                # explicit return 없이 named return var 만 채우고 끝나는 함수가 항상
                # None 을 리턴했다.
                def _rv_value(rv):
                    if isinstance(rv, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                        return rv
                    return rv.value
                vals = [_rv_value(rv) for rv in named.values()]
                return vals[0] if len(vals) == 1 else vals
            else:
                # (2026-12-14, D2-46) 예전엔 여기서 RETURN 노드의 return_vals 를 읽었다 — 그 칸은 아무도 쓰지 않아(쓰기는
                #   _interpret_return 의 EXIT.return_vals 뿐) 늘 비었고, 루프 안 return 만 있는 callee 가 아래 0 값으로 떨어졌다.
                # (2026-11-30) 이름 없는 반환을 선언했는데 return 없이 끝나는 함수(빈 virtual 기본 구현
                #   `function _readAll(uint256) internal view virtual returns (uint256, uint256) {}`, OracleAbstract) — 반환값은 타입의 0.
                #   예전엔 None 이라 `(rate, ) = _readAll(..)` 가 "right-hand side is not a tuple value" 로 실패했다.
                #   (출구에 닿지 않는 callee 는 여기 오기 전에 호출자 env 가 ⊥ 가 된다 — _interpret_callee_body)
                rts = list(getattr(fcfg, "return_types", None) or [])
                if rts:
                    zs = [self._zero_value_of_type(t) for t in rts]
                    return zs[0] if len(zs) == 1 else zs
                return None
        return None

    def _implicit_return_value(self, fcfg: FunctionCFG, fall_env: dict, named: dict[str, Variables]):
        """(2026-12-14, D2-46) 본문 끝 도달(암묵 반환)의 값 — 이름 있는 반환 변수 또는 선언 타입의 0 값.
        값 타입 반환 변수는 본문 끝 경로의 환경(fall_env)에서 읽는다 — EXIT 환경은 return 경로까지 합쳐 그때의 반환 변수 값
        (대개 0)이 섞인다. 복합·storage 반환 변수는 EXIT 의 것 그대로(named, 넓을 뿐 빠지지 않는다)."""
        if fcfg.return_vars:
            def _rv_value(name, rv):
                if isinstance(rv, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                    return rv
                if name not in fall_env:
                    raise ValueError(f"interpreter invariant: named return '{name}' is missing at the end of '{fcfg.function_name}'")
                return fall_env[name].value
            vals = [_rv_value(n, rv) for n, rv in named.items()]
            return vals[0] if len(vals) == 1 else vals
        rts = list(getattr(fcfg, "return_types", None) or [])
        if rts:
            zs = [self._zero_value_of_type(t) for t in rts]
            return zs[0] if len(zs) == 1 else zs
        return None

    def _fall_through_env(self, fcfg: FunctionCFG):
        """(2026-12-14, D2-46) return 문을 지나지 않고 EXIT 에 닿는 도달 가능한 경로(본문 끝 도달·modifier 가 `_` 를 건너뛴 경로)의
        EXIT 선행 환경 join. 그런 경로가 없으면 None. 도달 가능 = 노드 환경이 비지 않고 ⊥ 아님. return 노드는 끊는다 — modifier
        합성본에서는 return 이 `_` 다음으로 이어져 EXIT 에 닿기 때문이다. 간선 조건까지 보지 않으므로 넓게 잡는다(그만큼 0 값·반환
        변수 값이 더 join 될 뿐, 빠지지 않는다)."""
        G = fcfg.graph
        exit_n, entry = fcfg.get_exit_node(), fcfg.get_entry_node()

        def _live(n):
            v = getattr(n, "variables", None) or {}
            return bool(v) and not self._is_bottom_env(v)

        def _is_ret(n):
            return any(getattr(st, "statement_type", None) == "return" for st in (getattr(n, "statements", None) or []))

        if entry not in G or exit_n not in G or not _live(entry):
            return None
        seen, stack, env = {entry}, [entry], None
        while stack:
            u = stack.pop()
            for v in G.successors(u):
                if v is exit_n:
                    env = VariableEnv.join_variables_simple(env, u.variables)
                    continue
                if v in seen or not _live(v) or _is_ret(v):
                    continue
                seen.add(v)
                stack.append(v)
        return env

    def _join_return_value(self, a, b, fcfg: FunctionCFG):
        """(2026-10-23) 두 `return` 경로의 반환값 join.
        예전엔 `.join` 이 없는 값(tuple = 파이썬 list, 복합 변수)을 만나면 **첫 경로 값을 그대로** 돌려줬다 —
        `return (1, a)` / `return (2, b)` 인 함수가 늘 첫 tuple 만 반환했다."""
        if a is None and b is None:
            return None
        if isinstance(a, StorageRef) and isinstance(b, StorageRef):
            return self.an.storage.join_refs(a, b)
        if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
            if len(a) != len(b):
                raise ValueError(f"return join in '{fcfg.function_name}': tuple arity {len(a)} vs {len(b)}")
            return [self._join_return_value(x, y, fcfg) for x, y in zip(a, b)]
        if isinstance(a, (StructVariable, ArrayVariable, MappingVariable)) and type(a) is type(b):
            return VariableEnv._merge_values(a, b, "join")
        if isinstance(a, Variables) and isinstance(b, Variables):
            a, b = a.value, b.value
        if VariableEnv.joinable(a, b):              # 글 값(동적 string·bytes 심볼) 포함 — 규칙은 한 곳에
            return VariableEnv._merge_values(a, b, "join")
        raise ValueError(f"return join in '{fcfg.function_name}': cannot join "
                         f"{type(a).__name__} with {type(b).__name__}")

    # =================================================================
    #  Helpers (branch feasible, bottom, EXIT sync, line utils)
    # =================================================================
    def _branch_feasible(self, env: dict, cond: Expression, assume_true: bool) -> bool:
        # (2026-12-17, C-42) 확인용 계산이다 — 그 안의 호출은 기록하지 않는다
        if has_call(cond) and getattr(self.an, "_capture_debug_fcfg", False):
            with self._no_callee_capture():
                return self._branch_feasible(env, cond, assume_true)
        # (2026-12-03 사용자 승인) 좁힌 환경이 ⊥ 이면 그 간선은 갈 수 없다 — 조건을 ⊥ 환경에서 다시 평가하지 않는다(예전엔 [0,1] 이나
        #   예외가 나와 도달 불가 환경이 루프 본문으로 들어가 부수효과까지 실행했다, Seaport _splitExecution).
        if self._is_bottom_env(env):
            return False
        r = self.eval.evaluate_expression(cond, env, None, None)
        if isinstance(r, BoolInterval):
            result = (r.max_value == 1) if assume_true else (r.min_value == 0)
            return result
        if VariableEnv.is_interval(r):
            as_bool = VariableEnv.convert_int_to_bool_interval(r)
            result = (as_bool.max_value == 1) if assume_true else (as_bool.min_value == 0)
            return result
        return True

    def _is_bottom_env(self, env: dict) -> bool:
        """env가 infeasible branch를 나타내는지 검사 (하나라도 BOTTOM이면 infeasible)."""
        for v in env.values():
            if self._is_bottom_var(v):
                return True
        return False

    def _is_bottom_var(self, v) -> bool:
        """Variable 하나(또는 하위 원소)가 BOTTOM인지 재귀 검사 — 기준은 VariableEnv.is_bottom_var 하나(2026-12-03 통일)."""
        return VariableEnv.is_bottom_var(v)

    def _set_bottom_env(self, env: dict[str, Variables]) -> None:
        for v in env.values():
            self._make_bottom(v)

    def _make_bottom(self, v: Variables) -> None:
        if isinstance(v, StorageRef):               # (2026-11-26) 도달 불가 경로의 참조 = 후보 없음 (합류에서 빠진다)
            v.targets = []
            v.value = "→ ⊥"
            v.bottom = True
            return
        if isinstance(v, ArrayVariable):
            for elem in v.elements.values():
                self._make_bottom(elem)
            z = v.summary if v.summary is not None else self.an.storage.missing(v) or v.fresh_default()
            self._make_bottom(z)
            v.summary = z
            return
        if isinstance(v, StructVariable):
            for m in v.members.values():
                self._make_bottom(m)
            return
        if isinstance(v, MappingVariable):
            for mv in v.mapping.values():
                self._make_bottom(mv)
            return
        val = getattr(v, "value", None)
        if isinstance(val, UnsignedIntegerInterval):
            v.value = UnsignedIntegerInterval.bottom(val.type_length); return
        if isinstance(val, IntegerInterval):
            v.value = IntegerInterval.bottom(val.type_length); return
        if isinstance(val, BoolInterval):
            v.value = BoolInterval.bottom(); return
        from Domain.AddressSet import AddressSet
        if isinstance(val, AddressSet):
            bot = AddressSet.bot()
            bot._cast_interface = getattr(val, '_cast_interface', None)
            v.value = bot; return
        from Domain.BytesSet import BytesSet
        if isinstance(val, BytesSet):              # (Phase 2) bytesN 도 고유 ⊥ 를 가진다
            v.value = BytesSet.bot(val.byte_size); return
        v.value = None

    @staticmethod
    def normal_completion_preds(fcfg: FunctionCFG) -> list:
        """함수의 **정상 종료** 경로의 마지막 노드들 = EXIT 의 선행 ∪ RETURN 의 선행 (2026-10-21).

        Solidity 에서 `return` 문 실행과 본문 끝 도달은 똑같이 정상 종료다(호출자는 둘을 구분할 수 없다).
        빌더는 `return` 을 RETURN sink 로 보내고 EXIT 로 잇지 않으므로, EXIT 만 보면 `return` 경로가 빠진다.
        한쪽 종료 방식이 없는 함수(예: return 문이 없는 함수)는 그쪽 선행이 0개라 자연히 빠진다.
        (revert/require 실패는 ERROR sink 로 가므로 여기에 들어오지 않는다.)"""
        g = fcfg.graph
        preds = []
        for sink in (fcfg.get_exit_node(), fcfg.get_return_exit_node()):
            if sink is not None and sink in g:
                preds.extend(p for p in g.predecessors(sink) if p not in preds)
        return preds

    def _force_join_before_exit(self, fcfg: FunctionCFG) -> None:
        """EXIT 노드의 환경 = 정상 종료 상태 (2026-10-21, 사용자 승인).

        - 정상 종료 선행(EXIT ∪ RETURN, `normal_completion_preds`) 중 **도달 가능한(⊥ 아닌)** 것만 join 한다.
          예전엔 EXIT 선행만, 그것도 ⊥ 환경까지 join 해서 (1) `return` 으로 끝나는 callee 의 상태 변경이 호출자에
          전달되지 않았고, (2) 조기 return 만 실제로 가능한 callee(PRBMath.mulDivFixedPoint)는 EXIT 가 ⊥ 가 되어
          호출자 경로를 죽였다(16_H_04·16_H_06).
        - 도달 가능한 정상 종료가 하나도 없으면 **명시적으로 ⊥ 환경**을 둔다. 빈 `{}` 를 두면 호출자 되쓰기가
          아무것도 하지 않아, 절대 돌아오지 않는 호출 뒤를 호출 전 상태로 계속 해석하게 된다.
        - RETURN/EXIT 노드 자체는 그래프에서 분리된 채 둔다(디버거 표시·출처 추적용). 합치기는 계산으로만 한다."""
        exit_node = fcfg.get_exit_node()
        preds = self.normal_completion_preds(fcfg)
        live = [p for p in preds
                if (getattr(p, "variables", None) or {}) and not self._is_bottom_env(p.variables)]
        if live:
            joined_env = None
            for p in live:
                joined_env = VariableEnv.join_variables_simple(joined_env, p.variables)
            exit_node.variables = joined_env
            return
        # 정상 종료 불가 → ⊥ 환경 (선행의 변수 구성이 있으면 그걸, 없으면 함수의 관련 변수를 바탕으로)
        base = next((p.variables for p in preds if getattr(p, "variables", None)), None) \
            or getattr(fcfg, "related_variables", {}) or {}
        bottom = VariableEnv.copy_variables(base)
        self._set_bottom_env(bottom)
        exit_node.variables = bottom

    def _named_return_values(self, fcfg: FunctionCFG) -> dict[str, Variables]:
        """(2026-12-20 사용자 승인, KNOWN_ISSUES I120) 이번 호출의 이름 있는 반환 변수(숨은 이름 포함) — 선언 차례대로 {이름: EXIT 의 변수}.
        `fcfg.return_vars` 는 이름과 타입의 **선언**이고 모든 호출이 같이 쓰므로, 호출의 결과를 거기에 적지 않는다. 예전엔 결과를 적었고
        그 객체가 다음 호출의 시작 값(related_variables)이기도 해서, 반환 변수가 0 이 아니라 앞 호출의 값(앞 호출이 늘 되돌렸으면 ⊥)에서
        시작했다."""
        exit_env = fcfg.get_exit_node().variables
        out = {}
        for rv in fcfg.return_vars or []:
            src = exit_env.get(rv.identifier)
            if src is None:
                if not self._is_bottom_env(exit_env):
                    raise ValueError(f"interpreter invariant: named return '{rv.identifier}' is missing at the exit of '{fcfg.function_name}'")
                src = VariableEnv.copy_single_variable(rv)      # 정상으로 끝나지 않는 호출 — 그 타입의 ⊥
                self._make_bottom(src)
            elif isinstance(src, StorageRef):                   # storage·memory 참조 = 위치
                src = self.an.storage.export_ref(src, exit_env) if src.targets else src
            else:
                src = VariableEnv.copy_single_variable(src)
            out[rv.identifier] = src
        return out

    def _last_executable_line(self, fcfg: FunctionCFG) -> int | None:
        rng = self._function_body_range(fcfg)
        if rng is None: return None
        body_start, body_end = rng
        for ln in range(body_end, body_start - 1, -1):
            code = self.an.sa.full_code_lines.get(ln, "").strip()
            if not code or code == "}" or code.startswith("//"): continue
            return ln
        return None

    def _function_start_line(self, fcfg: FunctionCFG) -> int | None:
        # 실행용 사본(interpret_function_cfg_for_debug)이면 live 원본의 ENTRY 로 찾는다.
        entry = getattr(fcfg, "_live_origin", fcfg).get_entry_node()
        for ln, info in (self.an.sa.line_info or {}).items():
            nodes = []
            if isinstance(info.get("cfg_nodes"), list): nodes.extend(info["cfg_nodes"])
            if entry in nodes: return ln
        return None

    def _function_body_range(self, fcfg: FunctionCFG) -> tuple[int, int] | None:
        li = self.an.sa.line_info or {}
        fn_start_ln = self._function_start_line(fcfg)
        if fn_start_ln is None: return None
        def _oc(ln: int) -> tuple[int, int]:
            info = li.get(ln, {}); return int(info.get("open", 0)), int(info.get("close", 0))
        start_balance = 0
        for ln in range(1, fn_start_ln):
            o, c = _oc(ln); start_balance += (o - c)
        body_start = None; balance = start_balance
        max_ln = max(li.keys()) if li else fn_start_ln
        for ln in range(fn_start_ln, max_ln + 1):
            o, c = _oc(ln); balance += (o - c)
            if balance == start_balance + 1 and body_start is None:
                body_start = ln + 1
            if balance == start_balance and body_start is not None:
                return (body_start, ln - 1)
        return None

    # Engine 클래스 내부에 추가
    @staticmethod
    def _reaches(G, start, goal, avoid) -> bool:
        seen, stack = set(), [start]
        while stack:
            u = stack.pop()
            if u is goal:
                return True
            if u in seen or u in avoid:
                continue
            seen.add(u)
            stack.extend(G.successors(u))
        return False

    def traverse_loop_nodes(self, loop_head: CFGNode) -> "_OrderedNodes":
        """
        loop_head(while/for/do-while 의 조건 노드)에서 전진하며 루프 본문 노드를 수집한다.
        절단점은 **이 루프 자신의 exit** = 자기 헤더의 False 엣지가 가리키는 노드뿐이다.

        ⚠ 예전에는 `loop_exit_node` **플래그만** 보고 절단했다. 그러면 중첩 루프에서
          **내부 루프의 exit** 이 바깥 루프 본문 한가운데 놓이므로 거기서 탐색이 멈췄고,
          그 뒤에 있는 `for_incr_*`(증감)과 back edge 가 바깥 루프의 `loop_nodes` 에서
          빠졌다. `fixpoint` 의 전파 조건이 `if succ not in loop_nodes: continue` 이라
          **바깥 fixpoint 가 1회만 돌았다**(⑮ / decision #49).

        ★ 이 방식은 Bourdoncle 분류의 **flat(iterative) chaotic iteration** 이다.
          바깥 worklist 가 중첩 루프를 평평하게 함께 반복한다. 건전하고 빠르지만,
          안쪽 루프의 back edge 가 **이미 widen 된 바깥 변수**를 안쪽 join 으로 되돌려
          넣기 때문에 바깥 루프 카운터가 ⊤ 로 남을 수 있다(알려진 정밀도 비용).
          대안인 hierarchical(recursive) 방식은 2중 루프에서 14배 느리고(47s) 증분 빌드
          중간 상태에서 터져서 채택하지 않았다 — 상세는 decision #49.

        ★ (2026-12-05 사용자 승인) 돌려주는 집합은 **발견 순서를 지킨다**(`_OrderedNodes`). CFG 노드는 주소 기반 해시라 `set` 의
          순회 순서가 실행마다 달랐고, 이 순서가 widening·narrowing 작업 목록(`reachable = [n for n in loop_nodes …]`, N_MAX 로 끊김)과
          출구 계산의 순서를 정해 같은 입력에서 작업량이 갈렸다(KNOWN_ISSUES I31, DECISIONS D2-42). successors 순서는 간선 삽입
          순서(networkx)라 결정적이다.
        """
        G = self.an.current_target_function_cfg.graph
        entries = G.graph.get("body_entries") or ()      # modifier 가 `_` 를 반복문 안에 두면 뒷부분에서 본문의 처음으로 되돌아간다 —
        #   그 길로 본문 안의 루프에 다시 닿는 것은 그 루프의 다음 반복이 아니다(본문의 처음을 지나는 길은 세지 않는다)
        own_exit = {s for s in G.successors(loop_head)
                    if G[loop_head][s].get("condition") is False}
        visited = _OrderedNodes()
        stack = [loop_head]
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            leaves = any(getattr(st, "statement_type", None) == "return" for st in (cur.statements or []))
            for succ in G.successors(cur):
                if succ in own_exit:   # 이 루프의 탈출구 — 바깥이다
                    continue
                if leaves and succ not in visited and G.out_degree(succ) and not self._reaches(G, succ, loop_head, entries):
                    continue           # (2026-12-17, I62) return 다음 = modifier 의 `_` 뒤 — 이 루프로 돌아오지 않으면 바깥이다
                stack.append(cast(CFGNode, succ))
        return visited

    def is_node_in_loop(self, node: CFGNode, loop_head: CFGNode) -> bool:
        """
        node 가 loop_head 로 정의된 루프 본문에 속하는지 확인.

        ⚠ `loop_exit_node` 선행 검사를 제거했다 — 자기 exit 는 `traverse_loop_nodes` 가
          이미 제외하고, **내부 루프의 exit 는 바깥 루프 본문에 속한다**(⑮).
        (현재 호출자 없음.)
        """
        return node in self.traverse_loop_nodes(loop_head)

    def find_loop_exit_node(self, loop_head: CFGNode) -> CFGNode:
        """
        (가능하면) 헤더의 False-edge 로 표시된 loop-exit 를 먼저 사용하고,
        없다면 traverse 기반으로 '루프 내부 노드들의 후속 중 루프 밖에 있는 유일한 노드'를 찾는다.
        여러 후보면 loop_exit_node=True 를 우선, 그래도 애매하면 오류.
        """
        G = self.an.current_target_function_cfg.graph

        # 1) 가장 신뢰도 높은 경로: 헤더의 False-edge + loop_exit_node=True
        for succ in G.successors(loop_head):
            if G[loop_head][succ].get("condition") is False and getattr(succ, "loop_exit_node", False):
                return cast(CFGNode, succ)

        # 2) traverse 로 루프 내부 집합을 만든 뒤 바깥으로 나가는 successor 를 후보로 수집
        loop_nodes = self.traverse_loop_nodes(loop_head)
        exit_candidates: set[CFGNode] = set()
        for n in loop_nodes:
            for succ in G.successors(n):
                succ = cast(CFGNode, succ)
                if succ not in loop_nodes:
                    exit_candidates.add(succ)

        if not exit_candidates:
            raise ValueError("loop exit node not found")

        # 3) loop_exit_node=True 가 달린 후보가 하나면 그걸 사용
        flagged = [c for c in exit_candidates if getattr(c, "loop_exit_node", False)]
        if len(flagged) == 1:
            return flagged[0]
        if len(flagged) > 1:
            # 헤더의 False-edge 쪽과 맞닿은 것을 우선적으로 선택 (있으면)
            for c in flagged:
                if loop_head in G.predecessors(c) and G[loop_head][c].get("condition") is False:
                    return c
            raise ValueError(f"ambiguous loop exits: {len(flagged)} candidates with loop_exit_node=True")

        # 4) 플래그가 하나도 없으면,
        #    (a) 헤더 False-edge에서 바로 이어지는 후보가 있으면 그걸 사용
        for c in exit_candidates:
            if loop_head in G.predecessors(c) and G[loop_head][c].get("condition") is False:
                return c
        #    (b) 바깥으로 나간 뒤 다시 루프 안으로 돌아오지 않는 후보를 선호
        for c in exit_candidates:
            if all(succ2 not in loop_nodes for succ2 in G.successors(c)):
                return c
        #    (c) 최후수단: 첫 후보 반환
        return next(iter(exit_candidates))

    # =================================================================
    #  During / Post Annotation 처리
    # =================================================================

    def _process_during_annotations(self, stmt, node, cur_vars):
        """
        Statement 실행 후 해당 라인의 During annotations 검증

        Args:
            stmt: 실행된 Statement 객체
            node: 현재 CFGNode
            cur_vars: 현재 변수 환경
        """
        if not self._record_enabled:
            return

        line_no = getattr(stmt, "src_line", None)
        if line_no is None:
            return

        # ═══ CFG 노드에 저장된 intent 검증 (새로운 메커니즘) ═══
        self._process_node_intents(node, cur_vars, line_no)

        # line_info에서 during_annotations 가져오기 (기존 메커니즘)
        line_info = self.an.sa.line_info.get(line_no, {})
        during_annotations = line_info.get('during_annotations', [])

        if not during_annotations:
            return

        # 각 during annotation 검증
        for annot in during_annotations:
            # (2026-10-23, M1) intent 검증은 실행이 아니다 — 평가 중 callee 를 부르더라도(인자식 `amount.div(12)`) UI 용 callee
            #   상태 캡처를 하지 않는다. 예전엔 캡처가 호출 지점 노드에서 그 호출식을 못 찾아 internal error 가 됐다(BoostToken).
            try:
                with self._no_callee_capture():
                    result = self._verify_during_annotation(annot, node, cur_vars)

                # 결과를 analysis_per_line에 기록
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []

                self.an.analysis_per_line[line_no].append({
                    'type': 'during',
                    'annotation_type': annot.annotation_type,
                    'result': result
                })

            except Exception as e:
                # 에러 발생 시 기록
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []

                self.an.analysis_per_line[line_no].append({
                    'type': 'during',
                    'annotation_type': annot.annotation_type,
                    'result': {
                        'status': 'error',
                        'message': f'During annotation processing error: {str(e)}'
                    }
                })

    @__import__("contextlib").contextmanager
    def _no_callee_capture(self):
        """intent 평가 동안 callee 상태 캡처(UI Step Into 용)를 끈다."""
        old = getattr(self.an, "_capture_debug_fcfg", False)
        self.an._capture_debug_fcfg = False
        try:
            yield
        finally:
            self.an._capture_debug_fcfg = old

    def _process_node_intents(self, node, cur_vars, line_no):
        """
        CFG 노드에 저장된 intent 검증 (새로운 메커니즘)

        Args:
            node: CFGNode (intents 리스트 포함)
            cur_vars: 현재 변수 환경
            line_no: 현재 라인 번호 (코드 라인)
        """
        if not hasattr(node, 'intents') or not node.intents:
            return

        # A2 (PROGRESS decision #40): 이 program point 가 도달불가면 clause 검사 없이 Unreachable.
        # env 의 변수 중 하나라도 BOTTOM = 곱집합 공집합 = 도달하는 구체 실행 없음(건전).
        # _is_bottom_env 는 엔진 자신의 infeasibility 기준(:1148)과 동일 → 분기 pruning 판단과 일관.
        # 한계: 구간 도메인이 bottom 으로 판정한 것만 잡음. 파생 변수 상관 소실(x=a+b 후 x·a 제약)은
        # bottom 이 아니라 놓침(기존 한계, A2 가 악화시키지 않음). during 만 처리(post 는 별도 경로).
        if not cur_vars or self._is_bottom_env(cur_vars):
            for intent in node.intents:
                if intent.get("type") != "during":
                    continue
                report_line = intent.get("line_no", line_no)
                print(f"[INTENT UNREACHABLE] Line {report_line}: 경로 조건상 도달 불가")
                self.an.analysis_per_line.setdefault(report_line, []).append({
                    'type': 'during_intent',
                    'clauses': intent.get("clauses", []),
                    'result': {'status': 'unreachable',
                               'message': 'intent 위치 도달 불가 (경로 조건상 실행되지 않음)'}
                })
            return

        guardian = self.an.guardian_verifier

        for intent in node.intents:
            if intent.get("type") != "during":
                continue

            # standalone annotation은 자체 라인 번호 사용, inline은 코드 라인 번호 사용
            report_line = intent.get("line_no", line_no)

            clauses = intent.get("clauses", [])
            logic_ops = intent.get("logic_ops", [])

            try:
                # 각 clause 검증
                results = []
                with self._no_callee_capture():      # (2026-10-23, M1) intent 검증은 실행이 아니다 — 위 주석 참고
                    for clause in clauses:
                        result = self._verify_during_clause_dynamic(clause, node, cur_vars, guardian, line_no)
                        results.append(result)

                # 논리 연산자로 조합
                combined_result = self._combine_logic_results(results, logic_ops)

                # 결과 출력 (annotation 라인 번호로 표시)
                status = combined_result.get("status", "unknown")
                risk = combined_result.get("risk_score", "")
                risk_str = f" [risk={risk}]" if risk != "" else ""
                if status == "violated":
                    print(f"[INTENT VIOLATED] Line {report_line}: {combined_result.get('message', '')}{risk_str}")
                elif status == "satisfied":
                    print(f"[INTENT SATISFIED] Line {report_line}: {combined_result.get('message', '')}{risk_str}")
                else:
                    print(f"[INTENT {status.upper()}] Line {report_line}: {combined_result.get('message', '')}{risk_str}")

                detail_str = self._format_violation_detail(results, clauses)
                if detail_str:
                    print(detail_str)

                # analysis_per_line에 기록 (annotation 라인 번호 기준)
                if report_line not in self.an.analysis_per_line:
                    self.an.analysis_per_line[report_line] = []

                self.an.analysis_per_line[report_line].append({
                    'type': 'during_intent',
                    'clauses': clauses,
                    'result': combined_result
                })

            except Exception as e:
                print(f"[INTENT ERROR] Line {report_line}: {str(e)}")
                if report_line not in self.an.analysis_per_line:
                    self.an.analysis_per_line[report_line] = []
                self.an.analysis_per_line[report_line].append({
                    'type': 'during_intent',
                    'result': {'status': 'error', 'message': str(e)}
                })

    def _verify_during_annotation(self, annot, node, cur_vars):
        """
        During annotation 검증 (CompoundDuringAnnotation 지원)

        Args:
            annot: DuringAnnotation 또는 CompoundDuringAnnotation 객체
            node: CFGNode
            cur_vars: 변수 환경

        Returns:
            검증 결과 딕셔너리
        """
        # CompoundDuringAnnotation 처리
        if isinstance(annot, CompoundDuringAnnotation):
            return self._verify_compound_during(annot, node, cur_vars)

        # 기존 DuringAnnotation 처리 (하위 호환성)
        guardian = self.an.guardian_verifier
        # varRef(Before) 의 sigma_before 조회(cfg_node.before_envs[line_no])를 위해
        # ambient 설정 — evaluate_guardian_expression 이 표현식 트리 어디서든 참조 가능하게.
        guardian._before_cfg_node = node
        guardian._before_line_no = annot.line_no
        atype = annot.annotation_type

        if atype == "beforeAfter":
            return guardian.verify_during_before_after(
                var_ref=annot.var_ref,
                comp_op=annot.comp_op,
                line_no=annot.line_no,
                cfg_node=node
            )

        elif atype == "assignCurrent":
            return guardian.verify_during_assign_current(
                var_ref=annot.var_ref,
                comp_op=annot.comp_op,
                line_no=annot.line_no,
                cfg_node=node
            )

        elif atype == "returnExpression":
            return guardian.verify_during_return_expression(
                comp_op=annot.comp_op,
                value_expr=annot.value_expr,
                line_no=annot.line_no,
                cfg_node=node
            )

        elif atype == "returnVariable":
            return guardian.verify_during_return_variable(
                var_ref=annot.var_ref,
                comp_op=annot.comp_op,
                value_expr=annot.value_expr,
                line_no=annot.line_no,
                cfg_node=node
            )

        elif atype == "directComparison":
            return guardian.verify_during_direct_comparison(
                lhs_expr=annot.lhs_expr,
                comp_op=annot.comp_op,
                rhs_expr=annot.rhs_expr,
                line_no=annot.line_no,
                cfg_node=node
            )

        else:
            return {
                'status': 'error',
                'message': f'Unknown during annotation type: {atype}'
            }

    def _verify_compound_during(self, compound: CompoundDuringAnnotation, node, cur_vars):
        """
        동적 분석: CompoundDuringAnnotation 검증
        debug annotation이 주어진 경우 더 정확한 검증
        """
        guardian = self.an.guardian_verifier
        results = []

        # 각 clause 검증
        for clause in compound.clauses:
            result = self._verify_during_clause_dynamic(clause, node, cur_vars, guardian)
            results.append(result)

        # 논리 연산자로 조합
        return self._combine_logic_results(results, compound.logic_ops)

    def _verify_during_clause_dynamic(self, clause: dict, node, cur_vars, guardian, line_no=None):
        """개별 during clause 동적 검증"""
        kind = clause["kind"]
        if line_no is None:
            # fallback: 노드의 첫 번째 statement에서 라인 번호 추출
            line_no = getattr(node.statements[0], "src_line", 0) if node.statements else 0

        # varRef(Before) 의 sigma_before 조회(cfg_node.before_envs[line_no])를 위해
        # ambient 설정 — evaluate_guardian_expression 이 표현식 트리 어디서든 참조 가능하게.
        guardian._before_cfg_node = node
        guardian._before_line_no = line_no

        if kind == "beforeAfter":
            return guardian.verify_during_before_after(
                var_ref=clause["var"],
                comp_op=clause["op"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "assignCurrent":
            return guardian.verify_during_assign_current(
                var_ref=clause["var"],
                comp_op=clause["op"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "retExpr":
            return guardian.verify_during_return_expression(
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "retIndex":
            return guardian.verify_during_return_index(
                index=clause["index"],
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "retVar":
            return guardian.verify_during_return_variable(
                var_ref=clause["lhs"],
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "direct":
            return guardian.verify_during_direct_comparison(
                lhs_expr=clause["lhs"],
                comp_op=clause["op"],
                rhs_expr=clause["rhs"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "implication":
            return guardian.verify_during_implication(
                antecedent=clause["antecedent"],
                consequent=clause["consequent"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "functionArg":
            # @During transfer.arg[0] > 27 형식
            return guardian.verify_during_function_arg(
                func_name=clause["func_name"],
                arg_index=clause["arg_index"],
                comp_op=clause["op"],
                rhs_expr=clause["rhs"],
                line_no=line_no,
                cfg_node=node
            )
        elif kind == "feasible":
            # @During require feasible / assert feasible
            return guardian.verify_during_feasible(
                target=clause["target"],
                line_no=line_no,
                cfg_node=node,
                cur_vars=cur_vars
            )
        elif kind == "changed":
            # @During changed(x, true/false)
            return guardian.verify_during_changed(
                var_ref=clause["var"],
                expect_changed=clause["expect_changed"],
                line_no=line_no,
                cfg_node=node,
                cur_vars=cur_vars
            )
        else:
            return {"status": "error", "message": f"Unknown clause kind: {kind}"}

    def _process_post_annotations(self, fcfg):
        """
        함수 종료 시 Post annotations 검증

        Args:
            fcfg: FunctionCFG 객체
        """
        if not self._record_enabled:
            return

        # ═══ Exit 노드에 저장된 post intent 검증 (새로운 메커니즘) ═══
        self._process_exit_node_intents(fcfg)

        # 함수 내 모든 post annotations 수집 (기존 메커니즘)
        post_annotations = []
        for line_no, line_info in self.an.sa.line_info.items():
            annots = line_info.get('post_annotations', [])
            post_annotations.extend(annots)

        if not post_annotations:
            return

        # 각 post annotation 검증
        for annot in post_annotations:
            try:
                result = self._verify_post_annotation(annot, fcfg)

                # 결과를 analysis_per_line에 기록
                line_no = annot.line_no
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []

                self.an.analysis_per_line[line_no].append({
                    'type': 'post',
                    'annotation_type': annot.annotation_type,
                    'result': result
                })

            except Exception as e:
                # 에러 발생 시 기록
                line_no = annot.line_no
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []

                self.an.analysis_per_line[line_no].append({
                    'type': 'post',
                    'annotation_type': annot.annotation_type,
                    'result': {
                        'status': 'error',
                        'message': f'Post annotation processing error: {str(e)}'
                    }
                })

    def _process_exit_node_intents(self, fcfg):
        """
        Exit 노드에 저장된 post intent 검증 (새로운 메커니즘)

        Args:
            fcfg: FunctionCFG 객체
        """
        if fcfg is None:
            return

        exit_node = fcfg.get_exit_node() if hasattr(fcfg, 'get_exit_node') else None
        if exit_node is None or not hasattr(exit_node, 'intents'):
            return

        if not exit_node.intents:
            return

        guardian = self.an.guardian_verifier

        # ═══ A2-post: @Post 도달불가 판정 (decision #40 ④ 의 @Post 판) ═══
        # @During(_process_node_intents) 와 같은 기준을, @Post 가 실제로 읽는 env 에 적용.
        #  · predecessor 개수가 아니라 env 를 본다 — debug 입력이 가드와 모순이어도
        #    그래프는 안 끊긴다(preds 그대로). 끊기는 건 env 다.
        #  · _preds 를 먼저 보는 이유 두 가지: (a) 정상 경로로 exit 에 닿는 길이 아예
        #    없으면 그 자체로 도달불가, (b) _exit_env 는 preds 가 없으면 raise 하므로
        #    (fail-loud 전환) 여기서 먼저 걸러야 한다.
        #  · _exit_env 는 _verify_post_clause_dynamic 이 쓰는 바로 그 env →
        #    "엔진은 죽었다는데 verdict 는 살았다" 가 생기지 않는다.
        _unreachable = False
        if not guardian._preds(fcfg, normal_only=True):
            _unreachable = True
        else:
            _exit_env = guardian._exit_env(fcfg, normal_only=True)
            _unreachable = (not _exit_env) or self._is_bottom_env(_exit_env)

        if _unreachable:
            for intent in exit_node.intents:
                if intent.get("type") != "post":
                    continue
                report_line = intent.get("line_no", 0)
                print(f"[POST INTENT UNREACHABLE] Line {report_line}: 경로 조건상 함수 정상 종료 불가")
                self.an.analysis_per_line.setdefault(report_line, []).append({
                    'type': 'post_intent',
                    'clauses': intent.get("clauses", []),
                    'result': {'status': 'unreachable',
                               'message': 'intent 위치 도달 불가 (정상 경로로 함수가 종료되지 않음)'}
                })
            return

        for intent in exit_node.intents:
            if intent.get("type") != "post":
                continue

            clauses = intent.get("clauses", [])
            logic_ops = intent.get("logic_ops", [])
            line_no = intent.get("line_no", 0)

            try:
                # 각 clause 검증
                results = []
                for clause in clauses:
                    result = self._verify_post_clause_dynamic(clause, line_no, fcfg, guardian)
                    results.append(result)

                # 논리 연산자로 조합
                combined_result = self._combine_logic_results(results, logic_ops)

                # 결과 출력
                status = combined_result.get("status", "unknown")
                risk = combined_result.get("risk_score", "")
                risk_str = f" [risk={risk}]" if risk != "" else ""
                if status == "violated":
                    print(f"[POST INTENT VIOLATED] Line {line_no}: {combined_result.get('message', '')}{risk_str}")
                elif status == "satisfied":
                    print(f"[POST INTENT SATISFIED] Line {line_no}: {combined_result.get('message', '')}{risk_str}")
                else:
                    print(f"[POST INTENT {status.upper()}] Line {line_no}: {combined_result.get('message', '')}{risk_str}")

                detail_str = self._format_violation_detail(results, clauses)
                if detail_str:
                    print(detail_str)

                # analysis_per_line에 기록
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []

                self.an.analysis_per_line[line_no].append({
                    'type': 'post_intent',
                    'clauses': clauses,
                    'result': combined_result
                })

            except Exception as e:
                print(f"[POST INTENT ERROR] Line {line_no}: {str(e)}")
                if line_no not in self.an.analysis_per_line:
                    self.an.analysis_per_line[line_no] = []
                self.an.analysis_per_line[line_no].append({
                    'type': 'post_intent',
                    'result': {'status': 'error', 'message': str(e)}
                })

    def _verify_post_annotation(self, annot, fcfg):
        """
        Post annotation 검증 (CompoundPostAnnotation 지원)

        Args:
            annot: PostAnnotation 또는 CompoundPostAnnotation 객체
            fcfg: FunctionCFG

        Returns:
            검증 결과 딕셔너리
        """
        # CompoundPostAnnotation 처리
        if isinstance(annot, CompoundPostAnnotation):
            return self._verify_compound_post(annot, fcfg)

        # 기존 PostAnnotation 처리 (하위 호환성)
        guardian = self.an.guardian_verifier
        # varRef(Entry)/varRef(Assign) 의 sigma_entry/sigma_assign 조회를 위해 ambient 설정
        # (GuardianVerificationEngine._evaluate_snapshot_var_ref 참고).
        guardian._current_fn_cfg = fcfg
        atype = annot.annotation_type

        if atype == "entryExit":
            return guardian.verify_post_entry_exit(
                var_ref=annot.var_ref,
                comp_op=annot.comp_op,
                line_no=annot.line_no,
                fn_cfg=fcfg
            )

        elif atype == "changed":
            return guardian.verify_post_changed(
                var_ref=annot.var_ref,
                expect_changed=getattr(annot, "expect_changed", False),
                line_no=annot.line_no,
                fn_cfg=fcfg
            )

        elif atype == "returnExpression":
            return guardian.verify_post_return_expression(
                comp_op=annot.comp_op,
                value_expr=annot.value_expr,
                line_no=annot.line_no,
                fn_cfg=fcfg
            )

        elif atype == "returnVariable":
            return guardian.verify_post_return_variable(
                var_ref=annot.var_ref,
                comp_op=annot.comp_op,
                value_expr=annot.value_expr,
                line_no=annot.line_no,
                fn_cfg=fcfg
            )

        elif atype == "directComparison":
            return guardian.verify_post_direct_comparison(
                lhs_expr=annot.lhs_expr,
                comp_op=annot.comp_op,
                rhs_expr=annot.rhs_expr,
                line_no=annot.line_no,
                fn_cfg=fcfg
            )

        else:
            return {
                'status': 'error',
                'message': f'Unknown post annotation type: {atype}'
            }

    def _verify_compound_post(self, compound: CompoundPostAnnotation, fcfg):
        """
        동적 분석: CompoundPostAnnotation 검증
        debug annotation이 주어진 경우 더 정확한 검증
        """
        guardian = self.an.guardian_verifier
        results = []

        # 각 clause 검증
        for clause in compound.clauses:
            result = self._verify_post_clause_dynamic(clause, compound.line_no, fcfg, guardian)
            results.append(result)

        # 논리 연산자로 조합
        return self._combine_logic_results(results, compound.logic_ops)

    def _verify_post_clause_dynamic(self, clause: dict, line_no: int, fcfg, guardian):
        """개별 post clause 동적 검증"""
        kind = clause["kind"]

        # varRef(Entry)/varRef(Assign) 의 sigma_entry/sigma_assign 조회를 위해 ambient 설정
        # (GuardianVerificationEngine._evaluate_snapshot_var_ref 참고).
        guardian._current_fn_cfg = fcfg

        if kind == "entryExit":
            return guardian.verify_post_entry_exit(
                var_ref=clause["var"],
                comp_op=clause["op"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "changed":
            return guardian.verify_post_changed(
                var_ref=clause["var"],
                expect_changed=clause["expect_changed"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "retExpr":
            return guardian.verify_post_return_expression(
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "retIndex":
            return guardian.verify_post_return_index(
                index=clause["index"],
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "retVar":
            return guardian.verify_post_return_variable(
                var_ref=clause["lhs"],
                comp_op=clause["op"],
                value_expr=clause["rhs"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "direct":
            return guardian.verify_post_direct_comparison(
                lhs_expr=clause["lhs"],
                comp_op=clause["op"],
                rhs_expr=clause["rhs"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        elif kind == "implication":
            return guardian.verify_post_implication(
                antecedent=clause["antecedent"],
                consequent=clause["consequent"],
                line_no=line_no,
                fn_cfg=fcfg
            )
        else:
            return {"status": "error", "message": f"Unknown clause kind: {kind}"}

    def _combine_logic_results(self, results: list[dict], logic_ops: list[str]) -> dict:
        """
        여러 clause 결과를 논리 연산자로 조합

        Args:
            results: 각 clause의 검증 결과 리스트
            logic_ops: 논리 연산자 리스트 ('&&' 또는 '||')

        Returns:
            조합된 결과 딕셔너리
        """
        if not results:
            return {"status": "error", "message": "No results to combine"}

        if len(results) == 1:
            r = results[0]
            # details 내부의 risk_score를 top-level로 전파
            if r.get("risk_score") is None and r.get("details"):
                rs = r["details"].get("risk_score")
                if rs is not None:
                    r["risk_score"] = rs
            return r

        # 초기 결과
        combined = results[0]
        combined_status = combined.get("status", "unknown")

        for i, result in enumerate(results[1:]):
            op = logic_ops[i] if i < len(logic_ops) else "&&"
            status = result.get("status", "unknown")

            if op == "&&":
                # AND: violated > warning > unknown > error > satisfied
                #   (warning = 증명 불가. interval 도메인에서 흔함 → 누락 시 satisfied 로 오판)
                if combined_status == "violated" or status == "violated":
                    combined_status = "violated"
                elif combined_status == "warning" or status == "warning":
                    combined_status = "warning"
                elif combined_status == "unknown" or status == "unknown":
                    combined_status = "unknown"
                elif combined_status == "error" or status == "error":
                    combined_status = "error"
                else:
                    combined_status = "satisfied"
            elif op == "||":
                # OR: satisfied > warning > error > unknown > violated
                if combined_status == "satisfied" or status == "satisfied":
                    combined_status = "satisfied"
                elif combined_status == "warning" or status == "warning":
                    combined_status = "warning"
                elif combined_status == "error" or status == "error":
                    combined_status = "error"
                elif combined_status == "unknown" or status == "unknown":
                    combined_status = "unknown"
                else:
                    combined_status = "violated"

        # 메시지 조합
        messages = [r.get("message", "") for r in results if r.get("message")]
        combined_msg = " ; ".join(messages) if messages else ""

        # risk_score: 가장 높은 위험도를 전파 (top-level 또는 details 내부에서 추출)
        risk_scores = []
        for r in results:
            rs = r.get("risk_score")
            if rs is None:
                rs = r.get("details", {}).get("risk_score")
            if rs is not None:
                risk_scores.append(rs)
        max_risk = max(risk_scores) if risk_scores else None

        out = {"status": combined_status, "message": combined_msg}
        if max_risk is not None:
            out["risk_score"] = max_risk
        return out

    # ── 상세 출력 헬퍼 ──────────────────────────────────────────────
    @staticmethod
    def _risk_type_label(risk_type: int) -> str:
        return {1: "safe", 2: "one-side", 3: "both-side"}.get(risk_type, "unknown")

    @staticmethod
    def _risk_type_from_score(score) -> int:
        """risk_score(0-10)에서 risk type 역산"""
        if score is None:
            return 0
        score = float(score)
        if score <= 3.3:
            return 1
        elif score <= 6.6:
            return 2
        else:
            return 3

    @staticmethod
    def _is_literal_expr(expr) -> bool:
        """Expression 객체가 순수 리터럴(상수)인지 판별"""
        if expr is None:
            return False
        return (getattr(expr, "literal", None) is not None
                and getattr(expr, "operator", None) is None
                and getattr(expr, "identifier", None) is None)

    @staticmethod
    def _fmt_val(v: str) -> str:
        """'UnsignedIntegerInterval([0, 100])' → '[0, 100]' 로 간결화"""
        import re
        m = re.search(r'\[([^\]]*)\]', v)
        return f"[{m.group(1)}]" if m else v

    def _format_violation_detail(self, results: list[dict], clauses: list[dict]) -> str:
        """각 clause 결과의 상세 정보를 포맷팅하여 반환"""
        lines = []
        for i, result in enumerate(results):
            details = result.get("details", {})
            kind = result.get("kind", "")
            clause = clauses[i] if i < len(clauses) else {}
            risk_score = details.get("risk_score")
            risk_type = self._risk_type_from_score(risk_score) if risk_score is not None else None
            risk_label = self._risk_type_label(risk_type) if risk_type else None

            prefix = "  "
            if len(results) > 1:
                prefix = f"  [{i+1}] "

            fv = self._fmt_val

            if kind == "duringAssignCurrent":
                lines.append(f"{prefix}Assign  = {fv(details.get('assign_value', '?'))}")
                lines.append(f"{prefix}Current = {fv(details.get('current_value', '?'))}")
            elif kind == "duringBeforeAfter":
                lines.append(f"{prefix}Before = {fv(details.get('before', '?'))}")
                lines.append(f"{prefix}After  = {fv(details.get('after', '?'))}")
            elif kind in ("postEntryExit", "postChanged"):
                lines.append(f"{prefix}Entry = {fv(details.get('entry_value', '?'))}")
                lines.append(f"{prefix}Exit  = {fv(details.get('exit_value', '?'))}")
            elif kind in ("duringDirectCmp", "postDirectCmp"):
                lhs_val = fv(details.get("lhs", details.get("lhs_value", "?")))
                rhs_val = fv(details.get("rhs", details.get("rhs_value", "?")))
                # RHS가 리터럴이면 Analysis/Intent, 아니면 LHS/RHS
                rhs_expr = clause.get("rhs")
                if rhs_expr is not None and self._is_literal_expr(rhs_expr):
                    lines.append(f"{prefix}Analysis = {lhs_val}")
                    lines.append(f"{prefix}Intent   = {rhs_val}")
                else:
                    lines.append(f"{prefix}LHS = {lhs_val}")
                    lines.append(f"{prefix}RHS = {rhs_val}")
            elif kind in ("duringRetExpr", "postRetExpr",
                          "duringRetIndex", "postRetIndex",
                          "duringRetVar", "postRetVar"):
                ret_val = fv(details.get("return_value", details.get("return_join",
                          details.get("indexed_join", details.get("actual", "?")))))
                rhs_val = fv(details.get("expected", details.get("rhs_value", "?")))
                lines.append(f"{prefix}Analysis = {ret_val}")
                lines.append(f"{prefix}Intent   = {rhs_val}")
            elif kind in ("duringFunctionArg",):
                lines.append(f"{prefix}Analysis = {fv(details.get('arg_value', '?'))}")
                lines.append(f"{prefix}Intent   = {fv(details.get('rhs_value', '?'))}")
            elif kind in ("duringImplication", "postImplication"):
                ant = details.get("antecedent", {})
                con = details.get("consequent", {})
                ant_status = ant.get("status", "?") if isinstance(ant, dict) else str(ant)
                con_status = con.get("status", "?") if isinstance(con, dict) else str(con)
                logic = details.get("logic")
                if logic == "vacuous-true":
                    lines.append(f"{prefix}Antecedent = false (vacuous truth)")
                else:
                    lines.append(f"{prefix}Antecedent = {ant_status}")
                    lines.append(f"{prefix}Consequent = {con_status}")
                risk_label = None  # implication은 risk type 별도 미표시

            if risk_label:
                lines.append(f"{prefix}Risk: Type {risk_type} ({risk_label})")

        return "\n".join(lines) if lines else ""
