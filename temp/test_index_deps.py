"""(2026-12-02) 규칙 A 의 대상(인덱스 변수) 분석 회귀 — Analyzer/IndexDeps, INPUT_KEY_MODEL_DESIGN v0.5 §3.1·§10.

직접·데이터·제어 의존 / 접근 여부만 정하는 조건·require 는 제외 / callee 조기 반환 / 루프 / 배열 제외 / 배열을 거친 mapping 키 /
IReturn 제외 / 상태변수 경유 / callee·modifier 인자 번역 / 범위 입력 거부(index_var_range).
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_index_deps.py
"""
import sys, io, pathlib, contextlib, faulthandler
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import engine_api

faulthandler.dump_traceback_later(600, exit=True)
FAILS = []
P = "pragma solidity ^0.8.0;\n"


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


def ivars(body, func="f", contract="C"):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            s = engine_api.EngineSession()
            s.analyze_source(P + body)
            st = s.structure(contract=contract, func=func)
            info = s.index_vars_info()          # (2026-12-02) 지연 계산 — structure 는 인덱스 변수를 계산하지 않는다
        return dict(info["vars"]), {d.key: d.indexVar for d in st.debug_slots}, s, None
    except Exception as e:                      # noqa: BLE001
        return {}, {}, None, f"{type(e).__name__}: {str(e)[:200]}"


def C(fn, extra=""):
    return ("contract C {\n    mapping(uint256 => uint256) m;\n    uint256[] arr;\n    uint256 r;\n" + extra + fn + "\n}")


iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        r = m[x];
    }"""))
check("direct key", iv.get("x") == "direct" and sl.get("x") == "direct", err or (iv, sl))

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        uint256 i = x * 2;
        r = m[i];
    }"""))
check("data via local", iv.get("x") == "data", err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        uint256 i = 2;
        if (x > 3) {
            i = 1;
        }
        r = m[i];
    }"""))
check("control: branch changes key value", iv.get("x") == "control", err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x, uint256 k) public {
        if (x < 10) {
            r = m[k];
        }
    }"""))
check("access-only condition not counted", "x" not in iv and iv.get("k") == "direct", err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x, uint256 k) public {
        require(x > 0, "x");
        uint256 i = k;
        r = m[i];
    }"""))
check("require condition not counted", "x" not in iv and iv.get("k") == "data", err or iv)

iv, sl, _s, err = ivars(C("""    function g(uint256 x) internal pure returns (uint256) {
        if (x > 3) {
            return 1;
        }
        return 2;
    }
    function f(uint256 y) public {
        r = m[g(y)];
    }"""))
check("callee early return -> control through call", "y" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        uint256 i = 0;
        while (i < x) {
            i++;
        }
        r = m[i];
    }"""))
check("loop bound controls key", iv.get("x") == "control", err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        uint256 i = x * 2;
        r = arr[i];
    }"""))
check("array index not counted", "x" not in iv and "x" in sl, err or (iv, sl))   # (v23 사본, 검증 요청 2026-12-23) iv 는 비는 것이 기대 — 분석이 돌아 칸을 냈음을 sl 로 함께 단언

iv, sl, _s, err = ivars(C("""    function f(uint256 i) public {
        r = m[arr[i]];
    }"""))
check("mapping key through array element", iv.get("i") == "direct" and "arr" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function f() public {
        uint256 id = oracle.getId();
        r = m[id];
    }""", extra="    IOracle oracle;\n").replace("contract C {", "interface IOracle {\n    function getId() external view returns (uint256);\n}\ncontract C {"))
check("IReturn is not a source", not ({k for k in iv} - {"oracle"}) and "oracle" not in iv and any(k.startswith("m[") for k in sl), err or (iv, sl))   # (v23 사본, 검증 요청 2026-12-23) iv 는 비는 것이 기대 — 분석이 돌아 칸을 냈음을 sl 로 함께 단언

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        owner = x;
        r = m[owner];
    }""", extra="    uint256 owner;\n"))
check("through state variable write", "x" in iv and "owner" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function h(uint256 p) internal view returns (uint256) {
        return m[p];
    }
    function f(uint256 y, uint256 z) public {
        r = h(y) + z;
    }"""))
check("callee key translated to caller arg", iv.get("y") == "direct" and "z" not in iv, err or iv)

iv, sl, _s, err = ivars(C("""    modifier onlyM(uint256 p) {
        require(m[p] > 0, "m");
        _;
    }
    function f(uint256 q, uint256 z) public onlyM(q) {
        r = z;
    }"""))
check("modifier key translated", "q" in iv and "z" not in iv, err or iv)


