# Analyzer/DebugBatchManager.py
# ────────────────────────────
from Utils.Helper              import ParserHelpers
from Analyzer.EnhancedSolidityVisitor import EnhancedSolidityVisitor

class DebugBatchManager:
    """
    디버그 값 주석(`@StateVar/@Param/@GlobalVar/@IReturn <ref> = <val>`)을
    **삽입 순서대로 리스트에 누적**했다가 flush() 에서 한 번에 해석한다.

    설계(2026-07-03, list 기반 전환):
      - 프론트가 함수별 디버그 값을 통째로 넘기고 engine_api._queue_debug_values 가
        슬롯마다 add() 로 쌓는다.
      - 디버그 값 주석에는 라인번호가 무의미하다
        (visitDebugStateVar/Param/GlobalVar/IReturn 모두 line 미사용 → 값만 설정).
        과거 dict[startLine] 방식은 여러 슬롯이 같은 startLine(0)으로 들어오면 충돌해
        마지막 하나만 남는 버그가 있었다 → 순서 리스트로 교체.
      - snapshot/restore 로 감싸 매 디버깅이 독립적(값 초기화)인 성질은 유지.
    """
    def __init__(self, analyzer, snapman):
        self._lines: list[str] = []
        self.rejected: dict = {}      # (2026-12-01) 마지막 flush 에서 거부된 입력 — 줄 번호 → DebugInputError
        self.analyzer = analyzer
        self.snapman  = snapman

    # ── 라인 누적 ──────────────────────────────────────────
    def add(self, code: str):
        self._lines.append(code)

    # 하위호환: (code, s, e) 시그니처로 호출하던 기존 경로(main.py) 유지 — s,e 는 무시
    def add_line(self, code: str, s: int = 0, e: int = 0):
        self._lines.append(code)

    # ── flush : 누적된 모든 라인 순서대로 해석 ────────────────
    def flush(self, target=None):
        """(2026-11-27) target = 해석할 함수 CFG. 주면 줄이 없어도(입력 0개 = 모든 진입 값 ⊤) 그 함수를 해석한다. (이어서 190) 예전의 "위치 입력만 있음" 꼴은 없다 — 가리킬 곳 입력을 지웠다."""
        from Interpreter.Semantics.InputVerdict import DebugInputError
        self.rejected = {}
        if not self._lines and target is None:
            return
        if target is not None:
            self.analyzer._batch_targets.add(target)
        snap = self.snapman.snapshot()
        try:
            # (2026-11-20) 입력 적용은 실행 단계가 아니다 — 슬롯 키의 인덱스 식(`_allowances[_msgSender()]`)을
            #   풀려고 함수를 해석해도 그것은 사용자가 Step Into 할 호출이 아니므로 callee 상태를 캡처하지 않는다.
            #   (예전엔 캡처가 직전 evaluate 의 마지막 노드를 호출 지점으로 잡아 두 번째 evaluate 가
            #   `callee capture: call expression not found` 로 실패했다.)
            # (2026-12-01, INPUT_KEY_MODEL_DESIGN §3.4) **키 단위·트랜잭션식 판정** — 입력 하나가 거부되면(DebugInputError)
            #   그 입력(모순이면 상대 입력도)을 빼고 flush 직전 상태로 되돌린 뒤 나머지를 처음부터 다시 놓는다. 빠진 입력에
            #   기대던 키가 새로 거부될 수 있으므로 더 거부되는 것이 없을 때까지 반복한다(줄 수만큼이 상한).
            #   그래서 거부된 키는 다른 입력을 무효로 만들지 않고, 결과는 어떤 입력이 거부됐는지에만 달린다.
            with self.analyzer.engine._no_callee_capture():
                for _round in range(len(self._lines) + 1):
                    self.analyzer.debug_initializer.begin_batch()
                    self.analyzer._slot_cells = []
                    self.analyzer.storage._assume_pending = []
                    new = {}
                    for i, code in enumerate(self._lines):
                        if i in self.rejected:
                            continue
                        self.analyzer.debug_initializer.current_line = i
                        try:
                            tree = ParserHelpers.generate_parse_tree(code, "intentUnit")
                            EnhancedSolidityVisitor(self.analyzer).visit(tree)
                        except DebugInputError as ex:
                            new[i] = ex
                            for j in ex.others:
                                new.setdefault(j, ex)
                            break               # 상태가 반쯤 바뀌었을 수 있다 — 되돌리고 다시
                    self.analyzer.debug_initializer.current_line = None
                    if not new:
                        break
                    self.rejected.update(new)
                    self.snapman.restore_from_snap(snap)

            # (2026-11-26) 동적 배열의 진입 길이 = 입력한 원소 수
            for fcfg in list(self.analyzer._batch_targets):
                self.analyzer.debug_initializer.finalize_entry_arrays(fcfg.related_variables)

            # 선택된 한 함수만 재-해석
            self.analyzer.flush_reinterpret_target()

            # 결과 전송
            self.analyzer.send_report_to_front(None)
        finally:
            self.snapman.restore_from_snap(snap)

    # ── 새 디버깅 배치 시작할 때 호출 ──────────────────────
    def reset(self):
        self._lines.clear()
