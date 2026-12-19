// 탐색 그래프 규칙 (순수 함수) — React 와 무관해 단독 테스트 가능. useNavigation 이 사용한다.
// 규칙 요약은 useNavigation.ts 머리말 참조.

import type { CFG, CFGEdge, CFGNode } from '../types/result'

// ───────────────────────── 인덱스 (CFG 당 1회) ─────────────────────────
// 별도 navigation graph 를 만들지 않는다 — 받은 CFG 에 조회용 인덱스만 붙인다.
interface NavIndex {
  byId: Map<string, CFGNode>
  succ: Map<string, CFGEdge[]>   // back_edge 제외
  pred: Map<string, CFGEdge[]>   // back_edge 제외
  headerLocs: Set<string>        // 조건 노드가 놓인 위치(locKey) — I8 규칙
}
const idxCache = new WeakMap<CFG, NavIndex>()
export function navIndex(cfg: CFG): NavIndex {
  let ix = idxCache.get(cfg)
  if (ix) return ix
  ix = { byId: new Map(), succ: new Map(), pred: new Map(), headerLocs: new Set() }
  for (const n of cfg.nodes) {
    ix.byId.set(n.id, n)
    if (has(n, 'condition')) ix.headerLocs.add(locKey(n))
  }
  for (const e of cfg.edges) {
    if (e.kind === 'back_edge') continue // fixpoint 로 흡수 — navigation 에서 숨김
    if (!ix.succ.has(e.from)) ix.succ.set(e.from, [])
    ix.succ.get(e.from)!.push(e)
    if (!ix.pred.has(e.to)) ix.pred.set(e.to, [])
    ix.pred.get(e.to)!.push(e)
  }
  idxCache.set(cfg, ix)
  return ix
}

export const has = (n: CFGNode | undefined, f: string) => !!n && (n.flags as string[]).includes(f)

/** CFG 안의 위치 키 (파일, 줄, modifier 호출 순번) — S2 의 위치와 같다. 프레임 파일 = ''. */
const locKey = (n: CFGNode): string =>
  `${n.origin?.dependency ? `dep:${n.origin.contract ?? '?'}` : ''}|${n.display_line}|${n.modifier_site?.index ?? -1}`
export const isLoopHead = (n: CFGNode | undefined): boolean =>
  has(n, 'condition') && ['while', 'for', 'do_while'].includes(n?.cond_type ?? '')

/** 루프 헤더 줄에 적힌 노드들(실행 순서) — for 의 초기식, 조건, 증가식. 루프 헤더가 아니면 그 노드 하나. */
export function headerParts(cfg: CFG, n: CFGNode): CFGNode[] {
  if (!isLoopHead(n)) return [n]
  const byId = navIndex(cfg).byId
  const predsOf = (id: string) => cfg.edges.filter((e) => e.to === id).map((e) => byId.get(e.from))   // back edge 도 본다
  const around = predsOf(n.id).flatMap((p) => (has(p, 'fixpoint_evaluation') ? predsOf(p!.id) : [p]))
  const part = (f: string) => [...new Set(around)].filter((p): p is CFGNode => has(p, f))
  return [...part('loop_init'), n, ...part('loop_incr')]
}

/** 도달 불가(⊥) — 엔진 `_is_bottom_env`("하나라도 BOTTOM")와 같은 기준. require 실패 sink 도 죽은 곳. */
export function isDead(cfg: CFG, id: string | undefined): boolean {
  if (!id) return true
  if (id === cfg.error_exit) return true
  const n = navIndex(cfg).byId.get(id)
  if (!n) return true
  const env = Object.keys(n.in_state).length > 0 ? n.in_state : n.state
  return Object.values(env).some((v) => v.includes('⊥'))
}

/** 이 지점을 실행하면 늘 되돌려지는가 — 실행한 직후의 상태가 ⊥ (늘 되돌리는 호출이 든 문장 등). 다른 길로 함수 끝이 살아 있어도 이 지점에서는 갈 곳이 없다. */
export const endsHere = (n: CFGNode | undefined): boolean => !!n && Object.values(n.state).some((v) => v.includes('⊥'))

