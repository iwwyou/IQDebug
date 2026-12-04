"""(2026-12-04) 코드 줄 구문 오류는 멈춘다 (DECISIONS D2-29, KNOWN_ISSUES I9). solc 게이트를 통과한 코드의 ANTLR 오류 = 우리 문법·문맥
판정의 결손(GrammarGapError, 엔진 내부 실패). 예전엔 콘솔에만 찍고 복구된 트리로 분석했다. 함께: 함수 안 단독 블록 `{ … }` 을 문법이
받는다(데이터셋 13 타깃이 이 줄에서 숨은 오류를 냈다), 키워드 문맥은 단어 경계로 판정한다(`doubleIt`·`doTransfer` 는 do 가 아니다).
원본: temp/grammar_gap/Blocks.sol."""
import sys, io, contextlib, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import engine_api
from Utils.Helper import ParserHelpers
from Utils.Errors import GrammarGapError
from Analyzer.ContractAnalyzer import ContractAnalyzer

bad = 0


def check(label, ok, detail=""):
    global bad
    bad += not ok
    print(("ok   " if ok else "FAIL ") + label + (f" — {detail}" if detail else ""))


try:
    ParserHelpers.generate_parse_tree("uint x = ;", "simpleStatement")
    check("구문 오류 → GrammarGapError", False, "예외 없음")
except GrammarGapError as e:
    check("구문 오류 → GrammarGapError", True, e.errors[0][:60])

ctx = ContractAnalyzer.determine_top_level_context
for line, want in [("doubleIt(v) {", "simpleStatement"), ("doTransfer(a, b);", "simpleStatement"),
                   ("format(x) {", "simpleStatement"), ("returnValue = 1;", "simpleStatement"),
                   ("do {", "do_while"), ("} while (k < 3);", "while"), ("for (uint i = 0; i < n; i++) {", "for"),
                   ("{", "block"), ("{\n}", "block"), ("if(x) {", "if"), ("else if (y) {", "else_if")]:
    got = ctx(None, line)
    check(f"문맥 `{line.splitlines()[0]}` = {want}", got == want, f"got {got}")

src = (pathlib.Path(__file__).parent / "grammar_gap" / "Blocks.sol").read_text(encoding="utf-8")
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze_source(src)
        s.structure(contract="Blocks", func="f")
        ev = s.evaluate({"a": {"t": "interval", "lo": "4", "hi": "4"}}, contract="Blocks", func="f")
    st = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
    check("단독 블록 두 개(같은 이름 x) — s = (4+1)*2", str(st.get("s")) == "[10,10]", str(st.get("s")))
except Exception as e:                                       # noqa: BLE001
    check("단독 블록 두 개", False, f"{type(e).__name__}: {str(e)[:160]}")
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
