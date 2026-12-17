// (2026-12-15, LOG_impl I-146·I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 입력 읽기와 화면 표기.
// 엔진의 주소 id 는 정수다 — 소스 주소 리터럴의 id 는 그 160 비트 값, 예약 id 는 0 address(0) · THIS_ADDRESS address(this) ·
// 100 tx.origin · 101 msg.sender(DECISIONS 26). 같은 읽기 규칙이 engine_api `_parse_address_id` 에 있다.
// (2026-12-16, 사용자 결정 안 B, LOG_impl I-155, ADDRESS_INPUT_DESIGN §7) 엔진은 빈 msg.sender·tx.origin 을 ⊤ 로 두고,
// 화면이 두 칸에 101·100 을 미리 채운다(CALLER_PREFILL — 표시값과 보내는 값이 이 상수 하나에서 나온다).
// 엔진 출력 글(`address({161})`, `AddressSet({161})`, `symbolicAddress 161`)은 바꾸지 않고 화면에서만 16진수로 바꿔 쓴다.

export const ADDRESS_LIMIT = 1n << 160n

/** address(this) 의 기본 주소 — 엔진 Domain/AddressSet.py 의 THIS_ADDRESS 와 같아야 한다(KNOWN_ISSUES I46). 주소 칸에는 `this` 로 넣는다. */
export const THIS_ADDRESS = 0xf104d9013875ebcd124b5eda47022de8b004b8c5n

export type AddressParse =
  | { kind: 'empty' }
  | { kind: 'ok'; value: bigint; warning?: string }
  | { kind: 'error'; message: string }

/** 예약 id → 이름. 0 은 뜻이 address(0) 그대로라 이름을 붙이지 않는다. */
export const RESERVED_ADDRESS: Record<string, string> = { [THIS_ADDRESS.toString()]: 'this', '100': 'tx.origin', '101': 'msg.sender' }
const RESERVED_LONG: Record<string, string> = {
  [THIS_ADDRESS.toString()]: 'address(this)',
  '100': 'tx.origin 칸에 미리 채우는 주소',
  '101': 'msg.sender 칸에 미리 채우는 주소',
}

/** (2026-12-16, I-155) 호출자 칸에 미리 채우는 값 — 칸 키 → 주소 글. 손대지 않은 칸은 이 값을 보이고 그대로 보낸다
 *  (serialize `emptyValue`·`withCallerDefaults`). 지운 칸(`''`)은 빈칸 = 제약 없음(⊤). */
export const CALLER_PREFILL: Readonly<Record<string, string>> = Object.freeze({ 'msg.sender': '0x65', 'tx.origin': '0x64' })

/** 호출자 칸(msg.sender·tx.origin)에서는 100·101 경고를 띄우지 않는다 — 자기 칸의 미리 채운 값은 잡음이고,
 *  서로의 값(msg.sender = 0x64)은 "호출자 = 원 발신자" 를 뜻하는 흔한 값이다. this 의 기본 주소를 수로 넣으면 경고한다(ADDRESS_INPUT_DESIGN §7-3). */
const CALLER_QUIET = new Set(['100', '101'])

const HEX = /^0[xX][0-9a-fA-F]{1,40}$/
const DEC = /^(0|[1-9][0-9]*)$/

/** 주소 칸의 글 → 값. 빈 글 = 미입력(⊤). 옛 숫자 id(number)도 받는다. slotKey 는 경고 범위에만 쓴다(§7-3). */
export function parseAddress(raw: string | number | null | undefined, slotKey?: string): AddressParse {
  if (raw === null || raw === undefined) return { kind: 'empty' }
  if (typeof raw === 'number') {
    if (!Number.isSafeInteger(raw) || raw < 0) return { kind: 'error', message: `주소 id 가 정수가 아니다(${raw})` }
    raw = String(raw)
  }
  const t = raw.trim()
  if (t === '') return { kind: 'empty' }
  if (t === 'this') return { kind: 'ok', value: THIS_ADDRESS }
  let value: bigint
  if (HEX.test(t)) value = BigInt(t.toLowerCase())
  else if (/^0[xX][0-9a-fA-F]{41,}$/.test(t)) return { kind: 'error', message: `주소는 160 비트(16진수 40 자리)다 — '${t}'` }
  else if (DEC.test(t)) value = BigInt(t)
  else
    return {
      kind: 'error',
      message: `주소로 읽을 수 없다 — '${t}' (0x 뒤 16진수 40 자리까지, 앞자리 0 없는 십진수, 또는 this)`,
    }
  if (value >= ADDRESS_LIMIT) return { kind: 'error', message: `주소는 160 비트다 — '${t}' 는 2^160 이상` }
  const r =
    slotKey !== undefined && slotKey in CALLER_PREFILL && CALLER_QUIET.has(value.toString())
      ? undefined
      : RESERVED_LONG[value.toString()]
  return r
    ? {
        kind: 'ok',
        value,
        warning:
          `0x${value.toString(16)} 은 엔진에서 ${r} 과 같은 주소로 본다. ` +
          `소스에 이 값의 주소 상수(0x…${value.toString(16).padStart(2, '0').slice(-8)})가 있어도 같은 주소다(DECISIONS 26).`,
      }
    : { kind: 'ok', value }
}

/** 주소 id 하나의 화면 표기: 16진수, 예약 id 는 이름을 붙인다(`msg.sender(0x65)`). */
export function formatAddressId(id: bigint | string): string {
  const n = typeof id === 'bigint' ? id : BigInt(id)
  const hex = '0x' + n.toString(16)
  const name = RESERVED_ADDRESS[n.toString()]
  return name ? `${name}(${hex})` : hex
}

function formatIdList(list: string): string {
  const ids = list.split(',').map((s) => s.trim()).filter((s) => s !== '')
  if (ids.length === 0 || !ids.every((s) => DEC.test(s))) return `{${list}}`
  const f = ids.map(formatAddressId)
  return f.length === 1 ? f[0] : `{${f.join(', ')}}`
}

/** 엔진이 준 표시 글(변수 값·변수 이름·slotCells) 안의 주소 id 를 화면 표기로 바꾼다.
 *  `address({161})` → `address(0xa1)`, 여럿이면 `address({msg.sender(0x65), this(0xf104…)})`,
 *  `grants[AddressSet({178})].amount` → `grants[address(0xb2)].amount`, `symbolicAddress 161` → `address(0xa1)`.
 *  ⊤·⊥ 는 그대로 둔다. */
export function addrText(s: string): string
export function addrText(s: string | undefined): string | undefined
export function addrText(s: string | undefined): string | undefined {
  if (s === undefined || s === null) return s
  return s
    .replace(/(?:AddressSet|address)\(\{([0-9,\s]+)\}\)/g, (_m, list: string) => `address(${formatIdList(list)})`)
    .replace(/symbolicAddress\s+([0-9]+)\b/g, (_m, n: string) => `address(${formatAddressId(n)})`)
}
