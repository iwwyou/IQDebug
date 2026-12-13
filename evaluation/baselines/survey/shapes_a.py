"""검증 세션 목록 A1–A37(evaluation/reviews/VERIFY_R-2026-12-12-04.md) 과 생성기 관련 정식 정의 M1–M10
(evaluation/Dataset/SHAPE_DEFINITIONS_GENERATOR.md) 의 AST 판정. baseline 독립 경로 — 생성기 코드는 가져다 쓰지 않는다.

M 정의가 있는 모양은 그 정의를 따른다: M1→A16·A17, M2→A28, M3→A19, M4→A20, M5→A21, M6→A3·A8, M7→A9, M8→A12·A13(+A11 근사),
M9→A22, M10→A23. 표지 값 = {"sub": [하위 표지], "src": [위치 ≤3], "depth": 폐포 최소 깊이(0 = 대상 함수·modifier)}.
[엔진 필요] 모양(A11·A29·A31)은 AST 근사이고 표지에 "engine_needed": true 를 붙인다. A28(M2)의 "풀 수 있음" 은 엔진 entryKey 가
먼저 풀 수 있어 AST 로는 과소 집계일 수 있다.

survey v2 (B-2026-12-13-133, 구현 세션 검토 I-2026-12-13-92 review_M1_M10.md 를 검증 세션이 전함):
  공통 폐포는 라이브러리 함수를 visibility 와 무관하게 따른다(shape_survey._callees). callee 파라미터는 폐포 안 호출 지점 인자로
  치환해 진입 이름을 정한다(_chains·_origin1 — M2·M4·M5·M9). M7 에 Yul selfdestruct. M5 묶음 크기는 함수 단위로 한 번 센다.
  M4·M5 는 동적 배열만(bytes·string 은 dynamic_bytes, bytesN·정적 배열 제외), X 출처는 상태변수 경로·타깃 파라미터만,
  push·pop 이 앞서면 written_before. M2 의 storage 읽기는 상태변수 접근 경로 식만. M9 의 SafeMath .sub 는 0.8 미만·빼는 값이
  칸이나 파라미터·trySub 제외. M8 의 A11 builtin 분류는 엔진 표 engine_api.yul_builtin_kind(이름 조회만, 분석은 돌리지 않음).
survey v2 보충(B-2026-12-13-134, 구현 세션 재검토 I-2026-12-13-95 review_survey_v2.md, 검증 세션 전달):
  출처는 호출 경로마다 따로 본다(_chains·_origin1 — 경로 = 그 노드에서 타깃까지 호출 지점의 사슬, modifier 호출 인자도 호출 지점).
  M4·M5 는 한 경로라도 state·param 이면 센다, 경로가 섞이면 하위 표지 mixed_origin. M2 의 "풀 수 있음" 은 한 경로에서 초기화식의
  모든 이름이 진입 이름이면, storage 읽기는 한 경로라도 state 면. M9 의 상태 판정도 출처로(라이브러리 storage 포인터 `self.x`).
  SafeMath .sub 는 판 제한 없음(0.8 이상에서도 underflow revert 검사). 경로 수가 CHAIN_CAP 을 넘으면 앞 CHAIN_CAP 개만 보고 chain_cap 표시.
  한계: 경로를 끝까지 펼치므로 같은 callee 가 여러 번 불리는 깊은 폐포에서 경로 수가 커진다(상한으로 자름). M5 묶음 키는 이름이 모두
  상태변수인 식은 함수 전체에서 하나로 묶고, 그 밖(파라미터·지역)은 노드 안에서만 묶는다.
survey v2 마지막 보충(B-2026-12-13-135, 구현 세션 재확인 I-2026-12-13-98 review_survey_v2b.md, 검증 세션 전달):
  경로 열거(_chains)는 M2 "풀 수 있음"(이름 사이 경로 상관이 필요한 곳)에만 쓰고, 상한에 걸리면 chain_cap 을 남긴다.
  식 하나의 출처만 묻는 곳(M4 X, M5 A·B, M9)은 경로를 열거하지 않고 메모이즈한 합집합 출처(_OriginU)를 쓴다 — 경로마다 뿌리가
  하나라 합집합이 곧 경로별 출처의 모임이고 상한이 없다. "한 경로라도" = 합집합이 state·param 을 품음, 섞임 = 합집합에 그 밖이 있음.
  M9 의 state·param 판정은 피연산자 접근 경로의 뿌리로 한다(`localArr[stateIdx]` 의 index 는 뿌리가 아님, _operands).
  M2 의 "풀 수 있음" 은 초기화식 뿌리가 state 인 경로에서만 본다.
  남는 한계: M5 의 A·B 진입 출처가 서로 다른 경로여도 센다. 되부름은 survey 가 고리에서 끊고(그 자리는 other) 생성기는 깊이
  상한에서 끊는다.
survey v3(B-2026-12-13-142, 검증 세션 전달 — 정의 SHAPE_DEFINITIONS_GENERATOR 738264e6ac68, LOG_impl I-101):
  M2 판정 넓힘: 초기화식이 struct 생성식이고 키가 읽는 멤버(한 단계 `v.e`) 자리의 인자가 storage 읽기면 센다(하위 표지
  struct_ctor). 멤버가 더 깊은 키(`v.a.b`)는 세지 않는다(한계). 쓰기 경계는 멤버 단위로: 통째 대입·delete 는 풀 수 없음,
  같은 경로 `=` 는 그 오른쪽으로 다시 풂, 겹치는 그 밖의 쓰기는 풀 수 없음, 다른 멤버 쓰기는 상관없음.
  출처: `bytes(x)`·`string(x)` 형변환으로 초기화한 memory 지역 변수만 x 로 따라간다(B-2026-12-13-141). 그 밖의 memory 지역
  변수는 local 그대로다. 남는 한계: 식 안 대입(`(r = a * k) / k == a`)의 오른쪽은 _operands 가 보지 않는다(B-140).
"""
import os
import re
import sys

