import { useStore, keyOf } from '../state/store'
import { useNavigation } from './useNavigation'
import CodePane from './CodePane'
import DebuggerControls from './DebuggerControls'
import StateLocals from './StateLocals'
import CallStack from './CallStack'
import VerdictPanel from './VerdictPanel'
import DebugInputPanel from './DebugInputPanel'
import IntentPanel from './IntentPanel'
import { entryBanner, entryDecl, frameFnName, headerStartAbove } from './entryMark'

/** (2026-11-27) 엔진 outline 의 source 는 들여쓰기를 뗀 줄이다(slice 저장소). 원본 파일의 같은 줄 범위가
 *  공백만 빼고 줄마다 같을 때만 원본(들여쓰기 보존)으로 바꾼다 — 편집 중이라 어긋나면 엔진 텍스트 그대로. */
function withIndent(engineSrc: string, startLine: number | undefined, original: string): string {
  if (!engineSrc || !startLine || !original) return engineSrc
  const mine = engineSrc.split('\n')
  const orig = original.split(/\r?\n/).slice(startLine - 1, startLine - 1 + mine.length)
  if (orig.length !== mine.length) return engineSrc
  const same = mine.every((l, i) => l.trim() === orig[i].trim())
  return same ? orig.join('\n') : engineSrc
}

