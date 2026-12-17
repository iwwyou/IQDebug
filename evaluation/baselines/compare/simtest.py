# -*- coding: utf-8 -*-
"""compare_values 의 시험. 엔진·anvil 을 부르지 않는다.
  simtest.py hand                          작은 컨트랙트 하나의 배치(solc)와 손으로 만든 기록으로 갈래마다 하나씩
  simtest.py frozen --cases DIR --exec F   실제 기준 실행 결과 + "아무것도 쓰지 않는 엔진" 의 거짓 기록(케이스에 적힌 시작 값만 든 것).
      안 바뀐 칸은 모두 exact, 바뀐 칸은 모두 lost 또는 요약 칸(모름)이어야 하고 spurious·value 는 없어야 한다.
      실행이 건드린 칸의 시작 값은 노드의 prestate, 안 건드린 칸은 케이스에서 온다
  simtest.py files  --cases DIR --exec F --tmp DIR   기록 폴더를 읽는 길 전체(run → diff)"""
import argparse, collections, json, pathlib, re, sys

import compare_values as C

A = 0x700b6a60ce7eaaea56f065753d8dcb9653dbad35
TGT = "0x%040x" % A
SRC = """pragma solidity 0.8.13;
contract T {
  struct S { uint128 a; int64 b; address w; uint[] l; }
  uint x; uint8 p; bool q; address o; bytes4 h; string name;
  mapping(address => mapping(uint => uint)) mm; mapping(address => S) ms; uint[] d; S[2] fx; mapping(bytes32 => bool) r;
}"""
iv = lambda a, b=None, bits=256, kind="uint": {"iv": [str(a), str(a if b is None else b)], "kind": kind, "bits": bits, "bottom": False}
ad = lambda *i: {"addr": list(i), "top": not i}
m, ln, rest = (lambda n: {"m": n}), {"len": 1}, {"rest": 1}
k = lambda at, sym=False, text=None: {"k": text or json.dumps(at), "at": at, "sym": sym}
UN = {"unwritten": 1}


