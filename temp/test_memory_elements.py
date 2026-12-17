"""(2026-12-17, KNOWN_ISSUES I59) memory 배열의 복합 원소 = 늘 참조 — 두 겹 struct 배열의 합류, 길이 0 배열, 길이를 모르는 배열의 원소와 별칭.
기대값은 forge 로 쟀다(`--forge <폴더>` 로 다시 만든다). 문장마다 memory 객체의 복합 칸에 참조가 아닌 값이 없는지도 본다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_memory_elements.py"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get('IQDEBUG_ROOT') or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface E {
    struct S {
        uint256 n;
    }
    function three() external view returns (uint256[] memory, address[] memory, uint256[] memory);
    function pair() external view returns (S memory, S memory);
}
contract C {
    struct P {
        uint256 n;
    }
    struct O {
        P[] items;
        uint256 k;
    }
    struct A {
        O o;
        uint256 w;
    }
    uint256 x;
    mapping(uint256 => uint256) m;
    O so;
    E ext;
    function mkO(uint256 len) internal pure returns (O memory o) {
        o.items = new P[](len);
        o.items[0] = P(len * 7);
        o.k = len;
    }
    function mkA(O memory o) internal pure returns (A memory a) {
        a = A(o, 1);
    }
    function mkN(O memory o) internal pure returns (A memory a) {
        a = A({w: 1, o: o});
    }
    function mkS() internal view returns (A memory a) {
        a = A(so, 1);
    }
    function put(P[] memory q, uint256 j, uint256 v) internal pure {
        q[j].n = v;
    }
    function twoNew() internal pure returns (P memory, P memory) {
        return (P(1), P(2));
    }
    function twoArr() internal pure returns (uint256[] memory a, uint256[] memory b) {
        a = new uint256[](2);
        b = new uint256[](2);
    }
    function fwd() internal view returns (uint256[] memory, address[] memory, uint256[] memory) {
        return ext.three();
    }
    function f(P[] memory ps, A[] memory as_, uint256 i) public {
"""
def loop(e):
    return ["A[] memory r = new A[](2);", "for (uint256 j = 0; j < 2; ++j) {", "    r[j] = %s;" % e, "}", "x = r[1].o.items[0].n * 100 + r[0].o.items[0].n;"]
