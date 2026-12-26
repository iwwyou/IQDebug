"""(v23 IReturn, 설계 SLOT_START_NAME_DESIGN §3-6 — 검증 VERIFY_I-2026-12-22-218 13 절 5) 생성기의 외부 반환 행.

칸 집합과 이름은 엔진에서 받는다(27-15·27-16). 행 = 엔진 IReturn 칸 하나:
  call = {receiver, receiver_address, function, args: [{text, type, value, expr}] | null, returns}, receiver_expr, value.
단언:
  1. 같은 받는 쪽에 인자가 다른 두 칸(tok.bal(a)·tok.bal(b))은 둘 다 채워지고 서로 다른 값을 받을 수 있다(옛 판은 둘 다 비웠다).
  2. 같은 키의 두 지점은 칸 하나·행 하나(sites 2).
  3. 기준점에서 인자 값이 같아지는 두 키(a = b)는 같은 값을 받는다(같은 (주소, 함수, 인자 값, 반환 접근) = 같은 칸). a = b 를 강제하는
     함수(require(a == b))로 돌리고 "a = b 인 케이스 수 ≥ 1" 을 짝 단언으로 둔다(빈 통과 막기).
  4. 반복으로 바뀌는 인자 = 엔진 이름 없는 칸 → 행 args null, 빈칸 사유 ireturn_unnamed(옛 ireturn_varying_args 를 대신).
  5. expr 의 slot 마디 글은 케이스 iqdebug·엔진 칸 열쇠와 바이트까지 같다. AST render 의 외부 호출 글 = 엔진 IReturn 칸 키(z3 참조가 닿는다).
  6. 받는 쪽이 다른 외부 반환이면(IT(reg.get(k)).bal(a)) 받는 쪽 주소는 안쪽 칸 reg.get(k) 의 값.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_gen_ireturn.py
"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# (baseline B-2026-12-15-449) gen24 사본 — 생성기는 gen24(이 파일의 윗 폴더), 엔진은 IQ_ENGINE_ROOT(기본 ../IQDebug_w24).
#   v24 꼴로 바꾼 단언: 행 sites = 자리 목록(수 아님), 이름 없는 칸 = 엔진 siteNamed(값을 받는다, I127), 받는 쪽·인자로만 읽힌 뿌리 = 실행 환경 행(env)
# (baseline B-2026-12-15-506, MERGE_LIST_9) 본 폴더 자리: 생성기 GEN = <저장소 뿌리>/evaluation/Dataset, 엔진 기본 = 저장소 뿌리(IQ_ENGINE_ROOT 로 덮을 수 있음)
GEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evaluation", "Dataset")
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402  (baseline B-2026-12-15-504) 엔진 폴더 글 정규화·생성기 위치 단언
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import gen_cases as G  # noqa: E402
import make_cases as MC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤

SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function bal(address a) external view returns (uint256);
    function f(uint256 a, uint256 b) external view returns (uint256);
    struct P {
        uint256 x;
        address y;
    }
    function g(P calldata p, uint8 k) external view returns (uint256);
    function h(uint256[] calldata xs, uint16 k) external view returns (uint256);
    function pay(address a) external returns (uint256);
}
interface IR {
    function get(uint256 k) external view returns (address);
}
contract G {
    IT tok;
    IR reg;
    address[] list;
    IT.P pos;
    uint256[] arr;
    function two(address a, address b) public view returns (uint256) {
        return tok.bal(a) + tok.bal(b);
    }
    function same(address a) public view returns (uint256) {
        uint256 s = tok.bal(a);
        return s + tok.bal(a);
    }
    function loopArg() public view returns (uint256 s) {
        for (uint256 i = 0; i < list.length; i++) {
            s += tok.bal(list[i]);
        }
    }
    function nested(uint256 k, address a) public view returns (uint256) {
        return IT(reg.get(k)).bal(a);
    }
    function exprArg(uint256 n) public view returns (uint256) {
        return tok.bal(address(uint160(n + 1)));
    }
    function eqAB(address a, address b) public view returns (uint256) {
        require(a == b);
        return tok.bal(a) + tok.bal(b);
    }
    function forms(address payable a, uint256 x, uint256 y) public view returns (uint256) {
        return tok.bal(payable(a)) + tok.bal(address(IT(a))) + tok.f({b: x, a: y});
    }
    function nonLeaf() public view returns (uint256) {
        return tok.g(pos, 5) + tok.h(arr, 300);
    }
    function condLocal(address tokAddr, address a) public view returns (uint256) {
        IT t2 = IT(tokAddr);
        require(t2.bal(a) > 1000);
        return 1;
    }
    function condRewritten(address n) public returns (uint256) {
        tok = IT(n);
        require(tok.bal(n) > 1000);
        return 1;
    }
    function condNonView(address a) public returns (uint256) {
        require(tok.pay(a) > 7);
        return 1;
    }
}
"""
PARAMS = {"two": [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}], "same": [{"name": "a", "type": "address"}],
          "loopArg": [], "nested": [{"name": "k", "type": "uint256"}, {"name": "a", "type": "address"}],
          "exprArg": [{"name": "n", "type": "uint256"}],
          "eqAB": [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}],
          "forms": [{"name": "a", "type": "address"}, {"name": "x", "type": "uint256"}, {"name": "y", "type": "uint256"}],
          "nonLeaf": [],
          "condLocal": [{"name": "tokAddr", "type": "address"}, {"name": "a", "type": "address"}],
          "condRewritten": [{"name": "n", "type": "address"}],
          "condNonView": [{"name": "a", "type": "address"}]}