def hand():
    lay = C.Layout(C.SP.compile_unit({"t.sol": SRC}, C.SP.SOLC_DIR / "solc-0.8.13.exe", "t.sol").layout("T")[0])
    slot = lambda nm, *st: _slot(lay, nm, st)
    ok = [0, 0]

    def t(name, cells, want, pre=(), post=(), rets=None, data="0x", ret=None, ex=None, term=None, reached=True, bottom=False, ops=None, blind=(), names=(), addr1=False, sid=1):
        W = lambda items: {hex(s): hex(v) for s, v in items}
        rec = {"exit": {"reached": reached, "bottom": bottom, "vars": [{"name": n, "const": False, "cells": c} for n, c in cells.items()],
                        "ret_count": len(rets or []), "ret": ret or []}, "result": {"termination": term or {"mode": "normal_only"}}}
        row = {"exit": ex or {"kind": "normal", "return_data": data}, "_target": TGT, "opcodes": {"target": ops or {}},
               "sstore_seq": [[TGT, s, v] for s, v in W(post).items()]}
        o = C.one(lay, rets or [], row, (W(pre), set(blind), set(names), []), rec, addr1, sid)
        got = {"term": o["term"], **o["n"], **{"na:" + a: b for a, b in o["na"].items()}, **{"change:" + str(w["change"]): 1 for w in o["wrong"]}}
        if o["term"] == "ok" and o["term_why"]:
            got["why"] = o["term_why"]
        if o["inner_revert"]:
            got["inner"] = 1
        want = {"term": "ok", **want}
        ok[got == want] += 1
        print("통과" if got == want else "실패", name, "" if got == want else "\n   나온 것 %s\n   바란 것 %s" % (got, want))

    bl = [bytes((i * 7 + j * j) % 256 for j in range(64)) for i in range(40)]
    ok[C.kec_many(bl) == [C.KEC(b) for b in bl]] += 1
    x = [[[], iv(5)]]
    t("안 바뀐 값, 정확", {"x": x}, {"cell:exact": 1}, pre=[(0, 5)])
    t("값이 구간 안", {"x": [[[], iv(1, 9)]]}, {"cell:wide": 1}, pre=[(0, 5)])
    t("모름", {"x": [[[], iv(0, C.M256)]]}, {"cell:top": 1}, pre=[(0, 5)])
    t("사라진 쓰기", {"x": x}, {"cell:wrong": 1, "change:lost": 1}, pre=[(0, 5)], post=[(0, 7)])
    t("다른 값을 씀", {"x": [[[], iv(6)]]}, {"cell:wrong": 1, "change:value": 1}, pre=[(0, 5)], post=[(0, 7)])
    t("없는 쓰기", {"x": [[[], iv(6)]]}, {"cell:wrong": 1, "change:spurious": 1}, pre=[(0, 5)])
    t("출구의 값이 bottom", {"x": [[[], {"iv": None, "bottom": True}]]}, {"cell:wrong": 1, "change:spurious": 1}, pre=[(0, 5)])
    pk = 7 | 1 << 8 | A << 16
    t("한 slot 에 묶인 셋(자기 주소 포함)", {"p": [[[], iv(7, bits=8)]], "q": [[[], iv(1, kind="bool", bits=1)]], "o": [[[], ad(1)]]}, {"cell:exact": 3}, pre=[(1, pk)])
    t("묶인 slot 에서 하나만 바뀜, 나머지 이름 없음", {"p": [[[], iv(7, bits=8)]]},
      {"cell:wrong": 1, "change:lost": 1}, pre=[(1, pk)], post=[(1, pk + 1)])
    t("묶인 slot 에서 기록에 없는 변수가 바뀜", {"p": [[[], iv(7, bits=8)]]}, {"cell:exact": 1, "na:바뀐 칸: 엔진 기록에 변수 없음": 1}, pre=[(1, pk)], post=[(1, pk - 256)])
    t("bytes4", {"h": [[[], {"bytes": ["0x01ffc9a7"], "size": 4, "top": False}]]}, {"cell:exact": 1}, pre=[(1, 0x01ffc9a7 << 176)])
    t("짧은 문자열", {"name": [[[], {"text": '"ab"'}]]}, {"cell:exact": 1}, pre=[(2, int.from_bytes(b"ab".ljust(31, b"\0") + b"\4", "big"))])
    t("빈 글 = 빈 문자열", {"name": [[[], {"text": ""}]]}, {"cell:exact": 1})
    t("빈 글인데 실제는 글이 있음", {"name": [[[], {"text": ""}]]}, {"cell:wrong": 1, "change:spurious": 1}, pre=[(2, int.from_bytes(b"ab".ljust(31, b"\0") + b"\4", "big"))])
    t("문자열 심볼", {"name": [[[], {"text": "symbol_name"}]]}, {"cell:top": 1})
    mm = slot("mm", 0x10001, 3)
    cm = lambda v, r=UN: {"mm": [[[k(ad(0x10001)), k(iv(3))], v], [[k(ad(0x10001)), rest], r], [[rest], UN]]}
    t("안쪽 mapping 의 사라진 쓰기(I53)", cm(iv(1)), {"cell:wrong": 1, "change:lost": 1}, pre=[(mm, 1)], post=[(mm, 7)])
    m4 = slot("mm", 0x10001, 5)
    t("기록에 없는 칸이 바뀜, 요약은 안 건드린 칸", cm(iv(1)), {"cell:exact": 1, "rest:top": 1}, pre=[(mm, 1)], post=[(m4, 5)])
    t("기록에 없는 칸이 바뀜, 요약이 0", cm(iv(1), iv(0)), {"cell:exact": 1, "rest:wrong": 1, "change:lost": 1}, pre=[(mm, 1)], post=[(m4, 5)])
    t("기록에 없는 칸이 바뀜, 요약이 담음", cm(iv(1), iv(0, 9)), {"cell:exact": 1, "rest:wide": 1}, pre=[(mm, 1)], post=[(m4, 5)])
    t("열쇠가 둘일 수 있는 칸", {"mm": [[[k(ad(2, 3)), k(iv(3))], iv(1)], [[rest], UN]]}, {"na:열쇠가 하나로 정해지지 않음": 1})
    t("열쇠가 정해지지 않은 칸이 있으면 요약으로 견주지 않음", {"mm": [[[k(ad(2, 3)), k(iv(3))], iv(1)], [[rest], UN]]},
      {"na:열쇠가 하나로 정해지지 않음": 1, "na:바뀐 칸: 열쇠가 정해지지 않은 칸이 있음": 1}, post=[(mm, 5)], pre=[(0, 0x10001), (9, 3)])
    t("선택자 칸은 세지 않음", {"mm": [[[k(ad(0x10001)), k(iv(3), True, "i")], iv(99)], [[k(ad(0x10001)), k(iv(3))], iv(1)], [[rest], UN]]}, {"cell:exact": 1}, pre=[(mm, 1)])
    D = slot("d")
    E = C.KEC(C.U(D))
    d = lambda n, r=UN: {"d": [[[ln], iv(n)], [[k(iv(0))], iv(4)], [[rest], r]]}
    t("push 가 맞음", {"d": [[[ln], iv(2)], [[k(iv(0))], iv(4)], [[k(iv(1))], iv(6)], [[rest], UN]]}, {"len:exact": 1, "cell:exact": 2}, pre=[(D, 1), (E, 4)], post=[(E + 1, 6), (D, 2)])
    t("사라진 push: 길이가 그대로", d(1), {"len:wrong": 1, "cell:exact": 1, "rest:top": 1, "change:lost": 1}, pre=[(D, 1), (E, 4)], post=[(E + 1, 6), (D, 2)])
    t("길이 밖 원소는 세지 않음", d(0), {"len:exact": 1}, pre=[(D, 1), (E, 4)], post=[(E, 0), (D, 0)])
    sw, sl = slot("ms", 0x10001, "w"), slot("ms", 0x10001, "l")
    ms = {"ms": [[[k(ad(0x10001)), m("a")], iv(3, bits=128)], [[k(ad(0x10001)), m("b")], iv(-2, kind="int", bits=64)], [[k(ad(0x10001)), m("w")], ad(0x10002)],
                 [[k(ad(0x10001)), m("l"), ln], iv(2)], [[k(ad(0x10001)), m("l"), rest], UN], [[rest], UN]]}
    t("mapping 안 struct: 묶인 멤버·음수·배열 길이", ms, {"cell:exact": 3, "len:exact": 1},
      pre=[(slot("ms", 0x10001, "a"), 3 | ((1 << 64) - 2) << 128), (sw, 0x10002), (sl, 2)])
    t("mapping 안 배열의 사라진 push", ms, {"cell:exact": 3, "len:wrong": 1, "rest:top": 1, "change:lost": 1},
      pre=[(slot("ms", 0x10001, "a"), 3 | ((1 << 64) - 2) << 128), (sw, 0x10002), (sl, 2)], post=[(sl, 3), (C.KEC(C.U(sl)) + 2, 9)])
    t("정적 배열 안 struct", {"fx": [[[ln], iv(2)], [[k(iv(1)), m("w")], ad(5)], [[rest], UN]]}, {"cell:exact": 1}, pre=[(slot("fx", 1, "w"), 5)])
    rs = C.KEC((0x12 << 248).to_bytes(32, "big") + C.U(slot("r")))
    t("bytes32 열쇠", {"r": [[[k({"bytes": [hex(0x12 << 248)], "size": 32, "top": False})], iv(1, kind="bool", bits=1)], [[rest], UN]]}, {"cell:exact": 1}, pre=[(rs, 1)])
    t("이름을 못 찾는 칸", {"x": x}, {"cell:exact": 1, "na:바뀐 칸의 이름을 못 찾음": 1}, pre=[(0, 5)], post=[(1 << 200, 1)])
    t("배치에 없는 이름은 값으로 세지 않음", {"IMM": x}, {})
    t("시작 값을 모르는 칸", {"x": x}, {"na:시작 값을 모르는 칸": 1}, blind=[(0, 0)])
    t("시작 값을 모르던 칸도 실제로 쓰였으면 견준다", {"x": x}, {"cell:exact": 1}, blind=[(0, 0)], post=[(0, 5)])
    t("시작 값을 못 깐 변수의 칸", cm(iv(1)), {"na:시작 값을 모르는 칸": 1}, names=["mm"])
    for nm, inp, want in (("들어가지 않은 입력", {"elements": {}, "unmatched": ["x"]}, ["engine_unmatched"]), ("옛 기록의 unmatched", {"unmatched": ["x"]}, []), ("모두 들어감", {"elements": {"a[0]": "a"}, "unmatched": []}, [])):
        got = C.input_diff({}, {}, inp)
        ok[got == want] += 1
        print("통과" if got == want else "실패", "입력 표지:", nm)
    nd = lambda i, l: {"id": i, "src_line": l}
    rc = {"result": {"cfg": {"nodes": [nd("a", 10), nd("b", 12), {**nd("only#0:u", 127), "origin": {"name": "only"}}]}, "callees": {"s1#0#Lib.sub": {"nodes": [nd("c", 40)]}}, "termination": {"sources": ["b", "s1#0#Lib.sub:c", "only#0:u"]}}}
    for nm, site, want in (("대상의 여러 줄 문장", ("f", 11, 13), "같은 자리"), ("callee 안", ("sub", 40, 40), "같은 자리"), ("modifier 안", ("only", 127, 127), "같은 자리"), ("다른 함수의 같은 줄", ("mul", 40, 40), "같은 줄, 다른 이름"), ("다른 줄", ("f", 10, 10), "다른 자리")):
        got = C.revert_at(C.engine_sites(rc, "f"), site)
        ok[got == want] += 1
        print("통과" if got == want else "실패", "되돌림 자리:", nm, "" if got == want else got)
    W = C.top_why
    T3 = {"iv": ["0", str(C.M256)]}
    for nm, got, want in (("비운 입력", W({"x": True}, "cell", "x", T3, ("int", 5), ("int", 5)), "들어올 때부터 모름(입력을 비운 칸)"), ("처음 읽을 때 생긴 칸", W({}, "cell", "m[1]", T3, ("int", 0), ("int", 0)), "들어올 때부터 모름(입력을 비운 칸)"),
                          ("값을 준 입력이 모름이 됨", W({"x": False}, "cell", "x", T3, ("int", 5), ("int", 5)), "계산이 모름이 됨"), ("새로 생긴 칸에 모름을 씀", W({}, "cell", "m[1]", T3, ("int", 7), ("int", 0)), "계산이 모름이 됨"),
                          ("사라진 push 의 원소", W({}, "rest", "d[1]", UN, ("int", 6), ("int", 0)), "실제로 바뀐 칸을 엔진은 건드리지 않음(요약)")):
        ok[got == want] += 1
        print("통과" if got == want else "실패", "모름의 까닭:", nm, "" if got == want else got)
    # 주소 번호 1 = 계약 자신이자 상수 address(0x1)(KNOWN_ISSUES I46)
    ow = lambda a: [(1, a << 16)]
    for nm, v, act, one, want in (("0x1 에 닿는 함수, 실제 0x1", ad(1), 1, True, {"cell:overlap": 1}), ("0x1 에 닿는 함수, 실제 자기 주소", ad(1), A, True, {"cell:overlap": 1}),
                                  ("0x1 에 닿는 함수, 둘 다 아님", ad(1), 9, True, {"cell:wrong": 1, "change:spurious": 1}), ("그 밖의 함수에서 실제 0x1 이면 틀림", ad(1), 1, False, {"cell:wrong": 1, "change:spurious": 1}),
                                  ("그 밖의 함수에서 자기 주소", ad(1), A, False, {"cell:exact": 1}), ("0x1 에 닿는 함수, 번호 1 과 상관없는 값", ad(9), 9, True, {"cell:exact": 1}),
                                  ("0x1 에 닿는 함수, 번호 1 과 상관없는 틀림", ad(9), 8, True, {"cell:wrong": 1, "change:spurious": 1}), ("0x1 에 닿는 함수, 여럿 가운데 9", ad(1, 9), 9, True, {"cell:wide": 1})):
        t("번호 1: " + nm, {"o": [[[], v]]}, want, pre=ow(act), addr1=one)
    ky = lambda v: {"mm": [[[k(ad(1)), k(iv(3))], v], [[k(ad(1)), rest], UN], [[rest], UN]]}
    t("번호 1 이 열쇠: 0x1 의 칸에 씀", ky(iv(7)), {"cell:overlap": 1}, post=[(slot("mm", 1, 3), 7)], addr1=True)
    t("번호 1 이 열쇠: 자기 주소의 칸에 씀", ky(iv(7)), {"cell:overlap": 1}, post=[(slot("mm", A, 3), 7)], addr1=True)
    t("번호 1 이 열쇠: 그 밖의 함수", ky(iv(7)), {"cell:exact": 1}, post=[(slot("mm", A, 3), 7)])
    t("번호 1 이 열쇠: 어느 쪽도 아닌 값", ky(iv(8)), {"cell:wrong": 1, "change:value": 1}, post=[(slot("mm", 1, 3), 7)], addr1=True)
    # 자기 주소의 번호가 1 이 아닌 엔진(v18 부터): 1 은 실제 주소 1 이다
    N = 0x7B5A5F1B4C1D2E3F405162738495A6B7C8D9EAFB
    for nm, v, act, one, want in (("자기 번호, 실제 자기 주소", ad(N), A, False, {"cell:exact": 1}), ("1, 실제 0x1", ad(1), 1, False, {"cell:exact": 1}), ("0x1 에 닿는 함수에서도 겹치지 않는다", ad(1), 1, True, {"cell:exact": 1}),
                                  ("1, 실제 자기 주소는 틀림", ad(1), A, True, {"cell:wrong": 1, "change:spurious": 1}), ("자기 번호, 실제 0x1 은 틀림", ad(N), 1, True, {"cell:wrong": 1, "change:spurious": 1}),
                                  ("정수로 읽은 자기 주소", iv(N, bits=160), A, False, {"cell:exact": 1}), ("정수 1 은 자기 주소가 아니다", iv(1, bits=160), A, False, {"cell:wrong": 1, "change:spurious": 1})):
        t("새 번호: " + nm, {"o": [[[], v]]}, want, pre=ow(act), addr1=one, sid=N)
    t("새 번호가 열쇠: 자기 주소의 칸과 0x1 의 칸이 따로", {"mm": [[[k(ad(N)), k(iv(3))], iv(7)], [[k(ad(N)), rest], UN], [[k(ad(1)), k(iv(3))], iv(8)], [[k(ad(1)), rest], UN], [[rest], UN]]}, {"cell:exact": 2},
      post=[(slot("mm", A, 3), 7), (slot("mm", 1, 3), 8)], addr1=True, sid=N)
    # 컴파일러가 넣은 되돌림
    code = ["pragma solidity 0.8.13;", "interface X { function v() external view returns (uint); function n() external; }", "contract R {", "  X x; X[] xs;",
            "  function a(bytes memory d) public pure returns (uint z) {", "    z = abi.decode(d, (uint)); }", "  function b() public view returns (uint) {", "    return x.v(); }", "  function c(uint i) public pure {",
            "    require(i > 3); }", "  function e() public view {", "    require(x.v() > 3); }", "  function f() public {", "    x.n(); }", "  function g(uint i) public pure returns (uint) {", "    return i + 1; }",
            "  function h() public view returns (uint) {", "    return b(); }", "  function r(uint i) public pure {", "    if (i > 3)", "      revert(); }", "  function s(bytes memory d) public pure returns (uint) {", "    return uint(keccak256(d)); }", "}"]
    tx = "\n".join(code); a = C.AC.Ast(C.SP.compile_unit({"r.sol": tx}, C.SP.SOLC_DIR / "solc-0.8.13.exe", "r.sol").out, {"r.sol": tx.encode()})
    E = lambda txt, kind, **o: {**rv0, "revert_location": {"file": "r.sol", "line": next(i + 1 for i, l in enumerate(code) if txt in l), "kind": kind}, **o}
    rv0 = {"kind": "revert", "cause": "target", "return_data": "0x", "error_string": None, "panic_code": None}
    P, dec, ext = "컴파일러가 넣은 되돌림: ", "abi.decode 실패", "외부 호출의 반환값 읽기 실패"
    for nm, ex, ops, want in (("abi.decode", E("abi.decode", "ExpressionStatement"), {}, P + dec), ("외부 호출의 반환값", E("return x.v", "Return"), {}, P + ext),
                              ("글 없는 require 는 틀림", E("require(i", "ExpressionStatement"), {}, None), ("require 안의 외부 호출은 가르지 못하므로 틀림", E("require(x", "ExpressionStatement"), {}, None),
                              ("반환값 없는 외부 호출은 틀림", E("x.n()", "ExpressionStatement"), {}, None), ("셈뿐인 문장은 틀림", E("return i", "Return"), {}, None), ("내부 호출은 틀림", E("return b", "Return"), {}, None),
                              ("글 없는 revert 는 틀림", E("revert();", "ExpressionStatement"), {}, None), ("다른 내장 함수는 틀림", E("keccak256", "Return"), {}, None),
                              ("되돌림 데이터가 있으면 틀림", E("abi.decode", "ExpressionStatement", return_data="0x08c379a0"), {}, None), ("INVALID 로 멈췄으면 틀림", E("return x.v", "Return"), {"target": {"INVALID": 1}}, None),
                              ("문장을 모르면 틀림", {**rv0, "revert_location": None}, {}, None), ("하네스가 고친 소스면 틀림", E("return x.v", "Return", revert_location={"file": "__harness__/r.sol", "line": 8, "kind": "Return"}), {}, None)):
        got = C.unmodelled(a, ex, ops)
        ok[got == want] += 1
        print("통과" if got == want else "실패", "넣은 되돌림:", nm, "" if got == want else got)
    # 종료
    rv = {"kind": "revert", "cause": "target", "revert_location": {"kind": "ExpressionStatement"}}
    t("정상인데 엔진은 닿지 않음", {"x": x}, {"term": "unreachable"}, bottom=True, pre=[(0, 5)])
    t("되돌림인데 엔진은 되돌림 없음", {"x": x}, {"term": "never_reverts"}, ex=rv)
    t("되돌림, 엔진도 가능하다 함", {"x": x}, {}, ex=rv, term={"mode": "both", "revert_reach": True})
    t("되돌림, 엔진은 늘 되돌림", {"x": x}, {"why": "엔진은 늘 되돌림"}, ex=rv, bottom=True)
    t("패닉은 계산하지 않는 종류", {"x": x}, {"term": "not_modelled"}, ex={"kind": "panic", "panic_code": "0x11"})
    t("외부 원인 되돌림", {"x": x}, {"term": "not_modelled"}, ex={**rv, "cause": "environment"})
    t("안쪽 되돌림 표지", {"x": x}, {"cell:exact": 1, "inner": 1}, pre=[(0, 5)], ops={"REVERT": 1})
    # 반환값
    w = lambda *v: "0x" + "".join("%064x" % (i % (1 << 256)) for i in v)
    u, ar = ("int", 256, False), ("arr", ("int", 256, False), None)
    t("반환 둘", {}, {"ret:exact": 1, "ret:wrong": 1, "change:None": 1}, rets=[u, ("addr",)], data=w(3, 9), ret=[[[[], iv(3)]], [[[], ad(8)]]])
    t("반환 배열: 길이·원소·요약", {}, {"ret:exact": 2, "ret:wrong": 1, "change:None": 1}, rets=[ar], data=w(32, 2, 7, 0),
      ret=[[[[ln], iv(3)], [[k(iv(0))], iv(7)], [[rest], iv(0)]]])
    t("반환 struct(움직이는 멤버)와 음수", {}, {"ret:exact": 4}, rets=[("struct", [("a", ("int", 64, True)), ("s", ("str",)), ("f", ("arr", u, 1))]), u],
      data=w(64, 8, -2, 96, 5, 2) + b"hi".ljust(32, b"\0").hex(),
      ret=[[[[m("a")], iv(-2, kind="int", bits=64)], [[m("s")], {"text": '"hi"'}], [[m("f"), ln], iv(1)], [[m("f"), k(iv(0))], iv(5)]], [[[], iv(8)]]])
    t("반환값 수가 다름", {}, {"na:반환값 수가 다름": 1}, rets=[u, u], data=w(1, 2), ret=[[[[], iv(1)]]] * 1)
    print("통과 %d / %d" % (ok[1], sum(ok)))
    return ok[0]


