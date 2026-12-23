// 탐색 연산 의미론(navCore) 회귀 가드 (2026-11-30, B1·B3).
// 실행: cd frontend; npm run test:nav     (= node --test test/ — Node 22 type stripping, 새 의존성 없음)
//
// tsc 의 include 는 src 뿐이라 이 파일은 타입 검사 대상이 아니다(@types/node 를 들이지 않으려고). 그래서
// 고정 CFG 는 손으로 만든 작은 그래프이고, 실제 엔진 CFG 위의 S1–S4 는 `temp/test_nav_symmetry.py` 가 맡는다.

import { test } from 'node:test'
import assert from 'node:assert/strict'
import * as N from '../src/debug/navCore.ts'
import { anchorsAt, backwardCands, forwardCands, isLandable, navIndex } from '../src/debug/navGraph.ts'

// ───────────────────────── 고정 CFG ─────────────────────────
type Raw = { id: string; line: number; flags?: string[]; cond?: string; dead?: boolean; callees?: unknown[]
  origin?: unknown; site?: unknown }
const node = (r: Raw) => ({
  id: r.id, name: r.id, src_line: r.line, display_line: r.line, flags: r.flags ?? [], cond_type: r.cond,
  state: r.dead ? { x: '⊥' } : { x: '[1,1]' }, in_state: r.dead ? { x: '⊥' } : { x: '[1,1]' },
  callees: r.callees, origin: r.origin, modifier_site: r.site,
})
const edge = (from: string, to: string, kind = 'normal') => ({ from, to, kind })

const CALLEE_KEY = 'n1#Lib.k'
const ref = { key: CALLEE_KEY, label: 'Lib.k', enterable: true, contract: 'Lib', name: 'k', start_line: 11, end_line: 14 }

// 타깃:  n1(호출 Lib.k) → c(if) ─true→ a ─┐
//                              └false→ b ─┴→ j(join) → EXIT
function target(deadElse = false) {
  return {
    entry: 'E', exit: 'X',
    nodes: [
      node({ id: 'E', line: -1 }),
      node({ id: 'n1', line: 2, flags: ['call'], callees: [ref] }),
      node({ id: 'c', line: 3, flags: ['condition'], cond: 'if' }),
      node({ id: 'td', line: 3, flags: ['branch_then'] }),
      node({ id: 'a', line: 4 }),
      node({ id: 'fd', line: 5, flags: ['branch_else'], dead: deadElse }),
      node({ id: 'b', line: 6, dead: deadElse }),
      node({ id: 'j', line: 7, flags: ['merge'] }),
      node({ id: 'X', line: 8, flags: ['exit'] }),
    ],
    edges: [
      edge('E', 'n1'), edge('n1', 'c'), edge('c', 'td', 'true'), edge('c', 'fd', 'false'),
      edge('td', 'a'), edge('fd', 'b'), edge('a', 'j'), edge('b', 'j'), edge('j', 'X'),
    ],
  }
}
// callee Lib.k (의존성 파일):  k1 → k2 → EXIT
const callee = () => ({
  entry: 'KE', exit: 'KX',
  nodes: [node({ id: 'KE', line: 11 }), node({ id: 'k1', line: 12 }), node({ id: 'k2', line: 13 }),
    node({ id: 'KX', line: 14, flags: ['exit'] })],
  edges: [edge('KE', 'k1'), edge('k1', 'k2'), edge('k2', 'KX')],
})
// 루프:  s → h(while) ─false→ le(loop exit) → EXIT,  h ─true→ body ─back→ h
const loopCfg = () => ({
  entry: 'E', exit: 'X',
  nodes: [node({ id: 'E', line: -1 }), node({ id: 's', line: 2 }),
    node({ id: 'h', line: 3, flags: ['condition'], cond: 'while' }),
    node({ id: 'body', line: 4, flags: ['loop_body'] }),
    node({ id: 'le', line: 6, flags: ['loop_exit'] }), node({ id: 'X', line: 7, flags: ['exit'] })],
  edges: [edge('E', 's'), edge('s', 'h'), edge('h', 'body', 'true'), edge('body', 'h', 'back_edge'),
    edge('h', 'le', 'false'), edge('le', 'X')],
})

function ctxOf(cfg: unknown, opts: { verdictLines?: number[]; callees?: boolean } = {}): N.NavCtx {
  const result = {
    scope: { contract: 'C', function: 'f' }, cfg,
    callees: opts.callees === false ? {} : { [CALLEE_KEY]: callee() },
    verdict: (opts.verdictLines ?? []).map((line) => ({ line })),
    top_vars: [], intents: [], debugSlots: [],
  } as unknown as N.NavCtx['result']
  return { result, isLocal: (contract) => contract === 'C' }
}
const start = (ctx: N.NavCtx) => N.onApply(ctx, N.initialConfig(ctx))
const cur = (ctx: N.NavCtx, c: N.Config) => N.view(ctx, c).cursor
const depth = (c: N.Config) => c.stack.length
/** 연산 열을 차례로 적용 */
const run = (ctx: N.NavCtx, c: N.Config, ...ops: ((x: N.NavCtx, y: N.Config) => N.Config)[]) =>
  ops.reduce((acc, op) => op(ctx, acc), c)

function deepFreeze<T>(o: T): T {
  if (o && typeof o === 'object' && !Object.isFrozen(o)) {
    Object.freeze(o)
    for (const v of Object.values(o as object)) deepFreeze(v)
  }
  return o
}

// ───────────────────────── 테스트 ─────────────────────────
test('Apply 뒤 커서 = 타깃 첫 착지 노드', () => {
  const ctx = ctxOf(target())
  const c = start(ctx)
  assert.equal(cur(ctx, c), 'n1')
  assert.equal(depth(c), 1)
})

test('Step Forward 는 분기에서 멈추고 후보를 하이라이트한다', () => {
  const ctx = ctxOf(target())
  const atC = N.stepForward(ctx, start(ctx))
  assert.equal(cur(ctx, atC), 'c')
  const stay = N.stepForward(ctx, atC)
  assert.equal(cur(ctx, stay), 'c')
  assert.deepEqual(stay.hiSuccs, ['a', 'b'])          // 분기 더미(td·fd)는 건너뛴다
  assert.deepEqual(N.view(ctx, stay).succCandidates, ['a', 'b'])
  assert.match(stay.msg, /분기/)
})

test('Select Successor 는 커서의 NG 간선만 허용한다', () => {
  const ctx = ctxOf(target())
  const atC = N.stepForward(ctx, start(ctx))
  const atB = N.selectSuccessor(ctx, atC, 'b')
  assert.equal(cur(ctx, atB), 'b')
  assert.deepEqual(atB.hiSuccs, [])
  assert.equal(N.selectSuccessor(ctx, atC, 'j'), atC)   // 커서에서 나가는 간선이 아님 → 설정 그대로
})

