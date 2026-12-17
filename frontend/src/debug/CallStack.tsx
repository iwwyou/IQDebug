import type { NavState } from './useNavigation'
import { whyNotEnter } from './navCore.ts'
import { MAX_CALL_DEPTH } from './useNavigation'

// ★ N4. 호출 스택 = `nav.stack` 그대로다. 별도 자료구조가 아니라 **navigation 의 상태 자체**라
//   Step Into/Out 과 항상 일관된다. 아래로 갈수록 깊고, 눌러서 그 깊이로 되돌아간다.
export default function CallStack({ nav }: { nav: NavState }) {
  const node = nav.node
  // 현재 노드에서 들어갈 수 있는/없는 호출들 — Step Into 가 무엇을 할지 미리 보여준다.
  const refs = node?.callees ?? []
  // (2026-12-17 사용자 결정, DECISIONS C-45) 이 줄의 호출을 실행 순서대로 — 다음에 들어갈 것을 표시하고, 들어갈 수 없는 것에는 이유를 단다
  const idx = nav.stack[nav.stack.length - 1]?.calleeIdx ?? 0
  const next = refs.filter((r) => r.enterable)[idx]
  const atCap = nav.stack.length >= MAX_CALL_DEPTH

  return (
    <div className="callstack">
      {nav.stack.map((f, i) => {
        const isTop = i === nav.stack.length - 1
        const n = isTop ? nav.node : undefined
        return (
          <div
            key={`${f.cfgKey ?? 'root'}-${i}`}
            className={'cs-frame' + (isTop ? ' active' : '')}
            style={{ paddingLeft: 6 + i * 10 }}
            // (2026-10-29) 클릭으로 스택을 절단하지 않는다. 예전엔 `popToFrame(i)` 를 불러
            //   위쪽 프레임이 사라졌는데, 일반 디버거에서 Call Stack 클릭은 그 프레임을
            //   **관찰**하는 것(스택 보존)이라 관례를 어기고 있었다. 절단은 `StepOut` 반복과
            //   같은 연산이라 별도 operation 으로 두지 않았고, 관찰용 Select Frame 은 미구현이다.
            title={isTop ? '현재 프레임' : '호출 지점 (Step Out 으로 돌아갑니다)'}
          >
            <span className="cs-depth">{i === 0 ? '▣' : '↳'}</span>
            <span className="cs-label">{f.label}</span>
            {isTop && n && <span className="cs-at">{n.display_line >= 0 ? `@ L${n.display_line}` : "@ 함수 경계"}</span>}
          </div>
        )
      })}

      {refs.length > 0 && <div className="cs-hint">이 줄의 호출 (실행 순서)</div>}
      {refs.map((r, i) => (
        <div className={r.enterable ? 'cs-hint' : 'cs-opaque'} key={i} title={r.reason ?? undefined}>
          {i + 1}. {r.label}
          {r === next && ' ← 다음에 들어갈 호출'}
          {!r.enterable && ` — ${whyNotEnter(r)}`}
        </div>
      ))}
      {next && atCap && <div className="cs-hint">⚠ 깊이 상한 {MAX_CALL_DEPTH} 도달</div>}
    </div>
  )
}
