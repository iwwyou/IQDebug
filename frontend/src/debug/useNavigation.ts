// ★ 규칙의 정본은 `evaluation/OPERATION_RULES.md` 다 — 규칙을 바꾸면 그 글과 navCore·navGraph 를 함께 고친다.
// ★ navigation은 전적으로 로컬 — 이미 받은 Result(cfg) 위 커서 이동.
//   step/back/into/out/continue 어느 것도 엔진을 호출하지 않음.
//   (이게 "quick" 정체성의 구조적 근거.)
//
// (2026-10-22 재구성) 합의된 탐색 규칙
//   · 커서 = "이 노드 실행 직전". 표시 상태는 엔진이 내려준 in_state(IN). 노드 식별은 uid(`id`).
//   · 착지 노드(landable): 문장·조건·join(merge)·loop exit·함수 EXIT.
//     착지하지 않는 노드: ENTRY, 줄이 없는 자리표(`unchecked {`), 분기 더미(then/else 블록 시작), 루프 φ, 루프 본문 전체, RETURN/ERROR sink,
//     그리고 **바로 다음이 또 join 인 join**(else-if 체인의 안쪽 join — 연속 join 은 한 step 으로 접는다, U3).
//   · 루프에는 들어가지 않는다: 루프 헤더(Before = 루프 밖에서 들어오는 상태) → loop exit(루프 후 상태).
//   · 분기: Step Forward 는 분기에서 멈추고 후보를 하이라이트, Select Successor/Predecessor 로 고른다.
//     Select 는 분기의 첫 문장에 착지한다(더미를 건너뜀).
//   · Step Into: 엔진 평가 순서대로 — 같은 노드에서 Into 를 반복하면 다음 callee 로 들어간다. 외부 호출과 반복문(본문·헤더)의 호출에는 들어가지 않는다.
//   · Continue: callee 안의 breakpoint 까지 내려간다. breakpoint 키 = (소스 파일, 줄) (U6) — 그 줄의 착지 노드 모두에서 멈춘다.
//     다른 breakpoint 를 지나야 갈 수 있는 것은 나중이다. 하나로 가면 다른 것에 갈 수 없을 때만, 그곳들로 가는 모든 길이 함께 지나는 마지막 지점에서 고르게 한다(2026-12-19).
//   · 불린 함수의 첫 지점에서 Step Backward 는 부른 지점으로 돌아가고 호출 번호를 하나 되돌린다(Step Into 의 역).
//   · do-while 은 본문의 첫 번째 실행에 선다 — `do B while (c);` = `B` 다음에 `while (c) B`.
//   · 첫 위치(대상·Step Into 한 callee 모두)에서는 선언 줄을 함께 강조하고 "함수 시작 상태" 를 붙인다 — 화면 표시만(2026-12-22).
//   · 늘 되돌리는 지점에서는 Step Forward 가 움직이지 않고 되돌림의 자리를 보인다. 누르면 그 자리로 간다.
//   · 루프 본문 줄에는 breakpoint 를 걸 수 없다(U5). Step Over Branch 는 이번 범위에서 제외(F3).
//
// (2026-11-30 B1) 연산의 의미론은 순수 모듈 `navCore.ts`(설정 C → C')로 옮겼다. 이 훅은 설정 하나를 React
//   상태로 들고 연산을 그대로 적용할 뿐이다 — 규칙을 바꿀 때는 navCore / navGraph 를 고친다.

import { useEffect, useRef, useState } from 'react'
import { useStore } from '../state/store'
import type { AnalysisResult, CalleeRef, CFG, CFGNode } from '../types/result'
import * as N from './navCore'
export type { Frame } from './navCore'
export { isDead, isLoopHead, whyUnreachable } from './navGraph'
import { canBreakpointOnLine, isLineUnreachable, navIndex, nodeFileKey } from './navGraph'

