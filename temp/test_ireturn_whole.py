# -*- coding: utf-8 -*-
"""(통째 고침, 2026-12-26 사용자 결정 "응 모두 제안한대로" — IQDebug_w23_aux/IRETURN_WHOLE_DESIGN.md·IRETURN_NAME_DEFECT.md, LOG_impl I-2026-12-24-218 이어서 181–)
view·pure interface 조회 = 호출의 정체 (받는 주소의 시작 식, 서명 σ, 인자)마다 값을 받는 slot 하나. 받는 쪽·인자는 조회에만 쓰이면 slot 이 아니다.
기대값은 설계 문서에서 손으로 적었다(forge 실측이 필요 없는 칸 목록·입력 받기 단언).
  T1  `r = t.v(q)` — 칸은 t.v(q) 하나, 넣은 값이 r. t·q 를 넣으면 "디버그 슬롯이 아니다"
  T2  조회 밖 읽기는 칸으로 남는다 — require(address(t) != 0) 의 t, `t.v(q) + q` 의 q, 내부 함수에 넘긴 g(q) 의 q
  T3  `t.v(n++)` — 쓰기 아래의 n 은 남는다. T3b `t.v(hh(q))` — 들어가는 내부 호출의 인자·callee 안 읽기는 남는다(설계 2.1)
  T4  `t.v(u.w(x))` — 바깥 칸 하나, 안쪽 칸 없음(arg_only), x 칸 없음
  T5  반복 안 `t.v(list[i])` — 자리 번호 칸 `t.v(list[i])#1`(siteNamed — 글 = 호출식의 정규 글 IrWalk.render, 이어서 186). 값 받기(범위 포함)는 반복 밖 이름 없는 자리(갈래마다 다른 인자)로 본다(I127 해결)
  T6  펼친 칸 — struct 반환 필드·튜플 원소도 자리 번호 칸이고 값을 받는다(갈래마다 다른 인자)
  T7  틀이 같아도 소스 글이 다르면 각각 #1. 같은 소스 글 두 자리 → #1·#2(걸음 차례 = 대상의 실행 흐름 → callee), 번호와 siteLines 를 함께 고정
  T8  증분 update(다른 줄을 고침) 뒤 자리 번호 칸 키(소스 글#k)가 그대로
  T15 자리 번호 결과가 열쇠에 → `mp[t.v(a)#1]` 선택자 칸, 구체 키 입력이 닿고 범위도 받음(설계 2.3-3·DECISIONS 9)
  T14 같은 세션에서 ireturn_sites() 뒤 evaluate 해도 결과가 같다(자리 표가 해석기 표의 번호를 덮지 않음)
  T13 정규 렌더 갈래마다(위치·이름 붙인 인자·호출 옵션·형변환·받는 쪽 형변환·이항 괄호 셋·단항·후위·!·삼항·배열 리터럴·슬라이스·new) — 기대 글은 설계 2.4 규칙에서 손으로
  T9  S1 (가) — `t.v(arr[i])` 의 arr·i 도 칸이 아니다
  T10 이름 결함(IRETURN_NAME_DEFECT 2 판): 형변환을 지역·내부 함수 반환·받는 쪽에 둔 같은 호출은 한 칸, 서명 같은 다른 interface 도 한 칸,
      서명이 다르면 `{σ}` 로 두 칸, 반환 모양이 다르면 자리마다
  T11 siteLines 가 덮는 모든 자리의 줄을 담는다 — 자리마다 {contract(그 자리가 든 함수·modifier 를 선언한 컨트랙트), fn, line}.
      T11b 부모 컨트랙트(의존성 파일)의 modifier 안 자리는 contract = 부모 이름(검증 2026-12-26 (가))
  T12 자리 표(ireturn_sites) 행의 키가 칸 키와 같은 함수(_ireturn_final_keys)를 따른다 — 칸의 ireturnSites 와 그 키 행의 호출식 수가 같다
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_ireturn_whole.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — " + str(extra)[:500]))
    fails += 0 if ok else 1


def iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    struct P {
        uint256 a;
        uint256 b;
    }
    function v(uint256 q) external view returns (uint256);
    function info(uint256 q) external view returns (P memory);
    function pair(uint256 q) external view returns (uint256, uint256);
    function s(uint256 q) external returns (uint256);
    function a2(uint256[2] calldata a) external view returns (uint256);
    function b(bytes calldata d) external view returns (uint256);
    function bb(bool c) external view returns (uint256);
}
interface IU {
    function w(uint256 q) external view returns (uint256);
}
interface IA {
    function f() external view returns (uint256);
    function g(uint256 x) external view returns (uint256);
    function h() external view returns (uint256);
}
interface IB {
    function f() external view returns (uint256);
    function h() external view returns (uint256, uint256);
}
interface IC {
    function g(uint8 x) external view returns (uint256);
}
contract W {
    IT t;
    IU u;
    uint n;
    uint x;
    uint[] arr;
    uint[] list;
    address und;
    mapping(uint => uint) mp;
%s
}
"""


