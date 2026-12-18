// 탐색 연산의 의미론 (순수 함수, 2026-11-30 B1) — React 와 무관해 Node 에서 단독 테스트한다(`frontend/test/`).
//
// 설정(configuration) C = (stack, bps, F+, F-, folded, msg)
//   · stack  — 프레임 스택. 프레임 = (cfgKey, node, fileKey, calleeIdx) (+ 표시용 label·소스 범위)
//   · bps    — breakpoint 집합. 키 = (소스 파일, 줄) (U6)
//   · F+/F-  — 하이라이트된 forward / backward 후보 (분기·합류점에서 고르게 할 때)
//   · folded — 직전 step 이 접고 넘어온 루프 헤더
//   · msg    — 사용자 안내
// 연산마다 `(ctx, C, 인자) → C'`. 엔진은 부르지 않는다 — ctx 의 Result(CFG-with-states) 위 커서 이동일 뿐이다.
// 그래프 규칙(착지 노드·feasibility·land closure·NG 간선)은 `navGraph.ts`, 규칙 요약은 `useNavigation.ts` 머리말.
//
// 이 파일은 Node 의 type stripping 으로 바로 실행되므로 지울 수 있는 TS 문법만 쓰고, 값 import 는 `.ts` 확장자를 붙인다.

import type { AnalysisResult, CalleeRef, CFG, CFGNode } from '../types/result'
import { anchorsAt, backwardCands, endsHere, firstLanding, forwardCands, has, headerParts, isDead, isLandable, isLoopHead, navIndex, nodeFileKey } from './navGraph.ts'

// ★ N4. 호출 스택 한 칸. `cfgKey === null` 이 타겟 함수 프레임이다.
//   callee 프레임은 `result.callees[cfgKey]` 의 CFG 위에서 움직인다.
//   부모 프레임의 `node` 는 **호출 지점에 그대로 남겨 둔다** → Step Out 은 pop 만 하면 된다.
export interface Frame {
  cfgKey: string | null
  node: string
  label: string                 // "Pool.withdraw" / "Math.mulDiv"
  contract?: string | null
  name?: string | null
  startLine?: number | null     // callee 소스 범위 (같은 파일이면 store.functions 로도 찾는다)
  endLine?: number | null
  /** 이 프레임의 소스 파일 키 — '' = 편집 중인 파일, `dep:<컨트랙트>` = 의존성 파일 (breakpoint 키, U6) */
  fileKey: string
  /** 이 노드에서 다음 Step Into 가 들어갈 callee 순번 (엔진 평가 순서). 커서가 움직이면 0. */
  calleeIdx: number
}

export interface Config {
  stack: Frame[]
  bps: ReadonlySet<string>
  /** F+ — 다중 후보 forward 하이라이트 */
  hiSuccs: string[]
  /** F- — 다중 후보 backward 하이라이트 */
  hiPreds: string[]
  folded: string | undefined
  msg: string
}

export interface NavCtx {
  result: AnalysisResult | undefined
  /** (contract, name) 이 편집 중인 파일의 함수인가 — 프레임의 fileKey 를 정한다. */
  isLocal: (contract?: string | null, name?: string | null) => boolean
}

// (2026-12-18 사용자 결정) 호출 깊이의 상한을 두지 않는다(예전엔 16). 재귀로 다시 부른 함수는 엔진이 본문을 펼치지 않고 요약하므로
//   (Engine._recursive_call_summary) 한 호출 경로에 같은 함수가 두 번 나오지 않는다 — 경로의 길이가 유한하고, 엔진이 준 callee CFG 도 유한하다.

export const bpKey = (fileKey: string, line: number) => `${fileKey}:${line}`

const EMPTY_CFG: CFG = { entry: '', exit: '', nodes: [], edges: [] }

// ───────────────────────── 보조 ─────────────────────────
export const cfgOf = (ctx: NavCtx, key: string | null): CFG =>
  (key ? ctx.result?.callees?.[key] : ctx.result?.cfg) ?? EMPTY_CFG

const fileKeyOf = (ctx: NavCtx, contract?: string | null, name?: string | null): string =>
  ctx.isLocal(contract, name) ? '' : `dep:${contract ?? '?'}`

