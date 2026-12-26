// ★ 실엔진 교체 지점(seam). engine_server(FastAPI) → engine_api 계약과 1:1.
// 인터랙티브 = 3콜(analyze/evaluate/verify), dirty 신호는 호출 tier가 곧 전달.
//   코드 편집 → analyzeStructure (+ 하위 evaluate/verify)
//   값 변경   → evaluate (+ verify)
//   intent 변경 → setIntents(슬롯 재도출, M8) + verify
// navigation 은 로컬(0콜).
// 서버 세션("contract.func")이 3콜을 묶어 states 캐시/standalone P2 활용.

import type {
  AnalysisResult,
  CFG,
  DebugSlot,
  IntentItem,
  RangeValue,
  Termination,
  TopVar,
  VerdictItem,
} from '../types/result'

const BASE =
  ((import.meta as unknown as { env?: { VITE_ENGINE_URL?: string } }).env?.VITE_ENGINE_URL) ??
  'http://127.0.0.1:8000'

export interface AnalyzeRequest {
  contract: string
  func: string
  source: string
  inputs: Record<string, RangeValue> // slotKey → 값
  intents?: IntentItem[]
  /** (2026-11-27) 첨부 의존성 {이름: 원문} — 서버가 레지스트리로 빌드해 세션에 로드한다 */
  deps?: Record<string, string>
}

export interface Diagnostic {
  line: number
  message: string
  severity: 'error' | 'warning'
  /** (2026-10-22·11-24) syntax = 문법 게이트, compile = solc 오류, semantic = 사용자 소스 의미 오류 (engine_api.Diagnostic.category) */
  category?: 'syntax' | 'compile' | 'semantic'
  /** (2026-12-01) 디버그 입력 판정 — 키 단위로 거부된 입력에만 (engine_api.Diagnostic 과 1:1) */
  inputVerdict?: 'Contradictory' | 'Unsupported' | 'Invalid'
  inputReason?: 'contradictory' | 'unsupported' | 'missing_dependency' | 'index_var_range' | 'malformed' | 'type_path'
}

// analyze() = CFG 구조 + 빈 슬롯 (값/상태 없음) + syntax diagnostics
export interface StructureResult {
  scope: { contract: string; function: string }
  cfg: CFG // nodes.state == {} (구조만)
  debugSlots: DebugSlot[]
  diagnostics: Diagnostic[]
}

// evaluate() = fixpoint 후 states 채워진 CFG (navigation substrate) + ⊤ 변수
export interface EvaluateResult {
  scope: { contract: string; function: string }
  cfg: CFG // nodes.state 채워짐
  /** Step Into 대상 callee CFG (키 = CalleeRef.key) */
  callees?: Record<string, CFG>
  top_vars: TopVar[]
  diagnostics?: Diagnostic[] // debug 값 입력 오류(잘못된 interval 등) — 슬롯 옆 표시
  /** (2026-11-27) 변수 방식 입력 키 → 이번 입력에서 고른 칸 (`userInfo[0][msg.sender].amount` → `userInfo[0][AddressSet({1})].amount`) */
  slotCells?: Record<string, string>
  /** (2026-11-27) 이번 실행에 놓인 입력 수. 0 = 입력 없이 적용 → 모든 진입 값 ⊤ */
  appliedInputs?: number
  /** (2026-12-14, DECISIONS C-37) C3 종료 양상 — engine_server /evaluate 가 보낸다. 2026-12-26 계약 대조에서 빠진 것을 찾아 더함(navCore 의 되돌림 자리) */
  termination?: Termination | null
}

// verify() = intent 판정
export interface VerifyResult {
  verdict: VerdictItem[]
}

// outline() = 이 소스에 있는 디버그 가능한 함수 목록.
// 스코프(contract/func)가 정해지기 *전에* 부르는 유일한 호출이라 세션 키와 무관하다.
export interface FunctionOutline {
  contract: string
  name: string
  signature: string
  startLine: number
  endLine: number
  source: string
}

export interface OutlineResult {
  functions: FunctionOutline[]
  contracts: string[]
}

async function post<T>(path: string, req: AnalyzeRequest): Promise<T> {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  })
  if (!res.ok) {
    throw new Error(`engine ${path} ${res.status}: ${await res.text()}`)
  }
  return (await res.json()) as T
}

/** 함수 목록 — 파일 열기/편집 시. 함수 목록이 mock 고정이던 문제 해결. */
export async function outline(source: string): Promise<OutlineResult> {
  const res = await fetch(BASE + '/outline', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source }),
  })
  if (!res.ok) throw new Error(`engine /outline ${res.status}: ${await res.text()}`)
  return (await res.json()) as OutlineResult
}

/** 코드 편집 tier — CFG 구조 + debug 슬롯 + diagnostics. [코드 변경 트리거] */
export async function analyzeStructure(req: AnalyzeRequest): Promise<StructureResult | null> {
  return post<StructureResult>('/analyze', req)
}

/** intent tier(슬롯) — CFG 는 그대로, intent 가 참조하는 진입 값까지 debug 슬롯 재도출. (M8) */
export async function setIntents(req: AnalyzeRequest): Promise<StructureResult> {
  return post<StructureResult>('/set_intents', req)
}

/** 값 tier — debug 값 seed → fixpoint → CFG-with-states. [값 변경 트리거] */
export async function evaluate(req: AnalyzeRequest): Promise<EvaluateResult | null> {
  return post<EvaluateResult>('/evaluate', req)
}

/** intent tier — states 읽어 판정. [intent 변경 트리거] */
export async function verify(req: AnalyzeRequest): Promise<VerifyResult> {
  return post<VerifyResult>('/verify', req)
}
