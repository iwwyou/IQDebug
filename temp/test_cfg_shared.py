# -*- coding: utf-8 -*-
"""함수의 그래프(FunctionCFG)는 모든 호출과 모든 해석이 같이 쓰는 선언이다 — 해석의 결과가 거기에 남으면 다음 호출·다음 해석으로 샌다(2026-12-20, KNOWN_ISSUES I120).
(1) 불변: 해석 앞뒤로 **모든** FunctionCFG(의존성·부모의 사본까지, gc 로 찾음)의 **모든 필드**와 노드·간선의 모든 필드를 글로 적어 견준다. 바뀌어도 되는 필드는 MAY 에 이름과 까닭을 적어 둔다.
(2) 차례: 같은 세션에서 입력 A 로 돌린 뒤 B 로 돌린 것이, 새 세션에서 B 만 돌린 것과 모든 노드의 상태까지 같다. 중간에 오류로 멈춘 해석 뒤도 본다.
(3) 값 없는 선언: 모든 함수의 return_vars 를 이름과 타입만 있고 **다른 것을 읽으면 오류**가 나는 것으로 바꿔도 해석의 답이 같고, `@Post` 의 반환값 검증(검증 엔진의 대비책까지)도 같다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_cfg_shared.py"""
import contextlib, gc, io, os, pathlib, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine_api
from Dependencies import registry
from Dependencies.main import slice_solidity
from Utils.CFG import FunctionCFG, CFGNode

MAY = {  # 필드: 왜 남아도 값이 새지 않는가
    "node.return_vals": "return 문의 값. 읽는 것은 대상 함수의 검증뿐이고, 대상은 시작할 때 비운 사본이다",
    "node.fixpoint_evaluation_node_vars": "반복문의 고정점이 시작할 때 다시 정한다",
    "node.join_baseline_env": "반복문의 고정점이 시작할 때 다시 정한다",
    "node.loop_exits": "부를 때 비운다",
    "node.evaluated": "반복문을 돌았다는 표시. 읽는 곳이 없다",
    "node._se_cond": "조건식을 부수효과와 나눈 것. 식만 보고 정해지고, 식이 바뀌면 다시 만든다",
}
CACHE = {"_has_call", "_se_stmt", "_active", "_can_fail_", "_numbered", "_pid"}   # 식·문장 하나만 보고 정해지는 것을 계산해 붙여 둔 것 — 견주지 않는다
LIB = """pragma solidity ^0.8.0;
library Lib {
    struct S {
        uint256 x;
        uint256 y;
    }
    function f(uint256 x) internal pure returns (uint256 r) {
        if (x > 5) {
            r = x;
        }
    }
    function chk(uint256 x) internal pure returns (uint256 r) {
        require(x > 5);
        r = x;
    }
    function ex(uint256 x) internal pure returns (uint256 r) {
        if (x > 8) {
            return x;
        }
        r += x;
    }
    function m(uint256 x) internal pure returns (S memory s, uint256[] memory a) {
        if (x > 5) {
            s.x = x;
            a = new uint256[](x);
        }
    }
    function at(S storage p, S storage q, uint256 x) internal pure returns (S storage r) {
        r = p;
        if (x > 5) {
            r = q;
        }
    }
    function sum(uint256 n) internal pure returns (uint256 r) {
        for (uint256 i = 0; i < n; i++) {
            r += f(i);
        }
    }
}
abstract contract Base {
    uint256 public n;
    modifier once(uint256 x) {
        n = inner(x);
        _;
        n += 1;
    }
    function inner(uint256 x) internal pure virtual returns (uint256 r) {
        if (x > 5) {
            r = x;
        }
    }
}
"""
SRC = """pragma solidity ^0.8.0;
import "./Lib.sol";
contract C is Base {
    struct P {
        uint256 x;
        uint256 y;
    }
    uint256 public out;
    uint256 public o2;
    Lib.S s0;
    Lib.S s1;
    uint256[] arr;
    mapping(uint256 => uint256) mp;
    function g(uint256 x) internal pure returns (uint256 r, bool) {
        if (x > 5) {
            r = x;
        }
    }
    function cd(uint256[] calldata a) internal pure returns (uint256[] calldata r) {
        r = a;
    }
    function ms(uint256 x) internal pure returns (P memory r) {
        if (x > 5) {
            r.x = x;
        }
    }
    function key(uint256 x) internal pure returns (uint256 r) {
        if (x > 5) {
            r = 1;
        }
    }
    function end(uint256 x) internal returns (uint256 r) {
        r = x;
        if (x == 9) {
            selfdestruct(payable(msg.sender));
        }
    }
    function inner(uint256 x) internal pure override returns (uint256 r) {
        r = super.inner(x);
    }
    function t1(uint256 x) public {
        out = Lib.f(x);
        o2 = Lib.f(x) + Lib.sum(2) + Lib.ex(x) + Lib.ex(1);
    }
    function t2(uint256 x) public {
        if (x > 8) {
            out = Lib.chk(x - 8);
        } else {
            out = Lib.chk(x);
        }
    }
    function t3(uint256 x) public {
        (Lib.S memory s, uint256[] memory a) = Lib.m(x);
        out = s.x;
        o2 = a.length;
    }
    function t4(uint256 x) public {
        s0.x = 3;
        s1.x = 4;
        out = Lib.at(s0, s1, x).x;
    }
    function t5(uint256 x) public once(x) {
        (uint256 u, bool w) = g(x);
        out = w ? 0 : u;
        o2 = ms(x).x;
    }
    function t6(uint256 x) public {
        out = mp[key(x)];
        mp[key(x)] = x;
        arr.push(key(x));
        o2 = arr[arr.length - 1];
    }
    function t7(uint256 x) public {
        out = this.t8(x);
        try this.t8(x) returns (uint256 v) {
            o2 = v;
        } catch {
            o2 = 1;
        }
    }
    function t8(uint256 x) public returns (uint256 r) {
        if (x > 5) {
            r = x;
        }
        n = r;
    }
    function t9(uint256 x) public {
        out = end(x);
    }
    function ta(uint256 x, uint256[] calldata a) external {
        out = cd(a).length;
        uint256 i = 0;
        while (i < 2 && Lib.f(x) < 100) {
            i++;
        }
        o2 = i;
    }
}
"""
POST = """pragma solidity ^0.8.0;
contract C {
    uint256 public out;
    function p1(uint256 x) public returns (uint256 r) {
        if (x > 5) {
            r = x;
        }
    }
    function p2(uint256 x) public returns (uint256 r) {
        require(x > 5);
        r = x;
    }
    function p3(uint256 x) public returns (uint256 r) {
        if (x > 5) {
            return 7;
        }
        r = 2;
    }
    function p4(uint256 x) public returns (uint256 r, bool k) {
        r = x;
        k = true;
    }
    function p5(uint256 x) public returns (uint256 r) {
        for (uint256 i = 0; i < 2; i++) {
            r += x;
        }
    }
    function p6(uint256 x) public returns (uint256 r) {
        while (true) {
            r = x;
            if (r < 9) {
                return r;
            }
        }
    }
}
"""


