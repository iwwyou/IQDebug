# -*- coding: utf-8 -*-
"""(2026-12-24, (라) 넓힘 — 사용자 결정 "그렇게 하자", VERIFY_I §73·76, LOG_impl I-218 이어서 114)
내부 함수가 돌려준 memory 를 칸 도출(StartFlow)이 따라간다 — 설계 2 절 7 의 "함수가 돌려준 memory 참조 = 모름" 을 넓힘.
  (가) 새 객체(선언·struct 생성식·storage 복사·사슬 `return _g()`·튜플 자리·대입·호출 결과의 멤버 `_f().a`)는 필드 값의 출처를 따라간다.
  (나) 받은 memory 파라미터를 돌려주면 인자의 별칭 — 결과에 쓰면 인자 쪽도 바뀐다(약하게: 그 필드는 이름 없음).
  (다) 모르면(callee 안에서도 별칭 TOP — 배열 원소) ★ — 예전과 같다.
  여러 return 길은 모은다: 이름 둘이면 이름 없음, 별칭 길과 새 객체 길이 섞이면 별칭 쪽 쓰기가 남는다.
  `this.f()` 는 외부 호출 — 돌려준 memory 는 ABI 사본이라 인자의 별칭이 아니다.
  함수 꼴 칸 자격은 그대로: 컨트랙트 타입 수신자(27-34)·view/pure 가 아닌 함수(M5)는 IReturn 칸 없음, using-for 라이브러리 호출은 IReturn 이 아니다 —
  이름만 붙는다(앞 판 `<?>.latest()` → `IO(tokAddr).latest()`).
  (2026-12-26 통째 고침 — IRETURN_NAME_DEFECT 2 판, LOG_impl I-218 이어서 181–) 칸 글에서 주소에 대한 interface 캐스트를 지운다:
  `IO(tokAddr).latest()` → `tokAddr.latest()`, `IO(sm[key].tok).latest()` → `sm[key].tok.latest()`. 받는 쪽 주소는 내부 함수가 memory 를
  만들 때(조회 밖) 읽으므로 그 칸(tokAddr·sm[key].tok·key)은 남는다(설계 2.2, 검증 회신 (가) — 사용자에게 따로 올림).
[파일 수준] 같은 시험이 찾은 결함(같은 묶음에서 고침): 칸 도출의 타입 표가 파일 수준 struct·enum 을 몰라 `C(sa, 4)`(파일 수준 C)를 모르는 객체로,
  `E(se)`(파일 수준 enum)를 모르는 호출로 봤다 — 컨트랙트 안 enum 과 같은 꼴이 되어야 한다.
실행 값의 기대는 forge 실측(IQDebug_w23_aux/forge_ra — src/RA.sol 은 temp/ra_widen/RA.sol 과 같은 글, test/RA.t.sol 7 개 통과).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_ra_widen.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

SRC = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ra_widen", "RA.sol"), encoding="utf-8").read()
fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


def _iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def _b(v):
    return {"t": "bool", "v": "true" if v else "false"}


def session(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="RA", func=fn)
        st = s.structure(contract="RA", func=fn)
    return s, sorted((d.kind, d.key) for d in st.debug_slots)


def run(s, fn, vals, outs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(vals, contract="RA", func=fn)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
    return tuple(str(ex.get(o)) for o in outs), errs


# (함수, 있어야 할 칸, 없어야 할 칸, 까닭, [(입력, 기대 출력들 — forge 실측)], 출력 이름)
CASES = [
    ("newLocal", [("StateVar", "g[sa]")], [("StateVar", "g")], "(가) 지역 새 객체를 돌려줌 — c.a = sa",
     [({"sa": _iv(11), "g[sa]": _iv(111)}, (111,))], ("y",)),
    ("newNamed", [("StateVar", "g[sa]"), ("StateVar", "g[3]")], [("StateVar", "g")], "(가) 이름 있는 반환의 끝 도달 — c.a = sa, c.b = 3",
     [({"sa": _iv(11), "g[sa]": _iv(111), "g[3]": _iv(103)}, (214,))], ("y",)),
    ("newCtor", [("StateVar", "g[sa]"), ("StateVar", "g[4]")], [("StateVar", "g")], "(가) `return C(sa, 4)` 를 호출 결과의 멤버로 바로 읽음 `_mkCtor().a`",
     [({"sa": _iv(11), "g[sa]": _iv(111), "g[4]": _iv(104)}, (215,))], ("y",)),
    ("newCopy", [("StateVar", "g[cs[k].b]")], [("StateVar", "g")], "(가) storage 복사를 돌려줌 `return cs[k]`",
     [({"k": _iv(1), "cs[k].a": _iv(0), "cs[k].b": _iv(13), "g[cs[k].b]": _iv(113)}, (113,))], ("y",)),
    ("newChain", [("StateVar", "g[sa]")], [("StateVar", "g")], "(가) 사슬 `return _mkLocal()`",
     [({"sa": _iv(11), "g[sa]": _iv(111)}, (111,))], ("y",)),
    ("newTuple", [("StateVar", "g[sa]")], [("StateVar", "g")], "(가) 튜플의 memory 자리 `(C memory c, uint256 n) = _pair()`",
     [({"sa": _iv(11), "g[sa]": _iv(111)}, (112,))], ("y",)),
    ("newAssign", [("StateVar", "g[sa]")], [("StateVar", "g")], "(가) 선언 뒤 대입 `c = _mkLocal()`",
     [({"sa": _iv(11), "g[sa]": _iv(111)}, (111,))], ("y",)),
    ("aliasRet", [("StateVar", "g[9]"), ("StateVar", "g")], [("StateVar", "g[q.b]"), ("StateVar", "g[r.a]")],
     "(나) 받은 파라미터를 돌려줌 — r.a = 9(callee 가 씀), r.b = 5 가 q.b 에 닿을 수 있어 g[q.b] 이름 없음(전체 칸 g)",
     [({"q.a": _iv(1), "q.b": _iv(21), "g[9]": _iv(109), "g[5]": _iv(105)}, (109, 105))], ("y", "w")),
    ("unknownRet", [("StateVar", "g")], [("StateVar", "g[xs[0].a]")], "(다) 배열 원소를 돌려줌 — 모름(★), 예전과 같다",
     [({"xs[0].a": _iv(2), "g[2]": _iv(102)}, (102,))], ("y",)),
    ("twoPaths", [("StateVar", "g"), ("StateVar", "sa"), ("StateVar", "sb")], [("StateVar", "g[sa]"), ("StateVar", "g[sb]")],
     "return 길 둘 — c.a ∈ {sa, sb} 는 시작 식 하나가 아니라 이름 없음(DECISIONS 55)",
     [({"f": _b(True), "sa": _iv(11), "sb": _iv(12), "g[11]": _iv(111), "g[12]": _iv(112)}, (111,)),
      ({"f": _b(False), "sa": _iv(11), "sb": _iv(12), "g[11]": _iv(111), "g[12]": _iv(112)}, (112,))], ("y",)),
    ("pickPaths", [("StateVar", "g")], [("StateVar", "g[q.b]"), ("StateVar", "g[7]")],
     "return 길 둘(별칭·새 객체) — r 은 q 일 수 있어 r.b = 6 이 q.b 에 닿는다, r.a ∈ {q.a, 7}",
     [({"q.a": _iv(1), "q.b": _iv(21), "f": _b(True), "g[1]": _iv(101), "g[6]": _iv(106), "g[7]": _iv(107), "g[21]": _iv(121)}, (101, 106)),
      ({"q.a": _iv(1), "q.b": _iv(21), "f": _b(False), "g[1]": _iv(101), "g[6]": _iv(106), "g[7]": _iv(107), "g[21]": _iv(121)}, (107, 121))],
     ("y", "w")),
    ("extCopy", [("StateVar", "g[9]"), ("StateVar", "g[q.b]")], [("StateVar", "g")],
     "`this.idExt(q)` 는 ABI 사본 — r.b = 5 는 q.b 에 닿지 않는다(g[q.b] 이름 있음)",
     [({"q.a": _iv(1), "q.b": _iv(21), "g[9]": _iv(109), "g[q.b]": _iv(121)}, (109, 121))], ("y", "w")),
    ("recvNew", [("IReturn", "tokAddr.latest()")], [("IReturn", "<?>.latest()")], "(가) 받는 쪽 주소가 새 객체의 필드 — 이름 붙은 IReturn 칸",
     [({"tokAddr.latest()": _iv(42)}, (42,))], ("y",)),
    ("recvPtr", [("IReturn", "sm[key].tok.latest()")], [("IReturn", "<?>.latest()")],
     "(가) callee 의 storage 포인터 파라미터를 지난 필드 — 이름 붙은 IReturn 칸",
     [({"key": _iv(1), "sm[key].tok.latest()": _iv(42)}, (42,))], ("y",)),
    ("usingFor", [("StateVar", "g[sa + 1]")], [("StateVar", "g")], "using-for 라이브러리 호출 `c.a.inc()` 는 따라 들어간다 — IReturn 아님",
     [({"sa": _iv(11), "g[sa + 1]": _iv(112)}, (112,))], ("y",)),
    ("ctorLocal", [("StateVar", "g[sa]"), ("StateVar", "g[4]")], [("StateVar", "g")], "[파일 수준] 파일 수준 struct 의 생성식 `C(sa, 4)`",
     [({"sa": _iv(11), "g[sa]": _iv(111), "g[4]": _iv(104)}, (215,))], ("y",)),
    ("enumFile", [("StateVar", "g[uint256(E(se))]")], [("StateVar", "g")], "[파일 수준] 파일 수준 enum 형변환 `E(se)` — 컨트랙트 안 enum 과 같은 꼴",
     [({"se": _iv(1), "g[uint256(E(se))]": _iv(101)}, (101,))], ("y",)),
    ("enumContract", [("StateVar", "g[uint256(E2(se))]")], [("StateVar", "g")], "[파일 수준] 대조 — 컨트랙트 안 enum",
     [({"se": _iv(1), "g[uint256(E2(se))]": _iv(101)}, (101,))], ("y",)),
]

# 함수 꼴 칸 자격은 그대로 — IReturn 칸이 없어야 한다(앞 판도 없었다)
REJECT = [("recvContract", "컨트랙트 타입 수신자 `c.k.get()`(27-34)"),
          ("recvNonView", "view·pure 가 아닌 함수 `IO(c.tok).poke()`(M5)"),
          ("usingFor", "using-for 라이브러리 함수 `c.a.inc()`")]


def main():
    print("[(라)] 내부 함수가 돌려준 memory 를 따라가는 칸 이름 + 실행 값(forge 실측)")
    for fn, must, mustnot, why, runs, outs in CASES:
        try:
            s, ks = session(fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: 칸 %s 있음, %s 없음 — %s" % (fn, [k for _c, k in must], [k for _c, k in mustnot], why),
              all(m in ks for m in must) and not any(m in ks for m in mustnot), ks)
        for vals, want in runs:
            try:
                got, errs = run(s, fn, vals, outs)
            except Exception as e:      # noqa: BLE001
                check("%s: 실행 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
                continue
            exp = tuple("[%d,%d]" % (w, w) for w in want)
            check("%s: 실행 %s = %s(forge 실측)%s" % (fn, outs, want, "" if "f" not in vals else " f=%s" % vals["f"]["v"]),
                  got == exp and not errs, (got, errs))
    print("[(라)] 함수 꼴 칸 자격은 그대로 — 이름만 붙는다")
    for fn, why in REJECT:
        try:
            _s, ks = session(fn)
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))
            continue
        check("%s: IReturn 칸 없음 — %s" % (fn, why), not any(c == "IReturn" for c, _k in ks), ks)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
