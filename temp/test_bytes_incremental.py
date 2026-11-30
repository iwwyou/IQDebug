"""(2026-11-30, KNOWN_ISSUES I24-3) bytes 원소 읽기·쓰기 · this.f() memory 복사 · 증분 struct 멤버 추가(I20-8) · 사라진 슬롯(I16).

실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_bytes_incremental.py
"""
import sys, io, pathlib, contextlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import engine_api

FAILS = []
P = "pragma solidity ^0.8.0;\n"


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


def q(f):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        return f()


def exit_state(ev):
    return next((n.state or {}) for n in ev.cfg.nodes if n.id == ev.cfg.exit)


def run(src, vals=None, func="f"):
    s = engine_api.EngineSession()
    q(lambda: s.analyze_source(P + src))
    q(lambda: s.structure(contract="C", func=func))
    return exit_state(q(lambda: s.evaluate(vals or {}, contract="C", func=func)))


def iv(a, b):
    return {"t": "interval", "lo": str(a), "hi": str(b)}


TOP1 = "BytesSet(⊤"

# 1. 원소 읽기 = bytes1 ⊤ (예전: index 값을 돌려줌)
st = run("""contract C {
    bytes1 r;
    bytes1 q;
    bytes32 h;
    function f(bytes memory b) public {
        r = b[1];
        q = h[3];
    }
}""")
check("bytes memory b[1] read is ⊤", TOP1 in str(st.get("r")), st.get("r"))
check("bytes32 h[3] read is ⊤", TOP1 in str(st.get("q")), st.get("q"))

# 2. 원소 쓰기 + 지역 별칭 / callee 파라미터 / 새 버퍼
for name, body in {
    "local alias": """bytes memory b = new bytes(2);
        bytes memory b2 = b;
        b2[0] = 0x01;
        r = b[0];""",
    "callee param": """bytes memory b = new bytes(2);
        g(b);
        r = b[0];""",
}.items():
    st = run("""contract C {
    bytes1 r;
    function g(bytes memory p) internal pure {
        p[0] = 0x01;
    }
    function f() public {
        %s
    }
}""" % body)
    check(f"bytes element write ({name}) evaluates, r ⊤", TOP1 in str(st.get("r")), st.get("r"))

# 3. OpenZeppelin Strings.toString 형태
st = run("""contract C {
    string s;
    function f(uint256 value) public {
        uint256 temp = value;
        uint256 digits;
        while (temp != 0) {
            digits++;
            temp /= 10;
        }
        bytes memory buffer = new bytes(digits);
        while (value != 0) {
            digits -= 1;
            buffer[digits] = bytes1(uint8(48 + uint256(value % 10)));
            value /= 10;
        }
        s = string(buffer);
    }
}""", {"value": iv(1, 999)})
check("Strings.toString-like function evaluates", "s" in st, list(st)[:5])

# 4. this.f() — memory 인자·반환은 복사(ABI)
st = run("""contract C {
    struct S {
        uint256 v;
    }
    uint256 r;
    uint256 t;
    function g(S memory p) external pure returns (S memory) {
        p.v = 7;
        return p;
    }
    function f() public {
        S memory x = S(1);
        S memory a = this.g(x);
        t = x.v;
        a.v = 5;
        r = x.v;
    }
}""")
check("this.g(x): callee write does not reach caller x", "[1,1]" in str(st.get("t")).replace(" ", ""), st.get("t"))
check("this.g(x) return is a copy (a.v = 5 keeps x.v)", "[1,1]" in str(st.get("r")).replace(" ", ""), st.get("r"))


def incremental(A, B, vals):
    s = engine_api.EngineSession()
    q(lambda: s.analyze_source(P + A))
    q(lambda: s.structure(contract="C", func="f"))
    q(lambda: s.evaluate(vals, contract="C", func="f"))
    q(lambda: s.update(P + B))
    q(lambda: s.structure(contract="C", func="f"))
    inc = exit_state(q(lambda: s.evaluate(vals, contract="C", func="f")))
    return inc, run(B, vals)


# 5. I20-8 struct 멤버 추가 (증분 = 새 분석)
inc, fresh = incremental("""contract C {
    struct S {
        uint256 v;
    }
    S s;
    function f() public {
        s.v = 1;
    }
}""", """contract C {
    struct S {
        uint256 v;
        uint256 w;
    }
    S s;
    function f() public {
        s.v = 1;
        s.w = 2;
    }
}""", {})
check("I20-8 struct member add: incremental == fresh", inc.get("s.w") == fresh.get("s.w") == "[2,2]", (inc.get("s.w"), fresh.get("s.w")))

# 6. I16 쓰지 않게 된 변수 — 옛 입력이 남지 않는다
inc, fresh = incremental("""contract C {
    uint256 total;
    function f(uint256 n) public {
        require(n > 3);
        total = 1;
    }
}""", """contract C {
    uint256 total;
    function f(uint256 n) public {
        require(n > 3);
    }
}""", {"n": iv(5, 9), "total": iv(0, 0)})
check("I16 dropped slot: incremental == fresh", inc.get("total") == fresh.get("total"), (inc.get("total"), fresh.get("total")))

print("\n" + ("ALL PASS" if not FAILS else f"FAILED: {FAILS}"))