def session(body, func):
    s = engine_api.EngineSession()
    with contextlib.redirect_stdout(io.StringIO()):
        s.analyze(slice_solidity(HEAD % body), contract="W", func=func)
    return s


def slots(s, func):
    with contextlib.redirect_stdout(io.StringIO()):
        st = s.structure(contract="W", func=func)
    return {d.key: d for d in st.debug_slots}


def evaluate(s, func, inputs):
    with contextlib.redirect_stdout(io.StringIO()):
        ev = s.evaluate(inputs, contract="W", func=func)
    errs = [d.message for d in ev.diagnostics if d.severity == "error"]
    ret = next((n for n in ev.cfg.nodes if n.name.startswith("Return_")), None)
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit)
    return errs, (ret.state if ret is not None else {}), ex.state


IR = lambda d: {k for k, v in d.items() if v.kind == "IReturn"}         # noqa: E731
NON = lambda d: {k for k, v in d.items() if v.kind != "IReturn"}        # noqa: E731

# ── T1 ──
B = """    function f1(uint q) public view returns (uint) {
        uint r = t.v(q);
        return r;
    }"""
s = session(B, "f1")
d = slots(s, "f1")
check("T1 칸은 t.v(q) 하나", set(d) == {"t.v(q)"}, sorted(d))
check("T1 σ·ρ·canon", d.get("t.v(q)") is not None and d["t.v(q)"].ireturnSig == "v(uint256)" and d["t.v(q)"].ireturnReturns == ["uint256"]
      and d["t.v(q)"].ireturnCanon == "t.v(q)", vars(d.get("t.v(q)")) if d.get("t.v(q)") else None)
errs, rs, _ = evaluate(s, "f1", {"t.v(q)": iv(5), "q": iv(1)})
check("T1 넣은 값이 r", rs.get("r") == "[5,5]", rs.get("r"))
check("T1 q 는 칸이 아님(입력 오류)", any("q" in e and "디버그 슬롯이 아니다" in e for e in errs), errs)

# ── T2 ──
B = """    function f2(uint q) public view returns (uint) {
        require(address(t) != address(0));
        return t.v(q);
    }
    function f2b(uint q) public view returns (uint) {
        return t.v(q) + q;
    }
    function g(uint a) internal pure returns (uint) {
        return a + 1;
    }
    function f2c(uint q) public view returns (uint) {
        return t.v(g(q));
    }"""
d = slots(session(B, "f2"), "f2")
check("T2 require 의 t 는 남음, q 는 아님", NON(d) == {"t"}, sorted(d))
d = slots(session(B, "f2b"), "f2b")
check("T2 조회 밖 q 는 남음, t 는 아님", NON(d) == {"q"}, sorted(d))
d = slots(session(B, "f2c"), "f2c")
check("T2 내부 함수에 넘긴 q 는 남음", "q" in NON(d) and "t" not in NON(d), sorted(d))

# ── T3 ──
B = """    function f3() public returns (uint) {
        uint r = t.v(n++);
        return r + n;
    }"""
d = slots(session(B, "f3"), "f3")
check("T3 n++ 아래 n 은 남음", NON(d) == {"n"} and IR(d) == {"t.v(n)"}, sorted(d))
# T3b (이어서 186 — 설계 2.1 "들어가는 내부 호출은 효과: 그 인자와 callee 안의 읽기는 그대로 기록") 조회 인자 안의 내부 호출
B = """    function hh(uint a) internal view returns (uint) {
        return a + x;
    }
    function f3b(uint q) public view returns (uint) {
        return t.v(hh(q));
    }"""
