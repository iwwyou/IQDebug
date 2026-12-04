pragma solidity ^0.8.0;
library M {
    struct Data {
        uint128 a;
    }
    function take(mapping(uint256 => Data) storage ms, uint256 k, uint128 x) internal returns (uint128) {
        Data storage m = ms[k];
        m.a -= x;
        return m.a;
    }
}
contract StateRoot {
    using M for mapping(uint256 => M.Data);
    mapping(uint256 => M.Data) ms;
    uint256[] arr;
    function setA(uint256 k, uint128 v) external {
        ms[k].a = v;
    }
    function s1(uint256 k, uint128 x) external returns (uint128 r, uint128 q) {
        r = ms.take(k, x);
        q = ms[k].a;
    }
    function s3() external returns (uint256 r, uint256 q) {
        uint256[] storage p = arr;
        uint256 arr = 9;
        p.push(arr);
        r = p.length;
        q = p[0];
    }
}
