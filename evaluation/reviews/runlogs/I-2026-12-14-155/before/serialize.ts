// 슬롯 + 값 → g4 캐논 어노테이션 텍스트.
// engine_api는 이 텍스트만 파싱해 lineRef(debug는 함수 body top)에 등록 — 코드 삽입/밀림 없음.
// Parser/Solidity.g4 의 debugInput / debugValue 규칙과 1:1.

import type { DebugSlot, RangeValue } from '../types/result'
import { parseAddress } from './address.ts'

export function valueToText(v: RangeValue): string {
  switch (v.t) {
    case 'interval':
      return `[${v.lo},${v.hi}]`
    case 'bool':
      return v.v // true | false | any
    case 'address': {
      // (2026-12-15, I-147) 빈 글 = 미입력(보내도 엔진이 건너뛴다). 읽을 수 없는 글도 여기서는 0 으로 바꾸지 않는다 —
      //   engine_api 가 같은 규칙으로 오류를 낸다. 정상 값은 정수(십진)로 보낸다(엔진 입력 글이 정수 id 길과 같다).
      const p = parseAddress(v.id)
      return p.kind === 'empty' ? '' : p.kind === 'ok' ? `symbolicAddress ${p.value.toString()}` : `symbolicAddress ${String(v.id).trim()}`
    }
    case 'location':
      return v.path // storage 파라미터 위치(엔진이 어노테이션이 아니라 진입 바인딩으로 쓴다)
    case 'enum':
      return v.v
    case 'bytes':
      return v.hex // 엔진이 슬롯 타입(bytesN)으로 정수 [n,n] 으로 바꾼다
    case 'none':
      return ''
  }
}

export function slotToAnnotation(slot: DebugSlot, value: RangeValue): string {
  const val = valueToText(value)
  if (!val) return ''
  switch (slot.kind) {
    case 'StateVar':
      return `// @StateVar ${slot.key} = ${val}`
    case 'Param':
      return `// @Param ${slot.key} = ${val}`
    case 'GlobalVar':
      return `// @GlobalVar ${slot.key} = ${val}`
    case 'IReturn':
      // slot.key 예: "token.balanceOf()" → 그대로 캐논 형태
      return `// @IReturn ${slot.key} = ${val}`
  }
}

// 기본값: 슬롯 타입별 빈 값
export function emptyValue(slot: DebugSlot): RangeValue {
  switch (slot.valueKind) {
    case 'interval':
      return { t: 'interval', lo: '', hi: '' }
    case 'bool':
      return { t: 'bool', v: 'any' }
    case 'address':
      return { t: 'address', id: '' } // (2026-12-15, I-147) 빈칸 = 미입력(⊤). 예전엔 id 0 = address(0) 으로 보였다
    case 'location':
      return { t: 'location', path: '' } // 비우면 별도 칸
    case 'enum':
      return { t: 'enum', v: '' } // 비우면 모름
    case 'bytes':
      // (2026-12-02, P1-3) bytesN(bits 있음)만 입력 형식이 있다. 동적 bytes·string 은 none
      return slot.bits ? { t: 'bytes', hex: '' } : { t: 'none' }
    default:
      return { t: 'none' }
  }
}
