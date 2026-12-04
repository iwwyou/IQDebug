// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

library L {
    struct Set {
        bytes32[] _values;
        mapping(bytes32 => uint256) _indexes;
    }

    struct Bytes32Set {
        Set _inner;
    }

    struct AddressSet {
        Set _inner;
    }

    function _contains(Set storage set, bytes32 value) private view returns (bool) {
        return set._indexes[value] != 0;
    }

    function contains(Bytes32Set storage set, bytes32 value) internal view returns (bool) {
        return _contains(set._inner, value);
    }

    function contains(AddressSet storage set, address value) internal view returns (bool) {
        return _contains(set._inner, bytes32(uint256(uint160(value))));
    }

    function kind(address x) internal pure returns (uint256) {
        x;
        return 1;
    }

    function kind(uint256 x) internal pure returns (uint256) {
        x;
        return 2;
    }
}

library M {
    function tag(uint256 x) internal pure returns (uint256) {
        x;
        return 10;
    }

    function tag(address x) internal pure returns (uint256) {
        x;
        return 20;
    }
}

contract LibOv {
    using L for L.AddressSet;
    using L for L.Bytes32Set;
    using M for *;

    L.AddressSet a;
    L.Bytes32Set b;
    bool public r1;
    bool public r2;
    uint256 public k;

    function f(address x) public {
        r1 = a.contains(x);
    }

    function g(bytes32 y) public {
        r2 = b.contains(y);
    }

    function h(address x) public {
        k = L.kind(x);
    }

    function h2(uint256 v) public {
        k = L.kind(v);
    }

    function t(address x) public {
        k = x.tag();
    }

    function t2(uint256 v) public {
        k = v.tag();
    }
}
