"""(LOG_impl I-137) Engine.py 루프 본문 return 수정 적용 — 각 old 가 정확히 한 번 나와야 한다(LF 파일)."""
import sys
P = "Interpreter/Engine.py"
src = open(P, "rb").read().decode("utf-8")
assert "\r\n" not in src
EDITS = []

# (1) worklist 의 반환값 누산기 = list + 루프 안 return 값 칸
EDITS.append(("""        work = deque([start_block])
        visited: set[CFGNode] = set()
        return_values = []
""", """        work = deque([start_block])
        visited: set[CFGNode] = set()
        return_values = _ReturnAcc()
"""))

# (2) 루프 fixpoint 동안 실행된 return 을 모은다 — return 문마다 마지막(수렴한) 값
EDITS.append(("""                elif node.condition_node_type in ["while", "for", "do_while"]:
                    exit_node = self.fixpoint(node)
""", """                elif node.condition_node_type in ["while", "for", "do_while"]:
                    # (2026-12-15 사용자 승인, DECISIONS D2-45) 루프 본문의 return — fixpoint 는 ret_acc 없이 문장을 돌리므로 그 값이 반환값
                    #   join 에서 빠졌다(호출자는 0 값 폴백, SpaceMonkey._tokenTransfer). fixpoint 동안 실행된 return 문마다 마지막 값
                    #   (수렴한 입력 환경에서 계산한 값)을 이 프레임의 누산기에 더한다. 프레임마다 새 칸이라 호출·회차 사이에 새지 않는다.
                    _sink = {}
                    self._loop_ret_sinks.append(_sink)
                    try:
                        exit_node = self.fixpoint(node)
                    finally:
                        self._loop_ret_sinks.pop()
                    return_values.loop_vals.extend(_sink.values())
"""))

# (3) _interpret_return — ret_acc 가 없으면(fixpoint 경로) 현재 루프 칸에 적는다
EDITS.append(("""        exit_node = self.an.current_target_function_cfg.get_exit_node()
        exit_node.return_vals[stmt.src_line] = r_val
        if ret_acc is not None:
            ret_acc.append(r_val); ret_acc.append("__STOP__")
        return variables
""", """        exit_node = self.an.current_target_function_cfg.get_exit_node()
        exit_node.return_vals[stmt.src_line] = r_val
        if ret_acc is not None:
            ret_acc.append(r_val); ret_acc.append("__STOP__")
        elif self._loop_ret_sinks:
            # (2026-12-15, D2-45) 루프 fixpoint 안의 return — 같은 문장의 뒤 평가가 앞 평가를 덮는다(입력 환경이 넓어지기만 하거나
            #   narrowing 으로 좁아진 수렴값). 호출된 callee 는 자기 _run_worklist 가 새 칸을 쓴다.
            self._loop_ret_sinks[-1][id(stmt)] = r_val
        return variables
"""))

# (4) _extract_return_value — 명시 return(루프 안·밖) ∪ 본문 끝 도달(암묵 반환)을 join
EDITS.append(("""        if len(return_values) == 0:
            if fcfg.return_vars:
                _log_implicit_return(fcfg.return_vars)
""", """        # (2026-12-15 사용자 승인, D2-45) 반환값 = 실행된 모든 return 의 join — worklist 의 return(루프 밖) ∪ 루프 fixpoint 의
        #   return ∪ 본문 끝 도달(암묵 반환: 이름 있는 반환 변수 또는 0 값). 예전엔 (1) 루프 안 return 이 빠졌고 (2) 명시 return 이
        #   하나라도 있으면 본문 끝 도달 경로를 보지 않았다(`if (k > 5) return 7; r = rT;` 가 7 만 반환).
        explicit = [rv for rv in return_values if not (isinstance(rv, str) and rv == "__STOP__")]
        if not explicit and fcfg.return_vars and getattr(return_values, "loop_vals", None):
            _log_implicit_return(fcfg.return_vars)      # 기록은 예전과 같게(루프 밖 return 이 없으면 암묵 반환 기록)
        explicit += list(getattr(return_values, "loop_vals", None) or [])
        if explicit:
            if getattr(fcfg, "return_types", None) or fcfg.return_vars:
                if self._falls_through(fcfg):
                    implicit = self._implicit_return_value(fcfg)
                    if implicit is not None:
                        explicit.append(implicit)
            joined_ret = explicit[0]
            for rv in explicit[1:]:
                joined_ret = self._join_return_value(joined_ret, rv, fcfg)
            return joined_ret
        if len(return_values) == 0:
            if fcfg.return_vars:
                _log_implicit_return(fcfg.return_vars)
"""))

