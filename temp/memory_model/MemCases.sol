pragma solidity ^0.8.0;
contract MemCases {
    struct S {
        uint256 v;
        uint256[] arr;
    }
    struct T {
        S s;
        uint256 w;
    }
    S st;
    function setz(uint256[] memory z) internal pure {
        z[0] = 7;
    }
    function idt(uint256[] memory z) internal pure returns (uint256[] memory) {
        return z;
    }
    function g17(S memory z) internal pure {
        z.arr[0] = 2;
    }
    function c1() external pure returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        uint256[] memory b = a;
        b[0] = 3;
        r = a[0];
    }
    function c2() external pure returns (uint256 r) {
        S memory s1 = S(1, new uint256[](0));
        S memory s2 = s1;
        s2.v = 5;
        r = s1.v;
    }
    function c3() external returns (uint256 r, uint256 q) {
        st.v = 4;
        S memory m = st;
        m.v = 9;
        r = st.v;
        q = m.v;
    }
    function c4() external pure returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        setz(a);
        r = a[0];
    }
    function c5() external pure returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        uint256[] memory b = idt(a);
        b[0] = 4;
        r = a[0];
    }
    function c6() external pure returns (uint256 r, uint256 q) {
        uint256[] memory a = new uint256[](2);
        uint256[] memory b = a;
        a = new uint256[](2);
        a[0] = 1;
        r = b[0];
        q = a[0];
    }
    function c7(uint256 x) external pure returns (uint256 r, uint256 q) {
        uint256[] memory a = new uint256[](2);
        uint256[] memory d = new uint256[](2);
        uint256[] memory b;
        if (x > 5) {
            b = a;
        } else {
            b = d;
        }
        b[0] = 9;
        r = a[0];
        q = d[0];
    }
    function c8() external pure returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        S memory s1 = S(1, a);
        s1.arr[0] = 5;
        r = a[0];
    }
    function c10() external pure returns (uint256 r) {
        S[] memory arr = new S[](2);
        S memory e = arr[0];
        e.v = 5;
        r = arr[0].v;
    }
    function c11() external pure returns (uint256 r) {
        S memory s1 = S(1, new uint256[](2));
        uint256[] memory c = s1.arr;
        c[0] = 7;
        r = s1.arr[0];
    }
    function c12() external pure returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        S memory s1;
        s1.arr = a;
        a[0] = 4;
        r = s1.arr[0];
    }
    function c13() external pure returns (uint256 r) {
        S[] memory arr = new S[](2);
        S memory s1 = S(3, new uint256[](0));
        arr[1] = s1;
        s1.v = 8;
        r = arr[1].v;
    }
    function c14(uint256 i) external pure returns (uint256 r, uint256 q) {
        S[] memory arr = new S[](2);
        S memory e = arr[i];
        e.v = 6;
        r = arr[0].v;
        q = arr[1].v;
    }
    function c15() external returns (uint256 r) {
        uint256[] memory a = new uint256[](2);
        a[0] = 6;
        S memory s1 = S(1, a);
        st = s1;
        a[0] = 9;
        r = st.arr[0];
    }
    function c16() external returns (uint256 r, uint256 q) {
        st.arr.push(3);
        S memory m = st;
        m.arr[0] = 5;
        r = st.arr[0];
        q = m.arr[0];
    }
    function c17() external pure returns (uint256 r) {
        S memory s1 = S(1, new uint256[](1));
        g17(s1);
        r = s1.arr[0];
    }
    function c18(uint256 j, uint256 x) external pure returns (uint256 r, uint256 q) {
        S[] memory arr = new S[](3);
        uint256[] memory c = new uint256[](1);
        c[0] = x;
        arr[j] = S(1, c);
        r = arr[j].arr[0];
        q = arr[j].v;
    }
    function c19() external pure returns (uint256 r, uint256 q) {
        S[] memory arr = new S[](2);
        arr[0].arr = new uint256[](1);
        arr[0].arr[0] = 4;
        r = arr[1].arr.length;
        q = arr[0].arr[0];
    }
    function c20() external pure returns (uint256 r) {
        T memory t;
        t.s.v = 3;
        S memory x = t.s;
        x.v = 9;
        r = t.s.v;
    }
    function c21() external pure returns (uint256 r, uint256 q) {
        T memory t;
        t.s.arr = new uint256[](2);
        uint256[] memory y = t.s.arr;
        y[1] = 8;
        r = t.s.arr[1];
        q = t.s.arr.length;
    }
    function c22(uint256 n) external pure returns (uint256 r) {
        S[] memory arr = new S[](2);
        for (uint256 k = 0; k < n; k++) {
            arr[k % 2].v += 1;
        }
        r = arr[0].v;
    }
    function c23() external pure returns (uint256 r, uint256 q) {
        S[] memory arr = new S[](2);
        arr[1].v = 7;
        S memory e = arr[1];
        arr[1] = S(2, new uint256[](0));
        r = e.v;
        q = arr[1].v;
    }
    function c24(uint256 n, uint256 i) external pure returns (uint256 r, uint256 q) {
        T[] memory ts = new T[](n);
        ts[i].s.v = 3;
        r = ts[0].s.v;
        q = ts[1].s.v;
    }
    function c25() external pure returns (uint256 r, uint256 q) {
        uint256[] memory first;
        uint256[] memory last;
        for (uint256 k = 0; k < 2; k++) {
            uint256[] memory a = new uint256[](1);
            a[0] = k + 1;
            if (k == 0) {
                first = a;
            }
            last = a;
        }
        r = first[0];
        q = last[0];
    }
    function c26(uint256 n) external pure returns (uint256 r, uint256 q) {
        S[] memory arr = new S[](n);
        arr[0].arr = new uint256[](1);
        arr[0].arr[0] = 4;
        r = arr[0].arr[0];
        q = arr[1].arr.length;
    }
}
