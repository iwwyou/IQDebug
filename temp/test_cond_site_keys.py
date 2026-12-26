# -*- coding: utf-8 -*-
"""(2026-12-26, LOG_impl I-2026-12-24-218 이어서 197 — 검증 승인) 조건 모으기(entry_conditions)가 외부 조회 결과를 칸 키로 옮긴다.
조회 자리표시(이름 있는 자리·이름 없는 자리 모두)를 칸 키 글로 바꿔 다시 읽지 않고 식 잎으로 옮기므로, 이름 없는 자리의 `글#k` 칸 키가 든 조건도
빠지지 않는다(예전: 구문 오류를 부르는 자리가 삼켜 그 노드의 조건이 통째로 빠짐 — w24 sweep 40 함수 44 원자). 멈추면 entry_condition_errors() 에 남는다.
기대값의 출처(엔진 출력이 아님. 행 번호는 grep -n, 문서 해시는 sha256 앞 12 자 — 2026-12-26 판):
  - 칸 키: IQDebug_w23_aux/IRETURN_WHOLE_DESIGN.md(900c21b4b8f3)
      120 행 "이름 없는 지점은 소스 자리 하나(노드, 호출식)마다 slot 하나"
      131 행 "바꾼 뒤에는 결과의 이름이 그 slot 의 키다. `mp[t.v(a)#1]` 처럼 열쇠에 들어간다"(C3)
      139 행 "펼친 칸 … 이름만 slot 키를 앞에 붙인다: `t.info(<?>)#1.a`"(C4)
      146 행 "풀 수 있으면 slot 식으로 푼 글 … 받는 쪽은 형변환을 지운 주소의 시작 식"(C2 의 t.v(x)·C5)
      154 행 "꼴: `<호출식의 정규 렌더>#<k>`", 162 행 "같은 글의 자리가 하나면 `#1`", 163 행 "같은 글 두 자리는 `…#1`·`…#2`"(C1)
    IQDebug_w23_aux/IRETURN_NAME_DEFECT.md(fe4c5c2ea81f) 4 절 65 행 "s: 받는 쪽 식의 값에서 값을 바꾸지 않는 형변환을 모두 지운 시작 식 글",
      68 행 "interface 형변환은 주소 값을 바꾸지 않으므로 지워도 정체가 그대로"(C5 `und.v(x)`)
  - 조건: evaluation/DECISIONS.md(9acefe38603f) 407 행 55 "조건 모으기도 Γ 로 시작 식에 옮긴다",
    evaluation/SLOT_START_NAME_DESIGN.md(3721ce63fec7) 151 행 8 절 4 "collect_conditions 가 … Γ 로 시작 식에 옮겨 살린다" —
    옮긴 조건의 원자 양쪽 라벨과 gamma 글은 그 시작 식이고, 조회 결과의 시작 식 이름은 위 131 행의 칸 키다.
  - 잎 이름(C7·C7b·C8): 검증 회신 2026-12-26 (a) 안 B — 잎 앞 글은 structure() 마다 불러온 소스 전체에 없는 글로 정한다(`__iq_site_` 에서 시작해
    있으면 끝에 `_` 를 하나씩 더함). 그래서 소스에 `__iq_site_0` 이 있어도 조건이 모아진다. 겹침 갈래(CondSiteError)는 앞 글을 정할 때 소스를
    다 보지 못했을 때만 닿으므로, 앞 글 규칙을 일부러 바꿔 그 갈래를 연 꼴(C7b)로 따로 본다. 부르는 자리는 삼키지 않고 entry_condition_errors() 에
    남긴다(검증 회신 2026-12-26 (나), LOG_impl 이어서 196 의 7).
  - 출구 불변식(C9): 검증 회신 2026-12-26 (b)(c) — 조건 기록의 모든 필드의 글을 보고, 그 도출에서 쓴 잎 이름이 남으면 InternalMarkerLeak.
  C1  같은 글 이름 없는 자리 둘(#1·#2)만으로 된 조건 — 두 라벨 = 두 칸 키, gamma = `왼 <= 오`
  C2  이름 있는 자리 + 이름 없는 자리가 섞인 조건
  C3  이름 없는 자리 결과가 열쇠 — 라벨 = 선택자 칸 키 `mp[t.v(a)#1]`
  C4  이름 없는 자리의 struct 반환 필드 — 라벨 = 펼친 칸 키 `t.info(a)#1.a`(받는 쪽에 괄호가 붙지 않음)
  C5  이름 있는 자리, 받는 쪽 형변환 — 라벨 = 형변환을 지운 칸 키 `und.v(x)`
  C6  조회 없는 조건은 그대로(`x > 0`)
  C7  소스에 `__iq_site_0` 파라미터가 있어도 조건이 모아진다(앞 글이 `__iq_site__` 로 바뀜), 기록 0
  C7b 앞 글 규칙을 일부러 고정 `__iq_site_` 로 바꾸면(겹침 갈래를 엶) 그 노드는 원자 없이 CondSiteError 기록 하나
  C8  앞 글 규칙 `_cond_site_prefix` — 소스에 없으면 `__iq_site_`, 있으면 `_` 를 더해 없을 때까지
  C9  되돌리기(_cond_unleaf)를 일부러 끄면(v1 꼴 누출) structure() 가 InternalMarkerLeak 로 멈추고 필드별 수에 text 가 있다
  모든 꼴(C7 빼고): entry_condition_errors() == [], 조건 기록의 어느 필드에도 잎 식별자가 남지 않음(text 포함 — 이어서 197 v2)
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_cond_site_keys.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — " + str(extra)[:600]))
    fails += 0 if ok else 1


HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    struct P {
        uint256 a;
        uint256 b;
    }
    function v(uint256 q) external view returns (uint256);
    function info(uint256 q) external view returns (P memory);
}
contract W {
    IT t;
    uint n;
    uint x;
    address und;
    mapping(uint => uint) mp;
%s
}
"""
# a 는 갈래마다 다른 시작 식(x | n) — 그 인자의 조회는 이름 없는 자리(설계 2.3, test_ireturn_whole T5 와 같은 꼴)
PRE = """        uint a = x;
        if (c) {
            a = n;
        }
"""
BODY = """    function c1(bool c) public view {
%(pre)s        require(t.v(a) <= t.v(a));
    }
    function c2(bool c) public view {
%(pre)s        require(t.v(x) < t.v(a));
    }
    function c3(bool c) public view {
%(pre)s        require(mp[t.v(a)] > 0);
    }
    function c4(bool c) public view {
%(pre)s        require(t.info(a).a > 0);
    }
    function c5() public view {
        require(IT(und).v(x) > 0);
    }
    function c6() public view {
        require(x > 0);
    }
    function c7(bool c, uint __iq_site_0) public view {
%(pre)s        require(t.v(a) > __iq_site_0);
    }""" % {"pre": PRE}
