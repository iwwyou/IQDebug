# -*- coding: utf-8 -*-
"""modifier 의 반복문 안에 `_` 가 있을 때 설 수 있는 지점(2026-12-20, KNOWN_ISSUES I108) — 본문과 `_` 뒤의 문장은 반복문의 본문이라 서지 않고 breakpoint 도
걸리지 않는다(OPERATION_RULES 2.1 의 4). 반복문 밖에 있는 것은 그대로 설 수 있다. 탐색의 성질(S1–S4)과 해석한 값도 함께 본다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_modifier_loop.py"""
import contextlib, importlib.util, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(HERE); sys.path.insert(0, ROOT)
import engine_api
from Dependencies.main import slice_solidity
sp = importlib.util.spec_from_file_location("nav", os.path.join(ROOT, "temp", "test_nav_symmetry.py")); nav = importlib.util.module_from_spec(sp); sp.loader.exec_module(nav)
BODY = "        s = s + 1;\n        if (a > 3) {\n            s = s + 10;\n        }\n        for (uint256 i = 0; i < 3; i++) {\n            t = t + 1;\n        }\n        s = s + id(a);"
H = "contract C {\n    uint256 public s;\n    uint256 public t;\n    function id(uint256 v) internal pure returns (uint256) {\n        return v;\n    }\n%s    function f(uint256 a) public %s {\n%s\n    }\n}\n"
IN = {"s = s + 1", "if (a > 3)", "s = s + 10", "s = s + id(a)"}                # 본문의 글 — 반복문 밖이면 설 수 있다(안쪽 for 의 본문은 늘 아니다)
#   이름: (modifier 의 선언, 붙이는 글, 본문에 설 수 있는가, modifier 에서 설 수 있는 문장, 설 수 없는 문장)
CASES = {
 "for 안의 _": ("    modifier m() {\n        t = 5;\n        for (uint256 q = 0; q < 2; q++) {\n            _;\n        }\n        t = 6;\n    }\n", "m", False, {"t = 5", "for (uint256 q", "t = 6"}, set()),
 "for 안의 _ 앞뒤 문장": ("    modifier m() {\n        for (uint256 q = 0; q < 2; q++) {\n            t = 7;\n            _;\n            t = 8;\n        }\n    }\n", "m", False, {"for (uint256 q"}, {"t = 7", "t = 8"}),
 "while 안의 _": ("    modifier m() {\n        uint256 q = 0;\n        while (q < 2) {\n            q = q + 1;\n            _;\n        }\n    }\n", "m", False, {"uint256 q = 0", "while (q < 2)"}, {"q = q + 1"}),
 "반복문 안 if 안의 _": ("    modifier m() {\n        for (uint256 q = 0; q < 2; q++) {\n            if (q == 1) {\n                _;\n                t = 8;\n            }\n            t = 9;\n        }\n    }\n", "m", False, {"for (uint256 q"}, {"if (q == 1)", "t = 8", "t = 9"}),
 "안쪽 modifier 도 반복문 안": ("    modifier m() {\n        for (uint256 q = 0; q < 2; q++) {\n            _;\n        }\n    }\n    modifier k() {\n        t = 4;\n        _;\n        t = 3;\n    }\n", "m k", False, {"for (uint256 q"}, {"t = 4", "t = 3"}),
 "바깥 modifier 는 반복문 밖": ("    modifier m() {\n        for (uint256 q = 0; q < 2; q++) {\n            _;\n        }\n    }\n    modifier k() {\n        t = 4;\n        _;\n        t = 3;\n    }\n", "k m", False, {"for (uint256 q", "t = 4", "t = 3"}, set()),
 "반복문이 _ 앞": ("    modifier m() {\n        for (uint256 q = 0; q < 2; q++) {\n            t = 7;\n        }\n        _;\n        t = 6;\n    }\n", "m", True, {"for (uint256 q", "t = 6"}, {"t = 7"}),
 "반복문이 _ 뒤": ("    modifier m() {\n        _;\n        for (uint256 q = 0; q < 2; q++) {\n            t = 7;\n        }\n    }\n", "m", True, {"for (uint256 q"}, {"t = 7"}),
 "반복문 없음": ("    modifier m() {\n        t = 5;\n        _;\n        t = 6;\n    }\n", "m", True, {"t = 5", "t = 6"}, set()),
}
bad = n = 0
for name, (mod, use, body_ok, yes, no) in CASES.items():
    src = H % (mod, use, BODY); lines = src.split("\n")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        e = engine_api.EngineSession(); e.analyze(slice_solidity(src), contract="C", func="f"); ev = e.evaluate({k: {"t": "interval", "lo": "0", "hi": "0"} for k in ("s", "t") if not (k == "t" and e.match_slot(k) is None)}, contract="C", func="f")   # (B-2026-12-15-413, VERIFY_I §132·§133) 칸이 아니게 된 입력(쓰기만 하는 자리, DECISIONS 56)만 이름으로 빼고 입력 오류가 없음을 단언 — 예전엔 넣고 거부되게 두었다
    g = nav.Nav(ev.cfg) if hasattr(nav, "Nav") else next(c for c in vars(nav).values() if isinstance(c, type) and hasattr(c, "is_landable"))(ev.cfg)
    at = {lines[x.display_line - 1].strip() for x in ev.cfg.nodes if x.display_line > 0 and g.is_landable(x)}
    want_yes, want_no = set(yes) | (IN if body_ok else set()), set(no) | {"t = t + 1"} | (set() if body_ok else IN)
    err = [f"입력 오류(B-413): {d.message[:80]}" for d in (ev.diagnostics or []) if getattr(d, "severity", None) == "error"] + [f"설 수 있어야 함: {w}" for w in want_yes if not any(l.startswith(w) for l in at)] + [f"설 수 없어야 함: {w}" for w in want_no if any(l.rstrip(" ;{") == w for l in at)] + nav.check(name, ev.cfg)
    n += 1; bad += bool(err); print("통과" if not err else "실패", name, *err, sep=" | ")
print(f"{n} 꼴, 실패 {bad}"); sys.exit(1 if bad else 0)
