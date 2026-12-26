"""engine_api — IQDebug 프론트(↔ frontend/src/engine/analyzeClient.ts)용 분석 API.

설계 원칙(PROGRESS.md / 설계 논의 확정):
  * 코어(Interpreter/Engine.py fixpoint, Domain/, Utils/CFG.py, GuardianVerificationEngine,
    파서·visitor)는 **불변**. 이 모듈은 입력(annotation 적용)·출력(Result 직렬화) 레이어만 신설.
  * 기존 출력층 ContractAnalyzer.send_report_to_front(print만)은 이 모듈의 export가 대체.

두 레이어로 가른다:

  [결정론 코어]  abstract interpreter, edit-time, 빠름.  EngineSession 안.
    analyze(records)        → Structure        (CFG 구조 + 빈 debug 슬롯)   ── 코드 편집 트리거
    evaluate(debug_values)  → CfgWithStates     (fixpoint → states)          ── 값 변경 트리거
    verify(intents)         → list[VerdictItem] (states 읽어 판정)           ── intent 변경 트리거
        체인 종속: analyze → evaluate → verify.  verify는 states 없으면 lazy evaluate.

snapshot/restore 제약(중요):
  현재 debug 분석은 DebugBatchManager.flush 가 restore 로 값을 초기화 → 매 디버깅이 독립적.
  따라서 evaluate 는 **restore 가 값을 지우기 전에** CFG-with-states 를 Result(불변 스냅샷 사본)로
  직렬화해 반환한다. 초기화 로직은 그대로 두고, 엔진 객체는 다음 run 을 위해 리셋된 채 남는다.

"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal, Optional, TypedDict, Union

from Analyzer.Declarations import predeclare
from Utils.Errors import SourceError

# ─────────────────────────────────────────────────────────────────────────────
# 입력 record (slice_solidity 산출 형태와 동일: Dependencies/main.py:53)
# ─────────────────────────────────────────────────────────────────────────────


class _RecordBase(TypedDict):
    code: str
    startLine: int
    endLine: int
    event: str  # "add" | "update" | "delete"


class Record(_RecordBase, total=False):
    """순수 코드 한 조각. 어노테이션 라인은 포함하지 않는다.

    closeBefore: slice_solidity 가 `} else {`/`} while`/`} catch` 에 붙이는 플래그. update_code 의
      close_before 인자로 전달돼야 else/do-while/catch 가 직전 블록의 join 을 찾는다(누락 시 빌드 실패)."""
    closeBefore: bool


# ─────────────────────────────────────────────────────────────────────────────
# 값 모델 (frontend/src/types/result.ts 와 1:1 계약)
# ─────────────────────────────────────────────────────────────────────────────

NodeFlag = Literal[
    "condition", "branch_then", "branch_else", "merge",
    "fixpoint_evaluation", "loop_exit", "loop_body", "exit",
    # (K1) for 헤더의 init/incr 블록 — 착지 대상이 아니다(효과는 for_cond 의 IN 에 포함)
    "loop_init", "loop_incr",
    # N4: 이 노드에 함수 호출이 있다 / 그 호출로는 들어갈 수 없다
    "call", "opaque",
]
EdgeKind = Literal["normal", "true", "false", "back_edge"]
# (K3) 루프 탈출 경로의 종류 — 루프 헤더 노드의 `loop_exits` 에 쓰인다.
LoopExitKind = Literal["normal", "break", "return", "revert", "other"]
VerdictStatus = Literal["Satisfied", "Warning", "Violated", "Unreachable"]
DebugKind = Literal["StateVar", "Param", "GlobalVar", "IReturn"]
ValueKind = Literal["interval", "bool", "address", "array", "bytes", "enum"]


# RangeValue — 사용자가 채우는 debug 값. debugValue 캐논(Solidity.g4 329-338)으로 직렬화됨.
class IntervalValue(TypedDict):
    t: Literal["interval"]
    lo: str
    hi: str


class BoolValue(TypedDict):
    t: Literal["bool"]
    v: Literal["true", "false", "any"]


class AddressValue(TypedDict):
    t: Literal["address"]
    # (2026-12-15, I-147) 정수 id(생성기·하네스) 또는 화면에서 친 글(`0xA1`·`161`·20 바이트 주소). '' = 미입력(⊤). `_parse_address_id`
    id: Union[int, str]


class BytesValue(TypedDict):
    """(2026-12-02, P1-3) bytesN 값 하나 — 16진수(`0x` 생략 가능). N 바이트보다 짧으면 Solidity `hex"…"` 처럼 **오른쪽을 0 으로** 채운다.
    엔진에는 정수 `[v,v]` 로 넘어가고 bytesN 칸에서 BytesSet 한 값이 된다(`coerce_to_declared`). 동적 bytes·string 은 입력 형식이 없다."""
    t: Literal["bytes"]
    hex: str


class NoneValue(TypedDict):
    t: Literal["none"]


RangeValue = Union[IntervalValue, BoolValue, AddressValue, BytesValue, NoneValue]
SlotKey = str  # "balance" | "a" | "msg.sender" | "token.balanceOf()"


@dataclass
class CalleeRef:
    """이 노드에서 일어나는 함수 호출 하나 (N4 Step Into 대상 또는 opaque 사유)."""
    key: str                           # callees 맵 키 = 호출 경로. 자리 "<호출노드>#<순번>#<컨트랙트>.<함수>" 를 대상부터 ">" 로 잇는다(C-42)
    label: str                         # "Math.mulDiv" — UI 표시용
    enterable: bool                    # False = opaque
    contract: Optional[str] = None
    name: Optional[str] = None
    reason: Optional[str] = None        # enterable=False 인 이유 (화면에 띄운다)
    # callee 소스 범위. 같은 파일 callee 는 프론트가 store.functions 로도 찾을 수 있고,
    # 의존성 pkl callee 는 **그 dep 파일 기준** 라인이라 업로드한 소스(depContents)에 맞다.
    start_line: Optional[int] = None
    end_line: Optional[int] = None


@dataclass
class CFGNode:
    id: str            # 노드 uid (2026-10-22) — 식별자. 줄 이동에도 불변
    src_line: int
    # (2026-10-22, U3) 화면 표시·breakpoint 줄. if/else-if join 은 체인을 닫는 `}` 줄, 그 외는 src_line.
    display_line: int = -1
    flags: list[NodeFlag] = field(default_factory=list)
    cond_type: Optional[str] = None  # if | else_if | require | while | for | do_while
    # 변수명 → 직렬화된 추상값 ("[lo,hi]" | "address(⊤)" | "top" | ...). 구조 단계엔 빈 dict.
    #   state = 이 노드 실행 **후**(OUT). intent 검증·변화량 표시용.
    state: dict[str, str] = field(default_factory=dict)
    # (2026-10-22) 이 노드 실행 **전**(IN) — 프론트 커서 기본 표시("이 줄 실행 직전").
    #   문장 없는 join/분기 노드는 IN == OUT 이라 state 와 같다. 루프 헤더는 루프 밖에서 들어오는 상태.
    #   구조 단계엔 빈 dict.
    in_state: dict[str, str] = field(default_factory=dict)
    # merge 노드면 join 기여 predecessor id들 (backward 양쪽 하이라이트용)
    join_from: Optional[list[str]] = None
    # 루프 헤더 노드면 "루프 진입 전 ↔ 고정점 수렴 후 값이 바뀐 변수" (N3).
    #   decision #4 가 iteration 별 stepping 을 금지하므로, 루프는 통째로 접고
    #   그 효과를 이 delta 하나로 보여준다. 루프 내부에서 새로 선언된 변수는 제외.
    loop_delta: Optional[dict[str, str]] = None
    # (K3) 루프 헤더 노드면 이 루프의 탈출 경로들 (normal / break / return / revert).
    loop_exits: Optional[list[LoopExit]] = None
    # N4: 이 노드에서 일어나는 호출들. enterable 한 것은 `CfgWithStates.callees[key]` 에
    #     callee CFG(상태 포함)가 들어 있다.
    callees: Optional[list[CalleeRef]] = None
    # 엔진 노드 이름(`Assign_4`, `while_join_5` …) — 사람이 읽는 라벨일 뿐 식별자가 아니다(줄 이동 시 중복 가능).
    name: str = ""
    # (2026-11-30) 펼쳐 넣은 modifier 본문 노드면 그 modifier 의 출처. `dependency` 면 줄 번호가 그 의존성 파일 기준이다
    #   — 프론트는 이 노드에서 그 파일을 보여 주고 breakpoint 키도 그 파일로 한다(KNOWN_ISSUES I20-9).
    origin: Optional["NodeOrigin"] = None
    # (2026-11-30) modifier 인자 바인딩(`M::ARGS`) 노드면 함수 헤더의 몇 번째 modifier 호출인가 — 한 헤더 줄의 ARGS 를 구별한다.
    modifier_site: Optional["ModifierSite"] = None
    # (2026-12-14, DECISIONS C-37) C3 — require·assert 노드와 ERROR 직전 revert 문 노드만: may_fail | never_fails | unreachable | unknown:<사유>
    may_fail: Optional[str] = None


@dataclass
class NodeOrigin:
    contract: Optional[str]          # modifier 를 정의한 컨트랙트(조상일 수 있다)
    name: str                        # modifier 이름
    dependency: bool                 # 의존성 파일에 정의됐는가
    start_line: Optional[int] = None  # 그 파일 기준 노드 줄 범위
    end_line: Optional[int] = None


@dataclass
class ModifierSite:
    name: str
    index: int                       # 헤더에서 왼쪽부터 0


@dataclass
class LoopExit:
    """(K3) 루프 헤더에서 이 루프가 끝날 수 있는 한 가지 경로.

    루프 본문은 navigation 에서 블랙박스이므로(양방향 진입 금지) 루프 헤더가 탈출 경로의
    유일한 요약 지점이다. `state` 는 **그 경로만의** 환경 — loop-exit 노드의 `in_state` 는
    모든 경로의 join 이라 normal 탈출과 break 탈출을 구별할 수 없었다.
    `feasible=False` 면 그 경로는 ⊥ 다(엔진이 join 에서 제외한 것) — 후보로 제시하면 안 된다.
    """
    kind: LoopExitKind
    from_: str                      # 이 경로를 만든 노드 uid (헤더 / break 문 / return 문)
    to: str                         # 도착 노드 uid (loop exit, 또는 RETURN/ERROR sink)
    feasible: bool
    state: dict[str, str] = field(default_factory=dict)


@dataclass
class CFGEdge:
    from_: str
    to: str
    kind: EdgeKind = "normal"


@dataclass
class CFG:
    entry: str
    exit: str
    nodes: list[CFGNode] = field(default_factory=list)
    edges: list[CFGEdge] = field(default_factory=list)
    return_exit: Optional[str] = None
    error_exit: Optional[str] = None


@dataclass
class VerdictItem:
    line: int
    node: str
    type: str
    status: VerdictStatus
    risk: float  # 0..10
    region: tuple[int, int]
    message: str
    # 위반 영역(엔진 `false_regions`). **출력공간**(비교되는 값의 구간)이지 입력 파라미터 구간이
    # 아니다 — 입력공간 역전파/분할은 decision #40 (B). warning 이고 단일 절(during)일 때만 채워진다
    # (복합 절은 _combine_logic_results 가 드롭). 경계는 2^256 까지 가능 → JS number 정밀도 회피 위해
    # 문자열(IntervalValue 와 동일 규약, 72행). 없으면 None.
    falseRegions: Optional[dict] = None


@dataclass
class TopVar:
    var: str
    kind: str
    node: str
    src_line: int
    scope: str
    provenance: Optional[str] = None  # ⊤ 출처 태깅 (현재 엔진엔 없음 → None)


@dataclass
class DebugSlot:
    """분석이 노출하는 디버깅 대상 변수. 사용자는 값만 채운다."""
    kind: DebugKind
    key: SlotKey
    label: str
    valueKind: ValueKind
    opaque: bool = False           # @IReturn/외부 등 도출 불가
    line: Optional[int] = None     # debug는 대체로 함수-스코프 → 보통 None
    # interval 슬롯의 타입 정보 → 빈 경계(unbounded) 를 타입 min/max 로 치환할 때 사용(Fix B).
    signed: Optional[bool] = None  # int* → True, uint* → False, 비수치 → None
    bits: Optional[int] = None     # 정수 비트폭(uint256 → 256)
    # (2026-10-23, 사용자 결정) 구체 인덱스 지정. 기본은 소스에 쓴 접근식 그대로(`poolInfo[_pid]`)이고, 원하면 인덱스 자리를
    #   구체값으로 바꾼 키(`poolInfo[1]`)로 입력한다(EngineSession.match_slot 이 템플릿과 대조).
    specializable: bool = False    # 인덱스 자리가 있는 경로 슬롯
    requiresIndex: bool = False    # 인덱스가 타깃 **지역변수**(`pegObservations[i]` 의 루프 i) — 진입 시점에 값이 없으므로
                                   #   이 키 그대로는 입력할 수 없고 구체 인덱스로만 입력한다
    # (2026-11-27, 3단계 슬롯) 경로의 첫 index 가 고르는 컨테이너 — 화면이 컨테이너별로 묶는다(ROADMAP 결정 3·4·12)
    container: Optional[str] = None          # `userInfo`, `s[x].list` — 첫 index 앞까지의 경로
    containerKind: Optional[str] = None      # "mapping" | "array"(동적 = 원소 목록) | "static-array"
    containerLength: Optional[int] = None    # static-array 의 선언 길이
    varMode: bool = False                    # 변수 방식(`m[x]` 그대로) 입력이 가능한가 — mapping 이고 index 가 함수 안에서 바뀌지 않을 때만
    varModeReason: Optional[str] = None      # 불가하면 그 이유(화면 표시)
    # (2026-11-27) valueKind = "enum" 일 때 멤버 이름(선언 순). 입력 = 멤버 하나, 비우면 모름
    enumMembers: Optional[list[str]] = None
    # (2026-11-27) @IReturn 키가 덮는 호출 지점 수 — `IFace().f()` 처럼 여러 곳에 같은 입력이 적용될 때 화면이 알린다
    ireturnSites: Optional[int] = None
    # (v23, 2026-12-23 검증 — 키를 다시 읽지 않는다) IReturn 칸의 호출 부분 키(실행 찾기 표의 키 = `Start(받는 쪽).f(Start(인자),…)`)와
    #   그 뒤 반환 접근 꼬리(`.멤버`·`[k]`, 없으면 ""). 소비하는 쪽(입력 줄·지점 수·칸 타입·생성기)은 이 필드만 쓴다.
    ireturnCall: Optional[str] = None
    ireturnTail: Optional[str] = None
    # (v23, 2026-12-23 검증 — 이어서 60 의 5 (ii)) 열쇠 안에 든 외부 반환값 이름(IReturn 호출 부분 키)들. 있으면 진입 시점에 칸을 정할 수 없어
    #   varMode = False(구체 키로 입력 — IReturn 은 범위 입력 허용, INPUT_KEY_MODEL_DESIGN §3.1 사용자 결정 2026-12-01). 판정·사유·생성기의 구체 키 계산이 이 필드를 쓴다.
    indexIReturns: Optional[list] = None
    # (v23, 설계 3 절 3) 이름 없는 외부 반환 지점 — key 는 틀(이름 없는 자리 `<?>`). 입력 칸이 아니다(값은 모름).
    siteNamed: bool = False
    # (통째 고침, IRETURN_WHOLE_DESIGN 2.6 — 사용자 결정 2026-12-26) siteNamed = 자리 번호 이름(`글#k` — 받는 쪽·인자를 시작 식으로 못 적은 조회,
    #   값을 받는다; 예전 unnamed 는 "입력 칸 아님" 이었다). ireturnCanon = 찾기 표·입력 줄과 견주는 호출 부분 키(지금은 ireturnCall 과 같다),
    #   ireturnSig = 서명 σ(`m(ABI 타입,…)`), ireturnReturns = 반환 모양 ρ(ABI 타입 목록), siteLines = 그 칸이 덮는 자리들 [{contract, fn, line}](화면 정보, 키 아님;
    #   contract = 그 자리가 든 함수·modifier 를 선언한 컨트랙트(owner_contract) — 한 분석 안에서 파일을 정한다, 검증 2026-12-26 (가)).
    ireturnCanon: Optional[str] = None
    ireturnSig: Optional[str] = None
    ireturnReturns: Optional[list] = None
    siteLines: Optional[list] = None
    # (2026-12-01) 배열 **전체** 슬롯(valueKind "array" — 배열을 통째로 callee 에 넘기는 등 원소 접근 슬롯이 없을 때)의 원소 입력 정보.
    #   {"dynamic": bool, "length": 정적 길이 | None, "leaves": 원소 안의 입력 칸 접미사(원소가 값 타입이면 [""], struct 면 [".a", ".b"])}.
    #   원소는 `key[0]`, `key[1].a` 처럼 **리터럴 index** 로 입력한다(배열 = 원소 목록, 동적 배열 길이 = 입력한 원소 수).
    arrayElements: Optional[dict] = None
    # (2026-12-02, INPUT_KEY_MODEL_DESIGN §3.1 규칙 A) 이 슬롯의 뿌리가 mapping 키 값에 영향을 주는 진입 이름(인덱스 변수)이면 그 경로 —
    #   "direct"(키 식에 바로 나옴) | "data"(지역변수·callee 반환을 거침) | "control"(키 값을 바꾸는 분기 조건). 값 하나로만 입력한다.
    indexVar: Optional[str] = None
    # (2026-12-02, Analyzer/EntryEquiv) 키 안 내부 함수 호출을 진입 시점 식으로 바꾼 키(`userInfo[_msgSender()]` → `userInfo[msg.sender]`).
    #   호출 대상 본문이 `return E;` 한 문장이고 E 가 진입 시점 식일 때만. 입력은 이 키로 넣으면 된다(match_slot·규칙 B). 원래 key 는 그대로.
    entryKey: Optional[str] = None
    # (2026-12-10, DECISIONS 27-18 · KEY_REWRITE_DESIGN §2) index 가 for 반복 변수 — 머리를 구문으로 읽은 것:
    #   [{var, init, step, op("<"|"<="), bound(정수 리터럴 또는 진입 시점 식)}]. 키 템플릿 = entryKey 가 있으면 그것, 없으면 key.
    #   사용자는 var 자리에 init, init+step, … (bound 전까지)를 넣은 구체 키로 칸을 만든다(match_slot). 값을 정하지 않는다.
    loopIndex: Optional[list] = None
    # (2026-12-10, Tribe) 키 템플릿(entryKey ?? key)이 진입 시점 키인 조건 — [[읽는 경로, 먼저 쓰였을 수 있는 경로], …] 가 **모두 서로 다른 칸**
    #   일 때만(`checkpoints[B][numCheckpoints[B] - 1]` 은 앞에서 `numCheckpoints[A]` 를 썼으니 A ≠ B 여야). 값은 입력에 달렸으므로 판정은 사용자 몫.
    distinctFrom: Optional[list] = None


@dataclass
class IntentItem:
    scopeKind: Literal["During", "Post"]
    text: str
    line: Optional[int] = None  # @During = 라인-스코프, @Post = 함수-스코프(None)


@dataclass
class FunctionOutline:
    """소스에 실제로 존재하는 디버그 가능한 함수 하나.

    프론트 함수 목록이 `mock/workspace.json` 에 고정돼 있어 사용자가 자기 .sol 을 열어도
    mock 의 함수가 뜨던 문제(§A ①)를 없애기 위한 계약. `frontend/src/state/store.ts`
    의 `FunctionMeta` 와 1:1 (name / contract / startLine / source) + endLine·signature.
    """
    contract: str
    name: str
    signature: str          # 예: "(uint256)" — 오버로딩 구분용(프론트는 아직 미사용)
    startLine: int          # `function f(...) ... {` 선언 라인 (컨트랙트-절대)
    endLine: int            # 닫는 `}` 라인
    source: str             # 선언~닫는 괄호까지 원문


@dataclass
class Scope:
    contract: str
    function: str


@dataclass
class Diagnostic:
    """누적 코드 게이트 결과 — ANTLR 문법(update) · solc 컴파일(analyze_source·update, `solc_gate`) · 분석 중 소스 오류."""
    line: int
    message: str
    severity: Literal["error", "warning"] = "error"
    # (2026-10-22) syntax = 문법(SyntaxValid 게이트), semantic = 사용자 소스 의미 오류(SourceError)
    # (2026-11-24) compile = solc 오류
    category: Literal["syntax", "compile", "semantic"] = "syntax"
    # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.4) 디버그 입력 판정 — 키 단위로 거부된 입력에만.
    #   inputVerdict: Contradictory | Unsupported | Invalid,  inputReason: contradictory | unsupported | missing_dependency |
    #   index_var_range | malformed | type_path
    inputVerdict: Optional[str] = None
    inputReason: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# 단계별 산출물
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class Structure:
    """analyze() 산출 — CFG 구조 + 빈 debug 슬롯. 값/상태 없음.
    diagnostics 가 비어있지 않으면 누적 코드가 syntax-invalid → 이전 valid 구조 유지하고 표시만."""
    scope: Scope
    cfg: CFG                         # nodes.state == {} (구조만)
    debug_slots: list[DebugSlot] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)


@dataclass
class CfgWithStates:
    """evaluate() 산출 — fixpoint 후 states 채워진 CFG + ⊤ 변수.
    restore 전에 직렬화된 불변 스냅샷 사본."""
    scope: Scope
    cfg: CFG                         # nodes.state 채워짐 = navigation substrate
    # N4: Step Into 대상 callee 들의 CFG(상태 포함). 키 = `CalleeRef.key`.
    #   호출 지점별로 분리된다 — 같은 callee 를 두 곳에서 부르면 **별개 엔트리**다.
    callees: dict[str, CFG] = field(default_factory=dict)
    top_vars: list[TopVar] = field(default_factory=list)
    # debug 값 입력 오류(잘못된 interval 등). 비어있지 않으면 프론트가 슬롯 옆에 표시(Fix A).
    diagnostics: list[Diagnostic] = field(default_factory=list)
    # (2026-11-27) 변수 방식 입력(`userInfo[pid][msg.sender].amount`)이 이번 입력에서 고른 칸 — 화면의 "지금 → 칸" 표시
    slotCells: dict[str, str] = field(default_factory=dict)
    # (2026-11-27) 이번 해석에 실제로 놓인 입력 수. 0 = 입력 없이 적용 → 모든 진입 값 ⊤ 로 실행(적용 전 = evaluate 를 부르지 않음 과 구분)
    appliedInputs: int = 0
    # (2026-12-14, DECISIONS C-37) C3 — 함수 단위 종료 양상(v1 범위 기준): {mode, normal_exit, revert_reach, sources, unknown, tags, scope}
    termination: Optional[dict] = None


# ─────────────────────────────────────────────────────────────────────────────
# 의존성 명세 (Root B 입력)
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class DepSpec:
    name: str
    kind: Literal["interface", "library", "contract"]
    source: Optional[str] = None  # 최초 빌드용 원문 (.sol). 이미 빌드됐으면 None.


@dataclass
class DepInfo:
    name: str
    kind: Literal["interface", "library", "contract"]
    status: Literal["ready", "building", "error"]


# ─────────────────────────────────────────────────────────────────────────────
# 뷰 직렬화기 (엔진 FunctionCFG → 프론트 CFG). 코어 밖, 순수 함수.
#   상태 직렬화는 RecordManager._flatten_var/_serialize_val(이미 검증된 interval→str) 재사용.
# ─────────────────────────────────────────────────────────────────────────────


def _node_flags(n) -> list[NodeFlag]:
    """엔진 CFGNode 의 role 플래그 → 프론트 NodeFlag 목록."""
    flags: list[NodeFlag] = []
    if getattr(n, "condition_node", False):
        flags.append("condition")
    if getattr(n, "branch_node", False):
        flags.append("branch_then" if getattr(n, "is_true_branch", False) else "branch_else")
    if getattr(n, "join_point_node", False):
        flags.append("merge")
    if getattr(n, "fixpoint_evaluation_node", False):
        flags.append("fixpoint_evaluation")
    if getattr(n, "loop_exit_node", False) and not getattr(n, "is_do_exit", False):
        # (2026-12-04) do-while 출구는 조건과 같은 줄(`} while (c);`)이라 착지 노드로 내지 않는다(S2 — 한 줄 한 착지).
        #   반복 요약의 착지 대상은 그 다음 노드가 된다.
        flags.append("loop_exit")
    if getattr(n, "is_loop_body", False):
        flags.append("loop_body")
    if getattr(n, "is_for_init", False):          # (K1)
        flags.append("loop_init")
    if getattr(n, "is_for_increment", False):     # (K1)
        flags.append("loop_incr")
    if (getattr(n, "function_exit_node", False)
            or getattr(n, "return_exit_node", False)
            or getattr(n, "error_exit_node", False)):
        flags.append("exit")
    return flags


def _serialize_node_state(n, recorder, env=None) -> dict[str, str]:
    """CFGNode.variables(name→Variables) → {name: "[lo,hi]"/"address(⊤)"/...}. env 를 주면 그 환경(IN 상태 등).
    RecordManager._flatten_var 는 인스턴스 상태에 의존하지 않는 순수 평탄화라 재사용 가능."""
    flat: dict[str, str] = {}
    for name, var in (getattr(n, "variables", {}) if env is None else env).items():
        if name.startswith("\x1d") or "" in name or "" in name:      # 내부용 키 (shadowing 보관 · storage 참조의 숨은 index · (C-42) 조건의 임시 값)
            continue
        recorder._flatten_var(var, name, flat)  # fail-loud: 직렬화 구멍은 그대로 터뜨림
    from Domain.Variable import StorageRef
    # (2026-11-27) storage 참조의 표시 — 숨은 index 이름(`pool␞site.k0`)을 그 값으로 바꾼다(`poolInfo[0]`)
    vars_ = getattr(n, "variables", {}) if env is None else env
    hidden = _hidden_texts(vars_)
    for name, var in vars_.items():
        if isinstance(var, StorageRef) and getattr(var, "memory", False) and "\x1e" not in name:
            # (2026-11-27, 4단계) memory 변수 = 가리키는 heap 객체의 값(후보가 여럿이면 합친 값)
            objs = [vars_.get(getattr(t, "identifier", None)) for t in (var.targets or [])]
            objs = [o for o in objs if o is not None]
            if objs:
                from Utils.Helper import VariableEnv as _VE
                merged = objs[0]
                for o in objs[1:]:
                    merged = _VE._merge_values(merged, o, "join")
                for k in [k for k in flat if k == name or k.startswith(name + ".") or k.startswith(name + "[")]:
                    del flat[k]
                recorder._flatten_var(_display_materialize(merged, vars_), name, flat)
            continue
        if isinstance(var, StorageRef) and name in flat and "\x1e" not in name:
            txt = flat[name]
            for hk, text in {**hidden, **{k: _index_value_text(v) for k, v in (getattr(var, "hidden", None) or {}).items()}}.items():
                if hk in txt:
                    txt = txt.replace(hk, text)
            flat[name] = txt
    flat = _plain_names(flat, hidden)
    # ⊥(bottom = 도달 불가 분기) 가독화: "[None,None]" → "⊥"
    return {k: ("⊥" if v == "[None,None]" else v) for k, v in flat.items()}


def _hidden_texts(env) -> dict:
    """환경의 숨은 이름 → 밖에 적을 글. 숨은 index 는 그 값이다. memory 객체(`@heap…`)는 값이 없으므로 그 객체만 가리키는 보이는 변수가 하나일 때 그 이름으로
    적는다(`reserves[params.asset]`). 둘 이상이거나 없으면 `?`."""
    from Domain.Variable import StorageRef
    own: dict = {}
    for name, v in env.items():
        if isinstance(v, StorageRef) and getattr(v, "memory", False) and not any(c in name for c in "\x1d\x1e\x1f"):
            ts = {getattr(t, "identifier", None) for t in (v.targets or [])}
            if len(ts) == 1:
                own.setdefault(ts.pop(), []).append(name)
    return {k: (own[k][0] if len(own.get(k, ())) == 1 else "?") if k.startswith("@heap") else _index_value_text(v) for k, v in env.items() if "\x1e" in k}


def _plain_names(flat, hidden) -> dict:
    """(2026-12-17, KNOWN_ISSUES I70) 칸 이름 속 숨은 이름을 _hidden_texts 의 글로 적는다(참조의 표시와 같은 규칙) — `s[d␞7f2c.k0].n` → `s[[0,1]].n`. 환경에 없는 것은 `?`.
    같은 글이 되는 다른 칸은 번호로 가른다."""
    if not any("\x1e" in k for k in flat):
        return flat
    out = {k: v for k, v in flat.items() if "\x1e" not in k}
    for k, v in flat.items():
        if "\x1e" not in k:
            continue
        for hk in sorted(hidden, key=len, reverse=True):
            if hk in k and hidden[hk] != "?":            # 모르는 것은 아래에서 대괄호 안 전체를 `?` 로
                k = k.replace(hk, _re.sub(r"\w*Interval\(\[(-?\d+), ?(-?\d+)\]\)", r"[\1,\2]", hidden[hk]))
        k = _re.sub(r"[^\[\].]*\x1e[^\[\]]*", "?", k)
        n, name = 1, k
        while name in out:
            n += 1
            name = f"{k} ({n})"
        out[name] = v
    return out


def _display_materialize(obj, env, depth=0):
    """(2026-11-27, 4단계) 표시용 — memory 객체 안의 포인터(`s1.arr`)를 가리키는 객체의 값으로 푼 사본."""
    from Domain.Variable import StorageRef, StructVariable, ArrayVariable
    from Utils.Helper import VariableEnv as _VE
    if depth > 4:
        return obj
    def resolve(ptr):
        objs = [env.get(getattr(t, "identifier", None)) for t in (ptr.targets or [])
                if getattr(t, "context", None) == "IdentifierExpContext"]
        if not objs or any(o is None for o in objs) or len(objs) != len(ptr.targets or []):
            return None
        m = objs[0]
        for o in objs[1:]:
            m = _VE._merge_values(m, o, "join")
        return _display_materialize(m, env, depth + 1)
    if isinstance(obj, (StructVariable, ArrayVariable)):
        out = _VE.copy_single_variable(obj)
        items = out.members if isinstance(out, StructVariable) else out.elements
        for k, v in list(items.items()):
            if isinstance(v, StorageRef) and getattr(v, "memory", False):
                rv = resolve(v)
                if rv is not None:
                    rv = _VE.copy_single_variable(rv)
                    rv.identifier = getattr(v, "identifier", None)
                    items[k] = rv
            elif isinstance(v, (StructVariable, ArrayVariable)):
                items[k] = _display_materialize(v, env, depth + 1)
        if isinstance(out, ArrayVariable) and isinstance(out.summary, StorageRef) and getattr(out.summary, "memory", False):
            # (I59) 구체화하지 않은 원소의 기본 객체 — 선언 기본값 그대로면 보이지 않는다(_flatten_summary 와 같은 규칙)
            from Domain.Variable import rename_tree
            rv = resolve(out.summary)
            if rv is not None:
                rv = _VE.copy_single_variable(rv)
                rename_tree(rv, f"{out.identifier}[*]")
                out.summary = None if _VE._single_equal(rv, out.fresh_default_of()) else rv
        return out
    return obj


def _index_value_text(v) -> str:
    """숨은 index 값 → 표시: 한 점 interval 은 그 수, 한 주소는 `symbolicAddress N`, 그 밖은 범위 그대로."""
    val = getattr(v, "value", v)
    t = str(val)
    m = _re.fullmatch(r"\[(-?\d+),\s*(-?\d+)\]", t) or _re.fullmatch(r"\w*Interval\(\[(-?\d+),\s*(-?\d+)\]\)", t)
    if m and m.group(1) == m.group(2):
        return m.group(1)
    a = _re.fullmatch(r"AddressSet\(\{(\d+)\}\)", t)
    if a:
        return f"symbolicAddress {a.group(1)}"
    return t


_LOOP_COND_TYPES = ("while", "for", "do_while")


def _is_loop_head(n) -> bool:
    return (getattr(n, "condition_node", False)
            and getattr(n, "condition_node_type", None) in _LOOP_COND_TYPES)


def _loop_region(fcfg, head) -> set:
    """head 에서 전진하며 모은 루프 본문. 절단점은 **자기 false 후속**뿐.

    `Engine.traverse_loop_nodes`(⑮)와 **같은 규칙**이다. 엔진 인스턴스 없이 그래프만으로
    계산해야 하므로 여기 한 번 더 둔다 — 규칙이 갈라지면 "중첩 판정" 이 엔진과 어긋난다.
    """
    G = fcfg.graph
    own_exit = {s for s in G.successors(head)
                if G[head][s].get("condition") is False}
    seen: set = set()
    stack = [head]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for s in G.successors(cur):
            if s in own_exit:
                continue
            stack.append(s)
    return seen


def _nested_loop_heads(fcfg) -> set:
    """다른 루프 본문 안에 있는 루프 헤더들 = **최외곽이 아닌** 루프.

    ★ `loop_delta` 는 **최외곽 루프 기준**으로만 내보낸다(사용자 결정). 이유:
      N2 의 step forward 는 최외곽 루프를 통째로 접고 그 **뒤**로 착지하므로, 안쪽 루프는
      애초에 navigation 착지점이 되지 않는다. 안쪽 delta 는 보여줄 자리가 없다.

    ⚠ 그냥 "안 내보낸다" 가 아니라 **걸러야** 한다. 안쪽 루프의 `loopDelta` 는 증분 빌드
      도중(아직 바깥 루프 본문에 편입되기 전) `reinterpret_from` 이 안쪽 헤더를 loop head
      로 만나 `fixpoint(안쪽)` 을 직접 불렀을 때 ledger 에 기록되고, 그 뒤로 갱신되지 않아
      **낡은 스냅샷**으로 남는다. 없는 것보다 나쁘다.
      판정을 직렬화 시점에 매번 다시 하므로 ledger 가 낡아도 영향받지 않는다.
    """
    heads = [n for n in fcfg.graph.nodes() if _is_loop_head(n)]
    if len(heads) < 2:
        return set()
    nested: set = set()
    for h in heads:
        for other in heads:
            if other is h:
                continue
            if h in _loop_region(fcfg, other):
                nested.add(h)
                break
    return nested


def _external_call_roots(ccf, interface_names, contract_cfgs) -> dict:
    """**외부 호출의 루트 식별자** → 그 호출 대상의 선언 타입명.

    두 형태를 모두 덮는다:
      · 캐스트 `IFoo(a).f()` / `Vault(a).f()` → 루트가 **타입 이름** 자체
      · 변수  `v.f()`                        → 루트가 변수명, 타입은 `typeInfo.interfaceName`

    ★ (2026-10-23 사용자 결정, F49 폐기) **인터페이스만**. IReturn 은 본문이 없는 인터페이스 호출의 반환값을 입력으로 주는
      장치다 — 본문이 있는 컨트랙트 타입(`ERC20(x).f()`, `Vault v; v.f()`)은 그 본문을 실행해야 하는 대상이지 입력이 아니다.
      다른 컨트랙트 인스턴스의 storage 모델링은 future work(그때까지 컨트랙트 타입 외부 호출 반환은 ⊤).

    ⚠ 이 판정은 **@IReturn 슬롯 도출(`_derive_debug_slots`)과 opaque 호출 표시(N4)** 양쪽이
      쓴다. 두 곳에 각각 적으면 조용히 어긋나므로 여기 한 곳에만 둔다.
    """
    from Utils.CFG import LibraryCFG
    interface_names = interface_names or set()
    contract_cfgs = contract_cfgs or {}
    roots: dict = {}
    # 타입 이름 (캐스트 형태)
    for nm in interface_names:
        roots[nm] = nm
    # 그 타입의 상태변수 (변수 형태) — visitor 는 컨트랙트 타입도 typeCategory "interface" 로 적으므로 이름으로 가른다
    svn = getattr(ccf, "state_variable_node", None) if ccf is not None else None
    for nm, var in ((getattr(svn, "variables", {}) if svn is not None else {}) or {}).items():
        ifc = getattr(getattr(var, "typeInfo", None), "interfaceName", None)
        if ifc and ifc in interface_names:
            roots[nm] = ifc
    return roots


def _loop_delta(n, recorder, nested_heads: set) -> Optional[dict[str, str]]:
    """루프 헤더 노드면 ledger 의 `loopDelta`(진입 전 ↔ 수렴 후 바뀐 변수)를 꺼낸다.

    `Engine.fixpoint` 가 고정점 후 `head.src_line` 에
    `{"kind": "loopDelta", "vars": {경로: 직렬화값}}` 로 적어둔다. 엔진에는 이미 있었지만
    `engine_api` 가 `RecordManager.ledger` 를 전혀 보지 않아 웹으로 오지 않았다(N3).

    ⚠ 한 소스 라인에 노드가 여러 개 있을 수 있다(`for (i=0; i<n; i++)` → init/cond/update).
      그래서 **루프 조건 노드에만** 붙인다. 라인만으로 매칭하면 같은 delta 가 중복된다.
    ⚠ 중첩 내부 루프는 제외한다 — `_nested_loop_heads` 참조.
    """
    if not _is_loop_head(n):
        return None
    if n in nested_heads:
        return None
    ln = getattr(n, "src_line", None)
    if ln is None:
        return None
    # ledger 는 defaultdict(list) — `.get` 으로 읽어 빈 키 생성을 막는다.
    for rec in recorder.ledger.get(ln, ()):
        if rec.get("kind") == "loopDelta":
            return dict(rec.get("vars") or {})
    return None


def _loop_exits(n, recorder) -> Optional[list["LoopExit"]]:
    """(K3) 루프 헤더면 `Engine._fixpoint_impl` 이 남긴 탈출 경로 요약을 직렬화한다.

    엔진은 loop-exit 노드의 env 를 **선행별로 계산해 join** 한다. 그 중간 flow 를
    버리지 않고 `head.loop_exits` 에 (깊은 복사로) 남겨 두므로, 여기서는 직렬화만 한다
    — 추가 계산도, restore 로 값이 사라질 위험도 없다.
    """
    raw = getattr(n, "loop_exits", None)
    if not raw:
        return None
    out: list[LoopExit] = []
    for d in raw:
        env = d.get("env")
        out.append(LoopExit(
            kind=d["kind"], from_=d["from"], to=d["to"], feasible=bool(d["feasible"]),
            state=(_serialize_node_state(n, recorder, env) if env is not None else {}),
        ))
    return out


def _back_edges(fcfg) -> set:
    """dominator 기반 back edge 집합 {(u, v)}.

    (u, v) 가 back edge  ⟺  v 가 u 를 지배(dominate)한다.
    = 자연 루프(natural loop)의 retreating edge 정의 그대로. 엔진 flag
    (`fixpoint_evaluation_node` 등)에 기대지 않으므로 while/for/do-while/중첩을
    구분 없이 잡고, 플래그가 빠진 구조가 생겨도 깨지지 않는다.

    왜 필요한가: 프론트 `useNavigation` 은 이미 `kind !== 'back_edge'` 로 거르는데
    (`pred()` = backward, applyTick 의 `succOf()` = run-to-breakpoint) 라벨이 한 번도
    붙은 적이 없어 **필터가 무효**였다. decision #4 의 "back-edge 는 fixpoint 내부로
    흡수되어 navigation 에 노출 안 됨" 이 실제로는 안 지켜지고 있었다.
    """
    import networkx as nx
    G = fcfg.graph
    entry = fcfg.entry_node
    # entry 에서 도달 못 하는 노드는 idom 에 없다 → 아래 walk 가 즉시 False 로 빠짐.
    idom = nx.immediate_dominators(G, entry)
    back = set()
    for u, v in G.edges():
        cur = u
        while True:
            if cur is v:               # v 가 u 의 dominator 체인에 있음 = v dom u
                back.add((u, v))
                break
            nxt = idom.get(cur)
            if nxt is None or nxt is cur:   # 루트 도달 or 미지배 노드
                break
            cur = nxt
    return back


def _node_line_span(fcfg):
    """노드 `src_line` 의 min/max. `EngineSession._function_span` 은 세션-로컬
    `line_info` 를 쓰므로 **pkl 로 로드된 함수에는 None** 을 준다 — 그 폴백."""
    lns = [n.src_line for n in fcfg.graph.nodes()
           if getattr(n, "src_line", None) is not None and n.src_line > 0]
    return (min(lns), max(lns)) if lns else (None, None)


_MESSAGE_REASON = "오류 문구를 만드는 함수라 실행하지 않음"
# 본문을 펼치지 않은 내부 호출의 까닭(Engine._skipped_call 의 종류) — 외부 호출이 아니다
_SKIP_REASON = {"message": _MESSAGE_REASON,
                "recursion": "이미 실행 중인 함수를 다시 부르는 호출이라 들어가지 않음(요약)",
                "no_body": "본문이 없는 함수라 들어가지 않음",
                "variable": "함수 타입 변수로 부른 호출이라 들어가지 않음"}
_OPAQUE_REASON = ("외부 호출 — callee 코드가 타입으로 정해지지 않습니다 "
                  "(컨트랙트 타입 캐스트는 런타임 검사가 없어 주소에 배포된 코드가 실행됩니다). "
                  "@IReturn 으로 반환값을 지정하세요.")


def _build_callees(fcfg, ca, ext_roots):
    """S1 이 떠낸 callee 상태 → (callees 맵, 노드명 → CalleeRef 목록).

    ★ **enterable 목록은 실제로 하강한 것**(`Engine._capture_callee_states` 적재분)에서만
      만든다. 정적 스캔으로 추정하면 "호출처럼 보이지만 하강하지 않은 것" 을 잘못
      들어갈 수 있다고 표시한다.
    ★ **opaque 목록도 실행한 것**에서 만든다(C-45) — 외부 호출을 해석한 자리가 남긴 목록(Engine._trace_call).
    """
    # (2026-12-17 사용자 승인, DECISIONS C-42, KNOWN_ISSUES I49·I52) 포착본은 호출 나무다(자리 → 항목, 항목의 children = 그 안의 호출).
    #   callee 는 **호출 경로마다** 하나이고 키 = 대상부터의 자리를 ">" 로 이은 것(첫 단계 키는 예전과 같다). 같은 정적 노드라도 경로마다
    #   다른 키를 가리켜야 하므로 노드 → CalleeRef 표도 경로(그 CFG)마다 따로 만든다.
    cfgs: dict = {}

    def refs_of(children, prefix, trace):
        """한 CFG 안의 호출 자리들 → {노드 uid: [CalleeRef]}. 안쪽 callee CFG 도 여기서 직렬화한다.
        (2026-12-17 사용자 결정 "실제 실행 순서대로 해줘"·"화면에도 보여줘", DECISIONS C-44·C-45) 순서 = 실행이 끝난 순서(Engine._trace_call).
        외부 호출은 들어갈 수 없는 항목으로 제자리에 놓는다. 실행되지 않은 호출은 없다."""
        per_node: dict = {}
        inner = {(site, ordinal) for site, ordinal, _c, _f in children}
        place = {(site, ordinal): i for i, (site, ordinal, _x) in reversed(list(enumerate(trace)))}
        items = [(place.get(k[:2], len(trace)), k, ent) for k, ent in children.items()] + \
                [(i, (site, None, None, label), None) for i, (site, ordinal, label) in enumerate(trace) if label and (site, ordinal) not in inner]
        for _i, (site, ordinal, cname, cfunc), ent in sorted(items, key=lambda x: x[0]):
            if ent is None:
                label, why = (cfunc[1], _SKIP_REASON[cfunc[0]]) if isinstance(cfunc, tuple) else (cfunc, _OPAQUE_REASON)
                per_node.setdefault(site, []).append(CalleeRef(key="", label=label, enterable=False, reason=why))
                continue
            ccf = ((getattr(ca, "contract_cfgs", None) or {}).get(cname)
                   or (getattr(ca, "library_cfgs", None) or {}).get(cname))     # (2026-10-23) library callee 도 소유자가 잡힌다
            if ccf is None:
                continue
            key = "%s%s#%d#%s.%s" % (prefix + ">" if prefix else "", site, ordinal, cname or "?", cfunc)
            # 구조 = 실제로 실행한 그래프(오버로드가 정해지고 modifier 가 합쳐진 것). 소스 범위는 합치기 전 함수의 것
            fc = ent["fcfg"]
            lo, hi = _node_line_span(getattr(fc, "_live_origin", fc))
            per_node.setdefault(site, []).append(CalleeRef(
                key=key, label="%s.%s" % (cname or "?", cfunc), enterable=True,
                contract=cname, name=cfunc, start_line=lo, end_line=hi))
            # ⚠ callee 에는 loop_delta 를 붙이지 않는다 — ledger 는 **라인 번호** 키라서
            #   pkl callee 의 라인이 사용자 파일의 라인과 겹치면 엉뚱한 delta 가 붙는다.
            # 의존성 callee 는 소스가 세션에 없다 → 빌드 시점 display_line 만 쓴다(세션 줄로 계산하면 다른 파일 줄이 섞인다)
            cfgs[key] = None                    # 순서 = 바깥이 먼저
            cfgs[key] = _serialize_cfg(fc, ca.recorder, with_states=True,
                                       states_override=ent["state"], in_states_override=ent["in_state"],
                                       node_callees=refs_of(ent["children"], key, ent["trace"]), with_loop_delta=False,
                                       code_lines=None if getattr(ccf, "from_dependency", False) else ca.sa.full_code_lines,
                                       loop_exits_override=ent["loop_exits"])
        return per_node

    return cfgs, refs_of(getattr(ca, "_frozen_callee_states", None) or {}, "", getattr(ca, "_call_trace", None) or [])


# ─────────────────────────────────────────────────────────────────────────────
# (2026-12-14, DECISIONS C-37 — LOG_impl I-127·I-128) C3 계측: require·assert 실패 쪽 MayFail + 함수 단위 종료 양상.
#   추가 정보일 뿐 기존 출력에 끼어들지 않는다 — 대상 쪽은 직렬화가 끝난 뒤, callee 쪽은 엔진 고리(callee_capture_hook)에서
#   상태를 떠낸 뒤에 계산하고, 계산이 건드릴 수 있는 엔진 상태(_frozen_callee_states·analysis_per_line·호출 지점·기록 스위치)는 되돌린다.
#   값: unreachable(IN ⊥) | may_fail(refine(IN, ¬cond) ≠ ⊥ ∧ cond 가 거짓일 수 있음) | never_fails | unknown:<사유>.
#   ERROR 직전의 revert 문 노드는 도달하면 may_fail. 범위 v2(C3_SCOPE) — 다른 revert 원인은 꼬리표(tags)만.
# ─────────────────────────────────────────────────────────────────────────────
C3_SCOPE = ("v2: 소스에 적힌 되돌림만 계산한다 — require·assert·revert 문(assembly 안의 revert·invalid 문 포함)·루프 탈출 revert(K3)·callee 안의 같은 것. "
            "코드에 적히지 않고 컴파일러나 EVM 이 만드는 되돌림은 계산하지 않는다 — checked 산술 넘침, 외부 호출의 되돌림, 배열 범위, 0 나누기, abi.decode 실패, "
            "ETH 전송 실패(transfer — 외부 호출과 따로), 너무 큰 memory 할당, 그 밖에 enum 변환, 빈 배열 pop, calldata 슬라이스 범위, payable 아닌 함수에 ETH, 계약 생성 실패, gas 부족. "
            "checked 산술·나누기·index 접근·외부 호출은 코드에 있는지만 tags 로 적는다. "
            "오류 문구를 만드는 함수는 실행하지 않으므로(view·pure 이고 memory 변수를 받지 않을 때) 그 안의 되돌림도 계산하지 않는다")


def _c3_iter_ir(x, depth=0, seen=None):
    """IR(Statement·Expression·목록·dict) 안의 Expression 을 모두 낸다(기록용 꼬리표·호출 검사)."""
    from Domain.IR import Expression
    if seen is None:
        seen = set()
    if x is None or depth > 80 or id(x) in seen:
        return
    if isinstance(x, (list, tuple)):
        for v in x:
            yield from _c3_iter_ir(v, depth + 1, seen)
        return
    if isinstance(x, dict):
        for v in x.values():
            yield from _c3_iter_ir(v, depth + 1, seen)
        return
    if not hasattr(x, "__dict__") or isinstance(x, (str, int, float, bool)):
        return
    mod = type(x).__module__ or ""
    if not mod.startswith("Domain.IR"):
        return
    seen.add(id(x))
    if isinstance(x, Expression):
        yield x
    for k, v in vars(x).items():
        if k.startswith("_"):
            continue
        yield from _c3_iter_ir(v, depth + 1, seen)


def _c3_has_call(expr) -> bool:
    return any(getattr(e, "function", None) is not None for e in _c3_iter_ir(expr))


def _c3_node_values(engine, ca, fcfg, frozen_ctx=None) -> dict:
    """fcfg(살아 있는 환경) → {노드 uid: 값}. 루프 탈출 요약의 revert 경로는 "<헤더 uid>>loop_exit" 로.
    frozen_ctx 를 주면(대상 함수, evaluate 뒤) 그 동안 current_target_function_cfg 를 frozen 으로 둔다."""
    from Utils.Helper import VariableEnv
    saved = (getattr(ca, "current_target_function_cfg", None), engine._record_enabled,
             getattr(engine, "_call_site_node", None), getattr(ca, "callee_capture_hook", None))
    saved_capture, ca._capture_debug_fcfg = getattr(ca, "_capture_debug_fcfg", False), False      # (C-42) 확인용 계산 — callee 를 기록하지 않는다
    led = ca.analysis_per_line
    saved_led = {k: (list(v) if isinstance(v, list) else v) for k, v in led.items()}
    if frozen_ctx is not None:
        ca.current_target_function_cfg = frozen_ctx
    engine._record_enabled = False
    ca.callee_capture_hook = None
    G = fcfg.graph
    err = fcfg.get_error_exit_node()
    out = {}
    try:
        for n in G.nodes():
            env = getattr(n, "variables", None)
            dead = (not env) or engine._is_bottom_env(env)
            if getattr(n, "condition_node", False) and getattr(n, "condition_node_type", None) in ("require", "assert"):
                if dead:
                    out[n.uid] = "unreachable"
                    continue
                expr = engine._cond_expr(n)
                if expr is None:
                    out[n.uid] = "unknown:no_condition"
                    continue
                fv = VariableEnv.copy_variables(env)
                engine._call_site_node = n
                try:
                    engine.ref.update_variables_with_condition(fv, expr, False)
                    ok = engine._branch_feasible(fv, expr, False)
                except Exception as ex:                      # noqa: BLE001 — 숨기지 않고 사유로 남긴다
                    out[n.uid] = "unknown:%s" % type(ex).__name__
                    continue
                out[n.uid] = "may_fail" if ok else "never_fails"
            elif err is not None and n is not err and G.has_edge(n, err) and not getattr(n, "condition_node", False):
                out[n.uid] = "unreachable" if dead else "may_fail"
            for d in getattr(n, "loop_exits", None) or []:
                if d.get("kind") == "revert" and d.get("feasible"):
                    out["%s>loop_exit" % n.uid] = "may_fail"
    finally:
        ca.current_target_function_cfg, engine._record_enabled, engine._call_site_node, ca.callee_capture_hook = saved
        ca._capture_debug_fcfg = saved_capture
        led.clear()
        led.update(saved_led)
    return out


def _c3_tags(fcfgs, cfgs) -> list:
    """다른 revert 원인 꼬리표(사용자 결정: 계산하지 않고 표시만)."""
    tags = set()
    for fc in fcfgs:
        for n in fc.graph.nodes():
            unchecked = bool(getattr(n, "unchecked_block", False))
            for e in _c3_iter_ir(list(getattr(n, "statements", None) or []) + [getattr(n, "condition_expr", None)]):
                op = getattr(e, "operator", None)
                if op in ("+", "-", "*", "**", "++", "--", "+=", "-=", "*=") and not unchecked:
                    tags.add("has_checked_arith")
                elif op in ("/", "%", "/=", "%="):
                    tags.add("has_div_mod")
                if getattr(e, "index", None) is not None:
                    tags.add("has_index_access")
    for c in cfgs:
        for n in c.nodes:
            if any(not r.enterable and r.reason == _OPAQUE_REASON for r in (n.callees or [])):      # 본문을 펼치지 않은 내부 호출은 외부 호출이 아니다
                tags.add("has_external_call")
    return sorted(tags)



def _serialize_cfg(fcfg, recorder, with_states: bool, states_override=None,
                   node_callees=None, with_loop_delta: bool = True, in_states_override=None,
                   code_lines=None, loop_exits_override=None) -> CFG:
    """엔진 FunctionCFG(graph=networkx DiGraph, 노드=CFGNode) → 프론트 CFG.
    with_states=False 면 state={} (analyze 구조 단계). True 면 추상상태 채움(evaluate)."""
    nodes: list[CFGNode] = []
    # 루프당 한 번만 계산 (노드 루프 안에서 부르면 O(루프²×노드)가 된다)
    nested_heads = _nested_loop_heads(fcfg) if (with_states and with_loop_delta) else set()
    node_callees = node_callees or {}
    from Utils.DisplayLines import join_display_lines
    disp = join_display_lines(fcfg, code_lines)

    def _in_of(n, st, ist_given):
        # IN 이 없는 노드: 문장이 없으면 IN == OUT(join·분기), 문장이 있으면 worklist 를 거치지 않은
        # 루프 본문(fixpoint 가 처리) — 실행 전 상태를 따로 갖지 않으므로 비워 둔다(프론트는 루프에 들어가지 않는다).
        if ist_given is not None:
            return ist_given
        #   catch 의 파라미터 선언만 있는 지점은 문장이 없는 분기 지점과 같다(2026-12-18, KNOWN_ISSUES I80)
        return st if all(getattr(s, "unknown", False) for s in getattr(n, "statements", None) or []) else {}

    for n in fcfg.graph.nodes():
        join_from = None
        if getattr(n, "join_point_node", False):
            join_from = [p.uid for p in fcfg.graph.predecessors(n)]
        refs = node_callees.get(n.uid) or None
        flags = _node_flags(n)
        if refs:                                    # N4
            flags.append("call")
            if not any(r.enterable for r in refs):
                flags.append("opaque")
        # states_override = callee 직렬화용. callee 의 live `.variables` 는 restore 로
        #   baseline 이 복원돼 있으므로, S1 이 복귀 직전에 떠낸 dict 를 써야 한다.
        if with_states:
            if states_override is not None:
                st = states_override.get(n.uid, {})
                ist = _in_of(n, st, (in_states_override or {}).get(n.uid))
            else:
                st = _serialize_node_state(n, recorder)
                inn = getattr(n, "in_variables", None)
                ist = _in_of(n, st, None if inn is None else _serialize_node_state(n, recorder, inn))
        else:
            st = ist = {}
        src = n.src_line if getattr(n, "src_line", None) is not None else -1
        nodes.append(CFGNode(
            id=n.uid,
            name=n.name,
            src_line=src,
            display_line=disp.get(n.uid, src),
            flags=flags,
            cond_type=getattr(n, "condition_node_type", None),
            state=st,
            in_state=ist,
            join_from=join_from,
            callees=refs,
            # 구조 단계(analyze)엔 값이 없다 → delta 도 내보내지 않는다. ledger 에 이전
            # evaluate 의 loopDelta 가 남아 있어도 "값 없는 결과" 계약을 지킨다.
            loop_delta=(_loop_delta(n, recorder, nested_heads)
                        if (with_states and with_loop_delta) else None),
            # (K3) 구조 단계엔 값이 없다 → 탈출 요약도 내보내지 않는다(loop_delta 와 같은 계약).
            #   callee 는 떠낼 때 함께 떠낸 요약을 쓴다 — 살아 있는 노드에는 마지막 호출의 것이 남는다(C-42, KNOWN_ISSUES I52).
            loop_exits=(None if not with_states else _loop_exits(n, recorder) if loop_exits_override is None else
                        [LoopExit(kind=d["kind"], from_=d["from"], to=d["to"], feasible=bool(d["feasible"]), state=d["state"])
                         for d in loop_exits_override.get(n.uid, ())] or None),
            origin=(NodeOrigin(**n.modifier_origin) if getattr(n, "modifier_origin", None) else None),
            modifier_site=(ModifierSite(**n.modifier_site) if getattr(n, "modifier_site", None) else None),
        ))
    back = _back_edges(fcfg)
    edges: list[CFGEdge] = []
    for u, v, data in fcfg.graph.edges(data=True):
        cond = data.get("condition", None)
        # back_edge 가 true/false 보다 우선한다 — 프론트가 이 라벨로 navigation 에서
        # 엣지를 제외하기 때문(분기 표시보다 "여긴 되돌아가는 길" 이 더 중요).
        if (u, v) in back:
            kind: EdgeKind = "back_edge"
        else:
            kind = "true" if cond is True else "false" if cond is False else "normal"
        edges.append(CFGEdge(from_=u.uid, to=v.uid, kind=kind))
    ret = getattr(fcfg, "return_exit", None)
    err = getattr(fcfg, "error_exit", None)
    return CFG(
        entry=fcfg.entry_node.uid,
        exit=fcfg.exit_node.uid,
        nodes=nodes,
        edges=edges,
        return_exit=ret.uid if ret is not None else None,
        error_exit=err.uid if err is not None else None,
    )


_KIND_KW = {"StateVar": "@StateVar", "Param": "@Param",
            "GlobalVar": "@GlobalVar", "IReturn": "@IReturn"}


_ADDR_LIMIT = 1 << 160
_HEXDIGITS = frozenset("0123456789abcdefABCDEF")


def _parse_address_id(raw):
    """(2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 입력 id → (정수 | None, 오류 | None).
    (None, None) = 미입력(⊤). 정수는 그대로(생성기·하네스 길 — 엔진 입력 글이 예전과 같다), 글은 화면 규칙과 같다
    (frontend/src/debug/address.ts): `0x` 뒤 16진수 1–40 자리(대소문자 무관, 체크섬 검사 없음) 또는 앞자리 0 없는 십진수.
    2^160 이상·음수·그 밖의 글은 오류 — 예전엔 화면이 0(address(0))으로 바꿔 보냈다."""
    if raw is None:
        return None, None
    if isinstance(raw, bool):
        return None, f"주소 id 가 정수나 글이 아니다({raw!r})"
    if isinstance(raw, int):
        if raw < 0 or raw >= _ADDR_LIMIT:
            return None, f"주소는 160 비트다 — {raw} 는 범위 밖"
        return raw, None
    if not isinstance(raw, str):
        return None, f"주소 id 가 정수나 글이 아니다({raw!r})"
    t = raw.strip()
    if t == "":
        return None, None
    if t == "this":                                     # (2026-12-17, KNOWN_ISSUES I46) 이 컨트랙트 — `1` 은 이제 실제 주소 0x…01 이다
        from Domain.AddressSet import THIS_ADDRESS
        return THIS_ADDRESS, None
    if t[:2] in ("0x", "0X") and len(t) > 2 and all(c in _HEXDIGITS for c in t[2:]):
        if len(t) - 2 > 40:
            return None, f"주소는 160 비트(16진수 40 자리)다 — '{t}'"
        n = int(t[2:], 16)
    elif t.isascii() and t.isdigit() and (t == "0" or t[0] != "0"):
        n = int(t)
    else:
        return None, f"주소로 읽을 수 없다 — '{t}' (0x 뒤 16진수 40 자리까지, 앞자리 0 없는 십진수, 또는 this)"
    if n >= _ADDR_LIMIT:
        return None, f"주소는 160 비트다 — '{t}' 는 2^160 이상"
    return n, None


def _value_text(v: RangeValue) -> Optional[str]:
    """RangeValue → debugValue 캐논 텍스트(Solidity.g4 329-338). none → None(스킵)."""
    t = v.get("t")
    if t == "interval":
        return f'[{v["lo"]},{v["hi"]}]'
    if t == "bool":
        return v.get("v") or None  # true | false | any
    if t == "address":
        # (2026-12-15, I-147) 빈 글 = 미입력(None). 읽을 수 없는 값은 None 이 아니라 글을 돌려준다 — 빈칸으로 건너뛰지 않고
        #   `_debug_value_text` 가 오류로 알리게(evaluate 의 "빈 칸 = 입력 안 함" 분기가 이 함수의 None 을 본다).
        n, err = _parse_address_id(v.get("id"))
        if err is not None:
            return f'symbolicAddress {v.get("id")}'
        return None if n is None else f"symbolicAddress {n}"
    if t == "enum":
        # (2026-11-27) 멤버 이름 하나(`B` 또는 `S.B`). 비우면 미입력(= 모름)
        m = str(v.get("v") or "").strip()
        return m or None
    if t == "bytes":
        h = str(v.get("hex") or "").strip()
        return h or None                        # 비우면 미입력
    return None


def _bytes_value_text(v, slot):
    """(2026-12-02, P1-3) bytesN 값 → (`[n,n]`, None) | (None, 오류). 오른쪽 0 채움(`hex"…"` 의미)."""
    h = str(v.get("hex") or "").strip()
    if h.lower().startswith("0x"):
        h = h[2:]
    bits = int(getattr(slot, "bits", 0) or 0) if slot is not None else 0
    if not bits:
        return None, "동적 bytes·string 칸은 입력 형식이 없다(bytesN 만)"
    nbytes = bits // 8
    if not h or len(h) % 2 or any(c not in "0123456789abcdefABCDEF" for c in h):
        return None, f"bytes 값은 짝수 자리 16진수여야 한다('{v.get('hex')}')"
    if len(h) > nbytes * 2:
        return None, f"bytes{nbytes} 보다 길다({len(h) // 2} 바이트)"
    n = int(h.ljust(nbytes * 2, "0"), 16)
    return f"[{n},{n}]", None


_VALUE_KINDS = {"interval": "정수 범위", "bool": "참·거짓", "address": "주소", "enum": "enum 의 멤버", "bytes": "16진수"}


def _value_kind_error(v: RangeValue, slot: Optional["DebugSlot"]) -> Optional[str]:
    """(2026-12-19, KNOWN_ISSUES I75) 넣은 값의 종류가 칸과 맞는가. 맞지 않으면 까닭, 맞거나 비어 있으면 None.
    예전엔 모르는 종류(`{"t": "addr"}`)를 "넣지 않음" 으로 보고, bool 칸의 아무 글이나 받았다 — 넣은 사람이 모르게 모름으로 돌았다."""
    t = v.get("t")
    if t == "none":
        return None
    if t not in _VALUE_KINDS:
        return f"모르는 값의 종류 {t!r}"
    want = getattr(slot, "valueKind", None)
    if want in _VALUE_KINDS and t != want:
        return f"이 칸은 {_VALUE_KINDS[want]}를 받는다({_VALUE_KINDS[t]}를 넣었다)"
    if t == "bool" and v.get("v") not in ("true", "false", "any", "", None):
        return f"true, false, any 가운데 하나여야 한다({v.get('v')!r})"
    bits = getattr(slot, "bits", None)
    if t == "interval" and want == "interval" and bits:
        top = 1 << (bits - 1) if getattr(slot, "signed", False) else 1 << bits
        low = -top if getattr(slot, "signed", False) else 0
        for x in (v.get("lo"), v.get("hi")):
            try:
                n = int(str(x).strip(), 0)
            except ValueError:
                continue                        # 빈칸과 잘못된 글은 _debug_value_text 가 본다
            if not low <= n < top:
                return f"{n} 은 이 칸의 타입({'int' if low else 'uint'}{bits})의 범위 밖이다"
    members = getattr(slot, "enumMembers", None)
    m = str(v.get("v") or "").strip()
    if t == "enum" and m and members and m.rsplit(".", 1)[-1] not in members:
        return f"enum 의 멤버가 아니다({m!r}, 있는 것: {', '.join(members)})"
    return None


def _debug_value_text(v: RangeValue, slot: Optional["DebugSlot"]):
    """RangeValue → (캐논 텍스트|None, 에러|None). interval 빈 경계는 슬롯 타입 min/max 로 치환(Fix B).
      * 양쪽 빈칸 = 미입력 → (None, None) 스킵(무제약=⊤).
      * 한쪽만 빈칸 = 그 방향 무제약 → 타입 경계(uint256 [0,2²⁵⁶-1] / int256 [-2²⁵⁵,2²⁵⁵-1]).
      * 숫자 파싱 실패·lo>hi = (None, 에러메시지) → 상위에서 Diagnostic 로 표면화(Fix A)."""
    t = v.get("t")
    if t == "interval":
        lo, hi = str(v.get("lo", "")).strip(), str(v.get("hi", "")).strip()
        if lo == "" and hi == "":
            return None, None  # 미입력 슬롯 → seed 안 함
        signed = bool(getattr(slot, "signed", False)) if slot else False
        bits = int(getattr(slot, "bits", 256) or 256) if slot else 256
        if lo == "":
            lo = str(-(1 << (bits - 1)) if signed else 0)
        if hi == "":
            hi = str((1 << (bits - 1)) - 1 if signed else (1 << bits) - 1)
        try:
            loi, hii = int(lo, 0), int(hi, 0)
        except (ValueError, TypeError):
            return None, f"잘못된 interval 값 (lo='{v.get('lo')}', hi='{v.get('hi')}')"
        if loi > hii:
            return None, f"하한이 상한보다 큼 (lo={loi} > hi={hii})"
        return f"[{loi},{hii}]", None
    if t == "bool":
        x = v.get("v")
        if x in (None, ""):
            return None, None
        if x not in ("true", "false", "any"):      # (2026-12-19, KNOWN_ISSUES I75) 예전엔 아무 글이나 enum 멤버 이름으로 읽혔다
            return None, f"잘못된 bool 값 ({x!r}) — true, false, any 가운데 하나"
        return x, None
    if t == "address":
        # (2026-12-15, I-147) 예전엔 id 를 검사 없이 이어 붙였고, id 가 없으면 0(address(0))이었다. 이제 없으면 미입력,
        #   읽을 수 없거나 160 비트를 넘으면 오류. 정수 id 의 글은 예전과 같다(십진).
        n, err = _parse_address_id(v.get("id"))
        if err is not None:
            return None, err
        return (None, None) if n is None else (f"symbolicAddress {n}", None)
    if t == "enum":
        # (2026-11-27) 멤버 이름 하나. 비우면 미입력(= 모름)
        return _value_text(v), None
    if t == "bytes":
        if slot is not None and getattr(slot, "valueKind", None) != "bytes":
            return None, "bytes 값은 bytesN 칸에만 넣는다"
        return _bytes_value_text(v, slot)
    return None, None




def _norm_type(t: str) -> str:
    """overload 시그니처 대조용 타입 정규화 — (2026-12-03) 엔진 전체가 쓰는 표준 형태(Utils/TypeKey.canonical_type) 그대로.

    엔진의 `FunctionCFG.parameter_types`(ANTLR visitor 산출)와 외부 하네스가 넘기는 표기
    (solc AST 기반 manifest 등)는 어휘가 달라 문자열 동등 비교가 깨진다 —
    `uint`/`uint256`, `IERC20`/`user:IERC20`, `uint[] memory`/`uint256[]`, `struct ExponentialNoError.Exp`/`Exp`."""
    from Utils.TypeKey import canonical_type
    return canonical_type(t) or ""


def _norm_sig(types) -> str:
    return "(" + ",".join(_norm_type(t) for t in (types or [])) + ")"


def _collect_top_vars(fcfg, scope: str) -> list[TopVar]:
    """⊤(top) 으로 평가된 변수 수집(provenance 는 현재 엔진에 없어 None).
    1차: AddressSet/BytesSet.is_top. (interval-top 판별은 후속.)"""
    out: list[TopVar] = []
    seen: set[str] = set()
    for n in fcfg.graph.nodes():
        for name, var in getattr(n, "variables", {}).items():
            if name.startswith("\x1d") or "\x1f" in name or "\x1e" in name:      # 내부용 키 (shadowing 보관 · storage 참조의 숨은 index)
                continue
            val = getattr(var, "value", None)
            # AddressSet/BytesSet.is_top 는 bool 속성. interval 의 is_top 은 메서드라
            #   strict True 비교로 오탐 방지(interval-top 판별은 후속).
            if getattr(val, "is_top", None) is True and name not in seen:
                seen.add(name)
                out.append(TopVar(var=name, kind=type(val).__name__, node=n.uid,
                                  src_line=n.src_line if getattr(n, "src_line", None) is not None else -1,
                                  scope=scope, provenance=None))
    return out


# 엔진이 두 어휘를 혼용: 단일 절(_verify_during_clause_dynamic)=success/violation,
#   복합 절(_combine_logic_results)=satisfied/violated. 둘 다 정규화.
_VSTATUS: dict[str, VerdictStatus] = {
    "satisfied": "Satisfied", "success": "Satisfied",
    "violated": "Violated", "violation": "Violated",
    "warning": "Warning",
    "unreachable": "Unreachable",  # A2: 도달불가 노드(BOTTOM env)에 걸린 intent
}


def _extract_verdict(ca) -> list[VerdictItem]:
    """analysis_per_line(intent 검증 기록)을 프론트 VerdictItem 으로 변환.
    엔트리 type ∈ {during_intent, post_intent, during, post}, result=combined_result."""
    out: list[VerdictItem] = []
    apl = getattr(ca, "analysis_per_line", {}) or {}
    for line_no, entries in apl.items():
        for e in entries:
            etype = e.get("type", "")
            if etype not in ("during_intent", "post_intent", "during", "post"):
                continue
            r = e.get("result", {}) or {}
            status = _VSTATUS.get(r.get("status"), "Warning")  # error/pending/unknown → Warning
            det = r.get("details") if isinstance(r.get("details"), dict) else None
            risk = r.get("risk_score")
            if risk is None and det is not None:
                risk = det.get("risk_score")
            kind = "post" if "post" in etype else "during"
            out.append(VerdictItem(
                line=line_no, node="", type=kind, status=status,
                risk=float(risk or 0.0), region=(line_no, line_no),
                message=r.get("message", ""),
                falseRegions=_false_regions_out(det),
            ))
    return out


def _false_regions_out(details: Optional[dict]) -> Optional[dict]:
    """엔진 details.false_regions(내부 snake, [lo,hi] 정수) → 프론트 규약(camel, 경계 문자열).
    셋 다 None 이면 통째로 None(=위반 영역 정보 없음). 경계 문자열화 이유는 VerdictItem 참조."""
    raw = details.get("false_regions") if details else None
    if not isinstance(raw, dict):
        return None

    def _pair(p):
        if not p:
            return None
        return [str(p[0]), str(p[1])]

    lower = _pair(raw.get("lower_violation"))
    upper = _pair(raw.get("upper_violation"))
    overlap = _pair(raw.get("overlap_zone"))
    if lower is None and upper is None and overlap is None:
        return None
    return {"lowerViolation": lower, "upperViolation": upper, "overlapZone": overlap}


def _cfg_to_dict(cfg: CFG) -> dict:
    """CFG dataclass → 프론트 JSON dict. CFGEdge.from_ → "from" 으로 키 교정."""
    d = asdict(cfg)
    d["edges"] = [{"from": e["from_"], "to": e["to"], "kind": e["kind"]} for e in d["edges"]]
    return d


def _rename_all(text: str, to: dict) -> str:
    """(2026-12-17, KNOWN_ISSUES I73) 글 속의 이름들을 **한꺼번에** 바꾼다. 하나씩 차례로 바꾸면 `w(b, a)`(파라미터 a, b)에서 a → b 로 바꾼 것을 다시 a 로 바꿔
    `d[a][b]` 가 `d[b][a]` 아닌 `d[a][a]` 가 됐다 — 앞에서 쓴 칸을 알아보지 못해 입력 칸이 빠졌다."""
    if not to:
        return text
    rx = "|".join(_re.escape(n) for n in sorted(to, key=lambda n: (-len(n), n)))
    # (2026-12-25, 이어서 149) 이름 자리(_name_spans)만 바꾼다 — 문자열 리터럴 안의 글(`m["a"]`)과 `. ` 뒤 멤버 이름은 이름이 아니다
    spans = set(_name_spans(text))
    return _re.sub(r"(?<![\w$.])(?:%s)(?![\w$])" % rx,
                   lambda m: IrWalk.put(text, m.start(), m.end(), to[m[0]]) if m.span() in spans else m[0], text)   # 필요하면 괄호(I94)


def _callee_view(cfg: CFG) -> dict:
    """(2026-12-17, KNOWN_ISSUES I72) callee CFG → 프론트 JSON. callee 의 상태는 엔진이 실행 중에 글로 떠낸 것이라 내부 이름(`@heap␞…`, `z␞….k0`)이 남아 있다 —
    화면으로 보낼 때만 보이는 이름으로 바꾼다. evaluate 의 결과(기록)는 그대로다."""
    d = _cfg_to_dict(cfg)
    for n in d["nodes"]:
        for k in ("state", "in_state"):
            if n.get(k):
                n[k] = _view_state(n[k])
        for x in n.get("loop_exits") or []:
            x["state"] = _view_state(x["state"])
    return d


def _join_texts(vs) -> str:
    """가리키는 객체가 여럿일 때 한 칸의 글 — 같은 글이면 그 글, 구간들은 합친 구간, ⊥ 가 있으면 ⊥(그 환경은 도달 불가다), 그 밖은 나란히 적는다."""
    vs = list(dict.fromkeys(vs))
    if len(vs) == 1:
        return vs[0]
    if any("⊥" in v for v in vs):
        return "⊥"
    iv = [_re.fullmatch(r"\[(-?\d+), ?(-?\d+)\]", v) for v in vs]
    if all(iv):
        return "[%d,%d]" % (min(int(m[1]) for m in iv), max(int(m[2]) for m in iv))
    return " | ".join(vs)


def _view_state(flat: dict) -> dict:
    """글로 떠낸 상태의 내부 이름을 없앤다 — memory 변수 `q: → @heap␞i` 는 그 객체의 칸(`q.asset`)으로, 칸 이름·참조 글 속의 객체는 그것을 가리키는 변수 하나의
    이름으로(둘 이상이거나 없으면 `?`), 숨은 index 는 그 값으로 적는다. 대상 함수의 _serialize_node_state 와 같은 규칙이다."""
    if not any("\x1e" in k or "\x1e" in str(v) for k, v in flat.items()):
        return flat
    heap = lambda v: v[2:].split(" | ") if str(v).startswith("→ @heap") else []
    ids = sorted({t for v in flat.values() for t in heap(v)}, key=len, reverse=True)
    cells: dict = {}                                    # 객체 → {뒤에 붙는 글(`.asset`·`[0]`): 값}
    for k, v in flat.items():
        o = next((i for i in ids if k == i or k.startswith((i + ".", i + "["))), None) if k.startswith("@heap") else None
        if o is not None:
            cells.setdefault(o, {})[k[len(o):]] = v

    def open_(v, depth):
        """참조의 글 → {뒤에 붙는 글: 값}. 객체를 모르거나 너무 깊으면 빈 것."""
        got: dict = {}
        for o in heap(v):
            own_ = cells.get(o, {})
            for tail, x in own_.items():
                if any(heap(own_.get(tail[:i])) for i in range(1, len(tail)) if tail[i] in ".["):
                    continue                        # 멤버가 다른 객체를 가리키면 그 아래 이름은 더 쓰이지 않는 옛 객체(`…o.p`)의 칸이다
                inner = open_(x, depth + 1) if heap(x) and depth < 4 else {}
                for t2, y in (inner or {"": x}).items():
                    got.setdefault(tail + t2, []).append(y)
        return {t: _join_texts(ys) for t, ys in got.items()}
    own: dict = {}
    for k, v in flat.items():
        if "\x1e" not in k and len(heap(v)) == 1:
            own.setdefault(heap(v)[0], []).append(k)
    hidden = {o: own[o][0] if len(own.get(o, ())) == 1 else "?" for o in ids}
    for k, v in flat.items():
        if "\x1e" in k and not k.startswith("@heap") and "[" not in k and "→" not in str(v):      # 숨은 index 변수와 그 값
            one = _re.fullmatch(r"\[(-?\d+), ?(-?\d+)\]", str(v))
            ad = _re.fullmatch(r"address\(\{(\d+)\}\)", str(v))
            hidden[k] = one[1] if one and one[1] == one[2] else f"symbolicAddress {ad[1]}" if ad else _re.sub(r"^address\(", "AddressSet(", str(v))

    def text(v):
        for h in sorted(hidden, key=len, reverse=True):
            v = v.replace(h, hidden[h])
        return _re.sub(r"[^\[\].\s|]*\x1e[^\[\]\s|]*", "?", v)
    out: dict = {}
    for k, v in flat.items():
        if "\x1e" not in k:
            got = open_(v, 0) if heap(v) else {}
            for t, x in (got or {"": v}).items():
                out[k + t] = text(x) if "\x1e" in str(x) else x
    out.update(_plain_names({k: text(v) if "\x1e" in str(v) else v for k, v in flat.items()
                             if "\x1e" in k and not k.startswith("@heap") and k not in hidden}, hidden))
    if any("⊥" in str(v) for v in flat.values()) and not any("⊥" in str(v) for v in out.values()):
        out = {k: "⊥" for k in out}                     # 도달 불가라는 것은 잃지 않는다(프론트는 ⊥ 가 하나라도 있는지를 본다)
    return out


import re as _re
import json as _json

_GLOBAL_ADDR = {"msg.sender", "tx.origin", "block.coinbase"}


def _bits_from(type_name: str) -> Optional[int]:
    """'uint128' → 128, 'int' → None(호출부 기본 256)."""
    digits = "".join(c for c in type_name if c.isdigit())
    return int(digits) if digits else None


def _valuekind_of(typeInfo, class_name: str = "", name: str = ""):
    """변수 타입 → (valueKind, opaque, signed, bits). msg.sender=address, bool=bool,
    (u)int=interval(+signed/bits), 매핑·구조체·배열·enum·bytes=opaque(advanced)."""
    if class_name in ("MappingVariable", "StructVariable", "ArrayVariable"):
        return "array", True, None, None
    if class_name == "EnumVariable":
        return "enum", True, None, None
    cat = getattr(typeInfo, "typeCategory", None)
    et = getattr(typeInfo, "elementaryTypeName", None)
    tbits = getattr(typeInfo, "intTypeLength", None)
    if cat in ("interface", "contract"):          # 인터페이스/컨트랙트 핸들 = 주소 값
        return "address", False, None, None
    if cat in ("mapping", "array", "struct"):
        return "array", True, None, None
    if cat == "enum":
        return "enum", True, None, None
    if et:
        e = et.lower()
        if e.startswith("address"):
            return "address", False, None, None
        if e == "bool":
            return "bool", False, None, None
        if e.startswith("uint"):
            return "interval", False, False, (tbits or _bits_from(e) or 256)
        if e.startswith("int"):
            return "interval", False, True, (tbits or _bits_from(e) or 256)
        if e.startswith("bytes") and e[5:].isdigit():
            return "bytes", False, None, int(e[5:]) * 8   # (2026-12-02, P1-3) bytesN — 값 하나(16진수) 입력, bits = N*8
        if e.startswith("bytes") or e == "string":
            return "bytes", True, None, None  # 동적 bytes·string — 입력 형식 없음(이번 판 범위 밖)
    # typeInfo 없는 글로벌 등 → 이름 기반 폴백
    if name in _GLOBAL_ADDR:
        return "address", False, None, None
    return "interval", False, False, 256  # 기본 수치(uint256)


_STRING_LITERAL = _re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')   # 큰·작은따옴표 문자열(hex"…"·unicode"…" 의 따옴표 부분 포함)


def _referenced(name: str, text: str) -> bool:
    """변수명이 함수 소스에 단어 경계로 등장하는지(부분문자열 오탐 방지)."""
    if not name or not text:
        return False
    return _re.search(r"\b" + _re.escape(name) + r"\b", text) is not None


from Analyzer import IrWalk                      # noqa: E402 — 식 훑기와 글의 괄호


# ── 통합 접근-경로 스캐너 (decision #34): compound(mapping/struct/array) + @IReturn 슬롯 도출 ──
#   슬롯 = ROOT + accessor* , key = _ap_label(maximal_expr). node.statements AST 를 정적 순회(재평가 X).
#   evaluator 가 아닌 이유: 재귀 bottom-up 이라 maximal 경로 경계를 모름 + fixpoint 로 여러 번·값 있을 때만 실행.
def _reads_msg(f) -> bool:
    """함수 본문(호출한 것은 빼고)이 msg.* 를 읽는가 — 자기 호출 안에서는 타깃의 msg 와 다른 값이다."""
    out = getattr(f, "_reads_msg_memo", None)
    if out is None:
        def walk(v, depth=0):
            if isinstance(v, (list, tuple)):
                return any(walk(x, depth + 1) for x in v)
            if isinstance(v, dict):
                return any(walk(x, depth + 1) for x in v.values())
            if type(v).__name__ != "Expression":
                return False
            if getattr(v, "member", None) is not None and getattr(getattr(v, "base", None), "identifier", None) == "msg":
                return True
            return any(walk(x, depth + 1) for k, x in vars(v).items() if not k.startswith("_") and x is not None and not isinstance(x, (str, int, bool)))
        g = getattr(f, "graph", None)
        out = g is not None and any(walk(x) for n in g.nodes() for x in [getattr(n, "condition_expr", None), *(y for st in (n.statements or []) for y in vars(st).values())])
        f._reads_msg_memo = out
    return out


def _ap_member_base(e):
    b = getattr(e, "base", None)
    return b if b is not None else getattr(e, "expression", None)

def _ap_unparen(e):
    """(2026-12-10, KNOWN_ISSUES I35) 원소 하나인 괄호 식 `(x)`(튜플 식) → x. 접근 사슬이 괄호에서 멈춰 `(m[a])[b]` 의 바깥 index 를 잃었다."""
    while getattr(e, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext")             and len(getattr(e, "elements", None) or []) == 1 and getattr(e, "base", None) is None:
        e = e.elements[0]
    return e

def _ap_is_index(e):  return getattr(e, "base", None) is not None and getattr(e, "index", None) is not None
def _ap_is_member(e): return getattr(e, "member", None) is not None and _ap_member_base(e) is not None
def _ap_is_call(e):   return IrWalk.is_call(e)        # 옵션만 붙은 식(`f{value: v}`)은 호출이 아니다
def _ap_is_ident(e):  return getattr(e, "identifier", None) is not None
def _ap_is_access(e): return _ap_is_index(e) or _ap_is_member(e) or _ap_is_call(e)


def _storage_params_used(fcfg) -> list:
    """(2026-12-26 사용자 결정 — 이어서 187·190, Utils.Errors.StorageParamUnbound) 함수 fcfg 자신의 storage 참조 파라미터(struct·배열·mapping) 가운데
    본문 식(노드의 문장 식과 노드의 모든 식 필드)이나 modifier 인자 식에 이름이 나오는 것 — 읽기·쓰기·다른 함수에 넘기기 모두. 선언 차례.
    해석 전 멈춤 판정(_interpret)이 쓴다 — 이것이 비어 있지 않으면 입력과 상관없이 멈춘다(대상 함수 자신의 storage 참조 파라미터는 미지원, 이어서 190)."""
    from Domain.IR import Expression
    if fcfg is None:
        return []
    rv = getattr(fcfg, "related_variables", None) or {}
    sref = []
    for p in (getattr(fcfg, "parameters", None) or []):
        ti = getattr(rv.get(p), "typeInfo", None)
        if getattr(ti, "dataLocation", None) == "storage" and getattr(ti, "typeCategory", None) in ("struct", "array", "mapping"):
            sref.append(p)
    if not sref:
        return []
    want, found = set(sref), set()
    stack: list = []
    for n in fcfg.graph.nodes():
        stack.extend(IrWalk.node_exprs(n))
        stack.extend(v for v in getattr(n, "__dict__", {}).values() if isinstance(v, (Expression, list, tuple, dict)))
    for _nm, margs in (getattr(fcfg, "modifier_invocations", None) or []):
        stack.extend(margs or [])
    seen: set = set()
    while stack and found != want:
        y = stack.pop()
        if isinstance(y, (list, tuple)):
            stack.extend(y)
            continue
        if isinstance(y, dict):
            stack.extend(y.values())
            continue
        if not isinstance(y, Expression) or id(y) in seen:
            continue
        seen.add(id(y))
        if getattr(y, "identifier", None) is not None and str(y.identifier) in want:
            found.add(str(y.identifier))
        stack.extend(IrWalk.children(y))
    return [p for p in sref if p in found]


def _whole_use_names(fcfg, names) -> set:
    """(A3, 검증 66·67 절) 함수 fcfg 의 본문 식(노드의 문장 식과 노드의 모든 식 필드)과 modifier 인자 식에서 통째로 쓰인 경로 글.
    통째 사용 = 멤버·index 접근의 바탕이 아닌 자리(인자로 넘김·abi.encode·대입·복사·return·emit). 호출 대상이 멤버 접근이면(using-for `q.f()`)
    그 바탕도 통째 사용이다(67 절 2). 돌려주는 글: names 의 뿌리 이름, 또는 그 뿌리에서 멤버만 이은 경로(`q.inner`, 67 절 3). 괄호는 벗긴다."""
    from Domain.IR import Expression
    found: set = set()
    if not names or fcfg is None:
        return found
    seen: set = set()
    stack: list = []
    for n in fcfg.graph.nodes():
        stack.extend((x, False) for x in IrWalk.node_exprs(n))
        stack.extend((v, False) for v in getattr(n, "__dict__", {}).values() if isinstance(v, (Expression, list, tuple, dict)))
    for _nm, margs in (getattr(fcfg, "modifier_invocations", None) or []):
        stack.extend((a, False) for a in (margs or []))

    def member_chain(y):
        """멤버만 이은 사슬이 names 의 뿌리에서 나오면 그 글(`q`·`q.inner`), 아니면 None."""
        ms = []
        while _ap_is_member(y):
            ms.append(str(y.member))
            y = _ap_unparen(_ap_member_base(y))
        if _ap_is_ident(y) and str(y.identifier) in names:
            return ".".join([str(y.identifier)] + ms[::-1])
        return None

    while stack:
        y, as_base = stack.pop()
        if isinstance(y, (list, tuple)):
            stack.extend((z, False) for z in y)
            continue
        if isinstance(y, dict):
            stack.extend((z, False) for z in y.values())
            continue
        if not isinstance(y, Expression) or (id(y), as_base) in seen:
            continue
        seen.add((id(y), as_base))
        if not as_base and (_ap_is_ident(y) or _ap_is_member(y)):
            ch = member_chain(y)
            if ch is not None:
                found.add(ch)
        if IrWalk.is_call(y):
            ce = IrWalk.callee_expr(y)
            if _ap_is_member(ce):
                # using-for 멤버 호출 `q.f()`·`q.inner.f()` — 바탕을 함수에 통째로 넘긴다(67 절 2). 인자는 아래에서 따로
                stack.append((_ap_unparen(_ap_member_base(ce)), False))
                stack.extend((c, False) for k, c in y.__dict__.items()
                             if c is not ce and isinstance(c, (Expression, list, tuple, dict)))
                continue
        if _ap_is_member(y):
            stack.append((_ap_unparen(_ap_member_base(y)), True))
            continue
        if _ap_is_index(y):
            stack.append((_ap_unparen(y.base), True))
            stack.append((y.index, False))
            continue
        stack.extend((c, False) for c in y.__dict__.values() if isinstance(c, (Expression, list, tuple, dict)))
    return found

def _ap_label(e) -> str:
    """접근-경로 → 어노테이션 키 문자열. 메서드 호출 인자는 드롭(`f()`), 캐스트 인자는 유지(`I(a)`)."""
    from Domain.IR import Expression
    if not isinstance(e, Expression):
        return str(e)
    e = _ap_unparen(e)
    if _ap_is_index(e):
        return f"{_ap_label(e.base)}[{_ap_label(e.index)}]"
    if _ap_is_member(e):
        return f"{_ap_label(_ap_member_base(e))}.{e.member}"
    if _ap_is_call(e):
        fn = IrWalk.callee_expr(e)
        if _ap_is_member(fn):                       # 메서드 호출 → 인자 드롭 (token.balanceOf())
            return f"{_ap_label(fn)}()"
        args = ",".join(_ap_label(a) for a in (getattr(e, "arguments", None) or []))
        return f"{_ap_label(fn)}({args})"           # 캐스트 등 → 인자 유지 (IERC20(baseToken))
    if _ap_is_ident(e):
        return str(e.identifier)
    if getattr(e, "literal", None) is not None:
        return str(e.literal)
    if getattr(e, "typeName", None) is not None and getattr(e, "expression", None) is not None:
        return f"{e.typeName}({_ap_label(e.expression)})"
    return str(e)

def _ap_spine(e):
    """maximal 접근식 → (root_expr, accessors root→leaf). accessor=('index',None)/('member',name)/('call',None)."""
    accs = []
    cur = e
    while True:
        cur = _ap_unparen(cur)
        if _ap_is_index(cur):    accs.append(("index", None)); cur = cur.base
        elif _ap_is_member(cur): accs.append(("member", cur.member)); cur = _ap_member_base(cur)
        elif _ap_is_call(cur):   accs.append(("call", None)); cur = IrWalk.callee_expr(cur)
        else: break
    accs.reverse()
    return cur, accs

def _ap_side_exprs(e):
    """spine 상의 index 키·call 인자(별도 하위식) 수집 — 중첩 경로 스캔용."""
    out, cur = [], e
    while True:
        cur = _ap_unparen(cur)
        if _ap_is_index(cur):
            if cur.index is not None: out.append(cur.index)
            cur = cur.base
        elif _ap_is_member(cur):
            cur = _ap_member_base(cur)
        elif _ap_is_call(cur):
            for a in (getattr(cur, "arguments", None) or []):
                if a is not None: out.append(a)
            out += IrWalk.call_options(cur)
            cur = IrWalk.callee_expr(cur)
        else: break
    return out

# (2026-12-19, KNOWN_ISSUES I93) 자식 식의 목록은 Analyzer/IrWalk.py 하나다 — 자리마다 적은 목록에서 호출 옵션과 식만 있는 문장이 빠져 있었다.
_ap_children = IrWalk.children
_ap_node_exprs = IrWalk.node_exprs


class _Untranslatable(Exception):
    """callee 지역변수처럼 타깃 진입 시점 이름으로 옮길 수 없는 접근식."""


class _EqMap(dict):
    """(2026-12-10) callee 파라미터 → 진입 시점 동등 라벨. `loops` = 파라미터 → 그 인자 라벨에 남은 호출 쪽 반복 변수(KEY_REWRITE_DESIGN §2)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.loops = {}
        self.exprs = {}                 # 파라미터 → (호출 쪽 인자 식, 호출 쪽 프레임) — 구성 식 투영(일반 규칙 (나))


def _parse_label(label: str):
    """슬롯 라벨 → (root, [("member", 이름) | ("index", 텍스트) | ("call", None)]). 괄호 균형으로 자른다."""
    m = _re.match(r"[A-Za-z_$][\w$]*", label)
    if not m:
        return None, []
    root, i, accs = m.group(0), m.end(), []
    while i < len(label):
        c = label[i]
        if c == ".":
            m2 = _re.match(r"[A-Za-z_$][\w$]*", label[i + 1:])
            if not m2:
                return root, accs + [("call", None)]
            accs.append(("member", m2.group(0)))
            i += 1 + m2.end()
        elif c in "[(":
            close = "]" if c == "[" else ")"
            depth, j = 0, i
            while j < len(label):
                if label[j] in "[(":
                    depth += 1
                elif label[j] in "])":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            accs.append(("index", label[i + 1:j]) if close == "]" else ("call", None))
            i = j + 1
        else:
            break
    return root, accs


def _join_label(root, accs) -> str:
    """_parse_label 의 역 — (root, 접근자 목록) → 라벨 텍스트(member·index 만)."""
    out = root
    for k, x in accs:
        out += f".{x}" if k == "member" else f"[{x}]"
    return out


def _navigate(obj, accs):
    """라벨 접근 경로를 따라 값 모양(타입)을 얻는다 — 키 값과 무관한 원소 하나(가상)로 내려간다."""
    from Domain.Variable import MappingVariable, StructVariable, ArrayVariable
    cur = obj
    for kind, key in accs:
        if cur is None:
            return None
        if kind == "member":
            cur = cur.members.get(key) if isinstance(cur, StructVariable) else None
        elif kind == "index":
            if isinstance(cur, MappingVariable):
                cur = cur._create_value_virtual("0")
            elif isinstance(cur, ArrayVariable):
                try:
                    cur = cur._create_new_array_element(0)
                except Exception:
                    cur = None
            else:
                cur = None
        else:
            return None
    return cur


def _interface_handles(f, interface_names) -> dict:
    """(2026-10-23, M6) 함수 f 의 파라미터·지역변수 중 **인터페이스 타입**(본문 없는 선언)인 것 → 인터페이스 이름.
    `ILpIssuerGovernance vg = ILpIssuerGovernance(addr); vg.delayedStrategyParams(n)` 처럼 지역 핸들로 하는 외부 view
    호출도 @IReturn 입력 대상이다(58_H_02 — SolidityGuardian 케이스가 이렇게 줬다). 컨트랙트 타입은 여기 넣지 않는다
    (IReturn 은 인터페이스 전용 — 2026-10-23 사용자 결정)."""
    out = {}
    def _take(name, ti):
        nm = getattr(ti, "interfaceName", None)
        if name and nm and nm in interface_names:
            out[name] = nm
    for n in f.graph.nodes():
        for st in getattr(n, "statements", []) or []:
            if getattr(st, "statement_type", None) == "variableDeclaration":
                _take(st.var_name, getattr(st, "type_obj", None))
    rv = getattr(f, "related_variables", {}) or {}
    for pn in getattr(f, "parameters", []) or []:
        _take(pn, getattr(rv.get(pn), "typeInfo", None))
    return out


def _type_sig(t) -> str:
    """타입의 구조 서명 — 같은 타입의 storage 위치 후보를 찾는 데 쓴다."""
    cat = getattr(t, "typeCategory", None)
    if cat == "struct":
        d = getattr(t, "structDef", None)
        return f"struct {getattr(d, 'owner', None)}.{getattr(d, 'struct_name', getattr(t, 'structTypeName', '?'))}"
    if cat == "array":
        n = "" if t.isDynamicArray else str(t.arrayLength)
        return f"{_type_sig(t.arrayBaseType)}[{n}]"
    if cat == "mapping":
        return f"mapping({_type_sig(t.mappingKeyType)}=>{_type_sig(t.mappingValueType)})"
    return str(getattr(t, "elementaryTypeName", None) or getattr(t, "interfaceName", None) or cat)


def _ireturn_chain_text(chain) -> str:
    """@IReturn 반환값 접근 → 키 텍스트: ("member",m)→.m, ("index",k)→[k], ("call",g)→.g()"""
    out = ""
    for k, x in chain or ():
        out += f".{x}" if k == "member" else (f"[{x}]" if k == "index" else f".{x}()")
    return out


def _type_at(t, accs):
    """타입 t 에서 접근자 accs 를 따라간 타입(모르면 None). index 는 mapping 값·배열 원소, member 는 struct 멤버."""
    for k, x in accs:
        if t is None:
            return None
        cat = getattr(t, "typeCategory", None)
        if k == "index":
            t = t.mappingValueType if cat == "mapping" else (t.arrayBaseType if cat == "array" else None)
        elif k == "member":
            d = getattr(t, "structDef", None) if cat == "struct" else None
            t = d.members.get(x) if d is not None else None
        else:
            return None
    return t


def _element_leaves(t, depth=0) -> list:
    """(2026-12-01) 원소 타입 t 안의 입력 칸 접미사 — 값 타입이면 [""], struct 면 값 타입 멤버마다 ".m"(한 단계 중첩 struct 까지).
    배열·mapping 멤버는 넣지 않는다(원소 안의 컨테이너 — 입력 대상이 아니다)."""
    cat = getattr(t, "typeCategory", None)
    if cat in ("array", "mapping") or t is None:
        return []
    if cat == "struct":
        d = getattr(t, "structDef", None)
        if d is None or depth > 1:
            return []
        return ["." + m + leaf for m, mt in (d.members or {}).items() for leaf in _element_leaves(mt, depth + 1)]
    return [""]


def _array_schema(t, depth=0, mins=None, tmpl=""):
    """(2026-12-11 사용자 결정, LOG_impl I-27) 배열 타입 t 의 원소 입력 형식 — 원소마다 값 칸(leaves, 접미사 `""`·`.a`·`.s.b`)과
    원소 안 배열(subArrays, 접미사 → 그 배열의 형식 — 원소마다 다시 + 로 넣는다, INPUT §3.2). 원소 안 mapping·너무 깊은 struct 는
    형식이 없다(noFormat 접미사). mins = {형식 경로: 최소 원소 수}(리터럴 index 접근), tmpl = 이 배열의 형식 경로(`nested`, `nested[]`).
    {dynamic, length, leaves, leafKinds, subArrays, noFormat[, minLength]} | None(배열이 4 단계보다 깊다)."""
    if depth > 3 or getattr(t, "typeCategory", None) != "array":
        return None
    dyn = bool(getattr(t, "isDynamicArray", False))
    out = {"dynamic": dyn,
           "length": (t.arrayLength if not dyn and isinstance(getattr(t, "arrayLength", None), int) else None),
           "leaves": [], "leafKinds": {}, "subArrays": {}, "noFormat": []}
    if dyn and mins and mins.get(tmpl):
        out["minLength"] = mins[tmpl]

    def walk(bt, suf, sd):
        cat = getattr(bt, "typeCategory", None)
        if bt is None:
            out["noFormat"].append(suf)
        elif cat == "mapping":
            out["noFormat"].append(suf)
        elif cat == "array":
            sub = _array_schema(bt, depth + 1, mins, f"{tmpl}[]{suf}")
            if sub is None:
                out["noFormat"].append(suf)
            else:
                out["subArrays"][suf] = sub
        elif cat == "struct":
            d = getattr(bt, "structDef", None)
            if d is None or sd > 1:
                out["noFormat"].append(suf)
                return
            for m, mt in (d.members or {}).items():
                walk(mt, f"{suf}.{m}", sd + 1)
        else:
            vk, _op, sg, bits = _valuekind_of(bt, "", "")
            kd = {"valueKind": vk, "signed": sg, "bits": bits}
            if vk == "enum" and getattr(bt, "enumDef", None) is not None:
                kd["enumMembers"] = list(bt.enumDef.members)
            out["leaves"].append(suf)
            out["leafKinds"][suf] = kd

    walk(t.arrayBaseType, "", 0)
    return out


def _container_info(key, roots) -> dict:
    """경로 슬롯 키의 첫 index 가 고르는 컨테이너. {container, containerKind, containerLength} (모르면 빈 dict)."""
    root, accs = _parse_label(key)
    t = getattr(roots.get(root), "typeInfo", None)
    label = root
    for k, x in accs:
        if t is None:
            return {}
        if k == "index":
            cat = getattr(t, "typeCategory", None)
            if cat == "mapping":
                return {"container": label, "containerKind": "mapping"}
            if cat == "array":
                if t.isDynamicArray:
                    return {"container": label, "containerKind": "array"}
                return {"container": label, "containerKind": "static-array", "containerLength": t.arrayLength}
            return {}
        if k == "member":
            d = getattr(t, "structDef", None) if getattr(t, "typeCategory", None) == "struct" else None
            t = d.members.get(x) if d is not None else None
            label = f"{label}.{x}"
        else:
            return {}
    return {}


def _declared_locals(f) -> set:
    """함수 안에서 선언된 지역변수 이름 (파라미터 제외). (2026-12-03) 이름 있는 반환 변수도 지역변수다 — 빠뜨리면 callee 의
    `_orderStatus[orderHash]`(orderHash = named return)가 타깃 진입 키로 새어 나간다(Seaport 5 건)."""
    names = {getattr(v, "identifier", None) for v in (getattr(f, "return_vars", None) or [])} - {None}
    for n in f.graph.nodes():
        for st in getattr(n, "statements", []) or []:
            if getattr(st, "statement_type", None) == "variableDeclaration":
                names.add(st.var_name)
    return names


def _decl_type_sig(t):
    """선언 타입의 같음 판정용 서명(데이터 위치는 뺀다 — 받는 쪽 판정에는 무관). (2026-12-23) 처음엔 _type_sig 로 이름 지어 위의 같은 이름
    함수(storage 위치 후보의 구조 서명)를 덮어썼다 — 이름을 바꿔 바로잡음."""
    if t is None:
        return None
    return (getattr(t, "typeCategory", None), getattr(t, "elementaryTypeName", None), getattr(t, "interfaceName", None),
            getattr(t, "structTypeName", None), getattr(t, "enumTypeName", None), _decl_type_sig(getattr(t, "arrayBaseType", None)),
            str(getattr(t, "arrayLength", None)), _decl_type_sig(getattr(t, "mappingKeyType", None)), _decl_type_sig(getattr(t, "mappingValueType", None)))


class _LocalDecl:
    """지역 선언의 타입만 든 환경 항목 — Evaluation._static_type_of 는 이름 → .typeInfo 만 본다."""
    __slots__ = ("identifier", "typeInfo")

    def __init__(self, identifier, typeInfo):
        self.identifier, self.typeInfo = identifier, typeInfo


def _decl_env(f):
    """(2026-12-23, test_gen_cases recvLoop·loopCallRecv — 받는 쪽이 지역변수면 IReturn 지점이 칸 도출 표에 없었다) 함수 f 의 선언 환경 =
    related_variables(상태변수 일부·파라미터) + 본문 지역 선언(variableDeclaration 의 type_obj) + 이름 있는 반환 변수. related_variables 에는 본문
    지역이 없어 `IO t = one; t.latest()` 의 받는 쪽 타입을 몰랐다(해석기는 실행 환경의 지역 타입으로 IReturn 으로 묻는다 — 두 판정이 어긋났다).
    한 함수에 이름이 같고 타입이 다른 지역 선언(형제 블록)은 이름만으로 정할 수 없어 환경에서 빼고 conflicts 로 돌려준다 — 받는 쪽 판정은
    그 이름을 만나면 명시 오류로 멈춘다(조용히 다른 타입으로 정하지 않는다). 반환: (env, conflicts).
    캐시하지 않는다 — 증분 편집(update)이 같은 FunctionCFG 의 문장을 바꾸므로 객체 id 로 묶으면 낡는다."""
    env = dict(getattr(f, "related_variables", {}) or {})
    seen: dict = {}
    for v in getattr(f, "return_vars", None) or []:
        nm = getattr(v, "identifier", None)
        if nm is not None:
            seen.setdefault(nm, []).append(getattr(v, "typeInfo", None))
    for n in f.graph.nodes() if getattr(f, "graph", None) is not None else ():
        for st in getattr(n, "statements", []) or []:
            if getattr(st, "statement_type", None) == "variableDeclaration" and getattr(st, "var_name", None):
                seen.setdefault(st.var_name, []).append(getattr(st, "type_obj", None))
    conflicts = set()
    for nm, ts in seen.items():
        sigs = {_decl_type_sig(t) for t in ts}
        if len(sigs) == 1:
            env[nm] = _LocalDecl(nm, ts[0])
        else:
            conflicts.add(nm)
            env.pop(nm, None)
    return env, conflicts


def _scoped_env(f, vis):
    """(2026-12-23 검증 — 블록 범위) 그 자리에서 보이는 선언 환경 = related_variables(상태변수 일부·파라미터) + 이름 있는 반환 + vis(StartFlow 가
    흘린 보이는 지역 선언 이름 → 타입). vis 가 None 이면(범위를 모르는 옛 스캔) 이름만으로 모은 _decl_env."""
    if vis is None:
        return _decl_env(f)[0]
    env = dict(getattr(f, "related_variables", {}) or {})
    for v in getattr(f, "return_vars", None) or []:
        nm = getattr(v, "identifier", None)
        if nm is not None:
            env[nm] = v
    for nm, t in vis.items():
        env[nm] = _LocalDecl(nm, t)
    return env


# (v23 결함 P2) 칸 도출 훅 state_names 의 캐시 — 함수 객체(약한 열쇠)마다 {id(타깃 컨트랙트 CFG): 상태변수 이름 모음}. 세션이 살아 있는 동안
#   structure() 를 여러 번 불러도 한 번만 계산한다(그 시간은 _SF_NAMES_TIME 에 따로 쌓아 칸 도출 시간에서 뺄 수 있게).
import weakref as _weakref
_SF_NAMES_CACHE = _weakref.WeakKeyDictionary()
_SF_NAMES_TIME = [0.0]
# (2026-12-24, 검증 VERIFY_I 62 절 4) 해석기의 같은 잡기와 짝이라 남긴 except 가 잡은 횟수 — 진단용(결과에 닿지 않음). sweep 꽂개가 함수마다 읽는다.
import collections as _collections
_V23_SWALLOW = _collections.Counter()
_DEFER_IFACE = "\x00defer"     # 옛 스캔이 이름만으로 받는 쪽 타입을 정할 수 없음 — v23 길에서는 StartFlow(블록 범위)의 판정을 쓴다


def _local_conflict_check(recv, f, type_names):
    """받는 쪽의 뿌리 이름이 타입이 여럿인 지역 이름이면 명시 오류."""
    from Interpreter.Semantics import IReturnKey
    _env, conflicts = _decl_env(f)
    if not conflicts:
        return
    root = _parse_label(IReturnKey.label(recv))[0] if recv is not None else None
    if root in conflicts:
        raise ValueError(f"받는 쪽 `{root}` 는 함수 `{getattr(f, 'function_name', '?')}` 안에서 타입이 다른 지역 선언이 여럿이다 — "
                         f"이름만으로 받는 쪽 타입을 정할 수 없다(블록별 선언 환경 미지원)")


def _index_texts(label: str) -> list:
    return [x for k, x in _parse_label(label)[1] if k == "index"]


_STR_LIT = _re.compile(r"""(?:(?<![\w$])(?:hex|unicode))?(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
_NAME = _re.compile(r"(?<![\w$])[A-Za-z_$][\w$]*")          # 0x1a 의 x1a·1e18 의 e18 은 숫자에 붙어 이름이 아니다


def _name_spans(text: str) -> list:
    """(2026-12-25, 이어서 149 — 검증 VERIFY_B §27 c16) 글 속 이름(식별자)의 자리들. 이름이 아닌 것: 숫자에 붙은 글자, 문자열 리터럴 안의 글
    (`m["abc"]`, `hex"ab"`), `.` 뒤(공백 허용)의 멤버 이름(`orders[0].parameters.offerer` 의 parameters·offerer). 이름 뽑기는 이것 하나다 —
    예전엔 `_idents_in` 이 멤버 이름까지 세어 지역 `offerer` 와 겹친 입력 열쇠를 거부했고, 위치 index 검사(_queue_debug_values)·_rename_all 은
    따로 `(?<![\w$.])` 를 써서 규칙이 둘이었다."""
    t = text or ""
    strs = [m.span() for m in _STR_LIT.finditer(t)]
    return [m.span() for m in _NAME.finditer(t)
            if not any(a <= m.start() < b for a, b in strs) and not t[:m.start()].rstrip().endswith(".")]


def _idents_in(text: str) -> set:
    t = text or ""
    return {t[a:b] for a, b in _name_spans(t)}


_TYPE_WORD = _re.compile(r"address|payable|bool|string|bytes\d*|u?int\d*")


def _index_has_call(text: str, type_names=()) -> bool:
    """(2026-11-27) index 텍스트에 함수 호출이 있는가 — 형변환(`uint256(x)`, `IERC20(a)`, `bytes32(0)`)은 호출이 아니다."""
    for m in _re.finditer(r"([A-Za-z_$][\w$]*)\s*\(", text or ""):
        nm = m.group(1)
        if not (_TYPE_WORD.fullmatch(nm) or nm in type_names):
            return True
    return False


def _constant_index(text: str) -> bool:
    """(2026-11-27) index 식이 진입 이름을 하나도 쓰지 않는 상수인가 — `0`, `bytes32(0)`, `uint256(uint160(0))`.
    형변환 이름(`bytes32`·`uint256`·`address` …)은 이름이 아니다."""
    return not any(not _TYPE_WORD.fullmatch(n) for n in _idents_in(text))


_CAST_CALL = _re.compile(r"(address|payable|bool|string|bytes\d*|u?int\d*|[A-Z]\w*)$")


def _single_interval(val: dict) -> bool:
    """(2026-12-02) 구간 입력이 값 하나인가(lo == hi). 빈 경계 = 타입 끝까지(범위)."""
    lo, hi = str(val.get("lo", "")).strip(), str(val.get("hi", "")).strip()
    if not lo or not hi:
        return False
    try:
        return int(lo, 0) == int(hi, 0)
    except ValueError:
        return lo == hi


def _entry_index_ok(text: str, locs: set) -> bool:
    """바꾼 인덱스가 진입 시점에 부작용 없이 평가될 수 있는 식 모양인가 (지역변수·비-형변환 호출·++/대입 금지).
    형 변환은 기본 타입과 대문자로 시작하는 타입 이름(인터페이스·컨트랙트 캐스트) — 최종 순수성 검사는 엔진 Storage.resolve."""
    if _re.search(r"\+\+|--|(?<![=!<>])=(?!=)", text or ""):
        return False
    if _idents_in(text) & locs:
        return False
    for m in _re.finditer(r"([A-Za-z_$][\w$]*)\s*\(", text or ""):
        if not _CAST_CALL.match(m.group(1)):
            return False
    return True


def _ireturn_array_match(rest: str, ae: dict) -> Optional[dict]:
    """(v23, 2026-12-23 검증 31 절) IReturn 배열 칸 키 뒤의 글 rest 가 원소 형식 ae(_array_schema)의 입력이면 그 값 칸의 종류
    {valueKind, signed, bits[, enumMembers]}, 아니면 None. 받는 꼴은 화면 arrayIndexOf(DebugInputPanel.tsx)와 같다 — `[n]<leaf>`,
    원소 안 배열 `[n]<suf>[m]…`, 동적 배열이면 `.length`(빈 배열 = `.length = 0`). index 는 리터럴만(원소 목록), 정적 배열은 길이 안."""
    if rest == ".length":
        return {"valueKind": "interval", "signed": False, "bits": 256} if ae.get("dynamic") else None
    m = _re.fullmatch(r"\[(\d+)\](.*)", rest, _re.S)
    if not m:
        return None
    n, tail = int(m.group(1)), m.group(2)
    if ae.get("length") is not None and n >= ae["length"]:
        return None
    if tail in (ae.get("leaves") or []):
        return dict((ae.get("leafKinds") or {}).get(tail) or {"valueKind": "interval", "signed": False, "bits": 256})
    for suf, sub in (ae.get("subArrays") or {}).items():
        if tail.startswith(suf):
            r = _ireturn_array_match(tail[len(suf):], sub)
            if r is not None:
                return r
    return None


def _key_access_error(expr) -> Optional[str]:
    """(2026-12-23 검증 32 절) 파싱한 입력 열쇠 식(문법 → visitor 의 IR)에서 IndexAccess·MemberAccess 의 바탕이 이름에서 시작하는 경로
    (이름, 그 위의 `[ ]`·`.멤버`)가 아니면 — 리터럴·호출 결과·괄호 식 — 그 까닭, 다 맞으면 None. 글을 다시 읽지 않는다."""
    from Analyzer import IrWalk
    from Domain.IR import Expression

    def kind(b):
        if getattr(b, "literal", None) is not None:
            return f"리터럴 `{b.literal}`"
        if IrWalk.is_call(b):
            return "호출 결과"
        if getattr(b, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext"):
            return "괄호 식"
        return f"식({getattr(b, 'context', None)})"

    def access(e):
        if IrWalk.is_call(e):
            return None, None
        if getattr(e, "index", None) is not None and getattr(e, "base", None) is not None:
            return e.base, "[ ]"
        if getattr(e, "member", None) is not None:
            b = getattr(e, "base", None)
            b = b if b is not None else getattr(e, "expression", None)
            if b is not None:
                return b, "." + str(e.member)
        return None, None

    def is_path(b):
        while True:
            nb, _w = access(b)
            if nb is not None:
                b = nb
                continue
            return getattr(b, "identifier", None) is not None and not IrWalk.is_call(b) and getattr(b, "literal", None) is None

    stack = [expr]
    while stack:
        e = stack.pop()
        if not isinstance(e, Expression):
            continue
        b, what = access(e)
        if b is not None and not is_path(b):
            return f"`{what}` 의 바탕이 이름에서 시작하는 경로가 아니다({kind(b)})"
        stack.extend(IrWalk.children(e))
    return None


def _ireturn_call_name(e):
    """(④ D-1) 호출식의 부르는 이름 — 멤버 호출은 멤버 이름, 이름 호출은 그 이름(옵션 `{value: …}` 은 벗긴다). 모르면 None."""
    from Analyzer import IrWalk as _IW
    f = _IW.callee_expr(e)
    while f is not None and getattr(f, "context", None) == _IW.OPTION:
        f = getattr(f, "function", None)
    if f is None:
        return None
    if getattr(f, "member", None) is not None and getattr(f, "base", None) is not None:
        return str(f.member)
    if getattr(f, "identifier", None) is not None:
        return str(f.identifier)
    return None


def _ireturn_final_keys(tbl, m=None):
    """(통째 고침 — 이어서 187 에 StartFlow.ireturn_final_keys 로 옮김) 표 기록마다 칸 키와 자리 번호 이름 집합. m = 조회 결과 자리표시 → 칸 키
    (StartFlow.site_names) — 키 글에 든 자리표시를 바꾼 뒤 서명 겹침·반환 모양 갈림을 견준다. 칸 도출과 자리 표(_ireturn_site_rows)가 이 함수 하나를 쓴다."""
    from Analyzer import StartFlow as _SF
    return _SF.final_keys_untok(tbl, m or {})


def _ireturn_site_rows(root):
    """(④ D-1, 검증 61 절 2 — LOG_impl I-218 이어서 95) 칸 도출(StartFlow)이 지나간 IReturn 자리마다 생성기가 AST 호출 자리와 짝을 맞출 서명.
    행 = {key: 칸 키 글 | None(이름 없음), template, site: [함수 이름, 노드 줄, 부르는 이름, 차례 | None], chain: [[함수 이름, 노드 줄, 부르는 이름, 차례 | None,
    callee 이름], …]}. 걸음은 StartFlow.ireturn_table 과 같다(modifier 문맥은 그 함수와 같은 사슬, callee 는 사슬에 한 걸음).
    서명 규칙(생성기 ast_conds.Walk._site_sig 와 같은 정의): 노드 줄 = CFG 노드의 src_line(문장 시작 줄). 차례 = 같은 함수·같은 줄의 같은 부르는 이름 호출 가운데
    몇째인가 — 노드 차례(그래프 차례) 안에서 식 나무를 앞 차례로 걸은 순서(IrWalk.children = 소스의 왼쪽 → 오른쪽). 같은 줄의 같은 이름 호출이 서로 다른 노드에
    있으면 차례를 정하지 않는다(None — 생성기는 명시 실패로 센다)."""
    from Analyzer import StartFlow as _SF
    from Analyzer import IrWalk as _IW
    from Domain.IR import Expression
    groups: dict = {}

    def _expr_fields(n):
        out = list(_IW.node_exprs(n))
        seen = {id(x) for x in out}
        for v in vars(n).values():
            if isinstance(v, Expression) and id(v) not in seen:
                out.append(v)
                seen.add(id(v))
        return out

    def _group(fn):
        g = groups.get(id(fn))
        if g is not None:
            return g
        g = {}
        graph = getattr(fn, "graph", None)
        nodes = list(graph.nodes) if graph is not None else []
        for ni, n in enumerate(nodes):
            ln = getattr(n, "src_line", None)
            if ln is None:
                continue
            stack = list(reversed(_expr_fields(n)))
            while stack:
                x = stack.pop()
                if not isinstance(x, Expression):
                    continue
                if _IW.is_call(x):
                    nm = _ireturn_call_name(x)
                    lst = g.setdefault((ln, nm), [])
                    if all(i != id(x) for i, _ni in lst):
                        lst.append((id(x), ni))
                stack.extend(reversed(list(_IW.children(x))))
        groups[id(fn)] = g
        return g

    def _sig(fn, node, e):
        ln = getattr(node, "src_line", None)
        nm = _ireturn_call_name(e)
        lst = _group(fn).get((ln, nm)) or []
        ids = [i for i, _ni in lst]
        o = ids.index(id(e)) if id(e) in ids else None
        if o is not None and len({ni for _i, ni in lst}) > 1:
            o = None                            # 같은 줄의 같은 이름 호출이 여러 노드에 — 차례를 정하지 않는다
        return [getattr(fn, "function_name", None), ln, nm, o]

    # (통째 고침, baseline 합의 (ㄱ)) 행의 키 = 찾기 표와 같은 키 함수·같은 합치기(_ireturn_final_keys) — 예전엔 기록마다 ireturn_text 를 다시 불러
    #   표의 합치기(같은 열쇠 다른 키 → 이름 없음)를 따르지 않았다. 행에 view 여부·arg_only·자리 번호 이름 여부를 싣는다.
    # (이어서 187) 번호를 붙이지 않는 걸음(stamp=False) — 이 함수가 해석기 표 뒤에 불려도 객체 번호를 덮지 않는다(예전엔 덮을 수 있었다)
    _tbl = _SF.ireturn_table(root, stamp=False)
    _sn = _SF.site_names(root)
    _fin, _named_sites = _ireturn_final_keys(_tbl, _sn)
    _by_ids = {r["ids"]: (_fin[k], r) for k, r in _tbl.items()}
    rows = []
    stack = [(root, (), ())]
    visiting = set()
    while stack:
        c, path, ipath = stack.pop()
        if len(path) > 64 or (id(c), path) in visiting:
            continue
        visiting.add((id(c), path))
        for _ik, (node, e, rv, avs, m) in c.ireturn.items():
            fk, r = _by_ids.get((ipath, id(node), id(e)), (None, {}))
            rows.append({"key": fk, "template": _SF.untok(_SF.ireturn_template(rv, avs, m), _sn),
                         "site": _sig(c.fn, node, e), "chain": [list(x) for x in path],
                         "view": bool(r.get("view", True)), "arg_only": bool(r.get("arg_only")), "site_named": fk in _named_sites,
                         "sig": r.get("sig"), "rets": r.get("rets")})
        for mc in c.modmap.values():
            stack.append((mc, path, ipath))
        for ck, sub in c.calls.items():
            node, e, callee = c.call_at[ck]
            stack.append((sub, path + (tuple(_sig(c.fn, node, e)) + (getattr(callee, "function_name", None),),),
                          ipath + ((id(node), id(e), id(callee)),)))
    rows.sort(key=lambda r: _json.dumps(r, sort_keys=True, default=str))
    return rows


def _all_state_vars(ccf, contract_cfgs) -> dict:
    """타깃 + 상속 조상의 상태변수 (가까운 쪽 우선). 부모(의존성) 상태변수도 타깃 실행 중 읽힌다."""
    out, seen, queue = {}, set(), [ccf] if ccf is not None else []
    while queue:
        c = queue.pop(0)
        if c is None or id(c) in seen:
            continue
        seen.add(id(c))
        svn = getattr(c, "state_variable_node", None)
        for k, v in ((getattr(svn, "variables", {}) if svn is not None else {}) or {}).items():
            out.setdefault(k, v)
        pcs = getattr(c, "parent_cfgs", {}) or {}
        for pn in getattr(c, "parent_contracts", []) or []:
            queue.append(pcs.get(pn) or (contract_cfgs or {}).get(pn))
    return out


def _is_address_this(b) -> bool:
    """`address(this)` — 형 변환 식이든 호출 모양이든."""
    if getattr(b, "typeName", None) == "address":
        return getattr(getattr(b, "expression", None), "identifier", None) == "this"
    fn = getattr(b, "function", None)
    args = getattr(b, "arguments", None) or []
    return getattr(fn, "identifier", None) == "address" and len(args) == 1 and \
        getattr(args[0], "identifier", None) == "this"


def yul_builtin_kind(name: str) -> Optional[str]:
    """(2026-12-12 사용자 결정, DECISIONS 27-41·27-42) Yul builtin 이름 → 해석기(YulEvaluator.builtin)가 그 이름을 만나면 내는 결과의 종류.
    "global" = 전역값으로 읽음(`_ENV_GLOBALS`), None = 해석함(산술·`_VALUE_TOP`·`_NO_EFFECT`), 그 밖은 YulUnsupported kind
    (state_op | terminate | control). YulEval 의 표와 `_op_*` 를 그대로 가져다 같은 순서로 판정한다 — 어긋나면 회귀
    `temp/test_yul_static.py` 가 실제 builtin() 결과와 대조해 실패한다."""
    from Interpreter.Semantics import YulEval as _Y
    if name in ("return", "stop", "selfdestruct", "tstore", "revert", "invalid"):
        return "state_op" if name == "tstore" else "terminate"
    if name in _Y._ENV_GLOBALS:
        return "global"
    if name in _Y._MEMORY_STORAGE:
        return "state_op"
    if getattr(_Y.YulEvaluator, "_op_%s" % name, None) is not None or name in _Y._VALUE_TOP or name in _Y._NO_EFFECT:
        return None
    return "control"


def _yul_footprint_items(f):
    """함수 f 의 CFG 에서 Yul 항목 [(kind, 이름)] — 미지원 표식(`YulUnsupportedStatement`, kind 는 visitor 가 정함)과 builtin 호출
    (`YulBuiltinContext`) 을 yul_builtin_kind 로 분류. 전역값 builtin 은 ("global", 전역 이름)."""
    from Interpreter.Semantics import YulEval as _Y
    out, seen = [], set()

    def walk(x, depth=0):
        if x is None or depth > 40 or id(x) in seen:
            return
        if isinstance(x, (list, tuple)):
            for y in x:
                walk(y, depth + 1)
            return
        if not hasattr(x, "__dict__"):
            return
        seen.add(id(x))
        ctx = getattr(x, "context", None)
        if ctx == "YulUnsupportedStatement":
            out.append((getattr(x, "yul_unsupported_kind", None) or "control", str(getattr(x, "identifier", ""))))
        elif ctx == "YulBuiltinContext":
            nm = getattr(x, "identifier", None)
            k = yul_builtin_kind(nm)
            if k == "global":
                out.append(("global", _Y._ENV_GLOBALS[nm]))
            elif k is not None:
                out.append((k, nm))
        for v in vars(x).values():
            if isinstance(v, (list, tuple)) or hasattr(v, "__dict__"):
                walk(v, depth + 1)

    gr = getattr(f, "graph", None)
    for n in (gr.nodes() if gr is not None else []):
        for st in getattr(n, "statements", None) or []:
            walk(st)
    return out


_V23_SLOTS = __import__("os").environ.get("IQDEBUG_V23_SLOTS", "1") != "0"
from Interpreter.Semantics.IReturnKey import V23_TAG as IRETURN_V23_TAG   # (v23) ireturn_registry 열쇠의 첫 자리 — 입력·조회와 같은 값


class InternalMarkerLeak(ValueError):
    """(2026-12-23) 칸 도출이 밖으로 내는 글(칸 이름·틀·IReturn 표 키·조건 글)에 내부 표시가 남았다 — 도출 결함(명시 오류)."""


class SlotProvenanceError(ValueError):
    """(2026-12-23, 검증 25 절 (3)(4)) 열쇠 안 IReturn 출처의 단언이 깨졌다 — indexIReturns 의 이름이 그 함수의 IReturn 칸 키가 아니거나,
    출처가 있는 라벨(label_ir)을 add() 가 받지 못했다(칸 키를 뒤에서 바꾸는 단계가 생기면 조용히 놓치므로 명시 오류)."""


class CondSiteError(ValueError):
    """(2026-12-26, LOG_impl 이어서 197) 조건 옮기기(_v23_cond)의 조회 자리표시를 칸 키로 옮길 수 없다 — site_names 에 없는 자리표시이거나,
    자리표시 잎 식별자 이름이 조건 글·대상 함수 소스·대상 틀의 이름과 겹친다(명시 오류. 부르는 자리가 entry_condition_errors 로 적는다)."""


_COND_SITE_ID = "__iq_site_"                    # (이어서 197) 조건 글의 조회 자리표시를 파싱할 때 쓰는 잎 식별자 앞 글의 시작


def _cond_site_prefix(texts) -> str:
    """(2026-12-26, LOG_impl 이어서 197 — 검증 (a) 안 B) 조건 옮기기의 잎 식별자 앞 글 = 불러온 소스 전체(대상 records·deps 소스)의 어느 글에도
    나타나지 않는 글. `__iq_site_` 에서 시작해 어느 글에 있으면 끝에 `_` 를 하나씩 더한다 — 소스만으로 정해지므로 결정적이고, 잎 이름(앞 글 + 번호)이
    소스 이름과 겹치지 않는다(겹치면 lab 이 소스 이름을 칸 키로 바꾸거나 출구 검사가 소스 이름을 잡는다)."""
    p = _COND_SITE_ID
    ts = [t for t in texts if t]
    while any(p in t for t in ts):
        p += "_"
    return p


def _cond_unleaf(rec: dict, gmap: dict, rx) -> tuple:
    """(2026-12-26, LOG_impl 이어서 197 — 검증 (c)) 조건 원자 기록 하나의 모든 글에서 잎 식별자(rx)를 칸 키 글(gmap)로 되돌린다. `_wb`(객체 튜플)는 그대로.
    돌려주는 것 = (새 기록, 되돌린 뒤에도 잎 이름이 남았는가 — 기록 전체 json 으로 봄). 시험(test_cond_site_keys)은 이 함수를 바꿔 끼워 누출을
    일부러 만들고 출구 불변식이 잡는지 본다."""
    def un(x):
        if isinstance(x, str):
            return rx.sub(lambda m_: gmap[m_.group(0)], x)
        if isinstance(x, dict):
            return {k_: (v_ if k_ == "_wb" else un(v_)) for k_, v_ in x.items()}
        if isinstance(x, list):
            return [un(v_) for v_ in x]
        return x
    out = un(rec)
    left = rx.search(__import__("json").dumps({k_: v_ for k_, v_ in out.items() if k_ != "_wb"}, ensure_ascii=False, default=str))
    return out, left is not None


def leaked_marker(text) -> bool:
    """글에 내부 표시가 있는가: 제어 글자(0x00–0x1F — StartFlow 의 SHADOW·LOOPK·LOOPH·LOCAL 이 여기 든다), ★(StartNames.STAR), `[?]`(열쇠를 모르는 자리).
    생성기(evaluation/Dataset/gen_cases.py)도 같은 함수로 행의 글을 본다."""
    t = str(text or "")
    return any(ord(ch) < 0x20 for ch in t) or "\u2605" in t or "[?]" in t
_V23_DIAG_IGNORE_NONSLOT = __import__("os").environ.get("IQDEBUG_V23_DIAG_IGNORE_NONSLOT") == "1"   # 회귀 분류용, 기본 꺼짐   # (v23) 칸을 Γ 로 모은다 — 0 이면 옛 길(견주기용)


def _diag_log_nonslot(sess, key):
    """(v23 분류용, 진단 스위치가 켜졌을 때만) 칸이 아니어서 무시한 입력과 그 까닭의 재료를 IQDEBUG_V23_DIAG_LOG 파일에 한 줄씩 적는다."""
    import os, json, sys
    path = os.environ.get("IQDEBUG_V23_DIAG_LOG")
    if not path:
        return
    rec = {"test": os.path.basename(sys.argv[0]), "scope": [getattr(sess._scope, "contract", ""), getattr(sess._scope, "function", "")],
           "key": key, "slots": sorted(getattr(sess, "_slots", {}) or {})}
    try:
        sf = getattr(sess, "_start_flow", None) or []
        old = sf[1]["old"] if len(sf) > 1 else {}
        new = sf[1]["new"] if len(sf) > 1 else {}
        root = _parse_label(key)[0]
        rec["old_slot"] = bool(key in (old.get("compound") or {}) or key in (old.get("scalars") or set())
                               or key in (old.get("globals") or set()) or key in (old.get("whole") or set())
                               or key in [getattr(p, "name", p) if not isinstance(p, (tuple, list)) else p[0] for p in (old.get("params") or [])])
        wr = [w for w in (new.get("writes") or []) if _parse_label(w)[0] == root]
        rec["writes_root"] = wr[:6]
        rec["labels_same_root"] = sorted(l for l in (new.get("labels") or {}) if _parse_label(l)[0] == root)[:6]
        rec["whole_root"] = root in (new.get("whole") or {})
        sflow = sf[0][0] if sf else None
        rec["target_param"] = bool(sflow is not None and root in set(sflow.target_params))
        if sflow is not None:
            from Analyzer import StartFlow as _SF
            wroots = set()
            for c in _SF.contexts(sf[0][1]):
                for (_e, _g) in c.writes.values():
                    r0 = _SF._root_ident(_e)
                    if r0 is not None:
                        c.cur_sh = ()
                        wroots.add(str(sflow.root_of(r0, c)))
            rec["written_any"] = root in wroots
    except Exception as e:                      # noqa: BLE001  진단 기록은 보조
        rec["err"] = repr(e)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _v23_audit(sflow, sroot, old_recs):
    """(v23 칸 덮기 감사, SLOT_COVERAGE_DEFINITION §8) StartFlow 의 같은 판정 길(start_slots audit)로 분류하고, 옛 scan 이 센 접근
    (old_recs 의 식 _eid)마다 StartFlow 기록이 있는지 대조한다 — 없으면 `unrecorded`(불변식 위반).
    기록됨 = (ㄱ) 그 식 자신이 읽기·쓰기·길이·위치로만 쓴 식이거나 호출식 표시, (ㄴ) 기록된 식의 위치 앞부분(`.멤버`·`[ ]` 의 base 사슬 —
    대괄호 안·인자 안은 아님). 대괄호 안·인자 안의 하위 식은 각자 자기 기록이 있어야 한다(검증 회신 2026-12-23 — 안쪽 열쇠 읽기가 빠지는 꼴).
    닿지 않는 문장 = 그 함수 CFG 에서 진입부터 닿지 않는 노드(StartFlow 와 독립, I71 의 죽은 문장) → `dead_code`(세지 않음, 8-1 의 4).
    IReturn 칸(외부 반환)은 아직 옛 도출이라 옛 기록을 그대로 둔다."""
    import networkx as _nx
    from Analyzer import StartFlow as _SF
    from Domain.IR import Expression
    recs: list = []
    _SF.start_slots(sflow, sroot, audit=recs, label=_ap_label)
    ctxs = _SF.contexts(sroot)
    recorded: set = set()

    def add_chain(x):
        """x 자신과 그 위치 앞부분(base 사슬)."""
        while isinstance(x, Expression):
            recorded.add(id(x))
            u = _ap_unparen(x)
            recorded.add(id(u))
            if _ap_is_index(u):
                x = u.base
            elif _ap_is_member(u) and not _ap_is_call(u):
                x = _ap_member_base(u)
            else:
                break
    for c in ctxs:
        # (통째 고침) 조회의 피연산 읽기(iruse)도 기록된 읽기다 — 칸이 아닐 뿐(감사 ireturn_operand)
        for (x, _g) in list(c.reads.values()) + list(c.writes.values()) + list(c.lens.values()) + [(y, h) for (y, h, _s) in getattr(c, "iruse", {}).values()]:
            add_chain(x)
        for x in c.locuse.values():
            add_chain(x)
        # 호출식 자체(들어간 호출·값·들어가지 않은 표시) — 그 인자·받는 쪽의 읽기는 따로 남아야 한다
        recorded |= {k[1] for k in c.calls} | {k[1] for k in c.callval} | {k[1] for k in c.callwhy}

    def walk_ids(e, acc):
        todo = [e]
        while todo:
            x = todo.pop()
            if not isinstance(x, Expression) or id(x) in acc:
                continue
            acc.add(id(x))
            for v in vars(x).values():
                if isinstance(v, Expression):
                    todo.append(v)
                elif isinstance(v, (list, tuple)):
                    todo.extend(y for y in v if isinstance(y, Expression))
                elif isinstance(v, dict):
                    todo.extend(y for y in v.values() if isinstance(y, Expression))
    # 닿지 않는 노드: 그 함수 CFG 에서 진입부터의 도달성(StartFlow 의 방문 기록과 독립)
    fns = {id(c.fn): c.fn for c in ctxs}
    by_name = {}
    for fobj in fns.values():
        by_name.setdefault(getattr(fobj, "function_name", None) or getattr(fobj, "name", None), []).append(fobj)
    node_of: dict = {}
    live: set = set()
    for fobj in fns.values():
        G = fobj.graph
        ent = fobj.get_entry_node()
        live |= {id(x) for x in _nx.descendants(G, ent)} | {id(ent)}
        for n in G.nodes():
            acc: set = set()
            for st in getattr(n, "statements", None) or []:
                for x in IrWalk.statement_exprs(st):
                    walk_ids(x, acc)
            ce = getattr(n, "condition_expr", None)
            if isinstance(ce, Expression):
                walk_ids(ce, acc)
            for i in acc:
                node_of.setdefault(i, set()).add(id(n))
    seen_unrec = set()
    for r in old_recs:
        eid = r.get("_eid")
        if r.get("kind") == "ireturn":
            recs.append(dict(r))
            continue
        if eid is None or eid in recorded:
            continue
        if r.get("fn") in by_name and eid in node_of and not (node_of[eid] & live):
            key = ("dead_code", r.get("fn"), r.get("text"))
            if key not in seen_unrec:
                seen_unrec.add(key)
                recs.append({"kind": "dead_code", "fn": r.get("fn"), "text": r.get("text"), "detail": r.get("kind"), "_eid": eid})
            continue
        key = ("unrecorded", r.get("fn"), r.get("text"))
        if key not in seen_unrec:
            seen_unrec.add(key)
            recs.append({"kind": "unrecorded", "fn": r.get("fn"), "text": r.get("text"),
                         "detail": {"old_kind": r.get("kind"), "fn_followed": r.get("fn") in by_name}, "_eid": eid})
    return recs


def _derive_debug_slots(fcfg, ccf=None, func_src: str = "", func_name: str = "",
                        interface_names=None, contract_cfgs=None, an=None, intent_texts=(),
                        conditions_out: Optional[list] = None, audit_out: Optional[list] = None,
                        yul_out: Optional[list] = None, startflow_out: Optional[list] = None,
                        cond_errors_out: Optional[list] = None, cond_site_prefix: str = _COND_SITE_ID) -> list[DebugSlot]:
    """구조적 debug 슬롯 도출(값 이전). 디버그 입력 = **타깃 함수 진입 시점**의 값이므로, 이 함수가 실행 중 읽을 수 있는
    모든 것 — 타깃 본문 + (2026-10-23) 내부 호출·modifier·라이브러리·super/this 로 이어지는 함수들(footprint) — 을 본다.
      Param     = 파라미터(스칼라) · 복합 파라미터의 접근 경로(`accepted.valuation`, `self.balances[account]`)
      StateVar  = 참조되는 상태변수(스칼라·인터페이스 핸들 주소) · 접근 경로(`m[k]`, `s[k].f`) — constant 는 값이 정해져 제외
      GlobalVar = 쓰이는 msg/block/tx · address(this).balance
      IReturn   = view/pure 외부 호출 반환(튜플이면 원소별)
    callee 안의 접근식은 호출 지점 인자로 **타깃 진입 이름으로 번역**한다(`_mint(foreignAsset)` 안의 `pairInfo[asset]` →
    `pairInfo[foreignAsset]`). 엔진도 실행 중 같은 대응을 쓴다(Storage.callee_aliases) — 그래서 이 슬롯 값이 callee 접근에
    쓰인다. 번역할 수 없는 경로(callee 지역변수 기반)는 슬롯이 아니다. 이름이 가리킬 수 있는 callee 는 오버로드까지 전부
    따라간다(과대 근사 — 남는 슬롯은 비워 두면 되지만 빠진 슬롯은 입력할 방법이 없다).
    구조체 값 경로는 멤버 leaf 까지 펼친다."""
    from Domain.IR import Expression
    from Domain.Variable import MappingVariable, StructVariable, ArrayVariable
    from Analyzer.IndexDeps import dispatch_overloads
    # (2026-12-16 결함 수정, LOG_impl I-164) 글자 참조 판정(상태변수 스칼라·글로벌)에서 문자열 리터럴을 지운다 — require 메시지
    #   "Only the owner can consume the asset" 의 owner 가 Ownable.owner 칸을 만들었다(tv9 Asset.markAsRedeemed, I-163 정적 걸음 8 함수)
    func_src = _STRING_LITERAL.sub('""', func_src or "")
    interface_names = interface_names or set()
    contract_cfgs = contract_cfgs or {}
    slots: list[DebugSlot] = []

    statevars = {k: v for k, v in _all_state_vars(ccf, contract_cfgs).items() if not getattr(v, "isConstant", False)}
    sv_types = dict(_all_state_vars(ccf, contract_cfgs))   # (2026-12-23) 타입 판정용 — constant 까지(실행 환경과 같게)
    ext_roots = _external_call_roots(ccf, interface_names, contract_cfgs)
    params = [p for p in (getattr(fcfg, "parameters", []) or []) if "\x1e" not in p]      # 이름 없는 파라미터는 함수 안에서 읽을 수 없어 칸이 없다
    param_objs = getattr(fcfg, "related_variables", {}) or {}
    evaluator = getattr(an, "evaluator", None) if an is not None else None
    libs = dict(getattr(an, "library_cfgs", {}) or {}) if an is not None else {}

    compound: dict[str, str] = {}          # label -> "StateVar" | "Param"
    scalars: set[str] = set()              # 참조된 상태변수(스칼라 후보)
    globals_used: set[str] = set()
    ireturn_labels: set[str] = set()
    ireturn_table_out: dict = {}           # (v23 IReturn) 실행 때 찾기 표 (문맥 사슬, 노드 번호, 호출식 번호) -> 키 | None — fcfg 에 싣는다
    ireturn_unmatched: list = []           # (v23 IReturn) StartFlow 만 interface 조회로 본 지점(틀) — 0 이어야 한다
    ireturn_meta: dict[str, tuple[str, str]] = {}

    # ── 프레임: 이 함수의 이름 → (타깃 진입 라벨, 분류). 타깃 = 파라미터 그대로.
    declared_locals = _declared_locals
    target_locals = _declared_locals(fcfg) - set(params)

    def root_class(name, frame):
        sub, locs = frame["sub"], frame["locs"]
        if name in sub:
            return sub[name][1]
        if name in frame.get("ifc", {}):
            return "IReturn"
        if name in locs:
            return None
        if name in ext_roots:
            return "IReturn"
        if name in statevars:
            return "StateVar"
        return None

    def lab(e, frame, eq=False):
        """접근식 → 타깃 진입 이름의 라벨 (_ap_label 과 같은 모양). 번역 불가면 _Untranslatable.
        eq = (2026-12-02) 진입 시점 동등 라벨 — 내부 호출을 그 함수의 `return E;` 로 바꾼다(Analyzer/EntryEquiv). 못 바꾸면 _Untranslatable."""
        if not isinstance(e, Expression):
            return str(e)
        e = _ap_unparen(e)
        if getattr(e, "context", None) == "InlineArrayExpressionContext":
            # (2026-12-10) 배열 리터럴 값은 저장 경로가 아니다 — 예전엔 글자로 적혀 `xs[[1]]` 같은 칸이 생겼다. 원소는 아래 투영으로만.
            raise _Untranslatable("array-literal")
        if eq and _ap_is_member(e) and not _ap_is_call(e):
            # (2026-12-10, §2) 지역 memory 구조체 멤버(`vars.i`, `vars.cur`) — 반복 변수면 자리표시자, 반복 안의 한 대입으로 정해지면 그 식
            pt = _ap_label(e).replace(" ", "")
            r0 = _ap_spine(e)[0]
            at = frame.get("_at")
            if _ap_is_ident(r0) and str(r0.identifier) in frame["locs"] and str(r0.identifier) not in frame["sub"] \
                    and at is not None and at[0] is frame.get("fn") and _re.fullmatch(r"[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)+", pt):
                loops = frame.get("_loops")
                if loops is not None:
                    li = loop_var_info(at[0], pt, at[1])
                    if li is not None:
                        if pt not in [x[0] for x in loops]:
                            loops.append((pt, li, frame))
                        return pt
                rhs = member_def(at[0], pt, at[1], frame.get("_at_idx"))
                if rhs is not None:
                    seen = frame.get("eqloc", ())
                    if pt in seen:
                        raise _Untranslatable(pt)
                    return lab(rhs, {**frame, "eqloc": seen + (pt,)}, True)
        if eq and (_ap_is_index(e) or _ap_is_member(e)):
            # (2026-12-10, 일반 규칙 (나)) 구성 식 투영 — `params.f`(params = S(…, x, …)) → x, `[a, b][1]` → b
            co = construction_of(e.base if _ap_is_index(e) else _ap_member_base(e), frame)
            if co is not None:
                cx, cfr = co
                if _ap_is_member(e):
                    sc = struct_ctor(cx)
                    if sc is not None and e.member in sc[1]:
                        return lab(sc[1][e.member], cfr, True)
                elif getattr(cx, "context", None) == "InlineArrayExpressionContext":
                    k = _int_literal(e.index)
                    els = getattr(cx, "elements", None) or []
                    if k is not None and 0 <= k < len(els) and els[k] is not None:
                        return lab(els[k], cfr, True)
                raise _Untranslatable("construction")   # 구성 식인데 투영할 수 없다(동적 index·없는 필드)
        if _ap_is_index(e):
            return f"{IrWalk.atom(lab(e.base, frame, eq))}[{lab(e.index, frame, eq)}]"
        if _ap_is_member(e):
            mb = _ap_member_base(e)
            if frame.get("ext") and _ap_is_ident(mb) and str(mb.identifier) == "msg" and "msg" not in frame["sub"] and "msg" not in frame["locs"]:
                # (2026-12-17 사용자 승인, KNOWN_ISSUES I67) 자기 호출(`this.f()`·`I(address(this)).f()`) 안의 msg 는 타깃에 들어온 것이 아니다 —
                #   보낸 쪽은 이 컨트랙트, 값은 0(해석기의 this 프레임과 같은 규칙). 예전엔 `balances[msg.sender]` 가 호출한 사람의 칸이 됐다.
                if e.member not in ("sender", "value"):
                    raise _Untranslatable(f"msg.{e.member}")
                return "address(this)" if e.member == "sender" else "0"
            return f"{IrWalk.atom(lab(mb, frame, eq))}.{e.member}"
        if _ap_is_call(e) and eq:
            return eq_call(e, frame)
        if _ap_is_call(e) and frame.get("ext") and _ap_is_ident(e.function) and str(e.function.identifier) not in type_names \
                and not _TYPE_WORD.fullmatch(str(e.function.identifier)) \
                and any(_reads_msg(g) for g, _r in candidates(e, frame)):
            # (2026-12-17, I67) `balances[_msgSender()]` — 이 글자를 타깃의 이름으로 두면 타깃에서 다시 부를 때 뜻이 달라진다(부른 사람)
            return eq_call(e, frame)
        if _ap_is_call(e):
            # (2026-11-27) 메서드 호출도 인자를 남긴다 — 예전엔 `holders.at(i)` 를 `holders.at()` 로 적어 인자의 지역변수(`i`)가
            #   사라졌고, 옮길 수 없는 경로가 `depositedTokens[holders.at()]` 슬롯이 됐다(BSB getRewardsLeft).
            fn = IrWalk.callee_expr(e)
            args = ",".join(lab(a, frame) for a in (getattr(e, "arguments", None) or []))
            return f"{lab(fn, frame)}({args})"
        if _ap_is_ident(e):
            nm = str(e.identifier)
            if nm in frame["sub"]:
                lb = (frame.get("subeq") or {}).get(nm) if eq else frame["sub"][nm][0]
                if lb is None and eq and nm in (frame.get("_ptrs") or ()) and nm in frame["locs"]:
                    return eq_local(nm, frame)   # (2026-12-10) 지역 storage 포인터(위치) — 한 번만 묶이면 그 위치 식
                if lb is None:
                    raise _Untranslatable(nm)
                if eq and frame.get("_loops") is not None:
                    for x in getattr(frame.get("subeq"), "loops", {}).get(nm, []):
                        if x[0] not in [y[0] for y in frame["_loops"]]:
                            frame["_loops"].append(x)
                return lb
            if eq and nm in frame["locs"]:
                return eq_local(nm, frame)
            if frame["strict"] and nm in frame["locs"]:
                raise _Untranslatable(nm)
            return nm
        if getattr(e, "literal", None) is not None:
            return str(e.literal)
        if getattr(e, "typeName", None) is not None and getattr(e, "expression", None) is not None:
            return f"{e.typeName}({lab(e.expression, frame, eq)})"
        if getattr(e, "left", None) is not None and getattr(e, "right", None) is not None:
            # (2026-12-19, KNOWN_ISSUES I94) 괄호를 벗겼고(_ap_unparen) 파라미터가 식으로 바뀌므로, 우선순위가 필요로 하는 곳에 괄호를 넣는다
            return f"{IrWalk.operand(lab(e.left, frame, eq), e.operator, False)} {e.operator} {IrWalk.operand(lab(e.right, frame, eq), e.operator, True)}"
        if eq:
            raise _Untranslatable("expr")          # 동등 라벨은 아는 모양만
        # 단항과 삼항도 안의 이름을 옮긴다 — 예전엔 `str(e)` 라 불린 함수의 이름이 그대로 나가거나 괄호 안이 사라졌다(`~(a + b)` → `~`)
        if getattr(e, "condition", None) is not None:
            c_, t_, f_ = (lab(x, frame) for x in (e.condition, e.true_expr, e.false_expr))
            return f"{IrWalk.operand(c_, '?', False)} ? {IrWalk.operand(t_, '?', True)} : {IrWalk.operand(f_, ':', True)}"
        if getattr(e, "operator", None) in ("-", "!", "~") and getattr(e, "left", None) is None:
            x_ = e.expression if getattr(e, "expression", None) is not None else e.right
            if isinstance(x_, Expression):
                return f"{e.operator}{IrWalk.atom(lab(x_, frame), IrWalk.UNARY + 1 if lab(x_, frame)[:1] == e.operator else IrWalk.UNARY)}"
        if frame["strict"] and any(_ap_is_ident(x) and (str(x.identifier) in frame["sub"] or str(x.identifier) in frame["locs"]) for x in sub_exprs(e)):
            raise _Untranslatable("expr")          # 값을 바꾸는 식·조각 따위 — 안의 이름을 옮길 수 없으면 칸의 이름이 아니다
        return str(e)

    def eq_call(e, frame):
        """(2026-12-02) 내부 호출 → 진입 시점 동등 라벨. 규칙은 Analyzer/EntryEquiv 머리말."""
        from Analyzer.EntryEquiv import guarded_return_expr
        fn = IrWalk.callee_expr(e)
        args = list(getattr(e, "arguments", None) or [])
        # (2026-12-10) 기반 이름 호출 `Base.f(x)`(D2-43) 는 내부 호출이다 — 호출 대상은 candidates 가 같은 규칙으로 정한다
        q = _qual_name(fn)
        if q is not None and "." in q and q in enum_names:
            # (2026-12-10, 일반 규칙 (가)) 한정 enum 형변환 `Lib.E(x)` — 값은 안쪽 값
            return f"{q}({','.join(lab(a, frame, True) for a in args)})"
        if q is not None and q in struct_defs:
            raise _Untranslatable("struct")         # 구조체 생성 자체는 경로가 아니다 — 멤버 접근에서 투영한다(lab)
        based = _ap_is_member(fn) and _ap_is_ident(_ap_member_base(fn)) \
            and is_base_name(str(_ap_member_base(fn).identifier), frame)
        if getattr(e, "named_arguments", None) or not (_ap_is_ident(fn) or based):
            raise _Untranslatable("call")           # 멤버 호출(this.f()·외부·라이브러리)·이름 붙은 인자는 이번 판 밖
        nm = str(fn.member) if based else str(fn.identifier)
        if not based and (_TYPE_WORD.fullmatch(nm) or nm in type_names):
            return f"{nm}({','.join(lab(a, frame, True) for a in args)})"   # 형변환
        cands = [g for g, _r in candidates(e, frame)
                 if IrWalk.has_body(g) and len(getattr(g, "parameters", []) or []) == len(args)]
        if len(cands) != 1:
            raise _Untranslatable(nm)
        g = cands[0]
        body = guarded_return_expr(g)
        if body is None or id(g) in frame.get("eqfn", ()):       # 재귀는 따라가지 않는다
            raise _Untranslatable(nm)
        ps = list(getattr(g, "parameters", []) or [])
        subeq = {pn: lab(a, frame, True) for pn, a in zip(ps, args)}
        fr = {"sub": {pn: (v, None) for pn, v in subeq.items()}, "subeq": subeq, "locs": declared_locals(g) - set(ps),
              "lib": lib_of(g), "strict": True, "ifc": {}, "fn": g, "ext": bool(frame.get("ext")),
              "eqfn": (*frame.get("eqfn", ()), id(g))}
        return lab(body, fr, True)      # 자기 호출을 거친 문맥은 이어진다 — 그 안의 msg 는 위의 규칙으로 옮긴다

    _local_def_memo: dict = {}

    def local_value_def(g, nm):
        """(2026-12-10 사용자 승인, KEY_REWRITE_DESIGN §1) g 의 지역변수 nm 이 **한 번만 정의되고 다시 쓰이지 않으면** 그 초기화식.
        값 지역변수는 어떤 쓰기(멤버 쓰기 포함)도 없어야 하고, storage 포인터(위치)는 다시 묶이지(`p = …`) 않아야 한다 — 포인터를 거친 멤버 쓰기는
        위치를 바꾸지 않는다(그 위치의 값이 바뀌는지는 eq_stale 이 접근 지점에서 본다). 이름 있는 반환 변수·파라미터·루프 index 는 None."""
        k = (id(g), nm)
        if k not in _local_def_memo:
            out = None
            if g is not None and getattr(g, "graph", None) is not None \
                    and nm not in (getattr(g, "parameters", None) or []) \
                    and nm not in {getattr(v, "identifier", None) for v in (getattr(g, "return_vars", None) or [])}:
                sts = [st for n in g.graph.nodes() for st in (getattr(n, "statements", None) or [])]
                decls = [st for st in sts if getattr(st, "statement_type", None) == "variableDeclaration" and st.var_name == nm]
                if len(decls) == 1 and getattr(decls[0], "init_expr", None) is not None:
                    if _is_storage_composite(getattr(decls[0], "type_obj", None)):
                        rebound = any(getattr(st, "statement_type", None) == "assignment" and _ap_is_ident(getattr(st, "left", None))
                                      and str(st.left.identifier) == nm for st in sts)
                        ok = not rebound
                    else:
                        ok = nm not in written_names(g)
                    if ok:
                        out = decls[0].init_expr
            _local_def_memo[k] = out
        return _local_def_memo[k]

    _loop_memo: dict = {}

    def _int_literal(e):
        lit = getattr(e, "literal", None) if isinstance(e, Expression) else None
        try:
            return int(str(lit).replace("_", ""), 0) if lit is not None else None
        except ValueError:
            return None

    def _loop_body(G, cond):
        """cond 의 참 쪽에서 cond 와 거짓 쪽(출구)을 거치지 않고 닿는 노드 — 반복 본문(+ for 증감 노드)."""
        tsucc = [v for v in G.successors(cond) if (G.get_edge_data(cond, v) or {}).get("condition") is True]
        fsucc = {v for v in G.successors(cond) if (G.get_edge_data(cond, v) or {}).get("condition") is False}
        body, stack = set(), list(tsucc)
        while stack:
            v = stack.pop()
            if v in body or v is cond or v in fsucc:
                continue
            body.add(v)
            stack.extend(G.successors(v))
        return body

    def _writes_of(g, path):
        """g 에서 경로 글 path(`i`, `vars.i`)를 쓰는 (노드, 문장, 종류) — 종류 = "inc"(++·+=) | "init"(= 리터럴·선언) | "other".
        경로의 앞부분(`vars`) 통째 쓰기·선언은 "base" 로 따로 낸다."""
        out = []
        base = path.split(".")[0] if "." in path else None
        for n in g.graph.nodes():
            for st in getattr(n, "statements", None) or []:
                t = getattr(st, "statement_type", None)
                if t == "variableDeclaration" and st.var_name in (path, base):
                    ie = getattr(st, "init_expr", None)
                    if st.var_name == path:
                        v = 0 if ie is None else _int_literal(ie)
                        out.append((n, st, "init" if v is not None else "other", v))
                    else:
                        out.append((n, st, "base_decl" if ie is None else "other", 0))
                    continue
                if t == "assignment" and getattr(st, "left", None) is not None:
                    lt = _ap_label(st.left).replace(" ", "")
                    if lt == path:
                        if st.operator == "+=":
                            out.append((n, st, "inc", None))
                        elif st.operator == "=" and _int_literal(st.right) is not None:
                            out.append((n, st, "init", _int_literal(st.right)))
                        else:
                            out.append((n, st, "other", None))
                    elif base is not None and lt == base:
                        out.append((n, st, "other", None))
                elif t == "unary" and getattr(st, "operand", None) is not None:
                    lt = _ap_label(st.operand).replace(" ", "")
                    if lt == path:
                        out.append((n, st, "inc" if st.operator == "++" else "other", None))
                    elif base is not None and lt == base:
                        out.append((n, st, "other", None))
        return out

    def loop_var_info(g, nm, at_node):
        """(2026-12-10 사용자 승인, KEY_REWRITE_DESIGN §2) at_node 를 본문에 둔 for·while 반복의 조건 `nm < B`·`nm <= B`(뒤집힌 꼴)에서,
        반복 변수 nm(이름 또는 지역 memory 구조체 멤버 `vars.i`)이 **줄지 않는** 경우의 머리. 구문만 본다:
          - 본문 안의 nm 쓰기는 전부 `++`·`+=`(uint 라 줄지 않는다 — 증가량은 따지지 않는다),
          - 본문 밖의 쓰기는 정수 리터럴 초기화(선언 `uint i = c`·`uint i;`(0)·`i = c`, 멤버는 초기값 없는 구조체 선언(0) 또는 `vars.i = c`).
        초기값 = 그 리터럴들 중 가장 작은 값. 키 후보는 1 씩 센다(사용자 결정 2026-12-10 — 증가량이 커도 실제 값은 그 목록 안에 있다).
        반환 {init, step: 1, op, bound(식), cond(노드)} | None."""
        k = (id(g), nm, id(at_node))
        if k in _loop_memo:
            return _loop_memo[k]
        out = None
        G = getattr(g, "graph", None)
        for cond in (list(G.nodes()) if G is not None else []):
            if getattr(cond, "condition_node_type", None) not in ("for", "while"):
                continue
            ce = getattr(cond, "condition_expr", None)
            op, bound = getattr(ce, "operator", None), None
            lt = _ap_label(getattr(ce, "left", None)).replace(" ", "") if getattr(ce, "left", None) is not None else None
            rt = _ap_label(getattr(ce, "right", None)).replace(" ", "") if getattr(ce, "right", None) is not None else None
            if op in ("<", "<=") and lt == nm:
                bound = ce.right
            elif op in (">", ">=") and rt == nm:
                bound, op = ce.left, {">": "<", ">=": "<="}[op]
            if bound is None:
                continue
            body = _loop_body(G, cond)
            if at_node not in body:
                continue
            # 이 반복 조건에 닿을 수 있는 노드의 쓰기만 — 반복이 끝난 뒤의 쓰기(같은 이름의 다음 `for (uint i; …)` 등)는 무관하다
            import networkx as _nx
            reach = _nx.ancestors(G, cond) | body | {cond}
            ws = [w for w in _writes_of(g, nm) if w[0] in reach]
            inits, ok = [], True
            for wn, _st, kind, v in ws:
                if wn in body:
                    ok = ok and kind == "inc"
                elif kind in ("init", "base_decl"):
                    inits.append(v)
                else:
                    ok = False
            if ok and inits:
                out = {"init": min(inits), "step": 1, "op": op, "bound": bound, "cond": cond}
                break
        _loop_memo[k] = out
        return out

    _dom_memo: dict = {}

    def _dominates(g, d, n):
        import networkx as _nx
        k = id(g)
        if k not in _dom_memo:
            try:
                _dom_memo[k] = _nx.immediate_dominators(g.graph, g.get_entry_node())
            except Exception:                   # noqa: BLE001 — 못 구하면 지배 관계를 쓰지 않는다
                _dom_memo[k] = {}
        idom = _dom_memo[k]
        x, seen = n, set()
        while x in idom and x not in seen:
            if x is d:
                return True
            seen.add(x)
            nx_ = idom[x]
            if nx_ is x:
                break
            x = nx_
        return x is d

    def member_def(g, path, at_node, at_idx):
        """(2026-12-10, §2 (ㄷ)) 지역 memory 구조체 멤버 path(`vars.currentReserveAddress`)를 접근 지점에서 읽을 때, 그 값이 정해지는 대입 —
        path 에 쓰는 문장이 `=` 한 개뿐이고 그 대입이 접근을 지배하며(같은 노드면 앞 문장), 대입 → 접근 사이(대입에서 닿고 접근에 닿는 노드)에서
        오른쪽 식이 읽는 지역 경로(`vars.i` 등)가 쓰이지 않을 때 그 오른쪽 식. 아니면 None. 구문만 본다."""
        ws = [w for w in _writes_of(g, path) if w[2] != "base_decl"]   # 구조체 선언(0) 은 지배하는 대입 앞이라 무관
        if len(ws) != 1 or getattr(ws[0][1], "statement_type", None) != "assignment" or ws[0][1].operator != "=":
            return None
        an, ast_ = ws[0][0], ws[0][1]
        sts = list(getattr(an, "statements", None) or [])
        if an is at_node:
            if at_idx is None or sts.index(ast_) >= at_idx:
                return None                     # 같은 노드인데 접근 위치를 모르면 앞뒤를 정하지 않는다
        elif not _dominates(g, an, at_node):
            return None
        import networkx as _nx
        G = g.graph
        # 같은 반복 안만 — 반복 조건 노드를 지나는 경로(다음 반복)는 사이가 아니다
        H = G.subgraph([v for v in G.nodes() if getattr(v, "condition_node_type", None) not in ("for", "while", "do_while")])
        between = (_nx.descendants(H, an) & _nx.ancestors(H, at_node)) if an is not at_node and an in H and at_node in H else set()
        reads = {_ap_label(x).replace(" ", "") for x in sub_exprs(ast_.right) if _ap_is_member(x) or _ap_is_ident(x)}
        for v in between | {an}:
            vs = list(getattr(v, "statements", None) or [])
            rng = vs[vs.index(ast_) + 1:] if v is an else vs
            for st in rng:
                for x, _k in _wl_targets(st):
                    if _ap_label(x).replace(" ", "") in reads:
                        return None
        return ast_.right

    def eq_local(nm, frame):
        """(2026-12-10) 진입 시점 동등 라벨에서 지역변수 → 그 초기화식의 동등 라벨(구문만 — 값 해석 없음). 초기화식이 읽는 진입 이름이
        접근 전에 쓰였을 수 있는지는 note_entry_eq 가 접근 지점에서 따로 본다(eq_stale). 못 바꾸면 _Untranslatable.
        (§2) 접근 지점을 본문에 둔 for 의 반복 변수면 이름을 그대로 둔다(자리표시자) — 머리 정보는 frame["_loops"] 에 모은다."""
        seen = frame.get("eqloc", ())
        if nm in seen:
            raise _Untranslatable(nm)
        loops = frame.get("_loops")
        at = frame.get("_at")
        if loops is not None and at is not None and at[0] is frame.get("fn"):
            li = loop_var_info(at[0], nm, at[1])
            if li is not None:
                if nm not in [x[0] for x in loops]:
                    loops.append((nm, li, frame))
                return nm
        init = local_value_def(frame.get("fn"), nm)
        if init is None:
            raise _Untranslatable(nm)
        return lab(init, {**frame, "eqloc": seen + (nm,)}, True)

    def classify(root, frame):
        if _ap_is_ident(root):
            return root_class(root.identifier, frame)
        tn = getattr(root, "typeName", None)
        if tn and tn in ext_roots and not IReturnKey.self_cast_receiver(root, type_names):
            return "IReturn"                        # (I-157) 자기 캐스트 `I(address(this))` 뿌리는 외부 반환값이 아니다
        return None

    def label_root_name(label):
        return _parse_label(label)[0]

    # (2026-11-27) @IReturn 키 규칙 — Interpreter/Semantics/IReturnKey.py
    from Interpreter.Semantics import IReturnKey
    type_names = set(interface_names or ()) | set(contract_cfgs.keys())
    # (2026-12-10 사용자 승인, 일반 규칙 (가)·(나)) 구조체·enum 정의 — 컨트랙트·라이브러리의 structDefs/enumDefs(선언 순서 보존).
    #   enum 이름은 형변환 이름이다(`Status(x)`, `Lib.Status(x)` — 값은 안쪽 값). 구조체 이름은 생성 식(`S(a, b)`)이다(투영).
    struct_defs: dict = {}
    enum_names: set = set()
    for _cn, _c in [("", ccf)] + list(contract_cfgs.items()) + list(libs.items()):
        for _n, _sd in (getattr(_c, "structDefs", None) or {}).items():
            struct_defs.setdefault(_n, _sd)
            if _cn:
                struct_defs.setdefault(f"{_cn}.{_n}", _sd)
        for _n in (getattr(_c, "enumDefs", None) or {}):
            enum_names.add(_n)
            if _cn:
                enum_names.add(f"{_cn}.{_n}")
    # (2026-12-24, (라) 시험이 찾음 — LOG_impl I-218 이어서 114) 파일 수준 struct·enum(Declarations 가 sa.file_level_structs·file_level_enums 에
    #   둔다)도 같은 표에. 예전엔 컨트랙트·라이브러리 것만 모아 파일 수준 구조체 생성식 `C(a, b)` 를 모르는 객체(★)로, 파일 수준 enum 형변환
    #   `E(x)` 를 모르는 호출(★)로 봤다(건전하지만 이름을 잃음). 컨트랙트 쪽 같은 이름이 먼저다(setdefault)
    _sa_fl = getattr(an, "sa", None)
    for _n, _sd in (getattr(_sa_fl, "file_level_structs", None) or {}).items():
        struct_defs.setdefault(_n, _sd)
    for _n in (getattr(_sa_fl, "file_level_enums", None) or {}):
        enum_names.add(_n)
    type_names |= {n for n in enum_names if "." not in n}

    def _qual_name(fn):
        """호출 함수 부분의 이름 — `S` 또는 `Lib.S`(라이브러리·컨트랙트 한정). 아니면 None."""
        if _ap_is_ident(fn):
            return str(fn.identifier)
        if _ap_is_member(fn) and _ap_is_ident(_ap_member_base(fn)):
            return f"{_ap_member_base(fn).identifier}.{fn.member}"
        return None

    def struct_ctor(x):
        """x 가 구조체 생성 식이면 (정의, {필드: 인자 식}), 아니면 None. 위치 인자는 정의의 선언 순서로 짝짓는다."""
        x = _ap_unparen(x)
        if not _ap_is_call(x):
            return None
        q = _qual_name(x.function)
        sd = struct_defs.get(q) if q else None
        if sd is None:
            return None
        named = dict(getattr(x, "named_arguments", None) or {})
        args = list(getattr(x, "arguments", None) or [])
        fields = list(sd.members.keys())
        if named:
            return sd, {k: v for k, v in named.items() if k in fields}
        if len(args) != len(fields):
            return None
        return sd, dict(zip(fields, args))

    def construction_of(x, frame, seen=()):
        """(나) x 가 가리키는 구성 식 — 구조체 생성·배열 리터럴 — 과 그 식을 읽을 프레임. 이름이면 따라간다: callee 파라미터 →
        호출 쪽 인자(bind_eq 가 기억), 한 번만 정의된 지역 → 초기화식. 아니면 None. 구문만 본다."""
        x = _ap_unparen(x)
        if struct_ctor(x) is not None or getattr(x, "context", None) == "InlineArrayExpressionContext":
            return x, frame
        if _ap_is_ident(x):
            nm = str(x.identifier)
            sq = frame.get("subeq")
            if (id(sq), nm) in seen:            # 이름이 제자리로 돌아온다 — 끝이 없다(예전엔 걸음 수 6 으로 막았다)
                return None
            seen += ((id(sq), nm),)
            ex = getattr(sq, "exprs", {}).get(nm) if nm in frame["sub"] else None
            if ex is not None:
                return construction_of(ex[0], {**ex[1], "_loops": frame.get("_loops")}, seen)
            if nm in frame["locs"] and nm not in frame["sub"]:
                init = local_value_def(frame.get("fn"), nm)
                if init is not None:
                    return construction_of(init, frame, seen)
        return None

    def iface_of(recv, frame):
        """외부 호출 수신자의 인터페이스 이름(본문 없는 인터페이스만). 캐스트 → 그 타입, 경로 → 그 프레임 함수의 선언 타입,
        호출 결과(`getPool()`, `a.b()`) → 정적 반환 타입."""
        if IReturnKey.is_cast(recv, type_names):
            nm = getattr(recv, "typeName", None) or getattr(getattr(recv, "function", None), "identifier", None)
            return nm if nm in interface_names else None
        fn = frame.get("fn")
        if fn is not None:
            try:
                _local_conflict_check(recv, fn, type_names)
            except ValueError:
                if _V23_SLOTS:
                    return _DEFER_IFACE         # (2026-12-23 검증) 범위를 모르는 옛 스캔은 정하지 않는다 — StartFlow 기록의 interface 를 쓴다
                raise
        env = _decl_env(fn)[0] if fn is not None else {}          # (2026-12-23) 본문 지역 선언까지
        if IReturnKey.has_method_call(recv, type_names):
            if evaluator is None:
                return None
            try:
                st = evaluator._static_type_of(recv, env)
            except Exception:                   # noqa: BLE001 — 정적 타입을 못 정하면 IReturn 지점이 아니다
                _V23_SWALLOW["iface_of_call"] += 1        # (검증 62 절 4) 해석기와 짝인 잡기 — 동작 그대로, 저녁 sweep 이 횟수를 센다
                return None
            nm = getattr(st, "interfaceName", None) if getattr(st, "typeCategory", None) == "interface" else None
            return nm if nm in interface_names else None
        r, accs = _parse_label(IReturnKey.label(recv))
        if r is None:
            # (2026-12-23, 꼴 행렬) 글로 풀 수 없는 받는 쪽(삼항 `(c ? a : b).f()` 등)은 해석기처럼 정적 타입으로 — 예전엔 None 이라
            #   해석기는 IReturn 으로 묻는 지점의 칸 메타·반환 접근 꼬리가 없었다
            if evaluator is None:
                return None
            try:
                st = evaluator._static_type_of(recv, {**sv_types, **env})
            except Exception:                   # noqa: BLE001 — 정적 타입을 못 정하면 IReturn 지점이 아니다(해석기와 같다)
                _V23_SWALLOW["iface_of_unres"] += 1        # (검증 62 절 4) 해석기와 짝인 잡기 — 동작 그대로, 저녁 sweep 이 횟수를 센다
                return None
            nm = getattr(st, "interfaceName", None) if getattr(st, "typeCategory", None) == "interface" else None
            return nm if nm in interface_names else None
        if not accs and r in frame.get("ifc", {}):
            return frame["ifc"][r]
        if not accs and r in ext_roots and r not in frame["locs"]:
            return ext_roots[r] if ext_roots[r] in interface_names else None
        rv = env.get(r) or statevars.get(r)
        t = _type_at(getattr(rv, "typeInfo", None), accs) if rv is not None else None
        nm = getattr(t, "interfaceName", None) if getattr(t, "typeCategory", None) == "interface" else None
        return nm if nm in interface_names else None

    site_ids: dict = {}                    # 키 → 덮는 호출 지점(호출식 id)
    site_suffix: dict = {}                 # (v23 IReturn) 호출식 id → 그 호출 바로 바깥의 반환 접근 글들(`.a`·`[0]`)
    site_meta: dict = {}                   # (v23 IReturn) 호출식 id → (인터페이스, 함수)
    entry_eq: dict = {}                    # (2026-12-02) 슬롯 라벨 → 진입 시점 동등 라벨 | None(어느 문맥에서든 못 바꾸면 None)
    _ENTRY_OK = set(params) | set(_all_state_vars(ccf, contract_cfgs)) | {"msg", "block", "tx", "this", "true", "false"}

    # (2026-12-10 사용자 승인, KEY_REWRITE_DESIGN §1) 동등 라벨이 읽는 진입 이름이 그 접근 **전에 쓰였을 수 있으면** 동등이 아니다 —
    #   입력은 진입 시점 칸에 대한 제약이라 건전성은 그대로지만, 실제 접근은 다른 칸을 읽으므로 그 칸을 채워도 접근을 덮지 못한다.
    #   판정(호출 쪽 문맥 포함)은 모든 문맥이 모인 뒤 끝에서 한다(eq_checks → finalize_entry_eq).
    eq_checks: list = []                   # (슬롯 라벨 | None, 동등 라벨, 접근 지점 쓰기 뿌리, 호출 쪽 pre, 새 칸 분류 | None)

    loop_meta: dict = {}                   # (§2) 동등 라벨 → [{var, init, step, op, bound(진입 시점 식 라벨)}] | None(문맥마다 다름)

    def _entry_shape_ok(t):
        names = set(_re.findall(r"(?<![\w$.])[A-Za-z_$][\w$]*", t)) - set(type_names)
        names = {n for n in names if not _TYPE_WORD.fullmatch(n)}
        return not _index_has_call(t, type_names) and _entry_index_ok(t, target_locals) and names <= _ENTRY_OK

    def _mask(t, names):
        for nm in names:
            t = _re.sub(r"(?<![\w$.])%s(?![\w$])" % _re.escape(nm), "0", t)
        return t

    def entry_eq_label(e, frame):
        """접근 e 의 진입 시점 동등 라벨 — index 가 모두 진입 시점 식(호출·지역·대입 없음)일 때만, 아니면 None.
        (§2) 반복 변수는 자리표시자로 남기고(그 for 의 끝 값도 진입 시점 식이어야 한다), 머리 정보를 loop_meta 에 싣는다.
        반환 (라벨, 반복 목록[(이름, 머리, 끝 값 라벨, 끝 값 검사 문맥)])."""
        loops: list = []
        at = frame.get("_at")
        try:
            eqv = lab(e, {**frame, "_loops": loops, "_at_idx": stmt_index(at[1], e) if at is not None else None}, True)
        except _Untranslatable:
            return None, []
        lv = [nm for nm, _li, _fr in loops]
        for t in _index_texts(eqv):
            if not _entry_shape_ok(_mask(t, lv)):
                return None, []
        if loops and not any(_re.search(r"(?<![\w$.])%s(?![\w$])" % _re.escape(nm), "".join(_index_texts(eqv))) for nm in lv):
            loops = []
        out = []
        for nm, li, fr in loops:
            b = _int_literal(li["bound"])
            if b is not None:
                out.append((nm, li, str(b), None))
                continue
            try:
                bl = lab(li["bound"], {**fr, "_loops": None}, True)
            except _Untranslatable:
                return None, []
            if not _entry_shape_ok(bl):
                return None, []
            g = fr.get("fn")
            try:
                bown = to_target(before(g, li["cond"], len(getattr(li["cond"], "statements", None) or [])), fr)
            except Exception:                   # noqa: BLE001 — 판정을 못 하면 쓰였다고 본다
                bown = {"*"}
            out.append((nm, li, bl, bown))
        return eqv, out

    def note_loops(eqv, loops):
        meta = [{"var": nm, "init": li["init"], "step": li["step"], "op": li["op"], "bound": bl} for nm, li, bl, _b in loops]
        prev = loop_meta.get(eqv, "\0")
        loop_meta[eqv] = meta if prev in ("\0", meta) else None

    def access_writes(e, frame):
        """접근 e 의 지점(같은 함수 안)에서 그 전에 쓰였을 수 있는 타깃 진입 이름 뿌리."""
        at = frame.get("_at")
        if at is None:
            return set()
        g, n = at
        try:
            return to_target(before(g, n, stmt_index(n, e)), frame)
        except Exception:                       # noqa: BLE001 — 판정을 못 하면 쓰였다고 본다(동등으로 쓰지 않는다)
            return {"*"}

    def access_wlabels(e, frame):
        """(Tribe) 접근 e 의 지점에서 그 전에 쓰였을 수 있는 (타깃 뿌리, 쓰기 키 동등 라벨 | None)."""
        at = frame.get("_at")
        if at is None:
            return set()
        g, n = at
        try:
            return wl_to_target(wl_before(g, n, stmt_index(n, e)), frame)
        except Exception:                       # noqa: BLE001 — 키를 모르면 뿌리 단위(None)로
            return {(r, None) for r in access_writes(e, frame) if r != "*"}

    def note_entry_eq(label, e, frame, trunc=False):
        eqv, loops = entry_eq_label(e, frame)
        if trunc and eqv is not None:
            # (I-25) 동적 배열 칸으로 자른 접근 — 동등 라벨도 같은 자리에서 자른다(원소 index 와 그 반복 변수는 칸 키가 아니다)
            dt = dyn_trunc(eqv, "StateVar")
            eqv = dt[0] if dt is not None else None
            loops = [lp for lp in loops if any(_re.search(r"(?<![\w$])%s(?![\w$])" % _re.escape(lp[0]), t)
                                               for t in _index_texts(label))]
        if eqv is not None:
            eq_checks.append((label, eqv, (access_writes(e, frame), access_wlabels(e, frame)), frame.get("pre"), None, loops))
            note_loops(eqv, loops)
        prev = entry_eq.get(label, "\0")
        entry_eq[label] = eqv if prev in ("\0", eqv) else None    # 문맥마다 다르면 바꾸지 않는다

    def _reads(text):
        return _idents_in(text) & (set(statevars) | set(params))

    def _paths_with_root(text, r):
        """index 글 안에서 뿌리 r 로 시작하는 접근 경로들(`numCheckpoints[delegates[dst]]`)."""
        out = []
        for m in _re.finditer(r"(?<![\w$.])%s(?![\w$])" % _re.escape(r), text):
            i, depth = m.end(), 0
            while i < len(text):
                ch = text[i]
                if ch == "[":
                    depth, j = 1, i + 1
                    while j < len(text) and depth:
                        depth += {"[": 1, "]": -1}.get(text[j], 0)
                        j += 1
                    i = j
                elif ch == "." and _re.match(r"\.[A-Za-z_$][\w$]*", text[i:]):
                    i += len(_re.match(r"\.[A-Za-z_$][\w$]*", text[i:]).group(0))
                else:
                    break
            if i > m.end():
                out.append(text[m.start():i])
        return out

    def eq_stale(eqv, own, pre, loops=()):
        """동등 라벨이 진입 시점 값이 아닐 수 있는가 → (거절, [(읽는 경로, 쓴 경로)]). 거절 = True 면 쌍은 의미 없다.
        쌍이 있으면 '그 쌍이 모두 서로 다른 칸일 때만' 동등이다(생성기가 자기 값으로 확인)."""
        own, own_l = own
        reads = set()
        for t in _index_texts(eqv):
            reads |= _reads(t)
        pw = flatten_pre(pre) if pre is not None else set()
        w = set(own) | pw
        if "*" in w:
            return True, []
        # (§2) 반복 끝 값이 반복 전·중에 쓰였을 수 있으면(`xs.push` 로 길이가 바뀜 등) 진입 시점 값으로 키를 정할 수 없다
        for _nm, _li, bl, bown in loops:
            if bown is not None and ("*" in bown or _reads(bl) & (set(bown) | pw)):
                return True, []
        pairs = []
        wlab = set(own_l) | flatten_pre_labels(pre)
        for r in sorted(reads & w):
            wl = {lb for rr, lb in wlab if rr == r}
            if not wl or None in wl:
                return True, []                 # 그 뿌리에 키를 모르는 쓰기가 먼저 있을 수 있다
            rp = [p for t in _index_texts(eqv) for p in _paths_with_root(t, r)]
            if not rp:
                return True, []                 # 뿌리를 통째로 읽는다(`xs.length` 등) — 키로 비교할 수 없다
            if any(a.replace(" ", "") == b.replace(" ", "") for a in rp for b in wl):
                return True, []                 # 읽는 키 = 먼저 쓴 키(글 그대로) — 값과 무관하게 같은 칸
            pairs += [[a, b] for a in rp for b in sorted(wl)]
        return False, pairs

    def finalize_entry_eq():
        checked = []
        for label, eqv, own, pre, cls, loops in eq_checks:
            stale, pairs = eq_stale(eqv, own, pre, loops)
            checked.append((label, eqv, cls, stale))
            if not stale and pairs:
                prev = eq_distinct.setdefault(eqv, [])
                prev += [p for p in pairs if p not in prev]   # 문맥마다 모은다 — 모두 서로 달라야 한다
        for label, eqv, cls, stale in checked:
            if stale and eqv in loop_meta:
                loop_meta[eqv] = None           # 먼저 쓰인 문맥이 있으면 반복 머리로 키를 정하지 않는다(어느 문맥이든)
            if label is not None:
                if stale:
                    entry_eq[label] = None
            elif not stale:
                compound.setdefault(eqv, cls)   # 옮길 수 없던 callee 접근 → 동등 라벨 칸(scan 참고)
            else:
                # 먼저 쓰여 동등이 아닌 문맥 — 그 접근은 어느 칸으로도 덮이지 않는다 → 전체 칸으로 표시(I33)
                untranslatable_roots.add(label_root_name(eqv))
                stale_roots.add(label_root_name(eqv))   # (2026-12-11, I-29) 27-22 먼저 쓰임으로 남은 전체 칸 — 빈칸 사유를 따로(I37 집계)

    eq_distinct: dict = {}                 # (2026-12-10, Tribe) 동등 라벨 → [(읽는 경로, 쓴 경로)] — 서로 다른 칸일 때만 동등
    pure_lhs: set = set()                  # (2026-12-10, I33) `=` 대입 왼쪽 접근식 id
    untranslatable_roots: set = set()      # (2026-12-10, I33) 옮길 수 없는 접근이 남은 상태변수 뿌리 — 키 칸이 있어도 전체 칸을 남긴다
    stale_roots: set = set()               # (2026-12-11, I-29) 그중 27-22(키의 index 가 접근 전에 쓰였을 수 있음)로 들어온 뿌리
    untrans_genuine: set = set()           # (2026-12-11, I-29) 그중 키를 진입 이름으로 옮길 수 없어 들어온 뿌리(I33)
    dyn_min_len: dict = {}                 # (2026-12-11, I-25) 동적 배열 칸 → 리터럴 index 로 접근한 가장 큰 원소 + 1

    def audit(kind, e, frame, detail=None):
        """(2026-12-11 사용자 승인, LOG_impl I-31 — evaluation/SLOT_COVERAGE_DEFINITION.md §4) 칸 덮기 감사 기록.
        footprint 의 storage 접근 하나마다 결과 하나: 덮음(slot·container·entry_eq·whole·param_root·ireturn·via_call) |
        읽지 않음(write_no_read) | **버려짐(dropped_*)** — 정의 §3 의 덮기 규칙을 어긴 자리. 칸 도출 결과에는 영향이 없다."""
        if audit_out is None:
            return
        try:
            txt = _ap_label(e)
        except Exception:                       # noqa: BLE001
            txt = str(e)
        g = frame.get("fn")
        rec = {"kind": kind, "fn": getattr(g, "function_name", None) or getattr(g, "name", None), "text": txt, "detail": detail,
               "_eid": id(e)}               # (v23 감사 §8) 독립 목록 대조용 — 식 객체
        audit_out.append(rec)
        return rec

    pending_refs: list = []                # (I-31 보완, VERIFY_I-2026-12-11-31 §9·10·14) 끝에서 판정할 storage 참조 접근
    pending_calls: list = []               # (감사 v4) 끝에서 판정할 storage 반환 호출 뒤 직접 접근(`_get(k).a`)

    def audit_ref(e, frame, nm, whole_use=False):
        """(I-31 보완) 묶인 위치가 없는 storage 참조 nm 을 거친 접근 — 판정(spurious_binding / dropped_but_covered / dropped_storage_ref)은
        모든 호출 문맥이 모인 뒤(finalize_audit) 한다. scan 시점의 bind_fail 로 정하면 같은 frame 키로 뒤늦게 온 진짜 호출이 빠진다."""
        try:
            txt = _ap_label(e)
        except Exception:                       # noqa: BLE001
            txt = str(e)
        rec = audit("_pending_ref", e, frame,
                    {"name": nm, "pointer": nm in (frame.get("_ptrs") or ()), "param": nm in (frame.get("sub") or {}),
                     "named_return": nm in named_returns(frame.get("fn")), "whole_use": whole_use,
                     "suffix": txt[len(nm):] if txt.startswith(nm) else "", "cands": ref_cands(nm, frame)})
        if rec is not None:
            pending_refs.append((rec, id(frame.get("fn")), nm, frame))

    def binding_rhs(nm, g):
        """지역 storage 포인터·이름 있는 storage 반환 nm 에 묶이는 식(초기화식·`nm = …` 오른쪽) 목록."""
        out = []
        for n in (getattr(getattr(g, "graph", None), "nodes", lambda: [])() if getattr(g, "graph", None) is not None else []):
            for st in getattr(n, "statements", None) or []:
                t = getattr(st, "statement_type", None)
                rhs = None
                if t == "variableDeclaration" and getattr(st, "var_name", None) == nm:
                    rhs = getattr(st, "init_expr", None)
                elif t == "assignment" and getattr(st, "operator", "=") == "=" and _ap_is_ident(getattr(st, "left", None)) \
                        and str(st.left.identifier) == nm:
                    rhs = getattr(st, "right", None)
                if rhs is not None:
                    out.append(rhs)
        return out

    def ref_cands(nm, frame):
        """(I-31 보완) 지역 storage 포인터·이름 있는 storage 반환 nm 에 묶이는 위치 후보(초기화식·`nm = …` 오른쪽)의 라벨 — 못 옮기면 None."""
        out = []
        for rhs in binding_rhs(nm, frame.get("fn")):
            try:
                out.append(lab(rhs, frame))
            except _Untranslatable:
                out.append(None)
        return out

    _yul_fn_memo: dict = {}

    def yul_slot_fn(g):
        """(2026-12-12 사용자 승인, LOG_impl I-35 G3) 함수 g 에 Yul storage 참조 `.slot`/`.offset` 문장이 있는가 — 실행이 그 문장에 닿으면
        `YulUnsupported("pointer")` 로 멈춘다(DECISIONS 27-21, EnhancedYulVisitor 의 미지원 표식)."""
        k = id(g)
        if k not in _yul_fn_memo:
            hit = False
            gr = getattr(g, "graph", None)
            for n in (gr.nodes() if gr is not None else []):
                for st in getattr(n, "statements", None) or []:
                    fe = getattr(st, "function_expr", None)
                    if getattr(fe, "context", None) == "YulUnsupportedStatement" and getattr(fe, "yul_unsupported_kind", None) == "pointer":
                        hit = True
            _yul_fn_memo[k] = hit
        return _yul_fn_memo[k]

    def yul_expr(x, frame, seen):
        """(I-35 G3) 위치 식 x 의 값이 Yul `.slot` 으로 정해진 storage 참조에서 오는가 — 뿌리가 그런 함수의 호출(`stakeStorage()`,
        `_getMapping(p)[who]`)이거나, 그렇게 정해진 지역 포인터·파라미터."""
        cur = _ap_unparen(x)
        while _ap_is_index(cur) or _ap_is_member(cur):
            cur = _ap_unparen(cur.base if _ap_is_index(cur) else _ap_member_base(cur))
        if _ap_is_call(cur):
            try:
                cs = [g for g, _r in candidates(cur, frame) if IrWalk.has_body(g)]
            except Exception:                   # noqa: BLE001
                return False
            return bool(cs) and all(yul_ret_fn(g, seen) for g in cs)
        if _ap_is_ident(cur):
            return yul_name(str(cur.identifier), frame, seen)
        return False

    def yul_ret_fn(g, seen):
        """(I-35 G3) 함수 g 가 돌려주는 storage 참조가 Yul `.slot` 유래 — g 안에 `.slot` 문장이 있거나(`data.slot := offset`),
        g 의 `return E;` 가 모두 Yul 유래 위치다(`return Storage.mappingAddressToPackedAddressUint("deposits");` — LockingVault `_deposits`,
        한 단계 감싼 꼴). 정의 §2-1 의 6(callee `return` 위치 전파)을 Yul 유래 판정에만 쓴다."""
        if yul_slot_fn(g):
            return True
        key = ("ret", id(g))
        if key in seen:
            return False
        seen = seen | {key}
        rets = [getattr(st, "return_expr", None) for n in g.graph.nodes() for st in (getattr(n, "statements", None) or [])
                if getattr(st, "statement_type", None) == "return" and getattr(st, "return_expr", None) is not None]
        fr = {"sub": {}, "locs": declared_locals(g), "lib": lib_of(g), "strict": True, "ifc": {}, "fn": g,
              "subeq": {}, "uroot": {}}                # g 자신의 문맥(파라미터는 묶음 없음 — Yul 유래 판정에는 호출 대상만 본다)
        # (2026-12-12 사용자 승인, 감사 v4 — VERIFY_I-2026-12-12-36 (f) 반례 2) 이름 있는 storage 반환의 묶음(`s = _raw();`)도 돌려주는
        #   위치다(G1 과 같은 규칙). `return E;` 가 있으면 묶음 없는 이름 있는 반환은 값이 return 식에서 오므로 보지 않는다.
        named = [nm for nm in named_returns(g) if storage_ref_name(nm, fr) and (binding_rhs(nm, g) or not rets)]
        if not rets and not named:
            return False
        return all(yul_expr(x, fr, seen) for x in rets) and all(yul_name(nm, fr, seen) for nm in named)

    def yul_name(nm, frame, seen, skip=None):
        """(I-35 G3) 프레임의 storage 참조 nm 이 Yul `.slot` 으로 정해진다 — 그 참조를 거친 접근에 닿기 전에 실행이 YulUnsupported 로 멈춘다.
        지역 포인터·이름 있는 storage 반환: 옮겨지지 않은 묶음(skip 이 아닌 것)이 모두 Yul 유래, 묶음이 없으면 g 안의 `.slot` 대입
        (solc 는 대입 전 storage 포인터 사용을 거부한다). 파라미터: 옮기지 못한 호출 인자가 모두 Yul 유래."""
        g = frame.get("fn")
        key = (id(g), nm)
        if key in seen:
            return False
        seen = seen | {key}
        if nm in (getattr(g, "parameters", None) or []):
            ents = bind_args.get(key) or []
            return bool(ents) and all(yul_expr(a, fr, seen) for a, fr in ents)
        rhs = [x for i, x in enumerate(binding_rhs(nm, g)) if not (skip and i in skip)]
        if not binding_rhs(nm, g):
            return storage_ref_name(nm, frame) and yul_slot_fn(g)
        return bool(rhs) and all(yul_expr(x, frame, seen) for x in rhs)

    def finalize_audit(slot_keys):
        """(I-31 보완) 끝에서 판정. 파라미터는 그것을 지역값으로 묶은 호출들(bind_fail)의 인자가 모두 storage 참조가 아니면 잘못 고른
        호출 문맥(spurious_binding). 아니면 위치 후보(ref_cands)가 모두 옮겨지고 그 칸(또는 그것을 덮는 칸)이 있으면 dropped_but_covered
        (접근 단위로는 버려졌지만 칸 단위로는 덮였다 — VERIFY_I-31 §14), 아니면 dropped_storage_ref."""
        keys = set(slot_keys)

        def covered(lbl):
            if lbl in keys:
                return True
            dt = dyn_trunc(lbl, "StateVar")
            if dt is not None and dt[0] in keys:
                return True
            return any(lbl.startswith(k + ".") or lbl.startswith(k + "[") or k.startswith(lbl + ".") for k in keys)

        def via_call_ok(x, fr):
            """(I-35) 묶음 x 가 storage 참조를 돌려주는 내부 호출이고 그 callee 가 Yul `.slot` 함수가 아니다 — 직접 쓴 `_get(k).a` 와 같이
            callee 의 `return E;`(·이름 있는 반환의 오른쪽)를 값으로 읽은 칸이 덮는다(via_storage_call, 정의 §2-1 과대 근사)."""
            if not (_ap_is_call(_ap_unparen(x)) and call_returns_storage(x, fr)):
                return False
            try:
                cs = [g for g, _r in candidates(_ap_unparen(x), fr) if IrWalk.has_body(g)]
            except Exception:                   # noqa: BLE001
                return False
            return bool(cs) and not any(yul_ret_fn(g, frozenset()) for g in cs)   # Yul 유래(감싼 꼴 포함)는 값 읽기 칸이 없다

        for rec, e, fr in pending_calls:
            # (감사 v4, 반례 1) 직접 꼴 `_get(k).a` — callee 후보가 모두 Yul 유래면 실행 시 미지원 표시가 덮고, 하나도 아니면 callee
            #   `return` 식의 값 읽기 칸이 덮는다(via_storage_call). 섞이면(후보마다 다름) 어느 쪽으로도 덮였다고 하지 않는다.
            cur = _ap_unparen(e)
            while _ap_is_index(cur) or _ap_is_member(cur):
                cur = _ap_unparen(cur.base if _ap_is_index(cur) else _ap_member_base(cur))
            try:
                cs = [g for g, _r in candidates(cur, fr) if IrWalk.has_body(g)]
            except Exception:                   # noqa: BLE001
                cs = []
            ys = [yul_ret_fn(g, frozenset()) for g in cs]
            if not cs:
                # (감사 v5 — VERIFY_I-39 (f) 작은 점) 본문 있는 후보가 없으면 callee `return` 식 칸도 Yul 판정도 없다 — 덮였다고 하지 않는다
                rec["kind"] = "dropped_other"
                rec["detail"] = {"why": "storage 반환 호출의 본문 있는 후보가 없다"}
            elif all(ys):
                rec["kind"] = "covered_by_runtime_unsupported"
            elif not any(ys):
                rec["kind"] = "via_storage_call"
            else:
                rec["kind"] = "dropped_other"
                rec["detail"] = {"why": "storage 반환 호출 후보 일부만 Yul .slot 유래"}

        for rec, fid, nm, fr in pending_refs:
            d = rec["detail"]
            bf = bind_fail.get((fid, nm)) or []
            d["calls"] = bf[:3]
            rhs = binding_rhs(nm, fr.get("fn")) if not d["param"] else []
            ok = {i for i, c in enumerate(d["cands"])
                  if (c is not None and covered(c + d["suffix"])) or (i < len(rhs) and via_call_ok(rhs[i], fr))}
            if d["param"] and bf and not any(x["storage_arg"] for x in bf):
                rec["kind"] = "spurious_binding"
            elif d["cands"] and len(ok) == len(d["cands"]):
                rec["kind"] = "dropped_but_covered"
            elif d["param"] and bind_args.get((fid, nm)) and all(via_call_ok(a, afr) for a, afr in bind_args[(fid, nm)]):
                # (2026-12-12 사용자 승인, 감사 v6 — LOG_impl I-45) storage 파라미터를 묶은 storage 인자(`_hN(_getN(k))`)가 모두 Yul 아닌
                #   storage 반환 호출이면, 지역 포인터의 묶음(위 ok)과 같은 규칙으로 callee `return` 위치를 값으로 읽은 칸이 덮는다 — 칸 단위로는
                #   덮임. 예전엔 파라미터 쪽에 이 판정이 없어 칸이 있는데도 dropped_storage_ref 였다(5판 전에는 spurious_binding 으로 숨음).
                rec["kind"] = "dropped_but_covered"
            elif yul_name(nm, fr, frozenset(), skip=ok):
                # (2026-12-12 사용자 승인, LOG_impl I-35 G3) 덮이지 않은 묶음이 모두 Yul `.slot` 유래 — 그 접근에 닿기 전에 실행이
                #   YulUnsupported("pointer") 로 멈춘다(27-21: 케이스 unsupported). 칸 대신 실행 시 미지원 표시가 덮는다(정의 §3).
                rec["kind"] = "covered_by_runtime_unsupported"
            else:
                rec["kind"] = "dropped_storage_ref"

    bind_fail: dict = {}                   # (I-31) (callee id, 파라미터) → 옮기지 못한 호출 [{caller, arg, why}]
    bind_args: dict = {}                   # (I-35 G3) 같은 키 → [(인자 식, 호출 쪽 프레임)] — storage 인자의 Yul 유래 판정용(출력에 넣지 않음)

    def storage_ref_name(nm, frame):
        """(I-31) nm 이 이 프레임의 storage 참조(지역 storage 포인터·storage 파라미터)인가."""
        if nm in (frame.get("_ptrs") or ()):
            return True
        g = frame.get("fn")
        if nm not in (getattr(g, "parameters", None) or []) and nm not in named_returns(g):
            return False                        # 지역 값 변수(상태변수와 이름이 같아도 — `uint compAccrued`) 는 storage 참조가 아니다
        t = getattr((getattr(g, "related_variables", {}) or {}).get(nm), "typeInfo", None)
        return getattr(t, "dataLocation", None) == "storage" and getattr(t, "typeCategory", None) in ("struct", "array", "mapping")

    def arg_is_storage(a, frame):
        """(I-31) 인자 식 a 가 storage 위치를 가리키는가 — 뿌리가 상태변수·storage 참조(포인터·파라미터·이름 있는 storage 반환)이거나
        storage 참조를 돌려주는 호출."""
        root, _chain = access_chain(a)
        if _ap_is_call(root) or (_ap_is_call(a)):
            return call_returns_storage(a, frame) or call_returns_storage(root, frame)
        if not _ap_is_ident(root):
            return False
        nm = str(root.identifier)
        b = (frame.get("sub") or {}).get(nm)
        if b is not None:
            if b[1] == "StateVar":
                return True
            if b == (None, None):
                up = bind_fail.get((id(frame.get("fn")), nm))
                return any(x["storage_arg"] for x in up) if up else storage_ref_name(nm, frame)   # 호출 쪽도 잘못 고른 문맥이면 전파
            return False
        if nm in (frame.get("locs") or ()):
            return storage_ref_name(nm, frame)
        return nm in statevars

    def named_returns(g):
        out = set()
        for v in (getattr(g, "return_vars", None) or getattr(g, "named_returns", None) or []):
            out.add(getattr(v, "identifier", None) or getattr(v, "name", None) or str(v))
        return out

    def call_returns_storage(e, frame):
        """(I-31) 접근 e 의 뿌리가 storage 참조를 돌려주는 내부 함수 호출인가(`_get(k).x`)."""
        cur = e
        while _ap_is_index(cur) or _ap_is_member(cur):
            cur = cur.base if _ap_is_index(cur) else _ap_member_base(cur)
        if not _ap_is_call(cur):
            return False
        try:
            cands = candidates(cur, frame)
        except Exception:                       # noqa: BLE001
            return False
        for g, _r in cands:
            for t in (getattr(g, "return_types", None) or []):
                if getattr(t, "dataLocation", None) == "storage":
                    return True
            # (2026-12-12 사용자 승인, 감사 v5 — VERIFY_I-2026-12-12-39 §6) 이름 있는 반환은 return_types 가 아니라 return_vars 에만 들어간다
            #   (StaticCFGFactory) — `returns (S storage r)`(OZ StorageSlot.getAddressSlot)·`returns (Q storage q)` 를 storage 반환으로 보지 못해
            #   직접 꼴 `f(..).x` 의 감사 기록이 없었고, 그 호출을 넘긴 storage 파라미터가 spurious_binding 으로 잘못 분류됐다.
            for v in (getattr(g, "return_vars", None) or []):
                t = getattr(v, "typeInfo", None)
                if getattr(t, "dataLocation", None) == "storage" and getattr(t, "typeCategory", None) in ("struct", "array", "mapping"):
                    return True
        return False


    def dyn_trunc(label, cls):
        """(2026-12-11 사용자 승인, LOG_impl I-25·I-27) 경로 라벨이 **동적 배열 원소**를 지나면 그 배열 칸 (라벨, [(형식 경로, 최소 원소 수)]).
        동적 배열은 어디에 있든 원소 목록으로 입력한다(DECISIONS A-29) — 칸은 바깥 배열 하나이고 원소 index 는 칸 키가 아니다.
        원소 안의 배열(`nested[i][k]`, `ps[i].arr[k]`)도 그 원소의 원소 목록이다(INPUT §3.2 "원소가 배열이면 그 배열도 + 로", I-27).
        원소 안에 mapping 이 있으면(`ps[i].m[k]`) 원소 입력 형식(`_array_schema`)이 그 안을 받지 못하므로 자르지 않는다(예전 원소 칸, KNOWN_ISSUES I38).
        리터럴 index(`values[5]`, `nested[i][5]`)는 그 배열이 그만큼 원소를 가져야 범위 안이다 — 형식 경로(`nested[]`)마다 index + 1.
        상태변수와 타깃 파라미터 배열. 정적 배열에서 시작하는 경로는 그대로.
        (2026-12-26 검증 VERIFY_I §176·§177, LOG_impl I-218 이어서 181–) storage 참조 파라미터도 같다(DECISIONS 27-23 — 동적 배열 = 배열 칸 하나,
        파라미터 배열 포함). 예전엔 "가리킬 곳 칸이라 제외" 해 `self.heap[i]` 가 원소 칸으로 나왔다(데이터셋 21 함수·32 칸, MinHeap 등).
        (이어서 190) 대상 함수 자신의 storage 참조 파라미터는 미지원이라 그 칸이 있는 함수는 해석 전에 멈춘다 — 칸 도출은 그대로 둔다."""
        if not label:
            return None
        r, accs = _parse_label(label)
        if cls == "StateVar":
            ro = statevars.get(r)
        elif cls == "Param":
            ro = param_objs.get(r)
        else:
            return None
        t = getattr(ro, "typeInfo", None)
        # (검증 §179) storage 참조 파라미터 자체가 배열(`uint[] storage a` 의 `a[i]`)이면 배열 칸 `a` 로 자른다(다른 배열과 같음).
        #   (이어서 190) 예전엔 그 이름이 가리킬 곳 칸과 같아 그 칸에 원소 목록을 함께 실었다 — 가리킬 곳 칸을 지웠다.
        for i, (k, x) in enumerate(accs):
            if t is None:
                return None
            if k == "index" and getattr(t, "typeCategory", None) == "array" and getattr(t, "isDynamicArray", False):
                sch = _array_schema(t)
                if sch is None:
                    return None
                cont = _join_label(r, accs[:i])
                lits, tmpl, cur, suf = [], cont, sch, ""

                def lit(tp, ix):
                    xs = str(ix).replace(" ", "")
                    if xs.isdigit():
                        lits.append((tp, int(xs) + 1))
                lit(tmpl, x)
                tmpl += "[]"
                rem = accs[i + 1:]
                for j, (kk, xx) in enumerate(rem):
                    if kk == "member":
                        if xx == "length" and j == len(rem) - 1 and suf in cur["subArrays"]:
                            break               # 원소 안 배열의 길이 읽기 — 그 배열의 원소 목록이 정한다
                        suf += "." + str(xx)
                        tmpl += "." + str(xx)
                    elif kk == "index":
                        if suf not in cur["subArrays"]:
                            return None         # 원소 안 mapping(또는 형식 밖) — 자르지 않는다
                        cur = cur["subArrays"][suf]
                        lit(tmpl, xx)
                        tmpl += "[]"
                        suf = ""
                    else:
                        return None
                else:
                    if not (suf == "" or any(lf == suf or lf.startswith(suf + ".") for lf in cur["leaves"])
                            or any(sa == suf or sa.startswith(suf + ".") for sa in cur["subArrays"])):
                        return None             # 원소 형식이 받지 않는 칸(깊은 struct 등)
                return cont, lits
            t = _type_at(t, [(k, x)])
        return None

    def dyn_prefix(e, frame, cls):
        """(I-25) 원소 index 를 진입 이름으로 옮길 수 없는 접근(`values[j]`, j = callee 지역)의 배열 칸 — 배열 앞부분을 옮길 수 있을 때만."""
        if cls != "StateVar":
            return None
        chain, cur = [], e
        while _ap_is_index(cur) or _ap_is_member(cur):
            chain.append(cur)
            cur = cur.base if _ap_is_index(cur) else _ap_member_base(cur)
        chain.reverse()                         # 뿌리 쪽 접근부터
        for i, n in enumerate(chain):
            if not _ap_is_index(n):
                continue
            try:
                plab = lab(n.base, frame)
            except _Untranslatable:
                return None                     # 앞부분(mapping 키 등)을 옮길 수 없다 — I33 / 1 번 규칙(scan)
            rest = "".join("[_]" if _ap_is_index(m) else "." + str(m.member) for m in chain[i + 1:])
            dt = dyn_trunc(plab + "[_]" + rest, cls)
            if dt is not None and dt[0] == plab:
                try:
                    ix = lab(n.index, frame).replace(" ", "")
                except _Untranslatable:
                    ix = ""
                return plab, ([(plab, int(ix) + 1)] if ix.isdigit() else [])
        return None

    def note_dyn_literal(dt):
        for tp, n in dt[1]:
            dyn_min_len[tp] = max(dyn_min_len.get(tp, 0), n)

    dyn_nofmt: set = set()                 # (I-27) 원소 형식으로 받지 못하는 접근이 옮길 수 없게 남은 동적 배열 뿌리 — 전체 칸에 형식을 붙이지 않는다

    def access_chain(e):
        chain, cur = [], e
        while _ap_is_index(cur) or _ap_is_member(cur):
            chain.append(cur)
            cur = cur.base if _ap_is_index(cur) else _ap_member_base(cur)
        chain.reverse()                         # 뿌리 쪽 접근부터
        return cur, chain

    def walk_dyn(t, steps, seen, mapafter):
        """타입 t 에서 접근 단계들(("index"|"member", 이름))을 따라가며 (끝 타입, 동적 배열 index 를 지났나, 그 뒤 mapping index 가 있나)."""
        for k, x in steps:
            if t is None:
                break
            cat = getattr(t, "typeCategory", None)
            if k == "index":
                if cat == "array" and getattr(t, "isDynamicArray", False):
                    seen = True
                elif cat == "mapping" and seen:
                    mapafter = True
                t = _type_at(t, [("index", "0")])
            else:
                t = _type_at(t, [("member", str(x))])
        return t, seen, mapafter

    def uroot_of(a, frame):
        """(2026-12-11 사용자 결정 (가), LOG_impl I-29) 옮길 수 없는 storage 위치 식 a 의 (뿌리 상태변수, 동적 배열을 지나는가, 그 뒤 mapping)
        — 뿌리가 상태변수이거나, 이미 옮길 수 없는 위치에 묶인 파라미터일 때. 못 정하면 None(예전처럼 지역값)."""
        root, chain = access_chain(a)
        if not _ap_is_ident(root):
            return None
        nm = str(root.identifier)
        steps = [("index", None) if _ap_is_index(n) else ("member", n.member) for n in chain]
        ur = (frame.get("uroot") or {}).get(nm)
        if ur is not None:
            t = getattr((getattr(frame.get("fn"), "related_variables", {}) or {}).get(nm), "typeInfo", None)
            rn, seen, ma = ur
        else:
            try:
                rl = lab(root, frame)
            except _Untranslatable:
                return None
            r0, a0 = _parse_label(rl)
            if r0 not in statevars:
                return None
            t, seen, ma = walk_dyn(getattr(statevars[r0], "typeInfo", None), a0, False, False)
            rn = r0
        _t, seen, ma = walk_dyn(t, steps, seen, ma)
        return rn, seen, ma

    def dyn_path_info(e, frame, root):
        """(2026-12-11 사용자 결정, LOG_impl I-27) 옮길 수 없는 접근 e 의 (뿌리 상태변수 이름 | None, 동적 배열 index 를 지나는가,
        원소 형식으로 받지 못하는가). 뿌리가 callee storage 파라미터면 묶인 위치의 뿌리."""
        rn, t = None, None
        if _ap_is_ident(root) and str(root.identifier) in (frame.get("uroot") or {}):
            ur = uroot_of(e, frame)         # (I-29) 옮길 수 없는 위치에 묶인 storage 파라미터를 거친 접근
            if ur is not None:
                return ur[0], ur[1], bool(ur[1] and ur[2])
        if _ap_is_ident(root):
            try:
                rl = lab(root, frame)
            except _Untranslatable:
                rl = None
            if rl is not None:
                r0, a0 = _parse_label(rl)
                if r0 in statevars:
                    rn, t = r0, _type_at(getattr(statevars[r0], "typeInfo", None), a0)
        if rn is None:
            return None, False, False
        chain, cur = [], e
        while _ap_is_index(cur) or _ap_is_member(cur):
            chain.append(cur)
            cur = cur.base if _ap_is_index(cur) else _ap_member_base(cur)
        chain.reverse()
        seen = False
        pseudo = rl
        for n in chain:
            if t is None:
                break
            if _ap_is_index(n):
                if getattr(t, "typeCategory", None) == "array" and getattr(t, "isDynamicArray", False):
                    seen = True
                t = _type_at(t, [("index", "0")])
                pseudo += "[_]"
            else:
                t = _type_at(t, [("member", str(n.member))])
                pseudo += "." + str(n.member)
        nofmt = seen and dyn_trunc(pseudo, "StateVar") is None
        return rn, seen, nofmt

    def ireturn_sites(e, frame):
        """접근 사슬 e 의 메서드 호출마다, 수신자가 인터페이스이고 그 함수를 선언했으면 (키, 인터페이스, 함수).
        키 = `<수신자>.f()` + 그 호출 바로 바깥의 멤버·index 접근(struct 멤버·튜플 원소)."""
        out, cur, top = [], e, e
        while True:
            if _ap_is_index(cur):
                cur = cur.base
            elif _ap_is_member(cur):
                cur = _ap_member_base(cur)
            elif _ap_is_call(cur) and _ap_is_member(IrWalk.callee_expr(cur)):
                recv = _ap_member_base(IrWalk.callee_expr(cur))
                fname = IrWalk.callee_expr(cur).member
                # (2026-12-16, LOG_impl I-157) 자기 캐스트 수신자 `I(address(this)).f()` 는 외부 반환값이 아니다(this.f() 와 같이 본문을 따라간다 — follow_call)
                iface = None if IReturnKey.self_cast_receiver(recv, type_names) else iface_of(recv, frame)
                if iface == _DEFER_IFACE:
                    # (2026-12-23) v23 길 — 꼬리만 적고 칸 메타(interface·함수)는 StartFlow 기록에서 받는다
                    pc = IrWalk.plain(cur)
                    site_suffix.setdefault(id(cur), set()).add(IReturnKey.label(IrWalk.plain(top))[len(IReturnKey.label(pc)):])
                    site_meta[id(cur)] = _DEFER_IFACE
                elif iface is not None and evaluator is not None and \
                        evaluator._type_declares_member(iface, fname) is True:
                    pc = IrWalk.plain(cur)              # 키에는 옵션을 적지 않는다 — 해석도 옵션을 벗긴 호출로 찾는다
                    key = IReturnKey.call_key(pc, iface, type_names) + \
                        IReturnKey.label(IrWalk.plain(top))[len(IReturnKey.label(pc)):]
                    out.append((key, iface, fname))
                    site_ids.setdefault(IReturnKey.call_key(pc, iface, type_names), set()).add(id(cur))
                    site_suffix.setdefault(id(cur), set()).add(IReturnKey.label(IrWalk.plain(top))[len(IReturnKey.label(pc)):])
                    site_meta[id(cur)] = (iface, fname)
                # (2026-12-13 사용자 승인, LOG_impl I-102) 수신자가 괄호 하나로 싼 식이면 풀고 내려간다 — `(x.f(a)).mul(b)` 의 안쪽 호출 지점
                #   `x.f()` 를 찾지 못해 아래 대체 갈래가 사슬 전체(`x.f().mul()`)를 IReturn 칸으로 등록하던 결함(sweep_v1 showAllocations).
                #   다른 접근 사슬과 같은 규칙(_ap_unparen, KNOWN_ISSUES I35).
                cur = top = _ap_unparen(recv)
            else:
                break
        return out

    def scan(e, frame):
        if not isinstance(e, Expression):
            return
        # 전역(msg.sender 등)·address(this).balance
        if _ap_is_member(e):
            b = _ap_member_base(e)
            if getattr(b, "identifier", None) in ("msg", "block", "tx"):
                globals_used.add(f"{b.identifier}.{e.member}")
            elif e.member == "balance" and _is_address_this(b):
                globals_used.add("address(this).balance")
        if _ap_is_ident(e) and e.identifier in statevars and root_class(e.identifier, frame) in ("StateVar", "IReturn"):
            scalars.add(e.identifier)
        if _ap_is_ident(e) and root_class(str(e.identifier), frame) is None and str(e.identifier) not in (frame.get("ptrb") or {}) \
                and str(e.identifier) not in (frame.get("ptru") or {}) \
                and str(e.identifier) not in (frame.get("uroot") or {}) and storage_ref_name(str(e.identifier), frame):
            audit_ref(e, frame, str(e.identifier), whole_use=True)   # (I-31) 묶인 위치가 없는 storage 참조를 통째로 쓴다(`p.push(v)`, 다시 넘김)
        if _ap_is_ident(e) and id(e) not in pure_lhs:
            # (I-29) 옮길 수 없는 위치에 묶인 storage 파라미터를 값으로 쓴다(`arr.push(v)`·`arr.length` 밖의 통째 사용·다시 넘김) —
            #   어느 칸으로도 옮길 수 없으므로 뿌리 전체 칸(보수적). (I-35 G2) 옮길 수 없는 위치에 묶일 수 있는 지역 포인터도 같다.
            nm_ = str(e.identifier)
            urs = ([frame["uroot"][nm_]] if nm_ in (frame.get("uroot") or {}) else []) + list((frame.get("ptru") or {}).get(nm_, ()))
            for _rn, _seen, _ma in urs:
                untranslatable_roots.add(_rn)
                untrans_genuine.add(_rn)
                scalars.add(_rn)
                if _seen and _ma:
                    dyn_nofmt.add(_rn)
            if urs and nm_ not in (frame.get("uroot") or {}):
                audit("whole", e, frame, sorted({u[0] for u in urs}))
        if _ap_is_access(e):
            ptrb = frame.get("ptrb") or {}
            ptru = frame.get("ptru") or {}
            used = sorted(_idents_in(_ap_label(e)) & (set(ptrb) | set(ptru))) if (ptrb or ptru) else []
            if used:
                # (2026-12-04 사용자 승인, D1) 지역 storage 포인터가 든 접근(`c.key`, `m[c.key]`) = 포인터가 묶일 수 있는 위치마다의 접근
                #   (`cfgs[id].key`, `m[cfgs[id].key]`) — callee 의 storage 파라미터(frame["sub"])와 같은 번역. 예전엔 번역하지 않아 칸이
                #   없었고, 초기화식을 값으로 읽어 struct 멤버 전부를 칸으로 만든 것이 그걸 가렸다.
                #   (I-35 G2) 옮길 수 없는 묶음(ptru)은 그 뿌리를 기억한 묶음 하나로 — storage 파라미터의 uroot 와 같은 꼴.
                for k in used:
                    if k in (frame.get("_ptrx") or ()):
                        # (I-35) 다른 묶음은 옮겨졌지만 옮기지 못한 묶음도 있다 — 그 묶음의 접근은 버려지므로 감사에 남긴다(판정은 끝에서)
                        audit_ref(e, frame, k)
                rest = {k: v for k, v in ptrb.items() if k not in used}
                restu = {k: v for k, v in ptru.items() if k not in used}
                for v in pointer_variants({**frame, "ptrb": {k: ptrb[k] for k in used if k in ptrb},
                                           "ptru": {k: ptru[k] for k in used if k in ptru}},
                                          [Expression(identifier=k, context="IdentifierExpContext") for k in used]):
                    scan(e, {**v, "ptrb": rest, "ptru": restu})
                return
        if _ap_is_access(e):
            root, accs = _ap_spine(e)
            cls = classify(root, frame)
            has_call = any(k == "call" for k, _ in accs)
            sites = ireturn_sites(e, frame) if has_call else []
            for key, iface, fname in sites:
                ireturn_labels.add(key)
                ireturn_meta[key] = (iface, fname)
            untrans_write = False               # (I33) 옮길 수 없는 순수 대입 왼쪽인가 — 아래 scalars 참고
            if cls is None:
                rnm = str(root.identifier) if _ap_is_ident(root) else None
                if rnm is not None and storage_ref_name(rnm, frame):
                    # (I-31) storage 참조인데 묶인 위치가 없다(옮길 수 없는 초기화식의 지역 포인터, 이름 있는 storage 반환, 지역값으로 묶인
                    #   storage 파라미터) — 판정은 끝에서(finalize_audit): 잘못 고른 호출 문맥 / 칸 단위로는 덮임 / 버려짐
                    audit_ref(e, frame, rnm)
                elif has_call and call_returns_storage(e, frame):
                    # (I-31) storage 참조를 돌려주는 내부 호출 뒤의 접근(`_get(k).a`) — callee 의 `return qm[k];` 를 값 읽기로 스캔해
                    #   그 위치 전체가 칸이 되므로 덮인다(과대 근사). 버려짐이 아니라 따로 센다(정의 §2-1 의 위치 전파와 다른 경로).
                    #   (2026-12-12 사용자 승인, 감사 v4 — VERIFY_I-2026-12-12-36 (f) 반례 1) callee 가 Yul `.slot` 유래면 값 읽기 칸이 없다 —
                    #   via_call_ok 와 같은 규칙으로 끝(finalize_audit)에서 판정한다(yul_ret_fn 은 bind_args 가 다 모인 뒤가 안전).
                    rec = audit("_pending_call", e, frame)
                    if rec is not None:
                        pending_calls.append((rec, e, frame))
            elif cls == "IReturn":
                audit("ireturn", e, frame)
            elif has_call:
                audit("via_call", e, frame)     # 상태변수 뿌리의 멤버 호출(using-for 등) — callee 안의 접근이 따로 기록된다
            if cls is not None and not (cls != "IReturn" and has_call):
                if cls == "IReturn" and not has_call:
                    # (2026-10-25) 호출 없이 함수 멤버만 참조(`I.f.selector`)는 외부 호출이 아니다 — 컴파일 시점 상수, 슬롯 없음(29_H_08).
                    pass
                elif cls == "IReturn" and sites:
                    pass                        # (2026-11-27) 위에서 키 규칙대로 등록했다
                elif cls == "IReturn":
                    # IReturn 값은 **호출 지점 원문**(callee 안이면 callee 의 이름)으로 조회된다(ireturn_registry 키) —
                    #   슬롯 키는 원문이라 타깃 이름으로 번역할 필요가 없다(지역 핸들 `vg.f()` 도). 타입은 루트에서 찾는다.
                    raw = _ap_label(e)
                    rn = getattr(root, "identifier", None) if _ap_is_ident(root) else None
                    _tn = (frame.get("ifc", {}).get(rn) if rn else None) or ext_roots.get(rn) \
                        or ext_roots.get(getattr(root, "typeName", None))
                    _fn = next((k for kind, k in accs if kind == "member"), None)
                    ireturn_labels.add(raw)
                    if _tn and _fn:
                        ireturn_meta[raw] = (_tn, _fn)
                else:
                    dyn = False                 # (2026-12-11 사용자 승인, LOG_impl I-25) 동적 배열 칸으로 자른 접근인가
                    try:
                        label = lab(e, frame)
                        dt = dyn_trunc(label, cls) if accs else None
                        if dt is not None:
                            # 동적 배열은 어디에 있든 원소 목록(+ 추가, 길이 = 넣은 원소 수, DECISIONS A-29) — 칸은 배열 하나다.
                            #   원소 index(`values[i]`·`values[j]`)마다 칸을 내지 않고, 키 판정(진입 키·먼저 쓰임)은 배열 앞부분에만 한다.
                            label, dyn = dt[0], True
                            note_dyn_literal(dt)
                    except _Untranslatable:
                        label = None
                        dp = dyn_prefix(e, frame, cls) if accs else None
                        if dp is not None:
                            # (I-25) 원소 index 를 옮길 수 없어도(callee 지역 `values[j] = v`) 배열 앞부분을 옮길 수 있으면 그 배열 칸 —
                            #   쓰기만 해도 solc 가 경계 검사로 길이를 읽는다. 예전엔 순수 대입 왼쪽이라 칸이 없어 길이가 ⊤ 로 남았다.
                            label, dyn = dp[0], True
                            note_dyn_literal(dp)
                    if label is None:
                        # (2026-12-10 사용자 승인, KEY_REWRITE_DESIGN §1) callee 지역변수 키 — 진입 시점 동등 라벨로 바꿀 수 있으면
                        #   (`uint c = _balance(_to); m[_to][c]` → `m[_to][ownerToNFTokenCount[_to]]`) 그 라벨을 칸으로(끝에서 "먼저 쓰임" 판정).
                        #   상태변수 뿌리만 — 파라미터 뿌리(calldata·memory 배열·struct)는 파라미터 칸(원소 입력)이 이미 덮는다.
                        pure_write = id(e) in pure_lhs      # `m[k] = v` 의 왼쪽 — 읽지 않으므로 입력 칸이 필요 없다
                        rn, thru_dyn, nofmt = dyn_path_info(e, frame, root) if accs and cls == "StateVar" else (None, False, False)
                        if pure_write and thru_dyn:
                            # (2026-12-11 사용자 결정, LOG_impl I-27) 동적 배열 index 를 지나는 순수 대입은 읽지 않는 쓰기가 아니다 —
                            #   solc 가 경계 검사로 길이를 읽는다. 옮길 수 없으면 읽기와 같이 전체 칸을 남긴다(케이스 partial).
                            #   mapping 만 지나는 순수 대입(`m[c] = v`)은 기존 값을 읽지 않으므로 그대로 칸이 없다.
                            pure_write = False
                        eqv, loops = entry_eq_label(e, frame) if accs and cls == "StateVar" and not pure_write else (None, [])
                        if pure_write:
                            untrans_write = True
                        elif eqv is not None:
                            eq_checks.append((None, eqv, (access_writes(e, frame), access_wlabels(e, frame)), frame.get("pre"), cls, loops))
                            note_loops(eqv, loops)
                        elif cls == "StateVar" and _ap_is_ident(root):
                            rname = rn or str(root.identifier)
                            untranslatable_roots.add(rname)   # (I33) 이 접근은 어느 칸으로도 옮겨지지 않는다
                            untrans_genuine.add(rname)
                            if rn is not None:
                                scalars.add(rn)                 # (I-27) callee storage 파라미터를 거친 뿌리도 전체 칸이 나오게
                            if nofmt:
                                dyn_nofmt.add(rname)            # (I-27) 원소 안 mapping 등 — 전체 칸에 원소 형식을 붙이면 말없이 full 이 된다
                    if label is not None:
                        audit("container" if dyn else "slot", e, frame, label)
                    elif untrans_write:
                        audit("write_no_read", e, frame)
                    elif cls == "StateVar" and eqv is not None:
                        audit("entry_eq", e, frame, eqv)
                    elif cls == "StateVar" and _ap_is_ident(root):
                        audit("whole", e, frame, rname)
                    elif cls == "Param":
                        audit("param_root", e, frame)   # 타깃 파라미터 뿌리 — 파라미터 칸이 원소까지 덮는다
                    else:
                        audit("dropped_other", e, frame, cls)
                    if label is not None and accs:
                        compound.setdefault(label, cls)
                        if any(_index_has_call(t, type_names) or _idents_in(t) & target_locals
                               or (not frame["strict"] and _idents_in(t) & frame["locs"])
                               for t in _index_texts(label)):
                            note_entry_eq(label, e, frame, trunc=dyn)
                        elif cls == "StateVar" and (id(e) not in pure_lhs or dyn) and \
                                any(_reads(t) for t in _index_texts(label)):
                            # (2026-12-11 사용자 승인, LOG_impl I-11) 진입 이름만으로 적힌 키(`ids[cnt]`)도 그 index 가 읽는 진입 이름이
                            #   이 접근 전에 쓰였을 수 있으면(`cnt++` 뒤, storage 포인터로 `p.end = …` 뒤) 칸(= 진입 시점 칸)이 이 접근을
                            #   덮지 않는다. 바꿔 쓴 키(note_entry_eq)와 같은 "먼저 쓰임" 판정을 끝에서 하고, 먼저 쓰였으면 그 뿌리를
                            #   옮길 수 없는 접근으로 표시해 전체 칸을 남긴다(I33 — 케이스가 말없이 full 이 되지 않게). 쓰기만 하는 왼쪽은 제외.
                            eq_checks.append((None, label, (access_writes(e, frame), access_wlabels(e, frame)),
                                              frame.get("pre"), cls, ()))
                for side in _ap_side_exprs(e):
                    scan(side, frame)
                # (2026-12-10, I33) 옮길 수 없는 순수 대입 왼쪽(`m[k] = v`, k = callee 지역)은 읽지 않으므로 뿌리를 참조로 세지 않는다 —
                #   예전엔 그 뿌리의 "전체" 칸이 생겨(키 칸이 없을 때) 쓰기만 하는 함수가 partial 이 됐다(ve `_addTokenToOwnerList`).
                # (2026-12-10) 뿌리 이름이 이 프레임의 파라미터·지역이면 상태변수가 아니다 — 라이브러리 파라미터 `list` 가 같은 이름의
                #   상태변수 `list` 의 전체 칸으로 새던 결함(이름 충돌)
                if _ap_is_ident(root) and root.identifier in statevars and cls in ("StateVar", "IReturn") and not untrans_write                         and root.identifier not in frame["sub"] and root.identifier not in frame["locs"]:
                    scalars.add(root.identifier)
                if not has_call:
                    return
        if _ap_is_call(e):
            # 호출: 수신자·인자만 따로 본다 — 함수 부분(`x.add`)은 값 접근이 아니다
            follow_call(e, frame)
            fn = IrWalk.callee_expr(e)
            for o in IrWalk.call_options(e):
                scan(o, frame)
            locs_ = location_args(e, frame)
            if _ap_is_member(fn):
                b_ = _ap_member_base(fn)
                (scan_location if id(b_) in locs_ else scan)(b_, frame)
            for a in (getattr(e, "arguments", None) or []):
                (scan_location if id(a) in locs_ else scan)(a, frame)
            for a in (getattr(e, "named_arguments", None) or {}).values():
                (scan_location if id(a) in locs_ else scan)(a, frame)
            return
        for c in _ap_children(e):
            scan(c, frame)

    def scan_location(e, frame):
        """(2026-12-04 사용자 승인, D1) 저장 **위치**로만 쓰이는 식(storage 참조 파라미터의 인자·using-for 수신자, storage 포인터의
        초기화·재대입) — 그 식 자체는 값을 읽지 않으므로 입력 칸이 아니다. 안의 index·호출 인자만 값으로 읽는다. 실제로 읽는 칸은
        callee·포인터 쪽 접근이 위치를 거쳐 번역돼 따로 잡힌다(`r.bearer[a]` → `roles[_role].bearer[_operator]`).
        예전엔 값 접근으로 봐 `roles[_role]`(struct 라 멤버 mapping `roles[_role].bearer` 까지)이 칸이 됐고, 채울 수 없는 컨테이너
        칸으로 남아 케이스가 partial 이 됐다."""
        if _ap_is_access(e) and not any(k == "call" for k, _ in _ap_spine(e)[1]):
            for side in _ap_side_exprs(e):
                scan(side, frame)
            return
        # (2026-12-12, LOG_impl I-64 — VERIFY_R-03 §2 BSB) 맨 상태변수 이름이 위치로만 쓰이면(`holders.contains(x)` 의 using-for 수신자,
        #   `_f(holders)` 의 storage 인자) 읽는 것이 없다 — callee 쪽 접근이 위치를 거쳐 번역된다. 예전엔 scan 으로 넘겨 상태변수 식별자
        #   규칙이 뿌리 전체 칸(`holders._inner._indexes` 등)을 만들어, 키 칸이 있어도 채울 수 없는 전체 칸이 남았다.
        #   지역 포인터·파라미터 이름은 그대로 scan 한다(I-29 — 옮길 수 없는 위치에 묶인 포인터를 다시 넘기면 뿌리 전체 칸).
        if _ap_is_ident(e) and str(e.identifier) in statevars and root_class(str(e.identifier), frame) in ("StateVar", "IReturn") \
                and str(e.identifier) not in frame["sub"] and str(e.identifier) not in frame["locs"]:
            return
        scan(e, frame)

    def _is_storage_composite(t):
        return (getattr(t, "dataLocation", None) == "storage"
                and getattr(t, "typeCategory", None) in ("struct", "array", "mapping"))

    def location_args(e, frame):
        """호출 e 의 인자(using-for 수신자 포함) 중 **모든** 후보 callee 에서 storage 참조 파라미터에 묶이는 것의 id 집합."""
        args = list(getattr(e, "arguments", None) or [])
        named = dict(getattr(e, "named_arguments", None) or {})
        try:
            cands = [(c, r) for c, r in type_fit(candidates(e, frame), args, frame, named)
                     if IrWalk.has_body(c)]
        except Exception:                       # noqa: BLE001 — 후보를 못 정하면 위치로 보지 않는다(값으로 스캔 = 예전 동작)
            return set()
        if not cands:
            return set()
        per = None
        for callee, recv in cands:
            ps = list(getattr(callee, "parameters", []) or [])
            rv = getattr(callee, "related_variables", {}) or {}
            exprs = [None] * len(ps)
            off = 0
            if recv is not None and len(ps) == len(args) + len(named) + 1:
                exprs[0], off = recv, 1
            for i, a in enumerate(args):
                if off + i < len(exprs):
                    exprs[off + i] = a
            for k, a in named.items():
                if k in ps:
                    exprs[ps.index(k)] = a
            mine = {id(a) for p, a in zip(ps, exprs)
                    if a is not None and _is_storage_composite(getattr(rv.get(p), "typeInfo", None))}
            per = mine if per is None else (per & mine)
        return per or set()

    def pointer_bindings(f, frame):
        """(2026-12-04 사용자 승인, D1) 함수 f 의 지역 storage 포인터 → 묶일 수 있는 위치 라벨들 {(라벨, 분류)} — 초기화식과 재대입의
        오른쪽 전부(흐름 무관 합집합 = 건전한 과대 근사). 위치를 진입 이름으로 옮길 수 없으면(지역 index 등) 그 묶음은 빠진다."""
        ptrs = {st.var_name for g in f.graph.nodes() for st in (getattr(g, "statements", None) or [])
                if getattr(st, "statement_type", None) == "variableDeclaration"
                and _is_storage_composite(getattr(st, "type_obj", None))}
        # (2026-12-12 사용자 승인, LOG_impl I-35 G1) 이름 있는 storage 반환(`returns (Q storage q)`)도 지역 storage 포인터다 —
        #   `q = qm[k]; q.a += 1;` 의 `q.a` 를 묶인 위치 `qm[k].a` 로 옮긴다. 예전엔 묶음이 없어 감사에서 버려짐(덮임은 오른쪽을 값으로
        #   읽은 과대 근사 덕) 이었다. 오른쪽은 계속 값으로도 읽는다(scan_node) — 호출 쪽 `_get(k).a` 가 그것으로 덮인다(via_storage_call).
        rets = {nm for nm in named_returns(f)
                if _is_storage_composite(getattr((getattr(f, "related_variables", {}) or {}).get(nm), "typeInfo", None))}
        ptrs |= rets
        out = {}
        unt = {}
        lost = set()
        pend = []       # (2026-12-15, I-144) 오른쪽 뿌리가 다른 지역 포인터인 묶음 (포인터, 오른쪽, 그 포인터) — 아래에서 전이적으로
        for g in f.graph.nodes():
            for st in getattr(g, "statements", None) or []:
                t = getattr(st, "statement_type", None)
                if t == "variableDeclaration" and st.var_name in ptrs:
                    rhs = getattr(st, "init_expr", None)
                elif t == "assignment" and getattr(st, "operator", "=") == "=" and _ap_is_ident(getattr(st, "left", None)) \
                        and st.left.identifier in ptrs:
                    rhs, = (st.right,)
                else:
                    continue
                if rhs is None:
                    continue
                nm = st.var_name if t == "variableDeclaration" else st.left.identifier
                r0 = _ap_spine(rhs)[0] if _ap_is_access(rhs) else rhs
                if _ap_is_ident(r0) and str(r0.identifier) in ptrs and str(r0.identifier) not in frame["sub"]:
                    pend.append((nm, rhs, str(r0.identifier)))
                    continue
                try:
                    lb = lab(rhs, frame)
                except _Untranslatable:
                    # (2026-12-12 사용자 승인, LOG_impl I-35 G2) 옮길 수 없는 위치(`p = lu[c]`, c = callee 지역)에 묶여도 뿌리 상태변수는
                    #   기억한다 — storage 파라미터(27-26)와 같은 규칙: 그 포인터를 거친 접근은 옮길 수 없는 접근(I33)으로 뿌리 전체 칸을 남긴다.
                    #   예전엔 묶음이 빠져 그 접근이 칸도 빈칸 표시도 없이 버려졌다(감사 dropped_storage_ref, Pool calculateUserAccountData).
                    ur = uroot_of(rhs, frame)
                    if ur is not None:
                        unt.setdefault(nm, set()).add(ur)
                    else:
                        lost.add(nm)
                    continue
                r = _ap_spine(rhs)[0] if _ap_is_access(rhs) else rhs
                cls = classify(r, frame) if (_ap_is_ident(r) or getattr(r, "typeName", None)) else None
                if cls is not None:
                    out.setdefault(nm, set()).add((lb, cls))
                else:
                    lost.add(nm)
        # (2026-12-15 사용자 승인, LOG_impl I-143·I-144 — D2-30 (b) 를 전이적으로) 포인터를 다른 지역 포인터(의 접근)에 묶는 꼴
        #   (`P storage p = pm[id]; R storage r = p.rs[u];`) — p 의 묶음 b 마다 p := b 로 오른쪽을 다시 옮긴다(callee storage 파라미터의
        #   sub 치환과 같은 번역). 예전엔 깊이 0 에서는 라벨 뿌리가 지역 이름이라 classify 가 None, callee 에서는 옮길 수 없어 uroot 도
        #   None 이 되어 묶음이 빠졌고 r.v 는 칸 없이 ⊤ 로 읽혔다(GovernorAlpha/Bravo receipt.hasVoted, 감사 dropped_storage_ref,
        #   KNOWN_ISSUES I39). 옮길 수 없으면 뿌리 전체 칸(I-35 G2), p 가 옮길 수 없는 묶음이면 그 뿌리를 물려받고, p 가 lost 면 r 도 lost.
        #   서로 닿는 순환(`r = p; p = r;`)은 예전처럼 lost 로 둔다.
        deps = {}
        for nm, _rhs, q in pend:
            deps.setdefault(nm, set()).add(q)

        def reach(a):
            seen, todo = set(), list(deps.get(a, ()))
            while todo:
                d = todo.pop()
                if d not in seen:
                    seen.add(d)
                    todo += list(deps.get(d, ()))
            return seen
        cyc = {a for a in deps if a in reach(a)}
        for _ in range(len(pend) + 1):
            changed = False
            for nm, rhs, q in pend:
                if nm in cyc or q in cyc:
                    continue
                for b in sorted(out.get(q, ())):
                    fr = {**frame, "sub": {**frame["sub"], q: b}}
                    try:
                        x = (lab(rhs, fr), b[1])
                    except _Untranslatable:
                        ur = uroot_of(rhs, fr)
                        if ur is None:
                            changed |= nm not in lost
                            lost.add(nm)
                        elif ur not in unt.setdefault(nm, set()):
                            unt[nm].add(ur)
                            changed = True
                        continue
                    if x not in out.setdefault(nm, set()):
                        out[nm].add(x)
                        changed = True
                for u in sorted(unt.get(q, ())):
                    ur = uroot_of(rhs, {**frame, "sub": {**frame["sub"], q: (None, "StateVar")},
                                        "uroot": {**(frame.get("uroot") or {}), q: u}})
                    if ur is not None and ur not in unt.setdefault(nm, set()):
                        unt[nm].add(ur)
                        changed = True
                if q in lost and nm not in lost:
                    lost.add(nm)
                    changed = True
            if not changed:
                break
        for nm, _rhs, q in pend:
            if nm in cyc or (not out.get(q) and not unt.get(q)):
                lost.add(nm)
        out = {k: v for k, v in out.items() if v}
        unt = {k: v for k, v in unt.items() if v}
        # lost = 묶음 중 하나라도 칸으로 옮기지 못한(뿌리도 모르는) 포인터 — 다른 묶음이 옮겨져도 감사에 남긴다(scan 의 포인터 갈래)
        return ptrs, {k: sorted(v) for k, v in out.items()}, {k: sorted(v) for k, v in unt.items()}, rets, lost

    def scan_node(n, frame, f):
        """노드의 식 스캔 — storage 포인터 선언·재대입의 오른쪽은 위치(scan_location)."""
        ptrs = frame.get("_ptrs")
        if ptrs is None:
            ptrs, frame["ptrb"], frame["ptru"], frame["_rets"], frame["_ptrx"] = pointer_bindings(f, frame)
            frame["_ptrs"] = ptrs
        frame["_at"] = (f, n)                   # 호출 지점 — "먼저 쓰인" 판정(B-27-12)
        handled = set()
        for st in getattr(n, "statements", []) or []:
            t = getattr(st, "statement_type", None)
            if t == "assignment" and getattr(st, "operator", None) == "=" and getattr(st, "left", None) is not None:
                pure_lhs.add(id(st.left))       # (2026-12-10, I33) 순수 대입의 왼쪽 접근 — 옮길 수 없어도 "읽지 못한 칸" 표시가 아니다
            if t == "variableDeclaration" and _is_storage_composite(getattr(st, "type_obj", None))                     and getattr(st, "init_expr", None) is not None:
                scan_location(st.init_expr, frame)
                handled.add(id(st.init_expr))
            elif t == "assignment" and getattr(st, "operator", "=") == "=" and _ap_is_ident(getattr(st, "left", None))                     and st.left.identifier in ptrs and st.left.identifier not in frame["_rets"] \
                    and getattr(st, "right", None) is not None:
                # 이름 있는 storage 반환(G1)의 오른쪽은 위치이면서 돌려주는 값 — `return E;` 처럼 값으로도 읽는다(아래 scan)
                scan_location(st.right, frame)
                handled.add(id(st.right))
        for e in _ap_node_exprs(n):
            if id(e) not in handled:
                scan(e, frame)

    # ── 호출 따라가기 ────────────────────────────────────────────
    visited: set = set()
    queue: list = []

    def lib_of(f):
        for lib in libs.values():
            if any(g is f for _, g in lib.iter_all_functions()):
                return lib
        return None

    def candidates(e, frame):
        """(callee FunctionCFG, 수신자 식 | None) 후보 — 엔진(evaluate_function_call_context)이 고를 수 있는 것 전부."""
        fn = IrWalk.callee_expr(e)
        out = []
        if _ap_is_ident(fn):
            name = fn.identifier
            owner = frame["lib"]
            if owner is not None and name in owner.functions:
                out += [(g, None) for g in owner.functions[name].values()]
            elif evaluator is not None and ccf is not None:
                # (2026-12-16 결함 수정, LOG_impl I-164) 해석기 디스패치와 같은 후보 — C3 선형화에서 시그니처마다 본문 있는 첫 함수(Analyzer/IndexDeps.dispatch_overloads).
                #   예전 find_function_overloads_in_hierarchy(선언 순 깊이 우선 첫 보유)는 Asset 의 ownerOf 를 IERC721 선언으로 잡아 `_owners[tokenId]` 칸이 없었다(tv9)
                out += [(g, None) for g in dispatch_overloads(evaluator, ccf, name)]
        elif _ap_is_member(fn):
            base, member = _ap_member_base(fn), fn.member
            bname = getattr(base, "identifier", None)
            if bname == "super" and ccf is not None:
                # (2026-12-16 결함 수정, LOG_impl I-164) super.f() = 선형화에서 호출이 든 함수의 소유 컨트랙트 다음부터(해석기 0-1 super 갈래와 같다).
                #   예전엔 대상의 직속 부모마다 깊이 우선 첫 보유의 합집합이라 부모 함수 안의 super 가 자기 자신으로 가 실제 대상을 놓쳤다(I-163 정적 걸음 14 함수)
                out += [(g, None) for g in dispatch_overloads(evaluator, ccf, member, super_of=True, cur_fn=frame.get("fn"))]
            elif (bname == "this" or IReturnKey.self_cast_receiver(base, type_names)) and evaluator is not None and ccf is not None:
                # (2026-12-16, LOG_impl I-157) 자기 캐스트 `I(address(this)).f()` 도 this.f() 와 같은 후보 — 해석기(Evaluation)와 같다
                out += [(g, None) for g in dispatch_overloads(evaluator, ccf, member)]
            elif bname in libs:
                out += [(g, None) for g in (libs[bname].functions.get(member) or {}).values()]
            elif bname is not None and evaluator is not None and is_base_name(bname, frame):
                # (2026-12-07 사용자 승인) `Base.f()` — Base 에서 시작하는 정적(비가상) 호출. 해석기(Evaluation 0-1b,
                #   `_is_qualifying_contract`)와 같은 규칙: Base 가 타깃 컨트랙트 자신·조상이면 Base 의 C3 선형화에서 시그니처별 첫 정의.
                #   예전엔 이 갈래가 없어 callee 가 읽는 칸(OZ ERC721Enumerable 의 `ERC721.balanceOf(owner)` → `_balances[owner]`)이
                #   입력 칸이 되지 않았다 — 해석은 본문을 따라가므로 IQDebug 에선 ⊤, baseline 에선 0 으로 어긋났다(입력 생성기 2 판 AST 완전성 검사가 찾음).
                L = evaluator.linearize(contract_cfgs[bname])
                out += [(fs_[0], None) for fs_ in evaluator._functions_named(L, member).values()]
            elif ccf is not None:
                # (2026-12-12, VERIFY_I-2026-12-12-67 결함 1 — LOG_impl I-68) using-for 범위 = 실행 중인 함수의 소속(Solidity: using 은
                #   선언된 컨트랙트·라이브러리 안에서만 유효, 해석기 `Evaluation._executing_contract_cfg` 와 같다). 라이브러리 본문이면 그
                #   라이브러리의 using — 예전엔 늘 타깃 컨트랙트의 using 을 봐서 SafeBEP20 안의 `address(token).functionCall(..)`
                #   (`using Address for address` 는 SafeBEP20 의 선언)을 따라가지 못해 footprint 가 끊겼다(Payment.approve 의
                #   `verifyCallResult` Yul 이 정적 판정에서 빠짐).
                scope = frame["lib"] if frame["lib"] is not None else ccf
                # (3 차 묶음 (가), 2026-12-24 — 결함 (가), LOG_impl 이어서 75·76·87) 해석기와 같은 규칙: 받는 쪽 식의 정적 타입 열쇠
                #   (Evaluation._using_type_key — 해석기 Evaluation 2523 행의 find_library_function(base_type, member) 와 같은 열쇠)로 그 타입의
                #   using 항목과 using * 만 본다. 예전엔 범위의 using 라이브러리를 타입과 상관없이 모두 훑고, 첫 파라미터 거르기는 받는 쪽이
                #   상태변수·파라미터 경로일 때만 해서 `(block.timestamp).add(x)` 를 EnumerableSet.add(UintSet storage, …) 로도 따라갔다
                #   (FraxBond_NFT.issueBond 의 칸 block.timestamp._inner._indexes[…]). 정적 타입을 모르면 예전 길(넓게)
                rkey = None
                if evaluator is not None:
                    _fn = frame.get("fn")
                    rkey = evaluator._using_type_key(evaluator._static_type_of(base, _scoped_env(_fn, frame.get("vis")) if _fn is not None else {}))
                if rkey is not None:
                    from Utils.TypeKey import same_type as _same_type
                    using = [l for _k, ls in (getattr(scope, "using_libraries", {}) or {}).items() if _same_type(_k, rkey) for l in ls]
                    using += list(getattr(scope, "using_all_libraries", []) or [])
                else:
                    using = [l for ls in (getattr(scope, "using_libraries", {}) or {}).values() for l in ls]
                    using += list(getattr(scope, "using_all_libraries", []) or [])
                    if frame["lib"] is not None:
                        using.append(frame["lib"])
                seen = set()
                rt = recv_type(base, frame)
                for l in using:
                    if id(l) in seen:
                        continue
                    seen.add(id(l))
                    for g in (l.functions.get(member) or {}).values():
                        # (2026-11-27) 수신자 타입을 알면 첫 파라미터 타입이 같은 것만 — 예전엔 `_tokenOwners.length()` 에
                        #   EnumerableSet.length(UintSet) 까지 따라가 `_tokenOwners._inner._values` 같은 없는 경로 슬롯이 생겼다
                        if rt is not None:
                            ps = list(getattr(g, "parameters", []) or [])
                            pt = getattr((getattr(g, "related_variables", {}) or {}).get(ps[0]), "typeInfo", None) if ps else None
                            if pt is not None and _type_sig(pt) != _type_sig(rt):
                                continue
                        out.append((g, base))
        return out

    def is_base_name(name, frame):
        """`name.f()` 의 name 이 정적 호출의 시작 컨트랙트인가 — 이름이 지역·파라미터가 아니고, 타깃 컨트랙트 자신이거나 그 조상
        (해석기 `_is_qualifying_contract` 와 같은 기준; 실행 중인 함수의 컨트랙트도 타깃의 조상이므로 타깃 조상으로 충분하다)."""
        if name not in contract_cfgs or ccf is None or name in frame["sub"] or name in frame["locs"]:
            return False
        stack, seen = [ccf], set()
        while stack:
            c = stack.pop()
            cn = getattr(c, "contract_name", None)
            if cn in seen:
                continue
            seen.add(cn)
            if cn == name:
                return True
            stack.extend((getattr(c, "parent_cfgs", None) or {}).values())
            stack.extend(contract_cfgs[p] for p in (getattr(c, "parent_contracts", None) or []) if p in contract_cfgs)
        return False

    def recv_type(base, frame):
        """using-for 수신자 식의 타입 — 타깃 진입 이름(상태변수·파라미터) 경로로 옮길 수 있을 때만. 모르면 None."""
        try:
            label = lab(base, frame)
        except _Untranslatable:
            return None
        r, accs = _parse_label(label)
        root = statevars.get(r) or param_objs.get(r)
        return _type_at(getattr(root, "typeInfo", None), accs) if root is not None else None

    def bind(callee, recv, args, named, frame, uroot=None):
        ps = list(getattr(callee, "parameters", []) or [])
        exprs = [None] * len(ps)
        off = 0
        if recv is not None and len(ps) == len(args) + len(named) + 1:
            exprs[0], off = recv, 1
        for i, a in enumerate(args):
            if off + i < len(exprs):
                exprs[off + i] = a
        for k, a in named.items():
            if k in ps:
                exprs[ps.index(k)] = a
        sub = {}
        for p, a in zip(ps, exprs):
            if a is None:
                sub[p] = (None, None)
                continue
            # (2026-12-03 사용자 승인) 복합 타입(struct·배열·mapping) 파라미터가 **호출 결과**(형변환 아님)에 묶이면 그 파라미터는 callee 의
            #   지역값이다 — 호출 결과는 저장 위치가 아니라 새 값이라, 그 위의 멤버·index 경로(`self._x`)는 입력 키가 될 수 없다. 예전엔
            #   호출식을 문자열로 옮겨 `price0Average.mul(amountIn)._x` 같은 키가 생겼다(UniswapPairOracle). 값 타입 파라미터(index 에
            #   쓰이는 `m[f(x)]`)는 그대로 — 그쪽은 값 방식 키 규칙(2026-11-27 결정 (가))이 다룬다.
            pcat = getattr(getattr((getattr(callee, "related_variables", {}) or {}).get(p), "typeInfo", None), "typeCategory", None)
            if pcat in ("struct", "array", "mapping") and _ap_is_call(a)                     and not (_ap_is_ident(a.function) and (_TYPE_WORD.fullmatch(str(a.function.identifier))
                                                           or a.function.identifier in type_names)):
                sub[p] = (None, None)
                continue
            try:
                lb = lab(a, frame)
            except _Untranslatable:
                sub[p] = (None, None)
                ur = uroot_of(a, frame) if pcat in ("struct", "array", "mapping") and getattr(
                    getattr((getattr(callee, "related_variables", {}) or {}).get(p), "typeInfo", None), "dataLocation", None) == "storage" else None
                if ur is not None:
                    # (2026-12-11 사용자 결정 (가), LOG_impl I-29) storage 참조 파라미터가 옮길 수 없는 위치(`_h(lists[c])`, c = callee 지역)에
                    #   묶여도 뿌리 상태변수는 기억한다 — 그 파라미터를 거친 접근은 옮길 수 없는 접근(I33·27-25 (다))으로 전체 칸을 남긴다.
                    #   예전엔 (None, None) 이라 callee 안에서 지역값으로 보여 칸도 I33 표시도 없었다(케이스가 말없이 full).
                    sub[p] = (None, "StateVar")
                    if uroot is not None:
                        uroot[p] = ur
                continue
            r = _ap_spine(a)[0]
            sub[p] = (lb, classify(r, frame) if (_ap_is_ident(r) or getattr(r, "typeName", None)) else None)
        for p, a in zip(ps, exprs):
            # (I-31) 감사 진단 — storage 참조 파라미터가 지역값으로 묶인 호출마다 (호출한 함수, 인자, 인자가 storage 참조인가).
            #   인자가 storage 참조가 아니면(지역 uint·호출 결과 값) 잘못 고른 호출 후보의 문맥이다(`i.add(1)` → EnumerableSet.add).
            if sub.get(p) is not None and sub[p][1] is None and _is_storage_composite(
                    getattr((getattr(callee, "related_variables", {}) or {}).get(p), "typeInfo", None)):
                bind_fail.setdefault((id(callee), p), []).append(
                    {"caller": getattr(frame.get("fn"), "function_name", None),
                     "arg": None if a is None else (_ap_label(a) if _ap_is_access(a) or _ap_is_ident(a) else str(a)),
                     "storage_arg": a is not None and arg_is_storage(a, frame)})
                if a is not None and bind_fail[(id(callee), p)][-1]["storage_arg"]:
                    bind_args.setdefault((id(callee), p), []).append((a, frame))
        return sub

    frames_by_key: dict = {}

    _callees_memo: dict = {}
    _reach_memo: dict = {}

    def fn_id(g):
        return id(getattr(g, "_live_origin", g))

    def callees_of(g):
        """g 의 본문과 modifier 가 부를 수 있는 함수들(넓게 잡는다)."""
        if id(g) not in _callees_memo:
            out = list(mods_of(g))
            for n in g.graph.nodes():
                for e in _ap_node_exprs(n):
                    for c in sub_exprs(e):
                        if _ap_is_call(c):
                            out += [h for h, _r in candidates(c, mini_frame(g)) if getattr(h, "graph", None) is not None]
            _callees_memo[id(g)] = out
        return _callees_memo[id(g)]

    def reach(g):
        """g 에서 닿는 함수들의 이름표."""
        if id(g) not in _reach_memo:
            seen, todo = {}, [g]
            while todo:
                for h in callees_of(todo.pop()):
                    if id(h) not in seen:
                        seen[id(h)] = h
                        todo.append(h)
            _reach_memo[id(g)] = {fn_id(h) for h in seen.values()}
        return _reach_memo[id(g)]

    # (2026-12-19, KNOWN_ISSUES I92) 부른 함수로 들어가는 깊이에 상한이 없다 — 해석과 같이(D-18) 지금 경로에 있는 함수를 다시 부르면 들어가지 않는다
    #   (해석은 그 호출을 요약하므로 본문을 읽지 않는다). 예전의 `depth > 6` 은 일곱째 단계부터 읽는 것을 표시 없이 버렸다.
    #   같은 문맥이라도 지나온 경로가 다르면 멈추는 곳이 다르다 — 지나온 함수 가운데 여기서 다시 닿을 수 있는 것을 열쇠에 더한다(재귀가 없으면 비어 있다).
    def enqueue(f, sub, lib, depth, subeq=None, ext=False, argt=None, pre=None, uroot=None, path=frozenset()):
        argt = {p: t for p, t in (argt or {}).items() if p not in written_names(f)}
        key = (id(f), tuple(sorted((k, v) for k, v in sub.items())), bool(ext),
               _json.dumps(argt, sort_keys=True) if argt else "", tuple(sorted((uroot or {}).items())))
        again = path & reach(f) if path else path
        if again:
            key += (again,)
        if key in visited:
            # 같은 문맥으로 이미 따라간 callee — 이 호출 지점의 "먼저 쓰인" 집합을 합친다(조건 기록은 끝에서 펼친다)
            if pre is not None and key in frames_by_key:
                frames_by_key[key]["pre"]["parents"].append(pre)
            return
        visited.add(key)
        locs = declared_locals(f) | {p for p, (lb, _c) in sub.items() if lb is None}
        ifc = {k: v for k, v in _interface_handles(f, interface_names).items() if k not in sub}
        fr = {"sub": sub, "locs": locs, "lib": lib, "strict": depth > 0, "ifc": ifc, "fn": f,
              "subeq": subeq if subeq is not None else {k: v[0] for k, v in sub.items()}, "ext": ext,
              "argt": argt, "pre": {"own": set(), "parents": [pre] if pre is not None else []},
              "path": path if getattr(f, "function_type", None) == "modifier" else path | {fn_id(f)},
              "uroot": dict(uroot or {})}         # (I-29) 옮길 수 없는 위치에 묶인 storage 파라미터 → (뿌리 상태변수, 앞부분이 동적 배열을 지남, 그 뒤 mapping)
        frames_by_key[key] = fr
        queue.append((f, fr, depth))

    # (2026-12-06 사용자 승인, B-27-12 (다)) 조건보다 **먼저 쓰였을 수 있는** 진입 이름 뿌리(상태변수·타깃 파라미터) — 그 이름을
    #   읽는 조건은 진입 값에 대한 조건이 아니다(Compound: accrueInterest 가 accrualBlockNumber 를 쓴 뒤 mintFresh 가
    #   `accrualBlockNumber != getBlockNumber()` 를 본다). 순서로 판정한다: 같은 함수에서 그 노드에 닿는 노드(루프면 자기 자신 포함)의
    #   쓰기 + 같은 노드의 앞 문장 + 그 문장들이 부르는 callee 의 쓰기(전이적) + modifier 의 쓰기 + 호출 쪽에서 그 callee 를 부르기
    #   전까지의 쓰기(호출 문맥마다 합집합). 뿌리 단위(`balances[a]` 를 쓰면 `balances[*]`)라 과대 근사다. 같은 문장 안에서 이 호출보다
    #   먼저 평가되는 다른 호출의 쓰기는 보지 않는다. 외부 호출(본문 없음)의 재진입 쓰기도 보지 않는다.
    from Interpreter.Semantics.SideEffects import purify_statement, purify_expr
    _eff_memo: dict = {}
    _anc_memo: dict = {}
    _stmt_idx_memo: dict = {}

    def mini_frame(g):
        return {"sub": {}, "locs": declared_locals(g), "lib": lib_of(g), "strict": True, "ifc": {}, "fn": g}

    def sub_exprs(e):
        if not isinstance(e, Expression):
            return
        yield e
        for c in _ap_children(e):
            yield from sub_exprs(c)

    stmt_exprs = IrWalk.statement_exprs

    def mods_of(f):
        out = []
        for name, _margs in (getattr(f, "modifier_invocations", None) or []):
            mod = ccf.get_function_cfg(name) if ccf is not None else None
            if mod is None and an is not None and ccf is not None:
                mod = an._find_in_ancestors(ccf, name)
            if mod is not None and getattr(mod, "function_type", None) == "modifier":
                out.append(mod)
        return out

    def is_state(g, nm):
        return nm in statevars and nm not in declared_locals(g) and nm not in (getattr(g, "parameters", None) or [])

    def local_root(g, nm, seen=()):
        """g 안의 이름 → 쓰기가 닿는 뿌리: 상태변수·g 의 파라미터는 그대로, 지역 storage 포인터는 묶이는 위치의 뿌리. 그 밖(값 지역변수)은 없음."""
        if nm in (getattr(g, "parameters", None) or []) or is_state(g, nm):
            return {nm}
        sts = [st for n in g.graph.nodes() for st in (getattr(n, "statements", None) or [])]
        if nm in seen or not any(getattr(st, "statement_type", None) == "variableDeclaration" and st.var_name == nm
                                 and _is_storage_composite(getattr(st, "type_obj", None)) for st in sts):
            return set()                        # 값 지역변수(memory 포함) — 쓰기가 진입 이름에 닿지 않는다
        out = set()
        for st in sts:
            t = getattr(st, "statement_type", None)
            if t == "variableDeclaration" and st.var_name == nm:
                rhs = getattr(st, "init_expr", None)
            elif t == "assignment" and getattr(st, "operator", "=") == "=" and _ap_is_ident(getattr(st, "left", None)) \
                    and str(st.left.identifier) == nm:
                rhs = st.right
            else:
                continue
            r = _ap_spine(rhs)[0] if rhs is not None and _ap_is_access(rhs) else rhs
            if r is not None and _ap_is_ident(r):
                out |= local_root(g, str(r.identifier), seen + (nm,))
        return out

    def _flat(effs):
        for x in effs:
            if getattr(x, "statement_type", None) == "guarded":
                yield from _flat(x.effects)
            else:
                yield x

    def write_roots(g, sts):
        out = set()
        for x in sts:
            t = getattr(x, "statement_type", None)
            if t == "assignment":
                roots = _lhs_roots(x.left)
            elif t == "unary" and x.operator in ("++", "--", "delete"):
                roots = _lhs_roots(x.operand)
            else:
                continue
            for r in roots:
                out |= local_root(g, str(r))
        return out

    def call_eff(g, c):
        """g 안의 호출 c 가 (전이적으로) 쓰는 g 의 이름 뿌리. callee 의 파라미터 쓰기는 참조 타입(struct·배열·mapping) 파라미터만 인자로 옮긴다."""
        args = list(getattr(c, "arguments", None) or [])
        named = dict(getattr(c, "named_arguments", None) or {})
        fr = mini_frame(g)
        try:
            cands = type_fit(candidates(c, fr), args, fr, named)
        except Exception:                       # noqa: BLE001 — callee 를 못 정하면 쓰기 없음(외부 호출과 같게)
            return set()
        out = set()
        for h, recv in cands:
            if getattr(h, "graph", None) is None:
                continue
            hp = list(getattr(h, "parameters", []) or [])
            exprs = [None] * len(hp)
            off = 0
            if recv is not None and len(hp) == len(args) + len(named) + 1:
                exprs[0], off = recv, 1
            for i, a in enumerate(args):
                if off + i < len(exprs):
                    exprs[off + i] = a
            for k, a in named.items():
                if k in hp:
                    exprs[hp.index(k)] = a
            hrv = getattr(h, "related_variables", {}) or {}
            for nm in eff(h):
                if nm in hp:
                    a = exprs[hp.index(nm)]
                    tcat = getattr(getattr(hrv.get(nm), "typeInfo", None), "typeCategory", None)
                    if a is None or tcat not in ("struct", "array", "mapping"):
                        continue
                    r = _ap_spine(a)[0] if _ap_is_access(a) else a
                    if _ap_is_ident(r):
                        out |= local_root(g, str(r.identifier))
                elif nm in statevars:
                    out.add(nm)
        return out

    def _typed_member_recv(b, g):
        """(2026-12-23, 검증 ① 조건 (3)) push·pop 받는 쪽이 interface·컨트랙트 타입이면 배열 쓰기가 아니라 그 타입의 함수다 — 이름이 아니라
        정적 타입으로(StartFlow._typed_recv·Evaluation 3-A 와 같은 규칙). g 가 없으면 상태변수 타입만으로."""
        if evaluator is None:
            return False
        return evaluator._static_interface_of(b, {**sv_types, **(_decl_env(g)[0] if g is not None else {})}) is not None

    def stmt_eff(g, st):
        sts = [st]
        try:
            sts += list(_flat(purify_statement(st)[0]))
        except ValueError:                      # 미지원 부수효과 — 해석 때 오류로 드러난다
            pass
        out = write_roots(g, sts)
        for e in stmt_exprs(st):
            for c in sub_exprs(e):
                if _ap_is_call(c):
                    out |= call_eff(g, c)
                    fn = IrWalk.callee_expr(c)
                    if _ap_is_member(fn) and fn.member in ("push", "pop") and not _typed_member_recv(_ap_member_base(fn), g):
                        # (2026-12-10) storage 배열의 push·pop 도 그 배열(길이·원소) 쓰기다 — 예전엔 호출로만 봐 빠졌다
                        for r in _lhs_roots(_ap_member_base(fn)):
                            out |= local_root(g, str(r))
        return out

    def node_eff(g, n, upto=None):
        """노드 n 의 문장 [:upto] 가 쓰는 뿌리. upto = None 이면 조건식까지 전부."""
        sts = list(getattr(n, "statements", None) or [])
        out = set()
        for st in (sts if upto is None else sts[:upto]):
            out |= stmt_eff(g, st)
        ce = getattr(n, "condition_expr", None)
        if upto is None and ce is not None:
            try:
                out |= write_roots(g, list(_flat(purify_expr(ce)[1])))
            except ValueError:
                pass
            for c in sub_exprs(ce):
                if _ap_is_call(c):
                    out |= call_eff(g, c)
        return out

    def eff(g):
        k = id(g)
        if k not in _eff_memo:
            _eff_memo[k] = set()                # 재귀 호출 가드
            out = set()
            for n in g.graph.nodes():
                out |= node_eff(g, n)
            for m in mods_of(g):
                out |= {x for x in eff(m) if x in statevars}
            _eff_memo[k] = out
        return _eff_memo[k]

    def before(g, n, upto):
        """g 의 노드 n(문장 upto 앞)에 닿기 전에 쓰였을 수 있는 g 의 이름 뿌리."""
        import networkx as _nx
        k = (id(g), id(n))
        if k not in _anc_memo:
            G = g.graph
            s = set()
            for u in _nx.ancestors(G, n):
                s |= node_eff(g, u)
            if any(_nx.has_path(G, v, n) for v in G.successors(n)):
                s |= node_eff(g, n)             # 루프 안 — 앞 반복의 자기 노드
            if getattr(g, "function_type", None) != "modifier":
                for m in mods_of(g):
                    s |= {x for x in eff(m) if x in statevars}
            _anc_memo[k] = s
        return _anc_memo[k] | node_eff(g, n, upto)

    def to_target(names, frame):
        out = set()
        for nm in names:
            if nm in frame["sub"]:
                lb = frame["sub"][nm][0]
                r = _parse_label(lb)[0] if lb else None
                if r:
                    out.add(r)
            elif nm in statevars and nm not in frame["locs"]:
                out.add(nm)
            if nm in (frame.get("uroot") or {}):
                out.add(frame["uroot"][nm][0])  # (I-29) 옮길 수 없는 위치에 묶인 storage 파라미터를 거친 쓰기 = 그 뿌리의 쓰기
        return out

    def stmt_index(n, e):
        k = id(n)
        if k not in _stmt_idx_memo:
            m = {}
            for i, st in enumerate(getattr(n, "statements", None) or []):
                for ex in stmt_exprs(st):
                    for x in sub_exprs(ex):
                        m.setdefault(id(x), i)
            _stmt_idx_memo[k] = m
        return _stmt_idx_memo[k].get(id(e), len(getattr(n, "statements", None) or []))

    def flatten_pre(pre, seen=None):
        seen = set() if seen is None else seen
        if id(pre) in seen:
            return set()
        seen.add(id(pre))
        out = set(pre_own(pre))
        for p in pre["parents"]:
            out |= flatten_pre(p, seen)
        return out

    def call_site_pre(e, frame):
        """호출 e 로 들어가는 callee 의 "먼저 쓰인" 노드 — 호출 쪽 것 + 이 호출 지점 전의 쓰기."""
        at = frame.get("_at")
        if at is None:
            return None
        g, n = at
        # (2026-12-10) 슬롯 도출의 동등 키 판정(eq_stale)도 쓰므로 조건 수집과 무관하게 만든다 — 계산은 쓰일 때(pre_own) 한 번만
        return {"own": None, "_lazy": (g, n, stmt_index(n, e), {"sub": frame["sub"], "locs": frame["locs"],
                                                                 "subeq": frame.get("subeq")}),
                "parents": [frame["pre"]]}

    def pre_own(pre):
        if pre.get("own") is None:
            g, n, i, fr = pre["_lazy"]
            try:
                pre["own"] = to_target(before(g, n, i), fr)
            except Exception:                   # noqa: BLE001 — 판정은 보조(조건 수집과 같은 처리)
                pre["own"] = set()
        return pre["own"]

    # ── (2026-12-10 사용자 승인, Tribe) 쓰기 **키** 채널 — before/pre 와 같은 순서 규칙으로 (뿌리, 키 라벨 | None) 을 나른다.
    #   키 라벨 = 그 함수 이름으로 적은 쓰기 경로(`numCheckpoints[delegatee]`) → 호출 문맥을 따라 타깃 진입 이름(동등 라벨)으로 옮긴다.
    #   못 옮기면 None(= 그 뿌리 어느 칸이든). push/pop/delete 통째·이름 쓰기도 None.
    _wl_memo: dict = {}
    _wl_anc_memo: dict = {}

    def _wl_targets(st):
        t = getattr(st, "statement_type", None)
        out = []
        if t == "assignment" and getattr(st, "left", None) is not None:
            out.append((st.left, True))
        elif t == "unary" and getattr(st, "operator", None) in ("++", "--", "delete") and getattr(st, "operand", None) is not None:
            out.append((st.operand, st.operator != "delete"))
        for e in stmt_exprs(st):
            for c in sub_exprs(e):
                fn = IrWalk.callee_expr(c) if _ap_is_call(c) else None
                if _ap_is_member(fn) and fn.member in ("push", "pop") and not _typed_member_recv(_ap_member_base(fn), None):
                    out.append((_ap_member_base(fn), False))
        return out

    def wl_stmt(g, st):
        out = set()
        fr = mini_frame(g)
        for x, keyed in _wl_targets(st):
            for r in _lhs_roots(x):
                for rr in local_root(g, str(r)):
                    lbl = None
                    if keyed and _ap_is_access(x):
                        try:
                            lbl = lab(x, fr)
                        except _Untranslatable:
                            lbl = None
                        if lbl is not None and label_root_name(lbl) != rr:
                            lbl = None
                    out.add((rr, lbl))
        for e in stmt_exprs(st):
            for c in sub_exprs(e):
                if _ap_is_call(c):
                    out |= wl_call(g, c)
        return out

    def wl_call(g, c):
        args = list(getattr(c, "arguments", None) or [])
        named = dict(getattr(c, "named_arguments", None) or {})
        fr = mini_frame(g)
        try:
            cands = type_fit(candidates(c, fr), args, fr, named)
        except Exception:                       # noqa: BLE001 — call_eff 와 같게
            return set()
        out = set()
        for h, recv in cands:
            if getattr(h, "graph", None) is None:
                continue
            hp = list(getattr(h, "parameters", []) or [])
            exprs = [None] * len(hp)
            off = 0
            if recv is not None and len(hp) == len(args) + len(named) + 1:
                exprs[0], off = recv, 1
            for i, a in enumerate(args):
                if off + i < len(exprs):
                    exprs[off + i] = a
            for k, a in named.items():
                if k in hp:
                    exprs[hp.index(k)] = a
            argl = {}
            for p, a in zip(hp, exprs):
                try:
                    argl[p] = lab(a, fr) if a is not None else None
                except _Untranslatable:
                    argl[p] = None
            hloc = declared_locals(h)
            for r, lbl in wl_eff(h):
                if r in hp:
                    a = exprs[hp.index(r)]
                    ra = _ap_spine(a)[0] if a is not None and _ap_is_access(a) else a
                    roots = local_root(g, str(ra.identifier)) if ra is not None and _ap_is_ident(ra) else set()
                elif r in statevars:
                    roots = {r}
                else:
                    continue
                nl = None
                if lbl is not None:
                    ids = _idents_in(lbl)
                    if not any(argl.get(nm) is None if nm in hp else nm in hloc for nm in ids):
                        nl = _rename_all(lbl, {nm: argl[nm] for nm in ids if nm in hp})
                for rr in roots:
                    out.add((rr, nl if nl is not None and label_root_name(nl) == rr else None))
        return out

    def wl_node(g, n, upto=None):
        sts = list(getattr(n, "statements", None) or [])
        out = set()
        for st in (sts if upto is None else sts[:upto]):
            out |= wl_stmt(g, st)
        ce = getattr(n, "condition_expr", None)
        if upto is None and ce is not None:
            for c in sub_exprs(ce):
                if _ap_is_call(c):
                    out |= wl_call(g, c)
        return out

    def wl_eff(g):
        k = id(g)
        if k not in _wl_memo:
            _wl_memo[k] = set()
            out = set()
            for n in g.graph.nodes():
                out |= wl_node(g, n)
            for m in mods_of(g):
                out |= {x for x in wl_eff(m) if x[0] in statevars}
            _wl_memo[k] = out
        return _wl_memo[k]

    def wl_before(g, n, upto):
        import networkx as _nx
        k = (id(g), id(n))
        if k not in _wl_anc_memo:
            G = g.graph
            s = set()
            for u in _nx.ancestors(G, n):
                s |= wl_node(g, u)
            if any(_nx.has_path(G, v, n) for v in G.successors(n)):
                s |= wl_node(g, n)
            if getattr(g, "function_type", None) != "modifier":
                for m in mods_of(g):
                    s |= {x for x in wl_eff(m) if x[0] in statevars}
            _wl_anc_memo[k] = s
        return _wl_anc_memo[k] | wl_node(g, n, upto)

    def wl_to_target(pairs, frame):
        """(뿌리, g 이름 키 라벨) → (타깃 뿌리, 진입 시점 동등 라벨 | None). 파라미터 = 호출 쪽 동등 라벨(subeq), 지역 = None."""
        out = set()
        sub, subeq, locs = frame["sub"], frame.get("subeq") or {}, frame["locs"]
        for r, lbl in pairs:
            for tr in to_target({r}, frame):
                nl = None
                if lbl is not None:
                    ids = _idents_in(lbl)
                    if not any(subeq.get(nm) is None if nm in sub else nm in locs for nm in ids):
                        nl = _rename_all(lbl, {nm: subeq[nm] for nm in ids if nm in sub})
                out.add((tr, nl if nl is not None and label_root_name(nl) == tr else None))
        return out

    def pre_own_labels(pre):
        if "own_labels" not in pre:
            lz = pre.get("_lazy")
            if lz is None:
                pre["own_labels"] = set()
            else:
                g, n, i, fr = lz
                try:
                    pre["own_labels"] = wl_to_target(wl_before(g, n, i), fr)
                except Exception:               # noqa: BLE001 — 못 정하면 그 뿌리의 키를 모른다
                    pre["own_labels"] = {(r, None) for r in pre_own(pre)}
        return pre["own_labels"]

    def flatten_pre_labels(pre, seen=None):
        seen = set() if seen is None else seen
        if pre is None or id(pre) in seen:
            return set()
        seen.add(id(pre))
        out = set(pre_own_labels(pre))
        for p in pre["parents"]:
            out |= flatten_pre_labels(p, seen)
        return out

    # (2026-12-06 사용자 승인, B-27-12 (가)) callee 조건 번역용 — 파라미터 → **호출 쪽 인자 트리**. 라벨(sub)로 옮기지 못하는 인자
    #   (호출 결과 `totalRewards.sub(totalClaimedRewards)`·식)만 담는다 — 라벨로 옮겨지는 인자는 지금처럼 ref 다. callee 안에서 다시
    #   대입되는 파라미터는 뺀다(대입 뒤의 조건에서는 호출 쪽 값이 아니다). 슬롯 도출에는 쓰지 않는다.
    _written_cache: dict = {}

    def written_names(f):
        if id(f) not in _written_cache:
            out = set()
            for n in f.graph.nodes():
                for st in _written(n):
                    t = getattr(st, "statement_type", None)
                    if t == "assignment":
                        out |= set(_lhs_roots(st.left))
                    elif t == "unary" and st.operator in ("++", "--", "delete"):
                        out |= set(_lhs_roots(st.operand))
            _written_cache[id(f)] = out
        return _written_cache[id(f)]

    def arg_trees(callee, recv, args, named, sub, frame):
        if conditions_out is None:
            return None
        ps = list(getattr(callee, "parameters", []) or [])
        exprs = [None] * len(ps)
        off = 0
        if recv is not None and len(ps) == len(args) + len(named) + 1:
            exprs[0], off = recv, 1
        for i, a in enumerate(args):
            if off + i < len(exprs):
                exprs[off + i] = a
        for k, a in named.items():
            if k in ps:
                exprs[ps.index(k)] = a
        out = {}
        for p, a in zip(ps, exprs):
            lb = sub.get(p, (None, None))[0]
            if a is None or (lb is not None and "(" not in lb):
                continue
            try:
                t = tree(a, frame)
            except Exception:                   # noqa: BLE001 — 번역은 보조
                continue
            if t.get("t") != "opaque":
                out[p] = t
        return out

    def bind_eq(callee, recv, args, named, frame):
        """(2026-12-02) bind 와 같은 대응의 진입 시점 동등 라벨(못 바꾸면 None)."""
        ps = list(getattr(callee, "parameters", []) or [])
        exprs = [None] * len(ps)
        off = 0
        if recv is not None and len(ps) == len(args) + len(named) + 1:
            exprs[0], off = recv, 1
        for i, a in enumerate(args):
            if off + i < len(exprs):
                exprs[off + i] = a
        for k, a in named.items():
            if k in ps:
                exprs[ps.index(k)] = a
        out = _EqMap()
        for pn, a in zip(ps, exprs):
            loops: list = []
            try:
                out[pn] = lab(a, {**frame, "_loops": loops}, True) if a is not None else None
            except _Untranslatable:
                out[pn] = None
            if out[pn] is not None and loops:
                out.loops[pn] = loops          # (2026-12-10, §2) 인자에 호출 쪽 반복 변수 — callee 접근의 동등 라벨로 넘긴다
            if a is not None:
                out.exprs[pn] = (a, {**frame})   # (2026-12-10, (나)) 구성 식 인자 투영용 — 인자 식과 호출 쪽 프레임
        return out

    def type_fit(cands, args, frame, named=None):
        """(2026-11-27) 오버로드 후보를 인자 정적 타입으로 거른다 — 인자 개수만 보면 `div_(uint, Exp)` 호출에
        `div_(Exp a, ..)` 까지 따라가 `compAccrued[x].mantissa` 같은 없는 경로 슬롯이 생겼다(Compound). 인자 타입을 모르면 그 자리는
        아무 타입이나 받는다. (2026-12-03 사용자 승인) 타입 이름은 표준 형태로 비교하고(Utils/TypeKey — 예전 문자열 비교는 `uint`/`uint256`·
        한정자 표기 차이로 후보가 전부 걸러졌다) 엔진의 암시적 변환 규칙을 쓰고, 다 걸러지면 따라가지 않는다(예전엔 원래 후보를 그대로 둬 `mul_(uint, Exp b)` 까지 따라가
        `borrowers[b].ratingMantissa.mantissa` 같은 없는 위치 키가 생겼다 — Controller)."""
        if len(cands) < 2 or evaluator is None:
            return cands
        # (2026-12-23 검증 — 결함 A 같은 뿌리) 인자 타입은 그 자리에서 보이는 선언 환경으로 — 예전엔 related_variables 만 봐 지역 인자의
        #   타입을 몰라 "아무 타입이나" 로 후보를 넓게 남겼다(해석기 디스패치는 하나). StartFlow 는 보이는 지역(vis)을 넘기고, 범위를 모르는
        #   옛 스캔은 이름만으로 모은 선언(이름이 같고 타입이 다른 지역은 빠져 예전처럼 모름)
        _fn = frame.get("fn")
        env = (_scoped_env(_fn, frame.get("vis")) if _fn is not None else {})
        def tn(t):
            try:
                return evaluator._type_name(t)
            except Exception:                   # noqa: BLE001
                return None
        at = []
        for a in args:
            try:
                at.append(tn(evaluator._static_type_of(a, env)))
            except Exception:                   # noqa: BLE001
                at.append(None)
        nt = {}
        for k, a in (named or {}).items():          # (2026-12-19) 이름 붙인 인자도 타입으로 거른다 — 예전엔 같은 이름의 함수 모두에 들어갔다
            try:
                nt[k] = tn(evaluator._static_type_of(a, env))
            except Exception:                   # noqa: BLE001
                nt[k] = None

        def fits(g, recv):
            ps = list(getattr(g, "parameters", []) or [])
            if recv is not None and len(ps) == len(args) + len(nt) + 1:
                ps = ps[1:]
            if nt:
                rvn = getattr(g, "related_variables", {}) or {}
                return set(nt) == set(ps) and all(evaluator._implicitly_convertible(nt[p], tn(getattr(rvn.get(p), "typeInfo", None))) for p in ps)
            rv = getattr(g, "related_variables", {}) or {}
            pt = [tn(getattr(rv.get(p), "typeInfo", None)) for p in ps]
            # 엔진의 overload 선택과 같은 규칙(같은 계열의 확장·표준 형태 — Evaluation._implicitly_convertible)
            return len(pt) == len(at) and all(evaluator._implicitly_convertible(a, t) for a, t in zip(at, pt))
        return [(g, r) for g, r in cands if fits(g, r)]

    def pointer_variants(frame, exprs):
        """(2026-12-04, D1) 인자로 넘기는 지역 storage 포인터(`h(c)`, `c.f()`)마다 묶일 수 있는 위치 하나씩 고른 프레임들 — 위치가 여럿이면
        그 조합마다 callee 를 따로 따라간다(포인터가 그 위치일 때의 callee 접근)."""
        ptrb = frame.get("ptrb") or {}
        ptru = frame.get("ptru") or {}
        names = sorted({str(a.identifier) for a in exprs if a is not None and _ap_is_ident(a)
                        and (a.identifier in ptrb or a.identifier in ptru)})
        variants = [frame]
        for nm in names:
            nxt = []
            for v in variants:
                ur0 = {k: x for k, x in (v.get("uroot") or {}).items() if k != nm}
                nxt += [{**v, "sub": {**v["sub"], nm: b}, "uroot": ur0} for b in ptrb.get(nm, ())]
                # (I-35 G2) 옮길 수 없는 위치 묶음 — 파라미터의 (None, "StateVar") + uroot 와 같은 꼴(bind 27-26)
                nxt += [{**v, "sub": {**v["sub"], nm: (None, "StateVar")}, "uroot": {**ur0, nm: u}} for u in ptru.get(nm, ())]
            variants = nxt
        return variants

    def follow_call(e, frame):
        args = list(getattr(e, "arguments", None) or [])
        named = dict(getattr(e, "named_arguments", None) or {})
        fnx = IrWalk.callee_expr(e)
        is_this = _ap_is_member(fnx) and (getattr(_ap_member_base(fnx), "identifier", None) == "this"
                                          or IReturnKey.self_cast_receiver(_ap_member_base(fnx), type_names))   # (I-157) 자기 캐스트도 this 프레임
        recv_e = _ap_member_base(fnx) if _ap_is_member(fnx) else None
        pre = call_site_pre(e, frame)
        for callee, recv in type_fit(candidates(e, frame), args, frame, named):
            if getattr(callee, "graph", None) is None or fn_id(callee) in frame["path"]:     # 재귀 — 해석이 본문에 들어가지 않는다
                continue
            for fr in pointer_variants(frame, args + list(named.values()) + [recv_e]):
                ur = {}
                sub = bind(callee, recv, args, named, fr, ur)
                enqueue(callee, sub, lib_of(callee), frame_depth[0] + 1,
                        subeq=bind_eq(callee, recv, args, named, fr), ext=bool(frame.get("ext")) or is_this,
                        argt=arg_trees(callee, recv, args, named, sub, fr), pre=pre, uroot=ur, path=frame["path"])

    def modifiers_of(f, frame, depth):
        for name, margs in (getattr(f, "modifier_invocations", None) or []):
            mod = ccf.get_function_cfg(name) if ccf is not None else None
            if mod is None and an is not None and ccf is not None:
                mod = an._find_in_ancestors(ccf, name)
            if mod is None or getattr(mod, "function_type", None) != "modifier":
                continue
            frame["_at"] = (f, f.get_entry_node())      # 인자는 함수에 들어올 때 계산된다 — 그 전에 쓴 것은 없다
            for a in margs or []:
                scan(a, frame)
            ur = {}
            sub = bind(mod, None, list(margs or []), {}, frame, ur)
            enqueue(mod, sub, None, depth + 1, uroot=ur,
                    subeq=bind_eq(mod, None, list(margs or []), {}, frame), ext=bool(frame.get("ext")),
                    argt=arg_trees(mod, None, list(margs or []), {}, sub, frame),
                    path=frame["path"], pre={"own": set(), "parents": [frame["pre"]]})   # modifier = 함수 진입 시점(호출 쪽 것만)

    # (2026-11-27) 함수 실행 중 값이 바뀌는 진입 이름 — 그 이름을 index 로 쓰는 변수 방식 슬롯은 진입 값과 접근 시점 값이 다를 수 있다
    from Interpreter.Semantics.Update import _lhs_roots

    def _written(n):
        """노드가 바꾸는 자리들 — 문장 자체 + (2026-11-30) 식 안의 부수효과(`nonces[o]++`, `(x = e)`, 조건식 안 포함)."""
        from Interpreter.Semantics.SideEffects import purify_statement, purify_expr
        def flat(effs):
            for x in effs:
                if getattr(x, "statement_type", None) == "guarded":   # 조건부 효과
                    yield from flat(x.effects)
                else:
                    yield x
        sts = list(getattr(n, "statements", []) or [])
        for st in list(sts):
            try:
                sts.extend(flat(purify_statement(st)[0]))
            except ValueError:                  # 미지원 부수효과 — 해석 때 오류로 드러난다
                pass
        if getattr(n, "condition_expr", None) is not None:
            try:
                sts.extend(flat(purify_expr(n.condition_expr)[1]))
            except ValueError:
                pass
        return sts

    # (2026-12-01, D1 경계값 분석) 조건식 수집 — 타깃·modifier·내부 callee 의 조건 노드를 원자 비교로 쪼개 **타깃 진입 이름**으로 번역한다.
    #   입력 생성기가 슬롯 값의 중심을 정하는 재료다(엔진 해석에는 쓰지 않는다). `&&` 는 쪼개고, `||`·번역 불가(지역변수 등)는 unresolved.
    _CMP = {"==", "!=", "<", "<=", ">", ">="}
    order = [0]

    sflow_box = [None, None]                    # (v23) 조건 옮기기가 쓰는 StartFlow — 순회 전에 채운다
    label_ir_box: dict = {}                     # (v23, 2026-12-23) 칸 라벨 → 열쇠를 이루는 IReturn 칸 이름들(StartFlow 출처 표)
    target_frame_box = [None]                   # 대상 함수의 틀(진입 이름 번역)

    def _v23_cond(n, f, ce):
        """(v23, DECISIONS 55 "조건 모으기도 Γ 로 시작 식에 옮긴다", 설계 8 절 4) 조건식 ce 의 값을 그 노드의 Γ 로 시작 식 하나로 옮긴다.
        그 함수의 문맥 가운데 그 노드에 닿은 모든 문맥이 같은 글 하나(★·지역·모르는 열쇠 없음)를 내면 그 식을 돌려준다. 아니면 None(옛 번역).
        (2026-12-26, LOG_impl 이어서 196·197 검증 승인) 돌려주는 것 = (식, {잎 식별자 → 칸 키}). 조회 결과 자리표시(SITE_TOK 쌍 — 이름 있는 자리·
        없는 자리 모두)를 칸 키 글로 바꿔 다시 읽지 않는다: 자리표시마다 내부 식별자 잎(`<앞 글><i>`, 앞 글 = cond_site_prefix)으로 바꿔 파싱하고, collect_conditions 가
        그 잎을 site_names 의 칸 키로 옮긴다(lab 의 이름 갈래 — 라벨이 칸 키와 글자까지 같다). 예전엔 untok 한 글을 parse_expression_text 로 읽어
        `…#k` 칸 키(설계 2.3-3)에서 구문 오류가 났고, 부르는 자리가 그 예외를 삼켜 그 노드의 조건이 통째로 빠졌다(w24 sweep 40 함수 44 원자)."""
        if not _V23_SLOTS or sflow_box[0] is None or __import__("os").environ.get("IQDEBUG_V23_COND", "1") == "0":
            return None                         # IQDEBUG_V23_COND=0 = 옛 번역(견주기용)
        from Analyzer import StartFlow as _SF
        from Analyzer.StartNames import STAR as _STAR, TOP as _TOP
        names = _SF.site_names(sflow_box[1])
        txts: dict = {}                         # untok 한 글 → 그 글을 낸 자리표시 글들
        for c in _SF.contexts(sflow_box[1]):
            if c.fn is not f or id(n) not in c.node_in:
                continue
            c.cur_node = n
            c.cur_sh = next((c.at_sh[k] for k in c.at_sh if k[0] == id(n)), c.sh_out.get(id(n), ()))
            v = sflow_box[0].val(ce, c, c.node_in[id(n)], record=False)
            if v is _TOP or not isinstance(v, frozenset) or len(v) != 1:
                return None
            raw = next(iter(v))
            x = _SF.untok(raw, names)           # (이어서 187) 조회 결과 자리표시 → 칸 키 — 아래 검사와 '같은 글 하나' 판정은 예전처럼 이 글로 한다
            if x == _STAR or _SF.LOCAL in x or _SF.SHADOW in x or _SF.LOOPK in x or "[?]" in x:
                return None
            txts.setdefault(x, set()).add(raw)
        if len(txts) != 1 or an is None:
            return None
        raw = min(next(iter(txts.values())))    # 같은 글로 풀리는 자리표시 글이 둘 이상이면 정해진 하나(잎이 같은 칸 키로 옮겨지므로 결과가 같다)
        toks = sorted(set(_SF._TOK_RE.findall(raw)))
        miss = [t for t in toks if t not in names]
        if miss:
            raise CondSiteError("조건 글의 조회 자리표시 %d 개가 site_names 에 없다" % len(miss))
        if toks and (cond_site_prefix in raw or cond_site_prefix in (func_src or "")):
            # 앞 글은 불러온 소스 전체에 없게 정하므로(_cond_site_prefix) 닿지 않아야 한다 — 닿으면 앞 글을 정할 때 소스 글을 다 보지 못한 것(명시 오류)
            raise CondSiteError("조건 잎 식별자 앞 글 %r 이 조건 글이나 대상 함수 소스에 이미 있다" % cond_site_prefix)
        idmap, src = {}, raw
        for i, t in enumerate(toks):
            ident = "%s%d" % (cond_site_prefix, i)
            idmap[ident] = names[t]
            src = src.replace(t, ident)
        return an.parse_expression_text(src), idmap

    def collect_conditions(n, frame, depth, f):
        ce = getattr(n, "condition_expr", None)
        kind = getattr(n, "condition_node_type", None)
        if ce is None or kind is None or not getattr(n, "condition_node", False):
            return
        _g = _v23_cond(n, f, ce)
        _gmap: dict = {}
        if _g is not None:
            _g, _gmap = _g
            cond_leaf_seen.update(_gmap)        # (이어서 197) 출구 불변식이 찾을 잎 이름
        if _g is not None and target_frame_box[0] is not None:
            # Γ 로 옮긴 조건 — 진입 이름 식이라 대상 함수의 틀로 번역하고, "먼저 쓰임" 은 없다(쓰기는 이미 시작 식에 들어갔다)
            ce, frame = _g, target_frame_box[0]
            if _gmap:
                # (이어서 197) 조회 자리표시 잎 → 칸 키. lab 의 이름 갈래가 sub 의 라벨을 그대로 돌려준다(sub 를 더하는 꼴은 위 `{**frame, "sub": …}` 와 같음)
                if any(k in frame["sub"] or k in frame["locs"] for k in _gmap):
                    raise CondSiteError("조건 잎 식별자가 대상 틀의 이름과 겹친다")   # 앞 글이 소스에 없으므로 닿지 않아야 한다(명시 오류)
                frame = {**frame, "sub": {**frame["sub"], **{k: (v, "IReturn") for k, v in _gmap.items()}}}
        base = {"kind": kind, "fn": getattr(f, "function_name", None),
                "modifier": getattr(f, "function_type", None) == "modifier", "depth": depth,
                "line": getattr(n, "src_line", None), "order": order[0]}
        order[0] += 1
        if _g is not None and target_frame_box[0] is not None:
            base["_wb"] = (frame["pre"], set())
            base["gamma"] = str(_g)                 # (v23) Γ 로 옮긴 조건식 글 — 생성기·검증이 본다
        else:
            base["_wb"] = (frame["pre"], to_target(before(f, n, len(getattr(n, "statements", None) or [])), frame))
        if kind in ("if", "else if", "else_if"):
            # 갈래가 합류 전에 revert 로 가는가 — 입력 생성기는 revert 하지 않는 갈래를 고른다.
            # (2026-12-05, d1-c.7) `*_reverts` = 그 갈래의 **모든** 길이 합류 전에 revert(반드시). `*_may_revert` = 어떤 길이 revert(할 수도).
            #   예전엔 할 수도 = 반드시로 써서 `if (x > 0) { if (y == 0) revert(); z = 1; }` 의 바깥 참 갈래 전체를 피했다(본문을 건너뛰는 입력).
            #   합류점·함수 출구·return 출구에 닿거나 탐색 상한(64 노드)을 넘으면 그 길은 revert 가 아니다(반드시 판정에서는 보수적으로 아니다).
            G, err = f.graph, f.get_error_exit_node()
            normal_ends = {x for x in (f.get_exit_node(), f.get_return_exit_node()) if x is not None}
            for want, name in ((True, "true"), (False, "false")):
                start = [v for v in G.successors(n) if (G.get_edge_data(n, v) or {}).get("condition") is want]
                seen, stack, hit, escape = set(), list(start), False, not start
                while stack:
                    u = stack.pop()
                    if u in seen:
                        continue
                    seen.add(u)
                    if u is err:
                        hit = True
                        continue
                    if u in normal_ends or getattr(u, "join_point_node", False) or len(seen) > 64:
                        escape = True
                        continue
                    succ = list(G.successors(u))
                    if not succ:
                        escape = True
                    stack.extend(succ)
                base[name + "_reverts"] = hit and not escape
                base[name + "_may_revert"] = hit

        def side(e):
            try:
                return lab(e, frame)
            except _Untranslatable:
                return None

        def atoms(e, neg=False):
            op = getattr(e, "operator", None)
            l, r = getattr(e, "left", None), getattr(e, "right", None)
            if op == "!" and getattr(e, "expression", None) is not None and l is None and r is None:
                yield from atoms(e.expression, not neg)
                return
            if op == "!" and r is not None and l is None:
                yield from atoms(r, not neg)
                return
            if getattr(e, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext") and                     len(getattr(e, "elements", None) or []) == 1:
                yield from atoms(e.elements[0], neg)
                return
            if op == "&&" and not neg and l is not None and r is not None:
                yield from atoms(l)
                yield from atoms(r)
                return
            if op in _CMP and l is not None and r is not None:
                a, b = side(l), side(r)
                yield {"op": op, "left": a, "right": b, "neg": neg, "text": str(e),
                       "resolved": a is not None and b is not None}
                return
            a = side(e)
            yield {"op": "bool", "left": a, "right": None, "neg": neg, "text": str(e), "resolved": a is not None
                   and op not in ("||", "&&")}

        try:
            base["expr"] = tree(ce, frame)
        except Exception:                       # noqa: BLE001  번역은 보조 — 모르면 통째로 opaque
            base["expr"] = {"t": "opaque", "text": str(ce)}
        outs = [{**base, **at} for at in atoms(ce)]     # (이어서 197) 다 만든 뒤 한 번에 — 도중 예외면 이 노드의 원자를 반쯤 남기지 않는다
        if _gmap:
            # (이어서 197) 기록 전체(gamma·text·expr 나무·라벨 … 앞으로 늘 필드 포함)의 잎 식별자 → 칸 키 글(`_wb` 객체 튜플은 그대로).
            #   되돌린 뒤 기록 전체 json 에 잎 이름이 남으면 명시 오류. 출구 불변식은 따로 이 실행에서 쓴 잎 이름(cond_leaf_seen)을 찾는다
            _pairs = [_cond_unleaf(o, _gmap, cond_site_re) for o in outs]
            if any(left_ for _o, left_ in _pairs):
                raise CondSiteError("조건 기록에 잎 식별자가 남았다")
            outs = [o_ for o_, _l in _pairs]
        conditions_out.extend(outs)

    # (2026-12-05, d1-c.7 2 단계 — DECISIONS B-27-10) 조건식 전체를 **타깃 진입 이름** 트리로 — 입력 생성기의 z3 계획기 재료.
    #   잎 = ref(진입 이름 라벨: 파라미터·상태변수 경로·전역·상수 이름) · lit(리터럴) · opaque(지역변수·호출·모르는 모양 — 번역 안 함).
    #   ref 라벨이 슬롯·상수·전역 중 무엇인지는 생성기가 판단한다(여기서는 이름만 옮긴다).
    _TREE_BIN = _CMP | {"&&", "||", "+", "-", "*", "/", "%", "**"}

    def tree(e, frame, env=None, depth=0):
        """env = (2026-12-06) 펼친 callee 본문 안: 파라미터·지역변수 이름 → 호출 쪽 트리. 그 안의 다른 이름·경로는 opaque."""
        if not isinstance(e, Expression):
            return {"t": "lit", "v": str(e)}
        if getattr(e, "context", None) in ("TupleExpressionContext", "ParenthesizedExpContext"):
            els = getattr(e, "elements", None) or []
            return tree(els[0], frame, env, depth) if len(els) == 1 else {"t": "opaque", "text": str(e)}
        if env is not None and not _ap_is_call(e) and (_ap_is_ident(e) or _ap_is_index(e) or _ap_is_member(e)):
            nm = str(e.identifier) if _ap_is_ident(e) else None
            if nm in env:
                return env[nm]
            lb = body_path(e, frame, env, depth)
            return {"t": "ref", "label": lb} if lb is not None and "(" not in lb else {"t": "opaque", "text": str(e)}
        if env is None and _ap_is_ident(e) and str(e.identifier) in (frame.get("argt") or {}):
            return frame["argt"][str(e.identifier)]
        if not _ap_is_call(e) and (_ap_is_ident(e) or _ap_is_index(e) or _ap_is_member(e)):
            try:
                lb = lab(e, frame)
            except _Untranslatable:
                return {"t": "opaque", "text": str(e)}
            if "(" in lb:
                return {"t": "opaque", "text": lb}       # 경로 안에 호출 — 진입 시점 칸이 아니다
            return {"t": "ref", "label": lb}
        if _ap_is_call(e):
            # (2026-12-06) 호출식은 operator 가 '()' 라 연산자 판정보다 먼저 — 예전엔 부수효과 갈래로 빠져 형변환 호출(`uint256(x)`)도
            #   번역되지 않았다
            fn, args = IrWalk.callee_expr(e), list(getattr(e, "arguments", None) or [])
            nm = str(fn.identifier) if _ap_is_ident(fn) else None
            if nm is not None and len(args) == 1 and not getattr(e, "named_arguments", None) and \
                    (_TYPE_WORD.fullmatch(nm) or nm in type_names):
                return {"t": "cast", "type": nm, "a": tree(args[0], frame, env, depth)}
            g = inline_call(e, frame, env, depth)
            return g if g is not None else {"t": "opaque", "text": str(e)}
        op = getattr(e, "operator", None)
        l, r = getattr(e, "left", None), getattr(e, "right", None)
        inner = getattr(e, "expression", None)
        if op in ("!", "-") and l is None and (r is not None or inner is not None) and \
                getattr(e, "typeName", None) is None:
            a = tree(r if r is not None else inner, frame, env, depth)
            return {"t": "not" if op == "!" else "neg", "a": a}
        if op is not None and l is not None and r is not None:
            if op not in _TREE_BIN:
                return {"t": "opaque", "text": str(e)}
            return {"t": "bin", "op": op, "l": tree(l, frame, env, depth), "r": tree(r, frame, env, depth)}
        if op is not None:
            return {"t": "opaque", "text": str(e)}      # ++·--·delete·대입 등 부수효과
        if getattr(e, "literal", None) is not None:
            return {"t": "lit", "v": str(e.literal)}
        if getattr(e, "typeName", None) is not None and inner is not None:
            return {"t": "cast", "type": str(e.typeName), "a": tree(inner, frame, env, depth)}
        return {"t": "opaque", "text": str(e)}

    # (2026-12-06 사용자 승인, B-27-12 (나)) 펼친 본문 안의 이름·경로 → 진입 이름 라벨. 파라미터는 호출 쪽 트리(ref 일 때만 경로의
    #   뿌리·index 로 쓴다), 상태변수(상수 포함)는 callee 가 컨트랙트 함수일 때만(라이브러리는 상태변수가 없다), `msg`/`block`/`tx` 전역은
    #   `this.f()` 를 거친 문맥이 아닐 때만(eq_call 과 같은 규칙). 그 밖은 None(= opaque).
    _ALL_SV = set(_all_state_vars(ccf, contract_cfgs))

    def body_path(e, frame, env, depth):
        g = frame.get("fn")

        def label_of(t, lit_ok=True):
            while t.get("t") == "guard" and not t.get("conds"):
                t = t["v"]                      # require 없는 펼친 호출(`_msgSender()`) = 그 값. require 가 있으면 곁조건을 잃으므로 안 푼다
            if t.get("t") == "ref":
                return t["label"]
            return t["v"] if lit_ok and t.get("t") == "lit" else None

        if _ap_is_ident(e):
            nm = str(e.identifier)
            if nm in env:
                return label_of(env[nm], lit_ok=False)
            if nm in _ALL_SV and lib_of(g) is None and nm not in declared_locals(g) \
                    and nm not in (getattr(g, "parameters", None) or []):
                return nm
            return None
        if _ap_is_member(e):
            b = _ap_member_base(e)
            bn = str(b.identifier) if _ap_is_ident(b) else None
            if bn in ("msg", "block", "tx") and bn not in env:
                return None if frame.get("ext") else f"{bn}.{e.member}"
            bl = body_path(b, frame, env, depth)
            return f"{bl}.{e.member}" if bl is not None else None
        if _ap_is_index(e):
            bl = body_path(e.base, frame, env, depth)
            if bl is None:
                return None
            il = label_of(tree(e.index, frame, env, depth))
            return f"{bl}[{il}]" if il is not None else None
        return None

    # (2026-12-06 사용자 승인 — 본문 펼치기) 내부·라이브러리 호출을 **엔진이 고르는 callee 의 본문**으로 펼친다. 이름(`sub`)으로 뜻을
    #   짐작하지 않는다. callee 후보가 하나(오버로드는 인자 타입으로 거른 뒤)이고 modifier 가 없고, 본문이 갈래 없는 직선 —
    #   지역변수 선언·지역변수 재대입·require/assert·마지막 return — 일 때만:
    #   {"t": "guard", "fn", "conds": [require/assert 조건 트리 — 참이어야 callee 가 revert 하지 않는다], "v": return 식 트리}.
    #   파라미터 = 호출 쪽 인자 트리(using-for 수신자 = 첫 파라미터). 본문 안 상태변수·경로·그 밖의 이름은 opaque(진입 값이 아닐 수 있다).
    #   중첩 펼치기는 깊이 4 까지(`sub(a, b)` → `sub(a, b, msg)`).
    def inline_call(e, frame, env, depth):
        if depth >= 4 or getattr(e, "named_arguments", None):
            return None
        args = list(getattr(e, "arguments", None) or [])
        try:
            cands = [(g, r) for g, r in type_fit(candidates(e, frame), args, frame) if IrWalk.has_body(g)]
        except Exception:                       # noqa: BLE001 — callee 를 못 정하면 펼치지 않는다
            return None
        if len(cands) != 1:
            return None
        g, recv = cands[0]
        if getattr(g, "modifier_invocations", None):
            return None
        ps = list(getattr(g, "parameters", []) or [])
        exprs = ([recv] if recv is not None and len(ps) == len(args) + 1 else []) + args
        if len(exprs) != len(ps):
            return None
        benv = {p: tree(a, frame, env, depth) for p, a in zip(ps, exprs)}
        bframe = {**frame, "lib": lib_of(g), "fn": g}
        G, err = g.graph, g.get_error_exit_node()
        ends = {x for x in (g.get_exit_node(), g.get_return_exit_node()) if x is not None}
        n, conds, steps = g.get_entry_node(), [], 0
        while n is not None and steps < 64:
            steps += 1
            for st in getattr(n, "statements", None) or []:
                t = getattr(st, "statement_type", None)
                if t == "variableDeclaration" and getattr(st, "init_expr", None) is not None:
                    benv[st.var_name] = tree(st.init_expr, bframe, benv, depth + 1)
                elif t == "assignment" and getattr(st, "operator", "=") == "=" and _ap_is_ident(getattr(st, "left", None)) \
                        and str(st.left.identifier) in benv and str(st.left.identifier) not in ps:
                    benv[str(st.left.identifier)] = tree(st.right, bframe, benv, depth + 1)
                elif t == "return" and getattr(st, "return_expr", None) is not None:
                    return {"t": "guard", "fn": getattr(g, "function_name", None), "conds": conds,
                            "v": tree(st.return_expr, bframe, benv, depth + 1)}
                else:
                    return None                 # 그 밖의 문장(상태 쓰기·emit·지역 선언만 등) — 펼치지 않는다
            succ = list(G.successors(n))
            if getattr(n, "condition_node", False):
                if getattr(n, "condition_node_type", None) not in ("require", "assert"):
                    return None                 # 갈래·루프
                conds.append(tree(n.condition_expr, bframe, benv, depth + 1))
                succ = [v for v in succ if (G.get_edge_data(n, v) or {}).get("condition") is True]
            else:
                succ = [v for v in succ if v is not err]
            if len(succ) != 1 or succ[0] in ends:
                return None                     # return 없이 끝나는 본문·여러 갈래
            n = succ[0]
        return None

    # ── (v23, 2026-12-22 사용자 결정 — evaluation/SLOT_START_NAME_DESIGN.md) 이름 맥락 Γ — 문장마다 시작 식 모음을 흘린다(Analyzer/StartFlow).
    #   부르는 함수(후보·modifier·타입)는 칸 도출의 것을 그대로 넘긴다 — 해석기와 같은 규칙.
    from Analyzer.StartFlow import StartFlow as _StartFlow

    def _sf_value_type(t):
        """(검증 58·59 절) 값 타입인가 — elementary(string·bytes 제외)·enum·contract·interface·function. 모르면 거짓."""
        cat = getattr(t, "typeCategory", None)
        if cat == "elementary":
            return str(getattr(t, "elementaryTypeName", None) or "") not in ("", "string", "bytes")
        return cat in ("enum", "contract", "interface", "function")

    def _sf_type_ref(t):
        cat, loc = getattr(t, "typeCategory", None), getattr(t, "dataLocation", None)
        if cat in ("struct", "array", "mapping") and loc == "storage":
            return "storage"
        if cat in ("struct", "array") and loc not in ("storage", "calldata") \
                and getattr(t, "elementaryTypeName", None) not in ("string", "bytes"):
            return "memory"
        return None

    def _sf_zero(t):
        if t is None:
            return None
        cat = getattr(t, "typeCategory", None)
        en = str(getattr(t, "elementaryTypeName", None) or "")
        if cat not in (None, "elementary") or not en:
            return "0" if cat == "enum" else None
        if en == "bool":
            return "false"
        if en.startswith("address"):
            return "address(0)"
        if _re.fullmatch(r"u?int\d*", en):
            return "0"
        if _re.fullmatch(r"bytes\d+", en):
            return f"{en}(0)"
        return None

    def _sf_has_mapping(t, depth=0):
        """(A1) 타입 안(struct 멤버·배열 원소)에 mapping 이 있는가."""
        if t is None or depth > 6:
            return False
        cat = getattr(t, "typeCategory", None)
        if cat == "mapping":
            return True
        if cat == "struct":
            ms = getattr(getattr(t, "structDef", None), "members", None)
            return isinstance(ms, dict) and any(_sf_has_mapping(mt, depth + 1) for mt in ms.values())
        if cat == "array":
            return _sf_has_mapping(getattr(t, "arrayBaseType", None), depth + 1)
        return False

    def _sf_delete_plan(t, depth=0):
        """(A1, 설계 2 절 10) `delete x` 가 Γ 에 쓸 것 — [(꼬리, 값 글 | None=★)] 차례대로. 꼬리는 Γ 경로 조각(("m", 멤버)·("k", index 글))."""
        if t is None or depth > 6:
            return [((), None)]
        cat = getattr(t, "typeCategory", None)
        if cat == "struct":
            sd = getattr(t, "structDef", None)
            ms = getattr(sd, "members", None)
            if not isinstance(ms, dict):
                return [((), None)]
            out = []
            for m, mt in ms.items():
                if getattr(mt, "typeCategory", None) == "mapping":
                    continue                    # delete 는 struct 안의 mapping 을 지우지 않는다 — 시작 값 그대로
                out += [((("m", m),) + s, v) for s, v in _sf_delete_plan(mt, depth + 1)]
            return out
        if cat == "array":
            if getattr(t, "isDynamicArray", False):
                return [((), None), ((("m", "length"),), "0")]     # 길이 0, 원소는 길이 밖(이름 없음)
            try:
                n = int(str(getattr(t, "arrayLength", None)))
            except ValueError:
                n = None
            base = getattr(t, "arrayBaseType", None)
            if n is None or n > 32:
                # 원소마다 쓸 수 없다(길이를 정수로 못 읽음 — 상수 이름 길이는 visitor 가 상수 표로 이미 정수로 푼다 — 또는 33 개 이상) — 통째 ★.
                #   원소 안 mapping 의 시작 값까지 이름 없음이 되지만 건전하다(검증 69 절 2 — 예전 판은 mapping 이 있으면 아무것도 쓰지 않아
                #   지운 값 멤버가 시작 값으로 남았다)
                return [((), None)]
            # 먼저 통째로 ★(시작 값이 아님) — 원소 글은 아래에서 하나씩. 원소 안에 mapping 이 있으면 통째 ★ 가 그 시작 값까지 지우므로 원소마다만
            out = [] if _sf_has_mapping(base) else [((), None)]
            for i in range(n):
                out += [((("k", str(i)),) + s, v) for s, v in _sf_delete_plan(base, depth + 1)]
            return out
        if cat == "mapping":
            return []                           # `delete m` 은 컴파일되지 않는다 — 쓰지 않는다
        en = str(getattr(t, "elementaryTypeName", None) or "")
        if cat == "elementary" and en in ("bytes", "string"):
            return [((), None), ((("m", "length"),), "0")]
        return [((), _sf_zero(t))]

    _sf_type_names = set(type_names) | set(enum_names)     # 한정 enum(`L.Mode`)도 형변환 이름

    _sf_reach_ids: dict = {}

    def _sf_step(h):
        """(v23 결함 P·P2) h 에서 바로 닿는 함수들 — callees_of(타입으로 거르지 않은 candidates, modifier 포함)에 modifier 인자 안의 호출."""
        out = list(callees_of(h))
        for _m, margs in _SFHooks.mods(h):
            for a in margs or []:
                for c in sub_exprs(a) if isinstance(a, Expression) else ():
                    if _ap_is_call(c):
                        out += [x for x, _r in candidates(c, mini_frame(h)) if getattr(x, "graph", None) is not None]
        return out

    # (DECISIONS 57) 문자열 리터럴 초기식 상수 → 정규 글(ContractAnalyzer._evaluate_constant 가 _lit_init 에 표시). 대상 컨트랙트 상속 줄의 상수, 그다음 파일 수준 상수
    _sf_const_lit = {}
    for _cn, _cv in _all_state_vars(ccf, contract_cfgs).items():
        if getattr(_cv, "isConstant", False) and getattr(_cv, "_lit_init", None):
            _sf_const_lit[_cn] = _cv._lit_init
    # (2026-12-24, 검증 VERIFY_I 61 절 7) 표는 SolidityAnalyzer.__init__ 가 늘 {} 로 만들고 값은 늘 (Variables, 초기식) — 감싸는 try·모양 검사 없음.
    #   an 이 None 인 것은 이 함수의 다른 자리와 같은 규약(인자 기본값)이다.
    from Utils.StringLit import is_literal_text as _is_lit, normalize as _lit_norm
    if an is not None:
        for _cn, (_cvar, _ie) in an.sa.file_level_constants.items():
            if _cn not in _sf_const_lit and getattr(_ie, "context", None) == "LiteralExpContext" and _is_lit(getattr(_ie, "literal", None)):
                _sf_const_lit[_cn] = _lit_norm(_ie.literal)

    def _sf_abi(ts, depth=0):
        """(통째 고침, IRETURN_NAME_DEFECT 2 판 4 절) 타입 글(FunctionCFG.parameter_types · TypeKey.type_str 꼴) → ABI 타입 글 | None(모름).
        struct 는 튜플, contract·interface 는 address, enum 은 uint8, 배열은 원소 + 꼬리. 호출의 정체(σ)를 정하는 데만 쓴다."""
        if ts is None or depth > 8:
            return None
        from Utils.TypeKey import canonical_type as _ct
        raw = str(ts).replace("user:", "")
        s = _ct(raw)
        if not s:
            return None
        m = _re.fullmatch(r"(.+?)((?:\[\d*\])+)", s)
        if m:
            b = _sf_abi(m.group(1), depth + 1)
            return None if b is None else b + m.group(2)
        if _re.fullmatch(r"u?int(?:8|16|24|32|40|48|56|64|72|80|88|96|104|112|120|128|136|144|152|160|168|176|184|192|200|208|216|224|232|240|248|256)"
                         r"|address|bool|string|bytes(?:[1-9]|[12]\d|3[0-2])?|function", s):
            return s
        q = _re.sub(r"\s+", "", _re.sub(r"(?<![\w$])(?:memory|storage|calldata|payable|struct|enum|contract)(?![\w$])", " ", raw))
        names = [x for x in dict.fromkeys([q, s]) if x]
        for nm in names:
            if nm in enum_names:
                return "uint8"
        for nm in names:
            sd = struct_defs.get(nm)
            if sd is not None and isinstance(getattr(sd, "members", None), dict):
                parts = [_sf_abi(TypeKey_str(mt), depth + 1) for mt in sd.members.values()]
                return None if any(x is None for x in parts) else "(" + ",".join(parts) + ")"
        for nm in names:
            if nm in contract_cfgs or nm in (interface_names or ()):
                return "address"
        return None

    def TypeKey_str(t):
        from Utils.TypeKey import type_str as _ts
        return _ts(t)

    class _SFHooks:
        type_names = _sf_type_names

        @staticmethod
        def abi_sig(g, m):
            """(통째 고침) interface 함수 선언 g 의 서명 σ = `m(ABI 타입,…)` | None(파라미터 타입을 ABI 로 적을 수 없음)."""
            ps = [_sf_abi(t) for t in (getattr(g, "parameter_types", None) or [])]
            if len(ps) != len(getattr(g, "parameters", None) or []) or any(x is None for x in ps):
                return None
            return f"{m}({','.join(ps)})"

        @staticmethod
        def abi_returns(g):
            """(통째 고침) 반환 모양 ρ = ABI 타입 글 목록 | None(모름)."""
            rs = [_sf_abi(TypeKey_str(t)) for t in (getattr(g, "return_types", None) or [])]
            return None if any(x is None for x in rs) else rs

        @staticmethod
        def abi_of(t):
            """(통째 고침) SolType → ABI 타입 글 | None — 인자의 정적 타입으로 오버로드를 고를 때."""
            return _sf_abi(TypeKey_str(t)) if t is not None else None

        @staticmethod
        def callees(e, f, vis=None):
            fr = mini_frame(f)
            fr["vis"] = vis
            return type_fit(candidates(e, fr), list(getattr(e, "arguments", None) or []), fr,
                            dict(getattr(e, "named_arguments", None) or {}))

        @staticmethod
        def mods(f):
            out = []
            for name, margs in (getattr(f, "modifier_invocations", None) or []):
                mod = ccf.get_function_cfg(name) if ccf is not None else None
                if mod is None and an is not None and ccf is not None:
                    mod = an._find_in_ancestors(ccf, name)
                if mod is not None and getattr(mod, "function_type", None) == "modifier":
                    out.append((mod, list(margs or [])))
            return out

        @staticmethod
        def is_state(nm):
            return nm in statevars

        @staticmethod
        def state_names(f):
            """(v23 결함 P2, 설계 이어서 82 (다)) f 와 닿는 함수들(reach_ids 와 같은 걸음 — 타입으로 거르지 않은 candidates·modifier·modifier
            인자 안의 호출)의 노드 식(IrWalk.node_exprs — StartFlow 가 걷는 식 그대로)과 modifier 인자 식에 식별자·멤버 이름으로 나오는
            상태변수 이름 전부(넓게). 식 나무는 Expression 과 그 목록·사전만 따라가고 id 표로 한 번씩만 본다. 모르면 None(전체)."""
            import time as _t
            slot = _SF_NAMES_CACHE.get(f)
            if slot is not None and id(ccf) in slot:
                return slot[id(ccf)]
            t0 = _t.perf_counter()
            fns, seen = [f], {id(f)}
            i = 0
            while i < len(fns):
                for h in _sf_step(fns[i]):
                    if id(h) not in seen:
                        seen.add(id(h))
                        fns.append(h)
                i += 1
            names, vis = set(), set()

            def walk(e):
                # (P2', 2026-12-24) id 표에는 Expression 만 넣는다 — 목록·사전(특히 여기서 만든 임시 목록)은 걷고 나면 사라져 그 id 가 다음 임시 목록에
                #   다시 쓰이므로, 표에 넣으면 다음 노드의 식 필드를 통째로 건너뛰었다(require 문구 식의 sname 이 빠짐 — LOG_impl 이어서 84)
                todo = [e]
                while todo:
                    x = todo.pop()
                    if isinstance(x, (list, tuple)):
                        todo.extend(x)
                        continue
                    if isinstance(x, dict):
                        todo.extend(x.values())
                        continue
                    if not isinstance(x, Expression) or id(x) in vis:
                        continue
                    vis.add(id(x))
                    for a in ("identifier", "member"):
                        v = getattr(x, a, None)
                        if isinstance(v, str) and v in statevars:
                            names.add(v)
                    # (P3) 전역 뿌리 msg·block·tx 를 식별자로 쓰면 G 에, Yul 식이 있으면 표시(StartFlow.YUL_MARK — G·M 을 전체로)
                    _iv = getattr(x, "identifier", None)
                    if isinstance(_iv, str) and _iv in ("msg", "block", "tx"):
                        names.add(_iv)
                    if str(getattr(x, "context", "") or "").startswith("Yul"):
                        names.add("\x00YUL")
                    todo.extend(c for c in x.__dict__.values() if isinstance(c, (Expression, list, tuple, dict)))
            for h in fns:
                for n in h.graph.nodes():
                    for e in IrWalk.node_exprs(n):
                        walk(e)
                    # (P2', 검증 48 절 — 그물 1 이 찾음, LOG_impl 이어서 83) 노드의 식 필드를 모두 — StartFlow 는 require 의 문구(message_expr)도
                    #   걷는데 IrWalk.node_exprs 는 그것을 내지 않는다. 노드에 식 필드가 새로 생겨도 따라간다
                    walk([v for v in getattr(n, "__dict__", {}).values() if isinstance(v, (Expression, list, tuple, dict))])
                for _m, margs in _SFHooks.mods(h):
                    for a in margs or []:
                        walk(a)
            res = frozenset(names)
            _SF_NAMES_CACHE.setdefault(f, {})[id(ccf)] = res
            _SF_NAMES_TIME[0] += _t.perf_counter() - t0
            return res

        @staticmethod
        def reach_ids(f):
            """(v23 결함 P — StartFlow memo 의 재귀 판정 열쇠) f 의 본문·modifier·modifier 인자에서 닿을 수 있는 함수들의 id — 넓게(타입으로 거르지 않은
            candidates, callees_of 와 같다). 모자라게 잡으면 다른 재귀 판정의 걸음을 같다고 볼 수 있으므로 넓게."""
            if id(f) not in _sf_reach_ids:
                seen, todo = set(), [f]
                while todo:
                    for h in _sf_step(todo.pop()):
                        if id(h) not in seen:
                            seen.add(id(h))
                            todo.append(h)
                _sf_reach_ids[id(f)] = frozenset(seen)
            return _sf_reach_ids[id(f)]

        @staticmethod
        def const_literal(nm):
            """(DECISIONS 57) 이름 nm 이 문자열 리터럴 초기식의 상수면 그 정규 글, 아니면 None — 대상 컨트랙트 상속 줄의 상수(가려지지 않은)·파일 수준 상수."""
            return _sf_const_lit.get(nm)

        @staticmethod
        def is_value_param(f, nm):
            """(검증 58 절 2) 함수 f 의 파라미터 nm 이 값 타입인가 — 복사로 넘어가 callee 가 부르는 쪽 변수를 바꿀 수 없다. 모르면 False(넓게)."""
            v = (getattr(f, "related_variables", {}) or {}).get(nm)
            return _sf_value_type(getattr(v, "typeInfo", None))

        @staticmethod
        def is_value_type(t):
            """(검증 59 절 2) 정적 타입 t 가 값 타입인가(StartFlow._arg_is_value)."""
            return _sf_value_type(t)

        @staticmethod
        def ref_kind(f, nm):
            v = (getattr(f, "related_variables", {}) or {}).get(nm)
            if v is None:
                v = next((x for x in (getattr(f, "return_vars", None) or []) if getattr(x, "identifier", None) == nm), None)
            return _sf_type_ref(getattr(v, "typeInfo", None))

        @staticmethod
        def decl_ref_kind(t):
            return _sf_type_ref(t)

        @staticmethod
        def default(t):
            return _sf_zero(t)

        @staticmethod
        def default_of(f, nm):
            v = next((x for x in (getattr(f, "return_vars", None) or []) if getattr(x, "identifier", None) == nm), None) \
                or (getattr(f, "related_variables", {}) or {}).get(nm)
            return _sf_zero(getattr(v, "typeInfo", None))

        @staticmethod
        def type_of(x, f, vis=None):
            """(v23, 형변환 정규화) 식 x 의 정적 타입(SolType) — 모르면 None. vis = 그 자리에서 보이는 지역 선언(StartFlow 블록 범위)."""
            if evaluator is None:
                return None
            try:
                # 상태변수(가려지지 않은 것)와 함수의 지역·파라미터 — 지역이 상태변수를 가리면 지역이 이긴다
                return evaluator._static_type_of(x, {**statevars, **_scoped_env(f, vis)})       # (2026-12-23) 보이는 지역 선언까지
            except Exception:                   # noqa: BLE001
                _V23_SWALLOW["type_of"] += 1        # (검증 62 절 4) 해석기와 짝인 잡기 — 동작 그대로, 저녁 sweep 이 횟수를 센다
                return None

        @staticmethod
        def zero_text(x, f, vis=None):
            if evaluator is None:
                return None
            try:
                return _sf_zero(evaluator._static_type_of(x, _scoped_env(f, vis)))
            except Exception:                   # noqa: BLE001 — 타입을 모르면 ★
                _V23_SWALLOW["zero_text"] += 1        # (검증 62 절 4) 해석기와 짝인 잡기 — 동작 그대로, 저녁 sweep 이 횟수를 센다
                return None

        @staticmethod
        def var_type(f, nm):
            """(A2) 함수 f 의 파라미터·반환·지역 nm 의 선언 타입(SolType) | None — ref_kind 와 같은 자리에서 찾는다."""
            v = (getattr(f, "related_variables", {}) or {}).get(nm)
            if v is None:
                v = next((x for x in (getattr(f, "return_vars", None) or []) if getattr(x, "identifier", None) == nm), None)
            return getattr(v, "typeInfo", None)

        @staticmethod
        def same_type(a, b):
            """(A2) 두 memory 타입이 같은 타입일 수 있는가 — 넓게(같다고 보는 쪽이 건전: 별칭을 놓치지 않는다). struct 는 선언 객체가 같은가,
            선언 객체를 모르면 이름의 끝 조각(`Lib.S` 와 `S`), 배열은 동적 여부·길이(모르면 같다고 봄)·원소 타입, 그 밖은 Utils.TypeKey.type_str."""
            from Utils.TypeKey import type_str as _ts
            if a is None or b is None:
                return False
            ca, cb = getattr(a, "typeCategory", None), getattr(b, "typeCategory", None)
            if ca != cb:
                return False
            if ca == "struct":
                da, db = getattr(a, "structDef", None), getattr(b, "structDef", None)
                if da is not None and da is db:
                    return True
                # 선언 객체가 달라도(의존성 pickle 로 같은 struct 의 객체가 둘일 수 있다) 이름 끝 조각이 같으면 같다고 본다 — 넓게
                na, nb = str(getattr(a, "structTypeName", "") or ""), str(getattr(b, "structTypeName", "") or "")
                return na.split(".")[-1] == nb.split(".")[-1]
            if ca == "array":
                if bool(getattr(a, "isDynamicArray", False)) != bool(getattr(b, "isDynamicArray", False)):
                    return False
                la, lb = getattr(a, "arrayLength", None), getattr(b, "arrayLength", None)
                if not getattr(a, "isDynamicArray", False) and isinstance(la, int) and isinstance(lb, int) and la != lb:
                    return False
                return _SFHooks.same_type(getattr(a, "arrayBaseType", None), getattr(b, "arrayBaseType", None))
            sa, sb = _ts(a), _ts(b)
            if sa is None or sb is None:
                return True                     # (검증 70 절 2 (2)) 타입 글을 모르면 같다고 — 별칭을 놓치지 않게
            return sa == sb

        @staticmethod
        def zero_writes(t):
            """(검증 80 절, 2026-12-24) 타입 t 의 0 값 새 memory 객체가 Γ 에 쓸 (꼬리, 값 글 | None) — delete 와 같은 모양."""
            return _sf_delete_plan(t)

        @staticmethod
        def ret_type(f, i):
            """(검증 80 절) 반환 자리 i 의 선언 타입(SolType) | None — 이름 없는 반환의 0 값."""
            ts = getattr(f, "return_types", None) or []
            return ts[i] if i < len(ts) else None

        @staticmethod
        def delete_writes(x, f, vis=None):
            """(A1) `delete x` 가 Γ 에 쓸 (꼬리, 값 글 | None) 목록 — x 의 정적 타입(type_of 와 같은 길)을 따라."""
            return _sf_delete_plan(_SFHooks.type_of(x, f, vis))

        @staticmethod
        def locals(f):
            return declared_locals(f)

        @staticmethod
        def ret_names(f):
            return [getattr(v, "identifier", None) for v in (getattr(f, "return_vars", None) or [])
                    if getattr(v, "identifier", None)]

        @staticmethod
        def ret_count(f):
            return max(len(getattr(f, "return_types", None) or []), len(getattr(f, "return_vars", None) or []))

        @staticmethod
        def loop_info(f, nm, node):
            return loop_var_info(f, nm, node)

        @staticmethod
        def ret_kinds(f):
            """반환 자리마다 참조 종류("storage" | "memory" | None) — 이름 있는 반환은 return_vars, 아니면 return_types."""
            rv = getattr(f, "return_vars", None) or []
            if rv:
                return [_sf_type_ref(getattr(v, "typeInfo", None)) for v in rv]
            return [_sf_type_ref(t) for t in (getattr(f, "return_types", None) or [])]

        @staticmethod
        def ret_default(f, i):
            ts = getattr(f, "return_types", None) or []
            return _sf_zero(ts[i]) if i < len(ts) else None

        @staticmethod
        def is_view(g):
            return getattr(g, "stateMutability", None) in ("view", "pure") or getattr(g, "mutability", None) in ("view", "pure")

        @staticmethod
        def iface_fns(iname, m):
            """(v23 IReturn, 2026-12-23) interface iname(부모 포함)이 선언한 함수 m 들 — ireturn_cands 와 같은 길."""
            out, seen, todo = [], set(), [iname]
            while todo:
                nm = todo.pop(0)
                if nm in seen:
                    continue
                seen.add(nm)
                cfg = contract_cfgs.get(nm)
                if cfg is None:
                    continue
                sub = (getattr(cfg, "functions", {}) or {}).get(m) or {}
                out.extend(sub.values() if isinstance(sub, dict) else [sub])
                todo.extend(getattr(cfg, "parent_contracts", None) or [])
            return out

        @staticmethod
        def iface(recv, f, vis=None):
            if IReturnKey.self_cast_receiver(recv, type_names):
                return None
            if evaluator is not None:
                # (2026-12-23, 꼴 행렬 — 삼항 받는 쪽이 표에 없었다) 해석기와 같은 판정 하나(Evaluation._ireturn_iface: 캐스트면 그 타입, 아니면
                #   정적 타입)를 선언 환경으로 묻는다. 두 곳이 따로 정하면 어긋난다(검증 2026-12-23 4 절)
                if vis is None:
                    _local_conflict_check(recv, f, type_names)
                return evaluator._ireturn_iface(recv, {**sv_types, **_scoped_env(f, vis)})     # (2026-12-23) 그 자리에서 보이는 지역 선언까지
            return iface_of(recv, mini_frame(f))

        @staticmethod
        def is_self_call(b):
            return getattr(b, "identifier", None) == "this" or IReturnKey.self_cast_receiver(b, type_names)

        @staticmethod
        def struct_fields(q):
            sd = struct_defs.get(q)
            return list(sd.members.keys()) if sd is not None else None

        @staticmethod
        def unfollowed_internal(e, f):
            fn = IrWalk.callee_expr(e)
            return _ap_is_ident(fn) and (str(fn.identifier) in declared_locals(f)
                                         or str(fn.identifier) in (getattr(f, "parameters", None) or []))

    sflow = _StartFlow(_SFHooks, fcfg)
    sroot = sflow.run_target()
    sflow_box[0], sflow_box[1] = sflow, sroot
    if startflow_out is not None:
        startflow_out.append((sflow, sroot))

    _yul_globals: set = set()                  # (v23) Yul 전역값 builtin — Γ 로 칸을 다시 모을 때도 남긴다
    frame_depth = [0]
    cond_start = len(conditions_out) if conditions_out is not None else 0
    if conditions_out is not None and cond_errors_out is None:
        cond_errors_out = []                    # (이어서 197) 부르는 쪽이 기록을 받지 않아도 예외는 삼키지 않고 이 목록에 남는다(밖에서 못 볼 뿐)
    cond_leaf_seen: set = set()                 # (이어서 197) 이 도출에서 조건 옮기기가 쓴 잎 식별자 — 출구 불변식(조건 기록 전체)이 찾는다
    cond_site_re = _re.compile(r"(?<![\w$])%s\d+(?![\w$])" % _re.escape(cond_site_prefix))   # (이어서 197) 잎 식별자
    enqueue(fcfg, {p: (p, "Param") for p in params}, lib_of(fcfg), 0)
    target_frame_box[0] = queue[0][1] if queue else None
    _yul_seen: set = set()
    while queue:
        f, frame, depth = queue.pop(0)
        frame_depth[0] = depth
        if id(f) not in _yul_seen:
            # (2026-12-12 사용자 결정, DECISIONS 27-41·27-42 — LOG_impl I-61) footprint 함수의 Yul: 해석기가 거부할 종류(정적 unsupported)와
            #   전역값 builtin(chainid 등 — GlobalVar 칸). 판정은 YulEval 과 같은 표·순서(yul_builtin_kind)로 한다.
            _yul_seen.add(id(f))
            for _kind, _name in _yul_footprint_items(f):
                if _kind == "global":
                    globals_used.add(_name)
                    _yul_globals.add(_name)
                elif yul_out is not None:
                    yul_out.append({"fn": getattr(f, "function_name", None) or getattr(f, "name", None), "kind": _kind, "what": _name})
        for n in f.graph.nodes():
            scan_node(n, frame, f)
            if conditions_out is not None:
                try:
                    collect_conditions(n, frame, depth, f)
                except Exception as _cx:        # noqa: BLE001  수집은 보조 — 슬롯 도출을 막지 않는다
                    # (2026-12-26, LOG_impl 이어서 196·197 검증 승인) 말없이 삼키지 않고 까닭을 남긴다 — EngineSession.entry_condition_errors().
                    #   생성기는 케이스 진단에 적고, 시험·sweep 은 0 이 아니면 실패로 센다. structure() 는 멈추지 않는다(조건은 생성기 재료일 뿐)
                    cond_errors_out.append({"fn": getattr(f, "function_name", None), "line": getattr(n, "src_line", None),
                                            "kind": getattr(n, "condition_node_type", None), "depth": depth,
                                            "exc": type(_cx).__name__, "msg": str(_cx)[:300]})
        modifiers_of(f, frame, depth)
    finalize_entry_eq()                         # (2026-12-10) 모든 호출 문맥이 모인 뒤 — 동등 키의 "먼저 쓰임" 판정
    if startflow_out is not None:
        from Analyzer.StartFlow import start_slots as _start_slots
        startflow_out.append({"old": {"compound": dict(compound), "scalars": set(scalars), "globals": set(globals_used),
                                      "whole": set(untranslatable_roots), "params": list(params),
                                      "entry_eq": {k: v for k, v in entry_eq.items() if v is not None},
                                      "ireturn": set(ireturn_labels)},
                              "new": _start_slots(sflow, sroot)})
    _whole_params = None                     # (A3) v23: 통째로 쓰인 struct 파라미터 뿌리(그때만 모든 멤버로 펼친다). None = 옛 길
    if _V23_SLOTS:
        # (v23, 설계 12 절 — 검증 통과 2026-12-23) 칸은 Γ 로 모은다: 읽기마다 입력일 때만, 이름이 있으면 그 경로, 없으면 뿌리의 전체 칸.
        #   옛 이름 옮기기·먼저 쓰임 판정(entry_eq·eq_distinct·loop_meta·stale_roots)의 결과는 쓰지 않는다. 옛 길은 IQDEBUG_V23_SLOTS=0 (견주기용).
        from Analyzer.StartFlow import start_slots as _start_slots2
        _new = _start_slots2(sflow, sroot)
        label_ir_box.update(_new.get("label_ir") or {})
        for _x in (compound, entry_eq, eq_distinct, loop_meta):
            _x.clear()
        for _x in (scalars, untranslatable_roots, untrans_genuine, stale_roots, globals_used):
            _x.clear()
        globals_used |= _new["globals"] | _yul_globals
        _read_params = set()

        def _composite_root(_r, _k):
            _o = statevars.get(_r) if _k == "StateVar" else param_objs.get(_r)
            return isinstance(_o, (StructVariable, MappingVariable, ArrayVariable))
        for _lb, _k in _new["labels"].items():
            _r = label_root_name(_lb)
            if _lb != _r and _k in ("StateVar", "Param") and not _composite_root(_r, _k):
                # 저장 경로가 아닌 뿌리의 멤버(`data.length`(bytes)·`owner.balance`·`p.code`) — 그 읽기는 뿌리 값을 읽는다. 뿌리를 칸으로
                #   (옛 길은 글자 참조로 냈다 — 그 갈래를 끄면서 빠지면 안 된다)
                if _k == "Param":
                    _read_params.add(_r)
                else:
                    scalars.add(_r)
                continue
            if _k == "Param":
                _read_params.add(_r)
                if _lb != _r:
                    compound.setdefault(_lb, "Param")
            elif _lb == _r:
                scalars.add(_lb)
            else:
                compound.setdefault(_lb, _k)
        for _r, _k in _new["whole"].items():
            if _k == "StateVar":
                untranslatable_roots.add(_r)
                untrans_genuine.add(_r)
                scalars.add(_r)
            elif _k == "Param":
                _read_params.add(_r)
        # 쓰기만 하는 자리라도 동적 배열 원소를 지나면 길이를 읽는다, push·pop 은 길이를 읽는다(12 절 4 (다))
        def _thru_dyn(_lb, _k):
            """경로가 동적 배열 index 를 지나는가(타입으로)."""
            _r, _accs = _parse_label(_lb)
            _o = statevars.get(_r) if _k == "StateVar" else param_objs.get(_r)
            _t = getattr(_o, "typeInfo", None)
            for _a in _accs:
                if _t is None:
                    return False
                if _a[0] == "index" and getattr(_t, "typeCategory", None) == "array" and getattr(_t, "isDynamicArray", False):
                    return True
                _t = _type_at(_t, [_a])
            return False

        def _dyn_prefix(_lb, _k):
            """(A6) 경로가 지나는 첫 동적 배열의 글(그 index 앞까지) | None."""
            _r, _accs = _parse_label(_lb)
            _o = statevars.get(_r) if _k == "StateVar" else param_objs.get(_r)
            _t = getattr(_o, "typeInfo", None)
            for _i, _a in enumerate(_accs):
                if _t is None:
                    return None
                if _a[0] == "index" and getattr(_t, "typeCategory", None) == "array" and getattr(_t, "isDynamicArray", False):
                    return _join_label(_r, _accs[:_i])
                _t = _type_at(_t, [_a])
            return None
        for _lb, _lf in _new["writes"]:
            _k = "Param" if label_root_name(_lb) in params else "StateVar"
            # (A6, 설계 8 절 3 — 이어서 105) 경계 검사로 읽는 길이가 시작 값이 아니면(delete·push 뒤) 이 쓰기는 입력을 읽지 않는다
            _dp = _dyn_prefix(_lb, _k)
            if _dp is not None and _lf.get(_dp, True) is False:
                continue
            _dt = dyn_trunc(_lb, _k)
            if _dt is None and _thru_dyn(_lb, _k):
                # 원소 안에 mapping 이 있어 배열 칸으로 자르지 못하는 꼴(`qs[i].m[k] = v`) — 옛 규칙(I-27)처럼 그 원소 경로가 칸이다(경계 검사로 길이를 읽는다).
                #   열쇠에 이름이 없으면 뿌리 전체 칸이고 원소 형식이 받지 못한다(I38)
                if "[?]" in _lb:
                    untranslatable_roots.add(label_root_name(_lb))
                    scalars.add(label_root_name(_lb))
                    dyn_nofmt.add(label_root_name(_lb))
                else:
                    compound.setdefault(_lb, _k)
                    if _k == "Param":
                        _read_params.add(label_root_name(_lb))
                continue
            if _dt is not None:
                if "[?]" in _dt[0]:
                    if _k == "StateVar":
                        untranslatable_roots.add(label_root_name(_lb))
                        scalars.add(label_root_name(_lb))
                else:
                    compound.setdefault(_dt[0], _k)
                    if _k == "Param":
                        _read_params.add(label_root_name(_lb))
        for _lb in _new["lens"]:
            _k = "Param" if label_root_name(_lb) in params else "StateVar"
            if "[?]" in _lb:
                if _k == "StateVar":
                    untranslatable_roots.add(label_root_name(_lb))
                    scalars.add(label_root_name(_lb))
            else:
                compound.setdefault(_lb + ".length", _k)
                if _k == "Param":
                    _read_params.add(label_root_name(_lb))
        # 읽지 않는 파라미터는 칸이 아니다(11 절 2). (이어서 190) 예전(이어서 187)엔 쓰기만·넘기기만 하는 storage 참조 파라미터에도 가리킬 곳 칸을 냈다 —
        #   대상 함수 자신의 storage 참조 파라미터는 미지원(해석 전 멈춤)이라 그 칸을 지웠다
        params[:] = [p for p in params if p in _read_params]
        # (A3, 설계 11 절 1 — 이어서 104) struct 파라미터는 읽은 멤버만 칸(멤버 읽기는 위 compound 로 멤버 칸). 통째로 쓰이면 모든 멤버:
        #   (가) Γ 라벨이 뿌리 그대로, (나) 대상 본문·modifier 인자 식에서 그 이름이 멤버·index 접근의 바탕이 아닌 자리에 나옴(검증 66 절 3)
        _whole_params = {_lb for _lb, _k in _new["labels"].items() if _k == "Param" and _lb == label_root_name(_lb)}
        _wu = _whole_use_names(fcfg, {_p for _p in params if isinstance(param_objs.get(_p), StructVariable)})
        _whole_params |= {_x for _x in _wu if _x == label_root_name(_x)}
        for _x in sorted(_wu):
            if _x != label_root_name(_x) and isinstance(_navigate(param_objs.get(label_root_name(_x)), _parse_label(_x)[1]), StructVariable):
                compound.setdefault(_x, "Param")    # (67 절 3) 안쪽 struct 의 통째 사용 — 그 아래 leaf 를 모두 칸으로(emit_path)
        for _lb, _ms in (_new.get("loops") or {}).items():
            if _ms is None:                     # 문맥마다 반복 머리가 다르다 — 자리표시자로 쓸 수 없으니 뿌리 전체 칸
                compound.pop(_lb, None)
                untranslatable_roots.add(label_root_name(_lb))
                scalars.add(label_root_name(_lb))
                continue
            loop_meta[_lb] = _ms
    if conditions_out is not None:
        # (B-27-12) 호출 문맥이 모두 모인 뒤에 펼친다 — 같은 callee 문맥을 나중에 다른 지점에서 부른 것도 합쳐진다
        for c in conditions_out[cond_start:]:
            w = c.pop("_wb", None)
            if w is not None:
                c["written_before"] = sorted(flatten_pre(w[0]) | w[1])

    # ── intent 가 참조하는 진입 값 (2026-10-23, M8) ───────────────────
    #   함수가 읽지 않고 intent 만 참조하는 상태변수도 진입 값이 있어야 한다 — 버그가 "함수가 그 변수를 갱신하지 않는다"
    #   이면 그 변수는 @Post 에만 나온다(SwordCrowdsale `weiRaised(Entry) > weiRaised(Exit)`). 슬롯이 없으면 진입 값이 ⊤ 라
    #   Entry/Exit 가 같은 값이라는 것을 도메인이 모른다. 대상: 상태변수(스칼라·접근 경로)·전역. 지역변수는 입력이 아니다.
    _AP = _re.compile(r"(?<![\w$.])([A-Za-z_]\w*)((?:\[[^\[\]]+\]|\.[A-Za-z_]\w*)*)")
    _ok_index = set(params) | set(statevars) | {"msg", "block", "tx", "this", "address", "true", "false"}
    for text in intent_texts or ():
        t = _re.sub(r"\(\s*(?:Entry|Exit|Before|After)\s*\)", "", text or "")
        if _re.search(r"address\s*\(\s*this\s*\)\s*\.\s*balance", t):
            globals_used.add("address(this).balance")
        for m in _AP.finditer(t):
            root, tail = m.group(1), m.group(2).replace(" ", "")
            if root in ("msg", "block", "tx"):
                mm = _re.match(r"\.([A-Za-z_]\w*)", tail)
                if mm:
                    globals_used.add(f"{root}.{mm.group(1)}")
                continue
            if root not in statevars:
                continue
            if not tail:
                scalars.add(root)
                continue
            if not all(_idents_in(ix) <= _ok_index for ix in _index_texts(root + tail)):
                continue                       # 인덱스가 지역변수 등 — 진입 시점 입력 경로가 아니다
            compound.setdefault(root + tail, "StateVar")

    # ── 슬롯 만들기 ───────────────────────────────────────────────
    def root_obj(label, cls):
        r = label_root_name(label)
        return statevars.get(r) if cls == "StateVar" else param_objs.get(r)

    compound_members: set = set()          # (I-35) compound 라벨을 펼친 멤버 칸 — distinctFrom 출력 조건(`key in compound`)에 같이 본다

    def emit_path(label, cls, obj, depth=0):
        """경로 슬롯 + 구조체면 멤버 leaf 로 펼침."""
        kind = "StateVar" if cls == "StateVar" else "Param"
        if isinstance(obj, StructVariable) and depth < 3 and obj.members:
            # (2026-12-04 사용자 승인, D1) struct 의 값 = 멤버들 — 멤버 leaf 만 칸이다. 예전엔 struct 자체도 칸(opaque "array")으로
            #   남아 채울 수 없는 컨테이너 칸이 됐고 케이스가 partial 이 됐다. 3 단계보다 깊으면 예전처럼 통째 칸.
            for mname, mobj in obj.members.items():
                ml = f"{label}.{mname}"
                # (2026-12-12 사용자 승인, LOG_impl I-35 — 검증 세션 의견) struct 라벨의 키 메타를 멤버 칸에 넘긴다: 동등 키(entry_eq,
                #   None = 일부러 안 바꿈도 그대로)·반복 머리(loop_meta)·키 단위 먼저 쓰임 조건(eq_distinct — 쌍은 index 안 경로라 멤버와
                #   무관해 그대로). 예전엔 add() 가 멤버 키로만 찾아 `…configuration` 의 loopIndex 가 `…configuration.data` 에서 빠졌고,
                #   생성기가 callee 지역 자리표시자(`vars.i`) 키를 엔진에 넘겼다(Pool, d2-a.14 첫 생성). 멤버 이름만 붙이므로 index 판정은 그대로다.
                if label in entry_eq and ml not in entry_eq:
                    entry_eq[ml] = (entry_eq[label] + "." + mname) if entry_eq[label] else None
                ekl = entry_eq.get(label) or label
                ekm = entry_eq.get(ml) or ml
                if ekl in loop_meta and ekm not in loop_meta:
                    loop_meta[ekm] = loop_meta[ekl]
                if ekl in eq_distinct and ekm not in eq_distinct:
                    eq_distinct[ekm] = eq_distinct[ekl]
                if label in compound or label in compound_members:
                    compound_members.add(ml)
                if label in label_ir_box and ml not in label_ir_box:
                    label_ir_box[ml] = label_ir_box[label]  # (v23, 2026-12-23) 열쇠 안 IReturn 출처도 같이 — 멤버 이름만 붙이므로 열쇠는 그대로
                emit_path(ml, cls, mobj, depth + 1)
            _expanded.add(label)                # (검증 25 절 (4)) 멤버 칸으로 펼친 struct 라벨 — 그 멤버 라벨이 add() 로 간다
            return
        if obj is None:
            vk = ("interval", False, False, 256)
        else:
            vk = _valuekind_of(getattr(obj, "typeInfo", None), type(obj).__name__)
        add(kind, label, vk)

    seen_keys: set = set()

    def add_slot(s):
        if s.key not in seen_keys:
            seen_keys.add(s.key)
            slots.append(s)

    _ir_key_box: list = []

    def _index_ireturns(idx):
        """(v23) 열쇠 글들 idx 에 든 IReturn 호출 부분 키(StartFlow 표의 이름 있는 키) — 엔진이 지은 키 집합과 정확히 맞춘다(문법으로 다시 읽지 않는다).
        맞춤 경계: 앞 글자가 이름·점이 아니고 키 전체가 그 자리에 있다. 키 안의 키(중첩 받는 쪽)도 함께 든다."""
        if not _ir_key_box:
            from Analyzer.StartFlow import ireturn_table as _irt, site_names as _sitn
            # (이어서 187) 번호 없는 걸음 + 자리표시를 바꾼 칸 키(자리 번호 이름 `글#k` 도 든다)
            _fk = _ireturn_final_keys(_irt(sflow_box[1], stamp=False), _sitn(sflow_box[1]))[0]
            _ir_key_box.append(sorted({v for v in _fk.values() if v is not None}, key=len, reverse=True))
        out = set()
        for t in idx:
            for k in _ir_key_box[0]:
                i = t.find(k)
                while i >= 0:
                    if i == 0 or not (t[i - 1].isalnum() or t[i - 1] in "_$."):
                        out.add(k)
                        break
                    i = t.find(k, i + 1)
        return sorted(out)

    _add_seen: set = set()                     # (v23, 검증 25 절 (4)) add() 가 받은 키
    _expanded: set = set()                      # emit_path 가 멤버 칸으로 펼친 struct 라벨
    idxir_cmp: list = []                        # (v23, 검증 25 절 (2)) 출처 판정 ≠ 옛 글 찾기인 칸

    def add(kind, key, vk, parts=None, extra=None):
        if key in seen_keys:
            return
        seen_keys.add(key)
        _add_seen.add(key)
        v, opaque, signed, bits = vk
        idx = _index_texts(key) if kind in ("StateVar", "Param") else []
        if _V23_SLOTS and sflow_box[1] is not None and idx:
            # (v23, 검증 25 절 (2)) 출처 판정과 옛 글 찾기를 둘 다 낸다 — 판정(있음/없음)이 다르면 idxir_mismatch, 모음만 다르면(중첩 받는 쪽의
            #   안쪽 키를 글 찾기만 잡는 꼴) idxir_diff. 판정에는 출처만 쓴다
            _irp, _irt = sorted(label_ir_box.get(key) or []), _index_ireturns(idx)
            if set(_irp) != set(_irt):
                idxir_cmp.append({"key": key, "prov": _irp, "text": _irt, "decision": bool(_irp) != bool(_irt)})
        # (v23) 칸 열쇠는 시작 식(+ 반복 자리표시자)뿐이다 — 글에 지역 이름이 보여도(가린 상태변수와 같은 이름) 지역이 아니다. 자리표시자만 아래 lm 이 정한다
        req = any(_idents_in(t) & target_locals for t in idx) if not _V23_SLOTS else False
        info = _container_info(key, statevars if kind == "StateVar" else param_objs) if idx else {}
        # (2026-12-10, §2) 반복 index — 키 = 반복 머리(init·step·op·끝 값)로 정해지는 값마다의 칸. 사용자는 (+)로, 생성기는 그 값들로 만든다.
        ek0 = entry_eq.get(key) or key
        lm = loop_meta.get(ek0) if ek0 in loop_meta else None
        if lm:
            req = True
            info["loopIndex"] = lm
            if ek0 != key:
                info["entryKey"] = ek0
        if eq_distinct.get(ek0) and (ek0 != key or key in compound or key in compound_members):
            info["distinctFrom"] = eq_distinct[ek0]     # (Tribe) 동등 키의 조건 — 읽는 경로 ≠ 먼저 쓰인 경로
        if info and all(_constant_index(t) for t in idx):
            pass                        # index 가 전부 리터럴(`nodes[1]`, `xs[1]`) — 이미 구체 칸이다(값 방식의 칸)
        elif info.get("containerKind") == "mapping":
            # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.1) 키 = **진입 시점에 그 식이 가리키는 칸** — index 가 함수 안에서 바뀌어도
            #   제약은 진입 칸에 남으므로 거부하지 않는다(예전: "index 가 함수 안에서 바뀐다" 로 변수 방식 거부).
            if req and lm:
                info.update(varMode=False, varModeReason="index 가 반복 변수다 — 반복 값마다 구체 키로 입력한다(loopIndex)")
            elif req:
                info.update(varMode=False, varModeReason="index 가 함수 지역변수라 진입 시점 값이 없다")
                if entry_eq.get(key) and entry_eq[key] != key:
                    info["entryKey"] = entry_eq[key]    # (2026-12-10) 지역변수 정의를 따라간 진입 시점 동등 키
            elif any(_re.search(r"\+\+|--|(?<![=!<>])=(?!=)", t) for t in idx):
                info.update(varMode=False, varModeReason="index 가 값을 바꾸는 식이라 이름으로 쓸 수 없다")
            elif _V23_SLOTS and sflow_box[1] is not None and (_irk := sorted(label_ir_box.get(key) or [])):
                # (v23, 2026-12-23 검증 — 이어서 60 의 5 (ii), 25 절) 열쇠에 외부 반환값 이름이 든다 — StartFlow 가 실어 온 출처(label_ir: 열쇠를
                #   이루는 IReturn 칸 이름들, 중첩 받는 쪽은 바깥 키만)로 정한다. 열쇠 글을 다시 읽지 않는다(옛 글 찾기 _index_ireturns 는 견주기만).
                #   진입 시점 칸은 정할 수 없다 — 구체 키로 넣고 IReturn 은 범위도 받는다
                info.update(varMode=False, indexIReturns=_irk,
                            varModeReason="열쇠가 외부 호출 반환값이라 진입 시점에 칸을 정할 수 없다 — 구체 키로 입력(IReturn 은 범위 입력 허용, 2026-12-01)")
            elif any(_index_has_call(t, type_names) for t in idx) and not (_V23_SLOTS and sflow_box[1] is not None):
                # (2026-11-27 사용자 결정 (가)) index 에 함수 호출 — 진입 시점에 칸을 정하지 않는다(값 방식으로만). (v23) 옛 길에만 — v23 열쇠의
                #   호출은 IReturn 이름(위 갈래)뿐이고 내부 호출은 시작 식으로 풀려 있다
                info.update(varMode=False, varModeReason="index 에 함수 호출이 있어 진입 시점에 칸을 정할 수 없다")
                if entry_eq.get(key):
                    info["entryKey"] = entry_eq[key]    # (2026-12-02) 진입 시점 동등 키 — 이 키로 넣으면 된다
            else:
                info.update(varMode=True)
        elif info.get("containerKind") in ("array", "static-array"):
            info.update(varMode=False, varModeReason="배열은 원소 목록으로 입력한다")
        if v == "enum" and kind in ("StateVar", "Param"):
            r0, accs0 = _parse_label(key)
            root0 = (statevars if kind == "StateVar" else param_objs).get(r0)
            et = _type_at(getattr(root0, "typeInfo", None), accs0) if root0 is not None else None
            ed = getattr(et, "enumDef", None)
            if ed is not None:
                info["enumMembers"] = list(ed.members)
        if kind == "IReturn":
            if parts is not None:
                # (v23, 검증 2026-12-23) 호출 부분 키·꼬리는 필드로 — 지점 수도 그 키로 바로(예전 startswith 는 `x.f(1)`·`x.f(1).g(2)` 처럼
                #   한 키가 다른 키의 앞부분이면 사전 순서에 따라 엉뚱한 키를 집을 수 있었다)
                info["ireturnCall"], info["ireturnTail"] = parts
                n_sites = len(site_ids.get(parts[0], ()))
            else:
                _sk = IReturnKey.split_key(key)
                n_sites = len(site_ids.get(f"{_sk[0]}.{_sk[1]}()", ())) if _sk else 0
            if n_sites > 1:
                info["ireturnSites"] = n_sites
        if extra:
            info.update(extra)
        slots.append(DebugSlot(kind=kind, key=key, label=key, valueKind=v,
                               opaque=bool(opaque), signed=signed, bits=bits,
                               specializable=bool(idx), requiresIndex=req, **info))

    # 1) 파라미터 — 타입대로, 복합이면 멤버 leaf 까지
    for p in params:
        po = param_objs.get(p)
        pt = getattr(po, "typeInfo", None)
        if isinstance(po, StructVariable):
            if _whole_params is None or p in _whole_params:
                emit_path(p, "Param", po)
        else:
            add("Param", p, _valuekind_of(getattr(po, "typeInfo", None), type(po).__name__, p) if po is not None
                else ("interval", False, False, 256))

    # 2) 상태변수 스칼라 — 타깃 본문 텍스트 참조 ∪ footprint 참조. 인터페이스 핸들은 주소 값 슬롯
    compound_roots = {label_root_name(l) for l, c in compound.items() if c == "StateVar"}
    for name, var in statevars.items():
        # (2026-12-10, KNOWN_ISSUES I33) 원소 접근 칸이 있어도, 어느 칸으로도 옮길 수 없는 접근이 남은 뿌리는 전체 칸을 남긴다 — 그 칸이
        #   "옮길 수 없는 접근이 있다" 는 표시다(생성기는 채우지 못해 partial). 예전엔 구체 키 칸(죽은 코드의 것이라도)이 생기면 사라졌다.
        if name in compound_roots and name not in untranslatable_roots and not isinstance(var, StructVariable) and \
                getattr(getattr(var, "typeInfo", None), "typeCategory", None) in ("mapping", "array"):
            continue
        # (2026-12-12, LOG_impl I-64 — VERIFY_R-03 §2 BSB) struct 뿌리도 같다: 번역된 멤버 접근 칸이 있고, 옮길 수 없는 접근이 없고, 통째로
        #   읽지도 않으면(scalars 아님) 본문 글자 참조만으로 모든 멤버 전체 칸을 내지 않는다. 예전엔 타깃 본문의 `holders.contains(x)`
        #   글자 때문에 `holders._inner._indexes`·`_values` 전체 칸이 생겼다(키 칸은 따로 있음 — 채울 수 없는 칸으로 partial).
        if isinstance(var, StructVariable) and name in compound_roots and name not in untranslatable_roots and name not in scalars:
            continue
        if not (name in scalars or (not _V23_SLOTS and func_src and _referenced(name, func_src))):   # (v23) 글자 참조로는 칸을 내지 않는다 — 읽기만
            continue
        if isinstance(var, StructVariable):
            emit_path(name, "StateVar", var)
            continue
        add("StateVar", name, _valuekind_of(getattr(var, "typeInfo", None), type(var).__name__, name))

    # 3) 접근 경로 슬롯
    for label, cls in list(compound.items()):
        dt = dyn_trunc(label, cls)
        if dt is not None:
            # (I-25) scan 밖에서 들어온 라벨(intent 경로·옮길 수 없던 callee 접근의 동등 라벨)도 동적 배열 칸으로
            note_dyn_literal(dt)
            if entry_eq.get(label) and dt[0] not in entry_eq:
                et = dyn_trunc(entry_eq[label], cls)
                entry_eq[dt[0]] = et[0] if et is not None else None
            label = dt[0]
            if label in seen_keys:
                continue
        r, accs = _parse_label(label)
        ro = root_obj(label, cls)
        if not isinstance(ro, (StructVariable, MappingVariable, ArrayVariable)):
            continue                    # 스칼라 루트의 멤버(`to.balance` 등)는 저장소 경로가 아니다
        # (2026-12-03 사용자 승인) 저장 위치는 struct 필드 멤버와 mapping·배열 index 로만 이어진다 — 인터페이스·주소·함수 값의 멤버
        #   (`pool.token.transfer.selector`, `.code`)에서 위치가 끝난다. 타입을 따라 위치인 가장 긴 앞부분까지만 남긴다.
        #   `.length` 는 아래에서 따로 다룬다.
        keep, t = 0, getattr(ro, "typeInfo", None)
        for i, (k, x) in enumerate(accs):
            if k == "member" and x == "length" and i == len(accs) - 1:
                keep = len(accs)
                break
            nt = _type_at(t, [(k, x)])
            if nt is None:
                break
            t, keep = nt, i + 1
        if keep < len(accs):
            if keep == 0:
                continue
            label = _join_label(r, accs[:keep])
            accs = accs[:keep]
            if label in compound or label in seen_keys:
                continue
        if accs and accs[-1] == ("member", "length"):
            # (2026-11-27) 동적 배열의 길이 = 입력한 원소 수 — 따로 입력하지 않는다(ROADMAP 결정 4).
            #   값이 아니라 **타입**으로 판정한다 — mapping 을 지나는 경로(`h[o]._inner._entries.length`)는 칸이 없어 값으로 못 찾는다.
            bt = _type_at(getattr(ro, "typeInfo", None), accs[:-1])
            if getattr(bt, "typeCategory", None) == "array" and bt.isDynamicArray:
                # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.2) 길이만 읽어도 그 배열은 입력 대상이다 — 배열 슬롯(원소 추가·"빈 배열")을 낸다.
                #   예전엔 슬롯이 없어 원소도 빈 배열도 넣을 수 없었다(진입 길이는 입력이 있으면 0, 없으면 ⊤ 로 갈렸다).
                arr_label = label[: label.rfind(".length")]
                emit_path(arr_label, cls, _navigate(ro, accs[:-1]))
                continue
        emit_path(label, cls, _navigate(ro, accs))

    # 4) 글로벌 — 기존 등록(usage_sites) ∪ footprint 에서 쓰인 것
    globs = (getattr(ccf, "globals", {}) if ccf is not None else {}) or {}
    for g, gvar in (globs.items() if hasattr(globs, "items") else ((x, None) for x in globs)):
        sites = getattr(gvar, "usage_sites", None)
        if _V23_SLOTS:
            break                               # (v23) 전역도 Γ 의 읽기로만(this 호출 안의 msg 는 대상의 입력이 아니다)
        if (func_name in sites) if sites else _referenced(g, func_src):
            globals_used.add(g)
    for g in sorted(globals_used):
        gvar = globs.get(g) if hasattr(globs, "get") else None
        add("GlobalVar", g, _valuekind_of(getattr(gvar, "typeInfo", None), type(gvar).__name__, g))

    # 5) @IReturn — 스캔 ∪ registry. 튜플 반환이면 원소별 `[k]`
    _handles = _interface_handles(fcfg, interface_names)
    for key in getattr(fcfg, "ireturn_registry", {}) or {}:
        if key and key[0] == IRETURN_V23_TAG:
            continue                            # (v23) 호출 부분 키 그대로의 입력 — 칸은 StartFlow 표에서 나온다
        # (2026-11-27) 입력 키 = (수신자 원문 | `IFace(..)`, 함수 이름, 반환값 접근)
        recv, fname, chain = key[0], key[1], (key[2] if len(key) > 2 else ())
        label = f"{recv}.{fname}()" + _ireturn_chain_text(chain)
        ireturn_labels.add(label)
        if label not in ireturn_meta:
            m = _re.fullmatch(r"([A-Za-z_$][\w$]*)\(.*\)", recv)
            tn = (m.group(1) if m and m.group(1) in interface_names else None) or ext_roots.get(recv) or \
                _handles.get(recv) or (getattr(fcfg, "interface_var_types", None) or {}).get(recv)
            if tn:
                ireturn_meta[label] = (tn, fname)

    def ireturn_rejected(label: str) -> bool:
        """IReturn 슬롯이 **아닌가**: 받는 쪽 타입(부모 포함)이 그 이름의 view/pure 함수를 선언하지 않았다.
        (2026-10-23, M5) 예전엔 fail-open(못 찾으면 통과)이라 using-for 라이브러리 함수
        `ERC20(token).safeTransfer(..)`(62_H_10) 가 IReturn 슬롯이 됐다 — 그 타입의 멤버가 아니므로 외부 호출이 아니다."""
        fcs = ireturn_cands(label)
        if not fcs:
            return True
        return all(getattr(c, "mutability", None) not in ("view", "pure") for c in fcs)

    def ireturn_cands(label):
        meta = ireturn_meta.get(label)
        if meta is None:
            return []
        tn, fn = meta
        out, seen, todo = [], set(), [tn]
        while todo:                                  # 인터페이스 상속 체인(IVaultGovernance ← ILpIssuerGovernance)
            nm = todo.pop(0)
            if nm in seen:
                continue
            seen.add(nm)
            cfg = contract_cfgs.get(nm)
            if cfg is None:
                continue
            sub = (getattr(cfg, "functions", {}) or {}).get(fn) or {}
            out.extend(sub.values() if isinstance(sub, dict) else [sub])
            todo.extend(getattr(cfg, "parent_contracts", None) or [])
        return out

    def ret_struct_def(t):
        """struct 반환 타입의 정의."""
        return t.structDef if getattr(t, "typeCategory", None) == "struct" else None

    def add_ireturn(label, t, depth=0, parts=None):
        """(2026-10-23, M6) struct 반환은 멤버 leaf 까지 펼친다 — `p = vg.delayedStrategyParams(n); p.managementFee` 처럼
        반환값을 통째로 받으면 접근식에 멤버가 없어 struct 전체 슬롯 하나만 생겼다(58_H_02). leaf 값 종류는 타입대로
        (예전엔 언제나 interval — 주소 반환도)."""
        sd = ret_struct_def(t)
        if sd is not None and depth < 4 and isinstance(getattr(sd, "members", None), dict):
            for m, mt in sd.members.items():
                add_ireturn(f"{label}.{m}", mt, depth + 1, None if parts is None else (parts[0], f"{parts[1]}.{m}"))
            return
        _vk = _valuekind_of(t, "", label) if t is not None else ("interval", True, None, None)
        _extra = None
        if _vk[0] == "array" and getattr(t, "typeCategory", None) == "array":
            # (v23, 2026-12-23 검증 31 절) IReturn 배열 = 상태변수 동적 배열과 같은 원소 목록 입력(DECISIONS 27-23 — 길이 = 넣은 가장 큰
            #   index + 1, 해석기 _assemble_ireturn_value). 원소는 범위도 받는다(IReturn, 2026-12-01). 원소 칸은 match_slot 이 받는다
            _sch = _array_schema(t, tmpl=label)
            if _sch is not None and (_sch["leaves"] or _sch["subArrays"]):
                _extra = {"arrayElements": _sch}
        add("IReturn", label, _vk, parts=parts, extra=_extra)

    ireturn_unnamed: dict = {}             # (v23 IReturn) 틀 → (인터페이스, 함수)
    ireturn_parts: dict = {}               # (v23 IReturn) 칸 라벨 → (호출 부분 키, 꼬리) — 키 글을 다시 읽지 않는다(검증 2026-12-23)
    ireturn_unnamed_calls: set = set()     # (v23 IReturn, 검증 62 절 2) 이름 없는 기록의 틀(호출 부분) — 펼친 칸(struct 필드·튜플 원소)도 이것으로 가른다
    ireturn_named_calls: set = set()       # 이름 있는 기록의 키(호출 부분) — 틀과 같은 글이면 섞인 호출 글로 센다(진단)
    ireturn_site_lines: dict = {}          # (통째) 호출 부분 키 → {(선언한 컨트랙트, 함수 이름, 줄)} — 화면 정보 siteLines
    ireturn_sigmeta: dict = {}             # (통째) 호출 부분 키 → (σ, ρ)
    if _V23_SLOTS and sflow_box[1] is not None:
        # (v23, 설계 3 절 1–3) IReturn 칸 이름 = Start(받는 쪽).f(Start(인자),…)<반환 접근> — 호출 지점·문맥마다 StartFlow 의 값으로.
        #   옛 스캔은 반환 접근(site_suffix)과 인터페이스·함수(site_meta)만 준다. 같은 키 = 칸 하나, 이름 없는 지점은 틀(`<?>`)로 알린다.
        #   입력으로 받은 registry 키(위 5))는 아직 옛 꼴이라 v23 에서는 뺀다 — 입력 문법((라))을 바꿀 때 다시 잇는다.
        from Analyzer.StartFlow import ireturn_table as _ireturn_table
        _tbl = _ireturn_table(sflow_box[1])
        ireturn_table_out.clear()
        # (통째 고침, IRETURN_WHOLE_DESIGN 2.3·2.4 · IRETURN_NAME_DEFECT 2 판 — 사용자 결정 2026-12-26) 칸 키 정하기:
        #   이름 있는 view 지점은 키 글. 같은 글이 서로 다른 서명 σ 로 겹치면 `s.m{σ}(인자)` 로 가르고, 같은 σ 에 반환 모양 ρ 가 갈리면 자리마다.
        #   이름 없는 view 지점(시작 식으로 못 적음·서명을 못 정함·사슬마다 키가 다름)은 자리 번호 이름 `글#k` — 값을 받는다(I127 해결).
        #   k 는 같은 글(호출식의 정규 글, IrWalk.render)을 가진 소스 자리(호출식) 가운데의 차례다(표의 걸음 차례 — 대상 → modifier → callee, 깊이 우선). arg_only 지점(바깥 조회의 인자 안)은 칸을 내지 않되 표에는 키를
        #   둔다(같은 호출은 같은 값 — 그 키의 칸이 다른 자리에 없으면 해석은 ⊤).
        from Analyzer.StartFlow import site_names as _site_names, untok as _untok
        _sn = _site_names(sflow_box[1])          # (이어서 187) 조회 결과 자리표시 → 칸 키
        _final, _site_named = _ireturn_final_keys(_tbl, _sn)
        ireturn_table_out.update(_final)
        ireturn_labels.clear()
        site_ids.clear()
        for _k, _rec in _tbl.items():
            _e = _rec["expr"]
            if id(_e) not in site_meta:
                ireturn_unmatched.append(_untok(_rec["template"], _sn))     # StartFlow 는 interface 조회로 보았는데 옛 스캔은 아님 — 시험이 0 을 본다
                continue
            if site_meta[id(_e)] == _DEFER_IFACE or site_meta[id(_e)] != (_rec.get("iface"), _rec.get("member")):
                # (2026-12-23 검증) 칸 메타는 StartFlow(블록 범위의 타입 판정)의 것 — 옛 스캔이 정하지 못했거나 다르면 StartFlow 를 쓰고,
                #   다른 것은 어긋남으로 센다(정하지 못한 것은 어긋남이 아니다)
                if site_meta[id(_e)] != _DEFER_IFACE:
                    ireturn_unmatched.append(_untok(_rec["template"], _sn))
                site_meta[id(_e)] = (_rec.get("iface"), _rec.get("member"))
            _fk = _final[_k]
            if _fk is None or _rec.get("arg_only"):
                continue
            for _sfx in sorted(site_suffix.get(id(_e)) or {""}):
                _lb = _fk + _sfx
                ireturn_labels.add(_lb)
                ireturn_meta[_lb] = site_meta[id(_e)]
                ireturn_parts[_lb] = (_fk, _sfx)
            site_ids.setdefault(_fk, set()).add(_k[2])
            if _fk in _site_named:
                ireturn_unnamed_calls.add(_fk)          # (통째) 이제 "자리 번호 이름" 의 호출 부분 — 칸 메타 siteNamed
            else:
                ireturn_named_calls.add(_fk)
            _node = _rec.get("node")
            ireturn_site_lines.setdefault(_fk, set()).add((getattr(_rec.get("fn"), "owner_contract", None) or "",
                                                           getattr(_rec.get("fn"), "function_name", None) or "", getattr(_node, "src_line", None)))
            ireturn_sigmeta.setdefault(_fk, (_rec.get("sig"), _rec.get("rets")))
    for label in sorted(ireturn_labels):
        if ireturn_rejected(label):
            continue
        cands = ireturn_cands(label)
        arity = max((len(getattr(c, "return_types", []) or []) for c in cands), default=1)
        if arity > 1 and not label.endswith("]"):
            # (2026-11-27) 원소 슬롯은 그 원소의 반환 타입대로(폭·부호·값 종류) — 예전엔 언제나 256 비트 interval 이라
            #   `uint40` 원소에 전 범위 입력이 들어가면 변환 오류였다(BorrowLogic getSupplyData)
            rts_ = list(getattr(cands[0], "return_types", []) or []) if cands else []
            _pp = ireturn_parts.get(label)
            for k in range(arity):
                tk = rts_[k] if k < len(rts_) else None
                add_ireturn(f"{label}[{k}]", tk, parts=None if _pp is None else (_pp[0], f"{_pp[1]}[{k}]"))
            continue
        # 반환 타입 → 라벨의 호출 뒤 멤버 체인(`().a.b`)을 따라간 타입. 그 뒤에 또 호출이 있으면 타입을 정하지 않는다.
        rts = list(getattr(cands[0], "return_types", []) or []) if cands else []
        t = rts[0] if len(rts) == 1 else None
        _pp = ireturn_parts.get(label)
        if _pp is not None:
            tail = _pp[1]                       # (v23, 검증 2026-12-23) 꼬리는 필드에서 — split_key 는 빈 괄호 `.f()` 만 찾아 인자 있는 키에서 None 이었다
        else:
            # (2026-11-27) 수신자의 `()`(`IFace().f()`) 와 구분 — 키 규칙대로 자른다(옛 길)
            _sk = IReturnKey.split_key(label)
            tail = _sk[2] if _sk else ""
        if t is not None and _re.fullmatch(r"(?:\.[A-Za-z_]\w*)*", tail):
            for m in [x for x in tail.split(".") if x]:
                sd = ret_struct_def(t)
                t = sd.members.get(m) if sd is not None and isinstance(sd.members, dict) else None
                if t is None:
                    break
        else:
            t = None
        add_ireturn(label, t, parts=_pp)
    # (2026-12-11, I-25) 동적 배열 칸이 리터럴 index(`values[5]`)로 접근되면 원소를 그만큼 넣어야 그 접근이 범위 안이다 —
    #   structure() 가 원소 입력 정보(arrayElements)에 `minLength` 로 합친다(생성기 원소 수 = max(기본, minLength)).
    if _V23_SLOTS and sflow_box[1] is not None:
        for s in slots:
            # (2026-12-24, 검증 62 절 2 — LOG_impl 이어서 99 의 152 칸) 이름 없음은 호출 부분 단위: 칸 글(s.key)만 맞추면 add_ireturn 이
            #   펼친 struct 필드·튜플 원소([k]) 칸은 표에 없어 이름 있는 칸으로 남았다(해석은 그 지점을 _NO_IRETURN 으로 읽지 않는다). 같은 호출
            #   글이 다른 자리에서는 이름 있는 키여도 이름 없음 — 이름 없는 자리에서 다른 도구만 값을 받지 않게(검증 62 절 2)
            if s.kind == "IReturn" and s.ireturnCall in ireturn_unnamed_calls:
                s.siteNamed = True              # (통째) 자리 번호 이름(`글#k`) — 값을 받는다(I127 해결, 예전 unnamed·opaque)
            if s.kind == "IReturn" and s.ireturnCall in ireturn_sigmeta:
                s.ireturnCanon = s.ireturnCall
                s.ireturnSig, s.ireturnReturns = ireturn_sigmeta[s.ireturnCall]
                s.siteLines = [{"contract": c, "fn": f, "line": ln}
                               for c, f, ln in sorted(ireturn_site_lines.get(s.ireturnCall, ()), key=lambda x: (x[0], x[1], x[2] or 0))]
        # 실행 때 찾기 표는 대상 CFG 에 싣는다 — evaluate 의 실행용 사본(pickle)이 그대로 옮긴다(설계 3 절 4)
        fcfg._v23_ireturn_table = dict(ireturn_table_out)
        # (v23 결함 P2 안전 그물) F 밖 상태를 읽거나 쓴 맥락·F 밖 상태가 바뀐 맥락의 셈과 memo 맞음·걸음 수 — sweep 이 행에 싣는다(그물은 0 이어야 한다)
        _sf = sflow_box[0]
        fcfg._v23_p2 = {"net": dict(getattr(_sf, "p2_net", {}) or {}), "hits": sum((getattr(_sf, "hits", None) or {}).values()),
                        "walks": sum((getattr(_sf, "walks", None) or {}).values())} if _sf is not None else None
        fcfg._v23_ireturn_unmatched = list(ireturn_unmatched)
        fcfg._v23_ireturn_mixed = sorted(ireturn_unnamed_calls & ireturn_named_calls)   # (통째) 자리 번호 이름과 이름 있는 글이 같은 호출 부분 — 0 이어야
    finalize_audit([x.key for x in slots])      # (I-31 보완) 감사 기록의 끝 판정 — 칸 목록은 바꾸지 않는다
    if _V23_SLOTS:
        # (2026-12-23 검증 요청, 이어서 57) 출구 불변식 — 밖으로 나가는 글에 내부 표시가 있으면 명시 오류(조용히 지우지 않는다)
        _outs = [("칸", x.key) for x in slots] + [("IReturn 표 키", k) for k in ireturn_table_out.values() if k is not None]
        if conditions_out is not None:
            # (2026-12-26, LOG_impl 이어서 197 검증 (b)) 조건 기록의 모든 필드(text·left·right·expr 나무·written_before …)의 글 — 예전엔 gamma 만 봐서
            #   조건 옮기기 v1 의 text 누출(잎 식별자)을 놓쳤다
            def _cstrs(x):
                if isinstance(x, str):
                    yield x
                elif isinstance(x, dict):
                    for v_ in x.values():
                        yield from _cstrs(v_)
                elif isinstance(x, (list, tuple, set, frozenset)):
                    for v_ in x:
                        yield from _cstrs(v_)
            for c in conditions_out[cond_start:]:
                for k_, v_ in c.items():
                    _outs += [("조건 " + str(k_), t_) for t_ in _cstrs(v_)]
        _leaf_re = _re.compile(r"(?<![\w$])(?:%s)(?![\w$])" % "|".join(sorted(map(_re.escape, cond_leaf_seen)))) if cond_leaf_seen else None
        _bad = [(w, t) for w, t in _outs if leaked_marker(t) or (_leaf_re is not None and w.startswith("조건 ") and _leaf_re.search(t))]
        if _bad:
            _byf = {}
            for w, _t in _bad:
                _byf[w] = _byf.get(w, 0) + 1
            raise InternalMarkerLeak("칸 도출 출구에 내부 표시가 든 글 %d 개(필드별 %s): %s" % (len(_bad), _byf, "; ".join("%s %r" % x for x in _bad[:5])))
    if _V23_SLOTS and sflow_box[1] is not None:
        # (2026-12-23 검증 25 절 (3)(4)) 열쇠 안 IReturn 출처의 단언. 생성기가 indexIReturns 의 이름으로 구체 키를 계산한다
        _irkeys = {x.key for x in slots if x.kind == "IReturn"}
        _bad3 = [(x.key, nm) for x in slots for nm in (getattr(x, "indexIReturns", None) or []) if nm not in _irkeys]
        _bad4 = sorted(k for k in label_ir_box if k not in _add_seen and k not in _expanded)
        if _bad3 or _bad4:
            raise SlotProvenanceError("indexIReturns 가 IReturn 칸 키가 아님 %d 개 %r; label_ir 라벨을 add() 가 받지 못함 %d 개 %r"
                                      % (len(_bad3), _bad3[:5], len(_bad4), _bad4[:5]))
        fcfg._v23_idxir_cmp = list(idxir_cmp)   # 실행 끝 iq_check 에 싣는다(Engine)
    if _V23_SLOTS and audit_out is not None and startflow_out:
        # (v23, SLOT_COVERAGE_DEFINITION §8 — 검증 2026-12-23 조건부 통과) 분류는 StartFlow, 세는 쪽은 옛 scan 의 접근 목록(독립)
        _old_audit = list(audit_out)
        audit_out[:] = _v23_audit(startflow_out[0][0], startflow_out[0][1], _old_audit)
        if len(startflow_out) > 1 and isinstance(startflow_out[1], dict):
            startflow_out[1]["old_audit"] = _old_audit
    for s in slots:
        if s.valueKind != "array":
            continue
        if s.kind == "StateVar" and s.key in stale_roots and s.key not in untrans_genuine and                 getattr(getattr(statevars.get(s.key), "typeInfo", None), "typeCategory", None) == "mapping" and not s.varModeReason:
            # (2026-12-11 사용자 결정, LOG_impl I-29) 27-22 의 먼저 쓰임 판정으로만 남은 mapping 전체 칸 — whole_mapping 과 구별되는 빈칸 사유로
            #   센다(KNOWN_ISSUES I37 — must-write 없이 생기는 과대 partial 이 섞여 있다. 전체 데이터셋에서 건수를 보고 고칠지 정한다).
            s.varModeReason = "진입 시점 키의 index 가 접근 전에 쓰였을 수 있다 — 진입 칸이 그 접근을 덮지 않는다(DECISIONS 27-22)"
        if s.key in dyn_nofmt:
            s.arrayElements = {"noFormat": True}    # (I-27) structure() 가 원소 형식을 붙이지 않는다 → 생성기 unfilled(tool)
            s.varModeReason = "배열 원소 안에 mapping 이 있고 그 접근을 진입 이름으로 옮길 수 없다 — 원소 입력 형식이 받지 못한다(KNOWN_ISSUES I38)"
            continue
        mins = {tp: n for tp, n in dyn_min_len.items() if tp == s.key or tp.startswith(s.key + "[]")}
        if mins:
            s.arrayElements = {"minLengths": mins}
    return slots


def _is_condition_header(code: str) -> bool:
    """body 를 가진 조건 헤더(if/while/for/else-if) — modify 시 in-place(body 보존) 대상.
    require/assert(body 없음)·단순 statement 는 delete+add 로 처리하므로 제외."""
    t = code.strip()
    # (2026-12-04, I27) do-while 꼬리 `} while (c);` — 조건만 바뀐 수정은 in-place. delete+add 로 가면 그 줄의 첫 노드인
    #   do_end 를 지워 루프가 깨진다.
    if _re.match(r"^\}?\s*while\s*\(.*\)\s*;$", t):
        return True
    return ("{" in t) and t.startswith(
        ("if ", "if(", "while ", "while(", "for ", "for(", "else if", "} else if"))


def _struct_enum_body_lines(source: str) -> set:
    """(2026-11-30) source 에서 struct·enum 본문 안(헤더 줄 제외)의 줄 번호(1부터). 문자열·주석 안의 괄호는 건너뛴다."""
    import re as _re
    out, stack, depth_line = set(), [], []
    in_block_comment = False
    for ln, line in enumerate(source.split("\n"), 1):
        if stack and stack[-1]:
            out.add(ln)
        header = bool(_re.match(r"\s*(struct|enum)\b", line))
        i, n = 0, len(line)
        while i < n:
            ch = line[i]
            if in_block_comment:
                if line.startswith("*/", i):
                    in_block_comment = False
                    i += 1
            elif line.startswith("//", i):
                break
            elif line.startswith("/*", i):
                in_block_comment = True
                i += 1
            elif ch in "\"'":
                j = line.find(ch, i + 1)
                i = n if j < 0 else j
            elif ch == "{":
                stack.append(header)
                header = False
            elif ch == "}" and stack:
                stack.pop()
            i += 1
    return out


def _op_line(op) -> int:
    if op is None:
        return -1
    return op["startLine"] if isinstance(op, dict) else op.start


def _op_where(op) -> str:
    if op is None:
        return "?"
    if isinstance(op, dict):
        return f"line {op['startLine']} `{op['code'].strip()[:60]}`"
    return f"{op.event} line {op.start} ({op.kind}) `{op.code.strip()[:60]}`"


class IncrementalSurgeryError(RuntimeError):
    """증분 편집(CFG 수술) 실패 또는 미지원 — fail loud (2026-10-22 사용자 결정: 전체 재빌드 폴백 폐기).
    변경은 후보(세션 사본)에만 적용되므로 실패해도 마지막 정상 상태는 그대로다(EngineSession._run_transaction)."""


def _is_risky_op(op) -> bool:
    """증분 수술 **미지원** 편집 — try-catch / do-while(통삭제 전제) + break/continue 삭제·수정.
    (예전엔 full-rebuild 안전망으로 보냈다. 지금은 IncrementalSurgeryError 로 거부한다.)"""
    t = op.code.strip()
    if op.kind in ("break", "continue", "catch"):
        return True
    return t.startswith(("do ", "do{", "try ", "try{", "} catch", "catch"))


def _values_key(debug_values: dict[str, RangeValue], scope: Optional["Scope"] = None) -> str:
    """(타깃 함수, debug 값 묶음) → states 캐시 키. evaluate 가 심고 verify 가 찾는다.
    ★ (Phase 1a) 스코프 포함 — 예전 키는 값만이라, 다른 함수를 같은 값으로 돌린 states 를 재사용했다."""
    sc = (scope.contract, scope.function) if scope is not None else ("", "")
    return repr((sc, sorted((k, tuple(sorted(v.items()))) for k, v in debug_values.items())))


# ─────────────────────────────────────────────────────────────────────────────
# Root A — 타겟 분석 세션 (결정론 코어)
# ─────────────────────────────────────────────────────────────────────────────


class EngineSession:
    """타겟 1개에 대한 분석 세션.

    내부: SolidityAnalyzer 1개 보유(Analyzer/SolidityAnalyzer.py:13) +
          프로젝트 deps 1회 로드(Dependencies.main.load_project_deps — CLI 와 공용).
          debug 적용은 DebugBatchManager(Analyzer/DebugUnitAnalyzer.py:33) snapshot/restore 로 감쌈.
    """

    def __init__(self, deps_root: Optional[str] = None, exclude: tuple[str, ...] = ()) -> None:
        from Analyzer.SolidityAnalyzer import SolidityAnalyzer
        from Analyzer.DebugUnitAnalyzer import DebugBatchManager

        self._sa = SolidityAnalyzer()
        self._ca = self._sa.contract_analyzer
        self._batch = DebugBatchManager(self._ca, self._ca.snapman)
        # states 보존: interpret_function_cfg_for_debug 내부 restore(Engine.py) 직전에
        #   Engine 이 계산된 states fcfg 를 freeze 하도록 게이트 on.
        self._ca._capture_debug_fcfg = True

        self._scope: Optional[Scope] = None
        # (2026-10-28, 6차 검토 C9) overload 지정용 타깃 파라미터 타입. None 이면 이름만으로 고른다
        #   (= 먼저 등록된 overload). `_last_resolution` 에 무엇이 선택됐는지 남는다.
        self._target_param_types: Optional[list[str]] = None
        self._last_resolution: Optional[dict] = None
        self._slots: dict[str, DebugSlot] = {}  # key → slot (evaluate 가 kind 조회)
        self._last_debug_values: dict[str, RangeValue] = {}  # 마지막 적용 debug 값(verify 재해석용)
        self._last_value_errors: list[Diagnostic] = []       # 마지막 debug 값 입력 오류(Fix A)
        self._last_intent_errors: list[Diagnostic] = []      # 마지막 intent 파싱/처리 오류(Fix B, crash 대신)
        self._intents: list[IntentItem] = []                 # 현재 등록된 intent
        # values_version → freeze 된 fcfg (Stage1 states 캐시). 키는 debug 값 직렬화 해시.
        self._states_cache: dict[str, object] = {}
        self._prev_records: list[dict] = []  # B1 증분 diff 기준 (마지막 적용 records)
        # 프로젝트 단위 deps 로드(@IReturn/cross-contract 해소) — CLI(main.load_dependencies)와 같은 로더.
        #   2026-10-22: DepSpec 이름으로 전역 objectfile 에서 선별 로드하던 방식 폐기(전역 공용 트리 삭제).
        #   deps_root 가 없으면 의존성 없이 동작(타깃이 의존성을 참조하면 분석 시점에 명시적 오류).
        self._deps_root = deps_root
        self._deps_exclude = tuple(exclude)
        self._solc_project = None            # solc 게이트용 의존성 원본 (첫 검사 때 읽는다)
        # (2026-10-22) 에디터의 **현재** 소스 오류. 비어 있지 않으면 엔진 CFG 는 마지막 정상(committed) 버전이고
        #   현재 소스와 다르다 → evaluate/verify 거부. 성공한 업데이트에서 비운다.
        self._editor_errors: list[Diagnostic] = []
        self._load_deps()
        # (2026-10-22) 의존성만 올린 빈 세션 — **직접 바꾸지 않고 사본만 만든다**. 컨트랙트 수준 선언을 지우거나 고친
        #   업데이트는 이 사본 위에서 현재 소스 전체를 새로 분석한다(_run_transaction(fresh=True)).
        self._pristine = (self._sa, self._batch)
        self._sa, self._batch = self._copy_pair(self._pristine)
        self._ca = self._sa.contract_analyzer

    def close(self) -> None:
        """세션 리소스 해제. (현재는 참조 해제만.)"""
        self._states_cache.clear()
        self._scope = None

    # ── 내부 드라이버 (simulate_inputs 의 코드-라인 경로, 콘솔 print 제거) ──────────

    def _apply_code_record(self, code: str, s: int, e: int, ev: str,
                           close_before: bool = False) -> None:
        from Utils.Helper import ParserHelpers
        from Utils.YulHelper import YulParserHelpers
        from Analyzer.EnhancedSolidityVisitor import EnhancedSolidityVisitor
        from Analyzer.EnhancedYulVisitor import EnhancedYulVisitor

        # 프론트 event("update") → 엔진("modify") 매핑
        ev = "modify" if ev == "update" else ev
        self._sa.update_code(s, e, code, ev, close_before)

        if not code.strip():
            return
        ctx = self._ca.get_current_context_type()
        if ctx == "assembly":
            tree = YulParserHelpers.generate_parse_tree(code)
            EnhancedYulVisitor(self._ca).visit(tree)
        else:
            tree = ParserHelpers.generate_parse_tree(code, ctx, True)
            EnhancedSolidityVisitor(self._ca).visit(tree)

    def _select_overload(self, ccf, func: str, param_types: Optional[list[str]]):
        """이름이 같은 FunctionCFG 들 중 하나를 고르고, **어떻게 골랐는지**를 함께 돌려준다.

        `Utils/CFG` 의 저장 구조는 `name → {signature → FunctionCFG}` 라 overload 를 이미 구분하지만,
        `get_function_cfg(name)` 을 param_types 없이 부르면 `next(iter(...))` 로 **먼저 등록된 하나**가
        조용히 선택된다. 호출자가 모호성을 감지할 수 있도록 후보 목록을 항상 싣는다."""
        sub = dict((getattr(ccf, "functions", {}) or {}).get(func) or {})
        if len(sub) <= 1:
            return ccf.get_function_cfg(func), {
                "function": func, "signature": next(iter(sub), None),
                "candidates": list(sub), "selected_by": "unique" if sub else "fallback"}
        if param_types is None:
            sig, fcfg = next(iter(sub.items()))
            return fcfg, {"function": func, "signature": sig, "candidates": list(sub),
                          "selected_by": "first_registered_ambiguous"}
        want = _norm_sig(param_types)
        hits = [(sig, fcfg) for sig, fcfg in sub.items() if _norm_sig(getattr(fcfg, "parameter_types", None) or []) == want]
        if len(hits) == 1:
            sig, fcfg = hits[0]
            return fcfg, {"function": func, "signature": sig, "candidates": list(sub),
                          "selected_by": "param_types"}
        if len(hits) > 1:
            raise ValueError(f"target function '{func}{want}' is ambiguous after type normalization — "
                             f"candidates: {', '.join(s for s, _ in hits)}")
        # 타입 어휘가 달라 못 맞춘 경우라도 인자 개수로 유일하게 좁혀지면 그걸로 본다.
        by_arity = [(s, f) for s, f in sub.items()
                    if len(getattr(f, "parameter_types", None) or []) == len(param_types)]
        if len(by_arity) == 1:
            sig, fcfg = by_arity[0]
            return fcfg, {"function": func, "signature": sig, "candidates": list(sub),
                          "selected_by": "arity"}
        raise ValueError(f"target function '{func}{want}' matches no overload — "
                         f"candidates: {', '.join(sub) or '(none)'}")

    def _resolve_fcfg(self, contract: Optional[str], func: Optional[str],
                      param_types: Optional[list[str]] = None):
        """타겟 FunctionCFG 회수. contract/func 미지정 시 단일 후보를 추정.

        ★ (2026-10-28, 6차 검토 C9) 예전엔 이름만 넘겨 overload 중 먼저 등록된 하나가 **조용히**
          선택됐다. 데이터셋 실측(DAppSCAN 옵션 2′): T1 2,602 중 26개 이름에 56개 정의가 몰려 있어
          30개 정의는 이름만으로 도달할 수 없고, 결과가 엉뚱한 시그니처에 귀속된다.
          `param_types`(없으면 세션에 설정된 `_target_param_types`)로 시그니처를 지정할 수 있다."""
        if param_types is None:
            param_types = self._target_param_types
        cfgs = self._ca.contract_cfgs
        # (2026-10-23) 명시한 컨트랙트·함수가 없으면 오류. 예전엔 fcfg=None 을 돌려 evaluate/verify 가 **빈 결과**(노드 0개)를
        #   냈다 — 케이스 메타데이터의 컨트랙트 이름이 틀린 51_H_02·60_H_01 이 오류 없이 판정 None 이었다.
        if contract is not None and contract not in cfgs:
            raise ValueError(f"target contract '{contract}' is not defined in the analyzed source")
        if contract is not None and func is not None:
            ccf0 = cfgs[contract]
            if ccf0.get_function_cfg(func) is None:
                raise ValueError(f"target function '{contract}.{func}' is not defined")
        if contract is None:
            # 의존성으로 로드된 ifc_/lib_/con_ 제외하고, 입력으로 빌드된 컨트랙트 우선.
            candidates = [c for c in cfgs if c not in getattr(self._ca, "interface_names", set())]
            contract = candidates[-1] if candidates else (next(iter(cfgs), None))
        ccf = cfgs.get(contract)
        if ccf is None:
            self._last_resolution = None
            return contract, func, None
        if func is None:
            names = [n for n, _ in ccf.iter_all_functions()] if hasattr(ccf, "iter_all_functions") else list(getattr(ccf, "functions", {}))
            func = names[-1] if names else None
        if not func:
            self._last_resolution = None
            return contract, func, None
        fcfg, res = self._select_overload(ccf, func, param_types)
        self._last_resolution = {"contract": contract, **res}
        return contract, func, fcfg

    def target_resolution(self) -> Optional[dict]:
        """마지막 타깃 해석 기록 — `{contract, function, signature, candidates, selected_by}`.
        `selected_by == "first_registered_ambiguous"` 면 overload 가 여럿인데 이름만으로 골랐다는 뜻이다
        (실험 하네스가 이 경우를 결과에 표시해야 한다)."""
        return self._last_resolution

    def _set_context(self, fcfg, contract: str, func: str) -> None:
        """타겟 함수 컨텍스트 수동 설정 (어노테이션을 소스에 삽입하지 않음 = 라인 밀림 없음)."""
        self._ca.current_target_contract = contract
        self._ca.current_target_function = func
        self._ca.current_target_function_param_types = getattr(fcfg, "parameter_types", None)
        self._ca.current_target_function_cfg = fcfg
        self._ca.current_edit_event = "add"
        body_lines = [n.src_line for n in fcfg.graph.nodes() if getattr(n, "src_line", None)]
        line = max(body_lines) if body_lines else 1
        self._ca.current_start_line = line
        self._sa.current_start_line = line

    def _attach_intents(self, fcfg, intents: list[IntentItem]) -> None:
        """intent 를 live CFG 노드에 등록(파싱→process_during/process_post). 매번 fresh.
        @During = 라인의 노드, @Post = exit 노드. 소스 삽입 없음(컨텍스트 수동)."""
        from Utils.Helper import ParserHelpers
        from Analyzer.EnhancedSolidityVisitor import EnhancedSolidityVisitor

        # 기존 intent 비우기 (노드 + exit)
        for n in fcfg.graph.nodes():
            if hasattr(n, "intents"):
                n.intents = []
        # Fix B: intent 하나의 파싱/처리 실패가 전체 요청을 500 으로 죽이지 않게 per-intent 격리.
        #   (debug 값 경로 _queue_debug_values 와 대칭 — 실패는 diagnostic 으로 수집·skip.)
        errors: list[Diagnostic] = []
        for it in intents:
            kw = "@During" if it.scopeKind == "During" else "@Post"
            if it.line is not None:
                self._ca.current_start_line = it.line
            code = f"{kw} {it.text}"
            try:
                tree = ParserHelpers.generate_parse_tree(code, "intentUnit")
                v = EnhancedSolidityVisitor(self._ca)
                v.intent_target = fcfg          # (2026-10-22) @Post = 이 함수의 EXIT, @During = 이 함수 안의 그 줄 노드
                v.visit(tree)
            except Exception as e:  # 파싱실패(문법위반)·처리실패 모두 흡수
                errors.append(Diagnostic(line=(it.line or 0),
                                         message=f"intent 무시됨 ({kw} {it.text}): {e}"))
        self._last_intent_errors = errors

    def _queue_debug_values(self, debug_values: dict[str, RangeValue]) -> int:
        """debug 값 → 캐논 어노테이션 라인 → batch. 적용 개수 반환.
        빈 경계는 슬롯 타입으로 치환(Fix B), 파싱 실패는 _last_value_errors 에 수집(Fix A, crash 대신)."""
        from Utils.Helper import ParserHelpers
        self._batch.reset()
        applied = 0
        errors: list[Diagnostic] = []
        self._queued_keys = []
        # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.4) "한 mapping 에 한 방식(섞기 금지)" 폐지 — 모든 키가 진입 시점의 구체 칸 하나로
        #   풀리므로(규칙 B, Storage.assume_select) 섞어도 두 키는 반드시 같은 칸이거나 반드시 다른 칸이다. 같은 칸이면 값 검사.
        # (2026-10-23) 디버그 입력은 **동시에** 성립하는 진입 제약이다 — 인덱스 슬롯(`m[i]`)이 위치를 고를 때 선택자(`i`)의
        #   입력값이 이미 놓여 있어야 한다. 접근 경로가 얕은 것부터(`[` 개수) 놓아 입력 순서와 무관하게 만든다.
        for key, val in sorted((debug_values or {}).items(), key=lambda kv: kv[0].count("[")):
            slot = self.match_slot(key)
            if slot is not None and slot.key != key and slot.kind != "IReturn":
                # (2026-12-23 검증 32 절) 칸에 맞춰진 바꾼 열쇠(바꾼 index·원소 키)는 파싱한 식으로 접근의 바탕을 본다 — 리터럴·호출 결과·
                #   괄호 식 위의 `[ ]`·`.멤버`(`m[5[i]]`)는 입력 오류. 예전엔 해석기까지 가서 AttributeError 로 멈췄다. 칸에 맞지 않는 열쇠는
                #   해석기로 가지 않으므로 아래 "디버그 슬롯이 아니다" 그대로
                _kerr = self._key_text_error(key)
                if _kerr is not None:
                    errors.append(Diagnostic(line=0, severity="error", message=f"{key}: 열쇠 글을 읽을 수 없다 — {_kerr}"))
                    continue
            # (통째 고침, 2026-12-26 사용자 결정 — I127 해결) 자리 번호 이름 칸(siteNamed)도 값을 받는다. 예전의 "이름 없는 외부 반환값" 입력 거부를 지웠다.
            if slot is not None and (err := _value_kind_error(val, slot)) is not None:
                errors.append(Diagnostic(line=0, message=f"{key}: {err}", severity="error"))
                continue
            if slot is not None and slot.container and key.endswith(".length") and val.get("t") == "interval" \
                    and not _single_interval(val) and (str(val.get("lo", "")).strip() or str(val.get("hi", "")).strip()):
                # (2026-12-23) 배열 길이 칸(빈 배열 = `.length = 0`)은 값 하나 — 범위는 진단(예전엔 해석기의 ValueError 로 evaluate 가 멈췄다)
                errors.append(Diagnostic(line=0, severity="error", message=f"{key}: 배열 길이는 값 하나로 입력한다"))
                continue
            if _value_text(val) is None or (val.get("t") == "interval" and not str(val.get("lo", "")).strip()
                                            and not str(val.get("hi", "")).strip()):
                continue                                  # 빈 칸 = 입력 안 함
            if slot is None:
                if _V23_DIAG_IGNORE_NONSLOT:
                    _diag_log_nonslot(self, key)
                    continue                          # (v23 분류용 진단 스위치 — 기본 꺼짐) 칸이 아닌 입력을 거부 대신 무시한다. 본 폴더에는 넣지 않는다
                errors.append(Diagnostic(line=0, message=f"{key}: 이 함수의 디버그 슬롯이 아니다", severity="error"))
                continue
            if slot.container and key == slot.key and not slot.varMode and slot.varModeReason:
                errors.append(Diagnostic(line=0, severity="error",
                                         message=f"{key}: 변수 방식으로 입력할 수 없다 ({slot.varModeReason}) — 칸을 지정해 입력"))
                continue
            if slot.key == key and slot.requiresIndex:
                errors.append(Diagnostic(line=0, severity="error",
                                         message=f"{key}: 인덱스가 함수 지역변수라 진입 시점 값이 없다 — 구체 인덱스로 지정"))
                continue
            # (2026-12-02, 규칙 A) 인덱스 변수(mapping 키 값에 영향을 주는 진입 이름)는 값 하나로만 — 범위면 이 입력만 거부
            _ivn = key if slot.kind == "GlobalVar" else _parse_label(key)[0]
            _ivk = None
            if slot.kind in ("StateVar", "Param", "GlobalVar") and val.get("t") == "interval" and not _single_interval(val):
                self._ensure_index_vars()               # (2026-12-02) 지연 계산 — 범위 입력이 실제로 올 때만
                _ivk = self._index_kind_of(key, slot.kind)
            if _ivk:
                errors.append(Diagnostic(line=0, severity="error", inputVerdict="Invalid", inputReason="index_var_range",
                                         message=f"{key}: `{_ivn}` 는 mapping 키 값에 영향을 주는 인덱스 변수라 값 하나로만 입력한다"
                                                 f"(규칙 A, 경로: {_ivk})"))
                continue
            text, err = _debug_value_text(val, slot)
            if err is not None:
                errors.append(Diagnostic(line=(slot.line if slot and slot.line else 0),
                                         message=f"{key}: {err}", severity="error"))
                continue
            if text is None:
                continue
            kw = _KIND_KW.get(slot.kind if slot else "Param", "@Param")
            if slot is not None and slot.kind == "IReturn" and _V23_SLOTS and slot.ireturnCall is not None:
                # (v23, 검증 2026-12-23 — 결함 B (나)) 칸 이름은 소스 식이 아니라 엔진이 지은 이름이다 — 호출 부분 키를 hex 리터럴(UTF-8 바이트)로
                #   그대로 싣고 꼬리(.멤버·[k])만 기존 문법으로 붙인다. 입력 문법이 받는 쪽 꼴(호출·삼항·식이 든 캐스트)을 다시 읽지 않는다.
                line = f'{kw} hex"{slot.ireturnCall.encode("utf-8").hex()}"{slot.ireturnTail or ""} = {text}'
            else:
                line = f"{kw} {key} = {text}"
            # (2026-10-25) 입력 문법으로 읽을 수 없는 키는 그 슬롯의 입력 오류 — 예전엔 파서가 출력만 하고 진행해 visitor 가 죽었다.
            syn = ParserHelpers.annotation_syntax_errors(line)
            if syn:
                errors.append(Diagnostic(line=(slot.line if slot and slot.line else 0), severity="error",
                                         message=f"{key}: 디버그 입력 문법으로 읽을 수 없는 키다 ({'; '.join(syn)})"))
                continue
            self._batch.add(line)
            self._queued_keys.append(key)
            applied += 1
        self._last_value_errors = errors
        return applied

    def _interpret(self):
        """현재 _last_debug_values + _intents 로 1회 해석(P1) → freeze 된 states fcfg 반환.
        intent 는 노드에 attach 돼 해석 중 inline 검증 → analysis_per_line 에 verdict 기록.
        debug 값이 하나도 없으면 (None, None) — states/verdict 없음(프론트는 auto-fill 유도)."""
        sc = self._scope or Scope(contract="", function="")
        contract, func, fcfg = self._resolve_fcfg(sc.contract or None, sc.function or None)
        if fcfg is None:
            return None, None
        self._scope = Scope(contract=contract or "", function=func or "")
        self._set_context(fcfg, contract, func)
        self._attach_intents(fcfg, self._intents)

        applied = self._queue_debug_values(self._last_debug_values)
        self._last_applied = applied
        # (2026-12-26 사용자 결정 — 이어서 187 "응 그렇게 진행해줘", 이어서 190 "응 그렇게 미지원으로 하고 회귀에 같이 넣자") 대상 함수 자신의 storage 참조
        #   파라미터를 거치는 접근(읽기·쓰기·넘기기)이 있으면 입력과 상관없이 해석하지 않고 명시적으로 멈춘다(실험에서는 "지원 안 됨").
        #   예전(이어서 187)엔 가리킬 곳을 고르면 해석했다 — 무엇은 되고 무엇은 안 되는 것이 일관되지 않아 고르기를 지웠다(사용자). 입력 오류가 있어도
        #   멈춤이 먼저다(그 함수는 어떤 입력으로도 해석하지 않는다). 쓰지 않는 storage 파라미터는 멈추지 않는다(해석기 open_params).
        _unb = _storage_params_used(fcfg)
        if _unb:
            from Utils.Errors import StorageParamUnbound
            raise StorageParamUnbound(_unb, func or getattr(fcfg, "function_name", "") or "")
        if applied == 0 and self._last_value_errors:
            # 넣은 값이 전부 입력 오류 — 조용히 ⊤ 로 실행하지 않는다(오류만 보인다)
            return fcfg, None
        _w = self._index_warning() if getattr(self, "_index_vars", None) is not None else None
        if _w is not None:
            self._last_value_errors.append(_w)
        # (2026-11-27) 입력 0개(오류 없음) = 모든 진입 값 ⊤ 로 해석한다. 예전엔 해석하지 않았다.

        self._ca._frozen_debug_fcfg = None
        self._batch.flush(target=fcfg)  # interpret(P1): states 계산 + inline intent 검증 → (restore 직전 freeze)
        # (2026-12-01) 키 단위로 거부된 입력 → 진단(판정·사유). 나머지 입력은 적용된 상태로 해석됐다.
        rej = getattr(self._batch, "rejected", {}) or {}
        for i in sorted(rej):
            ex = rej[i]
            key = self._queued_keys[i] if i < len(self._queued_keys) else "?"
            self._last_value_errors.append(Diagnostic(line=0, severity="error", message=f"{key}: {ex}",
                                                      inputVerdict=ex.verdict, inputReason=ex.reason))
        self._last_applied = applied - len(rej)
        frozen = getattr(self._ca, "_frozen_debug_fcfg", None)
        if frozen is None:
            # fail-loud: freeze 안 됐으면 states 없음 → baseline 으로 덮지 않고 에러.
            raise RuntimeError(
                "interpret: 계산된 states freeze 실패(_frozen_debug_fcfg=None). "
                "_capture_debug_fcfg 게이트 확인.")
        return fcfg, frozen

    # ── 결정론 코어 ──────────────────────────────────────────────────────────

    def set_target_param_types(self, param_types: Optional[list[str]]) -> None:
        """타깃 overload 를 시그니처로 못박는다(6차 검토 C9). `None` 이면 이름만으로 고른다
        (= 먼저 등록된 overload). 세션 상태라 명시적으로 지워야 하므로, 요청마다 타깃을 싣는
        호출자(HTTP 서버·실험 하네스)는 **매 요청 호출**해 이전 타깃의 값이 남지 않게 한다."""
        self._target_param_types = list(param_types) if param_types is not None else None

    def analyze(self, records: list[Record],
                contract: Optional[str] = None, func: Optional[str] = None,
                intents: Optional[list] = None,
                param_types: Optional[list[str]] = None, source: Optional[str] = None) -> Structure:
        """편집 delta records 를 누적 적용 → CFG 구조 + 빈 debug 슬롯. 값/상태 없음. [코드 편집 트리거]

        입력 모델 (delta fragment, full-slice 아님):
          * records = 최신 편집 delta (Monaco onChange → (startLine,endLine,code,event) 어댑터 산출).
            키 입력 = 작은 fragment, paste = multi-line record 여러 개. 세션이 누적 코드를 보유.
          * 통일 경로: slice_solidity(Dependencies/main.py:53) record 형식과 동일 → update_code 증분 적용.
            = SolQDebug 증분("quick") 강점 유지. full-slice-per-change 는 그 강점을 버리므로 안 함.

        게이트: 이 진입점에는 없다(전체 소스가 아니라 records 를 받는다) — `analyze_source`·`update` 가 검사한다.

        실배선:
          * records 를 update_code(SolidityAnalyzer.py:40) 경로로 적용해 visitor 가 CFG 구성.
          * CFG 구조 추출: line_info[ln]["cfg_nodes"], CFGNode flags/cond_type/edges(Utils/CFG.py).
          * debug_slots 도출(값 이전, 구조적):
              StateVar = 상태변수 선언, Param = 함수 파라미터,
              GlobalVar = static 화이트리스트, IReturn = 인터페이스 호출 statement 등장.
          * 이 단계 nodes.state 는 빈 dict (값은 evaluate 가 채움).
        주의: 어노테이션 라인은 records 에 없음. 슬롯 line 부착점은 CFGNode.src_line 으로 프론트가 유도.
        """
        # fail-loud: 드라이버 에러는 그대로 전파. 유저 코드 syntax 검증은 별도(추후 ANTLR
        #   게이트가 누적 코드 파스 실패를 diagnostics 로 산출 — 버그 숨기는 catch-all 아님).
        def apply(cur):
            if source is not None:              # 줄 분석 전에 선언을 모은다(records 만 받으면 뒤에 선언된 타입을 모른다)
                predeclare(self._sa, source)
            for rec in records:
                cur["op"] = rec
                self._apply_code_record(rec["code"], rec["startLine"], rec["endLine"], rec["event"],
                                        rec.get("closeBefore", False))
        if intents is not None:
            self._intents = list(intents)       # (2026-10-23, M8) 슬롯 도출이 intent 가 참조하는 진입 값도 본다
        if param_types is not None:
            self.set_target_param_types(param_types)
        errs = self._run_transaction(apply)
        if errs:
            # 사용자 소스 오류 — 아무것도 반영하지 않는다(committed = 빈 세션). 다음 update 가 [] 와 diff 한다.
            self._editor_errors = errs
            return self.structure(contract, func, errs)
        self._prev_records = list(records)  # B1 증분 diff 기준 (= committed records)
        self._editor_errors = []
        # 코드 변경 → 이전 states 캐시 전부 무효화 (analyze→evaluate→verify 체인 종속).
        self._states_cache.clear()
        return self.structure(contract, func, [])

    def analyze_source(self, source: str, contract: Optional[str] = None,
                       func: Optional[str] = None, intents: Optional[list] = None,
                       param_types: Optional[list[str]] = None) -> Structure:
        """전체 소스 → slice → analyze. 슬라이스 단계의 입력 전제 위반(SourceError)도 진단으로 돌려준다."""
        from Dependencies.main import slice_solidity
        if param_types is not None:
            self.set_target_param_types(param_types)
        errs = self._compile_errors(source)
        if errs:
            self._editor_errors = errs
            return self.structure(contract, func, errs)
        try:
            records = slice_solidity(source)
        except SourceError as ex:
            self._editor_errors = [Diagnostic(line=ex.line if ex.line is not None else -1,
                                              message=str(ex), category="semantic")]
            return self.structure(contract, func, self._editor_errors)
        return self.analyze(records, contract=contract, func=func, intents=intents, source=source)

    def set_intents(self, intents: list, contract: Optional[str] = None, func: Optional[str] = None) -> Structure:
        """(2026-10-23, M8) intent 만 바뀌었을 때 — CFG 는 그대로, 슬롯만 다시 도출한다(intent 가 참조하는 진입 값 슬롯)."""
        self._intents = list(intents or [])
        return self.structure(contract, func, list(getattr(self, "_editor_errors", []) or []))

    def structure(self, contract: Optional[str] = None, func: Optional[str] = None,
                  diagnostics: Optional[list] = None) -> Structure:
        """현재 세션 상태(fcfg)를 Structure 로 직렬화. analyze/update 후 공용."""
        if diagnostics and contract is not None and contract not in self._ca.contract_cfgs:
            # 소스 오류로 아무것도 반영되지 않은 상태(빈 committed) — 대상이 없는 이유는 진단이 설명한다
            self._scope = Scope(contract=contract, function=func or "")
            return Structure(scope=self._scope, cfg=CFG(entry="ENTRY", exit="EXIT"),
                             debug_slots=[], diagnostics=list(diagnostics))
        contract, func, fcfg = self._resolve_fcfg(contract, func)
        self._scope = Scope(contract=contract or "", function=func or "")
        diags = diagnostics or []
        if fcfg is None:
            return Structure(scope=self._scope, cfg=CFG(entry="ENTRY", exit="EXIT"),
                             debug_slots=[], diagnostics=diags)
        cfg = _serialize_cfg(fcfg, self._ca.recorder, with_states=False,
                             code_lines=self._sa.full_code_lines)
        ccf = self._ca.contract_cfgs.get(contract) if contract else None
        # 이 함수의 소스 텍스트만 슬라이스(상태변수/글로벌 사용 판정용) — 함수 CFG 라인 스팬 기준.
        body_lines = [n.src_line for n in fcfg.graph.nodes() if getattr(n, "src_line", None)]
        lo_ln, hi_ln = (min(body_lines), max(body_lines)) if body_lines else (0, 1 << 30)
        func_src = "\n".join(r.get("code", "") for r in self._prev_records
                             if lo_ln <= r.get("startLine", -1) <= hi_ln)
        self._entry_conditions = []
        self._entry_condition_errors = []       # (2026-12-26, 이어서 197) 조건 모으기가 멈춘 조건 노드와 까닭 — entry_condition_errors()
        self._slot_audit = []                   # (2026-12-11, I-31) 칸 덮기 감사 — slot_audit()
        self._yul_static = []                   # (2026-12-12, DECISIONS 27-41) footprint 의 해석기 거부 Yul — yul_static()
        self._start_flow = []                   # (v23) 이름 맥락 Γ 의 결과 (StartFlow, 대상 문맥) — 시험이 본다
        slots = _derive_debug_slots(fcfg, ccf, func_src, func or "",
                                    interface_names=getattr(self._ca, "interface_names", None),
                                    contract_cfgs=getattr(self._ca, "contract_cfgs", None), an=self._ca,
                                    intent_texts=[getattr(i, "text", "") for i in (getattr(self, "_intents", None) or [])],
                                    conditions_out=self._entry_conditions, audit_out=self._slot_audit,
                                    yul_out=self._yul_static, startflow_out=self._start_flow,
                                    cond_errors_out=self._entry_condition_errors,
                                    cond_site_prefix=_cond_site_prefix(self._source_texts()))
        # (2026-12-01) 배열 전체 슬롯에 원소 입력 정보 — match_slot 이 `key[0]`·`key[1].a` 를 원소 슬롯으로 받는다
        self._whole_types = {}
        self._root_types = {}
        roots ={**{k: v for k, v in _all_state_vars(ccf, getattr(self._ca, "contract_cfgs", None)).items()},
                 **(getattr(fcfg, "related_variables", {}) or {})} if ccf is not None else                 dict(getattr(fcfg, "related_variables", {}) or {})
        for _r, _o in roots.items():
            _t = getattr(_o, "typeInfo", None)
            if _t is not None and getattr(_t, "typeCategory", None) in ("array", "mapping", "struct"):
                self._root_types[_r] = _t
        for sl in slots:
            if sl.valueKind != "array":
                continue
            if sl.kind == "IReturn":
                continue                        # (v23, 2026-12-23) IReturn 배열의 원소 형식은 칸 도출(add_ireturn)이 반환 타입으로 실었다
            pre = sl.arrayElements or {}        # (I-25) 칸 도출이 붙인 `minLength`(리터럴 index 접근)
            sl.arrayElements = None
            _r, _accs = _parse_label(sl.key)
            if _accs:
                # (2026-12-04 사용자 승인, D1) 경로 끝의 배열(`accountAssets[redeemer]`, `s.members._inner._values`)에도 원소·길이 입력 —
                #   match_slot(_element_slot)은 이미 그 원소 키를 받는다. 예전엔 루트 배열에만 붙여 경로 배열은 채울 수 없는 칸
                #   ("mapping 전체 슬롯" 사유)으로 남았다. 경로의 index 가 진입 시점에 정해질 때만(지역변수·호출 index 는 기존 사유).
                if sl.requiresIndex or getattr(sl, "varModeReason", None) or _r not in self._root_types:
                    continue
                t = _type_at(self._root_types[_r], _accs)
            else:
                t = getattr(roots.get(sl.key), "typeInfo", None)
                if t is not None and getattr(t, "typeCategory", None) in ("array", "mapping"):
                    self._whole_types[sl.key] = t
            if t is not None and getattr(t, "typeCategory", None) == "array" and not pre.get("noFormat"):
                # (I-27) 원소 입력 형식 — 원소 안 배열까지(subArrays, 원소마다 다시 + 로), 리터럴 index 접근의 최소 원소 수(minLength)
                sch = _array_schema(t, mins=pre.get("minLengths") or {}, tmpl=sl.key)
                if sch is not None and (sch["leaves"] or sch["subArrays"]):
                    sl.arrayElements = sch
        # (2026-12-02, 사용자 승인) 규칙 A 인덱스 변수 분석은 지연 계산 — structure 에서 돌리지 않는다.
        #   범위 입력이 정수 슬롯에 실제로 들어올 때(_queue_debug_values) 또는 index_vars_info() 를 부를 때 한 번 계산해 캐시한다.
        #   생성기는 index_vars_info() 를 오프라인으로 불러 결과를 케이스와 함께 저장한다(디버깅 지연 측정에 넣지 않는다).
        self._index_ctx = (fcfg, ccf, slots)
        self._index_vars = None
        self._index_kinds = False
        self._index_unknown = []
        self._index_ms = 0.0
        self._slots = {s.key: s for s in slots}
        self._slot_locals = _declared_locals(fcfg) - set(getattr(fcfg, "parameters", []) or [])
        return Structure(scope=self._scope, cfg=cfg, debug_slots=slots, diagnostics=diags)

    def yul_static(self) -> list:
        """(2026-12-12 사용자 결정, DECISIONS 27-41) 마지막 structure() 의 footprint(칸 도출이 따라간 callee, 깊이 ≤ 6)에서 해석기가
        거부할 Yul 항목 [{fn, kind, what}] — 같은 (fn, kind, what) 은 한 번. 비어 있지 않으면 그 함수는 정적으로 unsupported(yul)."""
        seen, out = set(), []
        for r in getattr(self, "_yul_static", None) or []:
            k = (r["fn"], r["kind"], r["what"])
            if k not in seen:
                seen.add(k)
                out.append(dict(r))
        return out

    def slot_audit(self) -> list:
        """(2026-12-11 사용자 승인, LOG_impl I-31 — evaluation/SLOT_COVERAGE_DEFINITION.md §4) 마지막 structure() 의 칸 덮기 감사 기록.
        [{kind, fn, text, detail}] — kind 가 `dropped_` 로 시작하면 정의 §3 의 덮기 규칙을 어긴 자리(칸도 빈칸 표시도 없는 storage 접근).
        같은 (kind, fn, text) 는 한 번만(호출 문맥·포인터 변형마다 같은 접근이 여러 번 기록된다)."""
        seen, out = set(), []
        for r in getattr(self, "_slot_audit", None) or []:
            # (v23 감사 §8) 한 읽기가 여러 칸을 덮으면(후보가 여럿인 포인터) 칸마다 한 줄 — detail 까지 열쇠에 넣는다
            k = (r["kind"], r["fn"], r["text"]) + ((str(r.get("detail")),) if _V23_SLOTS else ())
            if k not in seen:
                seen.add(k)
                out.append(dict(r))
        return out

    def index_vars_info(self) -> dict:
        """(2026-12-02) 마지막 structure 함수의 규칙 A 인덱스 변수 — {"vars": {이름: direct|data|control}, "unknown": [...], "ms": 계산 시간}.
        경로 종류까지 계산하고 슬롯에 `indexVar` 를 표시한다. 생성기·화면용(지연 계산, 결과 캐시)."""
        self._ensure_index_vars(kinds=True)
        return {"vars": dict(self._index_vars or {}), "unknown": list(self._index_unknown or []), "ms": self._index_ms}

    def _index_warning(self) -> Optional[Diagnostic]:
        if not getattr(self, "_index_unknown", None):
            return None
        # (2026-12-02, 검토 라운드 11) 규칙 A 분류가 완전하지 않다 — 인덱스 변수 표시·범위 거부가 빠졌을 수 있다
        return Diagnostic(line=0, severity="warning", category="semantic",
                          message="규칙 A 인덱스 변수 분석이 따라가지 못한 곳이 있다(인덱스 변수가 빠졌을 수 있음): "
                                  + "; ".join(self._index_unknown[:5]) + (" …" if len(self._index_unknown) > 5 else ""))

    def _ensure_index_vars(self, kinds: bool = False) -> None:
        """지연 계산. kinds=False 면 입력 거부에 필요한 전체 분석만, True 면 경로 종류(직접·데이터)까지."""
        ctx = getattr(self, "_index_ctx", None)
        if ctx is None:
            self._index_vars = self._index_vars or {}
            return
        if self._index_vars is not None and (self._index_kinds or not kinds):
            return
        self._mark_index_vars(*ctx, kinds=kinds)

    def _mark_index_vars(self, fcfg, ccf, slots, kinds: bool = True) -> None:
        """(2026-12-02, INPUT_KEY_MODEL_DESIGN §3.1 규칙 A) 인덱스 변수 분석(Analyzer/IndexDeps — 함수 단위 요약) → 슬롯에 `indexVar` 표시.
        전체(제어 포함) 분석 하나로 인덱스 변수를 정한다. kinds 면 직접(지역변수를 따라가지 않음)·데이터(제어 없음)도 돌려 경로 종류를
        가장 앞 단계로 매긴다(전체가 비면 건너뜀). kinds 가 아니면 종류는 "index". 캐시는 이 structure 안에서만."""
        import time as _time
        from Analyzer.IndexDeps import IndexDepAnalyzer, entry_name
        t0 = _time.perf_counter()
        prev_full = None if self._index_vars is None else set(self._index_vars)
        self._index_vars = {}
        if fcfg is None:
            self._index_kinds = True
            return
        cfgs = getattr(self._ca, "contract_cfgs", None) or {}
        statevars = {k: v for k, v in _all_state_vars(ccf, cfgs).items() if not getattr(v, "isConstant", False)}
        libs = dict(getattr(self._ca, "library_cfgs", {}) or {})
        ev = getattr(self._ca, "evaluator", None)

        def find_mod(name):
            if ccf is None:
                return None
            m = ccf.get_function_cfg(name)
            if m is None:
                m = self._ca._find_in_ancestors(ccf, name)
            return m if getattr(m, "function_type", None) == "modifier" else None

        cache: dict = getattr(self, "_index_cache", None) if prev_full is not None else None
        if cache is None:
            cache = self._index_cache = {}
        unknown = set(self._index_unknown or [])

        def run(follow, ctl):
            a = IndexDepAnalyzer(ccf, cfgs, libs, ev, statevars, find_modifier=find_mod, cache=cache,
                                 follow_locals=follow, with_control=ctl)
            r = {entry_name(n) for n in a.index_vars(fcfg)}
            unknown.update(a.unknown)
            return r
        # 전체(입력 거부에 필요한 것) 먼저 — 비면 경로 종류 분석(직접·데이터)은 건너뛴다
        full = prev_full if prev_full is not None else run(True, True)
        direct = run(False, False) if (full and kinds) else set()
        data = run(True, False) if (full and kinds) else set()
        for nm in sorted(full):                 # (I-71) 키 순서 = 이름순 — set 순회(해시 시드)를 따르지 않게(케이스 바이트 재현)
            self._index_vars[nm] = ("index" if not kinds else
                                    "direct" if nm in direct else ("data" if nm in data else "control"))
        self._index_kinds = kinds
        if kinds:
            for s in slots:
                if s.kind in ("StateVar", "Param", "GlobalVar"):
                    k = self._index_kind_of(s.key, s.kind)
                    if k:
                        s.indexVar = k
        self._index_unknown = sorted(unknown)
        self._index_ms = (self._index_ms or 0.0) + (_time.perf_counter() - t0) * 1000

    def _index_kind_of(self, key: str, kind: str) -> Optional[str]:
        """(2026-12-02) 키가 인덱스 변수(경로 단위 — `markets.isListed`, `x`, `msg.sender`) 의 일부이거나 그것을 품으면 그 경로 종류.
        index 는 무시하고 멤버 경로로 비교한다(`markets[a].isListed` ~ `markets.isListed`)."""
        ivs = getattr(self, "_index_vars", {}) or {}
        if not ivs:
            return None
        if kind == "GlobalVar":
            return ivs.get(key)
        r, accs = _parse_label(key)
        if r is None:
            return None
        path = r + "".join("." + x for k, x in accs if k == "member")
        best = None
        for nm, k in ivs.items():
            if path == nm or path.startswith(nm + ".") or nm.startswith(path + "."):
                if best is None or ("direct", "data", "control", "index").index(k) < ("direct", "data", "control", "index").index(best):
                    best = k
        return best

    def ireturn_sites(self) -> Optional[list]:
        """(④ D-1, 검증 61 절 2 — LOG_impl I-218 이어서 95) 마지막 structure 의 IReturn 자리 표(_ireturn_site_rows) — 입력 생성기가 칸 키를 AST 호출 자리와
        짝 맞출 때 쓴다(칸 이름은 엔진 것 그대로, 값은 생성기가 AST·EVM 규칙으로 — 27-15). None = 표가 없다(v23 칸 도출 결과가 없음) — 생성기는 명시 실패로 센다."""
        sfl = getattr(self, "_start_flow", None)      # [(StartFlow, 대상 문맥), {"old": …}] — 첫 원소가 걸음 결과(test_slot_audit 와 같게)
        if not sfl or not isinstance(sfl[0], tuple) or sfl[0][1] is None:
            return None
        return _ireturn_site_rows(sfl[0][1])

    def entry_conditions(self) -> list:
        """(2026-12-01, D1) 마지막 structure 가 모은 조건식 원자들(타깃 진입 이름) — 입력 생성기의 경계값 분석 재료."""
        return list(getattr(self, "_entry_conditions", []) or [])

    def entry_condition_errors(self) -> list:
        """(2026-12-26, LOG_impl 이어서 197) 마지막 structure 에서 조건 모으기가 멈춘 조건 노드 — [{fn, line, kind, depth, exc, msg}].
        빈 목록이어야 한다. 예전엔 부르는 자리가 예외를 삼켜 그 노드의 조건이 말없이 빠졌다(입력 생성기의 경계값 재료가 줄어듦)."""
        return list(getattr(self, "_entry_condition_errors", []) or [])


    def match_slot(self, key: str) -> Optional[DebugSlot]:
        """디버그 입력 키 → 슬롯. 슬롯 키 그대로이거나, 경로 슬롯의 **인덱스 자리만** 바꾼 키면 그 템플릿 슬롯
        (2026-10-23 사용자 결정 — 진입 시점 이름 허용). 바꾼 인덱스 = 타깃 함수 **진입 시점에 부작용 없이 평가되는 식**:
        리터럴·파라미터·상태변수·전역·형 변환과 그 접근식(`[0]`, `[_token]`, `[address(vaderPairs[0])]`). 지역변수(진입 시점에
        값이 없다)·형 변환이 아닌 호출·`++`/대입은 거부. 의미: 그 식의 **진입 시점 값**이 고르는 위치에 대한 제약이다
        (프로그램이 뒤에 선택자를 바꿔도 제약은 원래 위치에 남는다 — Storage 의 선택자 무효화). 순수성은 값을 놓을 때
        엔진이 실제 식으로 다시 검사한다(Storage.resolve → 부수효과면 오류)."""
        slots = getattr(self, "_slots", {}) or {}
        if key in slots:
            return slots[key]
        irs = self._ireturn_element_slot(key, slots)
        if irs is not None:
            return irs
        root, accs = _parse_label(key)
        if root is None:
            return None
        locs = getattr(self, "_slot_locals", set()) or set()
        for slot in slots.values():
            if not slot.specializable:
                continue
            r2, a2 = _parse_label(slot.key)
            if r2 != root or len(a2) != len(accs):
                continue
            if all(k1 == k2 and (k1 != "member" or x1 == x2) and (k1 != "index" or _entry_index_ok(x1, locs))
                   for (k1, x1), (k2, x2) in zip(accs, a2)):
                return slot
        return self._element_slot(key, root, accs)

    def _ireturn_element_slot(self, key, slots) -> Optional[DebugSlot]:
        """(v23, 2026-12-23 검증 31 절) IReturn 배열 칸(arrayElements 가 있는 칸)의 원소 키 → 원소 칸(_ireturn_array_match).
        입력 줄은 그 칸의 호출 부분 키 그대로 + 꼬리(`.arr` + `[0]`) — 칸 이름 글을 다시 읽지 않는다."""
        for s in slots.values():
            if s.kind != "IReturn" or not s.arrayElements or s.ireturnCall is None or len(key) <= len(s.key) \
                    or not key.startswith(s.key):
                continue
            kd = _ireturn_array_match(key[len(s.key):], s.arrayElements)
            if kd is None:
                continue
            return DebugSlot(kind="IReturn", key=key, label=key, valueKind=kd.get("valueKind", "interval"), opaque=False,
                             signed=kd.get("signed"), bits=kd.get("bits"), enumMembers=kd.get("enumMembers"), container=s.key,
                             ireturnCall=s.ireturnCall, ireturnTail=(s.ireturnTail or "") + key[len(s.key):],
                             siteNamed=bool(getattr(s, "siteNamed", False)), ireturnCanon=s.ireturnCanon, ireturnSig=s.ireturnSig,
                             ireturnReturns=s.ireturnReturns, siteLines=s.siteLines)      # (통째) 그릇의 칸 메타를 원소도 이어받는다
        return None

    def _key_text_error(self, key) -> Optional[str]:
        """(2026-12-23 검증 32 절) 입력 열쇠 글을 식으로 파싱해(ContractAnalyzer.parse_expression_text) 접근의 바탕을 본다(_key_access_error)."""
        try:
            ex = self._ca.parse_expression_text(key)
        except ValueError as e:
            return str(e)
        return _key_access_error(ex)

    def _element_slot(self, key, root, accs) -> Optional[DebugSlot]:
        """(2026-12-01) 배열·mapping **전체** 슬롯(`assets`)의 원소 키(`assets[0]`, `assets[1].amount`, `m[address(1001)]`) → 원소 슬롯.
        배열은 리터럴 index 만(원소 목록 — 길이 = 입력한 원소 수), mapping 은 진입 시점 식 index(값 방식 칸).
        원소 타입이 값 타입(정수·주소·bool·enum·bytes)이어야 한다."""
        slots = getattr(self, "_slots", {}) or {}
        whole = slots.get(root)
        t0 = (getattr(self, "_whole_types", {}) or {}).get(root)
        # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.2) 전체 슬롯이 없어도 **footprint 의 뿌리**(어떤 슬롯의 뿌리인 상태변수·파라미터)면
        #   그 아래 컨테이너에 키·원소를 추가할 수 있다 — `arr.length` 만 읽는 함수의 `arr[0]`, `h[k].length` 를 읽는 함수의 `h[3][0]`.
        if whole is None:
            whole = next((s for k, s in slots.items() if _parse_label(k)[0] == root and s.kind in ("StateVar", "Param")), None)
        if t0 is None:
            t0 = (getattr(self, "_root_types", {}) or {}).get(root)
        if whole is None or t0 is None or not accs:
            return None
        if not any(k == "index" for k, _x in accs) and accs[-1] != ("member", "length"):
            return None                     # 원소·키 없는 멤버 경로는 여기서 다루지 않는다(일반 슬롯)
        locs = getattr(self, "_slot_locals", set()) or set()
        for n, (k, x) in enumerate(accs):
            if k == "index":
                tk = _type_at(t0, accs[:n])
                cat = getattr(tk, "typeCategory", None)
                if cat == "array" and not _re.fullmatch(r"\d+", x.strip()):
                    return None             # 배열은 원소 위치(리터럴)로만 — 원소 목록
                if cat not in ("array", "mapping") or not _entry_index_ok(x, locs):
                    return None
            elif k != "member":
                return None
        # (2026-12-01) `<동적 배열 경로>.length` — "빈 배열" 은 `.length = 0`(미설정 = 길이 ⊤ 와 구분, §3.2)
        if accs[-1] == ("member", "length"):
            tb = _type_at(t0, accs[:-1])
            if getattr(tb, "typeCategory", None) != "array" or not getattr(tb, "isDynamicArray", False):
                return None
            return DebugSlot(kind=whole.kind, key=key, label=key, valueKind="interval", opaque=False, signed=False, bits=256,
                             container=root)
        t = _type_at(t0, accs)
        if t is None:
            return None
        vk, opaque, signed, bits = _valuekind_of(t, "", key)
        if vk == "array":
            return None
        info = {}
        if vk == "enum" and getattr(t, "enumDef", None) is not None:
            info["enumMembers"] = list(t.enumDef.members)
        cat0 = getattr(t0, "typeCategory", None)
        return DebugSlot(kind=whole.kind, key=key, label=key, valueKind=vk, opaque=bool(opaque), signed=signed, bits=bits,
                         container=root,
                         containerKind=("mapping" if cat0 == "mapping"
                                        else ("array" if t0.isDynamicArray else "static-array")), **info)

    # ── 함수 목록(아웃라인) ────────────────────────────────────────────────
    def _function_span(self, fcfg) -> Optional[tuple[int, int]]:
        """함수의 `function ... {` 선언 라인 ~ 닫는 `}` 라인.

        시작 = entry 노드가 등록된 라인(`line_info[ln]["cfg_nodes"]`).
        끝   = **실제 소스 텍스트의 중괄호 균형**으로 찾는다.

        ★ `line_info` 의 open/close 카운트를 쓰면 안 된다: slice 가 `} else {` 의 닫는
          괄호를 `closeBefore` 로 소비해 **어느 라인에도 close 로 기록되지 않는다**
          (실측: `else {` 라인이 open=1, close=0). 그래서 balance 가 1씩 부풀어
          함수 끝을 지나쳐 다음 함수까지 삼켰다. full_code_lines 원문을 세면 정확하다.

        ★★ 예전에는 `full_code_lines` 에 `} else {` 가 `else {` 로 들어있어(닫는 괄호는 record 의
          `closeBefore` 로 이동) 여기서 close 1개를 되돌려줬다. Phase 4b 부터 저장소가 `} else {`
          원문을 보관하므로(`SolidityAnalyzer._stored_text`) 그대로 센다.

        한계: 문자열 리터럴·블록 주석 안의 중괄호는 구분하지 않는다(라인 주석은 제거).
              아웃라인 용도라 허용 가능하며, 어긋나도 최대 span 으로 폴백한다.
        """
        li = self._sa.line_info or {}
        entry = fcfg.entry_node
        start = None
        for ln, info in li.items():
            if entry in (info.get("cfg_nodes") or []):
                start = ln
                break
        if start is None:
            return None
        lines = self._sa.full_code_lines or {}
        max_ln = max(lines.keys()) if lines else start
        bal = 0
        opened = False
        for ln in range(start, max_ln + 1):
            text = lines.get(ln, "").split("//", 1)[0]   # 라인 주석 제거
            bal += text.count("{") - text.count("}")
            if bal > 0:
                opened = True
            elif opened:
                return (start, ln)
        return (start, max_ln)

    def outline(self) -> list[FunctionOutline]:
        """이 소스에 있는 디버그 가능한 함수 전체를 열거.

        `analyze` 는 스코프와 무관하게 record 를 전부 적용하므로(스코프는 `structure()`
        에서만 쓰인다) 세션 하나로 모든 컨트랙트·함수를 열거할 수 있다.

        제외: ① interface 컨트랙트의 함수(본문이 없어 디버그 대상 아님)
              ② 본문 노드가 없는 함수(선언만 있는 경우)
        오버로딩: 프론트 세션 키가 "contract.func" 라 이름당 하나만 낸다(첫 시그니처).
        """
        out: list[FunctionOutline] = []
        iface = set(getattr(self._ca, "interface_names", None) or ())
        lines = self._sa.full_code_lines or {}
        for cname, ccf in (self._ca.contract_cfgs or {}).items():
            if cname in iface:
                continue
            for fname, subs in (getattr(ccf, "functions", {}) or {}).items():
                for sig, fcfg in subs.items():
                    body = [n for n in fcfg.graph.nodes()
                            if getattr(n, "src_line", None) is not None]
                    if not body:
                        continue
                    span = self._function_span(fcfg)
                    if span is None:
                        continue
                    lo, hi = span
                    src = "\n".join(lines.get(ln, "") for ln in range(lo, hi + 1))
                    out.append(FunctionOutline(contract=cname, name=fname, signature=sig,
                                               startLine=lo, endLine=hi, source=src))
                    break  # 이름당 첫 시그니처만
        out.sort(key=lambda f: (f.contract, f.startLine))
        return out

    # ── B1 증분 편집 (§5.6 5단계) ───────────────────────────────────────────
    def _update_ok(self, contract, func) -> dict:
        """(v23, 설계 9 절 3 — 증분 = 합쳐진 코드 전체에서 칸을 다시 만든다) 증분 갱신이 성공하면 지금 범위의 칸 표를 다시 만든다.
        예전엔 update 뒤 evaluate 가 편집 전 칸 표(self._slots)를 썼다 — 서버는 update 뒤 set_intents 로 다시 만들어 드러나지 않았고,
        옛 칸 규칙(파라미터 전부·글자 참조)에서는 편집으로 칸이 바뀌는 일이 드물었다."""
        sc = self._scope
        c = contract if contract is not None else (sc.contract if sc is not None and sc.contract else None)
        f = func if func is not None else (sc.function if sc is not None and sc.function else None)
        if f:
            self.structure(c, f)
        return {"ok": True, "diagnostics": []}

    def update(self, new_source: str,
               contract: Optional[str] = None, func: Optional[str] = None) -> dict:
        """새 풀소스로 증분 갱신. SyntaxValid 게이트 → record-space diff → 변경분만 적용.

        적용 순서 = modify(무이동) → delete(아래부터) → add(위부터) 로 라인 좌표 정합 유지.
        invalid 면 {"ok": False, diagnostics} 반환하고 상태 유지(잘못된 부분삭제 CFG 손상 차단).
        """
        from incremental import BlockExtentError, diff_records, syntax_valid
        from Dependencies.main import slice_solidity

        ok, diags = syntax_valid(new_source)
        if not ok:
            self._editor_errors = [Diagnostic(line=d["line"], message=d["message"]) for d in diags]
            return {"ok": False, "diagnostics": diags}
        errs = self._compile_errors(new_source)
        if errs:
            self._editor_errors = errs
            return {"ok": False, "diagnostics": [asdict(d) for d in errs]}

        try:
            new_records = slice_solidity(new_source)
        except SourceError as ex:          # 입력 전제 위반(한 입력 = 한 문장) — 소스 오류로 진단
            self._editor_errors = [Diagnostic(line=ex.line if ex.line is not None else -1,
                                              message=str(ex), category="semantic")]
            return {"ok": False, "diagnostics": [asdict(d) for d in self._editor_errors]}
        try:
            ops = diff_records(self._prev_records, new_records)
        except BlockExtentError as ex:      # (2026-11-13) 감싸기·벗기기 판정 불가 — 조용히 진행하지 않는다
            raise IncrementalSurgeryError(f"증분 편집 미지원: {ex} (세션 상태는 변경 전 그대로)") from ex
        mods = [o for o in ops if o.event == "modify"]
        dels = sorted((o for o in ops if o.event == "delete"), key=lambda o: o.start, reverse=True)
        adds = sorted((o for o in ops if o.event == "add"), key=lambda o: o.start)

        # (2026-10-22, 사용자 결정) **컨트랙트 수준 선언**(상태변수·struct/멤버·enum/멤버·event·modifier·함수 헤더 등)의
        #   삭제·수정은 증분 수술 대신 현재 소스 전체를 새로 분석한다. 이런 선언은 여러 함수의 해석(변수 환경 주입·
        #   타입)에 쓰이는데, 수술은 CFG 노드만 떼어 내고 등록된 정의는 지우지 않았다(struct P 를 지워도 f(P) 가 옛 P 로
        #   정상 처리됨). 새로 분석하면 지워진 선언을 참조하는 곳이 SourceError 로 드러나고 남는 정의도 없다.
        #   함수 본문 문장 편집과 선언 추가는 증분 그대로.
        # (2026-11-30, KNOWN_ISSUES I20-8) struct·enum **본문 안의 추가**(멤버 추가)도 같은 경로 — 증분으로 넣으면 이미 만든
        #   상태변수 객체가 옛 멤버만 가져 `Member 'w' not in struct 's'`. 추가 연산의 좌표 = 새 소스 줄(삭제 뒤 위에서부터 적용).
        in_decl_body = _struct_enum_body_lines(new_source)
        if any(self._is_declaration_level(o.start) for o in (dels + mods)) or \
                any(o.start in in_decl_body for o in adds):
            def rebuild(cur):
                predeclare(self._sa, new_source)
                for rec in new_records:
                    cur["op"] = rec
                    self._apply_code_record(rec["code"], rec["startLine"], rec["endLine"], rec["event"],
                                            rec.get("closeBefore", False))
            errs = self._run_transaction(rebuild, fresh=True)
            if errs:
                self._editor_errors = errs
                return {"ok": False, "diagnostics": [asdict(d) for d in errs]}
            self._prev_records = list(new_records)
            self._editor_errors = []
            self._states_cache.clear()
            return self._update_ok(contract, func)

        # (2026-10-22) fail loud — 예전엔 미지원 구조(try/do-while/catch/break/continue)는 full-rebuild 로,
        #   수술 중 예외도 full-rebuild 로 덮었다(수술 버그가 결과에 드러나지 않음). 지금은 둘 다 오류다.
        #   미지원 판정은 수술 시작 **전**에 하므로 이 경우 세션 상태는 그대로다.
        risky = [o for o in (dels + mods) if _is_risky_op(o)]
        if risky:
            o = risky[0]
            raise IncrementalSurgeryError(
                f"증분 편집 미지원: {o.event} line {o.start} ({o.kind}) `{o.code.strip()[:60]}` — "
                f"이 구조의 CFG 수술은 아직 구현되지 않았다 (세션 상태는 변경 전 그대로)")
        def apply(cur):
            predeclare(self._sa, new_source)
            # (2026-12-04 사용자 승인, KNOWN_ISSUES I27) do-while 의 루프 앞 사본 B′ 는 본문 B 만으로 정해진다. 수술은 B′ 를
            #   뗀(`} while` 을 읽기 전 while 모양) 그래프 위에서 B 만 고치고, 끝나면 B′ 를 B 에서 다시 만든다. 예전엔 B′ 가
            #   옛 문장 그대로 남아 본문 편집이 조용히 틀렸다. 이번 편집이 새로 만든 do-while 은 `} while` 레코드에서 스스로 만든다.
            sc = self._scope or Scope(contract="", function="")
            _, _, fcfg = self._resolve_fcfg(sc.contract or None, sc.function or None)
            peeled = self._ca.builder.peeled_do_bodies(fcfg) if fcfg is not None else []
            for b in peeled:                                    # 바깥부터
                self._ca.builder.unpeel_do_while(b, fcfg)
            for o in mods:
                cur["op"] = o; self._apply_modify(o)
            for o in dels:
                cur["op"] = o; self._apply_delete(o.start, o.end, o.kind)
            for o in adds:
                cur["op"] = o; self._apply_code_record(o.code, o.start, o.end, "add", o.close_before)
            cur["op"] = None
            for b in reversed(peeled):                          # 안쪽부터 — 바깥 B′ 가 안쪽 B′ 까지 복제하도록
                if b in fcfg.graph and getattr(b, "peel_head", None) is None:
                    self._ca.builder.peel_do_while(b, fcfg)
        errs = self._run_transaction(apply)
        if errs:
            self._editor_errors = errs
            return {"ok": False, "diagnostics": [asdict(d) for d in errs]}
        self._prev_records = list(new_records)      # committed records 는 성공했을 때만 갱신
        self._editor_errors = []
        self._states_cache.clear()
        return self._update_ok(contract, func)

    # ── (2026-10-22) 업데이트 트랜잭션 ─────────────────────────────────────────
    #   한 번의 analyze/update 가 만드는 연산 전체를 **후보(세션 사본)** 에 적용하고, 전부 성공하면 후보로 교체한다.
    #   실패하면 후보를 버린다 → 마지막 정상(committed) 상태는 한 번도 바뀌지 않는다. 그래서
    #     · 사용자 소스 오류(SourceError) = 진단으로 돌려주고 세션은 계속 쓴다(편집 중 흔한 상태).
    #     · 그 밖의 예외 = 엔진 내부 실패 — 숨기지 않고 올린다(전체 재빌드로 덮지 않는다). 세션은 오염되지 않는다.
    #   사본은 deepcopy 이되 의존성 CFG(로드 후 불변)는 공유한다 — 측정상 6~10ms (의존성까지 복사하면 수백 ms).
    _DECL_BLOCKS = ("contract", "abstract contract", "interface", "library", "struct", "enum")

    def _is_declaration_level(self, line: int) -> bool:
        """committed 소스에서 line 이 함수 본문 밖(파일·컨트랙트·struct·enum 블록 직속)인가."""
        ln = self._ca._enclosing_open_brace_line(line, inclusive=False)
        if ln is None:
            return True
        ctx = self._ca.determine_top_level_context(self._sa.full_code_lines.get(ln, ""))
        return ctx in self._DECL_BLOCKS

    @staticmethod
    def _copy_pair(pair):
        """(SolidityAnalyzer, DebugBatchManager) deepcopy — 의존성 CFG(로드 후 불변, from_dependency)는 공유."""
        import copy
        ca = pair[0].contract_analyzer
        shared = {}
        for v in list(ca.contract_cfgs.values()) + list(ca.library_cfgs.values()):
            if getattr(v, "from_dependency", False):
                shared[id(v)] = v
        return copy.deepcopy(pair, shared)

    def _run_transaction(self, apply_fn, fresh: bool = False) -> list:
        """fresh=False: 현재(committed) 세션 사본에 증분 적용. fresh=True: 의존성만 올린 빈 세션 사본에서 시작
        (컨트랙트 수준 선언의 삭제·수정 — 그 선언을 참조하던 곳까지 새로 해석해야 하므로 현재 소스 전체를 다시 분석)."""
        committed = (self._sa, self._ca, self._batch)
        cand_sa, cand_batch = self._copy_pair(self._pristine if fresh else (self._sa, self._batch))
        self._sa, self._ca, self._batch = cand_sa, cand_sa.contract_analyzer, cand_batch
        cur: dict = {"op": None}
        try:
            apply_fn(cur)
        except SourceError as ex:
            self._sa, self._ca, self._batch = committed
            return [Diagnostic(line=ex.line if ex.line is not None else _op_line(cur["op"]),
                               message=str(ex), category="semantic")]
        except Exception as ex:
            self._sa, self._ca, self._batch = committed
            raise IncrementalSurgeryError(
                f"증분 분석 실패: {_op_where(cur['op'])}: {type(ex).__name__}: {ex} "
                f"— 이 변경은 반영되지 않았다(직전 정상 상태 유지)") from ex
        return []

    def _compile_errors(self, source: str) -> list:
        """(2026-11-24) solc 게이트 — 컴파일되지 않는 소스는 해석하지 않는다(세션은 직전 정상 상태 그대로)."""
        import solc_gate
        if self._solc_project is None:
            self._solc_project = (solc_gate.Project.load(self._deps_root, self._deps_exclude)
                                  if self._deps_root is not None else solc_gate.Project())
        return [Diagnostic(line=e["line"], message=e["message"], category="compile")
                for e in solc_gate.check(source, self._solc_project)]

    def _source_texts(self) -> list:
        """(2026-12-26, LOG_impl 이어서 197) 불러온 소스 전체의 글 — 대상 records 의 code 와 deps 소스(solc 게이트가 읽는 Project.files 와 같은 것,
        아직 읽지 않았으면 같은 규칙으로 읽어 둔다). 조건 옮기기의 잎 앞 글(_cond_site_prefix)을 정하는 데 쓴다."""
        import solc_gate
        if self._solc_project is None:
            self._solc_project = (solc_gate.Project.load(self._deps_root, self._deps_exclude)
                                  if self._deps_root is not None else solc_gate.Project())
        return [r.get("code", "") for r in (self._prev_records or [])] + list((self._solc_project.files or {}).values())

    def _load_deps(self) -> None:
        if self._deps_root is not None:
            from Dependencies.main import load_project_deps
            load_project_deps(self._sa, self._ca, self._deps_root, self._deps_exclude, verbose=False)

    def _apply_delete(self, start: int, end: int, kind: str) -> None:
        """CFG surgery(delete_cfg_range, line_info 사용) → 소스 라인 장부(update_code delete) 순.

        ★ 수술 대상 fcfg 는 반드시 현재 타겟 스코프로 지정. 생략하면 _resolve_fcfg 폴백이
          "컨트랙트의 마지막 함수"를 집어 **엉뚱한 CFG 를 수술**한다 → 타겟 함수엔 지운 문장
          노드가 그대로 남고(유령 노드) 소스 장부만 줄어 소스/CFG 가 어긋난다.
        """
        sc = self._scope or Scope(contract="", function="")
        _, _, fcfg = self._resolve_fcfg(sc.contract or None, sc.function or None)
        if fcfg is not None:
            self._ca.builder.delete_cfg_range(fcfg=fcfg, start_line=start, kind=kind)
        # (2026-11-16, KNOWN_ISSUES I15) `} else {` / `} else if (…) {` 레코드는 그 줄의 `}` 가 **앞 블록을 닫는다** —
        #   그 `}` 는 남아야 한다. 헤더 레코드의 endLine 은 가짜 `}` 줄이고, 본문이 먼저(아래부터) 지워진 뒤에는 그 줄이
        #   이 절의 실제 닫는 `}`(또는 다음 `} else {`)와 겹친다. 일반 헤더는 그 줄까지 지우는 게 맞지만, 앞 블록을
        #   닫는 레코드는 헤더 줄만 지우고 남은 `}` 가 앞 블록을 닫게 둔다. 예전엔 한 줄을 더 지워 줄 공간이 어긋났다.
        if kind in ("else", "else if", "else_if") and end > start:
            end -= 1
        self._sa.update_code(start, end, "", "delete")

    def _apply_modify(self, op) -> None:
        """조건 헤더 변경 = in-place(body 보존); 단순 statement = delete+add."""
        if _is_condition_header(op.code):
            # update_code(modify)+visitor → process_* modify 분기에서 condition_expr in-place swap
            self._apply_code_record(op.code, op.start, op.end, "modify", op.close_before)
        else:
            self._apply_delete(op.start, op.end, op.kind)
            self._apply_code_record(op.code, op.start, op.end, "add", op.close_before)

    def evaluate(self, debug_values: dict[SlotKey, RangeValue],
                 contract: Optional[str] = None, func: Optional[str] = None) -> CfgWithStates:
        """debug 값 seed → fixpoint → CFG-with-states. [값 변경 트리거]

        실배선:
          * debug_values 를 캐논 텍스트로 직렬화(serialize.ts 형식) 후
            process_*_for_debug(ContractAnalyzer.py:2710~2876)로 등록.
          * snapshot → Engine.fixpoint(Interpreter/Engine.py:409) → states 가 CFGNode 에 채워짐.
          * ★ DebugBatchManager.flush(restore) 로 값 초기화되기 **직전**에
            CFGNode.variables/before_envs(Utils/CFG.py:47-48)를
            RecordManager 직렬화(Analyzer/RecordManager.py:292-325)로 떠서 CfgWithStates 로 복사.
          * 반환은 불변 스냅샷. 엔진 객체는 리셋된 채 다음 run 대기.
          * top_vars: ⊤(top) 으로 평가된 변수 수집(provenance 는 현재 None).
        """
        self._require_valid_source()
        if contract or func:
            sc = self._scope or Scope(contract="", function="")
            self._scope = Scope(contract=contract or sc.contract, function=func or sc.function)
        self._last_debug_values = debug_values

        # (C-37) callee 상태를 떠낼 때마다 그 callee 의 MayFail 을 계산해 둔다 — 기존 출력에는 끼어들지 않는다(_c3_node_values)
        #   (C-42) 값은 그 기록 항목에 붙는다(호출 경로마다 하나)
        def _c3_hook(engine, cfcg):
            return _c3_node_values(engine, self._ca, cfcg)
        self._ca.callee_capture_hook = _c3_hook
        try:
            fcfg, frozen = self._interpret()
        finally:
            self._ca.callee_capture_hook = None
        # 값 입력 오류(Fix A) + intent 파싱 오류(Fix B) — 모든 반환 경로에 부착
        diags = list(self._last_value_errors) + list(self._last_intent_errors)
        if fcfg is None:
            return CfgWithStates(scope=self._scope or Scope("", ""),
                                 cfg=CFG(entry="ENTRY", exit="EXIT"), diagnostics=diags)
        if frozen is None:
            # 값 없음(또는 전부 미입력/오류) → 구조만. 프론트는 슬롯 입력/오류표시.
            cfg = _serialize_cfg(fcfg, self._ca.recorder, with_states=False,
                             code_lines=self._sa.full_code_lines)
            return CfgWithStates(scope=self._scope, cfg=cfg, top_vars=[], diagnostics=diags)

        self._states_cache[_values_key(debug_values, self._scope)] = frozen
        cells = {}
        placed = {k.replace(" ", ""): ident for k, ident in (getattr(self._ca, "_slot_cells", None) or [])}
        for k in getattr(self, "_queued_keys", []) or []:
            sl = self._slots.get(k)
            ident = placed.get(k.replace(" ", ""))
            if sl is not None and sl.containerKind == "mapping" and ident and ident.replace(" ", "") != k.replace(" ", ""):
                # 내부 주소 표기(`AddressSet({1})`)를 입력 표기로
                cells[k] = _re.sub(r"AddressSet\(\{(\d+)\}\)", r"symbolicAddress \1", ident)

        # ★ N4. callee 상태(S1 포착) → callee CFG 맵 + 노드별 CalleeRef.
        #   `fcfg`(live)로 호출 지점을 스캔하고, `frozen`(states 스냅샷)으로 CFG 를 직렬화한다.
        _ccf = (self._ca.contract_cfgs or {}).get(self._scope.contract)
        _ext = _external_call_roots(_ccf, getattr(self._ca, "interface_names", None),
                                    getattr(self._ca, "contract_cfgs", None))
        callee_cfgs, node_callees = _build_callees(frozen, self._ca, _ext)
        cfg = _serialize_cfg(frozen, self._ca.recorder, with_states=True,
                             code_lines=self._sa.full_code_lines,
                             node_callees=node_callees)
        top_vars = _collect_top_vars(frozen, scope=self._scope.function)
        termination = self._c3_fill(frozen, cfg, callee_cfgs)
        return CfgWithStates(scope=self._scope, cfg=cfg, callees=callee_cfgs,
                             top_vars=top_vars, diagnostics=diags, slotCells=cells,
                             appliedInputs=getattr(self, "_last_applied", 0), termination=termination)

    def _c3_fill(self, frozen, cfg, callee_cfgs) -> dict:
        """(C-37) 직렬화가 끝난 뒤 — 대상 노드 MayFail 계산, callee 값(고리에서 모은 것)과 함께 노드에 싣고 termination 을 만든다."""
        engine = self._ca.engine
        sc = self._scope
        _, _, live = self._resolve_fcfg(sc.contract or None, sc.function or None)
        if live is not None:
            self._set_context(live, sc.contract, sc.function)
        vals = _c3_node_values(engine, self._ca, frozen, frozen_ctx=frozen)
        for n in cfg.nodes:
            n.may_fail = vals.get(n.id)
        # (2026-12-17) 순서 = CFG 노드의 순서, callee 는 실행한 순서. 예전엔 노드 uid 로 정렬했는데 uid 는 실행마다 무작위라 같은 결과의 나열이 달라졌다
        sources = [u for u, v in vals.items() if v == "may_fail"]
        unknown = [u for u, v in vals.items() if v.startswith("unknown")]
        def walk(children, prefix, caught=False):       # (C-42) 호출 나무 — 키는 _build_callees 와 같다
            for (site, ordinal, cname, fname), ent in children.items():
                key = "%s%s#%d#%s.%s" % (prefix + ">" if prefix else "", site, ordinal, cname or "?", fname)
                inside = caught or ent["caught"]        # (2026-12-18, I76) try 가 잡은 호출과 그 안의 호출 — 대상 함수의 되돌림 자리가 아니다
                yield key, ent["c3"] or {}, inside
                yield from walk(ent["children"], key, inside)
        for key, cv, caught in walk(getattr(self._ca, "_frozen_callee_states", None) or {}, ""):
            c = callee_cfgs.get(key)
            if c is not None:
                for n in c.nodes:
                    n.may_fail = cv.get(n.id)
            if caught:
                continue
            sources += ["%s:%s" % (key, u) for u, v in cv.items() if v == "may_fail"]
            unknown += ["%s:%s" % (key, u) for u, v in cv.items() if v.startswith("unknown")]

        def live_exit(x):
            v = getattr(x, "variables", None) if x is not None else None
            return bool(v) and not engine._is_bottom_env(v)
        err = frozen.get_error_exit_node()
        normal = any(live_exit(x) for x in (frozen.get_exit_node(), frozen.get_return_exit_node())
                     if x is not None and x is not err)
        rev = bool(sources)
        mode = "both" if normal and rev else "normal_only" if normal else "revert_only" if rev else "none"
        return {"mode": mode, "normal_exit": normal, "revert_reach": rev, "sources": sources, "unknown": unknown,
                "tags": _c3_tags([frozen], [cfg] + list(callee_cfgs.values())), "scope": C3_SCOPE}

    def _require_valid_source(self) -> None:
        """(2026-10-22) 에디터의 현재 소스에 오류가 있으면 디버깅 거부 — 엔진 CFG 는 마지막 정상 버전이라
        현재 코드에 대한 결과가 아니다."""
        if self._editor_errors:
            first = self._editor_errors[0]
            raise SourceError(f"현재 코드에 오류가 있어 디버깅할 수 없음 — L{first.line}: {first.message}",
                              line=first.line)

    def verify(self, intents: list[IntentItem],
               contract: Optional[str] = None, func: Optional[str] = None,
               debug_values: Optional[dict[str, RangeValue]] = None) -> list[VerdictItem]:
        """intent 판정 → verdict. [intent 변경 트리거]

        Stage 1(inline verify): intent 를 노드에 등록 후 debug 값으로 재해석 →
          해석 중 inline 검증이 analysis_per_line 에 verdict 기록 → 그걸 VerdictItem 으로 변환.
          (Stage 2 에서 보존 states 에 guardian 사후 호출하는 standalone P2 로 재해석 제거 예정.)

        소프트 게이트(결정 22): debug 값이 없으면 verdict 없음([]) — 프론트가 auto-fill 유도.

        ★ 세션은 "소스의 캐시"일 뿐 클라이언트 상태의 주인이 아니다: debug 값은 항상 호출자가
          싣고 온 것(debug_values)을 쓴다. 서버 기억(_last_debug_values)에 기대면, 값을 persist
          하지 않는 프론트(세션성, decision #32)가 재접속했을 때 **이전 생애의 유령 값**으로
          verdict 가 나와 위 소프트 게이트가 무력화된다.
        """
        self._require_valid_source()
        if contract or func:
            sc = self._scope or Scope(contract="", function="")
            self._scope = Scope(contract=contract or sc.contract, function=func or sc.function)
        if debug_values is not None:
            self._last_debug_values = debug_values
        self._intents = intents or []

        if not self._last_debug_values:
            return []  # debug 컨텍스트 없음 → auto-fill 유도

        # Stage 2 standalone P2: 이번 값으로 계산된 보존 states 가 있으면 재해석 없이 사후 검증.
        #   (직전 evaluate 의 키가 아니라 "이번 요청 값"의 키로 조회 — Apply 흐름에선 동일 키라 적중.)
        frozen = self._states_cache.get(_values_key(self._last_debug_values, self._scope))
        if frozen is not None:
            return self._verify_standalone(frozen, self._intents)

        # fallback(Stage 1 inline): states 캐시 없으면 전체 재해석.
        self._ca.analysis_per_line.clear()
        _, frozen = self._interpret()
        if frozen is None:
            return []
        return _extract_verdict(self._ca)

    def _verify_standalone(self, frozen_fcfg, intents: list[IntentItem]) -> list[VerdictItem]:
        """Stage 2: 보존 states(frozen_fcfg)에 guardian 사후 호출 → **재해석 없이** verdict.
        intent 파싱은 live fcfg 에 attach(파서 재사용) 후 node 이름으로 frozen 에 미러링.
        frozen states 는 읽기만(불변) → 캐시 재사용 유효."""
        sc = self._scope or Scope(contract="", function="")
        _, _, live_fcfg = self._resolve_fcfg(sc.contract or None, sc.function or None)
        if live_fcfg is None:
            return []
        self._set_context(live_fcfg, sc.contract, sc.function)
        self._attach_intents(live_fcfg, intents)

        # live node.intents → frozen node.intents (uid 매칭 — frozen 은 live 의 pickle 사본이라 uid 가 같다.
        #   예전 이름 매칭은 줄 이동으로 이름이 중복되면 intent 를 다른 노드에 붙였다). exit 노드(post) 포함.
        live_by_uid = {n.uid: list(getattr(n, "intents", []) or [])
                       for n in live_fcfg.graph.nodes()}
        for fn in frozen_fcfg.graph.nodes():
            fn.intents = list(live_by_uid.get(fn.uid, []))

        engine = self._ca.engine
        prev = getattr(self._ca, "current_target_function_cfg", None)
        self._ca.current_target_function_cfg = frozen_fcfg
        engine._record_enabled = True
        self._ca.analysis_per_line.clear()
        try:
            for node in frozen_fcfg.graph.nodes():
                if getattr(node, "intents", None):
                    engine._process_node_intents(node, node.variables, node.src_line)
            engine._process_post_annotations(frozen_fcfg)
        finally:
            self._ca.current_target_function_cfg = prev
        return _extract_verdict(self._ca)


# ─────────────────────────────────────────────────────────────────────────────
# 결합 export — send_report_to_front(print) 대체. 프론트 AnalysisResult 계약으로 직렬화.
# ─────────────────────────────────────────────────────────────────────────────


class AnalysisResultDict(TypedDict):
    """frontend/src/types/result.ts AnalysisResult 와 동일. analyzeClient 가 그대로 소비."""
    scope: dict
    cfg: dict
    verdict: list[dict]
    top_vars: list[dict]
    intents: list[dict]
    debugSlots: list[dict]


def to_analysis_result(
    structure: Structure,
    states: CfgWithStates,
    verdict: list[VerdictItem],
    intents: list[IntentItem],
) -> AnalysisResultDict:
    """3단계 산출 + intent 를 프론트 1개 객체로 합성(states.cfg 를 navigation substrate 로 사용).

    ContractAnalyzer.send_report_to_front(print만, ContractAnalyzer.py:2934)를 대체하는 출력층.
    """
    # states 가 있으면 그 cfg(=navigation substrate, states 채워짐), 없으면 구조 cfg.
    cfg = states.cfg if (states and states.cfg.nodes) else structure.cfg
    scope = (states.scope if states else None) or structure.scope
    top_vars = states.top_vars if states else []
    return {
        "scope": asdict(scope),
        "cfg": _cfg_to_dict(cfg),
        # N4: Step Into 대상 callee 들의 CFG. 키 = CFGNode.callees[].key
        "callees": {k: _callee_view(v) for k, v in ((states.callees if states else None) or {}).items()},
        "verdict": [asdict(v) for v in verdict],
        "top_vars": [asdict(t) for t in top_vars],
        "intents": [asdict(i) for i in intents],
        "debugSlots": [asdict(s) for s in structure.debug_slots],
    }


# ─────────────────────────────────────────────────────────────────────────────
# Root B — Dependency 관리 (생애주기: 첨부 1회 빌드 → pkl 캐시 영속)
# ─────────────────────────────────────────────────────────────────────────────


class DependencyStore:
    """첨부 .sol 의존성을 slice → analyze_file → pkl 로 빌드/캐시.

    실배선: Dependencies/main.py slice_solidity(:53), analyze_file(→ ifc_/lib_/con_*.pkl).
            임의 첨부 순서 해석엔 자동 topo-sort 필요(현재 _con_order 하드코딩, 미구현).
    """

    def build(self, name: str, source: str) -> DepInfo:
        """.sol 원문 → slice → analyze_file → ifc_/lib_/con_*.pkl 저장. building → ready."""
        raise NotImplementedError("DependencyStore.build")

    def list(self) -> list[DepInfo]:
        """빌드된 의존성 목록."""
        raise NotImplementedError("DependencyStore.list")

    def remove(self, name: str) -> None:
        """의존성 pkl 제거."""
        raise NotImplementedError("DependencyStore.remove")
