# -*- coding: utf-8 -*-
"""경계 중심 정본 케이스(d2-b)의 기준점·폭 — DECISIONS 27-31·27-32·27-33·27-38 (2026-12-12 사용자 결정).

값은 solc AST(ast_conds.Walk 의 검사 조건)와 타입만으로 정한다(27-15·27-16 — IQDebug 분석에 기대지 않는다). 엔진에서 받는 것은
입력 형식(칸 집합·규칙 A 표시)뿐이다. 칸 채우기 골격(구체 키 별칭·외부 반환 규칙 27-30·27-34·27-35·27-37)은 make_cases.Builder 를 쓴다.

기준점(폭 0) 규칙 — 검사 조건을 순회 순서(modifier → 본문, callee 펼침)대로 보고, 칸마다 처음 정한 값을 쓴다:
  * require/assert(c)            → c 참.   `if (c) revert …`(참 갈래가 revert 하나) → c 거짓(= require(!c)).
  * `if (c) return …`(조기 종료)  → c 거짓 — return 을 피하는 쪽(27-31 (가)).   그 밖의 if·삼항 → c 참(B.2-10).   반복 조건 → 정하지 않음.
  * `!`·`&&`·`||` 는 극성을 따라 원자 비교로 나눈다(`&&` 거짓·`||` 참은 왼쪽 하나만).
  * 정수 칸 vs 상수: 원하는 참·거짓을 만족하는 값 중 경계 바로 옆(예: x < c 참 → c−1, x == c 거짓 → c+1).
  * 주소 칸 vs 주소 칸·msg.sender: 검사(check·revert)가 같음을 요구할 때만 같은 별칭(27-31 (가)) — 그 밖은 구체 키마다 다른 별칭 그대로.
    주소 칸 vs 상수 주소: 검사가 같음을 요구하면 그 주소.
  * bool 칸: 직접 검사(check·revert)에서만 통과 쪽 값(27-31 (라)), 그 밖은 true.
  * msg.value: payable 함수의 직접 검사에서만 통과 쪽 값, 폭 0(27-32 (다)). 그 밖은 0.
  * 조건 앞에서 이미 쓰인 칸(뿌리 이름)은 정하지 않는다 — 진입 값이 그 비교의 값이 아니다(`written_before`).
폭: 정수 범위 변수마다 w = 1…5 의 [v−w, v+w], 타입 범위를 넘으면 안쪽으로 민다(점 수 2w+1, 27-32 (가)).
폭 0 고정: 규칙 A 인덱스 변수 + 반복 조건의 정수 칸(loop_bound) + 배열 index 로 쓰인 정수 칸(array_index)(27-31 (다)).
판단 기준 B(27-32 (나)): 기준점을 정한 직접 비교의 범위 변수는 w = 1 에서 그 경계를 걸쳐야 한다 — 아니면 생성기 결함 목록.
same_cell(27-33): 사유가 붙는 것만 남긴다 — guard_equal(검사 통과용 주소 같음), external_effect_unmodeled(같은 수신자·함수·인자의 외부 반환).
    그 밖의 겹침은 케이스를 _invalid 로 보낸다.
"""
from __future__ import annotations

import os
import re

import time

import make_cases as MC
import z3_ast as Z3A

