// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;

// (2026-12-24, VERIFY_I §80·§81 (가)) 초기화식 없는 memory 선언·이름 있는 memory 반환·이름 없는 반환의 끝 도달 = 0 값 새 객체.
contract ZM {
    struct In {
        uint256 p;
        uint256 q;
    }
    struct S {
        uint256 a;
        uint256 b;
        In inn;
        uint256[] d;
        uint256[3] f;
    }
    mapping(uint256 => uint256) public g;

    function structMember() public view returns (uint256 y) {
        S memory s;
        y = g[s.b];
    }

    function nestedMember() public view returns (uint256 y) {
        S memory s;
        y = g[s.inn.q];
    }

    function dynLen() public view returns (uint256 y) {
        uint256[] memory d;
        y = g[d.length];
    }

    function memberDynLen() public view returns (uint256 y) {
        S memory s;
        y = g[s.d.length];
    }

    function staticElem() public view returns (uint256 y) {
        uint256[3] memory f;
        y = g[f[2]];
    }

    function memberStaticElem() public view returns (uint256 y) {
        S memory s;
        y = g[s.f[1]];
    }

    function bytesLen() public view returns (uint256 y) {
        bytes memory bb;
        y = g[bb.length];
    }

    function accumX(uint256 x) public view returns (uint256 y) {
        S memory s;
        s.a += x;
        y = g[s.a];
    }

    function _named() internal pure returns (S memory r) {
        r.a = 5;
    }

    function namedRetCallee() public view returns (uint256 y) {
        S memory t = _named();
        y = g[t.b] + g[t.a];
    }

    function _unnamed() internal pure returns (S memory) {
    }

    function unnamedRetCallee() public view returns (uint256 y) {
        y = g[_unnamed().inn.p];
    }

    function namedRetTarget() public view returns (S memory r, uint256 y) {
        y = g[r.b];
    }

    function bytesNamed() public view returns (bytes memory r, uint256 y) {
        y = g[r.length];
    }

    function aliasWrite() public view returns (uint256 y) {
        S memory s;
        S memory t = s;
        t.a = 7;
        y = g[s.a];
    }
}
