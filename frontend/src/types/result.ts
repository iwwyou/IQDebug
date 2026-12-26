// engine_api 출력 스키마 (mock·실엔진 공통 계약)
// 이 타입들의 합집합 = engine_api `analyze()`가 반환해야 하는 것.

export type NodeFlag =
  | 'condition'
  | 'branch_then'
  | 'branch_else'
  | 'merge'
  | 'fixpoint_evaluation' // loop fixpoint 노드
  | 'loop_exit'
  | 'loop_body'
  | 'loop_init'  // (K1) for 헤더의 init 블록 — 효과는 for_cond 의 IN 에 포함
  | 'loop_incr'  // (K1) for 헤더의 incr 블록 — back edge 쪽
  | 'exit'
  | 'call'    // N4: 이 노드에 함수 호출이 있다
  | 'opaque'  // N4: 그 호출로는 들어가지 않는다 (외부 호출, 실행하지 않은 오류 문구 함수)

export type EdgeKind = 'normal' | 'true' | 'false' | 'back_edge'

/** (K3) 루프 탈출 경로의 종류. */
export type LoopExitKind = 'normal' | 'break' | 'return' | 'revert' | 'other'

/** (K3) 루프 헤더에서 이 루프가 끝날 수 있는 한 가지 경로. */
export interface LoopExit {
  kind: LoopExitKind
  /** 이 경로를 만든 노드 uid (루프 조건 / break 문 / return 문) */
  from_: string
  /** 도착 노드 uid — loop exit 노드, 또는 RETURN/ERROR sink */
  to: string
  /** false = 이 경로는 ⊥ 다(엔진이 join 에서 제외). 후보로 제시하면 안 된다. */
  feasible: boolean
  /** 그 경로**만**의 상태 (join 되기 전) */
  state: Record<string, string>
}

export interface CFGNode {
  /** 노드 uid — 생성 시 한 번 정해지고 증분 편집(줄 이동)에도 바뀌지 않는다 (2026-10-22). */
  id: string
  /** 엔진 노드 이름(`Assign_4`) — 사람이 읽는 라벨일 뿐 식별자가 아니다(줄 이동 시 중복 가능). */
  name?: string
  src_line: number
  /** 화면 표시·breakpoint 줄. if/else-if join 은 체인을 닫는 `}` 줄, 그 외는 src_line (U3). */
  display_line: number
  flags: NodeFlag[]
  cond_type?: string // if | else_if | require | while | for | do_while | try | catch
  /** 실행 **후**(OUT) 상태: 변수명 → 직렬화된 추상값 ("[lo,hi]" | "address(⊤)" | "top" | ...) */
  state: Record<string, string>
  /**
   * 실행 **전**(IN) 상태 — 커서의 기본 표시("이 줄 실행 직전"). join·분기 노드는 state 와 같다.
   * 루프 헤더는 루프 밖에서 들어오는 상태(back-edge 제외). 루프 본문 문장은 비어 있다(루프에 들어가지 않음).
   */
  in_state: Record<string, string>
  /** merge 노드면 join에 기여한 predecessor 노드 id들 (backward 양쪽 하이라이트용) */
  join_from?: string[]
  /**
   * 루프 헤더 노드면 "루프 진입 전 ↔ 고정점 수렴 후 값이 **바뀐** 변수"만.
   * 루프 안에서 새로 선언된 변수는 포함되지 않는다(진입 전에 없었으므로).
   * decision #4 가 iteration 별 stepping 을 금지하므로, step forward 는 루프를 통째로
   * 접고(N2) 그 효과를 이 delta 하나로 보여준다.
   */
  loop_delta?: Record<string, string>
  /**
   * (K3) 루프 헤더 노드면 이 루프가 **끝날 수 있는 경로들**.
   * 루프 본문은 탐색에서 블랙박스이므로(양방향 진입 금지) 헤더가 탈출 경로의 유일한 요약 지점이다.
   * `state` 는 그 경로만의 환경 — loop-exit 노드의 `in_state` 는 모든 경로의 join 이라
   * "조건 실패로 탈출" 과 "break 로 탈출" 을 구별할 수 없다.
   */
  loop_exits?: LoopExit[]
  /** N4: 이 노드의 호출들. enterable 한 것은 `AnalysisResult.callees[key]` 에 CFG 가 있다. */
  callees?: CalleeRef[]
  /** (2026-12-14, DECISIONS C-37) C3 — require·assert 노드와 ERROR 직전 revert 문 노드만: may_fail | never_fails | unreachable | unknown:<사유> */
  may_fail?: string | null
  /**
   * (2026-11-30) 펼쳐 넣은 modifier 본문 노드면 그 modifier 의 출처. `dependency` 면 `display_line` 이 그 의존성 파일
   * 기준이다 — 커서가 이 노드에 서면 그 파일을 보여 주고, breakpoint 키도 그 파일이다(프레임은 그대로).
   */
  origin?: NodeOrigin | null
  /** (2026-11-30) modifier 인자 바인딩(`M::ARGS`) 노드면 함수 헤더의 몇 번째 modifier 호출인가. */
  modifier_site?: ModifierSite | null
}