VERSION = "d2-b.23"  # d2-b.23 (2026-12-26, baseline B-2026-12-15-449 — v24 통째, DECISIONS D2-73·C-51·27-70·27-71): 외부 반환 행 = 이름 하나 = 자리 목록(sites·site_named·call.canonical/sig/selector/tail/returns),
#   실행 환경 행(env)·같은 호출 값 맞추기(ext_same_call_unified)·storage 참조 파라미터 가리킬 곳 고르지 않음(27-70 — 값·빈칸 행 없음, 대상 자신의 것이면 unsupported storage_param_unbound, 27-72) — make_cases.Builder·gen_cases 가 한다. v23 엔진 칸(unnamed)은 받지 않는다.
# d2-b.22 (2026-12-25, LOG_impl I-2026-12-24-218 이어서 138 — 검증 세션 요청, baseline B-379 출처 결함): v23 사본 판.
#   index 식 `k ± c` 의 offset(④ D-3, 이어서 95): 미리 정한 값 = index 가 0 이상인 가장 작은 값, 길이 밖 판정과 arrays 행에 offset·index,
#   엔진 칸 키의 index 식으로 길이 밖 찾기(conflicts 의 source slot_key — 값은 고르지 않음). Builder 에 walk 를 넘김(SLOT_START_NAME_DESIGN 3-6).
#   같은 소스에서 d2-b.21 과 다른 케이스가 나올 수 있다.
# d2-b.21 (2026-12-19, 검증 세션 요청, LOG_impl I-2026-12-19-204): 엔진 v20 의 칸과 조건식 글로 만든다 — 생성기 걸음(ast_conds)이 호출을
#   깊이 6 에서 멈추지 않고 지금 경로에 있는 함수를 다시 부를 때만 멈춘다(엔진 칸 도출과 같은 규칙, KNOWN_ISSUES I92). 엔진 쪽에서 조건식 글의 괄호가 지켜지고(I94)
#   modifier 인자가 읽는 칸이 나온다(I98). 같은 소스에서 d2-b.20 과 다른 케이스가 나올 수 있다.
# d2-b.20 (2026-12-16, 검증 세션 제안, LOG_impl I-164): 진단 slot_check(gen_cases)의 AST 읽기 뿌리에서 constant·상수식 immutable 을
#   뺀다 — 케이스 내용은 바뀌지 않는다(_validate rows 의 slot_check·manifest summary slot_check_ast_only 만). 같은 날 엔진 칸 도출 고침(callee 후보 =
#   해석기 디스패치, 문자열 리터럴 글자 참조 제거 — engine_api·Analyzer/IndexDeps)은 엔진 쪽이라 생성기 판과 무관하지만 케이스 칸이 바뀔 수 있다.
# d2-b.19 (2026-12-16, tv8 회귀 수정 — 사용자 결정 "엔진 고침 (추천)", 검증 세션 전달, LOG_impl I-161):
#   자기 캐스트 판정(ast_conds._self_cast)은 바깥 형변환이 interface·contract 일 때만 — 엔진 IReturnKey.self_cast_receiver 와 같은 규칙(27-66).
#   이 데이터셋에서 생성기 행동은 바뀌지 않는다(address(this) 의 using-for 호출 0 함수, 주소 내장 멤버는 생성기 걸음의 호출 대상이 아니다).
# d2-b.18 (2026-12-16, 생성기 결함 수정 — 검증 세션 전달 tv7 LinearInterestModel.calculateInterestAmount, LOG_impl I-160):
#   케이스 params 를 이름이 아니라 위치로 싣는다(make_cases.emit) — 이름 없는 파라미터 둘 이상이 한 행으로 합쳐지던 결함. 칸·길이 행은 이름 있는 파라미터에만 붙는다.
# d2-b.17 (2026-12-16, 사용자 결정 "엔진 고침 (추천)"·"생성기 고침 (추천)", 검증 세션 전달, LOG_impl I-156·I-157,
#   evaluation/SELF_CAST_CALL_DESIGN.md): (1) 자기 캐스트 `I(address(this)).f()` = this.f()(엔진 Evaluation·칸 도출과 같게 본문을 this 문맥으로 걷고
#   외부 호출 기록에서 뺀다). (2) AST 쪽 외부 호출 키를 엔진 IReturn 키 규칙(DECISIONS 8)에 맞춘다 — 수신자에 형변환 아닌 호출이 있으면
#   `<정적 타입>().f()`, `payable(x)` 는 payable 로 적는다. (3) 반복 판정(27-35·27-37 (1))의 이름 모으기가 지역 값 별칭(27-53)도 따라간다.
# d2-b.16 (2026-12-15, 사용자 결정 "고친다 (추천)", 검증 세션 전달, LOG_impl I-143·I-144, DECISIONS 27-64):
#   슬롯 도출(engine_api pointer_bindings)이 지역 storage 포인터를 다른 지역 포인터(의 접근)에 묶는 꼴을 전이적으로 옮긴다 — 생성기 코드는 그대로이고
#   케이스의 칸이 바뀐다(GovernorAlpha/Bravo `Receipt storage receipt = proposal.receipts[voter];` 의 receipt.hasVoted 등이 칸이 된다).
# d2-b.15 (2026-12-15, 생성기 결함 수정 — 검증 세션 전달 tuning_v4 하네스 H2 cg2_receiver_mismatch, LOG_impl I-140, DECISIONS 27-63):
#   외부 호출 수신자 식의 뿌리 상태 변수가 호출 전에 대상 몸(callee 포함) 안에서 다시 쓰이면 진입 저장값으로 풀지 않는다 — `v = e;` 의 e 로 풀 수 있으면 그 주소,
#   아니면 receiver_address 없음(CErc20.initialize `underlying = underlying_; EIP20Interface(underlying).totalSupply();`).
# d2-b.14 (2026-12-14, 사용자 결정 "제안한대로 해줘", 검증 세션 전달, LOG_impl I-120, DECISIONS 27-62):
#   internal·private 대상이 같은 실행 맥락에서 Yul calldataload·calldatasize 나 msg.sig 를 읽으면 빈칸 사유 calldata_read(by tool, 케이스 partial).
#   생성기 결함 둘(VERIFY tv2 독립 판정): (A) 같은 callee 호출 노드를 다른 치환으로 여러 번 걸어도 반환식은 그 자리의 치환으로 푼다(Walk.call_ret),
#   (B) bool 조건 사슬 callee(`if (C) return true; return false;`)는 반환식 = 같은 조건식, 그 if 는 조기 return 회피로 적지 않는다(_bool_selector).
# d2-b.13 (2026-12-14, 사용자 결정 "A: 빈 저장 칸을 0으로 보고 맞춤 (Recommended)", VERIFY_I-2026-12-14-115, LOG_impl I-116):
#   z3 단계의 `&&`·`||` 안 opaque 잎이 생성기가 비운 저장 칸이면 0(bool false·주소 0)으로 번역(27-55 (다) 예외, z3_ast.zero_roots·zero_logic, 기록 z3.unfilled_zero),
#   receiver_unresolved 는 주소 없는 행끼리 값이 둘 이상일 때만(하네스 cg2_receiver_ambiguous 와 같은 기준).
# d2-b.12 (2026-12-14, 검증 세션 시작 신호·사용자 결정 27-59 "좁게 고치고 나머지는 한계", LOG_impl I-115): 생성기 결함 수정 —
#   (가) if-return 의 else 가 늘 revert 면 검사(check) (나) 키 안 직선 callee·`payable(x)` 이름을 엔진 키로 (다) 반복 시작 칸은 반복 상한이 아니다
#   (라) enum 칸 같음 검사 (마) 동적 배열 원소 칸을 묶인 index 값으로 (바) this.f() 본문의 빈칸 사유 (사) 외부 반환을 거친 수신자 주소·못 풀면 길이 갈리지 않는 행은 비움.
# d2-b.11 (2026-12-14 사용자 결정 "응 그렇게 고치고 자료흐름은 한계로 두자", LOG_impl I-110, DECISIONS 27-57): z3 단계 결함 수정 넷 —
#   (가) `{ if (k) revert; … return x; }` 몸도 탈출 갈래(ast_conds._if_branch) (나) 정수 mapping 키로만 쓰이는 칸은 묶지 않는다
#   (다) z3 번역은 검사 시점의 별칭 상태(z3_ast._at), storage 포인터 필드 쓰기는 값 별칭이 아니라 뿌리 쓰기 (라) 이름 있는 반환 변수 직선 대입 = 반환식.
# d2-b.10 (2026-12-13 사용자 결정 "z3 단계 넣자 제안한 대로 진행해줘", LOG_impl I-106, DECISIONS 27-55): 기준점 뒤 AST 기반 z3 단계
#   (z3_ast) — 검사 통과 쪽·checked 산술 암묵 검사를 부드러운 제약으로 순회 순서 사전식으로 함께 풀고, 바뀐 칸은 선호값(d2-b.9)에 가장 가깝게.
#   폭 0 고정 칸·index·enum 칸·문맥 전역·msg.sender 는 묶는다. 기록 base_point.z3. IQDEBUG_BP_Z3=0 으로 끈다.
# d2-b.9 (2026-12-13 사용자 결정 "고친다"·"그렇게하자", LOG_impl I-104):
#   (가) index 가 곧바로 진입 칸인 배열 접근의 그 칸(상태변수·mapping 값·struct 필드·파라미터 경로)은 기준점이 정하지 않으면 0 — 파라미터 index
#        규칙과 같게. 결과 값이 넣은 원소 수 밖이면 conflicts(array_index_out_of_range).
#   (나) 기준점 비교에서 문맥 전역 block.timestamp·block.number·now 는 케이스 고정값(make_cases.CONTEXT) 상수 — 입력 쪽을 상수 비교 규칙으로.
#        그 전역이 식 안에 있으면(`block.timestamp + d`) 정하지 않고 unmatched `context_expr`.
#   (다) 정수 진입 칸이 enum 으로 형변환되면 기준점이 정하지 않은 그 칸은 0, 멤버 수 밖이면 conflicts(enum_cast_out_of_range).
# d2-b.8 (2026-12-13 사용자 결정 "넓히자", LOG_impl I-103): 기준점·판단 기준 B 가 비교 쪽을 지역 값 별칭으로 푼다(`uint bal = b[a]; require(bal >= x)`).
# d2-b.7 (2026-12-13, LOG_impl I-101): 지역 memory 필드를 `+=`·`++`·delete·깊은 경로로 바꾼 뒤엔 그 필드 별칭으로 키·수신자를 풀지 않는다(ast_conds._invalidate_local).
# d2-b.6 (2026-12-13, LOG_impl I-100): 비교 상수의 정수 형변환을 폭으로 자른다(ast_conds.Walk.const) — `uint(-1)` 이 c = −1 이던 결함.
#   판단 기준 B: 칸 타입 범위 전체에서 갈리지 않는 비교(uint8 `<= 255`)는 위반 대신 `type_tautology` 로 센다.
# d2-b.5 (2026-12-13, LOG_impl I-75): 기준 실행이 생성자를 건너뛴다 — 값이 소스로 정해지는 immutable(상수식·address(this))을
                     #   `immutable_fixed` 로 싣고, `immutable x = address(this)` 입력 칸 값은 self.
