"""(2026-12-01) 입력 모델 P0 회귀 — `evaluation/INPUT_KEY_MODEL_DESIGN.md` v0.5 §3.1·§3.2·§3.4·§10.

규칙 B(사용자 키 = 진입 시점의 구체 칸 하나) · 판정 사유(`missing_dependency`·`index_var_range`·Contradictory) · 키 단위 거부(다른 입력 유지) ·
같은 칸 판정 · 변수 형태 키 = 진입 시점 칸(본문에서 index 가 바뀌어도 허용) · 섞기 허용 · 동적 배열 미설정(⊤)/빈 배열(0)/원소 추가.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_input_model.py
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


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


def ad(i):
    return {"t": "address", "id": i}


def run(src, vals, func="f", contract="C"):
    """→ (exit state, diagnostics(list of (key-prefix, reason, message)), error)"""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            s = engine_api.EngineSession()
            s.analyze_source(P + src)
            s.structure(contract=contract, func=func)
            ev = s.evaluate(vals, contract=contract, func=func)
        st = next(((n.state or {}) for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
        ds = [(d.message.split(":", 1)[0], getattr(d, "inputReason", None), d.message) for d in (ev.diagnostics or [])]
        return st, ds, None
    except Exception as e:                      # noqa: BLE001
        return None, [], f"{type(e).__name__}: {str(e)[:200]}"


def norm(v):
    return str(v).replace(" ", "")


def reasons(ds, key):
    return [r for k, r, _m in ds if k.replace(" ", "") == key.replace(" ", "")]


M1 = """contract C {
    mapping(uint256 => uint256) m;
    uint256 y;
    function f(uint256 x) public returns (uint256 r) {
        r = m[x] + y;
    }
}"""

# 1. 변수 형태 키 — index 가 바뀌지 않는 경우
st, ds, err = run(M1, {"x": iv(3), "m[x]": iv(10), "y": iv(1)})
check("var key, index unchanged", st is not None and norm(st.get("r")) == "[11,11]", err or (st and st.get("r"), ds))

# 2. 변수 형태 키 = 진입 시점 칸 — 본문에서 index 가 바뀌어도 받아들인다(예전: 변수 방식 거부)
M2 = """contract C {
    mapping(uint256 => uint256) m;
    function f(uint256 x) public returns (uint256 a, uint256 b) {
        a = m[x];
        x = x + 1;
        b = m[x];
    }
}"""
st, ds, err = run(M2, {"x": iv(3), "m[x]": iv(10)})
check("var key with index modified later = entry cell", st is not None and norm(st.get("a")) == "[10,10]"
      and st.get("b") is not None and "10,10" not in norm(st.get("b")) and not reasons(ds, "m[x]"), err or (st, ds))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다

# 3. 같은 칸 — m[3] 과 m[x](x = 3): 같은 값이면 받아들이고, 다르면 Contradictory(두 키 모두 거부, 다른 입력은 유지)
st, ds, err = run(M1, {"x": iv(3), "m[x]": iv(5), "m[3]": iv(5), "y": iv(1)})
check("same cell, equal values accepted", st is not None and norm(st.get("r")) == "[6,6]", err or (st, ds))
st, ds, err = run(M1, {"x": iv(3), "m[x]": iv(5), "m[3]": iv(7), "y": iv(1)})
check("same cell, different values -> contradictory on both keys",
      err is None and reasons(ds, "m[x]") == ["contradictory"] and reasons(ds, "m[3]") == ["contradictory"], err or ds)
check("contradiction keeps other inputs", st is not None and norm(st.get("y")) == "[1,1]" and norm(st.get("x")) == "[3,3]",
      err or (st and (st.get("x"), st.get("y"))))
check("contradiction: rejected keys not applied (m[3] stays ⊤)", st is not None and norm(st.get("r")) not in ("[6,6]", "[8,8]")
      and norm(st.get("m[3]")).startswith("[0,1157920892"), err or (st and (st.get("r"), st.get("m[3]"))))

# 4. 규칙 B — 사용자 키의 인덱스 변수가 범위면 그 키만 거부(index_var_range), 인덱스 변수 입력은 그대로(키 단위·트랜잭션식).
#    소스는 m[3] 만 읽으므로 x 는 소스상 인덱스 변수가 아니다(규칙 A 대상 아님) — 사용자가 넣은 키 `m[x]` 만 거부된다.
M4 = """contract C {
    mapping(uint256 => uint256) m;
    function f(uint256 x) public returns (uint256 r, uint256 xx) {
        r = m[3];
        xx = x;
    }
}"""
st, ds, err = run(M4, {"x": iv(3, 4), "m[x]": iv(5)})
check("range index var in user key -> key rejected (index_var_range)", reasons(ds, "m[x]") == ["index_var_range"], err or ds)
check("rejected key keeps x input", st is not None and norm(st.get("xx")) == "[3,4]", err or (st and st.get("xx")))
# 4b. 규칙 A — 소스가 m[x] 를 읽으면 x 는 인덱스 변수: 범위 입력 자체를 거부(그 입력만)
M4b = """contract C {
    mapping(uint256 => uint256) m;
    uint256 y;
    function f(uint256 x) public returns (uint256 r, uint256 z) {
        r = m[x];
        z = y;
    }
}"""
st, ds, err = run(M4b, {"x": iv(3, 4), "y": iv(1, 2)})
check("rule A: range on source index var rejected, other range kept", reasons(ds, "x") == ["index_var_range"]
      and st is not None and norm(st.get("z")) == "[1,2]", err or (ds, st and st.get("z")))

# 5. 규칙 B — 인덱스 변수 미입력이면 missing_dependency
M5 = """contract C {
    mapping(address => uint256) bal;
    function f(address to) public returns (uint256 r) {
        r = bal[to];
    }
}"""
st, ds, err = run(M5, {"bal[to]": iv(5)})
check("missing index var -> missing_dependency", reasons(ds, "bal[to]") == ["missing_dependency"], err or ds)
st, ds, err = run(M5, {"to": ad(1001), "bal[to]": iv(5)})
check("index var given -> accepted", st is not None and norm(st.get("r")) == "[5,5]", err or (st, ds))

# 6. 중첩 키 — 최종 위치 판정(m[n[x]]), 입력 순서 무관
M6 = """contract C {
    mapping(uint256 => uint256) n;
    mapping(uint256 => uint256) m;
    function f(uint256 x) public returns (uint256 r) {
        r = m[n[x]];
    }
}"""
st, ds, err = run(M6, {"x": iv(3), "m[n[x]]": iv(5)})
check("nested key, inner unset -> missing_dependency", reasons(ds, "m[n[x]]") == ["missing_dependency"], err or ds)
st, ds, err = run(M6, {"x": iv(3), "n[x]": iv(7), "m[n[x]]": iv(5)})
check("nested key resolved", st is not None and norm(st.get("r")) == "[5,5]", err or (st, ds))
st, ds, err = run(M6, {"m[n[x]]": iv(5), "n[x]": iv(7), "x": iv(3)})
check("nested key, reversed input order", st is not None and norm(st.get("r")) == "[5,5]", err or (st, ds))

# 7. 섞기 허용 — 변수 형태 키와 구체 키를 한 mapping 에(예전: 섞기 금지)
M7 = """contract C {
    mapping(address => uint256) bal;
    function f(address to) public returns (uint256 a, uint256 b) {
        a = bal[msg.sender];
        b = bal[to];
    }
}"""
st, ds, err = run(M7, {"msg.sender": ad(101), "to": ad(1001), "bal[msg.sender]": iv(100), "bal[address(1001)]": iv(5)})
check("mixed var/concrete keys accepted", st is not None and norm(st.get("a")) == "[100,100]" and norm(st.get("b")) == "[5,5]",
      err or (st, ds))
# 같은 주소 id 는 같은 칸
st, ds, err = run(M7, {"msg.sender": ad(1001), "to": ad(1001), "bal[msg.sender]": iv(100), "bal[address(1001)]": iv(5)})
check("same address id -> same cell (contradictory)", reasons(ds, "bal[msg.sender]") == ["contradictory"]
      and reasons(ds, "bal[address(1001)]") == ["contradictory"], err or ds)

# 8. 동적 배열 — 미설정(⊤) / 빈 배열(length 0) / 원소 추가(길이 = 원소 수)
M8 = """contract C {
    uint256[] arr;
    uint256 y;
    function f() public returns (uint256 n, uint256 z) {
        n = arr.length;
        z = y;
    }
}"""
st, ds, err = run(M8, {"y": iv(1)})
check("unset dynamic array with other inputs -> length ⊤", st is not None and "⊤" in str(st.get("n"))
      or (st is not None and norm(st.get("n")).startswith("[0,1157920892")), err or (st and st.get("n")))
st, ds, err = run(M8, {"y": iv(1), "arr.length": iv(0)})
check("explicit empty array -> length 0", st is not None and norm(st.get("n")) == "[0,0]", err or (st and st.get("n"), ds))
st, ds, err = run(M8, {"y": iv(1), "arr[0]": iv(4), "arr[1]": iv(5)})
check("added elements -> length = count", st is not None and norm(st.get("n")) == "[2,2]", err or (st and st.get("n"), ds))

# 9. mapping 안 배열 — 미설정이면 ⊤, 원소를 넣으면 그 개수
M9 = """contract C {
    mapping(uint256 => uint256[]) h;
    function f(uint256 k) public returns (uint256 a, uint256 b) {
        a = h[k].length;
        b = h[k + 1].length;
    }
}"""
st, ds, err = run(M9, {"k": iv(3), "h[3][0]": iv(9)})
check("array in mapping: entered -> count, other entry ⊤", st is not None and norm(st.get("a")) == "[1,1]"
      and st.get("b") is not None and "1,1" not in norm(st.get("b")), err or (st, ds))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다

# ───── (2026-12-02) P1-3 — 키 사이 의존(해결 순서 무관)·서로 기대는 키·bytesN 입력 ─────
KD = """contract C {
    mapping(uint256 => uint256) m;
    mapping(uint256 => uint256) n;
    function f(uint256 x) public returns (uint256 r) {
        r = m[n[0]] + m[x];
    }
}"""
_ka = {"n[0]": iv(3), "m[n[0]]": iv(5), "x": iv(4), "m[x]": iv(1)}
_kb = {"m[x]": iv(1), "m[n[0]]": iv(5), "x": iv(4), "n[0]": iv(3)}
sta, dsa, erra = run(KD, _ka)
stb, dsb, errb = run(KD, _kb)
check("P1-3 key depending on another input: order-independent", sta is not None and stb is not None and not dsa and not dsb
      and norm(sta.get("r")) == norm(stb.get("r")) == "[6,6]", (erra, errb, sta and sta.get("r"), stb and stb.get("r"), dsa, dsb))
st, ds, err = run(KD, {"m[n[0]]": iv(5), "m[3]": iv(7), "n[0]": iv(3)})
check("P1-3 resolved key vs literal key contradiction", reasons(ds, "m[n[0]]") == ["contradictory"] and reasons(ds, "m[3]") == ["contradictory"],
      err or ds)
st, ds, err = run(KD, {"m[n[0]]": iv(5), "x": iv(4)})
check("P1-3 dependency not given -> missing_dependency, others kept", reasons(ds, "m[n[0]]") == ["missing_dependency"]
      and st is not None and norm(st.get("x")) == "[4,4]", err or ds)
# 서로의 칸 값에 기대는 키(a[b[0]] 의 b[0] 를 b[a[1]] 이 줄 수도 있는 꼴) — 해결 순서가 없다 → 둘 다 missing_dependency(거부)
KC = """contract C {
    mapping(uint256 => uint256) a;
    mapping(uint256 => uint256) b;
    function f() public returns (uint256 r) {
        r = a[b[0]] + b[a[1]];
    }
}"""
st, ds, err = run(KC, {"a[b[0]]": iv(0), "b[a[1]]": iv(1)})
check("P1-3 mutually dependent keys rejected (no resolution order)", reasons(ds, "a[b[0]]") == ["missing_dependency"]
      and reasons(ds, "b[a[1]]") == ["missing_dependency"], err or ds)

BY = """contract C {
    mapping(bytes32 => uint256) hb;
    bytes32 tag;
    function f(bytes32 k) public returns (uint256 r, uint256 s) {
        r = hb[k];
        s = hb[tag];
    }
}"""


def bx(h):
    return {"t": "bytes", "hex": h}


st, ds, err = run(BY, {"k": bx("0x01"), "hb[k]": iv(5), "tag": bx("01"), "hb[tag]": iv(5)})
check("P1-3 bytes32 key input (right-padded, same cell)", st is not None and not ds and norm(st.get("r")) == "[5,5]"
      and norm(st.get("s")) == "[5,5]", err or (st and (st.get("r"), st.get("s")), ds))
st, ds, err = run(BY, {"k": bx("01"), "hb[k]": iv(5), "tag": bx("01"), "hb[tag]": iv(7)})
check("P1-3 bytes32 same key different values -> contradictory", reasons(ds, "hb[tag]") == ["contradictory"], err or ds)
st, ds, err = run(BY, {"k": bx("02"), "hb[k]": iv(5), "tag": bx("01"), "hb[tag]": iv(7)})
check("P1-3 bytes32 different keys -> different cells", st is not None and not ds and norm(st.get("r")) == "[5,5]"
      and norm(st.get("s")) == "[7,7]", err or (st and (st.get("r"), st.get("s")), ds))
st, ds, err = run(BY, {"k": bx("zz")})
check("P1-3 malformed bytes rejected", any(k == "k" for k, _r, _m in ds), err or ds)

# ───── (2026-12-03, 사용자 승인) keccak256 상수 키 · 주소 → 정수 형변환 키 ─────
KK = """contract C {
    bytes32 public constant ROLE = keccak256("POOL_ADMIN");
    mapping(bytes32 => uint256) roles;
    function f() public returns (uint256 r) {
        r = roles[ROLE];
    }
}"""
st, ds, err = run(KK, {"roles[ROLE]": iv(5)})
check("keccak256 of string-literal constant is a concrete key", st is not None and not ds and norm(st.get("r")) == "[5,5]",
      err or (st and st.get("r"), ds))
KA = """contract C {
    mapping(bytes32 => uint256) idx;
    function f(address account) public returns (uint256 r) {
        r = idx[bytes32(uint256(uint160(account)))];
    }
}"""
st, ds, err = run(KA, {"account": ad(0x10001), "idx[bytes32(uint256(uint160(account)))]": iv(9)})
check("address -> uint cast of a concrete address id is a concrete key", st is not None and not ds and norm(st.get("r")) == "[9,9]",
      err or (st and st.get("r"), ds))
st, ds, err = run(KA, {"account": ad(101), "idx[bytes32(uint256(uint160(account)))]": iv(9)})
check("reserved id (msg.sender default 101) is not a value -> key rejected", reasons(ds, "idx[bytes32(uint256(uint160(account)))]") != [],
      err or ds)

print(f"\n{len(FAILS)} failed" + (": " + ", ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
