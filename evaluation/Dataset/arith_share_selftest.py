# -*- coding: utf-8 -*-
"""arith_share.py 의 산술 세기·폐포(static·dispatch·engine) 자체 시험. 손으로 만든 소스 하나를 solc 0.8.38 로 AST 만 뽑아 기대값과 견준다.

실행(저장소 루트): .venv/Scripts/python.exe evaluation/Dataset/arith_share_selftest.py   — 마지막 줄 "cases N mismatch 0" 이어야 한다.
B-2026-12-15-321 에서 처음 쓰고(runlogs/B-2026-12-15-321/selftest.py, 기록으로 남김) B-329 에서 이 자리로 옮겼다.
B-329: engine 폐포는 문구 식과 문구 안 호출의 인자 안 산술을 센다(엔진이 계산한다). message_only 호출의 본문만 따라가지 않는다.
       문구 자리의 산술도 빼는 B-325 판은 대조 행 reach_engine_nomsg_all 이다(eng_all)."""
import os
import sys

R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(R, "evaluation", "Dataset"))
import arith_share as A          # noqa: E402
import compile_survey as cs      # noqa: E402

SRC = r"""
// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
uint256 constant K = 10 ** 18;
function freeAdd(uint256 a) pure returns (uint256) { return a + 1; }
library L { function lmul(uint256 a) internal pure returns (uint256) { return a * 2; } }
contract Base {
    uint256 s;
    event E(uint256 v);
    modifier m() virtual { s = s + 1; _; }
    function g() internal virtual returns (uint256) { return 0; }
    function h() internal virtual returns (uint256) { return s - 1; }
    function shiftOnly(uint256 a) public pure returns (uint256) { return a << 2; }
    function emitOnly(uint256 a) public { emit E(a + 1); }
    function constOnly() public pure returns (uint256) { int256 x = (-2) ** 3; x; return K * 3 + 2 ** 4; }
    function plain() public returns (uint256) { s = 5; return s; }
    function callerOfG() internal returns (uint256) { return g(); }
    function guarded() internal m returns (uint256) { return 1; }
}
contract D is Base {
    modifier m() override { _; }
    function g() internal override returns (uint256) { return s * 3; }
    function h() internal override returns (uint256) { return super.h(); }
    function callsG() public returns (uint256) { return g(); }
    function withMod() public m returns (uint256) { s = 1; return s; }
    function callsH() public returns (uint256) { return h(); }
    function callsFree(uint256 a) public pure returns (uint256) { return freeAdd(a); }
    function callsLib(uint256 a) public pure returns (uint256) { return L.lmul(a); }
    function unary(int256 a) public pure returns (int256) { return -a; }
    function viaBase() public returns (uint256) { return callerOfG(); }
    function viaBaseMod() public returns (uint256) { return guarded(); }
}
contract M {
    uint256 c;
    error E(string s, uint256 n);
    function u2s(uint256 v) internal pure returns (string memory) { uint256 k = v; while (k != 0) { k /= 10; } return "x"; }
    function bump() internal returns (uint256) { c += 1; return c; }
    function mem(uint256[] memory p) internal pure returns (string memory) { return p.length * 2 > 0 ? "a" : "b"; }
    function m1(uint256 a) public pure { require(a > 0, u2s(a)); }
    function m2(uint256 a) public pure { require(a > 0, u2s(a + 1)); }
    function m3(uint256 a) public { require(a > 0, u2s(bump())); }
    function m4(uint256 a) public pure { uint256[] memory q = new uint256[](1); require(a > 0, mem(q)); }
    function m5(uint256 a) public pure { if (a > 3) { revert E(u2s(a), 1); } }
    function m6(uint256 a) public pure { if (a > 3) { revert(u2s(a)); } }
    function m7(uint256 a) public pure returns (string memory) { require(a > 0, "z"); return u2s(a); }
    error E2(uint256 d);
    function note(uint256 v) internal returns (string memory) { c = v * 2; return "n"; }
    function m8(uint256 a, uint256 b) public pure { if (a > b) { revert E2(a - b); } }
    function m9(uint256 a) public pure { require(a > 0, string(abi.encodePacked(a + 1))); }
    function m10(uint256 a) public { require(a > 0, note(a + 1)); }
}
"""


