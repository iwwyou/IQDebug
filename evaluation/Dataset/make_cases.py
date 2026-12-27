# -*- coding: utf-8 -*-
"""D1 입력 생성기 — 선정 함수마다 정본 케이스(Canonical Case) 하나 (2026-12-01).

형식·값 규칙은 `CASE_SCHEMA.md`. 채우는 상태 = IQDebug 가 도출한 디버깅 슬롯, 전부 구체값(범위 폭 0).
`--validate` 면 생성한 IQDebug 입력으로 evaluate 를 돌려 생성 품질(입력 거부·정상 출구 도달)을 기록하고,
입력이 거부된 케이스는 유효 케이스에서 뺀다(`_invalid/`) — 실험 결과가 아니라 생성 품질 검사다.

  .venv/Scripts/python.exe evaluation/Dataset/make_cases.py --validate                (직렬 — 병렬 금지, 메모리)
  .venv/Scripts/python.exe evaluation/Dataset/make_cases.py --only Vault --jobs 1 --validate
  .venv/Scripts/python.exe evaluation/Dataset/make_cases.py --every 5 --validate      (표본: 5 번째 파일마다)

격리·세션 정책은 `f0_measure.py` 와 같다(타깃 파일 하나 = 하위 프로세스 하나, 함수마다 새 세션).
d1-a.2 (2026-12-01, 외부 검토 라운드 10 반영): 값 → 경로 두 단계, 주소 id 가 엔진 예약값(0·1=this·100·101)과 겹치지 않게,
mapping 한 개에 한 방식, 범위용 index 출처(`index_sources`), 입력 거부 케이스 분리, 빠진 함수 보충, overload 확인, 메타데이터.
d1-c.1 (2026-12-02, P1-4 — INPUT_KEY_MODEL_DESIGN §3.1·§3.4·§15): 인덱스 변수(규칙 A, `index_vars_info()`)는 폭 0 — `range.vars` 에서 뺀다
(mapping 키의 `reinstantiate` 는 생기지 않는다 — 배열 index 는 규칙 A 대상이 아니라 남을 수 있다). 규칙 A 분석이 unknown 인 함수는 범위 실험에서 뺀다(`range.excluded`).
별칭 주소 id = hex 의 정수값(엔진 리터럴 주소 id 와 같은 체계). bytesN 값(16진수, 엔진 입력 `{"t":"bytes"}`).
storage 경로마다 baseline 용 실제 슬롯(`storage_paths.py` — solc storageLayout + keccak)을 계산해 붙이고, 못 하면 케이스에 표시한다.
d1-c.2 (2026-12-02): 키에 내부 함수 호출이 있는 mapping 슬롯은 엔진의 진입 시점 동등 키(`entryKey` — `userInfo[_msgSender()]` →
`userInfo[msg.sender]`, Analyzer/EntryEquiv)로 채운다. 동등 키가 쓰는 이름이 모두 이 케이스의 슬롯일 때만.
d1-c.3 (2026-12-03, baseline 세션 요청): 형변환 키(`bytes32(tokenId)`·`uint160(a)`)·`address(this)` 를 구체 키로 푼다(`path_expr` 감소),
CG2 외부 반환에 호출 정보(`call` — 수신자·수신자 주소 별칭·함수·selector 들), immutable 줄에 배포 코드 위치(`immutable.code_refs`).
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import time

DS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(DS))
import f0_measure as F                                   # noqa: E402  데이터셋 접근·세션 준비 재사용
import storage_paths as SP                                # noqa: E402  (d1-c.1) baseline 용 storage 위치
import z3_plan as ZP                                      # noqa: E402  (d1-c.7) 진입 조건 함께 풀기 — DECISIONS B-27-10
from engine_api import _parse_label                       # noqa: E402
from engine_values import case_key, for_engine            # noqa: E402

VERSION = "d1-c.7-pre"
# (2026-12-05, d1-c.7) if 갈래를 "revert 갈래" 로 볼 기준 — must = 그 갈래의 모든 길이 revert(엔진 `*_reverts`), may = 어떤 길이 revert
#   (`*_may_revert`, d1-c.6 까지의 동작). 비교 실행용으로만 may 를 남긴다. 하위 프로세스에는 환경변수로 넘긴다.
BRANCH_REVERT = os.environ.get("IQDEBUG_GEN_BRANCH_REVERT", "must")
OUT = DS / "cases"
PY = sys.executable

ARRAY_LEN = 3                 # 동적 배열 원소 수(길이) — 처음·중간·끝이 모두 있게(2026-12-01 사용자 제안, 예전 2)
STATIC_MAX = 8                # 정적 배열에서 채우는 원소 수 상한
# 엔진이 이미 쓰는 기호 주소 id: 0 = address(0)·block.coinbase, 1 = address(this), 100 = tx.origin 기본, 101 = msg.sender 기본
SELF_ID = 1
# (2026-12-03, d1-c.4) msg.sender·tx.origin 별칭 `sender` 의 id = 그 hex 의 정수값(예전 예약 id 101) — 엔진이 주소 → 정수 형변환을
#   id 값으로 하므로(`uint160(msg.sender)`), baseline 의 실제 주소와 같은 값이 되게 한다.
SENDER_ID = int("0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", 16)
ALIAS_HEX_BASE = 0x10000          # 별칭 aN = 0x10000 + N (id = hex 값, d1-c.1)
SENDER_HEX = "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266"
CONTEXT = {"block.timestamp": 1700000000, "block.number": 18000000, "block.chainid": 1, "msg.value": 0,
           "block.basefee": 1, "block.gaslimit": 30000000, "block.difficulty": 1, "block.prevrandao": 1,
           "tx.gasprice": 1, "block.blobbasefee": 1}
_SENDER_GLOBALS = {"msg.sender", "tx.origin"}
_IDENT = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
_RESOLVE_OK = {"unique", "param_types", "arity"}


def _case_file(tid, f):
    h = hashlib.sha1(f["sig"].encode("utf-8")).hexdigest()[:8]
    return pathlib.Path(tid) / ("%s.%s__%s.json" % (f["contract"], f["name"], h))


def _int_max(slot):
    bits = slot.bits or 256
    return (1 << (bits - 1)) - 1 if slot.signed else (1 << bits) - 1


def _engine_commit():
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, cwd=str(F.REPO), timeout=10)
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "Interpreter", "Domain", "Analyzer", "Utils",
                                "engine_api.py"], capture_output=True, cwd=str(F.REPO), timeout=10)
        return out.stdout.decode().strip() + ("+dirty" if dirty.stdout.strip() else "")
    except Exception:                                    # noqa: BLE001
        return "unknown"


_NEG = {"==": "!=", "!=": "==", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}
_FLIP = {"==": "==", "!=": "!=", "<": ">", "<=": ">=", ">": "<", ">=": "<="}
_ADDR_GLOBALS = {"msg.sender", "tx.origin"}
_ZERO_ADDR = re.compile(r"^address\(\s*0(x0+)?\s*\)$")


def _const_int(text):
    """정수 상수식 라벨 → 값(리터럴·`1e18`·`10 ** 18`·괄호·사칙). 아니면 None. 솔버 없이 AST 로만."""
    import ast
    t = (text or "").replace("_", "").strip()
    if not t or not re.fullmatch(r"[0-9a-fA-FxXeE\s()+\-*/%]+", t):
        return None
    t = re.sub(r"\b(\d+)[eE](\d+)\b", r"(\1*10**\2)", t)
    try:
        node = ast.parse(t, mode="eval")
    except SyntaxError:
        return None

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return n.value
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if a is None or b is None:
                return None
            if isinstance(n.op, ast.Add): return a + b
            if isinstance(n.op, ast.Sub): return a - b
            if isinstance(n.op, ast.Mult): return a * b
            if isinstance(n.op, ast.Pow): return a ** b if b < 512 else None
            if isinstance(n.op, (ast.FloorDiv, ast.Div)): return a // b if b else None
            if isinstance(n.op, ast.Mod): return a % b if b else None
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            v = ev(n.operand)
            return -v if v is not None else None
        return None
    return ev(node)


def _center(op, c):
    """`x op c` 가 참이 되는, 경계에 붙은 값(폭 0 의 값이자 범위 중심 — 폭을 넓히면 경계를 걸친다)."""
    return {"<": c - 1, "<=": c, ">": c + 1, ">=": c, "==": c, "!=": c + 1}[op]


class BoundaryPlan:
    """(d1-b) 경계값 분석 — 엔진이 모은 조건식 원자(`EngineSession.entry_conditions`, 타깃 진입 이름)로 슬롯 값을 정한다.
    솔버 없이: 정수 슬롯 vs 상수(구간 제약 누적 + 경계 중심), 정수 슬롯 vs 슬롯(관계), 주소 `==`(같은 별칭), bool 조건.
    순서: modifier → require/assert → if·루프. if 경계는 누적된 require 구간 안일 때만 쓴다(검토 라운드 10 Q1).
    맞출 수 없는 조건(지역변수·`||`·해시·외부 반환이 낀 식)은 unresolved, 서로 맞지 않는 제약은 conflicts 로 남긴다."""

    def __init__(self, conds, slots, next_int):
        self.by_key = {s.key: s for s in slots}
        self.ints, self.bools, self.info = {}, {}, {}
        self.parent, self.zero = {}, set()
        self.iv, self.cand_if, self.neq, self.req_info = {}, {}, {}, {}
        self.unresolved, self.conflicts = [], []
        self.relations = []
        # (2026-12-05, d1-c.7 — DECISIONS B-27-10) 문맥 전역(block.timestamp·msg.value …)은 값이 고정이다(`Builder.value_for` 가 CONTEXT 를
        #   쓴다). 예전엔 `block.timestamp <= expiry` 에서 expiry 에 대체값 10 을 주고 block.timestamp 를 10 에 맞췄는데 실제 입력은
        #   1700000000 이라 조건을 어겼다(첫 실패 resolved_violated 23 개). 이제 처음부터 정한 값으로 두어 관계식이 반대쪽을 맞춘다.
        self.fixed = set()
        for s in slots:
            if s.kind == "GlobalVar" and s.key in CONTEXT and s.valueKind == "interval":
                self.ints[s.key] = CONTEXT[s.key]
                self.fixed.add(s.key)
        if conds:
            self._run(conds, next_int)

    # 주소 union-find
    def find(self, k):
        while self.parent.get(k, k) != k:
            k = self.parent[k]
        return k

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            # msg.sender 쪽을 대표로 — 그 묶음은 sender 별칭
            if rb in _ADDR_GLOBALS:
                ra, rb = rb, ra
            self.parent[rb] = ra

    def _kind(self, label):
        if label in _ADDR_GLOBALS:
            return "address"
        if label is not None and _ZERO_ADDR.match(label.replace(" ", "")):
            return "zero"
        s = self.by_key.get(label)
        if s is not None:
            return s.valueKind
        return "const" if _const_int(label) is not None else None

    def _range(self, key):
        s = self.by_key[key]
        bits = s.bits or 256
        return ((-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if s.signed else (0, (1 << bits) - 1))

    def _narrow(self, key, op, c):
        lo, hi = self.iv.get(key) or self._range(key)
        if op == "<": hi = min(hi, c - 1)
        elif op == "<=": hi = min(hi, c)
        elif op == ">": lo = max(lo, c + 1)
        elif op == ">=": lo = max(lo, c)
        elif op == "==": lo, hi = max(lo, c), min(hi, c)
        self.iv[key] = (lo, hi)

    def _run(self, conds, next_int):
        """require = 제약(구간·피할 값)만, if 의 revert 갈래 = 그 갈래를 피하는 제약, 그 밖의 if·루프 = 경계 중심 후보(d1-b.2)."""
        rank = {"require": 0, "assert": 0}
        conds = sorted(conds, key=lambda c: (0 if c.get("modifier") else 1, rank.get(c.get("kind"), 1), c.get("order", 0)))
        flipped = set()                          # 거짓으로 만들 조건(참 갈래가 revert) — && 원자 중 하나만 뒤집는다
        for c in conds:
            kind = c.get("kind")
            is_req = kind in ("require", "assert")
            if kind in ("if", "else if", "else_if"):
                sfx = "_reverts" if BRANCH_REVERT == "must" else "_may_revert"
                c = {**c, "true_reverts": c.get("true" + sfx), "false_reverts": c.get("false" + sfx)}
                if c.get("true_reverts") and not c.get("false_reverts"):
                    if c.get("order") in flipped:
                        continue                 # 같은 조건의 다른 원자 — 하나만 거짓이면 충분하다
                    c = {**c, "neg": not c.get("neg")}
                    is_req = True
                    flipped.add(c.get("order"))
                elif c.get("false_reverts") and not c.get("true_reverts"):
                    is_req = True
            if not c.get("resolved"):
                self.unresolved.append(c.get("text"))
                continue
            op, L, R = c.get("op"), c.get("left"), c.get("right")
            if op == "bool":
                if self._kind(L) == "bool":
                    self.bools.setdefault(L, not c.get("neg"))
                else:
                    self.unresolved.append(c.get("text"))
                continue
            if c.get("neg"):
                op = _NEG[op]
            kl, kr = self._kind(L), self._kind(R)
            if kl == "const" and kr == "interval":
                L, R, kl, kr, op = R, L, kr, kl, _FLIP[op]
            if kl == "interval" and kr == "const":
                v = _const_int(R)
                if is_req:
                    self._narrow(L, op, v)
                    if op == "!=":
                        self.neq.setdefault(L, set()).add(v)
                    self.req_info.setdefault(L, c)
                else:
                    self.cand_if.setdefault(L, (_center(op, v), c))
            elif kl == "interval" and kr == "interval":
                self.relations.append((L, op, R, c, is_req))
            elif kl in ("address", "zero") and kr in ("address", "zero"):
                if op == "==":
                    if kl == "zero" and kr == "address":
                        self.zero.add(R)
                    elif kr == "zero" and kl == "address":
                        self.zero.add(L)
                    elif kl == "address" and kr == "address":
                        self.union(L, R)
                # `!=` — 기본(서로 다른 주소)이 이미 참이다
            else:
                self.unresolved.append(c.get("text"))
        # 정수 중심 = if·루프 경계(require 구간 안일 때만). require 만 있는 슬롯은 대체값을 구간·피할 값으로 맞춘다(clamp)
        for key in set(self.cand_if) | set(self.iv):
            lo, hi = self.iv.get(key) or self._range(key)
            if lo > hi:
                self.conflicts.append({"slot": key, "reason": "require 제약이 서로 맞지 않는다"})
                continue
            if key in self.fixed:
                if not lo <= self.ints[key] <= hi or self.ints[key] in self.neq.get(key, ()):
                    self.conflicts.append({"slot": key, "reason": "고정 문맥값 %d 이 require 제약을 어긴다" % self.ints[key]})
                continue
            if key in self.cand_if and lo <= self.cand_if[key][0] <= hi and self.cand_if[key][0] not in self.neq.get(key, ()):
                v, c = self.cand_if[key]
                self.ints[key] = v
                self.info[key] = {"from": c.get("text"), "kind": c.get("kind"), "fn": c.get("fn")}
        # 두 정수 슬롯의 관계 — 한쪽을 정하고 다른 쪽을 경계에 맞춘다(require 먼저)
        for L, op, R, c, is_req in sorted(self.relations, key=lambda x: not x[4]):
            if L not in self.ints and R not in self.ints:
                self.ints[R] = self.clamp(R, next_int(self.by_key[R]))
            if R in self.ints and L not in self.ints:
                v = _center(op, self.ints[R])
                lo, hi = self.iv.get(L) or self._range(L)
                if lo <= v <= hi:
                    self.ints[L] = v
                    self.info[L] = {"from": c.get("text"), "kind": c.get("kind"), "fn": c.get("fn"), "relation": R}
                else:
                    self.conflicts.append({"slot": L, "reason": "관계 `%s` 를 타입·제약 안에서 맞출 수 없다" % c.get("text")})
            elif L in self.ints and R not in self.ints:
                v = _center(_FLIP[op], self.ints[L])
                lo, hi = self.iv.get(R) or self._range(R)
                if lo <= v <= hi:
                    self.ints[R] = v
                    self.info[R] = {"from": c.get("text"), "kind": c.get("kind"), "fn": c.get("fn"), "relation": L}
                else:
                    self.conflicts.append({"slot": R, "reason": "관계 `%s` 를 타입·제약 안에서 맞출 수 없다" % c.get("text")})
            else:
                a, b = self.ints[L], self.ints[R]
                ok = {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "==": a == b, "!=": a != b}[op]
                if not ok and is_req:
                    self.conflicts.append({"slot": L, "reason": "이미 정한 값이 require `%s` 를 어긴다" % c.get("text")})

    def clamp(self, key, v):
        """require 제약(구간·피할 값) 안으로 — 대체값이 이미 만족하면 그대로(require 를 경계 중심으로 쓰지 않는다, d1-b.2)."""
        if key not in self.iv and key not in self.neq:
            return v
        lo, hi = self.iv.get(key) or self._range(key)
        if lo > hi:
            return v
        w = min(max(v, lo), hi)
        avoid = self.neq.get(key, set())
        while w in avoid and w < hi:
            w += 1
        while w in avoid and w > lo:
            w -= 1
        if w != v and key not in self.info and key in self.req_info:
            self.info[key] = {"from": self.req_info[key].get("text"), "kind": self.req_info[key].get("kind"),
                              "fn": self.req_info[key].get("fn"), "clamped": True}
        return w

    def summary(self):
        groups = collections.defaultdict(list)
        for k in list(self.parent):
            groups[self.find(k)].append(k)
        for k, members in list(groups.items()):
            if k not in members:
                members.append(k)
        return {"centers": self.info, "address_groups": [sorted(m) for m in groups.values() if len(m) > 1],
                "zero_addresses": sorted(self.zero), "bools": self.bools,
                "unresolved": sorted({u for u in self.unresolved if u}), "conflicts": self.conflicts}


class Builder:
    """한 함수의 슬롯 → 케이스. 값 규칙은 CASE_SCHEMA.md §4.
    1 단계(`assign`)에서 슬롯마다 값을 정하고, 2 단계(`emit`)에서 그 값으로 baseline 경로를 해석한다(검토 라운드 10 — 순서 의존 제거)."""

    def __init__(self, f, slots, elem_slot=None, conditions=None, index_kind=None, rule_a_unknown=None, constants=None,
                 ireturn_varying=None, contract_calls=None, iface_args=None, recv_resolved=None, recv_written=None,
                 env_reads=None, value_transfers=None, write_paths=None, key_resolved=None, presets=None, array_len=None,
                 self_immutables=None, walk=None, ireturn_sites=None, legacy_site_match=False, ireturn_operands=None):
        from engine_api import _index_texts
        # (v23 IReturn §3-6, 2026-12-23) AST 걸음(ast_conds.Walk) — 외부 반환 행의 인자·받는 쪽 식 나무(expr)를 만든다. 칸 집합·이름은 엔진에서 받는다
        self.walk = walk
        self.ext_info = {}                       # IReturn 칸 키 → 행의 call 정보(_prepare_ext_rows)
        # (④ D-1, 검증 61 절 2·62 절 — LOG_impl I-218 이어서 95) 엔진 IReturn 자리 표 — 칸 키 ↔ AST 호출 자리 짝 맞추기의 정본. 넘기지 않으면 elem_slot 의
        #   세션(EngineSession.match_slot 의 주인)에서 얻는다(마지막 structure). 없으면 IReturn 칸마다 명시 실패(ireturn_site_table_missing).
        #   legacy_site_match = 옛 글자 맞추기(시험 전용 끄개) — 쓴 수를 ext_cross["legacy_site_match"] 에 센다(⑥ 에서 0 이어야 한다)
        self.legacy_site_match = bool(legacy_site_match)
        if ireturn_sites is None and not self.legacy_site_match:
            _sess = getattr(elem_slot, "__self__", None)
            _get = getattr(_sess, "ireturn_sites", None)
            ireturn_sites = _get() if callable(_get) else None
        self.ireturn_sites = ireturn_sites
        if self.walk is not None and ireturn_sites is not None and hasattr(self.walk, "attach_engine_sites"):
            self.walk.attach_engine_sites(ireturn_sites)        # (baseline B-2026-12-15-509) 외부 조회 이름 = 엔진 자리 표
        # (v24 통째, DECISIONS D2-73·C-51 — IRETURN_WHOLE_HARNESS 2 판 3 절, CASE_SCHEMA v24 (3)) 조회의 받는 쪽·인자로만 읽혀 칸이 아닌 뿌리
        #   (엔진 slot_audit kind ireturn_operand 의 detail·cls). 넘기지 않으면 elem_slot 의 세션에서 얻는다. 실행 환경 행(env)의 재료다.
        if ireturn_operands is None:
            _sess = getattr(elem_slot, "__self__", None)
            _aud = getattr(_sess, "slot_audit", None)
            ireturn_operands = [r for r in (_aud() if callable(_aud) else []) or [] if r.get("kind") == "ireturn_operand"]
        self.ireturn_operands = list(ireturn_operands or [])
        self.env_rows = []                       # 실행 환경 행 {slot, cls, value, type} — iqdebug 에는 넣지 않는다(IQDebug 에서는 ⊤)
        self.env_skipped = []                    # 값을 주지 못한 칸 아닌 뿌리 {slot, why} — 하네스는 0 으로 둔다(센다)
        self.env_ext = []                        # (B-456) 칸 아닌 안쪽 조회(arg_only)의 실행 환경 값 {slot, value, type, _sl} — 외부 반환 행 + env
        self.ext_blank = {}                      # 비운 외부 반환 행(자리를 다른 행과 나누는데 인자로 고를 수 없음) — 값 없는 행으로 남긴다
        self.ext_same_call_unified = 0           # (v24 (4)) 같은 (주소, calldata) 라 값을 같게 맞춘 묶음 수
        # (2026-12-13, LOG_impl I-75) 선언 초기식이 `address(this)` 인 immutable(재대입 없음) — 엔진은 입력 칸으로 두지만 값은 배포 주소 하나다
        self.self_immutables = set(self_immutables or ())
        # (d1-c.1) 규칙 A — 키(슬롯 키) → 인덱스 변수 경로 종류 | None. unknown 이면 범위 실험에서 뺀다
        self.index_kind = index_kind or (lambda key, kind: None)
        self.rule_a_unknown = list(rule_a_unknown or [])
        self.constants = dict(constants or {})   # (d1-c.3) constant·상수 immutable 이름 → 정수값 — 키 `m[deadAddress]` 를 구체 키로
        self.f, self.slots = f, [s for s in slots if not s.key.endswith(".length")]
        self.elem_slot = elem_slot               # 원소 키 → 원소 슬롯(엔진 match_slot) — 배열 전체 슬롯용
        self.params = [p["name"] for p in f["params"]]
        self.n_int, self.n_addr, self.n_bytes = 0, 0, 0
        self.addresses = {"sender": {"hex": SENDER_HEX, "id": SENDER_ID},
                          "self": {"hex": "deployed", "id": SELF_ID},
                          "zero": {"hex": "0x" + "0" * 40, "id": 0}}
        self.id_alias = {SENDER_ID: "sender", SELF_ID: "self"}
        self.iq, self.env = {}, {}               # IQDebug 입력 · 슬롯 키 → 케이스 값
        self.placed = []                         # (slot, key, value) — 1 단계 결과
        self.unfilled = []
        self.entry_keyed = []                    # (d1-c.2) 진입 시점 동등 키로 채운 슬롯
        self.idx_params = {(_index_texts(s.key) or [None])[0] for s in self.slots
                           if getattr(s, "containerKind", None) in ("array", "static-array")} & set(self.params)
        # mapping 한 개에 한 방식(DEBUG_SLOTS §6.1): 리터럴 index 슬롯(= 값 방식)과 변수 방식 슬롯이 같은 컨테이너에 있으면
        #   변수 방식 슬롯을 값 방식(구체 키)으로 바꾼다.
        by_c = collections.defaultdict(set)
        for s in self.slots:
            if getattr(s, "containerKind", None) == "mapping":
                lit = F._literal_indexes(s.key)
                by_c[s.container].add("value" if lit else ("var" if s.varMode else "none"))
        self.to_value_mode = {c for c, ms in by_c.items() if "value" in ms and "var" in ms}
        # (d1-b) 경계값 분석 — 값을 정하는 규칙. 근거가 없는 슬롯만 아래 대체값
        self.plan = BoundaryPlan(conditions, self.slots, self._next_int)
        self.conditions = list(conditions or [])
        self.z3_info = None
        self.group_alias = {}
        # (2026-12-12 사용자 결정, DECISIONS 27-34·27-35 — LOG_impl I-48) AST(ast_conds.Walk)로 정한 외부 호출 정보 — 값은 정하지 않는다.
        #   ireturn_varying·iface_args·recv_resolved·recv_written: 옛 판(인자 없는 키)의 판정 입력 — v23 에서는 받기만 하고 쓰지 않는다(§3-6 M1–M3,
        #   이름 없음은 엔진 unnamed, 인자 식은 self.walk). 옛 판 견주기용으로 인자를 남겨 둔다.
        #   contract_calls: 컨트랙트 타입 수신자 호출 — 그 인스턴스 상태·반환은 입력 칸이 없다(빈칸 행).
        self.ireturn_varying = set(ireturn_varying or ())
        self.contract_calls = list(contract_calls or ())
        self.recv_resolved = dict(recv_resolved or {})
        # (d2-b.15, DECISIONS 27-63) 수신자 뿌리 상태 변수가 호출 전에 다시 쓰인 IReturn 칸 키 → "alias" | "unres" — 진입 값으로 풀지 않는다
        self.recv_written = dict(recv_written or {})
        # (2026-12-12, DECISIONS 27-40 — LOG_impl I-61) AST 로 정한 입력 밖 값 읽기·value 전송·쓰기 전용 경로·memory 복사 키 풀이, 미리 정한 값
        self.env_reads = list(env_reads or ())
        self.value_transfers = list(value_transfers or ())
        self.write_paths = write_paths or (set(), set())       # (순수 대입 왼쪽 경로, 읽힌 경로) — 공백 없는 원문
        self.key_resolved = dict(key_resolved or {})
        self.presets = dict(presets or {})
        self.array_len = dict(array_len or {})                 # (VERIFY_B-38 (b)) 동적 배열 칸 → 원소 수(기준점)                     # 칸 → (값, IQDebug 입력) — 기준점(d2-b)·반복 상한 값(27-40 (바))   # (27-37 (2)) IReturn 칸 키 → 수신자를 진입 이름 식으로 푼 꼴들
        self.iface_args = dict(iface_args or {})    # IReturn 칸 키 → 호출 지점 인자 꼴 집합(칸을 넘는 인자 차이 판정)

    # ── 1 단계: 값 ───────────────────────────────────────────────────────
    def _new_alias(self):
        # (2026-12-02, d1-c.1 — 설계 §3.4) 별칭 id = hex 의 정수값. 엔진은 리터럴 주소의 id 를 그 값으로 쓰므로 소스의 `address(0x10001)` 과
        #   별칭 a1 이 엔진·baseline 양쪽에서 같은 주소가 된다(예전: id 1001 ↔ hex 0x10001 로 어긋났다).
        self.n_addr += 1
        a, i = "a%d" % self.n_addr, ALIAS_HEX_BASE + self.n_addr
        self.addresses[a] = {"hex": "0x%040x" % i, "id": i}
        self.id_alias[i] = a
        return a

    def _literal_alias(self, n):
        """(2026-12-07) 소스 조건에 나온 주소 리터럴 n 의 별칭 `lit<k>` — hex = 그 주소, id = 그 정수값(엔진이 리터럴 주소에 쓰는 id 와 같다)."""
        a = "lit%d" % (sum(1 for k in self.addresses if k.startswith("lit")) + 1)
        self.addresses[a] = {"hex": "0x%040x" % n, "id": n}
        self.id_alias[n] = a
        return a

    def _addr_tab(self):
        """(2026-12-23) ext_expr.evaluate 의 주소 별칭 표 — 주소 ↔ 정수 형변환. 별칭의 정수값 = hex 의 값(a<k>·lit<k>·sender 는 id 와 같다).
        self 는 hex 가 배포 뒤에야 정해져 값을 모른다(엔진도 address(this) → 정수 = ⊤) → Unresolved. 정수 n → hex 값이 n 인 별칭, 없으면
        0 은 zero, 그 밖은 리터럴 별칭을 새로 만든다(_recv_alias 의 상수 주소와 같은 길)."""
        b = self

        class _T:
            @staticmethod
            def to_int(al):
                h = (b.addresses.get(al) or {}).get("hex")
                if not (isinstance(h, str) and h.startswith("0x")):
                    from ext_expr import Unresolved
                    raise Unresolved("address_int_unknown")
                return int(h, 16)

            @staticmethod
            def of_int(n):
                for al, d in b.addresses.items():
                    h = d.get("hex")
                    if isinstance(h, str) and h.startswith("0x") and int(h, 16) == n:
                        return al
                return b._literal_alias(n)
        return _T()

    def _next_int(self, slot):
        self.n_int += 1
        v, m = 10 * self.n_int, _int_max(slot)
        return v if v <= m else (self.n_int % m) + 1

    def value_for(self, s, key=None):
        """(케이스 값, IQDebug 입력) 또는 (None, 사유). key = 값을 놓을 구체 키(반복·배열을 펼친 키 — 없으면 s.key)."""
        if s.kind == "GlobalVar":
            if s.key in _SENDER_GLOBALS:
                return "sender", {"t": "address", "id": SENDER_ID}
            if s.key in CONTEXT:
                v = CONTEXT[s.key]
                return v, {"t": "interval", "lo": str(v), "hi": str(v)}
        vk = s.valueKind
        if vk == "location":
            # (v24, DECISIONS 27-70·27-72) 실험 케이스는 storage 참조 파라미터의 가리킬 곳을 고르지 않는다 — _assign_slot 이 먼저 받는다.
            #   예전(v23)엔 locationOptions[0] 을 골랐다(하네스는 늘 __s{i} 를 넘겨 그 값을 쓰지 않았다 — B-443). 여기 닿으면 생성기 결함이다
            raise AssertionError("storage 참조 파라미터 칸 %s 이 value_for 에 닿았다 — v24 는 가리킬 곳을 고르지 않는다(27-70)" % s.key)
        if vk == "enum":
            m = list(s.enumMembers or [])
            if not m:
                return None, "enum 멤버를 모른다"
            return m[0], {"t": "enum", "v": m[0]}
        if vk == "bool":
            b = self.plan.bools.get(s.key, True)
            return b, {"t": "bool", "v": "true" if b else "false"}
        if vk == "address":
            if s.kind == "StateVar" and s.key in self.self_immutables:
                return "self", {"t": "address", "id": SELF_ID}      # (I-75) `T immutable x = address(this)` — 값 = 배포 주소
            if s.key in self.plan.zero:
                return "zero", {"t": "address", "id": 0}
            root = self.plan.find(s.key)
            if root in _ADDR_GLOBALS:
                return "sender", {"t": "address", "id": SENDER_ID}
            # (2026-12-12 사용자 승인, LOG_impl I-39) 별칭은 **구체 키**마다 새로 — 칸의 틀(`s.key`) 단위로 주면 반복·배열을 펼친
            #   `_reservesList[0]`…`[7]`·`owners[0..2]` 가 모두 같은 주소가 되어 그 주소를 키로 쓰는 칸이 한 칸으로 겹쳤다(same_cell 42 행,
            #   Pool C0). 경계 계획이 조건 때문에 일부러 묶은 칸(다른 칸과 union)만 묶음 값을 쓴다.
            grouped = root != s.key or any(k != root and self.plan.find(k) == root for k in self.plan.parent)
            gk = root if grouped else ("key", key or s.key)
            a = self.group_alias.get(gk)
            if a is None:
                a = self.group_alias[gk] = self._new_alias()
            return a, {"t": "address", "id": self.addresses[a]["id"]}
        if vk == "interval":
            if s.key in self.plan.ints:
                v = self.plan.ints[s.key]
            else:
                v = 0 if (s.kind == "Param" and s.key in self.idx_params) else self._next_int(s)
                v = self.plan.clamp(s.key, v)
            return v, {"t": "interval", "lo": str(v), "hi": str(v)}
        if vk == "bytes" and s.bits:
            # (d1-c.1) bytesN — 슬롯마다 서로 다른 값(첫 바이트 0x11, 0x12, …, 나머지 0 — `hex"11"` 의 오른쪽 0 채움). 같은 칸 우연 일치를 피한다
            self.n_bytes += 1
            nb = s.bits // 8
            h = "0x" + ("%02x" % (0x10 + self.n_bytes % 0xF0)).ljust(nb * 2, "0")
            return h, {"t": "bytes", "hex": h}
        if vk == "bytes":
            return None, "동적 bytes·string 은 IQDebug 입력 형식이 없다(이번 판 범위 밖)"
        if vk == "array":
            return None, "배열·mapping 전체 슬롯 — 원소·길이를 받는 입력 형식이 없다"
        return None, "%s 값은 IQDebug 입력 형식이 없다" % vk

    def _entry_names_ok(self, key):
        """동등 키의 index 가 쓰는 이름이 모두 이 케이스가 값을 주는 슬롯(파라미터·상태변수·전역)인가 — 아니면 IQDebug 에서 missing_dependency."""
        from engine_api import _index_texts
        keys = {x.key for x in self.slots}
        # (2026-12-10) index 가 이 케이스의 다른 칸 경로면(`_roles[_roles[role].adminRole]` 의 `_roles[role].adminRole`) 그 칸 값이 키다 —
        #   경로 전체를 먼저 지운다(`_key_value` 가 env 에서 그 칸 값을 쓴다). 예전엔 뿌리 이름(`_roles`)만 보고 거부했다.
        # (2026-12-12 사용자 승인, LOG_impl I-39 — VERIFY_I-2026-12-12-36 (c)) 이미 값을 놓은 **구체 키**(반복·배열을 펼친 `_reservesList[0]`)도
        #   경로로 받는다 — 칸 키(`self.slots`)만 보면 env 에 값이 있어도 거부돼 getUserAccountData C0 72 행이 loop_key_not_case_slot 이었다.
        #   반복 칸은 다른 칸을 모두 채운 뒤에 채우므로(assign) 배열 칸이 펼친 키는 이때 env 에 있다.
        paths = sorted((k for k in keys | set(self.env) if "[" in k or "." in k), key=len, reverse=True)
        for t in _index_texts(key):
            t = t.replace(" ", "")
            for p in paths:
                t = t.replace(p.replace(" ", ""), "0")
            for m in re.finditer(r"(?<![\w$.])([A-Za-z_$][\w$]*)(\s*\.\s*[A-Za-z_$][\w$]*)?", t):
                nm = m.group(1)
                full = nm + (m.group(2) or "").replace(" ", "")
                if re.fullmatch(r"address|payable|bool|bytes\d*|u?int\d*|this|true|false", nm) or nm[:1].isupper():
                    continue
                if nm in ("msg", "tx", "block"):
                    if full not in keys and full not in _SENDER_GLOBALS and full not in CONTEXT:
                        return False
                    continue
                if nm not in keys:
                    return False
        return True

    def _assign_one(self, s, key):
        if key in self.presets and key not in self.env:
            val, iq = self.presets[key]
            self.iq[key], self.env[key] = iq, val
            self.placed.append((s, key, val))
            return
        if key in self.env:
            # (2026-12-12 사용자 승인, LOG_impl I-39) 같은 구체 키는 값 하나 — 배열 전체 칸의 원소 채우기(`map._entries[0]._value`)와
            #   변수 index 칸 펼치기(`map._entries[i]._value` → `[0]`)가 같은 키를 두 번 놓아 자기 자신과의 same_cell 이 생겼다
            #   (EnumerableMap._get C0 3 행). 먼저 놓은 값을 둔다(unify_cells 가 하던 결과와 같다). 반복 칸(_assign_loop)과 같은 규칙.
            return
        val, iq = self.value_for(s, key)
        if val is None:
            self.unfilled.append({"slot": key, "reason": iq})
            return
        self.iq[key], self.env[key] = iq, val
        self.placed.append((s, key, val))

    def assign(self):
        order = sorted(range(len(self.slots)), key=lambda i: (self.slots[i].kind not in ("Param", "GlobalVar"), i))
        self.array_lengths = []                    # (slot, container, n)
        loop_slots = []
        for i in order:
            s = self.slots[i]
            if getattr(s, "distinctFrom", None):
                # (v23, DECISIONS 60·설계 2 절 4 — §3-6 D1) v23 엔진은 distinctFrom 을 내지 않는다(engine_api 가 eq_distinct 를 비움). 들어오면 옛 길
                #   (IQDEBUG_V23_SLOTS=0)이 섞인 것 — 조용히 넘기지 않고 멈춘다. 옛 판의 _aliased_pairs·entry_key_aliased 길(반복 칸 포함)은 뺐다
                raise ValueError("distinctFrom 이 든 칸 %s — v23 생성기는 옛 엔진 길(IQDEBUG_V23_SLOTS=0)의 칸을 받지 않는다" % s.key)
            if getattr(s, "loopIndex", None) and s.valueKind != "array":
                loop_slots.append(s)               # (2026-12-10, 27-18 §2) 끝 값이 다른 칸(배열 길이·파라미터)에 기대므로 맨 뒤에
                continue
            self._assign_slot(s)
        # (2026-12-12 사용자 승인, LOG_impl I-39) 반복 칸끼리도 키의 index 가 다른 반복 칸 경로일 수 있다(`bal[list[i]]` 의 `list[i]`) —
        #   index 안 경로는 그 키보다 덜 중첩되므로 `[` 가 적은 칸부터 채운다(같은 깊이는 원래 순서 — 결정적). 그래야 _entry_names_ok 가
        #   이미 채운 구체 키(`list[0]`)를 env 에서 본다.
        loop_slots.sort(key=lambda s: (getattr(s, "entryKey", None) or s.key).count("["))
        for s in loop_slots:
            self._assign_loop(s)
        self._assign_env()                         # (v24) 칸이 아닌 조회 피연산 뿌리 — 칸 값이 다 정해진 뒤(index 가 칸이면 그 값을 쓴다)
        seen = set()
        for c in self.contract_calls:
            # (DECISIONS 27-34) 컨트랙트 타입 수신자 호출 — IReturn 칸을 붙이지 않는다(인터페이스만). 그 인스턴스 상태·반환은 입력이 아니므로
            #   빈칸 행으로 드러낸다(케이스 partial). 지금 엔진은 step into 하지 않고 반환 ⊤.
            if c["text"] in seen:
                continue
            seen.add(c["text"])
            self.unfilled.append({"slot": c["text"], "reason": "컨트랙트 타입 수신자의 외부 호출 — 그 인스턴스 상태·반환은 입력 칸이 없다(⊤, %s %s)"
                                                              % (c.get("callee"), c.get("mutability"))})
        # (2026-12-12, DECISIONS 27-40 (가)(나)(다)(아)) 입력 밖 값을 읽는 자리 — 빈칸 사유로 드러낸다(케이스 partial)
        _why = {"nonview_return": "결과를 쓰는 비-view 외부 호출 — 반환값 입력 칸이 없다(⊤)",
                "lowlevel_result": "저수준 호출 결과 — 입력 칸이 없다(⊤)",
                "gasleft": "gasleft() — 실행 환경 값이라 입력 칸이 없다(⊤)",
                "yul_world_read": "Yul 입력 밖 세계 읽기 — 입력 칸이 없다(⊤)",
                "calldata_read": "internal 대상의 calldata 직접 읽기 — 감싸개 호출의 calldata 는 원래 외부 입구와 달라 입력 칸이 없다(⊤, 27-62)",
                "unimplemented_call": "구현 없는 internal 함수 호출 — 반환값과(view/pure 가 아니면) 상태가 ⊤(D2-37 미구현 요약), 입력 칸이 없다"}
        for r in self.env_reads:
            k = (r["code"], r["text"])
            if k in seen:
                continue
            seen.add(k)
            self.unfilled.append({"slot": r["text"], "reason": _why[r["code"]]})
        # (2026-12-12 사용자 결정, DECISIONS 27-46) ETH 를 보내는 함수는 빈칸 행(옛 C8 value_transfer_balance)이 아니라 케이스 전체가
        #   unsupported(eth_transfer) — gen_cases 가 정한다(엔진이 잔고 부족 revert 를 모델링하지 않는다, 논문 범위 밖 한계 I43)
        # (27-40 (라)) 쓰기만 하는 칸의 빈칸 행은 completeness 에서 뺀다(행은 write_only 로 남겨 보고)
        pw, rd = self.write_paths
        for u in self.unfilled:
            k = str(u.get("slot", "")).replace(" ", "")
            if k in pw and k not in rd:
                u["write_only"] = True

    # ── (v24) 실행 환경 값 — 칸이 아닌 조회 피연산 뿌리 (IRETURN_WHOLE_HARNESS 2 판 3 절, CASE_SCHEMA v24 (3)) ──
    def _root_type(self, key, cls):
        """칸 아닌 뿌리 글(`oracle`·`p.token`·`m[k]`) → 끝 solc 타입 글(데이터 위치 말 뺌) | None. 파라미터는 대상 함수 선언, 상태변수는 선형화 차례의
        첫 선언(가까운 쪽)."""
        if self.walk is None:
            return None
        from engine_api import _parse_label
        try:
            root, accs = _parse_label(key)
        except Exception:                       # noqa: BLE001
            return None
        if cls == "Param":
            decls = (self.walk.fn.get("parameters") or {}).get("parameters", [])
        elif cls == "StateVar":
            decls = [d for c in self.walk.lin for d in (c.get("nodes") or [])
                     if d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable")]
        else:
            return None
        pd = next((x for x in decls if x.get("name") == root), None)
        if pd is None:
            return None
        return self._walk_type((pd.get("typeDescriptions") or {}).get("typeString"), accs)

    def _env_value(self, ts):
        """끝 타입 글 → (실행 환경 값 | None, 못 준 까닭 | None). 받는 쪽이 될 수 있는 주소·컨트랙트 타입은 뿌리마다 서로 다른 새 별칭
        (같은 selector·인자가 한 주소로 모이지 않게), 정수는 칸 값과 같은 규칙의 0 아닌 값(_next_int — `f(x - 1)` 이 기준 실행에서 되돌려지지 않게),
        bool 은 참, bytesN 은 칸과 같은 규칙. 그 밖(enum·string·struct·배열)은 주지 않는다(하네스는 0 — 센다)."""
        import types
        if ts is None:
            return None, "type_unknown"
        ts = self._strip_loc(ts)
        if ts == "address" or ts.startswith("contract "):
            return self._new_alias(), None
        if ts == "bool":
            return True, None
        m = re.fullmatch(r"(u?)int(\d*)", ts)
        if m:
            return self._next_int(types.SimpleNamespace(bits=int(m.group(2) or 256), signed=not m.group(1))), None
        m = re.fullmatch(r"bytes(\d+)", ts)
        if m:
            self.n_bytes += 1
            nb = int(m.group(1))
            return "0x" + ("%02x" % (0x10 + self.n_bytes % 0xF0)).ljust(nb * 2, "0"), None
        return None, "type_not_leaf:" + ts

    def _assign_env(self):
        """(v24) 엔진 감사 ireturn_operand 의 칸 아닌 뿌리마다 실행 환경 값. 칸 글·이미 값이 있는 글·내부 표시가 든 글은 건너뛴다.
        짧은 글(접근이 적은 것)부터 — `m[k]` 의 k 가 칸 아닌 뿌리면 그 값이 먼저 있어야 경로를 푼다. 문맥 전역(block.*)은 케이스 context 로 간다."""
        from engine_api import leaked_marker
        keys = {s.key for s in self.slots}
        roots = {}
        for r in self.ireturn_operands:
            d, cls = r.get("detail"), r.get("cls")
            if not isinstance(d, str) or not d or d in keys or d in self.env:
                continue
            if leaked_marker(d):
                self.env_skipped.append({"slot": d, "why": "internal_marker"})
                continue
            roots.setdefault(d, cls)
        for d in sorted(roots, key=lambda k: (k.count("[") + k.count("."), k)):
            cls = roots[d]
            if cls == "GlobalVar":
                if d in CONTEXT:
                    self.env[d] = CONTEXT[d]
                    self.env_rows.append({"slot": d, "cls": cls, "value": CONTEXT[d], "type": None})
                elif d not in _SENDER_GLOBALS and d not in ("this", "address(this)"):
                    self.env_skipped.append({"slot": d, "why": "global_not_context"})
                continue
            ts = self._root_type(d, cls)
            v, why = self._env_value(ts)
            if v is None:
                self.env_skipped.append({"slot": d, "why": why})
                continue
            if cls == "StateVar":
                _p, une, _src = self.to_path(d)
                if une:
                    self.env_skipped.append({"slot": d, "why": "path_unresolved"})
                    continue
            self.env[d] = v
            self.env_rows.append({"slot": d, "cls": cls, "value": v, "type": ts})
        # (B-2026-12-15-456, 검증 세션 회신 — D2-73 (2)·IRETURN_WHOLE_DESIGN 2.1) 바깥 조회의 받는 쪽·인자 안의 조회(엔진 자리 표 arg_only 행)는 칸이 아니다
        #   (IQDebug 에서 ⊤). 그러나 실제 실행에서는 그 호출이 일어나 바깥 호출의 받는 주소·calldata 를 정한다 — 기본 응답(0 꼴)이면 기준 실행이 다른
        #   상태를 본다. 그래서 칸 아닌 뿌리처럼 실행 환경 값을 준다: 반환 모양 ρ 가 하나면 그 타입대로(주소 = 새 별칭, 정수 = 0 아닌 값). 같은 키의 칸이
        #   다른 자리에 있으면 그 칸 값을 쓰므로(같은 호출 = 같은 값) 주지 않는다. 행은 외부 반환 행 + env(_prepare_ext_rows·emit).
        import types
        call_keys = {getattr(s, "ireturnCall", None) for s in self.slots if s.kind == "IReturn"}
        done = set()
        for r in sorted(self.ireturn_sites or [], key=lambda r: (len(str(r.get("key"))), str(r.get("key")))):
            k = r.get("key")
            if not r.get("arg_only") or not r.get("view", True) or not k or k in call_keys or k in done:
                continue
            done.add(k)
            if leaked_marker(k):
                self.env_skipped.append({"slot": k, "why": "internal_marker"})
                continue
            rets = r.get("rets")
            if not rets or len(rets) != 1:
                self.env_skipped.append({"slot": k, "why": "lookup_returns_not_single"})
                continue
            v, why = self._env_value(rets[0])
            if v is None:
                self.env_skipped.append({"slot": k, "why": why})
                continue
            self.env[k] = v
            sl = types.SimpleNamespace(kind="IReturn", key=k, ireturnCall=k, ireturnCanon=k, ireturnTail=None, ireturnSites=None,
                                       siteNamed=bool(r.get("site_named")), ireturnSig=r.get("sig") or None, ireturnReturns=list(rets), _env=True)
            self.env_ext.append({"slot": k, "value": v, "type": rets[0], "_sl": sl})

    def _fill_array(self, s, base, ae):
        """(2026-12-11 사용자 결정, LOG_impl I-25·I-27) 배열 칸의 원소 목록을 채운다 — 사용자의 + 입력을 생성기가 대신.
        동적 배열 원소 수 = max(ARRAY_LEN, minLength(리터럴 index 접근 + 1)), 정적 = 선언 길이(최대 STATIC_MAX).
        원소마다 값 칸(leaves)을 넣고, 원소 안 배열(subArrays)은 그 원소의 원소 목록으로 다시 채운다(INPUT §3.2).
        동적 배열마다 길이 행 = 넣은 원소 수(엔진 finalize_entry_arrays 의 '가장 큰 index + 1' 과 같다)."""
        n = (max(int(self.array_len.get(base, ARRAY_LEN)), int(ae.get("minLength") or 0)) if ae.get("dynamic")
             else min(ae.get("length") or 0, STATIC_MAX))
        if not ae.get("dynamic") and (ae.get("length") or 0) > STATIC_MAX:
            self.unfilled.append({"slot": base, "reason": "정적 배열 원소 %d 개 중 앞 %d 개만 채운다" % (ae["length"], STATIC_MAX)})
        if ae.get("dynamic"):
            self.array_lengths.append((s, base, n))
        for k in range(n):
            for leaf in ae.get("leaves") or []:
                key = "%s[%d]%s" % (base, k, leaf)
                es = self.elem_slot(key)
                if es is None:
                    self.unfilled.append({"slot": key, "reason": "엔진이 원소 키를 받지 않는다"})
                    continue
                self._assign_one(es, key)
            for suf, sub in sorted((ae.get("subArrays") or {}).items()):
                self._fill_array(s, "%s[%d]%s" % (base, k, suf), sub)

    def _resolved_key(self, key):
        """(27-40 (마)) AST 가 지역 값 index 를 진입 이름 식으로 푼 키(하나일 때) | None."""
        rs = self.key_resolved.get(key.replace(" ", "")) or set()
        return next(iter(rs)) if len(rs) == 1 else None

    def _assign_slot(self, s):
            if s.kind == "IReturn" and getattr(s, "unnamed", False):
                # (v24) 엔진 통째 고침은 unnamed 를 지우고 siteNamed 를 싣는다(자리 번호 이름 `틀#k` 도 값을 받는다, I127). unnamed 가 들어오면
                #   옛 엔진(v23)의 칸이 섞인 것 — 조용히 넘기지 않고 멈춘다(distinctFrom 과 같은 규칙)
                raise ValueError("unnamed 가 든 IReturn 칸 %s — v24 생성기는 옛 엔진(v23)의 칸을 받지 않는다" % s.key)
            ae = getattr(s, "arrayElements", None)
            if s.valueKind == "location":
                # (v24, DECISIONS 27-70·27-72) 실험 케이스는 storage 참조 파라미터의 가리킬 곳을 고르지 않는다. 대상 자신의 storage 참조 파라미터를
                #   거치는 접근이 있으면 엔진이 멈추고(StorageParamUnbound) 케이스는 unsupported(storage_param_unbound)다 — 판정은
                #   gen_cases.storage_param_accessed(소스 구조). 27-71 의 storage_param_fresh 표시와 원소 채우기는 27-72 로 거두었다.
                # (B-2026-12-15-493, DECISIONS 27-73) 가리킬 곳 고르기가 엔진에서 지워져 엔진은 location 칸을 더 내지 않는다(w24 지문 6a04ff5027f5 부터).
                #   그래서 여기 닿으면 27-73 전 엔진의 칸이 섞인 것 — 예전처럼 조용히 넘기지 않고 멈춘다(unnamed·distinctFrom 과 같은 규칙)
                raise ValueError("location 칸 %s — DECISIONS 27-73 뒤 엔진은 storage 참조 파라미터의 가리킬 곳 칸을 내지 않는다(옛 엔진의 칸)" % s.key)
            if s.valueKind == "array" and ae is not None and self.elem_slot is not None:
                # (d1-a.3) 배열 전체 슬롯 — 원소 `key[k]` + 원소 안의 칸(leaf). 동적이면 길이 = 원소 수(ARRAY_LEN)
                if not ae.get("leaves") and not ae.get("subArrays"):
                    self.unfilled.append({"slot": s.key, "reason": "배열 원소가 컨테이너(배열·mapping)라 입력 칸이 없다"})
                    return
                self._fill_array(s, s.key, ae)
                return
            if s.valueKind == "array" and ae is None:
                # (2026-12-04, D1) 사유를 정확히 — 경로 배열은 이제 원소 입력(arrayElements)을 받으므로, 여기 남는 것은 mapping 전체이거나
                #   경로의 index 가 진입 시점에 정해지지 않는 칸이다(예전엔 전부 "mapping 전체 슬롯").
                why = ("index 가 함수 지역변수라 진입 시점 값이 없다" if s.requiresIndex
                       else s.varModeReason or "mapping 전체 슬롯 — 어떤 키를 쓸지 진입 시점에 알 수 없다")
                self.unfilled.append({"slot": s.key, "reason": why})
                return
            kind = getattr(s, "containerKind", None)
            literal = kind is not None and F._literal_indexes(s.key)
            if kind in ("array", "static-array") and not literal:
                n = ARRAY_LEN if kind == "array" else min(s.containerLength or 0, STATIC_MAX)
                if kind == "static-array" and (s.containerLength or 0) > STATIC_MAX:
                    self.unfilled.append({"slot": s.key, "reason": "정적 배열 원소 %d 개 중 앞 %d 개만 채운다"
                                                                   % (s.containerLength, STATIC_MAX)})
                if kind == "array":
                    self.array_lengths.append((s, s.container, n))
                for k in range(n):
                    key = F._with_first_index(s.key, str(k))
                    if key is None:
                        self.unfilled.append({"slot": s.key, "reason": "배열 원소 키를 만들 수 없다"})
                        break
                    self._assign_one(s, key)
                return
            if kind == "mapping" and not literal and not getattr(s, "varMode", False):
                ek = getattr(s, "entryKey", None) or self._resolved_key(s.key)
                if ek and self._entry_names_ok(ek):
                    # (d1-c.2) 진입 시점 동등 키로 채운다 — 원래 슬롯 키는 `slot` 에 남고 IQDebug 입력·baseline 경로는 동등 키 기준
                    self.entry_keyed.append({"slot": s.key, "entry_key": ek})
                    self._assign_one(s, ek)
                    return
                self.unfilled.append({"slot": s.key, "reason": s.varModeReason or "변수 방식 입력이 안 되는 mapping 칸"})
                return
            if s.requiresIndex and not literal:
                ek = self._resolved_key(s.key)
                if ek and self._entry_names_ok(ek):
                    # (27-40 (마)) memory 복사본 등 지역 값 index — AST 별칭으로 푼 진입 이름 키로 채운다(엔진이 받는지는 engine_check)
                    self.entry_keyed.append({"slot": s.key, "entry_key": ek})
                    self._assign_one(s, ek)
                    return
                self.unfilled.append({"slot": s.key, "reason": ("index 가 memory 복사본 등 지역 값이라 진입 시점 키로 풀지 못했다"
                                                                if ek else "index 가 함수 지역변수라 진입 시점 값이 없다")})
                return
            if kind == "array" and literal and s.container and s.key.startswith(s.container + "["):
                # (2026-12-11, I-27) 리터럴 index 원소 칸(원소 안 mapping 꼴 `ps[5].m[k]` — 배열 칸으로 자르지 않은 것)도 길이 행 = index + 1
                #   (엔진 길이 = 넣은 가장 큰 index + 1). 예전엔 길이 행이 없어 하네스 길이가 0 이었다(VERIFY_B-2026-12-11-23).
                m0 = re.match(r"\[\s*(\d+)\s*\]", s.key[len(s.container):])
                if m0:
                    self.array_lengths.append((s, s.container, int(m0.group(1)) + 1))
            self._assign_one(s, s.key)

    LOOP_MAX = STATIC_MAX

    def _loop_bound(self, b):
        """(2026-12-10, 27-18 §2) 반복 끝 값 식 → 이 케이스 입력으로 정한 정수. 정수 리터럴, `배열.length`(이 케이스가 넣은 원소 수),
        값을 준 칸(파라미터·상태변수). 못 정하면 None."""
        t = b.replace(" ", "")
        if re.fullmatch(r"\d+", t):
            return int(t)
        if t.endswith(".length"):
            c = t[:-len(".length")]
            ns = [n for _s, cont, n in self.array_lengths if str(cont).replace(" ", "") == c]
            return max(ns) if ns else None      # (I-25) 길이 행과 같은 값 — 그 배열에 넣은 원소 수의 최댓값
        v, _src = self._key_value(t)
        return int(v) if v is not None and re.fullmatch(r"\d+", v) else None

    def _assign_loop(self, s):
        """(2026-12-10, 27-18 §2) 반복 index 칸 — 엔진이 구문으로 읽은 반복 머리(loopIndex)대로 init, init+step, … (끝 값 전까지)를 넣은
        구체 키마다 칸을 채운다(사용자의 (+) 입력을 생성기가 대신). 키 값은 이 케이스 입력만으로 정한다(27-16)."""
        import itertools
        tmpl = getattr(s, "entryKey", None) or s.key
        axes = []
        for li in s.loopIndex:
            b = self._loop_bound(str(li["bound"]))
            if b is None:
                self.unfilled.append({"slot": s.key, "reason": "반복 끝 값(%s)을 이 케이스 입력으로 정할 수 없다" % li["bound"]})
                return
            hi = b if li["op"] == "<=" else b - 1
            axes.append((li["var"], list(range(int(li["init"]), hi + 1))))   # 1 씩(사용자 결정 2026-12-10 — 안전한 상위집합)
        total = 1
        for _v, ks in axes:
            total *= len(ks)
        if total > self.LOOP_MAX:
            self.unfilled.append({"slot": s.key, "reason": "반복 키 %d 개 중 앞 %d 개만 채운다" % (total, self.LOOP_MAX)})
        for combo in itertools.islice(itertools.product(*[ks for _v, ks in axes]), self.LOOP_MAX):
            key = tmpl
            for (v, _ks), k in zip(axes, combo):
                key = re.sub(r"(?<![\w$.])%s(?![\w$])" % re.escape(v), str(k), key)
            if key in self.env:
                continue                           # 다른 칸이 이미 같은 키를 채웠다
            if not self._entry_names_ok(key):
                self.unfilled.append({"slot": key, "reason": "반복 키의 index 가 이 케이스의 칸이 아니다"})
                continue
            self.entry_keyed.append({"slot": s.key, "entry_key": key})
            self._assign_one(s, key)

    def override(self, key, val, iq):
        """(2026-12-07, DECISIONS 27-15 — gen_cases 의 C2·C3) assign 뒤 칸 하나의 값을 바꾼다. 경로(mapping 키 등)는 emit 이 다시 푼다.
        반환: 바꿨으면 True(그 칸이 1 단계에서 값을 받은 칸일 때)."""
        for i, (s, k, _v) in enumerate(self.placed):
            if k == key:
                self.placed[i] = (s, k, val)
                self.env[key], self.iq[key] = val, iq
                return True
        return False

    # ── 2 단계: 경로 (baseline) ─────────────────────────────────────────
    def _key_value(self, text):
        """index 식 → (구체 키 문자열, 값을 준 슬롯 키) / 바꿀 수 없으면 (None, None)."""
        t = text.strip()
        if t.replace(" ", "") == "address(this)":
            return "self", None                  # (d1-c.3) 형변환 벗기기보다 먼저 — 예전엔 `this` 로 벗겨 path_expr 이 됐다
        m = re.fullmatch(r"(u?int\d*|bytes(\d+))\s*\((.+)\)", t)
        if m:
            # (d1-c.3) 정수·bytesN 형변환 — 안쪽 값을 그 타입의 구체 키로(bytesN(uint) = big-endian N 바이트, 키는 왼쪽 정렬 hex)
            v, src = self._key_value(m.group(3))
            if v is None:
                return None, None
            if v in self.addresses:
                h = self.addresses[v].get("hex")
                if not (isinstance(h, str) and h.startswith("0x")):
                    return None, None
                v = str(int(h, 16))
            if not re.fullmatch(r"-?\d+|0x[0-9a-fA-F]+", v):
                return None, None
            if m.group(2):
                nb = int(m.group(2))
                n = int(v, 0) if not v.startswith("0x") or len(v) <= 2 + 2 * nb else None
                if n is None:
                    return None, None
                return "0x" + format(n % (1 << (8 * nb)), "0%dx" % (2 * nb)), src
            return str(int(v, 0)), src
        # (2026-12-10) 한정 이름 형변환(`DataTypes.InterestRateMode(x)` — enum)도 안쪽 값
        m = re.fullmatch(r"(?:address|payable|(?:[A-Za-z_$][\w$]*\.)?[A-Z][A-Za-z0-9_$]*)\((.+)\)", t)
        if m and not _ZERO_ADDR.match(t.replace(" ", "")):
            return self._key_value(m.group(1))   # 형변환 `address(CToken(x))` = 안쪽 값(주소는 형변환해도 같은 값)
        if _ZERO_ADDR.match(t.replace(" ", "")):
            return "zero", None
        if t in _SENDER_GLOBALS:
            return "sender", t
        if t == "address(this)":
            return "self", None
        if re.fullmatch(r"\d+", t):
            return t, None
        m = re.fullmatch(r"(.+?)\s*([+-])\s*(\d+)", t)
        if m and m.group(1).count("(") == m.group(1).count(")") and m.group(1).count("[") == m.group(1).count("]"):
            # (2026-12-10) 동등 키의 `칸 ± 상수`(`ownerToNFTokenIdList[o][ownerToNFTokenCount[o] - 1]`) — 왼쪽 값은 이 케이스가 그 칸에
            #   넣은 정수. 음수가 되면(0.8 에서는 revert) 경로를 만들지 않는다.
            v, src = self._key_value(m.group(1))
            if v is not None and re.fullmatch(r"\d+", v):
                r = int(v) + int(m.group(3)) if m.group(2) == "+" else int(v) - int(m.group(3))
                return (str(r), src) if 0 <= r < 1 << 256 else (None, None)
            return None, None
        if t in self.constants and t not in self.env:
            return str(self.constants[t]), None      # (d1-c.3) 상수 이름 — 값은 엔진이 선언에서 정한 한 값
        # 이름 하나든 다른 슬롯 경로든(`numCheckpoints[delegates[user]]` 의 `delegates[user]`) 그 슬롯에 정한 진입값을 쓴다
        if t in self.env and not isinstance(self.env[t], dict):
            v = self.env[t]
            return (str(v).lower() if isinstance(v, bool) else str(v)), t
        return None, None

    def to_path(self, key):
        """IQDebug 슬롯 키 → (baseline 경로 — index 는 진입 구체값, 바꿀 수 없음, index 출처 슬롯들)."""
        from engine_api import _parse_label
        root, accs = _parse_label(key)
        out, unresolved, sources = root, False, []
        for kind, x in accs:
            if kind == "member":
                out += "." + x
            elif kind == "index":
                v, src = self._key_value(x)
                if v is None:
                    unresolved, v = True, x
                elif src is not None:
                    sources.append(src)
                out += "[%s]" % v
            else:
                out += "()"
        return out, unresolved, sources

    def _recv_alias(self, text):
        """수신자 식 → 주소 별칭 | None. 상수 주소(`IKeep3rV1 constant KP3R = IKeep3rV1(0x…)`)는 리터럴 별칭(27-37 (2))."""
        v, _src = self._key_value(text)
        if v in self.addresses:
            return v
        if isinstance(v, str) and re.fullmatch(r"\d+", v) and int(v) > 0:
            n = int(v)
            return self.id_alias.get(n) or self._literal_alias(n)
        if v is None and "(" in text:
            # (I-115 (사)) 수신자가 외부 반환 칸(그 struct 필드)으로 풀린 꼴 — 형변환을 벗기고 인자를 뗀 꼴이 이 케이스의 칸 하나와 맞으면 그 칸 값
            t = text.replace(" ", "")
            while True:
                m = re.fullmatch(r"(?:address|payable|(?:[A-Za-z_$][\w$]*\.)?[A-Z][A-Za-z0-9_$]*)\((.+)\)", t)
                if not m or m.group(1).count("(") != m.group(1).count(")"):
                    break
                t = m.group(1)
            # (v23 §3-6 M4) v23 키는 안쪽 외부 반환 키를 글자 그대로 담는다(설계 3 절 1) — 인자를 떼지 않고 같은 글의 칸을 찾는다
            if t in self.env and self.env[t] in self.addresses:
                return self.env[t]
        return None

    def _iq_value_key(self, key):
        """변수 방식 키 → IQDebug 값 방식 키(index 를 구체값으로: 정수 십진수, 주소 `address(id)`)."""
        from engine_api import _parse_label
        root, accs = _parse_label(key)
        out = root
        for kind, x in accs:
            if kind == "member":
                out += "." + x
            elif kind == "index":
                v, _src = self._key_value(x)
                if v is None:
                    return None
                if v in self.addresses:
                    v = "address(%d)" % self.addresses[v]["id"]
                out += "[%s]" % v
            else:
                return None
        return out

    def emit(self):
        # (d2-b.18, 2026-12-16 검증 세션 전달 tv7 LinearInterestModel.calculateInterestAmount, LOG_impl I-160) 파라미터는 **위치**로 싣는다 — 예전엔
        #   이름을 열쇠로 써서 이름 없는 파라미터 둘 이상(`f(uint256, bool)`)이 한 행으로 합쳐져 케이스 params 가 시그니처보다 짧았다(하네스 H1
        #   function_not_found). 이름 없는 파라미터는 함수 안에서 읽을 수 없어 칸이 없다 — 행은 이름 "" 로 남고 값은 없다(타입 기본값).
        #   칸·길이 행을 붙일 때만 이름으로 찾는다(이름 있는 파라미터만).
        params_list = [{"name": p["name"], "type": p["type"]} for p in self.f["params"]]
        params_out = {p["name"]: e for p, e in zip(self.f["params"], params_list) if (p.get("name") or "").strip()}
        state, externals, rng = [], [], []
        # (baseline B-2026-12-15-532, 검증 전달 — LOG_impl 이어서 215 range_missing) mapping 한 개에 한 방식: 변수 방식 칸을 값 방식 열쇠로 바꾸는
        #   표를 여기 한 곳에서 정한다(key → vk, 만들 수 없으면 None). 예전엔 iqdebug 열쇠만 아래 고리에서 vk 로 바꾸고 range.vars·index_fixed·state·
        #   params fields 의 slot 은 바꾸기 전 key 를 써서, range.vars slot 이 iqdebug 에 없었다(v23 2,653 중 8 케이스, run_iq KeyError) —
        #   iqdebug_values 는 그 칸을 말없이 폭 0 으로 두었다. 이제 출력의 slot 은 모두 vkey 를 거친다(_vk)
        vkey = {}
        for s, key, val in self.placed:
            if getattr(s, "containerKind", None) == "mapping" and s.container in self.to_value_mode and not F._literal_indexes(key):
                vkey[key] = self._iq_value_key(key)
        _vk = lambda k: vkey.get(k, k)
        # (B-532, 검증 회신 21:07 2) 바꾼 열쇠가 다른 칸의 열쇠와 같은 칸(구체 키 m[5] 가 있고 m[i] 의 i 도 5 — 기준점의 guard_equal 등)이면
        #   예전엔 iqdebug 를 말없이 덮고 state 행 둘이 같은 칸을 가리켰다(range.vars 는 옛 키). 같은 칸 맞추기(unify_cells)가 값을 같게 했으면
        #   뒤 칸을 앞 칸에 합친다(행·범위·폭 0 을 내지 않음). 같은 칸 기록은 unify_cells 와 같은 목록(self.unified → 케이스 same_cell, 27-33 사유
        #   판정·27-39 옮기기)에 — 값이 처음부터 같아 unify 가 적지 않았으면 여기서 적는다. 값이 다르면 값을 잃으므로 멈춘다
        claim, vk_merged = {k_: k_ for _s, k_, _v in self.placed if k_ not in vkey}, {}
        for s, key, val in self.placed:
            vk = vkey.get(key)
            if vk is None:
                continue
            if vk in claim:
                own = claim[vk]
                if self.env.get(own) != self.env.get(key):
                    raise ValueError("값 방식 열쇠 겹침에 값이 다름(B-2026-12-15-532): %s → %s(%r ≠ %s %r)"
                                     % (key, vk, self.env.get(key), own, self.env.get(own)))
                vk_merged[key] = own
                if not any(u.get("slot") == key and u.get("same_cell_as") == own for u in self.unified):
                    self.unified.append({"slot": key, "same_cell_as": own, "path": self.to_path(key)[0]})   # unify 행과 같은 꼴(CASE_SCHEMA same_cell)
            else:
                claim[vk] = key
        range_keys, index_fixed = set(), []
        for s, key, val in self.placed:
            if self.iq[key].get("t") == "interval" and s.kind in ("Param", "StateVar"):
                if key in vk_merged or (key in vkey and vkey[key] is None):
                    continue                                     # 값 방식 열쇠를 만들 수 없는 칸 — 아래에서 unfilled 로 간다
                k = self.index_kind(key, s.kind)
                if k:
                    index_fixed.append({"slot": _vk(key), "kind": k})   # 규칙 A — 폭 0
                else:
                    range_keys.add(key)
        # (2026-12-11, I-25) 같은 배열의 길이 행은 하나 — 엔진 길이 = 넣은 원소의 가장 큰 index + 1 이므로 그 배열에 넣은 원소 수의 최댓값.
        #   예전엔 같은 배열의 원소 칸마다 같은 길이 행이 따로 나갔다(값이 같아 하네스는 합쳤지만 중복).
        _lens = {}
        for s, container, n in self.array_lengths:
            k = str(container).replace(" ", "")
            if k not in _lens or n > _lens[k][2]:
                _lens[k] = (s, container, n)
        for s, container, n in _lens.values():
            cpath, une, src = self.to_path(container)
            ent = {"path": cpath, "length": n, **({"path_expr": True} if une else {}),
                   **({"index_sources": src} if src else {}),
                   "slot": str(container)}         # (④ baseline 물음 2) 엔진 칸 키 — mapping 안 배열처럼 path 와 엔진 열쇠가 다를 때 하네스가 찾는다
            if s.kind == "StateVar":
                state.append(ent)
            elif s.kind == "Param":
                p = params_out.get(container.split("[")[0].split(".")[0])
                if p is not None:
                    p.setdefault("fields", []).append(ent)
        for s, key, val in list(self.placed):
            # mapping 한 개에 한 방식 — 변수 방식 슬롯을 값 방식 키로
            if key in vkey:
                vk = vkey[key]
                iq = self.iq.pop(key)
                if vk is None:
                    self.unfilled.append({"slot": key, "reason": "같은 mapping 에 값 방식 입력이 있어 구체 키가 필요한데 만들 수 없다"})
                    continue
                if key in vk_merged:
                    continue                                 # 앞 칸(vk_merged[key])과 같은 칸·같은 값 — 위 표에서 합침
                if vk in self.iq and vk != key:              # 위 표가 겹침을 다 걸렀어야 한다(값 다르면 위에서 멈춤) — -O 로 빠지지 않게 raise
                    raise ValueError("값 방식 열쇠 겹침이 표에서 빠짐(B-2026-12-15-532): %s → %s" % (key, vk))
                self.iq[vk] = iq
            rv = {"slot": _vk(key), "value": val} if not isinstance(val, dict) else {"slot": _vk(key), **val}
            if s.kind == "IReturn":
                # (v24) 행 = 엔진 칸 하나 = 이름 하나 = 소스 자리 목록(CASE_SCHEMA v24 (1)). 경로(to_path)는 쓰지 않는다 — 자리 번호 이름(`글#k`)은
                #   칸 경로 글이 아니다
                info = self.ext_info.get(key) or {}
                row = {"group": "CG2", **rv, "site_named": bool(info.get("site_named", getattr(s, "siteNamed", False))),
                       "sites": info.get("sites") or [], "call": info.get("call") or {"function": None},
                       **({"type": info["type"]} if info.get("type") else {})}     # (④ baseline 물음 1) 반환 접근 끝의 solc 타입 글
                if "receiver_expr" in info:
                    row["receiver_expr"] = info["receiver_expr"]
                    if info.get("receiver_why"):
                        row["receiver_why"] = info["receiver_why"]
                externals.append(row)
                if key in range_keys:
                    rng.append({"slot": key, "center": val, "signed": bool(s.signed), "bits": s.bits or 256,
                                **({"boundary": self.plan.info[key]} if key in self.plan.info else {})})
                continue
            path, une, src = self.to_path(key)
            # (d1-c.1) 인덱스 변수가 폭 0 이라 범위 변수가 키를 바꾸는 일은 없다 — 생기면 규칙 A 분석이 놓친 것(생성 오류로 센다)
            extra = {**({"path_expr": True} if une else {}), **({"index_sources": src} if src else {}),
                     **({"reinstantiate": True} if set(src) & range_keys else {})}
            if s.kind == "Param":
                root = key.split("[")[0].split(".")[0]
                p = params_out.get(root)
                if p is not None and key == root:
                    p.update({"value": val} if not isinstance(val, dict) else {k: v for k, v in rv.items() if k != "slot"})
                elif p is not None:
                    ft = self._field_type(key)        # (④ baseline 물음 1) 필드 끝의 solc 타입 글(데이터 위치 말 뺌) — 정하지 못하면 싣지 않음
                    p.setdefault("fields", []).append({"path": path, **extra, **rv, **({"type": ft} if ft else {})})
            elif s.kind == "StateVar":
                state.append({"path": path, **extra, **rv})
            if key in range_keys:
                rng.append({"slot": _vk(key), "center": val, "signed": bool(s.signed), "bits": s.bits or 256,
                            **({"boundary": self.plan.info[key]} if key in self.plan.info else {})})
        # (v24, IRETURN_WHOLE_HARNESS 2-5) 예전의 "받는 주소를 못 푼 행 묶음 비우기"(I-115 (사)·I-116 (나))는 뺐다 — 하네스가 실행된 호출을 자리로 묶으므로
        #   받는 주소로 길을 가르지 않는다. 같은 (to, calldata)에 다른 값이면 하네스가 cg2_site_collision 으로 멈춘다(C-51).
        # (v24) 비운 행 = 값 없는 행(하네스는 놓지 않고 센다) — 자리를 다른 호출과 나누는데 calldata 로 고를 수 없는 행
        for k in sorted(self.ext_blank):
            info = self.ext_info.get(k) or {}
            externals.append({"group": "CG2", "slot": k, "value": None, "site_named": bool(info.get("site_named")),
                              "sites": info.get("sites") or [], "call": info.get("call") or {"function": None},
                              **({"type": info["type"]} if info.get("type") else {})})
        # (v24 (3)) 실행 환경 행 — 조회의 받는 쪽·인자로만 읽혀 칸이 아닌 뿌리. 지금 행 꼴(state·params·fields)에 env = receiver | arg 를 더한다.
        #   iqdebug 에는 넣지 않는다(IQDebug 에서는 ⊤ — S1 (가)). 받는 쪽 = 어떤 행의 receiver_expr 잎인 뿌리
        # (B-2026-12-15-483) 받는 쪽 = 값 식(rexpr) 잎 ∪ 받는 쪽 AST 부분식의 식별자 잎(callee 파라미터 치환 뒤, 쓰기·반복 무시 — _recv_roots_ast).
        #   예전엔 rexpr 잎만 보아, 호출 전에 다시 쓰인 뿌리(27-63 unres)·바꾸지 못한 받는 쪽은 잎이 없어 "arg" 로 적혔다(wroteThenElse·wroteInBranch·wroteInLoop 의 tokW)
        recv_val = getattr(self, "_recv_roots", set())
        recv = recv_val | getattr(self, "_recv_roots_ast", set())
        self.env_role_from_ast = sorted({r["slot"] for r in self.env_rows
                                         if r["cls"] != "GlobalVar" and r["slot"] in recv and r["slot"] not in recv_val}
                                        | {e_["slot"] for e_ in self.env_ext if e_["slot"] in recv and e_["slot"] not in recv_val})
        for r in self.env_rows:
            k, v = r["slot"], r["value"]
            if r["cls"] == "GlobalVar":
                continue                                # 문맥 전역 — context 로 간다(아래)
            role = "receiver" if k in recv else "arg"
            if r["cls"] == "StateVar":
                path, une, src = self.to_path(k)
                state.append({"path": path, "slot": k, "value": v, "env": role,
                              **({"path_expr": True} if une else {}), **({"index_sources": src} if src else {})})
            else:
                root = k.split("[")[0].split(".")[0]
                p = params_out.get(root)
                if p is None:
                    self.env_skipped.append({"slot": k, "why": "param_not_found"})
                elif k == root:
                    p.update({"value": v, "env": role})
                else:
                    path, une, src = self.to_path(k)
                    p.setdefault("fields", []).append({"path": path, "slot": k, "value": v, "env": role,
                                                       **({"type": r["type"]} if r.get("type") else {}),
                                                       **({"path_expr": True} if une else {}), **({"index_sources": src} if src else {})})
        # (B-456) 칸 아닌 안쪽 조회(arg_only)의 실행 환경 행 — 외부 반환 행 꼴 + env(받는 쪽 안이면 receiver, 인자 안이면 arg). iqdebug 에는 없다
        for e_ in self.env_ext:
            k = e_["slot"]
            info = self.ext_info.get(k) or {}
            externals.append({"group": "CG2", "slot": k, "value": e_["value"], "env": "receiver" if k in recv else "arg",
                              "site_named": bool(info.get("site_named")), "sites": info.get("sites") or [],
                              "call": info.get("call") or {"function": None}, **({"type": info["type"]} if info.get("type") else {})})
        ir_sum = {"rows": len(externals), "site_named": sum(1 for x in externals if x.get("site_named")),
                  "blank": len(self.ext_blank), "ext_same_call_unified": self.ext_same_call_unified,
                  "env_rows": {"receiver": sum(1 for r in self.env_rows if r["cls"] != "GlobalVar" and r["slot"] in recv),
                               "arg": sum(1 for r in self.env_rows if r["cls"] != "GlobalVar" and r["slot"] not in recv),
                               "context": sum(1 for r in self.env_rows if r["cls"] == "GlobalVar"),
                               "lookup": len(self.env_ext),
                               # (B-2026-12-15-483) AST 잎으로만 받는 쪽이 된 행 수(예전 규칙이면 "arg" — 데이터셋 재생성 때 같은 뿌리의 꼴을 센다)
                               "receiver_from_ast": len(self.env_role_from_ast)},
                  **({"env_skipped": self.env_skipped} if self.env_skipped else {})}
        if getattr(self, "ext_cross", None) and any(self.ext_cross.values()):
            self.ext_cross_out = {k: v for k, v in self.ext_cross.items() if v}
        range_out = {"vars": rng, "index_fixed": index_fixed}
        if self.rule_a_unknown:
            # (설계 §15, 사용자 결정 2026-12-02) 규칙 A 분류가 완전하지 않은 함수는 범위 실험에서 뺀다 — 폭 0(w = 0) 케이스로만 쓴다
            range_out = {"vars": [], "index_fixed": index_fixed, "excluded": "rule_a_unknown", "unknown": self.rule_a_unknown}
        if vkey:
            def _vk_tree(x):
                if isinstance(x, dict):
                    return {k_: (_vk(v_) if k_ == "slot" and isinstance(v_, str) else _vk_tree(v_)) for k_, v_ in x.items()}
                if isinstance(x, list):
                    return [_vk_tree(v_) for v_ in x]
                return x
            externals = [{**e_, **({"call": _vk_tree(e_["call"])} if isinstance(e_.get("call"), dict) else {})} for e_ in externals]
            for r_ in rng:                                   # 경계 기록의 관계 상대 칸도 같은 열쇠로(정보용 — 하네스·run_iq 는 읽지 않음)
                if isinstance(r_.get("boundary"), dict) and r_["boundary"].get("relation") in vkey:
                    r_["boundary"] = {**r_["boundary"], "relation": _vk(r_["boundary"]["relation"])}
        # (B-532, 검증 메모) 조건 없이 늘 — 범위 칸·폭 0 칸의 slot 은 iqdebug 열쇠여야 한다(run_iq·하네스가 그 열쇠로 찾음). -O 로 빠지지 않게 raise
        lost = sorted({r_["slot"] for r_ in rng + index_fixed if r_["slot"] not in self.iq})
        if lost:
            raise ValueError("범위·폭 0 칸이 iqdebug 열쇠에 없다(B-2026-12-15-532): %s" % lost)
        bsum = self.plan.summary()
        if vkey:                                             # 경계 요약(정보용)의 칸 열쇠도 같은 표로
            bsum = {**bsum, "centers": {_vk(k_): ({**v_, "relation": _vk(v_["relation"])} if isinstance(v_, dict) and "relation" in v_ else v_)
                                        for k_, v_ in bsum["centers"].items()}}
        return _leak_checked({"addresses": self.addresses, "sender": "sender", "value": self.env.get("msg.value", 0),
                "context": {**{k: self.env[k] for k in CONTEXT if k in self.env},
                            # (27-40 (사)) 대상 잔고 — 하네스가 대상 주소에 놓는다(필드 이름은 iqdebug 키와 같게)
                            **({"address(this).balance": self.env["address(this).balance"]}
                               if "address(this).balance" in self.env else {})},
                "params": params_list, "state": state, "externals": externals,
                "unfilled": self.unfilled, "entry_keyed": self.entry_keyed, "range": range_out, "boundary": bsum,
                # (v23 §3-6 A1·C-2) 교차 확인 — AST 외부 호출 글이 엔진 칸 키에 없음 / 엔진 키에 맞는 AST 지점이 없음(조용히 버리지 않고 센다)
                **({"ireturn_cross": self.ext_cross_out} if getattr(self, "ext_cross_out", None) else {}),
                # (v24) 외부 반환 행 요약(CASE_SCHEMA v24 (4))
                "ireturn_summary": ir_sum,
                "iqdebug": self.iq})

    def unify_cells(self):
        """(d1-b.2) 같은 구체 칸을 가리키는 키들은 같은 값 — 주소 묶음으로 `m[a]` 와 `m[msg.sender]` 가 같은 칸이 되면 앞의 값으로 맞춘다
        (외부 검토 라운드 10 Q5 — 구체 위치별 충돌 검사). 예전엔 "디버그 입력 모순" 으로 케이스가 무효가 됐다.
        (v24 (4), IRETURN_WHOLE_HARNESS 3-3) 외부 반환 칸은 칸 값·실행 환경 값 아래에서 같은 (받는 주소, σ, 인자 값, 반환 접근)이 되는 이름 있는 행끼리
        같은 값 — 입력 고르기다(개발자도 같은 값을 줄 수 있다). 맞춘 묶음 수 = ext_same_call_unified. 외부 반환 값을 맞추면 그 값을 받는 쪽·인자로 쓰는
        행이 바뀌므로 행 정보를 다시 셈한다(두 번째 셈에서 또 맞출 것이 생기면 unify_unstable 로 센다)."""
        self._prepare_ext_rows()
        ext_changed = self._unify_pass()
        if ext_changed:
            self._prepare_ext_rows()
            if self._unify_pass(count=False):
                self.ext_cross.setdefault("unify_unstable", []).append(len(self.unified))
        self._apply_ext_drops()

    def _unify_pass(self, count=True):
        """unify_cells 한 번. 반환: 외부 반환 칸 값을 바꿨는가."""
        gone = {k for k, _r in self._ext_drop} | set(self.ext_blank)
        seen, ext_changed, groups = {}, False, set()
        for i, (s, key, val) in enumerate(self.placed):
            if isinstance(val, dict) or key in gone:
                continue
            if s.kind == "IReturn":
                # (v24) 같은 (받는 쪽 주소, σ, 인자 값, 반환 접근) = 같은 (to, calldata) 의 같은 word — 엔진의 같은 호출 진단과 같은 규칙.
                #   받는 주소를 모르거나(받는 쪽 뿌리를 경로로 적지 못함) 인자 값을 계산하지 못했거나 자리 번호 이름 행이면 묶지 않는다
                info = self.ext_info.get(key) or {}
                ci = info.get("call") or {}
                if info.get("site_named") or not ci.get("receiver_address") or ci.get("args") is None \
                        or any(a.get("value") is None for a in ci["args"]):
                    continue
                path = json.dumps([ci["receiver_address"], ci.get("sig") or ci.get("function"), [a.get("value") for a in ci["args"]],
                                   ci.get("tail")], sort_keys=True, default=str)
            else:
                if not _parse_label(key)[1]:
                    continue
                path, une, _src = self.to_path(key)
                if une:
                    continue
            if path in seen and seen[path][1] != val:
                first_key, first_val = seen[path]
                self.placed[i] = (s, key, first_val)
                self.env[key], self.iq[key] = first_val, dict(self.iq[first_key])
                self.unified.append({"slot": key, "same_cell_as": first_key, "path": path})
                if s.kind == "IReturn":
                    ext_changed = True
                    groups.add(path)
            else:
                seen.setdefault(path, (key, val))
        if count:
            self.ext_same_call_unified += len(groups)
        return ext_changed

    # ── (④ baseline 물음 1) AST 타입 글 ──
    @staticmethod
    def _strip_loc(ts):
        ts = re.sub(r" (?:storage ref|storage pointer|memory|calldata|storage|pointer|ref|slice)\b", "", str(ts or "")).strip()
        return "address" if ts == "address payable" else ts

    def _struct_def(self, canon):
        cache = getattr(self, "_struct_cache", None)
        if cache is None:
            cache = self._struct_cache = {n.get("canonicalName"): n for n in self.walk.ast.nodes.values()
                                          if n.get("nodeType") == "StructDefinition"}
        return cache.get(canon)

    def _walk_type(self, ts, accs):
        """타입 글 ts 에서 접근(멤버·index)을 따라 내려간 끝 타입 글 | None."""
        for kind, x in accs:
            ts = self._strip_loc(ts)
            if kind == "member":
                m = re.fullmatch(r"struct (\S+)", ts)
                sd = self._struct_def(m.group(1)) if m else None
                mem = next((v for v in (sd or {}).get("members") or [] if v.get("name") == x), None)
                if mem is None:
                    return None
                ts = (mem.get("typeDescriptions") or {}).get("typeString")
            elif kind == "index":
                if ts.startswith("mapping("):
                    body, depth = ts[len("mapping("):-1], 0
                    for i in range(len(body) - 1):
                        depth += {"(": 1, ")": -1}.get(body[i], 0)
                        if depth == 0 and body[i:i + 4] == " => ":
                            ts = body[i + 4:]
                            break
                    else:
                        return None
                elif ts.endswith("]"):
                    ts = ts[:ts.rindex("[")]
                elif ts == "bytes" or re.fullmatch(r"bytes\d+", ts):
                    ts = "bytes1"
                else:
                    return None
            else:
                return None
        return self._strip_loc(ts) or None

    def _field_type(self, key):
        """대상 함수 파라미터 필드 칸 키(`p.list[k].a`) → 끝 타입 글 | None."""
        if self.walk is None:
            return None
        from engine_api import _parse_label
        try:
            root, accs = _parse_label(key)
        except Exception:                       # noqa: BLE001
            return None
        pd = next((x for x in (self.walk.fn.get("parameters") or {}).get("parameters", []) if x.get("name") == root), None)
        if pd is None:
            return None
        return self._walk_type((pd.get("typeDescriptions") or {}).get("typeString"), accs)

    def _ret_type(self, d, tail):
        """interface 함수 선언 d 의 반환 + 반환 접근 꼬리(`.tok`·`[0]`) → 끝 타입 글 | None. 반환이 둘 이상이면 꼬리의 첫 [i] 가 그 자리를 고른다."""
        from engine_api import _parse_label
        rets = [(x.get("typeDescriptions") or {}).get("typeString") for x in ((d or {}).get("returnParameters") or {}).get("parameters", [])]
        if not rets:
            return None
        try:
            accs = _parse_label("x" + tail)[1] if tail else []
        except Exception:                       # noqa: BLE001
            return None
        if len(rets) > 1:
            if not accs or accs[0][0] != "index" or not re.fullmatch(r"\d+", str(accs[0][1]).strip()) or int(accs[0][1]) >= len(rets):
                return None
            return self._walk_type(rets[int(accs[0][1])], accs[1:])
        return self._walk_type(rets[0], accs)

    def _ext_sites(self, key):
        """(④ D-1) 엔진 IReturn 칸의 호출 부분 키(v24: 칸 메타 ireturnCall — 반환 접근을 뺀 글, 표 행의 key 와 같아야 한다; 옛 글자 맞추기는 칸 키) →
        (AST 외부 호출 기록들(arg_only 행이면 `_arg_only` 표시), 반환 접근 꼬리(옛 글자 맞추기만) | None, 실패 까닭 | None).
        그 key 의 엔진 자리마다 서명(site)·사슬(chain)이 같은 AST 기록 하나를 찾는다 — 엔진 이름이 시작 값이라 AST 원문과 글이 다를 수 있다(DECISIONS 55 1층).
        까닭: site_table_missing(표 없음) · site_unmatched(맞는 AST 기록 없음 또는 키에 맞는 엔진 자리 없음) · site_ambiguous(엔진 차례를 못 정함·AST 기록 둘 이상)."""
        w = self.walk
        if w is None:
            return [], None, "site_unmatched"
        if self.legacy_site_match:
            self.ext_cross["legacy_site_match"] = self.ext_cross.get("legacy_site_match", 0) + 1
            recs, tail = self._ext_sites_text(key)
            return recs, tail, (None if recs else "site_unmatched")
        if self.ireturn_sites is None:
            return [], None, "site_table_missing"
        # (v24) 칸의 호출 부분 키(엔진 ireturnCall)와 표 행의 key 가 **같은** view 행만 — 글 앞부분 맞추기(startswith)를 쓰지 않는다.
        #   arg_only 행(바깥 조회의 인자 안 — 칸을 내지 않음)도 같은 키면 같은 호출이라 같은 값을 받는다(엔진 찾기 표와 같다) — 자리에 넣는다
        cand = [r for r in self.ireturn_sites if r.get("key") == key and r.get("view", True)]
        if not cand:
            return [], None, "site_unmatched"
        recs = []
        for r in cand:
            if (r.get("site") or [None] * 4)[3] is None:
                return [], None, "site_ambiguous"
            m, seen = [], set()
            for c in w.iface_calls:
                if c.get("site") == r["site"] and c.get("chain") == r["chain"] and id(c["node"]) not in seen:
                    seen.add(id(c["node"]))
                    m.append(c)
            if not m:
                return [], None, "site_unmatched"
            if len(m) > 1:
                return [], None, "site_ambiguous"
            recs.append({**m[0], "_arg_only": bool(r.get("arg_only"))})
        return recs, None, None

    def _ext_sites_text(self, key):
        """(옛 글자 맞추기 — 시험 전용, legacy_site_match) AST 기록의 key 글 + 반환 접근. 공백까지 같은 글로, 못 찾으면 공백을 뺀 글로 한 번 더."""
        w = self.walk
        for norm in (lambda t: t, lambda t: t.replace(" ", "")):
            k = norm(key)
            recs = [c for c in w.iface_calls if c.get("key") is not None and k.startswith(norm(c["key"]))
                    and k[len(norm(c["key"])):][:1] in ("", ".", "[")]
            if recs:
                n = max(len(norm(c["key"])) for c in recs)
                recs = [c for c in recs if len(norm(c["key"])) == n]
                return recs, (k[n:] or None)
        return [], None

    def _prepare_ext_rows(self):
        """(v24 통째, DECISIONS D2-73·C-51 — CASE_SCHEMA v24 (1)·(4), IRETURN_WHOLE_HARNESS 2 판) 값을 받은 IReturn 칸(구체 키 — 배열 원소 칸 포함)마다
        행 정보. 한 행 = 엔진 칸 하나 = 이름 하나 = 소스 자리 목록:
          sites[{file, src, line}] — 엔진 자리 표에서 그 칸의 호출 부분 키(ireturnCall)와 같은 키의 view 행마다 찾은 AST 호출 마디(서로 다른 호출식),
          site_named(엔진 siteNamed — 이름이 `틀#k`),
          call{function, sig(엔진 ireturnSig — σ), selector, canonical(엔진 ireturnCanon), tail(엔진 ireturnTail), returns(엔진 ireturnReturns — ρ)};
          이름 있는 행만 call 에 receiver·receiver_address·args[{text, type, value, expr}] 와 행 receiver_expr 를 더한다.
        인자 값은 칸 값·실행 환경 값으로 계산한다(ext_expr). 계산하지 못한 행은 그 행의 자리를 다른 호출(정규 글이 다른 행)과 나눌 때만 비운다
        (하네스가 calldata 로 골라야 하는 자리 — 사유 ireturn_arg_unresolved). 자리 번호 이름 행이 다른 호출과 자리를 나누면 인자가 없어 고를 수 없으므로
        비운다(ireturn_site_named_shared). 엔진 자리와 맞는 AST 지점이 없으면 행을 빼고 사유를 남긴다(예전과 같다).
        여기서는 비울 것을 정하기만 한다(self._ext_drop·self.ext_blank) — 빼기는 _apply_ext_drops(unify_cells 뒤 다시 셈해도 같은 결과)."""
        import z3_ast as Z3A
        from ext_expr import Conv, Unresolved, evaluate, arg_abi_type, call_selector, param_abi_type, ARG_LEAF
        from ast_conds import _fmt_atom
        self.ext_info, self.ext_cross = {}, {"ast_key_not_slot": [], "engine_key_no_ast": []}
        self.ext_blank, self._ext_drop = {}, []
        lens = {str(c).replace(" ", "") + ".length": int(n) for _s, c, n in self.array_lengths}
        sender = self.env.get("msg.sender", "sender")
        fixed_vals = {"this": "self", "address(this)": "self", "msg.sender": sender, "tx.origin": "sender", **CONTEXT}

        def val_of(lb):
            if lb in self.env:
                return self.env[lb]
            if lb in fixed_vals:
                return fixed_vals[lb]
            if lb in lens:
                return lens[lb]
            raise Unresolved("slot_unfilled")

        def is_slot(lb):
            return lb in self.env or lb in fixed_vals

        def leaves(e, out):
            if isinstance(e, dict):
                if "slot" in e and len(e) == 1:
                    out.add(e["slot"])
                for v in e.values():
                    leaves(v, out)
            elif isinstance(e, list):
                for v in e:
                    leaves(v, out)
            return out

        tr = Z3A.Tr(self.walk, is_slot, set(fixed_vals), typed=True) if self.walk is not None else None
        conv = Conv(is_slot, {k[:-len(".length")] for k in lens}, addr_lit=self._literal_alias)
        engine_keys = {sl.key for sl in self.slots if sl.kind == "IReturn"} | {e["slot"] for e in self.env_ext}
        if self.walk is not None:
            # (baseline B-2026-12-15-509) 대조는 옛 AST 글(key_ast — 엔진 표를 붙이기 전 글)로 — 붙인 뒤 key 는 엔진 key 다
            _ka = [c.get("key_ast", c.get("key")) for c in self.walk.iface_calls]
            self.ext_cross["ast_key_not_slot"] = sorted({ka for ka in _ka if ka is not None
                                                         and not any(k == ka or k.startswith(ka) and k[len(ka):][:1] in (".", "[")
                                                                     for k in engine_keys)})
        if self.walk is not None and getattr(self.walk, "engine_key_miss", None):
            # (baseline B-2026-12-15-509) 엔진 자리 표로 이름을 짓지 못한 외부 조회 마디 수(사유별) — 그 마디는 z3 단계에서 불투명(같은 사유)
            self.ext_cross["engine_key_miss"] = dict(sorted(self.walk.engine_key_miss.items()))
        if self.walk is not None and getattr(self.walk, "engine_key_fallback", 0):
            self.ext_cross["engine_key_fallback"] = self.walk.engine_key_fallback   # 대체 규칙(자리 하나의 키 하나)이 쓰인 수
        self._recv_roots = set()                 # 받는 쪽 식의 slot 잎 — 실행 환경 행의 env = receiver | arg 를 가른다
        # (B-2026-12-15-483) 받는 쪽 AST 부분식의 식별자 잎 — 값 계산(rexpr)과 떼어 역할만 정한다. 쓰기(written)·반복(loops)을 보지 않고 트리를 만들어
        #   ref 잎의 글을 모은다(callee 파라미터 치환·지역 별칭은 Tr._tree 가 따라감). 값·주소는 바꾸지 않는다
        self._recv_roots_ast = set()

        def ref_labels(t, out):
            if isinstance(t, dict):
                if t.get("t") == "ref" and isinstance(t.get("label"), str):
                    out.add(t["label"])
                for v in t.values():
                    ref_labels(v, out)
            elif isinstance(t, list):
                for v in t:
                    ref_labels(v, out)
            return out
        _rows = {}                             # 값을 받은 IReturn 구체 키 → 칸(배열 원소 칸은 엔진 원소 칸)
        for sl, key, _v in self.placed:
            if sl.kind == "IReturn":
                _rows.setdefault(key, sl)
        for e_ in self.env_ext:
            if e_["slot"] in self.env:            # 앞 셈에서 빠진 것(_apply_ext_drops)은 다시 보지 않는다
                _rows.setdefault(e_["slot"], e_["_sl"])
        why_of = {}
        for key in sorted(_rows):
            sl = _rows[key]
            if getattr(sl, "unnamed", False):
                raise ValueError("unnamed 가 든 IReturn 칸 %s — v24 생성기는 옛 엔진(v23)의 칸을 받지 않는다" % key)
            fk, canon = getattr(sl, "ireturnCall", None), getattr(sl, "ireturnCanon", None)
            if fk is None or canon is None:
                self.ext_cross.setdefault("canon_missing", []).append(key)
                self._ext_drop.append((key, "외부 반환값 칸의 엔진 정규 글이 없다 — 자리·호출을 적을 수 없어 비운다(⊤)"))
                continue
            if self.legacy_site_match:
                recs, _tl, sw = self._ext_sites(key)
            else:
                recs, _tl, sw = self._ext_sites(fk)
            if sw is not None or not recs or tr is None:
                self.ext_cross["engine_key_no_ast"].append(key)
                self._ext_drop.append((key, {"site_table_missing": "외부 반환값 칸의 엔진 자리 표가 없다 — 인자 식을 적을 수 없어 비운다(⊤)",
                                             "site_ambiguous": "외부 반환값 칸의 엔진 자리에 맞는 AST 호출 지점을 하나로 정하지 못했다 — 비운다(⊤)",
                                             }.get(sw, "외부 반환값 칸의 엔진 자리와 맞는 AST 호출 지점이 없다 — 인자 식을 적을 수 없어 비운다(⊤)")))
                continue
            site_named = bool(getattr(sl, "siteNamed", False))
            sites, nodes_main = {}, set()
            for c in recs:
                wh = c.get("where") or self.walk.ast.where(c["node"])
                st_ln = ":".join(str(wh.get("src") or "").split(":")[-2:])
                sites[(wh.get("file"), st_ln)] = {"file": wh.get("file"), "src": st_ln, "line": wh.get("line")}
                if not c.get("_arg_only"):
                    nodes_main.add(id(c["node"]))
            want = getattr(sl, "ireturnSites", None) or 1
            if len(nodes_main) != want and not self.legacy_site_match and not getattr(sl, "_env", False):
                # 엔진 지점 수(arg_only 아닌 호출식)와 AST 호출 마디 수가 다르다 — 행은 남기고 센다(조용히 넘기지 않음)
                self.ext_cross.setdefault("sites_count_mismatch", []).append({"slot": key, "engine": want, "ast": len(nodes_main)})
            if site_named and len(sites) != 1:
                self.ext_cross.setdefault("site_named_multi", []).append(key)
            c = next((x for x in recs if not x.get("_arg_only")), recs[0])
            node, sub = c["node"], c["subst"]
            e = node.get("expression") or {}
            while e.get("nodeType") == "FunctionCallOptions":       # (B-459) 호출 옵션을 벗긴 안쪽이 부르는 함수(ast_conds._note_external 과 같게)
                e = e.get("expression") or {}
            d = self.walk.ast.nodes.get(e.get("referencedDeclaration")) or {}
            params = (d.get("parameters") or {}).get("parameters") or []
            args = list(node.get("arguments") or [])
            names = list(node.get("names") or [])
            if names:
                by = dict(zip(names, args))
                args = [by[p.get("name")] for p in params]
            base = e.get("expression") or {}
            out_args, why, rwhy = [], None, None
            with Z3A._at(self.walk, c["snap"]):
                for a, p in zip(args, params):
                    # (B-353 (c)) enum 인자 = uint8. (B-2026-12-15-363) 잎이 아닌 타입도 선언의 typeName 으로 ABI 글을 적는다
                    pt = param_abi_type(p, self.walk.ast.nodes) or arg_abi_type((p.get("typeDescriptions") or {}).get("typeString"))
                    wt = pt if pt is not None and ARG_LEAF.fullmatch(pt) else None
                    item = {"text": self.walk.render(a, sub, True), "type": pt, "value": None, "expr": None}
                    try:
                        item["expr"] = conv.node(tr.tree(a, sub, c["snap"], c["written"], []), wt)
                        v = evaluate(item["expr"], val_of, self._addr_tab())
                        if v is None:
                            raise Unresolved("reverts_at_base")       # 기준점에서 인자 계산이 되돌림(넘침·0 으로 나눔)
                        item["value"] = v if isinstance(v, (bool, str)) else str(v)
                    except Unresolved as u:
                        item["why"] = str(u)
                        why = why or str(u)
                    if pt in ("string", "bytes") and item.get("why") is None:
                        # (④ baseline 물음 3) 동적 인자는 하네스가 expr 로 계산하지 않는다(dynamic_arg_expr) — expr 은 비우고 까닭을 단다, value 는 남긴다
                        item["expr"], item["why"] = None, "dynamic_arg"
                    out_args.append(item)
                try:
                    rexpr = conv.node(tr.tree(base, sub, c["snap"], c["written"], []), "address")
                except Unresolved as u:
                    rexpr, rwhy = None, str(u)
            self._recv_roots |= leaves(rexpr, set())
            try:
                with Z3A._at(self.walk, c["snap"]):
                    snap0 = dict(c["snap"], loops=frozenset())
                    self._recv_roots_ast |= ref_labels(tr.tree(base, sub, snap0, frozenset(), []), set())
            except Exception as ex_:             # noqa: BLE001 — 역할 잎을 못 모으면 예전 규칙(rexpr 잎)만 남는다. 조용히 넘기지 않고 센다
                self.ext_cross.setdefault("recv_role_tree_failed", []).append({"slot": key, "why": "%s: %s" % (type(ex_).__name__, str(ex_)[:80])})
            # (B-353 (b)) selector = 호출 자리가 가리키는 선언의 functionSelector. σ 는 엔진 ireturnSig — AST 선언으로 만든 글과 견주어 다르면 센다
            sel, sel_why = call_selector(d)
            ptypes = [param_abi_type(p, self.walk.ast.nodes) for p in params]
            sig_ast = ("%s(%s)" % (d.get("name"), ",".join(ptypes))) if d.get("name") and all(t is not None for t in ptypes) else None
            sig = getattr(sl, "ireturnSig", None) or sig_ast
            if getattr(sl, "ireturnSig", None) and sig_ast and sl.ireturnSig != sig_ast:
                self.ext_cross.setdefault("sig_mismatch", []).append({"slot": key, "engine": sl.ireturnSig, "ast": sig_ast})
            call = {"function": e.get("memberName"), "sig": sig, "selector": sel, "canonical": canon,
                    "tail": getattr(sl, "ireturnTail", None) or None, "returns": getattr(sl, "ireturnReturns", None)}
            if sel_why:
                call["selector_why"] = sel_why
            info = {"call": call, "site_named": site_named, "sites": [sites[k] for k in sorted(sites, key=lambda k: (str(k[0]), int(k[1].split(":")[0] or 0)))]}
            rt = self._ret_type(d, call["tail"])        # (④ baseline 물음 1) 외부 반환 행의 반환 접근 끝 타입
            if rt:
                info["type"] = rt
            if not site_named:
                # (④ D-1) 받는 쪽 글 = AST 기록의 진입 이름(recv). 27-63 으로 풀지 못한(unres) 받는 쪽은 글이 없다(주소를 정하지 않음 — DECISIONS 59)
                if c.get("recv_written") == "unres":
                    rtext = None
                elif c.get("recv"):
                    rtext = c["recv"]
                else:
                    rtext = self.walk.render(base, sub, True)
                call["receiver"] = _fmt_atom(rtext) if rtext is not None else None
                call["receiver_address"] = self._recv_alias(call["receiver"]) if call["receiver"] is not None else None
                call["args"] = out_args
                info["receiver_expr"] = rexpr
                if rexpr is None:
                    info["receiver_why"] = rwhy
                if why is not None:
                    why_of[key] = why
            if getattr(sl, "_env", False):
                info["env"] = True
            self.ext_info[key] = info
        # 자리 → 그 자리를 가진 호출(정규 글)들. 다른 호출과 나누는 자리의 행만 calldata 로 골라야 한다(하네스 2-2)
        by_site = collections.defaultdict(set)
        for key, info in self.ext_info.items():
            for s_ in info["sites"]:
                by_site[(s_["file"], s_["src"])].add(info["call"]["canonical"])
        for key in sorted(self.ext_info):
            info = self.ext_info[key]
            shared = any(len(by_site[(s_["file"], s_["src"])]) > 1 for s_ in info["sites"])
            if not shared:
                if key in why_of:
                    self.ext_cross.setdefault("arg_unresolved_kept", []).append(key)
                continue
            if info.get("env") and (info["site_named"] or key in why_of):
                self._ext_drop.append((key, None))           # 칸 아닌 안쪽 조회 — 빈칸이 아니라 env_skipped 로(_apply_ext_drops)
                continue
            if info["site_named"]:
                self.ext_blank[key] = "자리 번호 이름 칸이 다른 호출과 자리를 나눈다 — 인자가 없어 하네스가 calldata 로 고를 수 없으므로 비운다(⊤)"
            elif key in why_of:
                self.ext_blank[key] = ("외부 반환값 칸의 인자 값을 케이스 입력으로 계산하지 못한다(%s) — 자리를 다른 호출과 나눠 calldata 로 고를 수 없어 "
                                       "비운다(⊤)" % why_of[key])

    def _apply_ext_drops(self):
        """(v24) _prepare_ext_rows 가 정한 빼기(행 없음)·비우기(값 없는 행)를 칸 값에 적용한다 — 두 경우 모두 iqdebug·env 에서 빠지고 빈칸 사유가 남는다."""
        envk = {e["slot"] for e in self.env_ext}
        for k, r in self._ext_drop:
            if k in envk:                               # (B-456) 칸 아닌 안쪽 조회의 실행 환경 행 — 빈칸이 아니다(하네스는 기본 응답, 센다)
                self.env.pop(k, None)
                self.ext_info.pop(k, None)
                self.env_skipped.append({"slot": k, "why": "lookup_row_dropped:" + (r or "shared_site_no_args")[:60]})
        self.env_ext = [e for e in self.env_ext if e["slot"] in self.env]
        gone = {k: r for k, r in self._ext_drop if k not in envk}
        gone.update(self.ext_blank)
        if not gone:
            return
        self.placed = [(s_, k, v) for s_, k, v in self.placed if k not in gone]
        for k in sorted(gone):
            self.env.pop(k, None)
            self.iq.pop(k, None)
            self.unfilled.append({"slot": k, "reason": gone[k]})

    # ── 1.5 단계: z3 로 진입 조건 함께 풀기 (2026-12-05, d1-c.7 — DECISIONS B-27-10) ──────────────
    def _hard_conditions(self, plan):
        """정상 출구로 가려면 지켜야 하는 조건(require·assert = 참, "반드시 revert" 갈래만 있는 if = 그 갈래를 피하는 값)을
        충분 조건 z3 식으로. 경계 계획(`BoundaryPlan._run`)과 같은 판정. 원자 여러 개가 한 조건(order)을 나누므로 조건마다 한 번."""
        hard, untranslated, seen = [], [], set()
        for c in self.conditions:
            o = c.get("order")
            if o in seen or not c.get("expr"):
                continue
            seen.add(o)
            kind = c.get("kind")
            if kind in ("require", "assert"):
                want = True
            elif kind in ("if", "else if", "else_if"):
                sfx = "_reverts" if BRANCH_REVERT == "must" else "_may_revert"
                tr, fr = c.get("true" + sfx), c.get("false" + sfx)
                if tr and not fr:
                    want = False
                elif fr and not tr:
                    want = True
                else:
                    continue
            else:
                continue
            parts = _conjuncts(c["expr"]) if want else [c["expr"]]
            wb = set(c.get("written_before") or ())
            for part in parts:
                # (2026-12-06, B-27-12) 조건보다 먼저 쓰였을 수 있는 이름을 읽는 조건은 진입 값 조건이 아니다 — 풀지 않는다
                stale = sorted(ZP.ref_roots(part) & wb)
                if stale:
                    untranslated.append("written-before(%s): %s" % (",".join(stale), _render(part)))
                    continue
                f = plan.formula(part, want)
                (untranslated.append(_render(part)) if f is None else hard.append((f, _render(part))))
        return hard, untranslated

    def z3_adjust(self):
        vars_, where = {}, {}
        for i, (s, key, val) in enumerate(self.placed):
            if isinstance(val, dict) or s.kind == "GlobalVar":
                continue
            vk = s.valueKind
            if vk == "bool" and isinstance(val, bool):
                vars_[key] = {"kind": "bool", "pref": val}
            elif vk == "interval" and isinstance(val, int) and not isinstance(val, bool):
                vars_[key] = {"kind": "int", "signed": bool(s.signed), "bits": s.bits or 256, "pref": val}
            elif vk == "address" and val in self.addresses:
                vars_[key] = {"kind": "addr", "pref": self.addresses[val]["id"]}
            else:
                continue
            where[key] = i
        fixed = {k: v for k, v in self.env.items() if k in CONTEXT and isinstance(v, int) and not isinstance(v, bool)}
        fixed.update({"msg.sender": SENDER_ID, "tx.origin": SENDER_ID, "this": SELF_ID})
        ids = sorted({a["id"] for a in self.addresses.values()})
        plan = ZP.Z3Plan(vars_, fixed, self.constants, addr_domain=ids)
        hard, untranslated = self._hard_conditions(plan)
        res = plan.solve(hard)
        info = {"status": res["status"], "hard": len(hard), "untranslated": sorted(set(untranslated)), "changed": []}
        for key, v in sorted(res["changed"].items()):
            i = where[key]
            s, _k, old = self.placed[i]
            kind = vars_[key]["kind"]
            if kind == "bool":
                new, iq = v, {"t": "bool", "v": "true" if v else "false"}
            elif kind == "int":
                new, iq = v, {"t": "interval", "lo": str(v), "hi": str(v)}
            else:
                if v > 0 and v not in self.id_alias and v in plan.addr_literals:
                    self._literal_alias(v)          # (2026-12-07) 조건의 주소 리터럴 — 그 주소로 별칭을 만든다(id = hex 정수값)
                new = self._new_alias() if v < 0 else ("zero" if v == 0 else self.id_alias.get(v))
                if new is None:
                    raise RuntimeError("z3 주소 값 %r 의 별칭이 없다" % v)
                iq = {"t": "address", "id": self.addresses[new]["id"]}
            self.placed[i] = (s, key, new)
            self.env[key], self.iq[key] = new, iq
            self.plan.info[key] = {"from": "z3", "kind": "z3"}
            info["changed"].append({"slot": key, "from": old, "to": new})
        self.z3_info = info

    def build(self):
        self.assign()
        self.z3_adjust()
        self.unified = []
        self.unify_cells()
        out = self.emit()
        if self.unified:
            out["boundary"]["same_cell"] = self.unified
        out["boundary"]["z3"] = self.z3_info
        return out


def _conjuncts(t):
    """조건 트리 맨 위 `&&` 를 쪼갠다 — require(A && B) 는 A·B 를 따로 지킨다(번역 못 하는 쪽만 빠진다)."""
    if t.get("t") == "bin" and t.get("op") == "&&":
        return _conjuncts(t["l"]) + _conjuncts(t["r"])
    return [t]


def _render(t):
    k = t.get("t")
    if k == "ref":
        return t["label"]
    if k == "lit":
        return str(t["v"])
    if k == "opaque":
        return t.get("text", "?")
    if k == "not":
        return "!(%s)" % _render(t["a"])
    if k == "neg":
        return "-(%s)" % _render(t["a"])
    if k == "cast":
        return "%s(%s)" % (t["type"], _render(t["a"]))
    if k == "bin":
        return "(%s %s %s)" % (_render(t["l"]), t["op"], _render(t["r"]))
    if k == "guard":
        return "%s{%s}" % (t.get("fn") or "call", _render(t["v"]))
    return "?"


def iqdebug_values(case, w):
    """폭 w 의 IQDebug 입력 — range.vars 의 정수 슬롯마다 [c − ⌊w/2⌋, c + ⌈w/2⌉] (타입 범위로 자름), 나머지는 w = 0 그대로."""
    out = dict(case["iqdebug"])
    for r in case["range"]["vars"]:
        c, bits = int(r["center"]), int(r["bits"])
        lo_t, hi_t = ((-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if r["signed"] else (0, (1 << bits) - 1))
        lo, hi = max(lo_t, c - w // 2), min(hi_t, c + (w - w // 2))
        if r["slot"] not in out:
            # (B-2026-12-15-532) 예전엔 말없이 건너뛰어(폭 0 그대로) 생성기의 열쇠 어긋남(range.vars slot ∉ iqdebug)을 숨겼다
            raise KeyError("range slot not in iqdebug: %s" % r["slot"])
        out[r["slot"]] = {"t": "interval", "lo": str(lo), "hi": str(hi)}
    return out


# (2026-12-10, DECISIONS 27-18 · KEY_REWRITE_DESIGN §0) 빈 칸 사유 → (고정 코드, by). by = "tool"(IQDebug 가 그 칸을 입력으로 받을 형식이 없다 —
#   사용자도 넣을 수 없다) | "generator"(도구는 받는다 — (+) 구체 키 칸·원소 입력 — 실험용 생성기에 키·값을 정할 규칙이 없다).
#   사유 문구는 생성기·엔진(varModeReason·입력 거부 진단)이 만든다 — 앞부분으로 맞추고, 표에 없는 사유는 ("unknown", None)
#   (test_gen_cases 가 파일럿에 unknown 이 없는지 본다). 문구를 바꾸면 여기도 같이 바꾼다.
UNFILLED_CODES = (
    ("동적 bytes·string", "dynamic_bytes", "tool"),
    ("storage 참조 파라미터의 후보 위치가 없다", "storage_ref_no_location", "tool"),
    ("엔진이 입력을 거부", "engine_rejected", "tool"),
    ("배열·mapping 전체 슬롯 — 원소·길이를 받는 입력 형식이 없다", "whole_container_no_format", "tool"),
    ("엔진이 원소 키를 받지 않는다", "elem_key_rejected", "tool"),
    ("배열 원소가 컨테이너", "elem_is_container", "tool"),
    ("배열 원소 안에 mapping", "elem_inner_mapping", "tool"),   # (2026-12-11, I-27) 원소 안 mapping 을 옮길 수 없게 접근 — 원소 입력 형식이 받지 못한다
    ("enum 멤버를 모른다", "enum_members_unknown", "tool"),
    ("storage 참조 파라미터 index 힌트가 없다", "storage_ref_no_hint", "generator"),
    ("storage 참조 파라미터 index 를 채울 이름이 없다", "storage_ref_no_index_name", "generator"),
    ("정적 배열 원소", "static_array_cap", "generator"),
    ("배열 원소 키를 만들 수 없다", "elem_key_build", "generator"),
    ("index 가 함수 지역변수라", "local_index", "generator"),
    ("index 에 함수 호출", "call_index", "generator"),
    ("index 가 반복 변수다", "loop_index", "generator"),
    # (2026-12-25, 이어서 150 — 검증 VERIFY_B §30 2, B-387 ProxyFactory) 엔진 varModeReason 가운데 표에 없던 둘(engine_api 5755·5761) — 둘 다 구체 키로
    #   채울 칸이라 생성기 몫. 엔진 varModeReason 글이 모두 이 표에 있는지는 temp/test_unfilled_codes.py 가 본다
    ("index 가 값을 바꾸는 식이라", "mutating_index", "generator"),
    ("열쇠가 외부 호출 반환값이라", "ireturn_key", "generator"),
    ("배열은 원소 목록으로 입력한다", "array_template", "generator"),
    ("mapping 전체 슬롯 — 어떤 키를", "whole_mapping", "generator"),
    ("진입 시점 키의 index 가 접근 전에 쓰였을 수 있다", "entry_index_written", "generator"),   # (2026-12-11, I-29) 27-22 로만 남은 전체 칸(I37 집계)
    ("변수 방식 입력이 안 되는 mapping 칸", "mapping_no_var_mode", "generator"),
    ("반복 끝 값", "loop_bound_unknown", "generator"),
    ("반복 키의 index 가", "loop_key_not_case_slot", "generator"),
    ("반복 키 ", "loop_cap", "generator"),
    ("같은 mapping 에 값 방식 입력이 있어", "concrete_key_needed", "generator"),
    ("진입 시점 키가 먼저 쓰인 칸과 같을 수 있다", "entry_key_aliased", "generator"),
    # (v23 §3-6, 2026-12-23 — 검증 회신 C-3) ireturn_unnamed 가 옛 ireturn_varying_args 를 대신한다(by tool — 엔진이 이름을 정하지 못한 지점, 입력 형식의 한계).
    #   ireturn_arg_unresolved·ireturn_ast_unmatched 는 생성기가 인자 식·값을 적지 못한 것(by generator). 옛 코드는 옛 케이스 읽기용으로 남긴다
    ("외부 반환값 지점의 이름이 없다", "ireturn_unnamed", "tool"),
    ("외부 반환값 칸의 인자 값을 케이스 입력으로 계산하지 못한다", "ireturn_arg_unresolved", "generator"),
    ("외부 반환값 칸의 AST 호출 지점을 찾지 못했다", "ireturn_ast_unmatched", "generator"),
    # (④ D-1, 검증 61 절 2·62 절) 엔진 자리 표로 짝 맞추기의 명시 실패 — 생성기 몫
    ("외부 반환값 칸의 엔진 자리 표가 없다", "ireturn_site_table_missing", "generator"),
    ("외부 반환값 칸의 엔진 자리와 맞는 AST 호출 지점이 없다", "ireturn_site_unmatched", "generator"),
    ("외부 반환값 칸의 엔진 자리에 맞는 AST 호출 지점을 하나로 정하지 못했다", "ireturn_site_ambiguous", "generator"),
    # (v24 통째) 엔진 정규 글(ireturnCanon)이 없는 칸 · 자리 번호 이름 칸이 다른 호출과 자리를 나눔(하네스가 calldata 로 고를 수 없다) — 생성기 몫
    ("외부 반환값 칸의 엔진 정규 글이 없다", "ireturn_canon_missing", "generator"),
    ("자리 번호 이름 칸이 다른 호출과 자리를 나눈다", "ireturn_site_named_shared", "generator"),
    ("외부 반환값 칸이 서로 다른 인자의 호출을 덮는다", "ireturn_varying_args", "tool"),        # (2026-12-12, DECISIONS 27-35)
    ("컨트랙트 타입 수신자의 외부 호출", "contract_receiver_return", "tool"),                   # (2026-12-12, DECISIONS 27-34)
    ("결과를 쓰는 비-view 외부 호출", "nonview_return", "tool"),                              # (2026-12-12, DECISIONS 27-40)
    ("저수준 호출 결과", "lowlevel_result", "tool"),
    ("gasleft()", "gasleft", "tool"),
    ("Yul 입력 밖 세계 읽기", "yul_world_read", "tool"),
    ("internal 대상의 calldata 직접 읽기", "calldata_read", "tool"),                  # (2026-12-14, d2-b.14, DECISIONS 27-62, LOG_impl I-120)
    ("구현 없는 internal 함수 호출", "unimplemented_call", "tool"),                  # (2026-12-13, LOG_impl I-106, D2-37)
    ("외부 반환 칸의 수신자 주소를 풀지 못해", "receiver_unresolved", "generator"),   # (2026-12-14, LOG_impl I-115 (사))
    ("잔고 칸 없이 value 를 보낸다", "value_transfer_balance", "tool"),
    ("index 가 memory 복사본 등 지역 값이라", "local_copy_index", "generator"),
)


def _leak_checked(body):
    """(2026-12-23 검증 요청 — 출구 불변식) 케이스 몸통의 칸 글(iqdebug 열쇠, state·params 필드·externals·unfilled·entry_keyed·range 의 slot,
    externals 인자의 slot 마디)에 내부 표시(engine_api.leaked_marker — 제어 글자·★·`[?]`)가 있으면 명시 오류. 조용히 지우지 않는다."""
    from engine_api import leaked_marker
    out = list(body.get("iqdebug") or {})
    for sect in ("state", "externals", "unfilled", "entry_keyed"):
        out += [x.get("slot") for x in body.get(sect) or [] if isinstance(x, dict)]
    out += [f.get("slot") for p in body.get("params") or [] for f in (p.get("fields") or []) if isinstance(f, dict)]
    out += [r.get("slot") for r in (body.get("range") or {}).get("vars") or []]

    def walk_expr(e):
        if isinstance(e, dict):
            if "slot" in e and len(e) == 1:
                out.append(e["slot"])
            for v in e.values():
                walk_expr(v)
        elif isinstance(e, list):
            for v in e:
                walk_expr(v)
    for x in body.get("externals") or []:
        walk_expr(x.get("receiver_expr"))
        walk_expr([a.get("expr") for a in ((x.get("call") or {}).get("args") or [])])
    bad = sorted({t for t in out if t is not None and leaked_marker(t)})
    if bad:
        from engine_api import InternalMarkerLeak
        raise InternalMarkerLeak("케이스 몸통에 내부 표시가 든 칸 글 %d 개: %r" % (len(bad), bad[:5]))
    return body


def classify_unfilled(reason):
    r = reason or ""
    for prefix, code, by in UNFILLED_CODES:
        if r.startswith(prefix):
            return code, by
    m = re.match(r"\S+ 값은 IQDebug 입력 형식이 없다", r)
    if m:
        return "no_input_format", "tool"
    return "unknown", None


def annotate_unfilled(case):
    """케이스의 빈 칸마다 code·by 를 붙인다(마지막 단계 — 엔진 입력 거부로 더해진 칸까지)."""
    for u in case.get("unfilled") or []:
        u["code"], u["by"] = classify_unfilled(u.get("reason"))
    return case


def _drop_rejected(case, rejected):
    """(d1-c.4) 엔진이 거부한 입력 키들을 케이스에서 뺀다 — iqdebug 입력·state/params 필드 줄·externals·range.vars 에서 지우고
    unfilled 에 사유(엔진 판정)와 함께 남긴다. 돌려주는 값 = 뺀 키 목록."""
    keys = {}
    for d in rejected:
        k = case_key(str(d.message).split(":", 1)[0].strip())
        keys[k] = "엔진이 입력을 거부(%s): %s" % (getattr(d, "inputReason", None), str(d.message).split(":", 1)[-1].strip()[:120])
    norm = lambda x: (x or "").replace(" ", "")
    nk = {norm(k): (k, why) for k, why in keys.items()}
    for k in list(case["iqdebug"]):
        if norm(k) in nk:
            del case["iqdebug"][k]
    hit = lambda x: norm(x.get("slot")) in nk or norm(x.get("path")) in nk
    case["state"] = [x for x in case["state"] if not hit(x)]
    case["externals"] = [x for x in case["externals"] if not hit(x)]
    for p in case["params"]:
        if p.get("fields"):
            p["fields"] = [x for x in p["fields"] if not hit(x)]
    case["range"]["vars"] = [v for v in case["range"]["vars"] if norm(v["slot"]) not in nk]
    for k, why in keys.items():
        case["unfilled"].append({"slot": k, "reason": why})
    case.setdefault("rejected_to_unfilled", []).extend(sorted(keys))
    return sorted(keys)


def _constants(s, contract):
    """(d1-c.3) 타깃 컨트랙트(상속 포함)의 constant·상수 immutable 중 값이 하나로 정해진 것 → {이름: 정수}(주소는 그 160 비트 값)."""
    import engine_api
    ca = s._ca
    out = {}
    for k, v in engine_api._all_state_vars(ca.contract_cfgs.get(contract), ca.contract_cfgs).items():
        if not getattr(v, "isConstant", False):
            continue
        val = getattr(v, "value", None)
        lo, hi = getattr(val, "min_value", None), getattr(val, "max_value", None)
        if isinstance(lo, int) and lo == hi:
            out[k] = lo
            continue
        bvals, bsize = getattr(val, "values", None), getattr(val, "byte_size", None)
        if bvals is not None and len(bvals) == 1 and not getattr(val, "is_top", False) and bsize:
            out[k] = "0x" + format(next(iter(bvals)), "0%dx" % (2 * bsize))   # bytesN 상수(keccak 역할 상수 등) — 키는 hex
            continue
        ids = getattr(val, "ids", None)
        if ids and len(ids) == 1 and not getattr(val, "is_top", False):
            i = next(iter(ids))
            if isinstance(i, int) and i not in (0, 1, 100, 101):     # 예약 기호 id 는 값이 아니다
                out[k] = i
    return out


def _exit_kind(cfg):
    """정상 출구 도달 — 엔진 기준(변수 하나라도 ⊥ 면 그 환경은 도달 불가)."""
    ex = next((n for n in cfg.nodes if n.id == cfg.exit), None)
    st = (ex.state if ex else None) or {}
    if not st:
        return "exit_state_missing"
    return "normal_exit_unreachable" if any("⊥" in str(v) for v in st.values()) else "normal_exit_may_reach"


# ── (2026-12-05, d1-c.7 1 단계) 생성 입력의 첫 실패 지점 · 경로 지표 ─────────────────────────────────────────
#   정상 출구에 닿지 못한 케이스에서 "어디서 막혔나" 를 엔진 결과(CFG-with-states)로 짚는다. 값 하나짜리 입력이면 엔진 해석은 사실상
#   구체 실행이다(partial 케이스는 ⊤ 칸이 있어 근사 — `approx`). 막힌 지점 = 들어온 상태가 ⊥ 이 아닌데 정상 쪽 다음 노드가 모두 ⊥ 인 노드.
#   revert 문이면 그 문장을 지배하는 가장 가까운 조건 노드로 올라가 조건을 찾는다. 호출 노드에서 막혔고 callee CFG 가 있으면 그 안으로 들어간다.
_SINKS = ("ENTRY", "EXIT", "RETURN", "ERROR")


def _bottom(st):
    return any("⊥" in str(v) for v in (st or {}).values())


def _reached(n):
    return bool(n.in_state) and not _bottom(n.in_state)


def _blocking(cfg, callees, depth=0):
    """cfg 안 첫(진입부터 너비 우선) 막힌 노드 → {node, cfg, chain} | None."""
    byid = {n.id: n for n in cfg.nodes}
    succ, pred = collections.defaultdict(list), collections.defaultdict(list)
    for e in cfg.edges:
        succ[e.from_].append(e.to)
        pred[e.to].append(e.from_)
    sinks_bad = {cfg.error_exit}
    order, seen, q = [], {cfg.entry}, collections.deque([cfg.entry])
    while q:
        u = q.popleft()
        order.append(u)
        for v in succ[u]:
            if v not in seen:
                seen.add(v)
                q.append(v)
    for nid in order:
        n = byid.get(nid)
        if n is None or n.name in _SINKS or not _reached(n):
            continue
        normal = [byid[v] for v in succ[nid] if v not in sinks_bad and v in byid]
        to_err = any(v in sinks_bad for v in succ[nid])
        normal_dead = all(not _reached(v) and (v.name not in ("EXIT", "RETURN") or _bottom(v.state) or not v.state)
                          for v in normal)
        out_dead = (not n.state) or _bottom(n.state)
        if (to_err and normal_dead) or (not to_err and out_dead and normal):
            if not to_err and depth < 6:
                for cr in n.callees or []:
                    sub = callees.get(cr.key)
                    if sub is not None:
                        hit = _blocking(sub, callees, depth + 1)
                        if hit is not None:
                            hit["chain"] = [cr.label] + hit["chain"]
                            return hit
            ctl = n
            if to_err and not n.cond_type:                     # revert 문 — 지배하는 가장 가까운 조건 노드
                cur, hops = nid, 0
                while hops < 16 and len(pred[cur]) == 1:
                    cur = pred[cur][0]
                    hops += 1
                    if byid[cur].cond_type:
                        ctl = byid[cur]
                        break
            return {"node": n, "control": ctl, "to_error": to_err, "chain": [],
                    "calls": [cr.label for cr in (n.callees or [])] if not to_err else []}
    return None


def _classify(texts, atoms, iq_keys, implicit, calls_unfollowed=False):
    """막은 조건의 종류(생성기 보강 대상) — 우선순위 순으로 하나."""
    if calls_unfollowed:
        return "call_reverts"                                  # 호출 문장에서 막혔고 그 callee 안의 막힌 곳을 따라가지 못했다(중첩 callee CFG 없음 등)
    if implicit:
        return "implicit_check"                                # 호출 없는 문장에서 막힘(overflow·0 나누기·배열 범위 등)
    if not texts:
        return "unknown"
    t = " ".join(texts)
    if "||" in t:
        return "or"
    calls = re.findall(r"([A-Za-z_$][\w$.]*)\s*\(", t)
    calls = [c for c in calls if c not in ("require", "assert", "address", "uint256", "uint", "int", "bytes32", "keccak256", "type")]
    if calls:
        if any(any(k.startswith(c.split(".")[-1]) or k.startswith(c) or (c + "()") in k for k in iq_keys) for c in calls):
            return "external_return"
        return "internal_call"
    if ".length" in t:
        return "length"
    if re.search(r"[^=!<>]\s*[-+*/%]\s*[^=]", t):
        return "arith"
    if atoms and all(a.get("resolved") for a in atoms):
        return "resolved_violated"                             # 생성기가 맞출 수 있었던 원자 — 충돌·관계·불리언 등
    return "other"


def _diagnose(ev, conds, iq_keys, fname, approx):
    """→ (first_failure | None, path 지표)."""
    cfg = ev.cfg
    inner = [n for n in cfg.nodes if n.name not in _SINKS]
    reached = [n for n in inner if _reached(n)]
    entered = sorted({cr.key for n in reached for cr in (n.callees or []) if cr.enterable and cr.key in ev.callees})
    ex = next((n for n in cfg.nodes if n.id == cfg.exit), None)
    ent = next((n for n in cfg.nodes if n.id == cfg.entry), None)
    changed = []
    if ex is not None and ent is not None and ex.state and not _bottom(ex.state):
        base = ent.state or ent.in_state or {}
        changed = sorted(k for k, v in ex.state.items() if k in base and str(base[k]) != str(v))
    path = {"nodes": len(inner), "reached": len(reached), "callees_entered": len(entered), "changed_vars": len(changed)}
    if ex is not None and ex.state and not _bottom(ex.state):
        return None, path
    hit = _blocking(cfg, ev.callees)
    if hit is None:
        return {"category": "not_found", "approx": approx}, path
    n, ctl = hit["node"], hit["control"]
    fn = (ctl.origin.name if getattr(ctl, "origin", None) else None)
    if fn is None:
        fn = hit["chain"][-1].split(".")[-1] if hit["chain"] else fname
    line = ctl.src_line
    atoms = [c for c in conds or [] if c.get("line") == line and c.get("fn") == fn] if ctl.cond_type else []
    texts = sorted({c.get("text") for c in atoms if c.get("text")})
    implicit = not hit["to_error"] and not ctl.cond_type
    return {"category": _classify(texts, atoms, iq_keys, implicit, bool(implicit and hit["calls"])), "fn": fn, "line": line,
            "node": n.name, "cond_type": ctl.cond_type, "via": hit["chain"], "calls": hit["calls"][:4], "texts": texts[:4],
            "modifier": bool(getattr(ctl, "origin", None)), "approx": approx}, path


def _fingerprint(slots):
    rows = sorted("%s|%s|%s" % (s.kind, s.key, s.valueKind) for s in slots)
    return hashlib.sha1("\n".join(rows).encode("utf-8")).hexdigest()[:16]


# ── 메모리 상한 (2026-12-03 사용자 요청) ───────────────────────────────────
MEM_CAP_MB = int(os.environ.get("IQDEBUG_GEN_MEM_CAP_MB", "3072"))
# (2026-12-03 사용자 승인) 함수 하나의 시간 제한 — 넘으면 그 함수만 timeout 으로 남기고 타깃의 나머지 함수는 새 하위 프로세스로 잇는다
#   (예전엔 타깃 전체 900 초 제한이라 Seaport ConsiderationInternal 의 함수 11 개가 함께 빠졌다).
FUNC_TIMEOUT_S = int(os.environ.get("IQDEBUG_GEN_FUNC_TIMEOUT", "300"))


def _working_set_mb():
    """이 프로세스의 working set(MB). Windows 전용(ctypes) — 다른 OS 면 None."""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        k32, ps = ctypes.windll.kernel32, ctypes.windll.psapi
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        ps.GetProcessMemoryInfo.restype = wintypes.BOOL
        c = PMC()
        c.cb = ctypes.sizeof(PMC)
        ps.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
        return c.WorkingSetSize / 2 ** 20
    except Exception:                                    # noqa: BLE001
        return None


def _start_mem_guard(cur):
    """하위 프로세스가 MEM_CAP_MB 를 넘으면 그때 돌던 함수·단계를 한 줄 남기고 스스로 끝낸다(코드 3). 상한을 넘는 것은
    엔진 버그(경로 폭주 등)일 수 있으므로 생성기는 그 타깃을 `memory_cap` 으로 따로 기록한다 — 조용히 빼지 않는다."""
    import threading

    def watch():
        while True:
            mb = _working_set_mb()
            if mb is None:
                return
            row = cur.get("row") or {}
            t_f = cur.get("t0")
            if t_f is not None and time.time() - t_f > FUNC_TIMEOUT_S:
                print(json.dumps({"func_timeout": {"target": cur.get("target"), "definition_id": row.get("definition_id"),
                                                   "contract": row.get("contract"), "name": row.get("name"), "sig": row.get("sig"),
                                                   "stage": row.get("stage"), "sec": round(time.time() - t_f),
                                                   "limit_s": FUNC_TIMEOUT_S}},
                                 ensure_ascii=False), file=sys.__stdout__, flush=True)
                os._exit(4)
            if mb > MEM_CAP_MB:
                print(json.dumps({"memory_cap": {"target": cur.get("target"), "definition_id": row.get("definition_id"),
                                                 "contract": row.get("contract"), "name": row.get("name"), "sig": row.get("sig"),
                                                 "stage": row.get("stage"), "mb": round(mb), "cap_mb": MEM_CAP_MB}},
                                 ensure_ascii=False), file=sys.__stdout__, flush=True)   # 분석 중엔 stdout 을 가로채 두므로 원래 출력으로
                os._exit(3)
            time.sleep(0.3)
    threading.Thread(target=watch, daemon=True).start()


# ── 하위 프로세스: 타깃 파일 하나 ─────────────────────────────────────────
def worker(target, validate, commit):
    import engine_api
    cur = {"target": target}
    _start_mem_guard(cur)
    rec = next(r for r in F.selected_files() if r["target"] == target)
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"][target]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    tid = info["deps"]
    skip = {x for x in os.environ.get("IQDEBUG_GEN_SKIP", "").split("") if x}   # (2026-12-03) 이미 처리했거나 상한을 넘은 함수
    for f in [f for f in rec["functions"] if f["selected"] and f["definition_id"] not in skip]:
        row = {"target": target, "id": tid, "definition_id": f["definition_id"], "contract": f["contract"],
               "name": f["name"], "sig": f["sig"], "tier": f["tier"], "stage": None}
        cur["row"] = row
        cur["t0"] = time.time()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                row["stage"] = "analyze"
                s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(source)
                row["stage"] = "structure"
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                st = s.structure(contract=f["contract"], func=f["name"])
            res = s.target_resolution() or {}
            row["resolution"] = res.get("selected_by")
            if not st.cfg.nodes:
                row["stage"], row["reason"] = "resolve", "함수 CFG 없음"
                print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
                continue
            if res.get("selected_by") not in _RESOLVE_OK:
                # 의도한 overload 로 해석됐다는 근거가 없다(이름만으로 고름) — 다른 함수의 케이스가 될 수 있다
                row["stage"], row["reason"] = "resolve", "overload 해석 근거 없음: %s" % res.get("selected_by")
                print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
                continue
            row["stage"] = "rule_a"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ia = s.index_vars_info()                 # (d1-c.1) 규칙 A — 오프라인 계산, 비용은 따로 기록(디버깅 지연이 아니다)
            row["rule_a_ms"] = round(ia["ms"], 1)
            row["rule_a_vars"] = len(ia["vars"])
            row["rule_a_unknown"] = len(ia["unknown"])
            row["stage"] = "build"
            conds = s.entry_conditions()
            # (baseline B-2026-12-15-518, LOG_impl 196) C0 는 엔진 조건 원자가 기준점 재료다 — 조건 모으기 실패 기록을 케이스에 싣는다(옛 엔진엔 없음)
            _ece_f = getattr(s, "entry_condition_errors", None)
            ece = list(_ece_f()) if callable(_ece_f) else None
            body = Builder(f, st.debug_slots, elem_slot=s.match_slot, conditions=conds,
                           index_kind=s._index_kind_of, rule_a_unknown=ia["unknown"], constants=_constants(s, f["contract"])).build()
            body["rule_a"] = {"index_vars": ia["vars"], "unknown": ia["unknown"]}
            case = {"case_id": "%s::%s.%s" % (tid, f["contract"], f["sig"]), "definition_id": f["definition_id"],
                    "target": target,
                    "file": "norm_sources/%s/%s" % (man.get("id", tid), man.get("entry", os.path.basename(target))),
                    "contract": f["contract"], "function": f["name"], "sig": f["sig"], "tier": f["tier"],
                    "visibility": f["visibility"], "mutability": f["mutability"], **body,
                    "completeness": "full" if not body["unfilled"] else "partial",
                    "observe": {"exit": ["ret", "state"]},
                    **({"entry_condition_errors": ece} if ece is not None else {}),
                    "generator": {"version": VERSION, "engine_commit": commit,
                                  "slot_fingerprint": _fingerprint(st.debug_slots),
                                  "source_sha256": (man.get("sha256") or {})}}
            # (d1-c.1) baseline 준비 — storage 경로마다 실제 위치(slot·offset·타입). 못 푼 경로는 사유를 남기고 케이스를 표시한다
            row["stage"] = "storage"
            bsum = SP.annotate_case(case)
            case["baseline"] = {"storage_resolved": bsum["resolved"], "immutable_code_refs": bsum["immutable"],
                                "immutable_harness": bsum["immutable_harness"],     # (d1-c.7) 위치는 하네스 컴파일에서
                                "storage_unresolved": len(bsum["unresolved"]), "layout_error": bsum["error"],
                                "externals_without_address": sum(1 for x in case["externals"]
                                                                 if not (x.get("call") or {}).get("receiver_address")),
                                "ready": bsum["error"] is None and not bsum["unresolved"]}
            row.update({"storage_unresolved": len(bsum["unresolved"]), "layout_error": bsum["error"],
                        "storage_unresolved_reasons": sorted({why[:50] for _p, why in bsum["unresolved"]}),
                        "baseline_ready": case["baseline"]["ready"]})
            row.update({"slots": len(st.debug_slots), "filled": len(case["iqdebug"]), "unfilled": len(case["unfilled"]),
                        "unfilled_reasons": sorted({u["reason"][:60] for u in case["unfilled"]}),
                        "range_vars": len(case["range"]["vars"]),
                        "index_fixed": len(case["range"]["index_fixed"]),
                        "entry_keyed": len(case.get("entry_keyed") or []),
                        "range_excluded": case["range"].get("excluded"),
                        "boundary_centers": len(case["boundary"]["centers"]),
                        "boundary_unresolved": len(case["boundary"]["unresolved"]),
                        "boundary_conflicts": len(case["boundary"]["conflicts"]),
                        "address_groups": len(case["boundary"]["address_groups"]),
                        "z3": (case["boundary"].get("z3") or {}).get("status"),
                        "z3_changed": len((case["boundary"].get("z3") or {}).get("changed") or []),
                        "z3_untranslated": len((case["boundary"].get("z3") or {}).get("untranslated") or []),
                        "path_expr": sum(1 for x in case["state"] if x.get("path_expr")),
                        "reinstantiate": sum(1 for x in case["state"] if x.get("reinstantiate")),
                        "completeness": case["completeness"]})
            valid = True
            if validate:
                row["stage"] = "evaluate"
                t0 = time.time()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    ev = s.evaluate(for_engine(case["iqdebug"]), contract=f["contract"], func=f["name"])
                row["eval_sec"] = round(time.time() - t0, 3)
                errs = [d for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                rej = [d for d in errs if getattr(d, "inputReason", None)]
                other = [d for d in errs if not getattr(d, "inputReason", None)]
                row["input_errors"] = len(errs)
                if rej and not other:
                    # (2026-12-03 사용자 승인, d1-c.4) 엔진이 키 단위로 거부한 입력은 unfilled 로 옮기고(baseline 줄도 뺀다) 케이스는 partial 로
                    #   남긴다 — 엔진은 그 키만 거부하고 나머지를 적용하므로 그 칸이 ⊤ 인 partial 과 같은 의미다. 다시 검증한다.
                    dropped = _drop_rejected(case, rej)
                    row["rejected_to_unfilled"] = len(dropped)
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        ev = s.evaluate(for_engine(case["iqdebug"]), contract=f["contract"], func=f["name"])
                    errs = [d for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                    other = errs
                if other:
                    row["input_error_first"] = str(other[0].message)[:200]
                    valid = False                  # 키 단위가 아닌 입력 오류가 남은 케이스는 정본이 아니다
                case["completeness"] = "full" if not case["unfilled"] else "partial"
                row["completeness"] = case["completeness"]
                row["unfilled"] = len(case["unfilled"])
                row["unfilled_reasons"] = sorted({u["reason"][:60] for u in case["unfilled"]})
                row["exit"] = _exit_kind(ev.cfg)
                row["top_vars"] = len(ev.top_vars)
                try:
                    ff, pth = _diagnose(ev, conds, set(case["iqdebug"]), f["name"], bool(case["unfilled"]))
                except Exception as e:                                # noqa: BLE001  진단은 보조 — 케이스를 막지 않는다
                    ff, pth = {"category": "diagnose_error", "error": F.short_exc(e)}, None
                row["first_failure"] = ff
                row["path"] = pth
            row["stage"] = "ok" if valid else "case_invalid"
            print(json.dumps({"row": row, "case": case, "valid": valid,
                              "file": str(_case_file(tid, f)).replace("\\", "/")}, ensure_ascii=False), flush=True)
        except Exception as e:                                            # noqa: BLE001
            row["reason"] = F.short_exc(e)
            print(json.dumps({"row": row}, ensure_ascii=False), flush=True)
    return 0


def run_one(target, timeout, validate, commit):
    """타깃 하나 = 하위 프로세스. (2026-12-03) 메모리 상한에 걸리면 그 함수만 빼고 나머지 함수를 새 하위 프로세스로 이어서 처리한다
    (예전엔 그 타깃의 나머지 함수를 모두 버렸다 — memory_cap_skipped 56)."""
    args = [PY, __file__, "--worker", target, "--commit", commit] + (["--validate"] if validate else [])
    items, done, status = [], set(), 0
    for _round in range(50):
        before = len(done)
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "IQDEBUG_GEN_SKIP": "".join(sorted(done)),
               "IQDEBUG_GEN_BRANCH_REVERT": BRANCH_REVERT}
        try:
            p = subprocess.run(args, capture_output=True, timeout=timeout, cwd=str(F.REPO), env=env)
            out, status = p.stdout.decode("utf-8", "replace"), p.returncode
        except subprocess.TimeoutExpired as e:
            out, status = (e.stdout or b"").decode("utf-8", "replace"), "timeout"
        cap = None
        for line in out.splitlines():
            if line.startswith("{"):
                try:
                    it = json.loads(line)
                except json.JSONDecodeError:
                    continue
                items.append(it)
                if "row" in it:
                    done.add(it["row"]["definition_id"])
                if "memory_cap" in it:
                    cap = it["memory_cap"]
                if "func_timeout" in it:
                    cap = it["func_timeout"]
        if status == "timeout" and cap is None:
            # 하위 프로세스 전체 제한(뒷받침)에 걸렸다 — 진행이 있었으면 그냥 잇고, 없으면 멈춘다(함수 제한이 먼저 걸려야 정상)
            if len(done) > before:
                status = 0
                continue
            break
        if cap is None or not cap.get("definition_id"):
            break
        done.add(cap["definition_id"])          # 상한(메모리·시간)을 넘은 함수는 빼고 다시
        status = 0
    return target, status, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker")
    ap.add_argument("--commit", default="unknown")
    ap.add_argument("--only")
    ap.add_argument("--ids", help="타깃 id(deps id) 목록 파일 — 한 줄에 하나(파일럿용)")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=1)          # 직렬이 기본(메모리 — 2026-12-02)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--branch-revert", choices=("must", "may"), default=None,
                    help="if 갈래 revert 판정 기준(기본 must, d1-c.7). may = d1-c.6 동작 — 비교 실행용")
    a = ap.parse_args()
    global BRANCH_REVERT
    if a.branch_revert:
        BRANCH_REVERT = a.branch_revert
    if a.worker:
        return worker(a.worker, a.validate, a.commit)
    out = pathlib.Path(a.out)
    files = F.selected_files()[::a.every]
    if a.only:
        files = [r for r in files if a.only.lower() in r["target"].lower()]
    if a.ids:
        want = {x.strip() for x in pathlib.Path(a.ids).read_text(encoding="utf-8").split() if x.strip()}
        tj = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
        files = [r for r in files if (tj.get(r["target"]) or {}).get("deps") in want]
    (out / "_validate").mkdir(parents=True, exist_ok=True)
    commit = _engine_commit()
    import concurrent.futures as cf
    manifest, invalid, rows, workers = {}, {}, [], {}
    memcaps, functimeouts = [], []                                   # (2026-12-03) 메모리 상한을 넘은 타깃 — 버그일 수 있어 따로 본다
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futs = [ex.submit(run_one, r["target"], a.timeout, a.validate, commit) for r in files]
        for n, fu in enumerate(cf.as_completed(futs), 1):
            target, status, items = fu.result()
            workers[target] = {"status": status, "rows": len(items)}
            seen = set()
            caps = {it["memory_cap"].get("definition_id"): it["memory_cap"] for it in items if "memory_cap" in it}
            memcaps += list(caps.values())
            ftos = {it["func_timeout"].get("definition_id"): it["func_timeout"] for it in items if "func_timeout" in it}
            functimeouts += list(ftos.values())
            for it in items:
                if "row" not in it:
                    continue
                rows.append(it["row"])
                seen.add(it["row"]["definition_id"])
                if "case" in it:
                    sub = out if it.get("valid", True) else out / "_invalid"
                    p = sub / it["file"]
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(json.dumps(it["case"], ensure_ascii=False, indent=1), encoding="utf-8")
                    (manifest if it.get("valid", True) else invalid)[it["case"]["case_id"]] = it["file"]
            # 하위 프로세스가 시간 초과·비정상 종료로 기록하지 못한 함수도 분모에 남긴다(F0 의 report 와 같은 정책)
            rec = next(r for r in files if r["target"] == target)
            for f in [f for f in rec["functions"] if f["selected"] and f["definition_id"] not in seen]:
                cap = caps.get(f["definition_id"])
                fto = ftos.get(f["definition_id"])
                stage = ("memory_cap" if cap is not None else "timeout" if (fto is not None or status == "timeout")
                         else "worker_crash")
                rows.append({"target": target, "definition_id": f["definition_id"], "contract": f["contract"],
                             "name": f["name"], "sig": f["sig"], "tier": f["tier"], "stage": stage,
                             **({"memory_cap_mb": cap.get("mb"), "memory_cap_stage": cap.get("stage")} if cap is not None else {}),
                             **({"timeout_stage": fto.get("stage"), "timeout_s": fto.get("limit_s")} if fto is not None else {})})
            if n % 25 == 0 or n == len(files):
                print("  %d/%d (%.0fs)" % (n, len(files), time.time() - t0), flush=True)
    (out / "_validate" / "rows.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                                 encoding="utf-8")
    C = collections.Counter
    ok = [r for r in rows if r["stage"] == "ok"]
    selected = sum(1 for r in files for f in r["functions"] if f["selected"])
    summary = {
        "generator": VERSION, "engine_commit": commit, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scope": a.only or (("ids %s" % os.path.basename(a.ids)) if a.ids else ("every %d" % a.every)), "validated": a.validate,
        "selected_functions": selected, "rows": len(rows), "valid_cases": len(manifest), "invalid_cases": len(invalid),
        "stage": dict(C(r["stage"] for r in rows)),
        "completeness": dict(C(r.get("completeness") for r in ok)),
        "unfilled_reasons": dict(C(x for r in ok for x in r.get("unfilled_reasons", []))),
        "with_path_expr": sum(1 for r in ok if r.get("path_expr")),
        "with_reinstantiate": sum(1 for r in ok if r.get("reinstantiate")),
        "with_index_fixed": sum(1 for r in ok if r.get("index_fixed")),
        "with_entry_keyed": sum(1 for r in ok if r.get("entry_keyed")),
        "with_rejected_to_unfilled": sum(1 for r in ok if r.get("rejected_to_unfilled")),
        "range_excluded": dict(C(r.get("range_excluded") for r in ok if r.get("range_excluded"))),
        "rule_a_ms": ({"median": sorted(x["rule_a_ms"] for x in ok if "rule_a_ms" in x)[len([x for x in ok if "rule_a_ms" in x]) // 2],
                       "max": max(x["rule_a_ms"] for x in ok if "rule_a_ms" in x)} if any("rule_a_ms" in x for x in ok) else None),
        "baseline_ready": sum(1 for r in ok if r.get("baseline_ready")),
        "storage_unresolved_reasons": dict(C(x for r in ok for x in r.get("storage_unresolved_reasons", []))),
        "layout_errors": sum(1 for r in ok if r.get("layout_error")),
        "with_boundary_center": sum(1 for r in ok if r.get("boundary_centers")),
        "z3": dict(collections.Counter(r.get("z3") for r in ok)), "z3_version": ZP.Z3_VERSION,
        "with_boundary_unresolved": sum(1 for r in ok if r.get("boundary_unresolved")),
        "with_boundary_conflict": sum(1 for r in ok if r.get("boundary_conflicts")),
        "with_address_group": sum(1 for r in ok if r.get("address_groups")),
        "exit": dict(C(r.get("exit") for r in ok)) if a.validate else None,
        # (d1-c.7 1 단계) 정상 출구에 닿지 못한 케이스의 첫 실패 지점 종류 · partial(⊤ 칸이 있어 근사)인 것 · 경로 지표
        "branch_revert": BRANCH_REVERT,
        "first_failure": dict(C((r.get("first_failure") or {}).get("category") for r in ok if r.get("first_failure"))) if a.validate else None,
        "first_failure_approx": sum(1 for r in ok if (r.get("first_failure") or {}).get("approx")) if a.validate else None,
        "first_failure_in_modifier": sum(1 for r in ok if (r.get("first_failure") or {}).get("modifier")) if a.validate else None,
        "path_reached_ratio_median": (sorted(r["path"]["reached"] / r["path"]["nodes"] for r in ok
                                             if r.get("path") and r["path"]["nodes"])[len([1 for r in ok if r.get("path") and r["path"]["nodes"]]) // 2]
                                      if a.validate and any(r.get("path") and r["path"]["nodes"] for r in ok) else None),
        "workers_not_ok": {t: w for t, w in workers.items() if w["status"] != 0},
        "memory_cap": memcaps,
        "func_timeout": functimeouts, "func_timeout_s": FUNC_TIMEOUT_S,
    }
    assert summary["rows"] == selected, "선정 함수 수와 기록 수가 다르다 — 누락 보충 확인"
    (out / "manifest.json").write_text(json.dumps({"summary": summary, "cases": manifest, "invalid": invalid},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