def walk_of(src, contract, fn):
    u = SP.compile_unit({"T.sol": src}, SOLC)
    assert u.out is not None, u.err
    ast = AC.Ast(u.out, {"T.sol": src.encode()})
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == contract)
    return AC.Walk(ast, fd, ast.contracts[contract][0])


def cases_of(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="G", func=fn)
        s.set_target_param_types([p["type"] for p in PARAMS[fn]])
        st = s.structure(contract="G", func=fn)
    finfo = {"params": PARAMS[fn], "contract": "G", "name": fn, "sig": fn}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "G")}
    w = walk_of(SRC, "G", fn)
    cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    return st, cases, w


def ext_rows(body):
    return {x["slot"]: x for x in body.get("externals") or []}


def slot_nodes(e, out):
    if isinstance(e, dict):
        if "slot" in e and len(e) == 1:
            out.append(e["slot"])
        for v in e.values():
            slot_nodes(v, out)
    elif isinstance(e, list):
        for v in e:
            slot_nodes(v, out)
    return out


def main():
    st, cases, _w = cases_of("two")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    check("two: 엔진 칸 tok.bal(a)·tok.bal(b)", keys == ["tok.bal(a)", "tok.bal(b)"], keys)
    b0 = cases[0][1]
    rows = ext_rows(b0)
    check("1 two: 두 칸 모두 채움(비우지 않음)", "tok.bal(a)" in b0["iqdebug"] and "tok.bal(b)" in b0["iqdebug"],
          (sorted(b0["iqdebug"]), [u.get("slot") for u in b0.get("unfilled") or []]))
    check("1 two: 행 둘, args 가 목록", set(rows) == {"tok.bal(a)", "tok.bal(b)"}
          and all(isinstance((r.get("call") or {}).get("args"), list) for r in rows.values()), rows)
    for r in rows.values():
        pass
    for r in rows.values():
        args = (r.get("call") or {}).get("args") or []
        ok = all(set(a) >= {"text", "type", "value", "expr"} for a in args)
        sl = slot_nodes([a.get("expr") for a in args] + [r.get("receiver_expr")], [])
        _env = {x.get("slot") for x in b0.get("state") or [] if x.get("env")}
        check("5 two %s: 인자 필드·slot 마디 글이 케이스 열쇠(칸·파라미터·실행 환경 행)" % r["slot"],
              ok and sl and all(x in b0["iqdebug"] or x in [p["name"] for p in PARAMS["two"]] or x in _env for x in sl),
              (args, r.get("receiver_expr"), sl))

    # 3: a = b 를 강제하는 함수 — 빈 통과를 막는 짝 단언(a = b 인 케이스 수 ≥ 1)
    st, cases, _w = cases_of("eqAB")
    same = [(k_, b_["iqdebug"]) for k_, b_, _v in cases if b_["iqdebug"].get("a") is not None and b_["iqdebug"].get("a") == b_["iqdebug"].get("b")]
    check("3 eqAB: a = b 인 케이스가 하나 이상(짝 단언)", len(same) >= 1, [(k_, b_["iqdebug"].get("a"), b_["iqdebug"].get("b")) for k_, b_, _v in cases])
    for k_, iq in same:
        check("3 eqAB %s: a = b 이면 두 키 tok.bal(a)·tok.bal(b) 는 같은 값(둘 다 채움)" % k_,
              "tok.bal(a)" in iq and iq.get("tok.bal(a)") == iq.get("tok.bal(b)"), (iq.get("tok.bal(a)"), iq.get("tok.bal(b)")))

    st, cases, _w = cases_of("same")
    rows = ext_rows(cases[0][1])
    sl = [d for d in st.debug_slots if d.kind == "IReturn"]
    check("2 same: 칸 하나·행 하나·sites 2", len(sl) == 1 and list(rows) == ["tok.bal(a)"] and len(rows["tok.bal(a)"].get("sites") or []) == 2,
          ([(d.key, d.ireturnSites) for d in sl], rows))

    st, cases, _w = cases_of("loopArg")
    b0 = cases[0][1]
    un = [d for d in st.debug_slots if d.kind == "IReturn" and getattr(d, "siteNamed", False)]
    rows = ext_rows(b0)
    codes = {u.get("slot"): MC.classify_unfilled(u.get("reason"))[0] for u in b0.get("unfilled") or []}
    check("4 loopArg: 엔진 자리 번호 이름 칸 하나(siteNamed)", len(un) == 1, [(d.key, getattr(d, "siteNamed", None)) for d in st.debug_slots])
    if un:
        r = rows.get(un[0].key)
        # (v24, I127) 자리 번호 이름 칸도 값을 받는다 — 행 site_named·값 있음·call 에 받는 쪽·인자 없음·sites 하나, 빈칸 사유 없음
        check("4 loopArg: 행 site_named·값 있음·args 없음·sites 하나·빈칸 아님", r is not None and r.get("site_named") is True
              and r.get("value") is not None and un[0].key in b0["iqdebug"] and "args" not in (r.get("call") or {})
              and len(r.get("sites") or []) == 1 and un[0].key not in codes, (r, codes))

    st, cases, w = cases_of("nested")
    b0 = cases[0][1]
    rows = ext_rows(b0)
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    # (v24, baseline B-2026-12-15-456 — 기대값 근거: DECISIONS 73 (2)·IRETURN_WHOLE_DESIGN 2.1) 안쪽 조회 reg.get(k) 은 바깥 조회의 받는 쪽 안이라
    #   arg_only — 칸이 없다(해석기에서 ⊤). 받는 쪽의 주소 꼴 형변환 IT(…) 는 이름에서 벗긴다(73 (1), 호출 정체성). 칸은 reg.get(k).bal(a) 하나다.
    check("nested: 엔진 칸 reg.get(k).bal(a) 하나(안쪽 조회는 arg_only — 칸 없음)", keys == ["reg.get(k).bal(a)"], keys)
    # (v24, 실행 환경 행) 안쪽 조회에는 외부 반환 행 + env receiver(새 별칭)를 둔다 — 바깥 조회의 받는 주소 = 그 별칭(기준 실행이 기본 응답 0 으로 가지 않게)
    inner = rows.get("reg.get(k)") or {}
    outer = rows.get("reg.get(k).bal(a)") or {}
    _ra = (outer.get("call") or {}).get("receiver_address")
    check("6 nested: 안쪽 조회 = 실행 환경 행(env receiver, 주소 별칭, iqdebug 아님)·바깥 받는 주소 = 그 별칭",
          inner.get("env") == "receiver" and inner.get("value") in (b0.get("addresses") or {}) and "reg.get(k)" not in b0["iqdebug"]
          and _ra is not None and _ra == inner.get("value"), (inner, outer.get("call")))
    # 짝 단언 — 위 비교가 우연히 맞지 않도록: 상태변수 reg(안쪽 조회의 받는 쪽, 칸 아님)는 env receiver 의 다른 별칭이고, 안쪽 행의 받는 주소 = reg 의 별칭
    _reg_row = next((x for x in b0.get("state") or [] if x.get("slot") == "reg" and x.get("env")), {})
    _ri_ra = (inner.get("call") or {}).get("receiver_address")
    check("6 nested 짝: reg 는 env receiver·별칭 ≠ 안쪽 값, 안쪽 행의 받는 주소 = reg",
          _reg_row.get("env") == "receiver" and _reg_row.get("value") in (b0.get("addresses") or {}) and _reg_row.get("value") != inner.get("value")
          and _ri_ra == _reg_row.get("value"), (_reg_row, inner.get("call")))
    check("6 nested: 생성기 AST 글 = 엔진 글(받는 쪽 형변환 벗김) — ast_key_not_slot 없음",
          not (b0.get("ireturn_cross") or {}).get("ast_key_not_slot"), b0.get("ireturn_cross"))

    st, cases, w = cases_of("exprArg")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    rens = sorted({w.render(c["node"], c["subst"]) for c in w.iface_calls if c.get("node") is not None})
    check("5 exprArg: AST render 의 외부 호출 글 = 엔진 IReturn 칸 키(바이트까지)", rens == keys, (rens, keys))
    r = ext_rows(cases[0][1]).get(keys[0] if keys else "") or {}
    a0 = ((r.get("call") or {}).get("args") or [{}])[0]
    check("5 exprArg: 인자 expr 는 cast·op·slot 나무(n + 1)", "op" in str(a0.get("expr")) and slot_nodes(a0.get("expr"), []) == ["n"], a0)

    # 5: 엔진 정규형 — 값을 바꾸지 않는 형변환 벗기기(설계 13 절), 이름 붙인 인자 = 선언 차례. (57 뒤) 리터럴, (접기 뒤) 7 + 1 은 그때 더한다
    st, cases, w = cases_of("forms")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    check("5 forms: 엔진 칸 = tok.bal(a)·tok.f(y,x)", keys == ["tok.bal(a)", "tok.f(y,x)"], keys)
    rens = sorted({w.render(c["node"], c["subst"]) for c in w.iface_calls if c.get("node") is not None})
    check("5 forms: AST render 글 = 엔진 칸 키(payable·address(IT(a)) 벗김, 이름 붙인 인자 선언 차례)", rens == keys, (rens, keys))
    # 정규형을 가려내는 곳: tok.bal(payable(a)) 와 tok.bal(address(IT(a))) 는 한 키 — 칸 하나·행 하나·sites 2(검증 회신 5)
    sb = [d for d in st.debug_slots if d.kind == "IReturn" and d.key == "tok.bal(a)"]
    rb = ext_rows(cases[0][1]).get("tok.bal(a)") or {}
    check("5 forms: tok.bal(a) 는 지점 둘을 덮는다 — 엔진 sites 2, 행 sites 2",
          len(sb) == 1 and sb[0].ireturnSites == 2 and len(rb.get("sites") or []) == 2, ([(d.key, d.ireturnSites) for d in sb], rb.get("sites")))

    # 7 (2026-12-23, exprArg 실패의 뿌리) 주소 ↔ 정수 형변환의 값 — 엔진 규칙(정수 n → id n 인 주소, 주소 → id, this → 모름)과 같게
    st, cases, w = cases_of("exprArg")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    b0 = cases[0][1]
    a0 = (((ext_rows(b0).get(keys[0] if keys else "") or {}).get("call") or {}).get("args") or [{}])[0]
    # (v24) n 은 인자로만 읽혀 칸이 아니다 — 실행 환경 행(params env arg)의 값
    n_p = next((p for p in b0.get("params") or [] if p.get("name") == "n"), {})
    n_v = n_p.get("value") if n_p.get("env") == "arg" else None
    n_i = n_v if isinstance(n_v, int) and not isinstance(n_v, bool) else None
    al = a0.get("value")
    check("7 exprArg: 인자 값 = hex 값이 n + 1 인 주소 별칭", n_i is not None and isinstance(al, str)
          and int(((b0.get("addresses") or {}).get(al) or {}).get("hex", "0x0"), 16) == n_i + 1, (n_v, a0, b0.get("addresses")))
    from ext_expr import evaluate as EV, Unresolved as UR
    import make_cases as MKC
    tab = {"sender": {"hex": MKC.SENDER_HEX, "id": MKC.SENDER_ID}, "self": {"hex": "deployed", "id": MKC.SELF_ID},
           "zero": {"hex": "0x" + "0" * 40, "id": 0}, "a1": {"hex": "0x%040x" % 0x10001, "id": 0x10001}}

    class _B:                       # Builder._addr_tab 만 빌려 쓴다(별칭 표 tab)
        addresses = tab
        _literal_alias = MKC.Builder._literal_alias
        id_alias = {}
    at = MKC.Builder._addr_tab(_B())
    vals = {"x": "a1", "s": "self", "u": 0x10001, "z": 0, "w": (1 << 160) + 0x10001}
    to_u = {"cast": "uint160", "arg": {"slot": "x"}}
    check("7 uint160(a1) = a1 의 hex 값", EV(to_u, vals.get, at) == 0x10001)
    check("7 address(uint160(a1)) = a1 (왕복)", EV({"cast": "address", "arg": to_u}, vals.get, at) == "a1")
    check("7 address(0) = zero", EV({"cast": "address", "arg": {"slot": "z"}}, vals.get, at) == "zero")
    check("7 address(2^160 + v) 는 아래 160 비트", EV({"cast": "address", "arg": {"slot": "w"}}, vals.get, at) == "a1")
    try:
        EV({"cast": "uint160", "arg": {"slot": "s"}}, vals.get, at)
        ok_self = False
    except UR as u:
        ok_self = str(u) == "address_int_unknown"
    check("7 uint160(self) = 계산 못 함(address_int_unknown, 엔진도 ⊤)", ok_self)
    nl = EV({"cast": "address", "arg": {"const": "77", "type": "uint160"}}, vals.get, at)
    check("7 address(77) = 새 리터럴 별칭(hex 0x…4d)", isinstance(nl, str) and tab.get(nl, {}).get("hex") == "0x%040x" % 77, (nl, tab.get(nl)))
    try:
        EV(to_u, vals.get)
        ok_none = False
    except UR:
        ok_none = True
    check("7 별칭 표 없이 부르면 계산하지 않는다(Unresolved)", ok_none)

    # 8 (baseline B-2026-12-15-502, 검증 회신 B-500 — 동작 단언) 외부 호출 인자의 type 과 expr 문맥 타입. 기대값의 근거는 규칙 글이다(엔진 출력에서 옮기지 않음):
    #   LOG_baseline 9856 행(B-2026-12-15-363 2): "새 `param_abi_type(p, nodes)`: 파라미터 선언의 typeName 을 따라가 solc 함수 서명 꼴의 글을 만든다. 잎·enum(uint8)·contract(address)·UDVT(바탕 타입)·struct `(멤버,…)`·배열 `T[]`/`T[n]`(중첩 포함)·외부 함수 타입 `function` 이다. 풀지 못하면 None 이다."
    #     → g 의 p(struct P { uint256 x; address y; }) = "(uint256,address)", h 의 xs(uint256[]) = "uint256[]".
    #   LOG_baseline 9860 행(B-2026-12-15-363 2): "expr 의 문맥 타입(want)은 잎일 때만 pt 이고, 잎이 아니면 None 이다(예전과 같다)."
    #   SLOT_START_NAME_DESIGN.md 48 행: "`{"const": "<값 글>", "type": "<solidity 타입>"}` — 상수(정수는 십진, 주소는 케이스의 주소 별칭과 같은 꼴, bool 은 true/false)."
    #     → 잎 파라미터 uint8 k 에 넘긴 리터럴 5 = {"const": "5", "type": "uint8"}, uint16 k 의 300 = {"const": "300", "type": "uint16"}
    #       (리터럴은 제 타입이 없으므로 type 은 문맥 타입 — 문맥 타입이 빠지면 여기서 드러난다). 값은 리터럴 그대로 5·300.
    #   잎이 아닌 인자의 문맥 타입 None 은 출력에 드러나는 자리가 없다(리터럴을 받을 수 없는 타입) — 그 쪽은 temp/test_abi_types 의 구문 나무 단언이 본다.
    st, cases, _w = cases_of("nonLeaf")
    b0 = cases[0][1]
    rows = ext_rows(b0)
    rg = [r for k, r in rows.items() if k.startswith("tok.g(")]
    rh = [r for k, r in rows.items() if k.startswith("tok.h(")]
    check("8 nonLeaf: 외부 반환 행 tok.g(…)·tok.h(…) 가 하나씩", len(rg) == 1 and len(rh) == 1, sorted(rows))
    ga = ((rg[0].get("call") or {}).get("args") or []) if rg else []
    ha = ((rh[0].get("call") or {}).get("args") or []) if rh else []
    check("8 nonLeaf g: struct 인자 type = \"(uint256,address)\"", len(ga) == 2 and ga[0].get("type") == "(uint256,address)", ga)
    check("8 nonLeaf h: 동적 배열 인자 type = \"uint256[]\"", len(ha) == 2 and ha[0].get("type") == "uint256[]", ha)
    check("8 nonLeaf g: 잎 uint8 인자 type·expr = const 5 uint8·값 5", len(ga) == 2 and ga[1].get("type") == "uint8"
          and ga[1].get("expr") == {"const": "5", "type": "uint8"} and str(ga[1].get("value")) == "5", ga[1:])
    check("8 nonLeaf h: 잎 uint16 인자 type·expr = const 300 uint16·값 300", len(ha) == 2 and ha[1].get("type") == "uint16"
          and ha[1].get("expr") == {"const": "300", "type": "uint16"} and str(ha[1].get("value")) == "300", ha[1:])

    # 9 (baseline B-2026-12-15-509, 검증 회신 8f683c841224·c582c486abb7) 조건 안 외부 조회 — 생성기는 외부 조회 이름을 엔진 자리 표에서 받아
    #   기준점(z3)이 그 칸으로 조건을 민다. 기대값의 근거(원문):
    #   SLOT_START_NAME_DESIGN.md 4 절 2: "제안: 외부 반환값의 수신자·인자 글은 엔진 칸(DebugSlot 에 `ireturnArgs`)에서 받고, AST 는 상수 값 계산과 주소 풀기만 한다."
    #   SLOT_START_NAME_DESIGN.md 4–5 행: "1층에서 정한 네 가지 — 외부 반환값의 인자 구분과 받는 쪽·인자를 시작할 때의 식으로 적기, 담아 둔 지역변수, 바뀐 이름 따라가기, 겹칠 수 있는 열쇠 — 를 한 번에 엔진(코어)까지 고친다"
    #   DECISIONS 73 (6): "같은 호출인데 이름 글이 갈리는 꼴(지역 형변환을 거친 호출 대상, 예 CErc20.getCashPrior)은 결함으로 보고 구현 세션이 고친다."
    #     → condLocal 칸 = tokAddr.bal(a)(지역 t2 = IT(tokAddr) 를 거쳐도 거치지 않은 이름과 같다 — 담아 둔 지역변수·형변환),
    #     condRewritten 칸 = n.bal(n)(상태변수 tok 을 IT(n) 으로 다시 쓴 뒤 — 바뀐 이름 따라가기).
    #   DECISIONS 27-31 (가): "기준점(폭 0)은 AST 만으로 정한다 — 검사를 통과하는 쪽(`if (c) revert` = `require(!c)`, 주소 포함)" → require(x > 1000) 의 칸 값 > 1000.
    #     고치기 전에는 생성기가 이름을 못 그려 z3 가 불투명(call)으로 두고 기본값(10·20·…)이었다.
    #   검증 회신 c582c486abb7 2 (c): 불투명 call 의 사유를 갈래로 — 비-view 외부 호출은 nonview_call.
    def b0_of(fn):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC), contract="G", func=fn)
            s.set_target_param_types([p["type"] for p in PARAMS[fn]])
            st = s.structure(contract="G", func=fn)
        u = SP.compile_unit({"T.sol": SRC}, SOLC)
        ast = AC.Ast(u.out, {"T.sol": SRC.encode()})
        fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
                  and ast.contract_of(n)["name"] == "G")
        w = AC.Walk(ast, fd, ast.contracts["G"][0], engine_sites=s.ireturn_sites())
        finfo = {"params": PARAMS[fn], "contract": "G", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "G"), "index_kind": s._index_kind_of,
              "contract_calls": w.contract_calls, "env_reads": w.env_reads, "value_transfers": w.value_transfers,
              "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
        import base_point as BPm
        body, _inv = BPm.build_case(finfo, st.debug_slots, kw, w)
        return st, body, w

    for fn, want_key in (("condLocal", "tokAddr.bal(a)"), ("condRewritten", "n.bal(n)")):
        st, body, w = b0_of(fn)
        keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
        v = (body.get("iqdebug") or {}).get(want_key) or {}
        z = (body.get("base_point") or {}).get("z3") or {}
        opq = [u_ for u_ in z.get("untranslated") or [] if any(x in ("call", "ireturn_engine_unmatched", "ireturn_engine_ambiguous")
                                                               for x in (u_.get("why") if isinstance(u_.get("why"), list) else [u_.get("why")]))]
        check("9 %s: 엔진 칸 = %s(시작 식·형변환 벗김)" % (fn, want_key), keys == [want_key], keys)
        check("9 %s: 생성기 걸음의 그 조회 이름 = 엔진 칸 이름(짝 못 지음 0)" % fn,
              [c.get("key") for c in w.iface_calls] == [want_key] and not w.engine_key_miss, ([c.get("key") for c in w.iface_calls], dict(w.engine_key_miss)))
        check("9 %s: require(… > 1000) — 기준점 값 > 1000(검사 통과 쪽), 불투명 call 없음" % fn,
              v.get("t") == "interval" and int(v.get("lo")) > 1000 and not opq, (v, z.get("untranslated"), z.get("status")))
    st, body, w = b0_of("condNonView")
    z = (body.get("base_point") or {}).get("z3") or {}
    whys = [x for u_ in z.get("untranslated") or [] for x in (u_.get("why") if isinstance(u_.get("why"), list) else [u_.get("why")])]
    check("9 condNonView: 비-view 외부 호출의 조건은 불투명 사유 nonview_call(call 로 뭉뚱그리지 않음)",
          "nonview_call" in whys and "call" not in whys, z.get("untranslated"))

    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