test('⊥ 분기는 후보가 아니다 — 후보가 하나면 바로 간다', () => {
  const ctx = ctxOf(target(true))
  const c = run(ctx, start(ctx), N.stepForward, N.stepForward)
  assert.equal(cur(ctx, c), 'a')
  assert.deepEqual(N.view(ctx, c).succCandidates, [])
})

test('Step Backward 는 합류점에서 멈추고, 한 갈래 경로에서는 Forward 의 역이다', () => {
  const ctx = ctxOf(target())
  const atJ = run(ctx, N.stepForward(ctx, start(ctx)), (x, y) => N.selectSuccessor(x, y, 'a'), N.stepForward)
  assert.equal(cur(ctx, atJ), 'j')
  const stay = N.stepBackward(ctx, atJ)
  assert.equal(cur(ctx, stay), 'j')
  assert.deepEqual(stay.hiPreds, ['a', 'b'])
  const back = N.selectPredecessor(ctx, stay, 'a')
  assert.equal(cur(ctx, back), 'a')
  assert.equal(cur(ctx, N.stepForward(ctx, back)), 'j')
  assert.equal(N.stepBackward(ctx, start(ctx)).msg, '이전 지점이 없습니다.')
})

test('S1 대칭: m ∈ Succ(n) ⇔ n ∈ Pred(m) (고정 CFG 전부)', () => {
  for (const cfg of [target(), target(true), callee(), loopCfg()]) {
    const ix = navIndex(cfg as never)
    const land = [...ix.byId.values()].filter((n) => isLandable(cfg as never, n)).map((n) => n.id)
    for (const n of land) {
      for (const m of forwardCands(cfg as never, n)) assert.ok(backwardCands(cfg as never, m).includes(n), `${n}→${m}`)
      for (const p of backwardCands(cfg as never, n)) assert.ok(forwardCands(cfg as never, p).includes(n), `${p}→${n}`)
    }
  }
})

test('루프는 접는다 — 헤더 forward = loop exit, folded = 헤더', () => {
  const ctx = ctxOf(loopCfg())
  const atH = N.stepForward(ctx, start(ctx))
  assert.equal(cur(ctx, atH), 'h')
  const atLe = N.stepForward(ctx, atH)
  assert.equal(cur(ctx, atLe), 'le')
  assert.equal(atLe.folded, 'h')
  assert.equal(N.stepForward(ctx, atLe).folded, undefined)
  assert.equal(N.view(ctx, atH).succCandidates.includes('body'), false)
})

test('Step Into / Step Out — 평가 순서대로 다음 callee, Out 은 호출 지점으로', () => {
  const ctx = ctxOf(target())
  const s0 = start(ctx)
  const inK = N.stepInto(ctx, s0)
  assert.equal(depth(inK), 2)
  assert.equal(cur(ctx, inK), 'k1')
  assert.equal(inK.stack[1].fileKey, 'dep:Lib')
  assert.equal(inK.stack[0].calleeIdx, 1)
  const out = N.stepOut(ctx, inK)
  assert.equal(depth(out), 1)
  assert.equal(cur(ctx, out), 'n1')
  assert.equal(N.stepInto(ctx, out).msg, '이 줄의 호출을 모두 지났습니다.')
  assert.equal(N.stepOut(ctx, s0), s0)                  // 루트에서 Out = 그대로
  const atC = N.stepForward(ctx, s0)
  assert.equal(N.stepInto(ctx, atC).msg, '이 줄에는 호출이 없습니다.')
  const noCallee = ctxOf(target(), { callees: false })
  assert.match(N.stepInto(noCallee, start(noCallee)).msg, /호출이 없습니다/)
})

test('Continue — callee 안의 breakpoint 까지 내려간다 (키 = 파일, 줄)', () => {
  const ctx = ctxOf(target())
  // callee 에 들어가 L13 에 breakpoint, 처음으로 돌아와 Continue
  const withBp = run(ctx, start(ctx), N.stepInto, (x, y) => N.toggleBreakpoint(x, y, 13), N.restart)
  assert.ok(withBp.bps.has('dep:Lib:13'))
  assert.deepEqual([...N.view(ctx, withBp).breakpoints], [])   // 타깃 파일에는 L13 breakpoint 없음
  const hit = N.continueRun(ctx, withBp)
  assert.equal(depth(hit), 2)
  assert.equal(cur(ctx, hit), 'k2')
  // 거기서 다시 Continue — 남은 breakpoint 없음 → 타깃 EXIT
  const end = N.continueRun(ctx, hit)
  assert.equal(depth(end), 1)
  assert.equal(cur(ctx, end), 'X')
  // Next Breakpoint 는 없으면 움직이지 않는다
  const nb = N.nextBreakpoint(ctx, hit)
  assert.equal(cur(ctx, nb), 'k2')
  assert.match(nb.msg, /breakpoint 가 없습니다/)
})

test('Continue — 두 feasible 분기에 서로 다른 breakpoint 면 분기점에서 멈춘다 (U2)', () => {
  const ctx = ctxOf(target())
  const c = run(ctx, start(ctx), (x, y) => N.toggleBreakpoint(x, y, 4), (x, y) => N.toggleBreakpoint(x, y, 6))
  const hit = N.continueRun(ctx, c)
  assert.equal(cur(ctx, hit), 'c')
  assert.deepEqual(hit.hiSuccs, ['a', 'b'])
  // 한쪽이 ⊥ 이면 남은 쪽 breakpoint 로 바로 간다
  const ctxDead = ctxOf(target(true))
  const hit2 = N.continueRun(ctxDead, run(ctxDead, start(ctxDead), (x, y) => N.toggleBreakpoint(x, y, 4), (x, y) => N.toggleBreakpoint(x, y, 6)))
  assert.equal(cur(ctxDead, hit2), 'a')
})

test('Jump — 현재 프레임 우선, 아니면 타깃 루트로 리셋, 착지 노드 없는 줄은 안내', () => {
  const ctx = ctxOf(target())
  const inK = N.stepInto(ctx, start(ctx))
  const local = N.jumpToLine(ctx, inK, 13, 'dep:Lib')     // 줄 = (파일, 줄)
  assert.equal(depth(local), 2)
  assert.equal(cur(ctx, local), 'k2')
  const root = N.jumpToLine(ctx, inK, 6)
  assert.equal(depth(root), 1)
  assert.equal(cur(ctx, root), 'b')
  assert.match(N.jumpToLine(ctx, inK, 5).msg, /착지할 노드가 없습니다/)   // L5 = 분기 더미뿐
})