d = slots(session(B, "f3b"), "f3b")
check("T3b 인자 안 내부 호출의 인자 q·callee 안 x 는 남음, 받는 쪽 t 는 아님, 이름 = 시작 식 t.v(q + x)", NON(d) == {"q", "x"} and IR(d) == {"t.v(q + x)"}, sorted(d))

# ── T4 ──
B = """    function f4() public view returns (uint) {
        return t.v(u.w(x));
    }"""
d = slots(session(B, "f4"), "f4")
check("T4 바깥 칸 하나·안쪽 칸 없음·x 없음", set(d) == {"t.v(u.w(x))"}, sorted(d))

# ── T5·T7 ──
B = """    function f5(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
    }
    function f7(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
            s += t.v(arr[i]);
        }
    }"""
s = session(B, "f5")
d = slots(s, "f5")
check("T5 자리 번호 칸 = 소스 글#1", IR(d) == {"t.v(list[i])#1"} and d["t.v(list[i])#1"].siteNamed and not d["t.v(list[i])#1"].opaque, sorted(d))
# 값 받기는 반복 밖의 이름 없는 자리로 본다(반복 안 누적은 고정점 넓힘으로 값이 보이지 않는다). 인자가 갈래마다 다른 시작 식(둘 이상) → 이름 없음
B5 = """    function f5b(bool c) public view returns (uint) {
        uint a = x;
        if (c) {
            a = n;
        }
        uint r = t.v(a);
        return r;
    }"""
s = session(B5, "f5b")
d = slots(s, "f5b")
check("T5 갈래마다 다른 인자 → 자리 번호 칸(소스 글은 지역 이름 a)", IR(d) == {"t.v(a)#1"}, sorted(d))
errs, rs, _ex = evaluate(s, "f5b", {"t.v(a)#1": iv(4)})
check("T5 자리 번호 칸이 값을 받음(입력 오류 없음, r = 4)", not errs and rs.get("r") == "[4,4]", (errs, rs.get("r")))
errs, rs, _ex = evaluate(s, "f5b", {"t.v(a)#1": iv(4, 6)})
check("T5 범위도 받음(r = [4,6])", not errs and rs.get("r") == "[4,6]", (errs, rs.get("r")))
d = slots(session(B, "f7"), "f7")
check("T7 틀이 같아도 소스 글이 다르면 각각 #1", IR(d) == {"t.v(list[i])#1", "t.v(arr[i])#1"}, sorted(d))
# (이어서 186, 검증 2026-12-26) 같은 소스 글 두 자리 → #1·#2(걸음 차례 = 대상의 실행 흐름 차례 → callee). 어느 자리가 몇 번인지 siteLines 로 고정
B7 = """    function f7b(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
            s += t.v(list[i]);
        }
    }
    function g7(uint k) internal view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
    }
    function f7c(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
        s += g7(k);
    }"""
SRC7 = (HEAD % B7).splitlines()
def line_of(fn, nth):
    """소스에서 함수 fn 안의 nth 번째 `t.v(list[i])` 줄(1 부터) — 기대값을 소스에서 센다(엔진 출력이 아님)."""
    st = next(i for i, l in enumerate(SRC7) if f"function {fn}(" in l)
    hits = [i + 1 for i, l in enumerate(SRC7[st:], st) if "t.v(list[i])" in l]
    return hits[nth - 1]
d = slots(session(B7, "f7b"), "f7b")
want = {"t.v(list[i])#1": [("W", "f7b", line_of("f7b", 1))], "t.v(list[i])#2": [("W", "f7b", line_of("f7b", 2))]}
got = {k: [(x["contract"], x["fn"], x["line"]) for x in (d[k].siteLines or [])] for k in IR(d)}
check("T7 같은 소스 글 두 자리 → #1·#2, 번호 = 실행 흐름 차례(siteLines)", got == want, (got, want))
d = slots(session(B7, "f7c"), "f7c")
want = {"t.v(list[i])#1": [("W", "f7c", line_of("f7c", 1))], "t.v(list[i])#2": [("W", "g7", line_of("g7", 1))]}
got = {k: [(x["contract"], x["fn"], x["line"]) for x in (d[k].siteLines or [])] for k in IR(d)}
check("T7 대상과 callee 의 같은 소스 글 → 대상 #1·callee #2(siteLines)", got == want, (got, want))

