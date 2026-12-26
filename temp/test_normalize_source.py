# -*- coding: utf-8 -*-
"""evaluation/Dataset/normalize_source.py + 합친 문장 게이트 회귀.

각 무중괄호 형태를 정규화해 엔진에 넣고, 손으로 쓴 중괄호 버전과 EXIT 값이 같은지 본다.
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_normalize_source.py
"""
import contextlib, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "Dataset")]
import engine_api
from Dependencies.main import slice_solidity
from Utils.Errors import SourceError
from normalize_source import blank_comments, find_braceless, normalize

fails = 0
def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "  " + str(extra)))
    fails += 0 if ok else 1

def wrap(b):
    return ("contract C {\n    uint256 public total;\n    function f(uint256 n) public {\n"
            + "\n".join("        " + x for x in b.split("\n")) + "\n    }\n}\n")

# (B-2026-12-15-419) 사례 → 거를 이름(공백으로 나눔, 비면 거르지 않음). 소스를 읽고 손으로 정했다 — 칸 도출 결과를 옮겨 적은 것이 아니다.
EXPECT_DROP = {
    '같은 줄 if': 'total',
    '다음 줄 if': '',
    '다음 줄 if/else': 'total',
    '한 줄 if/else': 'total',
    'if 같은 줄 + else 다음 줄': 'total',
    '다음 줄 for': 'n',
    '다음 줄 while': 'n total',
    '중첩': '',
    'dangling else': 'total',
    'for 안 if': '',
    'else 줄바꿈 if': 'total',
    '여러 줄 본문': '',
    '헤더-본문 사이 주석': '',
    '본문 return': 'total',
    '중괄호 then, 무중괄호 else': 'total',
    'else if 무중괄호': 'total',
    '한 줄 if 블록': 'total',
    '한 줄 if/else 블록': 'total',
    '한 줄 unchecked': 'total',
    '한 줄 다중 문장': 'total',
    '한 줄 for 블록': 'n',
    '닫는 괄호 앞 문장': 'total',
    '중첩 한 줄': 'total',
    '무중괄호 + 한 줄 블록': '',
}
REASON = {"total": "시작 값을 읽지 않음 — 모든 길에서 쓰기가 먼저이거나 읽지 않는다(쓰기만 하는 자리, DECISIONS 56)",
          "n": "읽지 않는 파라미터(DECISIONS 55)"}
DROP_BAD = []      # (사례, 실제 칸 아님, 기대) — 비어야 한다
CUR = None         # 지금 사례 이름(호출 앞에서 정함)


def drop_expected(s, vals):
    """(B-2026-12-15-419, VERIFY_I §136 2) 사례마다 정한 이름(EXPECT_DROP)만 거른다. 실제 칸 아님 집합(match_slot None)이 그 목록과
    다르면 DROP_BAD 에 적는다 — 칸 도출 결함으로 칸이 사라지면 그 이름은 거르지 않고 넣으므로 엔진이 거부하고 감시에 남는다."""
    want = set(EXPECT_DROP.get(CUR, "").split())
    got = {k for k in vals if s.match_slot(k) is None}
    if CUR not in EXPECT_DROP or got != want or not want <= set(REASON):
        DROP_BAD.append((CUR, sorted(got), sorted(want)))
    return {k: v for k, v in vals.items() if k not in want}


OLD = False        # (B-2026-12-15-413) 그물: True 면 옛 입력 그대로
NOT_RAN = []       # 해석이 돌지 않은 evaluate(진단 오류 또는 상태 없음)
EMPTY = []         # (B-414) 그물: 옛 입력으로 상태 없이 끝난 evaluate
INP = {"n": {"t": "interval", "lo": "0", "hi": "10"}, "total": {"t": "interval", "lo": "0", "hi": "0"}}