# d2-b.4 (2026-12-12, LOG_impl I-68): 칸 도출·규칙 A 의 using-for 범위 = 실행 중인 함수의 소속(footprint 가 라이브러리 안 using 을 따라간다),
                     #   AST Yul `.slot` 읽기도 pointer(대조용). (생성 상한 27-47–27-49·엔진 D2-44·45 는 d2-b.3 생성 판, I-67 에 이미 들어 있었다)
                     #   I-70: eth_transfer 에 new C{value: v}() 덧붙임 — 데이터셋 0 건, 케이스 내용 불변이라 판 이름 유지(CASE_SCHEMA d2-b.4)
# d2-b.3 (2026-12-12, DECISIONS 27-40·27-41·27-42): 빈칸 사유 보강·정적 Yul unsupported·반복 상한 값 3·기준점을 미리 정한 값으로
# (이전) d2-b.2   # d2-b.2 (2026-12-12, DECISIONS 27-39): 기준점끼리 겹치면 나중 칸을 같은 비교를 만족하는 다음 값으로 옮긴다
WIDTHS = (1, 2, 3, 4, 5)
LOOP_BOUND_VALUE = 3                 # (27-40 (바)) 반복 상한 폭 0 고정 칸의 값 = 배열 원소 수(make_cases.ARRAY_LEN)
# (27-40 (차)) 기준점의 getter 펼치기 — baseline 의 B0 100 입구 실패 수를 본 뒤 사용자가 정한다. 그 전에는 끈다.
#   2026-12-12 사용자 결정(VERIFY_B-38, 검증 세션 전달 "응 getter 펼치기 켜서 d2-b.3 생성하게 해줘") — 기본 켬, IQDEBUG_BP_GETTER=0 으로 끈다
GETTER_EXPAND = os.environ.get("IQDEBUG_BP_GETTER", "1") != "0"
Z3_ON = os.environ.get("IQDEBUG_BP_Z3", "1") != "0"      # (I-106, 27-55) z3 단계
LAST_Z3_MS = 0                                           # 마지막 build_case 의 z3 단계 시간(ms, 회차 합)
FLIP = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "==", "!=": "!="}


def _cmp(x, op, c):
    return {"<": x < c, "<=": x <= c, ">": x > c, ">=": x >= c, "==": x == c, "!=": x != c}[op]


def _int_range(s):
    bits = getattr(s, "bits", None) or 256
    if getattr(s, "signed", False):
        return -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    return 0, (1 << bits) - 1


def choose_int(op, c, truth, lo, hi):
    """x op c 가 truth 가 되는 값 중 경계 바로 옆(타입 범위 안). 없으면 None."""
    cands = {"<": (c - 1, c), "<=": (c, c + 1), ">": (c + 1, c), ">=": (c, c - 1),
             "==": (c, c + 1), "!=": (c + 1, c)}[op]
    v = cands[0] if truth else cands[1]
    if lo <= v <= hi and _cmp(v, op, c) == truth:
        return v
    for alt in (c - 1, c + 1, c):                      # 경계 반대편 옆(== 거짓·!= 참에서 c+1 이 넘칠 때)
        if lo <= alt <= hi and _cmp(alt, op, c) == truth:
            return alt
    return None


def bounds(v, w, lo, hi):
    """[v−w, v+w] — 타입 범위를 넘으면 안쪽으로 민다(점 수 2w+1 유지, 범위가 그보다 좁으면 범위 전체)."""
    a, b = v - w, v + w
    if hi - lo < 2 * w:
        return lo, hi
    if a < lo:
        a, b = lo, lo + 2 * w
    if b > hi:
        a, b = hi - 2 * w, hi
    return a, b


def atoms(cond, truth, out):
    """극성을 따라 원자로 나눈다 → [(원자 노드, 원하는 참·거짓)]."""
    if not isinstance(cond, dict):
        return
    t = cond.get("nodeType")
    if t == "TupleExpression" and len(cond.get("components") or []) == 1:
        return atoms(cond["components"][0], truth, out)
    if t == "UnaryOperation" and cond.get("operator") == "!":
        return atoms(cond.get("subExpression"), not truth, out)
    if t == "BinaryOperation" and cond.get("operator") == "&&":
        atoms(cond.get("leftExpression"), truth, out)
        if truth:
            atoms(cond.get("rightExpression"), truth, out)
        return
    if t == "BinaryOperation" and cond.get("operator") == "||":
        atoms(cond.get("leftExpression"), truth, out)
        if not truth:
            atoms(cond.get("rightExpression"), truth, out)
        return
    out.append((cond, truth))


def _root(key):
    return re.split(r"[\[.(]", key, 1)[0]