def _slot(lay, nm, steps):
    s, o, t = lay.roots[nm]
    for x in steps:
        s, o, t = lay.member(s, t, x) if isinstance(x, str) else lay.index(s, t, x)
    return s


def typed(case, val, label):
    if val in case["addresses"] and label.startswith(("address", "contract", "interface")):
        h = case["addresses"][val]
        return ad(h["id"])
    n = re.fullmatch(r"bytes(\d+)", label)
    if n and isinstance(val, str):
        N = int(n.group(1))
        return {"bytes": ["0x" + (val[2:] if val.startswith("0x") else val).ljust(2 * N, "0")], "size": N, "top": False}
    if isinstance(val, bool) or isinstance(val, int):
        return iv(int(val))
    if isinstance(val, str) and re.fullmatch(r"-?\d+", val):
        return iv(int(val))
    return None


def frozen_rec(case, lay):
    """케이스의 시작 값만 든 엔진 기록."""
    vars_ = collections.defaultdict(list)
    for s in case["state"]:
        if not s.get("storage"):
            continue
        root, toks = C.SP._parse(s["path"])
        tid, path = lay.roots[root][2], []
        for kd, t in toks:
            if kd == "member" and lay.kind(tid) == "dyn":
                path.append(ln)
            elif kd == "member":
                path.append(m(t))
                tid = lay.member(0, tid, t)[2]
            else:
                ty = lay.types[tid]
                kl = lay.types[ty["key"]]["label"] if lay.kind(tid) == "mapping" else "uint256"
                at = {"text": t} if t.startswith('"') else iv(int(t == "true")) if t in ("true", "false") else typed(case, t, kl)
                path.append(k(at, text=t))
                tid = ty["value"] if lay.kind(tid) == "mapping" else ty["base"]
        v = iv(s["length"]) if "length" in s and "value" not in s else typed(case, s.get("value"), s["storage"]["type"])
        if "length" in s and "value" not in s:
            path.append(ln)
        if v is not None:
            vars_[root].append([path, v])
    return {"exit": {"reached": True, "bottom": False, "vars": [{"name": r, "const": False, "cells": [*c, *_rests(c)]} for r, c in vars_.items()], "ret_count": 0, "ret": []},
           "result": {}, "_keys": C.case_keys(case)}