export const rootFrame = (ctx: NavCtx, node?: string): Frame => ({
  cfgKey: null,
  node: node ?? ctx.result?.cfg.entry ?? '',
  label: ctx.result ? `${ctx.result.scope.contract}.${ctx.result.scope.function}` : '(target)',
  fileKey: '',
  calleeIdx: 0,
})

const calleeFrame = (ctx: NavCtx, r: CalleeRef, node: string): Frame => ({
  cfgKey: r.key, node, label: r.label, contract: r.contract, name: r.name,
  startLine: r.start_line, endLine: r.end_line, fileKey: fileKeyOf(ctx, r.contract, r.name), calleeIdx: 0,
})

const topOf = (c: Config): Frame | undefined => c.stack[c.stack.length - 1]

/** 반복문의 호출에 다는 이유 (2026-12-18 사용자 결정 "반복문은 들어가지 말자. 조건식에 있더라도.") */
export const LOOP_CALL = '반복문의 호출에는 들어가지 않습니다'

/** 이 지점의 호출 목록(실행 순서). 루프 헤더면 헤더 줄(초기식·조건·증가식)의 호출 전부이고, 어느 것에도 들어가지 않는다. */
export const callsAt = (cfg: CFG, n: CFGNode | undefined): CalleeRef[] =>
  n && isLoopHead(n)
    ? headerParts(cfg, n).flatMap((p) => p.callees ?? []).map((r) => ({ ...r, enterable: false, reason: LOOP_CALL }))
    : n?.callees ?? []

const enterableRefs = (ctx: NavCtx, cfg: CFG, n: CFGNode | undefined): CalleeRef[] =>
  callsAt(cfg, n).filter((r) => r.enterable && r.key && ctx.result?.callees?.[r.key])

/** 이 노드에 breakpoint 가 걸렸나 — 키 = (노드의 파일, 줄), 그 줄의 착지 노드 모두. frameFileKey = 그 CFG 프레임의 파일. */
const isBp = (bps: ReadonlySet<string>, cfg: CFG, frameFileKey: string, id: string): boolean => {
  const n = navIndex(cfg).byId.get(id)
  return !!n && n.display_line >= 0 && isLandable(cfg, n) && bps.has(bpKey(nodeFileKey(frameFileKey, n), n.display_line))
}

const landingAtLine = (cfg: CFG, frameFileKey: string, fileKey: string, line: number): string | undefined =>
  anchorsAt(cfg, frameFileKey, fileKey, line)[0]?.id

const loopFoldFrom = (cfg: CFG, from: string, to: string): string | undefined => {
  const ix = navIndex(cfg)
  return isLoopHead(ix.byId.get(from)) && has(ix.byId.get(to), 'loop_exit') ? from : undefined
}

/** 표시 마크(F+·F-·folded·msg)를 지운다. */
const cleared = (c: Config): Config => ({ ...c, hiSuccs: [], hiPreds: [], folded: undefined, msg: '' })

const withMsg = (c: Config, msg: string): Config => ({ ...c, msg })

/** 스택을 루트 프레임 하나로 바꾸고 마크를 지운다. */
const resetTo = (ctx: NavCtx, c: Config, node?: string): Config => cleared({ ...c, stack: [rootFrame(ctx, node)] })

/** 현재 프레임 안에서 이동. 부모 프레임의 node 는 호출 지점에 그대로 남는다(Step Out = pop). */
const go = (c: Config, id: string | undefined,
  opts: { preds?: string[]; succs?: string[]; folded?: string; msg?: string } = {}): Config => {
  if (!id || c.stack.length === 0) return c
  const stack = c.stack.slice()
  stack[stack.length - 1] = { ...stack[stack.length - 1], node: id, calleeIdx: 0 }
  return { ...c, stack, hiPreds: opts.preds ?? [], hiSuccs: opts.succs ?? [], folded: opts.folded, msg: opts.msg ?? '' }
}

// ───────────────────── 설정 만들기·관찰 ─────────────────────
export const initialConfig = (ctx: NavCtx): Config =>
  ({ stack: [rootFrame(ctx)], bps: new Set(), hiSuccs: [], hiPreds: [], folded: undefined, msg: '' })

