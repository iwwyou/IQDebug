import { useState } from 'react'
import { useStore, keyOf } from '../state/store'
import type { AnalysisResult, DebugKind, DebugSlot, RangeValue } from '../types/result'
import { callerPrefill, emptyValue, slotToAnnotation } from './serialize'
import { addrText, parseAddress } from './address'
import { differentSelector, indexesOf, matchesTemplate, parseLabel, suggestKeys, withIndexes } from './slotTemplate'

/** (2026-11-27) 블록 안 템플릿이 이 수 이상이면 처음엔 접고, 펼쳐도 앞의 이만큼만(+ 입력·오류 있는 것) 보인다 */
const COLLAPSE_AT = 8

// ★ 슬롯-주도: 분석이 슬롯(상태변수/파라미터/글로벌/IReturn)을 주고, 사용자는 값만 채움.
//   StateVar=상태변수 선언 시, Param=함수 파라미터, GlobalVar=static 화이트리스트,
//   IReturn=인터페이스 호출 statement 등장 시 자동 생성. (전부 함수-스코프)
export default function DebugInputPanel({ result }: { result: AnalysisResult }) {
  const activeContract = useStore((s) => s.activeContract)
  const activeFunction = useStore((s) => s.activeFunction)
  const debugInputs = useStore((s) => s.debugInputs)
  const setDebugValue = useStore((s) => s.setDebugValue)
  const removeDebugValue = useStore((s) => s.removeDebugValue)
  const renameDebugKey = useStore((s) => s.renameDebugKey)
  const applyDebug = useStore((s) => s.applyDebug)
  const analyzing = useStore((s) => s.analyzing)

  const valueErrors = useStore((s) => s.valueErrors)

  const apply = () => applyDebug(activeFunction)

  const fkey = keyOf(activeContract, activeFunction)
  const values = debugInputs[fkey] ?? {}

  const groups: DebugKind[] = ['StateVar', 'Param', 'GlobalVar', 'IReturn']
  const bySlot = (k: DebugKind) => result.debugSlots.filter((s) => s.kind === k)

  const valueOf = (slot: DebugSlot): RangeValue => values[slot.key] ?? emptyValue(slot)

  // (2026-10-23) 구체 인덱스로 지정한 입력 — 슬롯 키가 아닌 입력 키를 템플릿 슬롯 아래에 둔다
  const slotKeys = new Set(result.debugSlots.map((s) => s.key))
  const extraKeys = Object.keys(values).filter((k) => !slotKeys.has(k))
  const specOf = (slot: DebugSlot) => extraKeys.filter((k) => matchesTemplate(k, slot))
  const arraySlots = result.debugSlots.filter(isArrayBlockSlot)
  const orphans = extraKeys.filter(
    (k) => !result.debugSlots.some((s) => matchesTemplate(k, s)) && !arraySlots.some((s) => arrayElementOf(k, s) !== null),
  )
  const addSpecialized = (slot: DebugSlot) => {
    // (2026-12-10, DECISIONS 27-18) 엔진이 준 형식 정보(loopIndex·entryKey)가 있으면 그 후보 중 아직 없는 첫 키 — 반복 머리대로
    //   `levels[1].start`, `levels[2].start` … 또는 진입 시점 동등 키. 값은 비워 둔다(none = 미입력) — 값은 사용자가 정한다.
    const sug = suggestKeys(slot, 64).keys.find((k) => !(k in values) && !slotKeys.has(k))
    if (sug !== undefined) {
      setDebugValue(activeFunction, sug, { t: 'none' })
      return
    }
    // 그 밖: 인덱스 자리를 0, 1, … 로 채운 새 키 (이미 있으면 다음 번호).
    for (let n = 0; ; n++) {
      const k = withIndexes(slot.key, indexesOf(slot.key).map(() => String(n)))
      if (!(k in values) && !slotKeys.has(k)) {
        setDebugValue(activeFunction, k, { t: 'none' })
        return
      }
    }
  }

  const addAllSuggested = (slot: DebugSlot) => {
    // 반복 끝 값이 리터럴일 때 — 반복이 닿는 키 전부(최대 8)를 한 번에
    for (const k of suggestKeys(slot).keys) if (!(k in values) && !slotKeys.has(k)) setDebugValue(activeFunction, k, { t: 'none' })
  }

  return (
    <div
      style={{ marginTop: 14 }}
      onKeyDown={(e) => {
        // 어느 입력 필드에서든 Enter → 전체 값 한 번에 적용(run).
        if (e.key === 'Enter') {
          e.preventDefault()
          apply()
        }
      }}
    >
      <div className="panel-title">Debug Input (슬롯 자동 · 값만 입력)</div>

      {result.appliedInputs === 0 && valueErrors.length === 0 && (
        <div className="cell-note" role="status">입력 없이 실행했다 — 모든 진입 값을 ⊤(모름)로 두었다.</div>
      )}

      {valueErrors.length > 0 && (
        <div className="value-errors">
          {valueErrors.map((e, i) => (
            <div key={i} className="value-error">⚠ {e.message}</div>
          ))}
        </div>
      )}

      {groups.map((g) => {
        const slots = bySlot(g)
        if (slots.length === 0) return null
        // (2026-11-27) 같은 컨테이너(첫 index 가 고르는 mapping·배열)의 슬롯은 한 블록으로 묶는다(ROADMAP 결정 3·4·12)
        // (2026-12-11, LOG_impl I-25) 동적 배열(과 원소 입력 정보가 있는 배열 칸)은 배열 블록 하나 — + 로 원소를 넣고 길이 = 넣은 원소 수
        const arrays = slots.filter(isArrayBlockSlot)
        const plain = slots.filter((s) => !s.container && !isArrayBlockSlot(s))
        const blocks = new Map<string, DebugSlot[]>()
        for (const s of slots)
          if (s.container && !isArrayBlockSlot(s)) blocks.set(s.container, [...(blocks.get(s.container) ?? []), s])
        const rows = plain.map((slot) => (
          <div key={slot.key}>
            <SlotRow
              slot={slot}
              value={valueOf(slot)}
              onChange={(v) => setDebugValue(activeFunction, slot.key, v)}
              onSpecialize={slot.specializable ? () => addSpecialized(slot) : undefined}
              onAddAll={slot.specializable ? () => addAllSuggested(slot) : undefined}
            />
            {specOf(slot).map((k) => (
              <SpecializedRow
                key={k}
                slot={slot}
                entryKey={k}
                value={values[k]}
                onChange={(v) => setDebugValue(activeFunction, k, v)}
                onRename={(to) => renameDebugKey(activeFunction, k, to)}
                onRemove={() => removeDebugValue(activeFunction, k)}
              />
            ))}
          </div>
        ))
        for (const a of arrays) {
          rows.push(
            <ArrayBlock
              key={`arr:${a.key}`}
              slot={a}
              values={values}
              errors={valueErrors.map((e) => e.message)}
              onChange={(k, v) => setDebugValue(activeFunction, k, v)}
              onRemove={(k) => removeDebugValue(activeFunction, k)}
            />,
          )
        }
        for (const [c, bs] of blocks) {
          rows.push(
            <ContainerBlock
              key={`blk:${c}`}
              container={c}
              slots={bs}
              values={values}
              extraKeys={extraKeys}
              slotCells={result.slotCells ?? {}}
              errors={valueErrors.map((e) => e.message)}
              onChange={(k, v) => setDebugValue(activeFunction, k, v)}
              onRename={(k, to) => renameDebugKey(activeFunction, k, to)}
              onRemove={(k) => removeDebugValue(activeFunction, k)}
              onSpecialize={addSpecialized}
              onAddAll={addAllSuggested}
            />,
          )
        }
        // 전역(block/msg/tx)은 자주 안 건드리므로 접이식(기본 접힘) — State/Locals 전역 fold 와 일관.
        if (g === 'GlobalVar') {
          return (
            <details key={g} className="globals dbg-globals">
              <summary>@GlobalVar (block/msg/tx) · {slots.length}</summary>
              {rows}
            </details>
          )
        }
        return (
          <div key={g} className="dbg-group">
            <div className="dbg-group-title">@{g}</div>
            {rows}
          </div>
        )
      })}

      {orphans.length > 0 && (
        <div className="dbg-group">
          <div className="dbg-group-title">슬롯이 아닌 입력 (적용 시 오류)</div>
          {orphans.map((k) => (
            <div key={k} className="input-row">
              <span className="var bad" title={k}>{k}</span>
              <button className="spec-btn" onClick={() => removeDebugValue(activeFunction, k)}>×</button>
            </div>
          ))}
        </div>
      )}

      <button className="apply-btn" onClick={apply} disabled={analyzing}>
        {analyzing ? '적용 중…' : '▶ 적용 (Enter)'}
      </button>

      {analyzing && (
        <div className="analyzing-bar" role="status" aria-live="polite">
          <div className="analyzing-track">
            <div className="analyzing-fill" />
          </div>
          <span className="analyzing-label">백엔드 분석 중…</span>
        </div>
      )}

      <div style={{ fontSize: 11, color: '#666', marginTop: 6 }}>
        값 타입은 슬롯이 결정 (numeric→interval, bool→bool, address→symbolicAddress).
        interval 은 <b>한쪽을 비우면 무제약</b>(예: <code>[5, ]</code> = ≥5, <code>[ , 10]</code> = ≤10).
        <br />인덱스가 있는 경로는 <b>+ 원소</b>로 특정 원소(예: <code>pegObservations[0]</code>)에 값을 줄 수 있다.
        인덱스가 함수 지역변수(루프 <code>i</code> 등)인 경로는 진입 시점 값이 없으므로 원소를 지정해야만 입력된다.
        반복 변수면 <b>+ 원소</b>가 반복 머리(<code>i = 1 … i &lt;= 4</code>)대로 다음 키를 만들고, 진입 시점 키로 바꿔 쓸 수 있는
        경로는 그 키를 먼저 제안한다(값은 직접 넣는다).
        <br />mapping 은 <b>변수 방식</b>(코드의 <code>m[x]</code> 그대로 — 진입 시점 <code>x</code> 가 고르는 칸)과
        <b>값 방식</b>(칸을 구체값으로 추가) 중 하나로 입력한다. 동적 배열은 원소 목록이고 길이는 입력한 원소 수다.
        <br />storage 파라미터는 가리킬 곳을 고른다. 비우면 상태변수와 겹치지 않는 별도 칸이다.
        <br />값 입력 후 <b>적용</b>을 눌러야 실행됩니다. breakpoint 있으면 그 지점까지, 없으면 함수 끝(EXIT)에서 정지.
      </div>
    </div>
  )
}

