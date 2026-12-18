// Continue 의 성질 (2026-12-19) — 무작위 그래프(갈래·반복문·⊥ 갈래·겹친 호출·한 지점의 여러 호출)와 무작위 breakpoint 에서
//   1. 거듭하면 앞으로만 간다: 같은 자리(프레임 스택)가 두 번 나오지 않고, 유한한 걸음 안에 대상 함수의 끝에 닿는다. 갈림길에서는 아무 쪽이나 고른다.
//   2. 멈추는 곳은 breakpoint, 고를 것이 둘 이상인 갈림길, 함수의 끝뿐이다. 갈림길이면 안내 글이 있다.
//   3. 갈림길에서 고르지 않고 Continue 만 거듭하면 그대로 있다.
//   4. 갈래가 없으면 실행 순서의 breakpoint 를 하나도 빠뜨리지 않고 차례로 지난다.
// Next Breakpoint 는 찾지 못했을 때 움직이지 않는 것만 다르다.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import * as N from '../src/debug/navCore.ts'

const rng = (seed: number) => () => {                   // mulberry32
  seed = (seed + 0x6d2b79f5) | 0
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296
}
type Any = any // eslint-disable-line @typescript-eslint/no-explicit-any

/** 함수들의 본문 모양을 먼저 정하고(같은 함수를 여러 번 부르면 노드 id 와 줄이 같다), 호출 경로마다 CFG 를 하나씩 만든다 — 엔진의 결과와 같은 꼴. */
function program(r: () => number, branching: boolean) {
  const pick = (n: number) => Math.floor(r() * n)
  let line = 0
  type Fn = { name: string; nodes: Any[]; edges: Any[]; entry: string; exit: string; calls: [string, number[]][]; lines: number[] }
  const fns: Fn[] = []
  const build = (i: number): Fn => {
    const f: Fn = { name: `f${i}`, nodes: [], edges: [], entry: `${i}E`, exit: `${i}X`, calls: [], lines: [] }
    let k = 0
    const add = (flags: string[], dead: boolean, cond?: string, onLine = true) => {
      const id = `${i}n${k++}`
      const ln = onLine ? ++line : -1
      const v = dead ? '⊥' : '[1,2]'
      f.nodes.push({ id, name: id, src_line: ln, display_line: ln, flags, cond_type: cond, state: { x: v }, in_state: { x: v } })
      if (onLine) f.lines.push(ln)
      return id
    }
    const link = (from: string[], to: string, kind = 'normal') => from.forEach((x) => f.edges.push({ from: x, to, kind }))
    const called = (id: string, dead: boolean) => {      // 뒤의 함수만 부른다 — 호출 경로가 유한하다
      if (dead || i + 1 >= 4 || r() > 0.45) return
      f.calls.push([id, Array.from({ length: 1 + pick(2) }, () => i + 1 + pick(4 - i - 1))])
    }
    const seq = (from: string[], len: number, depth: number, dead: boolean): string[] => {
      for (let j = 0; j < len; j++) {
        const c = r()
        if (branching && depth < 3 && c < 0.4) {
          const h = add(['condition'], dead, 'if')
          link(from, h)
          called(h, dead)
          const kill = r() < 0.15 ? pick(2) : -1         // 한쪽이 ⊥ 인 갈래
          const ends = ['true', 'false'].map((kind, s) => {
            const b = add([s ? 'branch_else' : 'branch_then'], dead || kill === s, undefined, false)
            f.edges.push({ from: h, to: b, kind })
            return seq([b], 1 + pick(2), depth + 1, dead || kill === s)[0]
          })
          const m = add(['merge'], dead, undefined, false)
          link(ends, m)
          from = [m]
        } else if (depth < 3 && c < 0.5) {               // 반복문은 접는다
          const h = add(['condition'], dead, 'while')
          link(from, h)
          called(h, dead)
          const b = add(['loop_body'], dead)
          f.edges.push({ from: h, to: b, kind: 'true' }, { from: b, to: h, kind: 'back_edge' })
          const x = add(['loop_exit'], dead, undefined, false)
          f.edges.push({ from: h, to: x, kind: 'false' })
          from = [x]
        } else {
          const s = add([], dead)
          link(from, s)
          called(s, dead)
          from = [s]
        }
      }
      return from
    }
    const v = { x: '[1,2]' }
    f.nodes.push({ id: f.entry, name: f.entry, src_line: -1, display_line: -1, flags: ['entry'], state: v, in_state: v })
    const end = seq([f.entry], 1 + pick(i === 0 ? 4 : 3), 0, false)
    const ln = ++line
    f.lines.push(ln)
    f.nodes.push({ id: f.exit, name: f.exit, src_line: ln, display_line: ln, flags: ['exit'], state: v, in_state: v })
    link(end, f.exit)
    return f
  }
  for (let i = 0; i < 4; i++) fns.push(build(i))
  const callees: Record<string, Any> = {}
  const instance = (i: number, path: string): Any => {
    const f = fns[i]
    const calls = new Map(f.calls)
    const nodes = f.nodes.map((n) => !calls.has(n.id) ? { ...n } : {
      ...n, callees: calls.get(n.id)!.map((t, j) => {
        const key = `${path}>${n.id}#${j}#f${t}`
        callees[key] = instance(t, key)
        return { key, label: `C.f${t}`, name: `f${t}`, contract: 'C', enterable: true, start_line: 0, end_line: 0 }
      }),
    })
    return { entry: f.entry, exit: f.exit, nodes, edges: f.edges }
  }
  const cfg = instance(0, '')
  const ctx = { result: { scope: { contract: 'C', function: 'f0' }, cfg, callees, verdict: [], termination: { mode: 'both', sources: [] } }, isLocal: () => true } as unknown as N.NavCtx
  return { ctx, lines: fns.flatMap((f) => f.lines) }
}