export interface NodeOrigin {
  contract: string | null
  name: string
  dependency: boolean
  start_line?: number | null
  end_line?: number | null
}

export interface ModifierSite {
  name: string
  /** 헤더에서 왼쪽부터 0 */
  index: number
}

/** N4: 이 노드에서 일어나는 함수 호출 하나. */
export interface CalleeRef {
  /** `AnalysisResult.callees` 의 키 = 호출 경로(자리 "<호출노드>#<순번>#<컨트랙트>.<함수>" 를 대상부터 ">" 로 잇는다). opaque 면 빈 문자열. */
  key: string
  /** "Math.mulDiv" — UI 표시용 */
  label: string
  /** false = opaque. 외부 호출은 전부 false (callee 코드가 타입으로 정해지지 않음), 오류 문구를 만드는 함수도 false (실행하지 않음 — reason) */
  enterable: boolean
  contract?: string | null
  name?: string | null
  /** enterable=false 인 이유. 화면에 그대로 띄운다. */
  reason?: string | null
  /**
   * callee 소스 범위. 같은 파일 callee 는 `store.functions` 로도 찾을 수 있고,
   * 의존성 pkl callee 는 **그 dep 파일 기준** 라인이라 `depContents` 에 맞다.
   */
  start_line?: number | null
  end_line?: number | null
}

export interface CFGEdge {
  from: string
  to: string
  kind: EdgeKind
}

export interface CFG {
  entry: string
  exit: string
  return_exit?: string
  error_exit?: string
  nodes: CFGNode[]
  edges: CFGEdge[]
}

export type Verdict = 'Satisfied' | 'Warning' | 'Violated' | 'Unreachable'

// 위반 영역. **출력공간**(비교되는 값의 구간)이지 입력 파라미터 구간이 아니다 —
// 입력공간 역전파/분할은 decision #40 (B) 몫. warning·단일 절(during)일 때만 존재.
// 경계는 2^256 까지 가능 → 문자열(엔진 IntervalValue 와 동일 규약).
export interface FalseRegions {
  lowerViolation: [string, string] | null // intent 하한 아래로 벗어난 구간
  upperViolation: [string, string] | null // intent 상한 위로 벗어난 구간
  overlapZone: [string, string] | null // 겹치는 불확정 구간
}

export interface VerdictItem {
  line: number
  node: string
  type: string
  status: Verdict
  risk: number // 0..10
  region: [number, number]
  message: string
  falseRegions?: FalseRegions | null // 없으면 undefined/null
}

export interface TopVar {
  var: string
  kind: string
  node: string
  src_line: number
  scope: string
  provenance: string | null // ⊤ 출처 태깅 (현재 엔진엔 없음 → null)
}

export type DebugKind = 'StateVar' | 'Param' | 'GlobalVar' | 'IReturn'

// 값 입력 종류 — 슬롯의 타입이 결정 (numeric→interval, bool→bool, address→symbolicAddress)
export type ValueKind = 'interval' | 'bool' | 'address' | 'array' | 'bytes' | 'enum'

// 사용자가 입력하는 값 (debugValue 캐논으로 직렬화됨)
export type RangeValue =
  | { t: 'interval'; lo: string; hi: string }
  | { t: 'bool'; v: 'true' | 'false' | 'any' }
  | { t: 'address'; id: string } // (2026-12-15, I-147) 사용자가 친 글 그대로(`0xA1`·`161`·20 바이트 주소). '' = 미입력(⊤). 읽기 규칙 debug/address.ts
  | { t: 'enum'; v: string } // (2026-11-27) enum 멤버 이름 하나. 비우면 모름
  | { t: 'bytes'; hex: string } // (2026-12-02, P1-3) bytesN 값 하나 — 16진수, 짧으면 오른쪽 0 채움. 비우면 미입력
  | { t: 'none' }

