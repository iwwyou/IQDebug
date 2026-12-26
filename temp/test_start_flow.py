"""(v23, 2026-12-22 사용자 결정 — evaluation/SLOT_START_NAME_DESIGN.md 2·8–11 절) 엔진 쪽 문장 처리 Analyzer/StartFlow:
엔진이 만든 CFG 위로 이름 맥락 Γ 를 흘려, 읽는 자리마다 (이름 = 시작할 때의 식, 입력인가) 가 정한 규칙대로 나오는지 본다.
기대값은 Solidity 의 의미(어느 칸을 읽는가)에서 손으로 적었다. 값 실행의 forge 실측은 칸 도출을 붙인 뒤의 시험에서 본다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_start_flow.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
import engine_api
from Dependencies.main import slice_solidity
from Analyzer.StartNames import ptext, single, ANY
from Analyzer import StartFlow as SF

HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IOracle {
    function price(address t) external view returns (uint256);
}
contract C {
    struct S {
        uint256 a;
        uint256 b;
    }
    address owner;
    address admin;
    mapping(address => uint256) bal;
    mapping(uint256 => uint256) m;
    mapping(uint256 => uint256) numCheckpoints;
    mapping(uint256 => mapping(uint256 => uint256)) checkpoints;
    uint256 cnt;
    uint256[] arr;
    mapping(uint256 => S) ss;
    S sv;
    IOracle oracle;
    uint256 y;
%s
}
"""


def lines(src):
    """한 줄로 적은 본문을 엔진의 입력 전제(블록 헤더와 문장마다 한 줄)에 맞춘다: `{` 뒤, 괄호 밖 `;` 뒤, `}` 앞에서 줄을 바꾼다."""
    out, depth, q = [], 0, None
    for ch in src:
        if q:
            out.append(ch)
            q = None if ch == q else q
            continue
        if ch == '"':
            q = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "}":
            out.append("\n}\n")
            continue
        out.append(ch)
        if ch == "{" or (ch == ";" and depth == 0):
            out.append("\n")
    return "\n".join(x.strip() for x in "".join(out).split("\n") if x.strip()).replace("}\ncatch", "} catch").replace("}\nwhile", "} while")


def all_ctx(c, seen=None):
    seen = set() if seen is None else seen
    if id(c) in seen:
        return
    seen.add(id(c))
    yield c
    for m in c.mods:
        yield from all_ctx(m, seen)
    for s in c.calls.values():
        yield from all_ctx(s, seen)


def probe(body, func, text):
    """func 을 대상으로 analyze 한 뒤, 글이 text 인 읽기마다 (이름, 입력인가, 값 모음) — 문맥마다."""
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(HEAD % lines(body)), contract="C", func=func)
        s.structure(contract="C", func=func)
    flow, rc = s._start_flow[0]
    sn = SF.site_names(rc)                      # (설계 2.3-3) 조회 결과 자리표시 → 칸 키 — 출력 쪽과 같은 바꾸기
    out = []
    for c in all_ctx(rc):
        for _k, (e, g) in c.reads.items():
            if engine_api._ap_label(e).replace(" ", "") != text.replace(" ", ""):
                continue
            c.cur_node = c.at_node.get(_k)          # 그 읽기의 노드로 자리를 구한다(반복 변수 판정)
            c.cur_sh = c.at_sh.get(_k, ())          # 그 읽기의 블록 범위(가리는 지역)
            ps = flow.places(e, c, g)
            if ps is None:
                out.append((None, None, None))
                continue
            v = flow.read_place(ps, g)
            name = ptext(ps[0]) if len(ps) == 1 and all(not (k == "k" and x == ANY) for k, x in ps[0][1:]) else None
            if name is not None and SF.LOCAL in name:
                name = None                     # 지역 이름은 칸이 아니다
            inp = any(g.is_input(tuple(p), flow.is_state_root) for p in ps)
            val = single(v)
            out.append((SF.untok(name, sn), inp, SF.untok(val, sn) if isinstance(val, str) else val))
    return sorted(set(out), key=str)