def plan(builder, walk, concretize=True):
    """기준점 계획 → dict(overrides[(key, val, iq)], centers{key: 출처}, guard_keys, loop_keys, unmatched[], conflicts[], early_return)."""
    slots = {k: s for s, k, _v in builder.placed}
    # (I-64) 배열 칸은 원소 키로만 placed 에 들어간다 — 길이 기준점(27-43 (나))이 배열 칸 자체를 찾도록 받은 칸 목록에서 더한다
    for s_ in builder.slots:
        if s_.valueKind == "array" and getattr(s_, "arrayElements", None) and s_.key not in slots:
            slots[s_.key] = s_
    payable = (walk.fn.get("stateMutability") == "payable") if walk is not None else False
    decided, overrides, centers, guard_keys = {}, [], {}, set()
    unmatched, conflicts, loop_keys = [], [], set()
    array_len = {}                     # (VERIFY_B-38 (b)) 동적 배열 칸 → 원소 수(길이 직접 비교의 통과 쪽, 상한 STATIC_MAX)
    early = 0
    if walk is None:
        return {"overrides": [], "centers": {}, "guard_keys": set(), "loop_keys": set(), "unmatched": [], "conflicts": [],
                "early_return": 0, "payable": payable}

    def val_of(k):
        return decided[k][0] if k in decided else builder.env.get(k)

    idx_pin = index_pinned(walk) if concretize else set()      # p0(미리 정한 index 값을 넣기 전)에서는 원소 키를 풀지 않는다

    def _cz(k):
        # (I-115 (마)) 동적 배열 원소 칸 — index 가 묶인 칸이면 그 값으로 바꾼 키(`creditLines[loanId].isClosed` → `creditLines[0].isClosed`)
        return Z3A.concrete_key(k, val_of, idx_pin, lambda x: x in slots)

    def decide(k, val, iq, src):
        if k in decided:
            if decided[k][0] != val:
                conflicts.append({"slot": k, "kept": decided[k][0], "wanted": val, "where": src["where"]})
            return
        decided[k] = (val, iq)
        overrides.append((k, val, iq))
        centers[k] = src

    # (VERIFY_B-38 (2-b) 보충) 길이끼리 같음을 요구하는 배열(`targets.length == values.length`)은 한 묶음 — 길이 기준점을 함께 받는다
    group = {}

    def _find(x):
        while group.get(x, x) != x:
            x = group[x]
        return x
    for ch in walk.checks:
        if ch["branch"] == "loop":
            continue
        want0 = {"check": True, "revert": False, "return": False, "plain": True}[ch["branch"]]
        for a, tr, sb in _flat(ch["cond"], want0, walk, ch["subst"]):
            if a.get("nodeType") == "BinaryOperation" and a.get("operator") in ("==", "!=") and (a["operator"] == "==") == tr:
                sb = ch["subst"] if sb is None else sb
                x, y = walk.render(a.get("leftExpression") or {}, sb), walk.render(a.get("rightExpression") or {}, sb)
                if x and y and x.endswith(".length") and y.endswith(".length"):
                    bx, by = x[: -len(".length")], y[: -len(".length")]
                    if all(b in slots and slots[b].valueKind == "array" for b in (bx, by)):
                        group[_find(bx)] = _find(by)

    def _members(b):
        r = _find(b)
        return sorted({x for x in list(group) + list(group.values()) + [b] if _find(x) == r})

    for ch in walk.checks:
        br = ch["branch"]
        if br == "loop":
            for a, _tr, _sb in _flat(ch["cond"]):
                for side in ("leftExpression", "rightExpression"):
                    r = walk.render(a.get(side) or {}, ch["subst"]) if a.get("nodeType") == "BinaryOperation" else None
                    if r in slots:
                        loop_keys.add(r)
            continue
        want = {"check": True, "revert": False, "return": False, "plain": True}[br]
        if br == "return":
            early += 1
        guard = br in ("check", "revert")
        for a, truth, asub in _flat(ch["cond"], want, walk, ch["subst"]):
            asub = ch["subst"] if asub is None else asub
            src = {"kind": ch["kind"], "branch": br, "where": ch["where"]}
            if asub is not ch["subst"]:
                src["getter"] = True                    # (D10) 펼친 getter 반환식에서 온 원자
            t = a.get("nodeType")
            if t == "BinaryOperation" and a.get("operator") in FLIP:
                op = a["operator"]
                L, Ls = _expand(walk, a.get("leftExpression") or {}, asub)
                R, Rs = _expand(walk, a.get("rightExpression") or {}, asub)
                if L is not a.get("leftExpression") or R is not a.get("rightExpression"):
                    src["getter"] = True
                lk, rk = _cz(_side(walk, L, Ls, ch)), _cz(_side(walk, R, Rs, ch))
                if (lk and walk.render(L, Ls) is None) or (rk and walk.render(R, Rs) is None):
                    src["via_local"] = True             # (I-103) 지역 값 별칭으로 푼 비교 쪽
                lc, rc = walk.const(L, Ls), walk.const(R, Rs)
                # (I-104 (나)) 문맥 전역은 케이스에서 고정값 — 상수로 본다(예전엔 칸 대 칸 slot_vs_slot 으로 값을 정하지 않았다)
                if lc is None and lk in CTX_CONST:
                    lc = ("int", MC.CONTEXT[CTX_CONST[lk]])
                    src["context_const"] = lk
                if rc is None and rk in CTX_CONST:
                    rc = ("int", MC.CONTEXT[CTX_CONST[rk]])
                    src["context_const"] = rk
                # (VERIFY_B-38 (b)) 동적 배열 길이 대 상수 — 원소 수를 통과 쪽 경계 옆으로(배열 칸은 원소 목록으로 채운다)
                for side, cc, o2 in ((lk, rc, op), (rk, lc, FLIP[op])):
                    if side and side.endswith(".length") and cc is not None and cc[0] == "int":
                        base = side[: -len(".length")]
                        if base in slots and slots[base].valueKind == "array":
                            if _root(base) in ch["written"]:
                                unmatched.append({"slot": base, "why": "written_before", "where": ch["where"]})
                            elif base not in array_len:
                                v = choose_int(o2, cc[1], truth, 0, (1 << 256) - 1)
                                if v is None:
                                    unmatched.append({"slot": base, "why": "length_unsatisfiable", "where": ch["where"]})
                                else:
                                    if v > MC.STATIC_MAX:
                                        # 상한(8)을 넘으면 상한 값으로 두고 사유를 남긴다(검사는 통과 쪽이 아니게 된다)
                                        unmatched.append({"slot": base, "why": "length_capped", "wanted": v, "where": ch["where"]})
                                        v = MC.STATIC_MAX
                                    for mb in _members(base):
                                        if mb in array_len:
                                            continue
                                        array_len[mb] = v           # 묶인 배열은 같은 길이(길이끼리 같음 검사를 깨지 않게)
                                        centers[mb + ".length"] = {**src, "op": o2, "c": cc[1], "truth": truth,
                                                                   **({"via_group": base} if mb != base else {})}
                            side = None
                if (lk or "").endswith(".length") or (rk or "").endswith(".length"):
                    if any(x.endswith(".length") and x[: -len(".length")] in slots for x in (lk or "", rk or "")):
                        continue
                if lk in slots and rc is not None:
                    k, c, o = lk, rc, op
                elif rk in slots and lc is not None:
                    k, c, o = rk, lc, FLIP[op]
                elif lk in slots and rk in slots or (lk in slots and rk == "msg.sender") or (rk in slots and lk == "msg.sender"):
                    _addr_pair(builder, slots, lk, rk, op, truth, guard, src, decide, guard_keys, unmatched, ch, val_of)
                    continue
                else:
                    # (I-104 (나)) 문맥 전역이 식 안에 있는 쪽(`deadline > block.timestamp + d`)은 이번 규칙 밖 — 사유를 따로 남긴다
                    why = "context_expr" if (_has_ctx(L) and lk not in CTX_CONST) or (_has_ctx(R) and rk not in CTX_CONST) else "not_direct"
                    unmatched.append({"why": why, "where": ch["where"]})
                    continue
                if _root(k) in ch["written"]:
                    unmatched.append({"slot": k, "why": "written_before", "where": ch["where"]})
                    continue
                s = slots[k]
                if s.kind == "GlobalVar" and k == "msg.value" and not payable:
                    unmatched.append({"slot": k, "why": "msg_value_not_payable", "where": ch["where"]})
                    continue
                if s.kind == "GlobalVar" and k == "msg.sender" and c[0] in ("addr", "int") and guard and (o == "==") == truth:
                    # (VERIFY_B-38 (a), 27-31 (가)) 검사가 msg.sender 와 상수 주소의 같음을 요구(`require(owner == msg.sender)`, owner 상수)
                    #   → sender 를 그 상수 주소로. 하네스는 케이스의 sender 별칭으로 호출한다.
                    n = c[1]
                    alias = builder.id_alias.get(n) or builder._literal_alias(n)
                    decide(k, alias, {"t": "address", "id": builder.addresses[alias]["id"]}, {**src, "op": o, "truth": truth})
                    guard_keys.add(k)
                    continue
                if s.kind == "GlobalVar" and k != "msg.value":
                    unmatched.append({"slot": k, "why": "context_fixed", "where": ch["where"]})
                    continue
                if s.valueKind == "interval" and c[0] == "int":
                    lo, hi = _int_range(s)
                    v = choose_int(o, c[1], truth, lo, hi)
                    if v is None:
                        conflicts.append({"slot": k, "why": "unsatisfiable", "op": o, "c": c[1], "truth": truth, "where": ch["where"]})
                        continue
                    decide(k, v, {"t": "interval", "lo": str(v), "hi": str(v)},
                           {**src, "op": o, "c": c[1], "truth": truth})
                elif s.valueKind == "address" and c[0] in ("addr", "int"):
                    if not guard:
                        continue                               # 검사가 아닌 if 의 주소 비교로는 값을 정하지 않는다
                    if (o == "==") == truth:                    # 같음을 요구
                        n = c[1]
                        alias = "zero" if n == 0 else (builder.id_alias.get(n) or builder._literal_alias(n))
                        decide(k, alias, {"t": "address", "id": builder.addresses[alias]["id"]}, {**src, "op": o, "truth": truth})
                        guard_keys.add(k)
                elif s.valueKind == "bool" and c[0] == "bool":
                    if guard:
                        b = (c[1] if (o == "==") == truth else not c[1])
                        decide(k, b, {"t": "bool", "v": "true" if b else "false"}, {**src, "op": o, "truth": truth})
                elif s.valueKind == "enum" and c[0] == "enum" and o in ("==", "!="):
                    # (2026-12-14, LOG_impl I-115 (라), VERIFY t1b StakefishServicesContract.depositOnBehalfOf) enum 칸의 같음 검사 — 같음을 요구하면 그 멤버,
                    #   다름을 요구하면 그 멤버가 아닌 첫 멤버. 검사(guard)일 때만(bool 과 같은 규칙)
                    if guard:
                        ms = list(getattr(s, "enumMembers", None) or [])
                        v = c[2] if (o == "==") == truth else next((m for m in ms if m != c[2]), None)
                        if v is None or v not in ms:
                            unmatched.append({"slot": k, "why": "enum_member_unknown", "where": ch["where"]})
                            continue
                        decide(k, v, {"t": "enum", "v": v}, {**src, "op": o, "member": c[2], "truth": truth})
                else:
                    unmatched.append({"slot": k, "why": "kind_" + str(s.valueKind), "where": ch["where"]})
            else:
                k = _cz(_side(walk, a, asub, ch))
                if k is not None and walk.render(a, asub) is None:
                    src["via_local"] = True
                if k in slots and slots[k].valueKind == "bool" and guard:
                    if _root(k) in ch["written"]:
                        unmatched.append({"slot": k, "why": "written_before", "where": ch["where"]})
                        continue
                    decide(k, truth, {"t": "bool", "v": "true" if truth else "false"}, {**src, "truth": truth})
                elif k is None:
                    unmatched.append({"why": "not_direct", "where": ch["where"]})
    return {"overrides": overrides, "centers": centers, "guard_keys": guard_keys, "loop_keys": loop_keys,
            "unmatched": unmatched, "conflicts": conflicts, "early_return": early, "payable": payable,
            "array_len": array_len}


