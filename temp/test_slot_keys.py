# -*- coding: utf-8 -*-
"""(2026-12-19, KNOWN_ISSUES I75·I94) 칸의 이름이 프로그램이 읽는 칸을 가리키는가, 종류가 다른 값은 알리고 거절하는가.
1. 무작위 산술식을 키로 읽는 함수 — 도출된 이름(바꿔 쓸 이름이 있으면 그것)에 넣은 값이 그대로 읽혀야 한다. 키를 바로 쓰는 꼴, 지역변수를 거치는 꼴,
   부른 함수의 파라미터를 거치는 꼴, 두 식을 나눠 넘기는 꼴.
2. 값의 종류 — 칸과 다른 종류, 모르는 종류, 잘못된 글은 오류로 알린다. 빈칸은 조용하다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_slot_keys.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, random, sys
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import engine_api                                        # noqa: E402
from Dependencies.main import slice_solidity             # noqa: E402

iv = lambda n: {"t": "interval", "lo": str(n), "hi": str(n)}          # noqa: E731
V = {"a": 7, "b": 2, "c": 5}
#   `%` 는 값 하나끼리도 [0, 나누는 수 - 1] 이라(엔진의 정밀도) 키로 쓸 수 없어 뺀다
OPS = [("+", 11), ("-", 11), ("*", 12), ("/", 12), ("&", 9), ("|", 7), ("^", 8), ("<<", 10), ("**", 13)]


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 15) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(읽지 않는 파라미터 DECISIONS 55)이고
    엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다. (값 종류 검사의 함수는 a·h·i 를 읽게 했다 —
    읽지 않으면 칸이 아니라서 종류가 아니라 "칸 아님" 으로 거부된다.)"""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}

