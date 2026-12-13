"""정적 전수 조사(AST) — 선정 2,653 함수의 코드 모양 표지 (사용자 결정 2026-12-12, 검증 세션 전달, B-2026-12-12-48).

baseline 자체 AST 경로를 쓴다: 타깃마다 forge 빌드(ast·build_info 켬)의 out/ artifact AST. 생성기(gen_cases·ast_conds) Walk 는
쓰지 않는다(독립성). 함수 찾기 = definition_id 의 (원본 경로 → norm_sources 타깃·상대경로, src start:len).

사용:
  shape_survey.py build [--only <tid 목록 파일>]     # 타깃마다 work/<tid>/survey/ 에 forge 빌드 (실행 — 순서 규칙을 따른다)
  shape_survey.py scan [--source survey|exec_v2] --out <이름>   # AST 를 읽어 함수별 표지 → results/<이름>.jsonl·.summary.json
  shape_survey.py compare --scan <이름> --exec <기준 실행 이름>   # 표지 ↔ 하네스 실행 사실 대조(맞음·놓침·헛짚음)

모양(표지)은 SHAPES 에 이름·정의를 둔다. 정의가 아직 오지 않은 모양(생성기 쪽)은 넣지 않았다 — 오면 더한다.
엔진이 있어야 셀 수 있는 모양은 'engine_needed' 로 따로 둔다(여기서 세지 않는다).
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.normpath(os.path.join(HERE, "..", "harness"))
sys.path.insert(0, HARNESS)
import common as C          # noqa: E402

EVAL = C.EVAL
DATASET = os.path.join(EVAL, "Dataset")
NORM = os.path.join(DATASET, "norm_sources")
RESULTS = os.path.join(HERE, "results")
EIP170 = 24576
SURVEY_VERSION = "v3"   # v3 (B-2026-12-13-142): M2 struct 생성식·멤버 단위 쓰기 경계, bytes·string 사본 출처, elem_bytes_string 정규식. v2 (B-2026-12-13-133): 라이브러리 visibility 무관 폐포, M2·M4·M5·M7·M8·M9 수정(shapes_a 머리말)

ENV_MEMBERS = {("block", "timestamp"), ("block", "number"), ("block", "chainid"), ("block", "coinbase"),
               ("block", "gaslimit"), ("block", "basefee"), ("block", "prevrandao"), ("block", "difficulty"),
               ("block", "blobbasefee"), ("tx", "gasprice"), ("tx", "origin"), ("now", None)}
ENV_FUNCS = {"blockhash", "gasleft", "blobhash"}
YUL_ENV = {"timestamp", "number", "chainid", "coinbase", "gaslimit", "basefee", "prevrandao", "difficulty", "gasprice",
           "origin", "selfbalance", "balance", "blockhash", "gas", "blobbasefee", "blobhash"}
YUL_LOWLEVEL = {"call", "callcode", "delegatecall", "staticcall", "create", "create2"}
LOWLEVEL_MEMBERS = {"call", "delegatecall", "staticcall", "send", "transfer", "callcode"}

# 이름 → 정의(한 줄). 출처: B-2026-12-12-45 (baseline 하네스 쪽 11 모양).
SHAPES = {
    "B1_ctor_ext_call": "대상 컨트랙트 배포 때 실행되는 코드(선형화된 모든 생성자·그 modifier·내부 호출·상태변수 초기식)에 외부 호출이 있음. "
                        "하위 표지: 수신자 msg.sender / 생성자 인자 / 상수·리터럴 / 그 밖",
    "B2_ctor_guard": "그 배포 코드의 require·revert·assert(조건식)가 생성자 인자나 msg.sender 를 읽음",
    "B3_ctor_params": "대상 컨트랙트(선형화 중 가장 파생된 생성자)의 인자 개수·타입 꼴(address·배열·struct·string/bytes·정수)",
    "B4_abstract": "대상 컨트랙트가 abstract 이거나 구현 없는 함수가 남음(fullyImplemented=false), 또는 interface",
    "B4b_library": "대상 컨트랙트가 library (호출 하네스가 필요한 꼴)",
    "B5_visibility": "대상 함수 가시성 internal / private (상속 하네스·private 패치가 필요한 꼴)",
    "B6_storage_ref_param": "대상 함수 파라미터에 storage 참조가 있음",
    "B7_external_library": "대상 함수 폐포가 public·external 라이브러리 함수를 부름(링크·DELEGATECALL). 컨트랙트 수준(배포에 링크가 필요)은 B7c",
    "B8_reads_immutable": "대상 함수 폐포가 immutable 상태변수를 읽음",
    "B9_code_size": "대상 컨트랙트 런타임 코드가 EIP-170 한도(24,576 B, optimizer off 빌드)를 넘음",
    "B10_env_reads": "대상 함수 폐포가 실행 환경 값을 읽음(block.*·tx.gasprice·tx.origin·now·blockhash·gasleft·.balance·Yul 대응 builtin). 하위 표지 = 읽는 값",
    "B11_lowlevel": "대상 함수 폐포에 저수준 호출·생성이 있음(.call·.delegatecall·.staticcall·.send·.transfer·new C·Yul call 류·create 류). 하위 표지 = 종류",
}
A_DEFS = {k: "VERIFY_R-2026-12-12-04 / SHAPE_DEFINITIONS_GENERATOR.md 정의 — shapes_a.py 참조" for k in (
    "A1_ext_iface_view_used", "A2_ext_contract_receiver", "A3_ext_nonview_used", "A4_ext_varying_args",
    "A5_ext_varying_receiver", "A6_ext_receiver_indirect", "A7_ext_tuple_return", "A8_lowlevel_result_used",
    "A9_value_transfer", "A10_this_balance_read", "A11_yul_unsupported_kind", "A12_yul_env_global",
    "A13_yul_outside_value", "A14_builtin_env_read", "A15_crypto_precision", "A16_guard_via_call_straight",
    "A17_guard_via_call_branched", "A18_modifier_guard", "A19_sender_vs_constant", "A20_length_vs_constant",
    "A21_length_arity", "A22_state_invariant", "A23_payable_value_check", "A24_cmp_input_vs_input",
    "A25_cmp_input_vs_context", "A26_loop_storage_index", "A27_loop_bound_input", "A28_memory_copy_key",
    "A29_key_written_before", "A30_library_storage_param", "A31_storage_ref_passing", "A32_dynamic_bytes_input",
    "A33_write_only_access", "A34_try_catch", "A35_new_contract", "A36_this_call", "A37_unbounded_loop")}
ENGINE_NEEDED = ["정적 Yul 미지원 kind", "옮길 수 없는 키", "library storage 바인딩(F0 requires_storage_binding 으로 셀 수 있음)"]


# ------------------------------------------------------------------ 데이터셋 색인

def load_selection():
    """선정 함수 목록 [(definition_id, 함수 정보)] 과 원본 경로 → (tid, rel) 색인."""
    with open(os.path.join(DATASET, "target_functions.json"), encoding="utf-8") as f:
        tf = json.load(f)
    with open(os.path.join(NORM, "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)["targets"]
    sel = [fn for fl in tf["files"] for fn in (fl.get("functions") or []) if fn.get("selected")]
    return sel, man


def locate(defid, man):
    """definition_id = snapshot|원본 경로|컨트랙트|start:len:i → (tid, 'src/<rel>', start, len, 컨트랙트)."""
    _snap, path, contract, src = defid.split("|")
    s, l, _ = src.split(":")
    t = man.get(path)
    if t is None:
        raise KeyError("target not in manifest: " + path)
    rel = next(r for r, o in t["files"].items() if o == path)
    return t["id"], "src/" + rel, int(s), int(l), contract


# ------------------------------------------------------------------ 빌드 (실행)

def build_one(tid, man_by_id):
    import case_v2 as V          # 같은 빌드 규칙(solc 고정, optimizer off, bytecodeHash none, ast·build_info)
    t = man_by_id[tid]
    d = C.fresh_dir(tid, "survey")
    shutil.copytree(os.path.join(NORM, tid), os.path.join(d, "src"))
    remaps = []
    rp = os.path.join(d, "src", "remappings.txt")
    if os.path.exists(rp):
        with open(rp, encoding="utf-8") as f:
            remaps = [l.strip() for l in f if l.strip()]
    b = V._build(d, t["solc"], remaps)
    return {"tid": tid, "ok": b["ok"], "reason": b.get("reason"), "sec": round(b.get("build_sec") or 0, 2)}


# ------------------------------------------------------------------ AST 읽기 (파일만)

def load_out(d):
    """forge out/ 의 artifact 에서 AST(경로별)와 컨트랙트별 런타임 코드 크기·링크 참조를 읽는다(빌드하지 않는다)."""
    asts, sizes, links = {}, {}, {}
    for root, _, files in os.walk(os.path.join(d, "out")):
        if "build-info" in root:
            continue
        for fn in files:
            if not fn.endswith(".json"):
                continue
            with open(os.path.join(root, fn), encoding="utf-8") as f:
                a = json.load(f)
            ast = a.get("ast")
            if not ast:
                continue
            asts[ast["absolutePath"]] = ast
            code = (a.get("deployedBytecode") or {}).get("object") or "0x"
            key = (ast["absolutePath"], fn[:-5])
            sizes[key] = (len(code) - 2) // 2
            links[key] = bool((a.get("bytecode") or {}).get("linkReferences"))
    return asts, sizes, links


def _walk(n):
    if isinstance(n, dict):
        if "nodeType" in n:
            yield n
        for v in n.values():
            yield from _walk(v)
    elif isinstance(n, list):
        for v in n:
            yield from _walk(v)


class Index:
    def __init__(self, asts):
        self.by_id = {}
        self.parent = {}
        for ast in asts.values():
            self._index(ast, None)

    def _index(self, n, parent_id):
        stack = [(n, parent_id)]
        while stack:
            x, p = stack.pop()
            if isinstance(x, dict):
                pid = p
                if "nodeType" in x and "id" in x:
                    self.by_id[x["id"]] = x
                    if p is not None:
                        self.parent[x["id"]] = p
                    pid = x["id"]
                for v in x.values():
                    stack.append((v, pid))
            elif isinstance(x, list):
                for v in x:
                    stack.append((v, p))

    def contract_of(self, nid):
        while nid is not None:
            n = self.by_id.get(nid)
            if n and n.get("nodeType") == "ContractDefinition":
                return n
            nid = self.parent.get(nid)
        return None


def _type(n):
    return ((n or {}).get("typeDescriptions") or {}).get("typeString") or ""


def _is_msg_sender(e):
    while e and e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
        e = e["arguments"][0]
    return (e or {}).get("nodeType") == "MemberAccess" and e.get("memberName") == "sender" \
        and (e.get("expression") or {}).get("name") == "msg"


def _strip_conv(e):
    while e and e.get("nodeType") == "FunctionCall" and e.get("kind") == "typeConversion" and e.get("arguments"):
        e = e["arguments"][0]
    return e


class Closure:
    """대상 함수(또는 배포 코드)에서 실행될 수 있는 코드 노드의 폐포: 본문 + modifier + 내부 호출(가상 함수는 대상
    컨트랙트 선형화로 푼다) + 라이브러리 함수(visibility 무관, v2). 외부 호출 너머는 따라가지 않는다."""

    def __init__(self, idx, most_derived):
        self.idx = idx
        self.md = most_derived
        self.lin = [idx.by_id[i] for i in (most_derived or {}).get("linearizedBaseContracts", []) if i in idx.by_id]

    def resolve_virtual(self, fd, via_super=False):
        if not self.lin or fd.get("nodeType") != "FunctionDefinition" or via_super:
            return fd
        if fd.get("kind") not in ("function", None) or not (fd.get("virtual") or self._is_overridden(fd)):
            return fd
        sig = (fd.get("name"), tuple(_type(p) for p in fd["parameters"]["parameters"]))
        for c in self.lin:
            for m in c.get("nodes", []):
                if m.get("nodeType") == "FunctionDefinition" and m.get("implemented") is not False and \
                        (m.get("name"), tuple(_type(p) for p in m["parameters"]["parameters"])) == sig:
                    return m
        return fd

    def _is_overridden(self, fd):
        return True

    def collect(self, roots):
        seen, out = set(), []
        stack = list(roots)
        while stack:
            n = stack.pop()
            if n is None or n.get("id") in seen:
                continue
            seen.add(n.get("id"))
            out.append(n)
            if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
                for mi in n.get("modifiers") or []:
                    ref = self.idx.by_id.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
                    if ref is not None and ref.get("nodeType") == "ModifierDefinition":
                        stack.append(self._resolve_modifier(ref))
                    elif ref is not None and ref.get("nodeType") == "ContractDefinition":   # 기반 생성자 호출
                        ctor = next((m for m in ref.get("nodes", []) if m.get("kind") == "constructor"), None)
                        if ctor:
                            stack.append(ctor)
            for x in _walk(n.get("body") or {}):
                for callee, via_super in self._callees(x):
                    stack.append(callee)
        return out

    def collect_depth(self, roots):
        """collect 와 같되 [(노드, 깊이)] — 깊이 0 = 뿌리(대상 함수)와 그 modifier, 내부 호출 한 번마다 +1."""
        seen, out = set(), []
        frontier = [(r, 0) for r in roots]
        while frontier:
            nxt = []
            for n, d in frontier:
                if n is None or n.get("id") in seen:
                    continue
                seen.add(n.get("id"))
                out.append((n, d))
                if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
                    for mi in n.get("modifiers") or []:
                        ref = self.idx.by_id.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
                        if ref is not None and ref.get("nodeType") == "ModifierDefinition":
                            nxt.append((self._resolve_modifier(ref), d if d == 0 else d + 1))
                for x in _walk(n.get("body") or {}):
                    for callee, _sup in self._callees(x):
                        nxt.append((callee, d + 1))
            # 깊이 0 의 modifier 는 같은 깊이로 바로 처리한다
            frontier = sorted(nxt, key=lambda t: t[1])
        return out

    def _resolve_modifier(self, md):
        for c in self.lin:
            for m in c.get("nodes", []):
                if m.get("nodeType") == "ModifierDefinition" and m.get("name") == md.get("name") \
                        and m.get("body") is not None:
                    return m
        return md

    def _callees(self, x):
        """내부로 실행되는 호출 대상 FunctionDefinition."""
        if x.get("nodeType") != "FunctionCall" or x.get("kind") != "functionCall":
            return
        e = x.get("expression") or {}
        ref = self.idx.by_id.get(e.get("referencedDeclaration"))
        if ref is None or ref.get("nodeType") != "FunctionDefinition":
            return
        cdef = self.idx.contract_of(ref["id"])
        ck = (cdef or {}).get("contractKind")
        if e.get("nodeType") == "Identifier":
            yield self.resolve_virtual(ref), False
        elif e.get("nodeType") == "MemberAccess":
            base = e.get("expression") or {}
            if base.get("name") == "super":
                yield ref, True
            elif ck == "library":
                # 라이브러리 함수는 visibility 와 무관하게 따라간다(survey v2, B-2026-12-13-133 — 생성기 ast_conds._callee 와 같은 정의,
                # SHAPE_DEFINITIONS_GENERATOR 공통 폐포). public·external 라이브러리 본문은 DELEGATECALL 로 대상 storage 문맥에서 실행된다.
                yield ref, False
            elif _type(base).startswith("type(contract ") or base.get("nodeType") == "Identifier" and \
                    self.idx.by_id.get(base.get("referencedDeclaration"), {}).get("nodeType") == "ContractDefinition" \
                    and ck != "library":
                yield ref, False         # 기반 이름 호출 B.f()
        # 그 밖(외부 호출·this·인터페이스)은 따라가지 않는다


def deploy_roots(idx, cdef):
    """배포 때 실행되는 코드: 선형화된 모든 컨트랙트의 생성자 + 상태변수 초기식."""
    roots, inits = [], []
    for cid in cdef.get("linearizedBaseContracts", []):
        c = idx.by_id.get(cid)
        if not c:
            continue
        for m in c.get("nodes", []):
            if m.get("nodeType") == "FunctionDefinition" and m.get("kind") == "constructor":
                roots.append(m)
            elif m.get("nodeType") == "VariableDeclaration" and m.get("stateVariable") and m.get("value") is not None:
                inits.append(m["value"])
    return roots, inits


def _ext_calls(nodes, idx):
    """외부 호출 FunctionCall 과 그 수신자 식."""
    for n in nodes:
        for x in _walk(n.get("body") if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") else n):
            if x.get("nodeType") != "FunctionCall" or x.get("kind") != "functionCall":
                continue
            e = x.get("expression") or {}
            if e.get("nodeType") == "FunctionCallOptions":
                e = e.get("expression") or {}
            if e.get("nodeType") != "MemberAccess":
                continue
            base = e.get("expression") or {}
            bt = _type(base)
            ref = idx.by_id.get(e.get("referencedDeclaration"))
            is_lib = ref is not None and (idx.contract_of(ref["id"]) or {}).get("contractKind") == "library"
            if is_lib or base.get("name") == "super" or bt.startswith("type("):
                continue
            if bt.startswith("contract ") or bt.startswith("address") and e.get("memberName") in LOWLEVEL_MEMBERS:
                yield x, base


def _receiver_kind(base, params, idx):
    b = _strip_conv(base)
    if _is_msg_sender(b):
        return "msg.sender"
    if (b or {}).get("nodeType") == "Identifier":
        ref = idx.by_id.get(b.get("referencedDeclaration")) or {}
        if ref.get("id") in params:
            return "ctor_param"
        if ref.get("constant"):
            return "constant"
        if ref.get("stateVariable"):
            return "state_var"
        return "local"
    if (b or {}).get("nodeType") == "Literal":
        return "constant"
    return "other"


def _reads(nodes, pred):
    for n in nodes:
        for x in _walk(n.get("body") if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") else n):
            if pred(x):
                return True
    return False


def shape_flags(idx, fd, cdef, sizes, links, abs_path, solc08=True):
    flags = {}
    cl = Closure(idx, cdef)
    fclos = cl.collect([fd])
    # B1·B2·B3 배포 코드
    roots, inits = deploy_roots(idx, cdef)
    dclos = cl.collect(roots) + inits
    ctor = next((m for m in cdef.get("nodes", []) if m.get("kind") == "constructor"), None)
    params = {p["id"] for r in roots for p in r["parameters"]["parameters"]}
    kinds = sorted({_receiver_kind(base, params, idx) for _, base in _ext_calls(dclos, idx)})
    if kinds:
        flags["B1_ctor_ext_call"] = kinds
    guard = False
    for n in dclos:
        for x in _walk(n.get("body") if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition") else n):
            is_req = x.get("nodeType") == "FunctionCall" and (x.get("expression") or {}).get("name") in ("require", "assert")
            is_if_rev = x.get("nodeType") == "IfStatement" and any(
                y.get("nodeType") in ("RevertStatement",) or (y.get("nodeType") == "FunctionCall" and
                                                             (y.get("expression") or {}).get("name") == "revert")
                for y in _walk(x.get("trueBody") or {}))
            cond = (x.get("arguments") or [None])[0] if is_req else x.get("condition") if is_if_rev else None
            if cond and any(_is_msg_sender(y) or (y.get("nodeType") == "Identifier" and y.get("referencedDeclaration") in params)
                            for y in _walk(cond)):
                guard = True
    if guard:
        flags["B2_ctor_guard"] = True
    if ctor and ctor["parameters"]["parameters"]:
        kinds = []
        for p in ctor["parameters"]["parameters"]:
            t = _type(p)
            kinds.append("array" if t.endswith("]") or "[]" in t else "struct" if t.startswith("struct ")
                         else "string_bytes" if t in ("string", "bytes") or t.startswith("string ") or t.startswith("bytes ")
                         else "address" if t.startswith("address") or t.startswith("contract ") else "value")
        flags["B3_ctor_params"] = {"n": len(kinds), "kinds": sorted(set(kinds))}
    if cdef.get("abstract") or cdef.get("fullyImplemented") is False or cdef.get("contractKind") == "interface":
        flags["B4_abstract"] = True
    if cdef.get("contractKind") == "library":
        flags["B4b_library"] = True
    if fd.get("visibility") in ("internal", "private"):
        flags["B5_visibility"] = fd["visibility"]
    if any(p.get("storageLocation") == "storage" for p in fd["parameters"]["parameters"]):
        flags["B6_storage_ref_param"] = True
    # B7 라이브러리
    for n in fclos:
        for x in _walk(n.get("body") or {}):
            if x.get("nodeType") == "FunctionCall" and (x.get("expression") or {}).get("nodeType") == "MemberAccess":
                ref = idx.by_id.get(x["expression"].get("referencedDeclaration")) or {}
                if ref.get("nodeType") == "FunctionDefinition" and ref.get("visibility") in ("public", "external") and \
                        (idx.contract_of(ref["id"]) or {}).get("contractKind") == "library":
                    flags["B7_external_library"] = True
    if links.get((abs_path, cdef["name"])):
        flags["B7c_contract_needs_link"] = True
    # B8 immutable
    if _reads(fclos, lambda x: x.get("nodeType") == "Identifier" and
              (idx.by_id.get(x.get("referencedDeclaration")) or {}).get("mutability") == "immutable"):
        flags["B8_reads_immutable"] = True
    # B9 코드 크기
    sz = sizes.get((abs_path, cdef["name"]))
    if sz is not None and sz > EIP170:
        flags["B9_code_size"] = sz
    # B10·B11
    env, low = set(), set()
    for n in fclos:
        for x in _walk(n.get("body") or {}):
            nt = x.get("nodeType")
            if nt == "MemberAccess":
                base = x.get("expression") or {}
                key = (base.get("name"), x.get("memberName"))
                if key in ENV_MEMBERS:
                    env.add(f"{key[0]}.{key[1]}")
                elif x.get("memberName") == "balance" and _type(base).startswith("address"):
                    env.add("balance(this)" if "this" in json.dumps(base)[:400] else "balance(addr)")
                elif x.get("memberName") in LOWLEVEL_MEMBERS and _type(base).startswith("address"):
                    low.add(x["memberName"])
            elif nt == "Identifier" and x.get("name") == "now" and _type(x).startswith("uint"):
                env.add("now")
            elif nt == "FunctionCall" and (x.get("expression") or {}).get("name") in ENV_FUNCS:
                env.add(x["expression"]["name"])
            elif nt == "NewExpression" and _type(x).startswith("function") and "contract " in _type(x):
                low.add("new")
            elif nt == "YulFunctionCall":
                fn = (x.get("functionName") or {}).get("name")
                if fn in YUL_ENV:
                    env.add("yul:" + fn)
                elif fn in YUL_LOWLEVEL:
                    low.add("yul:" + fn)
    if env:
        flags["B10_env_reads"] = sorted(env)
    if low:
        flags["B11_lowlevel"] = sorted(low)
    flags["_closure_size"] = len(fclos)
    import shapes_a as SA
    clos_d = cl.collect_depth([fd])
    flags["_closure_max_depth"] = max((d for _, d in clos_d), default=0)
    flags.update(SA.a_flags(idx, cl, fd, cdef, clos_d, solc08=solc08))
    return flags


def scan(source, out):
    sel, man = load_selection()
    man_by_id = {t["id"]: t for t in man.values()}
    by_tid = collections.defaultdict(list)
    loc_err = []
    for fn in sel:
        try:
            tid, ap, s, l, contract = locate(fn["definition_id"], man)
        except Exception as e:
            loc_err.append({"definition_id": fn["definition_id"], "error": str(e)})
            continue
        by_tid[tid].append((fn, ap, s, l, contract))
    os.makedirs(RESULTS, exist_ok=True)
    pop = collections.Counter()
    sub = collections.defaultdict(collections.Counter)
    depth_cnt = collections.defaultdict(collections.Counter)
    n_rows, missing_build, not_found = 0, [], []
    with open(os.path.join(RESULTS, out + ".jsonl"), "w", encoding="utf-8") as fo:
        for tid in sorted(by_tid):
            if source == "survey":
                dirs = [os.path.join(C.WORK, tid, "survey")]
            else:
                dirs = sorted(glob.glob(os.path.join(C.WORK, tid, "exec_v2", "*")))
            dirs = [d for d in dirs if os.path.isdir(os.path.join(d, "out"))]
            if not dirs:
                missing_build.append(tid)
                continue
            asts, sizes, links = load_out(dirs[0])
            idx = Index(asts)
            for fn, ap, s, l, contract in by_tid[tid]:
                ast = asts.get(ap)
                fd = None
                if ast:
                    fd = next((x for x in _walk(ast) if x.get("nodeType") == "FunctionDefinition"
                               and x["src"].startswith(f"{s}:{l}:")), None)
                if fd is None:
                    not_found.append(fn["definition_id"])
                    continue
                cdef = idx.contract_of(fd["id"])
                if cdef is None or cdef.get("name") != contract:
                    not_found.append(fn["definition_id"])
                    continue
                ver = tuple(int(v) for v in man_by_id[tid]["solc"].split(".")[:2])
                flags = shape_flags(idx, fd, cdef, sizes, links, ap, solc08=ver >= (0, 8))
                row = {"definition_id": fn["definition_id"], "tid": tid, "contract": contract, "name": fd.get("name"),
                       "flags": flags}
                fo.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_rows += 1
                for k, v in flags.items():
                    if k.startswith("_"):
                        continue
                    pop[k] += 1
                    if isinstance(v, dict) and "src" in v:          # A·M 표지
                        subs = v.get("sub") or ["-"]
                        depth_cnt[k][v["depth"]] += 1
                    elif isinstance(v, list):
                        subs = v
                    elif isinstance(v, dict):
                        subs = v.get("kinds") or ["-"]
                    else:
                        subs = [v]
                    for t in subs:
                        sub[k][str(t)] += 1
    pilot = {f["definition_id"] for f in json.load(open(os.path.join(DATASET, "pilot_sample.json"), encoding="utf-8"))["functions"]}
    cover = collections.Counter()
    with open(os.path.join(RESULTS, out + ".jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["definition_id"] in pilot:
                for k in r["flags"]:
                    if not k.startswith("_"):
                        cover[k] += 1
    summary = {"survey_version": SURVEY_VERSION,
               "files_sha256": {f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest()
                                for f in ("shape_survey.py", "shapes_a.py")},
               "source": source, "selected": len(sel), "scanned": n_rows, "locate_errors": len(loc_err),
               "targets_without_build": len(missing_build), "function_not_found": len(not_found),
               "shapes": {k: {"definition": SHAPES.get(k, A_DEFS.get(k, "(B7c) 컨트랙트 바이트코드에 링크 자리(linkReferences)가 있음")),
                              "population": pop[k], "pilot_covered": cover[k], "sub": dict(sub[k]),
                              "by_min_depth": dict(sorted(depth_cnt[k].items()))}
                          for k in sorted(set(pop) | set(SHAPES) | set(A_DEFS))},
               "engine_needed": ENGINE_NEEDED,
               "not_found_sample": not_found[:20], "locate_error_sample": loc_err[:10],
               "missing_build_sample": missing_build[:20]}
    with open(os.path.join(RESULTS, out + ".summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    return summary


# ------------------------------------------------------------------ 실행 대조

# 분모 규칙: "all" = 실행 기록이 있는 모든 함수(케이스 판정 대조), "h1_ok" = H1 빌드 성공(배포 단계 사실),
# "h_all_ok" = H 전 단계 성공(실행 단계 사실). 쌍마다 분모와 이유를 결과에 남긴다(VERIFY_B-2026-12-12-48 3).
DENOM = {"H2 ctor_revert": ("h1_ok", "배포 사실은 빌드가 된 함수에서만 생긴다 — H1 실패(abstract_unimplemented)는 뺀다"),
         "H1 abstract_unimplemented": ("all", "빌드 단계 사실 — 모든 함수"),
         "케이스 unsupported_reason = yul (엔진 판정, 실행 사실 아님)": ("all", "케이스 판정 대조 — 실행 성공과 무관"),
         "케이스 unsupported_reason = library_storage_param (엔진 판정)": ("all", "케이스 판정 대조 — 실행 성공과 무관")}
DEFAULT_DENOM = ("h_all_ok", "실행 단계 사실 — H 전 단계가 성공한 함수만")
LABELS = {"입구 실패(본문 전 실패 E1=false 또는 가드 접두 revert)": {"헛짚음": "가드 있음·통과(기준점이 맞힘)"}}
for _f in ("환경 opcode", "외부 호출 opcode", "value 있는 호출", "생성 opcode"):
    LABELS[_f] = {"헛짚음": "있으나 실행 안 됨"}


def _label(fact):
    return next((v for k, v in LABELS.items() if fact.startswith(k)), {})

PAIRS = [
    # (표지, 실행 사실 이름, 실행 사실 판정 함수)
    ("B1_ctor_ext_call|B2_ctor_guard", "H2 ctor_revert",
     lambda r: (r["H"].get("H2_materialize") or {}).get("reason") == "ctor_revert"),
    ("B4_abstract", "H1 abstract_unimplemented",
     lambda r: (r["H"].get("H1_build") or {}).get("reason") == "abstract_unimplemented"),
    ("B4_abstract|B4b_library|B5_visibility", "상속·호출 하네스 사용(harness)", lambda r: bool(r.get("harness"))),
    ("B6_storage_ref_param", "storage 참조 행(materialize.storage_ref_rows>0)",
     lambda r: bool((r.get("materialize") or {}).get("storage_ref_rows"))),
    ("B7c_contract_needs_link", "링크한 라이브러리(libraries_linked>0)", lambda r: bool(r.get("libraries_linked"))),
    ("B8_reads_immutable", "immutable 패치(materialize.immutables)",
     lambda r: bool((r.get("materialize") or {}).get("immutables"))),
    ("A16_guard_via_call_straight|A17_guard_via_call_branched|A18_modifier_guard|A19_sender_vs_constant",
     "입구 실패(본문 전 실패 E1=false 또는 가드 접두 revert)",
     lambda r: r.get("E1") is False or bool(r.get("guard_revert"))),
    ("A11_yul_unsupported_kind", "케이스 unsupported_reason = yul (엔진 판정, 실행 사실 아님)",
     lambda r: r.get("unsupported_reason") == "yul"),
    ("A30_library_storage_param", "케이스 unsupported_reason = library_storage_param (엔진 판정)",
     lambda r: r.get("unsupported_reason") == "library_storage_param"),
    # opcode 대조(B-2026-12-12-49): 대상 주소 코드(target 묶음)에서 실제로 실행된 opcode. 정적 표지는 폐포 안 "있음" 이므로
    # 실행 경로에 닿지 않으면 헛짚음이 된다 — 이름표를 "있으나 실행 안 됨" 으로 둔다. 컴파일러가 스스로 내는 opcode
    # (GAS·EXTCODESIZE·RETURNDATASIZE — 고수준 외부 호출마다 나온다)는 환경 쌍에서 뺀다.
    ("B10_env_reads|A12_yul_env_global|A13_yul_outside_value|A14_builtin_env_read",
     "환경 opcode 실행(대상 코드: TIMESTAMP·NUMBER·CHAINID·COINBASE·GASLIMIT·BASEFEE·PREVRANDAO·GASPRICE·ORIGIN·BLOCKHASH·SELFBALANCE·BALANCE)",
     lambda r: _ops(r, ("TIMESTAMP", "NUMBER", "CHAINID", "COINBASE", "GASLIMIT", "BASEFEE", "PREVRANDAO", "DIFFICULTY",
                        "GASPRICE", "ORIGIN", "BLOCKHASH", "SELFBALANCE", "BALANCE"))),
    ("A1_ext_iface_view_used|A2_ext_contract_receiver|A3_ext_nonview_used|A8_lowlevel_result_used|B11_lowlevel|A9_value_transfer",
     "외부 호출 opcode 실행(대상 코드: CALL·STATICCALL·DELEGATECALL·CALLCODE)",
     lambda r: _ops(r, ("CALL", "STATICCALL", "DELEGATECALL", "CALLCODE"))),
    ("A9_value_transfer", "value 있는 호출 실행(대상 코드: CALL_value·CALLCODE_value)",
     lambda r: _ops(r, ("CALL_value", "CALLCODE_value"))),
    ("A35_new_contract", "생성 opcode 실행(대상 코드: CREATE·CREATE2)", lambda r: _ops(r, ("CREATE", "CREATE2"))),
    ("A9_value_transfer|A10_this_balance_read", "ETH 전송·잔고 관련 실패(대상 잔고 0 — revert 위치 문장에 transfer·send·value·balance)",
     lambda r: (r.get("exit") or {}).get("kind") in ("revert", "panic") and r.get("_revert_text_value", False)),
]


def _ops(r, names):
    g = ((r.get("opcodes") or {}).get("target") or {})
    return any(g.get(nm) for nm in names)


def compare(scan_name, exec_name, cases_dir):
    """실행 기록의 case_id → 케이스 파일의 definition_id 로 표지와 잇는다(케이스 폴더 = 그 실행의 폴더)."""
    with open(os.path.join(cases_dir, "manifest.json"), encoding="utf-8") as f:
        listed = json.load(f)["cases"]
    cid2def = {}
    for cid, rel in listed.items():
        with open(os.path.join(cases_dir, rel), encoding="utf-8") as f:
            cid2def[cid] = json.load(f)["definition_id"]
    flags = {}
    with open(os.path.join(RESULTS, scan_name + ".jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            flags[r["definition_id"]] = r["flags"]
    recs = {}
    with open(os.path.join(C.RESULTS, "exec", exec_name + ".jsonl"), encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("case_id") in cid2def:
                loc = (r.get("exit") or {}).get("revert_location") or {}
                if loc.get("file") and loc.get("line"):
                    # build_key 가 없는 옛 기록(d2-b.2)은 타깃의 기준 빌드 폴더를 찾는다(같은 타깃이면 소스는 같다)
                    tid = r["case_id"].split("::")[0]
                    cands = ([os.path.join(C.WORK, r["build_key"][0], "exec_v2", r["build_key"][1], "src", loc["file"])]
                             if r.get("build_key") else
                             sorted(glob.glob(os.path.join(C.WORK, tid, "exec_v2", "*", "src", loc["file"]))))
                    fp = cands[0] if cands else ""
                    if fp and os.path.exists(fp):
                        with open(fp, encoding="utf-8", errors="replace") as sf:
                            lines = sf.read().splitlines()
                        txt = lines[loc["line"] - 1] if loc["line"] <= len(lines) else ""
                        r["_revert_text_value"] = any(k in txt for k in (".transfer(", ".send(", "value:", ".balance",
                                                                         "EtherTransfer"))
                recs.setdefault(cid2def[r["case_id"]], r)    # 함수당 첫 케이스(B0 는 하나)
    out = {"scan": scan_name, "exec": exec_name, "functions_with_exec": len(recs),
           "functions_with_exec_and_flags": sum(1 for k in recs if k in flags), "pairs": []}
    for shape, fact, pred in PAIRS:
        keys = shape.split("|")
        tp = fn = fp = tn = 0
        ex = {"놓침": [], "헛짚음": []}
        rule, why = DENOM.get(fact, DEFAULT_DENOM)
        excluded = []
        if ("opcode" in fact or fact.startswith("value 있는 호출")) and not any("opcodes" in r for r in recs.values()):
            out["pairs"].append({"shape": shape, "fact": fact, "skipped": "이 실행 기록에는 opcode 집계가 없다(B-49 이전 하네스 판)"})
            continue
        for fid, r in recs.items():
            if fid not in flags:
                continue
            if rule == "h1_ok" and not (r["H"].get("H1_build") or {}).get("ok", True):
                excluded.append(r["case_id"].split("::")[-1][:60])
                continue
            if rule == "h_all_ok" and not all(v["ok"] for v in r["H"].values()):
                excluded.append(r["case_id"].split("::")[-1][:60])
                continue
            s = any(k in flags[fid] for k in keys)
            e = pred(r)
            if s and e:
                tp += 1
            elif e:
                fn += 1
                ex["놓침"].append(r["case_id"].split("::")[-1][:60])
            elif s:
                fp += 1
                ex["헛짚음"].append(r["case_id"].split("::")[-1][:60])
            else:
                tn += 1
        lab = _label(fact)
        out["pairs"].append({"shape": shape, "fact": fact, "맞음": tp, "놓침": fn, "헛짚음": fp, "둘 다 없음": tn,
                             "label_헛짚음": lab.get("헛짚음", "헛짚음"),
                             "denominator": tp + fn + fp + tn, "denominator_rule": rule, "denominator_why": why,
                             "excluded": len(excluded), "excluded_sample": excluded[:12],
                             "examples": {k: v[:8] for k, v in ex.items()}})
    out["not_compared"] = ["A13_yul_outside_value 의 sub gas·extcodesize·returndatasize(·extcodehash 는 대조함): 환경 opcode 쌍에서 "
                           "GAS·EXTCODESIZE·RETURNDATASIZE 를 뺐으므로(컴파일러가 외부 호출마다 냄) opcode 로 확인되지 않는다 — 확인 불가 sub "
                           "(VERIFY_B-2026-12-12-48 §5)",
                           "opcode 쌍은 opcode 집계가 있는 실행 기록(B-2026-12-12-49 판 이후)에서만 센다 — 옛 기록은 건너뜀",
                           "B9_code_size: 기준 실행은 한도를 끈다(--disable-code-size-limit) — 실패로 드러나지 않는다",
                           "B3_ctor_params: 실패 사실이 아니라 배포 시도 방식(ctor_args)과 대조 — 아래 ctor_args 분포"]
    dist = collections.defaultdict(collections.Counter)
    for fid, r in recs.items():
        if fid in flags:
            dist["n_ctor_params=" + str((flags[fid].get("B3_ctor_params") or {}).get("n", 0))][str(r.get("ctor_args"))] += 1
    out["ctor_args_by_params"] = {k: dict(v) for k, v in dist.items()}
    with open(os.path.join(RESULTS, f"compare_{scan_name}__{exec_name}.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return out


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build")
    b.add_argument("--only")
    s = sp.add_parser("scan")
    s.add_argument("--source", default="survey", choices=["survey", "exec_v2"])
    s.add_argument("--out", required=True)
    c = sp.add_parser("compare")
    c.add_argument("--scan", required=True)
    c.add_argument("--exec", required=True)
    c.add_argument("--cases", default=os.path.join(DATASET, "cases_b"))
    a = ap.parse_args()
    if a.cmd == "build":
        _sel, man = load_selection()
        by_id = {t["id"]: t for t in man.values()}
        tids = sorted(by_id)
        if a.only:
            with open(a.only, encoding="utf-8") as f:
                want = {l.strip() for l in f if l.strip()}
            tids = [t for t in tids if t in want]
        os.makedirs(RESULTS, exist_ok=True)
        with open(os.path.join(RESULTS, "build.jsonl"), "w", encoding="utf-8") as fo:
            for i, tid in enumerate(tids):
                r = build_one(tid, by_id)
                fo.write(json.dumps(r) + "\n")
                fo.flush()
                print(f"[{i}] {tid} {'ok' if r['ok'] else r['reason']} {r['sec']}s", flush=True)
    elif a.cmd == "scan":
        sm = scan(a.source, a.out)
        print(json.dumps({k: v for k, v in sm.items() if k != "shapes"}, ensure_ascii=False))
        for k, v in sm["shapes"].items():
            print(f"{k:26s} 모집단 {v['population']:5d}  파일럿 {v['pilot_covered']:3d}  {dict(list(v['sub'].items())[:6])}")
    else:
        out = compare(a.scan, a.exec, a.cases)
        for p in out["pairs"]:
            if p.get("skipped"):
                print(f"{p['shape'][:60]:60s} ↔ {p['fact'][:44]:44s} 건너뜀: {p['skipped']}")
                continue
            print(f"{p['shape'][:60]:60s} ↔ {p['fact'][:44]:44s} 맞음 {p['맞음']} 놓침 {p['놓침']} "
                  f"{p['label_헛짚음']} {p['헛짚음']} 없음 {p['둘 다 없음']} | 분모 {p['denominator']}({p['denominator_rule']}, 뺀 {p['excluded']})")
        print(json.dumps(out["ctor_args_by_params"], ensure_ascii=False))


if __name__ == "__main__":
    main()