CTX_CONST = {"block.timestamp": "block.timestamp", "now": "block.timestamp", "block.number": "block.number"}   # (I-104 (나)) 렌더 이름 → CONTEXT 키


def _has_ctx(n, depth=0):
    """(I-104 (나)) 식 안에 block.timestamp·block.number·now 가 있는가."""
    if isinstance(n, list):
        return any(_has_ctx(x, depth + 1) for x in n)
    if not isinstance(n, dict) or depth > 40:
        return False
    if n.get("nodeType") == "MemberAccess" and n.get("memberName") in ("timestamp", "number") \
            and (n.get("expression") or {}).get("nodeType") == "Identifier" and (n.get("expression") or {}).get("name") == "block":
        return True
    if n.get("nodeType") == "Identifier" and n.get("name") == "now":
        return True
    return any(_has_ctx(v, depth + 1) for kk, v in n.items() if isinstance(v, (dict, list)) and kk != "typeDescriptions")


def index_pinned(walk):
    """(I-115 (마)) 값이 미리 정해져 기준점·z3 가 바꾸지 않는 index 칸 — 배열 index·반복 상한·길이(mapping 키로만 쓰이는 칸은 뺀다, I-110 (나))."""
    if walk is None:
        return set()
    fk = getattr(walk, "fixed_keys", None) or {}
    return {k for k, ks in fk.items() if set(ks if isinstance(ks, list) else [ks]) - {"mapping_key"}} \
        | set(getattr(walk, "array_index_keys", None) or ()) | set(getattr(walk, "array_index_direct", None) or {})


def _side(walk, n, sub, ch):
    """(2026-12-13 사용자 결정 "넓히자", LOG_impl I-103) 비교 쪽·bool 원자 → 칸 키. 진입 이름이면 render, 아니면 검사 시점의 지역 값 별칭
    (`ast_conds.Walk._local_aliases` — 비교 전 다시 쓰인 지역·반복 안에서 쓰이는 이름은 풀지 않음)."""
    r = walk.render(n, sub)
    if r is not None:
        return r
    return (ch.get("local_alias") or {}).get(id(n))


def _expand(walk, n, sub, depth=0):
    """(D10, 27-11) 직선 getter 호출(`paused()`, `proposalThreshold()`, `ownerOf(id)`)을 반환식으로 바꾼다 → (식, 치환).
    반환식이 callee 지역 변수(`return owner`)면 그 초기화식으로. 펼치지 못하면 그대로."""
    if not GETTER_EXPAND or walk is None or depth > 4 or not isinstance(n, dict):
        return n, sub
    if n.get("nodeType") == "FunctionCall" and id(n) in getattr(walk, "_call_straight", ()):
        e, s2 = walk.call_ret(n, sub)                  # (d2-b.14 (A)) 이 자리의 치환으로 다시 묶은 반환식(예전엔 노드를 마지막에 걸은 호출의 치환)
        if e.get("nodeType") == "Identifier":
            d = walk.ast.nodes.get(e.get("referencedDeclaration"))
            if d is not None and d["id"] in walk._val_alias:
                e, s2 = walk._val_alias[d["id"]]
                s2 = walk.rebind(n, s2, sub)
        return _expand(walk, e, s2, depth + 1)
    if n.get("nodeType") == "TupleExpression" and len(n.get("components") or []) == 1:
        return _expand(walk, n["components"][0], sub, depth + 1)
    return n, sub


def _flat(cond, truth=True, walk=None, sub=None):
    """조건 → [(원자, 진리, 치환)]. 치환 None = 검사 자리의 치환. getter 펼치기가 켜지면 원자가 직선 getter 호출일 때 반환식으로 다시 나눈다."""
    out = []
    atoms(cond, truth, out)
    res = []
    for a, tr in out:
        e, s2 = _expand(walk, a, sub)
        if e is not a:
            res.extend(_flat(e, tr, walk, s2))
        else:
            res.append((a, tr, sub))
    return res


def _addr_pair(builder, slots, lk, rk, op, truth, guard, src, decide, guard_keys, unmatched, ch, val_of):
    """칸 vs 칸(또는 msg.sender): 주소이고 검사가 같음을 요구할 때만 한쪽을 다른 쪽 별칭으로 — msg.sender 쪽은 고정, 둘 다 칸이면 오른쪽을 바꾼다."""
    if lk == "msg.sender":
        k, other = rk, lk
    elif rk == "msg.sender":
        k, other = lk, rk
    else:
        k, other = rk, lk
    s = slots.get(k)
    if s is None or s.valueKind != "address":
        unmatched.append({"slot": k, "why": "slot_vs_slot", "where": ch["where"]})   # 칸 대 칸 정수 비교 등(27-31 §4-5: 정하지 않음)
        return
    if op not in ("==", "!=") or not guard or (op == "==") != truth:
        return                                         # 같음을 요구하는 검사가 아니면 구체 키마다 다른 별칭 그대로
    if _root(k) in ch["written"]:
        unmatched.append({"slot": k, "why": "written_before", "where": ch["where"]})
        return
    ov = "sender" if other == "msg.sender" else val_of(other)
    if ov is None or ov not in builder.addresses:
        unmatched.append({"slot": k, "why": "addr_pair_value", "where": ch["where"]})
        return
    decide(k, ov, {"t": "address", "id": builder.addresses[ov]["id"]}, {**src, "op": op, "truth": truth, "same_as": other})
    guard_keys.update({k, other})


