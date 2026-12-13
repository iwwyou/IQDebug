"""검증 세션 목록 A1–A37(evaluation/reviews/VERIFY_R-2026-12-12-04.md) 과 생성기 관련 정식 정의 M1–M10
(evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md) 의 AST 판정. baseline 독립 경로 — 생성기 코드는 가져다 쓰지 않는다.

M 정의가 있는 모양은 그 정의를 따른다: M1→A16·A17, M2→A28, M3→A19, M4→A20, M5→A21, M6→A3·A8, M7→A9, M8→A12·A13(+A11 근사),
M9→A22, M10→A23. 표지 값 = {"sub": [하위 표지], "src": [위치 ≤3], "depth": 폐포 최소 깊이(0 = 대상 함수·modifier)}.
[엔진 필요] 모양(A11·A29·A31)은 AST 근사이고 표지에 "engine_needed": true 를 붙인다. A28(M2)의 "풀 수 있음" 은 엔진 entryKey 가
먼저 풀 수 있어 AST 로는 과소 집계일 수 있다.
"""
import re

from shape_survey import _walk, _type, _is_msg_sender, _strip_conv   # noqa: E402 (같은 폴더)

CMP = {"==", "!=", "<", "<=", ">", ">="}
YUL_CONTROL = {"YulIf", "YulSwitch", "YulForLoop", "YulFunctionDefinition", "YulLeave", "YulBreak", "YulContinue"}
YUL_STATE_OP = {"mload", "mstore", "mstore8", "sload", "sstore", "tload", "tstore", "mcopy", "calldatacopy", "returndatacopy",
                "codecopy", "extcodecopy", "log0", "log1", "log2", "log3", "log4", "keccak256", "msize", "calldataload"}
YUL_CALL = {"call", "staticcall", "delegatecall", "callcode", "create", "create2"}
YUL_TERM = {"return", "revert", "stop", "invalid", "selfdestruct"}
M8_GLOBAL = {"chainid", "timestamp", "number", "origin", "gasprice", "coinbase", "difficulty", "prevrandao", "gaslimit",
             "basefee", "callvalue"}
M8_WORLD = {"extcodesize", "extcodehash", "balance", "returndatasize", "blockhash", "gas"}
M8_TOP = {"caller", "address", "selfbalance"}
A14_MEMBERS = {("block", "coinbase"), ("block", "prevrandao"), ("block", "difficulty"), ("block", "basefee"),
               ("block", "chainid"), ("tx", "gasprice"), ("tx", "origin")}


class Flags:
    def __init__(self):
        self.f = {}

    def add(self, name, node, depth, sub=None, **extra):
        e = self.f.setdefault(name, {"sub": [], "src": [], "depth": depth})
        if sub is not None and sub not in e["sub"]:
            e["sub"].append(sub)
        if node is not None and len(e["src"]) < 3 and node.get("src") not in e["src"]:
            e["src"].append(node.get("src"))
        e["depth"] = min(e["depth"], depth)
        e.update(extra)


def _contract_id(t):
    m = re.search(r"t_contract\$_.*?_\$(\d+)", t or "")
    return int(m.group(1)) if m else None


def _tid(n):
    return ((n or {}).get("typeDescriptions") or {}).get("typeIdentifier") or ""


def _call_target(x):
    """FunctionCall → (MemberAccess/Identifier 식, 옵션 이름 목록)."""
    e = x.get("expression") or {}
    opts = []
    if e.get("nodeType") == "FunctionCallOptions":
        opts = e.get("names") or []
        e = e.get("expression") or {}
    return e, opts


def _used(idx, x):
    p = idx.by_id.get(idx.parent.get(x.get("id")))
    return p is not None and p.get("nodeType") != "ExpressionStatement"


def _is_const_expr(idx, e):
    e = _strip_conv(e) or {}
    if e.get("nodeType") == "Literal":
        return True
    if e.get("nodeType") == "Identifier":
        ref = idx.by_id.get(e.get("referencedDeclaration")) or {}
        return bool(ref.get("constant"))
    if e.get("nodeType") in ("BinaryOperation", "UnaryOperation"):
        return all(_is_const_expr(idx, y) for y in (e.get("leftExpression"), e.get("rightExpression"),
                                                      e.get("subExpression")) if y)
    return False


def _refs(e):
    return {x.get("referencedDeclaration") for x in _walk(e or {}) if x.get("nodeType") == "Identifier"}


