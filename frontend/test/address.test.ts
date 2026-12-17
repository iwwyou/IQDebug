// (2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 칸 읽기 규칙·엔진에 보내는 글·화면 표기.
// 실행: cd frontend; npm run test:nav   (test/*.test.ts 전부). 같은 규칙의 엔진 쪽 시험은 temp/test_address_input.py.

import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ADDRESS_LIMIT, CALLER_PREFILL, THIS_ADDRESS, addrText, formatAddressId, parseAddress } from '../src/debug/address.ts'
import { callerPrefill, emptyValue, valueToText, withCallerDefaults } from '../src/debug/serialize.ts'
import type { RangeValue } from '../src/types/result.ts'

const val = (s: string) => {
  const p = parseAddress(s)
  assert.equal(p.kind, 'ok', `${s}: ${JSON.stringify(p, (_k, v) => (typeof v === 'bigint' ? v.toString() : v))}`)
  return (p as { value: bigint }).value
}
const bad = (s: string) => assert.equal(parseAddress(s).kind, 'error', s)

test('0xa1 · 0xA1 · 161 · 40 자리 0x00…a1 은 같은 값', () => {
  assert.equal(val('0xa1'), 161n)
  assert.equal(val('0xA1'), 161n)
  assert.equal(val('161'), 161n)
  assert.equal(val('0x' + 'a1'.padStart(40, '0')), 161n)
  assert.equal(val('  0Xa1 '), 161n)
})

test('20 바이트 주소 — 2^53 을 넘어도 그대로, 체크섬(대소문자 섞임)도 받는다', () => {
  const sender = '0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266'
  assert.equal(val(sender), BigInt('0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266'))
  assert.ok(val(sender) > BigInt(Number.MAX_SAFE_INTEGER))
  assert.equal(val('0xffffffffffffffffffffffffffffffffffffffff'), ADDRESS_LIMIT - 1n)
  assert.equal(val((ADDRESS_LIMIT - 1n).toString()), ADDRESS_LIMIT - 1n)
})

test('읽을 수 없는 값은 오류 — 0 으로 바꾸지 않는다', () => {
  for (const s of ['abc', '0x', '0xZZ', '-1', '1e3', '1_000', '0161', '0x 1', '1.5', '0b101',
    '0x' + '1'.padStart(41, '0'), ADDRESS_LIMIT.toString()])
    bad(s)
})

test('빈칸·공백 = 미입력, 옛 숫자 id 도 받는다', () => {
  assert.equal(parseAddress('').kind, 'empty')
  assert.equal(parseAddress('   ').kind, 'empty')
  assert.equal(parseAddress(undefined).kind, 'empty')
  assert.equal((parseAddress(161) as { value: bigint }).value, 161n)
})

test('예약 id this·100·101 은 받고 경고, 0 과 1 은 경고 없음(1 은 실제 주소 0x…01, I46), 글 this 는 그 주소', () => {
  for (const [s, name] of [['0xf104d9013875ebcd124b5eda47022de8b004b8c5', 'address(this)'], ['100', 'tx.origin'], ['0x65', 'msg.sender']]) {
    const p = parseAddress(s)
    assert.equal(p.kind, 'ok')
    assert.ok(p.kind === 'ok' && p.warning && p.warning.includes(name) && p.warning.includes('주소 상수'), s)
  }
  const z = parseAddress('0x0')
  assert.ok(z.kind === 'ok' && z.value === 0n && !z.warning)
  const one = parseAddress('0x1')
  assert.ok(one.kind === 'ok' && one.value === 1n && !one.warning)
  const self = parseAddress(' this ')
  assert.ok(self.kind === 'ok' && self.value === THIS_ADDRESS && !self.warning)
  assert.equal(valueToText({ t: 'address', id: 'this' }), `symbolicAddress ${THIS_ADDRESS}`)
})

test('엔진에 보내는 글 — 정수(십진), 빈칸은 보내지 않음, 잘못된 글은 그대로(engine_api 가 거부)', () => {
  assert.equal(valueToText({ t: 'address', id: '0xA1' }), 'symbolicAddress 161')
  assert.equal(valueToText({ t: 'address', id: '' }), '')
  assert.equal(valueToText({ t: 'address', id: 'abc' }), 'symbolicAddress abc')
  assert.deepEqual(emptyValue({ kind: 'StateVar', key: 'owner', label: 'owner', valueKind: 'address' } as never), { t: 'address', id: '' })
  const big = '0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266'
  assert.equal(valueToText({ t: 'address', id: big }), `symbolicAddress ${BigInt(big).toString()}`)
})

test('화면 표기 — 값·변수 이름·slotCells 안의 주소 id 를 16진수로, 예약 id 는 이름', () => {
  assert.equal(formatAddressId(161n), '0xa1')
  assert.equal(formatAddressId('101'), 'msg.sender(0x65)')
  assert.equal(addrText('address({161})'), 'address(0xa1)')
  assert.equal(addrText(`address({1, 101, ${THIS_ADDRESS}})`), 'address({0x1, msg.sender(0x65), this(0xf104d9013875ebcd124b5eda47022de8b004b8c5)})')
  assert.equal(addrText('address(⊤)'), 'address(⊤)')
  assert.equal(addrText('address(⊥)'), 'address(⊥)')
  assert.equal(addrText('grants[AddressSet({178})].amount'), 'grants[address(0xb2)].amount')
  assert.equal(addrText('userInfo[0][symbolicAddress 100].amount'), 'userInfo[0][address(tx.origin(0x64))].amount')
  assert.equal(addrText('[0,5]'), '[0,5]')
  assert.equal(addrText(undefined), undefined)
  const big = BigInt('0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266')
  assert.equal(addrText(`address({${big}})`), 'address(0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266)')
})