# (이름, 문장, 정확해야 하나). 입력은 모두 모름 — ps·as_ 의 길이는 실제로 2, 원소의 n 은 3·4
S = [("반복, 호출", loop("mkA(mkO(j + 1))"), False), ("반복, 이름 붙인 생성자", loop("mkN(mkO(j + 1))"), False),
     ("반복, 생성자에 호출 인자", loop("A(mkO(j + 1), 1)"), False),
     ("반복, 호출 없음", ["A[] memory r = new A[](2);", "for (uint256 j = 0; j < 2; ++j) {", "    P[] memory t = new P[](j + 1);", "    t[0] = P(j + 5);", "    r[j] = A(O(t, j), 1);", "}", "x = r[1].o.items[0].n * 100 + r[0].o.items[0].n;"], False),
     ("반복, storage 에서 복사", ["so.items.push(P(3));"] + loop("mkS()"), False),
     ("갈래, 호출 없음", ["A memory a;", "if (m[1] > 0) {", "    a = A(O(new P[](1), 1), 1);", "    a.o.items[0] = P(4);", "} else {", "    a.w = 9;", "}", "x = a.o.items.length * 10 + a.w;"], False),
     ("갈래, 호출", ["A memory a;", "if (m[1] > 0) {", "    a = mkA(mkO(1));", "} else {", "    a = mkA(mkO(2));", "}", "x = a.o.items[0].n;"], False),
     ("갈래, 길이 0 과 길이를 모름", ["O memory o;", "if (m[1] > 0) {", "    o.items = ps;", "}", "x = o.items.length;"], False),
     ("갈래, 새 배열과 길이를 모름", ["P[] memory q = new P[](1);", "if (i > 0) {", "    q = ps;", "}", "x = q[0].n;"], False),
     ("정해진 칸의 쓰기", ["ps[0].n = 5;", "x = ps[0].n;"], True), ("정해진 두 칸", ["ps[0].n = 5;", "ps[1].n = 6;", "x = ps[0].n * 10 + ps[1].n;"], True),
     ("정해진 칸의 별칭", ["P memory p = ps[0];", "p.n = 9;", "x = ps[0].n;"], True), ("쓴 뒤 별칭으로 덮기", ["ps[0].n = 5;", "P memory p = ps[0];", "p.n = 9;", "x = ps[0].n;"], True),
     ("안쪽 배열의 정해진 칸", ["as_[0].o.items[0].n = 5;", "x = as_[0].o.items[0].n;"], True), ("안쪽 배열의 다른 칸", ["as_[0].o.items[0].n = 5;", "as_[1].o.items[0].n = 6;", "x = as_[0].o.items[0].n;"], True),
     ("모르는 칸의 별칭으로 쓰기", ["P memory p = ps[i];", "ps[0].n = 1;", "p.n = 9;", "x = ps[0].n;"], False), ("모르는 칸의 별칭, 먼저 읽음", ["P memory p = ps[i];", "uint256 y = ps[0].n;", "p.n = 9;", "x = ps[0].n;"], False),
     ("모르는 칸에 쓰기", ["ps[0].n = 1;", "ps[i].n = 9;", "x = ps[0].n;"], False), ("모르는 칸에 객체 넣기", ["ps[0].n = 1;", "ps[i] = P(9);", "x = ps[0].n;"], False),
     ("후보가 둘인 배열의 원소", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "P memory p = t[0];", "p.n = 9;", "x = ps[0].n;"], False),
     ("후보가 둘, 먼저 읽음", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "P memory p = t[0];", "uint256 y = ps[0].n;", "p.n = 9;", "x = ps[0].n;"], False),
     ("길이 0 과의 후보, 먼저 읽음", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "P memory p = t[0];", "uint256 y = ps[0].n;", "p.n = 9;", "x = ps[0].n;"], False),
     ("부른 함수가 씀", ["ps[0].n = 1;", "put(ps, i, 9);", "x = ps[0].n;"], False), ("부른 함수가 정해진 칸에 씀", ["put(ps, 0, 9);", "x = ps[0].n;"], True),
     ("갈래에서만 쓴 칸", ["if (i > 0) {", "    ps[0].n = 5;", "}", "x = ps[0].n;"], False), ("반복해서 더하기", ["ps[0].n = 0;", "for (uint256 j = 0; j < 3; ++j) {", "    ps[0].n += 1;", "}", "x = ps[0].n;"], False),
     ("정적 배열의 원소", ["P[2] memory q;", "q[0].n = 5;", "q[1].n = 6;", "x = q[0].n * 10 + q[1].n;"], True),
     # 없는 원소(길이 0·길이 밖) — i = 1 에서 되돌리는 꼴은 x = 7 만 남는다
     ("길이 밖에 쓰기", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    q[5].n = 1;", "    x = 1;", "}"], True),
     ("길이 밖의 원소를 묶기", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    P memory p = q[5];", "    p.n = 1;", "    x = 1;", "}"], True),
     ("길이 0 에 쓰기", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    t[0].n = 1;", "    x = 1;", "}"], True),
     ("길이 0 의 원소를 묶기", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    P memory p = t[0];", "    p.n = 1;", "    x = 1;", "}"], True),
     ("길이 0 을 읽기", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    uint256 y = t[0].n;", "    x = 1;", "}"], True),
     ("길이 밖의 안쪽에 쓰기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    r[3].o.items[0].n = 1;", "    x = 1;", "}"], True),
     ("길이 밖의 안쪽을 묶기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    P memory p = r[3].o.items[0];", "    p.n = 1;", "    x = 1;", "}"], True),
     ("안쪽 길이 0 에 쓰기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    r[0].o.items[0].n = 1;", "    x = 1;", "}"], True),
     ("안쪽 길이 0 을 묶기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    P memory p = r[0].o.items[0];", "    p.n = 1;", "    x = 1;", "}"], True),
     ("조건이 길이 0 을 읽음", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    if (t[0].n > 3) {", "        x = 2;", "    }", "    x = 1;", "}"], True),
     ("조건이 길이 밖을 읽음", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    if (q[5].n > 3) {", "        x = 2;", "    }", "    x = 1;", "}"], True),
     ("부른 함수가 길이 0 에 쓰기", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    put(t, 0, 9);", "    x = 1;", "}"], True),
     ("길이 0, 정해지지 않은 index", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    t[i].n = 1;", "    x = 1;", "}"], True),
     ("두 갈래 모두 되돌림", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    if (m[1] > 0) {", "        t = new P[](1);", "        t[3].n = 1;", "    } else {", "        t[0].n = 1;", "    }", "    x = 1;", "}"], True),
     ("배열의 배열, 길이 밖", ["x = 7;", "if (i > 0) {", "    uint256[][] memory g = new uint256[][](1);", "    g[3][0] = 1;", "    x = 1;", "}"], True),
     ("배열의 배열, 길이 0", ["x = 7;", "if (i > 0) {", "    uint256[][] memory g;", "    g[0][0] = 1;", "    x = 1;", "}"], True),
     ("정적 배열, 길이 밖", ["x = 7;", "if (i > 0) {", "    P[2] memory z;", "    uint256 k = i + 4;", "    z[k].n = 1;", "    x = 1;", "}"], True),
     ("길이 0 과의 후보에 쓰기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "t[0].n = 9;", "x = ps[0].n;"], False),
     ("길이 0 과의 후보를 읽기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "x = t[0].n;"], False),
     ("길이 0 과의 후보, 묶어서 쓰기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "P memory p = t[0];", "p.n = 9;", "x = ps[0].n;"], False),
     ("길이 0 과의 후보, 부른 함수가 쓰기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "put(t, 0, 9);", "x = ps[0].n;"], False),
     ("길이 0 과의 후보, 조건", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "x = 5;", "if (t[0].n > 3) {", "    x = 2;", "}"], False),
     ("길이 0 과의 후보, 정해지지 않은 index", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "t[i].n = 9;", "x = ps[0].n * 10 + ps[1].n;"], False),
     ("길이 0 과의 후보, 안쪽", ["A memory a;", "if (i < 2) {", "    a = as_[0];", "}", "a.o.items[0].n = 4;", "x = as_[0].o.items[0].n;"], False),
     ("길이 0 과의 후보, 배열의 배열", ["uint256[][] memory g;", "if (i < 2) {", "    g = new uint256[][](1);", "    g[0] = new uint256[](1);", "}", "uint256[] memory h = g[0];", "h[0] = 9;", "x = g[0][0];"], False),
     ("길이 0 과의 후보, storage 로 복사", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "so.items.push(t[0]);", "x = so.items[0].n;"], False),
     ("조건식, 길이 0 의 원소", ["P[] memory t;", "P[] memory q = new P[](2);", "q[0].n = 5;", "P memory p = m[1] > 0 ? t[0] : q[0];", "x = p.n;"], False),
     ("길이 밖에 객체 넣기", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    q[5] = P(1);", "    x = 1;", "}"], True),
     ("길이 0 에 객체 넣기", ["x = 7;", "if (i > 0) {", "    P[] memory t;", "    t[0] = P(1);", "    x = 1;", "}"], True),
     ("길이 밖의 안쪽 struct 를 묶기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    O memory o = r[3].o;", "    o.k = 1;", "    x = 1;", "}"], True),
     ("길이 밖의 안쪽 배열을 묶기", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    P[] memory z = r[3].o.items;", "    z[0].n = 1;", "    x = 1;", "}"], True),
     ("길이 밖의 안쪽 길이", ["x = 7;", "if (i > 0) {", "    A[] memory r = new A[](1);", "    uint256 y = r[3].o.items.length;", "    x = 1;", "}"], False),
     ("길이 밖의 원소를 지우기", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    delete q[5];", "    x = 1;", "}"], False),
     ("길이 밖의 원소를 더하기", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    q[5].n += 1;", "    x = 1;", "}"], True),
     ("길이 밖의 원소를 저장소로", ["x = 7;", "if (i > 0) {", "    P[] memory q = new P[](2);", "    so.items.push(q[5]);", "    x = 1;", "}"], False),
     ("두 겹 후보, 안쪽 배열을 묶기", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "P[] memory z = t[0].o.items;", "z[0].n = 9;", "x = as_[0].o.items[0].n;"], False),
     ("두 겹 후보, 안쪽 struct 를 묶기", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "O memory o = t[0].o;", "o.k = 9;", "x = as_[0].o.k;"], False),
     ("두 겹 후보, 안쪽에 쓰기", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "t[0].o.items[0].n = 4;", "x = as_[0].o.items[0].n;"], False),
     ("두 겹 후보, 안쪽 길이", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "x = t[0].o.items.length;"], False),
     ("두 겹 후보, 안쪽을 새로 묶기", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "t[0].o.items = new P[](3);", "x = as_[0].o.items.length;"], False),
     ("두 겹 후보, 안쪽 struct 를 새로", ["A[] memory t;", "if (i < 2) {", "    t = as_;", "}", "t[0].o = O(new P[](3), 2);", "x = as_[0].o.items.length * 10 + as_[0].o.k;"], False),
     ("후보가 둘, 원소에 객체 넣기", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "t[0] = P(9);", "x = ps[0].n;"], False),
     ("후보가 둘, 멤버에 객체 넣기", ["A[] memory r = new A[](1);", "A[] memory t = r;", "if (i > 0) {", "    t = as_;", "}", "t[0].o = O(new P[](3), 2);", "x = as_[0].o.k;"], False),
     ("후보가 둘, 멤버의 배열을 새로", ["A[] memory r = new A[](1);", "A memory a = r[0];", "if (i > 0) {", "    a = as_[0];", "}", "a.o.items = new P[](3);", "x = as_[0].o.items.length;"], False),
     ("후보가 둘, 튜플", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "(t[0], x) = (P(9), 1);", "x = ps[0].n;"], False),
     ("후보가 둘, 다른 별칭 넣기", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "P memory w = P(6);", "t[0] = w;", "w.n = 8;", "x = ps[0].n;"], False),
     ("원소 지우기", ["P memory p = ps[0];", "p.n = 5;", "delete ps[0];", "x = ps[0].n * 10 + p.n;"], True),
     ("멤버 배열 지우기", ["delete as_[0].o.items;", "x = as_[0].o.items.length;"], True),
     ("멤버 struct 지우기", ["delete as_[0].o;", "x = as_[0].o.k * 10 + as_[0].o.items.length;"], True),
     ("후보가 둘, 원소 지우기", ["P[] memory q = new P[](2);", "P[] memory t = q;", "if (i > 0) {", "    t = ps;", "}", "delete t[0];", "x = ps[0].n;"], False),
     ("정해지지 않은 원소 지우기", ["delete ps[i];", "x = ps[0].n;"], False),
     ("지운 원소에 쓰기", ["delete ps[0];", "ps[0].n += 4;", "x = ps[0].n;"], True),
     ("길이 0 과의 후보에 객체 넣기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "t[0] = P(9);", "x = ps[0].n;"], True),
     ("길이 0 과의 후보의 원소 지우기", ["P[] memory t;", "if (i < 2) {", "    t = ps;", "}", "delete t[0];", "x = ps[0].n;"], True),
     ("길이가 다른 후보에 객체 넣기", ["P[] memory q = new P[](1);", "P[] memory t = q;", "if (i < 2) {", "    t = new P[](3);", "}", "t[2] = P(9);", "x = t[2].n;"], False),
     ("길이 0 과의 후보, 되돌리는 갈래", ["x = 7;", "P[] memory t;", "if (i == 0) {", "    t = ps;", "}", "t[0] = P(9);", "x = ps[0].n;"], True),
     ("외부 호출이 배열 셋을 돌려줌", ["(uint256[] memory a, address[] memory b, uint256[] memory c) = ext.three();", "a[0] = 5;", "c[0] = 6;", "x = a[0] * 10 + c[0];"], True),
     ("외부 호출의 배열을 있던 변수에", ["uint256[] memory a;", "uint256[] memory c;", "(a, , c) = ext.three();", "a[0] = 5;", "c[0] = 6;", "x = a[0];"], True),
     ("외부 호출의 배열, 반복", ["for (uint256 j = 0; j < 2; ++j) {", "    (uint256[] memory a, address[] memory b, ) = ext.three();", "    a[0] = j;", "    x += a[0] + b.length;", "}"], False),
     ("외부 호출의 배열을 객체에 넣기", ["uint256[][] memory g = new uint256[][](2);", "(uint256[] memory a, address[] memory b, uint256[] memory c) = ext.three();", "g[0] = a;", "g[1] = c;", "g[1][0] = 8;", "x = g[0][0] * 10 + b.length;"], False),
     ("외부 호출이 같은 struct 둘을 돌려줌", ["(E.S memory a, E.S memory b) = ext.pair();", "a.n = 5;", "b.n = 6;", "x = a.n * 10 + b.n;"], True),
     ("내부 호출이 생성자 둘을 돌려줌", ["(P memory a, P memory b) = twoNew();", "a.n = 5;", "x = a.n * 10 + b.n;"], True),
     ("내부 호출이 새 배열 둘을 돌려줌", ["(uint256[] memory a, uint256[] memory b) = twoArr();", "a[0] = 5;", "x = a[0] * 10 + b[0];"], True),
     ("외부 호출을 넘겨 돌려줌", ["(uint256[] memory a, address[] memory b, uint256[] memory c) = fwd();", "a[0] = 5;", "c[0] = 6;", "x = a[0] * 10 + c[0];"], True),
     ("생성자 둘의 튜플", ["P memory a;", "P memory b;", "(a, b) = (P(1), P(2));", "a.n = 5;", "x = a.n * 10 + b.n;"], True),
     ("decode 가 같은 struct 둘을 돌려줌", ["(P memory a, P memory b) = abi.decode(abi.encode(P(1), P(2)), (P, P));", "a.n = 5;", "b.n = 6;", "x = a.n * 10 + b.n;"], True),
     ("try 가 배열 둘을 받음", ["try ext.three() returns (uint256[] memory a, address[] memory b, uint256[] memory c) {", "    a[0] = 5;", "    c[0] = 6;", "    x = a[0] * 10 + c[0] + b.length;", "} catch {", "    x = 1;", "}"], False)]
