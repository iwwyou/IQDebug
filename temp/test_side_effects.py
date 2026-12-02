"""(2026-11-30) 식 안의 부수효과 · 나머지 연산의 0 제수 · 두 갈래 불가 · && 단락 평가 회귀.

실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_side_effects.py
기대값은 forge 로 확인한 실제 실행 결과를 포함해야 한다(KNOWN_ISSUES I24).
"""
import sys, io, pathlib, contextlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import engine_api

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


def run(src, func, vals, contract="C"):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        s = engine_api.EngineSession()
        s.analyze_source(src)
        s.structure(contract=contract, func=func)
        return s.evaluate(vals, contract=contract, func=func)


def exit_state(ev):
    for n in ev.cfg.nodes:
        if n.id == ev.cfg.exit:
            return n.state or {}
    return {}


def ret_state(ev):
    """return 문 노드들의 상태(값)."""
    return [n.state or {} for n in ev.cfg.nodes if n.id.startswith("Return")]


def iv(x):
    return {"t": "interval", "lo": str(x[0]), "hi": str(x[1])}


def has(state, name, text):
    v = state.get(name)
    return v is not None and text.replace(" ", "") in str(v).replace(" ", "")


P = "pragma solidity ^0.8.0;\n"

# 1. 후위·전위 증감의 값과 변경
ev = run(P + """contract C {
    uint256 n;
    uint256 a;
    uint256 b;
    function f() public {
        a = n++;
        b = ++n;
    }
}""", "f", {"n": iv((5, 5))})
st = exit_state(ev)
check("postfix value a == 5", has(st, "a", "[5, 5]"), st)
check("prefix value b == 7", has(st, "b", "[7, 7]"), st)
check("n == 7", has(st, "n", "[7, 7]"), st)

# 2. index 안의 증감 (MinHeap / StringHelpers 형태)
ev = run(P + """contract C {
    uint256[] h;
    uint256 size;
    uint256 last;
    function f() public {
        last = h[--size];
    }
}""", "f", {"size": iv((1, 1)), "h[0]": iv((9, 9))})
st = exit_state(ev)
check("--size applied (size == 0)", has(st, "size", "[0, 0]"), st)
check("h[--size] reads h[0] == 9", has(st, "last", "[9, 9]"), st)

# 3. 조건식 안의 대입 (Payment) — 참 갈래에서 amount 가 좁혀진다
ev = run(P + """contract C {
    uint256 bal;
    uint256 out;
    function f() public {
        uint256 amount;
        out = 100;
        if ((amount = bal) > 0) {
            out = amount;
        }
    }
}""", "f", {"bal": iv((0, 10))})
st = exit_state(ev)
check("assign-in-condition: true branch narrows amount (out == [1,100])", has(st, "out", "[1, 100]"), st.get("out"))

# 4. 조건식 안의 복합 대입 (BorrowLogic UserConfiguration 형태)
ev = run(P + """contract C {
    function f(uint256 x) public pure returns (uint256) {
        unchecked {
            uint256 id;
            while ((x >>= 2) > 0) {
                id += 2;
            }
            return id / 2;
        }
    }
}""", "f", {"x": iv((0, 100))})
check("compound-assign in while condition evaluates", ev is not None)

# 5. require 안의 nonce 증가 (Comp delegateBySig 형태)
ev = run(P + """contract C {
    mapping(address => uint256) nonces;
    function f(address s, uint256 nonce) public {
        require(nonce == nonces[s]++, "bad nonce");
    }
}""", "f", {"nonce": iv((3, 3)), "s": {"t": "address", "id": 1001}, "nonces[s]": iv((3, 3))})   # (2026-12-01) 규칙 B — 키의 index 변수 s 를 입력
st = exit_state(ev)
check("nonces[s]++ applied (== 4)", has(st, "nonces[AddressSet({1001})]", "[4, 4]"),   # 구체 칸(s = address 1001)
      {k: v for k, v in st.items() if "nonce" in k})

# 6. 단락 오른쪽의 부수효과 = 조건부 효과 (실행됐을 수도, 아닐 수도)
ev = run(P + """contract C {
    uint256 n;
    function f(bool c) public {
        if (c && n++ > 0) {
            c = false;
        }
    }
}""", "f", {"n": iv((5, 5))})
st = exit_state(ev)
check("side effect under && is conditional (n in [5,6])", has(st, "n", "[5, 6]"), st.get("n"))

# 6b. DSMath / SafeMath mul — require(y == 0 || (z = x * y) / y == x)
ev = run(P + """contract C {
    function mul(uint256 x, uint256 y) public pure returns (uint256 z) {
        require(y == 0 || (z = x * y) / y == x, "mul-overflow");
    }
}""", "mul", {"x": iv((3, 3)), "y": iv((4, 4))}, contract="C")
st = exit_state(ev)
check("DSMath mul: z == 12 when y != 0", has(st, "z", "[12, 12]"), st.get("z"))
ev = run(P + """contract C {
    function mul(uint256 x, uint256 y) public pure returns (uint256 z) {
        require(y == 0 || (z = x * y) / y == x, "mul-overflow");
    }
}""", "mul", {"x": iv((3, 3)), "y": iv((0, 4))}, contract="C")
st = exit_state(ev)
check("DSMath mul: y in [0,4] -> z in [0,12]", has(st, "z", "[0, 12]"), st.get("z"))

# 7. 나머지 연산: 0 을 포함하는 제수 (FullMath mulDivRoundingUp 형태)
ev = run(P + """contract C {
    uint256 r;
    function f(uint256 a, uint256 b, uint256 d) public {
        r = 0;
        if (mulmod(a, b, d) > 0) {
            r = 1;
        }
    }
}""", "f", {"a": iv((0, 10)), "b": iv((0, 10)), "d": iv((0, 10))})
st = exit_state(ev)
check("x % [0,n] is not always-revert (EXIT reachable, r may be 1)", has(st, "r", "1]"), st)

# 8. && 단락 평가 — 범위 밖 접근이 식 전체를 ⊥ 로 만들지 않는다
ev = run(P + """contract C {
    uint256[] arr;
    uint256 r;
    function f(uint256 i) public {
        r = 0;
        if (i < arr.length && arr[i] > 5) {
            r = 1;
        }
    }
}""", "f", {"i": iv((0, 3)), "arr[0]": iv((9, 9))})
st = exit_state(ev)
check("&& short-circuit: EXIT reachable with r in {0,1}", has(st, "r", "[0, 1]"), st)

print("\n" + ("ALL PASS" if not FAILS else f"FAILED: {FAILS}"))
