"""(2026-11-30, KNOWN_ISSUES I24-1) 표본 실패에서 나온 엔진 공백 회귀.

빈 몸체 + modifier · `new C(..)` · 라이브러리 한정 enum 캐스트 · 빈 virtual 함수의 튜플 반환 · `.selector`/`.address`/`interfaceId` ·
이름 있는 반환의 외부 호출 · `if` 안 try/catch(합류 노드 교착) · 정제 중 바탕 칸 없음.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_engine_gaps.py
"""
import sys, io, pathlib, contextlib, faulthandler
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import engine_api

faulthandler.dump_traceback_later(600, exit=True)     # 교착 회귀는 멈춤으로 드러난다
FAILS = []
P = "pragma solidity ^0.8.0;\n"


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


def run(src, func="f", vals=None, contract="C"):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            s = engine_api.EngineSession()
            s.analyze_source(P + src)
            s.structure(contract=contract, func=func)
            ev = s.evaluate(vals or {}, contract=contract, func=func)
        return next((n.state or {}) for n in ev.cfg.nodes if n.id == ev.cfg.exit), None
    except Exception as e:                      # noqa: BLE001
        return None, f"{type(e).__name__}: {str(e)[:160]}"


def norm(v):
    return str(v).replace(" ", "")


# 1. 몸체가 빈 함수 + modifier (AOC_BEP __Context_init_unchained)
st, err = run("""contract C {
    uint256 x;
    bool ok;
    modifier m() {
        require(ok);
        _;
    }
    function g() internal m {
    }
    function f() public {
        g();
        x = 1;
    }
}""")
check("empty body with modifier", st is not None and norm(st.get("x")) == "[1,1]", err or st.get("x"))

# 2. new C(..) = 새 주소 ⊤, 생성자 미실행
st, err = run("""contract D {
    uint256 public v;
    constructor(uint256 a) {
        v = a;
    }
}
contract C {
    address last;
    function f(uint256 a) public {
        D d = new D(a);
        last = address(d);
    }
}""")
check("new C(..) gives fresh address ⊤", st is not None and "⊤" in str(st.get("last")), err or st.get("last"))

# 3. 라이브러리 한정 enum 캐스트 (Aave DataTypes.InterestRateMode(x))
st, err = run("""library DataTypes {
    enum Mode {
        NONE,
        STABLE,
        VARIABLE
    }
}
contract C {
    DataTypes.Mode m;
    function f(uint256 r) public {
        m = DataTypes.Mode(r);
    }
}""", vals={"r": {"t": "interval", "lo": "1", "hi": "1"}})
check("library-qualified enum cast", st is not None and "STABLE" in str(st.get("m")), err or st.get("m"))

# 4. 빈 virtual 기본 구현의 튜플 반환 = 0 (OracleAbstract _readAll)
st, err = run("""contract C {
    uint256 rate;
    function _readAll(uint256 q) internal view virtual returns (uint256, uint256) {}
    function f() public {
        (rate, ) = _readAll(1);
    }
}""")
check("empty virtual tuple return is zero", st is not None and norm(st.get("rate")) == "[0,0]", err or st.get("rate"))

# 5. .selector / .address / type(I).interfaceId
st, err = run("""interface IR {
    function onR(address a) external returns (bytes4);
}
contract C {
    bytes4 s1;
    bytes4 s2;
    address a1;
    IR r;
    function f() public {
        s1 = IR.onR.selector;
        s2 = type(IR).interfaceId;
        a1 = r.onR.address;
    }
}""")
check(".selector / interfaceId / .address evaluate", st is not None and "⊤" in str(st.get("s1")) and "⊤" in str(st.get("s2")),
      err or (st.get("s1"), st.get("s2"), st.get("a1")))

# 6. 이름 있는 반환의 외부 호출 (ArthPool UniswapPairOracle(a).consult)
st, err = run("""contract Oracle {
    function consult(address t, uint256 amountIn) external view returns (uint256 amountOut) {
        amountOut = amountIn;
    }
}
contract C {
    uint256 p;
    function f(address o) public {
        uint256 q = Oracle(o).consult(o, 10);
        p = 100 / (q + 1);
    }
}""")
check("named-return external call is ⊤ (not None)", st is not None and "p" in st, err)