def value(t):
    """식 나무의 값(uint256) — 되돌림이면 None."""
    if isinstance(t, str):
        return V[t] if t in V else int(t)
    if len(t) == 2:
        x = value(t[1])
        return None if x is None else x ^ (2 ** 256 - 1)
    if t[0] == "?":
        x, y = value(t[1]), value(t[2])
        return None if x is None or y is None else (x if x > y else y)
    x, y = value(t[1]), value(t[2])
    if x is None or y is None or (t[0] in "/%" and y == 0) or (t[0] in ("<<", "**") and (y > 9 or x > 99)):
        return None
    r = {"+": x + y, "-": x - y, "*": x * y, "/": x // y if y else 0, "%": x % y if y else 0, "&": x & y, "|": x | y, "^": x ^ y, "<<": x << min(y, 9), "**": x ** min(y, 9)}[t[0]]
    return r if 0 <= r < 2 ** 256 else None


def text(t, top=True):
    """글 — 안쪽 식에는 늘 괄호를 친다(엔진이 벗기고 다시 넣어야 한다)."""
    if isinstance(t, str):
        return t
    s = "~" + text(t[1], False) if len(t) == 2 else "%s > %s ? %s : %s" % (*(text(x, False) for x in (t[1], t[2])) , *(text(x, False) for x in (t[1], t[2]))) if t[0] == "?" else "%s %s %s" % (text(t[1], False), t[0], text(t[2], False))
    return s if top else "(%s)" % s


def tree(rnd, d):
    if d == 0 or rnd.random() < 0.2:
        return rnd.choice(["a", "b", "c", "a", "b", "c", "3"])
    k = rnd.random()
    if k < 0.08:
        return ("~", tree(rnd, d - 1))
    if k < 0.16:
        return ("?", tree(rnd, d - 1), tree(rnd, d - 1))
    return (rnd.choice(OPS)[0], tree(rnd, d - 1), tree(rnd, d - 1))


def _const_tilde(t):
    """(2026-12-24, 상수식 접기 VERIFY_I §81) 변수가 없는 식에 붙은 `~`(`~3`) — Solidity 에서 int_const -4 라 uint256 자리에 쓸 수 없다(컴파일 오류).
    엔진은 이제 리터럴끼리를 solc 처럼 접어 -4 로 적으므로, 컴파일되지 않는 이 꼴은 만들지 않는다(예전 판은 uint256 의 ~3 으로 계산해 통과했다)."""
    if isinstance(t, str):
        return False
    if len(t) == 2:
        return not _has_var(t[1]) or _const_tilde(t[1])
    return any(_const_tilde(x) for x in t[1:])


def _has_var(t):
    return t in V if isinstance(t, str) else any(_has_var(x) for x in t[1:])


def session(src):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        return s, s.structure(contract="C", func="f")


def main():
    bad, n, rnd = [], 0, random.Random(11)
    SHAPE = {"바로": "        out = m[%(e)s];\n", "지역": "        uint256 k = %(e)s;\n        out = m[k];\n", "부른 함수": "        out = g(%(e)s);\n", "나눠서": "        out = h(%(l)s, %(r)s);\n"}
    done = 0
    while done < 160:
        t = tree(rnd, 3)
        if isinstance(t, str) or value(t) is None or _const_tilde(t):
            continue
        shape = list(SHAPE)[done % 4]
        if shape == "지역" and any(ch in text(t) for ch in "?~"):      # 지역변수의 초기화식이 삼항·단항이면 바꿔 쓸 이름을 주지 않는다(SLOT_RULES 2.3)
            continue
        if shape == "나눠서" and (len(t) != 3 or t[0] == "?"):
            continue
        done += 1
        n += 1
        op = t[0] if len(t) == 3 and t[0] != "?" else "+"
        body = SHAPE[shape] % {"e": text(t), "l": text(t[1]) if len(t) == 3 else "", "r": text(t[2]) if len(t) == 3 else ""}
        src = ("contract C {\n    uint256 out;\n    mapping(uint256 => uint256) m;\n    function g(uint256 x) internal view returns (uint256) {\n        return m[x];\n    }\n"
               "    function h(uint256 x, uint256 y) internal view returns (uint256) {\n        return m[x %s y];\n    }\n    function f(uint256 a, uint256 b, uint256 c) public {\n%s    }\n}\n" % (op, body))
        try:
            s, st = session(src)
            ks = [d.entryKey or d.key for d in st.debug_slots if d.key.startswith("m[")]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(_v23_drop(s, {**{k: iv(v) for k, v in V.items()}, **{k: iv(7777) for k in ks}}, {"a", "b", "c"}), contract="C", func="f")
            x = next(q for q in ev.cfg.nodes if q.id == ev.cfg.exit).state or {}
            if len(ks) != 1 or x.get("out") != "[7777,7777]" or ev.diagnostics:
                bad.append((shape, text(t), "칸", ks, "out", x.get("out"), [d.message[:120] for d in ev.diagnostics]))
        except Exception as e:                           # noqa: BLE001
            bad.append((shape, text(t), type(e).__name__, str(e)[:160]))
    src = ("contract C {\n    enum M {\n        Off,\n        On\n    }\n    uint256 out;\n    M mode;\n    function f(uint256 u, int8 i, bool b, address a, bytes4 h, string memory s) public {\n        if (b && mode == M.On && a != address(0) && h != bytes4(0) && i != 0) {\n            out = u;\n        }\n    }\n}\n")
    OK = {"u": [iv(3), {"t": "interval", "lo": "", "hi": ""}, {"t": "none"}], "b": [{"t": "bool", "v": x} for x in ("true", "false", "any", "")], "a": [{"t": "address", "id": 5}, {"t": "address", "id": "0xA1"}, {"t": "address", "id": ""}],
          "h": [{"t": "bytes", "hex": "0x01020304"}, {"t": "bytes", "hex": ""}], "mode": [{"t": "enum", "v": "On"}, {"t": "enum", "v": "M.Off"}, {"t": "enum", "v": ""}]}
    NO = {"u": [{"t": "bool", "v": "true"}, {"t": "addr", "id": 5}, {"t": "address", "id": 5}, {}], "b": [{"t": "bool", "v": "True"}, {"t": "bool", "v": "1"}, iv(1)], "a": [iv(5), {"t": "enum", "v": "On"}],
          "h": [iv(1), {"t": "bytes", "hex": "zz"}], "mode": [{"t": "enum", "v": "Middle"}, iv(1)], "i": [iv(200), {"t": "bytes", "hex": "01"}]}
    for want, T in ((True, OK), (False, NO)):
        for k, vs in T.items():
            for v in vs:
                n += 1
                try:
                    s, _st = session(src)
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        ev = s.evaluate({k: v}, contract="C", func="f")
                    if want == bool(ev.diagnostics):
                        bad.append((k, v, "조용히 버렸다" if not want else [d.message[:120] for d in ev.diagnostics]))
                except Exception as e:                   # noqa: BLE001
                    bad.append((k, v, type(e).__name__, str(e)[:140]))
    for b in bad:
        print("FAIL", *b)
    print("%d 가운데 %d 통과" % (n, n - len(bad)), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


main()
