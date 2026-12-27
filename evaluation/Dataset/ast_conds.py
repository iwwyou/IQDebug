# -*- coding: utf-8 -*-
"""solc AST 만으로 본 타깃 함수의 비교식·읽는 이름 (입력 생성기 전용, DECISIONS 27-15, 2026-12-07).

IQDebug 엔진의 분석을 쓰지 않는다 — 값 규칙(C2·C3)의 근거와 칸 집합 완전성 검사의 근거가 평가 대상 도구에서 나오지 않게 한다.

순회(실행 순서에 가깝게, 결정적):
  타깃의 modifier(호출 순서) → 타깃 본문(소스 순서). 내부·라이브러리 호출을 만나면 그 자리에서 callee 본문으로 들어간다(깊이 ≤ MAX_DEPTH).
  callee 파라미터 = 호출 쪽 인자 식(using-for 수신자 = 첫 파라미터). 내부 호출 대상은 타깃 컨트랙트의 상속 선형화에서 가장 파생된 구현
  (Solidity 의 virtual 해석), `super.f()` 는 선언 컨트랙트 다음 기반. 외부 호출(컨트랙트·인터페이스 핸들)·저수준 호출은 들어가지 않는다.
비교 = require/assert 의 첫 인자, if·while·for·do-while·삼항의 조건 안의 `== != < <= > >=`(`&&`·`||`·`!` 안쪽까지).
식 → 칸 이름: 엔진 슬롯 키와 같은 형식으로 찍는다(`balances[msg.sender]`, `p[id].f`, 형변환 `T(x)`, 외부 view 호출 `recv.f()` — 인자 생략).
상수 = solc 타입 `int_const N`(리터럴·단위·상수식), `constant` 상태변수의 초기식 값, bool·주소 리터럴.
"""
from __future__ import annotations

import collections
import re

try:
    from Utils import ConstFold as _CF          # (상수식 접기 — 칸 도출 StartFlow 와 같은 함수, VERIFY_I §81)
except ImportError:                             # 저장소 뿌리가 경로에 없을 때(evaluation/Dataset 에서 바로 부름)
    import os as _os
    import sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))))
    from Utils import ConstFold as _CF

def _straight_getter(cd):
    """(DECISIONS 27-11 직선 규칙, D10) modifier 없음 · 본문 = require/assert 문·지역 선언 … 마지막 return 식 하나."""
    if cd.get("modifiers"):
        return False
    st = ((cd.get("body") or {}).get("statements")) or []
    if not st or st[-1].get("nodeType") != "Return" or st[-1].get("expression") is None:
        return False
    for x in st[:-1]:
        t = x.get("nodeType")
        if t == "VariableDeclarationStatement":
            continue
        if t == "ExpressionStatement":
            e = x.get("expression") or {}
            f = e.get("expression") or {}
            if e.get("nodeType") == "FunctionCall" and f.get("nodeType") == "Identifier" and f.get("name") in ("require", "assert"):
                continue
        return False
    return True


_BOOL_T = {"typeIdentifier": "t_bool", "typeString": "bool"}


def _ret_bool_lit(x):
    """(d2-b.14 (B)) 문장(또는 문장 하나짜리 블록)이 `return true;`·`return false;` 면 그 값, 아니면 None."""
    if not isinstance(x, dict):
        return None
    if x.get("nodeType") == "Block":
        st = [s for s in (x.get("statements") or []) if isinstance(s, dict)]
        return _ret_bool_lit(st[0]) if len(st) == 1 else None
    e = x.get("expression") if x.get("nodeType") == "Return" else None
    if isinstance(e, dict) and e.get("nodeType") == "Literal" and e.get("kind") == "bool":
        return e.get("value") == "true"
    return None


def _bool_selector(cd):
    """(d2-b.14 (B), VERIFY tv2 AniaLottery.lotteryDraw — LOG_impl I-120) bool 하나를 돌려주는 함수의 몸이 bool 리터럴 return 갈래만으로 된
    조건 사슬 `if (C1) return L1; … if (Cn) return Ln; return L;`(마지막은 `if (C) return a; else return b;` 도 됨, modifier 없음)이면
    (그 반환값과 같은 조건식, 사슬의 IfStatement id 들) | None. 조건식은 뒤에서부터 접는다: Li 참 → `Ci || 나머지`, 거짓 → `!Ci && 나머지`,
    나머지가 리터럴이면 줄인다(`if (C) return true; return false;` → C). 사슬 전체가 리터럴로 줄면(갈래가 모두 같은 값) None."""
    if cd.get("modifiers"):
        return None
    rps = (cd.get("returnParameters") or {}).get("parameters") or []
    if len(rps) != 1 or ((rps[0].get("typeDescriptions") or {}).get("typeString")) != "bool":
        return None
    st = [s for s in (((cd.get("body") or {}).get("statements")) or []) if isinstance(s, dict)]
    if not st:
        return None
    chain = []
    for x in st[:-1]:
        if x.get("nodeType") != "IfStatement" or x.get("falseBody") is not None or x.get("condition") is None:
            return None
        lit = _ret_bool_lit(x.get("trueBody"))
        if lit is None:
            return None
        chain.append((x, lit))
    last = st[-1]
    tail = _ret_bool_lit(last)
    if tail is None:
        if last.get("nodeType") != "IfStatement" or last.get("condition") is None or last.get("falseBody") is None:
            return None
        lt, lf = _ret_bool_lit(last.get("trueBody")), _ret_bool_lit(last.get("falseBody"))
        if lt is None or lf is None:
            return None
        chain.append((last, lt))
        tail = lf
    if not chain:
        return None
    rest = tail                                        # bool(리터럴) 또는 식 노드
    for x, lit in reversed(chain):
        c, src = x["condition"], x.get("src")
        if isinstance(rest, bool):
            if rest == lit:
                continue                               # 이 갈래는 나머지와 같은 값 — 조건이 결과를 바꾸지 않는다
            rest = c if lit else {"nodeType": "UnaryOperation", "operator": "!", "prefix": True, "subExpression": c,
                                  "typeDescriptions": _BOOL_T, "src": src, "id": None}
        else:
            a = c if lit else {"nodeType": "UnaryOperation", "operator": "!", "prefix": True, "subExpression": c,
                               "typeDescriptions": _BOOL_T, "src": src, "id": None}
            rest = {"nodeType": "BinaryOperation", "operator": "||" if lit else "&&", "leftExpression": a, "rightExpression": rest,
                    "commonType": _BOOL_T, "typeDescriptions": _BOOL_T, "src": src, "id": None}
    if isinstance(rest, bool):
        return None
    return rest, {x["id"] for x, _l in chain}


def _has_own_return(cd):
    """(I-110) 함수 몸에 자기 return 문이 있는가(몸 AST 에는 다른 함수 정의가 없다)."""
    stack = [cd.get("body")]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, dict):
            if x.get("nodeType") == "Return":
                return True
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
    return False


def _named_return_assign(cd):
    """(I-110 (라)) 반환 변수 하나가 이름이 있고, modifier 없이 몸이 직선(지역 선언·require/assert·대입 문장만)이며, 그 변수에 `=` 대입이
    꼭 한 번(맨 바깥 문장)이면 그 오른쪽 식. 아니면 None(갈래·반복이 있거나 여러 번 대입)."""
    rps = (cd.get("returnParameters") or {}).get("parameters") or []
    if cd.get("modifiers") or len(rps) != 1 or not rps[0].get("name"):
        return None
    rid = rps[0]["id"]
    found = None
    for x in ((cd.get("body") or {}).get("statements")) or []:
        t = x.get("nodeType")
        if t == "VariableDeclarationStatement":
            continue
        if t != "ExpressionStatement":
            return None
        e = x.get("expression") or {}
        if e.get("nodeType") == "FunctionCall" and (e.get("expression") or {}).get("name") in ("require", "assert"):
            continue
        if e.get("nodeType") != "Assignment":
            return None
        lhs = e.get("leftHandSide") or {}
        if lhs.get("nodeType") == "Identifier" and lhs.get("referencedDeclaration") == rid:
            if e.get("operator") != "=" or found is not None:
                return None
            found = e.get("rightHandSide")
    return found


YUL_WORLD = {"extcodesize", "extcodehash", "balance", "returndatasize", "blockhash", "gas"}   # (27-40 (다)) 입력 밖 세계 읽기
# (d2-b.14, 2026-12-14 사용자 결정 "제안한대로 해줘", DECISIONS 27-62 — LOG_impl I-120) internal·private 대상이 같은 실행 맥락에서 calldata 를 직접 읽는 자리.
#   하네스는 internal 대상을 감싸개(__exposed)로 부르므로 calldata 가 원래 외부 입구의 배치와 다르다 — 엔진은 ⊤(YulEval) 라 빈칸 사유(by tool).
#   calldatacopy 는 엔진이 이미 명시적 미지원(memory 쓰기)이라 여기 넣지 않는다. msg.sig 는 _walk 에서 따로 본다(msg.data 는 dynamic_bytes).
CALLDATA_READ = {"calldataload", "calldatasize"}
MAX_DEPTH = 3
# (2026-12-12, LOG_impl I-48) 외부 호출 기록(27-34·27-35)만 엔진 슬롯 도출과 같은 깊이까지 내려간다(engine_api: depth > 6 이면 멈춤).
#   비교(C2)·읽기 뿌리 집계는 MAX_DEPTH 그대로 — 그 결과는 바뀌지 않는다.
#   (2026-12-19, KNOWN_ISSUES I92) 엔진이 깊이 대신 경로로 멈추므로 여기도 같다 — 지금 경로에 있는 함수를 다시 부르면 들어가지 않는다(_descend).
CMP = {"==", "!=", "<", "<=", ">", ">="}
GLOBAL_ROOTS = {"msg", "block", "tx"}


class Ast:
    """한 컴파일 단위(storage_paths.Unit.out)의 AST 색인."""

    def __init__(self, out: dict, texts: dict | None = None):
        self.nodes, self.parent = {}, {}
        self.src_file = {}                       # solc 소스 번호 → 상대 경로
        self.texts = texts or {}                 # 상대 경로 → 바이트(줄 번호용)
        for rel, s in (out.get("sources") or {}).items():
            a = s.get("ast")
            if a is None:
                continue
            self.src_file[s.get("id", a.get("src", "0:0:0").split(":")[-1])] = rel
            self._index(a, None)
        self.contracts = {}
        for n in self.nodes.values():
            if n.get("nodeType") == "ContractDefinition":
                self.contracts.setdefault(n["name"], []).append(n)

    def _index(self, n, parent):
        if isinstance(n, dict):
            if "id" in n and "nodeType" in n:
                self.nodes[n["id"]] = n
                if parent is not None:
                    self.parent[n["id"]] = parent
                parent = n
            for v in n.values():
                self._index(v, parent)
        elif isinstance(n, list):
            for v in n:
                self._index(v, parent)

    # ── 위치 ──
    def where(self, n) -> dict:
        st, ln, fi = (int(x) for x in n.get("src", "0:0:-1").split(":"))
        rel = self.src_file.get(fi)
        line = None
        t = self.texts.get(rel)
        if t is not None:
            line = t[:st].count(b"\n") + 1
        return {"file": rel, "line": line, "src": "%s:%d:%d" % (rel, st, ln)}

    def contract_of(self, n):
        p = self.parent.get(n["id"])
        while p is not None and p.get("nodeType") != "ContractDefinition":
            p = self.parent.get(p["id"])
        return p

    def in_unchecked(self, n):
        """(v23 IReturn §3-6, 2026-12-23) 마디 n 이 unchecked 블록 안인가 — 함수 경계에서 멈춘다(호출한 쪽의 블록은 그 마디의 것이 아니다)."""
        p = self.parent.get(n.get("id")) if isinstance(n, dict) else None
        while p is not None and p.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition", "ContractDefinition"):
            if p.get("nodeType") == "UncheckedBlock":
                return True
            p = self.parent.get(p["id"])
        return False

    def find_function(self, rel: str, start: int, length: int):
        for n in self.nodes.values():
            if n.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
                st, ln, fi = (int(x) for x in n["src"].split(":"))
                if st == start and ln == length and self.src_file.get(fi) == rel:
                    return n
        return None


def _sorted_children(n):
    """자식 노드를 소스 위치 순으로(결정적)."""
    out = []
    for k, v in n.items():
        if k in ("typeDescriptions", "typeName", "returnParameters", "documentation", "overrides",
                 "baseFunctions", "nameLocation", "modifierName"):
            continue
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, dict) and "nodeType" in x:
                out.append(x)
    return sorted(out, key=lambda x: int(x.get("src", "0:0:0").split(":")[0]))


def _type_string(n):
    return (n.get("typeDescriptions") or {}).get("typeString") or ""


_ARR_TS = re.compile(r".*\[\d*\]( storage ref| storage pointer| memory| calldata)?")


def _key_type_text(base):
    """(상수식 접기) 접근 바탕의 열쇠 타입 글 — mapping 은 열쇠 타입, 배열·bytes 는 uint256, 모르면 None(칸 도출 _key_ty 와 같은 판정)."""
    ts = _type_string(base or {})
    m = re.match(r"mapping\(([^ ()]+) =>", ts)
    if m:
        return m.group(1)
    if _ARR_TS.fullmatch(ts) or re.fullmatch(r"bytes( storage ref| storage pointer| memory| calldata)?", ts):
        return "uint256"
    return None


def _fn_sig(fd):
    return (fd.get("name"), tuple(_type_string(p) for p in (fd.get("parameters") or {}).get("parameters", [])))