function SlotRow({
  slot,
  value,
  onChange,
  onSpecialize,
  onAddAll,
}: {
  slot: DebugSlot
  value: RangeValue
  onChange: (v: RangeValue) => void
  onSpecialize?: () => void
  onAddAll?: () => void
}) {
  return (
    <div>
      <div className="input-row">
        <span className="var" title={slot.label}>
          {slot.label}
        </span>
        {slot.requiresIndex ? (
          <span className="needs-index" title="인덱스가 함수 지역변수라 진입 시점 값이 없다">원소 지정 필요</span>
        ) : (
          <ValueInput slot={slot} value={value} onChange={onChange} />
        )}
        {slot.opaque && <span className="badge opaque">opaque</span>}
        {slot.ireturnSites && slot.ireturnSites > 1 && (
          <span className="badge opaque" title="이 입력은 키에 맞는 호출 모두의 반환값 범위다">
            호출 {slot.ireturnSites}곳
          </span>
        )}
        {onSpecialize && (
          <button className="spec-btn" title="특정 원소(구체 인덱스)에 값 지정" onClick={onSpecialize}>
            + 원소
          </button>
        )}
        {onAddAll && <AddAllButton slot={slot} onAddAll={onAddAll} />}
      </div>
      <SuggestNote slot={slot} />
    </div>
  )
}

