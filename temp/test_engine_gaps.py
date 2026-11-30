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

print("\n" + ("ALL PASS" if not FAILS else f"FAILED: {FAILS}"))
