# -*- coding: utf-8 -*-
"""(2026-12-18, DECISIONS C-45, 설계 runlogs/I-2026-12-18-186/DESIGN_V19.md B) 본문을 펼치지 않는 내부 호출도 호출 목록에 이름과 까닭으로 있다 — 재귀, 본문 없는 함수, 함수 타입 변수.
들어가는 호출·외부 호출·오류 문구 함수의 항목과 순서는 그대로이고, 외부 호출의 꼬리표(has_external_call)는 붙지 않는다."""
import contextlib, io, os, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
SRC = """interface IT {
    function ext(uint256 a) external returns (uint256);
}
abstract contract C {
    uint256 s;
    IT tok;
    function hook(uint256 a) internal virtual returns (uint256);
    function id(uint256 a) internal pure returns (uint256) {
        return a;
    }
    function down(uint256 a) public returns (uint256) {
        if (a == 0) {
            return 0;
        }
        return down(a - 1) + 1;
    }
    function even(uint256 a) public returns (bool) {
        if (a == 0) {
            return true;
        }
        return odd(a - 1);
    }
    function odd(uint256 a) public returns (bool) {
        if (a == 0) {
            return false;
        }
        return even(a - 1);
    }
    function mix(uint256 a) public returns (uint256) {
        s = id(1);
        s = hook(id(a));
        s = tok.ext(id(a));
        function(uint256) internal pure returns (uint256) p = id;
        s = p(a);
        s = uint256(uint128(a));
        return s;
    }
    function loop(uint256 a) public returns (uint256) {
        for (uint256 i = 0; i < 2; i++) {
            s = hook(i);
        }
        return s;
    }
}
"""
bad = n = 0


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def check(name, ok, info=""):
    global bad, n
    n += 1
    bad += not ok
    if not ok:
        print("FAIL " + name, info)


def run(fn):
    with contextlib.redirect_stdout(io.StringIO()):
        e = engine_api.EngineSession()
        e.analyze(slice_solidity(SRC), contract="C", func=fn)
        return e.evaluate(_v23_drop(e, {"a": {"t": "interval", "lo": "0", "hi": "5"}}, {"a"}), contract="C", func=fn)


def calls(cfg):
    return {q.display_line: [(r.label, (r.reason or "")[:9]) for r in q.callees] for q in cfg.nodes if q.callees}


L = {t.strip(): i for i, t in enumerate(SRC.split("\n"), 1)}
REC, NOB, VAR, EXT = "이미 실행 중인 함수를 다시"[:9], "본문이 없는 함수라 들어"[:9], "함수 타입 변수로 부른"[:9], "외부 호출 — callee"[:9]
ev = run("down")
check("자기 재귀", calls(ev.cfg) == {L["return down(a - 1) + 1;"]: [("C.down", REC)]}, calls(ev.cfg))
check("재귀는 외부 호출이 아니다", "has_external_call" not in ev.termination["tags"], ev.termination["tags"])
ev = run("even")
cs = ev.callees if isinstance(ev.callees, dict) else vars(ev.callees)
check("서로 부르는 재귀 — 첫 호출에는 들어간다", calls(ev.cfg) == {L["return odd(a - 1);"]: [("C.odd", "")]}, calls(ev.cfg))
check("서로 부르는 재귀 — 안에서 다시 부르는 것은 까닭을 단다", [calls(c) for c in cs.values()] == [{L["return even(a - 1);"]: [("C.even", REC)]}], [calls(c) for c in cs.values()])
ev = run("mix")
check("본문 없는 함수·외부 호출·함수 타입 변수, 실행 순서", calls(ev.cfg) == {
    L["s = id(1);"]: [("C.id", "")], L["s = hook(id(a));"]: [("C.id", ""), ("C.hook", NOB)], L["s = tok.ext(id(a));"]: [("C.id", ""), ("tok.ext", EXT)], L["s = p(a);"]: [("p", VAR)]}, calls(ev.cfg))
check("외부 호출의 꼬리표는 그대로", "has_external_call" in ev.termination["tags"], ev.termination["tags"])
fl = {q.display_line: [f for f in q.flags if f in ("call", "opaque")] for q in ev.cfg.nodes}
check("들어가는 호출이 없는 지점의 표시", fl[L["s = p(a);"]] == ["call", "opaque"] and fl[L["s = hook(id(a));"]] == ["call"] and fl[L["s = uint256(uint128(a));"]] == [], fl)
ev = run("loop")
check("반복문 본문", calls(ev.cfg) == {L["s = hook(i);"]: [("C.hook", NOB)]}, calls(ev.cfg))
print(f"test_skipped_calls: {n - bad}/{n} 통과" + (f", FAILED {bad}" if bad else ""))
sys.exit(bool(bad))