// (2026-12-16, LOG_impl I-155, ADDRESS_INPUT_DESIGN §7 — 사용자 결정 안 B) 엔진은 빈 msg.sender·tx.origin 을 ⊤ 로 두고,
// 화면이 두 칸에 0x65·0x64 를 미리 채운다. 화면에 보이는 값 = 엔진에 가는 값.
const SENDER = { kind: 'GlobalVar', key: 'msg.sender', label: 'msg.sender', valueKind: 'address' } as never
const ORIGIN = { kind: 'GlobalVar', key: 'tx.origin', label: 'tx.origin', valueKind: 'address' } as never
const OWNER = { kind: 'StateVar', key: 'owner', label: 'owner', valueKind: 'address' } as never
const shown = (slot: { key: string }, inputs: Record<string, RangeValue>) => inputs[slot.key] ?? emptyValue(slot as never)

test('미리 채우기 — 상수 하나(CALLER_PREFILL)가 표시값과 보내는 값을 정한다', () => {
  assert.deepEqual(CALLER_PREFILL, { 'msg.sender': '0x65', 'tx.origin': '0x64' })
  assert.equal(val(CALLER_PREFILL['msg.sender']), 101n)
  assert.equal(val(CALLER_PREFILL['tx.origin']), 100n)
  assert.equal(callerPrefill(SENDER), '0x65')
  assert.equal(callerPrefill(OWNER), undefined)
  // 같은 키라도 GlobalVar 주소 칸이 아니면 미리 채우지 않는다
  assert.equal(callerPrefill({ kind: 'StateVar', key: 'msg.sender', label: '', valueKind: 'address' } as never), undefined)
  assert.deepEqual(emptyValue(SENDER), { t: 'address', id: '0x65' })
  assert.deepEqual(emptyValue(ORIGIN), { t: 'address', id: '0x64' })
})

test('withCallerDefaults — 손대지 않음 → 미리 채운 값을 보냄, 지움 → 빈 글(⊤), 고침 → 친 값, 다른 칸은 그대로', () => {
  const slots = [SENDER, ORIGIN, OWNER]
  const cases: Record<string, RangeValue>[] = [
    {},
    { 'msg.sender': { t: 'address', id: '' } },
    { 'msg.sender': { t: 'address', id: '0xA1' }, 'tx.origin': { t: 'address', id: '' } },
    { owner: { t: 'address', id: '0x65' } },
  ]
  for (const inputs of cases) {
    const sent = withCallerDefaults(slots, inputs)
    for (const s of slots as { key: string }[]) {
      // 화면이 보이는 값과 보내는 값이 같다(owner 는 손대지 않으면 보내지 않고, 빈 값을 보인다)
      if (s.key === 'owner' && !('owner' in inputs)) assert.ok(!('owner' in sent))
      else assert.deepEqual(sent[s.key], shown(s, inputs), `${s.key} ${JSON.stringify(inputs)}`)
    }
    for (const k of Object.keys(inputs)) assert.deepEqual(sent[k], inputs[k]) // 사용자 입력은 그대로
  }
  const t0 = withCallerDefaults(slots, {})
  assert.equal(valueToText(t0['msg.sender']), 'symbolicAddress 101')
  assert.equal(valueToText(t0['tx.origin']), 'symbolicAddress 100')
  assert.equal(valueToText(withCallerDefaults(slots, cases[1])['msg.sender']), '') // 지운 칸 = 보내지 않음(⊤)
  const noCaller = { owner: { t: 'address', id: '0x1' } } as Record<string, RangeValue>
  assert.equal(withCallerDefaults([OWNER], noCaller), noCaller) // 호출자 칸이 없으면 같은 객체
})

test('경고 범위 — 호출자 칸에서 100·101 은 경고 없음, this 의 기본 주소는 경고, 다른 칸은 모두 경고(새 문구)', () => {
  for (const key of ['msg.sender', 'tx.origin']) {
    for (const s of ['0x65', '0x64', '101', '100']) {
      const p = parseAddress(s, key)
      assert.ok(p.kind === 'ok' && !p.warning, `${key} ${s}`)
    }
    const t = parseAddress('0xf104d9013875ebcd124b5eda47022de8b004b8c5', key)
    assert.ok(t.kind === 'ok' && t.warning && t.warning.includes('address(this)'), key)
  }
  const o = parseAddress('0x65', 'owner')
  assert.ok(o.kind === 'ok' && o.warning && o.warning.includes('msg.sender 칸에 미리 채우는 주소'))
  const g = parseAddress('0x64')
  assert.ok(g.kind === 'ok' && g.warning && g.warning.includes('tx.origin 칸에 미리 채우는 주소'))
})
