# -*- coding: utf-8 -*-
"""(나) 실행이 지나는 코드에 산술이 있는 함수의 몫 — 엔진·anvil·forge 를 쓰지 않는다 (B-2026-12-15-321, 사용자 2026-12-23 "나로 한번 뽑아보기나 할까?").

입력  evaluation/Dataset/target_functions.json (select_functions.py 출력) 의 선정 파일(stage selected = 415)과 그 선정 함수 2,653
      (사용자 2026-12-23 "2653개에 대해서만 하면 되지 않을까?" — 후보 4,360 은 내지 않는다. 검사 1–4 는 그 파일의 후보 함수 전부에 건다). 원천 소스·정규화·solc 고르기는 select_functions.py 와 똑같이 하고(그 함수들을 불러 쓴다),
      solc 에는 AST 만 청한다(바이트코드는 만들지 않는다 — AST 는 출력 선택과 무관).
검사  (1) 다시 만든 후보 함수 집합이 json 과 definition_id 로 1:1 (2) select_functions.features 를 다시 돌린 값이 json features 와 같음
      (3) 아래 정적 폐포의 크기가 json reached_defs 와 같음 (4) 아래 산술 세기를 select_functions 규칙(시프트 포함·emit 제외)으로
      돌리면 json arith_ops·arith_input_dep 와 같음. 하나라도 어긋나면 수를 내지 않고 멈춘다.

산술(검증 세션이 준 정의): 이항 + - * / % **, 복합 대입 += -= *= /= %=, 단항 ++ -- -.
      시프트(<< >> <<= >>=)는 넣지 않는다. 컴파일 시점 상수 부분식(select_functions._is_const_expr)은 세지 않는다(DATASET_SELECTION 4.2-3).
      emit 문 안의 산술도 실행되므로 센다(select_functions 의 features 는 emit 문을 뺀다 — 차이는 대조 행으로 따로 낸다).
      Yul(inline assembly)의 add·mul 등은 세지 않는다 — 어셈블리가 있는 함수 수를 따로 낸다.
입력 의존(arith_input_dep): select_functions.Taint 그대로(함수·modifier 마다 자기 파라미터·비상수 상태변수·msg/block/tx·this.balance 가 입력,
      최상위 문장 순서로 한 번 전파). callee 안에서는 callee 의 파라미터가 입력이다 — 호출자 입력에서 실제로 흘러왔는지는 보지 않는다.

세 범위(누적)
  self   대상 함수 본문
  mod    + 대상 함수의 modifier 본문(modifier 가 부르는 함수는 넣지 않는다)
  reach  + 거기서 닿는 정의 전부(전이적, 정적 호출 그래프 — 어떤 입력에서 그 호출이 실제로 실행되는지는 보지 않는다). 세 가지로 낸다.
         static   = select_functions(compile_survey.survey_function)의 폐포 그대로: CG1 호출의 referencedDeclaration 이 가리키는 본문 있는 정의,
                    거쳐 간 모든 함수의 modifier. free function(CG4)은 따라가지 않는다. 크기가 json reached_defs 와 같아야 한다.
         dispatch = 실행 디스패치: 대상 함수가 속한 컨트랙트 M 의 선형화로 virtual 을 푼다(내부·this 호출·modifier 는 M 의 선형화에서
                    본문 있는 첫 재정의, super 는 부른 쪽 컨트랙트 다음부터, B.f·library 는 정적). free function 도 따라간다.
                    library·free 대상은 M 이 없어 정적과 같다.
         engine   = dispatch + 오류 문구 규칙(DECISIONS C-45 의 예외, Engine._message_only, B-325): 문구 자리(msg_nodes — require 의 둘째 인자부터,
                    내장 revert(...) 의 인자, revert E(...) 의 인자) 안의 호출 가운데 message_only 인 것(view·pure 이고 memory·string·bytes
                    파라미터에 부른 쪽의 memory·string·bytes(상태변수 아님) 변수가 닿지 않음)은 본문을 따라가지 않는다. 문구 식 자체와 그 호출의
                    인자 안 산술은 엔진이 계산하므로 센다(B-329). 대조 행 reach_engine_nomsg_all 은 문구 자리의 산술도 뺀 B-325 판이다.
주 수치  table.selected.<묶음>.ops.reach_engine — 산술이 하나라도 있는 함수의 몫, 도구가 해석하는 코드에 맞춘 것. reach_static·reach_dispatch·
      self·self+modifier 는 대조 행. structural 묶음이 선정 규칙(operation 갈래)의 영향을 뺀 행이다.
못 본 코드(까닭별 함수 수): 닿는 코드 안의 외부 호출(CG2·CG3 — 다른 컨트랙트 코드), 함수 포인터·풀리지 않은 호출(OTHER), new,
      본문 없는 CG1 대상, inline assembly. 이들은 산술이 있어도 세지 못한다 — 그래서 reach_engine 은 아래 한계이고, 못 본 코드가 있는 함수를
      모두 "있음" 으로 친 것이 위 한계다(unseen.selected.engine).
방법론 전체(정의·폐포·멈춤 검사·한계·다시 만들기·손 대조): evaluation/Dataset/ARITH_SHARE_METHOD.md.

사용: .venv/Scripts/python.exe evaluation/Dataset/arith_share.py <out.json> [--limit N] [--rows <rows.jsonl>]
      (--rows 는 선정 함수마다 한 줄: definition_id·tier·layer·범위별 산술 유무와 수·폐포 크기·못 본 까닭. 기본 출력은 같다.)
      (--limit 은 시간 재기용, 앞 N 파일만. 수는 내지만 전체가 아니다.)
"""
import collections
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import time

