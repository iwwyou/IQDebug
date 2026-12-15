// (2026-12-15, LOG_impl I-146·I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 주소 입력 읽기와 화면 표기.
// 엔진의 주소 id 는 정수다 — 소스 주소 리터럴의 id 는 그 160 비트 값, 예약 id 는 0 address(0) · 1 address(this) ·
// 100 tx.origin 기본값 · 101 msg.sender 기본값(DECISIONS 26). 같은 읽기 규칙이 engine_api `_parse_address_id` 에 있다.
// 엔진 출력 글(`address({161})`, `AddressSet({161})`, `symbolicAddress 161`)은 바꾸지 않고 화면에서만 16진수로 바꿔 쓴다.

export const ADDRESS_LIMIT = 1n << 160n

export type AddressParse =
  | { kind: 'empty' }
  | { kind: 'ok'; value: bigint; warning?: string }
  | { kind: 'error'; message: string }

/** 예약 id → 이름. 0 은 뜻이 address(0) 그대로라 이름을 붙이지 않는다. */
export const RESERVED_ADDRESS: Record<string, string> = { '1': 'this', '100': 'tx.origin', '101': 'msg.sender' }
const RESERVED_LONG: Record<string, string> = {
  '1': 'address(this)',
  '100': 'tx.origin 기본값',
  '101': 'msg.sender 기본값',
}

const HEX = /^0[xX][0-9a-fA-F]{1,40}$/
const DEC = /^(0|[1-9][0-9]*)$/

/** 주소 칸의 글 → 값. 빈 글 = 미입력(⊤). 옛 숫자 id(number)도 받는다. */
export function parseAddress(raw: string | number | null | undefined): AddressParse {
  if (raw === null || raw === undefined) return { kind: 'empty' }
  if (typeof raw === 'number') {
    if (!Number.isSafeInteger(raw) || raw < 0) return { kind: 'error', message: `주소 id 가 정수가 아니다(${raw})` }
    raw = String(raw)
  }
  const t = raw.trim()
  if (t === '') return { kind: 'empty' }
  let value: bigint
  if (HEX.test(t)) value = BigInt(t.toLowerCase())
  else if (/^0[xX][0-9a-fA-F]{41,}$/.test(t)) return { kind: 'error', message: `주소는 160 비트(16진수 40 자리)다 — '${t}'` }
  else if (DEC.test(t)) value = BigInt(t)
  else
    return {
      kind: 'error',
      message: `주소로 읽을 수 없다 — '${t}' (0x 뒤 16진수 40 자리까지, 또는 앞자리 0 없는 십진수)`,
    }
  if (value >= ADDRESS_LIMIT) return { kind: 'error', message: `주소는 160 비트다 — '${t}' 는 2^160 이상` }
  const r = RESERVED_LONG[value.toString()]
  return r
    ? {
        kind: 'ok',
        value,
        warning:
          `0x${value.toString(16)} 은 엔진에서 ${r} 과 같은 주소로 본다. ` +
          `소스에 이 값의 주소 상수(0x…${value.toString(16).padStart(2, '0')})가 있어도 같은 주소다(DECISIONS 26).`,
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
 *  `address({161})` → `address(0xa1)`, `address({1, 101})` → `address({this(0x1), msg.sender(0x65)})`,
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
