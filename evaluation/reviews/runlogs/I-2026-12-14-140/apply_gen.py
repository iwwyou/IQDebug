"""(LOG_impl I-140) 생성기 d2-b.15 — 호출 전에 다시 쓰인 상태 변수 뿌리의 외부 호출 수신자(CErc20.initialize). CRLF 도우미로 고친다."""
import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit

AC = "evaluation/Dataset/ast_conds.py"
edit(AC, [
("""        self._ptr_alias = {}                  # 지역 storage 포인터 선언 id → (초기화식, 치환) — `ReserveData storage reserve = reservesData[asset];`
""",
"""        self._ptr_alias = {}                  # 지역 storage 포인터 선언 id → (초기화식, 치환) — `ReserveData storage reserve = reservesData[asset];`
        # (d2-b.15, DECISIONS 27-63 — LOG_impl I-140) 상태 변수 값 별칭: 선언 id → (오른쪽 식, 치환, 값 타입인가, 이름) — `underlying = underlying_;` 뒤
        #   `EIP20Interface(underlying).f()` 의 수신자를 쓴 값으로 푼다. 그 뿌리의 다른 쓰기는 별칭을 지운다. Yul sstore 를 지나면 모든 뿌리를 쓰인 것으로 본다.
        self._state_alias, self._sstore_seen = {}, False
        self.recv_written_sites = {}          # IReturn 칸 키(공백 없는 호출 지점 원문) → "alias" | "unres" — 수신자 뿌리가 호출 전에 쓰였다
"""),
("""        t = n.get("nodeType")
        self._note_arith(n, subst)                          # (I-106) 쓰기 기록보다 먼저 — `x -= y` 의 x 는 이 자리에서 아직 진입 값
        if t == "InlineAssembly" and "'sstore'" in str(n.get("AST")):
            self._written_any.add("*")                      # (I-117) Yul sstore — 어느 뿌리인지 모른다
""",
"""        t = n.get("nodeType")
        self._note_arith(n, subst)                          # (I-106) 쓰기 기록보다 먼저 — `x -= y` 의 x 는 이 자리에서 아직 진입 값
        if t == "InlineAssembly" and "'sstore'" in str(n.get("AST")):
            self._written_any.add("*")                      # (I-117) Yul sstore — 어느 뿌리인지 모른다
            self._sstore_seen = True                        # (27-63) 값 타입 상태 변수도 덮을 수 있다
            self._state_alias.clear()
        if t == "Assignment" or (t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete")):
            self._note_state_alias(n, subst)                # (27-63) 상태 변수 값 별칭
"""),
("""    def _write_any(self, lhs, into=None):""",
"""    @staticmethod
    def _is_value_state(d, ast):
        \"\"\"(27-63) 상태 변수 선언 d 가 값 타입(정수·bool·주소·bytesN·enum·컨트랙트/인터페이스 타입)인가 — storage 포인터를 거친 쓰기로는 바뀌지 않는다.\"\"\"
        tn = d.get("typeName") or {}
        if tn.get("nodeType") == "ElementaryTypeName":
            return tn.get("name") not in ("string", "bytes")
        if tn.get("nodeType") == "UserDefinedTypeName":
            rd = ast.nodes.get(tn.get("referencedDeclaration")) or {}
            return rd.get("nodeType") in ("EnumDefinition", "ContractDefinition")
        return False

    def _note_state_alias(self, n, subst):
        \"\"\"(d2-b.15, 27-63) 쓰기 하나: 그 뿌리의 상태 변수 값 별칭을 지우고, `v = e;`(왼쪽이 상태 변수 이름 하나)면 새 별칭 v → e.
        storage 지역·파라미터를 거친 쓰기(뿌리 "*")는 값 타입이 아닌 상태 변수의 별칭만 지운다.\"\"\"
        lhs = n.get("leftHandSide") if n.get("nodeType") == "Assignment" else n.get("subExpression")
        roots = set()
        self._write_any(lhs, roots)
        for k in [k for k, v in self._state_alias.items() if v[3] in roots or ("*" in roots and not v[2])]:
            self._state_alias.pop(k)
        if n.get("nodeType") == "Assignment" and n.get("operator") == "=" and (lhs or {}).get("nodeType") == "Identifier":
            d = self.ast.nodes.get(lhs.get("referencedDeclaration"))
            if d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable"):
                self._state_alias[d["id"]] = (n.get("rightHandSide"), subst, self._is_value_state(d, self.ast), d.get("name"))

    def _recv_written(self, base, subst):
        \"\"\"(d2-b.15, 27-63) 외부 호출 수신자 식의 뿌리 상태 변수가 이 호출 전에(순회 순서 — callee 안 쓰기 포함) 쓰였으면
        ("alias", 쓴 값을 진입 이름 식으로) | ("unres",), 쓰이지 않았으면 None. 형변환·괄호·callee 파라미터 치환을 벗긴 식이 상태 변수 이름 하나이고
        별칭이 있을 때만 푼다. 값 타입 상태 변수는 이름으로 쓰인 것만 세고, 그 밖은 storage 지역·파라미터를 거친 쓰기("*")도 센다.\"\"\"
        x, s = base, subst
        for _ in range(16):
            t = (x or {}).get("nodeType")
            if t == "TupleExpression" and len(x.get("components") or []) == 1:
                x = x["components"][0]
                continue
            if t == "FunctionCall" and x.get("kind") == "typeConversion" and len(x.get("arguments") or []) == 1:
                x = x["arguments"][0]
                continue
            if t == "Identifier":
                d = self.ast.nodes.get(x.get("referencedDeclaration"))
                if d is not None and d["id"] in s:
                    x, s = s[d["id"]]
                    continue
            break
        plain = (x or {}).get("nodeType") == "Identifier"
        r = x
        while isinstance(r, dict) and r.get("nodeType") in ("MemberAccess", "IndexAccess"):
            r = r.get("expression") if r.get("nodeType") == "MemberAccess" else r.get("baseExpression")
        if not (isinstance(r, dict) and r.get("nodeType") == "Identifier"):
            return None
        d = self.ast.nodes.get(r.get("referencedDeclaration"))
        if d is None or d.get("nodeType") != "VariableDeclaration" or not d.get("stateVariable") or d.get("constant"):
            return None
        name = d.get("name")
        if not (name in self._written_any or self._sstore_seen
                or ("*" in self._written_any and not self._is_value_state(d, self.ast))):
            return None
        if plain and d["id"] in self._state_alias:
            a, s2 = self._state_alias[d["id"]][:2]
            txt = self._render_alias(a, s2)
            if txt:
                return ("alias", txt)
        return ("unres",)

    def recv_written(self):
        \"\"\"(d2-b.15, 27-63) 수신자 뿌리가 호출 전에 쓰인 IReturn 칸 키 → "alias"(모든 그런 지점을 쓴 값으로 풂) | "unres"(못 푼 지점이 있음).\"\"\"
        return dict(self.recv_written_sites)

    def _write_any(self, lhs, into=None):"""),
("""        recv = self._render_alias(base, subst) or self._recv_via_return(base, subst)
        ident = ((recv or ("raw", _raw(base))),)""",
"""        recv = self._render_alias(base, subst) or self._recv_via_return(base, subst)
        wr = self._recv_written(base, subst)
        if wr is not None:
            # (d2-b.15, 27-63) 수신자 뿌리 상태 변수가 호출 전에 다시 쓰였다 — 진입 값이 아니라 쓴 값(풀 수 있으면)이 수신자다(CErc20.initialize
            #   `underlying = underlying_; EIP20Interface(underlying).totalSupply();`). 예전엔 진입 저장값으로 풀어 하네스 cg2_receiver_mismatch.
            recv = wr[1] if wr[0] == "alias" else None
            k = text.replace(" ", "")
            if self.recv_written_sites.get(k) != "unres":
                self.recv_written_sites[k] = wr[0]
        ident = ((recv or ("raw", _raw(base))),)"""),
])

