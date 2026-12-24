# -*- coding: utf-8 -*-
"""(2026-12-24, ⑤ DECISIONS 57·58 — LOG_impl I-218 이어서 96)
[57] 문자열 리터럴 열쇠는 풀어낸 바이트 값으로 같은 칸이다 — 해석기의 칸 찾기와 칸 이름(화면 글)이 같은 정규 글(Utils/StringLit).
  기대값 = forge 실측(aux/forge_lit, solc 0.8.38: `m[W] = 1; x = m[R];` 의 x — 같은 값이면 1, 다르면 0. PoolAddressesProvider 꼴 r = 0xB2).
  A: 쓴 열쇠·읽는 열쇠의 글이 달라도 값이 같으면 x = 1, 읽는 자리에 입력 칸이 없다(쓴 값을 읽음). 다르면 칸 m["b"] 이 있고 x 는 그 입력.
  B: 칸 이름 = 정규 글(`m['a']` 를 읽는 함수의 칸 m["a"]), 입력 열쇠를 어느 꼴로 넣어도(`m['a']`·`m["\\x61"]`) 그 칸.
  C: bytes32 상수 P = 'P' 와 리터럴 "P" — 칸 이름 a["P"] 하나, a["P"] = x 뒤 a[P] = x(forge 0xB2), 칸 a["P"] 에 넣은 값을 a[P] 가 읽음.
  D: 되읽기 — 출력할 수 없는 바이트·따옴표·역빗금이 든 열쇠의 칸 이름(\\xNN 정규 글)을 그대로 입력 줄로 넣으면 그 칸에 들어간다(검증 67 절).
[58] 들어가지 않는 호출(재귀·본문 없음·함수 변수)이 돌려준 storage 참조 — 전용 예외 SkippedCallStorageRef(why), 그 밖 엔진 오류와 구별.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=… .venv/Scripts/python.exe temp/test_literal_keys.py"""
import contextlib, io, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0
TOP = "[0,115792089237316195423570985008687907853269984665640564039457584007913129639935]"


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:500]))
    fails += 0 if ok else 1


def run(src, c, f, vals=None):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        e = engine_api.EngineSession()
        e.analyze(slice_solidity(src), contract=c, func=f)
        st = e.structure(contract=c, func=f)
        ev = e.evaluate(vals or {}, contract=c, func=f) if vals is not None else None
    ex = next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit).state if ev is not None else {}
    errs = [d.message[:160] for d in (ev.diagnostics if ev is not None else []) if d.severity == "error"]
    return sorted(s.key for s in st.debug_slots), ex, errs


HEAD = "// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n"


def lit_src(kt, wk, rk):
    return HEAD + ("contract C {\n    mapping(%s => uint256) m;\n    uint256 public x;\n    function f() public {\n"
                   "        m[%s] = 1;\n        x = m[%s];\n    }\n}\n" % (kt, wk, rk))


# (이름, 열쇠 타입, 쓰는 열쇠, 읽는 열쇠, forge x)
CASES = [("dq_sq", "string", '"a"', "'a'", 1), ("hex_esc", "string", '"a"', '"\\x61"', 1), ("uni_esc", "string", '"a"', '"\\u0061"', 1),
         ("concat", "string", '"ab"', '"a" "b"', 1), ("unicode_kw", "string", '"a"', 'unicode"a"', 1), ("hex_lit", "string", '"a"', 'hex"61"', 1),
         ("kecc_q", "bytes32", 'keccak256("R")', "keccak256('R')", 1), ("kecc_esc", "bytes32", 'keccak256("R")', 'keccak256("\\x52")', 1),
         ("diff", "string", '"a"', '"b"', 0), ("same", "string", '"a"', '"a"', 1)]

PAP = HEAD + """contract P2 {
    bytes32 constant P = 'P';
    mapping(bytes32 => address) a;
    function h(address x) public returns (address r) {
        a["P"] = x;
        r = a[P];
    }
    function g() public view returns (address r) {
        r = a[P];
    }
    function g2() public view returns (address r) {
        r = a["P"];
    }
}
"""
RD = HEAD + """contract R {
    mapping(string => uint256) m;
    uint256 public x;
    function f() public {
        x = m['a'];
    }
}
"""

# (57 D, 2026-12-24 검증 67 절 "정규 글 키를 입력 줄로 다시 넣으면 같은 칸에 들어간다") 소스의 읽는 열쇠 → 엔진이 낼 정규 글 칸 이름.
#   정규 글 = 큰따옴표, 0x20–0x7E 는 그대로(" 와 \ 는 \ 를 붙임), 나머지 바이트는 \xNN(Utils/StringLit.canon)
RR_SRC = HEAD + """contract R {
    mapping(string => uint256) m;
    uint256 public x;
    function f() public {
        x = m[%s];
    }
}
"""
RR = [("newline", '"a\\n"', 'm["a\\x0a"]'),
      ("tab_sq", "'\\tb'", 'm["\\x09b"]'),
      ("quote_bs", "'q\"\\\\'", 'm["q\\"\\\\"]'),
      ("unicode", 'unicode"\u00e9"', 'm["\\xc3\\xa9"]'),
      ("hex_ctl", 'hex"00ff"', 'm["\\x00\\xff"]')]