iv, sl, _s, err = ivars(C("""    function f(uint256 value) public {
        bytes memory buffer = new bytes(3);
        buffer[value % 3] = 0x30;
        r = value;
    }"""))
check("local bytes index not counted (declared type)", "value" not in iv and "value" in sl, err or (iv, sl))   # (v23 사본, 검증 요청 2026-12-23) iv 는 비는 것이 기대 — 분석이 돌아 칸을 냈음을 sl 로 함께 단언


# (2026-12-02) 경로 단위 — 상태 struct 의 다른 필드·지역 struct 의 다른 필드는 인덱스 변수가 아니다
#   (v23 사본, 검증 요청 2026-12-23 헛통과 훑기) "다른 필드는 인덱스 변수가 아니다" 는 그 칸이 있을 때만 뜻이 있다 — 칸이 있음도 단언한다
iv, sl, _s, err = ivars(C("""    function f() public {
        r = m[cfg.id] + cfg.amount;
    }""", extra="    struct Cfg {\n        uint256 id;\n        uint256 amount;\n    }\n    Cfg cfg;\n"))
check("state struct: only the key field", sl.get("cfg.id") == "direct" and "cfg.amount" in sl and not sl["cfg.amount"], err or sl)

iv, sl, _s, err = ivars(C("""    struct V {
        uint256 k;
        uint256 sum;
    }
    function f(uint256 a, uint256 b) public {
        V memory v;
        v.k = a;
        v.sum = b * 2;
        r = m[v.k] + v.sum;
    }"""))
check("local struct: field-sensitive", iv.get("a") == "data" and "b" not in iv, err or iv)


iv, sl, _s, err = ivars(C("""    function f(uint256 id) public {
        Cfg storage c = cfgs[id];
        r = m[c.key] + c.amount;
    }""", extra="    struct Cfg {\n        uint256 key;\n        uint256 amount;\n    }\n    mapping(uint256 => Cfg) cfgs;\n"))
check("storage ref member: only that field", sl.get("cfgs[id].key") == "data" and "cfgs[id].amount" in sl and not sl["cfgs[id].amount"]
      and iv.get("id") == "direct", err or (sl, iv))   # cfgs[id] 자체가 mapping 접근


# (2026-12-02) 경로 폭주 회귀 — 같은 상태변수의 필드를 읽어 다시 쓰기(ComptrollerG7 updateCompSupplyIndex 형태)가 고정점 반복마다
#   경로를 늘려 지수적으로 커졌다(9GB). 빨리 끝나야 하고 키 필드만 잡혀야 한다.
import time as _t
_t0 = _t.perf_counter()
iv, sl, _s, err = ivars(C("""    struct St {
        uint256 index;
        uint256 blk;
    }
    mapping(uint256 => St) st;
    function upd(uint256 c) internal {
        for (uint256 j = 0; j < 3; j++) {
            st[c] = St({index: st[c].index + st[c].blk, blk: st[c].blk + st[c].index});
        }
    }
    function f(uint256 c) public {
        upd(c);
        upd(c);
        r = m[st[c].index];
    }"""))
check("self-referential struct write terminates quickly", err is None and _t.perf_counter() - _t0 < 30, err or (_t.perf_counter() - _t0))
check("self-referential struct: key field marked", sl.get("st[c].index") in ("direct", "data"), err or sl)


# (2026-12-02) using-for 후보는 받는 쪽 타입으로 거른다 — `apy.add(x)`(uint)가 같은 이름의 Set.add(set, value) 로 붙으면 안 된다(BSB)
iv, sl, _s, err = ivars("""library SafeM {
    function add(uint256 a, uint256 b) internal pure returns (uint256) {
        return a + b;
    }
}
library SetL {
    struct S {
        mapping(uint256 => uint256) idx;
    }
    function add(S storage s, uint256 v) internal returns (bool) {
        s.idx[v] = 1;
        return true;
    }
}
contract C {
    using SafeM for uint256;
    using SetL for SetL.S;
    SetL.S holders;
    uint256 extra;
    uint256 r;
    function f(uint256 base) public {
        uint256 apy = base;
        apy = apy.add(extra);
        r = apy;
    }
}""")
check("using-for filtered by receiver type", "extra" not in iv and "base" not in iv and "base" in sl, err or (iv, sl))   # (v23 사본, 검증 요청 2026-12-23) iv 는 비는 것이 기대 — 분석이 돌아 칸을 냈음을 sl 로 함께 단언