export interface NavView {
  cursor: string
  node: CFGNode | undefined
  activeCfg: CFG
  /** 커서 노드의 호출 목록(실행 순서) — 들어가지 않는 것은 이유가 붙는다. */
  calls: CalleeRef[]
  /** 이 지점에서 더 갈 수 없을 때, 여기서 시작한 되돌림의 자리들(실행 순서). */
  reverts: RevertSite[]
  /** 지금 보이는 파일 = 커서 노드의 파일 (다른 파일 modifier 본문이면 그 파일). */
  fileKey: string
  /** 지금 보이는 파일의 breakpoint 줄. */
  breakpoints: Set<number>
  /** Select Successor 후보 — 커서의 NG out-degree 가 2 이상일 때 그 후보들. */
  succCandidates: string[]
  /** Select Predecessor 후보 (같은 규칙, backward). */
  predCandidates: string[]
}

export function view(ctx: NavCtx, c: Config): NavView {
  const top = topOf(c)
  const cursor = top?.node ?? ''
  const activeCfg = cfgOf(ctx, top?.cfgKey ?? null)
  const node = navIndex(activeCfg).byId.get(cursor)
  const fileKey = nodeFileKey(top?.fileKey ?? '', node)
  const breakpoints = new Set<number>()
  const pre = `${fileKey}:`
  c.bps.forEach((k) => { if (k.startsWith(pre)) breakpoints.add(Number(k.slice(pre.length))) })
  // ★ (2026-10-29) 후보는 **언제나 커서의 실제 NG 차수**에서 나온다. 예전엔 직전 step 이 남긴
  //   `highlightedSuccs`(다른 노드의 frontier)를 먼저 썼고, 그게 §2.1 결함의 출처였다.
  //   이렇게 하면 "조건 노드인데 후속이 1개" 인 경우(한쪽 분기가 ⊥, 또는 체인의 마지막 catch)에
  //   선택 UI 가 뜨지 않는다 — 가용성을 `condition` 플래그가 아니라 out-degree 로 판정한다.
  const fc = forwardCands(activeCfg, cursor)
  const bc = backwardCands(activeCfg, cursor)
  return {
    cursor,
    node,
    activeCfg,
    calls: callsAt(activeCfg, node),
    reverts: node && cursor !== activeCfg.exit && !isDead(activeCfg, cursor) && forwardCands(activeCfg, cursor).length === 0 ? revertsFrom(ctx, top?.cfgKey ?? null, node) : [],
    fileKey,
    breakpoints,
    succCandidates: fc.length > 1 ? fc : [],
    predCandidates: bc.length > 1 ? bc : [],
  }
}

// ───────────────────── 늘 되돌리는 지점 (2026-12-18 사용자 결정) ─────────────────────
//   `return _castVote(…);` 에서 부른 함수가 늘 되돌리면 Step Forward 는 커서를 옮기지 않고 어느 require·revert 에서 되돌려졌는지 보인다.
//   자리는 엔진의 종료 기록(termination.sources — "<지점>" 또는 "<호출 경로>:<지점>", 실행 순서)에서 이 지점 아래의 것이다.
export interface RevertSite {
  /** 화면의 글 — "_castVote 273행 require", 이 지점 자신이면 "이 줄의 require" */
  label: string
  /** 그 자리까지의 호출 경로(지금 프레임 아래, 바깥부터)와 그 지점. 들어가지 않는 호출 안이거나 설 수 없는 지점이면 없다. */
  go?: { keys: string[]; node: string }
}

const siteOf = (cfg: CFG, key: string): CFGNode | undefined => cfg.nodes.find((n) => n.callees?.some((r) => r.key === key))

/** 루프 헤더면 본문과 헤더 줄의 지점들까지, 아니면 그 지점 하나 — 되돌림이 이 지점에서 시작했는가를 가리는 범위. */
function ownNodes(cfg: CFG, n: CFGNode): Set<string> {
  const own = new Set(headerParts(cfg, n).map((p) => p.id))
  if (!isLoopHead(n)) return own
  const ix = navIndex(cfg)
  const todo = (ix.succ.get(n.id) ?? []).filter((e) => e.kind === 'true').map((e) => e.to)
  while (todo.length) {
    const id = todo.pop()!
    if (own.has(id) || !has(ix.byId.get(id), 'loop_body')) continue
    own.add(id)
    for (const e of ix.succ.get(id) ?? []) todo.push(e.to)
  }
  return own
}