test('Next / Prev Intent — 검증 결과 줄 사이를 타깃 프레임에서 오간다', () => {
  const ctx = ctxOf(target(), { verdictLines: [4, 7] })
  const s = start(ctx)
  const n1 = N.nextIntent(ctx, s)
  assert.equal(cur(ctx, n1), 'a')
  const n2 = N.nextIntent(ctx, n1)
  assert.equal(cur(ctx, n2), 'j')
  assert.match(N.nextIntent(ctx, n2).msg, /다음 intent 가 없습니다/)
  assert.equal(cur(ctx, N.prevIntent(ctx, n2)), 'a')
})

test('구조 변경 — 남은 노드면 스택 유지, 사라진 노드를 가리키면 첫 착지로', () => {
  const ctx = ctxOf(target())
  const atB = N.selectSuccessor(ctx, N.stepForward(ctx, start(ctx)), 'b')
  assert.equal(N.onStructureChange(ctx, atB), atB)
  const t2 = target()
  t2.nodes = t2.nodes.filter((n) => n.id !== 'b')
  t2.edges = t2.edges.filter((e) => e.from !== 'b' && e.to !== 'b')
  const ctx2 = ctxOf(t2)
  assert.equal(cur(ctx2, N.onStructureChange(ctx2, atB)), 'n1')
})

test('연산은 순수하다 — 입력 설정을 바꾸지 않는다', () => {
  const ctx = ctxOf(target())
  const s = deepFreeze(run(ctx, start(ctx), (x, y) => N.toggleBreakpoint(x, y, 4)))
  const ops: ((x: N.NavCtx, y: N.Config) => N.Config)[] = [
    N.stepForward, N.stepBackward, N.stepInto, N.stepOut, N.continueRun, N.nextBreakpoint,
    N.nextIntent, N.prevIntent, N.restart, (x, y) => N.jumpToLine(x, y, 6), (x, y) => N.toggleBreakpoint(x, y, 2),
    (x, y) => N.selectSuccessor(x, y, 'c'), (x, y) => N.selectPredecessor(x, y, 'n1'),
  ]
  for (const op of ops) op(ctx, s)          // 얼린 객체를 바꾸려 하면 strict mode 에서 TypeError
  assert.ok(s.bps.has(':4'))
})

// ───────────────────── modifier: 헤더 줄 재방문·다른 파일 본문 (2026-11-30) ─────────────────────
// function f() nonReentrant onlyX  (22행)  — nonReentrant 는 의존성 Guard.sol(5·8행), 본문 문장은 타깃 5행.
//   실행 순서: ARGS#0(22) → G:5 → ARGS#1(22) → 본문 5 → G:8 → EXIT(24)
const GUARD = { contract: 'Guard', name: 'nonReentrant', dependency: true, start_line: 5, end_line: 9 }
const modCfg = () => ({
  entry: 'E', exit: 'X',
  nodes: [
    node({ id: 'E', line: -1 }),
    node({ id: 'A0', line: 22, site: { name: 'nonReentrant', index: 0 } }),
    node({ id: 'g5', line: 5, origin: GUARD }),
    node({ id: 'A1', line: 22, site: { name: 'onlyX', index: 1 } }),
    node({ id: 'b5', line: 5 }),
    node({ id: 'g8', line: 8, origin: GUARD }),
    node({ id: 'X', line: 24, flags: ['exit'] }),
  ],
  edges: [edge('E', 'A0'), edge('A0', 'g5'), edge('g5', 'A1'), edge('A1', 'b5'), edge('b5', 'g8'), edge('g8', 'X')],
})

test('modifier — 실행 순서대로 헤더 줄을 다시 방문하고, 다른 파일 본문은 그 파일 줄이다', () => {
  const ctx = ctxOf(modCfg())
  const seq: [string, string][] = []
  let c = start(ctx)
  for (let i = 0; i < 6; i++) { const v = N.view(ctx, c); seq.push([v.cursor, v.fileKey]); c = N.stepForward(ctx, c) }
  assert.deepEqual(seq, [['A0', ''], ['g5', 'dep:Guard'], ['A1', ''], ['b5', ''], ['g8', 'dep:Guard'], ['X', '']])
})

test('S2 (파일, 줄, modifier 호출) — 위치마다 착지 하나, 헤더 줄에는 modifier 수만큼', () => {
  const cfg = modCfg() as never
  assert.deepEqual(anchorsAt(cfg, '', '', 22).map((n) => n.id), ['A0', 'A1'])  // 헤더 줄 = modifier 호출 순서대로
  assert.deepEqual(anchorsAt(cfg, '', '', 5).map((n) => n.id), ['b5'])       // 타깃 5행
  assert.deepEqual(anchorsAt(cfg, '', 'dep:Guard', 5).map((n) => n.id), ['g5'])  // Guard.sol 5행
})

test('breakpoint 는 (파일, 줄) — 같은 줄 번호라도 파일이 다르면 다른 곳', () => {
  const ctx = ctxOf(modCfg())
  // 커서가 Guard 본문에 있을 때 5행 토글 = Guard.sol 5행
  const atG = N.stepForward(ctx, start(ctx))
  const bpG = N.restart(ctx, N.toggleBreakpoint(ctx, atG, 5))
  assert.ok(bpG.bps.has('dep:Guard:5'))
  assert.equal(cur(ctx, N.continueRun(ctx, bpG)), 'g5')
  // 타깃 파일 5행 = 본문 문장
  const bpT = N.toggleBreakpoint(ctx, start(ctx), 5)
  assert.ok(bpT.bps.has(':5'))
  assert.equal(cur(ctx, N.continueRun(ctx, bpT)), 'b5')
  // (2026-12-18 사용자 결정) 헤더 줄 breakpoint 는 그 줄의 modifier 호출 모두에서 멈춘다
  const bpH = N.toggleBreakpoint(ctx, N.stepForward(ctx, start(ctx)), 22)      // 커서 g5(Guard) 에서 토글 → Guard 22행에는 설 수 있는 지점이 없다
  assert.equal(bpH.bps.size, 0)
  assert.match(bpH.msg, /L22 에는 설 수 있는 지점이 없어/)
  const bpH2 = N.toggleBreakpoint(ctx, start(ctx), 22)
  const r0 = N.restart(ctx, bpH2)
  assert.equal(cur(ctx, N.continueRun(ctx, N.stepForward(ctx, r0))), 'A1')
  assert.equal(cur(ctx, N.continueRun(ctx, N.continueRun(ctx, r0))), 'X')
  assert.equal(N.view(ctx, N.stepForward(ctx, start(ctx))).breakpoints.size, 0) // Guard 화면엔 타깃 줄 bp 가 안 보인다
})

