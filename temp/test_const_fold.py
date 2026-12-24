# -*- coding: utf-8 -*-
"""(2026-12-24, VERIFY_I §81 (나) — 사용자 "응 그렇게 고치고 상수식 접기도 같이 해줘")
칸 이름 안의 상수식 접기와 정수 글 꼴 — 칸 도출(Analyzer/StartFlow)과 생성기(evaluation/Dataset/ast_conds.render)가 같은 함수(Utils/ConstFold)를 쓴다.
규칙은 Utils/ConstFold.py 머리말. 이 시험이 보는 것:
  [엔진] 칸 이름 — 대입으로 생긴 상수식은 그 노드의 타입 규칙(`t = 7; g[t / 2 * 2]` → g[6]), 소스 리터럴끼리는 solc int_const(`g[7 / 2 * 2]` →
    g[7], `2**256 - 1`, `1 << 4`), 16진 정수 열쇠 = 10진(`g[0x10]`·`t = 0x0f; g[t + 1]` → g[16]), bytes32 열쇠는 16진 그대로, constant 이름은
    접지 않음(g[KC + 1]), 리터럴로 묶인 callee 파라미터(`_at(0)` 의 g[i + 1] → g[1]), 중첩 열쇠(g[h[1]]), 시프트는 폭으로 자름(uint8 255 << 4
    → 240), 부호 있는 / 는 0 쪽(-7 / 2 → -3), 단항 -(gi[-5]), (가)를 고친 뒤의 누적(`s.a += 1; s.a += 2` → g[3], 반복 안 선언 → g[1]),
    감기는 결과는 접지 않음(unchecked uint8 255 + 1 → g[255 + 1] 글 그대로 — forge 는 g[0]).
  [실행] 그 칸에 넣은 값을 해석기가 읽는다(forge 실측, IQDebug_w23_aux/forge_cf — src/CF.sol 은 temp/const_fold/CF.sol 과 같은 글).
  [생성기] render 가 같은 글을 낸다(require 의 왼쪽 `g[…] > 0`). 대상 함수 안 지역(진입 시점 칸이 아님)은 render 가 원래 그리지 않으므로(None)
    같은 꼴을 리터럴로 묶인 callee 파라미터로 다시 본다(calleeDiv·Hex·Signed·Neg·Shift·Nested).
  남는 것(코어, 이 고침 밖): 해석기는 넘치는 << 를 폭으로 자르지 않고 TOP 으로 본다(건전·정밀하지 않음) — uint8 255 << 4 의 칸 g[240] 에 넣은
    값을 쓰지 못한다. 앞 판 칸 이름 g[255 << 4] 는 글대로 계산하면 4080 이라 다른 칸을 가리켰다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_const_fold.py"""
import contextlib, io, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = open(os.path.join(ROOT, "temp", "const_fold", "CF.sol"), encoding="utf-8").read()
SOLC = SP.SOLC_DIR / "solc-0.8.38.exe"
MAX = str(2 ** 256 - 1)
B22 = "0x22" + "00" * 31
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


def _iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def session(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="CF", func=fn)
        st = s.structure(contract="CF", func=fn)
    return s, sorted(d.key for d in st.debug_slots if d.kind == "StateVar")


def run(s, fn, vals):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(vals, contract="CF", func=fn)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
    return str(ex.get("y")), errs