def files(a):
    """기록 폴더를 읽는 길 전체(run → diff)를 run_iq.py record 와 같은 꼴의 파일로 시험한다.
    앞 = 아무것도 쓰지 않는 엔진, 뒤 = 사라진 쓰기를 실제 값으로 고친 것 + 일부러 값 하나를 바꾼 함수 하나."""
    import contextlib, gzip, hashlib, io, shutil, types
    T = pathlib.Path(a.tmp)
    shutil.rmtree(T, ignore_errors=True)
    cases = [c for c in (json.loads(p.read_text(encoding="utf-8")) for p in C.case_files(a.cases)) if c["state"]][:40]
    (T / "only.txt").parent.mkdir(parents=True)
    (T / "only.txt").write_text("\n".join(c["definition_id"] for c in cases), encoding="utf-8", newline="\n")

    def dump(d, recs):
        (T / d / "full").mkdir(parents=True)
        (T / d / "meta.json").write_text('{"engine_fingerprint": "f1edb4b7d4a1"}')       # 자기 주소의 번호가 1 인 엔진
        with open(T / d / "rows.jsonl", "w", encoding="utf-8", newline="\n") as g:
            for cid, rec in recs.items():
                g.write(json.dumps({"case_id": cid, "w": 0, "mode": "record", "status": "ok", "held": {"lost": 0}}) + "\n")
                with gzip.open(T / d / "full" / ("%s_w0.json.gz" % hashlib.sha1(cid.encode()).hexdigest()[:16]), "wt", encoding="utf-8") as z:
                    json.dump({"case_id": cid, **{k_: v for k_, v in rec.items() if k_ != "_keys"}}, z, ensure_ascii=False)

    def go(d):
        with contextlib.redirect_stdout(io.StringIO()):
            C.run(types.SimpleNamespace(cases=a.cases, exec=a.exec, records=[str(T / d)], out=str(T / ("out_" + d)), only=str(T / "only.txt")))
        return {r["case_id"]: r for r in map(json.loads, open(T / ("out_" + d) / "rows.jsonl", encoding="utf-8"))}
    before = {}
    for c in cases:
        fd, rel = C.function_of(c)
        try:
            before[c["case_id"]] = frozen_rec(c, C.layout_of(c, fd, rel))
        except C.Na:
            pass
    dump("before", before)
    rb = go("before")
    lost = {k_: r for k_, r in rb.items() if not r["skip"] and r["wrong"]}
    after = json.loads(json.dumps(before))
    for cid, r in lost.items():                       # 틀린 칸에 실제 값을 넣는다(주소·bytes 는 그 형식대로)
        want = {w["path"]: w["actual"] for w in r["wrong"]}
        for var in after[cid]["exit"]["vars"]:
            for cell in var["cells"]:
                nm = C.show(var["name"], [("m", x["m"]) if "m" in x else ("len",) if "len" in x else ("k", None, None, x["k"]) for x in cell[0] if "rest" not in x])
                if nm in want and "unwritten" not in cell[1]:
                    v = int(want[nm], 0)
                    cell[1] = iv(v) if "iv" in cell[1] else ad(v) if "addr" in cell[1] else {**cell[1], "bytes": [hex(v)]}
    good = next(k_ for k_, r in rb.items() if not r["skip"] and not r["wrong"] and r["term"] == "ok" and r["n"].get("cell:exact")
                and any("iv" in x[1] for var in after[k_]["exit"]["vars"] for x in var["cells"]))
    cell = next(x for var in after[good]["exit"]["vars"] for x in var["cells"] if "iv" in x[1])
    cell[1] = iv(int(cell[1]["iv"][0]) + 1)           # 거짓 기록
    wide = next(k_ for k_, r in rb.items() if k_ != good and not r["skip"] and not r["wrong"] and r["term"] == "ok" and r["n"].get("cell:exact")
                and any("iv" in x[1] for var in after[k_]["exit"]["vars"] for x in var["cells"]))
    cell = next(x for var in after[wide]["exit"]["vars"] for x in var["cells"] if "iv" in x[1])
    cell[1] = iv(0, C.M256)                           # 맞지만 모름으로 넓어진 값
    dump("after", after)
    ra = go("after")
    (T / "same.txt").write_text(next(c["definition_id"] for c in cases if c["case_id"] == good), encoding="utf-8", newline="\n")
    rc, o = None, io.StringIO()
    with contextlib.redirect_stdout(o):
        try:
            C.diff(types.SimpleNamespace(before=str(T / "out_before"), after=str(T / "out_after"), records_before=[str(T / "before")], records_after=[str(T / "after")],
                                         same=str(T / "same.txt"), json=str(T / "diff.json")))
        except SystemExit as e:
            rc = e.code
    d = json.loads((T / "diff.json").read_text(encoding="utf-8"))
    res = [("앞 기록에서 쓰기가 사라진 함수가 있다", len(lost) > 0),
           ("뒤 기록에서는 모두 없어진다", not any(ra[k_]["wrong"] for k_ in lost)),
           ("거짓 값을 잡는다(없는 쓰기)", [w["change"] for w in ra[good]["wrong"]] == ["spurious"]),
           ("그 밖에 새 틀림이 없다", [k_ for k_, r in ra.items() if not r["skip"] and r["wrong"]] == [good]),
           ("diff: 새 틀림 하나, 그대로여야 하는 함수가 달라짐, 종료 코드 1", rc == 1 and d["summary"]["new_wrong"] == 1 and d["summary"]["must_be_same"] == {"값이 달라짐": 1}),
           ("diff: 값이 달라진 함수 수 = 고친 것 + 거짓 하나 + 넓어진 하나", d["summary"]["exit_changed"] == len(lost) + 2),
           ("diff: 넓어진 값을 그 함수에서만 잡는다", [x["case_id"] for x in d["changed"] if x["wider"]] == [wide] and d["summary"]["value_moves"].get("exact → top") == 1),
           ("diff: 없어진 틀림 = 고친 함수, 새 오류 0", d["summary"]["wrong_gone"] == len(lost) and d["summary"]["new_error"] == 0),
           ("구현 세션용 파일에 맞은 함수가 없다", {json.loads(x)["case_id"] for x in open(T / "out_after" / "for_impl.jsonl", encoding="utf-8")}
            == {k_ for k_, r in ra.items() if r["skip"] or r["wrong"] or r["na"] or r["term"] in ("unreachable", "never_reverts")})]
    for n, ok in res:
        print("통과" if ok else "실패", n)
    print("사라진 쓰기 함수", len(lost), "| 견준 함수", sum(not r["skip"] for r in rb.values()), "| 통과 %d / %d" % (sum(x for _, x in res), len(res)))
    return sum(not x for _, x in res)