test('Jump — 줄만 주면 편집 중인 파일, 헤더 줄은 함수 진입점', () => {
  const ctx = ctxOf(modCfg())
  assert.equal(cur(ctx, N.jumpToLine(ctx, start(ctx), 5)), 'b5')
  assert.equal(cur(ctx, N.jumpToLine(ctx, start(ctx), 5, 'dep:Guard')), 'g5')
  assert.equal(cur(ctx, N.jumpToLine(ctx, N.jumpToLine(ctx, start(ctx), 5), 22)), 'A0')
})

// (2026-12-17, KNOWN_ISSUES I50) 같은 함수의 두 호출은 CFG 의 노드 id 가 같다 — Continue 의 기억(memo)이 둘을 섞으면 안 된다.
test('Continue 는 같은 함수의 두 호출을 구별한다', () => {
  const r = (key: string) => ({ ...ref, key, label: 'C.h', contract: 'C', name: 'h' })
  const h = (deadB: boolean) => ({
    entry: 'HE', exit: 'HX',
    nodes: [node({ id: 'HE', line: -1 }), node({ id: 'p', line: 15, flags: ['condition'], cond: 'if' }),
      node({ id: 'td', line: 15, flags: ['branch_then'] }), node({ id: 'a', line: 16 }),
      node({ id: 'fd', line: 16, flags: ['branch_else'], dead: deadB }), node({ id: 'b', line: 17, dead: deadB }),
      node({ id: 'j', line: 18, flags: ['merge'] }), node({ id: 'HX', line: 19, flags: ['exit'] })],
    edges: [edge('HE', 'p'), edge('p', 'td', 'true'), edge('p', 'fd', 'false'), edge('td', 'a'), edge('fd', 'b'),
      edge('a', 'j'), edge('b', 'j'), edge('j', 'HX')],
  })
  const f = { entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 'n1', line: 2, callees: [r('k1')] }),
    node({ id: 'n2', line: 3, callees: [r('k2')] }), node({ id: 'X', line: 4, flags: ['exit'] })],
    edges: [edge('E', 'n1'), edge('n1', 'n2'), edge('n2', 'X')] }
  for (const [first, second, want] of [[true, false, 'n2>b'], [false, true, 'n1>b']] as const) {
    const ctx = ctxOf(f)
    Object.assign(ctx.result!, { callees: { k1: h(first), k2: h(second) } })
    const c = N.continueRun(ctx, { ...start(ctx), bps: new Set([N.bpKey('', 17)]) })
    assert.equal(c.stack.map((x) => x.node).join('>'), want)
  }
})

// (2026-12-17 사용자 결정, DECISIONS C-44) 한 노드의 호출들은 callees 의 순서 = 실제 실행 순서로 지난다 — `owner() == _msgSender()` 는 _msgSender 가 먼저.
test('Into 와 Continue 는 한 노드의 호출들을 실행 순서로 지난다', () => {
  const r = (key: string) => ({ ...ref, key, label: `C.${key}`, contract: 'C', name: key })
  const h = (id: string, line: number) => ({ entry: `${id}E`, exit: `${id}X`,
    nodes: [node({ id: `${id}E`, line: -1 }), node({ id, line }), node({ id: `${id}X`, line: line + 1, flags: ['exit'] })],
    edges: [edge(`${id}E`, id), edge(id, `${id}X`)] })
  const f = { entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 'n', line: 2, callees: [r('sender'), r('owner')] }),
    node({ id: 'X', line: 4, flags: ['exit'] })], edges: [edge('E', 'n'), edge('n', 'X')] }
  const ctx = ctxOf(f)
  Object.assign(ctx.result!, { callees: { sender: h('s', 20), owner: h('o', 10) } })
  const one = N.stepInto(ctx, start(ctx))
  const two = N.stepInto(ctx, N.stepOut(ctx, one))
  assert.deepEqual([cur(ctx, one), cur(ctx, two)], ['s', 'o'])
  const bps = new Set([N.bpKey('', 10), N.bpKey('', 20)])
  const c1 = N.continueRun(ctx, { ...start(ctx), bps })
  assert.deepEqual([cur(ctx, c1), cur(ctx, N.continueRun(ctx, c1))], ['s', 'o'])
})

// (2026-12-17 사용자 결정, DECISIONS C-45) `token.transfer(to, a.sub(b))` — sub 에는 들어가고, 남은 외부 호출은 이유를 말한다. 실행되지 않은 호출은 목록에 없다.
test('Into 는 들어가지 않는 호출을 건너뛰고 남으면 이유를 말한다', () => {
  const sub = { ...ref, key: 'sub', label: 'L.sub', contract: 'L', name: 'sub' }
  const ext = { key: '', label: 'token.transfer', enterable: false, reason: '외부 호출' }
  const h = { entry: 'sE', exit: 'sX', nodes: [node({ id: 'sE', line: -1 }), node({ id: 's', line: 20 }), node({ id: 'sX', line: 21, flags: ['exit'] })],
    edges: [edge('sE', 's'), edge('s', 'sX')] }
  const line = (callees: unknown[]) => ({ entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 'n', line: 2, callees }),
    node({ id: 'X', line: 4, flags: ['exit'] })], edges: [edge('E', 'n'), edge('n', 'X')] })
  const ctx = ctxOf(line([sub, ext]))
  Object.assign(ctx.result!, { callees: { sub: h } })
  const into = N.stepInto(ctx, start(ctx))
  assert.equal(cur(ctx, into), 's')
  const again = N.stepInto(ctx, N.stepOut(ctx, into))
  assert.equal(cur(ctx, again), 'n')
  assert.match(again.msg, /token\.transfer — 외부 호출이라/)
  const only = ctxOf(line([ext]))
  assert.match(N.stepInto(only, start(only)).msg, /token\.transfer — 외부 호출이라/)
  // 실행하지 않은 오류 문구 함수는 외부 호출이라고 말하지 않는다
  const text = { key: '', label: 'C.hex', enterable: false, reason: '오류 문구를 만드는 함수라 실행하지 않음' }
  assert.equal(N.whyNotEnter(text as never), text.reason)
  const rec = { key: '', label: 'C.f', enterable: false, reason: '이미 실행 중인 함수를 다시 부르는 호출이라 들어가지 않음(요약)' }
  assert.equal(N.stepInto(ctxOf(line([rec])), start(ctxOf(line([rec])))).msg, `C.f — ${rec.reason}.`)
  assert.equal(N.whyNotEnter(ext as never), '외부 호출이라 들어가지 않음')
  const none = ctxOf(line([]))
  assert.match(N.stepInto(none, start(none)).msg, /호출이 없습니다/)
})