# ── T13 (이어서 186) 정규 렌더(IrWalk.render) 갈래마다 — 기대 글은 설계 2.4 의 정규형 규칙에서 손으로 적음 ──
#   이름 없는 자리가 되게 반복 index i(또는 반복마다 바뀌는 j)를 넣는다. 쉼표 뒤 빈칸 없음·이항 양쪽 한 칸·괄호는 필요한 곳에만.
R = [
    # (이름, 칸을 만드는 문장, 기대 칸 키)
    ("pos", "(uint a, ) = t.pair(list[i]);\n            s += a;", "t.pair(list[i])#1[0]"),
    ("named", "s += t.v({q: list[i]});", "t.v({q:list[i]})#1"),
    ("opt", "s += t.v{gas: 5000}(list[i]);", "t.v{gas:5000}(list[i])#1"),
    ("cast", "s += t.v(uint256(uint8(list[i])));", "t.v(uint256(uint8(list[i])))#1"),
    ("recvcast", "s += IT(address(u)).v(list[i]);", "IT(address(u)).v(list[i])#1"),
    ("par1", "s += t.v((list[i] + 1) * 2);", "t.v((list[i] + 1) * 2)#1"),
    ("par2", "s += t.v(list[i] - (k - 1));", "t.v(list[i] - (k - 1))#1"),
    ("par3", "s += t.v(((list[i] - k)) - 1);", "t.v(list[i] - k - 1)#1"),
    ("unary", "s += t.v(~list[i]);", "t.v(~list[i])#1"),
    ("postfix", "s += t.v(j++);", "t.v(j++)#1"),
    ("not", "s += t.bb(!(list[i] > 2));", "t.bb(!(list[i] > 2))#1"),
    ("tern", "s += t.v(list[i] > 2 ? list[i] : 2);", "t.v(list[i] > 2 ? list[i] : 2)#1"),
    ("arrlit", "s += t.a2([list[i], 2]);", "t.a2([list[i],2])#1"),
    ("slice", "s += t.b(d[i:]);", "t.b(d[i:])#1"),
    ("new", "s += t.b(new bytes(i));", "t.b(new bytes(i))#1"),
]
for nm, stmt, key in R:
    B = """    function r_%s(uint k, bytes calldata d) public view returns (uint s) {
        uint j = k;
        for (uint i = 0; i < k; i++) {
            %s
        }
    }""" % (nm, stmt)
    try:
        d = slots(session(B, "r_" + nm), "r_" + nm)
        ks = sorted(IR(d))
        check(f"T13 렌더 {nm}: {key}", key in ks, ks)
    except Exception as ex:  # noqa: BLE001
        check(f"T13 렌더 {nm}: {key}", False, f"{type(ex).__name__}: {ex}")

# ── T6 ──
B = """    function f6(bool c) public view returns (uint) {
        uint k = x;
        if (c) {
            k = n;
        }
        IT.P memory p = t.info(k);
        (uint a, uint b) = t.pair(k);
        uint r = p.a + p.b + a + b;
        return r;
    }"""
s = session(B, "f6")
d = slots(s, "f6")
want = {"t.info(k)#1.a", "t.info(k)#1.b", "t.pair(k)#1[0]", "t.pair(k)#1[1]"}
check("T6 펼친 칸 이름", IR(d) == want, sorted(d))
check("T6 펼친 칸 모두 siteNamed", all(d[k].siteNamed for k in want if k in d), {k: getattr(d.get(k), "siteNamed", None) for k in want})
errs, rs, _ex = evaluate(s, "f6", {"t.info(k)#1.a": iv(1), "t.info(k)#1.b": iv(2), "t.pair(k)#1[0]": iv(3), "t.pair(k)#1[1]": iv(4)})
check("T6 펼친 칸이 값을 받음(r = 10)", not errs and rs.get("r") == "[10,10]", (errs, rs.get("r")))

# ── T8 ──
B1 = """    function f8(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
    }
    function other() public view returns (uint) {
        return x;
    }"""
s = session(B1, "f8")
k1 = sorted(slots(s, "f8"))
with contextlib.redirect_stdout(io.StringIO()):
    s.update(HEAD % B1.replace("return x;", "return x + 1;"), contract="W", func="f8")
k2 = sorted(slots(s, "f8"))
check("T8 다른 줄을 고친 뒤 자리 번호 칸 키(소스 글#k) 그대로", k1 == k2 and "t.v(list[i])#1" in k2, (k1, k2))

# ── T9 ──
B = """    function f9(uint i) public view returns (uint) {
        return t.v(arr[i]);
    }"""