function revertsFrom(ctx: NavCtx, frameKey: string | null, at: CFGNode): RevertSite[] {
  const callees = ctx.result?.callees ?? {}
  const frameCfg = cfgOf(ctx, frameKey)
  const own = ownNodes(frameCfg, at)
  const under = (k: string) => (frameKey === null ? true : k === frameKey || k.startsWith(`${frameKey}>`))
  const out: RevertSite[] = []
  for (const s of ctx.result?.termination?.sources ?? []) {
    const key = Object.keys(callees).find((k) => s.startsWith(`${k}:`) && navIndex(callees[k]).byId.has(s.slice(k.length + 1))) ?? null
    const cfg = cfgOf(ctx, key)
    const n = navIndex(cfg).byId.get(key === null ? s : s.slice(key.length + 1))
    if (!n || (key === null ? frameKey !== null : !under(key))) continue
    const kind = n.cond_type ?? 'revert'
    if (key === frameKey) {
      if (own.has(n.id)) out.push({ label: n.id === at.id ? `이 줄의 ${kind}` : `${n.display_line}행 ${kind}` })
      continue
    }
    // 지금 프레임에서 그 자리까지의 호출들, 바깥부터
    const keys = Object.keys(callees).filter((k) => k !== frameKey && under(k) && (k === key || key!.startsWith(`${k}>`))).sort((a, b) => a.length - b.length)
    const first = siteOf(frameCfg, keys[0])
    if (!first || !own.has(first.id)) continue
    let cur = frameCfg
    let enter = isLandable(cfg, n)
    for (const k of keys) {
      const site = siteOf(cur, k)
      enter = enter && isLandable(cur, site) && enterableRefs(ctx, cur, site).some((r) => r.key === k)
      cur = cfgOf(ctx, k)
    }
    const ref = siteOf(cfgOf(ctx, keys.length > 1 ? keys[keys.length - 2] : frameKey), key!)!.callees!.find((r) => r.key === key)!
    out.push({ label: `${ref.name ?? ref.label} ${n.display_line}행 ${kind}`, go: enter ? { keys, node: n.id } : undefined })
  }
  return out
}

/** 되돌림의 자리로 간다 — Step Into 로 들어간 것과 같은 프레임(부른 지점, 다음 호출 번호)을 쌓는다. 갈 수 없는 자리면 그대로. */
export function goToRevert(ctx: NavCtx, c: Config, i: number): Config {
  const go = view(ctx, c).reverts[i]?.go
  if (!go) return c
  const stack = c.stack.slice()
  go.keys.forEach((k, d) => {
    const top = stack[stack.length - 1]
    const cfg = cfgOf(ctx, top.cfgKey)
    const site = d === 0 ? navIndex(cfg).byId.get(top.node)! : siteOf(cfg, k)!
    const idx = enterableRefs(ctx, cfg, site).findIndex((r) => r.key === k)
    stack[stack.length - 1] = { ...top, node: site.id, calleeIdx: idx + 1 }
    stack.push(calleeFrame(ctx, enterableRefs(ctx, cfg, site)[idx], d === go.keys.length - 1 ? go.node : cfgOf(ctx, k).entry))
  })
  return cleared({ ...c, stack })
}

// ───────────────────── 결과가 바뀔 때 ─────────────────────
// ★ Apply(evaluate) 마다 커서를 **타겟 함수의 첫 착지 노드**로 리셋한다 (2026-10-29 사용자 결정).
//   디버깅 입력이 바뀌면 모든 값이 바뀌므로 처음부터 다시 읽는 것이 자연스럽고, 전함수이며,
//   구조가 바뀐 경우까지 한 규칙으로 덮는다. 특정 지점을 다시 보려면 그 줄에 breakpoint 를
//   걸고 Continue 한다(그래야 callee 안이어도 프레임이 올바르게 복원된다).
export const onApply = (ctx: NavCtx, c: Config): Config =>
  ctx.result ? resetTo(ctx, c, firstLanding(ctx.result.cfg)) : c

/** 코드 편집으로 구조만 바뀜 — uid 라 남은 노드는 그대로. 사라진 노드/callee 를 가리키는 프레임이 있으면 타겟 첫 착지로. */
export function onStructureChange(ctx: NavCtx, c: Config): Config {
  const result = ctx.result
  if (!result) return c
  const valid = c.stack.every((f) => {
    const cfg = f.cfgKey ? result.callees?.[f.cfgKey] : result.cfg
    return !!cfg && navIndex(cfg).byId.has(f.node)
  })
  return valid ? c : resetTo(ctx, c, firstLanding(result.cfg))
}

