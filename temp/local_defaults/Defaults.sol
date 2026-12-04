// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Defaults {
    bytes32 public out;
    bytes4 public sel;
    uint256 public n;
    string public str;

    function g(uint256 k) public {
        bytes32 node;
        bytes4 s;
        uint256 c;
        if (k > 0) {
            node = sha256(abi.encodePacked(node));
        }
        out = node;
        sel = s;
        n = c;
    }

    function r() public returns (bytes32 x, bytes4 y) {
        out = x;
        sel = y;
    }

    function t() public {
        string memory e;
        str = e;
    }

    function h() public {
        out = inner();
    }

    function inner() internal pure returns (bytes32 z) {
        return z;
    }
}