def run(src):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            s = engine_api.EngineSession()
            st = s.analyze_source(src, contract="C", func="f")
            if st.diagnostics:
                return "진단: " + str(getattr(st.diagnostics[0], "message", st.diagnostics[0]))
            # (B-2026-12-15-413, VERIFY_I §132·§133) 칸인 입력만 넣는다 — v23 뒤 쓰기만 하는 `total`·읽지 않는 `n` 은 칸이 아니라,
            # 예전엔 넣은 열쇠가 모두 거부된 호출(36 가운데 2)이 해석 없이 None 끼리 견줘 통과했다
            vals = INP if OLD else drop_expected(s, INP)
            if OLD:
                ev = s.evaluate(INP, contract="C", func="f")      # 그물 자리(옛 입력) — 감시의 제외 목록은 이 줄만
                if not any(n.state for n in ev.cfg.nodes):
                    EMPTY.append(src.count("\n"))
            else:
                ev = s.evaluate(vals, contract="C", func="f")
            if [d for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"] or not any(n.state for n in ev.cfg.nodes):
                NOT_RAN.append((src.count("\n"), sorted(vals)))
        return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("total")
    except Exception as e:
        return "예외 %s: %s" % (type(e).__name__, str(e)[:90])

print("[1] 무중괄호 → 중괄호 버전과 동치")
PAIRS = [
    ("같은 줄 if", "if (n > 5) total = 1;", "if (n > 5) {\ntotal = 1;\n}"),
    ("다음 줄 if", "if (n > 5)\n    total = 1;\ntotal = total + 2;", "if (n > 5) {\ntotal = 1;\n}\ntotal = total + 2;"),
    ("다음 줄 if/else", "if (n > 5)\n    total = 1;\nelse\n    total = 2;", "if (n > 5) {\ntotal = 1;\n} else {\ntotal = 2;\n}"),
    ("한 줄 if/else", "if (n > 5) total = 1; else total = 2;", "if (n > 5) {\ntotal = 1;\n} else {\ntotal = 2;\n}"),
    ("if 같은 줄 + else 다음 줄", "if (n > 5) total = 1;\nelse total = 2;", "if (n > 5) {\ntotal = 1;\n} else {\ntotal = 2;\n}"),
    ("다음 줄 for", "for (uint256 i = 0; i < 3; i++)\n    total = total + 1;\ntotal = total + 5;", "for (uint256 i = 0; i < 3; i++) {\ntotal = total + 1;\n}\ntotal = total + 5;"),
    ("다음 줄 while", "uint256 i = 0;\nwhile (i < 3)\n    i = i + 1;\ntotal = i;", "uint256 i = 0;\nwhile (i < 3) {\ni = i + 1;\n}\ntotal = i;"),
    ("중첩", "if (n > 5)\n    if (n > 7)\n        total = 1;\ntotal = total + 2;", "if (n > 5) {\nif (n > 7) {\ntotal = 1;\n}\n}\ntotal = total + 2;"),
    ("dangling else", "if (n > 5)\n    if (n > 7)\n        total = 1;\n    else\n        total = 2;", "if (n > 5) {\nif (n > 7) {\ntotal = 1;\n} else {\ntotal = 2;\n}\n}"),
    ("for 안 if", "for (uint256 i = 0; i < 3; i++)\n    if (n > 5)\n        total = total + 1;", "for (uint256 i = 0; i < 3; i++) {\nif (n > 5) {\ntotal = total + 1;\n}\n}"),
    ("else 줄바꿈 if", "if (n > 7)\n    total = 1;\nelse\n    if (n > 5)\n        total = 2;", "if (n > 7) {\ntotal = 1;\n} else if (n > 5) {\ntotal = 2;\n}"),
    ("여러 줄 본문", "if (n > 5)\n    total = n +\n        1;\ntotal = total + 2;", "if (n > 5) {\ntotal = n + 1;\n}\ntotal = total + 2;"),
    ("헤더-본문 사이 주석", "if (n > 5)\n    // comment\n    total = 1;\ntotal = total + 2;", "if (n > 5) {\ntotal = 1;\n}\ntotal = total + 2;"),
    ("본문 return", "if (n > 5)\n    return;\ntotal = 1;", "if (n > 5) {\nreturn;\n}\ntotal = 1;"),
    ("중괄호 then, 무중괄호 else", "if (n > 5) {\n    total = 1;\n} else\n    total = 2;", "if (n > 5) {\ntotal = 1;\n} else {\ntotal = 2;\n}"),
    ("else if 무중괄호", "if (n > 7) total = 1;\nelse if (n > 5) total = 2;\nelse total = 3;", "if (n > 7) {\ntotal = 1;\n} else if (n > 5) {\ntotal = 2;\n} else {\ntotal = 3;\n}"),
]
for name, a, b in PAIRS:
    CUR = name
    got, want = run(normalize(wrap(a)).text), run(wrap(b))
    check(name, got == want and not str(got).startswith(("진단", "예외")), (got, want))

print("[1b] 한 줄 블록 → 펼친 버전과 동치 (2026-11-13)")
ONE_LINE = [
    ("한 줄 if 블록", "if (n > 5) { total = 1; total = total + 1; }", "if (n > 5) {\ntotal = 1;\ntotal = total + 1;\n}"),
    ("한 줄 if/else 블록", "if (n > 5) { total = 1; } else { total = 2; }", "if (n > 5) {\ntotal = 1;\n} else {\ntotal = 2;\n}"),
    ("한 줄 unchecked", "unchecked { total = n + 1; }", "unchecked {\ntotal = n + 1;\n}"),
    ("한 줄 다중 문장", "total = 1; total = total + n;", "total = 1;\ntotal = total + n;"),
    ("한 줄 for 블록", "for (uint256 i = 0; i < 3; i++) { total = total + 1; }", "for (uint256 i = 0; i < 3; i++) {\ntotal = total + 1;\n}"),
    ("닫는 괄호 앞 문장", "if (n > 5) {\ntotal = 1; }", "if (n > 5) {\ntotal = 1;\n}"),
    ("중첩 한 줄", "if (n > 5) { if (n > 7) { total = 1; } }", "if (n > 5) {\nif (n > 7) {\ntotal = 1;\n}\n}"),
    ("무중괄호 + 한 줄 블록", "if (n > 5) for (uint256 i = 0; i < 2; i++) { total = total + 1; }",
     "if (n > 5) {\nfor (uint256 i = 0; i < 2; i++) {\ntotal = total + 1;\n}\n}"),
]
for name, a, b in ONE_LINE:
    CUR = name
    got, want = run(normalize(wrap(a)).text), run(wrap(b))
    check(name, got == want and not str(got).startswith(("진단", "예외")), (got, want))
for name, src in (("한 줄 함수", "contract C {\n    uint256 public total;\n    function f(uint256 n) public { total = n; }\n}\n"),
                  ("한 줄 enum/struct", "contract C {\n    enum E {A, B}\n    struct S { uint256 a; uint256 b; }\n"
                   "    uint256 public total;\n    function f(uint256 n) public {\n        total = n;\n    }\n}\n"),
                  ("한 줄 modifier·try·assembly", "contract C {\n    uint256 public total;\n    modifier m() { _; }\n"
                   "    function g() external {}\n    function f(uint256 n) public m {\n        try this.g() {} catch {}\n"
                   "        assembly { n := add(n, 1) }\n        total = n;\n    }\n}\n")):
    out = normalize(src).text
    try:
        slice_solidity(out); check(name + " 슬라이스 통과", True)
    except SourceError as e:
        check(name + " 슬라이스 통과", False, e)
    check(name + " 멱등", normalize(out).text == out)
check("호출 옵션·명명 인자 유지", normalize(wrap('(bool ok, ) = msg.sender.call{value: 0}("");\nemit E({a: 1});')).lines_split == 0)
check("Yul 문장 둘은 펼치지 않음", normalize(wrap("assembly { let y := add(n, 1) n := y }")).lines_split == 0)

check("[1]·[1b] 해석이 모두 돌았다(B-413)", not NOT_RAN, NOT_RAN)
check("[1]·[1b] 거른 이름 = 사례마다 정한 목록(B-419)", not DROP_BAD, DROP_BAD)
# (B-413 그물) 옛 입력(n·total 그대로)이면 해석 없이 끝나는 호출이 있다 — 옛 판이 헛통과였음
OLD = True
_n0 = len(NOT_RAN)
for name, a, b in PAIRS:
    run(wrap(b))
OLD = False
check("그물: 옛 입력이면 상태 없이 끝나는 호출이 있다", bool(EMPTY), len(EMPTY))
del NOT_RAN[_n0:]

print("[2] 주석·문자열·체인")
def body(s):
    return normalize(wrap(s)).text
check("문자열 안 //", '"http://x"' in body('string memory u = "http://x"; // tail'))
check("꼬리 주석 제거", "tail" not in body('total = 1; // tail') and "total = 1" in body('total = 1; // tail'))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
check("블록 주석 줄 보존", normalize("a\n/* x\ny */\nb\n").text == "a\n\n\nb\n", repr(normalize("a\n/* x\ny */\nb\n").text))
check("문자열 안 키워드 무시", normalize(wrap('string memory s = "if (x) y;";')).braces_inserted == 0)
check("주석 안 키워드 무시", normalize(wrap('// if (x) y;\ntotal = 1;')).braces_inserted == 0)
check("do-while 꼬리 제외", normalize(wrap("do {\n    total = 1;\n} while (n > 5);")).braces_inserted == 0)
check("else if 의 else 는 감싸지 않음", normalize(wrap("if (n > 1) {\n    total = 1;\n} else if (n > 5) {\n    total = 2;\n}")).braces_inserted == 0)
yul = "assembly {\n    if lt(n, 1) { revert(0, 0) }\n    for { } lt(n, 1) { } { }\n}"
check("assembly 제외", normalize(wrap(yul)).braces_inserted == 0)
check("멤버 이름 .if 제외", not find_braceless(blank_comments("x.if (a) b;")[1])[0])

print("[3] 줄 대응·멱등")
r = normalize("if (a)\n    b();\nc();\n")
check("줄 대응", [r.line_map[k] for k in sorted(r.line_map)][:4] == [1, 2, 2, 3], r.line_map)
for name, a, _ in PAIRS:
    once = normalize(wrap(a)).text
    if normalize(once).text != once:
        check("멱등 " + name, False)
check("멱등 전체", True)

print("[4] 게이트: 합친 문장")
for name, src in (("다음 줄 if", "if (n > 5)\n    total = 1;"), ("다음 줄 for", "for (uint256 i = 0; i < 3; i++)\n    total = 1;"),
                  ("다음 줄 else", "if (n > 5) {\n    total = 1;\n} else\n    total = 2;"), ("중첩 헤더", "if (n > 5)\n    if (n > 7) {\n        total = 1;\n    }")):
    try:
        slice_solidity(wrap(src)); check(name, False, "통과함")
    except SourceError as e:
        check(name, "입력 전제 위반" in str(e), e)
for name, src in (("여러 줄 호출", "total = uint256(\n    n\n);"), ("여러 줄 조건", "if (\n    n > 5\n) {\n    total = 1;\n}"),
                  ("여러 줄 for", "for (\n    uint256 i = 0;\n    i < 3;\n    i++\n) {\n    total = 1;\n}"), ("여러 줄 require", 'require(\n    n > 5,\n    "x;y"\n);')):
    try:
        slice_solidity(wrap(src)); check(name + " 허용", True)
    except SourceError as e:
        check(name + " 허용", False, e)

check("[2]–[4] 해석이 돌았다(B-413)", not NOT_RAN, NOT_RAN)
print("실패 %d" % fails)
sys.exit(1 if fails else 0)
