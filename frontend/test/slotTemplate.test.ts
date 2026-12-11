// (2026-12-10, DECISIONS 27-18) (+) 칸 키 후보 — 엔진이 준 형식 정보(loopIndex·entryKey)대로 만든다. 값은 정하지 않는다.
// 실행: cd frontend; npm run test:nav   (test/*.test.ts 전부)

import { test } from 'node:test'
import assert from 'node:assert/strict'
import { matchesTemplate, suggestKeys } from '../src/debug/slotTemplate.ts'

const slot = (o: Record<string, unknown>) =>
  ({ kind: 'StateVar', key: 'x', label: 'x', valueKind: 'interval', opaque: false, specializable: true, requiresIndex: true, ...o }) as never

test('리터럴 끝 값 반복 — 반복이 닿는 키 전부, complete', () => {
  const s = slot({ key: 'levels[i].start', loopIndex: [{ var: 'i', init: 1, step: 1, op: '<=', bound: '3' }] })
  const r = suggestKeys(s)
  assert.deepEqual(r.keys, ['levels[1].start', 'levels[2].start', 'levels[3].start'])
  assert.equal(r.complete, true)
  assert.match(r.note ?? '', /i <= 3/)
  for (const k of r.keys) assert.equal(matchesTemplate(k, s), true)
})

test('`<` 끝 값 — 증가량이 2 여도 1 씩(안전한 상위집합)', () => {
  const r = suggestKeys(slot({ key: 'm[i]', loopIndex: [{ var: 'i', init: 0, step: 2, op: '<', bound: '4' }] }))
  assert.deepEqual(r.keys, ['m[0]', 'm[1]', 'm[2]', 'm[3]'])
})

test('멤버 경로 반복 변수(vars.i) — 점까지 정확히 바꾼다', () => {
  const r = suggestKeys(slot({ key: 'list[vars.i]', loopIndex: [{ var: 'vars.i', init: 0, step: 1, op: '<', bound: '2' }] }))
  assert.deepEqual(r.keys, ['list[0]', 'list[1]'])
  const r2 = suggestKeys(slot({ key: 'm[varsXi]', loopIndex: [{ var: 'vars.i', init: 0, step: 1, op: '<', bound: '1' }] }))
  assert.deepEqual(r2.keys, ['m[varsXi]'])
})

test('진입 시점 식 끝 값 — 앞 limit 개, complete 아님. 템플릿 = entryKey', () => {
  const s = slot({
    key: 'feeds[ps[i]]',
    entryKey: 'feeds[pairs[i]]',
    loopIndex: [{ var: 'i', init: 0, step: 1, op: '<', bound: 'pairs.length' }],
  })
  const r = suggestKeys(s, 3)
  assert.deepEqual(r.keys, ['feeds[pairs[0]]', 'feeds[pairs[1]]', 'feeds[pairs[2]]'])
  assert.equal(r.complete, false)
})

test('식별자 경계 — i 가 다른 이름의 일부면 바꾸지 않는다', () => {
  const r = suggestKeys(slot({ key: 'm[ids[i]]', loopIndex: [{ var: 'i', init: 0, step: 1, op: '<', bound: '1' }] }))
  assert.deepEqual(r.keys, ['m[ids[0]]'])
})

test('반복 없이 entryKey 만 — 그 키 하나', () => {
  const r = suggestKeys(slot({ key: 'list[to][c]', entryKey: 'list[to][count[to]]' }))
  assert.deepEqual(r.keys, ['list[to][count[to]]'])
})

test('형식 정보 없음 — 후보 없음(기존 0,1,… 규칙으로)', () => {
  assert.deepEqual(suggestKeys(slot({ key: 'm[k]' })).keys, [])
})
