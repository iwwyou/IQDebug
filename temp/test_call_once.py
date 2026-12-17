# -*- coding: utf-8 -*-
"""(2026-12-17, DECISIONS C-43·C-44, KNOWN_ISSUES I53–I56, 설계 evaluation/CALL_ORDER_DESIGN.md) 한 문장 안의 호출은 정해진 순서로 한 번 실행되고,
값을 쓸 칸은 그 뒤에 찾는다. 순서 표(Interpreter/Semantics/CallOnce.py)가 visitor 가 만드는 식·문장의 종류를 모두 다루는지도 본다.

기대값은 forge 실측(LOG_impl I-179)과 손으로 따라간 값. 끝의 x 로 본다. 정수 = 엔진 구간이 정확히 그 값, 글 = 그 구간과 정확히 같음, (a, b) = 그 값들을 담음.
  test_call_once.py --forge DIR    같은 본문을 실제 EVM 에서 돌리는 시험을 만든다(b0 = 거짓·참 둘 다)
  test_call_once.py --evm LOG      그 출력의 실제 값이 엔진 구간에 드는지까지 본다"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIB = """interface IExt {
    function ext(uint256 a, uint256 b) external pure returns (uint256);
}
library L {
    function plus(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 100 + b;
    }
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        require(b <= a);
        return a - b;
    }
    function put(uint256[] storage a, uint256 k, uint256 v) internal {
        a[k] = v;
    }
}
"""
HEAD = """contract %s {
    using L for uint256;
    using L for uint256[];
    struct N {
        uint256 n;
        uint256 k;
    }
    struct S {
        uint256[6] a;
        uint256[] l;
        mapping(uint256 => uint256) mem;
    }
    struct O {
        N a;
        uint256 k;
    }
    event E1(uint256 a, uint256 b, uint256 c);
    event E2(uint256 a, uint256 indexed b, uint256 c);
    event E3(uint256 indexed a, uint256 b, uint256 indexed c);
    uint256 x;
    uint256 t;
    uint256 log;
    S s;
    uint256[] top;
    uint256[6] fix;
    mapping(uint256 => uint256) m;
    mapping(uint256 => mapping(uint256 => uint256)) mm;
    mapping(address => mapping(address => uint256)) al;
    mapping(uint256 => S) ms;
    mapping(uint256 => N) sn;
    mapping(uint256 => uint256[]) ml;
    function e(uint256 k) internal returns (uint256) {
        log = log * 10 + k;
        return k;
    }
    function id(uint256 z) internal pure returns (uint256) {
        return z;
    }
    function g(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 100 + b;
    }
    function dec() internal returns (uint256) {
        t -= 1;
        return t;
    }
    function inc() internal returns (uint256) {
        t += 1;
        return t;
    }
    function who() internal view returns (address) {
        return msg.sender;
    }
    function mk(uint256 z) internal pure returns (N memory) {
        return N(z, 0);
    }
    function pair(uint256 z) internal pure returns (N memory, uint256) {
        return (N(z, 0), 2);
    }
    function viapair(uint256 z) internal pure returns (uint256) {
        (N memory p, uint256 y) = pair(z);
        return p.n * 10 + y;
    }
    function buf(uint256 z) internal pure returns (string memory) {
        bytes memory b = new bytes(2);
        b[0] = bytes1(uint8(z));
        return string(b);
    }
    function wr(bytes memory b) internal pure {
        b[0] = bytes1(uint8(65));
    }
    function decp(N memory p) internal pure returns (uint256) {
        p.n -= 1;
        return p.n;
    }
    function ptr(uint256 k) internal view returns (N storage) {
        return sn[k];
    }
    function bad() internal pure returns (uint256) {
        require(false);
        return 1;
    }
    function rec(uint256 k) internal returns (uint256) {
        if (k == 0) {
            return 0;
        }
        mm[1][id(k)] = k;
        return k;
    }
    function setn(uint256 i, uint256 v) internal {
        mm[1][id(i)] = v;
    }
    function arr1(uint256 z) internal pure returns (uint256[] memory) {
        uint256[] memory q = new uint256[](1);
        q[0] = z;
        return q;
    }
    function two(uint256[] memory a, uint256[] memory b) internal pure returns (uint256) {
        return a[0] * 100 + b[0];
    }
    function sum(uint256[6] storage a, uint256 b) internal view returns (uint256) {
        return a[0] * 100 + b;
    }
    function br(uint256 z) internal pure returns (uint256) {
        if (id(z) > 5) {
            return 1;
        }
        return 2;
    }
    function mkin(O memory q) internal pure returns (N memory) {
        N memory o = N(1, 0);
        q.a = o;
        return o;
    }
    function same(N memory p) internal pure returns (N memory) {
        return p;
    }
    function set(N memory p, uint256 v) internal pure {
        p.n = v;
    }
    function w1() internal returns (uint256) {
        sn[1].n = 9;
        return 4;
    }
    function cp(N memory p, uint256 b) internal pure returns (uint256) {
        return p.n * 100 + b;
    }
    function ref(N storage p, uint256 b) internal view returns (uint256) {
        return p.n * 100 + b;
    }
    function rp() internal returns (N memory, uint256) {
        return (sn[1], w1());
    }
    function txt(uint256 k) internal returns (string memory) {
        log = log * 10 + k;
        return "a";
    }
    function self(uint256 z) internal view returns (IExt) {
        return IExt(address(this));
    }
    function ext(uint256 a, uint256 b) external pure returns (uint256) {
        return a + b;
    }
    modifier ma(uint256 z) {
        e(5);
        _;
        e(6);
    }
    modifier mb(uint256 z) {
        e(7);
        _;
    }
    function modded() internal ma(e(1)) mb(e(2)) {
        e(4);
    }
"""
BIN = [("+", 10), ("-", 6), ("*", 16), ("/", 4), ("**", 64), ("<<", 32), (">>", 2), ("&", 0), ("|", 10), ("^", 10)]
C = [("순서 %s" % o, ["uint256 y = e(8) %s e(2);" % o, "x = log * 1000 + y;"], 28000 + v) for o, v in BIN]
C += [("순서 %s" % o, ["bool q = e(8) %s e(2);" % o, "x = q ? log : log + 1000;"], 28 if r else 1028) for o, r in (("<", 0), ("<=", 0), (">", 1), (">=", 1), ("==", 0), ("!=", 1))]
L = lambda name, body, v: (name, body + ["x = log;"], v)
C += [
    ("순서 %", ["uint256 y = e(8) % e(2);", "x = log * 1000 + y;"], (28000,)),
    L("순서 괄호", ["uint256 y = (e(1) + e(2)) * (e(3) + e(4));"], 4321), L("순서 이어진 +", ["uint256 y = e(1) + e(2) + e(3);"], 321),
    L("순서 &&", ["bool q = e(1) == 1 && e(2) == 2;"], 12), L("순서 ||", ["bool q = e(1) == 9 || e(2) == 2;"], 12), L("순서 && 단락", ["bool q = e(1) == 9 && e(2) == 2;"], 1),
    L("순서 삼항", ["uint256 y = e(1) == 1 ? e(2) : e(3);"], 12), L("순서 삼항 + 호출", ["uint256 y = (e(1) == 1 ? e(2) : e(3)) + e(4);"], 412),
    L("순서 인자", ["uint256 y = g(e(1), e(2));"], 12), L("순서 이름 붙인 인자", ["uint256 y = g({b: e(1), a: e(2)});"], 21),
    L("순서 값에 붙인 함수", ["uint256 y = e(1).plus(e(2));"], 21), L("순서 L.f", ["uint256 y = L.plus(e(1), e(2));"], 12),
    L("순서 생성자", ["N memory p = N(e(1), e(2));"], 12), L("순서 이름 붙인 생성자", ["N memory p = N({k: e(1), n: e(2)});"], 21),
    L("순서 배열 리터럴", ["uint256[3] memory q = [e(1), e(2), e(3)];"], 123), L("순서 튜플", ["uint256 y;", "uint256 z;", "(y, z) = (e(1), e(2));"], 12),
    L("순서 튜플 왼쪽", ["(mm[e(1)][0], mm[e(2)][0]) = (e(3), e(4));"], 3412), L("순서 대입", ["mm[e(1)][e(2)] = e(3);"], 312), L("순서 복합 대입", ["mm[e(1)][e(2)] += e(3);"], 312),
    L("순서 연쇄 대입", ["mm[e(1)][0] = mm[e(2)][0] = e(3);"], 321), L("순서 멤버 대입", ["sn[e(1)].n = e(2);"], 21), L("순서 배열 대입", ["fix[e(1)] = e(2);"], 21),
    L("순서 memory 대입", ["uint256[] memory q = new uint256[](5);", "q[e(1)] = e(2);"], 21), L("순서 memory 참조 칸", ["N[] memory q = new N[](5);", "q[e(1)] = N(e(2), e(3));"], 231),
    L("순서 포인터 반환", ["ptr(e(1)).n = e(2);"], 21), L("순서 읽기 index", ["uint256 y = mm[e(1)][e(2)];"], 12), L("순서 ++", ["mm[e(1)][e(2)]++;"], 12),
    L("순서 --", ["mm[1][2] = 5;", "--mm[e(1)][e(2)];"], 12), L("순서 delete", ["delete mm[e(1)][e(2)];"], 12), L("순서 push", ["ml[e(1)].push(e(2));"], 12),
    L("순서 push(식)", ["ml[e(1)].push(e(2) + e(3));"], 132), L("순서 emit", ["emit E1(e(1), e(2), e(3));"], 123), L("순서 emit indexed", ["emit E2(e(1), e(2), e(3));"], 213),
    L("순서 emit indexed 둘", ["emit E3(e(1), e(2), e(3));"], 312), L("순서 addmod", ["uint256 y = addmod(e(1), e(2), e(3));"], 321), L("순서 mulmod", ["uint256 y = mulmod(e(1), e(2), e(3));"], 321),
    L("순서 new", ["uint256[] memory q = new uint256[](e(1) + e(2));"], 21), L("식 안의 ++ 와 나눠 갖는 호출", ["mm[1][2] = 5;", "uint256 y = mm[1][e(2)]++;"], 2),
    # 먼저 읽은 값
    ("값 t + dec()", ["x = t * 100 + dec();"], 404), ("값 dec() + t", ["x = dec() * 100 + t;"], 405), ("값 t > dec()", ["x = t > dec() ? 1 : 0;"], 0), ("값 t == dec()", ["x = t == dec() ? 1 : 0;"], 1),
    ("값 g(t, dec())", ["x = g(t, dec());"], 504), ("값 g(dec(), t)", ["x = g(dec(), t);"], 404), ("값 m[1] 과 쓰는 호출", ["mm[1][2] = 9;", "x = mm[1][2] * 100 + rec(2);"], 202),
    ("값 memory 왼쪽", ["N memory p = N(5, 0);", "x = p.n * 100 + decp(p);"], 404), ("값 memory 인자", ["N memory p = N(5, 0);", "x = g(p.n, decp(p));"], 504),
    ("값 배열 리터럴", ["uint256[2] memory q = [t, dec()];", "x = q[0] * 100 + q[1];"], 504), ("값 생성자", ["N memory p = N(t, dec());", "x = p.n * 100 + p.k;"], 504),
    ("값 이름 붙인 생성자", ["N memory p = N({k: dec(), n: t});", "x = p.n * 100 + p.k;"], 504), ("값 m[t] = dec()", ["m[4] = 1;", "m[5] = 2;", "m[t] = dec();", "x = m[4] * 100 + m[5];"], 402),
    ("값 t += dec()", ["t += dec();", "x = t;"], 8), ("값 m[t] += dec()", ["m[4] = 10;", "m[5] = 20;", "m[t] += dec();", "x = m[4] * 100 + m[5];"], 1420), ("값 inc, dec", ["x = inc() * 100 + dec();"], 504),
    ("값 push", ["delete ml[4];", "delete ml[5];", "ml[4].push(0);", "ml[t].push(dec());", "x = ml[4].length * 100 + ml[5].length;"], 101), ("값 튜플", ["(x, t) = (t, dec());", "x = x * 100 + t;"], 504),
    ("값 t ** dec()", ["x = t ** dec();"], 256), ("값 이어진 식", ["x = t * 10000 + dec() * 100 + t;"], 40405), ("값 삼항", ["x = (t == 5 ? dec() : 9) * 100 + t;"], 405),
    ("값 겹친 index", ["mm[4][3] = 0;", "mm[3][4] = 0;", "mm[dec()][dec()] = 7;", "x = mm[4][3] * 10 + mm[3][4];"], 70), ("값 바깥 index t, 안쪽 dec()", ["mm[5][4] = 0;", "mm[4][4] = 0;", "mm[t][dec()] = 7;", "x = mm[5][4] * 10 + mm[4][4];"], 70),
    ("값 t.plus(dec())", ["x = t.plus(dec());"], 404), ("값 dec().plus(t)", ["x = dec().plus(t);"], 405), ("값 dec().plus(t).plus(t)", ["x = dec().plus(t).plus(t);"], 40505),
    ("callee 안의 조건식은 호출마다 새로", ["x = br(9) * 10 + br(1);"], 12), ("값 자리 인자", ["ms[5].a[0] = 3;", "ms[4].a[0] = 2;", "x = sum(ms[t].a, dec());"], 304),
    # 칸을 잡은 뒤의 호출
    ("한 겹", ["m[2] = 3;", "m[id(2)] = 7;", "x = m[2];"], 7), ("두 겹", ["mm[1][2] = 3;", "mm[1][id(2)] = 7;", "x = mm[1][2];"], 7), ("두 겹 +=", ["mm[1][2] = 3;", "mm[1][id(2)] += 4;", "x = mm[1][2];"], 7),
    ("두 겹, 쓰는 호출은 한 번", ["mm[1][4] = 3;", "mm[1][dec()] = 7;", "x = mm[1][4] * 10 + t;"], 74), ("바깥 index", ["mm[1][2] = 3;", "mm[id(1)][2] = 7;", "x = mm[1][2];"], 7),
    ("struct 안 배열", ["s.a[1] = 3;", "s.a[id(1)] = 7;", "x = s.a[1];"], 7), ("struct 안 mapping", ["ms[1].mem[2] = 3;", "ms[1].mem[id(2)] = 7;", "x = ms[1].mem[2];"], 7),
    ("storage 포인터", ["S storage p = ms[1];", "p.mem[2] = 3;", "p.mem[id(2)] = 7;", "x = ms[1].mem[2];"], 7), ("address 두 겹", ["al[address(7)][msg.sender] = 3;", "al[address(7)][who()] = 7;", "x = al[address(7)][msg.sender];"], (7,)),
    ("memory 배열", ["uint256[] memory q = new uint256[](2);", "q[id(1)] = 7;", "x = q[1];"], 7), ("memory 배열, 라이브러리", ["uint256[] memory q = new uint256[](2);", "uint256 i = 2;", "q[i.sub(1)] = 7;", "x = q[1];"], 7),
    ("memory 정적 배열", ["uint256[2] memory q;", "q[id(1)] = 7;", "x = q[1];"], 7), ("memory struct 배열의 멤버", ["N[] memory q = new N[](2);", "q[id(1)].n = 7;", "x = q[1].n;"], 7),
    ("memory 참조 칸 = 호출", ["N[] memory q = new N[](2);", "q[1] = mk(7);", "x = q[1].n;"], 7), ("memory 참조 칸[호출] = 호출", ["N[] memory q = new N[](2);", "q[id(1)] = mk(7);", "x = q[1].n;"], 7),
    ("memory 참조 칸 = 생성자(호출)", ["N[] memory q = new N[](2);", "q[1] = N(id(7), 0);", "x = q[1].n;"], 7), ("memory struct 멤버 = 호출", ["O memory o = O(N(1, 0), 2);", "o.a = mk(7);", "x = o.a.n;"], 7),
    ("memory 튜플 왼쪽", ["N[] memory q = new N[](2);", "uint256 y;", "(q[1], y) = pair(7);", "x = q[1].n * 10 + y;"], 72), ("memory 튜플 멤버", ["O memory o = O(N(1, 0), 2);", "uint256 y;", "(o.a, y) = pair(7);", "x = o.a.n * 10 + y;"], 72),
    ("별칭은 옛 객체", ["N[] memory q = new N[](2);", "N memory p = q[1];", "q[1] = mk(7);", "x = q[1].n * 10 + p.n;"], 70),
    ("delete", ["mm[1][2] = 3;", "delete mm[1][id(2)];", "x = mm[1][2];"], 0), ("++", ["mm[1][2] = 6;", "mm[1][id(2)]++;", "x = mm[1][2];"], 7),
    ("튜플 왼쪽", ["mm[1][2] = 3;", "(mm[1][id(2)], t) = (7, 1);", "x = mm[1][2] * 10 + t;"], 71), ("읽기 — 호출이 그 칸을 쓴다", ["mm[1][2] = 3;", "x = mm[1][rec(2)];"], 2),
    ("안쪽 push", ["delete s.l;", "s.l.push(id(7));", "x = s.l[0] * 10 + s.l.length;"], 71), ("바로 아래 push", ["delete top;", "top.push(id(7));", "x = top[0] * 10 + top.length;"], 71),
    ("push 자리의 호출", ["delete ml[2];", "ml[id(2)].push(7);", "x = ml[2][0] * 10 + ml[2].length;"], 71), ("붙인 함수에 storage 배열", ["delete s.l;", "s.l.push(0);", "s.l.put(id(0), 7);", "x = s.l[0];"], 7),
    ("배열 인자 뒤의 호출", ["x = two(arr1(3), arr1(4));"], "[300,304]"), ("storage 배열 인자 뒤의 호출", ["s.a[0] = 3;", "x = sum(s.a, id(4));"], 304), ("storage 배열 인자 뒤의 쓰는 호출", ["s.a[0] = 3;", "x = sum(s.a, dec());"], 304),
    ("포인터를 호출 index 로 묶는다", ["S storage p = ms[id(1)];", "p.mem[2] = 7;", "x = ms[1].mem[2];"], 7), ("포인터 반환에 쓴다", ["sn[2].n = 3;", "ptr(id(2)).n = 7;", "x = sn[2].n;"], 7),
    # 결과를 모르는 호출의 인자·글 안의 호출도 실행된다
    L("외부 호출", ["uint256 y = self(e(1)).ext(e(2), e(3));"], 123), L("외부 호출, 이름 붙인 인자", ["uint256 y = self(e(1)).ext({b: e(2), a: e(3)});"], 132), L("abi.encode", ["bytes32 h = keccak256(abi.encode(e(1), e(2)));"], 12),
    L("encodePacked + 이항", ["bytes32 h = keccak256(abi.encodePacked(e(1) * e(2)));"], 21), L("require 의 글", ["require(e(1) == 1, txt(2));"], 12), L("require 의 글, 조건에 호출 없음", ["require(t == 5, txt(2));"], 2),
    L("try", ["try self(e(1)).ext(e(2), e(3)) returns (uint256 v) {", "    t = v;", "} catch {", "    t = 1;", "}"], 123), ("외부 호출 인자가 되돌린다", ["uint256 y = self(1).ext(id(1).sub(2), 3);", "x = 1;"], "⊥"), ("조건의 외부 호출 인자가 되돌린다", ["require(self(1).ext(id(1).sub(2), 3) > 0);", "x = 1;"], "⊥"),
    L("modifier 인자는 들어갈 때", ["modded();"], 152746), L("인자로 겹친 호출", ["uint256 y = g(g(e(1), e(2)), g(e(3), e(4)));"], 1234), L("호출 결과의 index", ["uint256 y = arr1(e(1))[e(0)];"], 10), L("이어 붙인 함수", ["uint256 y = e(1).plus(e(2)).plus(e(3));"], 321),
    L("붙인 함수에 storage 배열과 호출", ["delete ml[1];", "ml[1].push(0);", "ml[1].push(0);", "ml[1].push(0);", "ml[e(1)].put(e(2), e(3));"], 231), L("super 없이 L.f 이름 붙인 인자", ["uint256 y = L.plus({b: e(1), a: e(2)});"], 21),
    # 식 안의 쓰기도 제 차례에
    ("t++ * 100 + dec()", ["x = t++ * 100 + dec();"], 404), ("dec() * 100 + t++", ["x = dec() * 100 + t++;"], 505), ("g(t++, dec())", ["x = g(t++, dec());"], 505), ("g(dec(), ++t)", ["x = g(dec(), ++t);"], 405),
    ("대입식 + 호출", ["uint256 y;", "x = (y = e(1)) * 100 + e(2);", "x = x * 100 + log;"], 10221), ("조건의 t++ 와 호출", ["if (t++ == dec()) {", "    x = 1;", "} else {", "    x = t;", "}"], 1), ("조건의 지역 i++ 와 호출", ["uint256 i = 3;", "if (i++ < dec()) {", "    x = i;", "} else {", "    x = 0;", "}"], 4),
    ("index 안의 ++ 와 호출", ["mm[5][4] = 0;", "mm[5][5] = 0;", "mm[t++][dec()] = 7;", "x = mm[5][5] * 10 + mm[5][4];"], 70), ("단락 안의 대입식", ["uint256 y = 1;", "bool q = dec() == 4 && (y = 3) == 3;", "x = y;"], 3), ("모르는 단락 안의 대입식", ["uint256 y = 1;", "bool q = b0 && (y = id(3)) == 3;", "x = y;"], (1, 3)),
    # 호출이 돌려준 memory 객체를 인자로 — 사본이 아니라 그 객체다
    ("새 객체를 다른 객체도 안다, 뒤에 호출", ["O memory q = O(N(0, 0), 0);", "set(mkin(q), dec());", "x = q.a.n;"], 4), ("새 객체를 다른 객체도 안다", ["O memory q = O(N(0, 0), 0);", "set(mkin(q), 4);", "x = q.a.n;"], 4),
    ("받은 객체를 그대로 돌려준다", ["N memory p = N(1, 0);", "set(same(p), 4);", "x = p.n;"], 4), ("받은 객체를 그대로 돌려준다, 뒤에 호출", ["N memory p = N(1, 0);", "set(same(p), dec());", "x = p.n;"], 4),
    ("새 객체를 아무도 모른다", ["x = g(mk(id(3)).n, mk(id(4)).n);"], "[303,304]"), ("돌려받은 객체를 뒤의 호출이 바꾼다", ["N memory p = N(5, 0);", "x = cp(same(p), decp(p));"], 404),
    # 튜플로 받는 memory struct·배열은 참조다
    ("튜플 선언의 memory 변수", ["(N memory p, uint256 y) = pair(7);", "x = p.n * 10 + y;"], 72), ("튜플 — memory 맞바꾸기", ["N memory p = N(1, 0);", "N memory q = N(2, 0);", "(p, q) = (q, p);", "x = p.n * 10 + q.n;"], 21),
    ("튜플 — 새 객체는 별칭을 바꾸지 않는다", ["N memory p = N(1, 0);", "N memory r = p;", "uint256 y;", "(p, y) = (N(7, 0), 2);", "x = r.n * 10 + p.n;"], 17), ("튜플 — 맞바꾼 뒤의 쓰기", ["N memory p = N(1, 0);", "N memory q = N(2, 0);", "N memory r = p;", "(p, q) = (q, p);", "q.n = 5;", "x = r.n;"], 5),
    ("튜플 — memory 칸 맞바꾸기", ["N[] memory q = new N[](2);", "q[0].n = 1;", "q[1].n = 2;", "(q[0], q[1]) = (q[1], q[0]);", "x = q[0].n * 10 + q[1].n;"], 21), ("튜플 — storage 에서 복사", ["sn[1].n = 5;", "N memory p;", "uint256 y;", "(p, y) = (sn[1], 2);", "sn[1].n = 9;", "x = p.n * 10 + y;"], 52),
    ("callee 안의 튜플 선언", ["x = viapair(7);"], 72), ("튜플로 받은 객체에 쓴다", ["(N memory p, uint256 y) = pair(7);", "p.n = p.n + y;", "x = p.n;"], 9),
    # 이어 대입 — 안쪽 대입의 값
    ("이어 대입, memory 칸", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = id(7);", "x = o.k * 10 + o.a.n;"], 77), ("이어 대입, storage 칸", ["sn[1].n = sn[2].k = id(7);", "x = sn[1].n * 10 + sn[2].k;"], 77),
    ("이어 대입, memory 배열", ["uint256[] memory q = new uint256[](3);", "q[0] = q[id(1)] = q[2] = id(7);", "x = q[0] * 100 + q[1] * 10 + q[2];"], 777), ("이어 대입, 참조형 칸", ["N[] memory q = new N[](2);", "q[0] = q[1] = mk(7);", "q[0].n = 5;", "x = q[1].n;"], 5),
    ("이어 대입 뒤의 반복문", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = id(7);", "uint256 y = o.k;", "uint256 c = 0;", "while ((y >>= 1) > 0) {", "    c += 1;", "}", "x = c;"], (2,)), ("이어 대입, 지역변수", ["uint256 y;", "uint256 z;", "y = z = id(7);", "x = y * 10 + z;"], 77),
    ("이어 대입, 세 겹 섞음", ["O memory o = O(N(1, 2), 3);", "uint256 y;", "y = sn[id(1)].n = o.a.k = id(7);", "x = y * 100 + sn[1].n * 10 + o.a.k;"], 777), ("이어 대입, 오른쪽이 삼항", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = t == 5 ? id(7) : id(3);", "x = o.k * 10 + o.a.n;"], 77),
    ("이어 대입, 모르는 삼항", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = b0 ? id(7) : id(3);", "x = o.k * 10 + o.a.n;"], (77, 33)), ("이어 대입, 오른쪽이 ++", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = t++ + id(1);", "x = o.k * 100 + o.a.n * 10 + t;"], 666),
    ("이어 대입, 호출 없음", ["O memory o = O(N(1, 2), 3);", "o.k = o.a.n = t;", "x = o.k * 10 + o.a.n;"], 55), ("이어 대입, 조건 안", ["uint256 y;", "if ((y = t = dec()) == 4) {", "    x = y * 10 + t;", "} else {", "    x = 0;", "}"], 44), ("이어 대입, struct 값", ["sn[1].n = 5;", "sn[2] = sn[3] = sn[id(1)];", "x = sn[2].n * 10 + sn[3].n;"], 55),
    ("이어 대입, 복합", ["uint256 y = 2;", "uint256 z = 3;", "y += z += id(7);", "x = y * 100 + z;"], 1210),
    # 복사하는 때
    ("memory 인자는 그때 복사", ["sn[1].n = 5;", "x = cp(sn[1], w1());"], 504), ("storage 인자는 위치", ["sn[1].n = 5;", "x = ref(sn[1], w1());"], 904), ("memory 칸에 복사는 index 보다 먼저", ["sn[1].n = 5;", "N[] memory q = new N[](5);", "q[w1()] = sn[1];", "x = q[4].n;"], 5),
    ("storage 끼리는 나중", ["sn[1].n = 5;", "sn[w1()] = sn[1];", "x = sn[4].n;"], 9), ("튜플은 나중", ["sn[1].n = 5;", "(sn[2], t) = (sn[1], w1());", "x = sn[2].n;"], 9), ("return 은 나중", ["sn[1].n = 5;", "(N memory p, uint256 y) = rp();", "x = p.n * 10 + y;"], 94),
    ("storage 맞바꾸기는 되지 않는다", ["sn[1].n = 1;", "sn[2].n = 2;", "(sn[1], sn[2]) = (sn[2], sn[1]);", "x = sn[1].n * 10 + sn[2].n;"], 11), ("생성자 인자는 그때 복사", ["sn[1].n = 5;", "O memory o = O(sn[1], w1());", "x = o.a.n;"], 5),
    # 튜플의 쓰기는 뒤에서부터, 자리는 쓰기 전에
    ("튜플 같은 칸", ["(m[1], m[1]) = (3, 4);", "x = m[1];"], 3), ("튜플 (t, m[t])", ["m[5] = 0;", "m[1] = 0;", "(t, m[t]) = (1, 7);", "x = m[5] * 10 + m[1];"], 70), ("튜플 (m[t], t)", ["m[5] = 0;", "m[1] = 0;", "(m[t], t) = (7, 1);", "x = m[5] * 10 + m[1];"], 70),
    ("튜플 맞바꾸기", ["uint256 y = 3;", "(x, y) = (y, t);", "x = x * 10 + y;"], 35), ("튜플 memory 변수", ["N memory p = N(1, 0);", "uint256 y;", "(p, y) = pair(7);", "x = p.n * 10 + y;"], 72),
    # 결과의 수명
    ("for 의 증가식", ["for (uint256 i = 0; i < 4; i = i + id(2)) {", "    mm[1][i] = i;", "}", "x = mm[1][2];"], (2,)), ("같은 문장을 두 번 지난다", ["for (uint256 i = 0; i < 2; i++) {", "    m[dec()] = i + 1;", "}", "x = 1;"], 1),
    ("루프의 방문마다 새로", ["for (uint256 i = 0; i < 2; i++) {", "    mm[1][id(i)] = i + 5;", "}", "x = mm[1][1];"], (6,)), ("한 문장에서 같은 함수 두 번", ["x = g(dec(), dec());"], 403),
    ("함수를 두 번 불러도 새로", ["setn(1, 3);", "setn(2, 4);", "x = mm[1][1] * 10 + mm[1][2];"], 34), ("다음 문장은 새로", ["m[dec()] = 1;", "m[dec()] = 2;", "x = m[4] * 10 + m[3];"], 12),
    # 갈래
    ("실행되지 않은 갈래", ["uint256 y = t == 5 ? id(1) : dec();", "x = y * 10 + t;"], 15), ("모르는 갈래의 쓰기", ["uint256 y = b0 ? dec() : id(9);", "x = g(t, id(y));"], (404, 509)),
    ("모르는 갈래가 index", ["mm[1][2] = 3;", "mm[1][3] = 4;", "mm[1][b0 ? id(2) : id(3)] = 7;", "x = mm[1][2] * 10 + mm[1][3];"], (74, 37)), ("모르는 갈래, 둘 다 같은 칸", ["mm[1][4] = 3;", "mm[1][b0 ? dec() : id(4)] = 7;", "x = mm[1][4];"], 7),
    ("한 갈래만 늘 revert", ["mm[1][4] = 3;", "mm[1][b0 ? bad() : id(4)] = 7;", "x = mm[1][4];"], 7), ("후보가 둘인 포인터", ["ms[1].mem[2] = 3;", "ms[2].mem[2] = 4;", "S storage p = b0 ? ms[1] : ms[2];", "p.mem[id(2)] = 7;", "x = ms[1].mem[2] * 10 + ms[2].mem[2];"], (74, 37)),
    ("후보가 둘, 쓰는 호출은 한 번", ["S storage p = b0 ? ms[1] : ms[2];", "p.mem[dec()] = 7;", "x = t;"], 4), ("늘 revert 하는 index", ["mm[1][bad()] = 7;", "x = 1;"], "⊥"), ("늘 revert 하는 인자", ["N[] memory q = new N[](2);", "q[1] = mk(bad());", "x = 1;"], "⊥"),
]


# 엔진이 지원하지 않아 오류로 멈추는 꼴이 있으면 여기에 적는다(조용히 틀리면 안 되므로 오류인지 본다). 배열 리터럴과 호출 결과에 바로 대입하는 꼴은 v17(I64·I66)부터 값으로 본다
LIMIT = {}


def source(name, body):
    return HEAD % name + "    function f(bool b0) public {\n        t = 5;\n        log = 0;\n%s\n    }\n}" % "\n".join("        " + b for b in body)


def run(body):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(LIB + source("C", body)), contract="C", func="f")
        ev = s.evaluate({}, contract="C", func="f")
    bad = [d.message for d in ev.diagnostics if d.severity == "error"]
    if bad:
        raise RuntimeError("입력 오류: %s" % bad)
    if bad_values(s._ca):
        raise RuntimeError("값 자리에 참조 객체: %s" % bad_values(s._ca))
    return next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("x"), getattr(s._ca, "_callee_recaptured", None), s._ca.evaluator._scope, getattr(s._ca, "_order_unknown", None)


def bad_values(ca):
    """값 자리에 위치 객체(StorageRef)나 변수 객체가 들어간 칸 — 있으면 안 된다(사본끼리 같다고 판정되지 않아 고정점도 끝나지 않는다)."""
    from Domain.Variable import StorageRef, Variables
    out, seen = [], set()

    def walk(v, path):
        if id(v) in seen or not isinstance(v, Variables):
            return
        seen.add(id(v))
        if not isinstance(v, StorageRef) and isinstance(getattr(v, "value", None), Variables):
            out.append(path)
        for f in ("members", "elements", "mapping", "sym_cells"):
            for k, x in (getattr(v, f, None) or {}).items():
                walk(x, "%s.%s" % (path, k))
        walk(getattr(v, "summary", None), path + "[*]")
    for n in ca._frozen_debug_fcfg.graph.nodes():
        for env in (n.variables, n.in_variables):
            for k, v in (env or {}).items():
                walk(v, k)
    return sorted(set(out))


def within(v, got):
    m = re.fullmatch(r"\[(\d+),(\d+)\]", got or "")
    return bool(m) and int(m.group(1)) <= v <= int(m.group(2))


def texts():
    """호출자의 memory 글 — 부른 함수가 자기 버퍼에만 쓰면 그대로, 그 글을 넘겼으면 모름."""
    import engine_api
    from Dependencies.main import slice_solidity
    out = []
    for nm, body, keep in (("자기 버퍼에만 쓴다", ["string memory w = \"ab\";", "string memory r = buf(3);"], True), ("글을 넘겼다", ["bytes memory w = \"ab\";", "wr(w);"], False)):
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(LIB + source("C", body)), contract="C", func="f")
            ev = s.evaluate({}, contract="C", func="f")
        w = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state.get("w")
        if (w is not None and "ab" in w) != keep:
            out.append("%s: w = %s" % (nm, w))
    return out


def kinds():
    """순서 표가 visitor·정리기가 만드는 식의 종류와 Statement 의 종류를 모두 다루는가. 다루지 않는 것은 까닭을 적는다."""
    import pathlib
    from Interpreter.Semantics import CallOnce as K
    root = pathlib.Path(K.__file__).resolve().parents[2]
    txt = "".join((root / p).read_text(encoding="utf-8") for p in ("Analyzer/EnhancedSolidityVisitor.py", "Interpreter/Semantics/SideEffects.py"))
    made = set(re.findall(r"context ?= ?['\"]([A-Za-z]+)['\"]", txt))
    skip = {k for k in made if k.startswith(("VarRef", "Intent", "Debug", "Yul", "Inline")) and k != "InlineArrayExpressionContext"}     # intent·디버그 입력·Yul 의 식
    skip |= {"AddSubContext", "MulDivModContext", "NumLiteralContext", "AddrLiteralExprContext", "BoolLiteralExprContext", "SymAddrLiteralExprContext",
             "CeilFuncContext", "FloorFuncContext", "PercentOfFuncContext"}                         # intent 문법의 식
    st = set(re.findall(r'statement_type == "([A-Za-z]+)"', (root / "Domain/IR.py").read_text(encoding="utf-8"))) | {"break", "continue"}
    return sorted(made - skip - set(K.ORDER)), sorted(st - set(K.STATEMENTS))


def main():
    if "--forge" in sys.argv:
        d = sys.argv[sys.argv.index("--forge") + 1]
        os.makedirs(os.path.join(d, "test"), exist_ok=True)
        out = ["// SPDX-License-Identifier: MIT", "pragma solidity ^0.8.0;", LIB]
        out += [source("K%d" % i, b)[:-1] + "    function get() external view returns (uint256) {\n        return x;\n    }\n}" for i, (_n, b, _w) in enumerate(C)]
        out.append("interface IK {\n    function f(bool b0) external;\n    function get() external view returns (uint256);\n}\ncontract CallOnceTest {\n    event OK(uint256 i, uint256 v);\n    event REVERT(uint256 i);\n"
                   "    function go(uint256 i, address k, bool b0) internal {\n        (bool ok, ) = k.call(abi.encodeWithSignature(\"f(bool)\", b0));\n        if (ok) {\n            emit OK(i, IK(k).get());\n        } else {\n            emit REVERT(i);\n        }\n    }")
        for a in range(0, len(C), 25):
            out.append("    function test_%d() public {\n%s\n    }" % (a // 25, "\n".join("        go(%d, address(new K%d()), %s);" % (i, i, b) for i in range(a, min(a + 25, len(C))) for b in ("false", "true"))))
        open(os.path.join(d, "test", "CallOnce.t.sol"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n}\n")
        return
    evm, fails = {}, 0
    if "--evm" in sys.argv:
        for m in re.finditer(r"emit (OK\(i: (\d+), v: (\d+)|REVERT\(i: (\d+))", open(sys.argv[sys.argv.index("--evm") + 1], encoding="utf-8").read()):
            evm.setdefault(int(m.group(2) or m.group(4)), []).append(int(m.group(3)) if m.group(3) else None)
        assert set(evm) == set(range(len(C))), "EVM 결과가 빠진 경우: %s" % sorted(set(range(len(C))) - set(evm))
    for i, (nm, body, want) in enumerate(C):
        try:
            got, recap, scope, unknown = run(body)
        except Exception as e:                        # noqa: BLE001
            got, recap, scope, unknown = "%s: %s" % (type(e).__name__, str(e)[:200]), 0, None, None
        if nm in LIMIT:
            why = [] if "Error" in got else ["지원하지 않는 꼴인데 값을 냈다"]
            fails += bool(why)
            print("%s %s (%s) — %s" % ("FAIL" if why else "LIMIT", nm, LIMIT[nm], got[:90]))
            continue
        ok = got == want if isinstance(want, str) else all(within(v, got) for v in want) if isinstance(want, tuple) else got == "[%d,%d]" % (want, want)
        why = [] if ok else ["기대 %s" % (want,)]
        for v in evm.get(i, ()):
            if v is not None and not within(v, got):
                why.append("EVM %d" % v)
        if want == "⊥" and any(v is not None for v in evm.get(i, ())):
            why.append("EVM 은 정상 종료")
        if recap:
            why.append("같은 자리를 두 번 기록 %s" % recap)
        if unknown:
            why.append("선언을 찾지 못한 순서 %s" % unknown)
        if scope is not None:
            why.append("Scope 가 남았다")
        fails += bool(why)
        print("FAIL %s — got %s, %s" % (nm, got, "; ".join(why)) if why else "PASS %s" % nm)
    bad = texts()
    fails += bool(bad)
    print("FAIL 호출자의 memory 글 %s" % bad if bad else "PASS 호출자의 memory 글")
    left = kinds()
    fails += any(left)
    print("FAIL 순서 표에 없는 종류 %s" % (left,) if any(left) else "PASS 순서 표가 모든 종류를 다룬다")
    print("ALL PASSED %d" % (len(C) + 2) if not fails else "FAILED %d / %d" % (fails, len(C) + 2))
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
