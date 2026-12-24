// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
// (2026-12-24, 검증 77 절 3 — LOG_impl I-218 이어서 116) 파일 수준 선언과 UDVT 의 칸 이름. 같은 글이 IQDebug_w23_aux/forge_fl/src/FL.sol 에 있다.
type P is uint128;
uint256 constant KC = 7;
library LG {
    function twice(P a) internal pure returns (P) {
        return P.wrap(P.unwrap(a) * 2);
    }
}
contract FL {
    type Q is uint128;
    uint256 constant KC2 = 7;
    mapping(uint256 => uint256) g;
    uint128 s;
    function udvtFile() public view returns (uint256 y) {
        P p = P.wrap(s);
        y = g[P.unwrap(p)];
    }
    function udvtContract() public view returns (uint256 y) {
        Q q = Q.wrap(s);
        y = g[Q.unwrap(q)];
    }
    function udvtLib() public view returns (uint256 y) {
        P p = P.wrap(s);
        y = g[P.unwrap(LG.twice(p))];
    }
    function fileConst() public view returns (uint256 y) {
        y = g[KC];
    }
    function contractConst() public view returns (uint256 y) {
        y = g[KC2];
    }
}