from shape_survey import _walk, _type, _is_msg_sender, _strip_conv   # noqa: E402 (같은 폴더)

CMP = {"==", "!=", "<", "<=", ">", ">="}
YUL_CONTROL = {"YulIf", "YulSwitch", "YulForLoop", "YulFunctionDefinition", "YulLeave", "YulBreak", "YulContinue"}
YUL_CALL = {"call", "staticcall", "delegatecall", "callcode", "create", "create2"}
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
_YUL_KIND = {}


def _yul_kind(name):
    """엔진 표(engine_api.yul_builtin_kind): "global" / None(해석함) / state_op / terminate / control. 이름 조회만 한다(M8, v2)."""
    if name not in _YUL_KIND:
        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        import engine_api
        _YUL_KIND[name] = engine_api.yul_builtin_kind(name)
    return _YUL_KIND[name]


_LOC = r"(?: (?:storage|memory|calldata)(?: ref| pointer)?)?"
ENTRY = {"state", "param", "global"}


def _len_kind(t):
    """`.length` 를 가진 식의 타입 → dynamic_array(동적 배열, 원소가 bytes·string 이어도) / dynamic_bytes(bytes·string) / None(bytesN·정적 배열)."""
    if re.search(r"\[\]" + _LOC + "$", t or ""):
        return "dynamic_array"
    if re.match(r"^(bytes|string)" + _LOC + "$", t or ""):
        return "dynamic_bytes"
    return None


def _elem_bytes_string(t):
    # 원소 위치가 붙은 꼴(`bytes storage ref[] storage ref`)도 받는다 — v2 는 `bytes[]` 만 봐서 늘 거짓이었다(B-142 단위 확인)
    return bool(re.match(r"^(bytes|string)" + _LOC + r"\[\]", t or ""))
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


