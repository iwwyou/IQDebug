# -*- coding: utf-8 -*-
"""do-while 본문 증분 편집 ≡ 새 분석 (2026-12-04, KNOWN_ISSUES I27, DECISIONS D2-31).

do-while 은 `B′; while (c) { B }` 로 펼친다(D2-28). B′ 는 B 의 사본이라, 증분 수술이 B 만 고치면 B′ 에 옛 문장이 남아
결과가 조용히 틀렸다(`t = 1` → `t = 7` 수정 뒤 증분 t=[1,7], 새 분석 [7,7]). 지금은 update 가 B′ 를 떼고(unpeel) 수술한 뒤
B 에서 다시 만든다(peel).

같은 최종 소스를 증분(update)과 새 분석(analyze)으로 만들어 비교한다:
  - EXIT 의 변수 값
  - 줄별 착지 노드 상태(navGraph 규칙 = test_nav_symmetry.NG)
  - S1–S4 (test_nav_symmetry.check)
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_do_while_incremental.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "temp")]
import engine_api
from Dependencies.main import slice_solidity
from test_nav_symmetry import NG, check as nav_check

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def W(body):
    return ("contract C {\n    uint256 public total;\n    function f(uint256 n) public {\n"
            + "\n".join("        " + x for x in body.split("\n")) + "\n    }\n}")


INP = {"n": {"t": "interval", "lo": "0", "hi": "0"}, "total": {"t": "interval", "lo": "0", "hi": "0"}}


def summarize(ev):
    cfg = ev.cfg
    ng = NG(cfg)
    by = {n.id: n for n in cfg.nodes}
    lines = {}
    for n in cfg.nodes:
        if n.display_line >= 0 and ng.is_landable(n):
            lines.setdefault(n.display_line, []).append(tuple(sorted(n.state.items())))
    return {"exit": dict(sorted(by[cfg.exit].state.items())),
            "lines": {k: sorted(v) for k, v in lines.items()},
            "nav": nav_check("", cfg)}


OLD = False      # (B-2026-12-15-413) 그물: True 면 옛 입력 그대로


# (B-2026-12-15-419) 사례 → 거를 이름(공백으로 나눔, 비면 거르지 않음). 소스를 읽고 손으로 정했다 — 칸 도출 결과를 옮겨 적은 것이 아니다.
EXPECT_DROP = {
    '본문 문장 수정': 'total',
    '본문 문장 추가': 'total',
    '본문 문장 삭제': 'total',
    '본문에 if + break 추가': 'total',
    '본문에 if + continue 추가': 'total',
    '본문의 if 삭제': 'total',
    'while 조건 수정': 'total',
    'do-while 뒤 문장 추가': 'total',
    '편집 두 번 연속': 'total',
    '중첩 do-while 안쪽 본문 수정': 'total',
    '중첩 do-while 바깥 본문 추가': 'total',
    '본문에 do-while 새로 추가': 'total',
    'for 안 do-while 본문 수정': 'n total',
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


def ran(ev):
    """해석이 돌았다 = 진단 오류 없음 + 상태가 채워진 노드가 있음."""
    return (not [d for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"]
            and any(n.state for n in ev.cfg.nodes))


def evaluate(s):
    vals = INP if OLD else drop_expected(s, INP)
    if OLD:
        ev = s.evaluate(INP, contract="C", func="f")                    # 그물 자리(옛 입력) — 감시의 제외 목록은 이 줄만
    else:
        ev = s.evaluate(vals, contract="C", func="f")
    out = summarize(ev)
    out["ran"], out["keys"] = ran(ev), sorted(vals)
    out["empty"] = not any(n.state for n in ev.cfg.nodes)
    return out


def run(steps):
    """steps = [소스0, 소스1, …] — 소스0 을 분석하고 나머지를 차례로 update. 마지막 소스의 새 분석과 비교."""
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(W(steps[0])), contract="C", func="f")
        rs = [s.update(W(x), contract="C", func="f") for x in steps[1:]]
        inc = evaluate(s)
        f = engine_api.EngineSession()
        f.analyze(slice_solidity(W(steps[-1])), contract="C", func="f")
        fresh = evaluate(f)
    return rs, inc, fresh


BASE = ("uint256 t = 0;\n"
        "do {\n"
        "    t = 1;\n"
        "    n++;\n"
        "} while (n < 3);\n"
        "total = t;")

CASES = {
    "본문 문장 수정": [BASE, BASE.replace("t = 1;", "t = 7;")],
    "본문 문장 추가": [BASE, BASE.replace("    n++;\n", "    n++;\n    t = 100;\n")],
    "본문 문장 삭제": [BASE, BASE.replace("    t = 1;\n", "")],
    "본문에 if + break 추가": [BASE, BASE.replace("    n++;\n", "    n++;\n    if (n > 1) {\n        break;\n    }\n")],
    "본문에 if + continue 추가": [BASE, BASE.replace("    t = 1;\n", "    if (n > 1) {\n        continue;\n    }\n    t = 1;\n")],
    "본문의 if 삭제": [BASE.replace("    n++;\n", "    n++;\n    if (n > 1) {\n        t = 5;\n    }\n"), BASE],
    "while 조건 수정": [BASE, BASE.replace("} while (n < 3);", "} while (n < 5);")],
    "do-while 뒤 문장 추가": [BASE, BASE + "\ntotal = total + 1;"],
    "편집 두 번 연속": [BASE, BASE.replace("t = 1;", "t = 7;"), BASE.replace("t = 1;", "t = 7;").replace("    n++;\n", "    n++;\n    t = t + 2;\n")],
    "중첩 do-while 안쪽 본문 수정": [
        ("uint256 t = 0;\nuint256 k = 0;\ndo {\n    k = 0;\n    do {\n        t = t + 1;\n        k++;\n    } while (k < 2);\n"
         "    n++;\n} while (n < 2);\ntotal = t;"),
        ("uint256 t = 0;\nuint256 k = 0;\ndo {\n    k = 0;\n    do {\n        t = t + 3;\n        k++;\n    } while (k < 2);\n"
         "    n++;\n} while (n < 2);\ntotal = t;")],
    "중첩 do-while 바깥 본문 추가": [
        ("uint256 t = 0;\nuint256 k = 0;\ndo {\n    k = 0;\n    do {\n        t = t + 1;\n        k++;\n    } while (k < 2);\n"
         "    n++;\n} while (n < 2);\ntotal = t;"),
        ("uint256 t = 0;\nuint256 k = 0;\ndo {\n    k = 0;\n    do {\n        t = t + 1;\n        k++;\n    } while (k < 2);\n"
         "    n++;\n    t = t + 10;\n} while (n < 2);\ntotal = t;")],
    "본문에 do-while 새로 추가": [BASE, BASE.replace("    n++;\n", "    n++;\n    do {\n        t = t + 1;\n    } while (t < 4);\n")],
    "for 안 do-while 본문 수정": [
        "uint256 t = 0;\nfor (uint256 i = 0; i < 2; i++) {\n    do {\n        t = t + 1;\n    } while (t < 2);\n}\ntotal = t;",
        "uint256 t = 0;\nfor (uint256 i = 0; i < 2; i++) {\n    do {\n        t = t + 5;\n    } while (t < 2);\n}\ntotal = t;"],
}


def main():
    for name, steps in CASES.items():
        try:
            global CUR
            CUR = name
            rs, inc, fresh = run(steps)
        except Exception as e:                      # noqa: BLE001 — 실패를 드러낸다
            check(name, False, "%s: %s" % (type(e).__name__, str(e)[:300]))
            continue
        bad_r = [r for r in rs if not r.get("ok")]
        check(name + " — update ok", not bad_r, bad_r)
        check(name + " — 해석이 돌았다(증분·새 분석)", inc["ran"] and fresh["ran"], (inc["ran"], fresh["ran"]))   # (B-413)
        check(name + " — 입력 칸 같음", inc["keys"] == fresh["keys"], (inc["keys"], fresh["keys"]))
        check(name + " — EXIT 같음", inc["exit"] == fresh["exit"], (inc["exit"], fresh["exit"]))
        check(name + " — 줄별 착지 상태 같음", inc["lines"] == fresh["lines"],
              {k: (inc["lines"].get(k), fresh["lines"].get(k)) for k in set(inc["lines"]) | set(fresh["lines"])
               if inc["lines"].get(k) != fresh["lines"].get(k)})
        check(name + " — S1–S4", not inc["nav"], inc["nav"])
    check("거른 이름 = 사례마다 정한 목록(B-419)", not DROP_BAD, DROP_BAD)
    # (B-413 그물) 옛 입력(n·total 그대로)이면 해석 없이 끝나는 사례가 있다 — 옛 판이 헛통과였음
    global OLD
    OLD = True
    net = []
    for name, steps in CASES.items():
        try:
            _, inc, fresh = run(steps)
        except Exception:                           # noqa: BLE001
            continue
        if inc["empty"] and fresh["empty"]:                     # (B-414) 해석이 아예 돌지 않음(상태 없음)
            net.append(name)
    OLD = False
    check("그물: 옛 입력이면 상태 없이 끝나는 사례가 있다", bool(net), net)
    print("      (그물 사례: %s)" % net)
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED - %d cases" % len(CASES))


if __name__ == "__main__":
    main()
