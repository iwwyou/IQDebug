// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Blocks {
    uint256 public s;

    function doubleIt(uint256 v) internal pure returns (uint256) {
        return v * 2;
    }

    function f(uint256 a) public {
        {
            uint256 x = a + 1;
            s = x;
        }
        {
            uint256 x = doubleIt(s);
            s = x;
        }
    }
}
