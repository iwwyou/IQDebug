// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

contract Repro {
    struct Point {
        int128 bias;
        int128 slope;
        uint ts;
        uint blk;
    }
    mapping(uint => uint) public user_point_epoch;
    mapping(uint => mapping(uint => Point)) public user_point_history;
    uint public epoch;

    // A: 루프 없음 — 같은 내부 함수를 두 번(서로 다른 토큰)
    function twice(uint a, uint b) external {
        _cp(a);
        _cp(b);
    }

    function _cp(uint _tokenId) internal {
        Point memory u_new;
        if (_tokenId != 0) {
            uint user_epoch = user_point_epoch[_tokenId] + 1;
            user_point_epoch[_tokenId] = user_epoch;
            u_new.ts = block.timestamp;
            u_new.blk = block.number;
            user_point_history[_tokenId][user_epoch] = u_new;
        }
    }

    // B: 한 번만 — 대조
    function once(uint b) external {
        _cp(b);
    }

    // C: 루프 있는 내부 함수를 두 번 (ve 의 _checkpoint 루프 축소: 지연 d = 5)
    function loopTwice(uint a, uint b) external {
        _cpLoop(a);
        _cpLoop(b);
    }

    function _cpLoop(uint _tokenId) internal {
        Point memory u_new;
        uint _epoch = epoch;
        for (uint i = 0; i < 5; ++i) {
            _epoch += 1;
            if (i == 2) {
                break;
            }
        }
        epoch = _epoch;
        if (_tokenId != 0) {
            uint user_epoch = user_point_epoch[_tokenId] + 1;
            user_point_epoch[_tokenId] = user_epoch;
            u_new.ts = block.timestamp;
            u_new.blk = block.number;
            user_point_history[_tokenId][user_epoch] = u_new;
        }
    }
}