# (2026-12-02) struct 파라미터도 경로 단위 — 키 필드만(BorrowLogic.executeBorrow 의 params.* 가 전부 잡혔다), callee 로 넘겨도
iv, sl, _s, err = ivars(C("""    struct P {
        uint256 id;
        uint256 amount;
    }
    function g(P memory q) internal view returns (uint256) {
        return m[q.id];
    }
    function f(P memory p) public {
        r = g(p) + p.amount;
    }"""))
check("struct param: only key field (through callee)", sl.get("p.id") == "direct" and "p.amount" in sl and not sl["p.amount"], err or (sl, iv))


# (2026-12-02) 상태변수 쓰기도 경로 단위 — 같은 struct 의 다른 필드에 쓴 값이 키 필드로 섞이지 않는다(AOC_BEP userInfo.balance/.level)
iv, sl, _s, err = ivars(C("""    struct U {
        uint256 bal;
        uint256 level;
    }
    mapping(uint256 => U) ui;
    mapping(uint256 => uint256) bals;
    function upd(uint256 a) internal {
        ui[a].bal = bals[a];
        ui[a].level = 2;
    }
    function f(uint256 a) public {
        upd(a);
        r = m[ui[a].level];
    }"""))
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 21) callee 가 ui[a].level = 2 로 먼저 써서 m[ui[a].level] 의 읽기는 칸 m[2] 이고
#   ui[a].level 은 입력이 아니다(DECISIONS 55 3층). 다른 필드(bal ← bals[a])가 섞이면 열쇠가 상수 하나가 아니게 되어 m[2] 가 나오지 않는다.
check("state write path-sensitive: other field not mixed", "bals" not in iv and "bals[a]" in sl and not sl["bals[a]"] and "m[2]" in sl and "ui[a].level" not in sl,
      err or (iv, sl))


# (2026-12-02, 검토 라운드 11) 놓침 회귀 — 각 경우 인덱스 변수가 빠지면 안 된다
SD = "    uint256 key;\n    struct D {\n        uint256 key;\n    }\n    D d;\n"
iv, sl, _s, err = ivars(C("""    function upd(D storage p, uint256 x) internal {
        p.key = x;
    }
    function f(uint256 x) public {
        upd(d, x);
        r = m[d.key];
    }""", extra=SD))
check("R11 storage-ref param write reaches caller storage", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        D storage p = d;
        p.key = x;
        r = m[d.key];
    }""", extra=SD))
check("R11 local storage-ref alias write", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    modifier ch(uint256 x) {
        key = x;
        _;
    }
    function f(uint256 x) public ch(x) {
        r = m[key];
    }""", extra=SD))
check("R11 modifier write -> body key", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    modifier post() {
        _;
        r = m[key];
    }
    function f(uint256 x) public post {
        key = x;
    }""", extra=SD))
check("R11 body write -> modifier key after _", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function g() internal view returns (uint256) {
        return m[key];
    }
    function f(uint256 x) public {
        key = x;
        r = g();
    }""", extra=SD))
check("R11 caller write -> callee key", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function setKey() internal {
        key = 1;
    }
    function f(bool flag) public {
        key = 0;
        if (flag) {
            setKey();
        }
        r = m[key];
    }""", extra=SD))
check("R11 conditional callee write -> control", iv.get("flag") == "control", err or iv)

iv, sl, _s, err = ivars(C("""    function walk(uint256 n, uint256 k, uint256 inc) internal returns (uint256) {
        if (n == 0) {
            return m[k];
        }
        return walk(n - 1, k + inc, inc);
    }
    function f(uint256 x) public {
        r = walk(2, 0, x);
    }"""))
check("R11 recursion: summary iterated", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    function f(bool reset) public {
        if (reset) {
            delete key;
        }
        r = m[key];
    }""", extra=SD))
check("R11 delete under branch", iv.get("reset") == "control", err or iv)

iv, sl, _s, err = ivars(C("""    function f(bool flag) public {
        uint256 i = 0;
        bool ig = flag && (++i > 0);
        r = m[i];
    }"""))
check("R11 side effect inside expression (guarded)", "flag" in iv, err or iv)

_chain = "\n".join(f"        uint256 a{i};" for i in range(66)) + "\n" + \
         "\n".join(f"        a{i} = a{i - 1};" for i in range(65, 0, -1)) + "\n        a0 = x;\n        r = m[a65];"