def _mpath(e):
    """접근 경로 식 → (뿌리 Identifier 의 선언 id, 멤버 경로 목록). index 자리는 "[]". 뿌리가 이름이 아니면 (None, None)(v3, M2 쓰기 경계)."""
    e, ms = _strip_conv(e) or {}, []
    while True:
        nt = e.get("nodeType")
        if nt == "MemberAccess":
            ms.append(e.get("memberName"))
            e = e.get("expression") or {}
        elif nt == "IndexAccess":
            ms.append("[]")
            e = e.get("baseExpression") or {}
        elif nt == "Identifier":
            return e.get("referencedDeclaration"), ms[::-1]
        else:
            return None, None


def _prefix(a, b):
    return len(a) <= len(b) and b[:len(a)] == a


def _struct_arg(idx, ctor, member):
    """struct 생성식 `S(a, b)`·`S({x: a})` 에서 member 자리의 인자(v3, M2 넓힘 — 생성기 _render_alias structConstructorCall 갈래)."""
    sd = idx.by_id.get((ctor.get("expression") or {}).get("referencedDeclaration")) or {}
    if sd.get("nodeType") != "StructDefinition":
        return None
    args, names = ctor.get("arguments") or [], ctor.get("names") or []
    if names:
        return args[names.index(member)] if member in names else None
    mem = [m.get("name") for m in sd.get("members") or []]
    j = mem.index(member) if member in mem else -1
    return args[j] if 0 <= j < len(args) else None


