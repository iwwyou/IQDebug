"""(LOG_impl I-108, 검증 세션 요청 2 — 분석만, 생성기 불변) 정적 2,653 함수의 산술 암묵 검사 중 번역 못 한 원자(I-106 정적 집계 unresolved 5,657)를
잎(opaque)마다 세분해 (A)–(D)로 묶는다. I-106 scan_z3_scope 와 같은 근사(진입 이름 전부를 변수로)다. 하위 프로세스 묶음(타깃 SIZE 개).
잎 분류(기준):
  A  직선 코드 자료흐름으로 풀림 — 지역 재대입·선언 뒤 대입이 갈래·반복 밖(local_written/local_no_init 중 쓰기가 모두 직선), 이름 있는 반환 변수
     (callee 에 return 문 없음), 튜플 선언(직선 callee 반환), memory struct 사본 경로, 진입 이름 재대입이 직선(written_before 중 쓰기가 모두 직선),
     식 안 대입. A2 = 식 단위 삼항(z3 If 로 옮김 — 경로 조건은 불필요).
  B  갈래·반복·경로 조건이 필요 — 반복 안에서 바뀌는 이름, 갈래 있는 callee 반환, 쓰기가 갈래·반복 안에 있는 지역·진입 이름.
  C  원리상 불가 — 해시·ecrecover·blockhash·gasleft, 입력 칸이 없는 외부 호출 반환·저수준 호출, Yul 로 읽은 값(assembly 안 대입),
     bytes·string 형변환·문자열 리터럴, 미구현 함수 반환.
  D  z3 단계 쪽 한계·결함 — 비트 연산(번역 미구현), 깊이 상한, 종류 불일치, 그 밖 분류 못 한 경로(path_unresolved 나머지).
원자 분류 = 잎 범주 중 가장 무거운 것(C > B > D > A), A2 는 A 와 같이 센다(따로도 보고). 부호 있는 식(signed)은 따로.
덧붙임: 필드 별칭 시점 결함(z3 번역이 걸음 끝의 필드 별칭을 써서 그보다 앞 읽기를 나중 쓰기 값으로 푸는 경우)이 걸린 원자·검사 수."""
import json, sys, pathlib, collections, re
REPO = pathlib.Path(__file__).resolve().parents[4]
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset"), str(HERE)]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA
from scan_mem import mem

ORDER, IDX, SIZE = "fwd", int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]

# ── 필드 별칭 시점 추적(분석용 monkeypatch — 생성기 파일은 그대로) ──
_orig_post = AC.Walk._post
def _post(self, n, subst):
    before = dict(self._field_alias)
    _orig_post(self, n, subst)
    fa = self.__dict__.setdefault("_fa_seq", {})
    for k, v in self._field_alias.items():
        if before.get(k) is not v:
            fa[k] = self._seq
AC.Walk._post = _post
_orig_ra = AC.Walk._render_alias
def _render_alias(self, n, subst, depth=0):
    if isinstance(n, dict) and n.get("nodeType") == "MemberAccess":
        b = n.get("expression") or {}
        d = self._local_decl(b) if b.get("nodeType") == "Identifier" else None
        if d is not None and (d["id"], n.get("memberName")) in self._field_alias:
            log = self.__dict__.get("_fa_used")
            if log is not None:
                log.append(self.__dict__.get("_fa_seq", {}).get((d["id"], n.get("memberName")), 0))
    return _orig_ra(self, n, subst, depth)
AC.Walk._render_alias = _render_alias


def _ctrl(ast, node, fn_body_id):
    """node 의 조상 중 함수 몸 전까지 갈래·반복(If·loop·Conditional·Try)이 있는가."""
    p = ast.parent.get(node.get("id"))
    while p is not None and p.get("id") != fn_body_id:
        if p.get("nodeType") in ("IfStatement", "ForStatement", "WhileStatement", "DoWhileStatement", "Conditional", "TryStatement"):
            return True
        p = ast.parent.get(p.get("id"))
    return False


def _fn_of(ast, node):
    p = ast.parent.get(node.get("id"))
    while p is not None and p.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
        p = ast.parent.get(p.get("id"))
    return p