# 7. if 안의 try/catch — catch 가 revert 로 끝나 들어오는 간선 없는 합류 노드 (ERC1155 acceptance check)
st, err = run("""interface IR {
    function onR(address a) external returns (bytes4);
}
contract C {
    uint256 n;
    function g(address to) private {
        if (to != address(0)) {
            try IR(to).onR(to) returns (bytes4 response) {
                if (response != IR.onR.selector) {
                    revert("rejected");
                }
            } catch Error(string memory reason) {
                revert(reason);
            } catch {
                revert("non receiver");
            }
        }
    }
    function f(address to) public {
        n = 1;
        g(to);
        n = 2;
    }
}""")
check("try/catch inside if terminates", st is not None and norm(st.get("n")) == "[2,2]", err or st.get("n"))

# 8. 정제 중 바탕 칸을 못 찾음 (VVET9: src 가 ⊥ 인 경로의 allowance[src][msg.sender])
st, err = run("""contract C {
    mapping(address => mapping(address => uint256)) allowance;
    uint256 r;
    function g(address src, uint256 wad) internal {
        if (src != msg.sender && allowance[src][msg.sender] != type(uint256).max) {
            allowance[src][msg.sender] -= wad;
        }
        r = 1;
    }
    function f(uint256 wad) public {
        g(msg.sender, wad);
    }
}""")
check("refinement skips unresolved base", st is not None and norm(st.get("r")) == "[1,1]", err or st.get("r"))

# 9. (2026-12-01, I24-4-2) 도달 불가 갈래는 합류의 항등원 — 정제가 변수 하나를 ⊥ 로 만든 환경의 나머지 낡은 값이 섞이지 않는다
st, err = run("""contract C {
    address owner;
    uint256 r;
    function f(address a, bool c) public {
        address b = c ? a : owner;
        if (b != owner) {
            r = 1;
        } else {
            r = 2;
        }
    }
}""", vals={"a": {"t": "address", "id": 2}, "owner": {"t": "address", "id": 2}})
check("dead branch does not pollute join", st is not None and norm(st.get("r")) == "[2,2]", err or st.get("r"))
st, err = run("""contract C {
    address owner;
    uint256 r;
    function f(address a, bool c) public {
        address b = c ? a : owner;
        if (b != owner) {
            r = 1;
        } else {
            r = 2;
        }
    }
}""", vals={"a": {"t": "address", "id": 1}, "owner": {"t": "address", "id": 2}})
check("both branches live still joined", st is not None and norm(st.get("r")) == "[1,2]", err or st.get("r"))

# 10. (2026-12-01, I20-6) `new S[](n)` 의 struct 원소 = 0
LIB = """library L {
    struct Inner {
        uint256 a;
        uint256 b;
    }
}
"""
st, err = run(LIB + """contract C {
    uint256 r;
    function f() public {
        L.Inner[] memory xs = new L.Inner[](2);
        r = xs[1].a;
    }
}""")
check("new struct array elements are zero", st is not None and norm(st.get("r")) == "[0,0]", err or st.get("r"))

# 11. (2026-12-01, I20-7) abi.decode 의 struct·배열 타입 = 그 타입의 ⊤ (예전엔 예외)
st, err = run(LIB + """contract C {
    uint256 r;
    function f(bytes memory d) public {
        L.Inner memory x = abi.decode(d, (L.Inner));
        r = x.a;
    }
}""")
check("abi.decode struct type", st is not None and "115792089237316195423570985008687907853269984665640564039457584007913129639935" in norm(st.get("r")),
      err or st.get("r"))
st, err = run("""contract C {
    uint256 r;
    uint256 k;
    function f(bytes memory d) public {
        (uint256[] memory xs, uint256 n) = abi.decode(d, (uint256[], uint256));
        r = n;
        k = 1;
    }
}""")
check("abi.decode dynamic array in tuple", st is not None and norm(st.get("k")) == "[1,1]", err or st.get("k"))