class Decl:
    """이름과 타입만 있는 선언 — 다른 것을 읽으면 오류(hasattr 로도 넘어가지 않게 AttributeError 가 아니다)"""
    def __init__(self, v): self.identifier, self.typeInfo = v.identifier, v.typeInfo
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        raise AssertionError(f"반환 변수의 선언에서 {k} 를 읽었다")


def strip():
    n = 0
    for f in [o for o in gc.get_objects() if isinstance(o, FunctionCFG)]: f.return_vars = [v if isinstance(v, Decl) else Decl(v) for v in f.return_vars]; n += len(f.return_vars)
    return n


quiet = lambda: contextlib.redirect_stdout(io.StringIO())
iv = lambda a, b: {"x": {"t": "interval", "lo": str(a), "hi": str(b)}}
bad = n = 0


def check(ok, *what):
    global bad, n
    n += 1
    if not ok: bad += 1; print("FAIL", *[str(w)[:600] for w in what])


def dump(o, on=(), deep=0):
    """객체를 글로(값 기준 — 되돌리기가 같은 값의 새 객체로 바꾸는 것은 같다고 본다). on = 지금 펼치는 중인 객체(돌고 도는 것을 끊는다)"""
    if o is None or isinstance(o, (int, str, bool, float, bytes)): return repr(o)
    if isinstance(o, type) or callable(o): return getattr(o, "__qualname__", "fn")
    if isinstance(o, CFGNode) and deep: return "노드 " + o.uid
    if isinstance(o, FunctionCFG) and deep: return "함수 " + o.function_name
    if id(o) in on: return "돌아옴"
    on = (*on, id(o)); go = lambda x: dump(x, on, deep + 1)
    if isinstance(o, dict): return "{" + ", ".join(f"{go(k)}: {go(v)}" for k, v in o.items()) + "}"
    if isinstance(o, (list, tuple)): return "[" + ", ".join(map(go, o)) + "]"
    if isinstance(o, (set, frozenset)): return "set" + str(sorted(map(go, o)))
    at = {**{k: getattr(o, k, None) for c in type(o).__mro__ for k in (lambda z: (z,) if isinstance(z, str) else z)(getattr(c, "__slots__", ()))}, **getattr(o, "__dict__", {})}
    return type(o).__name__ + "{" + ", ".join(f"{k}: {go(v)}" for k, v in sorted(at.items()) if k not in CACHE and not (k == "arguments" and at.get("context") == "NewExpContext")) + "}"      # `new T(n)` 은 부르는 식의 인자 식을 옮겨 적는다(늘 같은 식)


