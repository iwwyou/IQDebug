"""(2026-12-17, KNOWN_ISSUES I64–I67) 평가기가 받지 않던 꼴 — 배열 리터럴·슬라이스, 이름 없는 파라미터, 호출·삼항식 결과에 바로 쓰기, 삼항식에 붙인 라이브러리 호출,
자기 호출 안의 msg.sender 로 고르는 입력 칸. 기대값은 forge(`--forge <폴더>` → `--read <출력>`, i = 0·1, xs = [10, 20, 30], d = 5 바이트). 입력은 모두 모름으로
돌리고 실제 값을 모두 담아야 한다. True 면 값 하나여야 한다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_language_gaps.py   (엔진을 바꾸려면 IQDEBUG_ROOT)"""
import contextlib, io, os, pathlib, re, sys
root = pathlib.Path(os.environ.get("IQDEBUG_ROOT") or pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(root))
H = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library W {
    function plus(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * 100 + b;
    }
    function f(uint256 a) internal pure returns (uint256) {
        return a + 2;
    }
    function g(uint256, uint256 b) internal pure returns (uint256) {
        return b;
    }
}
library V {
    function f(uint128 a) internal pure returns (uint256) {
        return uint256(a) + 1;
    }
}
interface IU {
    function pubun(uint256 p, uint256 b) external returns (uint256);
}
contract Base {
    function sup(uint256, uint256 b) internal virtual returns (uint256) {
        return b;
    }
}
contract C is Base {
    using W for uint256;
    using V for uint128;
    struct P {
        uint256 n;
    }
    struct B {
        uint256[] items;
        uint256 k;
        P p;
        uint256[2] fx;
        string nm;
        bytes by;
    }
    struct Q {
        B b;
        uint256 z;
    }
    enum E {
        A,
        Z
    }
    uint256 x;
    uint256 y;
    uint256 c;
    P s1;
    P s2;
    B sb;
    uint256[2] st2;
    uint256[] std;
    mapping(uint256 => P) sn;
    mapping(uint256 => B) mb;
    Q qq;
    B[] sa;
    mapping(uint256 => mapping(uint256 => Q)) mq;
    mapping(uint256 => mapping(uint256 => uint256)) mm;
    modifier m1(uint256, uint256 b) {
        y = b;
        _;
    }
    function bump() internal returns (uint256) {
        c += 1;
        return c;
    }
    function ptr(uint256 k) internal returns (P storage) {
        c += 1;
        return sn[k];
    }
    function ptr2(uint256 k) internal returns (P storage) {
        return ptr(k);
    }
    function ptr3(uint256 k) internal view returns (P storage r) {
        r = sn[k];
    }
    function mp(uint256 k) internal returns (mapping(uint256 => uint256) storage) {
        c += 1;
        return mm[k];
    }
    function gm() internal view returns (mapping(uint256 => P) storage) {
        return sn;
    }
    function bx() internal view returns (B storage) {
        return sb;
    }
    function arrp() internal returns (uint256[] storage) {
        c += 1;
        return std;
    }
    function mk() internal pure returns (P memory) {
        return P(3);
    }
    function sum2(uint256[2] memory q) internal pure returns (uint256) {
        return q[0] + q[1];
    }
    function lit() internal pure returns (uint8[2] memory) {
        return [1, 2];
    }
    function un(uint256) internal pure returns (uint256) {
        return 7;
    }
    function un2(uint256, uint256 b) internal pure returns (uint256) {
        return b;
    }
    function un3(uint256 a, uint256, uint256 z) internal pure returns (uint256) {
        return a * 10 + z;
    }
    function unm(uint256[] memory, uint256 b) internal pure returns (uint256) {
        return b;
    }
    function ovl(uint256) internal pure returns (uint256) {
        return 1;
    }
    function ovl(address) internal pure returns (uint256) {
        return 2;
    }
    function ovl(uint256, bool) internal pure returns (uint256) {
        return 3;
    }
    function modf() internal m1(bump(), 6) {
        x = 1;
    }
    function pubun(uint256, uint256 b) public pure returns (uint256) {
        return b;
    }
    function sup(uint256, uint256) internal pure override returns (uint256) {
        return 99;
    }
    function mix() internal pure returns (uint256 a, uint256) {
        return (1, 2);
    }
    function mix2() internal pure returns (uint256 a, uint256) {
        a = 4;
    }
    function setp(B storage t, uint256 n) internal {
        t.p = P(n);
    }
    function arrOf(uint256 n) internal pure returns (uint256[] memory q) {
        q = new uint256[](n);
        q[0] = n;
    }
    function enc() internal returns (bytes memory) {
        c += 1;
        return abi.encode(uint256(5));
    }
    function f(uint256 i, uint256[] calldata xs, bytes calldata d) public {
"""
off = lambda *op: ["x = 7;", "if (i > 0) {"] + ["    " + o for o in op] + ["    x = 1;", "}"]
J = "uint256 j = i == 0 ? 1 : 0;"
S = [("리터럴", ["uint8[3] memory q = [1, 2, 3];", "x = q[1];"], True), ("바로 index", ["x = [i + 5, 7][0];"], False), ("모르는 index", ["x = [uint256(4), i + 1][i];"], False),
     ("좁은 폭에서 넘침", off("uint8 a = 200;", "x = [a, 100][0] + 100;"), True), ("리터럴의 폭", ["x = [200, 100][i] + uint256(100);"], False), ("인자로", ["x = sum2([i, 3]);"], False),
     ("별칭으로 쓰기", ["uint256[2] memory q = [i, 3];", "uint256[2] memory r = q;", "r[0] = 9;", "x = q[0];"], True), ("중첩", ["uint8[2][2] memory q = [[1, 2], [3, 4]];", "q[1][0] = 8;", "x = q[0][1] * 10 + q[1][0];"], True),
     ("struct 원소", ["P[2] memory q = [P(1), P(i)];", "q[0].n = 5;", "x = q[0].n * 10 + q[1].n;"], False), ("원소가 별칭", ["P memory p = P(1);", "P[2] memory q = [p, P(2)];", "q[0].n = 6;", "x = p.n;"], True),
     ("원소가 storage 의 복사", ["s1.n = 4;", "P[2] memory q = [s1, P(2)];", "q[0].n = 6;", "x = s1.n * 10 + q[0].n;"], True), ("storage 정적 배열에", ["st2 = [1, 2];", "st2[0] += 300;", "x = st2[0];"], True),
     ("storage 동적 배열에", ["std = [1, 2, 3];", "std.push(9);", "x = std.length * 100 + std[3];"], True), ("원소의 순서", ["c = 0;", "uint256[2] memory q = [bump(), bump()];", "x = q[0] * 10 + q[1];"], True),
     ("원소는 한 번씩", ["c = 0;", "x = [bump(), bump()][1] * 10 + c;"], True), ("길이", ["x = [i, 1, 2].length;"], True), ("주소", ["address[2] memory q = [msg.sender, address(5)];", "x = q[1] == address(5) ? 1 : 0;"], True),
     ("bool", ["bool[2] memory q = [i > 5, true];", "x = q[1] ? 1 : 0;"], True), ("글", ['string[2] memory q = ["a", "bb"];', "x = bytes(q[1]).length;"], False), ("부호 있는 정수", ["int8[2] memory q = [-1, 1];", "x = uint256(int256(q[0]) + 5);"], True),
     ("enum", ["E[2] memory q = [E.A, E.Z];", "x = uint256(q[1]);"], True), ("반복", ["x = 0;", "for (uint256 j = 0; j < 2; ++j) {", "    uint256[2] memory q = [j, 3];", "    x += q[0] + q[1];", "}"], False), ("돌려줌", ["x = lit()[1];"], True),
     ("길이 밖", off("uint256 j = i + 2;", "x = [i, 3][j];"), True),
     ("슬라이스 길이", ["uint256[] calldata q = xs[1:3];", "x = q.length;"], True), ("끝이 없음", ["x = xs[1:][0];"], False), ("시작이 없음", ["x = xs[:2][1];"], False), ("시작을 모름", ["uint256[] calldata q = xs[i:];", "x = q.length;"], False),
     ("bytes 슬라이스", ["bytes calldata q = d[1:4];", "x = q.length;"], False), ("해시 안", ["x = uint256(keccak256(d[1:3])) == 0 ? 1 : 2;"], False), ("뒤집힌 범위", off("uint256[] calldata q = xs[3:2];", "y = q.length;"), True),
     ("범위 밖", off("uint256[] calldata q = xs[1:9];", "y = q.length;"), False), ("슬라이스의 index", ["x = xs[1:3][i];"], False), ("슬라이스의 슬라이스", ["x = xs[1:3][1:2][0];"], False), ("슬라이스의 길이 밖", off("x = xs[1:3][2];"), True),
     ("msg.data", ["bytes calldata q = msg.data[4:];", "x = q.length > 0 ? 1 : 2;"], False),
     ("이름 없는 파라미터", ["x = un(5);"], True), ("뒤에 이름 있는 것", ["x = un2(1, i);"], False), ("가운데가 없음", ["x = un3(i, 2, 3);"], False), ("인자의 호출은 실행", ["c = 0;", "x = un(bump()) * 10 + c;"], True),
     ("오버로드", ["x = ovl(5) * 100 + ovl(address(5)) * 10 + ovl(5, true);"], True), ("using-for", ["x = i.g(5);"], True), ("라이브러리 이름으로", ["x = W.g(1, 5);"], True), ("this", ["x = this.pubun(1, i + 2);"], False),
     ("자기 캐스트", ["x = IU(address(this)).pubun(1, 6);"], True), ("super", ["x = super.sup(1, 4);"], True), ("modifier", ["c = 0;", "modf();", "x = y * 10 + c;"], True), ("memory 자리", ["x = unm(new uint256[](2), 5);"], True),
     ("반환이 섞임", ["(uint256 a, uint256 b) = mix();", "x = a * 10 + b;"], True), ("섞인 반환, return 없음", ["(uint256 a, uint256 b) = mix2();", "x = a * 10 + b;"], True),
     ("호출 결과에 대입", ["ptr(2).n = 7;", "x = sn[2].n;"], True), ("호출은 한 번", ["c = 0;", "ptr(2).n = 7;", "x = c;"], True), ("복합 대입", ["sn[2].n = 5;", "ptr(2).n += 3;", "x = sn[2].n;"], True), ("증가", ["sn[2].n = 5;", "ptr(2).n++;", "x = sn[2].n;"], True),
     ("복합 대입도 한 번", ["c = 0;", "sn[2].n = 5;", "ptr(2).n += 3;", "x = c;"], True), ("delete", ["sn[2].n = 5;", "delete ptr(2).n;", "x = sn[2].n;"], True), ("delete 도 한 번", ["c = 0;", "delete ptr(2).n;", "x = c;"], True),
     ("mapping 을 돌려줌", ["mp(1)[3] = 4;", "x = mm[1][3];"], True), ("mapping 칸 delete", ["mm[1][3] = 4;", "delete mp(1)[3];", "x = mm[1][3];"], True), ("자리의 순서", ["c = 0;", "mp(1)[bump()] = 4;", "x = mm[1][2] * 10 + c;"], True),
     ("struct 통째로", ["gm()[3] = P(9);", "x = sn[3].n;"], True), ("struct delete", ["sn[3].n = 5;", "delete gm()[3];", "x = sn[3].n;"], True), ("push", ["delete std;", "c = 0;", "arrp().push(5);", "x = std.length * 100 + std[0] * 10 + c;"], True),
     ("pop", ["std = [1, 2];", "arrp().pop();", "x = std.length;"], True), ("튜플", ["(ptr(1).n, ptr(2).n) = (3, 4);", "x = sn[1].n * 10 + sn[2].n;"], True), ("멤버 배열", ["bx().items = new uint256[](3);", "x = sb.items.length;"], True),
     ("오른쪽이 먼저", ["c = 0;", "ptr(2).n = bump();", "x = sn[2].n * 10 + c;"], True), ("모르는 자리", ["sn[1].n = 2;", "ptr(i).n = 7;", "x = sn[1].n;"], False), ("반복 안", ["for (uint256 j = 0; j < 3; ++j) {", "    ptr(j).n = j + 1;", "}", "x = sn[2].n;"], False),
     ("삼항식의 자리", ["s1.n = 1;", "s2.n = 1;", "(i > 0 ? s1 : s2).n = 7;", "x = s1.n * 10 + s2.n;"], False), ("memory 결과", ["mk().n = 5;", "x = 1;"], True),
     ("받는 쪽이 삼항", ["uint256 q = 1;", "x = (q == 1 ? q : 2).plus(3);"], True), ("한 갈래가 리터럴", ["x = (i > 0 ? i : 2).plus(3);"], False), ("리터럴이 앞", ["x = (i > 0 ? 2 : i).plus(3);"], False),
     ("폭이 다름, 좁은 쪽 라이브러리", ["uint128 q = 5;", "uint8 b = 6;", "x = (i > 0 ? q : b).f();"], False), ("폭이 다름, 넓은 쪽 라이브러리", ["uint128 q = 5;", "x = (i > 0 ? q : i).f();"], False), ("겹친 삼항", ["x = (i > 0 ? (i > 1 ? i : 3) : 2).plus(3);"], False),
     # 타입 이름의 목록은 값이 아니다 — 평가기에 닿지 않아야 한다(모르는 식은 오류이므로)
     ("decode 하나", ["x = abi.decode(abi.encode(i), (uint256));"], False), ("decode 여럿", ["(uint256 a, address b) = abi.decode(abi.encode(i, msg.sender), (uint256, address));", "x = b == msg.sender ? a : 9;"], False),
     ("decode struct 와 배열", ["(P memory p, uint256[] memory q) = abi.decode(abi.encode(P(4), new uint256[](2)), (P, uint256[]));", "q[0] = 5;", "x = q[0];"], False),
     ("decode 의 인자에 호출", ["c = 0;", "x = abi.decode(enc(), (uint256));", "x = c;"], True), ("decode 를 인자로", ["x = un2(1, abi.decode(enc(), (uint256)));"], False), ("값이 없는 식 문장", ["x = 3;", "x;", "std;"], True),
     # storage struct 의 struct·배열 멤버에 통째로 대입(I69)
     ("멤버 배열을 새로", ["sb.items = new uint256[](3);", "x = sb.items.length;"], True), ("옛 내용이 남지 않음", ["sb.items = new uint256[](3);", "sb.items = new uint256[](1);", "x = sb.items.length;"], True),
     ("멤버 struct", ["sb.p = P(4);", "x = sb.p.n;"], True), ("포인터를 거쳐", ["B storage r = sb;", "r.p = P(5);", "x = sb.p.n;"], True), ("mapping 안의 멤버", ["mb[i].p = P(6);", "x = mb[i].p.n;"], True),
     ("memory 의 복사", ["uint256[] memory q = new uint256[](2);", "q[1] = 8;", "sb.items = q;", "q[1] = 9;", "x = sb.items[1];"], True), ("storage 의 복사", ["std = [1, 2];", "sb.items = std;", "std[0] = 5;", "x = sb.items[0] * 10 + sb.items.length;"], True),
     ("튜플로 멤버에", ["(sb.p, x) = (P(3), 1);", "x = sb.p.n;"], True), ("넣은 뒤 push", ["sb.items = new uint256[](1);", "sb.items.push(7);", "x = sb.items.length * 10 + sb.items[1];"], True), ("호출 결과의 멤버", ["bx().p = P(4);", "x = sb.p.n;"], True),
     ("반복하며 넣기", ["for (uint256 j = 0; j < 3; ++j) {", "    sb.p = P(j);", "}", "x = sb.p.n;"], False),
     ("calldata 에서", ["sb.items = xs;", "x = sb.items.length * 100 + sb.items[1];"], False), ("함수의 반환에서", ["sb.items = arrOf(2);", "x = sb.items.length * 10 + sb.items[0];"], True), ("고정 배열 멤버", ["sb.fx = [uint256(3), 4];", "x = sb.fx[0] * 10 + sb.fx[1];"], True),
     ("리터럴을 고정 배열 멤버에", ["sb.fx = [3, 4];", "sb.fx[0] += 300;", "x = sb.fx[0];"], True), ("글 멤버", ['sb.nm = "ab";', "x = bytes(sb.nm).length;"], False), ("bytes 멤버", ["sb.by = d;", "x = sb.by.length;"], False), ("bytes 의 한 칸", ["sb.by = d;", "sb.by[0] = 0x07;", "x = sb.by.length;"], False),
     ("세 단", ["qq.b.p = P(6);", "x = qq.b.p.n;"], True), ("겹친 mapping", ["mq[1][2].b.items = arrOf(3);", "x = mq[1][2].b.items[0];"], True), ("포인터의 안쪽", ["Q storage r = qq;", "r.b.items = arrOf(4);", "x = qq.b.items.length;"], True),
     ("struct 안의 struct 를 통째로", ["sb.p = P(8);", "sb.items = arrOf(2);", "qq.b = sb;", "sb.p.n = 1;", "x = qq.b.p.n * 10 + qq.b.items.length;"], True), ("한 갈래에서만", ["sb.p = P(1);", "if (i > 0) {", "    sb.p = P(2);", "}", "x = sb.p.n;"], False),
     ("부른 함수의 storage 파라미터로", ["setp(sb, 7);", "x = sb.p.n;"], True),
     # index 를 모르는 자리 — 두 칸 모두 옛 값이거나 새 값이다
     ("모르는 index 의 멤버, 첫 칸", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "sa[i].p = P(9);", "x = sa[0].p.n;"], False), ("모르는 index 의 멤버, 둘째 칸", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "sa[i].p = P(9);", "x = sa[1].p.n;"], False), ("모르는 index 의 멤버, 두 칸", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "sa[i].p = P(9);", "x = sa[0].p.n * 10 + sa[1].p.n;"], False),
     ("모르는 index, 그 칸을 다시 읽음", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "sa[i].p = P(9);", "x = sa[i].p.n;"], True), ("모르는 index 의 배열 멤버", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "sa[0].items = arrOf(3);", "sa[i].items = arrOf(2);", "x = sa[0].items.length;"], False),
     ("모르는 mapping 키", ["mb[0].p = P(1);", "mb[1].p = P(2);", "mb[i].p = P(9);", "x = mb[0].p.n * 10 + mb[1].p.n;"], False), ("호출로 정한 index", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "c = 0;", "sa[bump()].p = P(9);", "x = sa[1].p.n * 10 + c;"], True),
     ("반복하며 모든 칸", ["delete sa;", "sa.push();", "sa.push();", "sa[0].p = P(1);", "sa[1].p = P(2);", "for (uint256 j = 0; j < sa.length; ++j) {", "    sa[j].p = P(j + 5);", "}", "x = sa[0].p.n * 10 + sa[1].p.n;"], False),
     # (I70) 같은 함수가 돌려준 두 참조 — 인자가 다르면 다른 자리, 같으면 같은 자리
     ("다른 자리의 두 참조", [J, "P storage d = ptr(i);", "P storage e = ptr(j);", "d.n = 1;", "e.n = 2;", "x = d.n;"], False), ("같은 자리의 두 참조", ["P storage d = ptr(i);", "P storage e = ptr(i);", "d.n = 1;", "e.n = 2;", "x = d.n;"], True),
     ("호출로 쓰고 다른 호출로 읽음", [J, "ptr(i).n = 1;", "ptr(j).n = 2;", "x = ptr(i).n;"], False), ("호출로 쓰고 같은 호출로 읽음", ["ptr(i).n = 1;", "x = ptr(i).n;"], True), ("호출로 쓰고 직접 읽음", ["ptr(i).n = 1;", "x = sn[i].n;"], True),
     ("읽기만 두 번", [J, "sn[0].n = 1;", "sn[1].n = 2;", "require(ptr(i).n > 0);", "if (ptr(0).n == 1) {", "    x = ptr(j).n * 10 + ptr(i).n;", "}"], False), ("좁힌 뒤 다른 자리", [J, "sn[0].n = 1;", "sn[1].n = 2;", "if (ptr(i).n == 1) {", "    x = ptr(j).n;", "} else {", "    x = ptr(j).n + 5;", "}"], False),
     ("부른 뒤 index 를 바꿈", ["uint256 k = i;", "P storage d = ptr(k);", "sn[0].n = 1;", "sn[1].n = 1;", "k = 1 - k;", "sn[k].n = 9;", "x = d.n;"], False), ("인자가 상태변수이고 그 함수가 바꿈", ["c = i;", "sn[1].n = 3;", "sn[2].n = 4;", "ptr(c).n = 7;", "x = sn[c].n;"], False),
     ("한 문장의 두 자리", [J, "(ptr(i).n, ptr(j).n) = (1, 2);", "x = ptr(i).n * 10 + ptr(j).n;"], False), ("참조를 거쳐 돌려줌", [J, "P storage d = ptr2(i);", "P storage e = ptr2(j);", "d.n = 1;", "e.n = 2;", "x = d.n;"], False), ("이름 있는 반환", [J, "P storage d = ptr3(i);", "P storage e = ptr3(j);", "d.n = 1;", "e.n = 2;", "x = d.n;"], False),
     ("반복하며 받음", ["for (uint256 k = 0; k < 2; ++k) {", "    P storage d = ptr(k);", "    d.n = k + 1;", "}", "x = sn[0].n;"], False),
     # (I71) 실행을 끝내는 문장 뒤의 죽은 문장
     ("return 뒤의 문장", ["x = 1;", "if (i > 0) {", "    return;", "    x = 2;", "}", "x = x + 10;"], False), ("마지막 return 뒤", ["x = 4;", "return;", "x = 9;", "x += 1;"], True), ("return 뒤의 if", ["x = 4;", "return;", "if (i > 0) {", "    x = 5;", "} else {", "    x = 6;", "}"], True),
     ("break 뒤", ["x = 0;", "for (uint256 k = 0; k < 3; ++k) {", "    x = x + 1;", "    break;", "    x = 50;", "}"], False), ("continue 뒤", ["c = 0;", "x = 0;", "for (uint256 k = 0; k < 2; ++k) {", "    c = 1;", "    continue;", "    c = 50;", "}", "x = c;"], False),
     ("revert 뒤", ["x = 1;", "if (i > 5) {", "    revert();", "    x = 2;", "}"], True), ("do 안의 break 뒤", ["x = 0;", "do {", "    x = 3;", "    break;", "    x = 50;", "} while (x < 9);"], True),
     ("반복하며 받고 index 를 올린 뒤 씀", ["uint256 k = i;", "sn[2].n = 5;", "while (k < 2) {", "    P storage d = ptr(k);", "    k = k + 1;", "    d.n = k;", "}", "x = sn[1].n * 10 + sn[2].n;"], False),
     ("두 갈래에서 받은 참조", [J, "sn[0].n = 3;", "sn[1].n = 4;", "P storage d = ptr(i);", "if (j > 0) {", "    d = ptr(j);", "}", "d.n = 8;", "x = sn[0].n * 10 + sn[1].n;"], False), ("두 갈래에서 받아 읽음", [J, "sn[0].n = 3;", "sn[1].n = 4;", "P storage d = sn[0];", "if (i > 0) {", "    d = ptr(j);", "} else {", "    d = ptr(j);", "}", "x = d.n;"], False),
     ("두 단계를 거쳐 같은 자리", ["P storage d = ptr2(i);", "d.n = 6;", "x = ptr2(i).n;"], True), ("return 뒤의 for", ["x = 4;", "if (i > 0) {", "    return;", "    for (uint256 k = 0; k < 2; ++k) {", "        x = x + 1;", "    }", "    x = 7;", "}", "x = x + 10;"], False),
     ("반복 안의 갈래에서 break 뒤", ["x = 0;", "for (uint256 k = 0; k < 3; ++k) {", "    if (k == i) {", "        break;", "        x = 50;", "    }", "    x = x + 1;", "}"], False)]
WANT = [[2, 2], [5, 6], [4, 2], [7, None], [300, 200], [3, 4], [9, 9], [28, 28], [50, 51], [6, 6], [46, 46], [301, 301], [409, 409], [12, 12], [20, 20], [3, 3], [1, 1], [1, 1], [2, 2], [4, 4], [1, 1], [7, 7], [2, 2], [7, None], [2, 2], [20, 20], [20, 20], [3, 2], [3, 3], [2, 2], [7, None], [7, None], [20, 30], [30, 30], [7, None], [1, 1], [7, 7], [0, 1], [3, 13], [70, 70], [123, 123], [5, 5], [5, 5], [2, 3], [6, 6], [4, 4], [61, 61], [5, 5], [12, 12], [40, 40], [7, 7], [1, 1], [8, 8], [6, 6], [1, 1], [0, 0], [1, 1], [4, 4], [0, 0], [42, 42], [9, 9], [0, 0], [151, 151], [1, 1], [34, 34], [3, 3], [12, 12], [2, 7], [3, 3], [17, 71], [1, 1], [103, 103], [203, 103], [3, 203], [7, 6], [2, 7], [203, 303], [0, 1], [0, 1], [5, 5], [1, 1], [5, 5], [3, 3], [3, 3], [1, 1], [4, 4], [5, 5], [6, 6], [8, 8], [12, 12], [3, 3], [27, 27], [4, 4], [2, 2], [320, 320], [22, 22], [34, 34], [303, 303], [2, 2], [5, 5], [5, 5], [6, 6], [3, 3], [4, 4], [82, 82], [1, 2], [7, 7], [9, 1], [2, 9], [92, 19], [9, 9], [2, 3], [92, 19], [91, 91], [56, 56], [1, 1], [2, 2], [1, 1], [1, 1], [1, 1], [21, 12], [2, 6], [1, 1], [3, 4], [12, 12], [1, 1], [1, 1], [1, 1], [11, 1], [4, 4], [4, 4], [1, 1], [1, 1], [1, 1], [3, 3], [25, 25], [38, 38], [4, 3], [6, 6], [14, 4], [0, 1]]      # forge — [i=0, i=1], None = 되돌린다
# 자기 호출 안의 칸 — (부르는 꼴, 안쪽 본문, 있어야 하는 칸, 들어갈 값, 나갈 값). self = 이 컨트랙트, s = 부른 사람
T = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface II {
    function inner(uint256 a) external;
}
interface Tok {
    function balanceOf(address a) external view returns (uint256);
}
contract C {
    mapping(address => uint256) bal;
    uint256 x;
    Tok tok;
    modifier mm(address a) {
        x = bal[a];
        _;
    }
    function _msgSender() internal view returns (address) {
        return msg.sender;
    }
    function deep() public {
        bal[msg.sender] += 1;
    }
    function inner(uint256 a) public %s{
        %s
    }
    function f() public {
        bal[msg.sender] += 1;
        %s
    }
}
"""
SELF = [("this", "", "bal[msg.sender] -= a;", "this.inner(2);", 8), ("자기 캐스트", "", "bal[msg.sender] -= a;", "II(address(this)).inner(2);", 8), ("지역변수", "", "address q = msg.sender;\n        bal[q] -= a;", "this.inner(2);", 8),
        ("_msgSender", "", "bal[_msgSender()] -= a;", "this.inner(2);", 8), ("겹친 자기 호출", "", "this.deep();", "this.inner(2);", 11), ("수식어 인자", "mm(msg.sender) ", "bal[msg.sender] = x - a;", "this.inner(2);", 8)]


def source(ls, test=None):
    s = H + "".join("        %s\n" % l for l in ls) + "    }\n"
    if test is None:
        return s + "}\n"
    s = s.replace("contract C is Base {", "contract G%d is Base {" % test)
    s += "    event O(uint256 v);\n    function out() external {\n        emit O(x);\n    }\n}\ncontract Run%d {\n" % test
    for k in (0, 1):
        s += "    function test_%d() public {\n        uint256[] memory q = new uint256[](3);\n        q[0] = 10;\n        q[1] = 20;\n        q[2] = 30;\n        G%d g = new G%d();\n        g.f(%d, q, hex\"0102030405\");\n        g.out();\n    }\n" % (k, test, test, k)
    return s + "}\n"


def read_forge(p):
    got = {}
    for b in re.split(r"\nRan \d+ tests? for ", pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))[1:]:
        k = int(re.search(r":Run(\d+)", b)[1])
        for one in re.split(r"\n(?=\[(?:PASS|FAIL))", b.split("\nSuite result")[0])[1:]:
            v = re.search(r"emit O\(v: (\d+)", one)
            got.setdefault(k, {})[int(re.search(r"\] test_(\d)\(\)", one)[1])] = int(v[1]) if one.startswith("[PASS") else None
    return [[got[k][0], got[k][1]] for k in range(len(S))]


def run(src, values=None):
    import engine_api
    from Dependencies.main import slice_solidity
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func="f")
        keys = sorted(x.key for x in s.structure(contract="C", func="f").debug_slots)
        ev = s.evaluate(values or {}, contract="C", func="f")
    return keys, next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state


