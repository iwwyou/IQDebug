"""엔진 쪽 문장 처리 — 함수 CFG 위로 이름 맥락 Γ(Analyzer/StartNames)를 흘린다 (v23, evaluation/SLOT_START_NAME_DESIGN.md 2·8–11 절).

StartNames 는 값 영역(시작 식들의 모음)과 고정점만 맡는다. 이 파일은 그 위의 문장·식 처리다:
  · 식의 값 Val(e) = 시작 식 글들의 모음(★ 포함). 원소마다 계산하고, 크면 ★ 로 접는다.
  · 자리 Name(e) = (뿌리, 접근자, …) 경로. 열쇠는 Val(index) 가 시작 식 하나면 그 글, 아니면 ANY.
  · 읽기마다 그때의 Γ 를 남긴다(ctx.reads[(id(ctx.cur_node), id(식))]) — 칸 도출(engine_api)이 "입력인가(자기 시작 값이 모음에 있나)"·"이름" 을 묻는다.
  · 내부 호출은 본문으로 들어간다(부른 곳의 Γ 마다 따로, 같으면 한 번). 재귀·본문 없음·함수 변수·Yul 함수에는 들어가지 않고 ★ 를 더한다.
  · modifier 는 `_` 자리에서 안쪽(다음 modifier 또는 본문)을 지나간다.

뿌리 이름:
  · 상태변수·대상 함수의 파라미터 = 그 이름 그대로(시작 이름).
  · 그 밖의 지역 이름(대상의 지역, callee·modifier 의 파라미터·지역, 이름 있는 반환) = `\x03<문맥 번호>:<이름>`. 지역은 늘 선언(또는 묶기)
    에서 먼저 쓰이므로 Γ 에 없는 지역을 읽는 일은 없다. 혹시 글에 지역 표시가 남으면 시작 식이 아니므로 ★ 로 바꾼다.
  · storage 참조(지역 포인터, callee 의 storage 파라미터)는 Γ.ptr[뿌리] = 가리킬 수 있는 경로들 | TOP.
  · memory 참조(struct·배열)는 자기 뿌리를 갖고, Γ.ptr["&"+뿌리] = 같은 객체일 수 있는 다른 뿌리들 | TOP(모름).
    쓴 경로는 강하게, 별칭 경로는 Val 을 더하는 약한 쓰기(설계 2-7).

부르는 쪽(engine_api)이 넘기는 것(hooks — 해석기와 같은 규칙을 쓰려고 칸 도출의 함수를 그대로 받는다):
  callees(call, fn) -> [(callee FunctionCFG, 받는 쪽 식|None)]   본문 있는 내부 후보(타입 맞춤까지)
  mods(fn) -> [(modifier FunctionCFG, [인자 식])]
  is_state(name) -> bool                                      대상 컨트랙트의 (constant 아닌) 상태변수
  ref_kind(fn, name) -> "storage" | "memory" | None             파라미터·반환·지역의 참조 종류
  decl_ref_kind(type_obj) -> 같은 것                             선언 문장의 타입
  default(type_obj) -> 기본값 글 | None                           값 타입의 0 값(`0`, `false`, `address(0)`)
  locals(fn) -> set                                             선언된 지역 이름
  is_view(callee) -> bool
  iface(recv_expr, fn) -> 인터페이스 이름 | None                    외부 조회의 받는 쪽(본문 없는 interface)
  type_names -> set                                             형변환으로 쓰이는 이름(interface·contract·enum)
  struct_fields(name) -> [필드] | None                           구조체 생성 식의 필드 차례
"""
from __future__ import annotations

import contextlib
import itertools
import re

from Domain.IR import Expression
from Analyzer import IrWalk
from Analyzer.StartNames import Gamma, ANY, STAR, TOP, MAX_SET, single, ptext, run as _run
from Analyzer.StartNames import PROV, note as _note, note_self as _note_self, prov_get as _prov_get
from Analyzer.StartNames import TOUCH as _TOUCH
from Utils import ConstFold as _CF
import collections as _collections

SPREAD = "\x1fSP:"        # (P3) memory 뿌리기(별칭 TOP 쓰기·Yul)가 닿은 뿌리의 표시 — TOUCH 모음에 "표시+뿌리" 로 함께 적는다
P2 = True                 # (v23 결함 P2) memo 열쇠의 상태 부분을 callee 의 상태 발자국 F 로 좁힌다 — 시험이 끈 판과 견줄 때만 False

LOCAL = "\x03"            # 지역 뿌리 앞에 붙인다(`\x03<문맥>:<이름>`). Solidity 글에 나오지 않는 글자 — `~`(비트 부정)와 겹치면 안 된다
SHADOW = "\x00"             # 대상 파라미터에 가려진 상태변수의 뿌리 앞에 붙인다(글로 낼 때 뗀다)
LOOPK = "\x01"
LOOPH = "\x02"             # 반복 변수 자리표시자 열쇠 앞에 붙인다(27-18 §2 — loopIndex, 글로 낼 때 뗀다)
SITE_TOK = "\x05"          # (이어서 187) view 조회 결과의 자리표시 글 앞뒤 — 칸 이름이 정해지면 site_names 로 바꾼다(글로 내지 않는다)
# (설계 2 절 9, A7 — 이어서 103) Yul builtin 의 Γ 효과: 상태 전체 ★ 는 storage 를 쓰거나 남의 코드를 이 storage 로 돌리는 것만,
#   memory 를 쓰는 것(반환 데이터를 memory 에 쓰는 호출 포함)은 memory 뿌리마다 ★ 를 약하게. 보통의 call·staticcall·create 는 상태를
#   바꾸지 않는다(DECISIONS C-3). 식 갈래(ex)와 문장 갈래(yul)가 같은 규칙(_yul_builtin_effect)을 쓴다.
_YUL_STATE_OPS = frozenset({"sstore", "tstore", "delegatecall", "callcode"})
_YUL_MEM_OPS = frozenset({"mstore", "mstore8", "calldatacopy", "returndatacopy", "codecopy", "extcodecopy", "mcopy",
                          "call", "staticcall", "delegatecall", "callcode"})
STARV = frozenset({STAR})
RETR = "\x1cret"         # ((라) 2026-12-24) callee 문맥의 숨은 반환 뿌리 이름(LOCAL 번호:RETR+자리) — 돌려준 memory 객체를 나갈 때까지 들고 간다


class MemRet:
    """((라)) callee 가 돌려준 memory 객체 하나 — ents: ((뿌리 뒤 꼬리, 모음), …)(뿌리 자신은 꼬리 ()), weak: {(꼬리, 모음)},
    alias: 부르는 쪽에 남는 뿌리들(같은 객체일 수 있음) | TOP(모름 — ★)."""
    __slots__ = ("ents", "weak", "alias")

    def __init__(self, ents, weak, alias):
        self.ents, self.weak, self.alias = ents, weak, alias
# (v23 IReturn, 설계 3 절 4 — 검증 2026-12-23) 호출 지점 번호. 실행은 pickle 사본·합성 modifier(pickle 복제) 위에서 돌아 식 id 를 못 쓰므로
#   칸 도출 때 노드·호출식·callee 에 번호 속성을 붙인다(pickle 이 속성을 옮긴다). 번호는 칸 도출마다 새로 매기고 다시 쓰지 않는다(전역 증가) —
#   이번 도출이 지나가지 않은 식에 남은 옛 번호는 표에 없으므로 실행이 명시적 오류로 멈춘다.
_STAMP = itertools.count(1)
SITE_ATTR, NODE_ATTR, FN_ATTR = "_iq_site", "_iq_node", "_iq_fn"
_TYPE_WORD = __import__("re").compile(r"(?:u?int\d*|address|bool|string|bytes\d*|byte|payable)")
_BUILTIN_CALLS = {"keccak256", "sha256", "ripemd160", "ecrecover", "addmod", "mulmod", "gasleft", "blockhash", "blobhash",
                  "require", "assert", "revert", "selfdestruct", "suicide", "sha3"}
_LOWLEVEL = {"call", "staticcall", "delegatecall", "callcode", "transfer", "send"}
_GLOBAL_ROOTS = {"msg", "block", "tx", "abi", "this", "super", "now"}


def _spread_mark(r):
    """(P3, 검증 52 절) memory 뿌리기가 뿌리 r 에 닿았다는 표시를 걷고 있는 문맥들의 TOUCH 모음에 적는다 — 그물이 설계된 꼴(mem_top)과
    구멍(mem·mem_exit)을 가른다."""
    for s in _TOUCH.get() or ():
        s.add(SPREAD + r)


def _yul_builtin_effect(op, g):
    """(A7) Yul builtin op 하나의 Γ 효과 — 바뀌면 새 Γ, 아니면 g 그대로."""
    if op not in _YUL_STATE_OPS and op not in _YUL_MEM_OPS:
        return g
    g = g.copy()
    if op in _YUL_STATE_OPS:
        g.havoc_all_state()
    if op in _YUL_MEM_OPS:
        for k in list(g.ptr):
            if k.startswith("&"):
                _spread_mark(k[1:])
                g.weak_write((k[1:],), STARV)
    return g


class StartFlowError(Exception):
    pass


class PtrVal:
    """storage 참조 값(돌려준 `qm[k]`, 이름 있는 storage 반환) — 가리킬 수 있는 경로들 | TOP. 값 모음과 섞지 않는다."""
    __slots__ = ("paths", "why")

    def __init__(self, paths, why=None):
        self.paths = paths
        self.why = why if paths is TOP else None     # (감사 §8-6) TOP 인 까닭 — yul_slot·skipped_call·spurious_binding·…

    def __eq__(self, o):
        return isinstance(o, PtrVal) and self.paths == o.paths

    def __hash__(self):
        return hash(("ptr", self.paths if self.paths is TOP else tuple(sorted(self.paths))))

    @staticmethod
    def union(xs):
        if any(x.paths is TOP for x in xs):
            return PtrVal(TOP, next((x.why for x in xs if x.paths is TOP and x.why), None))
        return PtrVal(frozenset().union(*[x.paths for x in xs]))


def _clean(v):
    """시작 식이 아닌 글(지역 뿌리 LOCAL…, 열쇠를 모르는 `[?]`)을 ★ 로. ⊤(앞 판 정책)도 ★."""
    if v is TOP:
        return STARV
    out = set()
    for t in v:
        if t == STAR or LOCAL in t or f"[{ANY}]" in t:
            out.add(STAR)
        else:
            out.add(t)
    return frozenset(out)


def _combine(vals, mk, access=False):
    """원소마다 글을 만든다. 하나라도 ★ 면 ★. 모음이 MAX_SET 을 넘으면 {★}(자기 시작 값이 없는 식이다).
    (v23 출처, StartNames.note) 만든 글의 출처 = 원소 출처의 합. access = 원소 하나에 멤버 접근을 붙이는 조합 — 원소가 IReturn 칸 이름
    그 자체면 결과도 칸 이름(`tA.rd(a).idx`)."""
    n = 1
    for v in vals:
        n *= max(1, len(v))
    if n > MAX_SET * MAX_SET:
        return STARV
    out = set()
    for combo in itertools.product(*vals):
        if STAR in combo:
            out.add(STAR)
            continue
        r = mk(combo)
        _note(r, combo, access_src=combo[0] if access and len(combo) == 1 else None)
        out.add(r)
    return frozenset(out) if len(out) <= MAX_SET else STARV


_CF_OPS = ("+", "-", "*", "/", "%", "**", "&", "|", "^", "<<", ">>")


def _is_lit(x):
    """(상수식 접기) 소스에서 리터럴인 식(괄호·파서가 만든 음수 `-N` 포함) — 두 피연산자가 모두 이것이면 solc int_const 규칙."""
    x = _unparen(x) if isinstance(x, Expression) else x
    if not isinstance(x, Expression):
        return False
    if getattr(x, "literal", None) is not None:
        return True
    return getattr(x, "operator", None) == "-" and getattr(x, "left", None) is None \
        and getattr(getattr(x, "expression", None), "literal", None) is not None


def _has_int(v):
    return any(_CF.int_value(t) is not None for t in v)


def _unary_text(op, x):
    """단항 연산의 글 — 칸 도출(lab)과 같은 괄호 규칙(`--x` 가 되지 않게 같은 연산자가 앞이면 한 겹 더)."""
    return f"{op}{IrWalk.atom(x, IrWalk.UNARY + 1 if x[:1] == op else IrWalk.UNARY)}"


def _ternary(c, a, b):
    """삼항식의 값: 조건·두 갈래가 모두 시작 식 하나면 그 글(`c ? a : b` — 시작 이름과 상수만으로 적은 식), 아니면 두 갈래의 합집합."""
    if all(single(v) is not None for v in (c, a, b)):
        cc, aa, bb = single(c), single(a), single(b)
        r = f"{IrWalk.operand(cc, '?', False)} ? {IrWalk.operand(aa, '?', True)} : {IrWalk.operand(bb, ':', True)}"
        _note(r, (cc, aa, bb))
        return frozenset({r})
    u = a | b
    return u if len(u) <= MAX_SET else STARV


_WRAP = "TypeWrapUnwrapContext"      # UDVT 의 `P.wrap(x)`·`P.unwrap(p)` — visitor 가 identifier=P(타입 이름)를 싣는다. 식별자가 아니다


def _is_ident(e):
    return getattr(e, "identifier", None) is not None and getattr(e, "context", None) != _WRAP


def _wrap_arg(e):
    """UDVT wrap·unwrap 식이면 그 인자(하나), 아니면 None — 값을 바꾸지 않는 형변환(설계 13 절)."""
    if getattr(e, "context", None) != _WRAP:
        return None
    a = list(getattr(e, "arguments", None) or [])
    return a[0] if len(a) == 1 else None


def _base(e):
    b = getattr(e, "base", None)
    return b if b is not None else getattr(e, "expression", None)


def _is_member(e):
    return getattr(e, "member", None) is not None and _base(e) is not None


def _is_index(e):
    return getattr(e, "base", None) is not None and getattr(e, "index", None) is not None