def finish(builder, walk, p):
    """기준점을 넣은 Builder → 케이스 몸통. 폭·폭 0 고정·판단 기준 B·same_cell 사유를 단다. 반환 (body, invalid_reason | None)."""
    builder.unified = []
    builder.unify_cells()
    body = builder.emit()
    slots = {k: s for s, k, _v in builder.placed}
    rng = body["range"]
    fixed_extra = {}
    for k in sorted(p["loop_keys"]):
        fixed_extra[k] = "loop_bound"
    for k in sorted(walk.array_index_keys if walk is not None else ()):
        if k in slots and slots[k].valueKind == "interval":
            fixed_extra.setdefault(k, "array_index")
    # (27-31 (다), VERIFY_I-54) index 식·반복 조건에서 읽히는 진입 칸(별칭·callee·struct 생성식을 따라 푼 것)도 폭 0
    for k, kinds in sorted((getattr(walk, "fixed_keys", None) or {}).items()):
        if k in slots and slots[k].valueKind == "interval":
            fixed_extra.setdefault(k, kinds if isinstance(kinds, list) else [kinds])
    keep = []
    for v in rng.get("vars") or []:
        if v["slot"] in fixed_extra:
            ks = fixed_extra[v["slot"]]
            ks = ks if isinstance(ks, list) else [ks]
            # (VERIFY_I-56 권고) 사유는 목록으로 — kind 는 첫 경로(하위 호환), kinds 는 모든 경로
            rng.setdefault("index_fixed", []).append({"slot": v["slot"], "kind": ks[0], "kinds": ks})
        else:
            keep.append(v)
    crit = {"checked": 0, "violations": []}
    for v in keep:
        s = slots.get(v["slot"])
        lo, hi = _int_range(s) if s is not None else (0, (1 << 256) - 1)
        c0 = v["center"]
        v["bounds"] = {str(w): list(bounds(c0, w, lo, hi)) for w in WIDTHS}
        src = p["centers"].get(v["slot"])
        if src and v["slot"] in (p.get("z3_changed") or ()):
            # (I-106, 27-55) z3 단계가 다른 검사와 함께 풀려고 옮긴 기준점 — 경계 바로 옆이 아니므로 기준 B 에서 따로 센다
            crit.setdefault("z3_changed", []).append({"slot": v["slot"], "center": c0, "op": src.get("op"), "c": src.get("c")})
            src = None
        if v["slot"] in (p.get("moved") or {}):
            crit.setdefault("moved_for_distinct", []).append({"slot": v["slot"], **p["moved"][v["slot"]]})
            src = None                                  # (27-39) 겹침 회피로 옮긴 칸 — 경계 바로 옆이 아니므로 기준 B 에서 따로 센다
        if src and "op" in src and "c" in src:
            a, b = v["bounds"]["1"]
            vals = {_cmp(x, src["op"], src["c"]) for x in range(a, b + 1)}
            v["boundary"] = {"op": src["op"], "c": src["c"], "kind": src["kind"], "branch": src["branch"],
                             "where": src["where"], "crosses_w1": len(vals) == 2}
            crit["checked"] += 1
            if len(vals) != 2:
                row = {"slot": v["slot"], "center": c0, "bounds_w1": [a, b], "op": src["op"], "c": src["c"]}
                # (2026-12-13, LOG_impl I-100) 칸 타입 범위 전체에서 참·거짓이 갈리지 않는 비교(예: uint8 칸 `<= 255`)는 경계가 없다 —
                #   생성기가 고칠 것이 없으므로 위반이 아니라 `type_tautology` 로 따로 센다(moved_for_distinct 와 같은 취지).
                probe = {x for x in (lo, hi, src["c"] - 1, src["c"], src["c"] + 1) if lo <= x <= hi}
                if len({_cmp(x, src["op"], src["c"]) for x in probe}) == 1:
                    crit.setdefault("type_tautology", []).append({**row, "type_range": [lo, hi]})
                else:
                    crit["violations"].append(row)
    rng["vars"] = keep
    rng["widths"] = list(WIDTHS)
    # (VERIFY_I-54 후속) reinstantiate 는 emit 이 폭 0 고정을 옮기기 전에 붙인다 — 남은 범위 변수로 다시 정한다(index 출처가 모두 폭 0 이면 거짓)
    live = {v["slot"] for v in keep}
    for row in (body.get("state") or []) + [f for pr in body.get("params") or [] for f in pr.get("fields") or []]:
        if "index_sources" in row:
            if set(row["index_sources"]) & live:
                row["reinstantiate"] = True
            else:
                row.pop("reinstantiate", None)
    rng["criterion_b"] = crit
    # same_cell 사유(27-33)
    invalid = None
    unexplained = []
    rows = builder.unified or []
    for r in rows:
        s1, s2 = slots.get(r["slot"]), slots.get(r["same_cell_as"])
        if s1 is not None and s2 is not None and s1.kind == "IReturn" and s2.kind == "IReturn":
            r["reason"] = "external_effect_unmodeled"
            continue
        _p1, _u1, src1 = builder.to_path(r["slot"])
        _p2, _u2, src2 = builder.to_path(r["same_cell_as"])
        if set(src1 or ()) & p["guard_keys"] or set(src2 or ()) & p["guard_keys"]:
            r["reason"] = "guard_equal"
            continue
        r["reason"] = None
        invalid = "same_cell_unexplained"
        unexplained.append((r, set(src1 or ()) | set(src2 or ())))
    if rows:
        body["same_cell"] = rows
    body.pop("boundary", None)
    ms = builder.env.get("msg.sender")
    if ms and ms != "sender" and ms in builder.addresses:
        body["sender"] = ms                     # (VERIFY_B-38 (a)) 하네스가 이 별칭 주소로 호출한다(tx.origin 은 그대로)

    body["base_point"] = {"version": VERSION, "centers": {k: dict(v) for k, v in p["centers"].items()},
                          "conflicts": p["conflicts"], "unmatched": len(p["unmatched"]),
                          "unmatched_why": _count(x["why"] for x in p["unmatched"]),
                          "early_return": p["early_return"], "payable": p["payable"],
                          "guard_equal": sorted(p["guard_keys"]), "moved": p.get("moved") or {}}
    body["base_point"]["array_len"] = dict(p.get("array_len") or {})   # (VERIFY_B-38 (b)) 길이 직접 비교로 정한 원소 수
    body["_unexplained"] = unexplained                  # build_case 가 쓰고 지운다
    return body, invalid


def _count(xs):
    out = {}
    for x in xs:
        out[x] = out.get(x, 0) + 1
    return out