/** (2026-12-10, DECISIONS 27-18) 엔진이 구문으로 읽은 키 형식 — 반복 머리·진입 시점 동등 키. (+) 가 이 후보로 칸을 만든다. */
function SuggestNote({ slot }: { slot: DebugSlot }) {
  const { note } = suggestKeys(slot)
  if (!note) return null
  return (
    <div className="cell-note" title="(+) 를 누르면 이 형식대로 다음 칸 키를 만든다 — 값은 직접 넣는다">
      {note}
    </div>
  )
}

/** 반복 끝 값이 정수 리터럴이면 반복이 닿는 칸 전부(최대 8)를 한 번에 추가한다. */
function AddAllButton({ slot, onAddAll }: { slot: DebugSlot; onAddAll: () => void }) {
  const { keys, complete } = suggestKeys(slot)
  if (!slot.loopIndex?.length || !complete || keys.length < 2) return null
  return (
    <button className="spec-btn" title={keys.join(', ')} onClick={onAddAll}>
      + 반복 칸 {keys.length}개
    </button>
  )
}

/** 구체 인덱스 입력 행 — 경로의 인덱스 자리만 편집(나머지는 템플릿 고정). */
function SpecializedRow({
  slot,
  entryKey,
  value,
  onChange,
  onRename,
  onRemove,
}: {
  slot: DebugSlot
  entryKey: string
  value: RangeValue
  onChange: (v: RangeValue) => void
  onRename: (to: string) => void
  onRemove: () => void
}) {
  const idx = indexesOf(entryKey)
  const tmpl = indexesOf(slot.key)
  const other = differentSelector(entryKey, slot)
  return (
    <div>
    <div className="input-row spec-row">
      <span className="spec-key" title={entryKey}>
        <span className="badge custom">custom</span>
        {idx.map((x, n) => (
          <input
            key={n}
            className="num idx"
            defaultValue={x}
            title={`인덱스 ${n + 1} (소스: ${tmpl[n]})`}
            onBlur={(e) => {
              const next = idx.slice()
              next[n] = e.target.value.trim() || tmpl[n]
              onRename(withIndexes(slot.key, next))
            }}
          />
        ))}
      </span>
      <ValueInput slot={slot} value={value} onChange={onChange} />
      <button className="spec-btn" title="이 원소 입력 제거" onClick={onRemove}>
        ×
      </button>
    </div>
    {other && (
      <div className="spec-note">
        선택한 인덱스는 원본 코드의 인덱스와 다릅니다. 이 입력은 지정한 진입 저장 위치에 적용되며, 실제 코드의 접근 위치와
        항상 같다는 뜻은 아닙니다.
      </div>
    )}
    </div>
  )
}