/** 루프 헤더의 forward 는 loop exit(false) 하나뿐 — 루프 본문에 들어가지 않는다. */
function fwdEdges(cfg: CFG, id: string): CFGEdge[] {
  const ix = navIndex(cfg)
  const es = ix.succ.get(id) ?? []
  return isLoopHead(ix.byId.get(id)) ? es.filter((e) => e.kind === 'false') : es
}

/** 다음이 또 join 인 join — 연속 join 은 마지막 하나로 접는다(else-if 체인의 안쪽 join). */
function isCollapsedJoin(cfg: CFG, n: CFGNode): boolean {
  if (!has(n, 'merge')) return false
  const out = fwdEdges(cfg, n.id)
  return out.length === 1 && has(navIndex(cfg).byId.get(out[0].to), 'merge')
}

export function isLandable(cfg: CFG, n: CFGNode | undefined): boolean {
  if (!n) return false
  if (n.id === cfg.entry) return false
  if (has(n, 'exit')) return n.id === cfg.exit // RETURN/ERROR sink 는 착지 안 함, 함수 EXIT 는 "최종 상태"
  if (n.display_line < 0) return false         // (2026-12-19 사용자 결정, KNOWN_ISSUES I96) 줄이 없는 자리표(`unchecked {` 의 빈 지점)에는 서지 않는다
  if (has(n, 'fixpoint_evaluation') || has(n, 'loop_body')) return false
  // (K1) for 헤더의 init/incr 는 착지하지 않는다 — `for (uint i=0; …)` 한 줄에 착지 노드가
  //   둘(init·cond) 생겨 `landingAtLine` 이 배열 순서로 하나를 집었다. init 의 효과는
  //   for_cond 의 IN 에 이미 들어 있으므로 land closure 로 통과시켜도 정보 손실이 없다.
  if (has(n, 'loop_init') || has(n, 'loop_incr')) return false
  if ((has(n, 'branch_then') || has(n, 'branch_else')) && !has(n, 'loop_exit')) return false // 분기 더미
  // (2026-12-04, KNOWN_ISSUES I8) 한 줄 한 착지 — 블록을 닫는 노드(merge·loop_exit)가 조건 헤더와 **같은 줄**에 있으면
  //   (`} catch {}`, `} else if (c) {}`, `if (c) {}`, `while (c) {}`) 착지하지 않고 통과시킨다. 그 줄의 착지는 조건이고,
  //   블록이 닫힌 뒤 상태는 다음 착지 노드의 IN 이다(K1 의 for init/incr, do-while 출구와 같은 이유).
  if ((has(n, 'merge') || has(n, 'loop_exit')) && navIndex(cfg).headerLocs.has(locKey(n))) return false
  if (isCollapsedJoin(cfg, n)) return false
  return true
}

/** 한 edge 를 따라가 처음 만나는 착지 노드 (비착지 노드는 통과). 죽은 곳이면 undefined. */
function landFwd(cfg: CFG, first: string, seen = new Set<string>()): string | undefined {
  let cur: string | undefined = first
  while (cur && !seen.has(cur)) {
    seen.add(cur)
    // return 문 뒤의 RETURN sink 는 EXIT 로 이어지는 엣지가 없다 — 정상 반환 = 함수 끝(EXIT)
    if (cur === cfg.return_exit) return cfg.exit
    if (isDead(cfg, cur)) return undefined
    const n = navIndex(cfg).byId.get(cur)
    if (isLandable(cfg, n)) return cur
    const out: CFGEdge[] = fwdEdges(cfg, cur).filter((e) => !isDead(cfg, e.to))
    // 비착지 노드(더미·φ·접힌 join)에서 갈라지는 일은 구조상 없다(분기는 조건 노드 = 착지) — 있으면 버그로 드러낸다.
    if (out.length > 1) throw new Error(`navigation: non-landable node '${n?.name ?? cur}' has ${out.length} successors`)
    cur = out[0]?.to
  }
  return undefined
}

// ───────────────────── 탐색 그래프 NG (단일 관계) ─────────────────────
// Step Forward 와 Step Backward 는 **같은 간선 집합**에서 나온다. 예전에는 두 함수가
// 서로 다른 규칙을 썼다 — forward 는 루프 헤더에서 true 간선을 잘라 본문에 들어가지 않는데,
// backward 는 `pred` 를 그대로 쓰고 `loop_body` 노드를 통과해 본문을 거쳐 나왔다. 그래서
// `Pred ≠ Succ⁻¹` 이었고(루프 본문 안 `return` 에서 반례), EXIT 에서 한 칸 뒤로 갔다가
// 한 칸 앞으로 오면 제자리가 아니었다. 이제 대칭은 **구성상 자명**하다.

