// SPDX-License-Identifier: MIT
pragma solidity 0.8.13;

// B-2026-12-13-142 하위 표지 단위 확인용 합성 계약(survey v3). 함수 이름 = <모양>_<표지>_<pos|neg>.
contract SubtagProbe {
    struct L { uint256 e; uint256 f; }
    struct V { uint256 a; uint256 e; }
    struct W { V v; }
    mapping(uint256 => L) lk;
    mapping(uint256 => uint256) sc;
    uint256 epoch;
    uint256[] arrS;
    uint256[] arrS2;
    bytes[] bs;

    // ---------------- A20 (M4) ----------------
    function _len3(uint256[] memory x) internal pure { require(x.length == 3); }
    function A20_mixed_pos() external view { uint256[] memory t = new uint256[](2); _len3(arrS); _len3(t); }
    function A20_mixed_neg(uint256[] memory p) external view { _len3(arrS); _len3(p); }
    function A20_elem_pos() external view { require(bs.length == 2); }
    function A20_elem_neg() external view { require(arrS.length == 2); }
    function A20_gt8_pos() external view { require(arrS.length >= 9); }
    function A20_gt8_neg() external view { require(arrS.length >= 8); }
    function A20_written_pos() external { arrS.push(1); require(arrS.length == 2); }
    function A20_written_neg() external { require(arrS.length == 2); arrS.push(1); }
    function A20_copy_pos(string memory s) external pure { bytes memory b = bytes(s); require(b.length == 0); }
    function A20_copycd_pos(string calldata s) external pure { bytes memory b = bytes(s); require(b.length == 0); }
    function A20_copy_neg(string memory s) external pure { bytes memory b = abi.encodePacked(s); require(b.length == 0); }

    // ---------------- A21 (M5) ----------------
    function A21_elem_pos() external view { require(bs.length == arrS.length); }
    function A21_elem_neg() external view { require(arrS2.length == arrS.length); }
    function _same(uint256[] memory x) internal view { require(x.length == arrS.length); }
    function A21_mixed_pos() external view { uint256[] memory t = new uint256[](2); _same(arrS2); _same(t); }
    function A21_mixed_neg(uint256[] memory p) external view { _same(arrS2); _same(p); }

    // ---------------- A28 (M2) ----------------
    function A28_res_pos(uint256 id) external view returns (uint256) { L memory l = lk[id]; return sc[l.e]; }
    function A28_res_neg(uint256 id) external view returns (uint256) { uint256 k = id * 2; L memory l = lk[k]; return sc[l.e]; }
    function A28_loop_pos() external view returns (uint256 s) { for (uint256 i; i < 3; i++) { L memory l = lk[i]; s += sc[l.e]; } }
    function A28_loop_neg(uint256 id) external view returns (uint256 s) { for (uint256 i; i < 3; i++) { L memory l = lk[id]; s += sc[l.e]; } }
    function A28_ctor_pos() external view returns (uint256) { V memory v = V(0, epoch); return sc[v.e]; }
    function A28_ctor_neg() external view returns (uint256) { V memory v = V(epoch, 5); return sc[v.e]; }
    function A28_ctornamed_pos() external view returns (uint256) { V memory v = V({e: epoch, a: 0}); return sc[v.e]; }
    function A28_ctordeep_neg() external view returns (uint256) { W memory w = W(V(0, epoch)); return sc[w.v.e]; }
    function A28_otherwrite_pos(uint256 id) external view returns (uint256) { L memory l = lk[id]; l.f = 7; return sc[l.e]; }
    function A28_samewrite_pos(uint256 id, uint256 id2) external view returns (uint256) { L memory l = lk[id]; l.e = id2; return sc[l.e]; }
    function A28_samewrite_neg(uint256 id) external view returns (uint256) { L memory l = lk[id]; uint256 k = id * 2; l.e = k; return sc[l.e]; }
    function A28_compound_neg(uint256 id) external view returns (uint256) { L memory l = lk[id]; l.e += 1; return sc[l.e]; }
    function A28_whole_neg(uint256 id) external view returns (uint256) { L memory l = lk[id]; l = lk[0]; return sc[l.e]; }
    function A28_after_pos(uint256 id) external view returns (uint256 r) { L memory l = lk[id]; r = sc[l.e]; l.e += 1; }
    function _m(uint256 p) internal view returns (uint256) { L memory l = lk[p]; return sc[l.e]; }
    function A28_mixed_pos(uint256 id) external view returns (uint256) { uint256 k = id * 2; return _m(id) + _m(k); }
    function A28_mixed_neg(uint256 id) external view returns (uint256) { return _m(id) + _m(epoch); }
    function _c7(uint256 p) internal view returns (uint256) { L memory l = lk[p]; return sc[l.e]; }
    function _c6(uint256 p) internal view returns (uint256) { return _c7(p) + _c7(p); }
    function _c5(uint256 p) internal view returns (uint256) { return _c6(p) + _c6(p); }
    function _c4(uint256 p) internal view returns (uint256) { return _c5(p) + _c5(p); }
    function _c3(uint256 p) internal view returns (uint256) { return _c4(p) + _c4(p); }
    function _c2(uint256 p) internal view returns (uint256) { return _c3(p) + _c3(p); }
    function _c1(uint256 p) internal view returns (uint256) { return _c2(p) + _c2(p); }
    function A28_cap_pos(uint256 id) external view returns (uint256) { return _c1(id) + _c1(id); }
    function _d7(uint256 p) internal view returns (uint256) { L memory l = lk[p]; return sc[l.e]; }
    function _d6(uint256 p) internal view returns (uint256) { return _d7(p); }
    function _d5(uint256 p) internal view returns (uint256) { return _d6(p); }
    function _d4(uint256 p) internal view returns (uint256) { return _d5(p); }
    function _d3(uint256 p) internal view returns (uint256) { return _d4(p); }
    function _d2(uint256 p) internal view returns (uint256) { return _d3(p); }
    function _d1(uint256 p) internal view returns (uint256) { return _d2(p); }
    function A28_cap_neg(uint256 id) external view returns (uint256) { return _d1(id); }
}