SRC = slice_solidity(HEAD % BODY)


def run(func):
    s = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        s.analyze(SRC, contract="W", func=func)
        st = s.structure(contract="W", func=func)
    keys = {d.key for d in st.debug_slots}
    irk = {d.key for d in st.debug_slots if d.kind == "IReturn"}
    req = [c for c in s.entry_conditions() if c.get("kind") == "require" and c.get("fn") == func]
    # 고치기 전 엔진(메서드 없음)에서도 원자 검사까지 돌게 — 기록 검사는 그때 "메서드 없음" 으로 실패한다
    errs = s.entry_condition_errors() if hasattr(s, "entry_condition_errors") else "메서드 없음"
    return keys, irk, req, errs


def no_leaf(req):
    """조건 기록 전체(모든 필드 — text·expr 나무·gamma·라벨·written_before …)에 잎 식별자가 없다(이어서 197 v2: 처음 판은 text 에 남겼다)."""
    import json
    return "__iq_site_" not in json.dumps(req, ensure_ascii=False, default=str)


# C1
keys, irk, req, errs = run("c1")
check("C1 칸 = 같은 글 이름 없는 자리 둘 #1·#2", irk == {"t.v(a)#1", "t.v(a)#2"}, sorted(irk))
check("C1 조건 원자 하나", len(req) == 1, req)
check("C1 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C1 두 라벨 = 두 칸 키(라벨이 칸 키와 글자까지 같음)", {c["left"], c["right"]} == {"t.v(a)#1", "t.v(a)#2"} and c["resolved"], c)
    check("C1 gamma = 옮긴 시작 식 글 `왼 <= 오`", c.get("gamma") == "%s <= %s" % (c["left"], c["right"]), c.get("gamma"))
    check("C1 원자 글(text) = gamma(옮긴 식의 글, 잎 이름 아님)", c.get("text") == c.get("gamma"), (c.get("text"), c.get("gamma")))
check("C1 잎 식별자가 남지 않음", no_leaf(req), req)

# C2
keys, irk, req, errs = run("c2")
check("C2 칸 = 이름 있는 t.v(x) + 이름 없는 t.v(a)#1", irk == {"t.v(x)", "t.v(a)#1"}, sorted(irk))
check("C2 조건 원자 하나", len(req) == 1, req)
check("C2 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C2 라벨 왼 = t.v(x), 오 = t.v(a)#1", (c["left"], c["right"], c["op"]) == ("t.v(x)", "t.v(a)#1", "<") and c["resolved"], c)
    check("C2 gamma = `t.v(x) < t.v(a)#1`", c.get("gamma") == "t.v(x) < t.v(a)#1", c.get("gamma"))
    check("C2 원자 글(text) = `t.v(x) < t.v(a)#1`", c.get("text") == "t.v(x) < t.v(a)#1", c.get("text"))