def main():
    solc = os.path.join(R, "evaluation", "solc", "solc-0.8.38.exe")
    asts = A.compile_ast({"T.sol": SRC}, solc)
    ix = cs.Index(asts)
    fns = {}
    for top in asts["T.sol"]["nodes"]:
        if top.get("nodeType") == "ContractDefinition":
            for fd in top["nodes"]:
                if fd.get("nodeType") == "FunctionDefinition":
                    fns["%s.%s" % (top["name"], fd["name"])] = fd

    def ops(fd, shifts=False, emit=True):
        return A.arith(fd, ix, shifts, emit)[0]

    def reach(fd, mode):
        seen, why = A.closure(fd, ix, mode)
        return sum(A.arith(ix.by_id[x], ix, False, True)[0] for x in seen if (ix.by_id.get(x) or {}).get("body")), why

    exp = [
        ("shift 은 세지 않음", ops(fns["Base.shiftOnly"]), 0),
        ("shift 포함 규칙이면 1", ops(fns["Base.shiftOnly"], shifts=True), 1),
        ("emit 안 산술은 셈", ops(fns["Base.emitOnly"]), 1),
        ("emit 제외 규칙이면 0", ops(fns["Base.emitOnly"], emit=False), 0),
        ("상수식 (-2)**3·K*3+2**4 는 세지 않음", ops(fns["Base.constOnly"]), 0),
        ("단항 - 는 셈", ops(fns["D.unary"]), 1),
        ("plain 0", ops(fns["Base.plain"]), 0),
        ("callsG: solc 가 이미 D.g 를 가리킴 — static·dispatch 모두 s*3", (reach(fns["D.callsG"], "static")[0], reach(fns["D.callsG"], "dispatch")[0]), (1, 1)),
        ("withMod: D.m — 둘 다 산술 없음", (reach(fns["D.withMod"], "static")[0], reach(fns["D.withMod"], "dispatch")[0]), (0, 0)),
        ("viaBase static: Base 본문의 g() = Base.g 의 0", reach(fns["D.viaBase"], "static")[0], 0),
        ("viaBase dispatch: D.g 의 s*3", reach(fns["D.viaBase"], "dispatch")[0], 1),
        ("viaBaseMod static: Base 본문의 m = Base.m 의 s+1", reach(fns["D.viaBaseMod"], "static")[0], 1),
        ("viaBaseMod dispatch: D.m 은 산술 없음", reach(fns["D.viaBaseMod"], "dispatch")[0], 0),
        ("callsH dispatch: D.h → super.h = Base.h 의 s-1", reach(fns["D.callsH"], "dispatch")[0], 1),
        ("callsFree static: free function 따라가지 않음", reach(fns["D.callsFree"], "static")[0], 0),
        ("callsFree static 까닭 free_function_not_followed", reach(fns["D.callsFree"], "static")[1].get("free_function_not_followed", 0), 1),
        ("callsFree dispatch: freeAdd 의 a+1", reach(fns["D.callsFree"], "dispatch")[0], 1),
        ("callsLib 둘 다 a*2", (reach(fns["D.callsLib"], "static")[0], reach(fns["D.callsLib"], "dispatch")[0]), (1, 1)),
        ("survey 폐포 크기와 static 폐포 크기 같음(callsG)", len(A.closure(fns["D.callsG"], ix, "static")[0]), A.static_reach(fns["D.callsG"], ix)),
        ("survey 폐포 크기와 static 폐포 크기 같음(withMod)", len(A.closure(fns["D.withMod"], ix, "static")[0]), A.static_reach(fns["D.withMod"], ix)),
    ]
    mf = {}
    for top in asts["T.sol"]["nodes"]:
        if top.get("nodeType") == "ContractDefinition" and top["name"] == "M":
            for fd in top["nodes"]:
                if fd.get("nodeType") == "FunctionDefinition":
                    mf[fd["name"]] = fd

    def eng(name, nomsg=False):
        """main() 의 reach_engine(nomsg=False) 와 reach_engine_nomsg_all(nomsg=True) 와 같은 셈."""
        seen, why = A.closure(mf[name], ix, "engine")
        return (sum(A.arith(ix.by_id[x], ix, False, True, nomsg=nomsg)[0] for x in seen if (ix.by_id.get(x) or {}).get("body")),
                why.get("info:message_skipped", 0), why.get("info:message_entered", 0))

    def eng_all(name):
        return eng(name, nomsg=True)
    exp += [
        ("m1 dispatch: u2s 의 k/=10 을 셈", reach(mf["m1"], "dispatch")[0], 1),
        ("m1 engine: 문구 함수 건너뜀", eng("m1"), (0, 1, 0)),
        ("m2 engine: require(c, u2s(a+1)) — 인자 a+1 은 셈, u2s 본문은 안 셈", eng("m2"), (1, 1, 0)),
        ("m2 engine_nomsg_all(대조): 문구 안 a+1 도 안 셈", eng_all("m2"), (0, 1, 0)),
        ("m2 self 문구 제외 0, 그냥 self 1", (A.arith(mf["m2"], ix, False, True, nomsg=True)[0], A.arith(mf["m2"], ix, False, True)[0]), (0, 1)),
        ("m3 engine: bump 는 쓰므로 실행(c+=1), u2s 는 건너뜀", eng("m3"), (1, 1, 1)),
        ("m4 engine: memory 변수를 받으면 실행(p.length*2)", eng("m4"), (1, 0, 1)),
        ("m5 engine: 사용자 오류의 인자 안 문구 함수 건너뜀", eng("m5"), (0, 1, 0)),
        ("m6 engine: revert(...) 의 인자 안 문구 함수 건너뜀", eng("m6"), (0, 1, 0)),
        ("m7 engine: 문구 밖의 같은 함수는 셈", eng("m7"), (1, 0, 0)),
        ("m8 engine: revert E2(a - b) 의 a-b 는 셈", eng("m8"), (1, 0, 0)),
        ("m8 engine_nomsg_all(대조): 0", eng_all("m8"), (0, 0, 0)),
        ("m9 engine: require(c, string(abi.encodePacked(a+1))) 의 a+1 은 셈", eng("m9"), (1, 0, 0)),
        ("m9 engine_nomsg_all(대조): 0", eng_all("m9"), (0, 0, 0)),
        ("m10 engine: message_only 가 아닌 문구 함수 note(상태를 씀) — 인자 a+1 과 본문 v*2 를 셈, 따라감 1", eng("m10"), (2, 0, 1)),
        ("m10 engine_nomsg_all(대조): 인자 a+1 은 빼고 본문 v*2 는 셈", eng_all("m10"), (1, 0, 1)),
        ("m3 engine_nomsg_all(대조): bump 본문 c+=1 은 문구 자리 밖이라 셈", eng_all("m3"), (1, 1, 1)),
    ]
    mis = 0
    for name, got, want in exp:
        ok = got == want
        mis += 0 if ok else 1
        print(("ok  " if ok else "BAD ") + name, got, want)
    print("cases", len(exp), "mismatch", mis)


if __name__ == "__main__":
    main()