def apart(a, b):
    """두 글이 갈라지는 자리의 앞뒤"""
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))); return a[max(0, i - 120):i + 100], "→", b[max(0, i - 20):i + 100]


def fields(f):
    d = {"f." + k: dump(v, (), 1) for k, v in vars(f).items() if k != "graph"}
    for x in f.graph.nodes: d.update({f"node.{k}@{x.uid}": dump(v, (), 1) for k, v in vars(x).items()})
    d["간선"] = str(sorted((a.uid, b.uid, dump(dict(sorted(e.items())), (), 1)) for a, b, e in f.graph.edges(data=True))); return d


def new(root, fn):
    with quiet(): s = engine_api.EngineSession(root); st = s.analyze(slice_solidity(SRC), contract="C", func=fn)
    assert not st.diagnostics, st.diagnostics
    return s


def ev(s, fn, v):
    try:
        with quiet(): e = s.evaluate(v, contract="C", func=fn)
    except Exception as x: return f"오류 {type(x).__name__}: {x}"                     # noqa: BLE001
    # (B-2026-12-15-413, VERIFY_I §132·§133) 해석이 돌지 않은 결과(입력 거부로 상태 없음)는 글로 돌려 비교가 빈 상태끼리 통과하지 않게 한다.
    #   예전엔 t6 의 index 변수 x 에 범위 Z 를 넣은 호출(8)이 모두 거부돼 빈 상태끼리 견줘 통과했다
    de = [d.message for d in (e.diagnostics or []) if getattr(d, "severity", None) == "error"]
    if de or not any(z.state for z in e.cfg.nodes): return f"해석 없음 {de[:2]}"
    H = {}                                                  # memory 객체의 내부 이름에는 주소가 들어 있다 — 나온 차례로 다시 매긴다
    name = lambda t: re.sub(r"[0-9a-f]{9,}", lambda m: H.setdefault(m[0], f"#{len(H)}"), t) if "@" in t else t
    R = [[(re.sub(r"\d+$", "", z.name), {name(k): name(str(w)) for k, w in (z.state or {}).items()}) for z in c.nodes] for c in [e.cfg] + list(e.callees.values())]
    return R, re.sub(r"[0-9a-f]{12}", lambda m: H.setdefault(m[0], f"#{len(H)}"), str(e.termination))      # 노드의 고유 번호도 세션마다 다르다