check("C2 잎 식별자가 남지 않음", no_leaf(req), req)

# C3
keys, irk, req, errs = run("c3")
check("C3 칸에 선택자 칸 mp[t.v(a)#1] 와 조회 칸 t.v(a)#1", {"mp[t.v(a)#1]", "t.v(a)#1"} <= keys, sorted(keys))
check("C3 조건 원자 하나", len(req) == 1, req)
check("C3 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C3 라벨 왼 = 선택자 칸 키 mp[t.v(a)#1]", (c["left"], c["right"]) == ("mp[t.v(a)#1]", "0") and c["resolved"], c)
check("C3 잎 식별자가 남지 않음", no_leaf(req), req)

# C4
keys, irk, req, errs = run("c4")
check("C4 펼친 칸 t.info(a)#1.a", "t.info(a)#1.a" in irk, sorted(irk))
check("C4 조건 원자 하나", len(req) == 1, req)
check("C4 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C4 라벨 왼 = 펼친 칸 키 t.info(a)#1.a(괄호 없음)", (c["left"], c["right"]) == ("t.info(a)#1.a", "0") and c["resolved"], c)
check("C4 잎 식별자가 남지 않음", no_leaf(req), req)

# C5
keys, irk, req, errs = run("c5")
check("C5 칸 = 형변환을 지운 이름 und.v(x)", irk == {"und.v(x)"}, sorted(irk))
check("C5 조건 원자 하나", len(req) == 1, req)
check("C5 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C5 라벨 왼 = und.v(x)", (c["left"], c["right"]) == ("und.v(x)", "0") and c["resolved"], c)
check("C5 잎 식별자가 남지 않음", no_leaf(req), req)

# C6
keys, irk, req, errs = run("c6")
check("C6 조회 없는 조건 그대로: 라벨 x·0", len(req) == 1 and (req[0]["left"], req[0]["right"]) == ("x", "0"), req)
check("C6 기록된 멈춤 없음", errs == [], errs)

# C7
keys, irk, req, errs = run("c7")
check("C7 소스에 __iq_site_0 이 있어도 조건 원자 하나", len(req) == 1, req)
check("C7 기록된 멈춤 없음", errs == [], errs)
if req:
    c = req[0]
    check("C7 라벨 왼 = t.v(a)#1, 오 = 파라미터 __iq_site_0(소스 이름 그대로)", (c["left"], c["right"]) == ("t.v(a)#1", "__iq_site_0") and c["resolved"], c)
    check("C7 기록에 바뀐 잎 앞 글 __iq_site__ 가 남지 않음", "__iq_site__" not in __import__("json").dumps(req, ensure_ascii=False, default=str), req)

# C7b — 겹침 갈래를 일부러 엶
_orig_prefix = engine_api._cond_site_prefix
engine_api._cond_site_prefix = lambda texts: "__iq_site_"
try:
    keys, irk, req, errs = run("c7")
finally:
    engine_api._cond_site_prefix = _orig_prefix
check("C7b 앞 글을 고정하면 그 노드의 원자는 없다", req == [], req)
check("C7b entry_condition_errors 에 CondSiteError 하나(fn c7, require)",
      isinstance(errs, list) and len(errs) == 1 and errs[0].get("exc") == "CondSiteError" and errs[0].get("fn") == "c7" and errs[0].get("kind") == "require", errs)

# C8
check("C8 소스에 없으면 앞 글 = __iq_site_", engine_api._cond_site_prefix(["uint a;", ""]) == "__iq_site_")
check("C8 있으면 끝에 _ 를 더해 없을 때까지", engine_api._cond_site_prefix(["x __iq_site_0", "y __iq_site__1"]) == "__iq_site___",
      engine_api._cond_site_prefix(["x __iq_site_0", "y __iq_site__1"]))

# C9 — 되돌리기를 끄면 출구 불변식이 잡는다
_orig_unleaf = engine_api._cond_unleaf
engine_api._cond_unleaf = lambda rec, gmap, rx: (rec, False)
err = None
try:
    run("c2")
except engine_api.InternalMarkerLeak as e:
    err = str(e)
finally:
    engine_api._cond_unleaf = _orig_unleaf
check("C9 되돌리기를 끄면 structure() 가 InternalMarkerLeak", err is not None, err)
check("C9 필드별 수에 text 가 있다(v1 꼴 누출)", err is not None and "'조건 text'" in err, err)

print("fails", fails)
sys.exit(1 if fails else 0)
