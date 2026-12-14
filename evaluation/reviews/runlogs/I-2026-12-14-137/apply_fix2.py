"""(LOG_impl I-137) 2단계: 암묵 반환 값 = return 을 지나지 않고 EXIT 에 닿는 선행들의 환경(값 타입 반환 변수)."""
P = "Interpreter/Engine.py"
src = open(P, "rb").read().decode("utf-8")
EDITS = [
("""            if getattr(fcfg, "return_types", None) or fcfg.return_vars:
                if self._falls_through(fcfg):
                    implicit = self._implicit_return_value(fcfg)
                    if implicit is not None:""",
"""            if getattr(fcfg, "return_types", None) or fcfg.return_vars:
                fall_env = self._fall_through_env(fcfg)
                if fall_env is not None:
                    implicit = self._implicit_return_value(fcfg, fall_env)
                    if implicit is not None:"""),
("""    def _implicit_return_value(self, fcfg: FunctionCFG):
        \"\"\"(2026-12-15, D2-45) 본문 끝 도달(암묵 반환)의 값 — 이름 있는 반환 변수(EXIT 동기화 값) 또는 선언 타입의 0 값.\"\"\"
        if fcfg.return_vars:
            def _rv_value(rv):
                if isinstance(rv, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                    return rv
                return rv.value""",
"""    def _implicit_return_value(self, fcfg: FunctionCFG, fall_env: dict):
        \"\"\"(2026-12-15, D2-45) 본문 끝 도달(암묵 반환)의 값 — 이름 있는 반환 변수 또는 선언 타입의 0 값.
        값 타입 반환 변수는 본문 끝 경로의 환경(fall_env)에서 읽는다 — EXIT 환경은 return 경로까지 합쳐 그때의 반환 변수 값
        (대개 0)이 섞인다. 복합·storage 반환 변수는 EXIT 동기화 값 그대로(_sync_named_return_vars, 넓을 뿐 빠지지 않는다).\"\"\"
        if fcfg.return_vars:
            def _rv_value(rv):
                if isinstance(rv, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                    return rv
                src = fall_env.get(getattr(rv, "identifier", None))
                if src is not None and not isinstance(src, (StructVariable, ArrayVariable, MappingVariable, StorageRef)):
                    return getattr(src, "value", src)
                return rv.value"""),
("""    def _falls_through(self, fcfg: FunctionCFG) -> bool:
        \"\"\"(2026-12-15, D2-45) return 문을 지나지 않고 EXIT 에 닿는 도달 가능한 경로가 있는가(본문 끝 도달·modifier 가 `_` 를
        건너뛴 경로). 도달 가능 = 노드 환경이 비지 않고 ⊥ 아님. return 노드는 끊는다 — modifier 합성본에서는 return 이 `_` 다음으로
        이어져 EXIT 에 닿기 때문이다. 간선 조건까지 보지 않으므로 넓게 잡는다(그만큼 0 값·반환 변수 값이 더 join 될 뿐).\"\"\"""",
"""    def _fall_through_env(self, fcfg: FunctionCFG):
        \"\"\"(2026-12-15, D2-45) return 문을 지나지 않고 EXIT 에 닿는 도달 가능한 경로(본문 끝 도달·modifier 가 `_` 를 건너뛴 경로)의
        EXIT 선행 환경 join. 그런 경로가 없으면 None. 도달 가능 = 노드 환경이 비지 않고 ⊥ 아님. return 노드는 끊는다 — modifier
        합성본에서는 return 이 `_` 다음으로 이어져 EXIT 에 닿기 때문이다. 간선 조건까지 보지 않으므로 넓게 잡는다(그만큼 0 값·반환
        변수 값이 더 join 될 뿐, 빠지지 않는다).\"\"\""""),
("""        if entry not in G or exit_n not in G or not _live(entry):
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
        return False""",
"""        if entry not in G or exit_n not in G or not _live(entry):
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
        return env"""),
]
for old, new in EDITS:
    n = src.count(old); assert n == 1, (n, old[:70])
    src = src.replace(old, new)
assert "_falls_through" not in src
open(P, "wb").write(src.encode("utf-8"))
print("applied", len(EDITS))