def _unparen(e):
    while getattr(e, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext") \
            and len(getattr(e, "elements", None) or []) == 1 and getattr(e, "base", None) is None:
        e = e.elements[0]
    return e


def _is_yul(x):
    return str(getattr(x, "context", "") or "").startswith("Yul")


class Ctx:
    """함수(또는 modifier) 하나를 어떤 들어갈 때의 Γ 로 지나간 문맥."""

    @property
    def mods(self):
        return [self.modmap[k] for k in sorted(self.modmap)]
    _ids = itertools.count(1)

    # (이어서 167, 검증 §135) 지나가는 노드를 바꾸면(노드를 한 번 지나기 시작하면) 세대가 바뀐다 — 남긴 값(memo)은 같은 세대 안에서만 쓴다
    @property
    def cur_node(self):
        return self._cur_node

    @cur_node.setter
    def cur_node(self, n):
        self._cur_node = n
        self.gen += 1

    def __init__(self, fn, kind, ext=None):
        self.fn, self.kind, self.ext = fn, kind, ext
        self.tag = next(Ctx._ids)
        self.chain = ()                # (이어서 189) 대상에서 이 문맥까지 거친 내부 호출 자리 (노드, 호출식, callee) 의 차례 — 칸 표의 사슬과 같다(객체)
        # (이어서 167, 검증 §135) 읽기와 열쇠의 이름은 그것을 읽은 때의 Γ 로. (id(노드), id(식)) -> (세대, 값, 다시 셀 때의 Γ | None, 읽기를 적었나).
        #   val 이 셈한 부분식과 ex 가 실행한 쓰기 식의 값을 남긴다. 같은 세대(노드를 한 번 지나는 동안)에 다시 오면 다시 셈하지 않아 쓰기·호출 뒤의 Γ 로
        #   이름을 덮지 않는다. 걸음이 끝나면 done — 끝에서 다시 구하는 자리(places·_v23_cond)는 마지막 걸음의 값을 쓴다.
        self.gen = 0
        self.done = False
        self.memo: dict = {}
        self.reads: dict = {}          # (id(노드), id(읽는 식)) -> (식, 읽기 직전의 Γ)
        self.before: dict = {}         # (id(노드), 문장 차례) -> 문장 직전의 Γ
        self.calls: dict = {}          # (id(노드), id(호출식), id(callee)) -> Ctx
        self.modmap: dict = {}         # modifier 자리(바깥부터 0) -> 문맥
        self.ret_at: dict = {}         # (id(노드), 차례) -> 돌려준 값(튜플)
        self.ret = None                # 모든 나가는 길의 값(튜플, 원소마다 모음)
        self.exit = None               # 나갈 때의 Γ
        self.locs = set()              # 이 문맥의 지역 이름(뿌리 LOCAL + `tag:이름`)
        self.callval: dict = {}        # (id(노드), id(호출식)) -> 그 호출의 값(그 노드에서 마지막으로 지나간 때) — 열쇠·인자 안의 호출을 val 이 읽는다
        self.globals_read: set = set()  # 경로가 아닌 전역 읽기(`address(this).balance`)
        self.writes: dict = {}         # (id(노드), id(쓰는 자리 식)) -> (식, 쓰기 직전의 Γ) — 동적 배열을 지나는 쓰기는 길이를 읽는다(설계 12 절 4 (다))
        self.lens: dict = {}           # (id(노드), id(push·pop 의 배열 식)) -> (식, 직전의 Γ) — 길이 읽기
        self.cur_node = None           # 지금 지나가는 노드(반복 변수 판정)
        self.at_node: dict = {}        # (id(노드), id(읽는·쓰는 식)) -> 그때의 노드 — 끝에서 자리를 다시 구할 때 같은 반복 판정을 쓴다
        self.at_sh: dict = {}          # (id(노드), id(읽는·쓰는 식)) -> 그때의 블록 범위(cur_sh)
        self.node_in: dict = {}        # id(노드) -> 노드에 들어올 때의 Γ(반복 머리의 끝 값을 읽는다)
        self.loops: dict = {}          # 반복 변수 이름 -> {var, init, step, op, bound} | None(머리가 문맥마다 다름)
        # 블록 범위(D2-24) — 다른 이름을 가리는 지역 선언만 범위가 이름 풀기를 바꾼다. 범위는 길과 무관하므로 Γ 가 아니라 문맥에 둔다.
        self.plain_locs = set()        # 가리지 않는 선언·파라미터·반환 이름 — 늘 지역
        self.cur_sh = ()               # 지금 살아 있는 가리는 지역 ((이름, 뿌리), …) — 안쪽이 뒤
        # (2026-12-23, 검증 — 받는 쪽 지역의 타입) 지금 보이는 지역 선언 ((이름, id(선언 문장)), …) — 가리든 아니든 모든 선언. cur_sh 와 같은
        #   장치(나가는 값·블록 기준·반복 머리의 뒤 간선 제외)로 흘린다. 타입 판정 훅(iface·type_of·zero_text)이 그 자리에서 보이는 선언의 타입을 쓴다.
        self.cur_dt = ()
        self.dt_out: dict = {}
        self.dt_anchor: dict = {}
        self.at_dt: dict = {}
        self.ireturn_iface: dict = {}  # (id(노드), id(호출식)) -> 그 지점의 interface 이름(칸 메타 — 옛 스캔 대신)
        self.sh_out: dict = {}         # id(노드) -> 노드를 나갈 때의 cur_sh
        self.sh_anchor: dict = {}      # id(블록 닫기 기준 노드) -> 그 블록을 나갈 때 남길 cur_sh
        # (칸 덮기 감사 §8 — SLOT_COVERAGE_DEFINITION 8-3·8-6) 감사가 분류에 쓰는 기록. 칸 모으기에는 쓰지 않는다.
        self.locuse: dict = {}         # (id(노드), id(식)) -> 식 — 위치로만 쓰인 식(storage 인자·포인터 초기화·다시 묶기·앞부분)
        self.callwhy: dict = {}        # (id(노드), id(호출식)) -> 들어가지 않은 까닭("skipped_call")
        self.top_why: dict = {}        # storage 참조 뿌리 -> 그 참조가 TOP 인 까닭(yul_slot·skipped_call·spurious_binding·uninit·unassigned_return)
        # (v23 IReturn) 외부 interface 조회 지점: (id(노드), id(호출식)) -> (노드, 호출식, 받는 쪽 값, 인자 값들, 함수 이름) — 마지막으로 지나간 때
        self.ireturn: dict = {}
        # (통째 고침, IRETURN_WHOLE_DESIGN 2.1) view interface 조회의 받는 쪽·인자 안의 효과 없는 부분식은 읽기로 세지 않는다 — 깊이가 0 보다 크면
        #   읽기를 reads 가 아니라 iruse 에 남긴다(감사 kind ireturn_operand). ir_site = 지금 셈하는 조회 지점 열쇠. 안쪽 view 조회는 arg_only.
        self.ir_depth = 0
        self.ir_site = None
        self.iruse: dict = {}          # (id(노드), id(읽는 식)) -> (식, 읽기 직전의 Γ, 조회 지점 열쇠)
        self.ir_globals: dict = {}     # 전역 이름 -> 조회 지점 열쇠(피연산 안의 address(this).balance)
        self.ireturn_meta: dict = {}   # (id(노드), id(호출식)) -> {"sig": σ | "" (못 정함) | None(비-view), "rets": ρ | None, "view": bool, "arg_only": bool}
        self.call_at: dict = {}        # calls 의 열쇠 -> (노드, 호출식, callee) — 실행 문맥 사슬(ireturn_table)
        self.callmem: dict = {}        # ((라)) (id(노드), id(호출식)) -> [후보 callee 마다 memret | None] — 그 노드에서 마지막으로 지나간 때
        self.memret = None             # ((라)) 이 문맥이 돌려준 memory 객체 — 반환 자리마다 MemRet | None(memory 가 아님·모름)

    def root(self, nm):
        return f"{LOCAL}{self.tag}:{nm}"


def _note_read(ctx, k, e, g):
    """(통째 고침) 읽기 하나를 남긴다 — 조회의 피연산 안(ctx.ir_depth > 0)이면 iruse(칸이 아님, 감사 ireturn_operand), 아니면 reads."""
    if ctx.ir_depth:
        ctx.iruse[k] = (e, g, ctx.ir_site)
    else:
        ctx.reads[k] = (e, g)
    ctx.at_node[k] = ctx.cur_node
    ctx.at_sh[k] = ctx.cur_sh
    ctx.at_dt[k] = ctx.cur_dt


class StartFlow:
    def __init__(self, hooks, target):
        self.h = hooks
        self.target = target
        self.memo: dict = {}
        self.active: list = []         # 지금 들어가 있는 함수(재귀 판정)
        self.target_params = [p for p in (getattr(target, "parameters", None) or []) if "\x1e" not in p]
        self.root_ctx = None
        self.loopmeta: dict = {}       # 반복 변수 자리표시자 -> {var, init, step, op, bound} | None
        self._dt_type: dict = {}       # id(선언 문장) -> 선언 타입(type_obj)
        self.ctx_by_tag: dict = {}     # (A2) 문맥 번호 -> 문맥 — 지역 뿌리(LOCAL 번호:이름)의 함수를 찾는다
        self.root_types: dict = {}     # (A2) memory 지역 선언의 뿌리 -> 선언 타입(그 자리에서 적음)
        self.prov: dict = {}           # (v23, 2026-12-23) 출처 표 — 글 → 그 글을 이루는 IReturn 칸 이름들(StartNames.PROV 머리말)
        self.hits = _collections.Counter()     # (P2) 함수 이름 → memo 가 맞은 수
        self.walks = _collections.Counter()    # (P2) 함수 이름 → 걸은 수
        self.p2_net = {"touch": 0, "exit": 0, "glob": 0, "mem": 0, "mem_exit": 0, "mem_top": 0, "fns": [],
                       "fnvar_sites": 0, "fnvar_args": 0, "fnvar_value_args": 0}     # (검증 59 절 2) 함수 변수 호출(1053) 자리·인자·값 인자 셈 — 자리마다 한 번
        self._fnvar_seen = set()   # (P2·P3 안전 그물 다섯 — 0 이어야 한다; mem_top 은 설계된 꼴의 셈)
        self._m_all: set = set()               # (P3) 걸음 안에서 TOP 별칭이 생긴 함수 — 이 흐름에서 이후 M = 전체
        self._callroot: dict = {}              # ((라)) id(호출식) -> 임시 뿌리 — 호출 결과의 멤버 읽기(`f().tok`)를 자리로 풀 동안만
        self.site_tok: dict = {}               # (이어서 187, 설계 2.3-3) (사슬, 노드, view 조회식) -> 그 결과의 자리표시 글(SITE_TOK 번호 SITE_TOK) — 칸 이름이 정해지면 바꾼다
        #   (이어서 189) 정체 = 칸 표(ireturn_table) 기록의 열쇠와 같은 (사슬, 노드, 호출식). 예전 (id(문맥), id(식)) 은 반복에서 다시 걷는 callee 의
        #   문맥이 바퀴마다 새것이라 자리표시가 끝없이 늘어 고정점이 서지 않았다. 객체를 붙들므로 주소 다시 쓰임도 없다.

    @contextlib.contextmanager
    def prov_scope(self):
        """이 흐름을 도는 동안 StartNames 가 적는 출처 표를 이 객체의 것으로 건다(스레드·흐름마다 따로)."""
        tok = PROV.set(self.prov)
        try:
            yield
        finally:
            PROV.reset(tok)

    def _vis(self, ctx):
        """지금 보이는 지역 선언의 이름 → 선언 타입(안쪽이 이긴다). 파라미터·이름 있는 반환은 훅이 함수 선언에서 본다."""
        out = {}
        for nm, sid in ctx.cur_dt:
            out[nm] = self._dt_type.get(sid)
        return out

    # ── 진입 ──────────────────────────────────────────────────────
    def run_target(self) -> Ctx:
        g = Gamma()
        for p in self.target_params:
            if self.h.ref_kind(self.target, p) == "memory":
                g.ptr["&" + p] = frozenset()
        with self.prov_scope():
            self.root_ctx, _g_out = self.enter(self.target, g, {}, "target", ext=None)
        for c in list(self.ctx_by_tag.values()) + contexts(self.root_ctx):
            c.done = True                                   # (이어서 167) 걸음 끝 — 남긴 값은 마지막 걸음의 것
        return self.root_ctx

    def is_state_root(self, r):
        return self.h.is_state(r.lstrip(SHADOW))

    # ── 이름 → 뿌리 ───────────────────────────────────────────────
    def root_of(self, nm, ctx):
        """이름 nm 을 문맥 ctx 에서 읽을 때의 Γ 뿌리. 변수가 아니면 None(타입·함수·전역 이름)."""
        for k, r in reversed(ctx.cur_sh):
            if k == nm:
                return r                                # 블록 안에서 다른 이름을 가린 지역
        if nm in ctx.plain_locs:
            return ctx.root(nm)
        if ctx.kind == "target" and nm in self.target_params:
            return nm
        if self.h.is_state(nm):
            # 대상 파라미터가 같은 이름의 상태변수를 가리면(대상 안), callee 가 읽는 그 상태변수는 다른 뿌리다 — 글은 같아도 Γ 에서 섞지 않는다
            return SHADOW + nm if nm in self.target_params else nm
        return None

    # ── 자리(경로) ────────────────────────────────────────────────
    def places(self, e, ctx, g):
        """접근식 e 가 가리키는 경로들(포인터면 여럿). None = 자리를 모름(호출 결과 위·모르는 포인터)."""
        e = _unparen(e)
        if _is_ident(e):
            r = self.root_of(str(e.identifier), ctx)
            if r is None:
                return None
            p = g.ptr.get(r)
            if p is not None:                               # storage 참조 — 묶인 위치들
                return None if p is TOP else [tuple(x) for x in sorted(p)]
            return [(r,)]
        if IrWalk.is_call(e):
            cr = self._callroot.get(id(e))
            if cr is not None:
                return [(cr,)]                              # ((라)) 돌려준 memory 객체를 임시 뿌리로 읽는 동안(_callres_val)
            v = ctx.callval.get((id(ctx.cur_node), id(e)))
            if isinstance(v, PtrVal):
                return None if v.paths is TOP else [tuple(x) for x in sorted(v.paths)]
            return None
        if getattr(e, "condition", None) is not None and getattr(e, "true_expr", None) is not None:
            # 삼항식의 자리 = 두 갈래 자리의 합집합(SLOT_COVERAGE_DEFINITION §2-1 의 9) — 하나라도 모르면 모름
            a, b = self.places(e.true_expr, ctx, g), self.places(e.false_expr, ctx, g)
            return None if a is None or b is None else sorted(set(a) | set(b))
        if _is_member(e):
            b = _base(e)
            if _is_ident(b) and str(b.identifier) in ("msg", "block", "tx") and self.root_of(str(b.identifier), ctx) is None:
                return [(str(b.identifier), ("m", e.member))]
            bs = self.places(b, ctx, g)
            return None if bs is None else [x + (("m", e.member),) for x in bs]
        if _is_index(e):
            bs = self.places(e.base, ctx, g)
            if bs is None:
                return None
            k = single(self.val(e.index, ctx, g, record=False))
            if k is not None and _CF.is_hex(k):
                k = _CF.norm_int(k, self._key_ty(e.base, ctx))   # (상수식 접기 (나)) 정수 열쇠의 16진 리터럴 = 10진 — 주소·bytesN 열쇠는 그대로
            if k is None:
                k = self._loop_key(e.index, ctx)
            return [x + (("k", k if k is not None else ANY),) for x in bs]
        return None

    def _ity(self, x, ctx):
        """(상수식 접기) 식 x 의 정적 타입 글(elementaryTypeName) | None — 해석기와 같은 길(type_of 훅)."""
        tf = getattr(self.h, "type_of", None)
        if tf is None or x is None:
            return None
        t = tf(x, ctx.fn, self._vis(ctx))
        if t is None or getattr(t, "typeCategory", None) not in (None, "elementary"):
            return None
        return str(getattr(t, "elementaryTypeName", None) or "") or None

    def _key_ty(self, base, ctx):
        """(상수식 접기) 접근 바탕의 열쇠 타입 글 — mapping 은 열쇠 타입, 배열·bytes 는 uint256, 모르면 None."""
        tf = getattr(self.h, "type_of", None)
        t = tf(base, ctx.fn, self._vis(ctx)) if tf is not None else None
        cat = getattr(t, "typeCategory", None)
        if cat == "mapping":
            kt = getattr(t, "mappingKeyType", None)
            if getattr(kt, "typeCategory", None) not in (None, "elementary"):
                return None
            return str(getattr(kt, "elementaryTypeName", None) or "") or None
        if cat == "array" or (cat in (None, "elementary") and str(getattr(t, "elementaryTypeName", None) or "") == "bytes"):
            return "uint256"
        return None

    def _bin_mk(self, e, op, a, b, ctx, lx=None):
        """(상수식 접기, Utils/ConstFold) 이항 글을 만드는 함수 — 피연산자 글이 둘 다 정수면 접고(소스 리터럴끼리면 int_const, 아니면 연산
        노드의 타입 규칙 — 시프트·거듭제곱은 왼쪽의 타입), 정수 타입 연산이면 16진 피연산자를 10진으로. lx = 타입을 볼 식(복합 대입·++ 의 왼쪽)."""
        lit = e is not None and _is_lit(e.left) and _is_lit(e.right)
        ty = None
        if op in _CF_OPS and not lit and ((_has_int(a) and _has_int(b)) or any(_CF.is_hex(t) for t in a | b)):
            ty = self._ity(lx if lx is not None else (e.left if op in ("<<", ">>", "**") else e), ctx)

        def mk(c):
            f = _CF.fold(c[0], op, c[1], ty, exact=lit) if op in _CF_OPS and (lit or ty) else None
            if f is not None:
                return f
            l, r = (_CF.norm_int(c[0], ty), _CF.norm_int(c[1], ty)) if ty else (c[0], c[1])
            return f"{IrWalk.operand(l, op, False)} {op} {IrWalk.operand(r, op, True)}"
        return mk

    def _record_keys(self, e, ctx, g):
        """접근 사슬(`m[a][b].f`, `(ops[o])[sp]`)의 열쇠마다 그 열쇠 식을 읽는다 — 바깥 열쇠만 남기면 안쪽 열쇠의 파라미터가 빠진다."""
        cur = _unparen(e)
        while True:
            if _is_index(cur):
                self.val(cur.index, ctx, g)
                cur = _unparen(cur.base)
            elif _is_member(cur) and not IrWalk.is_call(cur):
                cur = _unparen(_base(cur))
            else:
                break

    def _loop_key(self, ix, ctx):
        """(27-18 §2 유지 — 설계 12 절 3) 열쇠가 이 문맥의 반복 변수(줄지 않는 for·while 변수, loop_var_info)이고 반복 머리에서 끝 값이
        시작 식 하나면 자리표시자 열쇠. 아니면 None(이름 없음)."""
        ix = _unparen(ix)
        if ctx.cur_node is None:
            return None
        parts, cur = [], ix
        while _is_member(cur) and not IrWalk.is_call(cur):
            parts.append(cur.member)
            cur = _unparen(_base(cur))
        if not _is_ident(cur) or str(cur.identifier) not in ctx.locs:
            return None
        nm = ".".join([str(cur.identifier)] + parts[::-1])       # `i` 또는 `vars.i`
        li = self.h.loop_info(ctx.fn, nm, ctx.cur_node)
        if li is None:
            return None
        lit = getattr(li["bound"], "literal", None)
        if lit is not None:
            bound = str(lit)
        else:
            gh = ctx.node_in.get(id(li["cond"]))
            bound = single(self.val(li["bound"], ctx, gh, record=False)) if gh is not None else None
        if bound is None:
            return None
        meta = {"var": nm, "init": li["init"], "step": li["step"], "op": li["op"], "bound": bound.replace(SHADOW, "")}
        heads = ctx.__dict__.setdefault("_heads", [])
        if id(li["cond"]) not in heads:
            heads.append(id(li["cond"]))
        k = f"{nm}{LOOPH}{ctx.tag}_{heads.index(id(li['cond']))}"   # 같은 이름이라도 문맥·반복 머리마다 따로
        prev = self.loopmeta.get(k, meta)
        self.loopmeta[k] = meta if prev == meta else None          # callee 로 넘어간 값의 열쇠에서도 찾게 흐름 전체에 둔다
        return LOOPK + k

    # ── 읽기 ─────────────────────────────────────────────────────
    def read_place(self, paths, g):
        out = frozenset()
        for p in paths:
            out |= _clean(g.read(p, self.is_state_root))
        return out if len(out) <= MAX_SET else STARV

    def val(self, e, ctx, g, record=True):
        """식 e 의 값(시작 식 모음) — 쓰기 없이(쓰는 식은 ex 가 먼저 처리했다고 본다).
        (이어서 167, 검증 §135) 같은 세대에 이미 셈한 식이면 그 값(그때의 Γ 로 셈한 것)을 돌려주고 읽기를 다시 적지 않는다. 그때 읽기를 적지
        않았고(record=False) 지금 적어야 하면 그때의 Γ 로 다시 셈해 적는다. 식 안에서 Γ 가 바뀌지 않았으면 다시 셈한 값과 같다."""
        if not isinstance(e, Expression):
            return self._val(e, ctx, g, record)
        k = (id(ctx.cur_node), id(e))
        m = self._memo_get(ctx, e)
        if m is None and _unparen(e) is not e:
            m = self._memo_get(ctx, _unparen(e))
        if m is not None and (ctx.done or m[0] == ctx.gen):
            gen, v, g_at, rec = m[:4]
            if record and not rec and g_at is not None:
                v = self._val(e, ctx, g_at, True)
                if not ctx.done:
                    ctx.memo[k] = (gen, v, None, True, e, ctx.cur_node)
            return v
        v = self._val(e, ctx, g, record)
        if not ctx.done:
            ctx.memo[k] = (ctx.gen, v, None if record else g, record, e, ctx.cur_node)
        return v

    @staticmethod
    def _memo_get(ctx, e):
        """(이어서 169, 검증 §138 D1) memo 항목 = (세대, 값, 다시 셀 Γ, 읽기를 적었나, 식, 노드). 식과 노드를 붙들어 두므로 항목이 있는
        동안 그 id 는 다른 객체에 다시 쓰이지 않는다. 그래도 꺼낼 때 is 로 같은 객체인지 확인한다(임시 식이 앞 임시 식의 값을 받지 않게)."""
        m = ctx.memo.get((id(ctx.cur_node), id(e)))
        if m is None or m[4] is not e or m[5] is not ctx.cur_node:
            return None
        return m

    def _val(self, e, ctx, g, record=True):
        """val 의 몸 — 남긴 값을 보지 않고 셈한다(자식은 val 로)."""
        if not isinstance(e, Expression):
            return STARV if e is None else frozenset({str(e)})
        e0 = e
        e = _unparen(e)
        if record and (_is_ident(e) or _is_member(e) or _is_index(e)):
            _note_read(ctx, (id(ctx.cur_node), id(e0)), e0, g)
            if e is not e0:
                _note_read(ctx, (id(ctx.cur_node), id(e)), e, g)
        lit = getattr(e, "literal", None)
        if lit is not None:
            return frozenset({str(lit)})
        wa = _wrap_arg(e)
        if wa is not None:
            return self.val(wa, ctx, g, record)             # (UDVT) wrap·unwrap 은 값을 바꾸지 않는다 — 인자의 값
        if _is_ident(e):
            nm = str(e.identifier)
            r = self.root_of(nm, ctx)
            if r is None:
                # (DECISIONS 57) 문자열 리터럴 초기식 상수는 그 정규 글 — a[P](P = 'P')와 a["P"] 가 같은 이름
                cl = getattr(self.h, "const_literal", None)
                lt = cl(nm) if cl is not None else None
                return frozenset({lt if lt is not None else nm})   # 타입·함수·this 등 — 글 그대로
            ps = self.places(e, ctx, g)
            return STARV if ps is None else self.read_place(ps, g)
        if record and (_is_member(e) or _is_index(e)):
            self._record_keys(e, ctx, g)
        if _is_member(e):
            b = _base(e)
            if _is_ident(b) and str(b.identifier) == "msg" and self.root_of("msg", ctx) is None and ctx.ext is not None:
                return ctx.ext.get(e.member, STARV)
            ps = self.places(e, ctx, g)
            if ps is not None:
                return self.read_place(ps, g)
            cv = self._callres_val(e, ctx, g)
            if cv is not None:
                return cv                                   # ((라)) 내부 함수가 돌려준 memory 의 멤버(`_cacheOf().tok`)
            if _is_ident(b) and self.root_of(str(b.identifier), ctx) is None:
                return frozenset({f"{b.identifier}.{e.member}"})   # Lib.CONST, E.Value, type(X).max 등
            bv = self.val(b, ctx, g, record)
            if e.member == "balance" and "address(this)" in bv and record:
                if ctx.ir_depth:
                    ctx.ir_globals.setdefault("address(this).balance", ctx.ir_site)    # (통째) 조회의 피연산 안 — 칸이 아니다
                else:
                    ctx.globals_read.add("address(this).balance")      # 대상 자신의 잔고 — 전역 칸(담은 변수를 거쳐도)
            return _combine([bv], lambda c: f"{IrWalk.atom(c[0])}.{e.member}", access=True)
        if _is_index(e):
            ps = self.places(e, ctx, g)
            if ps is not None:
                return self.read_place(ps, g)
            cv = self._callres_val(e, ctx, g)
            return cv if cv is not None else STARV          # ((라)) 내부 함수가 돌려준 memory 의 원소(`_arr()[0]`)
        if getattr(e, "typeName", None) is not None and getattr(e, "expression", None) is not None:
            b = self._value_cast_base(e, ctx)
            if b is not None:
                return self.val(b, ctx, g, record)   # 값을 바꾸지 않는 형변환 사슬은 이름에서 뺀다(검증 2026-12-23)
            v = self.val(e.expression, ctx, g, record)
            return _combine([v], lambda c: f"{e.typeName}({c[0]})")
        op = getattr(e, "operator", None)
        if getattr(e, "left", None) is not None and getattr(e, "right", None) is not None and op in IrWalk.PREC \
                and getattr(e, "context", None) != "AssignmentOpContext":
            a, b = self.val(e.left, ctx, g, record), self.val(e.right, ctx, g, record)
            return _combine([a, b], self._bin_mk(e, op, a, b, ctx))       # (상수식 접기 — Utils/ConstFold)
        if getattr(e, "condition", None) is not None:
            return _ternary(self.val(e.condition, ctx, g, record), self.val(e.true_expr, ctx, g, record),
                            self.val(e.false_expr, ctx, g, record))
        if op in ("-", "!", "~") and getattr(e, "left", None) is None:
            x = e.expression if isinstance(getattr(e, "expression", None), Expression) else getattr(e, "right", None)
            if isinstance(x, Expression):
                v = self.val(x, ctx, g, record)
                if op in ("-", "~") and _has_int(v):
                    # (상수식 접기) 리터럴이면 int_const(범위 없음), 아니면 피연산자의 타입 규칙
                    lit = _is_lit(x)
                    ty = None if lit else self._ity(x, ctx)
                    return _combine([v], lambda c: _CF.fold_unary(op, c[0], ty, exact=lit)
                                    or _unary_text(op, _CF.norm_int(c[0], ty) if ty else c[0]))
                return _combine([v], lambda c: _unary_text(op, c[0]))
        if IrWalk.is_call(e):
            v = ctx.callval.get((id(ctx.cur_node), id(e)))
            if isinstance(v, PtrVal):
                return STARV if v.paths is TOP else self.read_place([tuple(x) for x in sorted(v.paths)], g)
            if v is not None:
                return v if isinstance(v, frozenset) else STARV
        for c in IrWalk.children(e):
            self.val(c, ctx, g, record)
        return STARV                                         # 단항·지나가지 않은 호출 등 — 시작 식으로 적지 않는다

    # ── 실행(쓰기·호출을 차례대로) ────────────────────────────────
    def ex(self, e, ctx, g):
        """식 e 를 실행 순서대로 지나가며 쓰기·호출을 적용한다. 반환 (값, Γ). 값은 모음 또는 튜플(모음들)."""
        if not isinstance(e, Expression):
            return (STARV if e is not None else frozenset()), g
        e = _unparen(e)
        ctxn = getattr(e, "context", None)
        if ctxn == "YulBuiltinContext":
            for a in (getattr(e, "arguments", None) or []):
                _v, g = self.ex(a, ctx, g)        # Yul 안에서 읽는 Solidity 이름도 읽기다
            g = _yul_builtin_effect(str(getattr(e, "identifier", "")), g)     # (A7) 설계 2 절 9
            return STARV, g
        if ctxn in ("YulAssignValue", "YulWordContext"):
            # (2026-12-25, 이어서 156 — 검증 VERIFY_I §114, SLOT_RULES 2.10) 해석기가 실행하는 Yul 값(`x := e` 의 오른쪽, `let x := e` 의 초기화식).
            #   예전엔 아래 `_is_yul` 에 걸려 상태 전체에 ★ 였다. 안쪽을 지나 읽기·builtin 효과를 적용하고, 값은 ★(word 와 대상 타입 사이 cleanup 을
            #   이름으로 옮기지 않는다)
            x = getattr(e, "expression", None)
            if isinstance(x, Expression):
                _v, g = self.ex(x, ctx, g)
            return STARV, g
        if ctxn == "YulAssignmentContext":
            return self.assign(e.left, e.operator, e.right, ctx, g)
        if _is_yul(e):
            g = g.copy()
            g.havoc_all_state()                   # 다루지 않는 Yul(해석은 여기서 명시적으로 멈춘다) — 건전하게 ★
            if getattr(e, "yul_unsupported_kind", None) == "pointer":
                # (감사 §8-6) `r.slot := k` — Yul 이 이 문맥의 storage 참조 자리를 정한다(해석은 실행 시 미지원, 27-41). 위치를 모르는 참조의 까닭 = yul_slot
                for k in list(g.ptr):
                    if not k.startswith("&") and k.startswith(f"{LOCAL}{ctx.tag}:") and g.ptr[k] is TOP:
                        ctx.top_why[k] = "yul_slot"
            return STARV, g
        if ctxn == "AssignmentOpContext":
            d, ctx.ir_depth = ctx.ir_depth, 0             # (통째) 쓰기는 효과 — 그 안의 읽기는 조회의 피연산이어도 지금처럼 센다
            try:
                v, g = self.assign(e.left, e.operator, e.right, ctx, g)
            finally:
                ctx.ir_depth = d
            self._memo_write(e, v, ctx)                   # (이어서 165·167) 대입 식의 값 = 넣은 값 — val 은 다시 들어가지 않는다
            return v, g
        if ctxn in ("UnaryPrefixOpContext", "UnarySuffixOpContext") and e.operator in ("++", "--", "delete"):
            x = e.expression if isinstance(getattr(e, "expression", None), Expression) else e.right
            d, ctx.ir_depth = ctx.ir_depth, 0             # (통째) 쓰기는 효과
            try:
                v, g = self.unary(x, e.operator, ctx, g, postfix=ctxn == "UnarySuffixOpContext")
            finally:
                ctx.ir_depth = d
            self._memo_write(e, v, ctx)                   # (이어서 165·167) 후위는 쓰기 전 값, 전위는 쓴 값
            return v, g
        if IrWalk.is_call(e):
            v, g = self.call(e, ctx, g)
            ctx.callval[(id(ctx.cur_node), id(e))] = v
            return v, g
        if ctxn in ("AndOperationOpContext", "OrOperationContext") or getattr(e, "operator", None) in ("&&", "||") \
                and getattr(e, "left", None) is not None:
            a, g1 = self.ex(e.left, ctx, g)
            b, g2 = self.ex(e.right, ctx, g1)            # 오른쪽은 실행될 수도 안 될 수도 — 두 길을 합친다
            gj = Gamma.join(g1, g2) if g2 is not g1 else g1
            op = e.operator
            a = a if isinstance(a, frozenset) else STARV
            b = b if isinstance(b, frozenset) else STARV
            return _combine([a, b], lambda c: f"{IrWalk.operand(c[0], op, False)} {op} {IrWalk.operand(c[1], op, True)}"), gj
        if getattr(e, "condition", None) is not None:
            c, g1 = self.ex(e.condition, ctx, g)
            a, ga = self.ex(e.true_expr, ctx, g1)
            b, gb = self.ex(e.false_expr, ctx, g1)
            ok = all(isinstance(v, frozenset) for v in (c, a, b))
            return (_ternary(c, a, b) if ok else STARV), (Gamma.join(ga, gb) if ga is not gb else ga)
        if ctxn == "TupleExpressionContext":
            vs = []
            for x in (getattr(e, "elements", None) or []):
                v, g = self.ex(x, ctx, g) if x is not None else (frozenset(), g)
                vs.append(v if isinstance(v, frozenset) else STARV)
            return tuple(vs), g
        if getattr(e, "left", None) is not None and getattr(e, "right", None) is not None:
            _b, g = self.ex(e.right, ctx, g)              # 이항 — 오른쪽이 먼저(CallOnce.ORDER)
            _a, g = self.ex(e.left, ctx, g)
            # (이어서 167) 두 쪽은 위에서 그때의 Γ 로 셈해 남았다 — val 은 다시 셈하지 않고 남긴 값을 합친다(쓰기·호출 뒤의 Γ 로 덮지 않음)
            return self.val(e, ctx, g), g
        if _is_index(e):
            if self._active(e):
                # (이어서 167, 검증 §135) 열쇠를 앞에서부터 셈한다 — 실행이 없는 열쇠도 그때의 Γ 로 읽어 남긴다(예전엔 뒤 열쇠의 쓰기·호출 뒤에
                #   val 이 앞 열쇠를 셈했다: `mm[n][n++]` → mm[n + 1][n]). 앞부분은 위치로만(D2-30) — _ex_place 는 열쇠만 읽는다
                g = self._ex_place(e, ctx, g)
            return self.val(e, ctx, g), g
        if _is_member(e):
            b = _base(e)
            if self._active(b) and (_is_index(_unparen(b)) or (_is_member(_unparen(b)) and not IrWalk.is_call(_unparen(b)))):
                g = self._ex_place(b, ctx, g)               # 앞부분이 접근 사슬이면 위치로만 실행(D2-30), 열쇠는 앞에서부터 그때의 Γ 로(이어서 167)
            elif self._active(b):
                bv, g = self.ex(b, ctx, g)
                if self.places(e, ctx, g) is None:
                    # (감사 §8, 2026-12-23) 이 읽기도 남긴다 — 예전엔 val 을 거치지 않아 `_wrap(k).b`(Yul 로 정한 참조의 멤버) 같은 읽기가
                    #   기록에 없었다. 위치를 모르는 읽기라 칸은 생기지 않고, 감사가 그 까닭(callval 의 PtrVal.why·callwhy)으로 분류한다.
                    _note_read(ctx, (id(ctx.cur_node), id(e)), e, g)
                    cv = self._callres_val(e, ctx, g)
                    if cv is not None:
                        return cv, g                # ((라)) 내부 함수가 돌려준 memory 의 멤버
                    if isinstance(bv, (tuple, PtrVal)):
                        return STARV, g             # 튜플·모르는 storage 참조의 멤버는 시작 식으로 적지 않는다
                    return _combine([bv], lambda c: f"{IrWalk.atom(c[0])}.{e.member}", access=True), g
            return self.val(e, ctx, g), g
        if getattr(e, "typeName", None) is not None and isinstance(getattr(e, "expression", None), Expression) \
                and self._active(e.expression):
            # (2026-12-25, 이어서 156 — 검증 VERIFY_I §114, SLOT_RULES 253·설계 13 절) 값 자리의 형변환 안에 호출·대입 — 예전엔 아래 일반 갈래가 ★.
            #   안쪽을 지나 Γ 를 받고, 값은 val 과 같은 규칙(값을 바꾸지 않는 형변환 사슬은 이름에서 뺀다, 아니면 T(v))
            b = self._value_cast_base(e, ctx)
            v, g = self.ex(b if b is not None else e.expression, ctx, g)
            if not isinstance(v, frozenset):
                return STARV, g
            if b is not None:
                return v, g
            return _combine([v], lambda c: f"{e.typeName}({c[0]})"), g
        uop = getattr(e, "operator", None)
        if uop in ("-", "!", "~") and getattr(e, "left", None) is None:
            x = e.expression if isinstance(getattr(e, "expression", None), Expression) else getattr(e, "right", None)
            if isinstance(x, Expression) and self._active(x):
                # (이어서 156) 단항 안에 호출 — val 557– 과 같은 조합(상수식 접기 포함)
                v, g = self.ex(x, ctx, g)
                if not isinstance(v, frozenset):
                    return STARV, g
                if uop in ("-", "~") and _has_int(v):
                    lit = _is_lit(x)
                    ty = None if lit else self._ity(x, ctx)
                    return _combine([v], lambda c: _CF.fold_unary(uop, c[0], ty, exact=lit)
                                    or _unary_text(uop, _CF.norm_int(c[0], ty) if ty else c[0])), g
                return _combine([v], lambda c: _unary_text(uop, c[0])), g
        if self._active(e):
            for c in IrWalk.children(e):
                _v, g = self.ex(c, ctx, g)
            return STARV, g
        return self.val(e, ctx, g), g

    def _memo_write(self, e, v, ctx):
        """(이어서 165·167) ex 가 실행한 쓰기 식(대입·++·--·delete)의 값을 남긴다 — val 은 그 식 안으로 다시 들어가지 않는다."""
        if not ctx.done:
            ctx.memo[(id(ctx.cur_node), id(e))] = (ctx.gen, v if isinstance(v, frozenset) and v else STARV, None, True, e, ctx.cur_node)

    def _active(self, e):
        if not isinstance(e, Expression):
            return False
        if IrWalk.is_call(e) or getattr(e, "context", None) == "AssignmentOpContext" or \
                (getattr(e, "context", None) in ("UnaryPrefixOpContext", "UnarySuffixOpContext") and getattr(e, "operator", None) in ("++", "--", "delete")):
            return True
        return any(self._active(c) for c in IrWalk.children(e))

    # ── 쓰기 ─────────────────────────────────────────────────────
    def _root_type(self, r):
        """(A2) Γ 뿌리 r 의 선언 타입 | None. 지역 = LOCAL 번호:이름(가리는 지역은 이름#줄), 그 밖 = 대상 파라미터."""
        if r in self.root_types:
            return self.root_types[r]
        vt = getattr(self.h, "var_type", None)
        if vt is None:
            return None
        if r.startswith(LOCAL):
            tag, _, nm = r[len(LOCAL):].partition(":")
            c = self.ctx_by_tag.get(int(tag)) if tag.isdigit() else None
            return vt(c.fn, nm.split("#")[0]) if c is not None else None
        return vt(self.target, r)

    def _typed_subpaths(self, t, t0, depth=0):
        """(A2) 타입 t 의 값 안에서 타입 t0 인 경로 조각들(뿌리 자신 = ()) | None(모름 — 부르는 쪽이 뿌리 전체로). struct 멤버·배열 원소
        (열쇠 ANY)를 따라간다. 깊이 5 에서 더 내려갈 struct·배열이 남으면 그 아래의 t0 경로를 놓치지 않도록 None(검증 70 절 2 (1))."""
        out = []
        if t is None:
            return None                         # (검증 70 절 끝) 타입을 모르는 멤버도 모름 — 위로 올라가 그 뿌리 전체가 된다
        if self.h.same_type(t, t0):
            out.append(())
        cat = getattr(t, "typeCategory", None)
        if depth >= 5:
            return None if cat in ("struct", "array") else out
        if cat == "struct":
            ms = getattr(getattr(t, "structDef", None), "members", None)
            for m, mt in (ms.items() if isinstance(ms, dict) else ()):
                sub = self._typed_subpaths(mt, t0, depth + 1)
                if sub is None:
                    return None
                out += [(("m", m),) + s for s in sub]
        elif cat == "array":
            sub = self._typed_subpaths(getattr(t, "arrayBaseType", None), t0, depth + 1)
            if sub is None:
                return None
            out += [(("k", ANY),) + s for s in sub]
        return out

    def mem_targets(self, r0, others):
        """(A2) 모르는 별칭인 memory 뿌리 r0(타입 T)이 가리킬 수 있는 자리 — others 뿌리마다 그 안의 T 타입 경로 조각 목록.
        돌려줌 {뿌리: [조각…] | None(뿌리 타입 모름 — 전체로)} | None(r0 의 타입을 모름 — 부르는 쪽이 예전 길)."""
        t0 = self._root_type(r0)
        if t0 is None or getattr(self.h, "same_type", None) is None:
            return None
        out = {}
        for k in others:
            tk = self._root_type(k)
            out[k] = None if tk is None else self._typed_subpaths(tk, t0)
        return out

    def write_paths(self, paths, value, ctx, g, alias=True):
        """경로들에 값을 쓴다 — 하나면 강하게(그리고 memory 별칭에 약하게), 여럿이면 모두 약하게. None = 자리를 모름 → 상태 전체에 ★."""
        g = g.copy()
        if paths is None:
            g.havoc_all_state()
            return g
        if len(paths) == 1:
            g.write(paths[0], value)
        else:
            for p in paths:
                g.weak_write(p, value)
        if alias:
            for p in paths:
                al = g.ptr.get("&" + p[0])
                if al is TOP:
                    # 같은 객체를 어느 경로로 가리키는지 모른다 — (A2, 설계 2 절 7) 다른 memory 뿌리마다 그 안의 같은 타입 경로에만 ★ 를 약하게
                    #   (자기 시작 값은 남는다). r0 의 타입을 모르면 예전처럼 뿌리 전체, 어떤 뿌리의 타입을 모르면 그 뿌리 전체
                    others = [k[1:] for k in list(g.ptr) if k.startswith("&") and k[1:] != p[0]]
                    mt = self.mem_targets(p[0], others)
                    for k in others:
                        subs = None if mt is None else mt.get(k)
                        if subs is None:
                            _spread_mark(k)
                            g.weak_write((k,), STARV)
                        elif subs:
                            _spread_mark(k)
                            for q in subs:
                                g.weak_write((k,) + tuple(q) + tuple(p[1:]), STARV)
                elif al:
                    for a in sorted(al):
                        if a != p[0]:
                            g.weak_write((a,) + tuple(p[1:]), value)
        return g

    def _ireturn_elems(self, right, rv, n, ctx):
        """(v23, 2026-12-23 검증 29 절) 외부 view·pure 호출(이름 있는 IReturn 지점)의 튜플 반환을 나눠 받으면 원소마다 그 지점의 꼬리 칸 이름
        `키[i]`(칸 도출의 튜플 원소 칸과 같은 이름 — 결함 B 의 꼬리 `[0]` 칸). 그 밖(이름 없는 지점·비-view)은 ★."""
        x = _unparen(right) if isinstance(right, Expression) else None
        k = single(rv) if isinstance(rv, frozenset) else None
        if x is None or k is None or n < 2 or not IrWalk.is_call(x) or (id(ctx.cur_node), id(x)) not in ctx.ireturn:
            return [STARV] * n
        out = []
        for i in range(n):
            nm = f"{k}[{i}]"
            _note_self(nm)
            out.append(frozenset({nm}))
        return out

    def assign(self, left, op, right, ctx, g):
        left = _unparen(left)
        if getattr(left, "context", None) == "TupleExpressionContext":
            rv, g = self.ex(right, ctx, g)
            els = list(getattr(left, "elements", None) or [])
            rvs = list(rv) if isinstance(rv, tuple) else self._ireturn_elems(right, rv, len(els), ctx)
            rx = _unparen(right)
            cm = ctx.callmem.get((id(ctx.cur_node), id(rx))) if IrWalk.is_call(rx) else None
            for i, (x, v) in enumerate(zip(els, rvs + [STARV] * (len(els) - len(rvs)))):
                if x is not None:
                    xr = self.root_of(str(_unparen(x).identifier), ctx) if cm is not None and _is_ident(_unparen(x)) else None
                    if xr is not None and ("&" + xr) in g.ptr and xr not in g.ptr:
                        g = self._bind_callmem(xr, cm, i, g)        # ((라)) `(T memory c, uint n) = _f()` — 그 자리의 돌려준 객체
                        continue
                    _v, g = self.assign_value(x, v, None, ctx, g)
            return rv, g
        if op == "=" and _is_ident(left) and (r0 := self.root_of(str(left.identifier), ctx)) is not None and r0 in g.ptr:
            # storage 포인터를 다시 묶음(`c = cfgs[id + 1]`, 이름 있는 storage 반환 `r = sn[k]`) — 오른쪽은 자리로만 쓰인다: 열쇠만 읽는다(3층)
            g = self._ex_place(right, ctx, g)
            self._loc(right, ctx)
            self._loc(left, ctx)
            return self.assign_value(left, STARV, right, ctx, g)
        if op == "=":
            # 오른쪽 → 왼쪽 자리(CallOnce.assign_order). 왼쪽 자리 안의 호출·쓰기는 그 뒤.
            rv, g = self.ex(right, ctx, g)
            g = self._ex_place(left, ctx, g)
            return self.assign_value(left, rv, right, ctx, g)
        rv, g = self.ex(right, ctx, g)
        g = self._ex_place(left, ctx, g)
        cur = self.val(left, ctx, g)
        bop = op[:-1]
        if not isinstance(rv, frozenset):
            rv = STARV
        nv = _combine([cur, rv], self._bin_mk(None, bop, cur, rv, ctx, lx=left))      # (상수식 접기) 왼쪽의 타입 규칙
        return self.assign_value(left, nv, None, ctx, g)

    def _loc(self, x, ctx):
        """(감사 §8) 위치로만 쓰인 식을 남긴다 — storage 인자·포인터 초기화·다시 묶기·storage 반환의 바깥 식만(앞부분·대입 왼쪽은 아님)."""
        x = _unparen(x)
        ctx.locuse[(id(ctx.cur_node), id(x))] = x

    def _ex_place(self, x, ctx, g):
        """쓸 자리 안의 index·받는 쪽에 든 호출·쓰기를 실행한다(자리 자체는 읽지 않는다)."""
        x = _unparen(x)
        if getattr(x, "condition", None) is not None and getattr(x, "true_expr", None) is not None:
            _c, g = self.ex(x.condition, ctx, g)        # 어느 자리인지 고르는 조건은 읽기다
            ga = self._ex_place(x.true_expr, ctx, g)
            gb = self._ex_place(x.false_expr, ctx, g)
            return Gamma.join(ga, gb) if ga is not gb else ga
        if _is_index(x):
            g = self._ex_place(x.base, ctx, g)
            if self._active(x.index):
                _v, g = self.ex(x.index, ctx, g)
            else:
                self.val(x.index, ctx, g)
        elif _is_member(x):
            g = self._ex_place(_base(x), ctx, g)
        elif self._active(x):
            _v, g = self.ex(x, ctx, g)
        return g

    def top_reason(self, x, ctx, g):
        """(감사 §8-6) storage 참조 자리로 쓰인 식 x 의 위치를 모를 때 그 까닭.
        yul_slot(Yul `.slot` 으로 정한 참조) · skipped_call(들어가지 않는 호출 — 재귀·본문 없음·함수 변수, KNOWN_ISSUES I123) ·
        spurious_binding(storage 자리가 될 수 없는 값 — 잘못 고른 후보) · uninit · unassigned_return · unknown."""
        x = _unparen(x)
        if getattr(x, "condition", None) is not None and getattr(x, "true_expr", None) is not None:
            for y in (x.true_expr, x.false_expr):
                if self.places(y, ctx, g) is None:
                    return self.top_reason(y, ctx, g)
            return "unknown"
        if IrWalk.is_call(x):
            w = ctx.callwhy.get((id(ctx.cur_node), id(x)))
            if w:
                return w
            v = ctx.callval.get((id(ctx.cur_node), id(x)))
            if isinstance(v, PtrVal):
                return v.why or "unknown"
            return "spurious_binding"                  # 값을 돌려주는 호출을 storage 자리에 묶음
        if _is_ident(x) or _is_member(x) or _is_index(x):
            r0 = _root_ident(x)
            r = self.root_of(r0, ctx) if r0 is not None else None
            if r is None:
                return "spurious_binding"
            if r in g.ptr and g.ptr[r] is TOP:
                return ctx.top_why.get(r, "unknown")
            if r.startswith(LOCAL) and r not in g.ptr:
                return "spurious_binding"              # storage 참조가 아닌 지역(값·memory)을 storage 자리에 묶음
            return "unknown"
        return "spurious_binding"                      # 리터럴·연산식 — storage 자리가 될 수 없다

    def assign_value(self, left, rv, right, ctx, g):
        """왼쪽 자리 left 에 값 rv(오른쪽 식 right 가 있으면 참조·구조체 생성을 본다)를 넣는다."""
        left = _unparen(left)
        if _is_ident(left):
            nm = str(left.identifier)
            r = self.root_of(nm, ctx)
            if r is not None and r in g.ptr:                        # storage 참조를 다시 묶음
                g = g.copy()
                ps = self.places(right, ctx, g) if right is not None else None
                g.ptr[r] = TOP if ps is None else frozenset(ps)
                if ps is None:
                    ctx.top_why[r] = self.top_reason(right, ctx, g) if right is not None else "unknown"   # (감사 §8-6)
                return rv, g
            if r is not None and ("&" + r) in g.ptr and right is not None:   # memory 참조끼리 = 별칭
                return rv, self.bind_memory(r, right, ctx, g)
        paths = self.places(left, ctx, g)
        if right is not None:
            sc = self.struct_ctor(right)
            if sc is not None and paths is not None and len(paths) == 1:
                g = self.write_paths(paths, STARV, ctx, g)
                for fld, a in sc.items():
                    v = self.val(a, ctx, g)
                    g = self.write_paths([paths[0] + (("m", fld),)], v, ctx, g)
                return STARV, g
        v = rv if isinstance(rv, frozenset) else STARV
        if paths is None and _is_ident(left) and self.root_of(str(left.identifier), ctx) is None:
            return rv, g                                           # 변수가 아닌 이름(일어나지 않음)
        ctx.writes[(id(ctx.cur_node), id(left))] = (left, g)
        ctx.at_node[(id(ctx.cur_node), id(left))] = ctx.cur_node
        ctx.at_sh[(id(ctx.cur_node), id(left))] = ctx.cur_sh
        ctx.at_dt[(id(ctx.cur_node), id(left))] = ctx.cur_dt
        mr = self._mem_root(right, ctx, g) if right is not None else None
        if mr is not None and paths is not None and any(("&" + p[0]) in g.ptr for p in paths):   # memory 안에 넣을 때만(storage 로는 복사)
            # memory 참조를 struct 필드·배열 원소에 넣는다 — 같은 객체를 두 경로가 가리킨다. 경로를 맞춰 옮기지 않고 둘 다 "모르는 별칭" 으로(건전)
            g = g.copy()
            g.ptr["&" + mr] = TOP
            for p in paths:
                if ("&" + p[0]) in g.ptr:
                    g.ptr["&" + p[0]] = TOP
        return rv, self.write_paths(paths, v, ctx, g)

    def _mem_root(self, x, ctx, g):
        """식 x 가 memory 참조 변수(또는 그 아래)의 자리면 그 뿌리, 아니면 None."""
        x = _unparen(x) if isinstance(x, Expression) else None
        if x is None or not (_is_ident(x) or _is_member(x) or _is_index(x)):
            return None
        ps = self.places(x, ctx, g)
        if ps and len(ps) == 1 and ("&" + ps[0][0]) in g.ptr:
            return ps[0][0]
        return None

    def _alias_bind(self, r, src_root, g):
        """memory 참조 r 을 memory 뿌리 src_root 의 별칭으로(g 는 이미 사본이고 r 의 앞 항목은 지웠다) — 값·아래 항목을 옮기고 별칭 모음을 잇는다."""
        g.write((r,), g.read((src_root,), self.is_state_root))
        for k, v in list(g.vals.items()):
            if k[0] == src_root and len(k) > 1:
                g.vals[(r,) + k[1:]] = v
        for q, v in g.weak.get(src_root, ()):
            g.weak[r] = g.weak.get(r, frozenset()) | {((r,) + q[1:], v)}
        al = g.ptr["&" + src_root]
        mine = TOP if al is TOP else frozenset(al | {src_root})
        g.ptr["&" + r] = mine
        if mine is not TOP:
            for a in mine:
                if ("&" + a) in g.ptr and g.ptr["&" + a] is not TOP:
                    g.ptr["&" + a] = g.ptr["&" + a] | {r}
        return g

    @staticmethod
    def _clear_root(r, g):
        g = g.copy()
        for k in list(g.vals.keys_of(r)):
            del g.vals[k]
        g.weak.pop(r, None)
        return g

    def _zero_obj(self, r, t, g):
        """(검증 80 절, 2026-12-24) memory 뿌리 r 을 타입 t 의 0 값 새 객체로(g 는 이미 사본). 해석기(D2-27)와 같다 — struct 는 멤버마다 0,
        동적 배열·bytes·string 은 길이 0(원소는 길이 밖 — 이름 없음), 정적 배열은 원소마다. 모양은 delete 와 같다(A1 _sf_delete_plan).
        타입을 모르면 예전처럼 뿌리만 ★(멤버를 읽으면 ★ — 건전)."""
        g = self._clear_root(r, g)
        g.write((r,), STARV)
        zw = getattr(self.h, "zero_writes", None)
        for suf, val in (zw(t) if zw is not None and t is not None else ()):
            if suf:
                g.write((r,) + tuple(suf), STARV if val is None else frozenset({val}))
        g.ptr["&" + r] = frozenset()
        return g

    def _unknown_mem(self, r, g):
        """((라) (다)) 모르는 memory 참조 — 예전 마지막 갈래와 같다: 값 ★, 별칭 TOP."""
        g = self._clear_root(r, g)
        g.write((r,), STARV)
        g.ptr["&" + r] = TOP
        return g

    def _bind_callmem(self, r, descs, pos, g):
        """((라)) memory 참조 r 을 내부 호출이 돌려준 객체(후보 callee 마다 memret 의 pos 자리)에 묶는다. 후보가 여럿이면 합친다."""
        outs = []
        for d in descs:
            m = d[pos] if d is not None and pos < len(d) else None
            if m is None or m.alias is TOP:
                outs.append(self._unknown_mem(r, g))           # (다) 모름 — ★
                continue
            gx = self._clear_root(r, g)
            ents = dict(m.ents)
            gx.write((r,), ents.get((), STARV))
            for sub, v in m.ents:
                if sub:
                    gx.vals[(r,) + sub] = v
            for q, v in m.weak:
                gx.weak[r] = gx.weak.get(r, frozenset()) | {((r,) + q, v)}
            gx.ptr["&" + r] = m.alias                          # (가) 빈 모음 = 새 객체, (나) 부르는 쪽 뿌리들의 별칭
            for a in m.alias:
                if ("&" + a) in gx.ptr and gx.ptr["&" + a] is not TOP:
                    gx.ptr["&" + a] = gx.ptr["&" + a] | {r}
            outs.append(gx)
        out = outs[0] if outs else self._unknown_mem(r, g)
        for x in outs[1:]:
            out = Gamma.join(out, x)
        return out

    def _callres_val(self, e, ctx, g):
        """((라)) 접근 사슬 e 의 맨 앞이 내부 호출이고 그 호출이 memory 를 돌려줬으면(callmem) 그 객체 위 자리의 값, 아니면 None."""
        cur = _unparen(e)
        while (_is_member(cur) or _is_index(cur)) and not IrWalk.is_call(cur):
            cur = _unparen(_base(cur))
        if cur is _unparen(e) or not IrWalk.is_call(cur):
            return None
        key = (id(ctx.cur_node), id(cur))
        descs = ctx.callmem.get(key)
        if not descs or isinstance(ctx.callval.get(key), PtrVal):
            return None
        tmp = ctx.root(RETR + "call")
        g2 = self._bind_callmem(tmp, descs, 0, g)
        self._callroot[id(cur)] = tmp
        try:
            ps = self.places(e, ctx, g2)
        finally:
            self._callroot.pop(id(cur), None)
        return None if ps is None else self.read_place(ps, g2)

    def _bind_rets(self, ctx, g, re_):
        """((라)) `return` 문(re_ = 돌려주는 식 | None) — memory 반환 자리마다 숨은 뿌리 RETR+i 를 그 값에 묶는다. 대상·modifier 문맥은 하지 않는다."""
        kinds = list(self.h.ret_kinds(ctx.fn) or [])
        if ctx.kind in ("target", "modifier") or "memory" not in kinds:
            return g
        n = len(kinds)
        x = _unparen(re_) if re_ is not None else None
        els = list(getattr(x, "elements", None) or []) if x is not None and n > 1 \
            and getattr(x, "context", None) == "TupleExpressionContext" else None
        for i, k in enumerate(kinds):
            if k != "memory":
                continue
            r = ctx.root(RETR + str(i))
            if x is None:
                g = self._ret_fallthrough(ctx, g, i, r)
            elif els is not None:
                g = self.bind_memory(r, els[i], ctx, g) if i < len(els) and els[i] is not None else self._unknown_mem(r, g)
            elif n == 1:
                g = self.bind_memory(r, x, ctx, g)
            elif IrWalk.is_call(x) and (id(ctx.cur_node), id(x)) in ctx.callmem:
                g = self._bind_callmem(r, ctx.callmem[(id(ctx.cur_node), id(x))], i, g)    # `return _g();` — 튜플을 돌려주는 호출
            else:
                g = self._unknown_mem(r, g)
        return g

    def _ret_fallthrough(self, ctx, g, i, r):
        """((라)) `return;`·끝 도달의 i 번째 반환 — 이름 있는 반환 변수면 그 별칭, 이름 없는 반환이면 0 값 새 객체."""
        rv = list(getattr(ctx.fn, "return_vars", None) or [])
        nm = getattr(rv[i], "identifier", None) if i < len(rv) else None
        if nm:
            src = ctx.root(nm)
            if ("&" + src) in g.ptr:
                return self._alias_bind(r, src, self._clear_root(r, g))
            return self._unknown_mem(r, g)
        rt = getattr(self.h, "ret_type", None)
        return self._zero_obj(r, rt(ctx.fn, i) if rt is not None else None, g)      # (검증 80 절) 0 값 새 객체 — 멤버마다 0

    def bind_memory(self, r, right, ctx, g):
        """memory 참조 r 을 오른쪽 식에 묶는다. 오른쪽이 memory 참조 자리면 별칭(값·아래 항목을 옮기고 별칭 모음을 잇는다), 아니면 새 객체."""
        g = g.copy()
        right = _unparen(right)
        if (_is_member(right) or _is_index(right)) and not IrWalk.is_call(right):
            # 원본 경로 안의 열쇠도 읽기다(`S memory s = ss[k]` 의 k) — 예전엔 복사 읽기만 남고 열쇠 읽기가 빠졌다(2026-12-23, 생성기 mcopy)
            self._record_keys(right, ctx, g)
        src = self.places(right, ctx, g) if (_is_ident(right) or _is_member(right) or _is_index(right)
                                             or IrWalk.is_call(right)) else None     # 호출은 storage 참조를 돌려줄 때만 자리가 있다
        for k in [k for k in g.vals if k[0] == r]:
            del g.vals[k]
        g.weak.pop(r, None)
        src_root = src[0][0] if src is not None and len(src) == 1 else None
        if src_root is not None and ("&" + src_root) in g.ptr and len(src[0]) == 1:
            return self._alias_bind(r, src_root, g)
        if src_root is not None and ("&" + src_root) in g.ptr:
            # memory 객체 안의 struct·배열(`T memory j = i.inner`, `arr[k]`)도 참조다 — 경로를 맞춰 옮기지 않고 둘 다 "모르는 별칭"(건전)
            g.write((r,), self.read_place(src, g))
            g.ptr["&" + r] = TOP
            g.ptr["&" + src_root] = TOP
            return g
        if src is not None:
            # storage·calldata → memory 복사: 값 복사(모든 멤버를 읽는다 — 8 절 2), 새 객체
            ctx.reads[(id(ctx.cur_node), id(right))] = (right, g.copy())
            ctx.at_node[(id(ctx.cur_node), id(right))] = ctx.cur_node
            ctx.at_sh[(id(ctx.cur_node), id(right))] = ctx.cur_sh
            ctx.at_dt[(id(ctx.cur_node), id(right))] = ctx.cur_dt
            g.write((r,), self.read_place(src, g))
            g.ptr["&" + r] = frozenset()
            return g
        if IrWalk.is_call(right) and (id(ctx.cur_node), id(right)) in ctx.ireturn:
            cv = ctx.callval.get((id(ctx.cur_node), id(right)))
            if isinstance(cv, frozenset) and single(cv) is not None:
                # (v23, 2026-12-23 검증 29 절 — 설계 2 절 7 의 예외) 외부 view·pure 호출(이름 있는 IReturn 지점)이 돌려준 memory 값은 returndata 를
                #   ABI 로 풀어 새로 만든 객체다 — 다른 참조와 겹치지 않는다. 값 = 그 지점의 칸 이름(`r.idx` → `tA.rd(a).idx`), 별칭 = 없음.
                #   이름 없는 지점·비-view(값 ★)·내부 함수가 돌려준 memory 는 아래 마지막 갈래(모름) 그대로
                g.write((r,), cv)
                g.ptr["&" + r] = frozenset()
                return g
        if IrWalk.is_call(right) and (id(ctx.cur_node), id(right)) in ctx.callmem:
            # ((라) 2026-12-24) 내부 함수가 돌려준 memory — callee 가 나갈 때 본 그 객체(새 객체면 필드 값, 받은 것을 돌려주면 그 별칭, 모르면 ★)
            return self._bind_callmem(r, ctx.callmem[(id(ctx.cur_node), id(right))], 0, g)
        sc = self.struct_ctor(right)
        if sc is not None:
            g.write((r,), STARV)
            for fld, a in sc.items():
                g.write((r, ("m", fld)), self.val(a, ctx, g))
            g.ptr["&" + r] = frozenset()
            return g
        if getattr(right, "context", None) == "InlineArrayExpressionContext":
            els = list(getattr(right, "elements", None) or [])
            g.write((r,), STARV)
            for i, a in enumerate(els):
                g.write((r, ("k", str(i))), self.val(a, ctx, g) if a is not None else STARV)
            g.write((r, ("m", "length")), frozenset({str(len(els))}))
            g.ptr["&" + r] = frozenset()
            return g
        # 함수가 돌려준 memory 참조·배열 원소의 참조 등 — 같은 객체를 모른다
        g.write((r,), STARV)
        g.ptr["&" + r] = TOP
        return g

    def struct_ctor(self, x):
        x = _unparen(x)
        if not IrWalk.is_call(x):
            return None
        fn = IrWalk.callee_expr(x)
        q = str(fn.identifier) if _is_ident(fn) else (f"{_base(fn).identifier}.{fn.member}"
                                                       if _is_member(fn) and _is_ident(_base(fn)) else None)
        fields = self.h.struct_fields(q) if q else None
        if fields is None:
            return None
        named = dict(getattr(x, "named_arguments", None) or {})
        args = list(getattr(x, "arguments", None) or [])
        if named:
            return {k: v for k, v in named.items() if k in fields}
        return dict(zip(fields, args)) if len(args) == len(fields) else None

    def unary(self, x, op, ctx, g, postfix=False):
        g = self._ex_place(x, ctx, g)
        paths = self.places(x, ctx, g)
        ctx.writes[(id(ctx.cur_node), id(x))] = (x, g)
        ctx.at_node[(id(ctx.cur_node), id(x))] = ctx.cur_node
        ctx.at_sh[(id(ctx.cur_node), id(x))] = ctx.cur_sh
        ctx.at_dt[(id(ctx.cur_node), id(x))] = ctx.cur_dt
        if op == "delete":
            dw = getattr(self.h, "delete_writes", None)
            if paths is None or dw is None:
                return frozenset(), self.write_paths(paths, frozenset({"0"}) if paths is None else self.zero_of(x, ctx, g), ctx, g)
            # (A1, 설계 2 절 10 — 이어서 106) 타입을 따라: 값 = 기본값, struct = 멤버마다(mapping 그대로), 동적 배열 = 길이 0·원소 ★, 정적 배열 = 원소마다
            for suf, val in dw(x, ctx.fn, self._vis(ctx)):
                g = self.write_paths([tuple(p) + tuple(suf) for p in paths], STARV if val is None else frozenset({val}), ctx, g)
            return frozenset(), g
        cur = self.val(x, ctx, g)
        bop = "+" if op == "++" else "-"
        mk = self._bin_mk(None, bop, cur, frozenset({"1"}), ctx, lx=x)                # (상수식 접기) x 의 타입 규칙
        nv = _combine([cur], lambda c: mk((c[0], "1")))
        g = self.write_paths(paths, nv, ctx, g)
        return (cur if postfix else nv), g

    def zero_of(self, x, ctx, g):
        """`delete x` 의 값. 값 타입은 0 의 글을 알면 그것, 아니면 ★(시작 값이 아님 — 입력이 아니다)."""
        d = self.h.zero_text(x, ctx.fn, self._vis(ctx))
        return frozenset({d}) if d is not None else STARV

    # ── 호출 ─────────────────────────────────────────────────────
    _CANON = {"uint": "uint256", "int": "int256", "byte": "bytes1", "address payable": "address"}

    @staticmethod
    def _kind_name(nm):
        """타입 글 → (종류, 폭) | None. 종류: addr·uint·int·bytes·bool."""
        nm = {"uint": "uint256", "int": "int256", "byte": "bytes1"}.get(nm, nm)
        if nm in ("address", "payable", "address payable"):
            return ("addr", 160)
        if nm == "bool":
            return ("bool", 1)
        m = re.fullmatch(r"(u?int)(\d+)", nm)
        if m:
            return (m.group(1), int(m.group(2)))
        m = re.fullmatch(r"bytes(\d+)", nm)
        if m:
            return ("bytes", int(m.group(1)))
        return None

    def _kind_expr(self, x, ctx):
        to = getattr(self.h, "type_of", None)
        t = to(x, ctx.fn, self._vis(ctx)) if to is not None else None
        if t is None:
            return None
        cat = getattr(t, "typeCategory", None)
        if cat in ("interface", "contract"):
            return ("addr", 160)
        if cat == "elementary":
            return self._kind_name(self._CANON.get(getattr(t, "elementaryTypeName", None), getattr(t, "elementaryTypeName", None)) or "")
        return None

    def _typed_recv(self, b, ctx):
        """받는 쪽 b 의 타입이 interface·컨트랙트인가 — 캐스트(`IT(x)`)면 그 타입 이름으로, 아니면 정적 타입으로."""
        cs = self._cast_step(b)
        if cs is not None:
            return cs[0] in self.h.type_names
        to = getattr(self.h, "type_of", None)
        t = to(b, ctx.fn, self._vis(ctx)) if to is not None else None
        return getattr(t, "typeCategory", None) in ("interface", "contract")

    def _same_type_cast(self, cs, ctx):
        """(2026-12-23 검증, 설계 13 절 3) 받는 쪽 캐스트 cs = (타입 이름, 안쪽 식) 의 안쪽(13 절로 줄인 뒤)이 정적 타입으로 이미 그 interface·컨트랙트인가.
        그러면 캐스트는 값도 부르는 함수도 바꾸지 않는다. 타입을 모르면 False(캐스트를 남긴다)."""
        b = self._value_cast_base(cs[1], ctx)
        x = b if b is not None else cs[1]
        to = getattr(self.h, "type_of", None)
        t = to(x, ctx.fn, self._vis(ctx)) if to is not None else None
        return getattr(t, "typeCategory", None) in ("interface", "contract") and getattr(t, "interfaceName", None) == cs[0]

    def _cast_step(self, e):
        """식 e 가 형변환이면 (대상 타입 글, 안쪽 식) — TypeConversion 식, payable 호출, 타입 이름 호출(uint8(x)·I(x)). 아니면 None."""
        e = _unparen(e)
        if getattr(e, "typeName", None) is not None and getattr(e, "expression", None) is not None:
            return str(e.typeName), e.expression
        if IrWalk.is_call(e):
            fn = IrWalk.callee_expr(e)
            args = list(getattr(e, "arguments", None) or [])
            if _is_ident(fn) and len(args) == 1 and not getattr(e, "named_arguments", None):
                nm = str(fn.identifier)
                if _TYPE_WORD.fullmatch(nm) or nm in self.h.type_names:
                    return nm, args[0]
        return None

    def _value_cast_base(self, e, ctx):
        """(검증 2026-12-23) 형변환 사슬 e 가 값을 바꾸지 않으면 그 안쪽 식, 아니면 None. 값이 그대로 = 안에서 밖으로 단계마다 폭이 줄지 않고
        (같은 종류: uint·int 는 폭 ≥, bytes 는 같은 폭, addr·bool 은 그대로 / addr↔uint 는 160 비트만) 바깥 종류가 안쪽 식의 종류와 같다.
        interface·컨트랙트 이름 캐스트는 안쪽이 주소일 때 주소 종류(enum 캐스트는 아님). `address(uint160(a))` → a, `uint256(uint8(x))` 는 남김."""
        steps, x = [], e
        while (st := self._cast_step(x)) is not None:
            steps.append(st[0])
            x = st[1]
        if not steps:
            return None
        bk = self._kind_expr(x, ctx)
        if bk is None:
            return None
        prev = bk
        for nm in reversed(steps):
            k = self._kind_name(nm)
            if k is None and nm in self.h.type_names and prev[0] == "addr":
                k = ("addr", 160)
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

    def call(self, e, ctx, g):
        """(통째 고침) 조회의 피연산 안(ir_depth > 0)에서 효과 있는 호출(값만 내는 호출·view interface 조회가 아닌 것)은 그 안의 읽기를
        지금처럼 센다 — 깊이를 0 으로 두고 부른다."""
        if ctx.ir_depth and not self._ir_value_call(e, ctx) and self._ir_view_iface(e, ctx) is None:
            d, ctx.ir_depth = ctx.ir_depth, 0
            try:
                return self._call(e, ctx, g)
            finally:
                ctx.ir_depth = d
        return self._call(e, ctx, g)

    def _ir_value_call(self, e, ctx):
        """(통째) 효과 없이 값만 내는 호출 — 형변환·UDVT wrap/unwrap·struct 생성식·내장 함수·abi/bytes/string 멤버·한정 타입 이름."""
        if _wrap_arg(e) is not None or self.struct_ctor(e) is not None:
            return True
        fn = IrWalk.callee_expr(e)
        if _is_ident(fn):
            nm = str(fn.identifier)
            if _TYPE_WORD.fullmatch(nm) or nm in self.h.type_names:
                return True
            return nm in _BUILTIN_CALLS and self.root_of(nm, ctx) is None and not self.h.callees(e, ctx.fn, self._vis(ctx))
        if _is_member(fn) and _is_ident(_base(fn)):
            bn = str(_base(fn).identifier)
            return self.root_of(bn, ctx) is None and (bn in ("abi", "bytes", "string") or f"{bn}.{fn.member}" in self.h.type_names)
        return False

    def _ir_view_iface(self, e, ctx):
        """(통째) e 가 view·pure interface 조회면 그 interface 이름, 아니면 None. 내부 호출(후보가 있음)·주소 저수준 호출은 아니다."""
        fn = IrWalk.callee_expr(e)
        if not _is_member(fn) or self.h.callees(e, ctx.fn, self._vis(ctx)):
            return None
        recv = _base(fn)
        if (fn.member in _LOWLEVEL or fn.member in ("push", "pop")) and not self._typed_recv(recv, ctx):
            return None
        iname = self.h.iface(recv, ctx.fn, self._vis(ctx))
        if iname is None:
            return None
        fns = self.h.iface_fns(iname, fn.member)
        return iname if fns and any(self.h.is_view(c) for c in fns) else None

    def _ir_sig(self, fns, m, args, named, ctx):
        """(통째, 이름 결함 2 판) 부르는 함수의 서명 σ — 인자 수(이름 붙인 인자는 이름 집합)가 맞는 선언들의 σ 가 하나면 그것,
        여럿이면 인자의 정적 타입(ABI 글)이 맞는 것 하나. 못 정하면 ""."""
        n = len(args) + len(named)
        cs = [c for c in fns if len(getattr(c, "parameters", None) or ()) == n
              and (not named or sorted(named) == sorted(getattr(c, "parameters", None) or ()))]
        sigs = {}
        for c in cs:
            sg = self.h.abi_sig(c, m)
            if sg is not None:
                sigs.setdefault(sg, c)
        if len(sigs) == 1:
            return next(iter(sigs))
        if not sigs:
            return ""
        tf = getattr(self.h, "type_of", None)
        if tf is None or named:
            return ""
        ats = [self.h.abi_of(tf(a, ctx.fn, self._vis(ctx))) for a in args]
        if any(t is None for t in ats):
            return ""
        hit = [sg for sg in sigs if sg[sg.index("(") + 1:-1].split(",") == ats or (not ats and sg.endswith("()"))]
        return hit[0] if len(hit) == 1 else ""

    def _call(self, e, ctx, g):
        wa = _wrap_arg(e)
        if wa is not None:
            return self.ex(wa, ctx, g)                      # (UDVT) wrap·unwrap — 인자를 실행하고 그 값(값을 바꾸지 않는 형변환)
        fn = IrWalk.callee_expr(e)
        args = list(getattr(e, "arguments", None) or [])
        named = dict(getattr(e, "named_arguments", None) or {})
        for o in IrWalk.call_options(e):
            _v, g = self.ex(o, ctx, g)
        # 형변환·구조체 생성·내장 함수
        if _is_ident(fn):
            nm = str(fn.identifier)
            if _TYPE_WORD.fullmatch(nm) or nm in self.h.type_names:
                b = self._value_cast_base(e, ctx) if len(args) == 1 else None
                v, g = self.ex(b if b is not None else args[0], ctx, g) if len(args) == 1 else (STARV, g)
                if b is not None and isinstance(v, frozenset):
                    return v, g                 # 값을 바꾸지 않는 형변환 사슬은 이름에서 뺀다(검증 2026-12-23 — 같은 칸이 두 이름을 갖지 않게)
                return (_combine([v], lambda c: f"{nm}({c[0]})") if isinstance(v, frozenset) else STARV), g
            if nm in _BUILTIN_CALLS and self.root_of(nm, ctx) is None and not self.h.callees(e, ctx.fn, self._vis(ctx)):
                for a in args:
                    _v, g = self.ex(a, ctx, g)
                return STARV, g
        if _is_member(fn) and _is_ident(_base(fn)) and f"{_base(fn).identifier}.{fn.member}" in self.h.type_names \
                and self.root_of(str(_base(fn).identifier), ctx) is None:
            q = f"{_base(fn).identifier}.{fn.member}"
            v, g = self.ex(args[0], ctx, g) if len(args) == 1 else (STARV, g)
            return (_combine([v], lambda c: f"{q}({c[0]})") if isinstance(v, frozenset) else STARV), g
        if self.struct_ctor(e) is not None:
            for a in list(args) + list(named.values()):
                _v, g = self.ex(a, ctx, g)
            return STARV, g
        if _is_member(fn):
            b = _base(fn)
            bn = str(b.identifier) if _is_ident(b) else None
            # (2026-12-23, regress_v23t — IT(address(7)).transfer(…) 가 IReturn 표에 없었다) 배열 push·pop 과 주소의 저수준 호출은
            #   이름이 아니라 받는 쪽 타입으로 가른다 — interface·컨트랙트 타입 받는 쪽의 transfer·send·call·push 는 그 타입의 함수다
            typed = self._typed_recv(b, ctx)
            if fn.member in ("push", "pop") and not typed and self.places(b, ctx, g) is not None and not self.h.callees(e, ctx.fn, self._vis(ctx)):
                g = self._ex_place(b, ctx, g)
                vs = []
                for a in args:
                    v, g = self.ex(a, ctx, g)
                    vs.append(v)
                return self.push_pop(b, fn.member, vs, ctx, g)
            if fn.member in _LOWLEVEL and not typed and not self.h.callees(e, ctx.fn, self._vis(ctx)):
                _v, g = self.ex(b, ctx, g)
                for a in args:
                    _v, g = self.ex(a, ctx, g)
                if fn.member in ("delegatecall", "callcode"):
                    g = g.copy()
                    g.havoc_all_state()                     # 설계 2-9 — sstore 와 같다
                return STARV, g
            if bn in ("abi", "bytes", "string") and self.root_of(bn, ctx) is None:
                for a in args:
                    _v, g = self.ex(a, ctx, g)
                return STARV, g
        raw = list(self.h.callees(e, ctx.fn, self._vis(ctx)))
        # (3 차 묶음 B1, 2026-12-24 — P2 단위 시험 f9 가 찾음, LOG_impl 이어서 83·87) 본문 없는 함수(abstract virtual 등 has_body False)는 그래프가
        #   있어도 들어가지 않는다 — 아래 "본문 없는 내부 함수" 갈래(비-view 면 상태 전체 ★)로. 해석기(Evaluation _unimplemented_call_summary)와 같다.
        #   예전엔 graph 유무로만 갈라 빈 본문을 걸어 깃발이 서지 않고 뒤의 상태 읽기를 입력 칸으로 냈다
        cands = [(c, r) for c, r in raw if IrWalk.has_body(c)]
        is_this = _is_member(fn) and self.h.is_self_call(_base(fn))
        if raw and not cands:
            # 본문 없는 내부 함수(D2-37 요약) — 들어가지 않는다(설계 2-8)
            if any("storage" in (self.h.ret_kinds(c) or []) for c, _r in raw):
                ctx.callwhy[(id(ctx.cur_node), id(e))] = "skipped_call"      # storage 참조를 돌려주는 호출만(감사 — I123)
            for a in list(args) + list(named.values()):
                _v, g = self.ex(a, ctx, g)
            return STARV, self.unfollowed(e, ctx, g, view=all(self.h.is_view(c) for c, _r in raw),
                                          by_value=self._by_value(raw, list(args), dict(named)))
        if not cands:
            # 외부 호출(interface·컨트랙트 타입·주소) — Γ 를 바꾸지 않는다(DECISIONS C-3, 설계 2-9). 값: interface 조회면 그 글.
            recv = _base(fn) if _is_member(fn) else None
            site = (id(ctx.cur_node), id(e))
            # (통째 고침, IRETURN_WHOLE_DESIGN 2.1 — 사용자 결정 2026-12-26) view·pure interface 조회의 받는 쪽·인자는 조회에만 쓰이면 읽기로 세지
            #   않는다(호출 자리마다 통짜 slot). 안의 효과 있는 부분식(쓰기·내부 호출)은 call·ex 가 깊이를 0 으로 두어 지금처럼 센다.
            viface = self._ir_view_iface(e, ctx) if recv is not None else None
            outer, osite = ctx.ir_depth, ctx.ir_site
            if viface is not None:
                ctx.ir_depth, ctx.ir_site = outer + 1, site
            try:
                rv = frozenset()
                if recv is not None:
                    # (통째 고침, IRETURN_NAME_DEFECT 2 판) 받는 쪽은 값 자리와 같은 길로 셈한다 — 값을 바꾸지 않는 형변환(주소에 대한
                    #   interface·컨트랙트 캐스트 포함)은 call 의 형변환 갈래가 지운다. 예전엔 받는 쪽 캐스트만 남겨 `token = I(u); token.f()` 와
                    #   `I(u).f()` 가 다른 이름이었다. 호출의 정체 = (받는 주소 s, 서명 σ, 인자) — interface 이름은 넣지 않는다.
                    rv, g = self.ex(recv, ctx, g)
                avs = []
                for a in list(args) + [named[k] for k in named]:
                    v, g = self.ex(a, ctx, g)
                    avs.append(v if isinstance(v, frozenset) else STARV)
            finally:
                ctx.ir_depth, ctx.ir_site = outer, osite
            iname = self.h.iface(recv, ctx.fn, self._vis(ctx)) if recv is not None and isinstance(rv, frozenset) else None
            if iname is not None:
                m = fn.member
                fns = self.h.iface_fns(iname, m)
                if named:
                    # (2026-12-23, regress_v23t — 이름 붙인 인자 지점이 표에 없었다) 키의 인자는 선언 순서로 — `ext({b: x, a: 2})` 와
                    #   `ext(2, x)` 는 같은 호출이라 같은 칸이다. 파라미터 이름이 맞는 선언이 하나로 정해지지 않으면 인자를 ★ 로(이름 없는 지점 `<?>`)
                    ps = {tuple(getattr(c, "parameters", None) or ()) for c in fns}
                    ps = [p for p in ps if sorted(p) == sorted(named)]
                    pos = {k: len(args) + i for i, k in enumerate(named)}
                    avs = [avs[pos[k]] for k in ps[0]] if len(ps) == 1 else [STARV] * len(avs)
                view = any(self.h.is_view(c) for c in fns)
                sig = self._ir_sig(fns, m, list(args), dict(named), ctx) if view else None
                rets = None
                if view and sig:
                    rr = {tuple(r) if r is not None else None for r in (self.h.abi_returns(c) for c in fns if self.h.abi_sig(c, m) == sig)}
                    rets = list(next(iter(rr))) if len(rr) == 1 and None not in rr else None
                ctx.ireturn[site] = (ctx.cur_node, e, rv, tuple(avs), m)
                ctx.ireturn_iface[site] = iname
                ctx.ireturn_meta[site] = {"sig": sig, "rets": rets, "view": view, "arg_only": view and outer > 0}
                if not view:
                    # (2026-12-23) view·pure 가 아닌 함수의 결과는 칸이 아니고(ireturn_rejected, M5) 부를 때마다 다를 수 있다 — 같은 글이
                    #   같은 값이라는 Γ 의 약속을 지킬 수 없으므로 이름을 주지 않는다. 지점은 표에 남긴다(실행이 찾는다, 칸 없음 → 보통 외부 호출)
                    return STARV, g
                # (2026-12-23) 호출 결과의 이름 = 그 지점의 칸 키.
                #   (이어서 187, 설계 2.3-3 — 검증 2026-12-26 결함 고침) 칸 키는 표 전체를 본 뒤에 정해진다(같은 글의 서명 붙임 `{σ}`·반환 모양이 갈린
                #   자리·사슬마다 다른 키·이름 없는 자리의 `글#k`). 그래서 결과는 자리마다 자리표시 글로 두고, 칸 도출(start_slots·engine_api)이
                #   site_names 로 최종 키로 바꾼다. 이름 없는 자리의 결과도 이제 이름이다 — 열쇠에 들면 `mp[t.v(list[i])#1]`(예전엔 ★ → 전체 칸 `mp`).
                #   바깥 조회의 인자 안(arg_only)은 칸이 없으므로 예전대로 키 글 | ★(바깥 조회의 이름이 그것으로 정해진다).
                key = ireturn_text(rv, tuple(avs), m, sig)
                if outer > 0:
                    if key is not None:
                        _note_self(key)     # (v23 출처) 호출 결과의 글 = 그 지점의 칸 이름 — 안쪽 키는 넣지 않는다(바깥 키만)
                    return (frozenset({key}) if key is not None else STARV), g
                # 자리표시는 (사슬, 노드, 식)마다 = 칸 표 기록마다 — 다른 사슬로 들어온 같은 callee 는 다른 자리표시라 기록마다 최종 키가 정해진다
                #   (인자가 다르면 다른 slot, 사용자 결정 §162 — 최종 키는 ireturn_final_keys 가 정함). (이어서 189) 예전 (id(문맥), id(식)) 은
                #   반복에서 다시 걷는 callee 의 문맥이 바퀴마다 새것이라 바퀴마다 새 자리표시 → 새 열쇠가 쌓여 고정점이 서지 않았다(test_site_tok_loop).
                #   memo 적중으로 한 문맥을 다른 사슬이 나눠 쓰면 처음 사슬의 자리표시를 쓴다 — 두 사슬의 최종 키가 다르면 site_names 가 멈춘다.
                tok = self.site_tok.setdefault((ctx.chain, ctx.cur_node, e), f"{SITE_TOK}{len(self.site_tok)}{SITE_TOK}")
                ctx.ireturn_meta[site]["tok"] = tok
                _note_self(tok)
                return frozenset({tok}), g
            if self.h.unfollowed_internal(e, ctx.fn):
                ctx.callwhy[(id(ctx.cur_node), id(e))] = "skipped_call"
                site = (id(ctx.fn), id(e))
                if site not in self._fnvar_seen:
                    self._fnvar_seen.add(site)
                    al = list(getattr(e, "arguments", None) or []) + list((getattr(e, "named_arguments", None) or {}).values())
                    self.p2_net["fnvar_sites"] += 1
                    self.p2_net["fnvar_args"] += len(al)
                    self.p2_net["fnvar_value_args"] += sum(1 for a in al if self._arg_is_value(a, ctx))
                g = self.unfollowed(e, ctx, g, view=False)
            return STARV, g
        # 받는 쪽 → 인자 차례(using-for 라이브러리는 인자 → 받는 쪽이지만 Γ 로는 같다 — 받는 쪽은 자리로만 쓰인다)
        recv_e = _base(fn) if _is_member(fn) else None
        outs = []
        ext = ctx.ext
        if is_this:
            ext = {"sender": frozenset({"address(this)"}), "value": frozenset({"0"}), "data": STARV, "sig": STARV}
            for k, o in (getattr(e.function, "options", None) or {}).items() if getattr(e.function, "context", None) == IrWalk.OPTION else ():
                if k == "value":
                    ext["value"] = self.val(o, ctx, g)
        # 인자를 먼저 평가해 Γ 를 정한다(같은 Γ 에서 후보마다 들어간다). storage 참조 파라미터에 묶이는 인자(모든 후보에서)는
        #   위치로만 쓰인다 — 그 식은 읽지 않고 안의 열쇠만 읽는다(설계 12 절 4 (나), 지금 scan_location 과 같은 뜻).
        loc = self._location_args(cands, args, named)
        lib_recv = any(r is not None for _c, r in cands)

        def one(a, g):
            if id(a) in loc:
                self._loc(a, ctx)
                return STARV, self._ex_place(a, ctx, g)
            if self._active(a):
                return self.ex(a, ctx, g)
            return self.val(a, ctx, g), g
        recv_v = None
        # 차례(CallOnce._call): 보통은 받는 쪽 → 인자, using-for 라이브러리 함수는 인자 → 받는 쪽
        if recv_e is not None and not lib_recv and self._active(recv_e):
            _v, g = self.ex(recv_e, ctx, g)
        argv = []
        for a in args:
            v, g = one(a, g)
            argv.append(v)
        nargv = {}
        for k, a in named.items():
            v, g = one(a, g)
            nargv[k] = v
        if recv_e is not None and lib_recv:
            recv_v, g = one(recv_e, g)               # 받는 쪽이 값 파라미터면 읽기다(`bal[a].add(5)` 의 bal[a])
        g0 = g
        mems = []                                   # ((라)) 후보마다 돌려준 memory 객체(memret) — 재귀로 들어가지 않으면 None(모름)
        for callee, recv in cands:
            if id(callee) in self.active:
                if "storage" in (self.h.ret_kinds(callee) or []):
                    ctx.callwhy[(id(ctx.cur_node), id(e))] = "skipped_call"
                outs.append((self.unfollowed_effects(callee, g0, ctx, args, named, recv), (STARV,)))
                mems.append(None)
                continue
            ps = list(getattr(callee, "parameters", None) or [])
            exprs, vals = [None] * len(ps), [None] * len(ps)
            off = 0
            if recv is not None and len(ps) == len(args) + len(named) + 1:
                exprs[0], off = recv, 1
                vals[0] = recv_v if recv_v is not None else self.val(recv, ctx, g0, record=False)
            for i, a in enumerate(args):
                if off + i < len(ps):
                    exprs[off + i], vals[off + i] = a, argv[i]
            for k, a in named.items():
                if k in ps:
                    exprs[ps.index(k)], vals[ps.index(k)] = a, nargv[k]
            sub, sub_exit = self.enter(callee, g0, dict(zip(ps, zip(exprs, vals))), "call", ext=ext if is_this or ctx.ext else None,
                                       caller=ctx, site=(ctx.cur_node, e, callee))
            ctx.calls[(id(ctx.cur_node), id(e), id(callee))] = sub   # 노드까지 — do-while 의 앞 바퀴 사본은 같은 식 객체를 나눠 쓴다
            ctx.call_at[(id(ctx.cur_node), id(e), id(callee))] = (ctx.cur_node, e, callee)
            outs.append((sub_exit, sub.ret if sub.ret is not None else (STARV,)))
            mr_ = getattr(sub, "memret", None)
            if is_this and mr_ is not None:
                # `this.f()` 는 외부 호출 — 돌려준 memory 는 ABI 로 풀어 새로 만든 사본이라 인자의 별칭이 아니다(값은 같다)
                mr_ = tuple(None if m is None else MemRet(m.ents, m.weak, m.alias if m.alias is TOP else frozenset()) for m in mr_)
            mems.append(mr_)
        if any(k == "memory" for callee, _r in cands for k in (self.h.ret_kinds(callee) or [])):
            ctx.callmem[(id(ctx.cur_node), id(e))] = mems
        g = outs[0][0]
        for gx, _r in outs[1:]:
            g = Gamma.join(g, gx)
        merged = self._merge_rets([r for _g, r in outs]) or (STARV,)
        return (merged[0] if len(merged) == 1 else merged), g

    def _location_args(self, cands, args, named):
        """모든 후보에서 storage 참조 파라미터에 묶이는 인자(using-for 받는 쪽 포함)의 id 들 — engine_api.location_args 와 같은 규칙."""
        per = None
        for callee, recv in cands:
            ps = list(getattr(callee, "parameters", None) or [])
            exprs = [None] * len(ps)
            off = 0
            if recv is not None and len(ps) == len(args) + len(named) + 1:
                exprs[0], off = recv, 1
            for i, a in enumerate(args):
                if off + i < len(ps):
                    exprs[off + i] = a
            for k, a in named.items():
                if k in ps:
                    exprs[ps.index(k)] = a
            mine = {id(a) for p, a in zip(ps, exprs) if a is not None and self.h.ref_kind(callee, p) == "storage"}
            per = mine if per is None else per & mine
        return per or set()

    def push_pop(self, b, member, vs, ctx, g):
        paths = self.places(b, ctx, g)
        ctx.lens[(id(ctx.cur_node), id(b))] = (b, g)
        ctx.at_node[(id(ctx.cur_node), id(b))] = ctx.cur_node
        ctx.at_sh[(id(ctx.cur_node), id(b))] = ctx.cur_sh
        ctx.at_dt[(id(ctx.cur_node), id(b))] = ctx.cur_dt
        if paths is None:
            g = g.copy()
            g.havoc_all_state()
            return STARV, g
        g = g.copy()
        sgn = "+" if member == "push" else "-"
        for p in paths:
            ln = self.read_place([tuple(p) + (("m", "length"),)], g)
            nl = _combine([ln], lambda c: _CF.fold(c[0], sgn, "1", "uint256")
                          or f"{IrWalk.operand(c[0], sgn, False)} {sgn} 1")                  # (상수식 접기) 길이는 uint256
            if len(paths) == 1:
                g.resize(tuple(p), nl)
            else:
                g.weak_write(tuple(p) + (("m", "length"),), nl)
                g.weak_write(tuple(p) + (("k", ANY),), STARV)
        return STARV, g

    def unfollowed(self, e, ctx, g, view, by_value=frozenset()):
        """본문을 따라가지 않는 내부 호출(설계 2-8): view·pure 가 아니면 상태 전체, 넘긴 storage·memory 참조 경로에 ★ 를 약하게.
        by_value = 값 타입 파라미터로 넘어가는 인자 식의 id(후보 모두에서 — _by_value). 그 인자는 복사로 넘어가 callee 가 부르는 쪽 변수를 바꿀 수 없으므로
        ★ 를 쓰지 않는다(3 차 묶음 뒤 고침, 검증 58 절 2 — 예전엔 비-view 면 인자 자리 모두에 써서 `doTransferIn(minter, …)` 뒤 Γ(minter) = {minter, ★},
        `accountTokens[minter]` 의 열쇠가 이름을 잃어 전체 칸이 됐다. 해석기는 minter 를 그대로 둔다)."""
        g = g.copy()
        if not view:
            g.havoc_all_state()
        for a in list(getattr(e, "arguments", None) or []) + list((getattr(e, "named_arguments", None) or {}).values()):
            if id(a) in by_value or self._arg_is_value(a, ctx):
                continue
            ps = self.places(a, ctx, g) if isinstance(a, Expression) else None
            if ps:
                for p in ps:
                    if not view or ("&" + p[0]) in g.ptr:
                        g.weak_write(tuple(p), STARV)     # 그 자리와 그 아래에 ★ 를 더한다(자기 시작 값은 남는다)
        return g

    def _arg_is_value(self, a, ctx):
        """(검증 59 절 2) 인자 식 a 의 정적 타입이 값 타입인가 — 값 타입은 복사로 넘어가 callee 가 부르는 쪽 변수를 바꿀 수 없다(받는 쪽 타입을 몰라도
        된다). 훅(type_of·is_value_type)이 없거나 타입을 모르면 거짓(넓게)."""
        to, isv = getattr(self.h, "type_of", None), getattr(self.h, "is_value_type", None)
        if to is None or isv is None or not isinstance(a, Expression):
            return False
        t = to(a, ctx.fn, self._vis(ctx))
        return t is not None and bool(isv(t))

    def _by_value(self, cands, args, named):
        """인자 식 가운데 후보(callee, 받는 쪽) 모두에서 값 타입 파라미터로 넘어가는 것의 id 모음. 훅 is_value_param 이 없거나 파라미터 수가 맞지 않거나
        이름 붙은 인자의 파라미터가 없으면 그 인자는 넣지 않는다(예전 규칙 — 넓게)."""
        isv = getattr(self.h, "is_value_param", None)
        if isv is None or not cands:
            return frozenset()
        out = None
        for c, recv in cands:
            ps = list(getattr(c, "parameters", None) or [])
            off = 1 if recv is not None and len(ps) == len(args) + len(named) + 1 else 0
            mine = set()
            if len(ps) == off + len(args) + len(named):
                for i, a in enumerate(args):
                    if isv(c, ps[off + i]):
                        mine.add(id(a))
                for k, a in named.items():
                    if k in ps and isv(c, k):
                        mine.add(id(a))
            out = mine if out is None else (out & mine)
        return frozenset(out or ())

    def unfollowed_effects(self, callee, g, ctx, args, named, recv):
        e = Expression(arguments=list(args) + ([recv] if recv is not None else []), named_arguments=dict(named))
        return self.unfollowed(e, ctx, g, view=self.h.is_view(callee), by_value=self._by_value([(callee, recv)], list(args), dict(named)))

    # ── 함수 하나 지나가기 ─────────────────────────────────────────
    def _gkey(self, g):
        def fz(v):
            return ("T",) if v is TOP else tuple(sorted(v))
        return (tuple(sorted((tuple(map(str, k)), fz(v)) for k, v in g.vals.items())),
                tuple(sorted((r, tuple(sorted((tuple(map(str, p)), fz(v)) for p, v in s))) for r, s in g.weak.items())),
                g.all_state_top,
                tuple(sorted((k, fz(v) if v is TOP else tuple(sorted(map(str, v)))) for k, v in g.ptr.items())),
                tuple(sorted(tuple(map(str, p)) for p in g.fresh)))        # (이어서 156)

    # (v23 결함 P, 2026-12-23 검증 40 절 3 — 설계 10 절 1-1) memo 열쇠는 callee 가 볼 수 있는 Γ 만 담는다. callee 는 부르는 쪽의 값 지역·
    #   storage 포인터 지역을 이름으로 볼 수 없고 바꾸지도 못한다(이름 풀기는 callee 문맥의 뿌리, storage 인자는 들어갈 때 경로로 묶여 자기
    #   파라미터 뿌리에 있다, Yul·모르는 쓰기가 도는 것은 상태와 memory 뿌리뿐, 나갈 때 지우는 것은 자기 뿌리뿐). 그래서 열쇠 = 파라미터를 묶은
    #   뒤의 Γ 에서 "다른 문맥의 지역 가운데 memory 객체가 아닌 뿌리" 를 뺀 것. 예전엔 Γ 전체를 넣어 같은 callee·같은 인자라도 부른 곳·
    #   반복 바퀴마다 다시 걸었다(FlashLoanLogic rayMul 1,573 번 = 서로 다른 Γ 1,573, 묶음 9 — 이어서 76).
    def _foreign(self, r, ptr, own):
        """뿌리 r 이 다른 문맥의 지역이고 memory 객체가 아닌가 — 열쇠·효과에서 빼는 것(부르는 쪽 것을 그대로 둔다)."""
        return r.startswith(LOCAL) and not r.startswith(own) and ("&" + r) not in ptr

    YUL_MARK = "\x00YUL"          # (P3) state_names 가 닿는 함수에 Yul 이 있으면 넣는 표시
    GLOBAL_ROOTS = frozenset({"msg", "block", "tx"})

    def _out_f(self, r, K, ptr=None):
        """(P2·P3) 뿌리 r 이 지역이 아니고(상태·대상 파라미터·msg/block/tx) memory 객체도 아니며 발자국 K 밖인가 — 열쇠에서 빼고, 효과는 지금
        Γ 것을 둔다. K 가 None 이면 전체(빼지 않음). (P3 고침 — sweep 그물이 찾음, LOG_impl 이어서 85) 대상의 memory 파라미터(이름 그대로의
        뿌리이면서 memory 객체 — run_target 이 "&"+이름 을 둔다)는 memory 규칙(M)을 따른다 — 예전엔 K 로 분류해 별칭으로 닿는 callee 마다 그물이 걸렸다."""
        if K is None or r.startswith(LOCAL):
            return False
        if ptr is not None and ("&" + r) in ptr:
            return False
        return r.lstrip(SHADOW) not in K

    def _footprint(self, fn, g, ctx, binds):
        """(P2·P3, 설계 10 절 1-1) 지역이 아닌 뿌리의 발자국 K = S ∪ P ∪ G 와 Yul 표시.
        S = fn 과 닿는 함수·modifier 본문·modifier 인자·노드 식 필드에 식별자·멤버 이름으로 나오는 상태변수(훅 state_names, 넓게).
        P = 묶은 뒤 자기 storage 파라미터의 ptr 경로 뿌리(상태변수이거나 대상 파라미터 — callee 는 대상 파라미터를 이름으로 볼 수 없고 묶인
        경로로만 닿는다). G = 같은 걷기에서 식별자로 나오는 msg·block·tx(Yul 이 있으면 셋 모두).
        반환 (K | None, yul). None(전체): 훅이 없거나 None, storage 파라미터가 가리킬 곳을 모름(TOP), 경로 뿌리가 지역."""
        if not P2:
            return None, True
        sn = getattr(self.h, "state_names", None)
        S = sn(fn) if sn is not None else None
        if S is None:
            return None, True
        yul = self.YUL_MARK in S
        P = set()
        for p in binds:
            if self.h.ref_kind(fn, p) != "storage":
                continue
            v = g.ptr.get(ctx.root(p))
            if v is None or v is TOP:
                return None, yul
            for path in v:
                r0 = path[0]
                if not isinstance(r0, str) or r0.startswith(LOCAL):
                    return None, yul
                P.add(r0.lstrip(SHADOW))
        K = (frozenset(S) - {self.YUL_MARK}) | frozenset(P)
        if yul:
            K |= self.GLOBAL_ROOTS
        return K, yul

    def _mfoot(self, g, own, yul):
        """(P3, 설계 10 절 1-1) memory 발자국 M: 자기 문맥의 memory 뿌리(memory 파라미터·반환)에서 시작해 별칭 모음(ptr 의 "&"+뿌리)을 따라
        전이적으로 닫는다. None(전체): 끄개가 꺼짐, 닿는 함수에 Yul 이 있음(Yul builtin 이 모든 memory 뿌리에 ★), 닫다가 TOP 별칭을 만남
        (그 뿌리로 쓰면 다른 memory 뿌리 모두에 ★ — write_paths). memory 구조체 필드·배열 원소의 참조는 엔진이 TOP 별칭으로 두므로 여기서
        전체가 되거나, 걸음 안에서 생기면 그물(mem·mem_exit)이 잡는다."""
        if not P2 or yul:
            return None
        todo = [k[1:] for k in g.ptr if k.startswith("&" + own)]
        M = set()
        while todo:
            x = todo.pop()
            if x in M:
                continue
            M.add(x)
            A = g.ptr.get("&" + x)
            if A is TOP:
                return None
            if A:
                todo.extend(A)
        return frozenset(M)

    def _out_m(self, r, ptr, own, M):
        """(P3) 뿌리 r 이 다른 문맥의 memory 객체이고 M 밖인가 — 열쇠에서 빼고, 효과는 지금 Γ 것을 둔다."""
        return (M is not None and not r.startswith(own) and ("&" + r) in ptr and r not in M)

    def _excl(self, r, ptr, own, K, M):
        return self._foreign(r, ptr, own) or self._out_f(r, K, ptr) or self._out_m(r, ptr, own, M)

    def _pkey(self, g, own, K=None, M=None):
        """callee 가 볼 수 있는 Γ 의 열쇠 — 자기 문맥 번호(own)는 고정 글로 바꾼다(문맥마다 번호가 새로 붙는다). (P2·P3) K 밖 지역 아닌 뿌리와
        M 밖 memory 뿌리는 뺀다."""
        nm = LOCAL + "#:"

        def t(x):
            return str(x).replace(own, nm)

        def pt(p):
            return tuple([t(p[0])] + ["%s\x1d%s" % (a, t(b)) for a, b in p[1:]])

        def fz(v):
            return ("T",) if v is TOP else tuple(sorted(t(x) for x in v))

        def fp(v):
            return ("T",) if v is TOP else tuple(sorted(t(x) if isinstance(x, str) else pt(x) for x in v))
        vals = tuple(sorted((pt(k), fz(v)) for k, v in g.vals.items() if not self._excl(k[0], g.ptr, own, K, M)))
        weak = tuple(sorted((t(r), tuple(sorted((pt(p), fz(v)) for p, v in s))) for r, s in g.weak.items()
                            if not self._excl(r, g.ptr, own, K, M)))
        ptr = tuple(sorted((t(k), fp(v)) for k, v in g.ptr.items()
                           if (k.startswith("&") and not self._out_m(k[1:], g.ptr, own, M)) or (not k.startswith("&") and not self._foreign(k, g.ptr, own))))
        fresh = tuple(sorted(pt(p) for p in g.fresh if not self._excl(p[0], g.ptr, own, K, M)))   # (이어서 156) callee 가 볼 수 있는 자리만
        return vals, weak, g.all_state_top, ptr, fresh

    def _apply(self, cur, done, K=None, M=None, havocked=True):
        """memo 의 효과를 지금 Γ 에 — 부르는 쪽(다른 문맥)의 값·포인터 지역, (P2·P3) K 밖 지역 아닌 뿌리, M 밖 memory 뿌리는 지금 Γ(cur) 그대로,
        나머지(K 안·M 안·깃발)는 memo 문맥이 나갈 때의 Γ(done). 열쇠가 같으므로 done 의 그 부분 = 지금 Γ 로 걸었을 때의 결과다. 두 쪽이 같은
        뿌리를 다르게 보면(있어선 안 됨) None — 부르는 쪽은 다시 걷는다."""
        out = Gamma(all_state_top=done.all_state_top)
        own = "\x00no-own"
        # (이어서 156) fresh: 발자국 안은 memo 문맥이 나갈 때의 것, 밖은 지금 것 — callee 가 깃발을 세웠으면(havocked) 밖의 것도 ★ 를 받으므로 버린다
        out.fresh = frozenset(p for p in done.fresh if not self._excl(p[0], done.ptr, own, K, M)) | (
            frozenset() if havocked else frozenset(p for p in cur.fresh if self._excl(p[0], cur.ptr, own, K, M)))
        out.hcount = cur.hcount + (1 if havocked else 0)
        for k, v in cur.vals.items():
            if self._excl(k[0], cur.ptr, own, K, M):
                out.vals[k] = v
        for k, v in done.vals.items():
            if not self._excl(k[0], done.ptr, own, K, M):
                if k in out.vals:
                    return None
                out.vals[k] = v
        for r, s in cur.weak.items():
            if self._excl(r, cur.ptr, own, K, M):
                out.weak[r] = s
        for r, s in done.weak.items():
            if not self._excl(r, done.ptr, own, K, M):
                if r in out.weak:
                    return None
                out.weak[r] = s
        for k, v in cur.ptr.items():
            if (not k.startswith("&") and self._foreign(k, cur.ptr, own)) or (k.startswith("&") and self._out_m(k[1:], cur.ptr, own, M)):
                out.ptr[k] = v
        for k, v in done.ptr.items():
            if (k.startswith("&") and not self._out_m(k[1:], done.ptr, own, M)) or (not k.startswith("&") and not self._foreign(k, done.ptr, own)):
                if k in out.ptr:
                    return None
                out.ptr[k] = v
        return out

    def _akey(self, fn):
        """재귀 판정이 같아야 같은 걸음이다 — 지금 들어가 있는 함수 가운데 fn 에서 닿을 수 있는 것(옛 스캔 enqueue 의 path & reach(f) 와 같은 규칙).
        닿는 함수를 모르면 들어가 있는 함수 전부."""
        reach = getattr(self.h, "reach_ids", None)
        act = frozenset(self.active)
        if reach is None:
            return tuple(sorted(act))
        try:
            return tuple(sorted(act & reach(fn)))
        except Exception:                       # noqa: BLE001 — 모르면 넓게
            return tuple(sorted(act))

    def enter(self, fn, g, binds, kind, ext=None, caller=None, site=None):
        """fn 을 Γ g 와 파라미터 묶음 binds{p: (식, 값)} 로 지나간 문맥과 나갈 때의 Γ. 같은 (함수, 파라미터를 묶은 뒤 callee 가 볼 수 있는 Γ,
        묶음, msg, 재귀 판정) 이면 한 번 걷고, 다시 오면 그 효과를 지금 Γ 에 적용한다(설계 10 절 1-1). 반환 (문맥, 나갈 때의 Γ)."""
        bkey = tuple(sorted((p, None if v is None else tuple(sorted(v)) if isinstance(v, frozenset) else str(v),
                             id(x) if x is not None else None) for p, (x, v) in binds.items()))
        g_in = g
        ctx = Ctx(fn, kind, ext=ext)
        self.ctx_by_tag[ctx.tag] = ctx
        # (이어서 189) site = 부르는 자리 (노드, 호출식, callee) — 사슬은 부르는 문맥의 사슬 + 이 자리(칸 표 ireturn_table 의 path 와 같은 차례)
        ctx.chain = (caller.chain + (site,)) if (caller is not None and site is not None) else ()
        ctx.locs = set(self.h.locals(fn)) | set(p for p in (getattr(fn, "parameters", None) or []) if "\x1e" not in p) \
            | set(self.h.ret_names(fn))
        if kind == "target":
            ctx.locs -= set(self.target_params)
        ctx.plain_locs = self._plain_locals(fn, ctx.locs)
        g = g.copy()
        # 파라미터 묶기(들어갈 때) — 값은 Val, storage 참조는 경로, memory 는 별칭
        for p, (x, v) in binds.items():
            r = ctx.root(p)
            rk = self.h.ref_kind(fn, p)
            if rk == "storage":
                ps = self.places(x, caller, g) if (x is not None and caller is not None) else None
                g.ptr[r] = TOP if ps is None else frozenset(ps)
                if ps is None:
                    ctx.top_why[r] = self.top_reason(x, caller, g) if (x is not None and caller is not None) else "unknown"
            elif rk == "memory" and x is not None and caller is not None:
                g = self._bind_memory_arg(r, x, caller, g)
            else:
                g.write((r,), v if isinstance(v, frozenset) else STARV)
        for rn in self.h.ret_names(fn):
            rk = self.h.ref_kind(fn, rn)
            if rk == "storage":
                g.ptr[ctx.root(rn)] = TOP
                ctx.top_why[ctx.root(rn)] = "unassigned_return"      # 대입·Yul 로 정해지기 전
            elif rk == "memory":
                # (검증 80 절) 이름 있는 memory 반환 = 0 값 새 객체(멤버마다 0) — 예전엔 뿌리만 ★ 라 `r.b` 를 읽으면 ★
                vt = getattr(self.h, "var_type", None)
                g = self._zero_obj(ctx.root(rn), vt(fn, rn) if vt is not None else None, g)
            else:
                d = self.h.default_of(fn, rn)
                g.write((ctx.root(rn),), frozenset({d}) if d is not None else STARV)
        own = f"{LOCAL}{ctx.tag}:"
        # 대상 자신의 문맥은 다시 쓰이지 않고 자기 파라미터 뿌리를 이름으로 읽으므로 좁히지 않는다(그물도 걸지 않는다)
        K, yul = self._footprint(fn, g, ctx, binds) if kind != "target" else (None, True)
        M = self._mfoot(g, own, yul) if id(fn) not in self._m_all else None
        key = (id(fn), kind, self._pkey(g, own, K, M), bkey,
               None if ext is None else tuple(sorted((k, tuple(sorted(v))) for k, v in ext.items())), self._akey(fn))
        fname = getattr(fn, "function_name", None) or getattr(fn, "name", None) or "?"
        hit = self.memo.get(key)
        if hit is not None and hit.exit is not None:
            ex = self._apply(g_in, hit.exit, getattr(hit, "p2_F", None), getattr(hit, "p3_M", None), getattr(hit, "p2_havoc", True))
            if ex is not None:
                self.hits[fname] += 1
                # (P2 그물 1) 걷지 않은 걸음이 처음 걸음에서 닿은 뿌리를 바깥 걸음들의 모음에 더한다
                for s in _TOUCH.get() or ():
                    s.update(getattr(hit, "p2_touched", ()) or ())
                return hit, ex
        self.memo[key] = ctx
        ctx.p2_F, ctx.p3_M = K, M
        self.walks[fname] += 1
        mine = set()
        tok = _TOUCH.set((_TOUCH.get() or ()) + (mine,))
        self.active.append(id(fn))
        try:
            mods = self.h.mods(fn) if kind != "modifier" else []
            g_out, ret = self._through_mods(ctx, fn, mods, g)
        finally:
            self.active.pop()
            _TOUCH.reset(tok)
        ctx.p2_havoc = getattr(g_out, "hcount", g.hcount + 1) > g.hcount     # (이어서 156) 이 걸음이 상태 깃발을 세웠는가 — memo 를 다시 쓸 때
        ctx.p2_touched = frozenset(r for r in mine if not r.startswith(own))
        if K is not None or M is not None:
            # (P2·P3 그물) 처음 걸음이 발자국 밖에 닿았는가·발자국 밖 항목이 들어갈 때와 나갈 때 다른가 — 그러면 그 맥락은 memo 에 남기지
            #   않는다(늘 다시 걷는다). touch·exit = K 밖 상태·대상 파라미터, glob = K 밖 msg/block/tx, mem·mem_exit = 들어갈 때 있던 다른 문맥
            #   memory 뿌리 가운데 M 밖. 0 이 아니면 발자국의 정의에 구멍이 있다는 뜻이다(mem 은 걸음 안에서 TOP 별칭이 생긴 꼴도 센다)
            spread = {x[len(SPREAD):] for x in mine if x.startswith(SPREAD)}
            plain = {x for x in mine if not x.startswith(SPREAD)}
            bad_t = sorted(r for r in plain if self._out_f(r, K, g.ptr) and r not in self.GLOBAL_ROOTS)
            bad_g = sorted(r for r in plain if self._out_f(r, K, g.ptr) and r in self.GLOBAL_ROOTS)
            mem_in = {k[1:] for k in g.ptr if k.startswith("&") and not k[1:].startswith(own)}
            bad_m = sorted(r for r in plain if r in mem_in and M is not None and r not in M)

            def outside(gx, roots_f):
                return ({k: v for k, v in gx.vals.items() if roots_f(k[0])}, {r: s for r, s in gx.weak.items() if roots_f(r)})

            def nl_out(r):
                return self._out_f(r, K, g.ptr)

            def mem_out(r):
                return M is not None and r in mem_in and r not in M
            bad_e = outside(g, nl_out) != outside(g_out, nl_out)
            def mem_changed(r):
                return (({k: v for k, v in g.vals.items() if k[0] == r}, g.weak.get(r), g.ptr.get("&" + r))
                        != ({k: v for k, v in g_out.vals.items() if k[0] == r}, g_out.weak.get(r), g_out.ptr.get("&" + r)))
            changed = sorted(r for r in mem_in if mem_out(r) and mem_changed(r))
            # (P3, 설계 이어서 84 (나)·(라), 검증 52 절) M 밖 memory 의 닿음·바뀜 가운데 memory 뿌리기(564 의 별칭 TOP 쓰기·Yul — 표시 SPREAD)가 낸
            #   것은 설계된 꼴이라 mem_top 으로 세고(걸음 안에서 TOP 별칭이 생김 — 752·753·790), 그 함수는 이 흐름에서 이후 M = 전체로 둔다.
            #   표시가 없는 M 밖 닿음(mem)·바뀜(mem_exit)은 TOP 이 생긴 맥락이어도 M 정의의 구멍으로 센다
            m_spread = [r for r in bad_m if r in spread] + [r for r in changed if r in spread]
            m_hole = [r for r in bad_m if r not in spread]
            me_hole = [r for r in changed if r not in spread]
            bad_me = bool(changed)
            if m_spread:
                self._m_all.add(id(fn))
            if bad_t or bad_g or bad_m or bad_e or bad_me:
                self.memo.pop(key, None)
                self.p2_net["touch"] += bool(bad_t)
                self.p2_net["exit"] += bool(bad_e)
                self.p2_net["glob"] += bool(bad_g)
                self.p2_net["mem_top"] += bool(m_spread)
                self.p2_net["mem"] += bool(m_hole)
                self.p2_net["mem_exit"] += bool(me_hole)
                if len(self.p2_net["fns"]) < 50:
                    self.p2_net["fns"].append([fname, (bad_t + bad_g)[:5], bool(bad_e), len(m_hole), len(me_hole), len(m_spread)])
        # ((라)) 돌려준 memory 객체 — 숨은 반환 뿌리의 항목·약한 기록·별칭(이 문맥 뿌리는 나가면 없으므로 뺀다). 묶이지 않았으면(정상으로
        #   끝나는 길 없음) 모름. 별칭 모음이 접혀 ★ 를 담으면 모름(TOP)
        pre_ = f"{LOCAL}{ctx.tag}:"
        if kind not in ("target", "modifier") and "memory" in (self.h.ret_kinds(fn) or []):
            mr = []
            for i, k in enumerate(self.h.ret_kinds(fn) or []):
                rr = ctx.root(RETR + str(i))
                al = g_out.ptr.get("&" + rr) if k == "memory" else None
                if al is None:
                    mr.append(None)
                    continue
                if al is not TOP and STAR in al:
                    al = TOP
                if al is not TOP:
                    al = frozenset(a for a in al if not a.startswith(pre_))
                ents = tuple(sorted(((kk[1:], g_out.vals[kk]) for kk in g_out.vals.keys_of(rr)), key=lambda t: str(t[0])))
                wk = frozenset((q[1:], v) for q, v in g_out.weak.get(rr, ()))
                mr.append(MemRet(ents, wk, al))
            ctx.memret = tuple(mr)
        # 이 문맥의 지역은 나가면 없다
        pre = f"{LOCAL}{ctx.tag}:"
        g_out = g_out.copy()
        for r in {k[0] for k in g_out.vals} | set(g_out.weak) | {k for k in g_out.ptr}:
            rr = r[1:] if r.startswith("&") else r
            if rr.startswith(pre):
                g_out.drop_local(rr)
                g_out.ptr.pop("&" + rr, None)
        # (P3, 2026-12-24 — 단위 시험이 찾음, LOG_impl 이어서 85) 남는 memory 객체의 별칭 모음에서도 이 문맥의 뿌리 이름을 지운다 — 묶기(bind_memory)가
        #   부르는 쪽 객체의 별칭 모음에 자기 파라미터 뿌리를 더하는데 나갈 때 지우지 않아, 사라진 뿌리 이름이 부를 때마다 쌓이고(그 이름으로 약한 쓰기
        #   기록도 생겼다) memo 열쇠가 바퀴마다 달랐다. 사라진 뿌리는 이름으로 닿을 수 없으므로 지워도 읽기·칸은 같다
        for k in [k for k, v in g_out.ptr.items() if k.startswith("&") and v is not TOP and any(a.startswith(pre) for a in v)]:
            g_out.ptr[k] = frozenset(a for a in g_out.ptr[k] if not a.startswith(pre))
        ctx.exit, ctx.ret = g_out, ret
        return ctx, g_out

    def _bind_memory_arg(self, r, x, caller, g):
        """callee 의 memory 파라미터 r 을 호출 쪽 식 x(호출 쪽 문맥으로 읽음)에 묶는다 — memory 끼리면 별칭(설계 2-7)."""
        return self.bind_memory(r, x, caller, g)

    def _through_mods(self, ctx, fn, mods, g):
        """modifier 를 바깥부터 지나가고 `_` 자리에서 안쪽을 지나간다. 반환 (나갈 때 Γ, 값)."""
        if not mods:
            return self.body(ctx, fn, g, inner=None)
        (mfn, margs), rest = mods[0], mods[1:]
        # 인자는 함수에 들어올 때(대상 문맥에서) 계산한다 — 노드 밖이다(지점 표의 노드 번호 None, 실행의 ARGS 노드와 같게)
        ctx.cur_node = None
        binds = {}
        mps = list(getattr(mfn, "parameters", None) or [])
        for p, a in zip(mps, margs or []):
            v, g = self.ex(a, ctx, g)
            binds[p] = (a, v if isinstance(v, frozenset) else STARV)
        mctx = Ctx(mfn, "modifier", ext=ctx.ext)
        mctx.chain = ctx.chain          # (이어서 189) modifier 문맥은 그 함수와 같은 사슬(칸 표와 같게)
        self.ctx_by_tag[mctx.tag] = mctx
        ctx.modmap[len(self.h.mods(fn)) - len(mods)] = mctx     # 자리마다 마지막 것(고정점의 끝) — 앞 바퀴의 문맥은 버린다
        mctx.locs = set(self.h.locals(mfn)) | set(mps)
        mctx.plain_locs = self._plain_locals(mfn, mctx.locs)
        g = g.copy()
        for p, (a, v) in binds.items():
            rk = self.h.ref_kind(mfn, p)
            if rk == "storage":
                ps = self.places(a, ctx, g)
                g.ptr[mctx.root(p)] = TOP if ps is None else frozenset(ps)
                if ps is None:
                    mctx.top_why[mctx.root(p)] = self.top_reason(a, ctx, g)
            else:
                g.write((mctx.root(p),), v)
        inner_rets = []

        def inner(gi):
            go, rv = self._through_mods(ctx, fn, rest, gi)
            inner_rets.append(rv)
            return go
        g_out, _mret = self.body(mctx, mfn, g, inner=inner)
        rets = [r for r in inner_rets if r is not None]
        if self._skips_placeholder(mfn):
            rets.append(self._defaults(fn, ctx, g_out))
        pre = f"{LOCAL}{mctx.tag}:"
        g_out = g_out.copy()
        for r0 in {k[0] for k in g_out.vals} | set(g_out.weak) | set(g_out.ptr):
            rr = r0[1:] if r0.startswith("&") else r0
            if rr.startswith(pre):
                g_out.drop_local(rr)
                g_out.ptr.pop("&" + rr, None)
        return g_out, self._merge_rets(rets)

    @staticmethod
    def _plain_locals(fn, locs):
        """지역 이름 가운데 가리지 않는 선언만 있는 것(그리고 파라미터·반환) — 가리는 선언(stmt.shadows)만 있는 이름은 범위 밖에서 바깥 이름이다."""
        shadow_only = set()
        plain = set()
        for n in fn.graph.nodes:
            for st in getattr(n, "statements", None) or []:
                if getattr(st, "statement_type", None) == "variableDeclaration":
                    (shadow_only if getattr(st, "shadows", False) else plain).add(st.var_name)
        return set(locs) - (shadow_only - plain)

    def _skips_placeholder(self, mfn):
        import networkx as nx
        G = mfn.graph
        ph = [n for n in G.nodes if str(getattr(n, "name", "")).startswith("MOD_PLACEHOLDER")]
        H = G.subgraph([n for n in G.nodes if n not in ph])
        ok = [x for x in (mfn.get_exit_node(), mfn.get_return_exit_node()) if x is not None and x in H]
        return any(nx.has_path(H, mfn.get_entry_node(), x) for x in ok)

    def _named_ret_vals(self, ctx, g):
        """이름 있는 반환 변수들의 지금 값 — storage 참조면 묶인 경로(PtrVal)."""
        out = []
        for nm in self.h.ret_names(ctx.fn):
            r = ctx.root(nm)
            if self.h.ref_kind(ctx.fn, nm) == "storage":
                p = g.ptr.get(r, TOP)
                out.append(PtrVal(p, ctx.top_why.get(r, "unassigned_return")))
            else:
                out.append(self.val(Expression(identifier=nm, context="IdentifierExpContext"), ctx, g, record=False))
        return tuple(out)

    def _defaults(self, fn, ctx, g):
        names = self.h.ret_names(fn)
        if names:
            return tuple(frozenset({d}) if (d := self.h.default_of(fn, n)) is not None else STARV for n in names)
        k = self.h.ret_count(fn)
        return tuple(frozenset({d}) if (d := self.h.ret_default(fn, i)) is not None else STARV for i in range(k)) or (frozenset(),)

    def _merge_rets(self, rets):
        rets = [r for r in rets if r is not None]
        if not rets:
            return None
        n = max(len(r) for r in rets)
        out = []
        for i in range(n):
            col = [(r[i] if i < len(r) else STARV) for r in rets]
            if any(isinstance(x, PtrVal) for x in col):
                out.append(PtrVal.union([x if isinstance(x, PtrVal) else PtrVal(TOP) for x in col]))
                continue
            s = frozenset().union(*col)
            out.append(s if len(s) <= MAX_SET else STARV)
        return tuple(out)

    def body(self, ctx, fn, g, inner):
        import networkx as nx
        G = fn.graph
        entry = fn.get_entry_node()
        heads = self._loop_heads(G, entry)
        exit_n, ret_n, err_n = fn.get_exit_node(), fn.get_return_exit_node(), fn.get_error_exit_node()
        ctx.ret_at = {}
        head_ids = {id(h) for h in heads}
        _reach_memo: dict = {}

        def _reach(a, b):
            k = (id(a), id(b))
            if k not in _reach_memo:
                _reach_memo[k] = nx.has_path(G, a, b)
            return _reach_memo[k]

        def node_fn(n, gi, before):
            name = str(getattr(n, "name", ""))
            ctx.cur_node = n
            ctx.node_in[id(n)] = gi
            sh = []
            for p in G.predecessors(n):
                if id(n) in head_ids and _reach(n, p):
                    continue                            # 반복 머리: 뒤로 오는 간선(본문의 지역)은 범위에 넣지 않는다(Engine 의 진입 baseline)
                for x in ctx.sh_out.get(id(p), ()):
                    if x not in sh:
                        sh.append(x)
            anc = getattr(n, "scope_anchor", None)
            if anc is not None and id(anc) in ctx.sh_anchor:      # 블록을 나간다 — 기준 노드에서 보이던 것만 남긴다(Engine._scope_keys)
                keep = ctx.sh_anchor[id(anc)]
                sh = [x for x in sh if x in keep]
            ctx.cur_sh = tuple(sh)
            dt = []                                     # (2026-12-23) 보이는 지역 선언 — cur_sh 와 같은 규칙으로 흘린다
            for p in G.predecessors(n):
                if id(n) in head_ids and _reach(n, p):
                    continue
                for x in ctx.dt_out.get(id(p), ()):
                    if x not in dt:
                        dt.append(x)
            if anc is not None and id(anc) in ctx.dt_anchor:
                keep_dt = ctx.dt_anchor[id(anc)]
                dt = [x for x in dt if x in keep_dt]
            ctx.cur_dt = tuple(dt)
            if getattr(n, "fixpoint_evaluation_node", False):
                init_names = {st.var_name for pp in G.predecessors(n) if str(getattr(pp, "name", "")).startswith("for_init_")
                              for st in (getattr(pp, "statements", None) or []) if getattr(st, "statement_type", None) == "variableDeclaration"}
                ctx.sh_anchor[id(n)] = tuple(x for x in ctx.cur_sh if x[0] not in init_names)
                ctx.dt_anchor[id(n)] = tuple(x for x in ctx.cur_dt if x[0] not in init_names)
            elif getattr(n, "condition_node_type", None) == "try":
                ctx.sh_anchor[id(n)] = ctx.cur_sh
                ctx.dt_anchor[id(n)] = ctx.cur_dt
            if inner is not None and name.startswith("MOD_PLACEHOLDER"):
                before[(id(n), 0)] = gi
                ctx.before[(id(n), 0)] = gi
                ctx.sh_out[id(n)] = ctx.cur_sh
                ctx.dt_out[id(n)] = ctx.cur_dt
                return inner(gi)
            pre_try = gi
            for i, st in enumerate(getattr(n, "statements", None) or []):
                before[(id(n), i)] = gi
                ctx.before[(id(n), i)] = gi
                gi = self.stmt(n, i, st, ctx, gi)
                if getattr(st, "statement_type", None) == "variableDeclaration" and getattr(st, "var_name", None):
                    # 선언의 범위는 그 문장 뒤부터(초기화식은 바깥 이름을 본다)
                    self._dt_type[id(st)] = getattr(st, "type_obj", None)
                    ctx.cur_dt = tuple(x for x in ctx.cur_dt if x != (st.var_name, id(st))) + ((st.var_name, id(st)),)
                    if getattr(st, "shadows", False):
                        # (I134) 가리는 지역의 범위도 문장 뒤부터 — stmt 의 뿌리 이름과 같은 글(ctx.root 는 이름의 함수)
                        ctx.cur_sh = ctx.cur_sh + ((st.var_name, ctx.root(f"{st.var_name}#{getattr(st, 'src_line', None)}")),)
            if not getattr(n, "fixpoint_evaluation_node", False) and getattr(n, "condition_node_type", None) != "try":
                ctx.sh_anchor[id(n)] = ctx.cur_sh            # if·else-if 의 기준 = 그 노드를 지난 뒤 보이던 것
                ctx.dt_anchor[id(n)] = ctx.cur_dt
            ctx.sh_out[id(n)] = ctx.cur_sh
            ctx.dt_out[id(n)] = ctx.cur_dt
            ce = getattr(n, "condition_expr", None)
            if ce is not None:
                _v, gi = self.ex(ce, ctx, gi)
            me = getattr(n, "message_expr", None)
            if me is not None:
                _v, gi = self.ex(me, ctx, gi)
            if getattr(n, "condition_node_type", None) == "try":
                outs = {None: pre_try}
                for s in G.successors(n):
                    if (G.get_edge_data(n, s) or {}).get("condition") is True:
                        outs[id(s)] = gi
                return outs
            return gi
        _before, out_of, in_of = _run(G, entry, g, None, loop_heads=heads, node_fn=node_fn, max_rounds=200)
        ends = []
        for x in (exit_n, ret_n):
            if x is not None and id(x) in out_of:
                o = out_of[id(x)]
                ge_ = o[None] if isinstance(o, dict) else o
                if x is exit_n:
                    ge_ = self._bind_rets(ctx, ge_, None)      # ((라)) 끝 도달 — 이름 있는 반환의 별칭·이름 없는 반환의 0 값
                ends.append(ge_)
        if not ends:
            g_out = g
            g_out = g_out.copy()
            g_out.havoc_all_state()            # 정상으로 끝나는 길이 없다(늘 되돌림) — 뒤는 닿지 않는다. 건전하게 ★
        else:
            g_out = ends[0]
            for x in ends[1:]:
                g_out = Gamma.join(g_out, x)
        rets = list(ctx.ret_at.values())
        if exit_n is not None and id(exit_n) in out_of and ctx.kind != "modifier":
            o = out_of[id(exit_n)]
            ge = o[None] if isinstance(o, dict) else o
            names = self.h.ret_names(fn)
            if names:
                rets.append(self._named_ret_vals(ctx, ge))
            elif self.h.ret_count(fn):
                rets.append(self._defaults(fn, ctx, ge))
        return g_out, self._merge_rets(rets)

    def _loop_heads(self, G, entry):
        """뒤로 가는 간선이 닿는 노드(깊이 우선, entry 부터)."""
        heads, color = [], {}
        stack = [(entry, iter(G.successors(entry)))]
        color[id(entry)] = 1
        while stack:
            n, it = stack[-1]
            s = next(it, None)
            if s is None:
                color[id(n)] = 2
                stack.pop()
                continue
            c = color.get(id(s), 0)
            if c == 1:
                if s not in heads:
                    heads.append(s)
            elif c == 0:
                color[id(s)] = 1
                stack.append((s, iter(G.successors(s))))
        return heads

    # ── 문장 ─────────────────────────────────────────────────────
    def stmt(self, n, i, st, ctx, g):
        t = getattr(st, "statement_type", None)
        if t == "variableDeclaration":
            nm = st.var_name
            if getattr(st, "shadows", False):
                r = ctx.root(f"{nm}#{getattr(st, 'src_line', None)}")     # 가리는 지역 — 선언마다 따로(바깥 같은 이름과 섞지 않는다)
                # (2026-12-25, KNOWN_ISSUES I134) 범위(cur_sh)에는 문장 뒤에 더한다(노드 걸음의 stmt 호출 뒤 — cur_dt 와 같은 자리). 초기화식은 바깥 이름을 읽는다
            else:
                r = ctx.root(nm)
                ctx.locs.add(nm)
                ctx.plain_locs.add(nm)
            rk = self.h.decl_ref_kind(getattr(st, "type_obj", None))
            ie = getattr(st, "init_expr", None)
            if rk == "storage":
                if ie is not None:
                    self._loc(ie, ctx)
                    g = self._ex_place(ie, ctx, g)        # 안의 호출(storage 를 돌려주는 `_get(k)` 포함)·열쇠를 실행한다
                    ps = self.places(ie, ctx, g)
                    g = g.copy()
                    g.ptr[r] = TOP if ps is None else frozenset(ps)
                    if ps is None:
                        ctx.top_why[r] = self.top_reason(ie, ctx, g)
                else:
                    g = g.copy()
                    g.ptr[r] = TOP
                    ctx.top_why[r] = "uninit"
                return g
            if rk == "memory":
                self.root_types[r] = getattr(st, "type_obj", None)      # (A2) 뿌리의 선언 타입
                if ie is not None:
                    if self._active(ie):
                        _v, g = self.ex(ie, ctx, g)
                    return self.bind_memory(r, ie, ctx, g)
                return self._zero_obj(r, getattr(st, "type_obj", None), g.copy())      # (검증 80 절) 0 값 새 객체 — 반복 안이면 매번 다시
            if ie is None:
                d = self.h.default(getattr(st, "type_obj", None))
                g = g.copy()
                g.write((r,), frozenset({d}) if d is not None else STARV)
                return g
            v, g = self.ex(ie, ctx, g)
            if isinstance(v, tuple):
                v = STARV
            g = g.copy()
            g.write((r,), v)
            return g
        if t == "assignment":
            _v, g = self.assign(st.left, st.operator, st.right, ctx, g)
            return g
        if t == "unary":
            _v, g = self.unary(st.operand, st.operator, ctx, g)
            return g
        if t == "functionCall":
            _v, g = self.ex(st.function_expr, ctx, g)
            return g
        if t == "return":
            re_ = getattr(st, "return_expr", None)
            kinds = self.h.ret_kinds(ctx.fn)
            if re_ is None:
                v = self._named_ret_vals(ctx, g)
            elif "storage" in kinds:
                els = list(getattr(_unparen(re_), "elements", None) or []) if getattr(_unparen(re_), "context", None) == "TupleExpressionContext" \
                    and len(kinds) > 1 else [re_]
                vs = []
                for k, x in zip(kinds + [None] * len(els), els):
                    if k == "storage":
                        self._loc(x, ctx)
                        g = self._ex_place(x, ctx, g)
                        ps = self.places(x, ctx, g)
                        vs.append(PtrVal(TOP, self.top_reason(x, ctx, g)) if ps is None else PtrVal(frozenset(ps)))
                    else:
                        xv, g = self.ex(x, ctx, g)
                        vs.append(xv if isinstance(xv, frozenset) else STARV)
                v = tuple(vs)
            else:
                v, g = self.ex(re_, ctx, g)
                if not isinstance(v, tuple):
                    v = (v,)
            ctx.ret_at[(id(n), i)] = v
            return self._bind_rets(ctx, g, re_)         # ((라)) memory 반환 자리를 숨은 뿌리에 묶는다
        if t in ("emit", "revert", "expression"):
            for x in IrWalk.statement_exprs(st):
                _v, g = self.ex(x, ctx, g)
            return g
        if t in ("break", "continue"):
            return g
        for x in IrWalk.statement_exprs(st):
            _v, g = self.ex(x, ctx, g)
        return g


# ── 칸 모으기(설계 12 절 1) ──────────────────────────────────────────
def _stamp(obj, attr, seen):
    """obj 에 이번 도출의 번호를 붙인다(이번 도출에서 처음 볼 때만 새 번호)."""
    if id(obj) not in seen:
        seen[id(obj)] = next(_STAMP)
        try:
            setattr(obj, attr, seen[id(obj)])
        except AttributeError:
            pass
    return seen[id(obj)]


def _node_stamp(node, seen):
    """(2026-12-23, 꼴 행렬 — modifier 인자의 지점이 표와 어긋났다) 노드 번호. 노드 밖에서 계산한 식(modifier 인자 — 실행은 실행마다 새로 만드는
    ARGS 노드에서 계산하므로 번호가 없다)은 양쪽 다 None. 같은 문맥에서 지점은 호출식 번호로 가려진다."""
    return None if node is None else _stamp(node, NODE_ATTR, seen)


def _ir_part(v):
    """(v23 IReturn) 받는 쪽·인자 자리의 이름 | None. 시작 식 하나여야 하고, 반복 변수 자리표시자(LOOPK — 바퀴마다 다른 값)·지역(LOCAL)·
    가림(SHADOW) 표시·`[?]` 가 든 글은 이름이 아니다 — 조건 옮기기(engine_api `_v23_cond`)와 같은 규칙. (2026-12-23, test_gen_ireturn —
    `tok.bal(list[i])` 의 칸 이름에 자리표시자 `\x01i\x02…` 가 그대로 새어 나왔다. 상태 칸의 loopIndex 틀 장치는 IReturn 에 없으므로 이름 없는 지점(설계 3 절 3))"""
    p = single(v)
    if p is None or p == STAR or LOOPK in p or LOCAL in p or SHADOW in p or "[?]" in p:
        return None
    return p


def ireturn_text(rv, avs, m, sig=None):
    """(v23 IReturn, 설계 3 절 1) 키 글 | None(이름 없음). 받는 쪽과 인자가 모두 이름 하나(★ 없음)일 때만 이름.
    (통째 고침) sig = "" 는 view 조회인데 서명 σ 를 못 정한 것 — 이름 없음. σ 는 글에 넣지 않는다(같은 글이 서로 다른 σ 로 겹칠 때만
    engine_api 가 칸 글·표 키에 붙인다 — IRETURN_NAME_DEFECT 2 판 4 절)."""
    if sig == "":
        return None
    parts = [_ir_part(rv)] + [_ir_part(a) for a in avs]
    if any(p is None for p in parts):
        return None
    return f"{IrWalk.atom(parts[0])}.{m}({','.join(parts[1:])})"


def ireturn_template(rv, avs, m):
    """이름 없는 지점의 틀 — 이름 없는 자리는 `<?>`."""
    parts = [_ir_part(rv)] + [_ir_part(a) for a in avs]
    parts = ["<?>" if p is None else p for p in parts]
    return f"{IrWalk.atom(parts[0]) if parts[0] != '<?>' else '<?>'}.{m}({','.join(parts[1:])})"


def ireturn_table(root, stamp=True):
    """(v23 IReturn, 설계 3 절 4) 실행 때 찾기 표: (문맥 사슬, 노드 번호, 호출식 번호) -> {"key": 글 | None, "template": 틀, "expr": 호출식}.
    문맥 사슬 = 대상에서 그 문맥까지 거친 내부 호출의 (노드 번호, 호출식 번호, callee 번호) 차례. modifier 문맥은 그 함수와 같은 사슬(실행이
    modifier 를 함수 사본 안에 합성하므로). 노드를 넣는 까닭: do-while 의 앞 바퀴 사본은 본문과 식 객체를 나눠 쓰지만 노드는 따로다(검증 조건 1).
    같은 열쇠에 두 기록이 다르면(문맥이 같은 사슬로 닿는 두 갈래) 이름 없음으로 합친다. 번호는 여기서 붙인다(칸 도출마다 새로).
    같은 callee 문맥이 여러 사슬로 닿으면(memo) 사슬마다 적는다 — 실행은 사슬로 찾기 때문이다."""
    # (이어서 187) stamp=False: 객체에 번호를 붙이지 않고 id 로 열쇠를 만든다 — 자리표시 바꿈 표(site_names)·생성기 자리 표처럼 해석기 표가 아닌 쓰임.
    #   번호는 부를 때마다 새로 붙어 덮이므로(해석기는 객체 속성을 읽는다), 해석기 표(engine_api 의 마지막 부름) 뒤에 번호를 다시 붙이면 짝이 어긋난다.
    seen: dict = {}
    out: dict = {}
    stack = [(root, (), ())]
    visiting = set()
    _ns = (lambda n: _node_stamp(n, seen)) if stamp else (lambda n: None if n is None else id(n))
    _st = (lambda o, a: _stamp(o, a, seen)) if stamp else (lambda o, a: id(o))
    while stack:
        c, path, ipath = stack.pop()
        if len(path) > 64 or (id(c), path) in visiting:
            continue
        visiting.add((id(c), path))
        for _ik, (node, e, rv, avs, m) in c.ireturn.items():
            k = (path, _ns(node), _st(e, SITE_ATTR))
            meta = c.ireturn_meta.get(_ik) or {}
            parts = [_ir_part(rv)] + [_ir_part(a) for a in avs]
            # (통째 고침) sig·rets·view·arg_only 와 이름 조각(받는 쪽 atom, 인자들) — engine_api 가 서명 붙임(`{σ}`)·자리 번호 이름을 정한다
            # (이어서 186) src = 호출식의 정규 글(IrWalk.render) — 이름 없는 조회의 칸 이름 `글#k` 의 글(IRETURN_WHOLE_DESIGN 2.4; 예전엔 틀 글을 썼다)
            rec = {"key": ireturn_text(rv, avs, m, meta.get("sig")), "template": ireturn_template(rv, avs, m), "src": IrWalk.render(e), "expr": e, "fn": c.fn,
                   "iface": c.ireturn_iface.get(_ik), "member": m, "node": node,
                   "sig": meta.get("sig"), "rets": meta.get("rets"), "view": meta.get("view", True), "arg_only": bool(meta.get("arg_only")),
                   "parts": None if any(x is None for x in parts) else (IrWalk.atom(parts[0]), list(parts[1:])),
                   "ids": (ipath, id(node), id(e)),       # (통째) 자리 표(engine_api _ireturn_site_rows)가 같은 키를 찾는 열쇠
                   "toks": {meta["tok"]} if meta.get("tok") else set()}   # (이어서 187) 결과의 자리표시 글(arg_only·비-view 는 없음)
            old = out.get(k)
            if old is not None:
                rec = {**rec, "toks": rec["toks"] | old["toks"]}      # 같은 열쇠로 합치는 기록의 자리표시는 모두 이 기록의 키로 풀린다
                if old["key"] != rec["key"]:
                    rec = {**rec, "key": None, "parts": None}
            out[k] = rec
        # (이어서 186) 걸음 차례 = 대상 문맥(그 안은 실행 흐름 차례) → modifier 문맥(붙은 차례) → callee 문맥(부르는 차례), 깊이 우선.
        #   자리 번호 이름 `글#k` 의 k 가 이 차례를 따른다. 더미에 거꾸로 넣어 꺼내는 차례가 위 차례가 되게 한다(예전엔 뒤에서부터였다).
        #   번호(stamp)는 객체에 붙고 해석기는 그 속성을 읽으므로 차례가 바뀌어도 짝은 그대로다.
        later = []
        for m in c.modmap.values():
            later.append((m, path, ipath))
        for ck, sub in c.calls.items():
            node, e, callee = c.call_at[ck]
            step = (_ns(node), _st(e, SITE_ATTR), _st(callee, FN_ATTR))
            later.append((sub, path + (step,), ipath + ((id(node), id(e), id(callee)),)))
        stack.extend(reversed(later))
    return out


def ireturn_final_keys(tbl):
    """(통째 고침, IRETURN_WHOLE_DESIGN 2.3·2.4 · IRETURN_NAME_DEFECT 2 판 — 사용자 결정 2026-12-26; 이어서 187 에 engine_api 에서 옮김) 표 기록마다 칸 키.
    이름 있는 view 지점은 키 글. 같은 글이 서로 다른 서명 σ 로 겹치면 `s.m{σ}(인자)` 로 가르고, 같은 σ 에 반환 모양 ρ 가 갈리면 자리마다.
    이름 없는 view 지점(시작 식으로 못 적음·서명을 못 정함·사슬마다 키가 다름)은 자리 번호 이름 `글#k` — 값을 받는다(I127 해결).
    k 는 같은 글(호출식의 정규 글, IrWalk.render)을 가진 소스 자리(호출식) 가운데의 차례다(표의 걸음 차례 — 대상 → modifier → callee, 깊이 우선).
    비-view 지점은 예전 키 그대로(칸은 engine_api ireturn_rejected 가 뺀다).
    반환 ({표 열쇠: 키 | None}, 자리 번호 이름 집합). 칸 도출·자리 표(engine_api)·자리표시 바꿈(site_names)이 이 함수 하나를 쓴다.
    표의 키 글에 자리표시가 남아 있으면 그대로 다룬다 — 바꾼 뒤의 글로 견주려면 final_keys_untok 을 쓴다."""
    sigs, rets = {}, {}
    for r in tbl.values():
        if r.get("view", True) and r["key"] is not None:
            sigs.setdefault(r["key"], set()).add(r.get("sig"))
            rets.setdefault((r["key"], r.get("sig")), set()).add(tuple(r["rets"]) if r.get("rets") is not None else None)
    site_no, site_ct = {}, {}

    def final(r):
        if not r.get("view", True):
            return r["key"]
        key = r["key"]
        if key is not None and len(sigs.get(key, ())) > 1:
            key = (f"{r['parts'][0]}.{r['member']}{{{r['sig']}}}({','.join(r['parts'][1])})" if r.get("parts") and r.get("sig") else None)
        if key is not None and len(rets.get((r["key"], r.get("sig")), ())) > 1:
            key = None
        if key is None:
            src = id(r["expr"])
            if src not in site_no:
                # (이어서 186) 글 = 호출식의 정규 글(표의 src = IrWalk.render). 예전엔 틀 글(`<?>`)을 써서 설계 2.4 와 달랐다.
                t = r["src"]
                site_ct[t] = site_ct.get(t, 0) + 1
                site_no[src] = f"{t}#{site_ct[t]}"
            key = site_no[src]
        return key
    out = {k: final(r) for k, r in tbl.items()}
    return out, set(site_no.values())


_TOK_RE = re.compile(re.escape(SITE_TOK) + r"\d+" + re.escape(SITE_TOK))


def untok(text, m):
    """글 안의 자리표시를 m(자리표시 → 칸 키)으로 바꾼다. m 에 없는 자리표시는 그대로 둔다(출구 불변식 leaked_marker 가 잡는다)."""
    if text is None or SITE_TOK not in text:
        return text
    return _TOK_RE.sub(lambda x: m.get(x.group(0), x.group(0)), text)


def final_keys_untok(tbl, m):
    """표의 키·이름 조각·틀에서 자리표시를 바꾼 뒤 ireturn_final_keys — 서명 겹침·반환 모양 갈림을 바꾼 글로 견준다."""
    sub = {}
    for k, r in tbl.items():
        pr = r.get("parts")
        sub[k] = dict(r, key=untok(r["key"], m), template=untok(r.get("template"), m),
                      parts=None if pr is None else (untok(pr[0], m), [untok(x, m) for x in pr[1]]))
    fin, named = ireturn_final_keys(sub)
    return {k: untok(v, m) for k, v in fin.items()}, named


class SiteNameConflict(ValueError):
    """(이어서 187) 한 조회 자리의 결과 자리표시가 두 칸 키로 풀렸다 — 칸 키를 정하는 규칙(ireturn_final_keys)과 자리표시가 어긋남. 조용히 고르지 않는다."""


def site_names(root):
    """(이어서 187, 설계 2.3-3) view 조회 결과의 자리표시 → 그 자리의 칸 키 표. 키 글에 다른 조회의 자리표시가 들 수 있으므로(지역에 담은 조회 결과를
    받는 쪽·인자로 씀) 바꿀 수 있는 것부터 바꾸고 표 전체로 키를 다시 정하기를 되풀이한다(바깥 키는 안쪽 키가 정해진 뒤에 정해진다).
    번호를 붙이지 않는 표 걸음(stamp=False)이라 해석기 표와 무관하다. root 에 한 번만 셈해 둔다."""
    got = getattr(root, "_site_names", None)
    if got is not None:
        return got
    tbl = ireturn_table(root, stamp=False)
    m: dict = {}
    for _round in range(len(tbl) + 2):
        fin, _named = final_keys_untok(tbl, m)
        vals: dict = {}
        for k, r in tbl.items():
            for tk in r.get("toks") or ():
                vals.setdefault(tk, set()).add(fin[k])
        bad = {tk: sorted(vs) for tk, vs in vals.items() if len(vs) > 1 and all(SITE_TOK not in v for v in vs)}
        if bad:
            raise SiteNameConflict("조회 자리 결과의 자리표시가 두 칸 키로 풀림: %r" % (list(bad.values())[:3],))
        new = {tk: next(iter(vs)) for tk, vs in vals.items() if len(vs) == 1 and SITE_TOK not in next(iter(vs))}
        if new == m:
            break
        m = new
    try:
        root._site_names = m
    except AttributeError:
        pass
    return m


def contexts(root):
    """대상 문맥에서 닿는 모든 문맥(modifier·들어간 callee) — 마지막으로 지나간 것만(고정점의 끝)."""
    seen, todo, out = set(), [root], []
    while todo:
        c = todo.pop()
        if id(c) in seen:
            continue
        seen.add(id(c))
        out.append(c)
        todo.extend(c.modmap.values())
        todo.extend(c.calls.values())
    return out


def _chain_base(e):
    """접근 사슬(`a[k].b`)의 맨 앞 식 — 이름이거나 호출."""
    e = _unparen(e)
    while True:
        if _is_index(e):
            e = _unparen(e.base)
        elif _is_member(e) and not IrWalk.is_call(e):
            e = _unparen(_base(e))
        else:
            return e


_TOP_KIND = {"yul_slot": ("covered_by_runtime_unsupported", "yul_slot"),
             "skipped_call": ("covered_by_runtime_unsupported", "skipped_call_storage_ref"),
             "spurious_binding": ("spurious_binding", None)}


def start_slots(flow, root, audit=None, label=str):
    """(아래 _start_slots 의 머리말.) 이 흐름의 출처 표를 건 채로 칸을 정한다 — 라벨의 열쇠 출처(label_ir)를 함께 낸다."""
    with flow.prov_scope():
        return _start_slots(flow, root, audit, label)


def _start_slots(flow, root, audit=None, label=str):
    """읽기마다 칸을 정한다. 반환 dict:
      labels  {칸 글: 분류}           입력이고 열쇠에 모두 이름이 있는 읽기(뿌리 하나짜리 상태변수·파라미터 포함)
      whole   {뿌리: 분류}            입력인데 열쇠에 이름이 없는 읽기의 뿌리(전체 칸)
      globals {msg.sender, …}         이 문맥에서 바뀌지 않은 msg·block·tx 의 읽기
      writes  [(경로 글, {열쇠 앞 경로 글: 길이가 시작 값인가})]  쓰는 자리(동적 배열을 지나면 길이 읽기 — 부르는 쪽이 타입으로 가린다, A6)
      lens    [경로 글]               push·pop 의 배열(길이가 시작 값일 때만, A6)
      unknown 수                     자리를 모르는 storage 참조를 거친 읽기(모르는 포인터)
    audit 이 list 면 (칸 덮기 감사 §8 — SLOT_COVERAGE_DEFINITION 8-3·8-6) 같은 판정 길에서 기록마다 kind 를 남긴다:
      slot·whole·global·param_root·not_input·container·write_no_read·location_only·spurious_binding·
      covered_by_runtime_unsupported(까닭 yul_slot·skipped_call_storage_ref)·unknown_location(버려짐 — 불변식 위반)."""
    tp = set(flow.target_params)
    out = {"labels": {}, "whole": {}, "globals": set(), "writes": [], "lens": [], "unknown": 0, "loops": {},
           "label_ir": {}}             # (v23, 2026-12-23) 칸 라벨 → 열쇠를 이루는 IReturn 칸 이름들(출처 표에서)

    def cls_of(r):
        if r in ("msg", "block", "tx"):
            return "GlobalVar"
        if r.startswith(SHADOW):
            return "StateVar"
        if r in tp:
            return "Param"
        if flow.h.is_state(r):
            return "StateVar"
        return None

    _sn = site_names(root)                      # (이어서 187) 조회 결과 자리표시 → 칸 키

    def text(p):
        return untok(re.sub(LOOPH + r"[\d_]+", "", ptext(p).replace(SHADOW, "").replace(LOOPK, "")), _sn)

    def loops_of(c, p):
        ks = []
        for a, x in p[1:]:
            if a == "k":
                ks += re.findall(re.escape(LOOPK) + r"([A-Za-z_$][\w$.]*" + LOOPH + r"[\d_]+)", x)
        return [flow.loopmeta.get(k) for k in dict.fromkeys(ks)]

    def A(kind, e, c, detail=None, extra=None):
        if audit is not None:
            try:
                txt = label(e)
            except Exception:                   # noqa: BLE001
                txt = str(e)
            audit.append({"kind": kind, "fn": getattr(c.fn, "function_name", None) or getattr(c.fn, "name", None),
                          "text": txt, "detail": detail, "_eid": id(e), "_ctx": c.tag, **(extra or {})})

    def site_key(c, site):
        """(통째) 피연산 읽기가 든 조회 지점의 키 글 | None."""
        r = c.ireturn.get(site) if site is not None else None
        if r is None:
            return None
        _n, _e, rv, avs, m = r
        meta = c.ireturn_meta.get(site) or {}
        if meta.get("tok") in _sn:
            return _sn[meta["tok"]]                 # (이어서 187) 그 자리의 칸 키(이름 있음·`{σ}`·자리 번호 `글#k`)
        # 바깥 조회의 인자 안(arg_only — 칸 없음)은 키 글 | 틀(`<?>`)
        return untok(ireturn_text(rv, avs, m, meta.get("sig")) or ireturn_template(rv, avs, m), _sn)

    for c in contexts(root):
        for _k, (e, g) in c.reads.items():
            c.cur_node = c.at_node.get(_k)
            c.cur_sh = c.at_sh.get(_k, ())
            c.cur_dt = c.at_dt.get(_k, ())
            ps = flow.places(e, c, g)
            if ps is None:
                r0 = _root_ident(e)
                if r0 is not None and flow.root_of(r0, c) is not None:
                    out["unknown"] += 1
                if audit is not None:
                    # 위치를 모르는 읽기 — storage 참조(TOP 포인터·storage 를 돌려주는 호출)를 거친 것만 감사 대상
                    b = _chain_base(e)
                    why = None
                    if IrWalk.is_call(b):
                        v = c.callval.get((id(c.cur_node), id(b)))
                        w = c.callwhy.get((id(c.cur_node), id(b)))
                        if w or isinstance(v, PtrVal):
                            why = w or (v.why if isinstance(v, PtrVal) else None) or "unknown"
                    elif _is_ident(b):
                        rb = flow.root_of(str(b.identifier), c)
                        if rb is not None and g.ptr.get(rb) is TOP:
                            why = c.top_why.get(rb, "unknown")
                    if why is not None:
                        kd, wd = _TOP_KIND.get(why, ("unknown_location", None))
                        A(kd, e, c, wd or why)
                continue
            for p in ps:
                k = cls_of(p[0])
                if k is None:
                    # memory 참조 지역을 거친 읽기는 그 순간 가리키는 객체를 읽는다(복사가 아님) — 그 객체가 대상의 memory 파라미터일 수 있으면
                    #   그 파라미터를 읽은 것이다(파라미터 칸이 원소까지 덮는다). 별칭을 모르면 memory 파라미터 모두.
                    al = g.ptr.get("&" + p[0])
                    if al is not None:
                        mem_params = [q for q in tp if flow.h.ref_kind(flow.target, q) == "memory"]
                        if al is TOP:
                            # (A2) 모르는 별칭 — 그 지역 타입의 경로가 있을 수 있는 파라미터만(뿌리 타입을 모르면 그 파라미터는 남긴다)
                            _mt = flow.mem_targets(p[0], mem_params)
                            if _mt is not None:
                                mem_params = [q for q in mem_params if _mt.get(q) is None or _mt.get(q)]
                        for q in (mem_params if al is TOP else [a for a in al if a in tp]):
                            # (A6, 설계 8 절 3 — 이어서 105) 파라미터 쪽 같은 경로가 시작 값일 때만(그 필드를 먼저 썼으면 입력이 아니다)
                            if not g.is_input((q,) + tuple(p[1:]), flow.is_state_root):
                                A("not_input", e, c, text((q,) + tuple(p[1:])))
                                continue
                            out["labels"].setdefault(q, "Param")
                            A("param_root", e, c, q)
                    continue
                if k == "GlobalVar" and c.ext is not None and len(p) > 1 and p[1][1] in c.ext and p[0] == "msg":
                    continue                    # this 호출 안의 msg 는 대상의 입력이 아니다(10 절 3-2)
                if not g.is_input(tuple(p), flow.is_state_root):
                    A("not_input", e, c, text(p))
                    continue
                lms = loops_of(c, p)
                if any(a == "k" and x == ANY for a, x in p[1:]) or any(m is None for m in lms):
                    out["whole"].setdefault(p[0].replace(SHADOW, ""), k)
                    A("whole", e, c, p[0].replace(SHADOW, ""))
                    continue
                if lms:
                    t = text(p)
                    prev = out["loops"].get(t, lms)
                    out["loops"][t] = lms if prev == lms else None
                if k == "GlobalVar":
                    # (3 차 묶음 (다), 2026-12-24 — 사용자 결정 "msg.data.length는 칸으로 내지 말자") 전역 칸은 전역 이름(뿌리와 멤버 하나 —
                    #   msg.sender·block.number·msg.data)까지. 그 뒤의 멤버(msg.data.length 의 .length)는 전역 값의 멤버를 읽는 것이라 그 전역의 칸이다
                    #   (동적 bytes 의 길이는 해석기에서 늘 ⊤ — Evaluation 2642, 입력 문법·visitor 도 받지 않는다)
                    gp = tuple(p[:2]) if len(p) > 2 else p
                    out["globals"].add(text(gp))
                    A("global", e, c, text(gp))
                    continue
                out["labels"].setdefault(text(p), k)
                _irs = _prov_get(*(x for a, x in p[1:] if a == "k"))
                if _irs:
                    out["label_ir"][text(p)] = sorted(set(out["label_ir"].get(text(p), [])) | {untok(x, _sn) for x in _irs})
                A("slot", e, c, text(p))
        out["globals"] |= c.globals_read
        if audit is not None:
            # (통째 고침, IRETURN_WHOLE_DESIGN 2.1) view interface 조회의 받는 쪽·인자로만 읽힌 것 — 칸이 아니다. 칸이었다면의 글(detail)·종류(cls)와
            #   그 조회의 키(site)를 남긴다(생성기의 실행 환경 행 — baseline 합의 (ㄹ)). 입력이 아닌(앞에서 쓴) 읽기와 위치를 모르는 읽기는 남기지 않는다.
            for _k, (e, g, site) in c.iruse.items():
                c.cur_node = c.at_node.get(_k)
                c.cur_sh = c.at_sh.get(_k, ())
                c.cur_dt = c.at_dt.get(_k, ())
                for p in (flow.places(e, c, g) or []):
                    k = cls_of(p[0])
                    if k is None or not g.is_input(tuple(p), flow.is_state_root):
                        continue
                    gp = tuple(p[:2]) if k == "GlobalVar" and len(p) > 2 else p
                    A("ireturn_operand", e, c, text(gp), {"cls": k, "site": site_key(c, site)})
            for gname, site in c.ir_globals.items():
                audit.append({"kind": "ireturn_operand", "fn": getattr(c.fn, "function_name", None) or getattr(c.fn, "name", None),
                              "text": gname, "detail": gname, "_eid": None, "_ctx": c.tag, "cls": "GlobalVar", "site": site_key(c, site)})
        read_ids = {id(x) for (x, _g) in c.reads.values()} | {id(x) for (x, _g, _s) in c.iruse.values()}
        for _k, (e, g) in c.writes.items():
            c.cur_node = c.at_node.get(_k)
            c.cur_sh = c.at_sh.get(_k, ())
            c.cur_dt = c.at_dt.get(_k, ())
            wps = flow.places(e, c, g)
            for p in (wps or []):
                if cls_of(p[0]) in ("StateVar", "Param") and len(p) > 1:
                    # (A6 — 이어서 105) 열쇠 앞 경로마다 그 길이가 시작 값인가(경계 검사로 읽는 길이 — 동적 배열인지는 부르는 쪽이 타입으로 가린다)
                    _lf = {text(tuple(p[:j])): g.is_input(tuple(p[:j]) + (("m", "length"),), flow.is_state_root)
                           for j in range(1, len(p)) if p[j][0] == "k"}
                    out["writes"].append((text(p), _lf))
            if audit is not None and id(e) not in read_ids and (wps is None or any(cls_of(p[0]) in ("StateVar", "Param") for p in wps)):
                A("write_no_read", e, c, None if wps is None else sorted(text(p) for p in wps))
        for _k, (e, g) in c.lens.items():
            c.cur_node = c.at_node.get(_k)
            c.cur_sh = c.at_sh.get(_k, ())
            c.cur_dt = c.at_dt.get(_k, ())
            for p in (flow.places(e, c, g) or []):
                if cls_of(p[0]) in ("StateVar", "Param"):
                    if not g.is_input(tuple(p) + (("m", "length"),), flow.is_state_root):
                        A("not_input", e, c, text(p) + ".length")      # (A6 — 이어서 105) 길이가 시작 값이 아니다(delete·push 뒤 등)
                        continue
                    out["lens"].append(text(p))
                    A("container", e, c, text(p) + ".length")
        if audit is not None:
            for _k, e in c.locuse.items():
                A("location_only", e, c, None)
    return out


def _root_ident(e):
    e = _unparen(e)
    while True:
        if _is_index(e):
            e = e.base
        elif _is_member(e):
            e = _base(e)
        else:
            break
    return str(e.identifier) if _is_ident(e) else None