const at = (c: N.Config) => c.stack.map((f) => `${f.cfgKey ?? ''}@${f.node}/${f.calleeIdx}`).join(' > ')
function setup(seed: number, branching: boolean) {
  const r = rng(seed)
  const { ctx, lines } = program(r, branching)
  let c = N.restart(ctx, N.initialConfig(ctx))
  const p = r() < 0.5 ? 0.25 : 0.6
  for (const l of lines) if (r() < p) c = { ...c, bps: new Set([...c.bps, N.bpKey('', l)]) }
  return { r, ctx, c }
}
const onBp = (ctx: N.NavCtx, c: N.Config) => c.bps.has(N.bpKey('', N.view(ctx, c).node?.display_line ?? -2))
const atEnd = (ctx: N.NavCtx, c: N.Config) => c.stack.length === 1 && c.stack[0].node === ctx.result!.cfg.exit
const SEEDS = 1000

for (const [name, op] of [['Continue', N.continueRun], ['Next Breakpoint', N.nextBreakpoint]] as const) {
  test(`${name} — 거듭하면 앞으로만 가고 유한한 걸음 안에 끝난다`, () => {
    let forks = 0
    for (let seed = 1; seed <= SEEDS; seed++) {
      const { r, ctx, c: first } = setup(seed, true)
      let c = first
      const seen = new Set<string>()
      for (let step = 0; ; step++) {
        assert.ok(step < 5000, `씨앗 ${seed}: 끝나지 않는다`)
        const before = c
        c = op(ctx, c)
        if (at(c) === at(before) && c.hiSuccs.length < 2 && (atEnd(ctx, c) || op === N.nextBreakpoint)) break      // 끝(또는 더 없음)
        const cands = N.view(ctx, c).succCandidates
        const fork = !onBp(ctx, c) && cands.length > 1
        assert.ok(onBp(ctx, c) || fork || atEnd(ctx, c), `씨앗 ${seed}: 멈출 곳이 아닌 데서 멈췄다 ${at(c)}`)
        if (fork || c.hiSuccs.length > 1) {
          forks++
          assert.match(c.msg, /Select Successor/, `씨앗 ${seed}: 갈림길인데 안내가 없다 ${at(c)}`)
          assert.deepEqual(c.hiSuccs, cands, `씨앗 ${seed}: 고를 것을 보이지 않는다`)
          const stay = op(ctx, c)
          assert.equal(at(stay), at(c), `씨앗 ${seed}: 고르지 않았는데 움직였다`)
          assert.equal(at(op(ctx, stay)), at(c))
        }
        if (at(c) !== at(before)) {
          assert.ok(!seen.has(at(c)), `씨앗 ${seed}: 지나온 자리로 되돌아갔다 ${at(c)}`)
          seen.add(at(c))
        }
        if (c.hiSuccs.length > 1) {
          c = N.selectSuccessor(ctx, c, cands[Math.floor(r() * cands.length)])
          if (onBp(ctx, c)) { assert.ok(!seen.has(at(c)), `씨앗 ${seed}: 고른 뒤 지나온 자리`); seen.add(at(c)) }
        }
      }
      if (op === N.continueRun) assert.ok(atEnd(ctx, c), `씨앗 ${seed}: 대상 함수의 끝이 아니다 ${at(c)}`)
    }
    assert.ok(forks > SEEDS / 4, `갈림길을 거의 지나지 않았다(${forks})`)
  })
}

