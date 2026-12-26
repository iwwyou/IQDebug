# -*- coding: utf-8 -*-
"""삭제 수술의 fall-through 복원 회귀 (2026-11-13, KNOWN_ISSUES I1).

`delete_cfg_range` 가 지운 구간의 뒤 노드 중 공유 sink 를 모두 버려, 함수 끝 `}` 바로 앞 문장·블록을 지우면
앞 노드가 EXIT 에 다시 이어지지 않아 EXIT 가 ⊥ 였다. 흘러 지나가는 간선(→ 함수 EXIT)은 잇고, 지운 문장의
제어 효과(require/assert → ERROR, return → RETURN, break → loop exit)는 잇지 않아야 한다.

같은 최종 소스를 증분(update)과 새 분석(analyze)으로 각각 만들어 비교한다.
  - EXIT 의 모든 변수 값
  - 줄별 상태(문장이 있는 줄의 노드 OUT 상태)
  - 조건 노드마다 (줄, 종류, 간선 라벨) → 그 분기가 ERROR / RETURN / EXIT 에 닿는지
  - ENTRY 에서 EXIT 도달
사용: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_delete_fallthrough.py
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity

fails = 0
def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def W(body):
    return ("contract C {\n    uint256 public total;\n    function f(uint256 n) public {\n"
            + "\n".join("        " + x for x in body.split("\n")) + "\n    }\n}")

INP = {"n": {"t": "interval", "lo": "0", "hi": "10"}, "total": {"t": "interval", "lo": "0", "hi": "0"}}


def summarize(ev):
    cfg = ev.cfg
    by = {n.id: n for n in cfg.nodes}
    succ = {}
    for e in cfg.edges:
        succ.setdefault(e.from_, []).append((e.to, e.kind))

    def reach(src):
        seen, st = set(), [src]
        while st:
            x = st.pop()
            if x in seen:
                continue
            seen.add(x)
            st.extend(t for t, _ in succ.get(x, ()))
        return seen

    sinks = {"ERROR": cfg.error_exit, "RETURN": cfg.return_exit, "EXIT": cfg.exit}
    branches = set()
    for n in cfg.nodes:
        if not n.cond_type:
            continue
        for t, k in succ.get(n.id, ()):
            if k not in ("true", "false"):
                continue
            r = reach(t)
            branches.add((n.src_line, n.cond_type, k,
                          tuple(name for name, s in sinks.items() if s is not None and s in r)))
    exit_state = {k: v for k, v in by[cfg.exit].state.items() if k in ("n", "total")}
    # 줄 좌표: EXIT 의 줄(`}`)이 어긋나면 그 뒤 편집이 엉뚱한 줄에 꽂힌다(I15)
    return {"exit": exit_state, "exit_reachable": cfg.exit in reach(cfg.entry), "branches": branches,
            "exit_line": by[cfg.exit].src_line}


# (B-2026-12-15-419) 사례 → 거를 이름(공백으로 나눔, 비면 거르지 않음). 소스를 읽고 손으로 정했다 — 칸 도출 결과를 옮겨 적은 것이 아니다.
EXPECT_DROP = {
    '마지막 문장 삭제': 'n total',
    '가운데 문장 삭제': 'n total',
    'if 뒤 마지막 문장 삭제': 'total',
    'I1 원래 사례(앞 추가 + 뒤 삭제)': 'total',
    '마지막 if 블록 통째 삭제': 'n total',
    '마지막 if-else 블록 통째 삭제': 'n total',
    '마지막 while 통째 삭제': 'n total',
    '마지막 for 통째 삭제': 'n total',
    'if 본문의 마지막 문장 삭제': 'total',
    'while 본문의 마지막 문장 삭제': '',
    'while 뒤 마지막 문장 삭제': '',
    '안쪽 while 이 바깥 본문의 마지막 — 삭제': '',
    'while 본문 안 if 블록 삭제': '',
    'while 본문 안 가운데 if 블록 삭제': '',
    'while 본문 안 return 이 든 if 삭제': '',
    'while 본문 안 require 가 든 if 삭제': '',
    'if 벗기기': 'n total',
    'if 감싸기': 'total',
    'while 감싸기': 'total',
    'while 벗기기': 'n total',
    '중첩 if 를 감싼 바깥 if 벗기기': '',
    '두 문장 중 하나만 감싸기': '',
    'else 삭제·본문은 if 뒤로': 'total',
    'else 추가·기존 문장을 else 안으로': 'total',
    'else 절 삭제': '',
    'else-if 절 삭제(뒤 else 유지)': 'total',
    '마지막 else-if 절 삭제': 'total',
    '헤더 조건만 수정(본문 유지)': 'total',
    '마지막 require 삭제(ERROR 간선 제거)': 'n total',
    '첫 require 삭제(ERROR 간선 제거)': 'n total',
    '마지막 assert 삭제': 'n total',
    'require 뒤 마지막 문장 삭제(ERROR 간선 보존)': 'total',
    '루프 본문 마지막 require 삭제': '',
    'if 안의 selfdestruct 삭제': 'total',
    'if 안에 selfdestruct 추가': 'total',
    '죽은 문장 앞의 return 삭제': 'total',
    '마지막 return 삭제(뒤에 죽은 문장)': 'n total',
    '죽은 문장이 있는 return 앞에 문장 추가': 'total',
    '죽은 문장 삭제': 'total',
    '죽은 if 삭제': 'n total',
    'return 뒤에 문장 추가': 'total',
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


def run(before, after, old=False):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(W(before)), contract="C", func="f")
        r = s.update(W(after), contract="C", func="f")
        vi = INP if old else drop_expected(s, INP)
        if old:
            ev_i = s.evaluate(INP, contract="C", func="f")              # 그물 자리(옛 입력) — 감시의 제외 목록은 이 줄만
        else:
            ev_i = s.evaluate(vi, contract="C", func="f")
        inc = summarize(ev_i)
        f = engine_api.EngineSession()
        f.analyze(slice_solidity(W(after)), contract="C", func="f")
        vf = INP if old else drop_expected(f, INP)
        if old:
            ev_f = f.evaluate(INP, contract="C", func="f")              # 그물 자리(옛 입력)
        else:
            ev_f = f.evaluate(vf, contract="C", func="f")
        fresh = summarize(ev_f)
    inc["ran"], fresh["ran"] = ran(ev_i), ran(ev_f)
    inc["empty"], fresh["empty"] = not any(n.state for n in ev_i.cfg.nodes), not any(n.state for n in ev_f.cfg.nodes)
    inc["keys"], fresh["keys"] = sorted(vi), sorted(vf)
    return r, inc, fresh


CASES = [
    # (이름, 이전 본문, 이후 본문)
    ("마지막 문장 삭제", "total = 1;\ntotal = total + 2;", "total = 1;"),
    ("가운데 문장 삭제", "total = 1;\ntotal = total + 2;\ntotal = total + 3;", "total = 1;\ntotal = total + 3;"),
    ("if 뒤 마지막 문장 삭제", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;", "if (n > 5) {\n    total = 1;\n}"),
    ("I1 원래 사례(앞 추가 + 뒤 삭제)", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;",
     "total = 9;\nif (n > 5) {\n    total = 1;\n}"),
    ("마지막 if 블록 통째 삭제", "total = 1;\nif (n > 5) {\n    total = 2;\n}", "total = 1;"),
    ("마지막 if-else 블록 통째 삭제", "total = 1;\nif (n > 5) {\n    total = 2;\n} else {\n    total = 3;\n}", "total = 1;"),
    ("마지막 while 통째 삭제", "total = 1;\nwhile (total < n) {\n    total = total + 1;\n}", "total = 1;"),
    ("마지막 for 통째 삭제", "total = 1;\nfor (uint256 i = 0; i < n; i++) {\n    total = total + 1;\n}", "total = 1;"),
    ("if 본문의 마지막 문장 삭제", "if (n > 5) {\n    total = 1;\n    total = 2;\n}", "if (n > 5) {\n    total = 1;\n}"),
    ("while 본문의 마지막 문장 삭제", "while (total < n) {\n    total = total + 1;\n    total = total + 2;\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("while 뒤 마지막 문장 삭제", "while (total < n) {\n    total = total + 1;\n}\ntotal = 7;",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("안쪽 while 이 바깥 본문의 마지막 — 삭제",
     "while (total < n) {\n    total = total + 1;\n    while (total < 3) {\n        total = total + 1;\n    }\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("while 본문 안 if 블록 삭제",
     "while (total < n) {\n    total = total + 1;\n    if (total > 5) {\n        total = total + 1;\n    }\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("while 본문 안 가운데 if 블록 삭제",
     "while (total < n) {\n    if (total > 5) {\n        total = total + 1;\n    }\n    total = total + 1;\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("while 본문 안 return 이 든 if 삭제",
     "while (total < n) {\n    total = total + 1;\n    if (total > 8) {\n        return;\n    }\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    ("while 본문 안 require 가 든 if 삭제",
     "while (total < n) {\n    if (total > 5) {\n        require(n > 7);\n        total = total + 1;\n    }\n    total = total + 1;\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    # 감싸기·벗기기 (diff 가 블록 안↔밖으로 옮긴 equal 레코드를 delete+add 로 낸다)
    ("if 벗기기", "total = 3;\nif (n > 5) {\n    total = 1;\n}", "total = 3;\ntotal = 1;"),
    ("if 감싸기", "total = 3;\ntotal = 1;", "total = 3;\nif (n > 5) {\n    total = 1;\n}"),
    ("while 감싸기", "total = 3;\ntotal = total + 1;", "total = 3;\nwhile (total < n) {\n    total = total + 1;\n}"),
    ("while 벗기기", "total = 3;\nwhile (total < n) {\n    total = total + 1;\n}", "total = 3;\ntotal = total + 1;"),
    ("중첩 if 를 감싼 바깥 if 벗기기", "if (n > 2) {\n    if (n > 5) {\n        total = 1;\n    }\n    total = total + 1;\n}",
     "if (n > 5) {\n    total = 1;\n}\ntotal = total + 1;"),
    ("두 문장 중 하나만 감싸기", "total = 1;\ntotal = total + 2;", "if (n > 5) {\n    total = 1;\n}\ntotal = total + 2;"),
    ("else 삭제·본문은 if 뒤로", "if (n > 5) {\n    total = 1;\n} else {\n    total = 2;\n}",
     "if (n > 5) {\n    total = 1;\n}\ntotal = 2;"),
    ("else 추가·기존 문장을 else 안으로", "if (n > 5) {\n    total = 1;\n}\ntotal = 2;",
     "if (n > 5) {\n    total = 1;\n} else {\n    total = 2;\n}"),
    ("else 절 삭제", "if (n > 5) {\n    total = 1;\n} else {\n    total = 2;\n}\ntotal = total + 3;",
     "if (n > 5) {\n    total = 1;\n}\ntotal = total + 3;"),
    ("else-if 절 삭제(뒤 else 유지)",
     "if (n > 5) {\n    total = 1;\n} else if (n > 2) {\n    total = 2;\n} else {\n    total = 3;\n}\ntotal = total + 3;",
     "if (n > 5) {\n    total = 1;\n} else {\n    total = 3;\n}\ntotal = total + 3;"),
    ("마지막 else-if 절 삭제",
     "if (n > 5) {\n    total = 1;\n} else if (n > 2) {\n    total = 2;\n}",
     "if (n > 5) {\n    total = 1;\n}"),
    ("헤더 조건만 수정(본문 유지)", "if (n > 5) {\n    total = 1;\n}", "if (n > 7) {\n    total = 1;\n}"),
    ("마지막 require 삭제(ERROR 간선 제거)", "total = 1;\nrequire(n > 3);", "total = 1;"),
    ("첫 require 삭제(ERROR 간선 제거)", "require(n > 3);\ntotal = 1;", "total = 1;"),
    ("마지막 assert 삭제", "total = 1;\nassert(n > 3);", "total = 1;"),
    ("require 뒤 마지막 문장 삭제(ERROR 간선 보존)", "require(n > 3);\ntotal = 1;\ntotal = total + 2;",
     "require(n > 3);\ntotal = 1;"),
    ("루프 본문 마지막 require 삭제", "while (total < n) {\n    total = total + 1;\n    require(total < 8);\n}",
     "while (total < n) {\n    total = total + 1;\n}"),
    # (2026-12-17, I68) selfdestruct = 실행을 끝내는 문장(return 과 같은 배선)
    ("if 안의 selfdestruct 삭제", "total = 1;\nif (n > 2) {\n    total = 3;\n    selfdestruct(payable(msg.sender));\n}\ntotal = total + 2;",
     "total = 1;\nif (n > 2) {\n    total = 3;\n}\ntotal = total + 2;"),
    ("if 안에 selfdestruct 추가", "total = 1;\nif (n > 2) {\n    total = 3;\n}\ntotal = total + 2;",
     "total = 1;\nif (n > 2) {\n    total = 3;\n    selfdestruct(payable(msg.sender));\n}\ntotal = total + 2;"),
    # (2026-12-17, I71) 종료문 뒤의 죽은 문장 — 종료문을 지우면 살아난다
    ("죽은 문장 앞의 return 삭제", "total = 1;\nif (n > 2) {\n    return;\n    total = 3;\n}\ntotal = total + 2;", "total = 1;\nif (n > 2) {\n    total = 3;\n}\ntotal = total + 2;"),
    ("마지막 return 삭제(뒤에 죽은 문장)", "total = 1;\nreturn;\ntotal = 3;", "total = 1;\ntotal = 3;"),
    ("죽은 문장이 있는 return 앞에 문장 추가", "total = 1;\nif (n > 2) {\n    return;\n    total = 3;\n}\ntotal = total + 2;", "total = 1;\nif (n > 2) {\n    total = 5;\n    return;\n    total = 3;\n}\ntotal = total + 2;"),
    ("죽은 문장 삭제", "total = 1;\nif (n > 2) {\n    return;\n    total = 3;\n}\ntotal = total + 2;", "total = 1;\nif (n > 2) {\n    return;\n}\ntotal = total + 2;"),
    ("죽은 if 삭제", "total = 1;\nreturn;\nif (n > 2) {\n    total = 3;\n}", "total = 1;\nreturn;"),
    ("return 뒤에 문장 추가", "total = 1;\nif (n > 2) {\n    return;\n}\ntotal = total + 2;", "total = 1;\nif (n > 2) {\n    return;\n    total = 3;\n}\ntotal = total + 2;"),
]

print("[1] 증분 update ≡ 새 analyze (EXIT 값·분기 라벨·sink 도달)")
for name, b, a in CASES:
    try:
        CUR = name
        r, inc, fresh = run(b, a)
    except Exception as e:
        check(name, False, "예외 %s: %s" % (type(e).__name__, e))
        continue
    if isinstance(r, dict) and r.get("ok") is False:
        check(name, False, "update 거부 %s" % r.get("diagnostics"))
        continue
    problems = []
    if not (inc["ran"] and fresh["ran"]):                       # (B-413) 빈 상태끼리 견주지 않는다
        problems.append("해석이 돌지 않음 증분=%s 새분석=%s" % (inc["ran"], fresh["ran"]))
    if inc["keys"] != fresh["keys"]:
        problems.append("입력 칸 증분=%s 새분석=%s" % (inc["keys"], fresh["keys"]))
    if inc["exit_reachable"] != fresh["exit_reachable"]:       # 늘 return 으로 끝나는 본문은 새 분석에서도 EXIT 로 가는 간선이 없다
        problems.append("EXIT 도달 증분=%s 새분석=%s" % (inc["exit_reachable"], fresh["exit_reachable"]))
    if inc["exit"] != fresh["exit"]:
        problems.append("EXIT 증분=%s 새분석=%s" % (inc["exit"], fresh["exit"]))
    if inc["exit_line"] != fresh["exit_line"]:
        problems.append("EXIT 줄 증분=%s 새분석=%s" % (inc["exit_line"], fresh["exit_line"]))
    if inc["branches"] != fresh["branches"]:
        problems.append("분기 증분-새분석=%s 새분석-증분=%s"
                        % (sorted(inc["branches"] - fresh["branches"]), sorted(fresh["branches"] - inc["branches"])))
    check(name, not problems, "; ".join(problems))

check("[1] 거른 이름 = 사례마다 정한 목록(B-419)", not DROP_BAD, DROP_BAD)
# (B-419 그물) 칸이 사라진 것처럼 꾸민 세션 — 목록과 다르다고 적히고, 목록 밖 이름은 거르지 않고 넣는다(엔진이 거부 → 감시에 남음)
class _NoSlots:
    def match_slot(self, k):
        return None
_save = (CUR, list(DROP_BAD))
CUR = "while 본문의 마지막 문장 삭제"          # 정한 목록 = 거르지 않음(n·total 모두 칸)
_v = drop_expected(_NoSlots(), INP)
check("그물(B-419): 칸이 사라지면 DROP_BAD 에 적히고 그 이름은 걸러지지 않는다",
      len(DROP_BAD) == len(_save[1]) + 1 and sorted(_v) == ["n", "total"], (DROP_BAD[len(_save[1]):], sorted(_v)))
CUR, DROP_BAD[:] = _save[0], _save[1]

print("[1b] 그물 — 옛 입력(n·total 을 그대로)이면 해석이 아예 돌지 않는(상태 없음) 사례가 있다(B-413·414, 옛 판이 헛통과였음)")
_net = [nm for nm, b, a in CASES[:3] if (lambda t: t[1]["empty"] and t[2]["empty"])(run(b, a, old=True))]
check("그물: 옛 입력이면 상태 없이 끝나는 사례가 있다(앞 셋 가운데 '마지막 문장 삭제')", "마지막 문장 삭제" in _net, _net)

print("[2] 삭제 구간 계산 — break/continue 가 든 블록 (update 는 break/continue 편집을 미지원으로 거부하므로 빌더 직접 호출)")
#   기대: 블록 노드만 사라지고, 바깥 루프·sink 는 남고, ENTRY 에서 EXIT 에 닿는다.
DIRECT = [
    ("루프 안 continue·return 이 든 if 삭제",
     "while (total < n) {\n    total = total + 1;\n    if (total > 5) {\n        if (n > 7) {\n            continue;\n        }\n"
     "        if (n > 8) {\n            return;\n        }\n        total = total + 1;\n    }\n}",
     6, {"while_join_4", "while_cond_4", "while_body_4", "while_exit_4", "Assign_5"}),
    ("break 가 든 while 통째 삭제",
     "total = 1;\nwhile (total < n) {\n    if (total > 5) {\n        break;\n    }\n    total = total + 1;\n}",
     5, {"Assign_4"}),
]
import networkx as nx
for name, body, line, keep in DIRECT:
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(W(body)), contract="C", func="f")
        fcfg = s._resolve_fcfg("C", "f")[2]
        G = fcfg.graph
        before = {n.name for n in G.nodes}
        s._ca.builder.delete_cfg_range(fcfg=fcfg, start_line=line)
        after = {n.name for n in G.nodes}
        entry = next(n for n in G.nodes if n.name == "ENTRY")
        sinks = {"ENTRY", "EXIT", "RETURN", "ERROR"}
        problems = []
        if not (keep | sinks) <= after:
            problems.append("사라지면 안 되는 노드 삭제: %s" % sorted((keep | sinks) - after))
        if after - keep - sinks:
            problems.append("남으면 안 되는 노드: %s" % sorted(after - keep - sinks))
        if fcfg.get_exit_node() not in nx.descendants(G, entry):
            problems.append("EXIT 미도달")
        check(name, not problems, "; ".join(problems) + "  (삭제 전 %s)" % sorted(before))
    except Exception as e:
        check(name, False, "예외 %s: %s" % (type(e).__name__, e))

print("실패 %d" % fails)
sys.exit(1 if fails else 0)