function ValueInput({
  slot,
  value,
  onChange,
}: {
  slot: DebugSlot
  value: RangeValue
  onChange: (v: RangeValue) => void
}) {
  if (slot.valueKind === 'interval') {
    const v = value.t === 'interval' ? value : { t: 'interval' as const, lo: '', hi: '' }
    return (
      <span className="interval-in">
        [
        <input
          className="num"
          value={v.lo}
          placeholder="lo"
          onChange={(e) => onChange({ t: 'interval', lo: e.target.value, hi: v.hi })}
        />
        ,
        <input
          className="num"
          value={v.hi}
          placeholder="hi"
          onChange={(e) => onChange({ t: 'interval', lo: v.lo, hi: e.target.value })}
        />
        ]
      </span>
    )
  }
  if (slot.valueKind === 'bool') {
    const v = value.t === 'bool' ? value.v : 'any'
    return (
      <select value={v} onChange={(e) => onChange({ t: 'bool', v: e.target.value as 'true' | 'false' | 'any' })}>
        <option value="true">true</option>
        <option value="false">false</option>
        <option value="any">any</option>
      </select>
    )
  }
  if (slot.valueKind === 'address') {
    // (2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 친 글 그대로 들고 보인다. 0x 16진수(40 자리까지)·십진수.
    //   빈칸·지운 칸 = 미입력(⊤). 읽을 수 없는 글은 0 으로 바꾸지 않고 오류로 보인다(engine_api 도 같은 규칙으로 거부).
    //   (2026-12-16, I-155 안 B, ADDRESS_INPUT_DESIGN §7) msg.sender·tx.origin 도 빈칸 = ⊤ 다. 두 칸은 미리 채운 0x65·0x64 로 시작하고
    //   (serialize emptyValue — 손대지 않으면 그 값을 보낸다), 지우면 ⊤. 두 칸에서는 100·101 경고를 띄우지 않는다(§7-3).
    const raw = value.t === 'address' ? (value.id === undefined || value.id === null ? '' : String(value.id)) : ''
    const p = parseAddress(raw, slot.kind === 'GlobalVar' ? slot.key : undefined)
    const prefill = callerPrefill(slot)
    const hint = '모름(⊤)'
    return (
      <span className="interval-in">
        <input
          className={'num addr' + (p.kind === 'error' ? ' bad' : '')}
          value={raw}
          placeholder={hint}
          title={
            prefill
              ? `처음엔 기본 호출자 주소 ${prefill} 를 채워 둔다(손대지 않으면 이 값으로 실행). 지우면 모름(⊤) — 어떤 주소든 될 수 있다`
              : '0x 16진수(40 자리까지) 또는 십진수 — 비우면 모름(⊤)'
          }
          spellCheck={false}
          onChange={(e) => onChange({ t: 'address', id: e.target.value })}
        />
        {p.kind === 'error' && <span className="value-error">⚠ {p.message}</span>}
        {p.kind === 'ok' && p.warning && <span className="cell-note">⚠ {p.warning}</span>}
      </span>
    )
  }
  if (slot.valueKind === 'location') {
    return <LocationInput slot={slot} value={value} onChange={onChange} />
  }
  if (slot.valueKind === 'enum') {
    // (2026-11-27) 멤버 하나를 고른다. 비우면 모름(모든 멤버)
    const v = value.t === 'enum' ? value.v : ''
    const members = slot.enumMembers ?? []
    return members.length > 0 ? (
      <select value={v} onChange={(e) => onChange({ t: 'enum', v: e.target.value })}>
        <option value="">(모름)</option>
        {members.map((m) => (
          <option key={m} value={m}>
            {m}
          </option>
        ))}
      </select>
    ) : (
      <input
        className="num"
        value={v}
        placeholder="멤버 이름"
        onChange={(e) => onChange({ t: 'enum', v: e.target.value })}
      />
    )
  }
  // array/bytes/enum 은 advanced (후순위)
  return <span style={{ color: '#666', fontSize: 11 }}>({slot.valueKind} — advanced)</span>
}