# (5) RETURN.return_vals 읽기 제거 — 아무도 쓰지 않는 칸(쓰기는 EXIT.return_vals 뿐)
EDITS.append(("""            else:
                exit_retvals = list(fcfg.get_return_exit_node().return_vals.values())
                if exit_retvals:
                    joined = exit_retvals[0]
                    for v in exit_retvals[1:]:
                        joined = self._join_return_value(joined, v, fcfg)
                    return joined
                # (2026-11-30)""", """            else:
                # (2026-12-15, D2-45) 예전엔 여기서 RETURN 노드의 return_vals 를 읽었다 — 그 칸은 아무도 쓰지 않아(쓰기는
                #   _interpret_return 의 EXIT.return_vals 뿐) 늘 비었고, 루프 안 return 만 있는 callee 가 아래 0 값으로 떨어졌다.
                # (2026-11-30)"""))

# (6) 이전 분기(len ≥ 1) — 위에서 모두 처리하므로 남은 경우는 return_values 가 "__STOP__" 뿐인 경우
EDITS.append(("""        elif len(return_values) == 1:
            return return_values[0]
        else:
            filtered_values = [rv for rv in return_values if not (isinstance(rv, str) and rv == "__STOP__")]
            if not filtered_values:
                return None
            joined_ret = filtered_values[0]
            for rv in filtered_values[1:]:
                joined_ret = self._join_return_value(joined_ret, rv, fcfg)
            return joined_ret

    def _join_return_value(self, a, b, fcfg: FunctionCFG):""", """        return None

    def _implicit_return_value(self, fcfg: FunctionCFG):
        \"\"\"(2026-12-15, D2-45) 본문 끝 도달(암묵 반환)의 값 — 이름 있는 반환 변수(EXIT 동기화 값) 또는 선언 타입의 0 값.\"\"\"
        if fcfg.return_vars:
            def _rv_value(rv):
                if isinstance(rv, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                    return rv
                return rv.value
            if len(fcfg.return_vars) == 1:
                return _rv_value(fcfg.return_vars[0])
            return [_rv_value(rv) for rv in fcfg.return_vars]
        rts = list(getattr(fcfg, "return_types", None) or [])
        if rts:
            zs = [self._zero_value_of_type(t) for t in rts]
            return zs[0] if len(zs) == 1 else zs
        return None

    def _falls_through(self, fcfg: FunctionCFG) -> bool:
        \"\"\"(2026-12-15, D2-45) return 문을 지나지 않고 EXIT 에 닿는 도달 가능한 경로가 있는가(본문 끝 도달·modifier 가 `_` 를
        건너뛴 경로). 도달 가능 = 노드 환경이 비지 않고 ⊥ 아님. return 노드는 끊는다 — modifier 합성본에서는 return 이 `_` 다음으로
        이어져 EXIT 에 닿기 때문이다. 간선 조건까지 보지 않으므로 넓게 잡는다(그만큼 0 값·반환 변수 값이 더 join 될 뿐).\"\"\"
        G = fcfg.graph
        exit_n, entry = fcfg.get_exit_node(), fcfg.get_entry_node()

        def _live(n):
            v = getattr(n, "variables", None) or {}
            return bool(v) and not self._is_bottom_env(v)

        def _is_ret(n):
            return any(getattr(st, "statement_type", None) == "return" for st in (getattr(n, "statements", None) or []))

        if entry not in G or exit_n not in G or not _live(entry):
            return False
        seen, stack = {entry}, [entry]
        while stack:
            u = stack.pop()
            for v in G.successors(u):
                if v is exit_n:
                    return True
                if v in seen or not _live(v) or _is_ret(v):
                    continue
                seen.add(v)
                stack.append(v)
        return False

    def _join_return_value(self, a, b, fcfg: FunctionCFG):"""))

# (7) 누산기 클래스 + 엔진 속성
EDITS.append(("""    def _run_worklist(self, fcfg: FunctionCFG, start_block) -> list:
""", """    @property
    def _loop_ret_sinks(self) -> list:
        \"\"\"(2026-12-15, D2-45) 진행 중인 루프 fixpoint 마다 return 값 칸(stmt id → 값). 맨 위 = 지금 해석 중인 루프.\"\"\"
        s = self.__dict__.get("_loop_ret_sinks_")
        if s is None:
            s = self.__dict__["_loop_ret_sinks_"] = []
        return s

    def _run_worklist(self, fcfg: FunctionCFG, start_block) -> list:
"""))

for old, new in EDITS:
    n = src.count(old)
    assert n == 1, (n, old[:80])
    src = src.replace(old, new)

# 모듈 수준 누산기 클래스 — 첫 class 정의 앞에
anchor = "\nclass Engine"
assert src.count(anchor) == 1, src.count(anchor)
src = src.replace(anchor, """

class _ReturnAcc(list):
    \"\"\"(2026-12-15, D2-45) worklist 의 반환값 누산기. 리스트 = 루프 밖 return(+ "__STOP__" 표지), loop_vals = 루프 fixpoint 안 return.\"\"\"
    def __init__(self):
        super().__init__()
        self.loop_vals = []
""" + anchor, 1)
open(P, "wb").write(src.encode("utf-8"))
print("applied", len(EDITS) + 1)