def _writes_to(ast, fn, decl_id=None, name=None):
    """fn 몸 안에서 decl_id(지역)나 뿌리 이름 name(진입 이름)을 쓰는 대입·증감 노드들."""
    out, stack = [], [fn.get("body")]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x); continue
        if not isinstance(x, dict):
            continue
        t = x.get("nodeType")
        lhs = x.get("leftHandSide") if t == "Assignment" else (x.get("subExpression") if t == "UnaryOperation" and x.get("operator") in ("++", "--", "delete") else None)
        if lhs is not None:
            if t == "Assignment" and lhs.get("nodeType") == "TupleExpression":
                cs = [c for c in lhs.get("components") or [] if c]
            else:
                cs = [lhs]
            for c in cs:
                r = c
                while isinstance(r, dict) and r.get("nodeType") in ("MemberAccess", "IndexAccess"):
                    r = r.get("expression") if r.get("nodeType") == "MemberAccess" else r.get("baseExpression")
                if isinstance(r, dict) and r.get("nodeType") == "Identifier":
                    if (decl_id is not None and r.get("referencedDeclaration") == decl_id) or (name is not None and r.get("name") == name):
                        out.append(x)
        for v in x.values():
            if isinstance(v, (dict, list)):
                stack.append(v)
    return out


def classify(w, why, node):
    """잎 하나 → (범주, 세부 사유)."""
    ast = w.ast
    base = why.split(":")[0]
    if base in ("hash", "ecrecover", "blockhash", "gasleft"):
        return "C", base
    if base in ("cast", "literal"):
        return ("C", base + ":" + why.split(":", 1)[1]) if ":" in why else ("C", base)
    if base == "ternary":
        return "A2", "ternary"
    if base == "assign_in_expr":
        return "A", "assign_in_expr"
    if base == "loop_varying":
        return "B", "loop_varying"
    if base == "branchy_call":
        return "B", "branchy_call"
    if base in ("bitop", "depth", "z3_kind", "side_effect", "node", "call_kind"):
        return "D", base
    if base == "storage_pointer":
        return "D", "storage_pointer_ident"
    if not isinstance(node, dict):
        return "D", base + ":?"
    if base in ("local_written", "local_no_init"):
        d = ast.nodes.get(node.get("referencedDeclaration")) if node.get("nodeType") == "Identifier" else None
        if d is None:
            return "D", base + ":not_ident"
        fn = _fn_of(ast, d)
        par = ast.parent.get(d.get("id"))
        if fn is not None and par is not None and par.get("nodeType") == "ParameterList" and par.get("id") == (fn.get("returnParameters") or {}).get("id"):
            return "A", "named_return_var"
        if par is not None and par.get("nodeType") == "VariableDeclarationStatement" and len(par.get("declarations") or []) > 1:
            iv = par.get("initialValue") or {}
            return ("A", "tuple_decl_call") if iv.get("nodeType") == "FunctionCall" else ("A", "tuple_decl")
        if fn is None:
            return "D", base + ":no_fn"
        ws = _writes_to(ast, fn, decl_id=d["id"])
        if any(x.get("nodeType") == "InlineAssembly" for x in [ast.parent.get(y.get("id")) for y in ws]) or _yul_assigns(fn, d.get("name")):
            return "C", "yul_assigned"
        if any(_ctrl(ast, x, (fn.get("body") or {}).get("id")) for x in ws):
            return "B", base + ":write_in_branch_or_loop"
        return "A", base + ":straight_writes"
    if base == "written_before":
        k = AC._raw(node)
        root = re.split(r"[\[.(]", k, 1)[0]
        fn = w.fn
        ws = []
        for f in [fn] + _callees(w):
            ws += _writes_to(ast, f, name=root)
        if not ws:
            return "A", "written_before:write_outside_fn_body(modifier·callee, 갈래 미확인)"
        if any(_ctrl(ast, x, (_fn_of(ast, x) or {}).get("body", {}).get("id")) for x in ws):
            return "B", "written_before:write_in_branch_or_loop"
        return "A", "written_before:straight_writes"
    if base == "call":
        e = node.get("expression") or {} if node.get("nodeType") == "FunctionCall" else {}
        if node.get("nodeType") == "Identifier":
            return "D", "call:ident"
        d = ast.nodes.get(e.get("referencedDeclaration"))
        if d is None:
            return "C", "call:builtin_or_unknown"
        if d.get("nodeType") == "FunctionDefinition":
            if not d.get("implemented"):
                return "C", "call:unimplemented"
            dc = ast.contract_of(d)
            if e.get("nodeType") == "MemberAccess" and dc is not None and dc.get("contractKind") in ("interface", "contract") \
                    and not ((e.get("expression") or {}).get("name") in ("this", "super")):
                bd = ast.nodes.get((e.get("expression") or {}).get("referencedDeclaration"))
                if not (bd and bd.get("nodeType") == "ContractDefinition"):
                    return "C", "call:external_no_slot"
            if not _has_return(d):
                return "A", "call:named_return_callee"
            return "D", "call:internal_not_descended"
        return "C", "call:" + str(d.get("nodeType"))
    if base == "not_slot":
        return "D", "not_slot"
    if base == "path_unresolved":
        x = node
        while isinstance(x, dict) and x.get("nodeType") in ("MemberAccess", "IndexAccess"):
            if x.get("nodeType") == "IndexAccess":
                ix = x.get("indexExpression") or {}
                if w.render(ix, {}) is None and ix.get("nodeType") == "Identifier":
                    dd = ast.nodes.get(ix.get("referencedDeclaration"))
                    if dd is not None and dd.get("nodeType") == "VariableDeclaration" and not dd.get("stateVariable"):
                        if dd.get("name") in _loop_names(ast, node):
                            return "B", "path:index_loop_var"
                        fn = _fn_of(ast, dd)
                        if fn is not None:
                            ws = _writes_to(ast, fn, decl_id=dd["id"])
                            if any(_ctrl(ast, y, (fn.get("body") or {}).get("id")) for y in ws):
                                return "B", "path:index_local_write_in_branch"
                            return "A", "path:index_local_straight"
                elif w.render(ix, {}) is None and ix.get("nodeType") not in ("Literal",):
                    return "D", "path:index_expr:" + str(ix.get("nodeType"))
            x = x.get("expression") if x.get("nodeType") == "MemberAccess" else x.get("baseExpression")
        r = node
        while isinstance(r, dict) and r.get("nodeType") in ("MemberAccess", "IndexAccess"):
            if r.get("nodeType") == "IndexAccess":
                ix = r.get("indexExpression") or {}
                if ix.get("nodeType") == "Identifier":
                    dd = ast.nodes.get(ix.get("referencedDeclaration"))
                    if dd is not None and not dd.get("stateVariable") and dd.get("name") in set().union(*[_loop_names(ast, node)]):
                        return "B", "path:loop_index"
            r = r.get("expression") if r.get("nodeType") == "MemberAccess" else r.get("baseExpression")
        if isinstance(r, dict) and r.get("nodeType") == "Identifier":
            dd = ast.nodes.get(r.get("referencedDeclaration"))
            if dd is not None and dd.get("nodeType") == "VariableDeclaration" and not dd.get("stateVariable"):
                loc = dd.get("storageLocation")
                par = ast.parent.get(dd.get("id"))
                iv = (par or {}).get("initialValue") if (par or {}).get("nodeType") == "VariableDeclarationStatement" else None
                if loc == "storage":
                    if iv is not None and iv.get("nodeType") == "FunctionCall":
                        cd = ast.nodes.get((iv.get("expression") or {}).get("referencedDeclaration")) or {}
                        return ("C", "path:storage_ptr_from_yul_call") if _has_asm(ast, cd) else ("A", "path:storage_ptr_from_call")
                    return "D", "path:storage_ptr"
                if loc in ("memory", "calldata"):
                    if iv is not None and iv.get("nodeType") == "FunctionCall":
                        return "A", "path:memory_from_call"
                    if iv is None:
                        return "A", "path:memory_no_init"
                    return "A", "path:memory_copy"
                return "D", "path:local_other"
            if r.get("name") in ("msg", "block", "tx", "abi"):
                return "D", "path:global"
            return "D", "path:root_not_local"
        if isinstance(r, dict) and r.get("nodeType") == "FunctionCall":
            return "A", "path:call_result"
        return "D", "path:other"
    if base == "local_no_init" or base.startswith("not_slot"):
        return "D", base
    return "D", base