class Walk:
    """타깃 함수 하나의 순회 결과: 비교 목록(순서대로)·읽는 이름 뿌리."""

    FALLBACK_LOG_CAP = 50          # (B-2026-12-15-509) 대체 규칙 예를 걸음마다 몇 개까지 남길지(조사 도구는 크게 둔다)

    def __init__(self, ast: Ast, target_fn: dict, target_contract: dict, engine_sites=None):
        self.ast, self.fn, self.tc = ast, target_fn, target_contract
        # (baseline B-2026-12-15-509 — SLOT_START_NAME_DESIGN 4 절 2 "외부 반환값의 수신자·인자 글은 엔진 칸에서 받고") 외부 조회 마디의 이름은
        #   엔진 자리 표(EngineSession.ireturn_sites — view 행의 (site, chain) → key)에서 받는다. 표가 없으면(None) 예전처럼 AST 로 그린다(_render_ireturn).
        self._eng_rows, self._eng_sc, self._eng_site, self._eng_node = None, {}, {}, {}
        self.engine_key_miss, self._eng_miss_why, self._walking = collections.Counter(), {}, True
        self.engine_key_fallback, self.engine_fallback_log = 0, []     # (a) 대체 규칙이 쓰인 수와 그때의 자리·사슬(까닭을 밝히려고 — 덮지 않는다)
        self.engine_fallback_why = collections.Counter()               # (B-511) 대체가 쓰인 사유: subst_chain_unknown | chain_not_in_table
        self._subst_chain = {}          # (B-511) id(치환) → (치환, 그 프레임의 엔진 사슬 튜플) — 치환을 만들 때 등록(대상 ()·modifier = 그 함수·callee = 사슬 + 한 걸음·다시 묶기)
        if engine_sites is not None:
            self._set_engine(engine_sites)
        self.lin = [ast.nodes[i] for i in (target_contract.get("linearizedBaseContracts") or []) if i in ast.nodes]
        self.comparisons, self.reads = [], set()
        self.target_params = {p["id"]: p["name"] for p in (target_fn.get("parameters") or {}).get("parameters", [])}
        # (2026-12-12 사용자 결정, DECISIONS 27-34·27-35 — LOG_impl I-48) 외부 호출 기록: 컨트랙트 타입 수신자 호출(입력 칸 없음)과
        #   인터페이스 호출 지점별 인자(같은 IReturn 칸이 서로 다른 인자를 덮는지). 값은 정하지 않는다 — 생성기가 빈칸 행을 남긴다.
        self.contract_calls, self.iface_calls, self._loops = [], [], []
        self._loops_any = []        # (I-118) 둘러싼 반복마다 그 안에서 쓰이는 상태 변수 뿌리(_loop_any — "*" = 뿌리 모름)
        # (2026-12-12, DECISIONS 27-37 (2)) 지역 memory struct 필드 ← 식 대입 기억(`reserveCache.aTokenAddress = reserve.aTokenAddress`)과
        #   함수가 돌려준 지역 변수(`return reserveCache;`) — 외부 호출 수신자를 진입 이름 식으로 풀 때 쓴다
        self._field_alias, self._ret_decl, self._last_ret = {}, None, None
        # (2026-12-12, DECISIONS 27-31·27-32 — 경계 중심 기준점 d2-b) 검사 조건(갈래 종류·그 앞에서 쓰인 이름)·배열 index 로 쓰인 칸·쓰인 이름
        self.checks, self.array_index_keys, self._written = [], set(), set()
        # (I-117, VERIFY_I-2026-12-14-116 보정) 쓰인 상태 변수 뿌리 이름 — 왼쪽이 render 되지 않아도(`m[f(i)] = x`) AST 뿌리로 센다.
        #   지역 storage 포인터·storage 파라미터를 거친 쓰기와 Yul sstore 는 뿌리를 몰라 "*". z3 단계의 0 대안(27-61)만 쓴다 — _written 은 그대로.
        self._written_any = set()
        # (27-31 (다), VERIFY_I-54 지적) 폭 0 고정 대상: 진입 칸 → kind(loop_bound | array_index | mapping_key). 지역 변수 값 별칭·callee 반환식
        self.fixed_keys, self._val_alias, self._ret_expr, self._last_ret_expr = {}, {}, None, None
        self._val_alias_src = {}         # (v23, 2026-12-23) 지역 값 별칭의 출처: ("own", 초기화식) | ("ret", 받은 호출 노드) — alias_of
        self._field_own = set()          # (v23, 2026-12-23) (선언 id, 필드, 오른쪽 식 노드 id) — 같은 함수 안의 `l.f = x` 로 생긴 필드 별칭. 별칭 값 자체로
        #   가리므로 z3_ast._at() 이 표를 검사 자리 스냅숏으로 바꿔 끼워도 어긋나지 않는다(_copy_ret 로 옮긴 것은 아님)
        # (2026-12-12, DECISIONS 27-40·27-41 — LOG_impl I-61) 입력 밖 값 읽기(env_reads)·value 전송·쓰기 전용 경로·memory 복사 키 풀이·AST 쪽 Yul 정적 판정
        self.env_reads, self.value_transfers, self.yul_ast = [], [], []
        self.pure_write_paths, self.read_paths, self.key_resolved = set(), set(), {}
        self._call_straight = set()           # (27-11·D10) 직선 getter 호출 노드 id — modifier 없음, require/assert·지역 선언 뒤 마지막 return 하나
        self._call_ret = {}                   # 내부 호출 노드 id → callee 반환식(식 안의 호출 `ERC721.balanceOf(from) - 1` 을 따라가려고)
        # (d2-b.14 (B)) bool 조건 사슬 callee(_bool_selector): 정의 id → (같은 조건식 | None, 사슬 if id). 사슬 if 는 callee 로 걸을 때 검사로 적지 않는다
        self._sel_cache, self._sel_ifs = {}, set()
        self._ptr_alias = {}                  # 지역 storage 포인터 선언 id → (초기화식, 치환) — `ReserveData storage reserve = reservesData[asset];`
        # (d2-b.15, DECISIONS 27-63 — LOG_impl I-140) 상태 변수 값 별칭: 선언 id → (오른쪽 식, 치환, 값 타입인가, 이름) — `underlying = underlying_;` 뒤
        #   `EIP20Interface(underlying).f()` 의 수신자를 쓴 값으로 푼다. 그 뿌리의 다른 쓰기는 별칭을 지운다. Yul sstore 를 지나면 모든 뿌리를 쓰인 것으로 본다.
        self._state_alias, self._sstore_seen = {}, False
        # (27-63 보정, VERIFY_I-2026-12-14-140) 별칭은 쓰기를 지배하는 직선 경로에서만 — 갈래·반복 범위 번호 스택. 별칭은 만든 때의 스택을 들고,
        #   범위를 나오면 그 범위 안에서 만든 별칭을 지운다(뿌리는 _written_any 에 남아 그 뒤 호출은 "unres").
        self._scope_stack, self._scope_seq = [], 0
        self.recv_written_sites = {}          # IReturn 칸 키(공백 없는 호출 지점 원문) → "alias" | "unres" — 수신자 뿌리가 호출 전에 쓰였다
        self._local_written = set()           # (I-103) 선언 뒤 다시 쓰인 지역 변수 선언 id(대입·복합 대입·증감·delete 의 뿌리) — 순회 순서 기준
        self._val_branchy = set()             # (I-103) 값 별칭이 갈래 있는 callee 의 마지막 return 식인 지역 — 비교 쪽 풀이에 쓰지 않는다
        # (2026-12-13 사용자 결정 "고친다", LOG_impl I-104) index 식이 곧바로(지역 값 별칭 포함) 진입 칸인 배열 접근: 칸 → [{base, static_len, where}].
        #   기준점이 정하지 않은 그 칸의 값은 0(파라미터 index 와 같은 규칙) — base_point.build_case 가 미리 정한 값으로 넣는다
        self.array_index_direct = {}
        # (2026-12-13 사용자 결정 "그렇게하자", LOG_impl I-104 (다)) 정수 진입 칸이 enum 으로 형변환되는 자리: 칸 → [{enum, members, where}].
        #   기준점이 정하지 않은 그 칸의 값은 0(첫 멤버) — 예전엔 10·20·… 이 들어가 형변환 Panic(0x21)으로 기준 실행이 멈췄다
        self.enum_casts = {}
        # (2026-12-14, LOG_impl I-115 (바)) `this.f()` 본문을 걷는 깊이 — 엔진은 this.f() 를 같은 컨트랙트 상태 위에서 실행한다(D2-37·test_this_context).
        #   빈칸 사유(미구현 호출·외부 호출·Yul 등)와 쓰기는 모으고, 검사·산술 자리는 모으지 않는다(안쪽 msg.sender 는 this 라 진입 이름으로 풀 수 없다)
        self._this_ctx = 0
        self._on_path = set()                    # 지금 경로에 있는 함수(id) — 다시 부르면 들어가지 않는다(I92)
        # (④ D-1, 검증 61 절 2 — LOG_impl I-218 이어서 95) 엔진 IReturn 자리 표와 짝을 맞출 호출 자리 사슬 — callee 로 들어간 자리마다
        #   [함수 이름, 문장 시작 줄, 부르는 이름, 차례, callee 이름](engine_api._ireturn_site_rows 와 같은 정의). 함수마다 (줄, 이름) → 호출 id 차례
        self._chain, self._site_groups = [], {}
        self._rendering = set()               # (I-115 (나)) render 가 펼치는 중인 직선 callee 호출 노드 — 재귀 함수에서 끝없이 펼치지 않게
        # (2026-12-13 사용자 결정 "z3 단계 넣자 제안한 대로 진행해줘", LOG_impl I-106) z3 단계(z3_ast)의 재료:
        #   arith = checked 산술 자리(0.8 암묵 검사 — 뺄셈 ≥ 0·덧셈·곱셈 ≤ 타입 최대·나눗셈·나머지 분모 ≠ 0), unchecked 블록 밖만.
        #   검사(checks)·산술 자리는 같은 순서 번호(seq)로 순회 순서를 남긴다. 기록 시점의 지역 쓰기·반복 이름 스냅숏(snap)을 함께 둔다.
        self.arith, self._seq, self._unchecked, self._arith_off = [], 0, 0, False
        _s0 = {}
        self._reg_subst(_s0, ())
        self._walk_function(target_fn, _s0, 0, [target_fn.get("name") or "?"])
        self._walking = False
        if self._eng_rows is not None:
            self._bind_records()

    # ── 엔진 자리 표의 이름 (baseline B-2026-12-15-509) ──

    @staticmethod
    def _tup(x):
        return tuple(Walk._tup(v) for v in x) if isinstance(x, (list, tuple)) else x

    def _reg_subst(self, sub, chain):
        if isinstance(sub, dict):
            self._subst_chain[id(sub)] = (sub, self._tup(chain))

    def _chain_of(self, sub):
        v = self._subst_chain.get(id(sub))
        return v[1] if v is not None and v[0] is sub else None

    def _set_engine(self, rows):
        self._eng_rows = rows
        self._eng_sc, self._eng_site = {}, {}
        for r in rows or []:
            if not r.get("key") or not r.get("view", True):
                continue
            st, ch = self._tup(r.get("site") or []), self._tup(r.get("chain") or [])
            self._eng_sc.setdefault((st, ch), set()).add(r["key"])
            self._eng_site.setdefault(st, set()).add(r["key"])

    def _bind_records(self):
        """외부 조회 기록마다 그 (site, chain) 의 엔진 key — 기록 key 를 엔진 key 로 두고 옛 AST 글은 key_ast 로 남긴다(대조용). (마디, 치환) → key 표도 만든다
        (걸음이 끝난 뒤 z3 단계가 그리는 마디)."""
        self._eng_node = {}
        for c in self.iface_calls:
            c.setdefault("key_ast", c.get("key"))
            ks = self._eng_sc.get((self._tup(c.get("site") or []), self._tup(c.get("chain") or []))) or set()
            c["key"] = next(iter(ks)) if len(ks) == 1 else None
            if c["key"] is not None:
                self._eng_node[(id(c["node"]), id(c["subst"]))] = c["key"]

    def attach_engine_sites(self, rows):
        """걸음 뒤에 엔진 자리 표를 붙인다(시험처럼 표 없이 만든 걸음). 같은 표(==)면 아무것도 하지 않는다. 다르면 그 표로 걸음을 처음부터
        다시 걷는다 — 걷는 동안 그린 글(fixed_keys·key_resolved 등)도 엔진 이름이 되게(붙이기 전 옛 글을 남기지 않는다, 검증 c582c486abb7 2 (b))."""
        if rows is None or (self._eng_rows is not None and rows == self._eng_rows):
            return
        self.__init__(self.ast, self.fn, self.tc, engine_sites=rows)

    def _local_alias_target(self, n, d, subst):
        """(B-513) render 의 지역 별칭 조건: 직선 몸의 지역이 선언 때 한 번만 대입되었으면 그 별칭 (식, 치환) | None."""
        if d["id"] in self._val_alias and d["id"] not in self._local_written and d["id"] not in self._val_branchy \
                and self._in_straight_fn(d) and id(n) not in self._rendering:
            a2, s3 = self.alias_of(d["id"], subst)
            if a2 is not None:
                return a2, s3
        return None

    def _member_target(self, n, subst):
        """(B-513) _render_alias 의 멤버 투영: 받는 쪽 이름을 치환·값 별칭으로 따라가 struct 생성식이면 그 필드 식, 지역 필드 별칭이면 그 식 —
        ("field", 식 | None, 치환). 아니면 ("base", 따라간 받는 쪽 식, 치환)."""
        b, s = n.get("expression") or {}, subst
        while isinstance(b, dict) and b.get("nodeType") == "Identifier":
            d = self.ast.nodes.get(b.get("referencedDeclaration"))
            if d is not None and s is not None and d["id"] in s:
                b, s = s[d["id"]]
                continue
            if d is not None and d["id"] in self._val_alias and (d["id"], n.get("memberName")) not in self._field_alias:
                r_ = self.alias_of(d["id"], s)
                if r_ is None or r_[0] is None:        # (B-513) 별칭 식이 없으면 멈춘다(const 가 모든 멤버 식에서 부르므로)
                    break
                b, s = r_
                continue
            break
        if not isinstance(b, dict):
            return "base", {}, s
        if b.get("nodeType") == "FunctionCall" and b.get("kind") == "structConstructorCall":
            return "field", _struct_field(self.ast, b, n.get("memberName")), s   # `P({n: cnt}).n` → cnt
        d = self._local_decl(b)
        if d is not None and (d["id"], n.get("memberName")) in self._field_alias:
            a, s2 = self._field_alias[(d["id"], n.get("memberName"))]
            if a is not None and (d["id"], n.get("memberName"), id(a)) in self._field_own and s is not None:
                # (v23, 2026-12-23) 같은 걸음의 치환(alias_of 와 같은 까닭). 지금 닿는 길 없음(LOG_impl I-218 이어서 45): 이 표는 검사 자리
                #   스냅숏(567 행, z3_ast._at())으로 읽혀 그 걸음의 치환을 갖고, 반환식 밖에서 callee 필드를 읽는 길은 z3 에서 branchy_call 로 빠진다
                s2 = s
            return "field", a, s2
        return "base", b, s

    def _assigned_ids(self):
        """(B-513) 대입 왼쪽이 가리키는 선언 id — contract_constants 의 immutable 조건과 같은 집합(한 번 만든다)."""
        if getattr(self, "_assigned_cache", None) is None:
            self._assigned_cache = {(x.get("leftHandSide") or {}).get("referencedDeclaration") for x in self.ast.nodes.values()
                                    if x.get("nodeType") == "Assignment"}
        return self._assigned_cache

    def _enclosing_def(self, n):
        x = self.ast.parent.get(n.get("id"))
        while isinstance(x, dict) and x.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
            x = self.ast.parent.get(x.get("id"))
        return x

    def _engine_name(self, n, subst):
        """외부 조회 마디 n(치환 subst)의 엔진 이름: ① 걸음 뒤면 (마디, 치환) 기록 ② 걷는 중이면 (자리, 지금 사슬) ③ 자리 하나에 엔진 키가 하나면 그 키.
        못 지으면 None 과 사유(ireturn_engine_unmatched — 엔진 view 행 없음 | ireturn_engine_ambiguous — 자리의 키가 사슬마다 다름)."""
        k = self._eng_node.get((id(n), id(subst)))
        if k is not None:
            return k
        st = self._tup(self._site_sig(n, self._enclosing_def(n)))
        ch = self._chain_of(subst)
        if ch is not None:
            ks = self._eng_sc.get((st, ch)) or set()
            if len(ks) == 1:
                return next(iter(ks))
            if len(ks) > 1:
                self.engine_key_miss["ireturn_engine_ambiguous"] += 1
                self._eng_miss_why[id(n)] = "ireturn_engine_ambiguous"
                return None
        fb_why = "subst_chain_unknown" if ch is None else "chain_not_in_table"
        ks = self._eng_site.get(st) or set()
        if len(ks) == 1:
            self.engine_key_fallback += 1
            self.engine_fallback_why[fb_why] += 1
            if len(self.engine_fallback_log) < self.FALLBACK_LOG_CAP:
                self.engine_fallback_log.append({"site": list(st), "walking": self._walking, "chain_now": [list(x) for x in self._chain], "why": fb_why,
                                                 "subst_chain": None if ch is None else [list(x) for x in ch],
                                                 "engine_chains": sorted([list(c) for (s_, c) in self._eng_sc if s_ == st], key=str),
                                                 "subst_known": any(n_ == id(n) for (n_, _s) in self._eng_node)})
            return next(iter(ks))
        why = "ireturn_engine_ambiguous" if ks else "ireturn_engine_unmatched"
        self.engine_key_miss[why] += 1
        self._eng_miss_why[id(n)] = why
        return None

    def call_why(self, n, subst):
        """(z3_ast — 불투명 call 의 사유, 검증 c582c486abb7 2 (c)) 엔진 이름을 짓지 못한 외부 조회면 그 사유(ireturn_engine_unmatched·ambiguous).
        아니면 호출 갈래: contract_call(컨트랙트 타입 받는 쪽 — 27-34 칸 없음) · nonview_call(비-view 외부 호출) · getter_call(public 상태변수 getter) ·
        internal_call(내부·라이브러리·this·super 호출 — 직선 callee 가 아님) · builtin_call(내장·형변환 밖 내장 멤버) · call(그 밖)."""
        if id(n) in self._eng_miss_why:
            return self._eng_miss_why[id(n)]
        e = n.get("expression") or {}
        while e.get("nodeType") == "FunctionCallOptions":
            e = e.get("expression") or {}
        d = self.ast.nodes.get(e.get("referencedDeclaration"))
        if d is None:
            return "builtin_call"
        if d.get("nodeType") == "VariableDeclaration":
            return "getter_call"
        if d.get("nodeType") != "FunctionDefinition":
            return "call"
        dc = self.ast.contract_of(d)
        kind = (dc or {}).get("contractKind")
        if e.get("nodeType") == "MemberAccess":
            base = e.get("expression") or {}
            bd = self.ast.nodes.get(base.get("referencedDeclaration"))
            internal = (kind == "library" or (base.get("nodeType") == "Identifier" and base.get("name") in ("this", "super"))
                        or _self_cast(base) or (bd is not None and bd.get("nodeType") == "ContractDefinition")
                        or not _type_string(base).startswith("contract "))
            if not internal:
                if d.get("stateMutability") not in ("view", "pure"):
                    return "nonview_call"
                return "contract_call" if kind == "contract" else "call"
        return "internal_call"

    # ── 호출 대상 ──
    def _most_derived(self, fd, after=None):
        """내부 호출 대상: 타깃 상속 선형화에서 가장 파생된 같은 시그니처 구현. after = super 기준 컨트랙트(그 다음 기반부터)."""
        sig = _fn_sig(fd)
        lin = self.lin
        if after is not None:
            ids = [c["id"] for c in lin]
            lin = lin[ids.index(after["id"]) + 1:] if after["id"] in ids else lin
        for c in lin:
            for m in c.get("nodes") or []:
                if m.get("nodeType") == "FunctionDefinition" and _fn_sig(m) == sig and m.get("body"):
                    return m
        return fd if fd.get("body") else None

    def _callee(self, call, ctx_fn):
        """FunctionCall → (callee 정의, 수신자 식 | None) 또는 None(따라가지 않음)."""
        if call.get("kind") not in (None, "functionCall"):
            return None
        e = call.get("expression") or {}
        t = e.get("nodeType")
        if t == "Identifier":
            d = self.ast.nodes.get(e.get("referencedDeclaration"))
            if d is None or d.get("nodeType") != "FunctionDefinition":
                return None
            c = self.ast.contract_of(d)
            if c is not None and c.get("contractKind") == "library":
                return (d if d.get("body") else None), None
            return self._most_derived(d), None
        if t == "MemberAccess":
            d = self.ast.nodes.get(e.get("referencedDeclaration"))
            if d is None or d.get("nodeType") != "FunctionDefinition" or not d.get("body"):
                return None
            base = e.get("expression") or {}
            dc = self.ast.contract_of(d)
            if base.get("nodeType") == "Identifier" and base.get("name") == "super":
                cur = self.ast.contract_of(ctx_fn)
                return self._most_derived(d, after=cur), None
            if dc is not None and dc.get("contractKind") == "library":
                bd = self.ast.nodes.get(base.get("referencedDeclaration"))
                if bd is not None and bd.get("nodeType") == "ContractDefinition":
                    return d, None                       # Lib.f(...)
                return d, base                           # using-for: x.f(...) — x = 첫 파라미터
            bd = self.ast.nodes.get(base.get("referencedDeclaration"))
            if bd is not None and bd.get("nodeType") == "ContractDefinition" and dc is not None \
                    and dc.get("contractKind") != "library":
                return self._most_derived(d), None       # Base.f(...) — 내부 호출(기반 이름)
            return None                                  # 외부 호출(핸들)
        return None

    # ── 순회 ──
    def _walk_function(self, fd, subst, depth, via):
        self._on_path.add(fd.get("id"))
        for mi in fd.get("modifiers") or []:
            md = self.ast.nodes.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
            if md is None or md.get("nodeType") != "ModifierDefinition":
                continue
            ms = {}
            for p, a in zip((md.get("parameters") or {}).get("parameters", []), mi.get("arguments") or []):
                ms[p["id"]] = (a, subst)
            self._reg_subst(ms, self._chain)              # (B-511) modifier 는 그 함수와 같은 사슬(IRETURN_WHOLE_DESIGN 2.3 1 구현 글)
            for a in mi.get("arguments") or []:
                self._walk(a, subst, depth, via, fd)
            self._walk(md.get("body"), ms, depth, via + [md.get("name")], md)
        self._walk(fd.get("body"), subst, depth, via, fd)
        self._on_path.discard(fd.get("id"))

    def _walk(self, n, subst, depth, via, ctx_fn):
        if not isinstance(n, dict):
            return
        t = n.get("nodeType")
        if t == "FunctionCall":
            self._note_external(n, subst, ctx_fn)
            self._note_lowlevel(n, subst)
        elif t == "InlineAssembly":
            self._note_yul(n)
        elif t in ("IndexAccess", "MemberAccess"):
            self.read_paths.add(_raw(n).replace(" ", ""))
            if t == "MemberAccess" and n.get("memberName") == "sig" and self._calldata_scope():
                b = n.get("expression") or {}
                if b.get("nodeType") == "Identifier" and b.get("name") == "msg":
                    self.env_reads.append({"code": "calldata_read", "text": "msg.sig", "where": self.ast.where(n)})
        if depth > MAX_DEPTH:
            # 외부 호출 기록만을 위한 깊이 — 비교·읽기는 모으지 않는다(반복 문맥과 callee 하강은 유지)
            loop = t in ("WhileStatement", "ForStatement", "DoWhileStatement")
            if loop:
                self._loops.append(_loop_written(n))
                self._loops_any.append(self._loop_any(n))
            self._unchecked += t == "UncheckedBlock"
            for ch in _sorted_children(n):
                self._walk_child(n, ch, subst, depth, via, ctx_fn)
            self._unchecked -= t == "UncheckedBlock"
            if loop:
                self._loops.pop()
                self._loops_any.pop()
            if t == "FunctionCall":
                self._descend(n, subst, depth, via, ctx_fn)
            self._arith_off = True                          # (I-106) 비교·읽기를 모으지 않는 깊이 — 산술 자리도 모으지 않는다
            self._post(n, subst)
            self._arith_off = False
            return
        if t == "Identifier":
            self._note_read(n, subst)
        elif t == "MemberAccess":
            b = n.get("expression") or {}
            if b.get("nodeType") == "Identifier" and b.get("name") in GLOBAL_ROOTS:
                self.reads.add("%s.%s" % (b["name"], n.get("memberName")))
        if t == "FunctionCall":
            e = n.get("expression") or {}
            if e.get("nodeType") == "Identifier" and e.get("name") in ("require", "assert") and n.get("arguments"):
                self._collect(n["arguments"][0], subst, depth, via, n.get("expression", {}).get("name"))
                self._note_check(n["arguments"][0], subst, e.get("name"), "check", n)
        elif t in ("IfStatement", "WhileStatement", "ForStatement", "DoWhileStatement", "Conditional"):
            c = n.get("condition")
            if c is not None:
                self._collect(c, subst, depth, via, t)
                br = (_if_branch(n) if t == "IfStatement" else
                      "loop" if t in ("WhileStatement", "ForStatement", "DoWhileStatement") else "plain")
                if not (t == "IfStatement" and n.get("id") in self._sel_ifs):
                    # (d2-b.14 (B)) bool 조건 사슬 callee 의 if 는 조기 return 이 아니라 반환값을 고르는 갈래 — 어느 쪽이 맞는지는 호출 쪽이
                    #   반환값을 어떻게 쓰는지(require 등)로 정한다(호출식이 그 조건식으로 펼쳐진다). 여기서 회피 쪽을 정하면 반대가 된다
                    self._note_check(c, subst, t, br, n)
        if t == "Assignment":
            # 대입의 왼쪽(이름·경로)은 쓰기 — 읽기로 세지 않는다. 오른쪽·왼쪽 안의 index 는 읽기
            self._walk_lhs(n.get("leftHandSide"), subst, depth, via, ctx_fn, compound=n.get("operator") != "=")
            self._walk(n.get("rightHandSide"), subst, depth, via, ctx_fn)
            self._post(n, subst)
            return
        loop = t in ("WhileStatement", "ForStatement", "DoWhileStatement")
        if loop:
            self._loops.append(_loop_written(n))
            self._loops_any.append(self._loop_any(n))
        self._unchecked += t == "UncheckedBlock"
        for ch in _sorted_children(n):
            self._walk_child(n, ch, subst, depth, via, ctx_fn)
        self._unchecked -= t == "UncheckedBlock"
        if loop:
            self._loops.pop()
            self._loops_any.pop()
        if t == "FunctionCall":
            self._descend(n, subst, depth, via, ctx_fn)
        self._post(n, subst)

    @staticmethod
    def _is_branch_child(n, ch):
        """(27-63 보정) ch 가 n 의 갈래·반복 범위인가 — if 의 참·거짓 몸, 반복 문장의 모든 자식(초기식 포함, 보수적), 삼항의 두 갈래,
        `&&`·`||` 의 오른쪽, try 의 catch·성공 절."""
        t = n.get("nodeType")
        if t == "IfStatement":
            return ch is n.get("trueBody") or ch is n.get("falseBody")
        if t in ("WhileStatement", "ForStatement", "DoWhileStatement"):
            return True
        if t == "Conditional":
            return ch is n.get("trueExpression") or ch is n.get("falseExpression")
        if t == "BinaryOperation" and n.get("operator") in ("&&", "||"):
            return ch is n.get("rightExpression")
        if t == "TryStatement":
            return any(ch is c for c in (n.get("clauses") or []))
        return False

    def _walk_child(self, n, ch, subst, depth, via, ctx_fn):
        """자식 하나를 걷는다. (27-63 보정) 갈래·반복 범위면 범위 번호를 쌓고, 나올 때 그 안에서 만든 상태 변수 값 별칭을 지운다
        (callee 를 그 범위 안에서 불렀으면 callee 안 별칭도 — 스택을 그대로 들고 내려간다)."""
        if not self._is_branch_child(n, ch):
            self._walk(ch, subst, depth, via, ctx_fn)
            return
        self._scope_seq += 1
        sid = self._scope_seq
        self._scope_stack.append(sid)
        try:
            self._walk(ch, subst, depth, via, ctx_fn)
        finally:
            self._scope_stack.pop()
            for k in [k for k, v in self._state_alias.items() if sid in v[4]]:
                self._state_alias.pop(k)

    def _local_decl(self, ident):
        """식별자가 가리키는 지역 변수 선언(상태변수·파라미터 치환 대상이 아닌 VariableDeclaration) | None."""
        if not isinstance(ident, dict) or ident.get("nodeType") != "Identifier":
            return None
        d = self.ast.nodes.get(ident.get("referencedDeclaration"))
        if d is None or d.get("nodeType") != "VariableDeclaration" or d.get("stateVariable"):
            return None
        return d

    def _note_index(self, n, subst):
        """(27-31 (다)) 배열 index·정수 mapping 키 식에서 읽히는 진입 칸을 폭 0 고정 대상으로(읽기·대입 왼쪽 모두).
        (27-40 (마)) index 가 지역 값(memory 복사본 등)이라 render 가 못 하는 접근은 별칭으로 진입 이름 키를 풀어 둔다 — 그 뿌리가
        이 지점 전에 쓰였으면 진입 값 키가 아니므로 풀지 않는다."""
        bt = _type_string(n.get("baseExpression") or {})
        ix = n.get("indexExpression")
        if self.render(n, subst) is None:
            alt = self._render_alias(n, subst)
            if alt and not ({x for x in re.findall(r"[A-Za-z_$][\w$]*", alt)} & self._written):
                self.key_resolved.setdefault(_raw(n).replace(" ", ""), set()).add(alt)
        m_arr = re.search(r"\[(\d*)\]( storage| memory| calldata)?( ref| pointer)?$", bt)
        if m_arr:
            ik = self.render(ix, subst)
            if ik:
                self.array_index_keys.add(ik)
            self._fix_reads(ix, subst, "array_index")
            # (I-104) index 가 진입 칸 그 자체(`a[idx[x]]`, `uint i = idx[x]; a[i]`)인 접근 — 식(`idx[x] - 1`)이면 0 이 맞지 않으므로 넣지 않는다
            lw = set().union(*self._loops) if self._loops else set()
            dk = ik or self._index_entry(ix, subst, lw, 0)
            # (④ D-3, 검증 61 절 2 — LOG_impl I-218 이어서 95) index 가 "진입 칸 ± 상수"(`qs[j + 1]`)면 그 칸 아래에 offset 과 함께 적는다 — 기준점이 그 칸을
            #   index 가 0 이상인 가장 작은 값으로 정하고(+c → 0, −c → c) 범위를 값 + offset 으로 본다. 예전엔 식이라 넣지 않아 j 가 10 으로 길이 밖이었다
            off = 0
            #   (식 꼴은 열쇠 그리기(_key=False)가 None 이므로 식 그리기(_key=True)로 본다)
            ek = dk or self.render(ix, subst, True)
            mo = re.fullmatch(r"([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*|\[[^\[\]]*\])*) ([+-]) (\d+)", ek.strip()) if ek else None
            if mo:
                dk, off = mo.group(1), (int(mo.group(3)) if mo.group(2) == "+" else -int(mo.group(3)))
            if dk and not re.fullmatch(r"\d+", dk.replace(" ", "")):
                be = n.get("baseExpression") or {}
                bk = self.render(be, subst) or self._local_value(be, subst, lw, 0)
                row = {"base": bk, "static_len": int(m_arr.group(1)) if m_arr.group(1) else None, "where": self.ast.where(n)}
                if off:
                    row["offset"] = off
                rows = self.array_index_direct.setdefault(dk, [])
                if all((r["base"], r["static_len"], r.get("offset", 0)) != (row["base"], row["static_len"], row.get("offset", 0)) for r in rows):
                    rows.append(row)
        elif bt.startswith("mapping(") and re.match(r"u?int\d*$", _type_string(ix or {}).split(" ")[0] or ""):
            self._fix_reads(ix, subst, "mapping_key")       # 정수 mapping 키 — 규칙 A(B.1-6)를 AST 로 함께 지킨다

    def _fix_reads(self, expr, subst, kind, skip=frozenset()):
        """(27-31 (다)) 식에서 읽히는 진입 칸을 폭 0 고정 대상으로 — 지역 변수 값·callee 파라미터·struct 생성식·memory 필드 별칭을 따라간다.
        skip = 값 별칭을 따라가지 않을 지역 이름(반복 안에서 바뀌는 이름, I-115 (다)). 빼고 나면 조건에 남는 진입 칸이 없으면(`while (n > 0) n--;`
        처럼 반복 변수 초기값이 곧 반복 횟수) 빼지 않는다 — 그때 초기값 칸은 시작이 아니라 상한이다."""
        out = set()
        self._entry_reads(expr, subst, out, 0, skip)
        if skip and not out:
            self._entry_reads(expr, subst, out, 0)
        for k in out:
            ks = self.fixed_keys.setdefault(k, [])
            if kind not in ks:
                ks.append(kind)                     # (VERIFY_I-56 권고) 사유를 첫 경로 하나가 아니라 목록으로

    def _entry_reads(self, n, subst, out, depth, skip=frozenset()):
        if not isinstance(n, dict) or depth > 16:
            return
        t = n.get("nodeType")
        if t == "FunctionCall" and n.get("kind") in (None, "functionCall"):
            ret = self.call_ret(n, subst)
            if ret is not None:
                self._entry_reads(ret[0], ret[1], out, depth + 1, skip)   # 내부 호출 — callee 반환식(파라미터는 호출 쪽 인자로)
            for a in n.get("arguments") or []:
                self._entry_reads(a, subst, out, depth + 1, skip)
            return
        if t in ("Identifier", "MemberAccess", "IndexAccess"):
            r = self._render_alias(n, subst)
            if r is not None:
                out.add(r)
            elif t == "Identifier":
                d = self.ast.nodes.get(n.get("referencedDeclaration"))
                if d is not None and d["id"] in subst:
                    a, s2 = subst[d["id"]]
                    self._entry_reads(a, s2, out, depth + 1, skip)
                elif d is not None and d["id"] in self._val_alias and not (d.get("name") in skip and not d.get("stateVariable")):
                    a, s2 = self.alias_of(d["id"], subst)
                    self._entry_reads(a, s2, out, depth + 1, skip)
                return
        for ch in _sorted_children(n):
            self._entry_reads(ch, subst, out, depth + 1, skip)

    def _note_check(self, cond, subst, kind, branch, node):
        """(27-31) 기준점용 검사 조건 — kind(require·assert·IfStatement·…), branch(check | revert | return | plain | loop), 그 앞에서 쓰인 이름.
        (I-103) local_alias: 조건 안의 지역 값 별칭 식(노드 id → 진입 이름 식) — 이 검사 시점의 별칭 상태로 푼다."""
        if self._this_ctx:
            return                                   # (I-115 (바)) this.f() 안 검사는 기준점·z3 가 맞추지 않는다
        self.checks.append({"cond": cond, "subst": subst, "kind": kind, "branch": branch,
                            "written": frozenset(self._written), "where": self.ast.where(node),
                            "local_alias": self._local_aliases(cond, subst), "seq": self._next_seq(), "snap": self._snap()})

    def _next_seq(self):
        self._seq += 1
        return self._seq

    def _snap(self):
        """(I-106) 이 시점의 지역 쓰기·둘러싼 반복에서 쓰이는 이름 — z3 번역이 지역 값 별칭을 이 시점 기준으로 푼다."""
        return {"local_written": frozenset(self._local_written),
                "loops": frozenset(set().union(*self._loops) if self._loops else ()),
                "written_any": frozenset(self._written_any),            # (I-117) 27-61 0 대안의 "그 자리 전 쓰기"
                "loops_any": frozenset(set().union(*self._loops_any) if self._loops_any else ()),   # (I-118) 둘러싼 반복 안 쓰기(뿌리 수준)
                # (I-110 (다)) 이 시점의 필드·포인터 별칭 — z3 번역은 걸음 끝 상태가 아니라 이것을 쓴다(나중 쓰기 `l.f = x` 가 앞 읽기에 끼던 결함)
                "field_alias": dict(self._field_alias), "ptr_alias": dict(self._ptr_alias)}

    def _note_arith(self, n, subst):
        """(I-106) checked 산술 자리 기록 — `a op b`(+ − × ÷ %)·복합 대입(`x -= y` 등)·`++`/`--`. 정수 타입 식만, unchecked 블록 밖만."""
        if self._arith_off or self._unchecked or self._this_ctx:
            return
        t = n.get("nodeType")
        if t == "BinaryOperation" and n.get("operator") in ("+", "-", "*", "/", "%"):
            op, l, r, ts = n["operator"], n.get("leftExpression"), n.get("rightExpression"), _type_string(n)
        elif t == "Assignment" and n.get("operator") in ("+=", "-=", "*=", "/=", "%="):
            op, l, r, ts = n["operator"][0], n.get("leftHandSide"), n.get("rightHandSide"), _type_string(n.get("leftHandSide") or {})
        elif t == "UnaryOperation" and n.get("operator") in ("++", "--"):
            op, l, r, ts = n["operator"], n.get("subExpression"), None, _type_string(n.get("subExpression") or {})
        else:
            return
        if _int_bits(ts) is None:
            return                                          # int_const(상수식)·고정소수점 등
        self.arith.append({"op": op, "l": l, "r": r, "ts": ts, "subst": subst, "written": frozenset(self._written),
                           "where": self.ast.where(n), "seq": self._next_seq(), "snap": self._snap()})

    def _local_aliases(self, cond, subst):
        """(2026-12-13 사용자 결정 "넓히자", LOG_impl I-103) 검사 조건에서 render 되지 않는 이름·멤버 식 중 지역 값 별칭으로 진입 이름 식이
        되는 것 → {id(노드): 식}. 기준점(27-31)·판단 기준 B(27-32)가 `uint bal = _balances[a]; require(bal >= amount)`·
        `uint allowed = comptroller.mintAllowed(..); if (allowed != 0) return ..` 의 비교 쪽을 진입 칸으로 본다."""
        lw = set().union(*self._loops) if self._loops else set()
        out, stack = {}, [cond]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            if not isinstance(x, dict):
                continue
            if x.get("nodeType") in ("Identifier", "MemberAccess", "IndexAccess") and self.render(x, subst) is None:
                r = self._local_value(x, subst, lw, 0)
                if r:
                    out[id(x)] = r
                    continue
            for v in x.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)
        return out

    def _note_enum_cast(self, n, subst):
        """(I-104 (다)) `E(x)` — x 가 정수 타입이고 진입 칸(지역 값 별칭·callee 파라미터를 따라 푼 것 포함)이면 그 칸과 enum 멤버 수를 남긴다."""
        args = n.get("arguments") or []
        if len(args) != 1 or not _type_string(n).startswith("enum "):
            return
        if not re.match(r"u?int\d*$", _type_string(args[0]).split(" ")[0] or ""):
            return
        ed = self.ast.nodes.get((n.get("expression") or {}).get("referencedDeclaration"))
        if ed is None or ed.get("nodeType") != "EnumDefinition":
            return
        lw = set().union(*self._loops) if self._loops else set()
        k = self._index_entry(args[0], subst, lw, 0)
        if not k or re.fullmatch(r"\d+", k.replace(" ", "")):
            return
        row = {"enum": _type_string(n)[len("enum "):], "members": len(ed.get("members") or []), "where": self.ast.where(n)}
        rows = self.enum_casts.setdefault(k, [])
        if all(r["enum"] != row["enum"] for r in rows):
            rows.append(row)

    def _index_entry(self, x, subst, lw, depth):
        """(I-104) 배열 index 식 → 진입 칸 | None. 지역 값 별칭(_local_value)에 더해 callee 파라미터는 호출 쪽 인자로 따라간다
        (`claim(user.matchId)` 안 `matchInfo[matchId]` → `userInfo[msg.sender].matchId`). 그 파라미터를 callee 안에서 다시 썼으면 풀지 않는다."""
        if not isinstance(x, dict) or depth > 8:
            return None
        r = self._local_value(x, subst, lw, 0)
        if r is not None:
            return r
        if x.get("nodeType") == "Identifier":
            d = self.ast.nodes.get(x.get("referencedDeclaration"))
            if d is not None and d["id"] in subst and d["id"] not in self._local_written:
                a, s2 = subst[d["id"]]
                return self._index_entry(a, s2, lw, depth + 1)
        return None

    def _local_value(self, x, subst, lw, depth):
        """(I-103) 식 → 진입 이름 식 | None. render 가 못 하면 지역 값 변수를 초기화식으로 따라간다. 그 지역이 선언 뒤 다시 쓰였거나
        (순회 순서로 이 검사 전, `_local_written`) 둘러싼 반복 안에서 쓰이는 이름이면(lw) 풀지 않는다. 초기화식이 상수면 진입 칸이 아니다.
        멤버 식은 _render_alias(struct 생성식·필드 별칭·storage 포인터, I-101 의 끊기 포함), index 식은 base·index 를 각각 푼다."""
        if not isinstance(x, dict) or depth > 8:
            return None
        while x.get("nodeType") == "TupleExpression" and len(x.get("components") or []) == 1:
            x = x["components"][0] or {}
        r = self.render(x, subst)
        if r is not None:
            return r
        t = x.get("nodeType")
        if t == "Identifier":
            d = self._local_decl(x)
            if d is None or d["id"] in subst or d.get("storageLocation") == "storage" or d["id"] in self._local_written \
                    or d.get("name") in lw or d["id"] not in self._val_alias or d["id"] in self._val_branchy:
                return None
            init, s2 = self.alias_of(d["id"], subst)
            if self.const(init, s2) is not None:
                return None
            return self._local_value(init, s2, lw, depth + 1)
        if t == "MemberAccess":
            b = x.get("expression") or {}
            while b.get("nodeType") in ("MemberAccess", "IndexAccess"):
                b = (b.get("expression") if b.get("nodeType") == "MemberAccess" else b.get("baseExpression")) or {}
            if b.get("nodeType") == "Identifier" and b.get("name") in lw and self._local_decl(b) is not None:
                return None
            ra = self._render_alias(x, subst)
            if ra:
                return ra
            bs = self._local_value(x.get("expression"), subst, lw, depth + 1)
            return None if bs is None else "%s.%s" % (bs, x.get("memberName"))
        if t == "IndexAccess":
            bs = self._local_value(x.get("baseExpression"), subst, lw, depth + 1)
            ix = self._local_value(x.get("indexExpression"), subst, lw, depth + 1)
            return None if bs is None or ix is None else "%s[%s]" % (bs, ix)
        return None

    def _write_root(self, lhs, subst):
        r = self.render(lhs, subst) if isinstance(lhs, dict) else None
        if r is None and isinstance(lhs, dict):
            # (I-110 (다)) 지역 storage 포인터를 거친 쓰기(`Balance storage l = m[a]; l.amount = 0;`)는 가리키는 진입 이름의 쓰기다
            b = lhs
            while isinstance(b, dict) and b.get("nodeType") in ("MemberAccess", "IndexAccess"):
                b = b.get("expression") if b.get("nodeType") == "MemberAccess" else b.get("baseExpression")
            d = self._local_decl(b) if isinstance(b, dict) and b.get("nodeType") == "Identifier" else None
            if d is not None and d.get("storageLocation") == "storage" and d["id"] in self._ptr_alias:
                r = self._render_alias(lhs, subst)
        if r:
            self._written.add(re.split(r"[\[.]", r, 1)[0])

    @staticmethod
    def _is_value_state(d, ast):
        """(27-63) 상태 변수 선언 d 가 값 타입(정수·bool·주소·bytesN·enum·컨트랙트/인터페이스 타입)인가 — storage 포인터를 거친 쓰기로는 바뀌지 않는다."""
        tn = d.get("typeName") or {}
        if tn.get("nodeType") == "ElementaryTypeName":
            return tn.get("name") not in ("string", "bytes")
        if tn.get("nodeType") == "UserDefinedTypeName":
            rd = ast.nodes.get(tn.get("referencedDeclaration")) or {}
            return rd.get("nodeType") in ("EnumDefinition", "ContractDefinition")
        return False

    def _note_state_alias(self, n, subst):
        """(d2-b.15, 27-63) 쓰기 하나: 그 뿌리의 상태 변수 값 별칭을 지우고, `v = e;`(왼쪽이 상태 변수 이름 하나)면 새 별칭 v → e.
        storage 지역·파라미터를 거친 쓰기(뿌리 "*")는 값 타입이 아닌 상태 변수의 별칭만 지운다."""
        lhs = n.get("leftHandSide") if n.get("nodeType") == "Assignment" else n.get("subExpression")
        roots = set()
        self._write_any(lhs, roots)
        for k in [k for k, v in self._state_alias.items() if v[3] in roots or ("*" in roots and not v[2])]:
            self._state_alias.pop(k)
        if n.get("nodeType") == "Assignment" and n.get("operator") == "=" and (lhs or {}).get("nodeType") == "Identifier":
            d = self.ast.nodes.get(lhs.get("referencedDeclaration"))
            if d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable"):
                # (27-63 v3) 오른쪽은 만든 자리에서 푼 글로 남긴다 — 뒤에서 오른쪽 안 상태 변수가 다시 쓰여도 이 값은 바뀌지 않는다.
                #   오른쪽이 이미 다시 쓰인 상태 변수를 거치면 그 별칭(사슬), 못 풀면 None(이 뿌리의 뒤 호출은 unres)
                self._state_alias[d["id"]] = (self._value_text(n.get("rightHandSide"), subst), None,
                                              self._is_value_state(d, self.ast), d.get("name"), frozenset(self._scope_stack))

    def _written_root(self, x, s):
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

    def recv_written(self):
        """(d2-b.15, 27-63) 수신자 뿌리가 호출 전에 쓰인 IReturn 칸 키 → "alias"(모든 그런 지점을 쓴 값으로 풂) | "unres"(못 푼 지점이 있음)."""
        return dict(self.recv_written_sites)

    def _write_any(self, lhs, into=None):
        """(I-117) 쓰기 왼쪽의 AST 뿌리 → _written_any(into 가 있으면 into). 상태 변수면 그 이름, storage 지역·파라미터면 "*"(뿌리 모름),
        memory·값 지역은 무시."""
        into = self._written_any if into is None else into
        x = lhs
        while isinstance(x, dict) and x.get("nodeType") in ("MemberAccess", "IndexAccess", "TupleExpression"):
            if x.get("nodeType") == "TupleExpression":
                for c in x.get("components") or []:
                    self._write_any(c, into)
                return
            x = x.get("expression") if x.get("nodeType") == "MemberAccess" else x.get("baseExpression")
        if not (isinstance(x, dict) and x.get("nodeType") == "Identifier"):
            if isinstance(x, dict):
                into.add("*")                               # 호출 결과 등을 거친 쓰기 — 뿌리 모름
            return
        d = self.ast.nodes.get(x.get("referencedDeclaration"))
        if d is None or d.get("nodeType") != "VariableDeclaration":
            return
        if d.get("stateVariable"):
            into.add(d.get("name"))
        elif d.get("storageLocation") == "storage":
            into.add("*")

    def _loop_any(self, loop):
        """(I-118, VERIFY_I-2026-12-14-117 보정) 반복 문장 안에서 쓰이는 상태 변수 뿌리 — _write_any 와 같은 규칙(상태 변수 = 이름,
        storage 지역·파라미터·호출 결과를 거친 쓰기·Yul sstore = "*"). 반복 안에서 부르는 함수(내부·기반·라이브러리·this.f, 가장 파생된 구현과
        선언 둘 다)와 그 modifier 본문까지 본다 — 둘째 회차에서는 반복 뒤쪽·callee 안 쓰기가 검사 "전"이다. 27-61 0 대안만 쓴다."""
        out, seen = set(), set()
        stack = [loop]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            if not isinstance(x, dict):
                continue
            t = x.get("nodeType")
            if t == "Assignment":
                self._write_any(x.get("leftHandSide"), out)
            elif t == "UnaryOperation" and x.get("operator") in ("++", "--", "delete"):
                self._write_any(x.get("subExpression"), out)
            elif t == "InlineAssembly" and "'sstore'" in str(x.get("AST")):
                out.add("*")
            elif t in ("FunctionCall", "ModifierInvocation"):
                e = x.get("expression") if t == "FunctionCall" else x.get("modifierName")
                d = self.ast.nodes.get((e or {}).get("referencedDeclaration"))
                if d is not None and d.get("nodeType") in ("FunctionDefinition", "ModifierDefinition"):
                    for dd in (d, self._most_derived(d) if d.get("nodeType") == "FunctionDefinition" else None):
                        if dd is not None and dd["id"] not in seen and len(seen) < 400:
                            seen.add(dd["id"])
                            stack.append(dd.get("body"))
                            stack.extend(dd.get("modifiers") or [])
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        return out

    def _post(self, n, subst):
        """(27-37 (2)) 자식 순회 뒤: memory struct 필드 대입·반환 변수·호출 결과로 받은 지역 변수의 필드 별칭을 기억한다.
        (27-31) 진입 이름 쓰기(대입 왼쪽·증감·delete 의 뿌리)와 배열 index 로 쓰인 칸도 여기서 기록한다."""
        t = n.get("nodeType")
        self._note_arith(n, subst)                          # (I-106) 쓰기 기록보다 먼저 — `x -= y` 의 x 는 이 자리에서 아직 진입 값
        if t == "InlineAssembly" and "'sstore'" in str(n.get("AST")):
            self._written_any.add("*")                      # (I-117) Yul sstore — 어느 뿌리인지 모른다
            self._sstore_seen = True                        # (27-63) 값 타입 상태 변수도 덮을 수 있다
            self._state_alias.clear()
        if t == "Assignment" or (t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete")):
            self._note_state_alias(n, subst)                # (27-63) 상태 변수 값 별칭
        if t == "Assignment" or (t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete")):
            self._note_local_write(n.get("leftHandSide") if t == "Assignment" else n.get("subExpression"), subst)
        if t == "Assignment":
            self._write_root(n.get("leftHandSide"), subst)
            self._write_any(n.get("leftHandSide"))
            if n.get("operator") == "=" and (n.get("leftHandSide") or {}).get("nodeType") in ("IndexAccess", "MemberAccess"):
                self.pure_write_paths.add(_raw(n.get("leftHandSide")).replace(" ", ""))
        elif t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete"):
            self._write_root(n.get("subExpression"), subst)
            self._write_any(n.get("subExpression"))
        elif t == "IndexAccess":
            self._note_index(n, subst)
        elif t == "FunctionCall" and n.get("kind") == "typeConversion":
            self._note_enum_cast(n, subst)
        elif t in ("WhileStatement", "ForStatement", "DoWhileStatement"):
            # (2026-12-14 사용자 결정 "좁게 고치고 나머지는 한계 (Recommended)", 27-59, LOG_impl I-115 (다)) 반복 안에서 바뀌는 지역(반복 변수)은 값 별칭을
            #   따라가지 않는다 — 그 초기값 칸(`for (i = _atIndex; i < n; i++)` 의 _atIndex)은 반복 시작이지 상한이 아니다(OrderedCallbacksArray)
            self._fix_reads(n.get("condition"), subst, "loop_bound", skip=_loop_written(n))
        elif t == "Return" and n.get("expression") is not None:
            self._ret_expr = (n.get("expression"), subst)
        # (2026-12-13, LOG_impl I-101, VERIFY_B-2026-12-13-138 §2-4) 지역 memory 변수의 필드를 `=` 아닌 방법(`+=`·`++`·delete·더 깊은 경로)으로
        #   바꾸면 그 필드의 별칭(초기화식·struct 생성식 인자·`l.f = x`)을 끊는다 — 예전엔 `=` 만 보아 `l.e += 1` 뒤의 `m[l.e]` 도 옛 값으로 풀었다.
        if t == "Assignment" and n.get("operator") != "=":
            self._invalidate_local(n.get("leftHandSide"), subst)
        elif t == "UnaryOperation" and n.get("operator") in ("++", "--", "delete"):
            self._invalidate_local(n.get("subExpression"), subst, whole=n.get("operator") == "delete")
        if t == "Assignment" and n.get("operator") == "=":
            lhs, rhs = n.get("leftHandSide") or {}, n.get("rightHandSide") or {}
            d = self._local_decl(lhs.get("expression")) if lhs.get("nodeType") == "MemberAccess" else None
            if d is not None and d["id"] not in subst and d.get("storageLocation") != "storage":
                # (I-110 (다)) storage 포인터 필드 쓰기는 storage 쓰기다 — 값 별칭으로 두지 않는다(뿌리는 _write_root 가 쓰인 이름으로)
                self._field_alias[(d["id"], lhs.get("memberName"))] = (rhs, subst)
                self._field_own.add((d["id"], lhs.get("memberName"), id(rhs)))
            elif lhs.get("nodeType") in ("MemberAccess", "IndexAccess") and not (d is not None and d.get("storageLocation") == "storage"):
                # (I-110 (다)) 지역 storage 포인터의 바로 아래 필드 쓰기는 끊긴 별칭을 남기지 않는다 — 뿌리 쓰기(_write_root)로 뒤 읽기는 written_before
                self._invalidate_local(lhs, subst)           # (I-101) `l.a.b = x`·`l.arr[i] = x` — l.a·l.arr 의 별칭을 끊는다
            elif lhs.get("nodeType") == "Identifier":
                d = self._local_decl(lhs)
                if d is not None:
                    self._ptr_alias.pop(d["id"], None)       # 다시 묶인 storage 포인터는 초기화식으로 풀지 않는다
                    self._val_alias.pop(d["id"], None)
                    self._drop_fields(d["id"])               # (I-101) 통째로 다시 묶이면 옛 필드 별칭도 버린다
                    if rhs.get("nodeType") == "FunctionCall":
                        self._copy_ret(rhs, d["id"])
            elif lhs.get("nodeType") == "TupleExpression":
                # (baseline B-2026-12-15-532, 검증 메모 1 — 튜플 분해와 같은 뿌리) 선언 아닌 튜플 대입 `(a, b) = f()`·`(s.x, a) = (y, z)` — 원소마다
                #   단일 대입처럼 옛 별칭을 끊는다. 예전엔 어느 갈래도 타지 않아 옛 별칭이 남았다: Identifier 는 _local_written 표시로 render·z3 가
                #   막았지만 멤버 투영(_member_target)은 그 표시를 보지 않아 다시 대입된 memory struct 지역의 옛 필드 식을 읽을 수 있었다.
                #   원소 별칭은 새로 두지 않는다(대입된 지역은 local_written 이라 어차피 진입 값 식이 아니다)
                st_ = list(lhs.get("components") or [])
                while st_:
                    c_ = st_.pop()
                    if not isinstance(c_, dict):
                        continue
                    if c_.get("nodeType") == "TupleExpression":
                        st_.extend(c_.get("components") or [])
                    elif c_.get("nodeType") == "Identifier":
                        d2 = self._local_decl(c_)
                        if d2 is not None:
                            self._ptr_alias.pop(d2["id"], None)
                            self._val_alias.pop(d2["id"], None)
                            self._drop_fields(d2["id"])
                    elif c_.get("nodeType") in ("MemberAccess", "IndexAccess"):
                        self._invalidate_local(c_, subst)
        elif t == "VariableDeclarationStatement":
            raw_decls = n.get("declarations") or []
            decls = [x for x in raw_decls if x]
            for x in decls:
                self._local_written.discard(x["id"])     # (I-103) 다시 선언(callee 를 또 걸음·반복) = 새 지역 — 이전 쓰기 표시를 지운다
            init = n.get("initialValue")
            if len(raw_decls) > 1:
                # (baseline B-2026-12-15-532, 사용자 결정 '라·다-작음' 의 node:TupleExpression) 튜플 분해 `(T a, , T c) = e` — 이름마다 그 자리의 원소.
                #   예전엔 빈 자리를 뺀 decls 가 하나면 단일 선언으로 보아 a 가 e 전체(callee 의 반환 튜플)를 가리켰고(SpaceMonkey.deliver
                #   `(uint256 rAmount, , , , , ) = _getValues(tAmount)` → z3 node:TupleExpression), 둘 이상이면 별칭이 없었다(옛 걸음의 별칭이 남을 수도).
                #   e 가 튜플 식이거나 직선·갈래 callee 의 반환 튜플(같은 원소 수)일 때만 원소를 받고, 아니면 별칭 없음. 반환 struct 복사(_copy_ret)·
                #   storage 포인터 별칭은 분해 선언에 걸지 않는다(원소가 아니라 전체를 가리키게 되므로)
                ret = self._last_ret_expr[1] if (isinstance(init, dict) and init.get("nodeType") == "FunctionCall" and self._last_ret_expr
                                                 and self._last_ret_expr[0] == id(init)) else None
                for i, x in enumerate(raw_decls):
                    if not x:
                        continue
                    self._val_alias.pop(x["id"], None)
                    self._val_alias_src.pop(x["id"], None)
                    self._val_branchy.discard(x["id"])
                    if isinstance(init, dict) and init.get("nodeType") == "TupleExpression" and len(init.get("components") or []) == len(raw_decls) \
                            and init["components"][i]:
                        self._val_alias[x["id"]] = (init["components"][i], subst)
                        self._val_alias_src[x["id"]] = ("own", init)
                    elif ret is not None and isinstance(ret[0], dict) and ret[0].get("nodeType") == "TupleExpression" \
                            and len(ret[0].get("components") or []) == len(raw_decls) and ret[0]["components"][i]:
                        self._val_alias[x["id"]] = (ret[0]["components"][i], ret[1])
                        self._val_alias_src[x["id"]] = ("ret", init)
                        if id(init) not in self._call_straight:
                            self._val_branchy.add(x["id"])
                decls = []                                # 아래 단일 선언 갈래를 타지 않게
            if len(decls) == 1 and isinstance(init, dict) and init.get("nodeType") == "FunctionCall":
                self._copy_ret(init, decls[0]["id"])
            if len(decls) == 1 and isinstance(init, dict) and decls[0].get("storageLocation") == "storage":
                self._ptr_alias[decls[0]["id"]] = (init, subst)
            if len(decls) == 1 and isinstance(init, dict):
                if init.get("nodeType") == "FunctionCall" and self._last_ret_expr and self._last_ret_expr[0] == id(init) \
                        and self._last_ret_expr[1] is not None:
                    self._val_alias[decls[0]["id"]] = self._last_ret_expr[1]      # `uint n = balanceOf(to)` → callee 반환식
                    self._val_alias_src[decls[0]["id"]] = ("ret", init)
                    if id(init) in self._call_straight:
                        self._val_branchy.discard(decls[0]["id"])
                    else:
                        self._val_branchy.add(decls[0]["id"])
                else:
                    self._val_alias[decls[0]["id"]] = (init, subst)
                    self._val_alias_src[decls[0]["id"]] = ("own", init)
                    self._val_branchy.discard(decls[0]["id"])
        elif t == "Return":
            d = self._local_decl(n.get("expression"))
            if d is not None:
                self._ret_decl = d["id"]

    def _note_local_write(self, lhs, subst):
        """(I-103) 쓰기 대상의 뿌리가 지역 변수면 그 선언 id 를 `_local_written` 에(튜플 대입은 원소마다)."""
        if isinstance(lhs, dict) and lhs.get("nodeType") == "TupleExpression":
            for c in lhs.get("components") or []:
                self._note_local_write(c, subst)
            return
        e = lhs
        while isinstance(e, dict) and e.get("nodeType") in ("MemberAccess", "IndexAccess"):
            e = (e.get("expression") if e["nodeType"] == "MemberAccess" else e.get("baseExpression")) or {}
        d = self._local_decl(e)
        if d is not None and d["id"] not in subst:
            self._local_written.add(d["id"])

    def _drop_fields(self, decl_id):
        for k in [k for k in self._field_alias if k[0] == decl_id]:
            del self._field_alias[k]

    def _invalidate_local(self, lhs, subst, whole=False):
        """(I-101) 쓰기 대상 lhs 의 뿌리가 지역 memory 변수 l 이면 별칭을 끊는다 — l 바로 아래 멤버 m 을 지나면 (l, m) 을 "모름"(None)으로,
        l 자체에 delete 면(whole) l 의 값·필드 별칭을 모두 버린다. l 자체의 `+=`·`++`(값 지역)는 값 별칭을 남긴다 — render 의 Identifier 갈래는
        값 별칭을 쓰지 않고, _entry_reads 는 그 의존(초기화식이 읽는 진입 이름)을 계속 써야 한다. 한계: 같은 memory 객체를 가리키는 다른 지역
        (`L memory l2 = l;`)을 통한 쓰기는 l 의 별칭을 끊지 않는다."""
        e, first = lhs, None
        while isinstance(e, dict) and e.get("nodeType") in ("MemberAccess", "IndexAccess"):
            first = e.get("memberName") if e["nodeType"] == "MemberAccess" else None
            e = (e.get("expression") if e["nodeType"] == "MemberAccess" else e.get("baseExpression")) or {}
        d = self._local_decl(e)
        if d is None or d["id"] in subst:
            return
        if e is lhs:
            if whole:
                self._val_alias.pop(d["id"], None)
                self._ptr_alias.pop(d["id"], None)
                self._drop_fields(d["id"])
        elif first is not None:
            self._field_alias[(d["id"], first)] = (None, subst)

    def _copy_ret(self, call, decl_id):
        """호출이 돌려준 callee 지역 변수의 필드 별칭을 받는 지역 변수로 옮긴다."""
        if self._last_ret is None or self._last_ret[0] != id(call) or self._last_ret[1] is None:
            return
        src = self._last_ret[1]
        for (did, f), v in list(self._field_alias.items()):
            if did == src:
                self._field_alias[(decl_id, f)] = v

    def _render_alias(self, n, subst, depth=0):
        """(27-37 (2)) 수신자 식을 진입 이름 식으로 — render 가 못 하면 지역 memory struct 필드 별칭·파라미터 치환을 따라간다."""
        if not isinstance(n, dict) or depth > 12:
            return None
        r = self.render(n, subst)
        if r is not None:
            return r
        t = n.get("nodeType")
        if t == "TupleExpression" and len(n.get("components") or []) == 1:
            return self._render_alias(n["components"][0], subst, depth + 1)
        if t == "Identifier":
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            if d is not None and d["id"] in subst:
                a, s2 = subst[d["id"]]
                return self._render_alias(a, s2, depth + 1)
            if d is not None and d["id"] in self._ptr_alias:
                # (v23, 2026-12-23) 같은 걸음의 치환(alias_of 와 같은 까닭). 지금 닿는 길 없음(LOG_impl I-218 이어서 45): 포인터 선언은 _val_alias 에도
                #   함께 들어가고 함께 지워지며(선언·다시 묶기·delete), 멤버 갈래·render 가 _val_alias 를 먼저 본다. z3_ast._at() 의 스냅숏은 그 걸음의 것이다
                a, s2 = self._ptr_alias[d["id"]][0], (subst if subst is not None else self._ptr_alias[d["id"]][1])   # 지역 storage 포인터 — 초기화식 위치(옮겨 쓰지 않은 포인터만, 이름 수준)
                return self._render_alias(a, s2, depth + 1)
            return None
        if t == "MemberAccess":
            mt = self._member_target(n, subst)          # (B-513) 투영 규칙은 _member_target 하나 — const 도 같은 도우미
            if mt[0] == "field":
                return None if mt[1] is None else self._render_alias(mt[1], mt[2], depth + 1)
            bs = self._render_alias(mt[1], mt[2], depth + 1)
            return None if bs is None else "%s.%s" % (bs, n.get("memberName"))
        if t == "IndexAccess":
            bs = self._render_alias(n.get("baseExpression"), subst, depth + 1)
            ix = self._render_alias(n.get("indexExpression"), subst, depth + 1)
            return None if bs is None or ix is None else "%s[%s]" % (bs, ix)
        if t == "FunctionCall" and n.get("kind") == "typeConversion" and len(n.get("arguments") or []) == 1:
            nm = _conv_name(n.get("expression") or {})
            inner = self._render_alias(n["arguments"][0], subst, depth + 1)
            return None if inner is None or not nm else "%s(%s)" % (nm, inner)
        return None

    def _descend(self, n, subst, depth, via, ctx_fn):
        """내부·라이브러리 호출이면 callee 본문으로 들어간다(파라미터 → 호출 쪽 인자 치환)."""
        r = self._callee(n, ctx_fn)
        if r is None:
            tc = self._this_callee(n)
            if tc is not None and tc.get("id") not in self._on_path:
                # (2026-12-14, LOG_impl I-115 (바), VERIFY t1b Rewards.getTotalSupplyReward) `this.f()` — 예전엔 본문을 걷지 않아 그 안의 미구현 호출
                #   (getNewSupplyIndex → getPoolInfo)이 빈칸(27-56)으로 잡히지 않고 full 로 판정됐다. 빈칸 사유·쓰기를 모으려고 걷되, 반환식·별칭 기록은
                #   호출 전 상태로 되돌린다(외부 호출 결과는 지금처럼 다룬다)
                ps = (tc.get("parameters") or {}).get("parameters", [])
                cs = {p["id"]: (a, subst) for p, a in zip(ps, n.get("arguments") or [])}
                saved = (self._ret_decl, self._ret_expr, self._last_ret, self._last_ret_expr)
                self._this_ctx += 1
                self._chain.append(self._site_sig(n, ctx_fn) + [tc.get("name")])     # (④ D-1) 엔진 사슬 한 걸음(this.f() 도 들어간 내부 호출)
                self._reg_subst(cs, self._chain)
                try:
                    self._walk_function(tc, cs, depth + 1, via + [tc.get("name")])
                finally:
                    self._chain.pop()
                    self._this_ctx -= 1
                    self._ret_decl, self._ret_expr, self._last_ret, self._last_ret_expr = saved
            return
        if r is not None and r[0] is None:
            # (2026-12-13, LOG_impl I-106 — 판정 결함 수정, VERIFY 질문 CToken.seizeInternal) 타깃 선형화 안에 구현이 없는 internal 호출
            #   (abstract 계약의 미구현 virtual) — 엔진은 미구현 요약(D2-37: 반환 ⊤, view/pure 가 아니면 상태 ⊤)이라 입력 칸이 없다.
            #   빈칸 사유로 드러낸다(예전엔 빈칸 없이 ⊤ 라 full 로 잘못 판정될 수 있었다).
            e = n.get("expression") or {}
            d = self.ast.nodes.get(e.get("referencedDeclaration")) or {}
            self.env_reads.append({"code": "unimplemented_call", "text": "%s()" % (d.get("name") or _raw(e)),
                                   "mutability": d.get("stateMutability"), "where": self.ast.where(n)})
        if r is not None and r[0] is not None and r[0].get("id") not in self._on_path:
            cd, recv = r
            ps = (cd.get("parameters") or {}).get("parameters", [])
            args = list(n.get("arguments") or [])
            if recv is not None:
                args = [recv] + args
            cs = {p["id"]: (a, subst) for p, a in zip(ps, args)}
            self._ret_decl, self._ret_expr = None, None
            if cd["id"] not in self._sel_cache:
                self._sel_cache[cd["id"]] = _bool_selector(cd)
            sel = self._sel_cache[cd["id"]]
            if sel is not None:
                self._sel_ifs |= sel[1]
            self._chain.append(self._site_sig(n, ctx_fn) + [cd.get("name")])         # (④ D-1) 엔진 사슬 한 걸음
            self._reg_subst(cs, self._chain)
            try:
                self._walk_function(cd, cs, depth + 1, via + [cd.get("name")])
            finally:
                self._chain.pop()
            if sel is not None:
                # (d2-b.14 (B)) bool 조건 사슬 callee — 반환식 = 같은 조건식(직선 getter 처럼 펼친다: 기준점 _expand·render·z3 가 이 식을 쓴다)
                self._ret_decl, self._ret_expr = None, (sel[0], cs)
                self._call_ret[id(n)] = self._ret_expr
                self._call_straight.add(id(n))
            self._last_ret = (id(n), self._ret_decl)
            self._last_ret_expr = (id(n), self._ret_expr)
            if not _has_own_return(cd):
                # (I-110 (라)) return 문이 없는 callee — 걷는 중 안쪽 callee 의 return 식이 남아 있을 수 있으므로 쓰지 않고,
                #   이름 있는 반환 변수 하나에 직선으로 한 번 대입하고 끝나면 그 대입식을 반환식으로 본다(PrimitiveEngine `_blockTimestamp`)
                nr = _named_return_assign(cd)
                self._ret_expr = (nr, cs) if nr is not None else None
                self._last_ret_expr = (id(n), self._ret_expr)
                if nr is not None:
                    self._call_ret[id(n)] = self._ret_expr
                    self._call_straight.add(id(n))
            elif self._ret_expr is not None and sel is None:
                self._call_ret[id(n)] = self._ret_expr
                if _straight_getter(cd):
                    self._call_straight.add(id(n))

    def _recv_via_return(self, n, subst, depth=0):
        """(2026-12-14, LOG_impl I-115 (사), 검증 세션 t1b_hfix3 AaveProtocolDataProvider.getReserveData) 수신자가 외부 반환값을 받은 지역
        memory 변수의 필드(`reserve.aTokenAddress`, reserve = `IPool(p).getReserveData(asset)`)면 그 IReturn 칸 키의 꼴
        (`IPool(p).getReserveData().aTokenAddress` — 엔진 키와 인자만 다르다, make_cases 가 인자를 떼고 맞춘다) | None. 형변환은 벗긴다."""
        if not isinstance(n, dict) or depth > 8:
            return None
        while n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion" and len(n.get("arguments") or []) == 1:
            n = n["arguments"][0]
        mem = []
        while n.get("nodeType") == "MemberAccess":
            mem.insert(0, n.get("memberName"))
            n = n.get("expression") or {}
        if n.get("nodeType") != "Identifier" or not mem:
            return None
        d = self.ast.nodes.get(n.get("referencedDeclaration"))
        if d is None:
            return None
        if d["id"] in subst:
            a, s2 = subst[d["id"]]
            r = self._recv_via_return(a, s2, depth + 1) if a.get("nodeType") != "Identifier" else None
            if r is None and a.get("nodeType") == "Identifier":
                ad = self.ast.nodes.get(a.get("referencedDeclaration"))
                if ad is not None and ad["id"] in self._val_alias:
                    init, s3 = self.alias_of(ad["id"], s2)
                    rc = self.render(init, s3) if isinstance(init, dict) and init.get("nodeType") == "FunctionCall" else None
                    r = None if rc is None else rc + "".join("." + m for m in mem)
            return r
        if self._local_decl(n) is None or d["id"] not in self._val_alias or d["id"] in self._local_written:
            return None
        init, s2 = self.alias_of(d["id"], subst)
        if not isinstance(init, dict) or init.get("nodeType") != "FunctionCall":
            return None
        rc = self.render(init, s2)                    # 외부 view 반환 칸(`수신자.f()`)으로 풀리는 호출만
        return None if rc is None else rc + "".join("." + m for m in mem)

    def _this_callee(self, call):
        """(I-115 (바)) `this.f(...)` 의 구현(타깃 선형화 안 가장 파생된 정의) | None(this 호출이 아님·미구현 — 미구현은 _note_external 이 빈칸으로)."""
        if call.get("kind") not in (None, "functionCall"):
            return None
        e = call.get("expression") or {}
        if e.get("nodeType") != "MemberAccess":
            return None
        base = e.get("expression") or {}
        if not (base.get("nodeType") == "Identifier" and base.get("name") == "this") and not _self_cast(base):
            return None                                  # (d2-b.17, I-157) 자기 캐스트 `I(address(this)).f()` 도 this.f() — 엔진과 같다
        d = self.ast.nodes.get(e.get("referencedDeclaration"))
        if d is None or d.get("nodeType") != "FunctionDefinition":
            return None
        return self._most_derived(d)

    def _zero(self, v, subst):
        """(27-46) 보내는 값이 상수 0 인가 — callee 파라미터면 이 경로(호출 지점)의 인자로 따라간다. 모르면 0 이 아니다(보수적)."""
        c = self.const(v, subst) if isinstance(v, dict) else None
        return c is not None and c[0] == "int" and c[1] == 0

    def _eth(self, kind, text, where):
        self.value_transfers.append({"kind": kind, "text": text, "where": where})

    def _note_lowlevel(self, call, subst):
        """(27-40 (나)(다)) 저수준 호출 결과·gasleft() 를 기록한다. "결과를 쓴다" = 호출의 부모가 식 문장이 아님.
        (2026-12-12 사용자 결정, DECISIONS 27-46 — C8 대체) ETH 를 보내는 코드(`value_transfers`, 종류 kind)를 기록한다 — 폐포에 하나라도 있으면
        케이스는 unsupported(eth_transfer). 보내는 값이 상수 0 이면(callee 파라미터는 이 호출 경로의 인자로 따라가 리터럴 0) 대상이 아니다.
        Walk 는 callee 본문을 호출 지점마다 그 치환으로 다시 걸으므로 "모든 호출 지점에서 0" 이면 기록이 남지 않는다."""
        e = call.get("expression") or {}
        opts = None
        if e.get("nodeType") == "FunctionCallOptions":
            opts = e
            e = e.get("expression") or {}
        par = self.ast.parent.get(call.get("id"))
        used = (par or {}).get("nodeType") != "ExpressionStatement"
        where = self.ast.where(call)
        args = call.get("arguments") or []
        if e.get("nodeType") == "Identifier" and e.get("name") == "gasleft":
            self.env_reads.append({"code": "gasleft", "text": "gasleft()", "where": where})
            return
        if e.get("nodeType") == "Identifier" and e.get("name") in ("selfdestruct", "suicide"):
            self._eth("selfdestruct", "selfdestruct(%s)" % (_raw(args[0]) if args else ""), where)
            return
        val = None
        if opts is not None and "value" in (opts.get("names") or []):
            val = (opts.get("options") or [None] * 8)[(opts.get("names") or []).index("value")]
        if e.get("nodeType") == "NewExpression":
            # (2026-12-12 사용자 결정, 27-46 덧붙임) `new C{value: v}()`·`new C{salt: s, value: v}()` — 생성하며 내 잔고에서 v 를 보낸다,
            #   모자라면 생성이 실패해 revert(송금과 같은 실패 경로). 상수 0 판정은 다른 value 꼴과 같다(호출 경로 치환)
            if val is not None and not self._zero(val, subst):
                self._eth("new_value", "%s{value: %s}" % (_raw(e), _raw(val)), where)
            return
        if e.get("nodeType") != "MemberAccess":
            return
        m = e.get("memberName")
        bt = _type_string(e.get("expression") or {})
        if val is not None and not self._zero(val, subst):
            # `x.call{value: v}(…)` · 고수준 `IWETH(w).deposit{value: v}()`
            self._eth("call_value" if bt.startswith("address") else "opt_value",
                      "%s.%s{value: %s}" % (_raw(e.get("expression")), m, _raw(val)), where)
        if not bt.startswith("address"):
            return
        if m in ("call", "staticcall", "delegatecall", "send") and used:
            self.env_reads.append({"code": "lowlevel_result", "text": "%s.%s" % (_raw(e.get("expression")), m), "where": where})
        if m in ("transfer", "send") and args and not self._zero(args[0], subst):
            self._eth(m, "%s.%s(%s)" % (_raw(e.get("expression")), m, _raw(args[0])), where)

    def alias_of(self, did, sub):
        """(v23, 2026-12-23 — test_z3_plan 을 AST 길로 옮기며 드러난 결함) 지역 값 별칭 (식, 치환) | None. 표는 지역 선언마다 하나라 같은 callee 를
        여러 번 걸으면(`total.sub(claimed.sub(x))` 의 두 sub) 마지막 걸음의 치환이 남는다 — 앞 걸음의 지역을 그 치환으로 풀면 다른 호출의 인자가
        들어와 식이 제 자신을 부른다(total - (total - …), depth). 선언 자신의 초기화식이면 이 자리의 치환 sub(지역은 선언한 함수 안에서만 읽히므로
        같은 걸음의 치환)로, callee 반환식을 받은 것이면 받은 호출 노드의 인자를 sub 로 다시 묶는다(call_ret 과 같은 규칙). sub None = 표 그대로."""
        al = self._val_alias.get(did)
        src = self._val_alias_src.get(did)
        if al is None or sub is None or src is None:
            return al
        if src[0] == "own":
            return al[0], sub
        return al[0], self.rebind(src[1], al[1], sub)

    def call_ret(self, n, sub):
        """(d2-b.14 (A), VERIFY tv2 ARTHStablecoin.poolBurnFrom — LOG_impl I-120) 내부 호출 노드 n 의 callee 반환식 (식, 치환) | None.
        `_call_ret` 는 호출 노드마다 하나라 같은 노드를 다른 치환으로 여러 번 걸으면(같은 modifier·callee 를 다른 인자로 두 번) 마지막에 걸은
        호출의 치환이 남는다 — 그 치환의 파라미터 칸(이 호출의 인자 → 호출 쪽 치환)을 이 자리의 치환 sub 로 다시 묶는다. sub None = 그대로."""
        r = self._call_ret.get(id(n))
        if r is None or sub is None:
            return r
        return r[0], self.rebind(n, r[1], sub)

    def rebind(self, n, s, sub):
        """(d2-b.14 (A)) callee 치환 s 에서 호출 노드 n 의 인자(using-for 수신자 포함)를 가리키는 칸의 호출 쪽 치환을 sub 로 바꾼 새 치환.
        n 의 인자를 가리키는 칸이 없으면 s 그대로(지역 값 별칭처럼 다른 문맥의 치환)."""
        if not isinstance(s, dict) or sub is None:
            return s
        e = n.get("expression") or {}
        ids = {id(a) for a in n.get("arguments") or []}
        if e.get("nodeType") == "MemberAccess":
            ids.add(id(e.get("expression")))
        out, hit = {}, False
        for k, v in s.items():
            if isinstance(v, tuple) and len(v) == 2 and id(v[0]) in ids:
                out[k], hit = (v[0], sub), True
            else:
                out[k] = v
        if hit:
            cs_, cp_ = self._chain_of(s), self._chain_of(sub)
            if cs_ and cp_ is not None:
                self._reg_subst(out, cp_ + (cs_[-1],))    # (B-511) 다시 묶은 callee 치환 = 호출 쪽 사슬 + 같은 호출 한 걸음
        return out if hit else s

    def _calldata_scope(self):
        """(27-62) calldata 직접 읽기를 빈칸 사유로 볼 자리 — 대상이 internal·private 이고 `this.f()` 본문 밖(같은 실행 맥락).
        `this.f()` 안의 calldata 는 그 호출이 만든 f 의 calldata 라 대상의 감싸개와 무관하다. 다른 컨트랙트 본문은 Walk 가 걷지 않는다."""
        return self.fn.get("visibility") in ("internal", "private") and not self._this_ctx

    def _note_yul(self, n):
        """(27-40 (다)·27-41) InlineAssembly: 입력 밖 세계 읽기(빈칸 사유)와 AST 쪽 정적 미지원 판정(엔진 yul_static 과 대조용)."""
        try:
            from engine_api import yul_builtin_kind
        except Exception:                            # noqa: BLE001
            yul_builtin_kind = None
        where = self.ast.where(n)
        fn = None
        p = self.ast.parent.get(n.get("id"))
        while p is not None and p.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
            p = self.ast.parent.get(p.get("id"))
        fn = (p or {}).get("name")
        stack = [n.get("AST")]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
                continue
            if not isinstance(x, dict):
                continue
            t = x.get("nodeType")
            if t == "YulFunctionCall":
                nm = (x.get("functionName") or {}).get("name")
                if nm in YUL_WORLD:
                    self.env_reads.append({"code": "yul_world_read", "text": "%s() in %s" % (nm, fn), "where": where})
                if nm in CALLDATA_READ and self._calldata_scope():
                    self.env_reads.append({"code": "calldata_read", "text": "%s() in %s" % (nm, fn), "where": where})
                if nm in ("call", "callcode") and len(x.get("arguments") or []) >= 3:
                    # (27-46, M7 yul_call) Yul `call(g, to, v, …)` — v 가 리터럴 0 이 아니면 ETH 전송(Solidity 변수 참조는 값을 모르므로 보수적으로 전송)
                    v = x["arguments"][2]
                    if not (v.get("nodeType") == "YulLiteral" and str(v.get("value")) in ("0", "0x0", "0x00")):
                        self._eth("yul_call", "%s(…, value) in %s" % (nm, fn), where)
                if nm == "selfdestruct":
                    self._eth("selfdestruct", "selfdestruct in %s (Yul)" % fn, where)
                k = yul_builtin_kind(nm) if yul_builtin_kind else None
                if k not in (None, "global"):
                    self.yul_ast.append({"fn": fn, "kind": k, "what": nm})
            elif t in ("YulIf", "YulForLoop", "YulSwitch", "YulFunctionDefinition", "YulLeave", "YulBreak", "YulContinue"):
                self.yul_ast.append({"fn": fn, "kind": "control", "what": t})
            elif t == "YulIdentifier" and str(x.get("name", "")).endswith((".slot", ".offset")):
                # (2026-12-12, VERIFY_I-2026-12-12-67 확인 요청 — LOG_impl I-68) `.slot`·`.offset` 은 읽기(`p := s.slot`, History.load)도
                #   해석기가 거부한다(YulEval) — 예전엔 대입 왼쪽만 세어 LockingVault.withdraw 의 `load` 가 engine_only 로 보였다.
                self.yul_ast.append({"fn": fn, "kind": "pointer", "what": x.get("name")})
            for v in x.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)

    # ── (④ D-1) 호출 자리 서명 — engine_api._ireturn_site_rows 와 같은 정의 ──
    _STMT = frozenset({"ExpressionStatement", "VariableDeclarationStatement", "Return", "IfStatement", "ForStatement", "WhileStatement",
                       "DoWhileStatement", "EmitStatement", "RevertStatement", "TryStatement", "PlaceholderStatement", "InlineAssembly",
                       "Break", "Continue", "Throw"})

    def _stmt_line(self, n):
        """호출 n 을 품은 가장 가까운 문장의 시작 줄(엔진 CFG 노드의 src_line). do-while 의 조건은 그 조건식의 줄(엔진 조건 노드가 `while` 줄에 있다)."""
        x = n
        while isinstance(x, dict):
            p = self.ast.parent.get(x.get("id"))
            if p is None:
                break
            if p.get("nodeType") == "DoWhileStatement" and (p.get("condition") or {}).get("id") == x.get("id"):
                return self.ast.where(x)["line"]
            if p.get("nodeType") in self._STMT:
                return self.ast.where(p)["line"]
            x = p
        return self.ast.where(n)["line"]

    @staticmethod
    def _call_name(call):
        e = call.get("expression") or {}
        while e.get("nodeType") == "FunctionCallOptions":
            e = e.get("expression") or {}
        if e.get("nodeType") == "MemberAccess":
            return e.get("memberName")
        if e.get("nodeType") == "Identifier":
            return e.get("name")
        return None

    def _fn_name(self, fd):
        k = (fd or {}).get("kind")
        if k in ("constructor", "fallback", "receive"):
            return k
        return (fd or {}).get("name")

    def _site_sig(self, call, ctx_fn):
        """[함수 이름, 문장 시작 줄, 부르는 이름, 차례 | None] — 차례 = 같은 함수·같은 줄의 같은 부르는 이름 호출 가운데 몇째(src 시작 오름, 길이 내림 =
        엔진 식 나무의 앞 차례 걸음)."""
        if not isinstance(ctx_fn, dict):
            return [None, self._stmt_line(call), self._call_name(call), None]
        g = self._site_groups.get(ctx_fn.get("id"))
        if g is None:
            found = []
            stack = [ctx_fn]
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    if x.get("nodeType") == "FunctionCall":
                        found.append(x)
                    stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
                elif isinstance(x, list):
                    stack.extend(x)
            g = {}
            for c in found:
                st, ln_, _fi = (int(v) for v in c.get("src", "0:0:-1").split(":"))
                g.setdefault((self._stmt_line(c), self._call_name(c)), []).append((st, -ln_, c.get("id")))
            g = {k: [i for _s, _l, i in sorted(v)] for k, v in g.items()}
            self._site_groups[ctx_fn.get("id")] = g
        ln, nm = self._stmt_line(call), self._call_name(call)
        lst = g.get((ln, nm)) or []
        return [self._fn_name(ctx_fn), ln, nm, lst.index(call.get("id")) if call.get("id") in lst else None]

    def _note_external(self, call, subst, ctx_fn=None):
        """(DECISIONS 27-34·27-35) 외부 호출 하나를 기록한다. 수신자 타입이 interface 면 IReturn 칸 후보(호출 지점 원문 키·인자·반복 안에서
        바뀌는 인자인지), contract(본문 유무 무관)면 입력 칸이 없는 호출이다. this·super·타입 이름(`Base.f`)·라이브러리는 내부 호출이라 뺀다."""
        if call.get("kind") not in (None, "functionCall"):
            return
        e = call.get("expression") or {}
        while e.get("nodeType") == "FunctionCallOptions":
            # (B-2026-12-15-459, 검증 세션 회신 — test_key_compare K1 opt) 호출 옵션 `t.v{gas: g}(x)` 은 옵션을 벗긴 안쪽 MemberAccess 가 부르는 함수다.
            #   예전엔 여기서 돌아가 이 조회를 기록하지 않았다(엔진 자리 표와 짝이 빠짐 — 데이터셋 0, count_callopts). 이름 있는 키는 엔진 IrWalk.plain 처럼
            #   옵션을 뺀 글(_render_ireturn 이 e 로 만든다), 자리 번호 이름의 글은 key_compare.Render 가 옵션을 남긴다(엔진 T13 opt)
            e = e.get("expression") or {}
        if e.get("nodeType") != "MemberAccess":
            return
        d = self.ast.nodes.get(e.get("referencedDeclaration"))
        getter = d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable") \
            and d.get("visibility") == "public"
        if d is None or (d.get("nodeType") != "FunctionDefinition" and not getter):
            return
        dc = self.ast.contract_of(d)
        kind = dc.get("contractKind") if dc is not None else None
        if getter and kind != "contract":
            return                                   # (VERIFY_I-48 (나)) public 상태변수 getter 는 contract 수신자일 때만 — 칸 없는 외부 호출
        if kind not in ("interface", "contract"):
            return
        base = e.get("expression") or {}
        self_cast = _self_cast(base)                     # (d2-b.17, I-157) `I(address(this)).f()` = this.f()(엔진과 같다) — 외부 호출 기록에서 뺀다
        if (base.get("nodeType") == "Identifier" and base.get("name") in ("this", "super")) or self_cast:
            if (self_cast or base.get("name") == "this") and d.get("nodeType") == "FunctionDefinition" and self._most_derived(d) is None:
                # (I-106) `this.f()` 로 부른 미구현 함수 — 엔진은 같은 미구현 요약(D2-37, evaluate_this_function_call_context)
                self.env_reads.append({"code": "unimplemented_call", "text": "this.%s()" % d.get("name"),
                                       "mutability": d.get("stateMutability"), "where": self.ast.where(call)})
            return
        bd = self.ast.nodes.get(base.get("referencedDeclaration"))
        if bd is not None and bd.get("nodeType") == "ContractDefinition":
            return                                   # Base.f(...) — 기반 이름 내부 호출
        text = "%s.%s()" % (_raw(base), e.get("memberName"))
        if kind == "interface" and _has_engine_call(base):
            # (d2-b.17, I-157 — 사용자 결정 "생성기 고침", DECISIONS 8) 엔진 IReturn 키 규칙(IReturnKey.receiver_key): 수신자 식에 형변환이 아닌
            #   호출이 있으면 `<수신자 정적 타입>().f()`. 예전엔 원문 키로 모아 엔진 칸 키와 닿지 않아 27-35·27-37 (1) 비우기가 빠졌다
            #   (tv6 CompoundLens.cTokenMetadataAll `EIP20Interface(cErc20.underlying()).decimals()`).
            ts = str((base.get("typeDescriptions") or {}).get("typeString") or "")
            m = re.fullmatch(r"contract (\S+)", ts)
            if m:
                text = "%s().%s()" % (m.group(1), e.get("memberName"))
        if kind == "contract":
            self.contract_calls.append({"text": text, "callee": "%s.%s" % (dc.get("name"), d.get("name")),
                                        "mutability": "view(getter)" if getter else d.get("stateMutability"),
                                        "where": self.ast.where(call)})
            return
        par = self.ast.parent.get(call.get("id"))
        if d.get("stateMutability") not in ("view", "pure") and (par or {}).get("nodeType") != "ExpressionStatement":
            # (27-40 (가)) 결과를 쓰는 비-view 외부 호출 — IReturn 칸이 없다(엔진 ireturn_rejected)
            self.env_reads.append({"code": "nonview_return", "text": text, "where": self.ast.where(call)})
        args = call.get("arguments") or []
        written = set().union(*self._loops) if self._loops else set()
        # (27-35) 인자, (27-37 (1)) 수신자 — 반복 안에서 쓰이는 이름을 쓰면 반복마다 바뀔 수 있다
        # (d2-b.17, I-157) 이름은 지역 값 별칭(27-53 `_val_alias`)도 초기화식으로 따라간다 — callee 지역 `cErc20 = CErc20(address(cToken))` →
        #   cToken = 호출 쪽 `cTokens[i]`. 새 자료흐름은 아니다(별칭이 지워졌거나 갈래 있는 callee 반환식이면 그 이름만)
        varying = bool(written) and (any(self._names_v(a, subst) & written for a in args)
                                     or bool(self._names_v(base, subst) & written))
        recv = self._render_alias(base, subst) or self._recv_via_return(base, subst)
        wr = self._recv_written(base, subst)
        if wr is not None:
            # (d2-b.15, 27-63) 수신자 뿌리 상태 변수가 호출 전에 다시 쓰였다 — 진입 값이 아니라 쓴 값(풀 수 있으면)이 수신자다(CErc20.initialize
            #   `underlying = underlying_; EIP20Interface(underlying).totalSupply();`). 예전엔 진입 저장값으로 풀어 하네스 cg2_receiver_mismatch.
            recv = wr[1] if wr[0] == "alias" else None
            k = text.replace(" ", "")
            if self.recv_written_sites.get(k) != "unres":
                self.recv_written_sites[k] = wr[0]
        ident = ((recv or ("raw", _raw(base))),) + tuple(self.render(a, subst) or ("raw", _raw(a), id(subst)) for a in args)
        # (v23 IReturn, §3-6 A4) key = 엔진 칸 키와 같은 글(_render_ireturn, 이름 없으면 None), node·subst = 행의 인자 expr 나무를 만들 자리.
        #   text·args·recv·loop_varying 은 옛 판정용 — v23 에서는 교차 확인(엔진 이름 없음과 견줌)에만 쓴다
        self.iface_calls.append({"text": text, "args": ident, "recv": recv, "loop_varying": varying,
                                 "where": self.ast.where(call), "node": call, "subst": subst,
                                 "key": self._render_ireturn(call, e, subst),
                                 "written": frozenset(self._written), "snap": self._snap(),
                                 # (④ D-1) 엔진 자리 표와 짝 맞출 서명·사슬, 받는 쪽 뿌리가 호출 전에 쓰였는가(27-63: alias | unres | None)
                                 "site": self._site_sig(call, ctx_fn), "chain": [list(x) for x in self._chain],
                                 "recv_written": wr[0] if wr is not None else None})   # 조건 기록과 같게 — expr 나무를 이 자리의 별칭으로

    def _names_v(self, n, subst):
        """(d2-b.17, I-157) _names + 지역 값 별칭(_val_alias, 갈래 있는 callee 반환식 제외)을 초기화식과 그 치환으로 따라간 이름."""
        out, seen, stack = set(), set(), [(n, subst)]
        while stack:
            x, s = stack.pop()
            if isinstance(x, dict):
                if x.get("nodeType") == "Identifier":
                    out.add(x.get("name"))
                    d = self.ast.nodes.get(x.get("referencedDeclaration"))
                    if d is not None and d["id"] in s:
                        stack.append(s[d["id"]])
                    elif d is not None and d["id"] in self._val_alias and d["id"] not in self._val_branchy and d["id"] not in seen:
                        seen.add(d["id"])
                        al = self.alias_of(d["id"], s)
                        if al and al[0] is not None:
                            stack.append((al[0], al[1]))
                for v in x.values():
                    if isinstance(v, (dict, list)):
                        stack.append((v, s))
            elif isinstance(x, list):
                stack.extend((v, s) for v in x)
        return out

    def iface_args(self):
        """(27-35, 칸을 넘는 인자 차이) IReturn 칸 키(공백 없는 호출 지점 원문) → 그 칸이 덮는 호출 지점들의 인자 꼴 집합."""
        by = collections.defaultdict(set)
        for c in self.iface_calls:
            by[c["text"].replace(" ", "")].add(c["args"])
        return dict(by)

    def recv_resolved(self):
        """(27-37 (2)) IReturn 칸 키 → 수신자를 진입 이름 식으로 푼 꼴들(못 푼 지점은 넣지 않는다)."""
        by = collections.defaultdict(set)
        for c in self.iface_calls:
            if c.get("recv"):
                by[c["text"].replace(" ", "")].add(c["recv"])
        return dict(by)

    def varying_iface_keys(self):
        """(27-35) 값 하나로 줄 수 없는 IReturn 칸 키(공백 없는 호출 지점 원문 `수신자.f()`): 같은 키의 호출 지점들이 서로 다른 인자를
        쓰거나, 반복 안에서 반복 중에 쓰이는 이름을 인자로 쓴다."""
        by = collections.defaultdict(list)
        for c in self.iface_calls:
            by[c["text"].replace(" ", "")].append(c)
        return {k for k, cs in by.items() if any(c["loop_varying"] for c in cs) or len({c["args"] for c in cs}) > 1}

    def _walk_lhs(self, n, subst, depth, via, ctx_fn, compound):
        if not isinstance(n, dict):
            return
        t = n.get("nodeType")
        if compound:
            self._walk(n, subst, depth, via, ctx_fn)
            return
        if t == "IndexAccess":
            self._walk_lhs(n.get("baseExpression"), subst, depth, via, ctx_fn, False)
            self._walk(n.get("indexExpression"), subst, depth, via, ctx_fn)
            self._note_index(n, subst)                    # 대입 왼쪽의 index 도 폭 0 고정 대상(`_ownedTokens[to][length] = …`)
        elif t == "MemberAccess":
            self._walk_lhs(n.get("expression"), subst, depth, via, ctx_fn, False)
        elif t == "TupleExpression":
            for x in n.get("components") or []:
                self._walk_lhs(x, subst, depth, via, ctx_fn, False)
        elif t == "Identifier":
            return
        else:
            self._walk(n, subst, depth, via, ctx_fn)

    def _note_read(self, n, subst):
        d = self.ast.nodes.get(n.get("referencedDeclaration"))
        if d is None:
            return
        if d["id"] in subst:
            return                                       # callee 파라미터 — 호출 쪽 인자에서 이미 셌다
        if d.get("nodeType") == "VariableDeclaration":
            if d.get("stateVariable") and not d.get("constant"):
                self.reads.add(d["name"])
            elif d["id"] in self.target_params:
                self.reads.add(d["name"])

    def _collect(self, c, subst, depth, via, kind):
        if not isinstance(c, dict):
            return
        t = c.get("nodeType")
        if t == "TupleExpression" and len(c.get("components") or []) == 1:
            return self._collect(c["components"][0], subst, depth, via, kind)
        if t == "UnaryOperation" and c.get("operator") == "!":
            return self._collect(c.get("subExpression"), subst, depth, via, kind)
        if t == "BinaryOperation" and c.get("operator") in ("&&", "||"):
            self._collect(c.get("leftExpression"), subst, depth, via, kind)
            self._collect(c.get("rightExpression"), subst, depth, via, kind)
            return
        if t == "BinaryOperation" and c.get("operator") in CMP:
            self.comparisons.append({"op": c["operator"], "l": (c.get("leftExpression"), subst),
                                     "r": (c.get("rightExpression"), subst), "kind": kind, "depth": depth,
                                     "via": list(via), "where": self.ast.where(c)})

    # ── 식 → 칸 이름 / 상수 ──
    def _in_straight_fn(self, d):
        """선언 d 를 둘러싼 함수가 대상 함수가 아닌 callee 이고 직선 몸(_straight_getter — modifier 없음, 지역 선언·require/assert 뒤 마지막 return 하나)인가."""
        p = self.ast.parent.get(d["id"])
        while p is not None and p.get("nodeType") != "FunctionDefinition":
            p = self.ast.parent.get(p["id"])
        # callee 의 지역만(검증 2026-12-23 (B) "callee 의 지역 반환 펼치기") — 대상 함수 자신의 지역은 예전 규칙 그대로(index 출처 폭 0 고정 등, 27-31 (다))
        return p is not None and p is not self.fn and p.get("id") != self.fn.get("id") and _straight_getter(p)

    def render(self, n, subst, _key=False):
        """엔진 슬롯 키 형식의 이름(공백 없음) 또는 None. _key = 열쇠(대괄호) 안 — 이항·삼항·단항식은 거기서만 그린다(v23, 검증 2026-12-23 (A)).
        밖에서 식 전체가 글 하나로 돌아오면 z3 트리가 그것을 칸 이름으로 보아 쪼개지 않으므로(callee 인자 `claimed.sub(x)` → `claimed - x`) 밖에서는 None."""
        if not isinstance(n, dict):
            return None
        t = n.get("nodeType")
        if t == "TupleExpression" and len(n.get("components") or []) == 1:
            return self.render(n["components"][0], subst, _key)
        if t == "Identifier":
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            if d is not None and d["id"] in subst:
                a, s2 = subst[d["id"]]
                return self.render(a, s2, _key)
            if d is not None and d.get("nodeType") == "VariableDeclaration" and not d.get("stateVariable") \
                    and d["id"] not in self.target_params:
                # (v23, 27-55 (가)·27-57 (라) 안의 확장 — 검증 2026-12-23 (B)) 직선 몸(_straight_getter)의 지역이 선언 때 한 번만 대입되었으면
                #   그 별칭(초기화식·직선 callee 반환식)으로 그린다. 갈래 있는 callee 반환(_val_branchy)·다시 쓰인 지역(_local_written)은 아니다.
                #   (B-513) 조건은 _local_alias_target 하나 — const 도 같은 도우미로 따라간다
                tg = self._local_alias_target(n, d, subst)
                if tg is not None:
                    self._rendering.add(id(n))
                    try:
                        return self.render(tg[0], tg[1], _key)
                    finally:
                        self._rendering.discard(id(n))
                return None                              # 지역변수 — 진입 시점 칸이 아니다
            return n.get("name")
        if t == "MemberAccess":
            b = self.render(n.get("expression"), subst)
            return None if b is None else "%s.%s" % (b, n.get("memberName"))
        if t == "IndexAccess":
            b = self.render(n.get("baseExpression"), subst)
            i = self.render(n.get("indexExpression"), subst, True)
            if i is not None and _CF.is_hex(i):
                i = _CF.norm_int(i, _key_type_text(n.get("baseExpression")))     # (상수식 접기) 정수 열쇠의 16진 = 10진
            return None if b is None or i is None else "%s[%s]" % (b, i)
        if t == "Literal":
            v = str(n.get("value"))
            if n.get("kind") == "number" and _type_string(n).startswith("int_const") and not _CF.is_hex(v):
                c = const_value(self.ast, n)             # (상수식 접기 (나)) 10진 꼴(1e3·1_000·1 ether) = 파서처럼 10진
                if c is not None and c[0] == "int":
                    return str(c[1])
            return v
        if _key and t in ("BinaryOperation", "UnaryOperation") and _type_string(n).startswith("int_const"):
            c = const_value(self.ast, n)                 # (상수식 접기) 리터럴끼리 — solc int_const(줄여 적힌 글이라 다시 계산)
            if c is not None and c[0] == "int":
                return str(c[1])
        if _key and t == "BinaryOperation" and n.get("operator") in _FMT_PREC:
            # (v23, 검증 2026-12-23 (A)) 엔진 칸 이름과 같은 글(`a - 10`, `i > 2`) — 입력 형식 맞추기
            op = n["operator"]
            l, r = self.render(n.get("leftExpression"), subst, True), self.render(n.get("rightExpression"), subst, True)
            if l is None or r is None:
                return None
            ts = _type_string(n)
            f = _CF.fold(l, op, r, ts)                   # (상수식 접기) 그 노드의 타입 규칙 — 칸 도출 _bin_mk 와 같은 함수
            if f is not None:
                return f
            if _CF.int_type(ts) is not None:
                l, r = _CF.norm_int(l, ts), _CF.norm_int(r, ts)
            return "%s %s %s" % (_fmt_operand(l, op, False), op, _fmt_operand(r, op, True))
        if _key and t == "Conditional":
            c = self.render(n.get("condition"), subst, True)
            a1, b1 = self.render(n.get("trueExpression"), subst, True), self.render(n.get("falseExpression"), subst, True)
            if c is None or a1 is None or b1 is None:
                return None
            return "%s ? %s : %s" % (_fmt_operand(c, "?", False), _fmt_operand(a1, "?", True), _fmt_operand(b1, ":", True))
        if _key and t == "UnaryOperation" and n.get("prefix") and n.get("operator") in ("-", "!", "~"):
            op = n["operator"]
            x = self.render(n.get("subExpression"), subst, True)
            if x is None:
                return None
            ts = _type_string(n.get("subExpression") or {})
            f = _CF.fold_unary(op, x, ts) if op in ("-", "~") else None      # (상수식 접기) 피연산자의 타입 규칙
            if f is not None:
                return f
            if op in ("-", "~") and _CF.int_type(ts) is not None:
                x = _CF.norm_int(x, ts)
            return "%s%s" % (op, _fmt_atom(x, _FMT_UNARY + 1 if x[:1] == op else _FMT_UNARY))
        if t == "FunctionCall":
            e = n.get("expression") or {}
            args = n.get("arguments") or []
            if n.get("kind") == "typeConversion" and len(args) == 1:
                vb = _value_cast_base(n)
                if vb is not None:
                    return self.render(vb, subst, _key)       # (v23, 설계 13 절) 값을 바꾸지 않는 형변환 사슬은 이름에서 뺀다 — 엔진과 같은 규칙
                nm = _conv_name(e)
                inner = self.render(args[0], subst, _key)
                return None if inner is None or not nm else "%s(%s)" % (nm, inner)
            if n.get("kind") in (None, "functionCall") and id(n) in self._call_straight and id(n) not in self._rendering:
                # (2026-12-14, LOG_impl I-115 (나), VERIFY t1b SpaceMonkey.approve) 키 안의 직선 callee(`_isBlacklisted[_msgSender()]`) — 엔진처럼
                #   반환식으로 푼다(엔진 키 `_isBlacklisted[payable(msg.sender)]`). 반환식이 callee 지역이면 그 초기화식(base_point._expand 와 같은 규칙)
                ex, s2 = self.call_ret(n, subst)        # (d2-b.14 (A)) 이 자리의 치환으로 다시 묶은 반환식
                if ex.get("nodeType") == "Identifier":
                    d = self.ast.nodes.get(ex.get("referencedDeclaration"))
                    if d is not None and d["id"] in self._val_alias and self._val_alias[d["id"]][0] is not None:
                        ex, s2 = self.alias_of(d["id"], s2)
                        s2 = self.rebind(n, s2, subst)
                self._rendering.add(id(n))
                try:
                    return self.render(ex, s2, _key)
                finally:
                    self._rendering.discard(id(n))
            if e.get("nodeType") == "MemberAccess":
                return self._render_ireturn(n, e, subst)
        return None

    def _render_ireturn(self, n, e, subst):
        """(v23 IReturn, 설계 3 절 1 — 생성기 §3-6 A1) 외부 view 반환 칸의 키 = `Atom(Start(받는 쪽)).f(Start(인자),…)` — 엔진 StartFlow 와 같은 글.
        받는 쪽·인자는 열쇠 꼴(_key=True — 이항·삼항을 그림)로, 인자는 쉼표 뒤 빈칸 없이, 이름 붙인 인자는 선언 차례로. 이름이 없는 것(None):
        interface 가 아닌 받는 쪽(컨트랙트 타입 — 27-34), 자기 캐스트(this.f(), D2-47), view·pure 가 아닌 함수(M5 — 엔진 ★), 그릴 수 없는 자리가
        하나라도 있음(엔진 이름 없는 지점). 옛 키 `b.f()`(인자 없음)는 v23 에서 없어졌다."""
        base = e.get("expression") or {}
        if not _type_string(base).startswith("contract ") or _self_cast(base):
            return None
        d = self.ast.nodes.get(e.get("referencedDeclaration"))
        dc = self.ast.contract_of(d) if d is not None else None
        if d is None or d.get("nodeType") != "FunctionDefinition" or (dc or {}).get("contractKind") != "interface":
            return None
        if d.get("stateMutability") not in ("view", "pure"):
            return None
        if self._eng_rows is not None:
            return self._engine_name(n, subst)       # (baseline B-2026-12-15-509) 이름 규칙은 엔진 하나 — AST 로 다시 그리지 않는다
        args = list(n.get("arguments") or [])
        names = list(n.get("names") or [])
        if names:
            params = [p.get("name") for p in ((d.get("parameters") or {}).get("parameters") or [])]
            if sorted(params) != sorted(names):
                return None
            by = dict(zip(names, args))
            args = [by[p] for p in params]
        _steps, _x = [], base
        while isinstance(_x, dict) and _x.get("nodeType") == "FunctionCall" and _x.get("kind") == "typeConversion" and len(_x.get("arguments") or []) == 1:
            _steps.append(_x)
            _x = _x["arguments"][0]
        if _steps and isinstance(_x, dict) and not (_x.get("nodeType") == "Identifier" and _x.get("name") == "this") \
                and _cast_kind(_type_string(_x)) == ("addr", 160) and all(_cast_kind(_type_string(s)) == ("addr", 160) for s in _steps):
            # (v24 통째, baseline B-2026-12-15-456 — DECISIONS 73 (1), 엔진 w24 StartFlow._call 의 형변환 갈래) 받는 쪽의 주소 꼴 형변환 사슬
            #   (interface·컨트랙트·address — 값을 바꾸지 않음)은 이름에서 벗긴다: 호출 정체성 s = 형변환을 지운 받는 쪽. `IT(reg.get(k)).bal(a)` →
            #   `reg.get(k).bal(a)`. 예전(v23)엔 받는 쪽 캐스트를 남겼다(아래 갈래 — 안쪽 타입이 주소 꼴이 아닐 때만 남는다)
            b = self.render(_x, subst, True)
        elif base.get("nodeType") == "FunctionCall" and base.get("kind") == "typeConversion" and len(base.get("arguments") or []) == 1:
            # (2026-12-23, test_gen_cases crossArgs — ireturn_ast_unmatched) 받는 쪽 자리의 interface·컨트랙트 캐스트는 남긴다 — 엔진 StartFlow 의
            #   외부 호출 갈래와 같은 규칙("어떤 함수를 부르는지 알려 준다", 검증 2026-12-23). 안쪽만 값 자리라 13 절로 줄인다:
            #   IO(address(oracle)) → IO(oracle). 예전엔 사슬 전체를 줄여 oracle 로 그려 엔진 키 IO(oracle).price(b) 와 어긋났다.
            nm = _conv_name(base.get("expression") or {})
            arg0 = base["arguments"][0]
            vb = _value_cast_base(arg0)
            inner = self.render(arg0, subst, True)
            if nm and _type_string(vb if vb is not None else arg0) == "contract %s" % nm:
                # (2026-12-23 검증, 설계 13 절 3 다듬음) 안쪽(13 절로 줄인 뒤)의 정적 타입이 이미 그 interface·컨트랙트면 캐스트를 뺀다 —
                #   IO(address(oracle))(oracle 은 IO) → oracle. 다르거나 모르면 남긴다(IO(oa), 부모 interface 로의 캐스트)
                b = inner
            else:
                b = None if inner is None or not nm else "%s(%s)" % (nm, inner)
        else:
            b = self.render(base, subst, True)
        txt = [self.render(a, subst, True) for a in args]
        if b is None or any(t is None for t in txt):
            return None
        return "%s.%s(%s)" % (_fmt_atom(b), e.get("memberName"), ",".join(txt))

    def const(self, n, subst):
        """상수 값: ('int', n) | ('bool', b) | ('addr', n) | ('enum', 순번, 멤버 이름) | None."""
        if not isinstance(n, dict):
            return None
        t = n.get("nodeType")
        if t in ("Identifier", "MemberAccess"):
            # (baseline B-2026-12-15-513 (가), DECISIONS 27-16 "constant 값 = solc AST 초기식") constant·값 있고 다시 대입하지 않는 immutable —
            #   contract_constants 와 같은 계산(const_value + _cast_to). 예전엔 아래 Identifier 갈래가 초기식을 이 함수로 다시 읽어 이항식(RAY / 2)·
            #   단항 -·줄여 적힌 큰 int_const·멤버 접근(L.LIMIT)을 놓쳤고, z3 가 그 이름을 칸으로 보아 not_slot 이 되었다
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            if d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable") and d.get("value") \
                    and (d.get("constant") or (d.get("mutability") == "immutable" and d["id"] not in self._assigned_ids())):
                v = _cast_to(const_value(self.ast, d["value"]), _type_string(d))
                if v is not None and v[0] in ("int", "addr", "bool"):
                    return v[0], v[1]
            if t == "MemberAccess" and n.get("memberName") == "selector":
                # (B-513 (다)) 함수·오류·이벤트 selector = solc 가 AST 에 적은 값(keccak256(서명) 앞 4 바이트 · 이벤트는 32 바이트)
                fd = self.ast.nodes.get((n.get("expression") or {}).get("referencedDeclaration")) or {}
                sel = fd.get("functionSelector") or fd.get("errorSelector") or fd.get("eventSelector")
                if sel:
                    return "int", int(sel, 16)
        if t == "Identifier":
            # (B-513) render 와 같은 지역 별칭 길(_local_alias_target) — `uint x = 0; return x` 의 0
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            if d is not None and d.get("nodeType") == "VariableDeclaration" and not d.get("stateVariable") \
                    and d["id"] not in self.target_params and d["id"] not in subst:
                tg = self._local_alias_target(n, d, subst)
                if tg is not None:
                    self._rendering.add(id(n))
                    try:
                        return self.const(tg[0], tg[1])
                    finally:
                        self._rendering.discard(id(n))
        if t == "MemberAccess" and isinstance(n.get("expression"), dict) and id(n) not in self._rendering:
            # (B-513) _render_alias 와 같은 멤버 투영(_member_target) — `Exp({mantissa: C}).mantissa` 의 C
            mt = self._member_target(n, subst)
            if mt[0] == "field" and mt[1] is not None:
                self._rendering.add(id(n))
                try:
                    return self.const(mt[1], mt[2])
                finally:
                    self._rendering.discard(id(n))
        if t == "FunctionCall" and n.get("kind") in (None, "functionCall") and id(n) in self._call_straight and id(n) not in self._rendering:
            # (B-513 (나)) 직선 callee 호출(`votingDelay()` → `return 1`) — render 의 _call_straight 갈래와 같은 규칙으로 반환식의 상수.
            #   예전엔 render 만 반환식을 펼쳐 리터럴 글 "1" 을 냈고, z3 가 그 글을 칸 이름으로 보아 not_slot 이 되었다
            r = self.call_ret(n, subst)
            if r is not None:
                self._rendering.add(id(n))
                try:
                    return self.const(r[0], r[1])
                finally:
                    self._rendering.discard(id(n))
        if t == "MemberAccess":
            # (2026-12-14, LOG_impl I-115 (라), VERIFY t1b StakefishServicesContract) enum 멤버 `State.PreDeposit` — 기준점이 enum 칸의 같음 검사를 맞춘다
            ed = self.ast.nodes.get((n.get("expression") or {}).get("referencedDeclaration"))
            if ed is not None and ed.get("nodeType") == "EnumDefinition":
                ms = [m.get("name") for m in ed.get("members") or []]
                if n.get("memberName") in ms:
                    return "enum", ms.index(n["memberName"]), n["memberName"]
        if t == "TupleExpression" and len(n.get("components") or []) == 1:
            return self.const(n["components"][0], subst)
        if t == "Identifier":
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            if d is not None and d["id"] in subst:
                a, s2 = subst[d["id"]]
                return self.const(a, s2)
        # (baseline B-2026-12-15-513, 검증 회신 "계산기는 하나") 소스로 정해지는 식(리터럴·int_const 타입 식·constant 를 가리키는 이름)의 값은
        #   27-16 계산기 const_value 하나로 낸다 — 예전의 int_const 글 정규식(줄여 적힌 큰 수를 놓침)·리터럴·초기식 다시 읽기 갈래를 대신한다
        v = const_value(self.ast, n)
        if v is not None and v[0] in ("int", "addr", "bool"):
            return v[0], v[1]
        if t == "FunctionCall" and n.get("kind") == "typeConversion" and len(n.get("arguments") or []) == 1:
            c = self.const(n["arguments"][0], subst)
            if c is not None and c[0] == "enum":
                c = ("int", c[1])                        # (I-115 (라)) `uint8(State.X)` = 멤버 순번
            if c is not None and _type_string(n).startswith("address") and c[0] == "int":
                return "addr", c[1]
            # (2026-12-13, LOG_impl I-100) 정수 형변환은 폭으로 자른다(27-16 의 형변환 폭 규칙, const_value·_cast_to 와 같은 셈) —
            #   예전엔 안쪽 값을 그대로 돌려 `uint(int(-1))`·`uint112(-1)`·`uint(-1)` 이 c = −1 이 되었다(sweep_v1 기준 B 위반 1·unsatisfiable 5).
            ib = _int_bits(_type_string(n))
            if c is not None and ib and c[0] in ("int", "addr"):
                return "int", _wrap(c[1], *ib)
            return c
        return None


def _self_cast(n):
    """(d2-b.17, I-157) 수신자 식이 형변환(한 인자)·괄호를 벗기면 `this` 인가 — 엔진 IReturnKey.self_cast_receiver 와 같은 판정. 형변환이 하나 이상.
    (d2-b.19, I-161) 바깥(첫) 형변환이 interface·contract 타입(typeString "contract …")일 때만 — `address(this)`·`payable(address(this))` 는 아니다."""
    cast, outer = False, None
    while isinstance(n, dict):
        if n.get("nodeType") == "TupleExpression" and len(n.get("components") or []) == 1:
            n = n["components"][0]
        elif n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion" and len(n.get("arguments") or []) == 1:
            if outer is None:
                outer = str((n.get("typeDescriptions") or {}).get("typeString") or "")
            n, cast = n["arguments"][0], True
        else:
            break
    return cast and (outer or "").startswith("contract ") and isinstance(n, dict) and n.get("nodeType") == "Identifier" \
        and n.get("name") == "this"


def _has_engine_call(n):
    """(d2-b.17, I-157) 엔진 IReturnKey.has_method_call 과 같은 판정 — 식 안에 형변환이 아닌 호출이 있는가. 엔진은 `payable(x)` 를
    호출 모양(PayableFunctionCallContext)으로 만들어 형변환으로 보지 않으므로 여기서도 호출로 센다."""
    if isinstance(n, dict):
        if n.get("nodeType") == "FunctionCall" and (n.get("kind") != "typeConversion"
                                                    or _conv_name(n.get("expression") or {}) == "payable"):
            return True
        return any(_has_engine_call(v) for k, v in n.items() if isinstance(v, (dict, list)) and k != "typeName")
    if isinstance(n, list):
        return any(_has_engine_call(v) for v in n)
    return False


# ── (v23, 2026-12-23) 엔진 칸 이름과 같은 글 — 입력 형식 맞추기(DECISIONS 27-16: 생성기가 엔진에서 받는 것은 칸 이름 형식뿐) ──────────
#   엔진(Analyzer/IrWalk.precedence·operand·atom, StartFlow._ternary·_unary_text·_value_cast_base)과 같은 글 규칙을 AST 쪽에 따로 둔다.
#   값은 계산하지 않는다(27-15) — 글 모양만 같게 한다. 이 규칙이 엔진과 어긋나면 칸 이름이 맞지 않아 not_slot 이 될 뿐이다(값이 틀리지는 않음).
_FMT_PREC = {"**": 13, "*": 12, "/": 12, "%": 12, "+": 11, "-": 11, "<<": 10, ">>": 10, ">>>": 10, "&": 9, "^": 8, "|": 7, "<": 6, ">": 6,
             "<=": 6, ">=": 6, "==": 5, "!=": 5, "&&": 4, "||": 3, "?": 2, ":": 2}
_FMT_UNARY, _FMT_ATOM = 14, 99


def _fmt_level(text):
    out, depth, q, i = [], 0, None, 0
    while i < len(text):
        ch = text[i]
        if q:
            if ch == chr(92):
                i += 1
            elif ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if not depth:
                out.append("_")
        elif not depth:
            out.append(ch)
        i += 1
    return "".join(out)


def _fmt_prec(text):
    s = _fmt_level(str(text)).strip()
    ps = [_FMT_PREC[w] for w in s.split() if w in _FMT_PREC]
    if ps:
        return min(ps)
    if s[:1] in ("-", "!", "~"):
        return _FMT_UNARY
    return _FMT_ATOM


def _fmt_operand(text, op, right):
    p, q = _fmt_prec(text), _FMT_PREC[op]
    same = right if op not in ("**",) and q > 2 else not right
    return "(%s)" % text if p < q or (p == q and same) else text


def _fmt_atom(text, least=_FMT_ATOM):
    return "(%s)" % text if _fmt_prec(text) < least else text


def _cast_kind(ts):
    """AST 타입 글 → (종류, 폭) | None — 엔진 StartFlow._kind_name 과 같은 분류."""
    ts = str(ts or "")
    if ts in ("address", "address payable") or ts.startswith("contract ") or ts.startswith("interface "):
        return ("addr", 160)
    if ts == "bool":
        return ("bool", 1)
    m = re.fullmatch(r"(u?int)(\d+)", ts)
    if m:
        return (m.group(1), int(m.group(2)))
    m = re.fullmatch(r"bytes(\d+)", ts)
    if m:
        return ("bytes", int(m.group(1)))
    return None


def _value_cast_base(n):
    """(엔진 StartFlow._value_cast_base 와 같은 규칙) 형변환 사슬 n 이 값을 바꾸지 않으면 안쪽 식 노드, 아니면 None.
    안쪽 식이 `this` 면 None(엔진이 address(this) 를 남긴다 — 칸 이름 address(this)·address(this).balance). 안쪽 식은 이름·멤버·index 만
    (엔진의 정적 타입이 아는 꼴 — 모르는 꼴에서 엔진은 캐스트를 남기므로 생성기도 남긴다)."""
    steps, x = [], n
    while isinstance(x, dict) and x.get("nodeType") == "FunctionCall" and x.get("kind") == "typeConversion" and len(x.get("arguments") or []) == 1:
        steps.append(x)
        x = x["arguments"][0]
    if not steps or not isinstance(x, dict) or x.get("nodeType") not in ("Identifier", "MemberAccess", "IndexAccess"):
        return None
    if x.get("nodeType") == "Identifier" and x.get("name") == "this":
        return None
    bk = _cast_kind(_type_string(x))
    if bk is None:
        return None
    prev = bk
    for s in reversed(steps):
        k = _cast_kind(_type_string(s))
        if k is None:
            return None
        if k[0] == prev[0]:
            ok = k[1] >= prev[1] if k[0] in ("uint", "int") else k[1] == prev[1] if k[0] == "bytes" else True
        elif {k[0], prev[0]} == {"addr", "uint"}:
            ok = (k[0] == "uint" and k[1] == 160) or (k[0] == "addr" and prev[1] <= 160)
        else:
            ok = False
        if not ok:
            return None
        prev = k
    return x if prev[0] == bk[0] else None


def _conv_name(e):
    """형변환 식의 타입 이름(엔진 키의 원문 꼴, 공백 없음). (I-115 (나)) `payable(x)` 는 solc AST 에서 address 에 stateMutability payable 이라
    예전엔 `address(x)` 로 적혀 엔진 키 `payable(x)` 와 어긋났다."""
    tn = e.get("typeName")
    if isinstance(tn, dict) and tn.get("name") == "address" and tn.get("stateMutability") == "payable":
        return "payable"
    nm = e.get("name") or (tn.get("name") if isinstance(tn, dict) else tn)   # solc 판마다 dict | 문자열
    return str(nm).replace(" ", "") if nm else None


def _exit_kind(x):
    """문장 하나가 탈출이면 revert | return, 아니면 None."""
    t = x.get("nodeType")
    if t in ("RevertStatement", "Throw"):
        return "revert"
    if t == "ExpressionStatement":
        e = (x.get("expression") or {})
        if e.get("nodeType") == "FunctionCall" and (e.get("expression") or {}).get("name") == "revert":
            return "revert"
    if t == "Return":
        return "return"
    return None


def _if_branch(n):
    """IfStatement 참 갈래의 꼴: revert(문장 하나가 revert·revert(...)·throw) | return(문장 하나가 return) | plain.
    (2026-12-13 사용자 결정 "응 그렇게 고치고 자료흐름은 한계로 두자", LOG_impl I-110 (가)) 몸이 `{ if (k) revert; … return x; }` 처럼
    else 없는 탈출 if(revert·return 갈래) 들 뒤에 탈출문 하나로 끝나면, 그 갈래로 들어가면 반드시 탈출한다 — 마지막 탈출문의 꼴로 본다
    (Seaport `_verifyTime` 의 `{ if (revertOnInvalid) { revert InvalidTime(); } return false; }` → return). 예전엔 문장이 둘이라 plain 이었다."""
    t = _body_exit(n.get("trueBody"))
    if t is None:
        return "plain"
    # (2026-12-14, LOG_impl I-115 (가), I-112 3.) 참 갈래가 return 이고 거짓 갈래가 어느 길로 가도 revert 면 이 if 는 검사와 같다 — 통과 쪽은 조건 참.
    #   예전엔 참 갈래만 보아 if-return 회피(조건 거짓)로 분류해 z3 가 Address.verifyCallResult 의 success 를 false 로 옮겼다
    if t == "return" and n.get("falseBody") is not None and _always_revert(n.get("falseBody")):
        return "check"
    return t


def _body_exit(body):
    """(I-110 (가)) if 갈래 몸 하나의 꼴: 탈출문 하나이거나, else 없는 탈출 if(revert·return 갈래)들 뒤에 탈출문 하나로 끝나면 그 탈출문의 꼴
    (revert | return), 아니면 None."""
    tb = body or {}
    stmts = tb.get("statements") if tb.get("nodeType") == "Block" else [tb]
    stmts = [x for x in (stmts or []) if isinstance(x, dict)]
    if not stmts:
        return None
    last = _exit_kind(stmts[-1])
    if last is None:
        return None
    for x in stmts[:-1]:
        if not (x.get("nodeType") == "IfStatement" and x.get("falseBody") is None and _if_branch(x) in ("revert", "return")):
            return None
    return last


def _always_revert(x, depth=0):
    """(I-115 (가)) 문장(블록)이 어느 길로 가도 revert 하는가 — 마지막 문장이 revert·throw, else 있는 if 의 두 갈래가 모두 늘 revert,
    inline assembly 의 마지막 Yul 문장이 `revert(...)` 호출. 내부 함수로 감싼 revert(OZ 4.8 `_revert(...)`)는 보지 않는다(한계)."""
    if not isinstance(x, dict) or depth > 12:
        return False
    t = x.get("nodeType")
    if t in ("Block", "UncheckedBlock"):
        st = [s for s in (x.get("statements") or []) if isinstance(s, dict)]
        return bool(st) and _always_revert(st[-1], depth + 1)
    if _exit_kind(x) == "revert":
        return True
    if t == "IfStatement":
        return x.get("falseBody") is not None and _always_revert(x.get("trueBody"), depth + 1) \
            and _always_revert(x.get("falseBody"), depth + 1)
    if t == "InlineAssembly":
        st = ((x.get("AST") or {}).get("statements")) or []
        last = st[-1] if st else {}
        ex = (last.get("expression") or {}) if last.get("nodeType") == "YulExpressionStatement" else {}
        return ex.get("nodeType") == "YulFunctionCall" and (ex.get("functionName") or {}).get("name") == "revert"
    return False


def _struct_field(ast, call, member):
    """struct 생성식 `S({a: x, b: y})`·`S(x, y)` 에서 멤버의 인자 식 | None."""
    args = call.get("arguments") or []
    names = call.get("names") or []
    if names:
        return args[names.index(member)] if member in names else None
    sd = ast.nodes.get((call.get("expression") or {}).get("referencedDeclaration"))
    mems = [m.get("name") for m in (sd or {}).get("members") or []]
    return args[mems.index(member)] if member in mems and mems.index(member) < len(args) else None


def _raw(n):
    """식의 원문 꼴(엔진 IReturn 키와 같은 호출 지점 원문 — 지역 이름도 그대로, 공백 없음). 모르는 꼴은 '?'."""
    if not isinstance(n, dict):
        return "?"
    t = n.get("nodeType")
    if t == "TupleExpression" and len(n.get("components") or []) == 1:
        return "(%s)" % _raw(n["components"][0])
    if t == "Identifier":
        return n.get("name") or "?"
    if t == "MemberAccess":
        return "%s.%s" % (_raw(n.get("expression")), n.get("memberName"))
    if t == "IndexAccess":
        return "%s[%s]" % (_raw(n.get("baseExpression")), _raw(n.get("indexExpression")))
    if t == "Literal":
        return str(n.get("value"))
    if t == "BinaryOperation":
        return "%s%s%s" % (_raw(n.get("leftExpression")), n.get("operator"), _raw(n.get("rightExpression")))
    if t == "FunctionCall":
        e = n.get("expression") or {}
        if n.get("kind") == "typeConversion":
            nm = _conv_name(e) or "?"                    # (d2-b.17, I-157) `payable(x)` 는 엔진처럼 payable(예전엔 address(x) 로 적혀 엔진 키와 어긋남)
            return "%s(%s)" % (nm, ",".join(_raw(a) for a in n.get("arguments") or []))
        return "%s(%s)" % (_raw(e), ",".join(_raw(a) for a in n.get("arguments") or []))
    return "?"


def _names(n, subst, ast):
    """식이 쓰는 이름(Identifier 이름). callee 파라미터는 호출 쪽 인자의 이름도 더한다(반복이 호출 쪽에 있을 수 있다)."""
    out = set()
    stack = [(n, subst)]
    while stack:
        x, s = stack.pop()
        if isinstance(x, dict):
            if x.get("nodeType") == "Identifier":
                out.add(x.get("name"))
                d = ast.nodes.get(x.get("referencedDeclaration"))
                if d is not None and d["id"] in s:
                    stack.append(s[d["id"]])
            for v in x.values():
                if isinstance(v, (dict, list)):
                    stack.append((v, s))
        elif isinstance(x, list):
            stack.extend((v, s) for v in x)
    return out


def _loop_written(loop):
    """반복 문장 안에서 쓰이는(대입·증감·선언) 이름의 뿌리 — 반복마다 값이 바뀔 수 있는 이름(이름 수준 과대 근사)."""
    out = set()

    def root(x):
        while isinstance(x, dict) and x.get("nodeType") in ("MemberAccess", "IndexAccess", "TupleExpression"):
            if x.get("nodeType") == "TupleExpression":
                for c in x.get("components") or []:
                    root(c)
                return
            x = x.get("expression") if x.get("nodeType") == "MemberAccess" else x.get("baseExpression")
        if isinstance(x, dict) and x.get("nodeType") == "Identifier":
            out.add(x.get("name"))

    stack = [loop]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            t = x.get("nodeType")
            if t == "Assignment":
                root(x.get("leftHandSide"))
            elif t == "UnaryOperation" and x.get("operator") in ("++", "--"):
                root(x.get("subExpression"))
            elif t == "VariableDeclaration":
                out.add(x.get("name"))
            for v in x.values():
                if isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(x, list):
            stack.extend(x)
    return out


def function_walk(ast: Ast, definition_id: str, rel_of_target: dict, engine_sites=None):
    """케이스 definition_id(`…|<원본 경로>|<컨트랙트>|start:len:idx`) → Walk. rel_of_target = 원본 경로 → 정규화 상대 경로."""
    parts = definition_id.split("|")
    path, contract, loc = parts[-3], parts[-2], parts[-1]
    st, ln, _idx = (int(x) for x in loc.split(":"))
    rel = rel_of_target.get(path)
    fd = ast.find_function(rel, st, ln) if rel else None
    if fd is None:
        return None
    tc = next((c for c in ast.contracts.get(contract, []) if ast.src_file.get(int(c["src"].split(":")[-1])) == rel),
              (ast.contracts.get(contract) or [None])[0])
    if tc is None:
        return None
    return Walk(ast, fd, tc, engine_sites=engine_sites)


# ── constant 상태변수 값 (2026-12-10, DECISIONS 27-15 경계 — 엔진 평가값 MC._constants 를 대신한다) ─────────────────────────────
# 값 = solc AST 의 초기식을 Solidity·EVM 규칙대로 계산한 것: 리터럴(`int_const`·bool·주소·문자열·hex), 다른 constant 참조, 형변환
# (address·uintN·intN·bytesN·bytes·string), 정수 이항·단항 연산(타입 폭으로 자름), `type(T).max/min`, `keccak256(문자열·bytes 상수 |
# abi.encodePacked(문자열·bytes·bytesN 상수…))`. 그 밖의 식(함수 호출 결과·immutable·환경값)은 값이 없다(키로 풀지 않는다).

def _int_bits(ts):
    m = re.fullmatch(r"(u?)int(\d*)", ts or "")
    if not m:
        return None
    return (m.group(1) == "", int(m.group(2) or 256))


def _wrap(v, signed, bits):
    v %= 1 << bits
    return v - (1 << bits) if signed and v >= 1 << (bits - 1) else v


def _bytesn(ts):
    m = re.fullmatch(r"bytes(\d+)", ts or "")
    return int(m.group(1)) if m else None


_BIN = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
        "/": lambda a, b: None if b == 0 else (abs(a) // abs(b)) * (1 if (a >= 0) == (b >= 0) else -1),
        "%": lambda a, b: None if b == 0 else (abs(a) % abs(b)) * (1 if a >= 0 else -1),
        "**": lambda a, b: a ** b if 0 <= b <= 4096 else None, "<<": lambda a, b: a << b if 0 <= b <= 4096 else None,
        ">>": lambda a, b: a >> b if b >= 0 else None, "&": lambda a, b: a & b, "|": lambda a, b: a | b, "^": lambda a, b: a ^ b}


_SUBDENOM = {None: 1, "wei": 1, "gwei": 10 ** 9, "szabo": 10 ** 12, "finney": 10 ** 15, "ether": 10 ** 18,
             "seconds": 1, "minutes": 60, "hours": 3600, "days": 86400, "weeks": 604800, "years": 31536000}


def _number_literal(v, sub=None):
    """숫자 리터럴 글(`1e36`·`0x…`·`1_000`·`2.5e3`·단위) → 정수. 정수가 아니면 None."""
    from fractions import Fraction
    v = (v or "").replace("_", "")
    if sub not in _SUBDENOM:
        return None
    try:
        if v.lower().startswith("0x"):
            x = Fraction(int(v, 16))
        else:
            m = re.fullmatch(r"(\d*\.?\d*)(?:[eE](-?\d+))?", v)
            if not m or not m.group(1).strip("."):
                return None
            x = Fraction(m.group(1)) * Fraction(10) ** int(m.group(2) or 0)
    except (ValueError, ZeroDivisionError):
        return None
    x *= _SUBDENOM[sub]
    return int(x) if x.denominator == 1 else None


def const_value(ast: Ast, n, depth=0):
    """constant 초기식 → ('int', n) | ('addr', n) | ('bool', b) | ('bytes', bytes, N) | ('dyn', bytes)(string·bytes) | None."""
    if not isinstance(n, dict) or depth > 32:
        return None
    t, ts = n.get("nodeType"), _type_string(n)
    m = re.fullmatch(r"int_const (-?\d+)", ts)
    if m:
        return "int", int(m.group(1))
    if t == "TupleExpression" and len(n.get("components") or []) == 1:
        return const_value(ast, n["components"][0], depth + 1)
    if t == "Literal":
        k = n.get("kind")
        if k == "bool":
            return "bool", n.get("value") == "true"
        v = str(n.get("value") or "")
        if ts.startswith("address") and re.fullmatch(r"0x[0-9a-fA-F]{40}", v):
            return "addr", int(v, 16)
        if k in ("string", "hexString", "unicodeString") and n.get("hexValue") is not None:
            return "dyn", bytes.fromhex(n["hexValue"])
        if k == "number":
            x = _number_literal(v, n.get("subdenomination"))
            return None if x is None else ("int", x)      # solc 는 긴 int_const 를 typeString 에서 줄여 적는다(`1e36`, 64 자리 hex)
        return None
    if t in ("Identifier", "MemberAccess") and (t == "Identifier" or n.get("referencedDeclaration") is not None):
        # (baseline B-2026-12-15-513) 멤버 접근으로 가리킨 constant(`L.LIMIT`)도 같은 규칙 — 예전엔 Identifier 만 따라갔다
        d = ast.nodes.get(n.get("referencedDeclaration"))
        if d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("constant") and d.get("value"):
            return _cast_to(const_value(ast, d["value"], depth + 1), _type_string(d))
        if t == "Identifier":
            return None
    if t == "MemberAccess" and n.get("memberName") in ("max", "min"):
        e = n.get("expression") or {}
        if e.get("nodeType") == "FunctionCall" and (e.get("expression") or {}).get("name") == "type":
            a = (e.get("arguments") or [{}])[0]
            ib = _int_bits(((a.get("typeName") or {}).get("name")) if a.get("nodeType") == "ElementaryTypeNameExpression" else None)
            if ib:
                s, b = ib
                return "int", ((1 << (b - 1)) - 1 if s else (1 << b) - 1) if n["memberName"] == "max" else (-(1 << (b - 1)) if s else 0)
        return None
    exact = ts.startswith("int_const")                    # 상수식(줄여 적힌 int_const) — 폭 없이 정확히 계산
    if t == "UnaryOperation" and n.get("operator") in ("-", "~"):
        c = const_value(ast, n.get("subExpression"), depth + 1)
        ib = _int_bits(ts)
        if c is None or c[0] != "int" or (ib is None and not exact):
            return None
        v = -c[1] if n["operator"] == "-" else ~c[1]
        return "int", (v if exact else _wrap(v, *ib))
    if t == "BinaryOperation" and n.get("operator") in _BIN:
        a, b = const_value(ast, n.get("leftExpression"), depth + 1), const_value(ast, n.get("rightExpression"), depth + 1)
        ib = _int_bits(ts)
        if a is None or b is None or a[0] != "int" or b[0] != "int" or (ib is None and not exact):
            return None
        if exact and n["operator"] == "/":
            return None if b[1] == 0 or a[1] % b[1] else ("int", a[1] // b[1])   # 유리수 상수(나누어떨어지지 않음)는 다루지 않는다
        v = _BIN[n["operator"]](a[1], b[1])
        return None if v is None else ("int", (v if exact else _wrap(v, *ib)))
    if t == "FunctionCall":
        args = n.get("arguments") or []
        if n.get("kind") == "typeConversion" and len(args) == 1:
            return _cast_to(const_value(ast, args[0], depth + 1), ts)
        fe = n.get("expression") or {}
        if n.get("kind") == "functionCall" and fe.get("nodeType") == "Identifier" and fe.get("name") == "keccak256" and len(args) == 1:
            data = _packed(ast, args[0], depth + 1)
            if data is None:
                return None
            from Utils.Keccak import keccak256
            return "bytes", keccak256(data), 32
    return None


def _packed(ast, n, depth):
    """keccak256 인자 → 바이트: 문자열·bytes 상수, 또는 abi.encodePacked(문자열·bytes·bytesN 상수…)."""
    fe = n.get("expression") or {}
    if n.get("nodeType") == "FunctionCall" and fe.get("nodeType") == "MemberAccess" and fe.get("memberName") == "encodePacked" \
            and (fe.get("expression") or {}).get("name") == "abi":
        out = b""
        for a in n.get("arguments") or []:
            c = const_value(ast, a, depth + 1)
            if c is None or c[0] not in ("dyn", "bytes"):
                return None
            out += c[1]
        return out
    c = const_value(ast, n, depth)
    return c[1] if c is not None and c[0] in ("dyn", "bytes") else None


def _cast_to(c, ts):
    """상수 c 를 선언·형변환 타입 ts 로 — Solidity 형변환 규칙(정수 폭 자르기, bytesN 오른쪽 채움·자르기, 정수 ↔ 같은 폭 bytesN)."""
    if c is None:
        return None
    ts = (ts or "").replace("address payable", "address")
    if ts.startswith("address") or ts.startswith("contract ") or ts.startswith("interface "):
        if c[0] in ("int", "addr"):
            return "addr", c[1] % (1 << 160)
        if c[0] == "bytes" and c[2] == 20:
            return "addr", int.from_bytes(c[1], "big")
        return None
    ib = _int_bits(ts)
    if ib:
        if c[0] in ("int", "addr"):
            return "int", _wrap(c[1], *ib)
        if c[0] == "bool":
            return None
        if c[0] == "bytes":
            return "int", _wrap(int.from_bytes(c[1], "big"), *ib)
        return None
    nb = _bytesn(ts)
    if nb:
        if c[0] == "bytes":
            return "bytes", (c[1] + b"\0" * nb)[:nb], nb
        if c[0] == "dyn" and len(c[1]) <= nb:
            return "bytes", c[1].ljust(nb, b"\0"), nb       # 문자열·hex 리터럴 → bytesN (오른쪽 0)
        if c[0] == "int" and c[1] >= 0:
            return "bytes", (c[1] % (1 << (8 * nb))).to_bytes(nb, "big"), nb
        return None
    if ts in ("string", "bytes", "string memory", "bytes memory", "literal_string") or ts.startswith("literal_string"):
        return ("dyn", c[1]) if c[0] == "dyn" else None
    if ts == "bool":
        return c if c[0] == "bool" else None
    return c


def fixed_immutables(ast: Ast, contract: dict) -> list:
    """(2026-12-13, LOG_impl I-75 — 생성자 건너뛰기) 배포 계약(상속 선형화, 파생 쪽 우선)의 immutable 중 값이 소스로 정해지는 것:
    선언 초기식이 있고 다시 대입하지 않으며 (가) 상수식이면 `const_expr`(값 = contract_constants 와 같은 계산 — 엔진은 constant 로 고정, 입력 칸 아님),
    (나) `address(this)` 이면 `self`(값 = 배포 주소 — 엔진은 상수식이 아니라 입력 칸으로 둔다).
    반환 [{name, declared_in, type, init, value}]. 생성자에서 대입하는 immutable 은 값이 배포 인자에 달려 여기 들지 않는다(읽으면 입력 칸)."""
    consts = contract_constants(ast, contract)
    assigned = {(x.get("leftHandSide") or {}).get("referencedDeclaration") for x in ast.nodes.values()
                if x.get("nodeType") == "Assignment"}
    for x in ast.nodes.values():                     # 튜플 대입 `(a, b) = …` 의 왼쪽도 대입이다
        if x.get("nodeType") == "Assignment" and (x.get("leftHandSide") or {}).get("nodeType") == "TupleExpression":
            assigned |= {(c or {}).get("referencedDeclaration") for c in x["leftHandSide"].get("components") or []}
    out, seen = [], set()
    for cid in contract.get("linearizedBaseContracts") or [contract["id"]]:
        c = ast.nodes.get(cid) or {}
        for d in c.get("nodes") or []:
            if d.get("nodeType") != "VariableDeclaration" or d.get("mutability") != "immutable" or d["name"] in seen:
                continue
            seen.add(d["name"])
            v = d.get("value")
            if v is None or d["id"] in assigned:
                continue
            row = {"name": d["name"], "declared_in": c.get("name"), "type": _type_string(d)}
            if (v.get("nodeType") == "FunctionCall" and v.get("kind") == "typeConversion" and v.get("arguments")
                    and v["arguments"][0].get("nodeType") == "Identifier" and v["arguments"][0].get("name") == "this"):
                out.append({**row, "init": "self", "value": "self"})
            elif d["name"] in consts:
                out.append({**row, "init": "const_expr", "value": consts[d["name"]]})
    return out


def contract_constants(ast: Ast, contract: dict) -> dict:
    """타깃 컨트랙트(상속 선형화, 파생 쪽 우선)의 constant 상태변수 → Builder `constants` 형식:
    정수·enum → int, 주소 → int(160 비트 값), bytesN → "0x…"(2N 자리), 문자열·bytes → JSON 문자열 `"…"`(mapping(string⇒…) 키용).
    bool → "true"·"false". 선언에서 값을 받고 다시 대입하지 않는 immutable 도 넣는다. 값을 못 정한 식은 넣지 않는다."""
    import json
    out = {}
    assigned = {(x.get("leftHandSide") or {}).get("referencedDeclaration") for x in ast.nodes.values()
                if x.get("nodeType") == "Assignment"}
    for cid in contract.get("linearizedBaseContracts") or [contract["id"]]:
        c = ast.nodes.get(cid)
        for d in (c or {}).get("nodes") or []:
            if d.get("nodeType") != "VariableDeclaration" or d["name"] in out or not d.get("value"):
                continue
            # constant, 또는 선언에서 값을 받고 생성자에서 다시 대입하지 않는 immutable(값이 코드로 정해진다)
            if not (d.get("constant") or (d.get("mutability") == "immutable" and d["id"] not in assigned)):
                continue
            v = _cast_to(const_value(ast, d["value"]), _type_string(d))
            if v is None:
                continue
            if v[0] == "bool":
                out[d["name"]] = "true" if v[1] else "false"
            elif v[0] in ("int", "addr"):
                out[d["name"]] = v[1]
            elif v[0] == "bytes":
                out[d["name"]] = "0x" + v[1].hex()
            elif v[0] == "dyn":
                try:
                    s = v[1].decode("utf-8")
                except UnicodeDecodeError:
                    continue
                if "[" not in s and "]" not in s:
                    out[d["name"]] = json.dumps(s, ensure_ascii=False)
    return out