/** (2026-11-27) 리터럴 index 만 쓴 슬롯(`xs[1]`)은 이미 구체 칸 — 방식과 무관하게 바로 입력한다 (엔진과 같은 판정) */
const TYPE_WORD = /^(address|payable|bool|string|bytes\d*|u?int\d*)$/
const literalSlot = (s: DebugSlot) =>
  indexesOf(s.key).every((x) => (x.match(/(?<![\w$])[A-Za-z_$][\w$]*/g) ?? []).every((n) => TYPE_WORD.test(n)))

/** 키의 첫 index 를 숫자로 (배열 길이 계산용). 아니면 null. */
function firstIndex(k: string): number | null {
  const x = indexesOf(k)[0]
  const n = x !== undefined && /^\d+$/.test(x.trim()) ? Number(x) : NaN
  return Number.isInteger(n) ? n : null
}

type ArraySchema = NonNullable<DebugSlot['arrayElements']>

/** (2026-12-11, LOG_impl I-25·I-27) 원소 입력 형식이 있는 배열 칸 — 배열 블록으로 그린다. */
function isArrayBlockSlot(s: DebugSlot): boolean {
  const ae = s.arrayElements
  return (
    s.valueKind === 'array' &&
    !s.requiresIndex &&
    !!ae &&
    ((ae.leaves?.length ?? 0) > 0 || Object.keys(ae.subArrays ?? {}).length > 0)
  )
}

