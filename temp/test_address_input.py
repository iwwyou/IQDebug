"""(2026-12-15, LOG_impl I-147, evaluation/ADDRESS_INPUT_DESIGN.md) 화면 주소 입력 — engine_api 쪽 시험.
주소 id 를 글로 받는다(`0xA1`·`161`·20 바이트 주소, 체크섬 대소문자 포함), 빈칸 = 미입력(⊤), 읽을 수 없는 값 = Diagnostic 오류(0 으로 바꾸지 않음),
정수 id(생성기·하네스 길)의 엔진 입력 글은 예전과 같다. HTTP 경로는 engine_server 의 라우트 함수를 JSON 왕복한 요청으로 부른다(소켓 없이).
msg.sender·tx.origin 빈칸 = 제약 없음(⊤) — 사용자 결정 2026-12-16 안 B(LOG_impl I-155, ADDRESS_INPUT_DESIGN §7). 예전 기본값 101·100 은 화면이
미리 채우는 값이 되었고, 그 값을 넣으면 예전 빈칸과 같다(2c·2d). 2026-12-15 판(안 A)은 빈칸 = 기호 호출자 101 을 단언했다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv\\Scripts\\python.exe temp\\test_address_input.py"""
import contextlib, io, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import engine_api  # noqa: E402
import engine_server  # noqa: E402

