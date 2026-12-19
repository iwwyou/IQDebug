# -*- coding: utf-8 -*-
"""구체화하지 않은 칸을 "이 함수가 건드리지 않음" 으로 적는 것은 정말 건드리지 않았을 때뿐이다 (2026-12-19, KNOWN_ISSUES I105).

모름인 칸을 지우거나 모르는 코드가 바꾸면 값은 모름 그대로라 요약이 비어 있다. 예전 기록은 빈 요약을 "건드리지 않음" 으로 읽어, 실제로 0 이 된 칸을 그대로라고 적었다.
값과 따로 rest_hit·rest_keys 를 든다(Domain/Variable.py). 실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_rest_hit.py"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evaluation", "measure")]
import engine_api, common as M
from Dependencies.main import slice_solidity
SRC = """library L {
    struct Item {
        uint256 a;
        uint256 b;
    }
    struct Data {
        mapping(string => Item) s;
    }
    function dels(Data storage self, string memory key) public {
        delete self.s[key];
    }
}
abstract contract C {
    using L for L.Data;
    L.Data d;
    mapping(uint256 => L.Item) m;
    mapping(uint256 => L.Item) w;
    mapping(uint256 => uint256[]) q;
    uint256[] arr;
    uint256[] brr;
    uint256[][] aa;
    uint256[][] bb;
    uint256 n;
    function unknown() internal virtual;
    function inner(uint256 x) internal {
        uint256 t = x + block.timestamp;
        delete m[t];
    }
    function look(uint256 k) internal view returns (uint256) {
        return m[k].a;
    }
%s}
"""
# 이름: (본문, 파라미터, 볼 변수, 나머지를 건드리지 않았는가)
F = {
    "지우기": ("delete m[k];", "uint256 k", "m", True),                      # 쓴 자리가 k 칸에 남아 있다
    "지운 뒤 키가 바뀜": ("delete m[k];\nk = k + 1;", "uint256 k", "m", False),
    "지운 뒤 키를 바꾸고 다시 지움": ("delete m[k];\nk = k + 1;\ndelete m[k];", "uint256 k", "m", False),
    "지운 뒤 키를 바꾸고 다시 읽음": ("delete m[k];\nk = k + 1;\nn = m[k].a;", "uint256 k", "m", False),
    "반복하며 지움": ("for (uint256 i = 0; i < k; i++) {\ndelete m[i];\n}", "uint256 k", "m", False),
    "불린 함수의 지역변수가 키": ("inner(k);", "uint256 k", "m", False),
    "한쪽에서만 지움": ("if (k > 5) {\ndelete m[k];\n}", "uint256 k", "m", False),                # 쓴 칸이 합류에서 버려진다(다른 쪽에는 없다)
    "양쪽에서 같은 키로": ("uint256 x = m[k].a;\nif (x > 5) {\ndelete m[k];\n}", "uint256 k", "m", True),
    "한쪽에서 지우고 키를 바꿈": ("if (k > 5) {\ndelete m[k];\nk = 1;\n}", "uint256 k", "m", False),
    "양쪽에서 지우고 한쪽만 키를 바꿈": ("if (k > 5) {\ndelete m[k];\nk = 1;\n} else {\ndelete m[k];\n}", "uint256 k", "m", False),
    "string 키를 바꿈": ("d.dels(a);\na = b;", "string memory a, string memory b", "d", False),
    "string 키 배열을 돌며 지움": ("for (uint256 i = 0; i < a.length; i++) {\ndelete d.s[a[i]];\n}", "string[] memory a", "d", False),
    "숫자 키": ("delete m[5];", "uint256 k", "m", True),
    "읽기만": ("n = look(k) + m[k].b;", "uint256 k", "m", True),
    "다른 변수를 지움": ("delete w[k];\nk = 1;", "uint256 k", "m", True),
    "배열 push": ("q[k].push(3);\nk = 1;", "uint256 k", "q", False),
    "배열 pop": ("q[k].pop();\nk = 1;", "uint256 k", "q", False),
    "모르는 코드": ("unknown();", "uint256 k", "m", False),
    "모르는 코드와 배열": ("unknown();", "uint256 k", "arr", False),
    "배열을 통째로 대입": ("arr = brr;", "uint256 k", "arr", False),
    "통째 대입의 오른쪽": ("aa = bb;", "uint256 k", "bb", True),
    "배열의 배열을 통째로 대입": ("aa = bb;", "uint256 k", "aa", None),                   # None = 안쪽까지 하나도 남김없이 건드렸다
    "선택자 칸을 쓴 뒤 통째로 대입": ("bb[k].push(3);\naa = bb;", "uint256 k", "aa", None),
    "안쪽 배열만 통째로 대입": ("aa[k] = bb[k];\nk = 1;", "uint256 k", "aa", False),
    "값을 하나 씀": ("m[k].a = 0;\nk = k + 1;", "uint256 k", "m", False),
}
bad = 0
for name, (body, params, var, want) in F.items():
    fn = "    function f(%s) public {\n%s\n    }\n" % (params, "\n".join("        " + x for x in body.split("\n")))
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(); s.analyze(slice_solidity(SRC % fn), contract="C", func="f"); s.evaluate({}, contract="C", func="f")
            x = M.exit_values(s, s._ca._frozen_debug_fcfg, None)
        cells = next(v for v in x["vars"] if v["name"].split(".")[0] == var)["cells"]
        rest = [w for p, w in cells if any("rest" in q for q in p)]
        got = bool(rest) and (any if want is None else all)("unwritten" in w for w in rest)
        ok = got == bool(want) and bool(rest)
    except Exception as e:                           # noqa: BLE001
        ok, got = False, "%s %s" % (type(e).__name__, str(e)[:200])
    bad += not ok
    print(("  ok   " if ok else "  FAIL ") + name, "" if ok else f"기대 {'건드리지 않음' if want else '건드림'}, 얻음 {got}")
print("통과" if not bad else f"실패 {bad}")
sys.exit(1 if bad else 0)
