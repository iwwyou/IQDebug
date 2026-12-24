"""(2026-12-02) 진입 시점 동등 키(`entryKey`) 회귀 — Analyzer/EntryEquiv, engine_api 슬롯 도출. 외부 검토 의견의 7 사례 + 인자 있는 래퍼.

규칙: 키 안 내부 호출의 대상 본문이 `return E;` 한 문장이고 E 가 진입 시점 식이면 바꾼다. this.f() 문맥·분기 있는 override·구현 미확인은 바꾸지 않는다.
입력은 entryKey 로 넣었을 때 match_slot·규칙 B 로 받아지고 해석이 그 칸을 실제로 읽어야 한다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<repo>/evaluation/solc .venv\\Scripts\\python.exe temp\\test_entry_equiv.py
"""
import sys, io, pathlib, contextlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import engine_api

FAILS = []
P = "pragma solidity ^0.8.0;\n"
CTX = """abstract contract Context {
    function _msgSender() internal view virtual returns (address) {
        return msg.sender;
    }
}
"""


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {info}"))
    if not cond:
        FAILS.append(name)


def slots(src, func="f", contract="C"):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze_source(P + src)
        st = s.structure(contract=contract, func=func)
    return {d.key: d.entryKey for d in st.debug_slots}, s


# 1. Context._msgSender() → msg.sender, 입력하면 그 칸을 읽는다
SRC1 = CTX + """contract C is Context {
    mapping(address => uint256) userInfo;
    uint256 r;
    function f() public {
        r = userInfo[_msgSender()];
    }
}"""
ek, s = slots(SRC1)
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
check("Context._msgSender -> msg.sender", "userInfo[msg.sender]" in ek and ek["userInfo[msg.sender]"] is None and "userInfo" not in ek, ek)
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    e = s.evaluate({"msg.sender": {"t": "address", "id": 0x10001}, "userInfo[msg.sender]": {"t": "interval", "lo": "7", "hi": "7"}},
                   contract="C", func="f")
ex = next(n for n in e.cfg.nodes if n.id == e.cfg.exit)
check("entryKey input is read by the access", not e.diagnostics and str((ex.state or {}).get("r")).replace(" ", "") == "[7,7]",
      ([d.message for d in e.diagnostics or []], (ex.state or {}).get("r")))

# 2. 사용자 override 가 상수 주소 — msg.sender 가 아니라 그 상수(진입 시점 식)
ek, _ = slots(CTX + """contract C is Context {
    mapping(address => uint256) userInfo;
    uint256 r;
    function _msgSender() internal view override returns (address) {
        return address(7);
    }
    function f() public {
        r = userInfo[_msgSender()];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
check("user override returning address(7) -> not msg.sender", "userInfo[address(7)]" in ek and "userInfo[msg.sender]" not in ek, ek)

# 3. ERC-2771 꼴 override(분기·여러 문장) — 바꾸지 않는다
ek, _ = slots(CTX + """contract C is Context {
    mapping(address => uint256) userInfo;
    address trusted;
    uint256 r;
    function _msgSender() internal view override returns (address sender) {
        if (msg.sender == trusted && msg.data.length >= 20) {
            sender = address(bytes20(msg.data[msg.data.length - 20:]));
        } else {
            sender = msg.sender;
        }
    }
    function f() public {
        r = userInfo[_msgSender()];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
#   msg.data 에서 꺼낸 주소는 시작 식이 아니다(★) → 전체 칸 userInfo, msg.sender 칸 아님
check("ERC-2771 style override -> not msg.sender", "userInfo" in ek and "userInfo[msg.sender]" not in ek, ek)

# 4. 중첩 키
ek, _ = slots(CTX + """contract C is Context {
    mapping(address => mapping(uint256 => uint256)) stake;
    uint256 r;
    function f(uint256 pid) public {
        r = stake[_msgSender()][pid];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
#   앞부분 stake[msg.sender] 는 컨테이너라 칸이 아니다(D2-30 — 2026-12-23 StartFlow _ex_loc 로 고침)
check("nested m[_msgSender()][pid]", "stake[msg.sender][pid]" in ek and "stake[msg.sender]" not in ek, ek)

# 5. modifier 안
ek, _ = slots(CTX + """contract C is Context {
    mapping(address => bool) allowed;
    uint256 r;
    modifier only() {
        require(allowed[_msgSender()], "no");
        _;
    }
    function f() public only {
        r = 1;
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
check("inside modifier", "allowed[msg.sender]" in ek and "allowed" not in ek, ek)

# 6. this.inner() 를 거친 문맥 — 바꾸지 않는다(msg.sender = address(this))
ek, _ = slots(CTX + """contract C is Context {
    mapping(address => uint256) m;
    uint256 r;
    function inner() external view returns (uint256) {
        return m[_msgSender()];
    }
    function f() public {
        r = this.inner();
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
#   this 호출 안의 msg.sender 는 이 컨트랙트 주소다
check("through this.inner() -> address(this)", "m[address(this)]" in ek and "m[msg.sender]" not in ek, ek)

# 7. 구현을 모르는 호출(인터페이스 핸들 메서드) — 바꾸지 않는다
ek, _ = slots("""interface IReg {
    function who() external view returns (address);
}
contract C {
    mapping(address => uint256) m;
    IReg reg;
    uint256 r;
    function f() public {
        r = m[reg.who()];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
check("unknown implementation -> receiver call, not msg.sender", "m[reg.who()]" in ek and "m[msg.sender]" not in ek, ek)

# 8. 인자 있는 래퍼·상태변수 getter
ek, _ = slots("""contract C {
    mapping(address => uint256) m;
    mapping(uint256 => uint256) n;
    address _owner;
    uint256 r;
    function owner() public view returns (address) {
        return _owner;
    }
    function slotOf(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 10 + b;
    }
    function f(uint256 x) public {
        r = m[owner()] + n[slotOf(x, 3)];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
check("state getter owner() -> _owner", "m[_owner]" in ek and "m" not in ek, ek)
check("wrapper with args substituted", any(k.replace(" ", "") == "n[x*10+3]" for k in ek) and "n" not in ek, ek)

# 9. 지역변수를 거치는 래퍼 — 이번 판에서는 바꾸지 않는다
ek, _ = slots("""contract C {
    mapping(address => uint256) m;
    uint256 r;
    function who() internal view returns (address) {
        address s = msg.sender;
        return s;
    }
    function f() public {
        r = m[who()];
    }
}""")
# (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 20) entryKey 는 없어지고 칸 이름 자체가 시작 식이다(DECISIONS 55 1층·옛 판 결과 안 씀) — 칸 이름으로 본다
#   v23 은 담아 둔 지역변수를 따라간다(55 1층 "담아 둔 지역변수(I37)") — 옛 판에서 범위 밖이던 꼴도 이름이 선다
check("wrapper via local -> msg.sender", "m[msg.sender]" in ek and "m" not in ek, ek)

print(f"\n{len(FAILS)} failed" + (": " + ", ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