export interface NavState {
  cursor: string // 현재 노드 id (uid)
  node: CFGNode | undefined
  highlightedPreds: string[] // 다중 후보 backward — Select Predecessor 대상
  highlightedSuccs: string[] // 다중 후보 forward — 분기에서 멈춘 step 의 후보 하이라이트
  /** Select Successor 후보: 커서에서 갈 수 있는 feasible 후보(2개 이상일 때). */
  succCandidates: string[]
  /** Select Predecessor 후보 (같은 규칙, backward). */
  predCandidates: string[]
  /** 직전 step 이 접고 넘어온 루프 헤더 id (커서가 그 loop exit 에 있을 때). */
  foldedLoopHead: string | undefined
  /** 사용자에게 보일 안내 (Continue 가 분기점에서 멈춘 이유 등). */
  message: string
  stack: N.Frame[]
  /** 현재 프레임의 CFG — succ/pred/state 가 모두 이것 위에서 움직인다. */
  activeCfg: CFG
  /** 커서 노드의 호출 목록(실행 순서). */
  calls: CalleeRef[]
  /** 여기서 늘 되돌려질 때 되돌림의 자리들 — `go` 가 있으면 눌러서 갈 수 있다. */
  reverts: N.RevertSite[]
  /** 지금 보이는 파일 = 커서 노드의 파일 ('' 편집 중 파일, `dep:<컨트랙트>`). 다른 파일 modifier 본문이면 그 파일. */
  fileKey: string
  /** 지금 보이는 파일의 breakpoint 줄. */
  breakpoints: Set<number>
  /** 커서가 이 프레임 함수의 첫 위치인가 — 선언 줄 강조와 "함수 시작 상태" (화면 표시만, `entryMark.ts`). */
  atEntry: boolean
  /** 노드의 표시 줄 — 지금 보이는 파일의 노드일 때만 (다른 파일 노드의 줄을 이 파일에 칠하지 않는다). */
  lineOf: (id: string | undefined) => number | undefined
  /** 지금 보이는 파일의 줄 기준 판정. */
  canBreakpointOnLine: (line: number) => boolean
  isLineUnreachable: (line: number) => boolean
  stepForward: () => void
  stepBackward: () => void
  selectSuccessor: (id: string) => void
  selectPredecessor: (id: string) => void
  stepInto: () => void
  stepOut: () => void
  continueRun: () => void
  nextBreakpoint: () => void
  nextIntent: () => void
  prevIntent: () => void
  goToRevert: (i: number) => void
  restart: () => void
  jumpToLine: (line: number) => void
  toggleBreakpoint: (line: number) => void
}

export function useNavigation(result: AnalysisResult | undefined): NavState {
  const functions = useStore((s) => s.functions)
  const ctx: N.NavCtx = {
    result,
    isLocal: (contract, name) => functions.some((f) => f.contract === contract && f.name === name),
  }
  const [c, setC] = useState<N.Config>(() => N.initialConfig(ctx))
  const ctxRef = useRef(ctx)
  ctxRef.current = ctx
  /** 연산 하나를 현재 설정에 적용한다 — 연산은 순수 함수이므로 최신 ctx 로 함수형 갱신. */
  const apply = (op: (ctx: N.NavCtx, c: N.Config) => N.Config) => setC((prev) => op(ctxRef.current, prev))

  // 결과가 바뀔 때: Apply 신호면 첫 착지로 리셋, 아니면(코드 편집으로 구조만 바뀜) 프레임들이 아직 유효한지 확인.
  const applyTick = useStore((s) => s.applyTick)
  const lastTick = useRef(0)
  useEffect(() => {
    if (!result) return
    if (applyTick !== lastTick.current) {
      lastTick.current = applyTick
      if (applyTick !== 0) { apply(N.onApply); return }
    }
    apply(N.onStructureChange)
  }, [result, applyTick])

  const v = N.view(ctx, c)
  const frameFileKey = c.stack[c.stack.length - 1]?.fileKey ?? ''
  return {
    cursor: v.cursor,
    node: v.node,
    highlightedPreds: c.hiPreds,
    highlightedSuccs: c.hiSuccs,
    succCandidates: v.succCandidates,
    predCandidates: v.predCandidates,
    foldedLoopHead: c.folded,
    message: c.msg,
    stack: c.stack,
    activeCfg: v.activeCfg,
    calls: v.calls,
    reverts: v.reverts,
    fileKey: v.fileKey,
    breakpoints: v.breakpoints,
    atEntry: v.atEntry,
    lineOf: (id) => {
      const n = id ? navIndex(v.activeCfg).byId.get(id) : undefined
      return n && n.display_line >= 0 && nodeFileKey(frameFileKey, n) === v.fileKey ? n.display_line : undefined
    },
    canBreakpointOnLine: (line) => canBreakpointOnLine(v.activeCfg, frameFileKey, v.fileKey, line),
    isLineUnreachable: (line) => isLineUnreachable(v.activeCfg, frameFileKey, v.fileKey, line),

    stepForward: () => apply(N.stepForward),
    stepBackward: () => apply(N.stepBackward),
    selectSuccessor: (id) => apply((x, y) => N.selectSuccessor(x, y, id)),
    selectPredecessor: (id) => apply((x, y) => N.selectPredecessor(x, y, id)),
    stepInto: () => apply(N.stepInto),
    stepOut: () => apply(N.stepOut),
    continueRun: () => apply(N.continueRun),
    nextBreakpoint: () => apply(N.nextBreakpoint),
    nextIntent: () => apply(N.nextIntent),
    prevIntent: () => apply(N.prevIntent),
    goToRevert: (i) => apply((x, y) => N.goToRevert(x, y, i)),
    restart: () => apply(N.restart),
    jumpToLine: (line) => apply((x, y) => N.jumpToLine(x, y, line)),
    toggleBreakpoint: (line) => apply((x, y) => N.toggleBreakpoint(x, y, line)),
  }
}