test('Continue — 갈래가 없으면 실행 순서의 breakpoint 를 빠짐없이 지난다', () => {
  let stops = 0
  for (let seed = 1; seed <= SEEDS; seed++) {
    const { ctx, c: first } = setup(seed, false)
    const want: string[] = []
    const walk = (key: string | null) => {               // 실제 실행의 순서 — 지점, 그 지점의 호출들, 다음 지점. 반복문은 접는다
      const cfg = N.cfgOf(ctx, key)
      for (let id: string | undefined = cfg.entry; id;) {
        const n: Any = cfg.nodes.find((x) => x.id === id)
        if (n.display_line >= 0 && first.bps.has(N.bpKey('', n.display_line))) want.push(`${key ?? ''}@${id}`)
        if (n.cond_type !== 'while') for (const q of n.callees ?? []) walk(q.key)
        id = cfg.edges.find((e) => e.from === id && (e.kind as string) !== 'true' && (e.kind as string) !== 'back_edge')?.to
      }
    }
    walk(null)
    let c = first
    const start = at(c).replace(/\/0$/, '')
    const got: string[] = []
    for (let i = 0; i < 5000; i++) {
      const was = at(c)
      c = N.continueRun(ctx, c)
      if (at(c) === was) break
      const f = c.stack[c.stack.length - 1]
      if (onBp(ctx, c)) got.push(`${f.cfgKey ?? ''}@${f.node}`)
    }
    assert.deepEqual(got, want.filter((x, i) => !(i === 0 && x === start)), `씨앗 ${seed}`)      // 처음 선 자리는 이미 지난 것이다
    stops += got.length
  }
  assert.ok(stops > SEEDS)
})

// ── 손으로 만든 꼴 ──
const st = { x: '[1,2]' }
const nd = (id: string, line: number, flags: string[] = [], callees: Any[] = []) => ({ id, name: id, src_line: line, display_line: line, flags, state: st, in_state: st, callees })
const ed = (from: string, to: string, kind = 'normal') => ({ from, to, kind })
const ref = (key: string, name: string) => ({ key, label: `C.${name}`, name, contract: 'C', enterable: true, start_line: 0, end_line: 0 })
const leaf = (id: string, line: number) => ({ entry: `${id}E`, exit: `${id}X`, nodes: [nd(`${id}E`, -1, ['entry']), nd(`${id}1`, line), nd(`${id}X`, line + 1, ['exit'])], edges: [ed(`${id}E`, `${id}1`), ed(`${id}1`, `${id}X`)] })
/** s → c(if, 호출들) → A | B → m → x */
const fork = (calls: Any[]) => ({ entry: 'e', exit: 'x',
  nodes: [nd('e', -1, ['entry']), nd('s', 2), nd('c', 3, ['condition'], calls), nd('A', 4), nd('B', 6), nd('m', 7, ['merge']), nd('x', 8, ['exit'])],
  edges: [ed('e', 's'), ed('s', 'c'), ed('c', 'A', 'true'), ed('c', 'B', 'false'), ed('A', 'm'), ed('B', 'm'), ed('m', 'x')] })
const ctxOf = (cfg: Any, callees: Any) => ({ result: { cfg, callees, verdict: [], scope: { contract: 'C', function: 'f' }, termination: { mode: 'normal_only', sources: [] } }, isLocal: () => true } as unknown as N.NavCtx)
const go = (ctx: N.NavCtx, lines: number[]) => ({ ...N.restart(ctx, N.initialConfig(ctx)), bps: new Set(lines.map((l) => N.bpKey('', l))) })
const trail = (ctx: N.NavCtx, c: N.Config, n: number) => Array.from({ length: n }, () => { c = N.continueRun(ctx, c); return c.stack.map((f) => `${f.node}/${f.calleeIdx}`).join('>') })

test('Continue — if (g(x)) 에서 지나온 g 안으로 되돌아가지 않는다', () => {
  const ctx = ctxOf(fork([ref('g', 'g')]), { g: leaf('g', 11) })
  assert.deepEqual(trail(ctx, go(ctx, [11, 4, 6]), 4), ['c/1>g1/0', 'c/1', 'c/1', 'c/1'])
  const at1 = [1, 2].reduce((c) => N.continueRun(ctx, c), go(ctx, [11, 4, 6]))
  assert.deepEqual(trail(ctx, N.selectSuccessor(ctx, at1, 'B'), 1), ['x/0'])
})

test('Continue — 한 지점의 두 호출을 다 지난 뒤 갈라져도 그대로 있다', () => {
  const ctx = ctxOf(fork([ref('g', 'g'), ref('h', 'h')]), { g: leaf('g', 11), h: leaf('h', 21) })
  assert.deepEqual(trail(ctx, go(ctx, [11, 21, 4, 6]), 4), ['c/1>g1/0', 'c/2>h1/0', 'c/2', 'c/2'])
  assert.deepEqual(trail(ctx, go(ctx, [11, 4, 6]), 3), ['c/1>g1/0', 'c/1', 'c/1'])      // 둘째 호출에는 breakpoint 가 없다
})

test('Continue — 멈출 곳이 불린 함수 안의 갈림길이면 안내 글이 있다', () => {
  const ctx = ctxOf({ entry: 'E', exit: 'X', nodes: [nd('E', -1, ['entry']), nd('p', 50, [], [ref('f', 'f')]), nd('X', 51, ['exit'])], edges: [ed('E', 'p'), ed('p', 'X')] }, { f: fork([]) })
  const c = N.continueRun(ctx, go(ctx, [4, 6]))
  assert.equal(c.stack.map((f) => f.node).join('>'), 'p>c')
  assert.deepEqual(c.hiSuccs, ['A', 'B'])
  assert.match(c.msg, /Select Successor/)
})