WANT = [[1407, 1407], [1407, 1407], [1407, 1407], [605, 605], [303, 303], [9, 9], [14, 14], [0, 0], [0, 3], [5, 5], [56, 56], [9, 9], [9, 9], [5, 5], [5, 5], [9, 1], [9, 3], [9, 1], [9, 1], [3, 9], [3, 9], [9, 9], [9, 1], [9, 9], [3, 5], [3, 3], [56, 56], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [9, 9], [3, 3], [9, 9], [9, 9], [5, 5], [94, 39], [4, 4], [9, 9], [3, 3], [5, 5], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [7, None], [9, 9], [9, 9], [4, 4], [1, 1], [3, 3], [32, 32], [3, 9], [0, 2], [1, 3], [3, 9], [3, 8], [5, 5], [0, 0], [0, 0], [3, 0], [0, 3], [4, 4], [9, 9], [0, 0], [9, 9], [9, None], [56, 56], [5, 5], [3, 3], [11, 11], [56, 56], [52, 52], [50, 50], [56, 56], [52, 52], [56, 56], [57, 57]]      # forge — [i=0, i=1], None = 되돌린다


def source(body, name="C", test=False):
    s = H.replace("contract C {", "contract %s {" % name) + "".join("        %s\n" % l for l in body) + "    }\n"
    if test:
        s += "    event V(uint256 v);\n    function go(uint256 i) internal {\n        ext = new EI();\n        P[] memory ps = new P[](2);\n        A[] memory as_ = new A[](2);\n        for (uint256 j = 0; j < 2; ++j) {\n            ps[j] = P(3 + j);\n            as_[j].o.items = new P[](1);\n        }\n" \
             "        f(ps, as_, i);\n        emit V(x);\n    }\n    function test_0() public {\n        go(0);\n    }\n    function test_1() public {\n        go(1);\n    }\n"
        s += "}\ncontract EI is E {\n    function three() external pure returns (uint256[] memory a, address[] memory b, uint256[] memory c) {\n        a = new uint256[](2);\n        b = new address[](1);\n        c = new uint256[](3);\n        a[0] = 1;\n        c[0] = 2;\n    }\n    function pair() external pure returns (S memory, S memory) {\n        return (S(1), S(2));\n    }\n"
    return s + "}\n"


