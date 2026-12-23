// 첫 위치의 화면 표시 (2026-12-22 사용자 결정 "일단 그렇게 고치자", DECISIONS 탐색 절).
//   탐색의 첫 위치(navGraph `firstLanding`)에 서면 그 프레임 함수의 선언 줄을 함께 강조하고 "함수 시작 상태" 를 붙인다.
//   화면 출력일 뿐이다 — 설정 C = (stack, bps), 착지 규칙, firstLanding, 측정은 그대로다.
//   보이는 상태는 지금처럼 첫 위치의 IN 이고, 그것이 함수가 시작할 때의 상태다.
//
// 이 파일은 Node 의 type stripping 으로 바로 실행되므로 지울 수 있는 TS 문법만 쓴다.

export const ENTRY_LABEL = '함수 시작 상태'

/** 머리 줄을 찾을 때 볼 최대 줄 수 (여러 줄 머리) */
const SPAN = 15

const code = (line: string): string => line.replace(/\/\/.*$/, '')

/** 함수 머리의 첫 줄인가 — function·constructor·fallback·receive. */
export const isHeaderLine = (line: string): boolean =>
  /^\s*(function\b|constructor\s*\(|fallback\s*\(|receive\s*\()/.test(code(line))

/**
 * 의존성 파일에서 함수 머리의 첫 줄을 찾는다. `lo` = 엔진이 준 callee 의 첫 노드 줄(첫 문장일 수 있다).
 * 위로 올라가다 머리를 만나면 그 줄, 다른 코드(`}` 나 `;`)를 먼저 만나면(앞 함수까지 넘어감) 찾지 못한 것으로 본다.
 */
export function headerStartAbove(lines: string[], lo: number): number | undefined {
  for (let l = lo; l >= Math.max(1, lo - SPAN); l--) {
    const t = lines[l - 1] ?? ''
    if (isHeaderLine(t)) return l
    if (l !== lo && /[};]/.test(code(t))) return undefined
  }
  return undefined
}

/**
 * 선언 줄의 범위 [첫 줄, 여는 `{` 가 있는 줄] (파일 절대 줄). 소스의 첫 줄이 함수 머리가 아니면 없다 —
 * modifier 본문을 보이는 창이거나 머리를 찾지 못한 창에는 칠하지 않는다.
 */
export function declRange(source: string, startLine: number): [number, number] | undefined {
  const lines = source.split(/\r?\n/)
  if (!isHeaderLine(lines[0] ?? '')) return undefined
  for (let i = 0; i < Math.min(lines.length, SPAN); i++) {
    if (code(lines[i]).includes('{')) return [startLine, startLine + i]
  }
  return [startLine, startLine]
}

/** 화면이 칠할 선언 줄 — 첫 위치이고 창이 그 프레임 함수의 소스일 때만. */
export const entryDecl = (atEntry: boolean, pane: { source: string; startLine?: number; isFunction: boolean }): [number, number] | undefined =>
  atEntry && pane.isFunction && pane.startLine ? declRange(pane.source, pane.startLine) : undefined

// ───────────── 첫 위치가 modifier 안일 때 (2026-12-22 검증 보완) ─────────────
//   사용자가 이 화면을 정한 까닭: "modifier가 있으면 modifier가 첫 지점이 된다는게 좀 그래서".
//   첫 위치가 펼쳐 넣은 modifier 본문이면 코드 창은 modifier 정의를 보인다(커서가 거기 있으므로). 그때도 대상 함수의 선언 줄이
//   보이도록, 코드 창 위에 그 함수의 선언 줄(줄 번호와 글)과 "<함수> 시작 — modifier <이름> 를 먼저 실행" 을 붙인다.
//   같은 파일이든 다른 파일이든 같은 모양이다. 상태 칸의 글에도 함수와 modifier 를 붙인다.

/** 프레임의 함수 이름 — 대상 프레임이면 scope 의 함수, callee 면 그 이름. */
export const frameFnName = (frame: { cfgKey: string | null; name?: string | null; label: string } | undefined, scopeFn: string): string =>
  !frame || frame.cfgKey === null ? scopeFn : (frame.name ?? frame.label)

type At = { origin?: { name: string } | null } | undefined

/** 상태 칸 위의 글 — 첫 위치가 아니면 없다. modifier 안이면 함수와 modifier 를 함께. */
export function entryNote(atEntry: boolean, node: At, fnName: string): string | undefined {
  if (!atEntry || !node) return undefined
  return node.origin ? `${ENTRY_LABEL} — ${fnName} 시작, modifier ${node.origin.name} 를 먼저 실행` : ENTRY_LABEL
}

/** 코드 창 위의 선언 줄 띠 — 첫 위치가 modifier 안일 때만. 함수 소스가 없으면 글만. */
export function entryBanner(atEntry: boolean, node: At, fnName: string,
  fnPane: { source: string; startLine?: number; isFunction: boolean }):
  { lines: { line: number; text: string }[]; note: string } | undefined {
  if (!atEntry || !node?.origin) return undefined
  const r = fnPane.isFunction && fnPane.startLine ? declRange(fnPane.source, fnPane.startLine) : undefined
  const src = fnPane.source.split(/\r?\n/)
  const lines = r ? Array.from({ length: r[1] - r[0] + 1 }, (_, i) => ({ line: r[0] + i, text: src[i] ?? '' })) : []
  return { lines, note: `← ${ENTRY_LABEL} — ${fnName} 시작, modifier ${node.origin.name} 를 먼저 실행` }
}