SK = {
    "recursion": HEAD + """contract C {
    struct S {
        uint256 a;
    }
    mapping(uint256 => S) m;
    uint256 y;
    function rec(uint256 k, uint256 d) internal returns (S storage) {
        if (d == 0) {
            return m[k];
        }
        return rec(k, d - 1);
    }
    function f(uint256 k) public {
        S storage p = rec(k, 1);
        y = p.a;
    }
}
""",
    "no_body": HEAD + """abstract contract C {
    struct S {
        uint256 a;
    }
    mapping(uint256 => S) m;
    uint256 y;
    function getS(uint256 k) internal view virtual returns (S storage);
    function f(uint256 k) public {
        S storage p = getS(k);
        y = p.a;
    }
}
""",
    "variable": HEAD + """contract C {
    struct S {
        uint256 a;
    }
    mapping(uint256 => S) m;
    uint256 y;
    function getM(uint256 k) internal view returns (S storage) {
        return m[k];
    }
    function f(uint256 k) public {
        function(uint256) internal view returns (S storage) fp = getM;
        S storage p = fp(k);
        y = p.a;
    }
}
""",
}


def main():
    print("[57 A] 쓴 열쇠·읽는 열쇠 — forge 실측 x")
    for n, kt, wk, rk, fx in CASES:
        sl, ex, errs = run(lit_src(kt, wk, rk), "C", "f", {})
        want = "[1,1]" if fx == 1 else TOP
        check("%s: m[%s] = 1; x = m[%s] → x = %s(forge %d)%s" % (n, wk, rk, want if fx == 1 else "입력(⊤)", fx, ", 읽는 자리 칸 없음" if fx else ""),
              ex.get("x") == want and not errs and (sl == ['m["b"]'] if fx == 0 else (not sl if kt == "string" else True)), (sl, ex.get("x"), errs))
    print("[57 B] 칸 이름 = 정규 글, 입력 열쇠는 어느 꼴이든 그 칸")
    sl, _ex, _e = run(RD, "R", "f")
    check("x = m['a'] 의 칸 이름 m[\"a\"](정규 글)", sl == ['m["a"]'], sl)
    for k in ('m["a"]', "m['a']", 'm["\\x61"]'):
        sl, ex, errs = run(RD, "R", "f", {k: {"t": "interval", "lo": "5", "hi": "5"}})
        check("입력 열쇠 %s = 5 → x = 5" % k, ex.get("x") == "[5,5]" and not errs, (ex.get("x"), errs))
    print("[57 C] bytes32 상수 P = 'P' 와 리터럴 \"P\" — 한 칸")
    sl, _ex, _e = run(PAP, "P2", "g")
    sl2, _ex, _e = run(PAP, "P2", "g2")
    check("g(a[P]) 와 g2(a[\"P\"]) 의 칸 이름이 같다 — a[\"P\"]", sl == sl2 == ['a["P"]'], (sl, sl2))
    sl, ex, errs = run(PAP, "P2", "h", {"x": {"t": "address", "id": "0xB2"}})
    check("h: a[\"P\"] = x 뒤 r = a[P] = x(forge 0xB2), 칸 a[\"P\"] 없음", ex.get("r") == "address({178})" and "a[\"P\"]" not in sl and not errs,
          (sl, ex.get("r"), errs))
    for k in ('a["P"]', "a['P']"):
        sl, ex, errs = run(PAP, "P2", "g", {k: {"t": "address", "id": "0xC3"}})
        check("g: 칸 %s = 0xC3 → r = a[P] = 0xC3" % k, ex.get("r") == "address({195})" and not errs, (ex.get("r"), errs))
    print("[57 D] 되읽기 — 엔진이 낸 칸 이름(정규 글)을 그대로 입력 줄로 다시 넣으면 같은 칸에 들어간다(검증 67 절)")
    for n, src_key, want_name in RR:
        src = RR_SRC % src_key
        sl, _ex, _e = run(src, "R", "f")
        check("%s: x = m[%s] 의 칸 이름 = %s" % (n, src_key, want_name), sl == [want_name], sl)
        if len(sl) == 1:
            sl2, ex, errs = run(src, "R", "f", {sl[0]: {"t": "interval", "lo": "5", "hi": "5"}})
            check("%s: 그 이름 %s = 5 를 다시 넣으면 x = 5" % (n, sl[0]), ex.get("x") == "[5,5]" and not errs, (ex.get("x"), errs))
    print("[58] 들어가지 않는 호출이 돌려준 storage 참조 — 전용 예외")
    from Utils.Errors import SkippedCallStorageRef
    for why, src in SK.items():
        got = None
        try:
            run(src, "C", "f", {"k": {"t": "interval", "lo": "3", "hi": "3"}})
        except Exception as e:              # noqa: BLE001
            got = e
        check("%s: SkippedCallStorageRef(why = %s)" % (why, why), isinstance(got, SkippedCallStorageRef) and got.why == why,
              "%s: %s" % (type(got).__name__, str(got)[:200]))
        # 생성기(gen_cases)는 예외 타입으로 가른다 — 까닭 skipped_call_storage_ref(감사 §8-6 의 7 과 같은 이름), engine_error 가 아님
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "evaluation", "Dataset"))
        import gen_cases as G
        check("%s: 생성기 _skipped_ref 가 그 예외를 알아본다(사슬 __cause__ 포함)" % why,
              G._skipped_ref(got) is got and G._skipped_ref(ValueError("x")) is None, type(got).__name__)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
