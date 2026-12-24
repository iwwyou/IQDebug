// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;

// (2026-12-24, VERIFY_I §81 (나)) 칸 이름 안의 상수식 접기 — 칸 도출과 생성기 render 가 같은 글(Utils/ConstFold).
contract CF {
    struct S {
        uint256 a;
        uint256 b;
    }
    uint256 constant KC = 7;
    mapping(uint256 => uint256) public g;
    mapping(uint256 => uint256) public h;
    mapping(int256 => uint256) public gi;
    mapping(bytes32 => uint256) public gb;

    function litDiv() public view returns (uint256 y) {
        require(g[7 / 2 * 2] > 0, "z");
        y = g[7 / 2 * 2];
    }

    function litMax() public view returns (uint256 y) {
        require(g[2**256 - 1] > 0, "z");
        y = g[2**256 - 1];
    }

    function litEther() public view returns (uint256 y) {
        require(g[1 ether] > 0, "z");
        y = g[1 ether];
    }

    function litSci() public view returns (uint256 y) {
        require(g[1e3] > 0, "z");
        y = g[1e3];
    }

    function litShift() public view returns (uint256 y) {
        require(g[1 << 4] > 0, "z");
        y = g[1 << 4];
    }

    function hexKey() public view returns (uint256 y) {
        require(g[0x10] > 0, "z");
        y = g[0x10];
    }

    function hexOp() public view returns (uint256 y) {
        uint256 t = 0x0f;
        require(g[t + 1] > 0, "z");
        y = g[t + 1];
    }

    function assignDiv() public view returns (uint256 y) {
        uint256 t = 7;
        require(g[t / 2 * 2] > 0, "z");
        y = g[t / 2 * 2];
    }

    function accumConst() public view returns (uint256 y) {
        S memory s;
        s.a += 1;
        s.a += 2;
        y = g[s.a];
    }

    function loopDecl(uint256 n) public view returns (uint256 y) {
        for (uint256 i = 0; i < n; i++) {
            S memory s;
            s.a += 1;
            y += g[s.a];
        }
    }

    function incr() public view returns (uint256 y) {
        uint256 t;
        t++;
        y = g[t];
    }

    function constName() public view returns (uint256 y) {
        require(g[KC + 1] > 0, "z");
        y = g[KC + 1];
    }

    function _at(uint256 i) internal view returns (uint256) {
        require(g[i + 1] > 0, "z");
        return g[i + 1];
    }

    function calleeParam() public view returns (uint256 y) {
        y = _at(0);
    }

    function nestedKey() public view returns (uint256 y) {
        uint256 t = 0;
        require(g[h[t + 1]] > 0, "z");
        y = g[h[t + 1]];
    }

    function shiftTrunc() public view returns (uint256 y) {
        uint8 t = 255;
        require(g[t << 4] > 0, "z");
        y = g[t << 4];
    }

    function signedDiv() public view returns (uint256 y) {
        int256 t = -7;
        require(gi[t / 2] > 0, "z");
        y = gi[t / 2];
    }

    function negUnary() public view returns (uint256 y) {
        int256 t = 5;
        require(gi[-t] > 0, "z");
        y = gi[-t];
    }

    function wrapKeep() public view returns (uint256 y) {
        uint8 t = 255;
        unchecked {
            t += 1;
        }
        y = g[t];
    }

    function bytesKey() public view returns (uint256 y) {
        require(gb[0x2200000000000000000000000000000000000000000000000000000000000000] > 0, "z");
        y = gb[0x2200000000000000000000000000000000000000000000000000000000000000];
    }

    function _div(uint256 i) internal view returns (uint256) {
        require(g[i / 2 * 2] > 0, "z");
        return g[i / 2 * 2];
    }

    function calleeDiv() public view returns (uint256 y) {
        y = _div(7);
    }

    function _hex(uint256 i) internal view returns (uint256) {
        require(g[i + 1] > 0, "z");
        return g[i + 1];
    }

    function calleeHex() public view returns (uint256 y) {
        y = _hex(0x0f);
    }

    function _sdiv(int256 i) internal view returns (uint256) {
        require(gi[i / 2] > 0, "z");
        return gi[i / 2];
    }

    function calleeSigned() public view returns (uint256 y) {
        y = _sdiv(-7);
    }

    function _neg(int256 i) internal view returns (uint256) {
        require(gi[-i] > 0, "z");
        return gi[-i];
    }

    function calleeNeg() public view returns (uint256 y) {
        y = _neg(5);
    }

    function _shl(uint8 i) internal view returns (uint256) {
        require(g[i << 4] > 0, "z");
        return g[i << 4];
    }

    function calleeShift() public view returns (uint256 y) {
        y = _shl(255);
    }

    function _nest(uint256 i) internal view returns (uint256) {
        require(g[h[i + 1]] > 0, "z");
        return g[h[i + 1]];
    }

    function calleeNested() public view returns (uint256 y) {
        y = _nest(0);
    }
}
