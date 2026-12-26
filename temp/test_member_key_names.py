# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 149, 검증 VERIFY_B-2026-12-15-321 §27 — c16 Consideration.validate) 입력 열쇠의 이름 뽑기.
- `.` 뒤의 멤버 이름은 이름이 아니다: 칸 `_nonces[orders[i].parameters.offerer]` 의 구체 키 `_nonces[orders[0].parameters.offerer]` 는
  지역 `offerer` 가 있어도 받는다(예전엔 멤버 offerer 를 지역으로 보고 "이 함수의 디버그 슬롯이 아니다").
- 진짜 지역이 든 키(`_nonces[offerer]`)는 여전히 거부한다.
- 문자열 리터럴 안의 글은 이름이 아니다: `sm["abc"]` 는 지역 `abc` 가 있어도 받고, `sm[abc]` 는 거부한다.
- 원소 키(`_element_slot`, 검증 B-385 Vesting.createEntries): `ids[entry.recipient][0]` 은 지역 `recipient` 가 있어도 받고 `ids[recipient][0]` 은 거부한다.
- intent 진입 값(5643 길): intent `m[p.a]`(p 는 struct 파라미터)에 칸 `m[p.a]` 가 생긴다(예전엔 멤버 a 를 진입 이름이 아니라고 보아 칸이 없었다).
- `_rename_all` 은 이름 자리만 바꾼다(문자열 리터럴 안·멤버 이름은 그대로).
- 그물 확인: 이름 뽑기를 옛 정규식으로 되돌리면 첫 단언이 실패한다.
기대값은 입력을 받느냐(match_slot·진단)뿐이라 실행값이 없다 — forge 가 필요 없다.
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_member_key_names.py (몇 초)."""
import contextlib, io, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity

FAILS = []


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


SRC = r'''// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract MK {
    struct P {
        address offerer;
        uint256 amt;
    }
    struct O {
        P parameters;
    }
    mapping(address => uint256) _nonces;
    mapping(string => uint256) sm;
    uint256 z;
    function validate(O[] calldata orders) public {
        address offerer;
        for (uint256 i = 0; i < orders.length; i++) {
            offerer = orders[i].parameters.offerer;
            z += _nonces[orders[i].parameters.offerer] + uint256(uint160(offerer));
        }
    }
    function s(string calldata k) public {
        uint256 abc = 1;
        z = sm[k] + abc;
    }
    struct E {
        address recipient;
        uint256 amount;
    }
    mapping(address => uint256[]) ids;
    function create(E memory entry) public {
        address recipient = entry.recipient;
        ids[entry.recipient].push(entry.amount);
        z = uint256(uint160(recipient));
    }
    struct Q {
        uint256 a;
        uint256 b;
    }
    mapping(uint256 => uint256) m;
    function g(Q memory p) public {
        z = p.b;
    }
}
'''
IV = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}
NOT_SLOT = "이 함수의 디버그 슬롯이 아니다"


def new(fn):
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="MK", func=fn)
        st = s.structure(contract="MK", func=fn)
    return s, sorted(d.key for d in st.debug_slots)


def diags(s, fn, inp):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(inp, contract="MK", func=fn)
    return [d.message for d in (ev.diagnostics or [])]


# 1) 멤버 이름 ↔ 지역 이름
s, keys = new("validate")
print("validate slots", keys)
check("칸에 _nonces[orders[i].parameters.offerer] 꼴이 있다", any(k.startswith("_nonces[orders[") and k.endswith(".parameters.offerer]") for k in keys), keys)
K0 = "_nonces[orders[0].parameters.offerer]"
check("멤버 offerer 가 지역 offerer 와 겹쳐도 구체 키를 받는다", s.match_slot(K0) is not None)
check("진짜 지역이 든 키 _nonces[offerer] 는 거부", s.match_slot("_nonces[offerer]") is None)
check("반복 지역 i 가 든 다른 글의 키 _nonces[address(uint160(i))] 는 거부",
      s.match_slot("_nonces[address(uint160(i))]") is None)
d = diags(s, "validate", {K0: IV(7)})
check("evaluate 가 구체 키를 '디버그 슬롯이 아니다' 로 거부하지 않는다", not any(NOT_SLOT in m for m in d), d)
d2 = diags(s, "validate", {"_nonces[offerer]": IV(7)})
check("evaluate 는 진짜 지역이 든 키를 거부한다", any(NOT_SLOT in m for m in d2), d2)

# 2) 문자열 리터럴 안의 글
s2, keys2 = new("s")
print("s slots", keys2)
check("칸 sm[k] 가 있다", "sm[k]" in keys2, keys2)
check('문자열 리터럴 안의 abc 는 이름이 아니다 — sm["abc"] 를 받는다', s2.match_slot('sm["abc"]') is not None)
check("지역 abc 가 든 키 sm[abc] 는 거부", s2.match_slot("sm[abc]") is None)

# 2-b) 원소 키(_element_slot)
s4, keys4 = new("create")
print("create slots", keys4)
check("원소 키: 멤버 recipient 가 지역 recipient 와 겹쳐도 ids[entry.recipient][0] 을 받는다", s4.match_slot("ids[entry.recipient][0]") is not None)
check("원소 키: 지역이 든 ids[recipient][0] 은 거부", s4.match_slot("ids[recipient][0]") is None)

# 2-c) intent 진입 값(5643)
import types
s5, keys5 = new("g")
check("intent 없이는 m[p.a] 칸이 없다", "m[p.a]" not in keys5, keys5)
with contextlib.redirect_stdout(io.StringIO()):
    st5 = s5.set_intents([types.SimpleNamespace(scopeKind="post", text="m[p.a] == 0", line=None)], contract="MK", func="g")
keys5b = sorted(d.key for d in st5.debug_slots)
check("intent m[p.a] 의 진입 값 칸이 생긴다", "m[p.a]" in keys5b, keys5b)

# 3) 이름 뽑기·바꾸기(엔진 없음)
I = engine_api._idents_in
for t, want in [(K0, {"_nonces", "orders"}), ("a . b", {"a"}), ("0x1a", set()), ("1e18", set()), ('m["abc"]', {"m"}),
                ('m[hex"ab"]', {"m"}), ("type(uint256).max", {"type", "uint256"}), ("x[offerer]", {"x", "offerer"})]:
    check("_idents_in(%r)" % t, I(t) == want, sorted(I(t)))
R = engine_api._rename_all
check('_rename_all 은 문자열 리터럴 안을 바꾸지 않는다', R('m["a"][a]', {"a": "x"}) == 'm["a"][x]', R('m["a"][a]', {"a": "x"}))
check("_rename_all 은 멤버 이름을 바꾸지 않는다", R("p.a + a", {"a": "x"}) == "p.a + x", R("p.a + a", {"a": "x"}))

# 4) 그물: 옛 이름 뽑기(멤버까지 셈)로 되돌리면 1) 의 첫 단언이 실패해야 한다
_new = engine_api._idents_in
engine_api._idents_in = lambda text: set(re.findall(r"(?<![\w$])[A-Za-z_$][\w$]*", text or ""))
try:
    s3, _ = new("validate")
    check("그물: 옛 뽑기면 구체 키를 거부한다(결함 재현)", s3.match_slot(K0) is None)
    s6, _ = new("create")
    check("그물: 옛 뽑기면 원소 키도 거부한다(결함 재현)", s6.match_slot("ids[entry.recipient][0]") is None)
finally:
    engine_api._idents_in = _new

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