// (2026-12-18 사용자 결정 "반복문은 들어가지 말자. 조건식에 있더라도.") for 의 초기식·조건·증가식과 while 조건의 호출 — 이름과 이유만 보이고 Continue 도 그 안을 찾지 않는다.
test('반복문 헤더의 호출에는 들어가지 않는다', () => {
  const r = (key: string) => ({ ...ref, key, label: `C.${key}`, contract: 'C', name: key })
  const h = (id: string, line: number) => ({ entry: `${id}E`, exit: `${id}X`,
    nodes: [node({ id: `${id}E`, line: -1 }), node({ id, line }), node({ id: `${id}X`, line: line + 1, flags: ['exit'] })],
    edges: [edge(`${id}E`, id), edge(id, `${id}X`)] })
  // 엔진의 for: s → init → φ → cond → body → incr → φ
  const f = { entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 's', line: 2, callees: [r('before')] }),
    node({ id: 'i', line: 3, flags: ['loop_init'], callees: [r('init')] }), node({ id: 'phi', line: 3, flags: ['fixpoint_evaluation'] }),
    node({ id: 'h', line: 3, flags: ['condition'], cond: 'for', callees: [r('cond')] }), node({ id: 'b', line: 4, flags: ['loop_body'], callees: [r('body')] }),
    node({ id: 'inc', line: 3, flags: ['loop_incr'], callees: [r('incr')] }), node({ id: 'le', line: 5, flags: ['loop_exit'] }), node({ id: 'X', line: 6, flags: ['exit'] })],
    edges: [edge('E', 's'), edge('s', 'i'), edge('i', 'phi'), edge('phi', 'h'), edge('h', 'b', 'true'), edge('b', 'inc'), edge('inc', 'phi', 'back_edge'),
      edge('h', 'le', 'false'), edge('le', 'X')] }
  const ctx = ctxOf(f)
  Object.assign(ctx.result!, { callees: Object.fromEntries(['before', 'init', 'cond', 'body', 'incr'].map((k, i) => [k, h(k, 20 + 10 * i)])) })
  const s = start(ctx)
  assert.equal(depth(N.stepInto(ctx, s)), 2)                       // 반복문 앞의 호출에는 들어간다
  const atH = N.stepForward(ctx, s)
  assert.equal(cur(ctx, atH), 'h')
  assert.deepEqual(N.view(ctx, atH).calls.map((c) => [c.label, c.enterable]), [['C.init', false], ['C.cond', false], ['C.incr', false]])
  const into = N.stepInto(ctx, atH)
  assert.equal(depth(into), 1)
  assert.equal(into.msg, 'C.init, C.cond, C.incr — 반복문의 호출에는 들어가지 않습니다.')
  const bps = new Set([30, 40, 50, 60].map((l) => N.bpKey('', l)))     // init·cond·body·incr 안
  assert.equal(cur(ctx, N.continueRun(ctx, { ...s, bps })), 'X')
  assert.equal(cur(ctx, N.continueRun(ctx, { ...s, bps: new Set([N.bpKey('', 20)]) })), 'before')
  // while 의 조건도 같다
  const w = loopCfg(); Object.assign(w.nodes[2], { callees: [r('cond')] })
  const wc = ctxOf(w); Object.assign(wc.result!, { callees: { cond: h('cond', 40) } })
  assert.match(N.stepInto(wc, N.stepForward(wc, start(wc))).msg, /^C\.cond — 반복문의 호출/)
})

// (2026-12-18 사용자 결정) 호출 깊이의 상한이 없다 — 예전엔 16 에서 말없이 멈췄다. Into 와 Continue 모두 17 단계 아래까지 간다.
test('깊이 상한 없이 끝까지 들어간다', () => {
  const D = 40
  const r = (k: number) => ({ ...ref, key: `k${k}`, label: `C.f${k}`, contract: 'C', name: `f${k}` })
  const body = (k: number) => ({ entry: `E${k}`, exit: `X${k}`,
    nodes: [node({ id: `E${k}`, line: -1 }), node({ id: `n${k}`, line: 100 + k, callees: k < D ? [r(k + 1)] : [] }), node({ id: `X${k}`, line: 200 + k, flags: ['exit'] })],
    edges: [edge(`E${k}`, `n${k}`), edge(`n${k}`, `X${k}`)] })
  const ctx = ctxOf(body(0))
  Object.assign(ctx.result!, { callees: Object.fromEntries(Array.from({ length: D }, (_, i) => [`k${i + 1}`, body(i + 1)])) })
  let c = start(ctx)
  for (let i = 0; i < D; i++) { c = N.stepInto(ctx, c); assert.equal(depth(c), i + 2) }
  assert.equal(cur(ctx, c), `n${D}`)
  for (const k of [16, 17, D]) {
    const hit = N.continueRun(ctx, { ...start(ctx), bps: new Set([N.bpKey('', 100 + k)]) })
    assert.deepEqual([cur(ctx, hit), depth(hit)], [`n${k}`, k + 1])
  }
})

// (2026-12-18 사용자 결정) 불린 함수의 끝에서 Step Forward = 부른 자리로. 다음 Step Into 는 다음 호출로 간다.
test('불린 함수의 끝에서 Step Forward 는 부른 자리로 돌아간다', () => {
  const ctx = ctxOf(target())
  const atEnd = run(ctx, start(ctx), N.stepInto, N.stepForward, N.stepForward)
  assert.deepEqual([cur(ctx, atEnd), depth(atEnd)], ['KX', 2])
  const back = N.stepForward(ctx, atEnd)
  assert.deepEqual(back, N.stepOut(ctx, atEnd))
  assert.deepEqual([cur(ctx, back), depth(back), back.stack[0].calleeIdx], ['n1', 1, 1])
  assert.equal(cur(ctx, N.stepForward(ctx, back)), 'c')
  // 대상 함수의 끝은 그대로
  const end = N.continueRun(ctx, start(ctx))
  assert.deepEqual([cur(ctx, end), N.stepForward(ctx, end).msg], ['X', '함수 끝입니다.'])
  // 끝이 ⊥ 인 호출에서는 돌아가지 않는다(Jump 로 끝에 선 경우)
  const k = callee(); Object.assign(k.nodes[3], { in_state: { x: '⊥' }, state: { x: '⊥' } })
  const dead = ctxOf(target()); Object.assign(dead.result!, { callees: { [CALLEE_KEY]: k } })
  const atDead = N.jumpToLine(dead, N.stepInto(dead, start(dead)), 14, 'dep:Lib')
  const stay = N.stepForward(dead, atDead)
  assert.deepEqual([cur(dead, stay), depth(stay)], ['KX', 2])
  assert.match(stay.msg, /돌아가지 않습니다/)
})