def _conv_copy_arg(idx, d):
    """memory 지역 변수가 `bytes(x)`·`string(x)` 형변환으로 초기화됐으면 x(v3, B-2026-12-13-141 좁은 규칙). 그 밖은 None.
    x 의 출처는 부르는 쪽이 따라간다(파라미터·상태변수면 그것, 아니면 local·other)."""
    if d.get("nodeType") != "VariableDeclaration" or d.get("storageLocation") != "memory":
        return None
    st = idx.by_id.get(idx.parent.get(d["id"])) or {}
    init = st.get("initialValue") if st.get("nodeType") == "VariableDeclarationStatement" else None
    if not init or init.get("nodeType") != "FunctionCall" or init.get("kind") != "typeConversion" or not init.get("arguments"):
        return None
    if _len_kind(_type(init)) != "dynamic_bytes":        # `bytes(s)` 는 s 의 위치를 따른다(calldata string → bytes calldata)
        return None
    return init["arguments"][0]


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
                call_sites.setdefault(callee["id"], []).append((args, shift, n0, x))
        # modifier 호출 인자도 호출 지점이다(생성기 ast_conds._walk_function 201–212 와 같음, v2 보충)
        if n0.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
            for mi in n0.get("modifiers") or []:
                mref = idx.by_id.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
                if mref is not None and mref.get("nodeType") == "ModifierDefinition":
                    mdf = cl._resolve_modifier(mref)
                    call_sites.setdefault(mdf["id"], []).append((mi.get("arguments") or [], 0, n0, mi))
    # ---------------------------------------------------------------- 노드 단위
    ou = _OriginU(idx, call_sites, params)
    ch_cache = {}

    def chains(node):
        if node.get("id") not in ch_cache:
            ch_cache[node.get("id")] = _chains(node, call_sites)
        return ch_cache[node.get("id")]

    def has(e, node, what):
        """M9: 피연산자 접근 경로의 뿌리 출처에 what 이 있는가(합집합, 상한 없음)."""
        return any(what in ou(o, node) for o in _operands(e))
    pl = lambda e, node: has(e, node, "param")      # noqa: E731
    stl = lambda e, node: has(e, node, "state")     # noqa: E731
    arity_pairs = []                     # M5: 함수 단위로 모은다(v2 — 예전에는 노드마다 덮어썼다)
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
        mwrites = []                     # M2 멤버 단위 쓰기: (위치, 뿌리 id, 멤버 경로, 연산자, 오른쪽 식)(v3)
        for x in _walk(body):
            if x.get("nodeType") == "Assignment":
                writes += [(int(x["src"].split(":")[0]), y.get("referencedDeclaration"))
                           for y in _walk(x.get("leftHandSide") or {}) if y.get("nodeType") == "Identifier"]
                lhs = x.get("leftHandSide") or {}
                for t in (lhs.get("components") or [] if lhs.get("nodeType") == "TupleExpression" else [lhs]):
                    rid, ms = _mpath(t)
                    if rid is not None:
                        mwrites.append((int(x["src"].split(":")[0]), rid, ms, x.get("operator"),
                                        x.get("rightHandSide") if lhs.get("nodeType") != "TupleExpression" else None))
            elif x.get("nodeType") == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                if x.get("operator") != "delete":
                    writes += [(int(x["src"].split(":")[0]), y.get("referencedDeclaration"))
                               for y in _walk(x.get("subExpression") or {}) if y.get("nodeType") == "Identifier"]
                rid, ms = _mpath(x.get("subExpression"))
                if rid is not None:
                    mwrites.append((int(x["src"].split(":")[0]), rid, ms, x.get("operator"), None))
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
                # SafeMath .sub (M9 b, v2): 라이브러리 sub(trySub 제외), 빼이는 값이 상태변수 칸, 빼는 값이 칸이나 파라미터. 판 제한 없음(v2 보충)
                if e.get("nodeType") == "MemberAccess" and e.get("memberName") == "sub":
                    sref = idx.by_id.get(e.get("referencedDeclaration")) or {}
                    if (idx.contract_of(sref.get("id")) or {}).get("contractKind") == "library":
                        b_ = e.get("expression") or {}
                        args_ = x.get("arguments") or []
                        direct = (idx.by_id.get(b_.get("referencedDeclaration")) or {}).get("nodeType") == "ContractDefinition"
                        minu, subt = (args_[0] if args_ else None, args_[1] if len(args_) > 1 else None) if direct else \
                            (b_, args_[0] if args_ else None)
                        if stl(minu, n) and subt is not None and (stl(subt, n) or pl(subt, n)):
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
                    root = _strip_conv(ie) or {}
                    while root.get("nodeType") == "MemberAccess":      # 정의: 지역 변수의 멤버(또는 그 변수) — index 사슬은 아님(v2)
                        root = root.get("expression") or {}
                    rd = idx.by_id.get(root.get("referencedDeclaration")) or {} if root.get("nodeType") == "Identifier" else {}
                    if rd.get("nodeType") == "VariableDeclaration" and rd.get("storageLocation") == "memory" and \
                            not rd.get("stateVariable"):
                        st = idx.by_id.get(idx.parent.get(rd["id"])) or {}
                        init = st.get("initialValue") if st.get("nodeType") == "VariableDeclarationStatement" else None
                        i0 = _strip_conv(init) or {}
                        _, kms = _mpath(ie)                          # 키의 멤버 경로(지역 변수 뿌리 기준)
                        # 판정(정의 738264e6ac68): 초기화식이 storage 읽기(상태변수 또는 그 경로를 가리키는 storage 포인터의
                        # 접근 경로 식), 또는 struct 생성식이고 키가 읽는 멤버 자리의 인자가 storage 읽기(v3 넓힘).
                        # struct 생성식은 키가 멤버 한 단계(`v.e`)일 때만 본다 — 더 깊으면 세지 않는다(한계).
                        src_e = None
                        if init is not None and i0.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess"):
                            src_e, via = init, "copy"
                        elif init is not None and i0.get("nodeType") == "FunctionCall" and \
                                i0.get("kind") == "structConstructorCall" and kms is not None and len(kms) == 1:
                            arg = _struct_arg(idx, i0, kms[0])
                            if arg is not None and (_strip_conv(arg) or {}).get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess"):
                                src_e, via = arg, "struct_ctor"
                        chs, ccap = chains(n)
                        if src_e is not None and "state" in {_origin1(idx, src_e, n, c, params) for c in chs}:
                            if via == "struct_ctor":
                                F.add("A28_memory_copy_key", x, dep, "struct_ctor")
                            s_acc = int(x["src"].split(":")[0])
                            # 멤버 단위 쓰기 경계(정의 M2 경계 사례, I-101): 접근 전 쓰기를 소스 순서로 본다.
                            #   지역 변수 통째 대입·delete → 별칭을 버림(풀 수 없음). 키 경로와 같은 경로에 `=` → 그 오른쪽으로 다시 풂.
                            #   키 경로와 겹치는 그 밖의 쓰기(복합 대입·++·--·delete·더 깊은 경로 쓰기) → 풀 수 없음. 다른 멤버 쓰기는 상관없음.
                            eff, broken = src_e, False
                            for w, rid, wms, op, rhs in sorted(mwrites, key=lambda t: t[0]):
                                if w >= s_acc or rid != rd["id"]:
                                    continue
                                if not wms:
                                    broken = True
                                elif kms is not None and wms == kms and op == "=" and rhs is not None:
                                    eff, broken = rhs, False
                                elif kms is not None and (_prefix(wms, kms) or _prefix(kms, wms)):
                                    broken = True
                            # 풀 수 있음 = 한 호출 경로에서 (다시 푼) 식의 이름이 모두 진입 이름(상태변수·타깃 파라미터·전역)(v2 보충).
                            # 다시 풀지 않았으면 storage 읽기 식의 뿌리가 state 인 경로에서만 본다(마지막 보충).
                            ids_ = [y for y in _walk(eff) if y.get("nodeType") == "Identifier"]
                            oks = [all(_origin1(idx, y, n, c, params) in ENTRY for y in ids_) for c in chs
                                   if eff is not src_e or _origin1(idx, src_e, n, c, params) == "state"]
                            ok = any(oks) and not broken
                            if ok and not all(oks):
                                F.add("A28_memory_copy_key", x, dep, "mixed_origin")
                            if ccap:
                                F.add("A28_memory_copy_key", x, dep, "chain_cap")
                            init_loop = loop_of.get(init.get("id"))
                            looped = init_loop is not None and bool(_refs(src_e) & init_loop[1])
                            # 뿌리(식이 읽는 이름)를 접근 전에 이 본문에서 쓰면 진입 값 키가 아니다(M2 경계)
                            if any(w < s_acc and r in _refs(eff) for w, r in writes):
                                ok = False
                            F.add("A28_memory_copy_key", x, dep,
                                  "loop_index" if looped else ("resolvable" if ok else "unresolvable"))
            elif nt == "Assignment" and x.get("operator") == "-=":
                l, r = x.get("leftHandSide"), x.get("rightHandSide")
                if solc08 and stl(l, n) and (stl(r, n) or pl(r, n)) and not _in_unchecked(idx, x):
                    F.add("A22_state_invariant", x, dep, "b_sub_assign")
            elif nt == "BinaryOperation" and x.get("operator") == "-":
                l, r = x.get("leftExpression"), x.get("rightExpression")
                if solc08 and stl(l, n) and (stl(r, n) or pl(r, n)) and not _in_unchecked(idx, x):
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
                user_fns = {y.get("name") for y in _walk(x.get("AST") or {}) if y.get("nodeType") == "YulFunctionDefinition"}
                for y in _walk(x.get("AST") or {}):
                    yt = y.get("nodeType")
                    if yt in YUL_CONTROL:
                        F.add("A11_yul_unsupported_kind", y, dep, "control", engine_needed=True)
                    elif yt == "YulFunctionCall":
                        fnm = (y.get("functionName") or {}).get("name")
                        # builtin 분류는 엔진 표(v2). 이 블록에서 정의한 Yul 함수의 호출은 정의(control)로 이미 셌다.
                        k_ = None if fnm in user_fns else _yul_kind(fnm)
                        if k_ in ("state_op", "terminate", "control"):
                            F.add("A11_yul_unsupported_kind", y, dep, k_, engine_needed=True)
                        if fnm == "selfdestruct":           # M7: Yul selfdestruct 도 잔고 전송(v2, 생성기 _note_yul 554–555)
                            F.add("A9_value_transfer", y, dep, "selfdestruct")
                        if fnm in YUL_CALL:
                            # A9(M7 갱신, 사용자 결정 2026-12-12): Yul call·callcode 의 value(셋째 인자)가 상수 0 이 아니면 ETH 송금
                            args = y.get("arguments") or []
                            if fnm in ("call", "callcode") and len(args) >= 3 and not (
                                    args[2].get("nodeType") == "YulLiteral" and str(args[2].get("value")) in ("0", "0x0", "0x00")):
                                F.add("A9_value_transfer", y, dep, "yul_call")
                            if fnm in ("create", "create2"):
                                F.add("A35_new_contract", y, dep, "yul:" + fnm)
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
                    X = lens[0].get("expression")
                    kind_ = _len_kind(_type(X))
                    o_ = ou(X, n)
                    # v2: 동적 배열·bytes/string 만(bytesN·정적 배열 제외), X 출처 = 상태변수 경로·타깃 파라미터 — 한 경로라도(v2 보충)
                    if _is_const_expr(idx, other) and kind_ is not None and o_ & {"state", "param"}:
                        F.add("A20_length_vs_constant", cnode, dep, kind_)
                        if o_ - {"state", "param"}:
                            F.add("A20_length_vs_constant", cnode, dep, "mixed_origin")
                        if kind_ == "dynamic_array":
                            if _elem_bytes_string(_type(X)):
                                F.add("A20_length_vs_constant", cnode, dep, "elem_bytes_string")
                            need = _wanted_length(idx, op, truth, sides[0] is lens[0], other)
                            if need is not None and need > 8:
                                F.add("A20_length_vs_constant", cnode, dep, "want_len_gt8")
                            if _pushed_before(body, X, cnode):      # 검사 전 push·pop — 생성기는 적용하지 않는다(M4 경계)
                                F.add("A20_length_vs_constant", cnode, dep, "written_before")
                if len(lens) == 2 and op in ("==", "!=") and (op == "==") == truth:   # 통과 쪽에서 같음 요구(M5)
                    A_, B_ = lens[0].get("expression"), lens[1].get("expression")
                    oa, ob = ou(A_, n), ou(B_, n)
                    if all(_len_kind(_type(z)) == "dynamic_array" for z in (A_, B_)) and \
                            oa & {"state", "param"} and ob & {"state", "param"}:
                        arity_pairs.append((_arity_key(idx, A_, n), _arity_key(idx, B_, n)))
                        F.add("A21_length_arity", cnode, dep,
                              "elem_bytes_string" if any(_elem_bytes_string(_type(z)) for z in (A_, B_)) else None)
                        if (oa | ob) - {"state", "param"}:
                            F.add("A21_length_arity", cnode, dep, "mixed_origin")
                # A22(a)·A24·A25
                consts = [_is_const_expr(idx, s) for s in sides]
                if not any(consts):
                    st = [stl(s, n) for s in sides]          # v2 보충: 출처로(storage 포인터 포함)
                    pa = [pl(s, n) for s in sides]            # v2: callee 파라미터는 호출 지점 인자로 치환(M9 a)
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
    # ---------------------------------------------------------------- 함수 단위
    if arity_pairs:                      # M5 묶음 크기 — 함수 단위 한 번(v2). 키는 (노드 id, 식) 이라 다른 함수의 같은 이름은 묶지 않는다.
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
                                       for args, sh, caller, _call in sites)
    return False


