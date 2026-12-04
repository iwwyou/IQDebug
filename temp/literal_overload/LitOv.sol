// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract E {
    uint constant expScale = 1e18;

    struct Exp {
        uint mantissa;
    }

    function mul_(Exp memory a, uint b) pure internal returns (Exp memory) {
        return Exp({mantissa: a.mantissa * b});
    }

    function mul_(uint a, uint b) pure internal returns (uint) {
        return a * b;
    }

    function div_(Exp memory a, uint b) pure internal returns (Exp memory) {
        return Exp({mantissa: a.mantissa / b});
    }

    function div_(uint a, Exp memory b) pure internal returns (uint) {
        return a * expScale / b.mantissa;
    }

    function div_(uint a, uint b) pure internal returns (uint) {
        return a / b;
    }

    function w(uint8 x) pure internal returns (uint) {
        return uint(x) + 100;
    }

    function w(address x) pure internal returns (uint) {
        x;
        return 200;
    }

    function w3(bytes4 x) pure internal returns (uint) {
        x;
        return 300;
    }

    function w3(bool x) pure internal returns (uint) {
        x;
        return 301;
    }

    function w4(bool x) pure internal returns (uint) {
        return x ? 400 : 401;
    }

    function w4(uint256 x) pure internal returns (uint) {
        return x + 500;
    }
}

contract LitOv is E {
    uint256 public out;

    function g1(uint256 r) public {
        out = div_(mul_(r, expScale), 100);
    }

    function g2(uint256 r) public {
        uint256 m = mul_(r, expScale);
        out = div_(m, 100);
    }

    function g3(uint256 r) public {
        out = div_(mul_(r, 3), r);
    }

    function h1() public {
        out = w(7);
    }

    function h3() public {
        out = w3(0x12345678);
    }

    function h4() public {
        out = w4(true);
    }

    function h5() public {
        out = w4(10 ** 3);
    }
}