// (2026-12-18 사용자 결정) 늘 되돌리는 지점 — GovernorAlpha.castVote 의 `return _castVote(…);`. 커서는 그대로 두고 되돌림의 자리를 보이며, 누르면 Step Into 로 들어간 것과 같은 프레임으로 간다.
test('늘 되돌리는 지점에서 Step Forward 는 멈추고 되돌림의 자리로 갈 수 있다', () => {
  const V = '_castVote'
  const ref1 = (key: string, name: string) => ({ ...ref, key, label: `C.${name}`, contract: 'C', name })
  // f: 2행 if → 3행 return g(id()) (늘 되돌림) / 5행 return 1 → EXIT 는 살아 있다
  const outDead = (n: ReturnType<typeof node>) => Object.assign(n, { state: { x: '⊥' } })
  const ok = { entry: 'iE', exit: 'iX', nodes: [node({ id: 'iE', line: -1 }), node({ id: 'i1', line: 30 }), node({ id: 'iX', line: 31, flags: ['exit'] })], edges: [edge('iE', 'i1'), edge('i1', 'iX')] }
  const g = { entry: 'gE', exit: 'gX', nodes: [node({ id: 'gE', line: -1 }), node({ id: 'g1', line: 10, flags: ['condition'], cond: 'require' }),
    node({ id: 'gt', line: 10, flags: ['branch_then'] }), outDead(node({ id: 'g2', line: 11, callees: [ref1('a#1#C.g>g2#0#C.h', 'h')] })), node({ id: 'gX', line: 12, flags: ['exit'], dead: true })],
    edges: [edge('gE', 'g1'), edge('g1', 'gt', 'true'), edge('gt', 'g2'), edge('g2', 'gX')] }
  // h: 반복문 안의 p(), 그리고 반복문 뒤의 revert
  const h = { entry: 'hE', exit: 'hX', nodes: [node({ id: 'hE', line: -1 }), node({ id: 'hh', line: 20, flags: ['condition'], cond: 'while' }),
    node({ id: 'hb', line: 21, flags: ['loop_body'], callees: [ref1('a#1#C.g>g2#0#C.h>hb#0#C.p', 'p')] }), node({ id: 'hl', line: 22, flags: ['loop_exit'] }), node({ id: 'm#0:hr', line: 23 }), node({ id: 'hX', line: 24, flags: ['exit'], dead: true })],
    edges: [edge('hE', 'hh'), edge('hh', 'hb', 'true'), edge('hb', 'hh', 'back_edge'), edge('hh', 'hl', 'false'), edge('hl', 'm#0:hr')] }
  const p = { entry: 'pE', exit: 'pX', nodes: [node({ id: 'pE', line: -1 }), node({ id: 'p1', line: 40, flags: ['condition'], cond: 'require' }), node({ id: 'pX', line: 41, flags: ['exit'] })], edges: [edge('pE', 'p1'), edge('p1', 'pX', 'true')] }
  const f = { entry: 'E', exit: 'X', return_exit: 'R', nodes: [node({ id: 'E', line: -1 }), node({ id: 'c', line: 2, flags: ['condition'], cond: 'if' }), node({ id: 'ct', line: 2, flags: ['branch_then'] }),
    outDead(node({ id: 'a', line: 3, callees: [ref1('a#0#C.id', 'id'), { ...ref1('a#1#C.g', V) }] })), node({ id: 'cf', line: 4, flags: ['branch_else'] }), node({ id: 'b', line: 5 }),
    node({ id: 'R', line: -1, flags: ['exit'] }), node({ id: 'X', line: 6, flags: ['exit'] })],
    edges: [edge('E', 'c'), edge('c', 'ct', 'true'), edge('c', 'cf', 'false'), edge('ct', 'a'), edge('cf', 'b'), edge('a', 'R'), edge('b', 'R')] }
  const K = 'a#1#C.g', KH = `${K}>g2#0#C.h`, KP = `${KH}>hb#0#C.p`
  const ctx = ctxOf(f)
  const term = (sources: string[]) => ({ mode: 'both', normal_exit: true, revert_reach: true, sources, unknown: [], tags: [], scope: '' })
  Object.assign(ctx.result!, { callees: { 'a#0#C.id': ok, [K]: g, [KH]: h, [KP]: p }, termination: term(['zz', `${K}:g1`, `${KP}:p1`, `${KH}:m#0:hr`]) })
  const atA = N.selectSuccessor(ctx, N.stepForward(ctx, start(ctx)), 'a')
  assert.equal(cur(ctx, atA), 'a')
  assert.deepEqual(forwardCands(f as never, 'a'), [])                       // ⊥ 로 끝나는 return 에서 함수 끝으로 가지 않는다
  assert.deepEqual(forwardCands(f as never, 'b'), ['X'])
  const sf = N.stepForward(ctx, atA)
  assert.deepEqual(sf.stack, atA.stack)                                       // 커서도 스택도 그대로
  assert.equal(sf.msg, '여기서 항상 되돌려집니다 — _castVote 10행 require, p 40행 require, h 23행 revert')
  const rs = N.view(ctx, sf).reverts
  assert.deepEqual(rs.map((r) => !!r.go), [true, false, true])               // 반복문 안의 호출은 이름과 줄만
  assert.equal(N.goToRevert(ctx, sf, 1), sf)
  // 바로 아래 — Step Into 두 번째(id 다음)로 들어가 그 지점에 선 것과 같다
  const go0 = N.goToRevert(ctx, sf, 0)
  const byHand = N.stepInto(ctx, N.stepOut(ctx, N.stepInto(ctx, atA)))
  assert.deepEqual(go0.stack, byHand.stack)
  assert.equal(cur(ctx, go0), 'g1')
  // 두 단계 아래
  const go2 = N.goToRevert(ctx, sf, 2)
  assert.deepEqual(go2.stack.map((x) => [x.node, x.calleeIdx]), [['a', 2], ['g2', 1], ['m#0:hr', 0]])
  assert.deepEqual(N.stepOut(ctx, N.stepOut(ctx, go2)).stack, [{ ...atA.stack[0], calleeIdx: 2 }])
  // 불린 함수 안에서도 같다 — 자리는 그 프레임 아래의 것만
  const inG = N.stepForward(ctx, go0)
  assert.equal(cur(ctx, inG), 'g2')
  assert.equal(N.stepForward(ctx, inG).msg, '여기서 항상 되돌려집니다 — p 40행 require, h 23행 revert')
  // revert 문 자신
  assert.equal(N.stepForward(ctx, go2).msg, '여기서 항상 되돌려집니다 — 이 줄의 revert')
  // 적힌 자리가 없으면 그렇게 말한다, 종료 기록이 없어도(옛 결과) 멈추기만 한다
  Object.assign(ctx.result!, { termination: term([]) })
  assert.match(N.stepForward(ctx, atA).msg, /require·revert 때문은 아닙니다/)
  Object.assign(ctx.result!, { termination: null })
  assert.equal(cur(ctx, N.stepForward(ctx, atA)), 'a')
})

