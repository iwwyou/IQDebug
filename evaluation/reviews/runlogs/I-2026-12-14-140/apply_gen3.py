"""(LOG_impl I-142 안 보정 v3) 별칭은 만든 자리에서 오른쪽 값을 푼 글로 남긴다 — 오른쪽이 이미 다시 쓰인 상태 변수를 거치면 그 별칭(사슬), 못 풀면 None.
ArthController.setETHGMUOracle `ethGMUConsumerAddress = p; _ETHGMUPricer = IChainlinkOracle(ethGMUConsumerAddress); _ETHGMUPricer.getDecimals()`."""
import sys
sys.path.insert(0, r"C:/Users/isjeon/AppData/Local/Temp/claude/s/148714511552/scratchpad")
from ed104a_lib import edit
AC = "evaluation/Dataset/ast_conds.py"
src = open(AC, encoding="utf-8").read().replace("\r\n", "\n")
i = src.index("    def _recv_written(self, base, subst):")
j = src.index("    def recv_written(self):")
old_fn = src[i:j]
new_fn = '''    def _written_root(self, x, s):
        """(27-63) 식(형변환·괄호·callee 파라미터 치환을 벗김)의 뿌리가 이 자리 전에 쓰인 상태 변수면 (선언, 이름 하나인가), 아니면 None.
        값 타입 상태 변수는 이름으로 쓰인 것만 세고, 그 밖은 storage 지역·파라미터를 거친 쓰기("*")도 센다. Yul sstore 뒤면 모두 쓰였다."""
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
        return d, plain

    def _value_text(self, x, s):
        """(27-63) 식의 **이 자리** 값을 진입 이름 식으로. 뿌리가 이미 다시 쓰인 상태 변수면 그 별칭이 만든 때 푼 글(이름 하나일 때만, 사슬),
        식 안 다른 곳에 이미 쓰인 상태 변수 이름이 있거나 sstore 뒤면 None(못 풂)."""
        w = self._written_root(x, s)
        if w is not None:
            d, plain = w
            return self._state_alias[d["id"]][0] if plain and d["id"] in self._state_alias else None
        if self._sstore_seen or (_names(x, s, self.ast) & (self._written_any - {"*"})):
            return None
        return self._render_alias(x, s)

    def _recv_written(self, base, subst):
        """(d2-b.15, 27-63) 외부 호출 수신자 식의 뿌리 상태 변수가 이 호출 전에(순회 순서 — callee 안 쓰기 포함) 쓰였으면
        ("alias", 그 자리 값을 진입 이름 식으로) | ("unres",), 쓰이지 않았으면 None."""
        if self._written_root(base, subst) is None:
            return None
        txt = self._value_text(base, subst)
        return ("alias", txt) if txt else ("unres",)

'''
src = src[:i] + new_fn + src[j:]
old_set = """                self._state_alias[d["id"]] = (n.get("rightHandSide"), subst, self._is_value_state(d, self.ast), d.get("name"),
                                              frozenset(self._scope_stack))"""
new_set = """                # (27-63 v3) 오른쪽은 만든 자리에서 푼 글로 남긴다 — 뒤에서 오른쪽 안 상태 변수가 다시 쓰여도 이 값은 바뀌지 않는다.
                #   오른쪽이 이미 다시 쓰인 상태 변수를 거치면 그 별칭(사슬), 못 풀면 None(이 뿌리의 뒤 호출은 unres)
                self._state_alias[d["id"]] = (self._value_text(n.get("rightHandSide"), subst), None,
                                              self._is_value_state(d, self.ast), d.get("name"), frozenset(self._scope_stack))"""
assert src.count(old_set) == 1
src = src.replace(old_set, new_set)
open(AC, "wb").write(src.replace("\n", "\r\n").encode("utf-8"))

T = "temp/test_gen_cases.py"
edit(T, [
("""    function wroteInBranchUse(address nt, uint256 k) external {""",
"""    address cfgW;
    function wroteChain(address nt) external {
        cfgW = nt;
        tokW = cfgW;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteStale(address nt) external {
        tokW = cfgW;
        cfgW = nt;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteInBranchUse(address nt, uint256 k) external {"""),
("""    b, inv, errs = run("wroteInBranchUse", [A("nt"), U("k")])""",
"""    # (27-63 v3) 별칭은 만든 자리에서 오른쪽 값을 푼다 — 사슬(ArthController.setETHGMUOracle 꼴)과 그 뒤 오른쪽 변수 다시 쓰기
    b, inv, errs = run("wroteChain", [A("nt")])
    ra_ = recv_of(b, "ITS(tokW).totalSupply()")
    check("(27-63 v3) 사슬 `cfgW = nt; tokW = cfgW; ITS(tokW).f()` — 수신자 주소 = nt(진입 cfgW·tokW 아님)",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"] and not errs, (ra_, b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("wroteStale", [A("nt")])
    ra_ = recv_of(b, "ITS(tokW).totalSupply()")
    check("(27-63 v3) `tokW = cfgW; cfgW = nt;` — 수신자 = 진입 cfgW(뒤의 cfgW 쓰기는 이미 정한 tokW 를 바꾸지 않는다)",
          ra_ is not None and alias_id(b, ra_) == (b["iqdebug"].get("cfgW") or {}).get("id") and not errs,
          (ra_, b["iqdebug"].get("cfgW"), b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("wroteInBranchUse", [A("nt"), U("k")])"""),
])
print("applied")