def _has_return(fd):
    stack = [fd.get("body")]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x); continue
        if isinstance(x, dict):
            if x.get("nodeType") == "Return":
                return True
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return False


def _has_asm(ast, fd):
    stack = [fd.get("body")] if fd else []
    seen = 0
    while stack and seen < 20000:
        x = stack.pop(); seen += 1
        if isinstance(x, list):
            stack.extend(x); continue
        if isinstance(x, dict):
            if x.get("nodeType") == "InlineAssembly":
                return True
            if x.get("nodeType") == "FunctionCall":
                cd = ast.nodes.get((x.get("expression") or {}).get("referencedDeclaration"))
                if cd and cd.get("nodeType") == "FunctionDefinition" and cd is not fd:
                    for v in (cd.get("body") or {}).get("statements") or []:
                        stack.append(v)
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return False


def _yul_assigns(fn, name):
    stack = [fn.get("body")]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x); continue
        if isinstance(x, dict):
            if x.get("nodeType") == "InlineAssembly":
                for ref in x.get("externalReferences") or []:
                    for k, v in (ref.items() if isinstance(ref, dict) else []):
                        if isinstance(v, dict) and v.get("isSlot") is False and k == name:
                            return True
                if name in json.dumps(x.get("AST") or {})[:200000] and '"YulAssignment"' in json.dumps(x.get("AST") or {})[:200000]:
                    return True
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return False


