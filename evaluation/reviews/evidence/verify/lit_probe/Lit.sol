// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Lit {
    uint256 constant C = 10**30 * 10**50 / 10**10;

    function f() public pure returns (uint256 r) {
        r = 10**30 * 10**50 / 10**10;
    }

    function g() public pure returns (uint256 r) {
        r = 1e40 * 1e40 / 1e20;
    }

    function h() public pure returns (uint256 r) {
        r = C;
    }

    function k() public pure returns (int256 r) {
        r = -1e60 * 1e30 / 1e20;
    }
}