CHAIN_CAP = 64


def _chains(fn_node, call_sites, _stack=()):
    """fn_node 에서 타깃까지의 호출 경로 목록과 상한 도달 여부(v2 보충). 경로 = [fn_node 의 호출 지점, 그 호출자의 호출 지점, …],
    호출 지점 = (인자, 바인딩 이동, 호출자 노드, 호출 노드). 호출 지점이 없는 노드(타깃)나 되부름 고리에서 끝난다([] 하나)."""
    sites = call_sites.get(fn_node.get("id")) or []
    if not sites or fn_node.get("id") in _stack:
        return [[]], False
    out, cap = [], False
    for site in sites:
        rest, c2 = _chains(site[2], call_sites, _stack + (fn_node.get("id"),))
        cap = cap or c2
        for r in rest:
            if len(out) >= CHAIN_CAP:
                return out, True
            out.append([site] + r)
    return out, cap


def _origin1(idx, e, fn_node, chain, params, _depth=0):
    """한 호출 경로 위에서 식 e 의 뿌리 출처: state(상태변수·그 경로를 가리키는 storage 포인터) / param(타깃 파라미터) /
    global(msg·block 등, 음수 id) / local / other. callee·modifier 파라미터는 그 경로의 호출 지점 인자로 치환한다
    (using-for 로 묶인 첫 파라미터는 호출 식 `x.f(...)` 의 x)."""
    if _depth > 50:
        return "other"
    e0 = _strip_conv(e) or {}
    while e0.get("nodeType") in ("MemberAccess", "IndexAccess"):
        e0 = _strip_conv(e0.get("expression") or e0.get("baseExpression")) or {}
    if e0.get("nodeType") != "Identifier" or e0.get("referencedDeclaration") is None:
        return "other"
    r = e0["referencedDeclaration"]
    if r < 0:
        return "global"
    d = idx.by_id.get(r) or {}
    if d.get("stateVariable"):
        return "other" if d.get("constant") else "state"
    if r in params:
        return "param"
    ps = [p["id"] for p in (fn_node.get("parameters") or {}).get("parameters") or []] \
        if fn_node.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") else []
    if r in ps:
        if not chain:
            return "other"
        args, sh, caller, call = chain[0]
        j = ps.index(r) - sh
        if 0 <= j < len(args):
            return _origin1(idx, args[j], caller, chain[1:], params, _depth + 1)
        if j == -1:
            return _origin1(idx, (_call_target(call)[0] or {}).get("expression"), caller, chain[1:], params, _depth + 1)
        return "other"
    if d.get("nodeType") == "VariableDeclaration" and d.get("storageLocation") == "storage":
        st = idx.by_id.get(idx.parent.get(d["id"])) or {}
        init = st.get("initialValue") if st.get("nodeType") == "VariableDeclarationStatement" else None
        if init is not None:
            return _origin1(idx, init, fn_node, chain, params, _depth + 1)
    x = _conv_copy_arg(idx, d)                           # v3: bytes(x)·string(x) memory 사본은 x 로
    if x is not None:
        return _origin1(idx, x, fn_node, chain, params, _depth + 1)
    return "local"