// ★ 분석이 주는 "debuggable slot" — 사용자는 값만 채움.
//   엔진이 상태변수/파라미터/글로벌/인터페이스호출을 알고 슬롯 생성.
/** (2026-12-11, LOG_impl I-25·I-27) 배열 칸의 원소 입력 형식. 원소는 `key[0]`, `key[1].a`, 원소 안 배열이면 `key[0][2]`·`key[1].arr[0]`.
 *  `leaves` = 원소 안 값 칸 접미사, `leafKinds` = 그 값 종류, `subArrays` = 원소 안 배열(접미사 → 그 배열의 형식, 원소마다 다시 + 로),
 *  `noFormat` = 형식이 없는 원소 안 칸(mapping 등), `minLength` = 리터럴 index 로 접근한 가장 큰 원소 + 1(안내). */
export interface ArraySchema {
  dynamic: boolean
  length: number | null
  leaves: string[]
  leafKinds?: Record<string, { valueKind: ValueKind; signed?: boolean | null; bits?: number | null; enumMembers?: string[] }>
  subArrays?: Record<string, ArraySchema>
  noFormat?: string[]
  minLength?: number
}

export interface DebugSlot {
  kind: DebugKind
  key: string // 캐논 타겟: "balance" | "a" | "msg.sender" | "token.balanceOf()"
  label: string // 표시용
  valueKind: ValueKind
  opaque?: boolean // @IReturn/외부 등 도출 불가
  line?: number // debug는 대체로 함수-스코프 → 보통 생략
  signed?: boolean | null // interval 빈 경계 치환용 (엔진 Fix B)
  bits?: number | null
  /** (2026-10-23) 인덱스 자리가 있는 경로 — 구체 인덱스로 바꾼 키(`poolInfo[1]`)로도 입력 가능 */
  specializable?: boolean
  /** 인덱스가 함수 지역변수(루프 i 등) — 진입 시점 값이 없어 이 키 그대로는 입력 불가, 구체 인덱스로만 */
  requiresIndex?: boolean
  /** (2026-11-27, 3단계) 첫 index 가 고르는 컨테이너 — 화면이 컨테이너별로 묶는다 */
  container?: string | null
  containerKind?: 'mapping' | 'array' | 'static-array' | null
  containerLength?: number | null
  /** 코드에 적힌 키 그대로(`m[x]`) 입력할 수 있나 — mapping 이고 index 가 반복 변수·지역변수·함수 호출이 아닐 때. 값으로 적은 칸(`m[3]`)과 섞어도 된다 */
  varMode?: boolean
  varModeReason?: string | null
  /** valueKind = 'enum' — 멤버 이름(선언 순) */
  enumMembers?: string[] | null
  /** @IReturn 키가 덮는 호출 지점 수(2 이상일 때만) — 같은 입력이 그 호출들에 모두 적용된다 */
  ireturnSites?: number | null
  /** (v23, 2026-12-23) IReturn 칸의 호출 부분 키(실행 찾기 표의 키)와 그 뒤 반환 접근 꼬리(`.a`·`[0]`, 없으면 "") */
  ireturnCall?: string | null
  ireturnTail?: string | null
  /** (v23) 열쇠 안에 든 외부 반환값 이름(IReturn 호출 부분 키)들 — 있으면 varMode = false(구체 키로 입력) */
  indexIReturns?: string[] | null
  /**
   * (v24, 2026-12-26 — IRETURN_WHOLE_DESIGN 2.6) 자리 번호 이름(`글#k`): 받는 쪽·인자를 시작 식으로 적지 못한 interface 조회.
   * 값을 받는다(예전 v23 의 unnamed = "입력 칸 아님" 을 대신한다).
   */
  siteNamed?: boolean
  /** (v24) 찾기 표·입력 줄과 견주는 호출 부분 키 */
  ireturnCanon?: string | null
  /** (v24) 서명 σ = `m(ABI 타입,…)` */
  ireturnSig?: string | null
  /** (v24) 반환 모양 ρ = 반환 ABI 타입 목록 */
  ireturnReturns?: string[] | null
  /** (v24) 그 칸이 덮는 자리들 — 화면 정보(키 아님). contract = 그 자리가 든 함수·modifier 를 선언한 컨트랙트(한 분석 안에서 파일을 정함) */
  siteLines?: { contract: string; fn: string; line: number | null }[] | null
  /**
   * (2026-12-01) 배열 **전체** 슬롯(원소 접근 슬롯 없이 배열을 통째로 넘기는 경우)의 원소 입력 정보.
   * 원소는 `key[0]`, `key[1].a` 처럼 리터럴 index 키로 입력한다(동적 배열 길이 = 입력한 원소 수).
   * `leaves` = 원소 안의 입력 칸 접미사(값 타입 원소면 [""], struct 원소면 [".a", ".b"]).
   * (2026-12-11, LOG_impl I-25) 동적 배열은 어디서 접근하든 이 배열 칸 하나로 나온다. `leafKinds` = 원소 칸마다 값 종류(화면 입력용),
   * `minLength` = 리터럴 index 로 접근한 가장 큰 원소 + 1(그 접근이 범위 안이려면 넣어야 하는 원소 수 — 안내용).
   */
  arrayElements?: ArraySchema | null
  /** (2026-12-02, 규칙 A) 인덱스 변수 — mapping 키 값에 영향을 주는 진입 이름. 값 하나로만 입력한다 */
  indexVar?: 'direct' | 'data' | 'control' | null
  /** (2026-12-02) 키 안 내부 호출을 진입 시점 식으로 바꾼 키(`userInfo[_msgSender()]` → `userInfo[msg.sender]`). 이 키로 입력하면 된다 */
  entryKey?: string | null
  /**
   * (2026-12-10, DECISIONS 27-18) index 가 for 반복 변수 — 머리(init·step·op·bound)를 구문으로 읽은 것. 키 템플릿(entryKey ?? key)의
   * var 자리에 init, init+step, … (bound 전까지)를 넣은 구체 키로 칸을 만든다((+) 입력 후보). bound 는 정수 리터럴 또는 진입 시점 식.
   */
  loopIndex?: { var: string; init: number; step: number; op: '<' | '<='; bound: string }[] | null
  /**
   * (2026-12-10) 키 템플릿이 진입 시점 키인 조건 — [읽는 경로, 먼저 쓰였을 수 있는 경로] 쌍이 모두 서로 다른 칸일 때만.
   * 입력한 값으로 두 경로가 같은 칸이 되면 이 칸은 실제 접근을 덮지 못한다(입력 자체는 진입 시점 칸 제약 그대로).
   */
  distinctFrom?: [string, string][] | null
}

