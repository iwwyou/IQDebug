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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import gen_cases as G  # noqa: E402
import make_cases as MC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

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
}
interface IR {
    function get(uint256 k) external view returns (address);
}
contract G {
    IT tok;
    IR reg;
    address[] list;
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
}
"""
PARAMS = {"two": [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}], "same": [{"name": "a", "type": "address"}],
          "loopArg": [], "nested": [{"name": "k", "type": "uint256"}, {"name": "a", "type": "address"}],
          "exprArg": [{"name": "n", "type": "uint256"}],
          "eqAB": [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}],
          "forms": [{"name": "a", "type": "address"}, {"name": "x", "type": "uint256"}, {"name": "y", "type": "uint256"}]}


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
        check("5 two %s: 인자 필드·slot 마디 글이 케이스 열쇠" % r["slot"], ok and sl and all(x in b0["iqdebug"] or x in [p["name"] for p in PARAMS["two"]] for x in sl),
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
    check("2 same: 칸 하나·행 하나·sites 2", len(sl) == 1 and list(rows) == ["tok.bal(a)"] and rows["tok.bal(a)"].get("sites") == 2,
          ([(d.key, d.ireturnSites) for d in sl], rows))

    st, cases, _w = cases_of("loopArg")
    b0 = cases[0][1]
    un = [d for d in st.debug_slots if d.kind == "IReturn" and getattr(d, "unnamed", False)]
    rows = ext_rows(b0)
    codes = {u.get("slot"): MC.classify_unfilled(u.get("reason"))[0] for u in b0.get("unfilled") or []}
    check("4 loopArg: 엔진 이름 없는 칸 하나", len(un) == 1, [(d.key, getattr(d, "unnamed", None)) for d in st.debug_slots])
    if un:
        r = rows.get(un[0].key)
        check("4 loopArg: 행 args null·사유 ireturn_unnamed", r is not None and (r.get("call") or {}).get("args") is None
              and codes.get(un[0].key) == "ireturn_unnamed", (r, codes))

    st, cases, w = cases_of("nested")
    b0 = cases[0][1]
    rows = ext_rows(b0)
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    check("nested: 엔진 칸 IT(reg.get(k)).bal(a)·reg.get(k)", keys == ["IT(reg.get(k)).bal(a)", "reg.get(k)"], keys)
    r = rows.get("IT(reg.get(k)).bal(a)") or {}
    inner = b0["iqdebug"].get("reg.get(k)")
    # receiver_address 는 몸통 addresses 의 별칭 글이고, iqdebug 의 주소 값은 {"t": "address", "id": n} 이다 — 별칭을 id 로 풀어 견준다
    _ra = (r.get("call") or {}).get("receiver_address")
    _ra_id = ((b0.get("addresses") or {}).get(_ra) or {}).get("id") if _ra is not None else None
    check("6 nested: 받는 쪽 주소 = 안쪽 칸 reg.get(k) 의 값", isinstance(inner, dict) and _ra_id is not None and _ra_id == inner.get("id"),
          (r.get("call"), inner, _ra_id))
    # (검증 2026-12-23 20 절 (3)) 짝 단언 — 위 비교가 우연히 맞지 않도록: 바깥 받는 쪽 reg 의 주소 id 는 inner 와 달라야 하고,
    #   안쪽 행 reg.get(k) 의 receiver_address 는 reg 의 주소로 풀려야 한다(두 받는 쪽을 서로 바꿔 넣으면 여기서 걸린다)
    _reg = b0["iqdebug"].get("reg")
    _ri = rows.get("reg.get(k)") or {}
    _ri_ra = (_ri.get("call") or {}).get("receiver_address")
    _ri_id = ((b0.get("addresses") or {}).get(_ri_ra) or {}).get("id") if _ri_ra is not None else None
    check("6 nested 짝: 바깥 받는 쪽 reg 의 주소 id ≠ inner id, 안쪽 행의 받는 쪽 = reg",
          isinstance(_reg, dict) and isinstance(inner, dict) and _reg.get("id") is not None and _reg.get("id") != inner.get("id")
          and _ri_id == _reg.get("id"), (_reg, inner, _ri.get("call"), _ri_id))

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
          len(sb) == 1 and sb[0].ireturnSites == 2 and rb.get("sites") == 2, ([(d.key, d.ireturnSites) for d in sb], rb.get("sites")))

    # 7 (2026-12-23, exprArg 실패의 뿌리) 주소 ↔ 정수 형변환의 값 — 엔진 규칙(정수 n → id n 인 주소, 주소 → id, this → 모름)과 같게
    st, cases, w = cases_of("exprArg")
    keys = sorted(d.key for d in st.debug_slots if d.kind == "IReturn")
    b0 = cases[0][1]
    a0 = (((ext_rows(b0).get(keys[0] if keys else "") or {}).get("call") or {}).get("args") or [{}])[0]
    n_v = b0["iqdebug"].get("n")
    n_i = int(n_v["lo"]) if isinstance(n_v, dict) and n_v.get("lo") is not None and n_v.get("lo") == n_v.get("hi") else None   # 구간 한 점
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

    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