def _next_value(src, v, lo, hi, avoid):
    """(27-39) v 다음으로 그 칸을 정한 비교(op c, truth)를 그대로 만족하는 값 — avoid 에 없는 것. 64 걸음 안에 없으면 None."""
    for step in range(1, 65):
        for x in (v + step, v - step):
            if lo <= x <= hi and x not in avoid and _cmp(x, src["op"], src["c"]) == src["truth"]:
                return x
    return None


def _pick_move(builder, p, unexplained, moved):
    """(27-39) 사유 없는 겹침의 index 출처 중 기준점이 정한 정수 칸 하나를 골라 옮긴다 — 나중에 정해진 칸부터."""
    order = {k: i for i, (k, _v, _iq) in enumerate(p["overrides"])}
    slots = {k: s for s, k, _v in builder.placed}
    cands = set()
    for _r, srcs in unexplained:
        cands |= srcs
    cands = [k for k in sorted(cands) if k in p["centers"] and "op" in p["centers"][k] and "c" in p["centers"][k]
             and k not in p["guard_keys"] and k in slots and slots[k].valueKind == "interval"]
    if not cands:
        return False
    cands.sort(key=lambda k: -order.get(k, -1))
    vals = {k: builder.env.get(k) for k in cands}
    for k in cands:
        lo, hi = _int_range(slots[k])
        cur = vals[k]
        nv = _next_value(p["centers"][k], cur, lo, hi, {x for kk, x in vals.items() if kk != k})
        if nv is not None:
            first = moved.get(k, {}).get("from", cur)
            moved[k] = {"from": first, "to": nv, "because": sorted({r["path"] for r, _s in unexplained})}
            return True
    return False


def _array_index_check(b, body, idx_direct, zeroed, from_check, moved, before_rule):
    """(LOG_impl I-104) index 가 곧바로 진입 칸인 배열 접근마다 그 칸의 값이 넣은 원소 수 안인지 — 동적 = 이 케이스가 넣은 원소 수
    (길이 행), 정적 = min(선언 길이, STATIC_MAX). 밖이면 conflicts 에 `array_index_out_of_range`. 행은 base_point.array_index 에 남긴다."""
    lens = {}
    for _s, cont, n in b.array_lengths:
        c = str(cont).replace(" ", "")
        lens[c] = max(lens.get(c, 0), int(n))
    out = []
    for k in sorted(idx_direct):
        if k not in b.env or not isinstance(b.env[k], int) or isinstance(b.env[k], bool):
            continue
        v = b.env[k]
        src = ("moved" if k in moved else "check" if k in from_check else "zero" if k in zeroed
               else "loop_bound")
        arrays = []
        for u in idx_direct[k]:
            if u["static_len"] is not None:
                n = min(u["static_len"], MC.STATIC_MAX)
            else:
                bk = str(u["base"] or "").replace(" ", "")
                n = lens.get(bk)                       # 길이 행의 키 = 칸 키 틀(`projectsWhitelist[projectId]`)
                if n is None:
                    for ek, ev in sorted(b.env.items(), key=lambda kv: -len(kv[0])):
                        if isinstance(ev, int) and not isinstance(ev, bool) and "[%s]" % ek.replace(" ", "") in bk:
                            bk = bk.replace("[%s]" % ek.replace(" ", ""), "[%d]" % ev)   # 중첩 배열 원소의 구체 키(`orders[0].items`)
                    n = lens.get(bk)
            iv = v + (u.get("offset") or 0)             # (④ D-3) index = 칸 값 + offset(`qs[j + 1]`)
            arrays.append({"base": u["base"], "length": n, "where": u["where"], **({"offset": u["offset"], "index": iv} if u.get("offset") else {})})
            if n is not None and not (0 <= iv < n):
                body["base_point"]["conflicts"].append({"slot": k, "why": "array_index_out_of_range", "kept": v, "array": u["base"],
                                                        "length": n, "source": src, "where": u["where"],
                                                        **({"offset": u["offset"]} if u.get("offset") else {})})
        # before_rule = 이 규칙 전(d2-b.8) 생성기가 이 칸에 주던 값(기준점 넣기 전 Builder) — 규칙이 실제로 바꾼 칸을 세려고
        out.append({"slot": k, "value": v, "source": src, "before_rule": before_rule.get(k), "arrays": arrays})
    # (④ D-3, 검증 63 절 3) 엔진 칸 키의 index 식으로 길이 밖을 찾기만 한다(값은 고르지 않음 — 27-15·59): 동적 배열 원소 칸(`qs[j + 1].m[k]`)의 첫 index 가
    #   진입 칸 하나 또는 "진입 칸 ± 상수"이고 그 칸 값이 정해졌으면 index 를 계산해 이 케이스가 넣은 원소 수와 견준다. AST 가 따라가지 못한 index(다시 쓰인 지역
    #   `jj = j; jj += 1; qs[jj]`)가 길이 밖이면 까닭 없이 되돌림으로 끝나던 것을 conflicts 에 드러낸다. 위 AST 행이 이미 본 칸은 다시 적지 않는다
    seen_k = {r["slot"] for r in out}
    for s in b.slots:
        if getattr(s, "containerKind", None) != "array" or not getattr(s, "container", None):
            continue
        cont = str(s.container)
        if not s.key.startswith(cont + "["):
            continue
        depth, j = 0, len(cont)
        for j in range(len(cont), len(s.key)):
            depth += {"[": 1, "]": -1}.get(s.key[j], 0)
            if depth == 0:
                break
        itxt = s.key[len(cont) + 1:j].strip()
        mo = re.fullmatch(r"(.+?)(?: ([+-]) (\d+))?", itxt)
        x = mo.group(1).strip() if mo else None
        if x is None or x in seen_k or x not in b.env or not isinstance(b.env[x], int) or isinstance(b.env[x], bool):
            continue
        iv = b.env[x] + ((int(mo.group(3)) if mo.group(2) == "+" else -int(mo.group(3))) if mo.group(2) else 0)
        n = lens.get(cont.replace(" ", ""))
        if n is not None and not (0 <= iv < n):
            body["base_point"]["conflicts"].append({"slot": x, "why": "array_index_out_of_range", "kept": b.env[x], "array": cont,
                                                    "length": n, "index": iv, "source": "slot_key", "key": s.key})
    body["base_point"]["array_index"] = out


def _enum_cast_check(b, body, enum_casts, zeroed, from_check, moved, before_rule):
    """(LOG_impl I-104 (다)) enum 으로 형변환되는 정수 칸의 값이 멤버 수 안인지. 밖이면 conflicts 에 `enum_cast_out_of_range`.
    행은 base_point.enum_cast 에 남긴다(before_rule = 이 규칙 전 값)."""
    out = []
    for k in sorted(enum_casts):
        if k not in b.env or not isinstance(b.env[k], int) or isinstance(b.env[k], bool):
            continue
        v = b.env[k]
        src = ("moved" if k in moved else "check" if k in from_check else "zero" if k in zeroed else "loop_bound")
        for u in enum_casts[k]:
            if not (0 <= v < u["members"]):
                body["base_point"]["conflicts"].append({"slot": k, "why": "enum_cast_out_of_range", "kept": v, "enum": u["enum"],
                                                        "members": u["members"], "source": src, "where": u["where"]})
        out.append({"slot": k, "value": v, "source": src, "before_rule": before_rule.get(k),
                    "enums": [{"enum": u["enum"], "members": u["members"], "where": u["where"]} for u in enum_casts[k]]})
    body["base_point"]["enum_cast"] = out