export type DepStatus = 'ready' | 'building' | 'error'

export interface DepItem {
  name: string
  kind: 'interface' | 'library' | 'contract'
  status: DepStatus
}

export interface IntentItem {
  scopeKind: 'During' | 'Post'
  line?: number
  text: string
}

export interface AnalysisResult {
  scope: { contract: string; function: string }
  cfg: CFG
  /**
   * N4: Step Into 대상 callee 들의 CFG(상태 포함). 키 = `CalleeRef.key`.
   * ★ **호출 지점별로 분리**된다 — 같은 callee 를 두 곳에서 부르면 별개 엔트리다
   *   (엔진은 함수당 FunctionCFG 가 하나이고 복귀 시 원복하므로, 호출 지점마다 따로 떠낸다).
   */
  callees?: Record<string, CFG>
  verdict: VerdictItem[]
  top_vars: TopVar[]
  intents: IntentItem[]
  /** 분석이 노출하는 debuggable slots (사용자는 값만 채움) */
  debugSlots: DebugSlot[]
  /** (2026-11-27) 변수 방식 입력이 마지막 evaluate 에서 고른 칸 */
  slotCells?: Record<string, string>
  /** 마지막 evaluate 에 놓인 입력 수 (0 = 모든 진입 값 ⊤ 로 실행). 적용 전이면 undefined */
  appliedInputs?: number
  /** (2026-12-14, DECISIONS C-37) C3 함수 단위 종료 양상 — v1 범위 기준(scope 참고). 착지 대상이 아니라 요약 정보다(D5) */
  termination?: Termination | null
}

export interface Termination {
  mode: 'normal_only' | 'revert_only' | 'both' | 'none'
  normal_exit: boolean
  revert_reach: boolean
  sources: string[]
  unknown: string[]
  tags: string[]
  scope: string
}
