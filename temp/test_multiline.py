# -*- coding: utf-8 -*-
"""여러 줄 헤더(`_insert_lines` 시작 줄 배치)·조건 수정(`modify`)·import 레코드 회귀 (2026-11-06).
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_multiline.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api
from Dependencies.main import slice_solidity
from Utils.Errors import SourceError

fails = 0
def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "  " + str(extra)))
    fails += 0 if ok else 1

HEAD = ("contract C {\n    uint256 public total;\n"
        "    function g(uint256 a, uint256 b, uint256 c) public pure returns (uint256) {\n        return a + b + c;\n    }\n"
        "    function f(uint256 n) public {\n")
def wrap(b):
    return HEAD + "\n".join("        " + x for x in b.split("\n")) + "\n    }\n}"
V = {"n": {"t": "interval", "lo": "0", "hi": "10"}, "total": {"t": "interval", "lo": "0", "hi": "0"}}

def session(src, files=None):
    s = engine_api.EngineSession()
    if files is not None:
        # (2026-12-04) solc 게이트(2026-11-24) 뒤로 import 한 파일이 실제로 있어야 컴파일된다 — 의존성 원본을 직접 준다
        import solc_gate
        s._solc_project = solc_gate.Project(files=files)
    s.analyze_source(src, contract="C", func="f")
    return s

# (B-2026-12-15-419) 사례 → 거를 이름(공백으로 나눔, 비면 거르지 않음). 소스를 읽고 손으로 정했다 — 칸 도출 결과를 옮겨 적은 것이 아니다.
EXPECT_DROP = {
    'if 3줄': '',
    'if 2줄': 'total',
    'else if 3줄': 'total',
    '연속 else if': 'total',
    'while 3줄': 'n total',
    'for 5줄': 'n',
    '호출 여러 줄': 'total',
    '본문 추가': '',
    '조건 수정': '',
    'else if 조건 수정': '',
    '앞에 추가': 'total',
    'import': 'total',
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


def total(s):
    # (B-2026-12-15-413, VERIFY_I §132·§133) 칸인 입력만 넣는다 — v23 뒤 쓰기만 하는 `total`·읽지 않는 `n` 은 칸이 아니라,
    # 예전엔 넣은 열쇠가 모두 거부된 호출(17 가운데 2)이 해석 없이 빈 상태끼리 견줘 통과했다
    vals = V if OLD else drop_expected(s, V)
    if OLD:
        ev = s.evaluate(V, contract="C", func="f")              # 그물 자리(옛 입력) — 감시의 제외 목록은 이 줄만
        if not any(n.state for n in ev.cfg.nodes):
            EMPTY.append(sorted(V))
    else:
        ev = s.evaluate(vals, contract="C", func="f")
    if [d for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"] or not any(n.state for n in ev.cfg.nodes):
        NOT_RAN.append(sorted(vals))
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("total"), ev

def quiet(fn):
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(b):
        return fn()

print("[1] 여러 줄 문장 = 한 줄 문장, 조건 노드 줄 = 원본 줄")
CASES = [
    ("if 3줄", "if (\n    n > 5\n) {\n    total = 1;\n}\ntotal = total + 2;", "if (n > 5) {\ntotal = 1;\n}\ntotal = total + 2;"),
    ("if 2줄", "if (n > 5 &&\n    n < 9) {\n    total = 1;\n}", "if (n > 5 && n < 9) {\ntotal = 1;\n}"),
    ("else if 3줄", "if (n > 8) {\n    total = 1;\n} else if (\n    n > 5\n) {\n    total = 2;\n} else {\n    total = 3;\n}", "if (n > 8) {\ntotal = 1;\n} else if (n > 5) {\ntotal = 2;\n} else {\ntotal = 3;\n}"),
    ("연속 else if", "if (n > 8) {\n    total = 1;\n} else if (\n    n > 5\n) {\n    total = 2;\n} else if (\n    n > 3\n) {\n    total = 3;\n}", "if (n > 8) {\ntotal = 1;\n} else if (n > 5) {\ntotal = 2;\n} else if (n > 3) {\ntotal = 3;\n}"),
    ("while 3줄", "uint256 i = 0;\nwhile (\n    i < 3\n) {\n    i = i + 1;\n}\ntotal = i;", "uint256 i = 0;\nwhile (i < 3) {\ni = i + 1;\n}\ntotal = i;"),
    ("for 5줄", "for (\n    uint256 i = 0;\n    i < 3;\n    i++\n) {\n    total = total + 1;\n}", "for (uint256 i = 0; i < 3; i++) {\ntotal = total + 1;\n}"),
    ("호출 여러 줄", "total = g(\n    n,\n    1,\n    2\n);\ntotal = total + 1;", "total = g(n, 1, 2);\ntotal = total + 1;"),
]
for name, a, b in CASES:
    CUR = name
    src = wrap(a)
    got, ev = quiet(lambda: total(session(src)))
    want, _ = quiet(lambda: total(session(wrap(b))))
    check(name + " 값", got == want, (got, want))
    lines = src.split("\n")
    bad = [(n.name, lines[n.src_line - 1].strip()) for n in ev.cfg.nodes
           if "cond" in n.name and n.src_line > 0
           and not any(k in lines[n.src_line - 1] for k in ("if", "while", "for"))]
    check(name + " 조건 노드 줄", not bad, bad)

print("[2] 증분 편집 = 새 분석 (한 줄·여러 줄)")
EDITS = [
    ("본문 추가", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;", "if (n > 5) {\n    total = 1;\n    total = total + 1;\n}\ntotal = total + 2;"),
    ("조건 수정", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;", "if (n > 7) {\n    total = 1;\n}\ntotal = total + 2;"),
    ("else if 조건 수정", "if (n > 8) {\n    total = 1;\n} else if (n > 5) {\n    total = 2;\n}\ntotal = total + 1;", "if (n > 8) {\n    total = 1;\n} else if (n > 6) {\n    total = 2;\n}\ntotal = total + 1;"),
    ("앞에 추가", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;", "total = 9;\nif (n > 5) {\n    total = 1;\n}\ntotal = total + 2;"),
]
def multi(s):
    for c in ("5", "6", "7"):
        s = s.replace("if (n > %s) {" % c, "if (\n    n > %s\n) {" % c)
    return s
for mode, f in (("한 줄", lambda s: s), ("여러 줄", multi)):
    for name, a, b in EDITS:
        CUR = name
        def go():
            s = session(wrap(f(a)))
            s.update(wrap(f(b)))
            n = session(wrap(f(b)))
            return total(s)[0], total(n)[0], s._sa.full_code_lines == n._sa.full_code_lines
        got, want, same = quiet(go)
        check("%s %s 값" % (mode, name), got == want, (got, want))
        check("%s %s 저장소" % (mode, name), same)

check("[1]·[2] 해석이 모두 돌았다(B-413)", not NOT_RAN, NOT_RAN)
check("[1]·[2] 거른 이름 = 사례마다 정한 목록(B-419)", not DROP_BAD, DROP_BAD)
# (B-413 그물) 옛 입력(n·total 그대로)이면 해석 없이 끝나는 호출이 있다 — 옛 판이 헛통과였음
OLD = True
_n0 = len(NOT_RAN)
for name, a, b in CASES:
    quiet(lambda: (total(session(wrap(a))), total(session(wrap(b)))))
OLD = False
check("그물: 옛 입력이면 상태 없이 끝나는 호출이 있다", bool(EMPTY), len(EMPTY))
del NOT_RAN[_n0:]

print("[3] import 레코드")
def recs(body):
    return [r for r in slice_solidity(body) if r["code"].startswith("import")]
R = recs('import { A, B } from "./A.sol";\ncontract C {\n}')
check("named 한 줄", len(R) == 1 and (R[0]["startLine"], R[0]["endLine"]) == (1, 1), R)
R = recs('import {\n    A,\n    B\n} from "./A.sol";\ncontract C {\n}')
check("named 여러 줄", len(R) == 1 and (R[0]["startLine"], R[0]["endLine"]) == (1, 4)
      and R[0]["code"] == 'import { A, B } from "./A.sol";', R)
R = recs('import{A} from "./A.sol";\ncontract C {\n}')
check("공백 없는 import", R and R[0]["code"].startswith("import {"), R)
for name, src in (("{A as Z}", 'import { A as Z } from "./A.sol";'), ("* as X", 'import * as X from "./A.sol";'),
                  ('"x" as X', 'import "./A.sol" as X;')):
    try:
        slice_solidity(src)
        check("별칭 거부 " + name, False)
    except SourceError as e:
        check("별칭 거부 " + name, "별칭" in str(e), e)
try:
    slice_solidity('import "./as.sol";')
    check("경로 안 as 허용", True)
except SourceError as e:
    check("경로 안 as 허용", False, e)
try:
    slice_solidity('import "a.sol"; import "b.sol";')
    check("두 문장 거부", False)
except SourceError:
    check("두 문장 거부", True)
CUR = "import"
src = 'import {\n    A\n} from "./A.sol";\n' + wrap("total = n;")
got, _ = quiet(lambda: total(session(src, files={"A.sol": "contract A {}"})))
check("여러 줄 import 뒤 분석", got == "[0,10]", got)
check("[3] 해석이 돌았다(B-413)", not NOT_RAN, NOT_RAN)
check("[3] 거른 이름 = 사례마다 정한 목록(B-419)", not DROP_BAD, DROP_BAD)

print("실패 %d" % fails)
sys.exit(1 if fails else 0)
