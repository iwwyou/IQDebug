# -*- coding: utf-8 -*-
"""시간 측정의 관찰(evaluation/measure/common.py `observe`·`observe_after`)이 문장의 직전과 직후 값을 바로 읽는가 (LOG_impl I-2026-12-21-216).

문장의 꼴마다 한 함수를 만들어 그 줄에 멈춘다. 값이 하나로 정해지는 꼴만 쓰므로 기대값은 손으로 센 것이다.
한 문장이 여러 지점으로 나뉘지 않는지도 함께 본다: 그 줄에 걸린 지점의 역할이 표와 같아야 한다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_observe_after.py"""
import contextlib, io, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evaluation" / "measure")]
import engine_api                                     # noqa: E402
import common as M                                    # noqa: E402

HEAD = """interface IT {
    function q(uint256 x) external returns (uint256);
}
contract C {
    IT it;
    uint256 public t;
    uint256 public u;
    struct P {
        uint256 x;
        uint256 y;
    }
    mapping(uint256 => P) ps;
    event E(uint256 v);
    modifier m() {
        t = 1;
        _;
        t = t + 1000;
    }
    function add(uint256 a) internal returns (uint256) {
        t = t + a;
        return t;
    }
    function two(uint256 a) internal pure returns (uint256, uint256) {
        return (a, a + 1);
    }
    function ok(uint256 a) public returns (bool) {
        t = t + a;
        return true;
    }
    function bad() internal pure returns (uint256) {
        revert("no");
    }
    function f(uint256 p) public MOD returns (uint256 r) {
        t = 1;
        u = 7;
"""
# 이름: (앞 문장들, 볼 문장(여러 줄이면 첫 줄에 멈춘다), 뒤 문장들, 볼 변수, 직전 값, 직후에 볼 변수(None = 같음), 직후 (상태, 값))
R = lambda *v: ["[%s,%s]" % (x, x) for x in v]
CASES = {
    "대입": ([], ["t = t + 10;"], [], ["t"], R(1), None, ("ok", R(11))),
    "더해 대입": ([], ["t += 10;"], [], ["t"], R(1), None, ("ok", R(11))),
    "++": ([], ["t++;"], [], ["t"], R(1), None, ("ok", R(2))),
    "delete": ([], ["delete u;"], [], ["u"], R(7), None, ("ok", R(0))),
    "선언": ([], ["uint256 z = t + 4;"], ["t = z;"], ["t"], R(1), ["t", "z"], ("ok", R(1, 5))),
    "선언, 호출": ([], ["uint256 z = add(4);"], ["t = z + 1;"], ["t"], R(1), ["t", "z"], ("ok", R(5, 5))),
    "튜플 선언": ([], ["(uint256 a, uint256 b) = two(u);"], ["t = a + b;"], ["u"], R(7), ["u", "a", "b"], ("ok", R(7, 7, 8))),
    "겹친 호출": ([], ["u = add(add(2));"], [], ["t", "u"], R(1, 7), None, ("ok", R(6, 6))),
    "호출 둘": ([], ["u = add(2) + add(3);"], [], ["t", "u"], R(1, 7), None, ("ok", R(6, 10))),   # 이항식은 오른쪽부터 계산된다(CALL_ORDER_DESIGN, 실측)
    "삼항": ([], ["u = t == 1 ? add(2) : add(30);"], [], ["t", "u"], R(1, 7), None, ("ok", R(3, 3))),
    "단락": ([], ["bool k = t == 1 && ok(5);"], ["u = k ? 1 : 0;"], ["t"], R(1), ["t", "k"], ("ok", R(6, 1))),
    "호출문": ([], ["add(9);"], [], ["t"], R(1), None, ("ok", R(10))),
    "여러 줄": ([], ["u = add(", "    2", ");"], [], ["t", "u"], R(1, 7), None, ("ok", R(3, 3))),
    "emit": ([], ["emit E(add(3));"], [], ["t"], R(1), None, ("ok", R(4))),
    "struct 칸": ([], ["ps[3].x = t + 1;"], [], ["t"], R(1), None, ("ok", R(1))),
    "unchecked 안": (["unchecked {"], ["t = t + 2;"], ["}"], ["t"], R(1), None, ("ok", R(3))),
    "if 안": (["if (p > 5) {"], ["t = t + 2;"], ["}"], ["t"], R(1), None, ("ok", R(3))),
    "if 조건, 호출": ([], ["if (add(2) > 1) {"], ["u = 9;", "}"], ["t"], R(1), None, ("ok", R(3))),
    "require": ([], ["require(p == 5);"], ["u = p;"], ["p"], None, None, ("ok", R(5))),
    "require, 호출": ([], ["require(ok(5));"], [], ["t"], R(1), None, ("ok", R(6))),
    "assert": ([], ["assert(p == 6);"], ["u = p;"], ["p"], None, None, ("ok", R(6))),
    "require 늘 실패": ([], ["require(t == 2);"], [], ["t"], R(1), None, ("ends_here", None)),
    "넘침": ([], ["u = t - 2;"], [], ["t", "u"], R(1, 7), None, ("ends_here", None)),
    "부른 함수의 되돌림": ([], ["u = bad();"], [], ["u"], R(7), None, ("ends_here", None)),
    "revert": (["if (p > 5) {"], ["revert(\"x\");"], ["}"], ["t"], R(1), None, ("ends_here", None)),
    "return, 호출": ([], ["return add(3);"], [], ["t"], R(1), None, ("ok", R(4))),
    "try": ([], ["try it.q(add(3)) returns (uint256 v) {"], ["    u = v;", "} catch {", "    u = 8;", "}"], ["t"], R(1), None, ("ok", R(4))),
    "반복문 뒤": (["for (uint256 i = 0; i < 2; i++) {", "    u = u + 0;", "}"], ["t = t + 5;"], [], ["t"], R(1), None, ("ok", R(6))),
    "없는 이름": ([], ["t = 3;"], [], ["t"], R(1), ["t", "zz"], ("var_missing", R(3))),
    "after_vars 가 빈 목록": ([], ["t = 3;"], [], ["t"], R(1), [], ("ok", [])),
}
FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        FAILS.append(name)


