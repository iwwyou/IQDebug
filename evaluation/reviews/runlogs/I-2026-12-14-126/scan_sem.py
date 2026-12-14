"""(LOG_impl I-126) 미지원 의미론 조사 ST — 정적 AST, 엔진 없음. 계획: evaluation/UNSUPPORTED_SEMANTICS_SURVEY.md §2-1.
대상 함수마다 생성기 Walk 폐포(27-41·27-46 과 같은 걸음: 대상 본문·modifier·내부·라이브러리·super·기반 이름·this.f() 호출, 깊이 EXT_DEPTH)에서
걸은 AST 노드를 모아 의미론 꼴 태그를 단다. 태그마다 어디서 나왔는지(own = 대상 자신의 본문, modifier, callee, this)를 함께 적는다.
걸음 자체(Walk)는 바꾸지 않는다 — 하위 클래스가 _walk·_walk_function 에 들어가는 노드만 적는다.
결과는 2,653 함수별 태그 파일이다. 집계(2,503 거르기)는 baseline 이 agg_sem.py 로 한다(봉인, 계획 §3).
사용: scan_sem.py <묶음 번호> <묶음 크기(타깃 수)> → parts/sem_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC  # noqa: E402

LOOPS = ("ForStatement", "WhileStatement", "DoWhileStatement")


class SWalk(AC.Walk):
    """걸음은 Walk 그대로. 걸은 노드(id → [노드, 자리 집합])와 재귀 호출만 더 적는다."""

    def __init__(self, ast, fd, tc):
        self.seen, self.fstack, self.recursion, self.fns = {}, [], set(), {}
        super().__init__(ast, fd, tc)

    def _walk_function(self, fd, subst, depth, via):
        if fd.get("id") in self.fstack:
            self.recursion.add(fd.get("name"))
        self.fns[fd.get("id")] = fd
        self.fstack.append(fd.get("id"))
        try:
            return super()._walk_function(fd, subst, depth, via)
        finally:
            self.fstack.pop()

    def _walk(self, n, subst, depth, via, ctx_fn):
        if isinstance(n, dict) and "nodeType" in n:
            if self._this_ctx:
                lab = "this"
            elif ctx_fn is self.fn and depth == 0:
                lab = "own"
            elif (ctx_fn or {}).get("nodeType") == "ModifierDefinition":
                lab = "modifier"
                self.fns[ctx_fn.get("id")] = ctx_fn
            else:
                lab = "callee"
            e = self.seen.get(id(n))
            if e is None:
                self.seen[id(n)] = [n, {lab}]
            else:
                e[1].add(lab)
        return super()._walk(n, subst, depth, via, ctx_fn)


def _ts(n):
    return ((n or {}).get("typeDescriptions") or {}).get("typeString") or ""


def _is_addr(n):
    t = _ts(n)
    return t.startswith("address")


def _loop_ancestor(ast, n, stop_fn_id):
    p = ast.parent.get(n.get("id"))
    while p is not None and p.get("id") != stop_fn_id:
        if p.get("nodeType") in LOOPS:
            return True
        if p.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
            return False
        p = ast.parent.get(p.get("id"))
    return False


def tags_for(w, frec=None):
    """Walk 결과 → {태그: 자리 목록}, {태그: 보기 원문 3 개까지}."""
    ast = w.ast
    tags, ex = {}, {}

    def add(tag, labs, text=None):
        tags.setdefault(tag, set()).update(labs)
        if text is not None:
            lst = ex.setdefault(tag, [])
            if text not in lst and len(lst) < 3:
                lst.append(text)

    created = set()
    for n, labs in w.seen.values():
        t = n.get("nodeType")
        if t == "NewExpression":
            tn = n.get("typeName") or {}
            d = ast.nodes.get(tn.get("referencedDeclaration")) if tn.get("nodeType") == "UserDefinedTypeName" else None
            if d is not None and d.get("nodeType") == "ContractDefinition":
                add("new_contract", labs, d.get("name"))
                created.add(d.get("name"))
                par = ast.parent.get(n.get("id")) or {}
                if par.get("nodeType") == "FunctionCallOptions" and "salt" in (par.get("names") or []):
                    add("new_contract_salt", labs, d.get("name"))
        elif t == "TryStatement":
            add("try_catch", labs, AC._raw(n.get("externalCall") or {})[:80])
            xc = n.get("externalCall") or {}
            xe = xc.get("expression") or {}
            if xe.get("nodeType") == "FunctionCallOptions":
                xe = xe.get("expression") or {}
            if xe.get("nodeType") == "NewExpression":
                add("try_new", labs, AC._raw(xc)[:80])
            else:
                d = ast.nodes.get(xe.get("referencedDeclaration")) or {}
                if d.get("stateMutability") not in ("view", "pure"):
                    add("try_nonview_call", labs, AC._raw(xc)[:80])
            cl = n.get("clauses") or []
            if not any((c.get("errorName") or "") == "" for c in cl[1:]):
                add("try_no_catchall", labs, AC._raw(xc)[:80])
        elif t == "MemberAccess":
            m, b = n.get("memberName"), n.get("expression") or {}
            if m in ("delegatecall", "staticcall", "call") and _is_addr(b):
                add("lowlevel_" + m, labs, AC._raw(n)[:80])
            elif m in ("code", "codehash") and _is_addr(b):
                add("address_" + m, labs, AC._raw(n)[:80])
            elif m == "balance" and _is_addr(b):
                add("balance_this" if AC._raw(b).replace(" ", "") == "address(this)" else "balance_other", labs, AC._raw(n)[:80])
            elif m == "data" and b.get("nodeType") == "Identifier" and b.get("name") == "msg":
                add("msg_data", labs, "msg.data")
            elif m in ("wrap", "unwrap"):
                bd = ast.nodes.get(b.get("referencedDeclaration")) or {}
                if bd.get("nodeType") == "UserDefinedValueTypeDefinition":
                    add("udvt", labs, AC._raw(n)[:80])
            elif m == "concat" and b.get("nodeType") == "ElementaryTypeNameExpression":
                add("bytes_string_concat", labs, AC._raw(n)[:80])
            elif m in ("creationCode", "runtimeCode", "interfaceId", "name") and b.get("nodeType") == "FunctionCall" \
                    and (b.get("expression") or {}).get("name") == "type":
                add("type_meta", labs, AC._raw(n)[:80])
        elif t == "FunctionCall":
            e = n.get("expression") or {}
            if e.get("nodeType") == "MemberAccess" and (e.get("expression") or {}).get("name") == "abi":
                add("abi_decode" if e.get("memberName") == "decode" else "abi_encode", labs, AC._raw(e)[:40])
            elif e.get("nodeType") == "Identifier" and e.get("name") in ("keccak256", "sha256", "ripemd160", "ecrecover", "blockhash"):
                add("hash" if e.get("name") in ("keccak256", "sha256", "ripemd160") else e.get("name"), labs, e.get("name"))
            elif e.get("nodeType") == "Identifier" and e.get("name") in ("require", "assert", "revert"):
                add("revert_any", labs)
            d = ast.nodes.get(e.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and _ts(e).startswith("function"):
                add("function_pointer_call", labs, AC._raw(e)[:60])
            if d.get("nodeType") == "FunctionDefinition" and d.get("visibility") in ("public", "external"):
                dc = ast.contract_of(d) or {}
                if dc.get("contractKind") == "library":
                    add("library_external_call", labs, "%s.%s" % (dc.get("name"), d.get("name")))
        elif t == "RevertStatement":
            add("revert_any", labs)
            add("custom_error_revert", labs, AC._raw((n.get("errorCall") or {}).get("expression") or {})[:60])
        elif t in ("BinaryOperation", "UnaryOperation") and n.get("function") is not None:
            add("operator_user", labs, AC._raw(n)[:60])
        elif t == "Identifier":
            d = ast.nodes.get(n.get("referencedDeclaration")) or {}
            if d.get("nodeType") == "VariableDeclaration" and d.get("storageLocation") == "transient":
                add("transient_storage", labs, n.get("name"))
        elif t == "YulFunctionCall":
            nm = (n.get("functionName") or {}).get("name")
            if nm in ("tload", "tstore"):
                add("transient_storage", labs, nm)
        elif t == "InlineAssembly":
            add("yul_any", labs)
        elif t == "UncheckedBlock":
            add("unchecked", labs)
        elif t in LOOPS:
            add("loop", labs)
            if _loop_ancestor(ast, n, None):
                add("loop_nested", labs)
        elif t in ("Return", "Break") and _loop_ancestor(ast, n, None):
            add("loop_body_" + t.lower(), labs)
        if t in ("Assignment",) or (t == "UnaryOperation" and n.get("operator") in ("++", "--")):
            par = ast.parent.get(n.get("id")) or {}
            if par.get("nodeType") != "ExpressionStatement":
                add("side_effect_nested", labs, AC._raw(par)[:80] if par else None)
        if t == "FunctionCall" and (n.get("expression") or {}).get("nodeType") == "Identifier" \
                and (n.get("expression") or {}).get("name") == "selfdestruct":
            add("selfdestruct", labs)

    # 걸음 기록에서
    for y in w.yul_ast:
        add("yul_unsupported_" + str(y.get("kind")), {"closure"})
    for v in w.value_transfers:
        add("eth_" + str(v.get("kind")), {"closure"}, v.get("text"))
    for r in w.env_reads:
        add("env_" + r["code"], {"closure"}, r.get("text"))
    for c in w.contract_calls:
        add("contract_receiver_call", {"closure"}, c.get("callee"))
        if (c.get("callee") or "").split(".")[0] in created:
            add("new_contract_called", {"closure"}, c.get("callee"))
    for c in w.iface_calls:
        add("interface_call", {"closure"}, c.get("text"))
    for c in list(w.iface_calls) + list(w.contract_calls):
        if "address(this)" in (c.get("text") or "").replace(" ", ""):
            add("self_cast_call", {"closure"}, c.get("text"))
    if w.recursion:
        add("recursion", {"closure"}, sorted(w.recursion)[0])
    for fd in w.fns.values():
        if fd.get("nodeType") == "ModifierDefinition":
            ph = [x for x in w.seen.values() if x[0].get("nodeType") == "PlaceholderStatement"
                  and _encl(ast, x[0]) == fd.get("id")]
            if len(ph) > 1 or any(_loop_ancestor(ast, x[0], None) for x in ph):
                add("modifier_multi_placeholder", {"modifier"}, fd.get("name"))
        else:
            rp = (fd.get("returnParameters") or {}).get("parameters", [])
            named = [bool(p.get("name")) for p in rp]
            if named and any(named) and not all(named):
                add("mixed_named_returns", {"closure"}, fd.get("name"))
    if w.fn.get("kind") in ("receive", "fallback"):
        add("target_" + w.fn["kind"], {"own"})
    if frec is not None:
        if frec.get("contract_kind") == "library" and frec.get("requires_storage_binding"):
            add("library_storage_param", {"own"})
        elif frec.get("requires_storage_binding"):
            add("storage_param_nonlibrary", {"own"})
    return {k: sorted(v) for k, v in sorted(tags.items())}, ex


def _encl(ast, n):
    p = ast.parent.get(n.get("id"))
    while p is not None and p.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
        p = ast.parent.get(p.get("id"))
    return (p or {}).get("id")


def swalk(a, did, rel_of):
    """function_walk 과 같은 대상 찾기로 SWalk 를 만든다(걸음 한 번)."""
    orig = AC.Walk
    AC.Walk = SWalk
    try:
        return AC.function_walk(a, did, rel_of)
    finally:
        AC.Walk = orig


def import_aliases(out):
    """컴파일 단위의 import 별칭 수(`{A as B}`·`* as X`·`"x" as X`)와 파일 수."""
    n_alias, files = 0, 0
    for s in (out.get("sources") or {}).values():
        su = s.get("ast") or {}
        files += 1
        for d in su.get("nodes") or []:
            if d.get("nodeType") == "ImportDirective":
                if d.get("unitAlias"):
                    n_alias += 1
                n_alias += sum(1 for a in d.get("symbolAliases") or [] if a.get("local"))
    return n_alias, files


if __name__ == "__main__":
    import storage_paths as SP, f0_measure as F
    IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
    man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
    files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
    rows, targets = [], []
    for r in files:
        t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
        if u.out is None or man is None:
            targets.append({"target": t, "error": "no_unit"})
            continue
        al, nf = import_aliases(u.out)
        targets.append({"target": t, "import_aliases": al, "unit_files": nf})
        root = SP.NORM / man["id"]
        srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}
        a = AC.Ast(u.out, srcs)
        rel_of = {orig: rel for rel, orig in man["files"].items()}
        for f in r["functions"]:
            if not f["selected"]:
                continue
            did = f["definition_id"]
            row = {"definition_id": did, "tier": f.get("tier"), "contract_kind": f.get("contract_kind"), "vis": f.get("visibility")}
            try:
                w = swalk(a, did, rel_of)
                if w is None:
                    row["no_walk"] = True
                else:
                    row["tags"], row["ex"] = tags_for(w, f)
            except Exception as e:                      # noqa: BLE001
                row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
            rows.append(row)
    (D / "parts").mkdir(exist_ok=True)
    (D / "parts" / ("sem_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows, "targets": targets},
                                                                  ensure_ascii=False), encoding="utf-8")
    print(IDX, len(rows), sum(1 for x in rows if "error" in x or x.get("no_walk")))