class _OriginU:
    """식의 뿌리 출처 합집합(모든 호출 경로)을 메모이즈해 낸다 — 상한 없음(마지막 보충). callee·modifier 파라미터 출처는
    (노드, 파라미터) 마다 한 번 계산한다. 되부름 고리의 되돌아오는 간선은 other 로 끊는다."""

    def __init__(self, idx, call_sites, params):
        self.idx, self.call_sites, self.params = idx, call_sites, params
        self.memo, self.inprog = {}, set()

    def __call__(self, e, fn_node, _depth=0):
        idx = self.idx
        if _depth > 50:
            return {"other"}
        e0 = _strip_conv(e) or {}
        while e0.get("nodeType") in ("MemberAccess", "IndexAccess"):
            e0 = _strip_conv(e0.get("expression") or e0.get("baseExpression")) or {}
        if e0.get("nodeType") != "Identifier" or e0.get("referencedDeclaration") is None:
            return {"other"}
        r = e0["referencedDeclaration"]
        if r < 0:
            return {"global"}
        d = idx.by_id.get(r) or {}
        if d.get("stateVariable"):
            return {"other"} if d.get("constant") else {"state"}
        if r in self.params:
            return {"param"}
        ps = [p["id"] for p in (fn_node.get("parameters") or {}).get("parameters") or []] \
            if fn_node.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") else []
        if r in ps:
            key = (fn_node["id"], r)
            if key in self.memo:
                return self.memo[key]
            if key in self.inprog:
                return {"other"}
            self.inprog.add(key)
            sites = self.call_sites.get(fn_node["id"]) or []
            out = set() if sites else {"other"}
            for args, sh, caller, call in sites:
                j = ps.index(r) - sh
                if 0 <= j < len(args):
                    out |= self(args[j], caller, _depth + 1)
                elif j == -1:
                    out |= self((_call_target(call)[0] or {}).get("expression"), caller, _depth + 1)
                else:
                    out.add("other")
            self.inprog.discard(key)
            self.memo[key] = out
            return out
        if d.get("nodeType") == "VariableDeclaration" and d.get("storageLocation") == "storage":
            st = idx.by_id.get(idx.parent.get(d["id"])) or {}
            init = st.get("initialValue") if st.get("nodeType") == "VariableDeclarationStatement" else None
            if init is not None:
                return self(init, fn_node, _depth + 1)
        x = _conv_copy_arg(idx, d)                       # v3: bytes(x)·string(x) memory 사본은 x 로
        if x is not None:
            return self(x, fn_node, _depth + 1)
        return {"local"}