function escapeRe(x: string): string {
  return x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/** 키 k 가 배열 base(형식 ae)의 입력이면 그 원소 index(빈 배열 `base.length` 면 -1), 아니면 null.
 *  원소 안 배열의 입력(`nested[0][1]`, `ps[2].arr.length`)도 그 원소의 것이다. */
function arrayIndexOf(k: string, base: string, ae: ArraySchema): number | null {
  if (k === `${base}.length`) return ae.dynamic ? -1 : null
  const m = k.match(new RegExp(`^${escapeRe(base)}\\[(\\d+)\\](.*)$`))
  if (!m) return null
  const rest = m[2]
  if (ae.leaves.includes(rest)) return Number(m[1])
  for (const [suf, sub] of Object.entries(ae.subArrays ?? {})) {
    if (rest.startsWith(suf) && arrayIndexOf(k, `${base}[${m[1]}]${suf}`, sub) !== null) return Number(m[1])
  }
  return null
}

function arrayElementOf(k: string, s: DebugSlot): number | null {
  return s.arrayElements ? arrayIndexOf(k, s.key, s.arrayElements) : null
}

/** (2026-12-11, LOG_impl I-25·I-27) 배열 칸 블록 — 원소 목록(DECISIONS A-29·A-30). */
function ArrayBlock({
  slot,
  values,
  errors,
  onChange,
  onRemove,
}: {
  slot: DebugSlot
  values: Record<string, RangeValue>
  errors: string[]
  onChange: (k: string, v: RangeValue) => void
  onRemove: (k: string) => void
}) {
  const blockErr = errors.find((m) => m.startsWith(`${slot.key}:`) || m.startsWith(`${slot.key}[`))
  return (
    <details className={`dbg-block${blockErr ? ' has-error' : ''}`} open>
      <summary>
        <span className="blk-name">{slot.key}</span>
        <span className="badge kind">{slot.arrayElements!.dynamic ? '동적 배열' : '정적 배열'}</span>
      </summary>
      {blockErr && <div className="value-error">⚠ {blockErr}</div>}
      <ArrayEditor base={slot.key} ae={slot.arrayElements!} slot={slot} values={values} onChange={onChange} onRemove={onRemove} />
    </details>
  )
}

/** 배열 하나의 원소 목록 편집 — 동적 배열: + 로 원소 추가, 길이 = 넣은 가장 큰 index + 1, 아무것도 안 넣으면 미설정(길이 ⊤),
 *  "빈 배열" 은 `.length = 0`. 정적 배열: 선언 길이 안에서. 원소마다 값 칸(struct 면 멤버마다)과 원소 안 배열(다시 이 편집기). */
function ArrayEditor({
  base,
  ae,
  slot,
  values,
  onChange,
  onRemove,
}: {
  base: string
  ae: ArraySchema
  slot: DebugSlot
  values: Record<string, RangeValue>
  onChange: (k: string, v: RangeValue) => void
  onRemove: (k: string) => void
}) {
  const lenKey = `${base}.length`
  const entered = (k: string) => values[k] !== undefined && values[k].t !== 'none'
  const rows = new Map<number, string[]>()
  for (const k of Object.keys(values)) {
    const i = arrayIndexOf(k, base, ae)
    if (i !== null && i >= 0) rows.set(i, [...(rows.get(i) ?? []), k])
  }
  const idxs = [...rows.keys()].sort((a, b) => a - b)
  const filled = idxs.filter((i) => (rows.get(i) ?? []).some(entered))
  const lv = values[lenKey]
  const empty = ae.dynamic && lv !== undefined && lv.t === 'interval' && lv.lo === '0' && lv.hi === '0'
  const length = ae.dynamic ? (filled.length ? filled[filled.length - 1] + 1 : empty ? 0 : null) : ae.length
  const subs = Object.entries(ae.subArrays ?? {})
  const leafSlot = (k: string, leaf: string): DebugSlot => {
    const lk = ae.leafKinds?.[leaf]
    return {
      ...slot,
      key: k,
      label: k,
      valueKind: lk?.valueKind ?? 'interval',
      signed: lk?.signed ?? null,
      bits: lk?.bits ?? null,
      enumMembers: lk?.enumMembers ?? null,
      opaque: false,
      arrayElements: null,
      specializable: false,
      requiresIndex: false,
    }
  }
  // 원소 하나를 자리만 만든다(값은 비움 = 미입력). 값 칸이 없는 원소(배열의 배열)는 안쪽 첫 원소 자리를 만든다
  const place = (b: string, s: ArraySchema, n: number) => {
    for (const leaf of s.leaves) {
      const k = `${b}[${n}]${leaf}`
      if (!(k in values)) onChange(k, { t: 'none' })
    }
    if (s.leaves.length === 0) for (const [suf, sub] of Object.entries(s.subArrays ?? {})) place(`${b}[${n}]${suf}`, sub, 0)
  }
  const add = () => {
    let n = idxs.length ? idxs[idxs.length - 1] + 1 : 0
    if (!ae.dynamic) {
      n = 0
      while (rows.has(n)) n++
      if (ae.length !== null && n >= ae.length) return
    }
    if (empty) onRemove(lenKey)
    place(base, ae, n)
  }
  return (
    <div className="arr-editor">
      <div className="input-row">
        <span className="blk-len" title={ae.dynamic ? '진입 길이 = 입력한 원소 수 (가장 큰 index + 1)' : '선언 길이'}>
          {base}.length = {length === null ? '⊤ (미설정)' : length}
        </span>
      </div>
      {ae.dynamic && ae.minLength !== undefined && ae.minLength > 0 && (
        <div className="cell-note">
          함수가 리터럴 index 로 원소 {ae.minLength - 1} 에 접근한다 — 원소를 {ae.minLength} 개 이상 넣어야 그 접근이 범위 안이다.
        </div>
      )}
      {idxs.map((i) => (
        <div key={i} className="arr-elem">
          <div className="input-row spec-row">
            <span className="spec-key">[{i}]</span>
            {ae.leaves.map((leaf) => {
              const k = `${base}[${i}]${leaf}`
              return (
                <span key={leaf} className="leaf-in" title={k}>
                  {leaf && <span className="var">{leaf}</span>}
                  <ValueInput slot={leafSlot(k, leaf)} value={values[k] ?? { t: 'none' }} onChange={(v) => onChange(k, v)} />
                </span>
              )
            })}
            <button className="spec-btn" title="이 원소 입력 제거" onClick={() => (rows.get(i) ?? []).forEach(onRemove)}>
              ×
            </button>
          </div>
          {subs.map(([suf, sub]) => (
            <div key={suf} className="arr-sub" style={{ marginLeft: 18 }}>
              <ArrayEditor
                base={`${base}[${i}]${suf}`}
                ae={sub}
                slot={slot}
                values={values}
                onChange={onChange}
                onRemove={onRemove}
              />
            </div>
          ))}
        </div>
      ))}
      <button className="spec-btn add-elem" onClick={add} disabled={!ae.dynamic && ae.length !== null && idxs.length >= ae.length}>
        + 원소 추가
      </button>
      {ae.dynamic && idxs.length === 0 && (
        <button
          className="spec-btn"
          title="길이 0 으로 둔다(미설정 = 길이 ⊤ 와 다르다)"
          onClick={() => (empty ? onRemove(lenKey) : onChange(lenKey, { t: 'interval', lo: '0', hi: '0' }))}
        >
          {empty ? '빈 배열 취소' : '빈 배열'}
        </button>
      )}
    </div>
  )
}

/** (2026-11-27) 한 컨테이너(mapping·배열)의 슬롯 블록. */
function ContainerBlock({
  container,
  slots,
  values,
  extraKeys,
  slotCells,
  errors,
  onChange,
  onRename,
  onRemove,
  onSpecialize,
  onAddAll,
}: {
  container: string
  slots: DebugSlot[]
  values: Record<string, RangeValue>
  extraKeys: string[]
  slotCells: Record<string, string>
  errors: string[]
  onChange: (k: string, v: RangeValue) => void
  onRename: (k: string, to: string) => void
  onRemove: (k: string) => void
  onSpecialize: (slot: DebugSlot) => void
  onAddAll: (slot: DebugSlot) => void
}) {
  const kind = slots[0].containerKind
  const isMap = kind === 'mapping'
  const entered = (k: string) => values[k] !== undefined && values[k].t !== 'none'
  const specOf = (s: DebugSlot) => extraKeys.filter((k) => matchesTemplate(k, s))
  const valueEntries = slots.flatMap(specOf)
  const varEntries = slots.filter((s) => !literalSlot(s) && entered(s.key)).map((s) => s.key)
  const canVar = isMap && slots.some((s) => s.varMode)
  const [modePick, setMode] = useState<'var' | 'value' | null>(null)
  const [more, setMore] = useState(false)
  // 입력이 있으면 그 방식, 없으면 사용자가 고른 방식, 그것도 없으면 가능할 때 변수 방식
  const mode: 'var' | 'value' =
    varEntries.length > 0 ? 'var' : valueEntries.length > 0 ? 'value' : (modePick ?? (canVar ? 'var' : 'value'))
  const errOf = (k: string) => errors.find((m) => m.startsWith(`${k}:`))
  const blockErr = errors.find((m) => m.startsWith(`${container}:`))
  const why = slots.find((s) => s.varModeReason)?.varModeReason

  // 동적 배열 길이 = 입력한 가장 큰 첫 index + 1 (엔진 finalize_entry_arrays 와 같은 규칙)
  let length: number | null = null
  if (kind === 'array') {
    length = 0
    const keys = [...valueEntries, ...slots.filter((s) => literalSlot(s) && entered(s.key)).map((s) => s.key)]
    for (const k of keys) {
      const i = firstIndex(k)
      if (i !== null && entered(k)) length = Math.max(length, i + 1)
    }
  } else if (kind === 'static-array') length = slots[0].containerLength ?? null

  const important = (s: DebugSlot) => entered(s.key) || specOf(s).length > 0 || !!errOf(s.key)
  const shown = more || slots.length <= COLLAPSE_AT ? slots : slots.filter((s, i) => i < COLLAPSE_AT || important(s))
  const hidden = slots.length - shown.length
  const startOpen = slots.length < COLLAPSE_AT || slots.some(important) || !!blockErr

  const addElement = () => {
    // 다음 원소 = index `length` — 첫 템플릿의 첫 index 자리에 놓는다
    const s = slots[0]
    const k = withIndexes(s.key, indexesOf(s.key).map((x, n) => (n === 0 ? String(length ?? 0) : x)))
    if (!(k in values)) onChange(k, { t: 'none' })
    else onSpecialize(s)
  }

  return (
    <details className={`dbg-block${blockErr ? ' has-error' : ''}`} open={startOpen}>
      <summary>
        <span className="blk-name">{container}</span>
        <span className="badge kind">{isMap ? 'mapping' : kind === 'array' ? '동적 배열' : '정적 배열'}</span>
        {length !== null && (
          <span className="blk-len" title={kind === 'array' ? '진입 길이 = 입력한 원소 수 (가장 큰 index + 1)' : '선언 길이'}>
            length = {length}
          </span>
        )}
        <span className="blk-count">
          {slots.length}칸{valueEntries.length > 0 ? ` · 입력 ${valueEntries.length}` : ''}
        </span>
      </summary>
      {blockErr && <div className="value-error">⚠ {blockErr.slice(container.length + 1).trim()}</div>}
      {isMap && (
        <div className="mode-toggle" role="radiogroup" aria-label={`${container} 입력 방식`}>
          <button
            className={mode === 'var' ? 'on' : ''}
            disabled={!canVar || valueEntries.length > 0}
            title={
              !canVar
                ? (why ?? '변수 방식을 쓸 수 없다')
                : valueEntries.length > 0
                  ? '값 방식 입력을 먼저 지운다'
                  : '코드의 index 식 그대로 — 진입 시점 값이 고르는 칸'
            }
            onClick={() => setMode('var')}
          >
            변수 방식
          </button>
          <button
            className={mode === 'value' ? 'on' : ''}
            disabled={varEntries.length > 0}
            title={varEntries.length > 0 ? '변수 방식 입력을 먼저 지운다' : '칸을 구체값으로 추가한다(추가하지 않은 칸 = ⊤)'}
            onClick={() => setMode('value')}
          >
            값 방식
          </button>
          {!canVar && why && <span className="mode-why">{why}</span>}
        </div>
      )}
      {shown.map((slot) => {
        const direct = literalSlot(slot) || (isMap && mode === 'var' && !!slot.varMode)
        const cell = slotCells[slot.key]
        const err = errOf(slot.key)
        return (
          <div key={slot.key} className={err ? 'row-error' : ''}>
            {direct ? (
              <SlotRow slot={slot} value={values[slot.key] ?? emptyValue(slot)} onChange={(v) => onChange(slot.key, v)} />
            ) : (
              <div className="input-row">
                <span className="var tmpl" title={slot.label}>
                  {slot.label}
                </span>
                {isMap && mode === 'var' ? (
                  <span className="needs-index">{slot.varModeReason ?? '변수 방식 불가'}</span>
                ) : (
                  <>
                    <button className="spec-btn" onClick={() => onSpecialize(slot)}>
                      {isMap ? '+ 칸 추가' : '+ 원소'}
                    </button>
                    <AddAllButton slot={slot} onAddAll={() => onAddAll(slot)} />
                  </>
                )}
              </div>
            )}
            {!direct && <SuggestNote slot={slot} />}
            {cell && direct && <div className="cell-note">지금 → {addrText(cell)}</div>}
            {err && <div className="value-error">⚠ {err.slice(slot.key.length + 1).trim()}</div>}
            {!direct &&
              specOf(slot).map((k) => {
                const e = errOf(k)
                return (
                  <div key={k}>
                    <SpecializedRow
                      slot={slot}
                      entryKey={k}
                      value={values[k]}
                      onChange={(v) => onChange(k, v)}
                      onRename={(to) => onRename(k, to)}
                      onRemove={() => onRemove(k)}
                    />
                    {e && <div className="value-error">⚠ {e.slice(k.length + 1).trim()}</div>}
                  </div>
                )
              })}
          </div>
        )
      })}
      {hidden > 0 && (
        <button className="spec-btn more" onClick={() => setMore(true)}>
          더 보기 ({hidden})
        </button>
      )}
      {kind === 'array' && (
        <button className="spec-btn add-elem" onClick={addElement}>
          + 원소 추가
        </button>
      )}
    </details>
  )
}

/** (2026-11-27) 타깃 storage 파라미터가 가리킬 곳 — 후보(`poolInfo[]`)를 고르고 `[]` 자리에 진입 시점 index 식을 넣는다. */
function LocationInput({
  slot,
  value,
  onChange,
}: {
  slot: DebugSlot
  value: RangeValue
  onChange: (v: RangeValue) => void
}) {
  const opts = slot.locationOptions ?? []
  const hints = slot.locationIndexHints ?? {}
  const path = value.t === 'location' ? value.path : ''
  // 현재 경로가 어느 후보인가 — index 자리를 비운 모양이 같다
  const shape = (k: string) => withIndexes(k, indexesOf(k).map(() => ''))
  const tmpl = path ? (opts.find((o) => shape(o) === shape(path)) ?? '') : ''
  const idx = path && tmpl ? indexesOf(path) : []
  const set = (t: string, xs: string[]) =>
    onChange(t ? { t: 'location', path: withIndexes(t, indexesOf(t).map((_, n) => xs[n] ?? '')) } : { t: 'none' })
  return (
    <span className="loc-in">
      <select value={tmpl} onChange={(e) => set(e.target.value, [])} title="이 storage 파라미터가 가리킬 곳">
        <option value="">(별도 칸)</option>
        {opts.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
      {tmpl &&
        parseLabel(tmpl)
          .accs.filter((a) => a.kind === 'index')
          .map((_, n) => {
            // 키 타입이 맞는 진입 이름 제안 (자동으로 채우지 않는다)
            const listId = `loc-hint-${slot.key}-${n}`
            const sugg = hints[tmpl]?.[n] ?? []
            return (
              <span key={n}>
                <input
                  className="num idx"
                  value={idx[n] ?? ''}
                  placeholder={sugg.length ? `예: ${sugg[0]}` : `index ${n + 1}`}
                  title="진입 시점에 정해지는 식 — 파라미터·상태변수·전역·리터럴"
                  list={sugg.length ? listId : undefined}
                  onChange={(e) => {
                    const next = idx.slice()
                    next[n] = e.target.value
                    set(tmpl, next)
                  }}
                />
                {sugg.length > 0 && (
                  <datalist id={listId}>
                    {sugg.map((s) => (
                      <option key={s} value={s} />
                    ))}
                  </datalist>
                )}
              </span>
            )
          })}
    </span>
  )
}

function preview(v: RangeValue): string {
  return v.t === 'interval' ? `[${v.lo},${v.hi}]` : v.t === 'bool' ? v.v : v.t === 'address' ? (String(v.id ?? '').trim() === '' ? 'addr ⊤' : `addr ${v.id}`) : '-'
}

// (참고) 직렬화 확인용 — 실엔진 연결 시 사용
export { slotToAnnotation }