def cfg_of(src):
    s = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        r = s.analyze_source(src, contract="C", func="f")
        ev = s.evaluate({}, contract="C", func="f")
    return ev.cfg


def main():
    for name, (pre, stmt, post, vs, want0, avs, (st1, want1)) in CASES.items():
        for mod in ("", "m"):                         # modifier 가 붙어도 같다(앞의 t = 1 은 본문이 다시 쓴다)
            body = pre + stmt + post
            src = HEAD.replace(" MOD ", " m " if mod else " ") + "".join("        %s\n" % x for x in body) + "    }\n}\n"
            line = HEAD.count("\n") + len(pre) + 1
            tag = name + (" / modifier" if mod else "")
            try:
                cfg = cfg_of(src)
            except Exception as e:                    # noqa: BLE001
                check(tag, False, "%s: %s" % (type(e).__name__, str(e)[:200])); continue
            pt = {"file": "C.sol", "line": line, "vars": vs, **({} if avs is None else {"after_vars": avs})}
            b = M.observe(cfg, pt)
            a = M.observe_after(cfg, pt, b)
            got0 = [b["values"][v].get(v) for v in vs] if "values" in b else None
            got1 = [a["values"][v].get(v) for v in (vs if avs is None else avs) if v != "zz"] if "values" in a else None
            check(tag, b["status"] == "ok" and (want0 is None or got0 == want0) and a["status"] == st1 and got1 == want1,
                  {"before": (b["status"], got0), "after": (a["status"], got1), "want": (want0, st1, want1)})
            roles = sorted("+".join(n.flags) for n in cfg.nodes if n.display_line == line and n.origin is None and "loop_body" not in n.flags)
            cond = [n for n in cfg.nodes if n.id == b.get("node") and n.cond_type]
            if not cond:                              # 조건이 아닌 문장은 지점이 하나뿐이다
                check(tag + " — 지점 하나", len(roles) == 1, roles)
    # 직전을 읽지 못한 까닭은 그대로 물려받는다
    cfg = cfg_of(HEAD.replace(" MOD ", " ") + "        if (t == 2) {\n            u = 3;\n        }\n    }\n}\n")
    n = HEAD.count("\n")
    for want, pt in (("no_point", None), ("not_landable", {"line": 99999, "vars": ["t"]}), ("unreachable", {"line": n + 2, "vars": ["t"]})):
        b = M.observe(cfg, pt)
        a = M.observe_after(cfg, pt, b)
        check("물려받음 " + want, b["status"] == want and a == {"status": want}, (b, a))
    print("ALL PASS" if not FAILS else "FAILED %d: %s" % (len(FAILS), FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