with tempfile.TemporaryDirectory() as td:
    root = pathlib.Path(td); (root / "sources").mkdir(); (root / "sources" / "Lib.sol").write_text(LIB, encoding="utf-8")
    with quiet(): registry.build_root(root)
    A, B, Z = iv(10, 10), iv(1, 1), iv(3, 7); FN = ["t1", "t2", "t3", "t4", "t5", "t6", "t7", "t8", "t9", "ta"]
    used, changed = set(), {}
    for fn in FN:                                           # (1)
        s = new(str(root), fn); gc.collect(); G = [o for o in gc.get_objects() if isinstance(o, FunctionCFG)]; before = [fields(f) for f in G]
        for v in (A, B, {}, iv(9, 9)):
            r = ev(s, fn, v)
            for f, b in zip(G, before):
                a = fields(f)
                for k in sorted(set(a) | set(b)):
                    if a.get(k) != b.get(k):
                        w = k.split("@")[0]
                        if w in MAY: used.add(w)
                        else: changed.setdefault((w, f.function_name), (fn, v, *apart(b.get(k) or "없음", a.get(k) or "없음")))
        check(len(G) > 20, "함수의 그래프를 너무 적게 찾음", len(G)); s.close()
        del G, before
    check(not changed, "해석이 선언을 바꿈:", len(changed), *[f"\n   {k}: {v}" for k, v in sorted(changed.items())[:int(os.environ.get("SHOW", 8))]])
    print("바뀌어도 되는 필드 가운데 실제로 바뀐 것", sorted(used), "| 바뀐 적 없는 것", sorted(set(MAY) - used))
    def idx_x(fn):                                          # (B-413) x 가 index 변수(규칙 A)인 함수 — 범위 Z 는 입력이 아니라 넣지 않는다
        with quiet(): s = new(str(root), fn); s._ensure_index_vars(); return bool(s._index_kind_of("x", "Param"))
    NOZ = {fn for fn in FN if idx_x(fn)}
    check(NOZ == {"t6"}, "x 가 index 변수인 함수(범위 Z 를 빼는 함수)가 t6 하나가 아님", sorted(NOZ))
    for fn in FN:                                           # (2)
        VS = (A, B) if fn in NOZ else (A, B, Z)
        want = {str(v): ev(new(str(root), fn), fn, v) for v in VS}
        if fn != "t9": check(all(not isinstance(w, str) for w in want.values()), fn, want)
        for first in (*VS, iv(9, 9)):
            s = new(str(root), fn); ev(s, fn, first)
            for v in (B, A, *VS[2:], B):
                got = ev(s, fn, v); check(got == want[str(v)], "앞의 해석이 남음", fn, "처음", first, "다음", v, "얻음", got if isinstance(got, str) or isinstance(want[str(v)], str) else [(x, y) for p, q in zip(got[0], want[str(v)][0]) for x, y in zip(p, q) if x != y][:2])
    s = new(str(root), "t9"); e = ev(s, "t9", iv(9, 9)); check(isinstance(e, str), "오류로 멈추는 예가 멈추지 않음", e)
    for fn in FN:                                           # (3)
        for v in ((A, B, {}) if fn in NOZ else (A, B, Z, {})):
            want, s = ev(new(str(root), fn), fn, v), new(str(root), fn); k = strip(); got = ev(s, fn, v); check(k > 5 and got == want, "선언의 값을 읽음", fn, v, got if isinstance(got, str) else "")
            if fn != "t9": check(not isinstance(got, str), "(3) 해석이 돌지 않음(B-413)", fn, v, got)
    # (B-413 그물) 옛 입력(t6 의 x 에 범위 Z)이면 해석 없이 끝난다 — 옛 판은 이것을 빈 상태끼리 견줘 통과했다
    with quiet(): _ns = new(str(root), "t6"); _ne = _ns.evaluate(Z, contract="C", func="t6")          # 그물 자리(옛 입력) — 감시의 제외 목록은 이 줄만
    check(not any(z.state for z in _ne.cfg.nodes) and any(getattr(d, "severity", None) == "error" for d in _ne.diagnostics or []),
          "그물: t6 에 Z 를 넣으면 상태 없이 끝나야 한다(옛 판은 이것을 빈 상태끼리 견줘 통과)", [d.message[:80] for d in _ne.diagnostics or []])
    seen = set()
    for fn in ("p1", "p2", "p3", "p4", "p5", "p6"):
        for op in ("== 7", "<= 7", "> 100"):
            for v in (iv(7, 7), iv(1, 1), iv(3, 7)):
                r = []
                for bare in (0, 1):
                    with quiet(): s = engine_api.EngineSession(); s.analyze(slice_solidity(POST), contract="C", func=fn)
                    if bare: strip()
                    with quiet():
                        it = [engine_api.IntentItem("Post", ("return[0] " if fn == "p4" else "returnExpression ") + op)]
                        s.evaluate(v, contract="C", func=fn); a = s.verify(it, contract="C", func=fn, debug_values=v); s._states_cache.clear(); b = s.verify(it, contract="C", func=fn, debug_values=v)
                    r += [[(x.status, x.message) for x in z] for z in (a, b)]
                check(r[0] and r[0] == r[1] == r[2] == r[3], "@Post 검증", fn, op, v, r); seen |= {x[0] for x in r[0]}
    check({"Satisfied", "Violated", "Unreachable"} <= seen, "검증의 답이 너무 한쪽이다", seen)
print(n, "가지, 실패", bad, "FAILED" if bad else "PASSED"); sys.exit(1 if bad else 0)
