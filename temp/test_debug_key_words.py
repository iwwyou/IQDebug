# -*- coding: utf-8 -*-
"""(2026-12-24, 3 차 묶음 (나) — 사용자 결정 2026-12-23 "응 그렇게 하고 intent 쪽은 학위논문 때 고치자", LOG_impl 이어서 87, KNOWN_ISSUES I124)
디버그 값 줄의 칸 이름 구간(@StateVar·@Param·@GlobalVar·@IReturn 부터 '=' 앞까지)에서 intent 전용 단어 18 개를 이름으로 읽는다.
  A. 양성: 단어마다 칸 이름의 index 식·머리 자리에 넣은 줄을 입력 문법이 읽는다(예전엔 `array[array.length - 1]` 이 읽히지 않았다 — 2,653 에서 1 칸).
  B. 음성: '=' 뒤 값 자리의 array[…]·any·symbolicAddress 와 @During 줄의 단어는 그대로 키워드 토큰이다.
  C. 끝까지: 파라미터 이름이 intent 단어(any·array)인 함수의 칸 `m[any]`·`m[array + 1]` 에 값을 넣으면 오류 없이 해석에 쓰인다.
실행: `python temp/test_debug_key_words.py` — 몇 초."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from Utils.Helper import ParserHelpers
from Parser.SolidityLexer import SolidityLexer as L
from antlr4 import Token

FAILS = []


def check(name, ok, detail=""):
    print(("  ok  " if ok else "  FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


WORDS = ["Before", "After", "Entry", "Exit", "Assign", "array", "arrayAddress", "any", "arg", "ceil", "floor", "changed", "not",
         "returnExpression", "PercentOf", "symbolicAddress", "symbolicBytes", "symbolicString"]


def toks(src):
    lx = ParserHelpers.new_lexer(src, intent=True)
    lx.removeErrorListeners()
    out = []
    while True:
        t = lx.nextToken()
        if t.type == Token.EOF:
            break
        if t.channel == 0:
            out.append((t.text, t.type))
    return out


def main():
    print("[A] 칸 이름 구간의 intent 단어 = 이름")
    bad = []
    for w in WORDS:
        for line in ("@StateVar m[%s] = [1,1]" % w, "@StateVar m[%s.length - 1] = [1,1]" % w, "@StateVar s.x[%s + 1] = [1,1]" % w,
                     "@Param %s[%s.length - 1] = [1,1]" % (w, w), "@Param m[%s][%s] = [2,2]" % (w, w)):
            errs = ParserHelpers.annotation_syntax_errors(line)
            if errs:
                bad.append((line, errs[:1]))
    check("A: 단어 18 × 꼴 5 = 90 줄을 모두 읽는다", not bad, bad[:5])
    t = dict((x, y) for x, y in toks("@Param array[array.length - 1] = [1,1]"))
    check("A: 칸 이름 구간의 array 는 Identifier 토큰", t.get("array") == L.Identifier, t)

    print("[B] 값 자리와 intent 줄은 그대로 키워드")
    for line, word, ty in (("@Param x = array[1,2]", "array", L.ARRAY_KW), ("@Param x = any", "any", L.ANY_KW),
                           ("@Param a = symbolicAddress 3", "symbolicAddress", L.SYM_ADDRESS_KW)):
        tt = toks(line)
        after = tt[[x for x, _ in tt].index("=") + 1:]
        check("B: `%s` 의 값 자리 %s 는 키워드" % (line, word), any(x == word and y == ty for x, y in after), after)
        check("B: `%s` 를 입력 문법이 읽는다" % line, not ParserHelpers.annotation_syntax_errors(line), ParserHelpers.annotation_syntax_errors(line))
    tt = toks("@During not x")
    check("B: @During 줄의 not 은 키워드(칸 이름 구간 밖)", ("not", L.NOT_KW) in tt, tt)
    tt = toks("@Param m[any] = [1,1] @Param x = any")
    check("B: 한 글에 줄이 둘이어도 '=' 에서 구간이 닫히고 다음 머리에서 다시 열린다",
          tt.count(("any", L.Identifier)) == 1 and ("any", L.ANY_KW) in tt, tt)

    print("[C] 끝까지 — 파라미터 이름이 intent 단어")
    import engine_api
    from Dependencies.main import slice_solidity
    src = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    mapping(uint256 => uint256) m;
    uint256 y;
    function f(uint256 any) public {
        y = m[any];
    }
    function g(uint256 array) public {
        y = m[array + 1];
    }
}
"""
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
    for fn, key, pv in (("f", "m[any]", ("any", "3")), ("g", "m[array + 1]", ("array", "3"))):
        with contextlib.redirect_stdout(io.StringIO()):
            st = s.structure(contract="C", func=fn)
            ev = s.evaluate({key: {"t": "interval", "lo": "7", "hi": "7"}, pv[0]: {"t": "interval", "lo": pv[1], "hi": pv[1]}},
                            contract="C", func=fn)
        keys = sorted(d.key for d in st.debug_slots)
        errs = [str(d.message)[:140] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        ex = next((n for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
        y = str(((ex.state or {}) if ex is not None else {}).get("y"))
        check("C: %s — 칸 %s 에 7 을 넣으면 오류 없이 y = [7,7]" % (fn, key), key in keys and not errs and y == "[7,7]", (keys, errs, y))
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