export default function DebugView() {
  const activeContract = useStore((s) => s.activeContract)
  const activeFunction = useStore((s) => s.activeFunction)
  const results = useStore((s) => s.results)
  const functions = useStore((s) => s.functions)

  const analyzeError = useStore((s) => s.analyzeError)
  const syntaxErrors = useStore((s) => s.syntaxErrors)
  const depContents = useStore((s) => s.depContents)
  const original = useStore((s) => s.files.find((f) => f.path === s.activeFile)?.content ?? '')
  const result = results[keyOf(activeContract, activeFunction)]
  const fnMeta = functions.find((f) => f.name === activeFunction)
  const nav = useNavigation(result)

  // ★ N4. 코드 창은 **현재 프레임**의 소스를 보여준다. 조달 순서:
  //   ① 타겟 프레임 → outline 이 준 fnMeta
  //   ② callee 가 같은 파일 → store.functions (outline 이 컨트랙트×함수를 전부 열거한다)
  //   ③ callee 가 의존성 → depContents[컨트랙트] 를 CalleeRef 의 라인 범위로 절취
  //      (pkl 의 라인 번호는 **그 dep 파일 기준**이라 업로드한 원문과 맞는다)
  //   ④ 둘 다 없으면 소스 없음 안내 — 상태 패널은 그대로 동작한다
  //   ⓪ (2026-11-30) 커서가 펼쳐 넣은 modifier 본문 노드면 그 modifier 의 정의(같은 파일 또는 의존성 파일)를 보여 준다.
  //      프레임은 그대로다 — modifier 는 함수 본문을 감싸므로(`_`) 호출 프레임이 아니라 같은 실행 안의 다른 파일 구간이다.
  const frame = nav.stack[nav.stack.length - 1]
  const origin = nav.node?.origin
  // 이 프레임 함수의 소스 창(①–④). modifier 본문에 서 있어도 따로 구한다 — 첫 위치가 modifier 안일 때 선언 줄 띠가 쓴다.
  const fnPane = (() => {
    if (!frame || frame.cfgKey === null) {
      return { source: withIndent(fnMeta?.source ?? '', fnMeta?.startLine, original), startLine: fnMeta?.startLine, isFunction: true, note: '' }
    }
    const fm = functions.find((f) => f.contract === frame.contract && f.name === frame.name)
    if (fm) return { source: withIndent(fm.source, fm.startLine, original), startLine: fm.startLine, isFunction: true, note: '' }
    const dep = frame.contract ? depContents[frame.contract] : undefined
    if (dep && frame.startLine && frame.endLine) {
      // CRLF 도 섞일 수 있어 정규식으로 자른다(업로드된 원문은 줄끝이 보존된다).
      const lines = dep.split(/\r?\n/)
      // (2026-12-22) 엔진이 준 줄 범위는 노드 줄이라 첫 문장부터일 수 있다 — 위로 함수 머리를 찾으면 거기서부터 보인다(선언 줄 강조).
      const start = headerStartAbove(lines, frame.startLine) ?? frame.startLine
      return {
        source: lines.slice(start - 1, frame.endLine).join('\n'),
        startLine: start,
        isFunction: true,
        note: '',
      }
    }
    return {
      source: '',
      startLine: frame.startLine ?? 1,
      isFunction: false,
      note: `${frame.label} 의 소스가 없습니다 — 의존성 패널에 해당 .sol 을 올리면 표시됩니다. (상태는 아래 패널에서 볼 수 있습니다)`,
    }
  })()
  const pane = (() => {
    if (origin && origin.start_line && origin.end_line) {
      const text = origin.dependency ? (origin.contract ? depContents[origin.contract] : undefined) : original
      if (!text) {
        return {
          source: '',
          startLine: origin.start_line,
          isFunction: false,
          note: `modifier ${origin.contract}.${origin.name} 의 소스가 없습니다 — 의존성 패널에 해당 .sol 을 올리면 표시됩니다. (상태는 아래 패널에서 볼 수 있습니다)`,
        }
      }
      const lines = text.split(/\r?\n/)
      // 노드 줄 범위는 첫 문장부터다 — 위로 몇 줄 안에 `modifier` 머리가 있으면 거기서부터 보여 준다.
      let start = origin.start_line
      for (let l = origin.start_line; l >= Math.max(1, origin.start_line - 8); l--) {
        if (/\bmodifier\b/.test(lines[l - 1] ?? '')) { start = l; break }
      }
      return { source: lines.slice(start - 1, origin.end_line).join('\n'), startLine: start, isFunction: false, note: '' }
    }
    return fnPane
  })()
  // 첫 위치면 이 프레임 함수의 선언 줄 (화면 표시만). 창이 함수 소스면 그 안에서 칠하고,
  //   첫 위치가 modifier 안이라 창이 modifier 정의면 코드 창 위의 띠로 함수의 선언 줄을 보인다(2026-12-22 검증 보완).
  const decl = entryDecl(nav.atEntry, pane)
  const banner = entryBanner(nav.atEntry, nav.node, frameFnName(frame, activeFunction), fnPane)

  if (!result) {
    return (
      <div className="debug" style={{ display: 'block', padding: 24, color: '#888' }}>
        분석 결과 없음 — {activeContract}.{activeFunction} (mock에 미등록이거나 분석중)
      </div>
    )
  }

  return (
    <div className="debug">
      {/* 상단 가로 툴바 = 디버거 컨트롤 */}
      <div className="dtoolbar">
        <DebuggerControls nav={nav} />
      </div>

      {analyzeError && (
        <div className="analyze-error" title={analyzeError}>
          ⚠ 분석 실패: {analyzeError}
        </div>
      )}

      {/* 문법 오류 상태에선 아래 CFG/값이 "직전 유효 코드"의 것이다 — 최신으로 오인하면 안 됨 */}
      {syntaxErrors.length > 0 && (
        <div className="analyze-error" title={syntaxErrors.map((e) => `L${e.line}: ${e.message}`).join('\n')}>
          ⚠ 코드 오류 {syntaxErrors.length}건 — 아래 결과는 직전 정상 코드 기준이며 디버깅(Apply)은 막혀 있습니다
        </div>
      )}

      {/* 좌측 = 코드 (현재 프레임의 함수만 표시 · 라인넘버는 파일-절대) */}
      <div className="dpanel code">
        {banner && (
          <div className="entry-banner">
            {banner.lines.map((l) => (
              <div key={l.line} className="entry-banner-line"><span className="entry-banner-ln">{l.line}</span>{l.text}</div>
            ))}
            <div className="entry-banner-note">{banner.note}</div>
          </div>
        )}
        <div className="code-body">
          {pane.note ? (
            <div className="pane-note">{pane.note}</div>
          ) : (
            <CodePane source={pane.source} startLine={pane.startLine} nav={nav} result={result} entryDecl={decl} />
          )}
        </div>
      </div>

      {/* 우측 사이드바 = 세로 3분할 */}
      <div className="dright">
        <div className="dpanel intent-sec">
          <div className="dsec-title">Intent &amp; Verdict</div>
          <VerdictPanel result={result} nav={nav} />
          <IntentPanel />
        </div>
        <div className="dpanel">
          <div className="dsec-title">Debug Input</div>
          <DebugInputPanel result={result} />
        </div>
        <div className="dpanel">
          <div className="dsec-title">Call Stack</div>
          <CallStack nav={nav} />
          <div className="dsec-title" style={{ marginTop: 10 }}>State &amp; Locals</div>
          <StateLocals nav={nav} result={result} />
        </div>
      </div>
    </div>
  )
}