# 12. (2026-12-01, I24-4-4) storage 참조의 같은 칸 관계 — `d = s[x]` 뒤 x 를 다시 대입하기 전까지 `d.v` 와 `s[x].v` 는 같은 칸
REF = """    struct D {
        uint256 v;
    }
    mapping(uint256 => D) s;
    uint256 r;
    uint256 r2;
"""
# (2026-12-01, 규칙 A·B) 범위 index 변수로 칸을 지정하는 입력(`s[x].v`, x ∈ [0,5])은 이제 거부된다 — 같은 진입 상태를
#   구체 칸 s[0..5].v = 2 로 준다(실행 중 s[x] 는 여전히 범위 선택자라 이 절의 같은-칸 관계 검사는 그대로다).
XV = {"x": {"t": "interval", "lo": "0", "hi": "5"}, **{f"s[{i}].v": {"t": "interval", "lo": "2", "hi": "2"} for i in range(6)}}
MAXV = "[0,115792089237316195423570985008687907853269984665640564039457584007913129639935]"
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 16) 참조 세 경우는 입력 없이 — s[x].v 는 참조로 먼저 쓴 뒤 읽어 입력이 아니고(DECISIONS 55 3층),
#   x 는 키 변수라 범위 입력이 거부된다(규칙 A). x 를 비워 ⊤ 로 두면 실행 중 s[x] 가 범위 선택자로 남는다(이 절의 원래 뜻).
XV0 = {}
st, err = run("contract C {\n" + REF + """    function f(uint256 x) public {
        D storage d = s[x];
        d.v = 1;
        r = s[x].v;
    }
}""", vals=XV0)
check("ref write seen through s[x]", st is not None and norm(st.get("r")) == "[1,1]", err or st.get("r"))
st, err = run("contract C {\n" + REF + """    function f(uint256 x) public {
        D storage d = s[x];
        s[x].v = 7;
        r = d.v;
    }
}""", vals=XV0)
check("s[x] write seen through ref", st is not None and norm(st.get("r")) == "[7,7]", err or st.get("r"))
st, err = run("contract C {\n" + REF + """    function f(uint256 x) public {
        D storage d = s[x];
        D storage e = d;
        e.v = 1;
        r = s[x].v;
        r2 = d.v;
    }
}""", vals=XV0)
check("ref of ref keeps same cell", st is not None and norm(st.get("r")) == "[1,1]" and norm(st.get("r2")) == "[1,1]",
      err or (st.get("r"), st.get("r2")))
st, err = run("contract C {\n" + REF + """    function f(uint256 x, bool c) public {
        D storage d = s[x];
        if (c) {
            x = x + 1;
        }
        d.v = 1;
        r = s[x].v;
    }
}""", vals={k: v for k, v in XV.items() if k != "x"})     # (B-2026-12-15-413, VERIFY_I §133) x 는 키 변수라 범위 입력이 거부된다(규칙 A) — V23F(2026-12-23)
#   "뺀다" 대로 명시적으로 뺀다. 예전엔 넣고 거부돼 x = ⊤ 로 돌았다(뺀 것과 같은 진입 상태, 거부에 기대던 꼴)
check("same-cell relation broken when x may change", st is not None and norm(st.get("r")) == MAXV, err or st.get("r"))
# (2026-12-02, 규칙 A) x·y 가 키에 쓰이는 파라미터면 범위 입력이 거부된다 — 실행 중 범위 선택자는 입력이 아니라 조건식으로 만든다
#   (c·e 는 bool 이고 미입력 ⊤ → x, y ∈ [0,5]).
st, err = run("contract C {\n" + REF + """    function f(bool c, bool e) public {
        uint256 x = c ? 0 : 5;
        uint256 y = e ? 0 : 5;
        D storage d = s[x];
        d = s[y];
        d.v = 1;
        r = s[x].v;
    }
}""", vals={k: v for k, v in XV.items() if k != "x"})
check("same-cell relation broken on rebind", st is not None and norm(st.get("r")) == "[1,2]", err or st.get("r"))

# 13. (2026-12-01) immutable 은 디버깅 입력(슬롯)이고, 대상을 모르는 호출 요약이 ⊤ 로 지우지 않는다
st, err = run("""abstract contract C {
    uint256 public immutable fee;
    uint256 normal;
    uint256 r;
    uint256 r2;
    constructor(uint256 f_) {
        fee = f_;
    }
    function _hook() internal virtual;
    function f() public {
        _hook();
        r = fee;
        r2 = normal;
    }
}""", vals={"fee": {"t": "interval", "lo": "30", "hi": "30"}, "normal": {"t": "interval", "lo": "5", "hi": "5"}})
check("immutable kept across unknown internal call", st is not None and norm(st.get("r")) == "[30,30]"
      and norm(st.get("r2")) == MAXV, err or (st.get("r"), st.get("r2")))

