// Continue 의 성질 (2026-12-19) — 무작위 그래프(갈래·반복문·⊥ 갈래·겹친 호출·한 지점의 여러 호출)와 무작위 breakpoint 에서
//   1. 거듭하면 앞으로만 간다: 같은 자리(프레임 스택)가 두 번 나오지 않고, 유한한 걸음 안에 대상 함수의 끝에 닿는다. 갈림길에서는 아무 쪽이나 고른다.
//   2. 멈추는 곳은 breakpoint, 고를 것이 둘 이상인 갈림길, 함수의 끝뿐이다. 갈림길이면 안내 글이 있다.
//   3. 갈림길에서 고르지 않고 Continue 만 거듭하면 그대로 있다.
//   4. 갈래가 없으면 실행 순서의 breakpoint 를 하나도 빠뜨리지 않고 차례로 지난다.
//   5. 멈출 곳은 갈 수 있는 breakpoint 가운데 다른 것을 지나서 갈 수 있는 것을 뺀 나머지다. 하나면 묻지 않고, 여럿이면 그곳들로 가는 모든 길이 함께
//      지나는 마지막 지점에서 묻는다(2026-12-19 사용자 결정) — 불린 함수를 펼친 그래프에서 정의를 글자 그대로 계산한 답과 같다.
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
          const m = add(['merge'], dead)
          link(ends, m)
          from = [m]
        } else if (depth < 3 && c < 0.5) {               // 반복문은 접는다
          const h = add(['condition'], dead, 'while')
          link(from, h)
          called(h, dead)
          const b = add(['loop_body'], dead)
          f.edges.push({ from: h, to: b, kind: 'true' }, { from: b, to: h, kind: 'back_edge' })
          const x = add(['loop_exit'], dead)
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
const size = (ctx: N.NavCtx) => Object.values(ctx.result!.callees!).reduce((s, g) => s + g.nodes.length, 0)      // 펼친 프로그램의 크기 — 아주 큰 것은 시험에서 뺀다

for (const [name, op] of [['Continue', N.continueRun], ['Next Breakpoint', N.nextBreakpoint]] as const) {
  test(`${name} — 거듭하면 앞으로만 가고 유한한 걸음 안에 끝난다`, () => {
    let forks = 0
    for (let seed = 1; seed <= SEEDS; seed++) {
      const { r, ctx, c: first } = setup(seed, true)
      if (size(ctx) > 1000) continue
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
    if (size(ctx) > 1000) continue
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

// ── 멈출 곳이 여럿일 때 서는 곳 (2026-12-19 사용자 결정) ──
/** s → c1(if) → [A] → m1 → c2(if) → B | D → m2 → x */
const two = () => ({ entry: 'e', exit: 'x',
  nodes: [nd('e', -1, ['entry']), nd('s', 1), nd('c1', 2, ['condition']), nd('A', 3), nd('m1', 4, ['merge']), nd('c2', 5, ['condition']), nd('B', 6), nd('D', 8), nd('m2', 9, ['merge']), nd('x', 10, ['exit'])],
  edges: [ed('e', 's'), ed('s', 'c1'), ed('c1', 'A', 'true'), ed('c1', 'm1', 'false'), ed('A', 'm1'), ed('m1', 'c2'), ed('c2', 'B', 'true'), ed('c2', 'D', 'false'), ed('B', 'm2'), ed('D', 'm2'), ed('m2', 'x')] })

test('Continue — 합쳐졌다가 다시 갈라지면 뒤의 갈림길에 선다', () => {
  const ctx = ctxOf(two(), {})
  const to = (lines: number[]) => trail(ctx, go(ctx, lines), 1)[0]
  assert.equal(to([6, 8]), 'c2/0')                          // 예전엔 c1 — 어느 쪽으로 가도 m1 에서 합쳐진다
  assert.equal(to([6]), 'B/0')                              // 하나면 바로
  assert.equal(to([8]), 'D/0')
  assert.deepEqual(trail(ctx, go(ctx, [3, 6]), 3), ['A/0', 'B/0', 'x/0'])      // A 를 지나서 B 로 갈 수 있다 — 묻지 않고 차례로
  assert.deepEqual(trail(ctx, go(ctx, [3, 6, 8]), 2), ['A/0', 'c2/0'])
  assert.deepEqual(trail(ctx, go(ctx, [6, 8, 9]), 2), ['c2/0', 'c2/0'])
  assert.equal(to([9]), 'm2/0')                             // 갈림길을 지나도 멈출 곳이 하나면 묻지 않는다
  const c = N.continueRun(ctx, go(ctx, [6, 8]))
  assert.deepEqual(c.hiSuccs, ['B', 'D'])
})

// 불린 함수를 펼쳐 한 그래프로 만든 것 위에서 따로 구한 답과 견준다. 잇단 합류를 접는 규칙은 여기서 보지 않으므로 합류는 보통 지점으로 둔다. 갈래, 반복문, 늘 되돌리는 문장과 함수, try 가 든 무작위 프로그램.
function program2(r: () => number) {
  const pick = (n: number) => Math.floor(r() * n)
  let line = 0
  type Fn = { nodes: Any[]; edges: Any[]; entry: string; exit: string; calls: Map<string, number[]>; returns: boolean }
  const fns: Fn[] = []
  const lines: number[] = []
  for (let i = 3; i >= 0; i--) {                         // 뒤의 함수부터 — 부르는 함수가 정상으로 끝나는지 알아야 한다
    const f: Fn = { nodes: [], edges: [], entry: `${i}E`, exit: `${i}X`, calls: new Map(), returns: true }
    let k = 0
    const add = (flags: string[], cond?: string) => {
      const id = `${i}n${k++}`
      lines.push(++line)
      f.nodes.push({ id, name: id, src_line: line, display_line: line, flags, cond_type: cond, state: { x: '[1,2]' }, in_state: { x: '[1,2]' } })
      return id
    }
    type End = [string, string]                          // (떠나는 지점, 간선의 종류)
    const link = (from: End[], to: string) => from.forEach(([x, kind]) => f.edges.push({ from: x, to, kind }))
    const callee = () => i + 1 + pick(3 - i)
    const call = (id: string, n: number) => { const ts = Array.from({ length: n }, callee); if (n) f.calls.set(id, ts); return ts.every((x) => fns[x].returns) }
    const stuck = (id: string) => { f.nodes.find((n) => n.id === id).state = { x: '⊥' } }
    const seq = (from: End[], len: number, depth: number): End[] => {
      for (let j = 0; j < len && from.length; j++) {
        const c = r()
        if (c < 0.08) { const s = add([]); link(from, s); stuck(s); return [] }                                    // revert
        if (depth < 3 && c < 0.45) {
          const tried = i < 3 && r() < 0.3
          const h = add(['condition'], tried ? 'try' : 'if')
          link(from, h)
          let kinds = ['true', 'false']
          if (tried) {
            const args = r() < 0.4 ? [callee()] : []
            const t1 = callee()
            f.calls.set(h, [...args, t1])
            if (!args.every((x) => fns[x].returns)) { stuck(h); return [] }
            if (!fns[t1].returns) kinds = ['false']
          } else if (i < 3 && r() < 0.3 && !call(h, 1)) { stuck(h); return [] }
          const ends = kinds.flatMap((kind) => seq([[h, kind]], pick(3), depth + 1))
          if (!ends.length) return []
          const m = add([]); link(ends, m); from = [[m, 'normal']]
        } else if (c < 0.52) {
          const h = add(['condition'], 'while')
          link(from, h); if (i < 3) f.calls.set(h, [callee()])                                                        // 들어가지 않는 호출
          const x = add(['loop_exit']); f.edges.push({ from: h, to: x, kind: 'false' }); from = [[x, 'normal']]
        } else {
          const s = add([]); link(from, s)
          if (i < 3 && r() < 0.5 && !call(s, 1 + pick(2))) { stuck(s); return [] }
          from = [[s, 'normal']]
        }
      }
      return from
    }
    f.nodes.push({ id: f.entry, name: f.entry, src_line: -1, display_line: -1, flags: ['entry'], state: { x: '[1,2]' }, in_state: { x: '[1,2]' } })
    const ends = seq([[f.entry, 'normal']], 1 + pick(4), 0)
    f.returns = ends.length > 0
    const v = { x: f.returns ? '[1,2]' : '⊥' }
    lines.push(++line)
    f.nodes.push({ id: f.exit, name: f.exit, src_line: line, display_line: line, flags: ['exit'], state: v, in_state: v })
    link(ends, f.exit)
    fns[i] = f
  }
  const callees: Record<string, Any> = {}
  const instance = (i: number, path: string): Any => ({ entry: fns[i].entry, exit: fns[i].exit, edges: fns[i].edges, nodes: fns[i].nodes.map((n) => !fns[i].calls.has(n.id) ? { ...n } : {
    ...n, callees: fns[i].calls.get(n.id)!.map((t, j) => {
      const key = `${path}>${n.id}#${j}#f${t}`
      callees[key] = instance(t, key)
      return { key, label: `C.f${t}`, name: `f${t}`, contract: 'C', enterable: true, start_line: 0, end_line: 0 }
    }) }) })
  const cfg = instance(0, '')
  return { ctx: { result: { scope: { contract: 'C', function: 'f0' }, cfg, callees, verdict: [], termination: { mode: 'both', sources: [] } }, isLocal: () => true } as unknown as N.NavCtx, lines }
}

type St = [string | null, string, number][]              // 펼친 그래프의 자리 = 스택 전체
function flat(ctx: N.NavCtx) {
  const nodes = new Map<string, Any>(), outs = new Map<string, string[]>()
  for (const key of [null, ...Object.keys(ctx.result!.callees!)]) {
    const g = N.cfgOf(ctx, key)
    for (const n of g.nodes) nodes.set(`${key}|${n.id}`, n)
    for (const e of g.edges) if (!nodes.get(`${key}|${e.to}`).in_state.x.includes('⊥')) outs.set(`${key}|${e.from}`, [...outs.get(`${key}|${e.from}`) ?? [], e.to])
  }
  const onward = (st: St): St[] => { const [key, n] = st[st.length - 1]; return (outs.get(`${key}|${n}`) ?? []).map((m) => [...st.slice(0, -1), [key, m, 0]] as St) }
  const step = (st: St): St[] => {
    const [key, id, i] = st[st.length - 1]
    const n = nodes.get(`${key}|${id}`)
    const calls = n.cond_type === 'while' ? [] : n.callees ?? []
    if (i < calls.length) {
      const k2 = calls[i].key
      const into = (outs.get(`${k2}|${N.cfgOf(ctx, k2).entry}`) ?? []).map((m) => [...st.slice(0, -1), [key, id, i + 1], [k2, m, 0]] as St)
      return n.cond_type === 'try' && i === calls.length - 1 ? [...into, [...st.slice(0, -1), [key, id, i + 1]] as St] : into
    }
    if (st.length > 1 && id === N.cfgOf(ctx, key).exit) return n.in_state.x.includes('⊥') ? [] : [st.slice(0, -1)]
    return onward(st)
  }
  /** 실패한 길 — 가장 안쪽의 try 가 부른 함수 안이면 호출을 지난 그 try 지점으로 */
  const fail = (st: St): St[] => {
    for (let d = st.length - 2; d >= 0; d--) {
      const n = nodes.get(`${st[d][0]}|${st[d][1]}`)
      if (n.cond_type === 'try' && st[d][2] === n.callees.length) return [st.slice(0, d + 1)]
    }
    return []
  }
  return { step: (st: St) => [...step(st), ...fail(st)],
    line: (st: St) => nodes.get(`${st[st.length - 1][0]}|${st[st.length - 1][1]}`).display_line }
}

test('Continue — 불린 함수를 펼친 그래프에서 정의를 글자 그대로 계산한 답과 같다(무작위)', () => {
  let many = 0, inside = 0, outside = 0, stayed = 0, skipped = 0, one = 0
  for (let seed = 1; seed <= SEEDS; seed++) {
    const r = rng(seed + 90000)
    const { ctx, lines } = program2(r)
    if (size(ctx) > 250) continue                          // 글자 그대로의 계산은 느리다
    const g = flat(ctx)
    const p = r() < 0.5 ? 0.12 : 0.35
    let c: N.Config = { ...N.restart(ctx, N.initialConfig(ctx)), bps: new Set(lines.filter(() => r() < p).map((l) => N.bpKey('', l))) }
    const bp = (st: St) => st[st.length - 1][2] === 0 && c.bps.has(N.bpKey('', g.line(st)))
    /** start 다음부터 갈 수 있는 자리 전부. without 을 지나는 길은 뺀다. */
    const reach = (start: St, without = '') => {
      const seen = new Map<string, St>(), todo = [start]
      while (todo.length) for (const q of g.step(todo.pop()!)) {
        const k = JSON.stringify(q)
        if (seen.has(k) || k === without) continue
        seen.set(k, q); todo.push(q)
      }
      return seen
    }
    const answer = (start: St): string | undefined => {
      const seen = reach(start)
      const all = [...seen.keys()].filter((k) => bp(seen.get(k)!))                                  // Reach
      const after = new Map(all.map((k) => [k, reach(seen.get(k)!)]))
      const stops = new Set(all.filter((k) => !all.some((o) => o !== k && after.get(o)!.has(k))))    // Next
      if (!stops.size) { assert.equal(all.length, 0); return undefined }
      if (stops.size === 1) {
        one++
        const only = [...stops][0]
        assert.ok(all.every((k) => k === only || after.get(only)!.has(k)), '묻지 않고 갈 때는 건너뛰는 breakpoint 가 없다')
        if (all.length > 1) skipped++
        return JSON.stringify([...stops].map((k) => seen.get(k)!.map((f) => [f[1], f[2]]))[0])
      }
      many++
      const common = [...seen.keys()].filter((k) => { if (stops.has(k)) return false; const rest = reach(start, k); return ![...stops].some((s) => rest.has(s)) })
      const last = common.filter((k) => { const on = reach(seen.get(k)!); return !common.some((o) => on.has(o)) })
      assert.ok(last.length <= 1)
      const st = last.length ? seen.get(last[0])! : start
      if (!last.length) stayed++
      const [key, id] = st[st.length - 1]
      const here = c.stack.find((f) => f.cfgKey === key && f.node === id)
      if (st.length > c.stack.length) inside++
      if (new Set([...stops].map((k) => seen.get(k)!.length)).size > 1) outside++
      return JSON.stringify([...st.slice(0, -1).map((f) => [f[1], f[2]]), [id, here ? here.calleeIdx : 0]])
    }
    for (let step = 0; step < 8; step++) {
      const cur: St = c.stack.map((f) => [f.cfgKey, f.node, f.calleeIdx])
      const want = answer(cur)
      const was = at(c)
      c = N.continueRun(ctx, c)
      if (want === undefined) { assert.ok(atEnd(ctx, c), `씨앗 ${seed}: 멈출 곳이 없는데 끝이 아니다 ${was} → ${at(c)}`); break }
      assert.equal(JSON.stringify(c.stack.map((f) => [f.node, f.calleeIdx])), want, `씨앗 ${seed} 걸음 ${step}: ${was} 에서`)
      const cands = N.view(ctx, c).succCandidates
      if (c.hiSuccs.length > 1) c = N.selectSuccessor(ctx, c, cands[Math.floor(r() * cands.length)])
      else if (r() < 0.3) c = N.stepInto(ctx, c)
    }
  }
  assert.ok(one > 400 && many > 100 && inside > 10 && outside > 10 && stayed > 10 && skipped > 100, `고루 지나지 않았다: ${JSON.stringify({ one, many, inside, outside, stayed, skipped })}`)
})

/** g: if (c) { A } */
const branchy = (id: string, line: number, revert = false) => ({ entry: `${id}E`, exit: `${id}X`,
  nodes: [nd(`${id}E`, -1, ['entry']), nd(`${id}c`, line, ['condition']), nd(`${id}A`, line + 1), nd(`${id}m`, line + 3, ['merge']), nd(`${id}X`, line + 4, ['exit'])],
  edges: [ed(`${id}E`, `${id}c`), ed(`${id}c`, `${id}A`, 'true'), ed(`${id}c`, `${id}m`, 'false'), ...(revert ? [] : [ed(`${id}A`, `${id}m`)]), ed(`${id}m`, `${id}X`)] })
const line3 = (calls: Any[], cond?: string) => ({ entry: 'E', exit: 'X', nodes: [nd('E', -1, ['entry']), { ...nd('s', 2, cond ? ['condition'] : [], calls), cond_type: cond }, nd('D', 3), ...(cond ? [nd('F', 5)] : []), nd('X', 6, ['exit'])],
  edges: [ed('E', 's'), ed('s', 'D', cond ? 'true' : 'normal'), ...(cond ? [ed('s', 'F', 'false'), ed('F', 'X')] : []), ed('D', 'X')] })

test('Continue — 안팎을 가리지 않고 앞의 것부터 간다: x = g(a); D 에서 g 안의 A 다음에 D', () => {
  const ctx = ctxOf(line3([ref('g', 'g')]), { g: branchy('g', 20) })
  assert.deepEqual(trail(ctx, go(ctx, [21, 3]), 3), ['s/1>gA/0', 'D/0', 'X/0'])
  assert.deepEqual(trail(ctx, go(ctx, [21]), 1), ['s/1>gA/0'])
  assert.deepEqual(trail(ctx, go(ctx, [3]), 1), ['D/0'])
})

test('Continue — 하나로 가면 다른 것에 갈 수 없을 때만 묻는다: A 뒤가 revert 면 g 의 갈림길', () => {
  const ctx = ctxOf(line3([ref('g', 'g')]), { g: branchy('g', 20, true) })
  const fork = N.continueRun(ctx, go(ctx, [21, 3]))
  assert.deepEqual([at(fork), fork.hiSuccs], ['@s/1 > g@gc/0', ['gA', 'gm']])
  assert.equal(at(N.continueRun(ctx, N.selectSuccessor(ctx, fork, 'gA'))), '@X/0')  // A 를 지난 실행은 D 에 오지 않는다 → 대상 함수의 끝
  assert.equal(at(N.continueRun(ctx, N.selectSuccessor(ctx, fork, 'gm'))), '@D/0')
})

test('Continue — try 로 부른 함수: 안의 것이 먼저, 안에서 더 없으면 호출을 지난 try 지점에서 이어진다', () => {
  // p 는 늘 되돌린다 — catch(F) 로만 간다
  const bad = { entry: 'pE', exit: 'pX', nodes: [nd('pE', -1, ['entry']), nd('p1', 20), { ...nd('p2', 21), state: { x: '⊥' } }, { ...nd('pX', 22, ['exit']), state: { x: '⊥' }, in_state: { x: '⊥' } }], edges: [ed('pE', 'p1'), ed('p1', 'p2')] }
  const t = line3([ref('p', 'p')], 'try'); t.edges = t.edges.filter((e) => e.kind !== 'true')
  const one = ctxOf(t, { p: bad })
  assert.deepEqual(trail(one, go(one, [20, 5]), 3), ['s/1>p1/0', 'F/0', 'X/0'])
  // p 는 끝나기도 하고 실패하기도 한다 — 성공 쪽 D 와 catch 쪽 F 는 try 지점에서 고른다
  const two = ctxOf(line3([ref('p', 'p')], 'try'), { p: leaf('p', 20) })
  assert.deepEqual(trail(two, go(two, [20, 3, 5]), 3), ['s/1>p1/0', 's/1', 's/1'])
  assert.deepEqual(trail(two, go(two, [20, 3]), 2), ['s/1>p1/0', 'D/0'])
  // 새로 온 지점이면 호출 번호는 0 — 안을 아직 보지 않았다
  assert.deepEqual(trail(two, go(two, [3, 5]), 1), ['s/0'])
})