def _state_ids(idx, e):
    return {r for r in _refs(e) if (idx.by_id.get(r) or {}).get("stateVariable") and not (idx.by_id.get(r) or {}).get("constant")}


def _param_ids(fd):
    return {p["id"] for p in (fd.get("parameters") or {}).get("parameters", [])}


def checks(body):
    """검사(공통 정의): require·assert 첫 인자(참 쪽), 몸통이 revert·return 인 if 조건(거짓 쪽), 그 밖 if(참 쪽).
    반환 [(원자, 통과 진리, 검사 종류, 검사 노드)]."""
    out = []

    def term_body(b):
        sts = (b or {}).get("statements") if (b or {}).get("nodeType") == "Block" else [b] if b else []
        kinds = set()
        for s in sts or []:
            if s.get("nodeType") == "RevertStatement" or (s.get("nodeType") == "ExpressionStatement" and
                                                          ((s.get("expression") or {}).get("expression") or {}).get("name") == "revert"):
                kinds.add("revert")
            elif s.get("nodeType") == "Return":
                kinds.add("return")
            else:
                return None
        return kinds or None

    def atoms(e, truth, kind, node):
        if (e or {}).get("nodeType") == "BinaryOperation" and e.get("operator") in ("&&", "||"):
            atoms(e["leftExpression"], truth, kind, node)
            atoms(e["rightExpression"], truth, kind, node)
        elif (e or {}).get("nodeType") == "UnaryOperation" and e.get("operator") == "!":
            atoms(e["subExpression"], not truth, kind, node)
        elif (e or {}).get("nodeType") == "TupleExpression" and len(e.get("components") or []) == 1:
            atoms(e["components"][0], truth, kind, node)
        elif e:
            out.append((e, truth, kind, node))

    for x in _walk(body or {}):
        if x.get("nodeType") == "FunctionCall" and (x.get("expression") or {}).get("name") in ("require", "assert") \
                and x.get("arguments"):
            atoms(x["arguments"][0], True, "require", x)
        elif x.get("nodeType") == "IfStatement":
            tb = term_body(x.get("trueBody"))
            if tb == {"revert"} or tb == {"revert", "return"}:
                atoms(x.get("condition"), False, "if_revert", x)
            elif tb == {"return"}:
                atoms(x.get("condition"), False, "if_return", x)
            else:
                atoms(x.get("condition"), True, "if", x)
    return out


def _internal_callee(idx, cl, e):
    """검사 원자(또는 비교 한쪽)가 내부·라이브러리 함수 호출이면 그 FunctionDefinition."""
    e = _strip_conv(e) or {}
    if e.get("nodeType") != "FunctionCall" or e.get("kind") != "functionCall":
        return None
    for callee, _sup in cl._callees(e):
        return callee
    return None


def _straight(fd):
    """M1 직선: modifier 없음, 본문이 require/assert 식 문장·지역 변수 선언·마지막 return 하나뿐."""
    if fd.get("modifiers") or not fd.get("body"):
        return False
    sts = fd["body"].get("statements") or []
    if not sts or sts[-1].get("nodeType") != "Return" or sts[-1].get("expression") is None:
        return False                     # 마지막은 `return 식;` 이어야 한다(식 없는 return 은 직선 아님, M1)
    for s in sts[:-1]:
        if s.get("nodeType") == "VariableDeclarationStatement":
            continue
        if s.get("nodeType") == "ExpressionStatement" and ((s.get("expression") or {}).get("expression") or {}).get("name") \
                in ("require", "assert"):
            continue
        return False
    return True


def _loop_varying(loop):
    ids = set()
    for part in (loop.get("initializationExpression"), loop.get("loopExpression"), loop.get("body"), loop.get("condition")):
        for x in _walk(part or {}):
            if x.get("nodeType") == "VariableDeclaration":
                ids.add(x.get("id"))
            elif x.get("nodeType") == "Assignment":
                ids |= {y.get("referencedDeclaration") for y in _walk(x.get("leftHandSide") or {})
                        if y.get("nodeType") == "Identifier"}
            elif x.get("nodeType") == "UnaryOperation" and x.get("operator") in ("++", "--"):
                ids |= {y.get("referencedDeclaration") for y in _walk(x.get("subExpression") or {})
                        if y.get("nodeType") == "Identifier"}
    ids.discard(None)
    return ids


def _canon(e):
    if isinstance(e, dict):
        return {k: _canon(v) for k, v in e.items() if k not in ("id", "src", "nameLocation", "nameLocations")}
    if isinstance(e, list):
        return [_canon(v) for v in e]
    return e