def forge(d):
    t = pathlib.Path(d) / "test"
    t.mkdir(parents=True, exist_ok=True)
    for k, c in enumerate(S):
        (t / ("E%d.t.sol" % k)).write_text(source(c[1], "E%d" % k, True), encoding="utf-8")


def read_forge(p):
    got = {}
    for b in re.split(r"\nRan \d+ tests? for ", pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))[1:]:
        k = int(re.search(r":E(\d+)", b)[1])
        for one in re.split(r"\n(?=\[(?:PASS|FAIL))", b.split("\nSuite result")[0])[1:]:
            v = re.search(r"emit V\(v: (\d+)", one)
            got.setdefault(k, {})[int(re.search(r"\] test_(\d)\(\)", one)[1])] = int(v[1]) if one.startswith("[PASS") else None      # None = 되돌린다
    return [[got[k][0], got[k][1]] for k in range(len(S))]


def inline_cells(env):
    from Domain.Variable import ArrayVariable, StructVariable
    from Interpreter.Semantics.Storage import Storage
    for k, o in env.items():
        if str(k).startswith(Storage.HEAP) and isinstance(o, (StructVariable, ArrayVariable)):
            cells = list(o.members.items()) if isinstance(o, StructVariable) else [*o.elements.items(), *o.sym_cells.items(), ("*", o.summary)]
            for c, v in cells:
                if isinstance(v, (StructVariable, ArrayVariable)):
                    yield "%s 칸 %s = %s" % (str(k).replace("\x1e", "~"), c, type(v).__name__)


