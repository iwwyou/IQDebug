# -*- coding: utf-8 -*-
"""(2026-12-19, KNOWN_ISSUES I97, 설계 runlogs/I-2026-12-19-196/DESIGN_NAV.md (나)) 반복문 조건에 든 호출은 늘 호출 목록에 있고, 그 안에서 늘 되돌리면 되돌림으로 끝난다.
예전에는 본문에 한 번도 들어가지 않거나 본문을 돌아도 값이 그대로인 반복문에서 조건의 호출이 기록되지 않았다. 값은 그때도 맞았으므로 여기서도 값을 함께 본다.
기대값은 소스로 정해진다(검증 세션의 runlogs/V-2026-12-19-2/loop_cond_call.py 11 꼴 포함).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_loop_cond_calls.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api                                        # noqa: E402
from Dependencies.main import slice_solidity             # noqa: E402

PRE = """library L {
    function size(uint256[] storage a) internal view returns (uint256) {
        return a.length;
    }
}
contract C {
    using L for uint256[];
    uint256 s;
    uint256 t;
    uint256[] hs;
    mapping(uint256 => uint256) paid;
    function no() internal returns (bool) {
        t = 9;
        return false;
    }
    function lt(uint256 n) internal returns (bool) {
        t = t + 1;
        return s < n;
    }
    function must(uint256 n) internal view returns (bool) {
        require(n > 5);
        return false;
    }
    function big(uint256 n) internal pure returns (bool) {
        return n > 3;
    }
    function left(uint256 n) internal view returns (uint256) {
        return paid[n];
    }
"""
iv = lambda a, b: {"t": "interval", "lo": str(a), "hi": str(b)}          # noqa: E731
Z = {"s": iv(0, 0), "t": iv(0, 0)}
R = "revert_only"
#   이름: (줄들, 입력, {변수: 값} | R, 조건에 있어야 하는 호출)
T = {
    "while (no())": (["while (no()) {", "s = 1;", "}"], Z, {"t": 9, "s": 0}, "C.no"),
    "while (!no() && s > 5)": (["while (!no() && s > 5) {", "s = 1;", "}"], Z, {"t": 9, "s": 0}, "C.no"),
    "for (; no(); )": (["for (uint256 i = 0; no(); i++) {", "s = 1;", "}"], Z, {"t": 9, "s": 0}, "C.no"),
    "do while (no())": (["do {", "s = 1;", "} while (no());"], Z, {"t": 9, "s": 1}, "C.no"),
    "while (lt(3))": (["while (lt(3)) {", "s = s + 1;", "}"], Z, {"t": 4, "s": 3}, "C.lt"),
    "while (lt(3) == true)": (["while (lt(3) == true) {", "s = s + 1;", "}"], Z, {"t": 4, "s": 3}, "C.lt"),
    "while ((no()))": (["while ((no())) {", "s = 1;", "}"], Z, {"t": 9, "s": 0}, "C.no"),
    "while (must(3))": (["while (must(3)) {", "s = 1;", "}"], Z, R, "C.must"),
    "while (must(3) == true)": (["while (must(3) == true) {", "s = 1;", "}"], Z, R, "C.must"),
    "for (; must(3); )": (["for (uint256 i = 0; must(3); i++) {", "s = 1;", "}"], Z, R, "C.must"),
    "do while (must(3))": (["do {", "s = 1;", "} while (must(3));"], Z, R, "C.must"),
    "if (no())": (["if (no()) {", "s = 1;", "}"], Z, {"t": 9, "s": 0}, "C.no"),
    "require(!no())": (["require(!no());"], Z, {"t": 9, "s": 0}, "C.no"),
    "값이 그대로인 while (big(s))": (["while (big(s)) {", "s += 1;", "}"], {}, {}, "C.big"),
    "값이 그대로인 for, 길이 호출": (["for (uint256 i = 0; i < hs.size(); i++) {", "t += left(hs[i]);", "}"], {}, {}, "L.size"),
    "빈 배열의 길이 호출": (["t = 0;", "for (uint256 i = 0; i < hs.size(); i++) {", "t += left(hs[i]);", "}"], {"hs.length": iv(0, 0)}, {"t": 0}, "L.size"),
    "안쪽 반복문 조건": (["for (uint256 i = 0; i < 2; i++) {", "while (no()) {", "s = 1;", "}", "}"], Z, {"t": 9, "s": 0}, None),
    "두 반복문이 이어짐": (["while (no()) {", "s = 1;", "}", "while (big(1)) {", "s = 2;", "}"], Z, {"t": 9, "s": 0}, "C.big"),
}


def _v23_drop(s, vals, ok):
    """(v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 가) 칸이 아니게 된 입력만 뺀다 — ok 에 든 이름(쓰기만 하는 자리 DECISIONS 56·
    읽지 않는 파라미터 55)이고 엔진이 칸으로 받지 않을 때만. 그 밖의 칸 아닌 입력은 그대로 보내 엔진이 거부하게 둔다."""
    return {k: v for k, v in (vals or {}).items() if not (k in ok and s.match_slot(k) is None)}


def main():
    bad = []
    for name, (lines, vals, want, call) in T.items():
        k, out = 2, []
        for x in lines:
            k -= x.startswith("}")
            out.append("    " * k + x)
            k += x.endswith("{")
        src = PRE + "    function f() public {\n" + "\n".join(out) + "\n    }\n}\n"
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                e = engine_api.EngineSession()
                e.analyze(slice_solidity(src), contract="C", func="f")
                ev = e.evaluate(_v23_drop(e, vals, {"s", "t"}), contract="C", func="f")
        except Exception as ex:                          # noqa: BLE001
            bad.append((name, type(ex).__name__, str(ex)[:160]))
            continue
        x = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state
        calls = {c.label for n in ev.cfg.nodes if n.cond_type in ("while", "for", "do_while", "if", "require") for c in n.callees or []}
        mode = (ev.termination or {}).get("mode")
        if call is not None and call not in calls:
            bad.append((name, "조건의 호출이 목록에 없다", sorted(calls)))
        if want == R and mode != R:
            bad.append((name, "늘 되돌리는데", mode))
        if want != R:
            got = {v: x.get(v) for v in want}
            #   실제 값이 들어 있는가만 본다 — 폭은 반복문을 넓히는 규칙의 일이고 여기서 볼 것이 아니다(처음엔 폭까지 적었다가 엔진으로 돌려 보고 고침)
            box = {v: [int(q) for q in str(g).strip("[]").split(",")] if str(g).startswith("[") else None for v, g in got.items()}
            if any(box[v] is None or not box[v][0] <= n <= box[v][1] for v, n in want.items()) or mode == R:
                bad.append((name, "값", got, want, mode))
        if len({n.id for n in ev.cfg.nodes}) != len(ev.cfg.nodes):
            bad.append((name, "노드 이름표가 겹친다"))
    for b in bad:
        print("FAIL", *b)
    print("%d 가운데 %d 통과" % (len(T), len(T) - len({b[0] for b in bad})), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


main()