# 14. (2026-12-01 사용자 결정) 초기화식이 컴파일 타임 상수식인 immutable = 상수(슬롯 아님), 그 밖의 immutable = 입력 슬롯
_buf = io.StringIO()
try:
    with contextlib.redirect_stdout(_buf), contextlib.redirect_stderr(_buf):
        _s = engine_api.EngineSession()
        _s.analyze_source(P + """contract C {
    uint256 constant BASE = 10;
    uint256 public immutable fixedFee = 30;
    uint256 public immutable derived = BASE * 2 + 1;
    address public immutable admin = msg.sender;
    uint256 public immutable fee;
    uint256 r;
    constructor(uint256 f_) {
        fee = f_;
    }
    function f(uint256 a) public {
        r = a + fixedFee + derived + fee;
        require(admin != address(0));
    }
}""")
        _st = _s.structure(contract="C", func="f")
        _ev = _s.evaluate({"a": {"t": "interval", "lo": "1", "hi": "1"}, "fee": {"t": "interval", "lo": "5", "hi": "5"}},
                          contract="C", func="f")
    _keys = sorted(d.key for d in _st.debug_slots)
    _r = next((n.state or {}) for n in _ev.cfg.nodes if n.id == _ev.cfg.exit).get("r")
    check("constant-initialized immutable is fixed", _keys == ["a", "admin", "fee"] and norm(_r) == "[57,57]",   # (v23 사본, 검증 승인 2026-12-23) r 은 쓰기만 해 칸이 아니다(DECISIONS 56)
          (_keys, _r))
except Exception as e:                           # noqa: BLE001
    check("constant-initialized immutable is fixed", False, f"{type(e).__name__}: {e}")

# 15. (2026-12-01) 루프 본문이 늘 revert(길이 0 배열 읽기)하면 루프 출구 = ⊥ — 예전엔 빈 env 로 뒤 문장을 해석해 "may not be declared"
st, err = run("""contract C {
    address[] holders;
    function f(uint256 n) public view returns (address[] memory out) {
        address[] memory tmp = new address[](n);
        for (uint256 i = 0; i < n; i++) {
            tmp[i] = holders[i];
        }
        return tmp;
    }
}""", vals={"n": {"t": "interval", "lo": "2", "hi": "2"}, "holders.length": {"t": "interval", "lo": "0", "hi": "0"}})
# (2026-12-01) 미설정 배열은 길이 ⊤ — "빈 배열" 은 `.length = 0` 으로 명시한다(INPUT_KEY_MODEL_DESIGN §3.2)
check("loop that always reverts gives unreachable exit", st is not None and any("⊥" in str(v) for v in st.values()),
      err or st)

# 16. (2026-12-01) callee 가 늘 revert 하면 그 호출을 오른쪽에 둔 대입은 건너뛴다 — 예전엔 ⊥ env 에 memory struct 필드를 쓰다 죽었다(Pool.unlockAsset)
st, err = run("""contract C {
    struct V {
        uint256 a;
        uint256 b;
    }
    address owner;
    function g(uint256 k) internal view returns (uint256, uint256) {
        require(msg.sender == owner);
        return (k, k);
    }
    function f(uint256 k) public view returns (uint256) {
        V memory vars;
        (vars.a, vars.b) = g(k);
        return vars.a;
    }
}""", vals={"k": {"t": "interval", "lo": "1", "hi": "1"}, "owner": {"t": "address", "id": 1001},
         "msg.sender": {"t": "address", "id": 1002}})      # (2026-12-17) 호출자 빈칸 = 모름(DECISIONS 26-3) — 늘 revert 하려면 owner 가 아닌 값을 준다
check("assignment from always-reverting callee", st is not None and any("⊥" in str(v) for v in st.values()), err or st)

# 17. (2026-12-01) 배열 전체 슬롯(통째로 callee 에 넘김)의 원소 입력 `xs[0]`·`ps[1].amt` — 길이 = 입력한 원소 수
st, err = run("""contract C {
    struct P {
        address who;
        uint256 amt;
    }
    uint256 r;
    uint256 r2;
    function h(P[] memory ps) internal {
        r2 = ps[1].amt;
    }
    function g(address[] memory xs) internal {
        r = xs.length;
    }
    function f(address[] calldata assets, P[] calldata ps) external {
        g(assets);
        h(ps);
    }
}""", vals={"assets[0]": {"t": "address", "id": 1001}, "assets[1]": {"t": "address", "id": 1002},
            "ps[0].who": {"t": "address", "id": 1003}, "ps[0].amt": {"t": "interval", "lo": "5", "hi": "5"},
            "ps[1].who": {"t": "address", "id": 1004}, "ps[1].amt": {"t": "interval", "lo": "7", "hi": "7"}})
check("whole-array slot element inputs", st is not None and norm(st.get("r")) == "[2,2]" and norm(st.get("r2")) == "[7,7]",
      err or (st.get("r"), st.get("r2")))

print("\n" + ("ALL PASS" if not FAILS else f"FAILED: {FAILS}"))
import sys
sys.exit(bool(FAILS))