export type NavEdgeKind =
  | 'normal' | 'true' | 'false'
  | 'loop_exit_normal'   // 루프 조건 실패로 탈출
  | 'loop_exit_break'    // 본문의 break 로 탈출
  | 'loop_exit_return'   // 본문의 return 으로 함수 종료

export interface NavEdge {
  /** 출발 착지 노드 (또는 cfg.entry — `firstLanding` 용) */
  from: string
  /** 도착 착지 노드 */
  to: string
  kind: NavEdgeKind
  /** 루프 탈출: 그 경로를 만든 노드 (break / return 문) */
  via?: string
  /** 루프 탈출: 그 경로**만**의 상태 (loop exit 노드의 join 이 아니다) */
  state?: Record<string, string>
}

const edgeCache = new WeakMap<CFG, NavEdge[]>()

/** 루프 탈출 요약(K3)에서 NG 간선을 만든다. 요약이 없으면(구조 단계) undefined. */
function loopExitEdges(cfg: CFG, h: CFGNode): NavEdge[] | undefined {
  const les = h.loop_exits
  if (!les || les.length === 0) return undefined
  const out: NavEdge[] = []
  for (const le of les) {
    if (!le.feasible) continue            // ⊥ 경로 — 엔진이 join 에서 제외한 것
    if (le.kind === 'revert') continue    // ERROR sink 는 착지 대상이 아니다(요약으로만 보여준다)
    const target = le.to === cfg.return_exit ? cfg.exit : landFwd(cfg, le.to)
    if (!target) continue
    const kind: NavEdgeKind =
      le.kind === 'break' ? 'loop_exit_break'
        : le.kind === 'return' ? 'loop_exit_return'
          : 'loop_exit_normal'
    out.push({ from: h.id, to: target, kind, via: le.from_, state: le.state })
  }
  return out
}

/** NG 의 간선 전체 — 착지 노드(+entry) 사이의 간선만. CFG 당 1회 계산해 캐시한다. */
export function navEdges(cfg: CFG): NavEdge[] {
  let es = edgeCache.get(cfg)
  if (es) return es
  es = []
  const ix = navIndex(cfg)
  for (const n of cfg.nodes) {
    if (n.id !== cfg.entry && !isLandable(cfg, n)) continue
    if (n.id !== cfg.entry && (isDead(cfg, n.id) || endsHere(n))) continue     // (2026-12-18 사용자 결정) 늘 되돌리는 return 에서 ⊥ 인 함수 끝으로 가지 않는다
    if (isLoopHead(n)) {
      const le = loopExitEdges(cfg, n)
      if (le) { es.push(...le); continue }   // 요약이 있으면 그것이 유일한 출구 정의
    }
    for (const e of fwdEdges(cfg, n.id)) {
      const l = landFwd(cfg, e.to)
      if (!l) continue
      const kind: NavEdgeKind = e.kind === 'true' ? 'true' : e.kind === 'false' ? 'false' : 'normal'
      es.push({ from: n.id, to: l, kind })
    }
  }
  edgeCache.set(cfg, es)
  return es
}

/** 이 노드에서 나가는 NG 간선 (kind·state 까지 — UI 가 "왜 이 경로인가" 를 설명할 때 쓴다). */
export const navEdgesFrom = (cfg: CFG, from: string): NavEdge[] =>
  navEdges(cfg).filter((e) => e.from === from)

const uniq = (xs: string[]): string[] => {
  const out: string[] = []
  for (const x of xs) if (!out.includes(x)) out.push(x)
  return out
}

/** 커서에서 Step Forward 후보들 = Succ(from). */
export const forwardCands = (cfg: CFG, from: string): string[] =>
  uniq(navEdges(cfg).filter((e) => e.from === from).map((e) => e.to))

