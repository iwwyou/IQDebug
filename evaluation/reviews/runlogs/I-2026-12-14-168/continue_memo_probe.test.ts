import { test } from 'node:test'
import * as N from 'file:///C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug/frontend/src/debug/navCore.ts'
// f: n1 -> n2 -> X.  n1, n2 는 같은 callee h 를 부른다. h: p(if) -> a(6) | b(7) -> j
// 첫 호출에서는 b 가 도달 불가, 둘째 호출에서는 b 가 도달 가능. breakpoint = b 줄.
const mk = (id: string, line: number, o: any = {}) => ({ id, name: id, src_line: line, display_line: line, flags: o.flags ?? [],
  cond_type: o.cond, state: { x: o.dead ? '⊥' : '[1,1]' }, in_state: { x: o.dead ? '⊥' : '[1,1]' }, callees: o.callees })
const e = (from: string, to: string, kind = 'normal') => ({ from, to, kind })
const ref = (key: string) => ({ key, label: 'C.h', enterable: true, contract: 'C', name: 'h' })
const h = (deadB: boolean) => ({ entry: 'HE', exit: 'HX', nodes: [mk('HE', -1), mk('p', 5, { flags: ['condition'], cond: 'if' }),
  mk('td', 5, { flags: ['branch_then'] }), mk('a', 6), mk('fd', 6, { flags: ['branch_else'], dead: deadB }), mk('b', 7, { dead: deadB }),
  mk('j', 8, { flags: ['merge'] }), mk('HX', 9, { flags: ['exit'] })],
  edges: [e('HE', 'p'), e('p', 'td', 'true'), e('p', 'fd', 'false'), e('td', 'a'), e('fd', 'b'), e('a', 'j'), e('b', 'j'), e('j', 'HX')] })
const run = (first: boolean, second: boolean) => {
  const result: any = { scope: { contract: 'C', function: 'f' }, verdict: [], top_vars: [], intents: [], debugSlots: [],
    cfg: { entry: 'E', exit: 'X', nodes: [mk('E', -1), mk('n1', 2, { callees: [ref('k1')] }), mk('n2', 3, { callees: [ref('k2')] }),
      mk('X', 4, { flags: ['exit'] })], edges: [e('E', 'n1'), e('n1', 'n2'), e('n2', 'X')] },
    callees: { k1: h(first), k2: h(second) } }
  const ctx: any = { result, isLocal: () => true }
  let c = N.onApply(ctx, N.initialConfig(ctx))
  c = { ...c, bps: new Set([N.bpKey('', 7)]) }
  const r = N.continueRun(ctx, c)
  return r.stack.map((f: any) => `${f.cfgKey}:${f.node}`).join(' > ')
}
test('probe', () => {
  console.log('첫 호출 불가, 둘째 가능  ->', run(true, false), '  (기대 null:n2 > k2:b)')
  console.log('첫 호출 가능, 둘째 불가  ->', run(false, true), '  (기대 null:n1 > k1:b)')
})
