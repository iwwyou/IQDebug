// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
// (2026-12-24, (라) 넓힘 — 사용자 결정 "그렇게 하자", VERIFY_I §73·76) 내부 함수가 돌려준 memory 를 칸 도출이 따라간다.
// (가) 새 객체는 필드 값의 출처를 따라감 (나) 받은 파라미터를 돌려주면 인자의 별칭 (다) 모르면 ★, 여러 return 길은 모음.
// 같은 글이 IQDebug_w23_aux/forge_ra/src/RA.sol 에 있다(forge 실측 기대값 — test/RA.t.sol).
struct C {
    uint256 a;
    uint256 b;
}
struct Cache {
    address tok;
    uint256 x;
}
interface IO {
    function latest() external view returns (uint256);
    function poke() external returns (uint256);
}
contract K {
    function get() external view returns (uint256) {
        return 1;
    }
}
struct KC {
    K k;
}
enum E {
    A,
    B,
    C2
}
library L {
    function inc(uint256 v) internal pure returns (uint256) {
        return v + 1;
    }
}
contract RA {
    using L for uint256;
    struct S2 {
        address tok;
    }
    mapping(uint256 => uint256) g;
    uint256 sa;
    uint256 sb;
    mapping(uint256 => C) cs;
    address tokAddr;
    K kk;
    mapping(uint256 => S2) sm;
    enum E2 {
        A,
        B,
        C2
    }
    uint8 se;

    function _mkNamed() internal view returns (C memory c) {
        c.a = sa;
        c.b = 3;
    }
    function _mkLocal() internal view returns (C memory) {
        C memory c;
        c.a = sa;
        return c;
    }
    function _mkCtor() internal view returns (C memory) {
        return C(sa, 4);
    }
    function _copy(uint256 k) internal view returns (C memory) {
        return cs[k];
    }
    function _chain() internal view returns (C memory) {
        return _mkLocal();
    }
    function _id(C memory p) internal pure returns (C memory) {
        p.a = 9;
        return p;
    }
    function _el(C[] memory xs) internal pure returns (C memory) {
        return xs[0];
    }
    function _two(bool f) internal view returns (C memory c) {
        if (f) {
            c.a = sa;
            return c;
        }
        c.a = sb;
    }
    function _pick(C memory p, bool f) internal pure returns (C memory) {
        if (f) {
            return p;
        }
        C memory n;
        n.a = 7;
        return n;
    }
    function _pair() internal view returns (C memory, uint256) {
        C memory c;
        c.a = sa;
        return (c, 1);
    }
    function idExt(C memory p) public pure returns (C memory) {
        p.a = 9;
        return p;
    }
    function _cacheOf() internal view returns (Cache memory) {
        Cache memory c;
        c.tok = tokAddr;
        return c;
    }
    function _cacheFrom(S2 storage r) internal view returns (Cache memory) {
        Cache memory c;
        c.tok = r.tok;
        return c;
    }
    function _kc() internal view returns (KC memory c) {
        c.k = kk;
    }

    function newLocal() public view returns (uint256 y) {
        C memory c = _mkLocal();
        y = g[c.a];
    }
    function newNamed() public view returns (uint256 y) {
        C memory c = _mkNamed();
        y = g[c.a] + g[c.b];
    }
    function newCtor() public view returns (uint256 y) {
        y = g[_mkCtor().b] + g[_mkCtor().a];
    }
    function newCopy(uint256 k) public view returns (uint256 y) {
        C memory c = _copy(k);
        y = g[c.b];
    }
    function newChain() public view returns (uint256 y) {
        C memory c = _chain();
        y = g[c.a];
    }
    function newTuple() public view returns (uint256 y) {
        (C memory c, uint256 n) = _pair();
        y = g[c.a] + n;
    }
    function newAssign() public view returns (uint256 y) {
        C memory c;
        c = _mkLocal();
        y = g[c.a];
    }
    function aliasRet(C memory q) public view returns (uint256 y, uint256 w) {
        C memory r = _id(q);
        r.b = 5;
        y = g[r.a];
        w = g[q.b];
    }
    function unknownRet(C[] memory xs) public view returns (uint256 y) {
        C memory r = _el(xs);
        y = g[r.a];
    }
    function twoPaths(bool f) public view returns (uint256 y) {
        C memory c = _two(f);
        y = g[c.a];
    }
    function pickPaths(C memory q, bool f) public view returns (uint256 y, uint256 w) {
        C memory r = _pick(q, f);
        r.b = 6;
        y = g[r.a];
        w = g[q.b];
    }
    function extCopy(C memory q) public view returns (uint256 y, uint256 w) {
        C memory r = this.idExt(q);
        r.b = 5;
        y = g[r.a];
        w = g[q.b];
    }
    function recvNew() public view returns (uint256 y) {
        Cache memory c = _cacheOf();
        y = IO(c.tok).latest();
    }
    function recvPtr(uint256 key) public view returns (uint256 y) {
        S2 storage r = sm[key];
        Cache memory c = _cacheFrom(r);
        y = IO(c.tok).latest();
    }
    function recvContract() public view returns (uint256 y) {
        KC memory c = _kc();
        y = c.k.get();
    }
    function recvNonView() public returns (uint256 y) {
        Cache memory c = _cacheOf();
        y = IO(c.tok).poke();
    }
    function usingFor() public view returns (uint256 y) {
        C memory c = _mkLocal();
        y = g[c.a.inc()];
    }
    function ctorLocal() public view returns (uint256 y) {
        C memory c = C(sa, 4);
        y = g[c.b] + g[c.a];
    }
    function enumFile() public view returns (uint256 y) {
        y = g[uint256(E(se))];
    }
    function enumContract() public view returns (uint256 y) {
        y = g[uint256(E2(se))];
    }
}