// (2026-12-19 사용자 결정) 불린 함수의 첫 지점에서 Step Backward — 부른 지점으로, 호출 번호는 하나 되돌아간다. Step Into 의 역이다.
test('불린 함수의 첫 지점에서 Step Backward 는 Step Into 를 되돌린다', () => {
  const r = (key: string) => ({ ...ref, key, label: `C.${key}`, contract: 'C', name: key })
  const h = (id: string, line: number) => ({ entry: `${id}E`, exit: `${id}X`,
    nodes: [node({ id: `${id}E`, line: -1 }), node({ id, line }), node({ id: `${id}X`, line: line + 1, flags: ['exit'] })],
    edges: [edge(`${id}E`, id), edge(id, `${id}X`)] })
  const f = { entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 'n', line: 2, callees: [r('g'), r('h')] }),
    node({ id: 'X', line: 4, flags: ['exit'] })], edges: [edge('E', 'n'), edge('n', 'X')] }
  const ctx = ctxOf(f)
  Object.assign(ctx.result!, { callees: { g: h('g', 10), h: h('h', 20) } })
  const s = start(ctx)
  const inG = N.stepInto(ctx, s)
  assert.deepEqual(N.stepBackward(ctx, inG), s)
  const after = N.stepOut(ctx, inG)                                  // g 를 지났다(번호 1)
  const inH = N.stepInto(ctx, after)
  assert.equal(cur(ctx, inH), 'h')
  assert.deepEqual(N.stepBackward(ctx, inH), after)
  assert.deepEqual(N.stepInto(ctx, N.stepBackward(ctx, inH)), inH)    // 다시 들어가면 같은 함수다
  // 첫 지점이 아니면 함수 안에서 뒤로 간다
  assert.equal(cur(ctx, N.stepBackward(ctx, N.stepForward(ctx, inH))), 'h')
  // 대상 함수의 첫 지점에서는 안내만
  assert.equal(N.stepBackward(ctx, s).msg, '이전 지점이 없습니다.')
  assert.deepEqual(N.stepBackward(ctx, s).stack, s.stack)
  // breakpoint 로 들어갔어도 같다
  const hit = N.continueRun(ctx, { ...s, bps: new Set([N.bpKey('', 20)]) })
  assert.deepEqual(N.stepBackward(ctx, hit).stack, after.stack)
})

// (2026-12-19 사용자 결정, KNOWN_ISSUES I96) `unchecked {` 의 빈 자리에는 서지 않는다 — 앞에서도 뒤에서도 건너뛴다.
test('줄이 없는 자리표에는 서지 않는다', () => {
  const ctx = ctxOf({ entry: 'E', exit: 'X', nodes: [node({ id: 'E', line: -1 }), node({ id: 'u0', line: -1 }), node({ id: 'a', line: 3 }),
    node({ id: 'u1', line: -1 }), node({ id: 'b', line: 6 }), node({ id: 'X', line: 8, flags: ['exit'] })],
    edges: [edge('E', 'u0'), edge('u0', 'a'), edge('a', 'u1'), edge('u1', 'b'), edge('b', 'X')] })
  const s = start(ctx)
  assert.equal(cur(ctx, s), 'a')
  const b = N.stepForward(ctx, s)
  assert.equal(cur(ctx, b), 'b')
  assert.equal(cur(ctx, N.stepBackward(ctx, b)), 'a')
})

test('구조 변경 — 설 수 없게 된 지점(반복문 안으로 들어간 문장)을 가리키면 첫 착지로', () => {
  const ctx = ctxOf(loopCfg())
  const inBody = { ...start(ctx), stack: [N.rootFrame(ctx, 'body')] }
  assert.equal(cur(ctx, N.onStructureChange(ctx, inBody)), 's')
})

test('breakpoint — 설 수 있는 지점이 없는 줄에는 걸지 않고, 걸린 것은 언제나 푼다', () => {
  const ctx = ctxOf(loopCfg())
  const s = start(ctx)
  const no = N.toggleBreakpoint(ctx, s, 4)                           // 반복문 본문
  assert.deepEqual([no.bps.size, no.stack], [0, s.stack])
  assert.match(no.msg, /걸지 않습니다/)
  assert.equal(N.toggleBreakpoint(ctx, { ...s, bps: new Set([N.bpKey('', 4)]) }, 4).bps.size, 0)
})

// ───────────── 첫 위치의 화면 표시 (2026-12-22 사용자 결정, DECISIONS 탐색 절) ─────────────
//   첫 위치에서만 선언 줄을 강조하고 "함수 시작 상태" 를 붙인다. 화면 출력일 뿐 설정·착지 규칙은 그대로다.
test('첫 위치에서만 선언 줄 강조 — 대상과 Step Into 한 callee 모두', async () => {
  const { entryDecl, ENTRY_LABEL } = await import('../src/debug/entryMark.ts')
  const ctx = ctxOf(target())
  const src = 'function f(uint a)\n    external\n{\n  x = k(a);\n}'
  const pane = { source: src, startLine: 1, isFunction: true }
  const at = (c: N.Config) => entryDecl(N.view(ctx, c).atEntry, pane)
  const c0 = start(ctx)
  assert.equal(ENTRY_LABEL, '함수 시작 상태')
  assert.equal(N.view(ctx, c0).atEntry, true)
  assert.deepEqual(at(c0), [1, 3])                              // 여러 줄 머리는 여는 { 까지
  // 다른 위치에서는 없다
  const c1 = N.stepForward(ctx, c0)
  assert.equal(cur(ctx, c1), 'c')
  assert.equal(N.view(ctx, c1).atEntry, false)
  assert.equal(at(c1), undefined)
  for (const id of ['a', 'b']) {
    const c2 = N.selectSuccessor(ctx, c1, id)
    assert.equal(N.view(ctx, c2).atEntry, false)
    assert.equal(N.view(ctx, N.stepForward(ctx, c2)).atEntry, false)   // 합류점
  }
  // callee 의 첫 위치도 같고, callee 안의 다른 위치에서는 없다
  const k = N.stepInto(ctx, c0)
  assert.equal(cur(ctx, k), 'k1')
  assert.equal(N.view(ctx, k).atEntry, true)
  assert.equal(N.view(ctx, N.stepForward(ctx, k)).atEntry, false)
  // 표시는 커서에서 계산한다 — 첫 위치로 돌아오면 다시 보인다(그 IN 이 함수 시작 상태다)
  assert.equal(N.view(ctx, N.stepBackward(ctx, c1)).atEntry, true)
  assert.equal(N.view(ctx, N.stepOut(ctx, k)).atEntry, true)
  // 설정은 바뀌지 않는다 — 표시를 계산해도 같은 설정에서 같은 연산 결과
  assert.deepEqual(Object.keys(c0).sort(), ['bps', 'folded', 'hiPreds', 'hiSuccs', 'msg', 'stack'])
})

