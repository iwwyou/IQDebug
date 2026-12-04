// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Scope {
    mapping(address => uint256) public acc;
    uint256 public speed;
    uint256 public total;
    uint256 public s;
    bool public flag;

    function f1(address a, uint256 d) public {
        if (d > 0) {
            uint256 acc = d * speed;
            speed = acc;
        }
        acc[a] = acc[a] + 1;
    }

    function f2(address a, uint256 d) public {
        if (d == 1) {
            uint256 acc = 5;
            s = acc;
        } else if (d == 2) {
            bool acc = true;
            flag = acc;
        } else {
            s = 1;
        }
        acc[a] = acc[a] + 1;
    }

    function f3(address a, uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            uint256 acc = i * 2;
            total = total + acc;
            if (acc > 4) {
                break;
            }
        }
        acc[a] = acc[a] + 1;
    }

    function f4(address a) public {
        for (uint256 i = 0; i < 2; i++) {
            for (uint256 j = 0; j < 2; j++) {
                uint256 acc = i + j;
                total = total + acc;
            }
        }
        acc[a] = acc[a] + 1;
    }

    function f5(address a) public {
        for (uint256 i = 0; i < 3; i++) {
            if (i % 2 == 0) {
                uint256 acc = i;
                total = total + acc;
            }
        }
        acc[a] = acc[a] + 1;
    }
}