// ───────────────────── 프레임 안 이동 ─────────────────────
// ★ (2026-10-29) 분기에서는 **멈춰서 고르게 한다**.
//   예전엔 임의로 `cands[0]` 에 착지하고 형제를 하이라이트했다. 그래서 `selectSuccessor` 가
//   "커서에서 나가는 간선이 아닌" 이동을 허용해야 했고(B 에 서서 C 로 점프),
//   **"모든 이동은 커서의 NG 간선을 따른다"** 가 거짓이었다. 멈추면 그 성질이 참이 되고,
//   분기마다 feasible 경로가 몇 개인지가 매번 드러난다 — 추상 디버거에서는 비용이 아니라
//   정보다(구체 실행은 한쪽만 일어나니 애초에 질문이 성립하지 않는다).
export function stepForward(ctx: NavCtx, c: Config): Config {
  const { activeCfg, cursor, node, reverts } = view(ctx, c)
  const cands = forwardCands(activeCfg, cursor)
  if (cands.length === 0) {
    if (cursor !== activeCfg.exit)
      return withMsg(c, isDead(activeCfg, cursor) ? '도달 불가(⊥)인 지점입니다.'
        : reverts.length > 0 ? `여기서 항상 되돌려집니다 — ${reverts.map((r) => r.label).join(', ')}`
          : endsHere(node) ? '여기서 항상 되돌려집니다. 코드에 적힌 require·revert 때문은 아닙니다(산술 넘침, 0 으로 나누기, 배열 범위 등).'
            : '이후 모든 경로가 도달 불가(⊥)입니다.')
    if (c.stack.length <= 1) return withMsg(c, '함수 끝입니다.')
    // (2026-12-18 사용자 결정) 불린 함수의 끝에서는 부른 자리로 돌아간다 — Step Out 과 같다(부모의 node·calleeIdx 유지). 끝이 ⊥ 이면 돌아가는 실행이 없다.
    return isDead(activeCfg, cursor) ? withMsg(c, '함수 끝입니다. 이 호출은 정상으로 끝나지 않아 부른 자리로 돌아가지 않습니다.') : stepOut(ctx, c)
  }
  if (cands.length > 1)
    return { ...c, hiSuccs: cands, hiPreds: [], folded: undefined,
      msg: `분기입니다 — 갈 수 있는 경로 ${cands.length}개 중 하나를 고르세요.` }
  return go(c, cands[0], { folded: loopFoldFrom(activeCfg, cursor, cands[0]) })
}

export function stepBackward(ctx: NavCtx, c: Config): Config {
  const { activeCfg, cursor } = view(ctx, c)
  const cands = backwardCands(activeCfg, cursor)
  if (cands.length === 0) return withMsg(c, '이전 지점이 없습니다.')
  if (cands.length > 1)
    return { ...c, hiPreds: cands, hiSuccs: [], folded: undefined,
      msg: `합류점입니다 — 들어온 경로 ${cands.length}개 중 하나를 고르세요.` }
  return go(c, cands[0])
}

//  커서에서 나가는/들어오는 NG 간선만 허용한다(형제 허용 절 제거). 아니면 설정 그대로.
export function selectSuccessor(ctx: NavCtx, c: Config, id: string): Config {
  const { activeCfg, cursor } = view(ctx, c)
  return forwardCands(activeCfg, cursor).includes(id) ? go(c, id, { folded: loopFoldFrom(activeCfg, cursor, id) }) : c
}

export function selectPredecessor(ctx: NavCtx, c: Config, id: string): Config {
  const { activeCfg, cursor } = view(ctx, c)
  return backwardCands(activeCfg, cursor).includes(id) ? go(c, id) : c
}

// ───────────────────── 프레임 이동 ─────────────────────
/** 들어가지 않는 호출의 짧은 이유 — 외부 호출의 긴 설명만 줄이고 나머지(반복문, 재귀, 본문 없는 함수, 함수 타입 변수, 오류 문구 함수)는 그대로. */
export const whyNotEnter = (r: CalleeRef): string =>
  !r.reason || r.reason.startsWith('외부 호출') ? '외부 호출이라 들어가지 않음' : r.reason

