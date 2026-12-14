"""(LOG_impl I-140 보정 1, VERIFY_I-2026-12-14-140) 상태 변수 값 별칭은 쓰기를 지배하는 직선 경로에서만 — 갈래·반복 범위를 나오면 그 안에서 만든 별칭을 지운다."""
import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit
AC = "evaluation/Dataset/ast_conds.py"
edit(AC, [
("""        self._state_alias, self._sstore_seen = {}, False
""",
"""        self._state_alias, self._sstore_seen = {}, False
        # (27-63 보정, VERIFY_I-2026-12-14-140) 별칭은 쓰기를 지배하는 직선 경로에서만 — 갈래·반복 범위 번호 스택. 별칭은 만든 때의 스택을 들고,
        #   범위를 나오면 그 범위 안에서 만든 별칭을 지운다(뿌리는 _written_any 에 남아 그 뒤 호출은 "unres").
        self._scope_stack, self._scope_seq = [], 0
"""),
("""            self._unchecked += t == "UncheckedBlock"
            for ch in _sorted_children(n):
                self._walk(ch, subst, depth, via, ctx_fn)
            self._unchecked -= t == "UncheckedBlock"
            if loop:
                self._loops.pop()
                self._loops_any.pop()
            if t == "FunctionCall" and depth < EXT_DEPTH:
                self._descend(n, subst, depth, via, ctx_fn)
            self._arith_off = True""",
"""            self._unchecked += t == "UncheckedBlock"
            for ch in _sorted_children(n):
                self._walk_child(n, ch, subst, depth, via, ctx_fn)
            self._unchecked -= t == "UncheckedBlock"
            if loop:
                self._loops.pop()
                self._loops_any.pop()
            if t == "FunctionCall" and depth < EXT_DEPTH:
                self._descend(n, subst, depth, via, ctx_fn)
            self._arith_off = True"""),
("""        self._unchecked += t == "UncheckedBlock"
        for ch in _sorted_children(n):
            self._walk(ch, subst, depth, via, ctx_fn)
        self._unchecked -= t == "UncheckedBlock"
        if loop:
            self._loops.pop()
            self._loops_any.pop()
        if t == "FunctionCall" and depth < EXT_DEPTH:
            self._descend(n, subst, depth, via, ctx_fn)
        self._post(n, subst)

    def _local_decl(self, ident):""",
"""        self._unchecked += t == "UncheckedBlock"
        for ch in _sorted_children(n):
            self._walk_child(n, ch, subst, depth, via, ctx_fn)
        self._unchecked -= t == "UncheckedBlock"
        if loop:
            self._loops.pop()
            self._loops_any.pop()
        if t == "FunctionCall" and depth < EXT_DEPTH:
            self._descend(n, subst, depth, via, ctx_fn)
        self._post(n, subst)

    @staticmethod
    def _is_branch_child(n, ch):
        \"\"\"(27-63 보정) ch 가 n 의 갈래·반복 범위인가 — if 의 참·거짓 몸, 반복 문장의 모든 자식(초기식 포함, 보수적), 삼항의 두 갈래,
        `&&`·`||` 의 오른쪽, try 의 catch·성공 절.\"\"\"
        t = n.get("nodeType")
        if t == "IfStatement":
            return ch is n.get("trueBody") or ch is n.get("falseBody")
        if t in ("WhileStatement", "ForStatement", "DoWhileStatement"):
            return True
        if t == "Conditional":
            return ch is n.get("trueExpression") or ch is n.get("falseExpression")
        if t == "BinaryOperation" and n.get("operator") in ("&&", "||"):
            return ch is n.get("rightExpression")
        if t == "TryStatement":
            return any(ch is c for c in (n.get("clauses") or []))
        return False

    def _walk_child(self, n, ch, subst, depth, via, ctx_fn):
        \"\"\"자식 하나를 걷는다. (27-63 보정) 갈래·반복 범위면 범위 번호를 쌓고, 나올 때 그 안에서 만든 상태 변수 값 별칭을 지운다
        (callee 를 그 범위 안에서 불렀으면 callee 안 별칭도 — 스택을 그대로 들고 내려간다).\"\"\"
        if not self._is_branch_child(n, ch):
            self._walk(ch, subst, depth, via, ctx_fn)
            return
        self._scope_seq += 1
        sid = self._scope_seq
        self._scope_stack.append(sid)
        try:
            self._walk(ch, subst, depth, via, ctx_fn)
        finally:
            self._scope_stack.pop()
            for k in [k for k, v in self._state_alias.items() if sid in v[4]]:
                self._state_alias.pop(k)

    def _local_decl(self, ident):"""),
("""                self._state_alias[d["id"]] = (n.get("rightHandSide"), subst, self._is_value_state(d, self.ast), d.get("name"))""",
"""                self._state_alias[d["id"]] = (n.get("rightHandSide"), subst, self._is_value_state(d, self.ast), d.get("name"),
                                              frozenset(self._scope_stack))"""),
])
T = "temp/test_gen_cases.py"
edit(T, [
("""    function wroteUnres(address nt, uint256 k) external {
        tokW = k > 3 ? nt : msg.sender;
        resG = uint112(ITS(tokW).totalSupply());
    }
""",
"""    function wroteUnres(address nt, uint256 k) external {
        tokW = k > 3 ? nt : msg.sender;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteInBranch(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
        }
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteThenElse(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
        } else {
            resG = uint112(ITS(tokW).totalSupply());
        }
    }
    function wroteInLoop(address nt, uint256 k) external {
        for (uint256 i = 0; i < k; i++) {
            tokW = nt;
        }
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteInBranchUse(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
            resG = uint112(ITS(tokW).totalSupply());
        }
    }
"""),
("""    b, inv, errs = run("amb2Like", [U("i")])
    ex = {x["slot"]: x for x in b["externals"]}
    MC.annotate_unfilled(b)""",
"""    # (27-63 보정, VERIFY_I-2026-12-14-140) 갈래·반복 안의 쓰기는 별칭으로 남지 않는다 — 그 뒤(밖)·다른 갈래의 호출은 주소 없음
    for fn in ("wroteInBranch", "wroteThenElse", "wroteInLoop"):
        b, inv, errs = run(fn, [A("nt"), U("k")])
        ra_ = recv_of(b, "ITS(tokW).totalSupply()")
        check("(27-63 보정) %s — 갈래·반복 안 쓰기 뒤(밖) 또는 다른 갈래의 호출은 수신자 주소 없음(nt·진입 tokW 어느 쪽으로도 풀지 않음)" % fn,
              ra_ is None and "ITS(tokW).totalSupply()" in {e["slot"] for e in b["externals"]} and not errs,
              (ra_, [e["slot"] for e in b["externals"]], errs))
    b, inv, errs = run("wroteInBranchUse", [A("nt"), U("k")])
    ra_ = recv_of(b, "ITS(tokW).totalSupply()")
    check("(27-63 보정) 같은 갈래 안에서 쓰고 부르면 그 쓰기가 지배한다 — 수신자 주소 = nt",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"] and not errs, (ra_, b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("amb2Like", [U("i")])
    ex = {x["slot"]: x for x in b["externals"]}
    MC.annotate_unfilled(b)"""),
])
print("applied")