def run(body):
    """(x, 인라인 칸) — 문장을 하나 끝낼 때마다 환경을 본다(도달하지 않는 환경은 빼고)."""
    import engine_api
    from Dependencies.main import slice_solidity
    from Interpreter.Engine import Engine
    bad, old = [], Engine.update_statement_with_variables

    def watch(self, stmt, variables, *a, **k):
        out = old(self, stmt, variables, *a, **k)
        env = out if isinstance(out, dict) else variables
        if not bad and not self._is_bottom_env(env):
            bad.extend("%s 뒤: %s" % (getattr(stmt, "src_line", "?"), b) for b in list(inline_cells(env))[:1])
        return out
    Engine.update_statement_with_variables = watch
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(source(body)), contract="C", func="f")
            ev = s.evaluate({}, contract="C", func="f")
        return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state, bad
    finally:
        Engine.update_statement_with_variables = old


def main():
    fails = 0
    for (nm, body, exact), want in zip(S, WANT):
        try:
            st, bad = run(body)
            got = st.get("x")
            m = re.fullmatch(r"\[(\d+),(\d+)\]", str(got))
            ok = bool(m) and all(w is None or int(m[1]) <= w <= int(m[2]) for w in want) and (not exact or (m[1] == m[2])) and not bad
        except Exception as e:                          # noqa: BLE001 — 멈춘 꼴은 실패로 센다
            got, bad, ok = "%s: %s" % (type(e).__name__, str(e)[:160]), [], False
        fails += not ok
        print("%s %s: 엔진 %s, 실제 %s%s" % ("PASS" if ok else "FAIL", nm, got, want, " 인라인 " + bad[0] if bad else ""))
    print("ALL PASSED %d" % len(S) if not fails and len(S) == len(WANT) else "FAILED %d / %d (기대값 %d)" % (fails, len(S), len(WANT)))
    return 1 if fails or len(S) != len(WANT) else 0


if __name__ == "__main__":
    if "--forge" in sys.argv:
        forge(sys.argv[sys.argv.index("--forge") + 1])
    elif "--read" in sys.argv:
        print(read_forge(sys.argv[sys.argv.index("--read") + 1]))
    else:
        sys.exit(main())