// ★ N4. callee CFG 로 하강(push). 같은 노드에서 반복하면 **엔진 평가 순서대로** 다음 callee 로.
export function stepInto(ctx: NavCtx, c: Config): Config {
  const { node, activeCfg, calls: all } = view(ctx, c)
  const refs = enterableRefs(ctx, activeCfg, node)
  const i = topOf(c)?.calleeIdx ?? 0
  if (i >= refs.length) {
    // (2026-12-17 사용자 결정, DECISIONS C-45) 남은 것이 들어가지 않는 호출뿐이면 그 이름과 이유를 말한다
    const last = refs[refs.length - 1]
    const rest = all.slice(last ? all.lastIndexOf(last) + 1 : 0).filter((r) => !r.enterable)
    const why = [...new Set(rest.map(whyNotEnter))].map((w) => `${rest.filter((r) => whyNotEnter(r) === w).map((r) => r.label).join(', ')} — ${w}`)
    return withMsg(c, rest.length > 0 ? `${why.join(' · ')}.`
      : refs.length === 0 ? '이 줄에는 호출이 없습니다.' : '이 줄의 호출을 모두 지났습니다.')
  }
  const r = refs[i]
  const stack = c.stack.slice()
  stack[stack.length - 1] = { ...stack[stack.length - 1], calleeIdx: i + 1 }
  stack.push(calleeFrame(ctx, r, firstLanding(cfgOf(ctx, r.key))))
  return cleared({ ...c, stack })
}

// ★ N4. caller 로 복귀(pop) — 호출 지점 노드로 돌아온다.
//  (2026-10-29 제거) `popToFrame` — `StepOut` 을 k 번 반복한 것과 **완전히 동일**했다. 파생 연산이므로 목록에서 뺀다.
export const stepOut = (_ctx: NavCtx, c: Config): Config =>
  c.stack.length <= 1 ? c : cleared({ ...c, stack: c.stack.slice(0, -1) })

// ───────────────────── Continue 탐색 (U2·U6) ─────────────────────
// Continue 탐색 결과의 "멈출 곳": 이 프레임의 노드, 또는 이 노드의 i 번째 callee 안.
type Stop = { node: string; enter?: { idx: number; inner: Stop[] } }
/** 찾은 자리. branch = 갈 곳이 갈라져 고르게 하는 분기점(불린 함수 안의 분기점도). */
type Found = { frames: Frame[]; branch: boolean }