/** 커서에서 Step Backward 후보들 = Pred(from). Succ 과 **같은 간선 집합**에서 나온다. */
export const backwardCands = (cfg: CFG, from: string): string[] =>
  uniq(navEdges(cfg).filter((e) => e.to === from).map((e) => e.from)).filter((id) => id !== cfg.entry)

/** 함수 첫 착지 노드 (entry 다음). */
export function firstLanding(cfg: CFG): string {
  return forwardCands(cfg, cfg.entry)[0] ?? cfg.exit
}

// ───────────────────── 소스 위치 (파일, 줄) ─────────────────────
// (2026-11-30) 노드의 위치 = (파일, 줄). 프레임의 파일이 기본이고, 다른 파일에 정의된 modifier 를 펼쳐 넣은 노드는
//   그 정의 파일이다(`origin`) — 줄 번호가 그 파일 기준이라 프레임 파일 줄과 섞이면 안 된다(KNOWN_ISSUES I20-9).
//   한 헤더 줄의 modifier 인자 바인딩(`M::ARGS`)은 modifier 호출마다 하나씩 실제로 방문되며(실행 순서 그대로 둔다),
//   위치를 (파일, 줄, modifier 호출 순번) 으로 구별한다. breakpoint 는 (파일, 줄)이고 그 줄의 착지 노드 **모두**에서 멈춘다
//   (2026-12-18 사용자 결정 — 예전엔 첫 modifier 호출에서만). Jump 는 한 곳으로 가야 하므로 첫 호출 = 함수 진입점이다(`anchorsAt` 의 맨 앞).

/** 노드가 놓인 파일 키 — '' = 편집 중인 파일, `dep:<컨트랙트>` = 의존성 파일. */
export const nodeFileKey = (frameFileKey: string, n: CFGNode | undefined): string =>
  n?.origin ? (n.origin.dependency ? `dep:${n.origin.contract ?? '?'}` : '') : frameFileKey

/** (파일, 줄) 의 착지 노드들 — 헤더 줄이면 modifier 호출 순서대로. */
export const anchorsAt = (cfg: CFG, frameFileKey: string, fileKey: string, line: number): CFGNode[] =>
  cfg.nodes.filter((n) => n.display_line === line && isLandable(cfg, n) && nodeFileKey(frameFileKey, n) === fileKey)
    .sort((a, b) => (a.modifier_site?.index ?? 0) - (b.modifier_site?.index ?? 0))

/** 이 줄에 breakpoint 를 걸 수 있나 — 착지 노드가 있는 줄만 (루프 본문 줄은 불가, U5). */
export const canBreakpointOnLine = (cfg: CFG, frameFileKey: string, fileKey: string, line: number): boolean =>
  anchorsAt(cfg, frameFileKey, fileKey, line).length > 0

/** 그 줄의 착지 노드가 전부 도달 불가(⊥) 인가. */
export const isLineUnreachable = (cfg: CFG, frameFileKey: string, fileKey: string, line: number): boolean => {
  const on = anchorsAt(cfg, frameFileKey, fileKey, line)
  return on.length > 0 && on.every((n) => isDead(cfg, n.id))
}

/** (2026-12-19 사용자 결정) do-while 본문의 첫 번째 실행인 지점인가 — `do B while (c);` = `B` 다음에 `while (c) B` 이고, 앞의 B 에만 선다.
 *  엔진이 본문을 펼친 사본의 이름 끝에 `_peel` 을 붙인다(DynamicCFGBuilder.peel_do_while). 표시에만 쓴다. */
export const isFirstRun = (n: CFGNode | undefined): boolean => !!n?.name?.endsWith('_peel')

/** 왜 도달 불가인가 — 죽은 구간을 거슬러 올라가 처음 만나는 살아 있는 조건 노드(그 분기가 ⊥). */
export function whyUnreachable(cfg: CFG, id: string): CFGNode | undefined {
  const ix = navIndex(cfg)
  const seen = new Set<string>()
  const stack = [id]
  while (stack.length) {
    const cur = stack.pop()!
    if (seen.has(cur)) continue
    seen.add(cur)
    for (const e of ix.pred.get(cur) ?? []) {
      if (!isDead(cfg, e.from)) {
        const pn = ix.byId.get(e.from)
        if (has(pn, 'condition')) return pn
      } else stack.push(e.from)
    }
  }
  return undefined
}