iv, sl, _s, err = ivars(C("    function f(uint256 x) public {\n" + _chain + "\n    }"))
check("R11 long reverse chain converges (no 60 cap)", "x" in iv and not getattr(_s, "_index_unknown", None), err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x) public {
        assembly {
            sstore(0, x)
        }
        r = m[key];
    }""", extra=SD))
check("R11 Yul storage write -> dependency_unknown", bool(_s and _s._index_unknown), err or (iv, _s and _s._index_unknown))

iv, sl, _s, err = ivars("""library L {
    function keyOf(uint256 self, uint256 x) internal pure returns (uint256) {
        return self + x;
    }
}
contract C {
    using L for uint;
    mapping(uint256 => uint256) m;
    uint256 r;
    function f(uint256 x) public {
        uint256 a = 3;
        r = m[a.keyOf(x)];
    }
}""")
check("R11 using-for uint vs uint256 keeps candidate", "x" in iv, err or iv)

iv, sl, _s, err = ivars(C("""    struct St {
        uint256 index;
        uint256 blk;
    }
    mapping(uint256 => St) st;
    function f(uint256 c, uint256 amt) public {
        St storage s = st[c];
        s.blk = amt;
        r = m[c];
    }"""))
check("R11 storage-ref index dep is not an alias target (no false key)", "amt" not in iv and "c" in iv, err or iv)

# (2026-12-03) using-for 받는 쪽이 라이브러리 struct(한정자 붙은 타입 이름 `L.S` ↔ 파라미터 `S`) — 진짜 후보가 빠지면 안 된다(ERC721 EnumerableMap)
iv, sl, _s, err = ivars("""library L {
    struct S {
        mapping(bytes32 => uint256) idx;
    }
    function get(S storage s, uint256 key) internal view returns (uint256) {
        return s.idx[bytes32(key)];
    }
}
contract C {
    using L for L.S;
    L.S owners;
    uint256 r;
    function f(uint256 tokenId) public {
        r = owners.get(tokenId);
    }
}""")
check("R11 using-for on qualified library struct type", iv.get("tokenId") in ("direct", "data"), err or iv)

iv, sl, _s, err = ivars(C("""    function f(uint256 x, uint256 k) public returns (uint256) {
        if (x == 0) {
            return m[1];
        }
        return m[2] + k;
    }"""))
check("R11 early return choosing between constant keys: x not counted", "x" not in iv and "k" in sl, err or (iv, sl))   # (v23 사본, 검증 요청 2026-12-23) iv 는 비는 것이 기대 — 분석이 돌아 칸을 냈음을 sl 로 함께 단언


# 범위 입력 거부
def ev(body, vals, func="f"):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        s = engine_api.EngineSession()
        s.analyze_source(P + body)
        s.structure(contract="C", func=func)
        e = s.evaluate(vals, contract="C", func=func)
    return e


e = ev(C("""    function f(uint256 x, uint256 z) public {
        uint256 i = x * 2;
        r = m[i] + z;
    }"""), {"x": {"t": "interval", "lo": "1", "hi": "3"}, "z": {"t": "interval", "lo": "1", "hi": "3"}})
rs = [(d.message.split(":", 1)[0], d.inputReason) for d in e.diagnostics or []]
check("range on index var rejected, other range kept", ("x", "index_var_range") in rs and not any(k == "z" for k, _ in rs), rs)
e = ev(C("""    function f(uint256 x, uint256 z) public {
        uint256 i = x * 2;
        r = m[i] + z;
    }"""), {"x": {"t": "interval", "lo": "2", "hi": "2"}})
check("singleton on index var accepted", not (e.diagnostics or []), [(d.message) for d in e.diagnostics or []])

# (2026-12-02, 사용자 승인) 지연 계산 — structure·값 하나 입력에서는 분석하지 않고, 정수 슬롯에 범위가 올 때만
_LZ = C("""    function f(uint256 x, uint256 z) public {
        uint256 i = x * 2;
        r = m[i] + z;
    }""")
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    _s = engine_api.EngineSession()
    _s.analyze_source(P + _LZ)
    _s.structure(contract="C", func="f")
    _a = _s._index_vars is None
    _s.evaluate({"x": {"t": "interval", "lo": "2", "hi": "2"}, "z": {"t": "interval", "lo": "1", "hi": "1"}}, contract="C", func="f")
    _b = _s._index_vars is None
    _e = _s.evaluate({"x": {"t": "interval", "lo": "1", "hi": "3"}}, contract="C", func="f")
    _c = _s._index_vars is not None and not _s._index_kinds
check("lazy: structure and singleton inputs do not run the analysis", _a and _b, (_a, _b))
check("lazy: range input runs only the full pass and rejects", _c and any(d.inputReason == "index_var_range" for d in _e.diagnostics or []),
      (_c, [(d.message) for d in _e.diagnostics or []]))

print(f"\n{len(FAILS)} failed" + (": " + ", ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