def main():
    fails = 0
    for (nm, ls, exact), want in zip(S, WANT):
        try:
            keys, st = run(source(ls))
            got = st.get("x")
            m = re.fullmatch(r"\[(\d+),(\d+)\]", str(got))
            ok = bool(m) and all(w is None or int(m[1]) <= w <= int(m[2]) for w in want) and (not exact or m[1] == m[2])
            ok = ok and not any("\x1e" in k for k in [*keys, *st])          # 숨은 이름이 밖에 보이지 않는다
        except Exception as e:                          # noqa: BLE001
            got, ok = "%s: %s" % (type(e).__name__, str(e)[:170]), False
        fails += not ok
        print("%s %s: 엔진 %s, 실제 %s" % ("PASS" if ok else "FAIL", nm, got, want))
    iv = lambda n: {"t": "interval", "lo": str(n), "hi": str(n)}
    for nm, mod, inner, call, self_after in SELF:
        try:
            keys, st = run(T % (mod, inner, call), {"bal[msg.sender]": iv(5), "bal[address(this)]": iv(10), "msg.sender": {"t": "address", "id": 77}})
            got = [st.get(k) for k in sorted(st) if k.startswith("bal[")]
            ok = {"bal[msg.sender]", "bal[address(this)]"} <= set(keys) and sorted(str(v) for v in got) == sorted(["[6,6]", "[%d,%d]" % (self_after, self_after)])
            got = [keys, {k: v for k, v in st.items() if k.startswith("bal[")}]
        except Exception as e:                          # noqa: BLE001
            got, ok = "%s: %s" % (type(e).__name__, str(e)[:170]), False
        fails += not ok
        print("%s 자기 호출의 칸, %s: %s" % ("PASS" if ok else "FAIL", nm, got))
    n = len(S) + len(SELF)
    print("ALL PASSED %d" % n if not fails and len(S) == len(WANT) else "FAILED %d / %d (기대값 %d)" % (fails, n, len(WANT)))
    return 1 if fails or len(S) != len(WANT) else 0


if __name__ == "__main__":
    if "--forge" in sys.argv:
        t = pathlib.Path(sys.argv[2]) / "test"; t.mkdir(parents=True, exist_ok=True)
        for k, c in enumerate(S):
            (t / ("G%d.t.sol" % k)).write_text(source(c[1], k), encoding="utf-8")
    elif "--read" in sys.argv:
        print(read_forge(sys.argv[2]))
    else:
        sys.exit(main())