SENDER_CS = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"     # 체크섬(대소문자 섞임) — anvil 계정 0
S = int(SENDER_CS, 16)
assert S > 2 ** 53

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract A {
    address public owner;
    mapping(address => uint256) public grants;
    uint256 public x;
    function onlyConst() public {
        require(msg.sender == 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266, "not");
        x = 1;
    }
    function useOwner(uint256 k) public {
        require(owner != address(0), "zero");
        x = grants[owner] + k;
    }
    function eoa() public {
        require(msg.sender == tx.origin, "eoa");
        x = 2;
    }
}
"""

fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        fails.append(name)


def run(func, inputs):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze_source(SRC, contract="A", func=func)
        ev = s.evaluate(inputs, contract="A", func=func)
    return ev


def mode(ev):
    return (ev.termination or {}).get("mode")


def line_of(marker):
    return next(i for i, l in enumerate(SRC.splitlines(), 1) if marker in l)


def val_at(ev, marker, var):
    ln = line_of(marker)
    for n in ev.cfg.nodes:
        if n.src_line == ln:
            env = n.in_state or n.state
            if var in env:
                return env[var]
    return None


def errs(ev):
    return [d.message for d in (ev.diagnostics or []) if d.severity == "error"]


A = lambda v: {"t": "address", "id": v}  # noqa: E731

# 1. 2^53 을 넘는 주소 왕복 + 체크섬 주소 — 소스 상수와 같은 주소를 넣으면 require 통과
ev = run("onlyConst", {"msg.sender": A(SENDER_CS)})
check("1a 체크섬 20 바이트 주소 = 소스 상수 → normal_only", mode(ev) == "normal_only", mode(ev))
check("1b 오류 없음", errs(ev) == [], errs(ev))
ev = run("onlyConst", {"msg.sender": A(SENDER_CS.lower())})
check("1c 소문자 같은 주소 → normal_only", mode(ev) == "normal_only", mode(ev))
ev = run("onlyConst", {"msg.sender": A(str(S))})
check("1d 십진 같은 값 → normal_only", mode(ev) == "normal_only", mode(ev))
ev = run("onlyConst", {"msg.sender": A("0x1234")})
check("1e 다른 주소 → revert_only", mode(ev) == "revert_only", mode(ev))
# 예전 화면 동작(Number) 재현: 2^53 을 넘는 값이 반올림돼 다른 주소가 된다
rounded = int(float(S))
check("1f (예전) Number 반올림 값은 다른 주소", rounded != S)
ev = run("onlyConst", {"msg.sender": A(rounded)})
check("1g (예전) 반올림 값이면 revert_only — 고치기 전 화면이 보이던 결과", mode(ev) == "revert_only", mode(ev))

# 2. msg.sender·tx.origin 빈칸 = ⊤(안 B, 2026-12-16) — 손대지 않은 칸과 지운 칸이 같고, 같은 검사의 두 갈래가 모두 열린다.
#    화면이 미리 채우는 101·100 을 넣으면 예전(2026-12-15 까지) 빈칸 결과와 같다.
ev0 = run("onlyConst", {})
ev1 = run("onlyConst", {"msg.sender": A("")})
check("2a msg.sender 손대지 않음 → both(⊤ 는 상수와 같을 수도 다를 수도)", mode(ev0) == "both", mode(ev0))
check("2b msg.sender 지운 칸('') = 손대지 않은 칸, 입력 수 0", mode(ev1) == mode(ev0) and ev1.appliedInputs == ev0.appliedInputs == 0,
      (mode(ev1), ev1.appliedInputs, ev0.appliedInputs))
for raw in (101, "101", "0x65"):
    ev = run("onlyConst", {"msg.sender": A(raw)})
    check(f"2c msg.sender = 미리 채운 {raw!r} → revert_only(예전 빈칸과 같음), 오류 없음",
          mode(ev) == "revert_only" and errs(ev) == [] and ev.appliedInputs == 1, (mode(ev), errs(ev), ev.appliedInputs))
ev = run("eoa", {})
check("2d eoa 두 칸 빈칸 → both(예전엔 101 ≠ 100 이라 늘 revert)", mode(ev) == "both", mode(ev))
ev = run("eoa", {"msg.sender": A("0x65"), "tx.origin": A("0x64")})
check("2e eoa 미리 채운 두 값(101·100) → revert_only(예전 빈칸과 같음)", mode(ev) == "revert_only" and ev.appliedInputs == 2,
      (mode(ev), ev.appliedInputs))
ev = run("eoa", {"msg.sender": A("0x64"), "tx.origin": A("0x64")})
check("2f eoa 두 칸 같은 값 → normal_only", mode(ev) == "normal_only", mode(ev))
ev = run("eoa", {"msg.sender": A("0x65")})
check("2g eoa msg.sender 만 넣고 tx.origin 빈칸 → both", mode(ev) == "both", mode(ev))

# 3. 같은 주소의 여러 표기 — 0x00…a1(40 자리)·0xA1·161 은 같은 id
pad = "0x" + "a1".rjust(40, "0")
vs = {}
for raw in (pad, "0xA1", "161", 161):
    ev = run("useOwner", {"owner": A(raw)})
    vs[str(raw)] = (val_at(ev, "require(owner", "owner"), mode(ev), errs(ev))
check("3a 0x00…a1 · 0xA1 · 161 · 정수 161 의 owner 값이 같다", len({v[0] for v in vs.values()}) == 1, vs)
check("3b 그 값 = address({161})", vs["161"][0] == "address({161})", vs["161"])
check("3c 넷 다 normal_only, 오류 없음", all(v[1] == "normal_only" and not v[2] for v in vs.values()), vs)

# 4. 빈칸·지운 칸 = ⊤ (예전 화면은 지운 칸을 id 0 = address(0) 으로 보냈다)
ev_u = run("useOwner", {})
ev_e = run("useOwner", {"owner": A("")})
ev_old = run("useOwner", {"owner": A(0)})
check("4a 손대지 않은 owner = address(⊤)", val_at(ev_u, "require(owner", "owner") == "address(⊤)", val_at(ev_u, "require(owner", "owner"))
check("4b 지운 owner('') = address(⊤), 입력 수 0", val_at(ev_e, "require(owner", "owner") == "address(⊤)" and ev_e.appliedInputs == 0,
      (val_at(ev_e, "require(owner", "owner"), ev_e.appliedInputs))
check("4c ⊤ 면 require 는 both", mode(ev_e) == "both", mode(ev_e))
check("4d (예전) id 0 이면 address({0}) · revert_only", val_at(ev_old, "require(owner", "owner") == "address({0})" and mode(ev_old) == "revert_only",
      (val_at(ev_old, "require(owner", "owner"), mode(ev_old)))

# 5. 읽을 수 없는 값 = 오류, 조용히 0 이 되지 않는다.
#   (a) 넣은 값이 전부 오류면 엔진은 실행하지 않고 오류만 낸다(기존 규칙, engine_api `_interpret` "조용히 ⊤ 로 실행하지 않는다") — 상태 없음.
#   (b) 다른 정상 값과 함께면 그 칸만 빼고 실행한다 — owner 는 ⊤(0 아님).
for raw in ("abc", "-1", "0161", "1e3", "0x" + "1" * 41, str(2 ** 160), 2 ** 160, -5):
    ev = run("useOwner", {"owner": A(raw)})
    e = errs(ev)
    check(f"5a '{str(raw)[:20]}' 만 → 오류 Diagnostic, 실행 안 함(상태 없음), 입력 수 0",
          len(e) == 1 and e[0].startswith("owner:") and "주소" in e[0]
          and val_at(ev, "require(owner", "owner") is None and ev.appliedInputs == 0,
          (e, val_at(ev, "require(owner", "owner"), ev.appliedInputs))
    ev = run("useOwner", {"owner": A(raw), "k": {"t": "interval", "lo": "1", "hi": "1"}})
    e = errs(ev)
    check(f"5b '{str(raw)[:20]}' + 정상 k → 오류 Diagnostic, owner 는 ⊤(0 아님), 입력 수 1",
          len(e) == 1 and e[0].startswith("owner:")
          and val_at(ev, "require(owner", "owner") == "address(⊤)" and ev.appliedInputs == 1 and mode(ev) == "both",
          (e, val_at(ev, "require(owner", "owner"), ev.appliedInputs, mode(ev)))

# 6. 정수 id 길(생성기·하네스)의 엔진 입력 글이 예전과 같다
for i in (0, 1, 100, 101, 161, S, 2 ** 160 - 1):
    old = f"symbolicAddress {i}"
    check(f"6 정수 id {str(i)[:12]} 의 글 = 예전 글", engine_api._debug_value_text(A(i), None) == (old, None)
          and engine_api._value_text(A(i)) == old)
check("6b 정수와 같은 값의 글 입력도 같은 글", engine_api._debug_value_text(A(SENDER_CS), None) == (f"symbolicAddress {S}", None))

# 7. HTTP 경로(engine_server 라우트, JSON 왕복 요청) — 잘못된 값은 Diagnostic, 좋은 값은 통과
def http(route, body):
    req = engine_server.Req.model_validate(json.loads(json.dumps(body)))
    with contextlib.redirect_stdout(io.StringIO()):
        return json.loads(json.dumps(route(req), default=str))


engine_server._sessions.clear()
base = {"contract": "A", "func": "onlyConst", "source": SRC}
http(engine_server.analyze, base)
r_bad = http(engine_server.evaluate, {**base, "inputs": {"msg.sender": A("0xZZ")}})
d = [x["message"] for x in r_bad["diagnostics"] if x["severity"] == "error"]
check("7a HTTP 잘못된 값 → Diagnostic 오류", len(d) == 1 and d[0].startswith("msg.sender:"), r_bad["diagnostics"])
check("7b HTTP 잘못된 값 → 입력 수 0(0 으로 놓이지 않음)", r_bad["appliedInputs"] == 0, r_bad["appliedInputs"])
r_ok = http(engine_server.evaluate, {**base, "inputs": {"msg.sender": A(SENDER_CS)}})
check("7c HTTP 체크섬 주소 → normal_only, 오류 없음",
      (r_ok["termination"] or {}).get("mode") == "normal_only" and not [x for x in r_ok["diagnostics"] if x["severity"] == "error"],
      (r_ok["termination"], r_ok["diagnostics"]))
engine_server._sessions.clear()

print("ALL PASSED" if not fails else f"FAILED {len(fails)}: {fails}")
sys.exit(1 if fails else 0)
