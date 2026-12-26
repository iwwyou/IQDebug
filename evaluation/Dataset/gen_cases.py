# -*- coding: utf-8 -*-
"""입력 생성기 2 판 — 값은 코드(solc AST)와 타입만으로 정한다 (DECISIONS 27-14·27-15, 2026-12-07).

칸 집합 = 엔진 슬롯 도출(도구 입력 형식). 값:
  C0  분석 없는 타입별 결정적 기본값 — make_cases.Builder 를 조건 없이(경계 계획·z3 없음) 쓴다.
  C2  solc AST 의 직접 비교(한쪽 상수, 다른 쪽이 케이스 칸)마다 상수 c 하나 — C0 에서 그 칸만 바꾼 입력, 순회 순서 앞에서 최대 2 개.
  C3  AST 의 직접 주소 비교(`==`·`!=`, 두 칸 또는 칸과 msg.sender)에서 두 쪽을 같은 별칭으로 — 최대 1 개.
  CR  (기본 꺼짐, --irel) 정수 관계 변형 — 직접 비교의 두 정수 칸을 같은 값으로. 시범 기준 27-15 (ㄷ)을 충족하면 켠다.
엔진은 슬롯 목록과 입력 형식 검사(키 단위 거부 → unfilled, 27-0)에만 쓴다 — 정상 출구 판정 같은 분석 결과는 케이스에 넣지 않는다.
칸 집합 완전성(AST 가 읽는 뿌리 이름 vs 칸 뿌리)은 함수 행(row)에 남긴다.

  python evaluation/Dataset/gen_cases.py [--only 문자열] [--ids 파일] [--defs 파일] [--every N] [--irel] [--out 폴더]
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

DS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(DS))
sys.path.insert(0, str(DS.parent.parent))

import f0_measure as F                    # noqa: E402
import make_cases as MC                   # noqa: E402
import storage_paths as SP                # noqa: E402
import ast_conds as AC                    # noqa: E402
import base_point as BP                   # noqa: E402
from engine_values import for_engine      # noqa: E402

VERSION = "d2-a.19"   # d2-a.19 (2026-12-26, baseline B-2026-12-15-449): v24 통째 — 케이스 꼴은 base_point d2-b.23 과 같다(make_cases.Builder).
#                      externals_without_address 는 이름 있는 값 행만 센다(자리 번호 이름·비운 행은 받는 쪽이 없다).
#                      (DECISIONS 27-72) 대상 자신의 storage 참조 파라미터를 거치는 접근이 있으면 unsupported 사유 storage_param_unbound(소스 구조 판정,
#                      엔진 StorageParamUnbound 와 같은 조건 — 엔진이 그 까닭으로 멈추면 engine_check.status = storage_param_unbound).
#                      d2-a.2 (2026-12-10): constant 값 = solc AST(contract_constants), string 키 slot
#                      d2-a.3 (2026-12-10): engine_error 케이스 completeness = unsupported
#                      d2-a.4 (2026-12-10): 키 식 바꿔 쓰기(엔진 entryKey·동등 라벨 칸) — 중첩 칸 경로 index 받기, `칸 ± 상수` 키 계산
#                      d2-a.5 (2026-12-10): 반복 index 칸(엔진 loopIndex) — 반복 머리대로 구체 키를 만들어 채운다
#                      d2-a.6 (2026-12-10): 빈 칸마다 code·by(tool | generator) — make_cases.UNFILLED_CODES
#                      d2-a.7 (2026-12-10): 키 단위 먼저 쓰임(distinctFrom)·구성 식 투영·enum 형변환·while 1 씩 반복 키
#                      d2-a.8 (2026-12-11): storage 참조 파라미터 라이브러리 함수 = unsupported(library_storage_param, DECISIONS 27-20)
#                      d2-a.9 (2026-12-11): 엔진의 Yul 미지원(YulUnsupported) = unsupported 사유 yul + unsupported_detail(kind), DECISIONS 27-21
#                      d2-a.10 (2026-12-11): detail 은 사유 yul 일 때만 · Yul 판정은 맨 바깥/__cause__ 만 · 임시 폴더에 쓴 뒤 바꿔치기
#                      d2-a.11 (2026-12-11): 동적 배열 = 배열 칸 하나(엔진 I-25) · 원소 수 = max(3, 리터럴 index 최대 + 1) · 배열마다 길이 행 하나
#                      d2-a.12 (2026-12-11): 원소 안 배열도 원소 목록(엔진 I-27, 안쪽 길이 행) · 파라미터 배열 minLength · 동적 배열 지나는 옮길 수 없는 순수 대입 = 전체 칸
#                      d2-a.13 (2026-12-11): 옮길 수 없는 위치에 묶인 storage 파라미터를 거친 접근 = 뿌리 전체 칸(엔진 I-29, DECISIONS 27-26) · 27-22 로만 남은 전체 칸 = 빈칸 사유 entry_index_written(27-28)
#                      d2-a.14 (2026-12-12): 엔진 I-35 — 이름 있는 storage 반환 = 지역 포인터(G1, D2-30 (b)) · 옮길 수 없는 초기화식의 지역 포인터 = 뿌리 전체 칸(G2, 27-26 과 같은 규칙)
#                      d2-a.15 (2026-12-12, LOG_impl I-39): 주소 별칭을 구체 키마다(반복·배열 펼침), 이미 채운 구체 키 경로 수용·반복 칸 얕은 것부터,
#                        외부 반환은 수신자 주소·함수·반환 접근이 같을 때만 같은 칸, 같은 구체 키는 값 하나(EnumerableMap baseline·IQDebug 값 불일치 수정)
#                      d2-a.16 (2026-12-12, LOG_impl I-48 — DECISIONS 27-34·27-35): 인자가 달라질 수 있는 IReturn 칸은 비운다(ireturn_varying_args, ⊤),
#                        컨트랙트 타입 수신자 외부 호출은 빈칸 행(contract_receiver_return) — AST(ast_conds.Walk) 로 정한다
#                      d2-a.17 (2026-12-12, LOG_impl I-51·I-52 — DECISIONS 27-34·27-37): 컨트랙트 수신자 public getter 도 빈칸 행, 반복마다 바뀌는 수신자의
#                        IReturn 칸 비우기, 수신자 주소 풀기(memory struct 필드 복사 따라가기·상수 주소 리터럴 별칭)
#                      d2-a.18 (2026-12-25, LOG_impl I-2026-12-24-218 이어서 138 — 검증 세션 요청, baseline B-379 출처 결함): v23 사본 판.
#                        외부 반환 행의 인자 식을 Builder 의 walk 로 넘기고 옛 IReturn 판정 입력(ireturn_varying·iface_args·recv_resolved·recv_written)은
#                        넘기지 않는다(SLOT_START_NAME_DESIGN 3-6 G1). 엔진의 SkippedCallStorageRef = unsupported 사유 skipped_call_storage_ref,
#                        detail = why(DECISIONS 58, 이어서 96·97). 같은 소스에서 d2-a.17 과 다른 케이스가 나올 수 있다.
OUT = DS / "cases_v2"
# (2026-12-12 사용자 결정, DECISIONS 27-31·27-38 — LOG_impl I-54) 경계 중심 정본 케이스 생성(--boundary): B0 하나, 출력 cases_b
OUT_B = DS / "cases_b"
BOUNDARY = os.environ.get("IQDEBUG_GEN_MODE") == "boundary"
PY = sys.executable
C2_MAX = 2
SENDER_GLOBALS = ("msg.sender", "tx.origin")


# ── 값 변형 ──────────────────────────────────────────────────────────────
def _range(s):
    bits = s.bits or 256
    return (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if s.signed else (0, (1 << bits) - 1)


def _nospace(x):
    return x.replace(" ", "") if isinstance(x, str) else None


def plan_variants(builder0, walk, irel=False):
    """C0 를 만든 Builder(assign 뒤)와 AST 순회 → (변형 목록, 비교 통계). 변형 = {kind, overrides[(key, val, iq)], literal, variant}."""
    placed = {}
    for s, k, v in builder0.placed:
        if not isinstance(v, dict):
            placed.setdefault(_nospace(k), (s, k, v))
    stats = {"comparisons": len(walk.comparisons), "direct": 0, "indirect": 0}
    c2, c3, cr, seen = [], None, None, set()
    for c in walk.comparisons:
        L, R = walk.render(*c["l"]), walk.render(*c["r"])
        lk, rk = placed.get(_nospace(L)), placed.get(_nospace(R))
        lc, rc = walk.const(*c["l"]), walk.const(*c["r"])
        # msg.sender·tx.origin 은 고정 역할(sender) — 칸으로 있든 없든 바꾸지 않고 상대 쪽을 맞춘다
        ls, rs = L in SENDER_GLOBALS, R in SENDER_GLOBALS
        if ls:
            lk = None
        if rs:
            rk = None
        base = {"op": c["op"], "where": c["where"], "via": c["via"], "cond": c["kind"]}
        # 칸 vs 상수 → C2
        pair = (lk, rc) if lk and rc and not rk else (rk, lc) if rk and lc and not lk else None
        if pair is not None:
            stats["direct"] += 1
            (s, k, v0), (ck, cv) = pair
            ov = None
            if ck == "int" and s.valueKind == "interval":
                lo, hi = _range(s)
                if lo <= cv <= hi and cv != v0:
                    ov = (k, cv, {"t": "interval", "lo": str(cv), "hi": str(cv)}, None)
            elif ck == "bool" and s.valueKind == "bool" and cv != v0:
                ov = (k, cv, {"t": "bool", "v": "true" if cv else "false"}, None)
            elif ck == "addr" and s.valueKind == "address":
                if cv == 0:
                    ov = (k, "zero", {"t": "address", "id": 0}, None) if v0 != "zero" else None
                else:
                    ov = (k, None, {"t": "address", "id": cv}, cv)          # 리터럴 주소 별칭(litN) — 변형 Builder 에서 만든다
            if ov is not None and (ov[0], str(ov[1]), ov[3]) not in seen and len(c2) < C2_MAX:
                seen.add((ov[0], str(ov[1]), ov[3]))
                c2.append({"kind": "C2", "overrides": [ov],
                           "variant": {**base, "rule": "slot_eq_const", "slot": k, "from": v0,
                                       "to": ov[1] if ov[3] is None else "0x%040x" % ov[3]}})
            continue
        # 칸 vs 칸 (또는 칸 vs msg.sender) → C3·CR
        if (lk and rk) or (lk and rs) or (ls and rk):
            stats["direct"] += 1
            if c["op"] in ("==", "!=") and c3 is None:
                if ls or rs:
                    s, k, v0 = lk or rk
                    src_val, src_key = "sender", (L if ls else R)
                else:
                    (sa, ka, va), (s, k, v0) = lk, rk
                    src_val, src_key = va, ka
                if s.valueKind == "address" and src_val != v0 and isinstance(src_val, str):
                    sid = builder0.addresses[src_val]["id"]
                    c3 = {"kind": "C3", "overrides": [(k, src_val, {"t": "address", "id": sid}, None)],
                          "variant": {**base, "rule": "addr_same_alias", "slot": k, "from": v0, "to": src_val, "same_as": src_key}}
            if irel and cr is None and lk and rk:
                (sa, ka, va), (s, k, v0) = lk, rk
                if sa.valueKind == "interval" and s.valueKind == "interval" and isinstance(va, int) and va != v0:
                    lo, hi = _range(s)
                    if lo <= va <= hi:
                        cr = {"kind": "CR", "overrides": [(k, va, {"t": "interval", "lo": str(va), "hi": str(va)}, None)],
                              "variant": {**base, "rule": "int_same_value", "slot": k, "from": v0, "to": va, "same_as": ka}}
            continue
        stats["indirect"] += 1
    out = c2 + ([c3] if c3 else []) + ([cr] if cr else [])
    return out, stats


def _builder(f, slots, kw, walk=None):
    b = MC.Builder(f, slots, conditions=None, walk=walk, **kw)     # (v23 §3-6) walk = 외부 반환 행의 인자 식
    b.assign()
    return b


def _finish(b):
    b.unified = []
    b.unify_cells()
    body = b.emit()
    body.pop("boundary", None)                   # 경계 계획·z3 는 2 판에서 쓰지 않는다
    if b.unified:
        body["same_cell"] = b.unified
    return body


def build_cases(f, slots, kw, walk, irel=False):
    """함수 하나 → [(case_kind, 케이스 몸통, variant | None)], 비교 통계. kw = Builder 키워드(elem_slot·index_kind·rule_a_unknown·constants)."""
    b0 = _builder(f, slots, kw, walk)
    plans, stats = plan_variants(b0, walk, irel) if walk is not None else ([], {"comparisons": None, "direct": 0, "indirect": 0})
    cases = [("C0", _finish(b0), None)]
    suffix = collections.Counter()
    for p in plans:
        b = _builder(f, slots, kw, walk)
        ok = True
        for key, val, iq, lit in p["overrides"]:
            if lit is not None:
                val = b._literal_alias(lit) if lit not in b.id_alias else b.id_alias[lit]
            ok = b.override(key, val, iq) and ok
        if not ok:
            continue
        suffix[p["kind"]] += 1
        tag = p["kind"] + ("abcdefgh"[suffix[p["kind"]] - 1] if p["kind"] == "C2" else "")
        cases.append((tag, _finish(b), p["variant"]))
    return cases, stats


def slot_check(slots, walk):
    """칸 집합 완전성(뿌리 수준): AST 가 읽는 뿌리 이름 vs 칸 뿌리. IReturn 칸은 뺀다.
    (d2-b.20, 2026-12-16 검증 세션 제안, LOG_impl I-164) AST 읽기 뿌리에서 값이 소스로 정해지는 상태변수 — constant 와 상수식 초기식 immutable
    (ast_conds.fixed_immutables 의 const_expr, 엔진도 constant 로 고정해 칸이 없다) — 를 뺀다. 예전엔 SpaceMonkey `deadAddress`(immutable = 0x…dEaD)가
    튜닝 묶음마다 ast_only 로 떠 신호가 늘 0 이 아니었고, tv9 Asset.markAsRedeemed 의 `_owners`(칸 도출 결함, I-163)가 그 속에 묻혔다.
    `address(this)` immutable·생성자에서 대입하는 immutable 은 입력 칸이라 남긴다. 케이스 내용은 바뀌지 않는다(진단 rows·manifest 만)."""
    from engine_api import _parse_label
    roots = set()
    for s in slots:
        if s.kind == "IReturn":
            continue
        roots.add(s.key if s.kind == "GlobalVar" else (_parse_label(s.key)[0] or s.key))
    reads = set(walk.reads) if walk is not None else set()
    if walk is not None:
        fixed = {d.get("name") for c in walk.lin for d in (c.get("nodes") or [])
                 if d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable")
                 and (d.get("constant") is True or d.get("mutability") == "constant")}
        fixed |= {x["name"] for x in AC.fixed_immutables(walk.ast, walk.tc) if x["init"] == "const_expr"}
        reads -= fixed
    return {"ast_only": sorted(reads - roots), "slot_only": sorted(roots - reads)}


# ── 작업자(타깃 하나 = 하위 프로세스) ──────────────────────────────────────
def _rule_a(ia):
    """(I-71, VERIFY_I-2026-12-12-70) 케이스의 rule_a — 키·목록을 정렬해 쓴다(엔진 쪽 set 순회 순서가 해시 시드를 따라 케이스 바이트가 흔들리지 않게, 값 불변)."""
    return {"index_vars": dict(sorted(ia["vars"].items())), "unknown": sorted(ia["unknown"])}


def _ast_for(target, man):
    u = SP.unit_of(target)
    if u.out is None:
        return None, None
    root = F.NORM / man["id"]
    texts = {rel: (root / rel).read_bytes() for rel in man["files"]}
    return AC.Ast(u.out, texts), {orig: rel for rel, orig in man["files"].items()}


def _yul_unsupported(e):
    """엔진의 Yul 미지원(Utils.Errors.YulUnsupported)이면 그 예외를 돌려준다.
    (d2-a.10, VERIFY_I-2026-12-11-02 §8) 맨 바깥 예외이거나 명시적 `raise … from`(`__cause__`) 사슬에 있을 때만 인정한다.
    `__context__`(처리 중에 난 다른 예외)는 따라가지 않는다 — YulUnsupported 를 처리하다 난 엔진 결손이 yul 로 분류되지 않게."""
    from Utils.Errors import YulUnsupported
    seen = set()
    while e is not None and id(e) not in seen:
        if isinstance(e, YulUnsupported):
            return e
        seen.add(id(e))
        e = e.__cause__
    return None


def _storage_param_unbound(e):
    """(v24, DECISIONS 27-72) 엔진의 저장소 파라미터 멈춤(Utils.Errors.StorageParamUnbound — 대상 함수 자신의 storage 참조 파라미터를 거치는 접근이 있는데
    가리킬 곳 입력으로 묶이지 않음)이면 그 예외 — _yul_unsupported 와 같은 사슬 규칙. 옛 엔진(그 이름이 없음)에서는 None."""
    try:
        from Utils.Errors import StorageParamUnbound
    except ImportError:
        return None
    seen = set()
    while e is not None and id(e) not in seen:
        if isinstance(e, StorageParamUnbound):
            return e
        seen.add(id(e))
        e = e.__cause__
    return None


def storage_param_accessed(walk):
    """(v24, DECISIONS 27-72 — 27-20 과 같은 소스 구조 판정) 대상 함수 선언(walk.fn)의 storageLocation == storage 파라미터 가운데, 선언 안(파라미터 목록 밖 —
    본문·modifier 호출 인자)의 Identifier 가 가리키는(referencedDeclaration) 것이 있는 파라미터 이름 목록(선언 차례). 대상이 부른 callee 의 파라미터는 보지 않는다.
    엔진 StorageParamUnbound 의 조건(대상 자신의 storage 파라미터 이름이 본문·modifier 인자에 나옴)과 같다. 셈 재현: runlogs/B-2026-12-15-449/count_sparam.py."""
    if walk is None:
        return []
    fd = walk.fn
    sp = [(p["id"], p.get("name")) for p in (fd.get("parameters") or {}).get("parameters", []) if p.get("storageLocation") == "storage"]
    if not sp:
        return []
    used = set()

    def go(n):
        if isinstance(n, dict):
            if n.get("nodeType") == "Identifier":
                used.add(n.get("referencedDeclaration"))
            for v in n.values():
                go(v)
        elif isinstance(n, list):
            for v in n:
                go(v)
    go({k: v for k, v in fd.items() if k not in ("parameters", "returnParameters")})
    return [nm for i, nm in sp if i in used]


def unsupported_reasons(f, st_, yul_static, eth, sparam):
    """케이스 unsupported 사유 목록(우선순위 차례). 우선순위 library_storage_param > storage_param_unbound > yul > skipped_call_storage_ref > eth_transfer > engine_error.
    (v24, DECISIONS 27-72) storage_param_unbound = 대상 자신의 storage 참조 파라미터를 거치는 접근이 있다(소스 구조 — sparam = storage_param_accessed)
    또는 엔진이 그 까닭으로 멈췄다(st_ == storage_param_unbound). 라이브러리는 27-20 의 태그가 먼저이고 이 사유도 함께 목록에 남는다."""
    return [r for r, on in (("library_storage_param", f["contract_kind"] == "library" and f["requires_storage_binding"]),
                            ("storage_param_unbound", bool(sparam) or st_ == "storage_param_unbound"),
                            ("yul", st_ == "yul_unsupported" or yul_static),
                            ("skipped_call_storage_ref", st_ == "skipped_call_storage_ref"),   # (DECISIONS 58)
                            ("eth_transfer", eth),
                            ("engine_error", st_ == "engine_error")) if on]


def _skipped_ref(e):
    """(DECISIONS 58) 엔진의 들어가지 않는 호출이 돌려준 storage 참조(Utils.Errors.SkippedCallStorageRef)면 그 예외 — _yul_unsupported 와 같은 사슬 규칙."""
    from Utils.Errors import SkippedCallStorageRef
    seen = set()
    while e is not None and id(e) not in seen:
        if isinstance(e, SkippedCallStorageRef):
            return e
        seen.add(id(e))
        e = e.__cause__
    return None


def worker(target, commit, irel):
    import engine_api
    cur = {"target": target}
    MC._start_mem_guard(cur)
    rec = next(r for r in F.selected_files() if r["target"] == target)
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"][target]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    tid = info["deps"]
    ast, rel_of = _ast_for(target, man)
    skip = {x for x in os.environ.get("IQDEBUG_GEN_SKIP", "").split("\x1f") if x}
    only_defs = {x for x in os.environ.get("IQDEBUG_GEN_DEFS", "").split("\x1f") if x}
    for f in [f for f in rec["functions"] if f["selected"] and f["definition_id"] not in skip
              and (not only_defs or f["definition_id"] in only_defs)]:
        row = {"target": target, "id": tid, "definition_id": f["definition_id"], "contract": f["contract"],
               "name": f["name"], "sig": f["sig"], "tier": f["tier"], "stage": None}
        cur["row"], cur["t0"] = row, time.time()
        # (2026-12-12, DECISIONS 27-47) 함수 시작 표시 — 타깃 상한(--timeout)에 걸렸을 때 부모가 그때 돌던 함수를 알아 건너뛰고 남은 함수로 잇는다
        print(json.dumps({"start": {"definition_id": f["definition_id"], "contract": f["contract"], "name": f["name"],
                                    "sig": f["sig"]}}, ensure_ascii=False), flush=True)
        # (2026-12-12 사용자 결정, 시간 지표 취합) 함수별 단계 시간(초) — analyze(소스 로드·폐포)·structure(입력 슬롯)·
        #   build(케이스 만들기)·evaluate(추상해석, 입력 거부로 다시 돌면 회마다). 시간 상한을 넘은 함수는 부모의 func_timeout 행이 기록한다.
        tm = row["time_s"] = {}
        _pc = time.perf_counter
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                row["stage"] = "analyze"
                _t0 = _pc()
                s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(source)
                tm["analyze"] = round(_pc() - _t0, 3)
                row["stage"] = "structure"
                _t0 = _pc()
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                st = s.structure(contract=f["contract"], func=f["name"])
                tm["structure"] = round(_pc() - _t0, 3)
            res = s.target_resolution() or {}
            row["resolution"] = res.get("selected_by")
            if not st.cfg.nodes or res.get("selected_by") not in MC._RESOLVE_OK:
                row["stage"], row["reason"] = "resolve", ("함수 CFG 없음" if not st.cfg.nodes
                                                         else "overload 해석 근거 없음: %s" % res.get("selected_by"))
                print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
                continue
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ia = s.index_vars_info()
                # (baseline B-2026-12-15-518, LOG_impl 196) 엔진 조건 모으기 실패 기록 — 케이스 진단에 싣는다(조용히 삼키지 않게). 옛 엔진엔 없음
                _ece_f = getattr(s, "entry_condition_errors", None)
                ece = list(_ece_f()) if callable(_ece_f) else None
            if ece is not None:
                row["entry_condition_errors"] = len(ece)
            row["stage"] = "ast"
            # (baseline B-2026-12-15-509) 외부 조회 이름 = 엔진 자리 표(SLOT_START_NAME_DESIGN 4 절 2) — 걸음을 만들 때 넘긴다
            walk = AC.function_walk(ast, f["definition_id"], rel_of, engine_sites=s.ireturn_sites()) if ast is not None else None
            row["ast"] = "ok" if walk is not None else "function_not_found"
            sparam = storage_param_accessed(walk)        # (v24, DECISIONS 27-72) 대상 자신의 storage 참조 파라미터 — unsupported(storage_param_unbound)
            row["stage"] = "build"
            # (2026-12-10, DECISIONS 27-15 경계) constant 값 = solc AST 초기식(ast_conds.contract_constants) — 엔진 평가값은 대조로만 남긴다
            consts = AC.contract_constants(ast, walk.tc) if walk is not None else {}
            # (2026-12-13 사용자 결정 — 기준 실행이 생성자를 건너뛴다, LOG_impl I-75) 값이 소스로 정해지는 immutable(상수식·address(this))
            imm_fixed = AC.fixed_immutables(ast, walk.tc) if walk is not None else []
            eng = MC._constants(s, f["contract"])
            row["const_diff"] = {k: [eng.get(k), consts.get(k)] for k in sorted(set(eng) | set(consts))
                                 if str(eng.get(k)).lower() != str(consts.get(k)).lower()}
            kw = {"elem_slot": s.match_slot, "index_kind": s._index_kind_of, "rule_a_unknown": ia["unknown"],
                  "constants": consts,
                  # (2026-12-12, DECISIONS 27-34) 컨트랙트 타입 수신자 호출은 빈칸 행. (v23 §3-6 G1) 옛 판의 IReturn 판정 입력(ireturn_varying·iface_args·
                  #   recv_resolved·recv_written — 인자 없는 키)은 넘기지 않는다: 이름 없음은 엔진 unnamed, 인자 식은 Builder 의 walk
                  "contract_calls": walk.contract_calls if walk is not None else [],
                  # (2026-12-12, DECISIONS 27-40) 입력 밖 값 읽기·value 전송·쓰기 전용 경로·memory 복사 키 풀이
                  "env_reads": walk.env_reads if walk is not None else [],
                  "value_transfers": walk.value_transfers if walk is not None else [],
                  "write_paths": (walk.pure_write_paths, walk.read_paths) if walk is not None else (set(), set()),
                  "key_resolved": walk.key_resolved if walk is not None else {},
                  # (2026-12-13, LOG_impl I-75) `immutable x = address(this)` 칸의 값 = self
                  "self_immutables": {x["name"] for x in imm_fixed if x["init"] == "self"}}
            # (2026-12-12, DECISIONS 27-41) 정적 Yul unsupported — 엔진 footprint 표식(판정은 YulEval 과 같은 표). AST 쪽은 대조용
            ys_engine = s.yul_static()
            ys_ast = walk.yul_ast if walk is not None else []
            row["yul_static"] = {"engine": ys_engine, "ast": ys_ast,
                                 "ast_only_fns": sorted({x["fn"] for x in ys_ast} - {x["fn"] for x in ys_engine}),
                                 "engine_only_fns": sorted({x["fn"] for x in ys_engine} - {x["fn"] for x in ys_ast})}
            _t0 = _pc()
            if BOUNDARY:
                bbody, binvalid = BP.build_case(f, st.debug_slots, kw, walk)
                tm["z3"] = round(BP.LAST_Z3_MS / 1000, 3)          # (I-106, 27-55) z3 단계 시간 — 케이스 파일이 아니라 함수 행에
                cases, stats = [("B0", bbody, None)], {"comparisons": len(walk.comparisons) if walk is not None else None,
                                                        "direct": None, "indirect": None}
            else:
                binvalid = None
                cases, stats = build_cases(f, st.debug_slots, kw, walk, irel)
            tm["build"] = round(_pc() - _t0, 3)
            row.update({"comparisons": stats["comparisons"], "direct": stats["direct"], "indirect": stats["indirect"],
                        "slot_check": slot_check(st.debug_slots, walk), "kinds": [k for k, _b, _v in cases]})
            for kind, body, variant in cases:
                body["rule_a"] = _rule_a(ia)
                case = {"case_id": "%s::%s.%s#%s" % (tid, f["contract"], f["sig"], kind), "case_kind": kind[:2],
                        **({"variant": variant} if variant else {}),
                        "definition_id": f["definition_id"], "target": target,
                        "file": "norm_sources/%s/%s" % (man.get("id", tid), man.get("entry", os.path.basename(target))),
                        "contract": f["contract"], "function": f["name"], "sig": f["sig"], "tier": f["tier"],
                        "visibility": f["visibility"], "mutability": f["mutability"], **body,
                        "completeness": "full" if not [u for u in body["unfilled"] if not u.get("write_only")] else "partial",
                        "observe": {"exit": ["ret", "state"]},
                        **({"entry_condition_errors": ece} if ece is not None else {}),
                        "generator": {"version": (BP.VERSION if BOUNDARY else VERSION), "engine_commit": commit,
                                      "slot_fingerprint": MC._fingerprint(st.debug_slots),
                                      "source_sha256": (man.get("sha256") or {})}}
                # (I-75) 생성자를 건너뛰면 배포 코드의 immutable 은 케이스가 준 값만 갖는다 — 값이 소스로 정해지는 immutable 중 입력 칸(state 줄)이
                #   아닌 것을 `immutable_fixed` 로 싣는다(IQDebug 입력 아님: 상수식은 엔진 constant, self 는 칸이 생기면 state 줄로 간다)
                _in_state = {r.get("path") for r in case.get("state") or []}
                _fx = [dict(x) for x in imm_fixed if x["name"] not in _in_state]
                if _fx:
                    case["immutable_fixed"] = _fx
                bsum = SP.annotate_case(case)
                case["baseline"] = {"storage_resolved": bsum["resolved"], "immutable_code_refs": bsum["immutable"],
                                    "immutable_harness": bsum["immutable_harness"],
                                    "storage_unresolved": len(bsum["unresolved"]), "layout_error": bsum["error"],
                                    "externals_without_address": sum(1 for x in case["externals"]
                                                                     if not x.get("site_named") and x.get("value") is not None
                                                                     and not (x.get("call") or {}).get("receiver_address")),
                                    "ready": bsum["error"] is None and not bsum["unresolved"]}
                # 입력 형식 검사(27-0) — 엔진이 키 단위로 거부한 칸은 unfilled 로(그 칸은 IQDebug 에서 ⊤ 인 partial 과 같은 뜻).
                #   (2026-12-07) 엔진이 이 함수를 분석하지 못하거나(미지원 인라인 어셈블리 등 — 예외) 입력 거부가 아닌 오류 진단을 내도
                #   케이스는 버리지 않는다 — 도구 결과로 케이스를 거르지 않는다(27-14). 상태만 `engine_check` 에 남긴다.
                def _eval():
                    _e0 = _pc()
                    if os.environ.get("IQDEBUG_GEN_TEST_EVAL_SLEEP") and \
                            os.environ.get("IQDEBUG_GEN_TEST_EVAL_SLEEP_FN", f["name"]) == f["name"]:
                        # 회귀 테스트 전용(temp/test_gen_cap.py) — 이 함수의 evaluate 중에 시간 상한이 걸리게 한다
                        time.sleep(float(os.environ["IQDEBUG_GEN_TEST_EVAL_SLEEP"]))
                    try:
                        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                            return s.evaluate(for_engine(case["iqdebug"]), contract=f["contract"], func=f["name"])
                    finally:
                        tm.setdefault("evaluate", []).append(round(_pc() - _e0, 3))
                def _finish(case):
                    """엔진 확인 결과(case['engine_check'])로 completeness·사유·빈칸 표시를 정하고 (crow, valid) 를 돌려준다."""
                    # (2026-12-10) 엔진이 evaluate 에서 예외로 멈춘 케이스는 슬롯 집합이 엔진이 실제로 읽는 칸을 다 말해 준다는 근거가 없다
                    #   (예: 인라인 어셈블리 `x.slot := …` 로 고른 칸) — full/partial 판정 대상이 아니다(DECISIONS 27-17).
                    # (2026-12-11, DECISIONS 27-20) storage 참조 파라미터를 받는 라이브러리 함수는 가리키는 위치가 정해지지 않은
                    #   호출자의 storage 라 실행 전 상태가 입력만으로 정해지지 않는다 — 도구가 호출 문맥 없는 storage 참조를
                    #   모델링하지 않으므로 unsupported. 판정은 엔진 결과가 아니라 정본 태그(타입 AST)로 한다(27-14 와 충돌 없음).
                    #   재현: count_library_storage_param.py (110 함수).
                    st_ = case["engine_check"]["status"]
                    # (2026-12-12, DECISIONS 27-41) 폐포(엔진 footprint)에 해석기가 거부할 Yul 이 있으면 B0 경로가 닿지 않아도 unsupported(yul)
                    yul_static = BOUNDARY and bool(ys_engine)
                    # (2026-12-12 사용자 결정, DECISIONS 27-46 — C8 대체) 폐포에 ETH 를 보내는 코드가 있으면 unsupported(eth_transfer) — B0 경로와 무관.
                    #   우선순위 library_storage_param > yul > eth_transfer > engine_error, 겹치는 사유는 unsupported_reasons 목록에 모두
                    eth = BOUNDARY and walk is not None and bool(walk.value_transfers)
                    reasons = unsupported_reasons(f, st_, yul_static, eth, sparam)
                    unsup = reasons[0] if reasons else None
                    _counted = [u for u in case["unfilled"] if not u.get("write_only")]   # (27-40 (라)) 쓰기 전용 행은 세지 않는다
                    case["completeness"] = ("unsupported" if unsup else "full" if not _counted else "partial")
                    if yul_static:
                        case["yul_static"] = sorted({(x["kind"], x["what"], x["fn"]) for x in ys_engine})
                    if reasons:
                        case["unsupported_reasons"] = reasons
                    if eth:
                        case["eth_transfer"] = sorted({(x["kind"], x["text"]) for x in walk.value_transfers})
                    if unsup:
                        case["unsupported_reason"] = unsup
                        # (d2-a.10) detail 은 고른 사유에 딸린 값 — 사유가 yul 일 때만 그 kind. 사유가 겹치면(예: library_storage_param 이면서
                        #   엔진도 Yul 로 멈춤) Yul 종류는 engine_check.kind 에만 남는다(CASE_SCHEMA d2-a.10, VERIFY_I-2026-12-11-06 §2)
                        if unsup == "yul":
                            case["unsupported_detail"] = (case["engine_check"].get("kind") if st_ == "yul_unsupported"
                                                          else "static:" + ",".join(sorted({x["kind"] for x in ys_engine})))
                        elif unsup == "storage_param_unbound":
                            # (DECISIONS 27-72) 가리킬 곳이 없는 파라미터 이름 — 소스 구조 판정(엔진이 멈췄으면 그 params 와 같아야 한다)
                            case["unsupported_detail"] = ",".join(sparam or case["engine_check"].get("params") or [])
                        elif unsup == "skipped_call_storage_ref":
                            case["unsupported_detail"] = case["engine_check"].get("why")       # (DECISIONS 58) recursion · no_body · variable
                    MC.annotate_unfilled(case)                # (d2-a.6) 빈 칸마다 code·by(tool | generator)
                    valid = binvalid is None
                    if not valid:
                        case["invalid_reason"] = binvalid             # (27-33) 사유 없는 same_cell — 생성기 결함 신호
                    crow = {"case_id": case["case_id"], "kind": kind, "engine_check": case["engine_check"]["status"],
                            "entry_condition_errors": len(case.get("entry_condition_errors") or []),
                            "completeness": case["completeness"], "unsupported_reason": case.get("unsupported_reason"),
                            "unsupported_detail": case.get("unsupported_detail"),
                            "unfilled": len(case["unfilled"]),
                            "unfilled_tool": sum(1 for u in case["unfilled"] if u.get("by") == "tool"),
                            "unfilled_generator": sum(1 for u in case["unfilled"] if u.get("by") == "generator"),
                            "unfilled_unknown": sum(1 for u in case["unfilled"] if u.get("by") is None),
                            "baseline_ready": case["baseline"]["ready"],
                            "evaluate_s": round(sum(tm.get("evaluate") or []), 3),
                            **({"criterion_b_violations": len(case["range"].get("criterion_b", {}).get("violations") or []),
                                "early_return": case["base_point"]["early_return"],
                                "base_conflicts": len(case["base_point"]["conflicts"]),
                                "invalid_reason": case.get("invalid_reason")} if BOUNDARY else {})}
                    return crow, valid
                fname = str(MC._case_file(tid, f).with_suffix("")).replace("\\", "/") + "__%s.json" % kind
                # (2026-12-12 사용자 결정, DECISIONS 27-47) 생성 중 시간·메모리 상한에 걸려도 케이스를 버리지 않는다. B0 값은 evaluate 전에
                #   정적으로 다 정해지므로(base_point·빈칸 행) evaluate 앞에서 그 케이스를 "pending" 으로 먼저 내보낸다. 이 함수가 상한에 걸리면
                #   부모(main)가 pending 케이스에 generation_cap 표시를 붙여 쓴다(엔진 입력 확인 — 키 거부 → 빈칸 — 을 거치지 않은 값).
                pend = copy.deepcopy(case)
                pend["engine_check"] = {"status": "pending"}
                pcrow, pvalid = _finish(pend)
                print(json.dumps({"pending": {"case": pend, "crow": pcrow, "valid": pvalid, "file": fname}}, ensure_ascii=False), flush=True)
                try:
                    ev = _eval()
                    errs = [d for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                    rej = [d for d in errs if getattr(d, "inputReason", None)]
                    other = [d for d in errs if not getattr(d, "inputReason", None)]
                    if rej and not other:
                        MC._drop_rejected(case, rej)
                        ev = _eval()
                        other = [d for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                    case["engine_check"] = ({"status": "ok", "rejected_to_unfilled": len(rej)} if not other else
                                            {"status": "diagnostic_error", "first": str(other[0].message)[:200]})
                except Exception as e:                                    # noqa: BLE001
                    # (2026-12-11, DECISIONS 27-21) 엔진이 정해 둔 Yul 미지원으로 멈춘 것은 엔진 실패가 아니다 — 예외 타입으로 가른다
                    yu = _yul_unsupported(e)
                    sr = _skipped_ref(e) if yu is None else None      # (DECISIONS 58) 들어가지 않는 호출이 돌려준 storage 참조
                    su = _storage_param_unbound(e) if yu is None and sr is None else None   # (DECISIONS 27-72)
                    case["engine_check"] = ({"status": "yul_unsupported", "kind": yu.kind, "first": F.short_exc(e)[:200]}
                                            if yu is not None else
                                            {"status": "storage_param_unbound", "params": list(getattr(su, "params", None) or []),
                                             "first": F.short_exc(e)[:200]}
                                            if su is not None else
                                            {"status": "skipped_call_storage_ref", "why": sr.why, "first": F.short_exc(e)[:200]}
                                            if sr is not None else
                                            {"status": "engine_error", "first": F.short_exc(e)[:200]})
                crow, valid = _finish(case)
                print(json.dumps({"case": case, "crow": crow, "valid": valid, "file": fname}, ensure_ascii=False), flush=True)
            row["stage"] = "ok"
            print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
        except Exception as e:                                            # noqa: BLE001
            row["reason"] = F.short_exc(e)
            print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
    return 0


# (2026-12-12 사용자 결정 "생성 상한은 넉넉히", 값은 구현 세션 — DECISIONS 27-48) 생성 상한은 측정 상한(C-20, 30/60 s)과 따로 둔다.
#   함수 상한 1200 s: B0 생성은 함수당 evaluate 1 회(입력 거부가 있으면 1 회 더, 최대 2 회). 관측 최대 함수 ve.merge 의 evaluate 는
#     265–325 s(I-64·I-66) → 2 회 + 분석 약 660 s 의 약 1.8 배. 환경변수 IQDEBUG_GEN_FUNC_TIMEOUT 가 있으면 그 값.
#   타깃 회차 상한 1800 s: 함수 상한 + 600 s — 함수 감시가 먼저 걸리게. 회차 상한에 걸려도 그때 돌던 함수만 target_timeout 으로
#     표시하고 남은 함수로 다시 돈다(27-47) — 회차 상한은 함수 수와 무관하다. 회차 수 상한 200(타깃당 선정 함수 최대 44, 회차마다
#     함수 하나 이상 끝나거나 표시된다).
GEN_FUNC_TIMEOUT_S = 1200
GEN_TARGET_TIMEOUT_S = 1800
GEN_MAX_ROUNDS = 200


def run_one(target, timeout, commit, irel, defs):
    """타깃 하나 = 하위 프로세스. 함수 하나가 메모리·시간 상한을 넘으면 그 함수만 빼고 이어 간다(make_cases.run_one 과 같은 정책)."""
    args = [PY, __file__, "--worker", target, "--commit", commit] + (["--irel"] if irel else [])
    items, done, status = [], set(), 0
    for _round in range(GEN_MAX_ROUNDS):
        before, started = len(done), None
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "IQDEBUG_GEN_SKIP": "\x1f".join(sorted(done)),
               "IQDEBUG_GEN_DEFS": "\x1f".join(sorted(defs or ()))}
        try:
            p = subprocess.run(args, capture_output=True, timeout=timeout, cwd=str(F.REPO), env=env)
            out, status = p.stdout.decode("utf-8", "replace"), p.returncode
        except subprocess.TimeoutExpired as e:
            out, status = (e.stdout or b"").decode("utf-8", "replace"), "timeout"
        cap = None
        for line in out.splitlines():
            if not line.startswith("{"):
                continue
            try:
                it = json.loads(line)
            except json.JSONDecodeError:
                continue
            items.append(it)
            if "row" in it:
                done.add(it["row"]["definition_id"])
            if "start" in it:
                started = it["start"]
            cap = it.get("memory_cap") or it.get("func_timeout") or cap
        if status == "timeout" and cap is None:
            # (2026-12-12, DECISIONS 27-47) 타깃 상한 — 그때 돌던 함수(마지막 start 중 끝나지 않은 것)를 target_timeout 으로 적고 건너뛴 뒤
            #   남은 함수로 잇는다. 예전엔 진전이 없으면(첫 함수가 상한에 걸림) 여기서 멈춰 뒤 함수들이 시작도 못 해 케이스가 없었다.
            if started is not None and started["definition_id"] not in done:
                items.append({"target_timeout": {**started, "limit_s": timeout}})
                done.add(started["definition_id"])
                status = 0
                continue
            if len(done) > before:
                status = 0
                continue
            break
        if cap is None or not cap.get("definition_id"):
            break
        done.add(cap["definition_id"])
        status = 0
    return target, status, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker")
    ap.add_argument("--commit", default="unknown")
    ap.add_argument("--only")
    ap.add_argument("--ids", help="타깃 id(deps id) 목록 파일")
    ap.add_argument("--defs", help="definition_id 목록 파일(시범 표본) — 그 함수들만")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=GEN_TARGET_TIMEOUT_S, help="타깃 한 회차(하위 프로세스 한 번) 상한(초)")
    ap.add_argument("--irel", action="store_true", help="정수 관계 변형(CR) 켜기 — 시범 기준 27-15 (ㄷ)")
    ap.add_argument("--out", default=None, help="출력 폴더(기본 cases_v2). 범위를 좁힌 실행(--only·--ids·--defs·--every)은 반드시 명시")
    ap.add_argument("--boundary", action="store_true", help="경계 중심 정본 케이스(B0, DECISIONS 27-31·27-38) — 기본 출력 cases_b")
    ap.add_argument("--force-replace", action="store_true", help="성공 함수 수가 0 이거나 이전 판보다 줄어도 출력 폴더를 바꿔치기한다")
    a = ap.parse_args()
    if a.boundary:
        os.environ["IQDEBUG_GEN_MODE"] = "boundary"          # 하위 작업자(run_one 의 env)로 전해진다
        global BOUNDARY
        BOUNDARY = True
    # (27-48) 함수 상한 기본값 — 하위 작업자(run_one 의 env)는 이 환경변수로 make_cases.FUNC_TIMEOUT_S 를 읽는다
    os.environ.setdefault("IQDEBUG_GEN_FUNC_TIMEOUT", str(GEN_FUNC_TIMEOUT_S))
    MC.FUNC_TIMEOUT_S = int(os.environ["IQDEBUG_GEN_FUNC_TIMEOUT"])
    if a.worker:
        return worker(a.worker, a.commit, a.irel)
    # (d2-a.10, VERIFY_I-2026-12-11-07 위험 ①) 출력 폴더는 통째로 이번 실행 결과로 바뀐다 — 범위를 좁힌 실행이 기본 폴더를
    #   말없이 덮어쓰지 않도록, 범위를 좁혔으면 --out 을 명시해야 한다(파일럿도 `--out …/cases_v2` 를 적는다).
    scoped = bool(a.only or a.ids or a.defs or a.every != 1)
    if a.out is None and scoped:
        ap.error("범위를 좁힌 실행(--only·--ids·--defs·--every)은 --out 을 명시해야 한다 — 출력 폴더 전체가 이 실행 결과로 바뀐다")
    final = pathlib.Path(a.out or (OUT_B if BOUNDARY else OUT))
    _preflight()
    # (d2-a.10, 위험 ②) 임시 폴더에 다 쓴 뒤 끝까지 성공했을 때만 바꿔치기한다 — 중간에 멈추면 기존 폴더는 그대로이고,
    #   이전 판 파일이 남을 수도 없다(I-07 의 _remove_stale 를 대신한다).
    out = final.with_name(final.name + ".building")
    if out.exists():
        shutil.rmtree(out)
    files = F.selected_files()[::a.every]
    if a.only:
        files = [r for r in files if a.only.lower() in r["target"].lower()]
    if a.ids:
        want = {x.strip() for x in pathlib.Path(a.ids).read_text(encoding="utf-8").split() if x.strip()}
        tj = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
        files = [r for r in files if (tj.get(r["target"]) or {}).get("deps") in want]
    defs = None
    if a.defs:
        defs = {x.strip() for x in pathlib.Path(a.defs).read_text(encoding="utf-8").splitlines() if x.strip()}
        files = [r for r in files if any(f["definition_id"] in defs for f in r["functions"])]
    (out / "_validate").mkdir(parents=True, exist_ok=True)
    commit = MC._engine_commit()
    manifest, invalid, rows, crows = {}, {}, [], []
    case_defs = set()                           # 케이스(정상·_invalid·상한 표시 포함)가 있는 definition_id
    t0 = time.time()
    for n, r in enumerate(files, 1):            # 직렬(엔진 작업 — 병렬 금지)
        target, status, items = run_one(r["target"], a.timeout, commit, a.irel, defs)
        seen = set()
        caps = {it[k].get("definition_id"): (k, it[k]) for it in items for k in ("memory_cap", "func_timeout", "target_timeout") if k in it}
        # (2026-12-12 사용자 결정, DECISIONS 27-47) 상한에 걸린 함수도 케이스를 쓴다 — 최종 케이스가 없는 pending 케이스에
        #   generation_cap 표시를 붙여 최종 케이스로 바꾼다. 값은 evaluate 전에 정적으로 정한 그대로이고 엔진 입력 확인은 거치지 않았다.
        final_ids = {it["case"]["case_id"] for it in items if "case" in it}
        orphans = {it["pending"]["case"]["case_id"]: it["pending"] for it in items          # 재시도 회차마다 같은 pending 이 다시 나올 수 있다
                   if "pending" in it and it["pending"]["case"]["case_id"] not in final_ids}
        for pd in orphans.values():
            ck, cinfo = caps.get(pd["case"]["definition_id"]) or (("timeout" if status == "timeout" else "worker_error"), {})
            mark = {"kind": ck, "stage": cinfo.get("stage"), "limit": cinfo.get("limit_s") or cinfo.get("cap_mb")
                    or (a.timeout if ck == "timeout" else None), "measured": cinfo.get("sec") or cinfo.get("mb"),
                    "filled_by": "static_before_evaluate", "engine_checked": False}
            pd["case"]["engine_check"] = {"status": ck}
            pd["case"]["generation_cap"] = mark
            pd["crow"].update({"engine_check": ck, "generation_cap": ck, "evaluate_s": None})
            items.append({"case": pd["case"], "crow": pd["crow"], "valid": pd["valid"], "file": pd["file"]})
            final_ids.add(pd["case"]["case_id"])
        for it in items:
            if "row" in it:
                rows.append(it["row"])
                seen.add(it["row"]["definition_id"])
            if "case" in it:
                case_defs.add(it["case"]["definition_id"])
                crows.append(it["crow"])
                sub = out if it.get("valid", True) else out / "_invalid"
                p = sub / it["file"]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(it["case"], ensure_ascii=False, indent=1), encoding="utf-8")
                (manifest if it.get("valid", True) else invalid)[it["case"]["case_id"]] = it["file"]
        for f in [f for f in r["functions"] if f["selected"] and f["definition_id"] not in seen
                  and (defs is None or f["definition_id"] in defs)]:
            k = caps.get(f["definition_id"])
            rows.append({"target": target, "definition_id": f["definition_id"], "contract": f["contract"], "name": f["name"],
                         "sig": f["sig"], "tier": f["tier"],
                         "stage": k[0] if k else ("timeout" if status == "timeout" else "worker_crash")})
        if n % 25 == 0 or n == len(files):
            print("  %d/%d (%.0fs)" % (n, len(files), time.time() - t0), flush=True)
    (out / "_validate" / "rows.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    (out / "_validate" / "cases.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in crows), encoding="utf-8")
    C = collections.Counter
    ok = [x for x in rows if x["stage"] == "ok"]
    summary = {"generator": (BP.VERSION if BOUNDARY else VERSION), "mode": ("boundary" if BOUNDARY else "c0c2c3"), "engine_commit": commit, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "scope": a.only or (os.path.basename(a.defs) if a.defs else None) or (os.path.basename(a.ids) if a.ids else None) or "every %d" % a.every, "irel": a.irel,
               "functions": len(rows), "stage": dict(C(x["stage"] for x in rows)),
               # (I-64) 함수 시간 상한·타깃 상한도 판 기록에 남긴다(상한을 바꾸면 생성기 설정 변경)
               "func_timeout_s": MC.FUNC_TIMEOUT_S, "target_timeout_s": a.timeout,
               "cases": len(manifest), "invalid_cases": len(invalid), "kinds": dict(C(c["kind"][:2] for c in crows)),
               "cases_per_function": dict(C(len(x.get("kinds") or []) for x in ok)),
               "with_direct_comparison": sum(1 for x in ok if x.get("direct")),
               "ast_not_found": sum(1 for x in ok if x.get("ast") != "ok"),
               "slot_check_ast_only": sum(1 for x in ok if (x.get("slot_check") or {}).get("ast_only")),
               "const_diff_functions": sum(1 for x in ok if x.get("const_diff")),
               "completeness": dict(C(c["completeness"] for c in crows)),
               "unsupported_reason": dict(C(c.get("unsupported_reason") for c in crows if c["completeness"] == "unsupported")),
               "unsupported_yul_detail": dict(C(c.get("unsupported_detail") for c in crows if c.get("unsupported_reason") == "yul")),
               "engine_check": dict(C(c["engine_check"] for c in crows)),
               # (B-518) 엔진 조건 모으기 실패 기록이 있는 케이스 수와 기록 합
               "entry_condition_errors": {"cases_with": sum(1 for c in crows if c.get("entry_condition_errors")),
                                          "total": sum(c.get("entry_condition_errors") or 0 for c in crows)},
               "unfilled_by": {"tool": sum(c.get("unfilled_tool", 0) for c in crows),
                               "generator": sum(c.get("unfilled_generator", 0) for c in crows),
                               "unknown": sum(c.get("unfilled_unknown", 0) for c in crows)}}
    # (2026-12-12 사용자 결정, 시간 지표 취합) 함수별 evaluate 시간의 꼬리 지표 — 원시값은 _validate/rows.jsonl 의 time_s.
    #   시간 상한을 넘은 함수(func_timeout·timeout)는 값이 없으므로 "상한 이상" 수로 따로 센다.
    ev = sorted(sum((x.get("time_s") or {}).get("evaluate") or []) for x in rows if (x.get("time_s") or {}).get("evaluate"))
    summary["evaluate_time_s"] = {"n": len(ev), "max": ev[-1] if ev else None,
                                  "p50": ev[(len(ev) - 1) // 2] if ev else None,
                                  "p90": ev[min(len(ev) - 1, int(0.9 * len(ev)))] if ev else None,
                                  "mean": round(sum(ev) / len(ev), 3) if ev else None,
                                  "over_60s": sum(1 for v in ev if v > 60),
                                  "at_or_over_limit": sum(1 for x in rows if x["stage"] in ("func_timeout", "target_timeout", "timeout"))}
    # (2026-12-12 사용자 결정, DECISIONS 27-47) 상한 표시 케이스 수(값의 질이 다를 수 있어 따로 센다)와 케이스 없는 함수 수(0 이어야 한다 —
    #   0 이 아니면 생성기 결함, 묶음 멈춤 규칙의 "새 결함 유형")
    summary["generation_cap_cases"] = dict(C(c["generation_cap"] for c in crows if c.get("generation_cap")))
    # (VERIFY_I-2026-12-12-66 §2(1)) 상한 표시 케이스의 completeness 는 엔진 입력 확인(키 거부 → 빈칸)을 거치지 않은 정적 판정이다 —
    #   판정 점검·논문 집계에서 섞이지 않게 따로 센다. `completeness` 는 예전대로 전체.
    summary["completeness_engine_checked"] = dict(C(c["completeness"] for c in crows if not c.get("generation_cap")))
    summary["completeness_generation_cap"] = dict(C(c["completeness"] for c in crows if c.get("generation_cap")))
    summary["functions_without_case"] = sorted(x["definition_id"] for x in rows if x["definition_id"] not in case_defs)
    (out / "manifest.json").write_text(json.dumps({"summary": summary, "cases": manifest, "invalid": invalid},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    refuse = _swap_guard(final, rows, summary)
    if refuse and not a.force_replace:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        print("바꿔치기를 멈췄다: %s — 새 결과는 %s 에만 있다(덮으려면 --force-replace)" % (refuse, out), flush=True)
        return 2
    _swap_in(out, final)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("출력: %s (이전 폴더는 이번 결과로 통째로 바뀌었다 — `_export` 는 export_cases_csv.py 로 다시 만든다)" % final, flush=True)
    return 0


def _preflight():
    """(2026-12-11, LOG_impl I-15) 생성 전에 solc·의존성 빌드가 실제로 보이는지 확인한다. 워커는 저장소 루트(cwd=F.REPO)에서
    돌므로 상대경로 IQDEBUG_SOLC_DIR 은 이 프로세스의 cwd 기준 절대경로로 바꿔 넘긴다 — 예전엔 `evaluation/Dataset` 에서
    `../solc` 로 돌리면 워커가 solc 를 못 찾아 100 함수가 전부 structure 실패(0 케이스)했다."""
    env = os.environ.get("IQDEBUG_SOLC_DIR")
    if env and not os.path.isabs(env):
        os.environ["IQDEBUG_SOLC_DIR"] = os.path.abspath(env)
    sys.path.insert(0, str(F.REPO))
    import solc_gate
    if not solc_gate.installed():
        sys.exit("사전 점검 실패: solc 가 없다 — IQDEBUG_SOLC_DIR=%s" % solc_gate._solc_dir())
    if not (F.DEPS / "targets.json").exists():
        sys.exit("사전 점검 실패: 의존성 빌드가 없다 — %s (build_deps.py 로 만든다)" % (F.DEPS / "targets.json"))


def _swap_guard(final, rows, summary):
    """(2026-12-11, LOG_impl I-15) 끝까지 돌았어도 결과가 망가졌으면 기존 판을 덮지 않는다. 이유 문자열 | None.
    성공(stage ok) 함수가 0 이면(함수가 하나도 안 맞은 경우 포함) 멈춘다. 이전 판과 범위(scope·irel)가 다르면 성공 수를 비교할 수
    없으므로 멈춘다(다른 범위로 바꾸려면 --force-replace). 같은 범위면 이전 판보다 성공 함수가 줄었을 때 멈춘다.
    (VERIFY_I-2026-12-11-15: rows 가 비거나 scope 이름이 다르면 예전 판정이 통과시켜 0 함수 결과가 파일럿을 덮을 수 있었다)"""
    ok = sum(1 for x in rows if x.get("stage") == "ok")
    if ok == 0:
        return "성공 함수 0 / %d" % len(rows)
    if not final.exists():
        return None                     # 이전 판이 없다(처음 만드는 폴더)
    try:
        prev = json.loads((final / "manifest.json").read_text(encoding="utf-8"))["summary"]
    except (OSError, ValueError, KeyError, TypeError) as ex:
        # (VERIFY_I-2026-12-11-17) 폴더는 있는데 manifest 를 못 읽으면 정상이 아니다 — "이전 판 없음" 으로 보고 덮지 않는다
        return "출력 폴더는 있는데 이전 manifest 를 읽지 못했다(%s: %s)" % (type(ex).__name__, str(ex)[:80])
    if prev.get("scope") != summary.get("scope") or prev.get("irel") != summary.get("irel"):
        return "이전 판과 범위가 다르다: scope %r·irel %r → %r·%r" % (prev.get("scope"), prev.get("irel"),
                                                                  summary.get("scope"), summary.get("irel"))
    pok = (prev.get("stage") or {}).get("ok", 0)
    if ok < pok:
        return "성공 함수가 이전 판(%s)보다 줄었다: %d → %d" % (prev.get("generator"), pok, ok)
    return None


def _swap_in(building, final):
    """(d2-a.10) 끝까지 쓴 임시 폴더를 출력 폴더와 바꿔치기한다. manifest 의 cases·invalid 가 이 판의 유일한 정본 목록이고
    (d2-a.9 파일럿에 d2-a.8 CR 14 개가 남아 baseline 이 196 케이스를 실행한 사례, LOG_impl I-07), 폴더 안 파일 집합이 곧 그 목록이 된다.
    이전 폴더의 `_export`(파생물)도 함께 사라진다 — 이번 판 케이스로 다시 만들어야 하므로."""
    old = final.with_name(final.name + ".old")
    if old.exists():
        shutil.rmtree(old)
    if final.exists():
        final.rename(old)
    try:
        building.rename(final)
    except OSError:
        # (VERIFY_I-2026-12-11-10 §8) 새 폴더를 못 옮기면(Windows 에서 다른 프로세스가 파일을 연 경우 등) 이전 폴더를 되돌린다 —
        #   출력 폴더가 아예 없는 상태로 남지 않게. 새 결과는 `<out>.building` 에 그대로 있다.
        if old.exists() and not final.exists():
            old.rename(final)
        raise
    if old.exists():
        shutil.rmtree(old)


if __name__ == "__main__":
    sys.exit(main())