d = slots(session(B, "f9"), "f9")
check("T9 S1 (가) arr·i 칸 없음", set(d) == {"t.v(arr[i])"}, sorted(d))

# ── T10 ──
B = """    function tk() internal view returns (IA) {
        return IA(und);
    }
    function n1() public view returns (uint) {
        IA a = IA(und);
        return a.f() + IA(und).f() + tk().f();
    }
    function n6() public view returns (uint) {
        return IA(und).f() + IB(und).f();
    }
    function n8(uint8 y) public view returns (uint) {
        return IA(und).g(y) + IC(und).g(y);
    }
    function n10() public view returns (uint) {
        (uint p, ) = IB(und).h();
        return IA(und).h() + p;
    }"""
d = slots(session(B, "n1"), "n1")
check("T10 지역·받는 쪽·내부 함수 반환의 같은 호출은 한 칸", IR(d) == {"und.f()"} and d["und.f()"].ireturnSites == 3, (sorted(d), getattr(d.get("und.f()"), "ireturnSites", None)))
d = slots(session(B, "n6"), "n6")
check("T10 서명 같은 다른 interface 는 한 칸", IR(d) == {"und.f()"}, sorted(d))
d = slots(session(B, "n8"), "n8")
check("T10 서명이 다르면 {σ} 로 두 칸", IR(d) == {"und.g{g(uint256)}(y)", "und.g{g(uint8)}(y)"}, sorted(d))
d = slots(session(B, "n10"), "n10")
check("T10 반환 모양이 다르면 자리마다(#k)", all("#" in k for k in IR(d)) and len({k.split("#")[0] + "#" + k.split("#")[1][:1] for k in IR(d)}) == 2,
      sorted(d))

# ── T11·T12 ──
B = """    function f11(uint q) public view returns (uint) {
        uint a = t.v(q);
        uint b = t.v(q);
        return a + b;
    }"""
s = session(B, "f11")
d = slots(s, "f11")
lines = sorted(x["line"] for x in (d["t.v(q)"].siteLines or [])) if "t.v(q)" in d else []
check("T11 siteLines 두 자리 줄", len(lines) == 2 and lines[0] != lines[1], d["t.v(q)"].siteLines if "t.v(q)" in d else sorted(d))
check("T11 siteLines 의 contract·fn = W·f11", "t.v(q)" in d and all(x.get("contract") == "W" and x.get("fn") == "f11" for x in (d["t.v(q)"].siteLines or [])),
      d["t.v(q)"].siteLines if "t.v(q)" in d else sorted(d))

