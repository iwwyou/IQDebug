// 탐색 연산 측정 (LOG_impl I-169, ROADMAP C8) — run_iq.py record 저장본 위에서 navCore 를 바로 돌린다. 엔진은 부르지 않는다.
// 사용: node evaluation/measure/nav_measure.ts <record DIR> <out.json> [폭=0] [반복=5]
//
// 함수마다 대상 CFG 의 모든 도달 가능한 착지 노드에서 Step Forward/Backward·Step Into 를, 도달 가능한 착지 줄마다
// breakpoint 하나를 걸고 처음부터 Continue 를 잰다. 반복마다 결과 객체를 새로 만들어 navGraph 의 CFG 캐시가 비어 있게 한다(첫 연산 = cold).
// 재는 것은 순수 전이 함수의 시간이다. 화면 그리기는 들어가지 않는다. 시간 단위 = 마이크로초.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { join } from 'node:path'
import * as N from '../../frontend/src/debug/navCore.ts'
import { backwardCands, firstLanding, forwardCands, isDead, isLandable, isLineAnchor, isLoopHead, navEdges } from '../../frontend/src/debug/navGraph.ts'

const [dir, out, wArg = '0', repArg = '5'] = process.argv.slice(2)
if (!dir || !out) throw new Error('usage: nav_measure.ts <record DIR> <out.json> [w] [reps]')
const w = Number(wArg), reps = Number(repArg)

const fixCfg = (c: any) => ({ ...c, edges: c.edges.map((e: any) => ({ from: e.from_, to: e.to, kind: e.kind })) })
const toResult = (r: any): any => ({
  scope: r.scope, cfg: fixCfg(r.cfg), callees: Object.fromEntries(Object.entries(r.callees).map(([k, v]) => [k, fixCfg(v)])),
  verdict: [], top_vars: r.top_vars, intents: [], debugSlots: [],
})
const q = (xs: number[], p: number) => xs.length ? xs[Math.min(xs.length - 1, Math.floor(p * xs.length))] : null
const stat = (xs: number[]) => { xs.sort((a, b) => a - b); return { n: xs.length, p50: q(xs, 0.5), p90: q(xs, 0.9), p99: q(xs, 0.99), max: xs.at(-1) ?? null } }

const times: Record<string, number[]> = {}
const timed = <T>(op: string, f: () => T): T => {
  const t = performance.now(); const r = f()
  ;(times[op] ??= []).push((performance.now() - t) * 1000)
  return r
}
const rows: unknown[] = []
for (const name of readdirSync(join(dir, 'full')).filter((n) => n.endsWith(`_w${w}.json.gz`)).sort()) {
  const full = JSON.parse(gunzipSync(readFileSync(join(dir, 'full', name))).toString('utf8'))
  const row: any = { case_id: full.case_id, nodes: full.result.cfg.nodes.length, callees: Object.keys(full.result.callees).length }
  try {
    for (let rep = 0; rep < reps; rep++) {
      const result = toResult(full.result)
      const ctx: any = { result, isLocal: (c: string) => c === result.scope.contract }
      let c0 = timed('apply_first', () => N.onApply(ctx, N.initialConfig(ctx)))
      const cfg = result.cfg
      const land = cfg.nodes.filter((n: any) => isLandable(cfg, n) && !isDead(cfg, n.id))
      const at = (id: string) => ({ ...c0, stack: [N.rootFrame(ctx, id)] })
      const frontier: Record<number, number> = {}
      let into = 0
      for (const n of land) {
        timed('step_forward', () => N.stepForward(ctx, at(n.id)))
        timed('step_backward', () => N.stepBackward(ctx, at(n.id)))
        if ((n.callees ?? []).some((r: any) => r.enterable)) {
          const c = timed('step_into', () => N.stepInto(ctx, at(n.id)))
          into += Number(c.stack.length === 2)
          timed('step_out', () => N.stepOut(ctx, c))
        }
        if (n.flags.includes('condition') && !isLoopHead(n)) {
          const k = forwardCands(cfg, n.id).length
          frontier[k] = (frontier[k] ?? 0) + 1
        }
      }
      const lines = [...new Set(land.filter((n: any) => isLineAnchor(cfg, n) && !n.origin && n.display_line >= 0).map((n: any) => n.display_line))] as number[]
      for (const ln of lines) timed('continue', () => N.continueRun(ctx, { ...c0, bps: new Set([N.bpKey('', ln)]) }))
      if (rep === 0) Object.assign(row, { landable_live: land.length, bp_lines: lines.length, frontier, into, nav_edges: navEdges(cfg).length,
        first: firstLanding(cfg) !== cfg.exit, back_multi: land.filter((n: any) => backwardCands(cfg, n.id).length > 1).length })
    }
  } catch (e) { row.error = String(e).slice(0, 200) }
  rows.push(row)
}
const frontier: Record<string, number> = {}
for (const r of rows as any[]) for (const [k, v] of Object.entries(r.frontier ?? {})) frontier[k] = (frontier[k] ?? 0) + (v as number)
const summary = { functions: rows.length, errors: (rows as any[]).filter((r) => r.error).length, w, reps, node: process.version,
  frontier, time_us: Object.fromEntries(Object.entries(times).map(([k, v]) => [k, stat(v)])) }
writeFileSync(out, JSON.stringify({ summary, rows }, null, 1))
console.log(JSON.stringify(summary, null, 1))
