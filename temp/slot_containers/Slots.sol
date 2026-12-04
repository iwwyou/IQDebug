// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

library Roles {
    struct Role {
        mapping(address => bool) bearer;
    }

    function has(Role storage role, address a) internal view returns (bool) {
        return role.bearer[a];
    }
}

contract Slots {
    using Roles for Roles.Role;

    struct Cfg {
        uint256 key;
        uint256 amount;
    }

    struct Acct {
        uint256[] assets;
        uint256 bal;
    }

    mapping(uint8 => Roles.Role) roles;
    mapping(uint256 => Cfg) cfgs;
    mapping(uint256 => uint256) m;
    mapping(address => Acct) accts;
    mapping(address => uint256[]) lists;
    uint256 r;
    bool ok;

    function hasRole(address op, uint8 role) public {
        ok = roles[role].has(op);
    }

    function ptr(uint256 id) public {
        Cfg storage c = cfgs[id];
        r = m[c.key] + c.amount;
    }

    function ptr2(uint256 id) public {
        Cfg storage c = cfgs[id];
        c = cfgs[id + 1];
        r = c.amount;
    }

    function amountOf(Cfg storage p) internal view returns (uint256) {
        return p.amount;
    }

    function ptrArg(uint256 id) public {
        Cfg storage c = cfgs[id];
        r = amountOf(c);
    }

    function listLen(address a) public {
        r = lists[a].length + accts[a].assets.length;
    }
}