# ── T11b (검증 2026-12-26 (가)) 부모 컨트랙트(의존성 파일)에 선언된 modifier 안의 자리 → contract = 부모 이름(대상 컨트랙트 이름이 아님) ──
import pathlib, tempfile  # noqa: E402
from Dependencies import registry  # noqa: E402
BASE = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT2 {
    function v(uint256 q) external view returns (uint256);
}
contract Base {
    IT2 t;
    modifier pos(uint256 q) {
        require(t.v(q) > 0);
        _;
    }
}
"""
KID = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
import "./Base.sol";
contract Kid is Base {
    function fk(uint256 q) public view pos(q) returns (uint256) {
        return t.v(q);
    }
}
"""
with tempfile.TemporaryDirectory() as td:
    root = pathlib.Path(td)
    (root / "sources").mkdir()
    (root / "sources" / "Base.sol").write_text(BASE, encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        registry.build_root(root)
        sk = engine_api.EngineSession(str(root))
        sk.analyze(slice_solidity(KID), contract="Kid", func="fk")
        dk = {x.key: x for x in sk.structure(contract="Kid", func="fk").debug_slots}
    sl = sorted(((x.get("contract"), x.get("fn"), x.get("line")) for x in (dk["t.v(q)"].siteLines or [])), key=str) if "t.v(q)" in dk else None
    print("     T11b siteLines", sl)
    check("T11b 칸 t.v(q) 하나(두 자리)", IR(dk) == {"t.v(q)"} and dk["t.v(q)"].ireturnSites == 2, (sorted(dk), getattr(dk.get("t.v(q)"), "ireturnSites", None)))
    check("T11b modifier 자리 = (Base, pos, 9)·대상 자리 = (Kid, fk, 6)", sl == [("Base", "pos", 9), ("Kid", "fk", 6)], sl)
    sk.close()
rows = [r for r in (s.ireturn_sites() or []) if r["key"] == "t.v(q)"]
check("T12 자리 표 행 키 = 칸 키, 행 수 = ireturnSites", len(rows) == (d["t.v(q)"].ireturnSites or 1) == 2 and all(r["view"] and not r["arg_only"] for r in rows),
      (rows, getattr(d.get("t.v(q)"), "ireturnSites", None)))

# ── T15 (이어서 187, 설계 2.3-3 결과의 이름 + DECISIONS 9 "IReturn 은 규칙 A 의 출처가 아니며 범위 입력도 허용한다. IReturn 값이 mapping 키로 흘러가면
#   해석 중 선택자 칸으로 처리된다") — 기대는 이 두 글에서 적음. 자리 번호 조회의 결과가 열쇠에 들면 그 이름이 열쇠에 든다(예전엔 전체 칸 mp)
B15 = """    function f15(bool c) public view returns (uint) {
        uint a = x;
        if (c) {
            a = n;
        }
        uint r = t.v(a);
        uint y = mp[r];
        return y;
    }
    function f15l(uint k) public view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s = mp[t.v(list[i])];
        }
    }"""
s15 = session(B15, "f15")
d = slots(s15, "f15")
ks = "mp[t.v(a)#1]"
check("T15 자리 번호 결과가 열쇠에 → 칸 mp[t.v(a)#1](varMode False, indexIReturns = [t.v(a)#1]), 전체 칸 mp 없음",
      ks in d and d[ks].varMode is False and d[ks].indexIReturns == ["t.v(a)#1"] and "mp" not in d, [(k, v.varMode, v.indexIReturns) for k, v in d.items()])
errs, rs, _ex = evaluate(s15, "f15", {"t.v(a)#1": iv(5), "mp[5]": iv(7)})
check("T15 구체 키 mp[5] 7 이 읽기에 닿음 → y 7(선택자 칸)", not errs and rs.get("y") == "[7,7]", (errs, rs.get("y")))
errs, rs, _ex = evaluate(s15, "f15", {"t.v(a)#1": iv(5, 6), "mp[5]": iv(7), "mp[6]": iv(8)})
check("T15 범위 [5,6] 도 받음(규칙 A 출처 아님) → y [7,8]", not errs and rs.get("y") == "[7,8]", (errs, rs.get("y")))
d = slots(session(B15, "f15l"), "f15l")
ks = "mp[t.v(list[i])#1]"
check("T15 반복 안 자리의 결과도 열쇠 이름 → 칸 mp[t.v(list[i])#1](varMode False)", ks in d and d[ks].varMode is False and d[ks].indexIReturns == ["t.v(list[i])#1"],
      [(k, v.varMode, v.indexIReturns) for k, v in d.items()])

# ── T14 (이어서 187, 검증 2026-12-26) 같은 세션에서 ireturn_sites() 를 부른 뒤 evaluate 해도 결과가 부르지 않았을 때와 같다 ──
#   생성기 make_cases 가 같은 세션에서 ireturn_sites() 를 부른다. 자리 표가 해석기 표의 객체 번호를 덮으면 찾기가 어긋난다(w24 이어서 181–186 판의 결함).
B14 = """    function f14n(uint q) public view returns (uint) {
        uint r = t.v(q);
        return r;
    }
    function f14s(bool c) public view returns (uint) {
        uint a = x;
        if (c) {
            a = n;
        }
        uint r = t.v(a);
        return r;
    }"""
for fn, inp in (("f14n", {"t.v(q)": iv(4)}), ("f14s", {"t.v(a)#1": iv(4)})):
    outs = []
    for call_sites in (False, True):
        s14 = session(B14, fn)
        slots(s14, fn)
        if call_sites:
            with contextlib.redirect_stdout(io.StringIO()):
                s14.ireturn_sites()
        try:
            errs, rs, _ex = evaluate(s14, fn, inp)
            outs.append((tuple(errs), rs.get("r")))
        except Exception as ex:  # noqa: BLE001
            outs.append(("예외", f"{type(ex).__name__}: {ex}"[:200]))
    check(f"T14 {fn}: ireturn_sites() 뒤 evaluate = 부르지 않은 evaluate(r = 4)", outs[0] == outs[1] == ((), "[4,4]"), outs)

print("FAILS", fails)
sys.exit(1 if fails else 0)
