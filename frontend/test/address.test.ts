// (2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 칸 읽기 규칙·엔진에 보내는 글·화면 표기.
// 실행: cd frontend; npm run test:nav   (test/*.test.ts 전부). 같은 규칙의 엔진 쪽 시험은 temp/test_address_input.py.

import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ADDRESS_LIMIT, addrText, formatAddressId, parseAddress } from '../src/debug/address.ts'
import { emptyValue, valueToText } from '../src/debug/serialize.ts'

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

test('예약 id 1·100·101 은 받고 경고, 0 은 경고 없음', () => {
  for (const [s, name] of [['0x1', 'address(this)'], ['100', 'tx.origin'], ['0x65', 'msg.sender']]) {
    const p = parseAddress(s)
    assert.equal(p.kind, 'ok')
    assert.ok(p.kind === 'ok' && p.warning && p.warning.includes(name) && p.warning.includes('주소 상수'), s)
  }
  const z = parseAddress('0x0')
  assert.ok(z.kind === 'ok' && z.value === 0n && !z.warning)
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
  assert.equal(addrText('address({1, 101})'), 'address({this(0x1), msg.sender(0x65)})')
  assert.equal(addrText('address(⊤)'), 'address(⊤)')
  assert.equal(addrText('address(⊥)'), 'address(⊥)')
  assert.equal(addrText('grants[AddressSet({178})].amount'), 'grants[address(0xb2)].amount')
  assert.equal(addrText('userInfo[0][symbolicAddress 100].amount'), 'userInfo[0][address(tx.origin(0x64))].amount')
  assert.equal(addrText('[0,5]'), '[0,5]')
  assert.equal(addrText(undefined), undefined)
  const big = BigInt('0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266')
  assert.equal(addrText(`address({${big}})`), 'address(0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266)')
})