def a_flags(idx, cl, fd, cdef, clos, solc08=True):
    """clos = [(노드, 깊이)] — 대상 함수 폐포(대상 함수·modifier 깊이 0)."""
    F = Flags()
    params = _param_ids(fd)
    is_payable = fd.get("stateMutability") == "payable"
    # 폐포 안 호출 지점: callee id → [(인자 목록, 바인딩 이동 여부)] — M7 의 0 값 제외(파라미터를 거친 value)에 쓴다
    call_sites = {}
    for n0, _d0 in clos:
        for x in _walk(n0.get("body") or {}):
            for callee, _sup in cl._callees(x):
                np_ = len((callee.get("parameters") or {}).get("parameters") or [])
                args = x.get("arguments") or []
                shift = 1 if len(args) == np_ - 1 else 0      # using-for: 첫 파라미터가 묶인 값
                call_sites.setdefault(callee["id"], []).append((args, shift, n0))
    # ---------------------------------------------------------------- 노드 단위
    for n, dep in clos:
        body = n.get("body") or {}
        loops = [x for x in _walk(body) if x.get("nodeType") in ("ForStatement", "WhileStatement", "DoWhileStatement")]
        loop_of = {}
        for lp in loops:
            vary = _loop_varying(lp)
            for x in _walk(lp.get("body") or {}):
                loop_of.setdefault(x.get("id"), (lp, vary))
        ext_sites = {}
        writes = []
        for x in _walk(body):
            if x.get("nodeType") == "Assignment":
                writes += [(int(x["src"].split(":")[0]), y.get("referencedDeclaration"))
                           for y in _walk(x.get("leftHandSide") or {}) if y.get("nodeType") == "Identifier"]
            elif x.get("nodeType") == "UnaryOperation" and x.get("operator") in ("++", "--"):
                writes += [(int(x["src"].split(":")[0]), y.get("referencedDeclaration"))
                           for y in _walk(x.get("subExpression") or {}) if y.get("nodeType") == "Identifier"]
        for x in _walk(body):
            nt = x.get("nodeType")
            if nt == "FunctionCall" and x.get("kind") == "functionCall":
                e, opts = _call_target(x)
                # new C{value: v}() 도 M7 대상(B-2026-12-12-86, 사용자 결정 2026-12-13 "1,2 모두 제안한대로 해줘" — 27-46 갱신)
                if "value" in opts:
                    fco = x.get("expression") or {}
                    vexpr = (fco.get("options") or [None])[(fco.get("names") or []).index("value")]
                    if not _zero_value(idx, vexpr, n, call_sites):
                        is_addr_call = e.get("nodeType") == "MemberAccess" and e.get("memberName") == "call" and \
                            _type(e.get("expression")).startswith("address")
                        sub = "new_value" if e.get("nodeType") == "NewExpression" else \
                            "call_value" if is_addr_call else "opt_value"
                        F.add("A9_value_transfer", x, dep, sub)
                if e.get("nodeType") == "MemberAccess":
                    base = e.get("expression") or {}
                    bt = _type(base)
                    ref = idx.by_id.get(e.get("referencedDeclaration")) or {}
                    mem = e.get("memberName")
                    if bt.startswith("address") and mem in ("call", "staticcall", "delegatecall", "send", "transfer", "callcode"):
                        if mem in ("transfer", "send") and not _zero_value(idx, (x.get("arguments") or [None])[0], n, call_sites):
                            F.add("A9_value_transfer", x, dep, mem)
                        if mem != "transfer" and _used(idx, x):
                            F.add("A8_lowlevel_result_used", x, dep, mem)
                        continue
                    cid = _contract_id(_tid(base))
                    if cid is not None and base.get("name") not in ("this", "super") and not bt.startswith("type("):
                        rc = idx.by_id.get(cid) or {}
                        kind = rc.get("contractKind")
                        if kind == "library":
                            continue
                        is_iface = kind == "interface"
                        if not is_iface:
                            F.add("A2_ext_contract_receiver", x, dep, "abstract" if rc.get("abstract") else "contract")
                        mut = ref.get("stateMutability") if ref.get("nodeType") == "FunctionDefinition" else \
                            ("view" if ref.get("nodeType") == "VariableDeclaration" else None)
                        used = _used(idx, x)
                        if used and mut in ("view", "pure") and is_iface:
                            F.add("A1_ext_iface_view_used", x, dep)
                        if used and mut in ("nonpayable", "payable"):
                            F.add("A3_ext_nonview_used", x, dep, "interface" if is_iface else "contract")
                        # A7 튜플·struct 반환 원소·멤버
                        rets = ((ref.get("returnParameters") or {}).get("parameters") or []) if ref.get("nodeType") == "FunctionDefinition" else []
                        par = idx.by_id.get(idx.parent.get(x["id"])) or {}
                        if used and (len(rets) > 1 or (rets and _type(rets[0]).startswith("struct "))) and \
                                par.get("nodeType") in ("VariableDeclarationStatement", "Assignment", "MemberAccess", "IndexAccess",
                                                        "TupleExpression"):
                            F.add("A7_ext_tuple_return", x, dep)
                        # A4·A5·A6
                        key = (repr(_canon(base)), mem)
                        ext_sites.setdefault(key, []).append(repr(_canon(x.get("arguments"))))
                        lp = loop_of.get(x["id"])
                        if lp and (_refs({"a": x.get("arguments")}) & lp[1]):
                            F.add("A4_ext_varying_args", x, dep, "loop_arg")
                        if lp and (_refs(base) & lp[1]):
                            F.add("A5_ext_varying_receiver", x, dep)
                        b0 = _strip_conv(base) or {}
                        if b0.get("nodeType") == "FunctionCall":
                            F.add("A6_ext_receiver_indirect", x, dep, "call_result")
                        elif b0.get("nodeType") in ("Identifier", "MemberAccess"):
                            root = b0
                            while root.get("nodeType") == "MemberAccess":
                                root = root.get("expression") or {}
                            rd = idx.by_id.get(root.get("referencedDeclaration")) or {}
                            if rd.get("nodeType") == "VariableDeclaration" and not rd.get("stateVariable") and \
                                    rd.get("storageLocation") in ("memory", "storage") and rd.get("id") not in params:
                                F.add("A6_ext_receiver_indirect", x, dep, "local_" + rd["storageLocation"])
                    if base.get("name") == "this" and e.get("nodeType") == "MemberAccess":
                        F.add("A36_this_call", x, dep)
                # A15 crypto
                fname = (x.get("expression") or {}).get("name")
                if fname in ("ecrecover", "keccak256", "sha256"):
                    par = idx.by_id.get(idx.parent.get(x["id"])) or {}
                    if _cmp_or_key(idx, par, x["id"]):
                        F.add("A15_crypto_precision", x, dep, fname)
                    else:
                        # 지역 변수로 받은 값을 한 단계 따라간다(VERIFY_B-2026-12-12-48 2): `address s = ecrecover(..); require(s == o)`
                        local = None
                        if par.get("nodeType") == "VariableDeclarationStatement" and len(par.get("declarations") or []) == 1:
                            local = (par["declarations"][0] or {}).get("id")
                        elif par.get("nodeType") == "Assignment" and (par.get("leftHandSide") or {}).get("nodeType") == "Identifier":
                            local = par["leftHandSide"].get("referencedDeclaration")
                        if local is not None:
                            for y in _walk(body):
                                if y.get("nodeType") == "Identifier" and y.get("referencedDeclaration") == local and \
                                        _cmp_or_key(idx, idx.by_id.get(idx.parent.get(y.get("id"))) or {}, y.get("id")):
                                    F.add("A15_crypto_precision", x, dep, fname + ":via_local")
                                    break
                if fname in ("gasleft", "blockhash"):
                    F.add("A14_builtin_env_read", x, dep, fname)
                if fname == "selfdestruct":
                    F.add("A9_value_transfer", x, dep, "selfdestruct")
                # A31 storage 참조 넘김(엔진 필요)
                if any(" storage " in _type(a) + " " for a in x.get("arguments") or []):
                    for callee, _s in cl._callees(x):
                        F.add("A31_storage_ref_passing", x, dep, engine_needed=True)
                        break
                # SafeMath .sub (M9 b)
                if e.get("nodeType") == "MemberAccess" and e.get("memberName") in ("sub", "trySub") and \
                        _state_ids(idx, e.get("expression")):
                    F.add("A22_state_invariant", x, dep, "b_safemath_sub")
            elif nt == "MemberAccess":
                base = x.get("expression") or {}
                key = (base.get("name"), x.get("memberName"))
                if key in A14_MEMBERS:
                    F.add("A14_builtin_env_read", x, dep, f"{key[0]}.{key[1]}")
                if x.get("memberName") == "balance":
                    b0 = base.get("arguments", [{}])[0] if base.get("nodeType") == "FunctionCall" and base.get("arguments") else base
                    if (b0 or {}).get("name") == "this":
                        F.add("A10_this_balance_read", x, dep)
                if key == ("msg", "value") and not is_payable:
                    F.add("A23_payable_value_check", x, dep, "nonpayable_msg_value_read")
            elif nt == "IndexAccess":
                bt = _type(x.get("baseExpression"))
                storage_base = bt.startswith("mapping(") or " storage" in bt
                ie = x.get("indexExpression") or {}
                lp = loop_of.get(x.get("id"))
                if storage_base and lp and (_refs(ie) & lp[1]):
                    F.add("A26_loop_storage_index", x, dep)
                # A28 = M2 memory 복사 키
                if storage_base and ie:
                    root = ie
                    while root.get("nodeType") in ("MemberAccess", "IndexAccess"):
                        root = root.get("expression") or root.get("baseExpression") or {}
                    rd = idx.by_id.get(root.get("referencedDeclaration")) or {}
                    if rd.get("nodeType") == "VariableDeclaration" and rd.get("storageLocation") == "memory" and \
                            not rd.get("stateVariable"):
                        st = idx.by_id.get(idx.parent.get(rd["id"])) or {}
                        init = st.get("initialValue") if st.get("nodeType") == "VariableDeclarationStatement" else None
                        if init is not None and _state_ids(idx, init):     # 초기화식이 storage 읽기
                            # 풀 수 있음 = 초기화식의 이름이 모두 타깃 진입 이름(파라미터·상태변수·msg 등 전역(음수 id))
                            ok = all(r is not None and (r < 0 or r in params or (idx.by_id.get(r) or {}).get("stateVariable"))
                                     for r in _refs(init))
                            init_loop = loop_of.get(init.get("id"))
                            looped = init_loop is not None and bool(_refs(init) & init_loop[1])
                            # 뿌리(초기화식이 읽는 이름) 또는 지역 변수 자신을 접근 전에 이 본문에서 쓰면 진입 값 키가 아니다(M2 경계)
                            s_acc = int(x["src"].split(":")[0])
                            if any(w < s_acc and r in (_refs(init) | {rd["id"]}) for w, r in writes):
                                ok = False
                            F.add("A28_memory_copy_key", x, dep,
                                  "loop_index" if looped else ("resolvable" if ok else "unresolvable"))
            elif nt == "Assignment" and x.get("operator") == "-=":
                l, r = x.get("leftHandSide"), x.get("rightHandSide")
                if solc08 and _state_ids(idx, l) and (_state_ids(idx, r) or _refs(r) & params) and not _in_unchecked(idx, x):
                    F.add("A22_state_invariant", x, dep, "b_sub_assign")
            elif nt == "BinaryOperation" and x.get("operator") == "-":
                l, r = x.get("leftExpression"), x.get("rightExpression")
                if solc08 and _state_ids(idx, l) and (_state_ids(idx, r) or _refs(r) & params) and not _in_unchecked(idx, x):
                    F.add("A22_state_invariant", x, dep, "b_sub")
            elif nt == "TryStatement":
                F.add("A34_try_catch", x, dep)
            elif nt == "NewExpression" and "contract " in _type(x):
                F.add("A35_new_contract", x, dep, "new")
            elif nt in ("WhileStatement", "DoWhileStatement"):
                F.add("A37_unbounded_loop", x, dep, nt)
            elif nt == "ForStatement":
                cond = x.get("condition") or {}
                bound = cond.get("rightExpression") if cond.get("nodeType") == "BinaryOperation" else None
                if bound is None or not _is_const_expr(idx, bound):
                    F.add("A37_unbounded_loop", x, dep, "for_nonconst_bound")
                if bound is not None and (_refs(bound) & params or _state_ids(idx, bound) or
                                          any(y.get("memberName") == "length" for y in _walk(bound))):
                    F.add("A27_loop_bound_input", x, dep)
            elif nt == "InlineAssembly":
                for y in _walk(x.get("AST") or {}):
                    yt = y.get("nodeType")
                    if yt in YUL_CONTROL:
                        F.add("A11_yul_unsupported_kind", y, dep, "control", engine_needed=True)
                    elif yt == "YulFunctionCall":
                        fnm = (y.get("functionName") or {}).get("name")
                        if fnm in YUL_STATE_OP:
                            F.add("A11_yul_unsupported_kind", y, dep, "state_op", engine_needed=True)
                        elif fnm in YUL_CALL:
                            F.add("A11_yul_unsupported_kind", y, dep, "call", engine_needed=True)
                            # A9(M7 갱신, 사용자 결정 2026-12-12): Yul call·callcode 의 value(셋째 인자)가 상수 0 이 아니면 ETH 송금
                            args = y.get("arguments") or []
                            if fnm in ("call", "callcode") and len(args) >= 3 and not (
                                    args[2].get("nodeType") == "YulLiteral" and str(args[2].get("value")) in ("0", "0x0", "0x00")):
                                F.add("A9_value_transfer", y, dep, "yul_call")
                            if fnm in ("create", "create2"):
                                F.add("A35_new_contract", y, dep, "yul:" + fnm)
                        elif fnm in YUL_TERM:
                            F.add("A11_yul_unsupported_kind", y, dep, "terminate", engine_needed=True)
                        if fnm in ("eq", "lt", "gt", "slt", "sgt") and any(
                                (a.get("functionName") or {}).get("name") == "callvalue" for a in y.get("arguments") or []
                                if a.get("nodeType") == "YulFunctionCall"):
                            F.add("A23_payable_value_check", y, dep, "yul_callvalue_check")
                        if fnm in M8_GLOBAL:
                            F.add("A12_yul_env_global", y, dep, fnm)
                        elif fnm in M8_WORLD:
                            F.add("A13_yul_outside_value", y, dep, fnm)
                        elif fnm in M8_TOP:
                            F.add("A13_yul_outside_value", y, dep, "top:" + fnm)
                for ref in x.get("externalReferences") or []:
                    if ref.get("suffix") in ("slot", "offset"):
                        F.add("A11_yul_unsupported_kind", x, dep, "pointer", engine_needed=True)
                        break
        # A4 같은 수신자·함수, 인자 글이 다른 둘 이상 지점
        for (_b, mem), args in ext_sites.items():
            if len(set(args)) > 1:
                F.add("A4_ext_varying_args", None, dep, "different_args")
        # A29 앞서 쓴 이름을 읽는 키(엔진 필요, 근사: 같은 본문에서 그 이름에 대한 쓰기가 접근보다 앞)
        for x in _walk(body):
            if x.get("nodeType") == "IndexAccess" and _type(x.get("baseExpression")).startswith("mapping("):
                s0 = int(x["src"].split(":")[0])
                if any(w < s0 and r in _refs(x.get("indexExpression")) for w, r in writes):
                    F.add("A29_key_written_before", x, dep, engine_needed=True)
        # ------------------------------------------------------------ 검사 원자
        arity_pairs = []
        for atom, truth, kind, cnode in checks(body):
            op = atom.get("operator") if atom.get("nodeType") == "BinaryOperation" else None
            sides = [atom.get("leftExpression"), atom.get("rightExpression")] if op in CMP else [atom]
            # M1 = A16·A17
            for sd in sides:
                callee = _internal_callee(idx, cl, sd)
                if callee is not None:
                    F.add("A16_guard_via_call_straight" if _straight(callee) else "A17_guard_via_call_branched",
                          cnode, dep, callee.get("name"))
            if op in ("==", "!="):
                l, r = (_strip_conv(s) or {} for s in sides)
                for a_, b_ in ((l, r), (r, l)):
                    is_sender = _is_msg_sender(a_)
                    if not is_sender:
                        c = _internal_callee(idx, cl, a_)
                        if c is not None and _straight(c):
                            ret = ((c.get("body") or {}).get("statements") or [{}])[-1].get("expression")
                            is_sender = _is_msg_sender(ret or {})
                    if is_sender:
                        rd = idx.by_id.get((b_ or {}).get("referencedDeclaration")) or {}
                        sub = "constant" if rd.get("constant") else "immutable" if rd.get("mutability") == "immutable" else "other"
                        require_eq = (op == "==") == truth
                        F.add("A19_sender_vs_constant", cnode, dep, sub + ("" if require_eq else ":require_ne"))
            if op in CMP:
                lens = [s for s in sides if (s or {}).get("nodeType") == "MemberAccess" and s.get("memberName") == "length"]
                if len(lens) == 1 and cnode.get("nodeType") != "ForStatement":
                    other = sides[1] if sides[0] is lens[0] else sides[0]
                    if _is_const_expr(idx, other):
                        bt = _type(lens[0].get("expression"))
                        kind_ = ("dynamic_bytes" if bt.startswith("bytes") or bt.startswith("string") else
                                 ("dynamic_array" if bt.endswith("[]") or "[] " in bt else "other"))
                        F.add("A20_length_vs_constant", cnode, dep, kind_)
                        need = _wanted_length(idx, op, truth, sides[0] is lens[0], other)
                        if kind_ == "dynamic_array" and need is not None and need > 8:
                            F.add("A20_length_vs_constant", cnode, dep, "want_len_gt8")
                if len(lens) == 2 and op in ("==", "!=") and (op == "==") == truth:   # 통과 쪽에서 같음 요구(M5)
                    arity_pairs.append((repr(_canon(lens[0].get("expression"))), repr(_canon(lens[1].get("expression")))))
                    F.add("A21_length_arity", cnode, dep)
                # A22(a)·A24·A25
                consts = [_is_const_expr(idx, s) for s in sides]
                if not any(consts):
                    st = [bool(_state_ids(idx, s)) for s in sides]
                    pa = [bool(_refs(s) & params) for s in sides]
                    arith = [(s or {}).get("nodeType") == "BinaryOperation" and s.get("operator") in ("+", "-", "*", "/")
                             for s in sides]
                    if any(st) and any(arith[i] and st[i] and pa[i] for i in range(2)):
                        F.add("A22_state_invariant", cnode, dep, "a_slot_param_arith")
                    elif all(st):
                        F.add("A22_state_invariant", cnode, dep, "a_slot_vs_slot")
                    ctx = [any((y.get("expression") or {}).get("name") == "block" and y.get("memberName") in ("timestamp", "number")
                               for y in _walk(s or {}) if y.get("nodeType") == "MemberAccess") or
                           any(y.get("name") == "now" for y in _walk(s or {})) for s in sides]
                    inp = [st[i] or pa[i] or any(y.get("nodeType") == "FunctionCall" for y in _walk(sides[i] or {}))
                           for i in range(2)]
                    if any(ctx):
                        if any(inp[i] and not ctx[i] for i in range(2)):
                            F.add("A25_cmp_input_vs_context", cnode, dep)
                    elif all(inp):
                        F.add("A24_cmp_input_vs_input", cnode, dep)
                # M10 = A23
                if any(any((y.get("expression") or {}).get("name") == "msg" and y.get("memberName") == "value"
                           for y in _walk(s or {}) if y.get("nodeType") == "MemberAccess") for s in sides):
                    F.add("A23_payable_value_check", cnode, dep, "payable_check" if is_payable else "nonpayable_check")
        if arity_pairs:
            parent = {}

            def find(a):
                while parent.setdefault(a, a) != a:
                    a = parent[a]
                return a
            for a_, b_ in arity_pairs:
                parent[find(a_)] = find(b_)
            groups = {}
            for k in parent:
                groups.setdefault(find(k), set()).add(k)
            F.f["A21_length_arity"]["group_sizes"] = sorted((len(g) for g in groups.values()), reverse=True)
    # ---------------------------------------------------------------- 함수 단위
    if is_payable:
        F.add("A23_payable_value_check", fd, 0, "payable")
    if cdef.get("contractKind") == "library" and any(p.get("storageLocation") == "storage"
                                                     for p in fd["parameters"]["parameters"]):
        F.add("A30_library_storage_param", fd, 0)
    for p in fd["parameters"]["parameters"]:
        t = _type(p)
        if t.startswith("bytes ") or t == "bytes" or t.startswith("string") or "bytes[" in t or "string[" in t:
            if not re.match(r"bytes\d", t):
                F.add("A32_dynamic_bytes_input", p, 0, "param")
    # A18 modifier 가드: `_` 앞의 require·revert
    for mi in fd.get("modifiers") or []:
        md = idx.by_id.get((mi.get("modifierName") or {}).get("referencedDeclaration")) or {}
        if md.get("nodeType") != "ModifierDefinition":
            continue
        md = cl._resolve_modifier(md)
        ph = next((int(y["src"].split(":")[0]) for y in _walk(md.get("body") or {}) if y.get("nodeType") == "PlaceholderStatement"), None)
        for atom, truth, kind, cnode in checks(md.get("body")):
            if ph is None or int(cnode["src"].split(":")[0]) < ph:
                F.add("A18_modifier_guard", cnode, 0, md.get("name"))
                break
    # A32 상태 bytes·string 읽기, A33 쓰기만
    read_ids, write_ids = set(), set()
    for n, dep in clos:
        lhs_ids = set()
        for x in _walk(n.get("body") or {}):
            if x.get("nodeType") == "Assignment":
                lhs = x.get("leftHandSide") or {}
                root = lhs
                while root.get("nodeType") in ("IndexAccess", "MemberAccess"):
                    root = root.get("baseExpression") or root.get("expression") or {}
                if root.get("nodeType") == "Identifier":
                    lhs_ids.add(root.get("id"))
                    if x.get("operator") == "=":
                        write_ids.add(root.get("referencedDeclaration"))
                    else:
                        read_ids.add(root.get("referencedDeclaration"))
        for x in _walk(n.get("body") or {}):
            if x.get("nodeType") == "Identifier" and x.get("id") not in lhs_ids:
                rd = idx.by_id.get(x.get("referencedDeclaration")) or {}
                if rd.get("stateVariable"):
                    read_ids.add(rd["id"])
                    t = _type(rd)
                    if t.startswith("bytes") and not re.match(r"bytes\d", t) or t.startswith("string") or \
                            "=> bytes" in t and "=> bytes32" not in t or "=> string" in t:
                        F.add("A32_dynamic_bytes_input", x, dep, "state")
    wo = {w for w in write_ids - read_ids if (idx.by_id.get(w) or {}).get("stateVariable")}
    if wo:
        F.add("A33_write_only_access", None, 0, None, state_vars=sorted((idx.by_id[w].get("name") for w in wo)))
    return F.f