/** 현재 위치(스택) 다음의 멈출 곳으로. 없으면 null. callee 를 다 지나면 부모로 돌아가 이어서 찾는다. */
function findNext(ctx: NavCtx, bps: ReadonlySet<string>, frames: Frame[]): Found | null {
  // stops(cfg, id) = id 부터(자기 포함) 각 feasible 경로에서 **처음** 만나는 멈출 곳들.
  //   자기 자신이 breakpoint 면 그곳, 아니면 이 노드의 callee 들(평가 순서) 안의 breakpoint,
  //   아니면 후속들의 합집합. 루프에는 들어가지 않으므로(헤더 forward = exit) 그래프는 DAG 다.
  const memo = new Map<string, Stop[]>()
  const calleeStops = (r: CalleeRef): Stop[] => {
    const cfg = cfgOf(ctx, r.key)
    return stopsFrom(r.key, cfg, fileKeyOf(ctx, r.contract, r.name), cfg.entry, false)
  }
  function stopsFrom(cfgKey: string | null, cfg: CFG, fileKey: string, id: string, includeSelf: boolean, fromCallee = 0): Stop[] {
    // (2026-12-17, KNOWN_ISSUES I50) 같은 함수를 두 번 부르면 CFG 의 노드 id 가 같다 — 어느 호출의 CFG 인지(cfgKey)로 구별한다.
    const memoKey = `${cfgKey ?? ''}|${fileKey}|${id}|${includeSelf}|${fromCallee}`
    const hit = memo.get(memoKey)
    if (hit) return hit
    memo.set(memoKey, []) // 순환 방지(구조상 DAG 이지만 방어)
    let res: Stop[] = []
    if (includeSelf && isBp(bps, cfg, fileKey, id)) {
      res = [{ node: id }]
    } else {
      const refs = enterableRefs(ctx, cfg, navIndex(cfg).byId.get(id))
      for (let i = fromCallee; i < refs.length && res.length === 0; i++) {
        const inner = calleeStops(refs[i])
        if (inner.length > 0) res = [{ node: id, enter: { idx: i, inner } }]
      }
      if (res.length === 0) {
        const seen = new Set<string>()
        for (const nx of forwardCands(cfg, id)) {
          for (const s of stopsFrom(cfgKey, cfg, fileKey, nx, true)) {
            const k = s.enter ? `${s.node}#${s.enter.idx}` : s.node
            if (!seen.has(k)) { seen.add(k); res.push(s) }
          }
        }
      }
    }
    memo.set(memoKey, res)
    return res
  }

  /** Stop 하나를 실제 프레임 스택으로 펼친다(callee 안이면 프레임을 쌓는다). */
  const applyStop = (base: Frame[], s: Stop): Found => {
    const fs = base.slice()
    const cur = fs[fs.length - 1]
    if (!s.enter) {
      fs[fs.length - 1] = { ...cur, node: s.node, calleeIdx: 0 }
      return { frames: fs, branch: false }
    }
    const curCfg = cfgOf(ctx, cur.cfgKey)
    const r = enterableRefs(ctx, curCfg, navIndex(curCfg).byId.get(s.node))[s.enter.idx]
    fs[fs.length - 1] = { ...cur, node: s.node, calleeIdx: s.enter.idx + 1 }
    fs.push(calleeFrame(ctx, r, cfgOf(ctx, r.key).entry))
    // callee 안의 첫 멈출 곳 — 하나면 그곳, 여럿이면 callee 의 분기점까지
    return resolveStops(fs, s.enter.inner)
  }

  /** 후보 stop 들 → 프레임 스택. 하나면 그곳. 여럿이면 **갈라지는 분기점**에서 멈춘다(U2, branch = true).
   *  (2026-12-19) 분기점이 지금 자리면 움직인 것이 아니다 — 지나온 호출의 번호를 지킨다. 예전엔 0 으로 되돌려, `if (g(x))` 에서 Continue 를
   *  거듭하면 이미 지나온 g 안으로 다시 들어갔다. */
  const resolveStops = (fs: Frame[], ss: Stop[]): Found => {
    if (ss.length === 1) return applyStop(fs, ss[0])
    // 여럿: 현재 프레임에서 공통 경로를 따라가 후보가 갈라지는 첫 노드를 찾는다
    const f = fs[fs.length - 1]
    const cfg = cfgOf(ctx, f.cfgKey)
    let cur = f.node
    for (let i = 0; i < 10000; i++) {
      const cands = forwardCands(cfg, cur).filter((nx) => stopsFrom(f.cfgKey, cfg, f.fileKey, nx, true).length > 0)
      if (cands.length !== 1) break
      cur = cands[0]
    }
    const out = fs.slice()
    out[out.length - 1] = { ...f, node: cur, calleeIdx: cur === f.node ? f.calleeIdx : 0 }
    return { frames: out, branch: true }
  }

  let fs = frames.slice()
  while (fs.length > 0) {
    const f = fs[fs.length - 1]
    const ss = stopsFrom(f.cfgKey, cfgOf(ctx, f.cfgKey), f.fileKey, f.node, false, f.calleeIdx)
    if (ss.length > 0) return resolveStops(fs, ss)
    if (fs.length === 1) return null
    fs = fs.slice(0, -1) // callee 끝 — 부모의 호출 지점(calleeIdx 는 이미 다음 callee)에서 이어서
  }
  return null
}

function landOn(ctx: NavCtx, c: Config, frames: Frame[], branch: boolean): Config {
  const f = frames[frames.length - 1]
  const succs = branch ? forwardCands(cfgOf(ctx, f.cfgKey), f.node) : []
  return {
    ...c, stack: frames, hiPreds: [], hiSuccs: succs.length > 1 ? succs : [], folded: undefined,
    msg: branch && succs.length > 1
      ? '여러 feasible 분기에 서로 다른 breakpoint 가 있습니다 — Select Successor 로 갈 분기를 고르세요.'
      : '',
  }
}

export function continueRun(ctx: NavCtx, c: Config): Config {
  const hit = findNext(ctx, c.bps, c.stack)
  if (hit) return landOn(ctx, c, hit.frames, hit.branch)
  return resetTo(ctx, c, ctx.result?.cfg.exit) // breakpoint 없음 → 함수 끝(타겟 EXIT)
}

