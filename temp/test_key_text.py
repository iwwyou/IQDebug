# -*- coding: utf-8 -*-
"""(2026-12-23, 검증 VERIFY_I-2026-12-22-218 32 절) 잘못된 입력 열쇠 글은 진단(Diagnostic 오류 "열쇠 글을 읽을 수 없다")이다 — 예외로 멈추지 않는다.
- 검사는 파싱한 열쇠 식(문법 → visitor IR)으로: IndexAccess·MemberAccess 의 바탕이 이름에서 시작하는 경로가 아니면(리터럴·호출 결과·괄호 식) 거부.
- 꼴: `m[5[i]]`·`m[(5)[i]]`·`m[5.x.y]`·`m["ab"[i]]`, 외부 호출이 없는 컨트랙트와 IReturn 열쇠 칸이 있는 컨트랙트 둘 다.
- 둘째 그물: 입력 검사를 끄고 넣으면 해석기(evaluate_identifier_context)가 명시 ValueError 로 멈춘다(예전엔 enum_name 없는 AttributeError).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_key_text.py (몇 초)."""
import contextlib, io, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


PLAIN = r'''// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract E {
    uint256 z;
    mapping(uint256 => uint256) m;
    function f(uint256 i) public {
        z = m[i];
    }
}
'''
WITH_IR = r'''// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function bal(address a) external view returns (uint256);
}
contract E {
    IT tA;
    uint256 z;
    mapping(uint256 => uint256) m;
    function f(address a, uint256 i) public {
        z = m[tA.bal(a)] + i;
    }
}
'''
IV = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}
BAD = ["m[5[i]]", "m[(5)[i]]", "m[5.x.y]", 'm["ab"[i]]']


def new(src):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="E", func="f")
        s.structure(contract="E", func="f")
    return s


def run(s, inp):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            ev = s.evaluate(inp, contract="E", func="f")
    except Exception as e:                      # noqa: BLE001
        return None, f"EXC {type(e).__name__}: {e}"
    errs = [str(d.message) for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    ex = next((n for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
    return errs, str(((ex.state or {}) if ex is not None else {}).get("z"))


for nm, src, good in (("외부 호출 없음", PLAIN, {"i": IV(5), "m[5]": IV(7)}),
                      ("IReturn 열쇠 칸", WITH_IR, {"tA.bal(a)": IV(5), "m[5]": IV(7), "i": IV(0)})):
    s = new(src)
    for k in BAD:
        errs, z = run(s, {k: IV(7)})
        check(f"{nm}: {k} → 진단 '열쇠 글을 읽을 수 없다'(예외 아님)",
              errs is not None and any(e.startswith(f"{k}: 열쇠 글을 읽을 수 없다") for e in errs), (errs, z))
    errs, z = run(s, good)
    check(f"{nm}: 맞는 열쇠는 그대로 받는다 → z = 7", errs == [] and z == "[7,7]", (errs, z))

# 둘째 그물 — 입력 검사를 끄고(시험 안에서만) 넣으면 해석기가 명시 ValueError
_orig = engine_api.EngineSession._key_text_error
engine_api.EngineSession._key_text_error = lambda self, key: None
try:
    s = new(PLAIN)
    errs, z = run(s, {"m[5[i]]": IV(7)})
    msg = z if errs is None else ""
    check("둘째 그물: 해석기가 명시 ValueError('index·멤버로 쓸 수 없다') — AttributeError 아님",
          (errs is None and "ValueError" in msg and "index·멤버로 쓸 수 없다" in msg)
          or (errs is not None and any("index·멤버로 쓸 수 없다" in e for e in errs)), (errs, z))
finally:
    engine_api.EngineSession._key_text_error = _orig

print("ALL PASSED" if not FAILS else f"FAILED {len(FAILS)}: {FAILS}")