DS = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(os.path.dirname(DS))
sys.path.insert(0, DS)
import select_functions as sf                                   # noqa: E402
import compile_survey as cs                                     # noqa: E402
from compile_survey import vn, walk                              # noqa: E402
from normalize_source import normalize                           # noqa: E402

TF = os.path.join(DS, "target_functions.json")
BIN = {"+", "-", "*", "/", "%", "**"}
ASG = {"+=", "-=", "*=", "/=", "%="}
UNA = {"++", "--", "-"}
SHIFT_BIN = {"<<", ">>"}
SHIFT_ASG = {"<<=", ">>="}
MIN_FREE = 2 * 1024 ** 3


class _MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def free_mem():
    m = _MS()
    m.dwLength = ctypes.sizeof(_MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return min(m.ullAvailPhys, m.ullAvailPageFile)


def guard(tag):
    f = free_mem()
    if f < MIN_FREE:
        print("STOP memory %s: free %.2f GB < 2 GB" % (tag, f / 1024 ** 3), flush=True)
        sys.exit(3)
    return f


def compile_ast(sources, solc):
    req = {"language": "Solidity", "sources": {k: {"content": v} for k, v in sources.items()},
           "settings": {"optimizer": {"enabled": False}, "metadata": {"bytecodeHash": "none"},
                        "outputSelection": {"*": {"": ["ast"]}}}}
    p = subprocess.run([solc, "--standard-json"], input=json.dumps(req).encode("utf-8"), capture_output=True, timeout=600)
    out = json.loads(p.stdout.decode("utf-8", "replace"))
    errs = [e for e in out.get("errors", []) if e.get("severity") == "error"]
    if errs:
        raise RuntimeError("compile error: " + (errs[0].get("message") or "")[:200])
    return {f: v.get("ast") for f, v in out.get("sources", {}).items()}


# ─────────────────────────── 산술 세기 ───────────────────────────
def msg_nodes(body):
    """(B-325, DECISIONS C-45) 오류 문구 자리의 노드 id 전부: require 의 둘째 인자부터, 내장 revert(...) 의 인자,
    revert E(...) (RevertStatement) 의 인자. 엔진 Engine._in_message 가 켜지는 자리와 같다(Engine.py 160·CallOnce.py 206)."""
    roots = []

    def v(n, _p):
        t = n.get("nodeType")
        if t == "FunctionCall":
            e = n.get("expression") or {}
            ref = e.get("referencedDeclaration")
            if e.get("nodeType") == "Identifier" and (ref is None or ref < 0):
                if e.get("name") == "require":
                    roots.extend((n.get("arguments") or [])[1:])
                elif e.get("name") == "revert":
                    roots.extend(n.get("arguments") or [])
        elif t == "RevertStatement":
            roots.extend((n.get("errorCall") or {}).get("arguments") or [])
    walk(body or {}, v)
    ids = set()

    def reg(n, _p):
        if "id" in n:
            ids.add(n["id"])
    for r in roots:
        walk(r, reg)
    return ids


def arith(node, ix, shifts, emit, nomsg=False):
    """함수·modifier 정의 하나 → (산술 수, 입력 의존 산술 수). select_functions.features 의 산술 부분과 같은 걸음
    (최상위 문장 단위·Taint 전파). shifts=True, emit=False 이면 그 규칙과 같다(검사 4).
    nomsg=True 이면 오류 문구 자리(msg_nodes) 안의 산술을 세지 않는다(B-325)."""
    mids = msg_nodes(node.get("body")) if nomsg else ()
    b_ops = BIN | (SHIFT_BIN if shifts else set())
    a_ops = ASG | (SHIFT_ASG if shifts else set())
    tnt = sf.Taint(node, ix)
    n_all = n_dep = 0
    for s in sf.statements(node.get("body") or {}):
        cnt = [0, 0]

        def a(n, _p):
            nt = n.get("nodeType")
            if mids and n.get("id") in mids:
                return
            if nt in ("BinaryOperation", "UnaryOperation") and sf._is_const_expr(n, ix):
                return
            if nt == "BinaryOperation" and n.get("operator") in b_ops:
                cnt[0] += 1
                if tnt.dep(n.get("leftExpression")) or tnt.dep(n.get("rightExpression")):
                    cnt[1] += 1
            elif nt == "Assignment" and n.get("operator") in a_ops:
                cnt[0] += 1
                if tnt.dep(n.get("leftHandSide")) or tnt.dep(n.get("rightHandSide")):
                    cnt[1] += 1
            elif nt == "UnaryOperation" and n.get("operator") in sf.ARITH_UNARY:
                cnt[0] += 1
                if tnt.dep(n.get("subExpression")):
                    cnt[1] += 1
        if emit or s.get("nodeType") != "EmitStatement":
            walk(s, a)
        n_all += cnt[0]
        n_dep += cnt[1]
        tnt.feed(s)
    return n_all, n_dep


# ─────────────────────────── 폐포 ───────────────────────────
def anc(d, ix, key):
    """baseFunctions / baseModifiers 의 전이 폐포(id 집합)."""
    out, todo = set(), list(d.get(key) or [])
    while todo:
        x = todo.pop()
        if x in out:
            continue
        out.add(x)
        todo.extend((ix.by_id.get(x) or {}).get(key) or [])
    return out


def lin(cid, ix):
    c = ix.by_id.get(cid) or {}
    return [ix.by_id.get(x) or {} for x in c.get("linearizedBaseContracts") or []]


def resolve(decl_id, ix, M, start_after=None, kind="FunctionDefinition"):
    """M 의 선형화에서 decl 을 재정의하는(또는 decl 자신인) 본문 있는 첫 정의. start_after 가 있으면 그 컨트랙트 다음부터."""
    if M is None:
        return decl_id
    key = "baseFunctions" if kind == "FunctionDefinition" else "baseModifiers"
    seq = lin(M, ix)
    if start_after is not None:
        ids = [c.get("id") for c in seq]
        if start_after not in ids:
            return decl_id
        seq = seq[ids.index(start_after) + 1:]
    for c in seq:
        for g in c.get("nodes") or []:
            if g.get("nodeType") == kind and g.get("body") and (g.get("id") == decl_id or decl_id in anc(g, ix, key)):
                return g["id"]
    return decl_id


_STRBYTES = re.compile(r"^(string|bytes)( |$)")


def _mem_like(d):
    """memory 로 받는(또는 string·bytes 인) 선언 — Engine._message_only 의 파라미터·변수 판정과 같은 뜻."""
    t = ((d or {}).get("typeDescriptions") or {}).get("typeString") or ""
    return (d or {}).get("storageLocation") == "memory" or bool(_STRBYTES.match(t))


def message_only(call, callee, ix):
    """(B-325, DECISIONS C-45, Engine._message_only) 오류 문구 안의 이 호출은 본문을 실행하지 않는가:
    callee 가 view·pure 이고, memory(·string·bytes) 파라미터에 부른 쪽의 memory(·string·bytes, 상태변수 아님) 변수가 닿지 않는다."""
    if callee.get("stateMutability") not in ("view", "pure"):
        return False
    e = call.get("expression") or {}
    if e.get("nodeType") == "FunctionCallOptions":
        e = e.get("expression") or {}
    args = list(call.get("arguments") or [])
    if e.get("nodeType") == "MemberAccess":
        bt = ((e.get("expression") or {}).get("typeDescriptions") or {}).get("typeString") or ""
        if (ix.contract_of.get(callee.get("id")) or {}).get("contractKind") == "library" and not bt.startswith("type("):
            args = [e.get("expression")] + args                      # using-for: 받는 값이 첫 인자
    params = (callee.get("parameters") or {}).get("parameters") or []
    if len(params) != len(args):
        return False

    def touches(a):
        hit = [False]

        def v(n, _p):
            if n.get("nodeType") == "Identifier":
                d = ix.by_id.get(n.get("referencedDeclaration"))
                if d and d.get("nodeType") == "VariableDeclaration" and not d.get("stateVariable") and _mem_like(d):
                    hit[0] = True
        walk(a, v)
        return hit[0]
    return not any(_mem_like(p) and touches(a) for p, a in zip(params, args))


def closure(fd, ix, mode):
    """대상 함수 → (닿는 정의 id 집합(대상·modifier 포함), 못 본 까닭 Counter). mode = static | dispatch | engine.
    engine = dispatch + 오류 문구 규칙(C-45): 문구 자리 안의 호출 가운데 message_only 인 것은 본문을 따라가지 않는다(info:message_skipped).
    산술은 폐포를 정하는 일과 따로 센다 — 문구 식과 그 호출의 인자는 호출한 쪽 본문이라 arith 가 센다(B-329)."""
    M = None
    own = ix.contract_of.get(fd["id"])
    if mode in ("dispatch", "engine") and own is not None and own.get("contractKind") != "library":
        M = own["id"]
    seen, todo, why = set(), [fd["id"]], collections.Counter()
    while todo:
        fid = todo.pop()
        if fid in seen:
            continue
        seen.add(fid)
        node = ix.by_id.get(fid)
        if node is None:
            why["unresolved_def"] += 1
            continue
        for mi in node.get("modifiers", []) or []:
            if mi.get("kind", "modifierInvocation") != "modifierInvocation":
                continue
            mref = (mi.get("modifierName") or {}).get("referencedDeclaration")
            md = ix.by_id.get(mref)
            if md is not None and md.get("nodeType") == "ModifierDefinition":
                r = resolve(mref, ix, M, kind="ModifierDefinition") if mode != "static" else mref
                if r not in seen:
                    todo.append(r)
        body = node.get("body")
        if not body:
            continue
        caller_c = (ix.contract_of.get(fid) or {}).get("id")
        mids = msg_nodes(body) if mode == "engine" else ()

        def follow(n, tgt):
            if mids and n.get("id") in mids:
                if message_only(n, ix.by_id[tgt], ix):
                    why["info:message_skipped"] += 1
                    return
                why["info:message_entered"] += 1
            todo.append(tgt)

        def visit(n, _p):
            t = n.get("nodeType")
            if t == "InlineAssembly":
                why["inline_assembly"] += 1
            elif t == "FunctionCall":
                c = cs.classify_call(n, ix)
                if not c:
                    return
                g, sub, ref = c
                if g in ("CG2", "CG3"):
                    why["external_call"] += 1
                elif g == "OTHER":
                    why["other_call:" + sub.split(":")[0]] += 1
                elif g == "CG4":
                    if mode != "static":
                        if (ix.by_id.get(ref) or {}).get("body"):
                            follow(n, ref)
                        else:
                            why["cg1_no_body"] += 1
                    else:
                        why["free_function_not_followed"] += 1
                elif g == "CG1" and ref is not None:
                    tgt = ref
                    if mode != "static":
                        if sub in ("internal", "member_internal", "this"):
                            tgt = resolve(ref, ix, M)
                        elif sub == "super":
                            tgt = resolve(ref, ix, M, start_after=caller_c)
                    if (ix.by_id.get(tgt) or {}).get("body"):
                        follow(n, tgt)
                    else:
                        why["cg1_no_body"] += 1
        walk(body, visit)
    return seen, why


def static_reach(fd, ix):
    """compile_survey.survey_function 의 폐포 크기 그대로(검사 3)."""
    return cs.survey_function(fd, ix)[1]


# ─────────────────────────── 파일 하나 ───────────────────────────
def per_file(rec, idx):
    t = rec["target"]
    r = sf.run_target(t, idx, {t: rec["snapshot"]})
    raw, cl = r.pop("_raw"), r.pop("_cl")
    norm = {k: normalize(v).text for k, v in raw.items()}
    ver, solc = cs.pick_solc(raw)
    if "%d.%d.%d" % ver != rec["solc"]:
        raise RuntimeError("solc version differs")
    asts = compile_ast(norm, solc)
    ix = cs.Index(asts)
    tgt_ast = asts.get(t) or next((asts[k] for k in asts if cl.get(k) == t), None) or {}
    out = {}
    for top in tgt_ast.get("nodes", []):
        if top.get("nodeType") not in ("ContractDefinition", "FunctionDefinition"):
            continue
        members = [top] if top.get("nodeType") == "FunctionDefinition" else top.get("nodes", [])
        cname = None if top.get("nodeType") == "FunctionDefinition" else top.get("name")
        for fd in members:
            if fd.get("nodeType") != "FunctionDefinition" or not fd.get("body") or fd.get("kind") not in ("function", "freeFunction"):
                continue
            did = "%s|%s|%s|%s" % (rec["snapshot"], t, cname, fd.get("src"))
            feats = sf.features(fd, ix)
            ref_ops, ref_dep = arith(fd, ix, shifts=True, emit=False)
            row = {"features_eq": None, "feats": feats, "ref": (ref_ops, ref_dep), "reach_static_n": static_reach(fd, ix)}
            # 자기 본문
            row["self"] = arith(fd, ix, shifts=False, emit=True)
            row["self_noemit"] = arith(fd, ix, shifts=False, emit=False)
            row["self_shift"] = arith(fd, ix, shifts=True, emit=True)
            # modifier
            mods = []
            for mi in fd.get("modifiers") or []:
                if mi.get("kind", "modifierInvocation") != "modifierInvocation":
                    continue
                md = ix.by_id.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
                if md is not None and md.get("nodeType") == "ModifierDefinition":
                    mods.append(md["id"])
            mod_dispatch = []
            M = ix.contract_of.get(fd["id"])
            for m in mods:
                mod_dispatch.append(resolve(m, ix, M["id"] if M is not None and M.get("contractKind") != "library" else None,
                                            kind="ModifierDefinition"))
            row["mod"] = [arith(ix.by_id[m], ix, False, True) for m in mods]
            row["mod_dispatch"] = [arith(ix.by_id[m], ix, False, True) for m in mod_dispatch if (ix.by_id.get(m) or {}).get("body")]
            row["self_nomsg"] = arith(fd, ix, False, True, nomsg=True)
            row["mod_nomsg"] = [arith(ix.by_id[m], ix, False, True, nomsg=True) for m in mods]
            for mode in ("static", "dispatch", "engine"):
                seen, why = closure(fd, ix, mode)
                bodies = [ix.by_id[x] for x in sorted(seen) if (ix.by_id.get(x) or {}).get("body")]
                # (B-329) 엔진은 문구 식(과 문구 안 호출의 인자)을 계산하고 message_only 호출의 본문만 건너뛴다 — 산술은 그대로 센다.
                vals = [arith(n, ix, False, True) for n in bodies]
                row["reach_" + mode] = (sum(v[0] for v in vals), sum(v[1] for v in vals))
                row["closure_%s_n" % mode] = len(seen)
                row["why_" + mode] = dict(why)
                if mode == "engine":                      # 대조 행: B-325 판(문구 자리의 산술도 뺌)
                    vn_ = [arith(n, ix, False, True, nomsg=True) for n in bodies]
                    row["reach_engine_nomsg_all"] = (sum(v[0] for v in vn_), sum(v[1] for v in vn_))
            out[did] = row
    return out


# ─────────────────────────── 집계 ───────────────────────────
def share(rows, pred):
    n = len(rows)
    k = sum(1 for x in rows if pred(x))
    return {"n": n, "k": k, "pct": round(100.0 * k / n, 1) if n else None}


def main():
    out_path = sys.argv[1]
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    rows_path = sys.argv[sys.argv.index("--rows") + 1] if "--rows" in sys.argv else None
    t0 = time.time()
    print("start", time.strftime("%Y-%m-%d %H:%M:%S"), "free_GB %.2f" % (guard("start") / 1024 ** 3), flush=True)
    tf_sha = hashlib.sha256(open(TF, "rb").read()).hexdigest()
    d = json.load(open(TF, encoding="utf-8"))
    files = sorted((f for f in d["files"] if f["stage"] == "selected"), key=lambda f: f["target"])
    if limit:
        files = files[:limit]
    idx = vn.file_index()
    got, fail = {}, []
    for i, rec in enumerate(files, 1):
        try:
            got.update(per_file(rec, idx))
        except Exception as e:                                       # noqa: BLE001
            fail.append({"target": rec["target"], "err": "%s: %s" % (type(e).__name__, str(e)[:200])})
        if i % 25 == 0:
            print("  %d/%d  %.0fs" % (i, len(files), time.time() - t0), flush=True)
            guard("loop")
    t_compile = time.time() - t0
    # 검사
    J = {x["definition_id"]: x for f in files for x in f["functions"]}
    chk = {"json_functions": len(J), "rebuilt_functions": len(got), "only_json": len(set(J) - set(got)),
           "only_rebuilt": len(set(got) - set(J)), "file_failures": len(fail)}
    common = sorted(set(J) & set(got))
    chk["features_mismatch"] = sum(1 for k in common if got[k]["feats"] != J[k]["features"])
    chk["arith_rule_mismatch"] = sum(1 for k in common if got[k]["ref"] != (J[k]["features"].get("arith_ops", 0),
                                                                              J[k]["features"].get("arith_input_dep", 0)))
    chk["reached_defs_mismatch"] = sum(1 for k in common if got[k]["reach_static_n"] != J[k]["reached_defs"])
    chk["static_closure_vs_survey_mismatch"] = sum(1 for k in common if got[k]["closure_static_n"] != got[k]["reach_static_n"])
    ok = (not fail and not chk["only_json"] and not chk["only_rebuilt"] and not chk["features_mismatch"]
          and not chk["arith_rule_mismatch"] and not chk["reached_defs_mismatch"] and not chk["static_closure_vs_survey_mismatch"])
    res = {"target_functions_sha256": tf_sha, "files": len(files), "limit": limit, "checks": chk, "checks_ok": ok,
           "file_failures": fail,
           "definitions": {
               "primary": "table.selected.<group>.ops.reach_engine (산술 arith_ops>0 기준, 닿는 함수 = dispatch 폐포에서 오류 문구 규칙(C-45)을 따른 것 — 도구가 해석하는 코드). reach_dispatch 는 대조 행(B-325·B-329)",
               "reach_engine": "(B-329) dispatch 폐포에서 문구 자리(require 의 둘째 인자부터·내장 revert(...) 의 인자·revert E(...) 의 인자, 엔진 _in_message 자리) 안의 호출 가운데 view·pure 이고 memory(·string·bytes) 파라미터에 부른 쪽의 memory(·string·bytes, 상태변수 아님) 변수가 닿지 않는 것(Engine._message_only)은 본문을 따라가지 않는다(info:message_skipped). 문구 식 자체와 그 호출의 인자 안 산술은 엔진이 계산하므로 센다. 그 밖의 문구 안 호출은 따라간다(info:message_entered)",
               "reach_engine_nomsg_all": "대조 행(B-325 판): reach_engine 의 폐포에서 문구 자리의 산술도 세지 않은 것 — 엔진보다 좁다",
               "nomsg": "self(문구 제외)·self+modifier(문구 제외): 대조 행, 문구 자리의 산술을 세지 않음",
               "arith": "+ - * / % ** · += -= *= /= %= · ++ -- 단항 -. 시프트 제외, 컴파일 시점 상수 부분식 제외, emit 문 안 산술 포함(대조 행 self_reconcile)",
               "input_dep": "어림: select_functions.Taint 를 함수·modifier 마다 따로 — callee 안에서는 callee 자기 파라미터·비상수 상태변수·msg/block/tx 가 입력이고, 호출자 입력이 실제로 흘러가는지는 보지 않는다",
               "scopes": "self = 대상 본문, self+modifier = + 대상의 modifier 본문, reach_* = + 닿는 정의 전부(전이적, 대상·modifier 포함)",
               "reach_static": "대조 행: select_functions(compile_survey.survey_function)의 폐포 그대로, free function 안 따라감, 크기 = json reached_defs",
               "reach_dispatch": "대상 함수가 속한 컨트랙트의 선형화로 virtual 호출·modifier·super 를 풀고 free function 도 따라감",
               "json_self": "대조 행: target_functions.json features.arith_ops / arith_input_dep(시프트 포함·emit 제외, 선정 규칙의 값)"}}
    if not ok:
        res["stopped"] = "check failed — no shares reported"
    else:
        rows = []
        for k in common:
            j, g = J[k], got[k]
            mod_ops = sum(v[0] for v in g["mod"])
            mod_dep = sum(v[1] for v in g["mod"])
            mod_nm_ops = sum(v[0] for v in g["mod_nomsg"])
            mod_nm_dep = sum(v[1] for v in g["mod_nomsg"])
            rows.append({
                "definition_id": k,
                "sel": j["selected"], "tier": j["tier"], "layer": j["layer"] or "excluded",
                "json_self_ops": j["features"].get("arith_ops", 0), "json_self_dep": j["features"].get("arith_input_dep", 0),
                "self_ops": g["self"][0], "self_dep": g["self"][1],
                "self_noemit_ops": g["self_noemit"][0], "self_shift_ops": g["self_shift"][0],
                "mod_ops": g["self"][0] + mod_ops, "mod_dep": g["self"][1] + mod_dep,
                "reach_static_ops": g["reach_static"][0], "reach_static_dep": g["reach_static"][1],
                "reach_dispatch_ops": g["reach_dispatch"][0], "reach_dispatch_dep": g["reach_dispatch"][1],
                "why_static": g["why_static"], "why_dispatch": g["why_dispatch"],
                "reach_static_n": g["closure_static_n"], "reach_dispatch_n": g["closure_dispatch_n"],
                "self_nomsg_ops": g["self_nomsg"][0], "self_nomsg_dep": g["self_nomsg"][1],
                "mod_nomsg_ops": g["self_nomsg"][0] + mod_nm_ops, "mod_nomsg_dep": g["self_nomsg"][1] + mod_nm_dep,
                "reach_engine_ops": g["reach_engine"][0], "reach_engine_dep": g["reach_engine"][1],
                "why_engine": g["why_engine"], "reach_engine_n": g["closure_engine_n"],
                "reach_engine_nomsg_all_ops": g["reach_engine_nomsg_all"][0], "reach_engine_nomsg_all_dep": g["reach_engine_nomsg_all"][1],
            })
        cols = [("json_self(arith_ops, 시프트 포함·emit 제외)", "json_self_ops", "json_self_dep"),
                ("self", "self_ops", "self_dep"), ("self+modifier", "mod_ops", "mod_dep"),
                ("reach_static", "reach_static_ops", "reach_static_dep"), ("reach_dispatch", "reach_dispatch_ops", "reach_dispatch_dep"),
                ("self(문구 제외)", "self_nomsg_ops", "self_nomsg_dep"), ("self+modifier(문구 제외)", "mod_nomsg_ops", "mod_nomsg_dep"),
                ("reach_engine", "reach_engine_ops", "reach_engine_dep"),
                ("reach_engine_nomsg_all", "reach_engine_nomsg_all_ops", "reach_engine_nomsg_all_dep")]
        groups = {"all": lambda r: True, "T1": lambda r: r["tier"] == "T1", "T2": lambda r: r["tier"] == "T2",
                  "structural": lambda r: r["layer"] == "structural", "operation": lambda r: r["layer"] == "operation",
                  }
        for tl in ("T1", "T2"):
            for ly in ("structural", "operation"):
                groups["%s/%s" % (tl, ly)] = (lambda a, b: (lambda r: r["tier"] == a and r["layer"] == b))(tl, ly)
        table = {}
        for setname, setpred in (("selected", lambda r: r["sel"]),):
            S = [r for r in rows if setpred(r)]
            table[setname] = {}
            for gname, gp in groups.items():
                G = [r for r in S if gp(r)]
                if not G:
                    continue
                ent = {}
                for crit in ("ops", "input_dep"):
                    ent[crit] = {}
                    for cname_, k_ops, k_dep in cols:
                        key = k_ops if crit == "ops" else k_dep
                        ent[crit][cname_] = share(G, (lambda kk: (lambda r: r[kk] > 0))(key))
                table[setname][gname] = ent
        res["table"] = table
        # 대조: 자기 본문 수의 차이(시프트·emit)
        res["self_reconcile"] = {}
        for setname, setpred in (("selected", lambda r: r["sel"]),):
            S = [r for r in rows if setpred(r)]
            res["self_reconcile"][setname] = {
                "json_arith_ops>0": sum(1 for r in S if r["json_self_ops"] > 0),
                "json_arith_input_dep>0": sum(1 for r in S if r["json_self_dep"] > 0),
                "same_rule_no_shift(emit 제외)>0": sum(1 for r in S if r["self_noemit_ops"] > 0),
                "self(no shift, emit 포함)>0": sum(1 for r in S if r["self_ops"] > 0),
                "self_with_shift(emit 포함)>0": sum(1 for r in S if r["self_shift_ops"] > 0),
                "only_shift_in_self": sum(1 for r in S if r["self_shift_ops"] > 0 and r["self_ops"] == 0),
                "only_in_emit": sum(1 for r in S if r["self_ops"] > 0 and r["self_noemit_ops"] == 0),
            }
        # 못 본 코드
        res["unseen"] = {}
        for setname, setpred in (("selected", lambda r: r["sel"]),):
            S = [r for r in rows if setpred(r)]
            u = {}
            for mode in ("static", "dispatch", "engine"):
                c_any, c_zero = collections.Counter(), collections.Counter()
                for r in S:
                    w = r["why_" + mode]
                    keys = set(k.split(":")[0] if k.startswith("other_call") else k for k in w if not k.startswith("info:"))
                    for kk in keys:
                        c_any[kk] += 1
                        if r["reach_%s_ops" % mode] == 0:
                            c_zero[kk] += 1
                    if not keys:
                        c_any["none"] += 1
                        if r["reach_%s_ops" % mode] == 0:
                            c_zero["none"] += 1
                u[mode] = {"functions_with_reason": dict(sorted(c_any.items())),
                           "among_no_arith_in_reach": dict(sorted(c_zero.items())),
                           "no_arith_in_reach": sum(1 for r in S if r["reach_%s_ops" % mode] == 0)}
            u["dispatch_vs_static_closure_differs"] = sum(1 for r in S if r["reach_static_n"] != r["reach_dispatch_n"])
            u["dispatch_vs_static_answer_differs(ops>0)"] = sum(1 for r in S if (r["reach_static_ops"] > 0) != (r["reach_dispatch_ops"] > 0))
            res["unseen"][setname] = u
        # (B-325) 문구 제외로 답이 바뀌는 함수(현재 정의 = 참, 문구 제외 = 거짓만 있을 수 있다 — 반대는 검사로 센다)
        res["nomsg_change"] = {}
        for gname, gp in groups.items():
            G = [r for r in rows if r["sel"] and gp(r)]
            ent = {"n": len(G)}
            for crit, sfx in (("ops", "ops"), ("input_dep", "dep")):
                for a_, b_ in (("self", "self_nomsg"), ("mod", "mod_nomsg"), ("reach_dispatch", "reach_engine"),
                               ("reach_engine", "reach_engine_nomsg_all"), ("reach_dispatch", "reach_engine_nomsg_all")):
                    ent["%s|%s->%s|lost" % (crit, a_, b_)] = sum(1 for r in G if r["%s_%s" % (a_, sfx)] > 0 and r["%s_%s" % (b_, sfx)] == 0)
                    ent["%s|%s->%s|gained" % (crit, a_, b_)] = sum(1 for r in G if r["%s_%s" % (a_, sfx)] == 0 and r["%s_%s" % (b_, sfx)] > 0)
            res["nomsg_change"][gname] = ent
        S = [r for r in rows if r["sel"]]
        res["message_calls"] = {
            "functions_with_skipped_message_call": sum(1 for r in S if r["why_engine"].get("info:message_skipped")),
            "functions_with_entered_message_call": sum(1 for r in S if r["why_engine"].get("info:message_entered")),
            "skipped_sites": sum(r["why_engine"].get("info:message_skipped", 0) for r in S),
            "entered_sites": sum(r["why_engine"].get("info:message_entered", 0) for r in S)}
        res["reach_size"] = {"selected": {"static_max": max((r["reach_static_n"] for r in rows if r["sel"]), default=0),
                                          "dispatch_max": max((r["reach_dispatch_n"] for r in rows if r["sel"]), default=0),
                                          "engine_max": max((r["reach_engine_n"] for r in rows if r["sel"]), default=0)}}
    if rows_path and ok:
        # (B-324) 함수별 행 — 선정 함수만, definition_id 순. 기본 출력은 바꾸지 않는다.
        with open(rows_path, "w", encoding="utf-8", newline="\n") as fh:
            for r in sorted((r for r in rows if r["sel"]), key=lambda r: r["definition_id"]):
                fh.write(json.dumps({
                    "definition_id": r["definition_id"], "tier": r["tier"], "layer": r["layer"],
                    "ops_gt0": {"json_self": r["json_self_ops"] > 0, "self": r["self_ops"] > 0, "mod": r["mod_ops"] > 0,
                                "reach_static": r["reach_static_ops"] > 0, "reach_dispatch": r["reach_dispatch_ops"] > 0,
                                "self_nomsg": r["self_nomsg_ops"] > 0, "mod_nomsg": r["mod_nomsg_ops"] > 0,
                                "reach_engine": r["reach_engine_ops"] > 0, "reach_engine_nomsg_all": r["reach_engine_nomsg_all_ops"] > 0},
                    "input_dep_gt0": {"json_self": r["json_self_dep"] > 0, "self": r["self_dep"] > 0, "mod": r["mod_dep"] > 0,
                                      "reach_static": r["reach_static_dep"] > 0, "reach_dispatch": r["reach_dispatch_dep"] > 0,
                                      "self_nomsg": r["self_nomsg_dep"] > 0, "mod_nomsg": r["mod_nomsg_dep"] > 0,
                                      "reach_engine": r["reach_engine_dep"] > 0, "reach_engine_nomsg_all": r["reach_engine_nomsg_all_dep"] > 0},
                    "ops": {"self": r["self_ops"], "mod": r["mod_ops"], "reach_static": r["reach_static_ops"],
                            "reach_dispatch": r["reach_dispatch_ops"], "self_nomsg": r["self_nomsg_ops"],
                            "mod_nomsg": r["mod_nomsg_ops"], "reach_engine": r["reach_engine_ops"],
                            "reach_engine_nomsg_all": r["reach_engine_nomsg_all_ops"]},
                    "reach_n": {"static": r["reach_static_n"], "dispatch": r["reach_dispatch_n"], "engine": r["reach_engine_n"]},
                    "unseen_static": r["why_static"], "unseen_dispatch": r["why_dispatch"], "unseen_engine": r["why_engine"],
                }, ensure_ascii=False, sort_keys=True) + "\n")
    res["time_s"] = {"total": round(time.time() - t0, 1), "compile_and_count": round(t_compile, 1)}
    res["free_GB_end"] = round(guard("end") / 1024 ** 3, 2)
    json.dump(res, open(out_path, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({k: res[k] for k in ("files", "limit", "checks", "checks_ok", "time_s")}, ensure_ascii=False, indent=1))
    print("end", time.strftime("%Y-%m-%d %H:%M:%S"))


if __name__ == "__main__":
    main()