// Continue 와 달리 breakpoint 가 없으면 이동하지 않는다.
export function nextBreakpoint(ctx: NavCtx, c: Config): Config {
  const hit = findNext(ctx, c.bps, c.stack)
  return hit ? landOn(ctx, c, hit.frames, hit.branch) : withMsg(c, '이후에 도달 가능한 breakpoint 가 없습니다.')
}

// (2026-12-01 제거) Previous Breakpoint — 역방향 호출 경로가 유일하지 않아 전함수가 아니다(SEMANTICS_AUDIT D4,
//   `evaluation/reviews/round9_operations.md` §1.1). 뒤로는 Step Backward · Select Predecessor 로만 간다.

// ───────────────────── 줄 단위 점프 ─────────────────────
// 검증 결과 줄 목록 (Next/Prev Intent) — 타겟 프레임 기준
const intentLines = (ctx: NavCtx): number[] =>
  [...new Set((ctx.result?.verdict ?? []).map((v) => v.line).filter((l) => l >= 0))].sort((a, b) => a - b)

/** 타깃 파일 안에서의 커서 줄 — 루트 프레임이고 커서가 타깃 파일 노드일 때만. */
const targetLine = (ctx: NavCtx, c: Config): number | undefined => {
  const v = view(ctx, c)
  return c.stack.length === 1 && v.fileKey === '' ? v.node?.display_line : undefined
}

export function nextIntent(ctx: NavCtx, c: Config): Config {
  const cur = targetLine(ctx, c) ?? -1
  const ln = intentLines(ctx).find((l) => l > cur)
  const id = ln !== undefined && ctx.result ? landingAtLine(ctx.result.cfg, '', '', ln) : undefined
  return id ? resetTo(ctx, c, id) : withMsg(c, '다음 intent 가 없습니다.')
}

export function prevIntent(ctx: NavCtx, c: Config): Config {
  const cur = targetLine(ctx, c) ?? Infinity
  const ln = [...intentLines(ctx)].reverse().find((l) => l < cur)
  const id = ln !== undefined && ctx.result ? landingAtLine(ctx.result.cfg, '', '', ln) : undefined
  return id ? resetTo(ctx, c, id) : withMsg(c, '이전 intent 가 없습니다.')
}

export const restart = (ctx: NavCtx, c: Config): Config =>
  ctx.result ? resetTo(ctx, c, firstLanding(ctx.result.cfg)) : c

// ★ (2026-10-29) Jump 를 두 단계로 나눈다.
//   ① JumpLocal — 그 줄이 **현재 프레임의 CFG** 에 있으면 프레임 안에서만 움직인다.
//      스택·깊이가 보존되므로 callee 안에서도 쓸 수 있고, 줄 번호만 비교해 **다른 파일의
//      같은 번호 줄로 조용히 날아가는 사고**가 사라진다(예전엔 늘 `result.cfg` 만 봤다).
//   ② JumpRoot — 그 줄이 타겟 CFG 에 있으면 루트 프레임으로 리셋한다. 현재 스택에 없는
//      함수의 줄은 호출 경로가 유일하지 않아 원리적으로 결정 불가이므로, 리셋이 유일한
//      전함수다(근거: `depth=1` + 출발 문맥 독립성).
//   줄은 (파일, 줄) — fileKey 기본값 '' = 편집 중인 파일(검증 결과 줄).
export function jumpToLine(ctx: NavCtx, c: Config, line: number, fileKey = ''): Config {
  const local = landingAtLine(view(ctx, c).activeCfg, topOf(c)?.fileKey ?? '', fileKey, line)
  if (local) return go(c, local)
  const id = ctx.result ? landingAtLine(ctx.result.cfg, '', fileKey, line) : undefined
  return id ? resetTo(ctx, c, id) : withMsg(c, `L${line} 에 착지할 노드가 없습니다.`)
}

/** 지금 보이는 파일(커서 노드의 파일)의 줄에 breakpoint 토글. */
export function toggleBreakpoint(ctx: NavCtx, c: Config, line: number): Config {
  const k = bpKey(view(ctx, c).fileKey, line)
  const bps = new Set(c.bps)
  if (bps.has(k)) bps.delete(k)
  else bps.add(k)
  return { ...c, bps }
}