MCP = "evaluation/Dataset/make_cases.py"
edit(MCP, [
("""                 ireturn_varying=None, contract_calls=None, iface_args=None, recv_resolved=None,
""",
"""                 ireturn_varying=None, contract_calls=None, iface_args=None, recv_resolved=None, recv_written=None,
"""),
("""        self.recv_resolved = dict(recv_resolved or {})
""",
"""        self.recv_resolved = dict(recv_resolved or {})
        # (d2-b.15, DECISIONS 27-63) 수신자 뿌리 상태 변수가 호출 전에 다시 쓰인 IReturn 칸 키 → "alias" | "unres" — 진입 값으로 풀지 않는다
        self.recv_written = dict(recv_written or {})
"""),
("""        recv, fn, acc = sk
        v = self._recv_alias(recv)
        if v is None:""",
"""        recv, fn, acc = sk
        cst0 = _call_site_text(key)
        site = cst0
        if cst0 not in self.iface_args:
            cand0 = [t for t in self.iface_args if _strip_args(t) == _strip_args(cst0)]
            site = cand0[0] if len(cand0) == 1 else None
        wr = self.recv_written.get(site) if site is not None else None
        if wr is not None:
            # (d2-b.15, 27-63) 수신자 뿌리가 호출 전에 다시 쓰였다 — 모든 그런 지점이 같은 쓴 값으로 풀렸을 때만 그 주소, 아니면 주소 없음
            #   (하네스가 실행 때 정한다 — 27-37: 못 푼 수신자 행을 ⊤ 로 비우지 않는다. 값이 다른 주소 없는 행끼리는 아래 receiver_unresolved 규칙)
            rs = self.recv_resolved.get(site) or set()
            v = self._recv_alias(next(iter(rs))) if wr == "alias" and len(rs) == 1 else None
            return {"receiver": recv, "receiver_address": v, "function": fn,
                    "returns": acc or None, "args": "any"}
        v = self._recv_alias(recv)
        if v is None:"""),
])

GC = "evaluation/Dataset/gen_cases.py"
edit(GC, [
("""                  "recv_resolved": walk.recv_resolved() if walk is not None else {},
""",
"""                  "recv_resolved": walk.recv_resolved() if walk is not None else {},
                  "recv_written": walk.recv_written() if walk is not None else {},      # (d2-b.15, 27-63)
"""),
])

BPF = "evaluation/Dataset/base_point.py"
edit(BPF, [
("""VERSION = "d2-b.14"  # d2-b.14""",
"""VERSION = "d2-b.15"  # d2-b.15 (2026-12-15, 생성기 결함 수정 — 검증 세션 전달 tuning_v4 하네스 H2 cg2_receiver_mismatch, LOG_impl I-140, DECISIONS 27-63):
#   외부 호출 수신자 식의 뿌리 상태 변수가 호출 전에 대상 몸(callee 포함) 안에서 다시 쓰이면 진입 저장값으로 풀지 않는다 — `v = e;` 의 e 로 풀 수 있으면 그 주소,
#   아니면 receiver_address 없음(CErc20.initialize `underlying = underlying_; EIP20Interface(underlying).totalSupply();`).
# d2-b.14"""),
])
print("applied")