def frozen(a):
    """케이스의 state 줄(시작 값)만으로 엔진 기록을 꾸민다 — 값은 케이스 글에서, 실제 값은 storage 에서 오므로 서로 독립이다."""
    ex = {r["case_id"]: r for f in a.exec for r in map(json.loads, open(f, encoding="utf-8"))}
    odd, n, skip, lost = [], 0, collections.Counter(), 0
    tot, chg, na = (collections.Counter() for _ in range(3))
    for p in C.case_files(a.cases):
        case = json.loads(p.read_text(encoding="utf-8"))
        e = ex.get(case["case_id"])
        why = "행 없음" if e is None else C.stopped(e)
        if why or e["exit"]["kind"] != "normal":
            skip[why or "되돌림"] += 1
            continue
        plan = json.loads((pathlib.Path(a.exec[0]).parent / e["inject_plan"]["file"]).read_text(encoding="utf-8"))
        fd, rel = C.function_of(case)
        try:
            lay = C.layout_of(case, fd, rel)
        except C.Na as x:
            skip[str(x)] += 1
            continue
        rec = frozen_rec(case, lay)
        pre = C.start_storage(case, lay, plan)
        o = C.one(lay, [], {**e, "_target": plan["target"]}, pre, rec)
        n += 1
        if o["na"].get("바뀐 칸의 이름을 못 찾음"):
            print("   이름 못 찾음", o["na"]["바뀐 칸의 이름을 못 찾음"], case["case_id"][:90])
        lost += len(o["start_lost"])
        tot.update(o["n"]), chg.update(o["changed"]), na.update(o["na"])
        odd += [(case["case_id"], w) for w in o["wrong"] if w["change"] != "lost"]
    print(json.dumps({"함수": n, "건너뜀": skip, "값": tot, "바뀐 값": chg, "견줄 수 없음": na, "시작 값을 못 깐 줄": lost, "있으면 안 되는 틀림": len(odd)}, ensure_ascii=False))
    for x in odd[:8]:
        print("  ", json.dumps(x, ensure_ascii=False)[:400])
    return len(odd)


def _rests(cells):
    """칸이 든 배열·mapping 마다 안 건드린 요약 칸."""
    out = {}
    for path, _ in cells:
        for i, s in enumerate(path):
            if "k" in s or "len" in s:
                out[json.dumps(path[:i])] = [path[:i] + [rest], UN]
    return out.values()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("hand", "frozen", "files"))
    ap.add_argument("--tmp")
    ap.add_argument("--cases", nargs="+")
    ap.add_argument("--exec", nargs="+")
    a = ap.parse_args()
    sys.exit(bool(hand() if a.mode == "hand" else {"frozen": frozen, "files": files}[a.mode](a)))