def build_case(f, slots, kw, walk):
    """함수 하나 → (몸통, invalid 사유 | None). make_cases.Builder 로 C0 골격을 채운 뒤 기준점으로 바꾼다.
    (d2-b.3, 27-40 (바)) 기준점 값과 반복 상한 값(3)은 **미리 정한 값(presets)** 으로 넣어 다시 만든다 — 반복 키 펼치기·배열 길이가 그 값을
    따르게(예전엔 assign 뒤에 덮어써서 펼친 키 수가 기본값 10 을 따랐다).
    (27-39) 기준점 값 때문에 사유 없는 같은 칸이 생기면 나중 칸을 옮겨 다시 만든다(최대 8 번)."""
    moved = {}
    body, invalid = None, None
    b0 = MC.Builder(f, slots, conditions=None, walk=walk, **kw)     # (v23 §3-6) walk = 외부 반환 행의 인자 식
    b0.assign()
    p0 = plan(b0, walk, concretize=False)
    # 주소는 별칭 번호가 Builder 마다 밀릴 수 있어 미리 넣지 않는다(assign 뒤 override) — 정수·bool 만 미리 정한다
    presets = {k: (v, iq) for k, v, iq in p0["overrides"] if iq.get("t") in ("interval", "bool")}
    slot_kind = {k: s.valueKind for s, k, _v in b0.placed}
    for k, kinds in sorted((getattr(walk, "fixed_keys", None) or {}).items()):
        ks = kinds if isinstance(kinds, list) else [kinds]
        if "loop_bound" in ks and k not in presets and slot_kind.get(k) == "interval":
            presets[k] = (LOOP_BOUND_VALUE, {"t": "interval", "lo": str(LOOP_BOUND_VALUE), "hi": str(LOOP_BOUND_VALUE)})
    for k in sorted(p0["loop_keys"]):         # (I-71) set 순회 순서를 따르지 않게
        if k not in presets and slot_kind.get(k) == "interval":
            presets[k] = (LOOP_BOUND_VALUE, {"t": "interval", "lo": str(LOOP_BOUND_VALUE), "hi": str(LOOP_BOUND_VALUE)})
    # (2026-12-13 사용자 결정 "고친다", LOG_impl I-104) 배열 index 칸 = 0 — 파라미터에 쓰던 규칙(make_cases.idx_params)을 index 가 곧바로 진입 칸인
    #   모든 배열 접근으로 넓힌다. 검사 기준점·반복 상한 값이 이미 정한 칸은 그 값을 따른다(아래 _array_index_check 가 범위를 본다).
    #   예전엔 10·20·… 이 들어가 동적 배열(원소 3 개) 밖 접근으로 기준 실행이 revert 했다(removeStableCoin).
    idx_direct = getattr(walk, "array_index_direct", None) or {}
    enum_casts = getattr(walk, "enum_casts", None) or {}           # (I-104 (다)) 같은 규칙: 기준점이 정하지 않으면 0(첫 멤버)
    zeroed = set()
    for k in sorted(set(idx_direct) | set(enum_casts)):
        if slot_kind.get(k) == "interval" and k not in presets:
            # (④ D-3) index 식 `k ± c` 의 offset — index 가 0 이상인 가장 작은 값(+c → 0, −c → c). offset 이 없으면 0(I-104 그대로)
            z = max([0] + [-(u.get("offset") or 0) for u in idx_direct.get(k, [])])
            presets[k] = (z, {"t": "interval", "lo": str(z), "hi": str(z)})
            zeroed.add(k)
    # (I-106, 27-55) z3 단계가 묶을 칸 — 지금 값에 키 펼치기·배열 길이·원소 index 가 기대는 칸
    # (I-110 (나)) 정수 mapping 키로만 쓰이는 칸(fixed_keys 사유가 mapping_key 뿐)은 묶지 않는다 — 그 값으로 만드는 구체 경로는 emit 이 다시
    #   풀므로 값이 바뀌어도 맞다(GovernorBravoDelegate.propose `latestProposalIds[msg.sender]` 를 1 로 묶어 unsat 이던 결함). 반복 상한·배열 index·
    #   길이처럼 키 펼치기·원소 수가 그 값에 기대는 칸만 묶는다.
    _fk = getattr(walk, "fixed_keys", None) or {}
    pinned = {k for k, ks in _fk.items() if set(ks if isinstance(ks, list) else [ks]) - {"mapping_key"}} \
        | set(getattr(walk, "array_index_keys", None) or ()) | set(p0["loop_keys"]) | set(idx_direct) | set(enum_casts)
    z3_ms = 0                                 # 기록용 벽시계(결과에 쓰지 않는다)
    for _round in range(8):
        pre = dict(presets)
        for k, m in moved.items():
            pre[k] = (m["to"], {"t": "interval", "lo": str(m["to"]), "hi": str(m["to"])})
        b = MC.Builder(f, slots, conditions=None, walk=walk, **{**kw, "presets": pre, "array_len": p0.get("array_len") or {}})
        b.assign()
        p = plan(b, walk)
        p["moved"] = moved
        # (I-115) 기록 정정: index·enum 0 규칙으로 넣은 칸(zeroed)은 반복 상한 값이 아니다 — 예전엔 loop_bound_value 에 3 으로 함께 적혔다(값은 0)
        p["loop_preset"] = sorted(k for k in presets if k not in {x for x, _v, _i in p0["overrides"]} and k not in zeroed)
        for key, val, iq in p["overrides"]:
            if key in moved:
                val = moved[key]["to"]
                iq = {"t": "interval", "lo": str(val), "hi": str(val)}
            b.override(key, val, iq)
        zrec = None
        if Z3_ON:
            # 소스가 값을 정하는 immutable(`x = address(this)`, I-75)도 묶는다 — 실제 값이 하나다
            _tz = time.perf_counter()
            zchg, zrec = Z3A.run(b, walk, pinned | set(moved) | set(b.self_immutables), _int_range)
            z3_ms += int((time.perf_counter() - _tz) * 1000)
            for key, (val, iq) in zchg.items():
                b.override(key, val, iq)
            p["z3_changed"] = set(zchg)
            # 시간은 케이스 파일 밖(27-50 바이트 재현) — gen_cases 가 함수 행 time_s.z3 에 싣는다(LAST_Z3_MS)
        body, invalid = finish(b, walk, p)
        if zrec is not None:
            body["base_point"]["z3"] = zrec
        global LAST_Z3_MS
        LAST_Z3_MS = z3_ms                      # 케이스 몸통 밖(바이트 재현) — gen_cases 가 build_case 직후 읽는다
        body["base_point"]["loop_bound_value"] = {k: LOOP_BOUND_VALUE for k in p["loop_preset"]}
        _array_index_check(b, body, idx_direct, zeroed, {x for x, _v, _i in p["overrides"]}, moved, b0.env)
        _enum_cast_check(b, body, enum_casts, zeroed, {x for x, _v, _i in p["overrides"]}, moved, b0.env)
        body["base_point"]["getter_expand"] = GETTER_EXPAND
        unexplained = body.pop("_unexplained", [])
        if not unexplained or not _pick_move(b, p, unexplained, moved):
            return body, invalid
    return body, invalid