test('선언 줄 범위 — 머리가 아닌 창은 칠하지 않고, 의존성 파일은 위로 머리를 찾는다', async () => {
  const { declRange, entryDecl, headerStartAbove } = await import('../src/debug/entryMark.ts')
  assert.deepEqual(declRange('function g() public { y = 1; }', 40), [40, 40])
  assert.deepEqual(declRange('    constructor(uint a) {\n  s = a;\n}', 7), [7, 7])
  assert.equal(declRange('modifier only() {\n  _;\n}', 3), undefined)        // modifier 본문 창
  assert.equal(declRange('  x = 1;\n}', 3), undefined)                       // 머리를 찾지 못한 창
  assert.equal(entryDecl(true, { source: 'function g() {', startLine: 5, isFunction: false }), undefined)
  assert.equal(entryDecl(false, { source: 'function g() {', startLine: 5, isFunction: true }), undefined)
  const dep = ['contract L {', '  function a() internal { }', '  function k(', '    uint v // a; b }', '  ) internal returns (uint) {', '', '    return v;', '  }', '}']
  assert.equal(headerStartAbove(dep, 7), 3)           // 첫 노드 줄(7) 위의 여러 줄 머리
  assert.equal(headerStartAbove(dep, 3), 3)           // 머리 줄에 노드가 있으면 그 줄
  assert.equal(headerStartAbove(['  function a() internal { }', '  uint x;', '  y = 1;'], 3), undefined)   // 앞 함수까지 넘어가지 않는다
})

// 사용자가 이 화면을 정한 까닭: "modifier가 있으면 modifier가 첫 지점이 된다는게 좀 그래서" (검증 보완 2026-12-22).
//   예: configureGrant(…) onlyGovernance — 첫 위치가 펼쳐 넣은 modifier 본문의 require 다. 코드 창은 modifier 정의를 보이므로
//   그 위의 띠에 대상 함수의 선언 줄을 보이고, 상태 칸 글에 함수와 modifier 를 붙인다.
test('첫 위치가 modifier 안이면 대상 함수의 선언 줄 띠와 "함수 시작, modifier 를 먼저 실행"', async () => {
  const { entryBanner, entryDecl, entryNote, frameFnName, ENTRY_LABEL } = await import('../src/debug/entryMark.ts')
  const og = { contract: 'C', name: 'onlyGovernance', dependency: false, start_line: 21, end_line: 24 }
  const cfg = {
    entry: 'E', exit: 'X',
    nodes: [node({ id: 'E', line: -1 }),
      node({ id: 'm1', line: 22, flags: ['condition'], cond: 'require', origin: og }),
      node({ id: 's1', line: 7 }), node({ id: 'X', line: 9, flags: ['exit'] })],
    edges: [edge('E', 'm1'), edge('m1', 's1', 'true'), edge('s1', 'X')],
  }
  const ctx = ctxOf(cfg, { callees: false })
  const c0 = start(ctx)
  const v0 = N.view(ctx, c0)
  assert.equal(v0.cursor, 'm1')
  assert.equal(v0.atEntry, true)
  const fn = frameFnName(c0.stack[0], 'configureGrant')
  assert.equal(fn, 'configureGrant')
  const fnPane = { source: 'function configureGrant(address to, uint amt)\n    external\n    onlyGovernance\n{\n  grant[to] = amt;\n}', startLine: 4, isFunction: true }
  const modPane = { source: 'modifier onlyGovernance() {\n  require(msg.sender == gov);\n  _;\n}', startLine: 21, isFunction: false }
  // 코드 창(modifier 정의)에는 칠하지 않고, 띠가 대상 함수의 선언 줄(여는 { 까지)과 글을 보인다
  assert.equal(entryDecl(v0.atEntry, modPane), undefined)
  const b = entryBanner(v0.atEntry, v0.node, fn, fnPane)!
  assert.deepEqual(b.lines.map((l) => l.line), [4, 5, 6, 7])
  assert.equal(b.lines[0].text, 'function configureGrant(address to, uint amt)')
  assert.equal(b.note, `← ${ENTRY_LABEL} — configureGrant 시작, modifier onlyGovernance 를 먼저 실행`)
  assert.equal(entryNote(v0.atEntry, v0.node, fn), `${ENTRY_LABEL} — configureGrant 시작, modifier onlyGovernance 를 먼저 실행`)
  // 함수 소스가 없으면(다른 파일, 올리지 않음) 글만
  assert.deepEqual(entryBanner(v0.atEntry, v0.node, fn, { source: '', isFunction: false }), { lines: [], note: b.note })
  // 다음 위치(함수 본문)에서는 띠도 글도 없다
  const v1 = N.view(ctx, N.stepForward(ctx, c0))
  assert.equal(v1.cursor, 's1')
  assert.equal(v1.atEntry, false)
  assert.equal(entryBanner(v1.atEntry, v1.node, fn, fnPane), undefined)
  assert.equal(entryNote(v1.atEntry, v1.node, fn), undefined)
  // modifier 가 없는 첫 위치는 띠 없이 창 안에서 칠하고 글은 "함수 시작 상태" 만
  const t = ctxOf(target()); const vt = N.view(t, start(t))
  assert.equal(entryBanner(vt.atEntry, vt.node, 'f', fnPane), undefined)
  assert.equal(entryNote(vt.atEntry, vt.node, 'f'), ENTRY_LABEL)
  // callee 프레임의 이름
  assert.equal(frameFnName(N.stepInto(t, start(t)).stack[1], 'f'), 'k')
})
