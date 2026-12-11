// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    mapping(address => uint256) _balances;
    mapping(uint256 => address) _owners;
    function balanceOf(address owner) public view virtual returns (uint256) {
        require(owner != address(0));
        return _balances[owner];
    }
    function ownerOf(uint256 tokenId) public view virtual returns (address) {
        address owner = _owners[tokenId];
        require(owner != address(0));
        return owner;
    }
    function _before(address from, address to) internal virtual {
        if (from != address(0)) {
            uint256 last = X.balanceOf(from) - 1;
        }
        if (to != address(0)) {
            uint256 n = X.balanceOf(to);
        }
    }
    function _burn(uint256 tokenId) internal virtual {
        address owner = X.ownerOf(tokenId);
        _before(owner, address(0));
        _balances[owner] -= 1;
        delete _owners[tokenId];
    }
    function burn(uint256 tokenId) public {
        _burn(tokenId);
    }
}