def _const_int(idx, e):
    e = _strip_conv(e) or {}
    if e.get("nodeType") == "Literal" and e.get("kind") == "number":
        try:
            return int(str(e.get("value")).replace("_", ""), 0)
        except ValueError:
            return None
    if e.get("nodeType") == "Identifier":
        ref = idx.by_id.get(e.get("referencedDeclaration")) or {}
        if ref.get("constant") and ref.get("value") is not None:
            return _const_int(idx, ref["value"])
    return None


def _zero_value(idx, v, fn_node, call_sites, _seen=None):
    """M7 0 값 제외(DECISIONS 27-46): value 식이 리터럴·상수 0 이거나, 둘러싼 함수의 파라미터이고 폐포 안 그 함수 호출 지점의
    해당 인자가 모두 0 이면 송금이 아니다. 호출 지점의 인자가 다시 그 호출자의 파라미터면 끝까지 따라간다(생성기의 경로별
    치환과 같은 결과 — VERIFY_B-2026-12-12-48 §6). 호출 지점이 없으면(대상 함수 자신의 파라미터) 0 이 아니라고 본다.
    되부름 고리는 _seen 으로 끊는다(고리 안 값은 0 이 아니라고 본다)."""
    if v is None:
        return False
    if _const_int(idx, v) == 0:
        return True
    v0 = _strip_conv(v) or {}
    if v0.get("nodeType") == "Identifier" and fn_node.get("nodeType") == "FunctionDefinition":
        ps = [p["id"] for p in (fn_node.get("parameters") or {}).get("parameters") or []]
        if v0.get("referencedDeclaration") in ps:
            key = (fn_node["id"], v0["referencedDeclaration"])
            seen = set(_seen or ())
            if key in seen:
                return False
            seen.add(key)
            i = ps.index(v0["referencedDeclaration"])
            sites = call_sites.get(fn_node["id"]) or []
            return bool(sites) and all(0 <= i - sh < len(args) and _zero_value(idx, args[i - sh], caller, call_sites, seen)
                                       for args, sh, caller in sites)
    return False


def _wanted_length(idx, op, truth, len_on_left, other):
    """M4: 통과 쪽에서 요구하는 최소 길이(알 수 없으면 None)."""
    c = _const_int(idx, other)
    if c is None:
        return None
    flip = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
    neg = {"==": "!=", "!=": "==", "<": ">=", ">=": "<", ">": "<=", "<=": ">"}
    o = op if truth else neg[op]
    if not len_on_left:
        o = flip.get(o, o)
    return {"==": c, ">=": c, ">": c + 1}.get(o)


def _cmp_or_key(idx, par, child_id):
    return (par.get("nodeType") == "BinaryOperation" and par.get("operator") in CMP) or \
        (par.get("nodeType") == "IndexAccess" and (par.get("indexExpression") or {}).get("id") == child_id)


def _in_unchecked(idx, x):
    nid = x.get("id")
    while nid is not None:
        n = idx.by_id.get(nid) or {}
        if n.get("nodeType") == "UncheckedBlock":
            return True
        nid = idx.parent.get(nid)
    return False