def _loop_names(ast, node):
    out = set()
    p = ast.parent.get(node.get("id"))
    while p is not None and p.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
        if p.get("nodeType") in ("ForStatement", "WhileStatement", "DoWhileStatement"):
            out |= AC._loop_written(p)
        p = ast.parent.get(p.get("id"))
    return out


def _callees(w):
    return [d for d in w.ast.nodes.values() if d.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") and d is not w.fn][:0]


class Tr2(ZA.Tr):
    """opaque 잎마다 (사유, 노드, 깊이). 사유는 바깥 노드로 거슬러 올라가며 다시 보이므로(지역 이름 → 그 초기화식) 같은 사유는 가장 깊은 노드만 남긴다."""
    lvl = 0

    def tree(self, n, sub, snap, written, whys, depth=0):
        k0 = len(whys)
        Tr2.lvl += 1
        try:
            t = super().tree(n, sub, snap, written, whys, depth)
        finally:
            Tr2.lvl -= 1
        if isinstance(t, dict) and t.get("t") == "opaque" and len(whys) > k0:
            self.leaves.append((t["why"], n, Tr2.lvl))
        return t

    def inner(self):
        best = {}
        for why, n, lv in self.leaves:
            if why not in best or lv > best[why][1]:
                best[why] = (n, lv)
        return [(why, best[why][0]) for why in sorted(best)]


files = list(F.selected_files())
part = files[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
m0 = mem()
for r in part:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        w = AC.function_walk(ast, f["definition_id"], rel_of)
        if w is None:
            continue
        fixed = set(ZA.CTX) | {"msg.sender", "this", "tx.origin", "msg.value"}
        tr = Tr2(w, lambda k: True, fixed)
        atoms, seen = [], set()
        late_alias_arith = 0
        for a in w.arith:
            tr.leaves = []
            w._fa_used = []
            tt, why = ZA._arith_tree(a, tr)
            used = w._fa_used; w._fa_used = None
            key = (a["where"]["src"], a["op"], json.dumps(tt, sort_keys=True) if tt is not None else why)   # I-106 soft_list 와 같은 하나로 세기
            if key in seen:
                continue
            seen.add(key)
            late = any(s > a["seq"] for s in used)
            late_alias_arith += late
            if why == "unresolved":
                cats = [classify(w, y, nd) for y, nd in tr.inner()]
                atoms.append({"where": "%s:%d" % (a["where"]["file"], a["where"]["line"]), "op": a["op"], "leaves": cats, "late_alias": late})
            else:
                atoms.append({"where": "%s:%d" % (a["where"]["file"], a["where"]["line"]), "op": a["op"], "status": why or "translated", "late_alias": late})
        late_alias_checks = 0
        for ch in w.checks:
            if ch["branch"] not in ("check", "revert", "return"):
                continue
            w._fa_used = []
            tr.leaves = []
            tr.tree(ch["cond"], ch["subst"], ch["snap"], ch["written"], [])
            late_alias_checks += any(s > ch["seq"] for s in w._fa_used)
            w._fa_used = None
        rows.append({"definition_id": f["definition_id"], "atoms": atoms, "late_alias_checks": late_alias_checks})
out = HERE / "parts_arith" / ("%02d.json" % IDX)
out.parent.mkdir(exist_ok=True)
end = mem()
out.write_text(json.dumps({"idx": IDX, "mem_mb": {"start": m0[0], "end": end[0], "peak": end[1]}, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(part), len(rows), "peak %d MB" % end[1])