# (함수, 칸 이름(엔진·생성기 공통 기대), 그 밖에 있어야 할 칸, 입력(칸 → 값), 기대 y(forge) | None = 실행 안 봄, render 기대(None = 그리지 않음))
CASES = [
    ("litDiv", "g[7]", [], {}, 107, "g[7]"),
    ("litMax", "g[%s]" % MAX, [], {}, 9, "g[%s]" % MAX),
    ("litEther", "g[1000000000000000000]", [], {}, 8, "g[1000000000000000000]"),
    ("litSci", "g[1000]", [], {}, 10, "g[1000]"),
    ("litShift", "g[16]", [], {}, 116, "g[16]"),
    ("hexKey", "g[16]", [], {}, 116, "g[16]"),
    ("hexOp", "g[16]", [], {}, 116, None),
    ("assignDiv", "g[6]", [], {}, 106, None),
    ("accumConst", "g[3]", [], {}, 103, None),
    ("loopDecl", "g[1]", [], {"n": _iv(1)}, ("in", 101), None),
    ("incr", "g[1]", [], {}, 101, None),
    ("constName", "g[KC + 1]", [], {}, 108, "g[KC + 1]"),
    ("calleeParam", "g[1]", [], {}, 101, "g[1]"),
    ("nestedKey", "g[h[1]]", ["h[1]"], {"h[1]": _iv(5)}, 105, None),
    ("shiftTrunc", "g[240]", [], {}, ("in", 140), None),
    ("signedDiv", "gi[-3]", [], {}, 33, None),
    ("negUnary", "gi[-5]", [], {}, 55, None),
    ("wrapKeep", "g[255 + 1]", [], None, None, None),
    ("bytesKey", "gb[%s]" % B22, [], {}, 22, "gb[%s]" % B22),
    ("calleeDiv", "g[6]", [], {}, 106, "g[6]"),
    ("calleeHex", "g[16]", [], {}, 116, "g[16]"),
    ("calleeSigned", "gi[-3]", [], {}, 33, "gi[-3]"),
    ("calleeNeg", "gi[-5]", [], {}, 55, "gi[-5]"),
    ("calleeShift", "g[240]", [], {}, ("in", 140), "g[240]"),
    ("calleeNested", "g[h[1]]", ["h[1]"], {"h[1]": _iv(5)}, 105, "g[h[1]]"),
]
VAL = {"litDiv": 107, "litMax": 9, "litEther": 8, "litSci": 10, "litShift": 116, "hexKey": 116, "hexOp": 116, "assignDiv": 106,
       "accumConst": 103, "loopDecl": 101, "incr": 101, "constName": 108, "calleeParam": 101, "nestedKey": 105, "shiftTrunc": 140,
       "signedDiv": 33, "negUnary": 55, "bytesKey": 22, "calleeDiv": 106, "calleeHex": 116, "calleeSigned": 33, "calleeNeg": 55,
       "calleeShift": 140, "calleeNested": 105}


def render_of(ast, fn):
    """fn 의 첫 비교 `X > 0` 의 왼쪽을 render 한 글 — 비교가 없으면 None."""
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == "CF")
    w = AC.Walk(ast, fd, ast.contracts["CF"][0])
    cs = [c for c in w.comparisons if c["op"] == ">"]
    return w.render(*cs[0]["l"]) if cs else None


def main():
    print("[엔진] 칸 이름 + 실행 값(forge 실측)")
    for fn, name, more, vals, want, _r in CASES:
        try:
            s, ks = session(fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: 칸 %s%s" % (fn, name, "".join(", " + m for m in more)), name in ks and all(m in ks for m in more), ks)
        if want is None:
            continue
        inp = dict(vals)
        inp[name] = _iv(VAL[fn])
        try:
            got, errs = run(s, fn, inp)
        except Exception as e:      # noqa: BLE001
            check("%s: 실행 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        if isinstance(want, tuple):
            # 해석기가 정밀하지 않은 꼴 — forge 값이 해석기의 구간 안(건전)이면 된다: 넘치는 << 는 감지 않고 TOP(Domain/Interval.shift),
            #   반복의 y 누적은 넓힘
            lo, hi = (int(x) for x in got.strip("[]").split(",")) if got.startswith("[") else (None, None)
            check("%s: 실행 y 는 forge 실측 %d 를 담는다(해석기 구간 %s)" % (fn, want[1], got),
                  lo is not None and lo <= want[1] <= hi and not errs, (got, errs))
            continue
        check("%s: 실행 y = %d(forge 실측)" % (fn, want), got == "[%d,%d]" % (want, want) and not errs, (got, errs))
    print("[생성기] render 가 엔진과 같은 글")
    u = SP.compile_unit({"T.sol": SRC}, SOLC)
    if u.out is None:
        check("solc 컴파일", False, u.err)
    else:
        ast = AC.Ast(u.out, {"T.sol": SRC.encode()})
        for fn, name, _m, _v, _w, rexp in CASES:
            got = render_of(ast, fn)
            check("%s: render = %s" % (fn, rexp), got == rexp, got)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
