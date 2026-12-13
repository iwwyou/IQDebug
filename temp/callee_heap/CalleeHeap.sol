// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract CalleeHeap {
    struct P {
        uint x;
        uint y;
    }
    struct Q {
        P inner;
        uint z;
    }
    struct R {
        uint[] arr;
        uint z;
    }
    mapping(uint => uint) public cnt;
    mapping(uint => mapping(uint => P)) public hist;

    function _cp(uint t) internal {
        P memory u;
        if (t != 0) {
            uint e = cnt[t] + 1;
            cnt[t] = e;
            u.x = block.timestamp;
            u.y = block.number;
            hist[t][e] = u;
        }
    }

    function twice(uint a, uint b) external {
        _cp(a);
        _cp(b);
    }

    function _mk(uint v) internal pure returns (P memory p) {
        p.x = v;
    }

    function useRet(uint a, uint b) external pure returns (uint ra, uint rb) {
        P memory p = _mk(a);
        P memory q = _mk(b);
        ra = p.x;
        rb = q.x;
    }

    function _fill(P memory p, uint v) internal pure {
        p.x = v;
    }

    function fillTwice(uint a, uint b) external pure returns (uint r) {
        P memory p;
        _fill(p, a);
        _fill(p, b);
        r = p.x;
    }

    function _setInner(Q memory q, uint v) internal pure {
        q.inner = P(v, v + 1);
    }

    function setInner(uint a) external pure returns (uint r, uint s) {
        Q memory q;
        _setInner(q, a);
        r = q.inner.x;
        s = q.inner.y;
    }

    function _setArr(R memory r, uint n) internal pure {
        r.arr = new uint[](n);
        r.arr[0] = 5;
    }

    function setArr(uint n) external pure returns (uint len, uint first) {
        R memory r;
        _setArr(r, n);
        len = r.arr.length;
        first = r.arr[0];
    }

    function addLoop(uint s) external pure returns (uint r) {
        r = s;
        for (uint i = 0; i < 5; i++) {
            r += 1;
            if (i == 2) {
                break;
            }
        }
    }

    function uadd(uint x) external pure returns (uint r) {
        unchecked {
            r = x + 1;
        }
    }

    function add8(uint8 x) external pure returns (uint8 r) {
        r = x + 1;
    }

    function ssub(int8 x) external pure returns (int8 r) {
        r = x - 1;
    }

    function mul8(uint8 x) external pure returns (uint8 r) {
        r = x * 2;
    }

    function sadd(int8 x) external pure returns (int8 r) {
        r = x + 100;
    }
}