CASES = [
    # (이름, 본문, 대상 함수, 읽는 글, 기대 [(이름, 입력인가, 값의 시작 식 하나)])
    ("(가) 담아 둔 지역변수", "function f(address a) public { address old = owner; owner = a; y = bal[old]; }",
     "f", "bal[old]", [("bal[owner]", True, "bal[owner]")]),
    ("(가) 담은 지역변수 자체는 입력이 아니다", "function f(address a) public { address old = owner; owner = a; y = bal[old]; }",
     "f", "old", [(None, False, "owner")]),
    ("(나) 바뀐 이름", "function f(address a) public { owner = a; y = bal[owner]; }",
     "f", "bal[owner]", [("bal[a]", True, "bal[a]")]),
    ("(나) 바꾼 뒤 읽은 owner 는 입력이 아니다", "function f(address a) public { owner = a; y = bal[owner]; }",
     "f", "owner", [("owner", False, "a")]),
    ("(다) 겹칠 수 있는 열쇠 — 약한 갱신", "function f(uint256 a, uint256 b) public { numCheckpoints[a] = 1; y = checkpoints[b][numCheckpoints[b] - 1]; }",
     "f", "numCheckpoints[b]", [("numCheckpoints[b]", True, None)]),
    ("(다) 그 열쇠로 읽는 칸은 이름이 없다", "function f(uint256 a, uint256 b) public { numCheckpoints[a] = 1; y = checkpoints[b][numCheckpoints[b] - 1]; }",
     "f", "checkpoints[b][numCheckpoints[b] - 1]", [(None, True, None)]),
    ("(다) 서로 다른 상수 열쇠는 그대로", "function f(uint256 b) public { m[1] = 5; y = m[2]; }",
     "f", "m[2]", [("m[2]", True, "m[2]")]),
    ("x++ 뒤의 열쇠", "function f() public { cnt++; y = m[cnt]; }",
     "f", "m[cnt]", [("m[cnt + 1]", True, "m[cnt + 1]")]),
    ("반복에서 자라는 값은 이름도 입력도 아니다", "function f(uint256 n) public { uint256 t = 0; for (uint256 i = 0; i < n; i++) { t += m[i]; } y = numCheckpoints[t]; }",
     "f", "numCheckpoints[t]", [(None, True, None)]),
    ("반복에서 바뀌지 않는 대입은 이름이 선다", "function f(address a, uint256 n) public { owner = a; for (uint256 i = 0; i < n; i++) { owner = a; } y = bal[owner]; }",
     "f", "bal[owner]", [("bal[a]", True, "bal[a]")]),
    ("두 갈래가 다르면 이름 없음", "function f(bool c, address a, address b) public { if (c) { owner = a; } else { owner = b; } y = bal[owner]; }",
     "f", "owner", [("owner", False, None)]),
    ("한 갈래만 바꾸면 입력이고 이름 없음", "function f(bool c, address a) public { if (c) { owner = a; } y = bal[owner]; }",
     "f", "owner", [("owner", True, None)]),
    ("내부 함수의 반환값(이름 있는 반환)", "function _o() internal view returns (address o) { o = owner; }\n function f() public { y = bal[_o()]; }",
     "f", "bal[_o()]", [("bal[owner]", True, "bal[owner]")]),
    ("내부 함수의 반환값 — 모든 길의 모음", "function _r(uint256 a) internal pure returns (uint256) { if (a > 1) { return a; } return 0; }\n function f(uint256 p) public { y = m[_r(p)]; }",
     "f", "m[_r(p)]", [(None, True, None)]),
    ("callee 가 쓴 상태변수", "function _set(address a) internal { owner = a; }\n function f(address p) public { _set(p); y = bal[owner]; }",
     "f", "bal[owner]", [("bal[p]", True, "bal[p]")]),
    ("callee 안의 읽기는 부른 쪽 이름으로", "function _get(address a) internal view returns (uint256) { return bal[a]; }\n function f(address p) public { owner = p; y = _get(owner); }",
     "f", "bal[a]", [("bal[p]", True, "bal[p]")]),
    ("modifier 가 쓴 것", "modifier mo() { owner = msg.sender; _; }\n function f() public mo { y = bal[owner]; }",
     "f", "bal[owner]", [("bal[msg.sender]", True, "bal[msg.sender]")]),
    ("this.g() 안의 msg.sender", "function g() public { y = bal[msg.sender]; }\n function f() public { this.g(); }",
     "f", "bal[msg.sender]", [("bal[address(this)]", True, "bal[address(this)]")]),
    ("memory 별칭 — 다른 이름으로 쓴 필드", "function f(S memory i) public { S memory j = i; j.a = 1; y = m[i.a]; }",
     "f", "i.a", [("i.a", True, None)]),
    ("memory 별칭 — 쓴 이름은 강하게", "function f(S memory i) public { S memory j = i; j.a = 1; y = m[j.a]; }",
     "f", "m[j.a]", [("m[1]", True, "m[1]")]),
    ("storage → memory 복사는 별칭이 아니다", "function f() public { S memory j = sv; j.a = 5; y = m[sv.a]; }",
     "f", "m[sv.a]", [("m[sv.a]", True, "m[sv.a]")]),
    ("storage → memory 복사의 필드", "function f() public { S memory j = sv; y = m[j.b]; }",
     "f", "m[j.b]", [("m[sv.b]", True, "m[sv.b]")]),
    ("push 뒤의 길이", "function f(uint256 x) public { arr.push(x); y = arr.length; }",
     "f", "arr.length", [("arr.length", False, "arr.length + 1")]),
    ("push 뒤의 다른 원소는 입력이고 이름 없음", "function f(uint256 x) public { arr.push(x); y = arr[0]; }",
     "f", "arr[0]", [("arr[0]", True, None)]),
    ("delegatecall 뒤의 상태변수", "function f(address t) public { (bool ok, ) = t.delegatecall(\"\"); y = bal[owner]; }",
     "f", "owner", [("owner", True, None)]),
    ("보통의 외부 호출은 Γ 를 바꾸지 않는다", "function f(address t) public { (bool ok, ) = t.call(\"\"); y = bal[owner]; }",
     "f", "owner", [("owner", True, "owner")]),
    ("delete 는 0", "function f() public { delete owner; y = bal[owner]; }",
     "f", "bal[owner]", [("bal[address(0)]", True, "bal[address(0)]")]),
    ("storage 포인터로 쓴 필드", "function f(uint256 k, uint256 p) public { S storage s = ss[k]; s.a = p; y = m[ss[k].a]; }",
     "f", "m[ss[k].a]", [("m[p]", True, "m[p]")]),
    ("외부 조회의 반환값은 인자까지 시작 식", "function f(address t) public { owner = t; y = m[oracle.price(owner)]; }",
     "f", "m[oracle.price()]", [("m[oracle.price(t)]", True, "m[oracle.price(t)]")]),   # 찾는 글은 _ap_label 꼴(메서드 호출 인자를 뺀다)
    ("x op= e", "function f(uint256 d) public { cnt += d; y = m[cnt]; }",
     "f", "m[cnt]", [("m[cnt + d]", True, "m[cnt + d]")]),
    ("튜플 대입", "function f(uint256 p, uint256 q) public { uint256 u; uint256 v; (u, v) = (q, p); y = m[u]; }",
     "f", "m[u]", [("m[q]", True, "m[q]")]),
    # ── 검증 세션 요청(VERIFY 회신 I-218 이어서 19, 3) ──
    ("재귀는 들어가지 않는다 — 상태변수에 ★", "function r(uint256 n) internal { if (n > 0) { owner = address(0); r(n - 1); } }\n function f(uint256 n) public { r(n); y = bal[owner]; }",
     "f", "owner", [("owner", True, None)]),
    ("재귀 호출의 값은 ★", "function rr(uint256 a) internal pure returns (uint256) { if (a == 0) { return 0; } return rr(a - 1); }\n function f(uint256 p) public { y = m[rr(p)]; }",
     "f", "m[rr(p)]", [(None, True, None)]),
    ("try 의 catch 쪽은 호출 전 Γ", "function g2() public { owner = admin; }\n function f() public { try this.g2() { } catch { } y = bal[owner]; }",
     "f", "owner", [("owner", True, None)]),
    ("되돌림으로 끝난 길은 합치지 않는다", "function f(bool c, address a) public { if (c) { owner = a; revert(); } y = bal[owner]; }",
     "f", "bal[owner]", [("bal[owner]", True, "bal[owner]")]),
    ("같은 열쇠는 강한 갱신", "function f(address a) public { bal[a] = 0; y = m[bal[a]]; }",
     "f", "m[bal[a]]", [("m[0]", True, "m[0]")]),
    ("부른 곳마다 따로", "function _credit(address u, uint256 v) internal { bal[u] += v; }\n function f(address a, address b) public { _credit(a, 5); _credit(b, 5); }",
     "f", "bal[u]", [("bal[a]", True, "bal[a]"), ("bal[b]", True, None)]),
    ("앞에서 쓴 칸을 callee 가 읽으면 입력이 아니다", "function _credit(address u, uint256 v) internal { bal[u] += v; }\n function f(address a) public { bal[a] = 0; _credit(a, 5); }",
     "f", "bal[u]", [("bal[a]", False, "0")]),
    ("callee 파라미터를 인자로 쓴 외부 조회", "function _bal(IOracle t, address u) internal view returns (uint256) { return t.price(u); }\n function f() public { y = m[_bal(oracle, msg.sender)]; }",
     "f", "m[_bal(oracle,msg.sender)]", [("m[oracle.price(msg.sender)]", True, "m[oracle.price(msg.sender)]")]),
    ("반복문 안에서 부른 함수", "function _credit(address u, uint256 v) internal { bal[u] += v; }\n function f(address a, uint256 n) public { for (uint256 i = 0; i < n; i++) { _credit(a, 1); } }",
     "f", "bal[u]", [("bal[a]", True, None)]),
    ("모음이 커지면 접는다", "function f(uint256 c) public { if (c == 1) { cnt = 1; } if (c == 2) { cnt = 2; } if (c == 3) { cnt = 3; } if (c == 4) { cnt = 4; } if (c == 5) { cnt = 5; } if (c == 6) { cnt = 6; } if (c == 7) { cnt = 7; } if (c == 8) { cnt = 8; } if (c == 9) { cnt = 9; } y = m[cnt]; }",
     "f", "cnt", [("cnt", True, None)]),
    # ── 검증 세션 요청(I-218 이어서 23 회신 1): do-while 앞 바퀴 사본은 본문과 식 객체를 나눠 쓴다 — 열쇠 안 호출의 값도 노드마다 ──
    ("삼항식으로 고른 storage 참조 — 두 갈래 자리의 합", "function f(bool c, uint256 k, uint256 p) public { S storage s = c ? ss[k] : ss[p]; y = s.a; }",
     "f", "s.a", [(None, True, None)]),
    ("삼항식으로 고른 storage 참조 — 고르는 조건은 읽기", "function f(bool c, uint256 k, uint256 p) public { S storage s = c ? ss[k] : ss[p]; y = s.a; }",
     "f", "c", [("c", True, "c")]),
    ("storage 포인터 다시 묶기의 오른쪽은 읽기가 아니다", "function f(uint256 k, uint256 p) public { S storage s = ss[k]; s = ss[p]; y = s.a; }",
     "f", "ss[p]", []),
    ("do-while 앞 바퀴와 본문의 열쇠 안 호출 값", "function idf(uint256 k) internal pure returns (uint256) { return k; }\n function f(uint256 n) public { uint256 x; do { x = m[idf(n)]; n = 0; } while (x > 0); y = x; }",
     "f", "m[idf(n)]", [("m[0]", True, "m[0]"), ("m[n]", True, "m[n]")]),
    # (2026-12-23, D2-30) 열쇠에 호출이 든 접근 사슬의 앞부분은 위치로만 쓰인다 — 그 호출은 실행하되 앞부분 자체를 읽기로 적지 않는다(컨테이너 칸 금지)
    ("열쇠에 호출이 든 접근의 앞부분(index)은 읽기가 아니다", "function k(uint256 a) internal pure returns (uint256) { return a; }\n function f(uint256 p, uint256 q) public { y = checkpoints[k(p)][q]; }",
     "f", "checkpoints[k(p)]", []),
    ("열쇠에 호출이 든 접근 — 끝의 읽기 이름", "function k(uint256 a) internal pure returns (uint256) { return a; }\n function f(uint256 p, uint256 q) public { y = checkpoints[k(p)][q]; }",
     "f", "checkpoints[k(p)][q]", [("checkpoints[p][q]", True, "checkpoints[p][q]")]),
    ("열쇠에 호출이 든 접근의 앞부분(member)은 읽기가 아니다", "function k(uint256 a) internal pure returns (uint256) { return a; }\n function f(uint256 p) public { y = ss[k(p)].a; }",
     "f", "ss[k(p)]", []),
    # (2026-12-23, 검증 회신) 값을 바꾸지 않는 형변환은 이름에서 뺀다 — payable(x)·address 인 x 의 address(x)·같은 타입 캐스트. 같은 칸이 두 이름을
    #   가지면(리터럴 열쇠와 같은 뿌리) 약한 갱신으로 정밀도를 잃는다. 폭이 바뀌는 캐스트(uint8(x))는 값이 바뀌니 남긴다.
    ("값을 바꾸지 않는 형변환 — payable(msg.sender) 로 쓴 뒤 msg.sender 로 읽기는 같은 칸·강한 갱신",
     "function f() public { bal[payable(msg.sender)] = 5; y = bal[msg.sender]; }", "f", "bal[msg.sender]", [("bal[msg.sender]", False, "5")]),
    ("값을 바꾸지 않는 형변환 — address 인 owner 의 address(owner)",
     "function f() public { bal[address(owner)] = 6; y = bal[owner]; }", "f", "bal[owner]", [("bal[owner]", False, "6")]),
    ("값을 바꾸지 않는 형변환 — 같은 타입 uint256(cnt)",
     "function f() public { m[uint256(cnt)] = 3; y = m[cnt]; }", "f", "m[cnt]", [("m[cnt]", False, "3")]),
    ("폭이 바뀌는 형변환은 남긴다 — uint8(cnt)",
     "function f() public { y = m[uint8(cnt)]; }", "f", "m[uint8(cnt)]", [("m[uint8(cnt)]", True, "m[uint8(cnt)]")]),
    # (2026-12-23, 검증 회신) 규칙 = 캐스트 사슬 전체로 값이 그대로인가(폭을 줄이는 단계가 없고 바깥 종류가 안쪽과 같음). 값 자리의 interface 캐스트도 뺀다.
    ("값 자리의 interface 캐스트 — address(IOracle(owner)) 로 쓴 뒤 owner 로 읽기는 같은 칸·강한 갱신",
     "function f() public { bal[address(IOracle(owner))] = 1; y = bal[owner]; }", "f", "bal[owner]", [("bal[owner]", False, "1")]),
    ("값이 그대로인 캐스트 사슬 — address(uint160(owner))",
     "function f() public { bal[address(uint160(owner))] = 2; y = bal[owner]; }", "f", "bal[owner]", [("bal[owner]", False, "2")]),
    ("폭을 줄이는 사슬은 남긴다 — uint256(uint8(cnt))",
     "function f() public { y = m[uint256(uint8(cnt))]; }", "f", "m[uint256(uint8(cnt))]", [("m[uint256(uint8(cnt))]", True, "m[uint256(uint8(cnt))]")]),
    # (이어서 189) 설계 2.4·IRETURN_NAME_DEFECT 2 판 4 절: 받는 쪽은 값을 바꾸지 않는 형변환을 지운 시작 식, interface 이름은 키에 넣지 않는다.
    #   찾는 글 m[IOracle(owner).price()] 는 _ap_label 대조용이라 그대로다.
    ("받는 쪽 interface 캐스트는 키에서 지운다(IRETURN_NAME_DEFECT 2 판 4 절) — IOracle(owner).price(admin)",
     "function f() public { y = m[IOracle(owner).price(admin)]; }", "f", "m[IOracle(owner).price()]",
     [("m[owner.price(admin)]", True, "m[owner.price(admin)]")]),
    # (2026-12-23, 생성기 mcopy 조사에서 찾음) storage → memory 복사(`S memory s = ss[k]`)의 원본 경로 안 열쇠도 읽기다 — 예전엔 원본 읽기만 남고
    #   열쇠 k 의 읽기가 빠져, 칸 이름(ss[k].a)이 칸이 아닌 k 를 가리켰다(엔진이 "인덱스 k 의 진입 값이 정해지지 않았다" 로 입력을 거부)
    ("storage → memory 복사의 열쇠도 읽기", "function f(uint256 k) public { S memory s = ss[k]; y = s.a; }",
     "f", "k", [("k", True, "k")]),
]

fails = 0
for nm, body, func, text, want in CASES:
    try:
        got = probe(body, func, text)
    except Exception as ex:                     # noqa: BLE001
        got = "예외 %s: %s" % (type(ex).__name__, ex)
    ok = got == sorted(set(want), key=str)
    fails += not ok
    print("%s %s%s" % ("PASS" if ok else "FAIL", nm, "" if ok else " — %s, 기대 %s" % (got, want)))
print("ALL PASSED %d" % len(CASES) if not fails else "FAILED %d / %d" % (fails, len(CASES)))
sys.exit(bool(fails))
