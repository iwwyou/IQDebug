// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract DoW {
    mapping(address => uint256) public acc;
    uint256 public s;
    uint256 public i;

    function d1() public {
        uint256 k = 0;
        uint256 t = 0;
        do {
            t += k;
            k++;
        } while (k < 3);
        s = t;
        i = k;
    }

    function d2(uint256 n) public {
        do {
            n++;
        } while (n < 5);
        s = n;
    }

    function d3() public {
        uint256 k = 0;
        uint256 t = 0;
        do {
            uint256 x = k * 2;
            t += x;
            k++;
        } while (k < 3);
        s = t;
    }

    function d4(address a) public {
        uint256 k = 0;
        uint256 t = 0;
        do {
            uint256 acc = k;
            t += acc;
            k++;
        } while (k < 2);
        acc[a] = acc[a] + 1;
        s = t;
    }

    function d5() public {
        uint256 k = 0;
        uint256 t = 0;
        do {
            k++;
            if (k == 2) {
                continue;
            }
            if (k == 4) {
                break;
            }
            t += k;
        } while (k < 10);
        s = t;
        i = k;
    }

    function d6() public {
        uint256 t = 0;
        for (uint256 a = 0; a < 2; a++) {
            uint256 b = 0;
            do {
                t += a + b;
                b++;
            } while (b < 2);
        }
        s = t;
    }
}