def _operands(e):
    """산술·비교 식의 피연산자 접근 경로(Identifier·MemberAccess·IndexAccess) — index 식 안으로는 들어가지 않는다.
    호출 결과·리터럴은 넣지 않는다(타입 변환은 벗긴다)."""
    e = _strip_conv(e) or {}
    nt = e.get("nodeType")
    if nt in ("Identifier", "MemberAccess", "IndexAccess"):
        return [e]
    if nt == "BinaryOperation":
        return _operands(e.get("leftExpression")) + _operands(e.get("rightExpression"))
    if nt == "UnaryOperation":
        return _operands(e.get("subExpression"))
    if nt == "TupleExpression":
        return [o for c in e.get("components") or [] if c for o in _operands(c)]
    if nt == "Conditional":
        return _operands(e.get("trueExpression")) + _operands(e.get("falseExpression"))
    return []


def _arity_key(idx, z, node):
    """M5 묶음 키: 식의 이름이 모두 상태변수면 함수 전체에서 같은 키, 아니면 노드 안에서만(v2 보충)."""
    ids_ = [y for y in _walk(z or {}) if y.get("nodeType") == "Identifier"]
    if ids_ and all((idx.by_id.get(y.get("referencedDeclaration")) or {}).get("stateVariable") for y in ids_):
        return ("state", repr(_canon(z)))
    return (node.get("id"), repr(_canon(z)))


def _pushed_before(body, X, cnode):
    """검사(cnode) 앞에서 같은 X 에 push·pop 을 부르는가(M4 written_before)."""
    cx, s0 = repr(_canon(X)), int(cnode["src"].split(":")[0])
    for y in _walk(body or {}):
        if y.get("nodeType") == "FunctionCall":
            e = y.get("expression") or {}
            if e.get("nodeType") == "MemberAccess" and e.get("memberName") in ("push", "pop") and \
                    repr(_canon(e.get("expression"))) == cx and int(y["src"].split(":")[0]) < s0:
                return True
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
