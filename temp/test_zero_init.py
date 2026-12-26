"""0 에서 시작하는 것과 배열에서 빠진 칸: 이름 있는 반환(KNOWN_ISSUES I86), 인자 없는 push() 의 새 칸(I88), 빠진 칸을 가리키는 참조(I90), 모르는
index 로 고른 배열의 push·pop(I91) (2026-12-19).
기대값은 forge 실측(solc 0.8.38, i = 0·1, cc = false·true). 입력은 모두 모름으로 돌린다.
"=" 엔진의 범위가 실제 값의 범위와 같다 · ">" 실제 값을 모두 담는다. "미지원" 오류는 없어야 한다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_zero_init.py   (엔진을 바꾸려면 IQDEBUG_ROOT)
--forge FILE: 실제 값을 뽑을 시험 소스"""
import contextlib, io, os, re, sys
ROOT = os.environ.get("IQDEBUG_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# 이름 있는 반환: 이름, returns 안의 글, 몸, 실제 값, 판정
NAMED = [
    ('struct 정수', 'T memory t', 'out = t.a;', [0], '='),
    ('struct 주소', 'T memory t', 'out = t.w == address(0) ? 1 : 2;', [1], '='),
    ('struct bytes32', 'T memory t', 'out = t.h == bytes32(0) ? 1 : 2;', [1], '='),
    ('struct bool', 'T memory t', 'out = t.b ? 1 : 2;', [2], '='),
    ('struct enum', 'T memory t', 'out = uint256(t.k);', [0], '='),
    ('struct 안 struct', 'T memory t', 'out = t.p.n;', [0], '='),
    ('struct 안 고정 배열', 'T memory t', 'out = t.fx[1];', [0], '='),
    ('struct 안 동적 배열 길이', 'T memory t', 'out = t.dy.length;', [0], '='),
    ('부른 함수의 struct 반환', '', 'T memory q = g();\n        out = q.a;', [5], '='),
    ('부른 함수를 두 번', '', 'T memory q = g();\n        q.a = 9;\n        T memory r = g();\n        out = r.a;', [5], '='),
    ('부른 함수의 두 반환', '', '(P memory q, uint256 z) = two();\n        out = q.n + z;', [0], '='),
    ('부른 함수의 이름 없는 struct 반환(섞임)', '', '(P memory q, uint256 z) = mix();\n        out = q.n + z;', [3], '='),
    ('동적 배열 길이', 'uint256[] memory t', 'out = t.length;', [0], '='),
    ('고정 배열 uint', 'uint256[3] memory t', 'out = t[1];', [0], '='),
    ('고정 배열 address', 'address[3] memory t', 'out = t[1] == address(0) ? 1 : 2;', [1], '='),
    ('고정 배열 bytes32', 'bytes32[3] memory t', 'out = t[1] == bytes32(0) ? 1 : 2;', [1], '='),
    ('고정 배열 struct', 'P[3] memory t', 'out = t[1].n;', [0], '='),
    ('고정 배열 enum', 'K[3] memory t', 'out = uint256(t[1]);', [0], '='),
    ('고정 배열 2차', 'uint256[2][3] memory t', 'out = t[1][1];', [0], '='),
    ('고정 배열 안 동적 배열', 'uint256[][3] memory t', 'out = t[1].length;', [0], '='),
    ('interface', 'I1 t', 'out = address(t) == address(0) ? 1 : 2;', [1], '='),
    ('contract 타입', 'C t', 'out = address(t) == address(0) ? 1 : 2;', [1], '='),
    ('enum', 'K t', 'out = uint256(t);', [0], '='),
    ('string 길이', 'string memory t', 'out = bytes(t).length;', [0], '>'),
    ('지역 struct(견줌)', '', 'T memory t;\n        out = t.p.n + t.dy.length + uint256(t.k);', [0], '='),
    ('지역 interface(견줌)', '', 'I1 t;\n        out = address(t) == address(0) ? 1 : 2;', [1], '=')]
NAMED_HEAD = """interface I1 {
    function q() external;
}
contract C {
    enum K {
        A,
        B
    }
    struct P {
        uint256 n;
    }
    struct T {
        uint256 a;
        address w;
        bytes32 h;
        bool b;
        K k;
        P p;
        uint256[2] fx;
        uint256[] dy;
    }
    struct M {
        uint256 a;
        mapping(uint256 => uint256) mm;
    }
    uint256 public out;
    uint256[] public arr;
    address[] public who;
    T[] public ts;
    P[] public ps;
    M[] public ms;
    uint256[][] public nest;
    function g() internal pure returns (T memory t) {
        t.a = t.a + 5;
    }
    function two() internal pure returns (P memory p, uint256 z) {
        z = p.n;
    }
    function mix() internal pure returns (P memory, uint256 z) {
        z = 3;
    }
"""


def named_src(ks):
    return NAMED_HEAD + "".join("    function f%d(uint256 i, bool cc) public%s {\n        %s\n    }\n" % (k, " returns (%s)" % NAMED[k][1] if NAMED[k][1] else "", NAMED[k][2]) for k in ks) + "}\n"


# push()·pop·빠진 칸: 이름, 몸, 실제 값(-1 = 되돌림), 판정
PUSH = [
    ('확실하지 않은 참조로 쓰고 push()',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[i];\nps.pop();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [0, 5], '>'),
    ('확실하지 않은 참조, 쓰지 않음',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[i];\nps.pop();\nps.push();\nout = ps[1].n + p.n * 0;',
     [0], '='),
    ('안에 남는 참조',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[0];\nps.pop();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [0], '='),
    ('참조 없음',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nps.pop();\nps.push();\nout = ps[1].n;',
     [0], '='),
    ('부른 함수가 pop, 부른 쪽이 참조',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\npopIt();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('부른 함수가 pop, 참조를 push() 뒤에 씀',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\npopIt();\nps.push();\nout = ps[1].n + p.n * 0;',
     [0], '='),
    ('참조를 인자로 받은 함수가 pop',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\npopAnd(ps[1]);\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('반복문 안의 pop 과 push()',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nfor (uint256 j = 0; j < 2; j++) {\np.n = 5;\nps.pop();\nps.push();\n}\nout = ps[1].n;',
     [0], '>'),
    ('반복문, 쓰기가 pop 뒤',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[0];\nfor (uint256 j = 0; j < 2; j++) {\np = ps[j];\nps.pop();\np.n = 5;\nps.push();\n}\nout = ps[1].n;',
     [5], '>'),
    ('한 갈래에서만 pop',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nif (cc) {\nps.pop();\n}\np.n = 5;\nif (cc) {\nps.push();\n}\nout = ps[1].n;',
     [5], '>'),
    ('delete arr',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\ndelete ps;\np.n = 5;\nps.push();\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('delete, 확실하지 않음',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[i];\ndelete ps;\np.n = 5;\nps.push();\nps.push();\nout = ps[1].n;',
     [0, 5], '>'),
    ('배열 안의 배열, 안쪽 참조',
     'delete nest;\nnest.push();\nnest[0].push(3);\nuint256[] storage q = nest[0];\nnest.pop();\nq.push(9);\nnest.push();\nout = nest[0].length;',
     [1], '='),
    ('배열 안의 배열, 안쪽 원소',
     'delete nn;\nnn.push();\nnn[0].push(P(3));\nP storage p = nn[0][0];\nnn.pop();\np.n = 5;\nnn.push();\nnn[0].push();\nout = nn[0][0].n;',
     [5], '='),
    ('struct 안의 배열',
     'delete st.items;\nst.items.push(P(3));\nP storage p = st.items[0];\nst.items.pop();\np.n = 5;\nst.items.push();\nout = st.items[0].n;',
     [5], '='),
    ('struct 를 delete',
     'delete st;\nst.items.push(P(3));\nP storage p = st.items[0];\ndelete st;\np.n = 5;\nst.items.push();\nout = st.items[0].n;',
     [5], '='),
    ('다른 이름의 배열 참조로 pop',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nP[] storage q = ps;\nq.pop();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('통째 대입으로 짧아짐',
     'uint256[] memory m = new uint256[](1);\ndelete nest;\nnest.push();\nnest.push();\nnest[1].push(4);\nuint256[] storage q = nest[1];\nuint256[][] memory e = new uint256[][](1);\nnest = e;\nq.push(9);\nnest.push();\nout = nest[1].length;',
     [1], '='),
    ('떠 있는 참조로 읽기만(확실하지 않음)',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[i];\nps.pop();\nout = p.n;',
     [0, 1], '='),
    ('부른 함수가 pop, 읽기만',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\npopIt();\nout = p.n + 1;',
     [1], '='),
    ('선택자 칸: arr[i] 를 읽고 pop, push(7)',
     'require(i <= 1);\ndelete arr;\narr.push(1);\narr.push(2);\nuint256 x = arr[i];\narr.pop();\narr.push(7);\nout = arr[i];',
     [1, 7], '='),
    ('선택자 칸: arr[i] 를 읽고 pop, push()',
     'require(i <= 1);\ndelete arr;\narr.push(1);\narr.push(2);\nuint256 x = arr[i];\narr.pop();\narr.push();\nout = arr[i];',
     [0, 1], '>'),
    ('길이가 1..2, 옛 칸',
     'delete arr;\narr.push(1);\narr.push(2);\nif (cc) {\narr.pop();\n}\narr.push();\nout = arr[arr.length - 1];',
     [0], '>'),
    ('길이가 1..2 로 되었다가 하나로',
     'delete arr;\narr.push(1);\narr.push(2);\nif (cc) {\narr.pop();\n}\nrequire(arr.length == 1);\narr.push();\nout = arr[1];',
     [-1, 0], '>'),
    ('길이를 모르는 배열',
     'arr.push();\nout = arr[arr.length - 1];',
     [0], '>'),
    ('함수의 storage 인자(부른 함수)',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nviaParam(ps[1]);\nout = ps[1].n;',
     [5], '='),
    ('this.ext() 가 pop',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nthis.ext();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('this.ext() 가 pop, 참조를 쓰지 않음',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nthis.ext();\nps.push();\nout = ps[1].n + p.n * 0;',
     [0], '='),
    ('삼항으로 고른 참조',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = cc ? ps[0] : ps[1];\nps.pop();\np.n = 5;\nps.push();\nout = ps[1].n;',
     [0, 5], '='),
    ('delete ss[i] 안의 배열',
     'require(i <= 1);\ndelete ss;\nss.push();\nss.push();\nss[0].items.push(P(3));\nP storage p = ss[0].items[0];\ndelete ss[i];\np.n = 5;\nif (i == 0) {\nss[0].items.push();\n}\nout = ss[0].items[0].n;',
     [5], '>'),
    ('ss[0] = 새 struct',
     'delete ss;\nss.push();\nss[0].items.push(P(3));\nP[] storage q = ss[0].items;\nP storage p = ss[0].items[0];\nss[0] = ss[1 - 1 + ss.length - 1];\np.n = 6;\nout = q[0].n;',
     [6], '='),
    ('storage 배열끼리의 대입',
     'delete arr;\narr.push(1);\narr.push(2);\ndelete nest;\nnest.push();\nnest[0] = arr;\nuint256[] storage q = nest[0];\ndelete arr;\nnest[0] = arr;\nq.push();\nout = nest[0][0];',
     [0], '='),
    ('struct 배열의 storage 대입',
     'delete s2;\ndelete st;\nst.items.push(P(3));\nP storage p = st.items[0];\nst = s2;\np.n = 5;\nst.items.push();\nout = st.items[0].n;',
     [5], '='),
    ('수준마다 다른 상태변수(안전)',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\ndelete arr;\narr.push(4);\nuint256[] storage q = arr;\nps.pop();\nps.push();\nout = ps[1].n + q[0];',
     [4], '='),
    ('부른 함수가 pop 과 push()',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\npopPush();\nout = ps[1].n;',
     [0], '='),
    ('modifier 가 참조를 쥠',
     '@hold\nps.pop();',
     [5], '='),
    ('안의 mapping',
     'delete ms;\nms.push();\nms[0].mm[1] = 7;\nms.pop();\nms.push();\nout = ms[0].mm[1];',
     [7], '='),
    ('길이를 아는 uint',
     'delete arr;\narr.push();\nout = arr[0];',
     [0], '='),
    ('안의 배열의 길이',
     'delete nest;\nnest.push();\nout = nest[0].length;',
     [0], '='),
    ('struct 의 안쪽',
     'delete ss;\nss.push();\nout = ss[0].a + ss[0].items.length;',
     [0], '='),
    ('길이가 1..2 인 배열의 아는 칸',
     'delete arr;\narr.push(1);\nif (cc) {\narr.push(2);\n}\narr.push();\nout = arr[0];',
     [1], '='),
    ('push() 를 두 번',
     'delete arr;\narr.push();\narr.push();\nout = arr[0] + arr[1];',
     [0], '='),
    ('g1 좁은 원소를 짧은 배열로 바꿈',
     'delete u8s;\nu8s.push(1);\nu8s.push(2);\nu8s.push(3);\nuint8[] memory s = new uint8[](1);\ns[0] = 9;\nu8s = s;\nu8s.push();\nout = u8s[1];',
     [0], '='),
    ('g2 같은 길이의 통째 대입 뒤에도 남음',
     'delete qs;\nqs.push(P(7));\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nps.pop();\np.n = 5;\nps = qs;\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('g3 긴 대입이 덮음',
     'delete qs;\nqs.push(P(7));\nqs.push(P(8));\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nps.pop();\np.n = 5;\nps = qs;\nps.pop();\nps.push();\nout = ps[1].n;',
     [0], '='),
    ('g4 delete 는 길이 안만 지움',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nps.pop();\np.n = 5;\ndelete ps;\nps.push();\nps.push();\nout = ps[1].n;',
     [5], '='),
    ('g5 안쪽 배열이 남은 칸에 push(v), 길이',
     'delete ts;\nts.push();\nts[0].xs.push(3);\nts[0].xs.push(4);\nX storage q = ts[0];\nts.pop();\nq.xs.push(6);\nX memory v;\nv.a = 1;\nts.push(v);\nts[0].xs.push();\nout = ts[0].xs.length;',
     [1], '='),
    ('g5 안쪽 배열이 남은 칸에 push(v), 값',
     'delete ts;\nts.push();\nts[0].xs.push(3);\nts[0].xs.push(4);\nX storage q = ts[0];\nts.pop();\nq.xs.push(6);\nX memory v;\nv.a = 1;\nts.push(v);\nts[0].xs.push();\nout = ts[0].xs[0];',
     [0], '='),
    ('g6 안쪽 배열이 남은 칸에 push()',
     'delete ts;\nts.push();\nX storage q = ts[0];\nts.pop();\nq.xs.push(6);\nts.push();\nout = ts[0].xs.length * 100 + ts[0].xs[0];',
     [106], '='),
    ('g7 빠진 바깥 칸의 안쪽 배열에 push',
     'delete nest;\nnest.push();\nnest[0].push(3);\nuint256[] storage q = nest[0];\nnest.pop();\nq.push(8);\nnest.push();\nout = nest[0].length * 100 + nest[0][0];',
     [108], '='),
    ('g8 빠진 칸의 참조를 오른쪽에 쓰는 대입',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nps.pop();\np.n = 5;\nps[0] = p;\nout = ps[0].n;',
     [5], '='),
    ('길이 2 와, pop 뒤 5 를 쓴 길이 1 의 합류, 다시 pop',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nif (cc) {\nps.pop();\np.n = 5;\n}\nps.pop();\nout = p.n;',
     [0, 5], '>'),
    ('같은 합류 뒤 push()',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nif (cc) {\nps.pop();\np.n = 5;\n}\nps.push();\nout = ps[1].n;',
     [2, 5], '>'),
    ('글자 그대로의 index 로 묶은 참조를 인자로',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nviaParam(ps[1]);\nout = ps[1].n;',
     [5], '='),
    ('모르는 참조로 쓴 것이 arr[i] 칸에 보임',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(2));\nps.push(P(3));\nuint256 x = ps[i].n;\nps.pop();\nP storage p = ps[1];\np.n = 9;\nout = ps[i].n + x * 0;',
     [1, 9], '>'),
    ('반복문에서 pop 뒤 참조로 씀',
     'delete arr2;\narr2.push();\narr2.push();\narr2.push();\nfor (uint256 j = 0; j < 2; j++) {\nuint256[] storage q = arr2[arr2.length - 1];\narr2.pop();\nq.push(j);\n}\narr2.push();\nout = arr2[arr2.length - 1].length;',
     [1], '>'),
    ('try 실패 뒤의 되돌림',
     'delete ps;\nps.push(P(1));\nP storage p = ps[0];\ntry this.popFail() {\nout = 1;\n} catch {\np.n = p.n + 5;\nout = ps[0].n;\n}',
     [6], '='),
    ('nest[i].push(9), nest[0].length',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nnest[i].push(9);\nout = nest[0].length;',
     [1, 2], '='),
    ('nest[i].pop(), nest[0].length',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nnest[i].pop();\nout = nest[0].length;',
     [0, 1], '='),
    ('nest[i].push(9), nest[0] 의 마지막',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nnest[i].push(9);\nout = nest[0][nest[0].length - 1];',
     [1, 9], '>'),
    ('q = nest[i]; q.push(9)',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nuint256[] storage q = nest[i];\nq.push(9);\nout = nest[0].length;',
     [1, 2], '='),
    ('q = nest[i]; q.pop()',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nuint256[] storage q = nest[i];\nq.pop();\nout = nest[0].length;',
     [0, 1], '='),
    ('m[x].push(9), m[1].length',
     'delete m[1];\ndelete m[2];\nm[1].push(1);\nm[2].push(1);\nrequire(i <= 1);\nuint256 x = i + 1;\nm[x].push(9);\nout = m[1].length;',
     [1, 2], '='),
    ('m[x].pop(), m[1].length',
     'delete m[1];\ndelete m[2];\nm[1].push(1);\nm[2].push(1);\nrequire(i <= 1);\nuint256 x = i + 1;\nm[x].pop();\nout = m[1].length;',
     [0, 1], '='),
    ('nest[0].push(9) 뒤 nest[i]',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nuint256 y = nest[i].length;\nnest[0].push(9);\nout = nest[i].length + y * 0;',
     [1, 2], '='),
    ('nest[0].pop() 뒤 nest[i]',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nuint256 y = nest[i].length;\nnest[0].pop();\nout = nest[i].length + y * 0;',
     [0, 1], '='),
    ('조건: 안인지 밖인지 모르는 참조, 두 갈래',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nif (p.n > 2) {\nout = p.n * 10 + ps[0].n;\n} else {\nout = p.n * 100 + ps[0].n;\n}',
     [1, 101], '>'),
    ('조건: 좁힌 뒤 배열을 이름으로 읽음',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nps.push();\nif (p.n > 0) {\nout = ps[0].n * 10 + ps[1].n + 1;\n}',
     [0, 11], '>'),
    ('조건: 쓴 뒤의 갈래',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\np.n = 7;\nif (p.n == 7) {\nout = 1;\n} else {\nout = 2;\n}',
     [1], '>'),
    ('조건: require',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nrequire(p.n < 1);\nps.push();\nout = p.n * 10 + ps[0].n;',
     [-1, 1], '>'),
    ('조건: while',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nwhile (p.n < 4) {\np.n += 1;\n}\nps.push();\nout = p.n * 100 + ps[0].n * 10 + ps[1].n;',
     [414, 440], '>'),
    ('조건: 삼항식',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nout = p.n > 0 ? p.n * 10 + ps[0].n : 5;',
     [5, 11], '>'),
    ('조건: 부른 함수 안',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nout = judge(p) * 10 + ps[0].n;',
     [11, 91], '>'),
    ('조건: 부른 함수 안의 require',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nps.push(P(3));\nP storage p = ps[i];\nps.pop();\nneed(p);\nout = ps[0].n * 10 + p.n;',
     [-1, 11], '>'),
    ('조건: 밖이 확실한 칸',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nps.pop();\np.n = cc ? 7 : 3;\nif (p.n > 5) {\nps.push();\nout = ps[1].n;\n}',
     [0, 7], '>'),
    ('조건: 다른 참조로 같은 칸을 봄',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nrequire(i <= 1);\nP storage p = ps[i];\nP storage r = ps[1];\nps.pop();\np.n = 6;\nif (p.n > 5) {\nout = r.n * 10 + ps[0].n;\n}',
     [6, 61], '>'),
    ('조건: 빼기 없이 반복문 안의 push',
     'delete ps;\nps.push(P(1));\nps.push(P(2));\nP storage p = ps[1];\nfor (uint256 j = 0; j < 2; j++) {\nif (p.n > 2) {\nps.push(P(101));\n} else {\np.n = 3;\n}\n}\nout = ps.length * 10 + p.n;',
     [33], '>'),
    ('조건: && 와 안쪽 배열',
     'require(i <= 1);\ndelete nest;\nnest.push();\nnest.push();\nnest[0].push(1);\nnest[1].push(1);\nuint256[] storage q = nest[i];\nnest.pop();\nif (q.length > 0 && q[0] > 0) {\nq.push(5);\n}\nnest.push();\nout = nest[1].length * 10 + nest[0].length;',
     [1, 2], '>'),
    ('후보가 둘인 배열 참조에 push',
     'delete nest;\nnest.push();\nnest.push();\nuint256[] storage q = cc ? nest[0] : nest[1];\nq.push(4);\nout = nest[0].length;',
     [0, 1], '='),
    ('길이를 아는 배열, 범위 밖일 수 있는 참조',
     'require(i <= 1);\ndelete ps;\nps.push(P(1));\nP storage p = ps[i];\nout = p.n;',
     [-1, 1], '=')]
PUSH_HEAD = """contract C {
    struct P {
        uint256 n;
    }
    struct S {
        uint256 a;
        P[] items;
    }
    struct M {
        uint256 a;
        mapping(uint256 => uint256) mm;
    }
    uint256 public out;
    uint256[] arr;
    P[] ps;
    M[] ms;
    uint256[][] nest;
    P[][] nn;
    S st;
    S s2;
    S[] ss;
    struct X {
        uint256 a;
        uint256[] xs;
    }
    uint8[] u8s;
    P[] qs;
    X[] ts;
    uint256[][] arr2;
    mapping(uint256 => uint256[]) m;
    function judge(P storage p) internal view returns (uint256) {
        if (p.n > 0) {
            return p.n;
        }
        return 9;
    }
    function need(P storage p) internal view {
        require(p.n > 0);
    }
    function popFail() public {
        ps.pop();
        require(false);
    }
    modifier hold() {
        delete ps;
        ps.push(P(1));
        ps.push(P(2));
        P storage p = ps[1];
        _;
        p.n = 5;
        ps.push();
        out = ps[1].n;
    }
    function viaParam(P storage p) internal {
        ps.pop();
        p.n = 5;
        ps.push();
    }
    function ext() public {
        ps.pop();
    }
    function popPush() internal {
        ps.pop();
        ps.push();
    }
    function popIt() internal {
        ps.pop();
    }
    function popAnd(P storage p) internal {
        ps.pop();
        p.n = 5;
    }
"""


def push_src(ks):
    return PUSH_HEAD + "".join("    function f%d(uint256 i, bool cc) public%s {\n%s\n    }\n" % (
        k, " hold" if PUSH[k][1].startswith("@hold") else "", "\n".join("        " + l for l in PUSH[k][1].replace("@hold\n", "").split("\n"))) for k in ks) + "}\n"


# 대상 함수의 storage 인자(어느 칸인지 모름)와 본문을 펼치지 않는 호출 — 0 이라고 하면 안 되는 것과 0 이어야 하는 것
OWN_SRC = """abstract contract C {
    struct P {
        uint256 n;
    }
    struct Q {
        uint256 z;
    }
    struct H {
        P inner;
    }
    uint256 public out;
    P[] ps;
    H[] hs;
    P pv;
    Q qv;
    function two() internal {
        delete ps;
        ps.push(P(1));
        ps.push(P(2));
    }
    function t1(P storage p) internal {
        delete ps;
        ps.push(P(1));
        ps.pop();
        p.n = 5;
        ps.push();
        out = ps[0].n;
    }
    function t2(Q storage p) internal {
        delete ps;
        ps.push(P(1));
        ps.pop();
        p.z = 5;
        ps.push();
        out = ps[0].n;
    }
    function t3(P storage p) internal {
        delete hs;
        hs.push();
        hs.pop();
        p.n = 5;
        hs.push();
        out = hs[0].inner.n;
    }
    function t4(P[] storage list) internal {
        P storage p = ps[0];
        while (list.length > 0) {
            list.pop();
        }
        p.n = 5;
        list.push();
        out = list[0].n;
    }
    function hole() internal virtual;
    function look() internal view virtual returns (uint256);
    function rec(uint256 k) internal {
        if (k > 0) {
            ps.pop();
            rec(k - 1);
        }
    }
    function t5() public {
        hole();
        delete ps;
        ps.push();
        out = ps[0].n;
    }
    function t6() public {
        uint256 z = look();
        delete ps;
        ps.push();
        out = ps[0].n + z * 0;
    }
    function t7(uint256 k) public {
        rec(k);
        delete ps;
        ps.push();
        out = ps[0].n;
    }
    function t8() public {
        function() internal g = two;
        g();
        delete ps;
        ps.push();
        out = ps[0].n;
    }
    function w1() public {
        delete ps;
        ps.push(P(9));
        t1(ps[0]);
    }
    function w3() public {
        delete hs;
        hs.push();
        hs[0].inner.n = 9;
        t3(hs[0].inner);
    }
}
"""
# (2026-12-26, 27-20·27-72 사용자 결정 "응 그렇게 진행해줘"; 이어서 190 사용자 결정 "응 그렇게 미지원으로 하고 회귀에 같이 넣자") t1–t4 는 대상 함수 자신의
#   storage 참조 파라미터를 쓴다 — 입력과 상관없이 해석 전에 StorageParamUnbound 로 멈춘다(실험에서는 "지원 안 됨", 가리킬 곳 고르기는 지웠다).
#   예전 판정(0 이라고 하면 안 됨 / 0 이어야 함)의 뜻은 아래 w1·w3(callee 파라미터 묶기 — 지원)가 지킨다.
STOP = [("t1", ["p"]), ("t2", ["p"]), ("t3", ["p"]), ("t4", ["list"])]
OWN = [("t5", "구현 없는 함수", False), ("t6", "구현 없는 view 함수", True), ("t7", "재귀 호출", False), ("t8", "함수 포인터", False),
       ("w1", "원소 타입이 같은 storage 인자 — 대상 밖에서 ps[0] 을 넘김(t1 별칭, callee 파라미터 묶기)", False),
       ("w3", "원소 안의 struct 를 가리키는 storage 인자 — hs[0].inner 를 넘김(t3 별칭, callee 파라미터 묶기)", False)]
# 위치 입력을 준 실행: (함수, 파라미터, 위치, 예전 후보 틀, 이름, 예전 기대 "0 이어야 하는가"). (이어서 190) 이제 모두 StorageParamUnbound 로 멈춘다 —
#   아래 실제 값(OWN_EVM 의 t*:… 다섯)은 이어서 189 의 forge 실측 기록으로만 남긴다(--forge-own 소스가 같은 꼴을 그대로 만든다).
BIND = [("t1", "p", "ps[0]", "ps[]", "원소 타입이 같은 storage 인자 → ps[0](별칭)", False),
        ("t1", "p", "pv", "pv", "원소 타입이 같은 storage 인자 → pv(비별칭)", True),
        ("t2", "p", "qv", "qv", "원소 타입이 다른 storage 인자 → qv", True),
        ("t3", "p", "ps[0]", "ps[]", "원소 안의 struct 를 가리킬 수 있는 storage 인자 → ps[0](hs 와 비별칭)", True),
        ("t4", "list", "ps", "ps", "storage 인자인 배열 → ps(같은 타입의 참조 p = ps[0] 와 별칭)", False)]
# 실제 값(forge, --forge-own 이 만든 소스, solc 0.8.38): 이름 → out. 감싸개는 prep 뒤에 부른다(ps = [P(9)], hs = [H(P(9))], pv.n = qv.z = 9).
OWN_EVM = {"w1":5,"w3":5,"t1:ps[0]":5,"t1:pv":0,"t2:qv":0,"t3:ps[0]":0,"t4:ps":5}


def engine(src, func):
    """(출구의 out 의 [최소, 최대] | None(⊥) | "미지원 …")"""
    import engine_api
    from Dependencies.main import slice_solidity
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(src), contract="C", func=func)
            ev = s.evaluate({}, contract="C", func=func)
    except ValueError as e:
        if "미지원" in str(e):
            return "미지원"
        raise
    v = str(next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state["out"])
    return None if v == "⊥" else [int(x) for x in re.fullmatch(r"\[(-?\d+),(-?\d+)\]", v).groups()]


def engine_b(src, func, inputs):
    """(칸 열쇠 집합, 결과): 결과 = StorageParamUnbound | (출구 out 의 [최소, 최대] | None(⊥), 오류 글들)."""
    import engine_api
    from Dependencies.main import slice_solidity
    from Utils.Errors import StorageParamUnbound
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract="C", func=func)
        st = s.structure(contract="C", func=func)
        opts = {d.key for d in st.debug_slots}
        try:
            ev = s.evaluate(inputs, contract="C", func=func)
        except StorageParamUnbound as e:
            return opts, e
    errs = [d.message for d in ev.diagnostics if d.severity == "error"]
    v = str(next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state["out"])
    return opts, (None if v == "⊥" else [int(x) for x in re.fullmatch(r"\[(-?\d+),(-?\d+)\]", v).groups()], errs)


def report(bad, n):
    for b in bad:
        print("FAIL", *b)
    print("%d 가운데 %d 통과" % (n, n - len(bad)), "PASSED" if not bad else "FAILED")
    sys.exit(bool(bad))


def main():
    bad, n = [], 0
    for src, rows in ((named_src, [(t[0], *t[3:]) for t in NAMED]), (push_src, [(t[0], *t[2:]) for t in PUSH])):
        for k, (name, real, kind) in enumerate(rows):
            vs = [v for v in real if v >= 0]
            got = engine(src([k]), "f%d" % k)
            holds = isinstance(got, list) and got[0] <= min(vs) and max(vs) <= got[1]
            n += 1
            if not (got == [min(vs), max(vs)] if kind == "=" else holds):
                bad.append((name, kind, "실제", real, "엔진", got))
    from Utils.Errors import StorageParamUnbound
    for func, params in STOP:
        _o, r = engine_b(OWN_SRC, func, {})
        n += 1
        if not (isinstance(r, StorageParamUnbound) and r.params == params):
            bad.append((func, "가리킬 곳 없이 부르면 StorageParamUnbound(%s)" % params, "엔진", r))
    for func, name, zero in OWN:
        got = engine(OWN_SRC, func)
        n += 1
        real = OWN_EVM.get(func)
        holds = real is None or (isinstance(got, list) and got[0] <= real <= got[1])
        if (got == [0, 0]) != zero or not holds:
            bad.append((name, "0 이어야 함" if zero else "0 이라고 하면 안 됨", "실제", real, "엔진", got))
    for func, prm, path, _tmpl, name, _zero in BIND:
        # (이어서 190) 위치 입력을 주어도 입력과 상관없이 멈춘다(가리킬 곳 칸을 지웠다 — 동적 배열 파라미터 자체는 27-23 대로 배열 칸이 남는다, t4 의 list)
        _opts, r = engine_b(OWN_SRC, func, {prm: {"t": "location", "path": path}})
        n += 1
        if not (isinstance(r, StorageParamUnbound) and prm in r.params):
            bad.append((name, "위치 입력을 주어도 StorageParamUnbound(%s)" % prm, "엔진", r))
    report(bad, n)


if "--forge-own" in sys.argv:
    # (2026-12-26) OWN·BIND·감싸개의 실제 값. 같은 상태(prep)에서 부르고 out 을 console.log 로 낸다.
    W = [("w1", "w1()"), ("w3", "w3()")] + [("%s:%s" % (f, pa), "b_%s_%s()" % (f, pa.replace("[", "_").replace("]", "").replace(".", "_"))) for f, _p, pa, _t, _n, _z in BIND]
    Z = "".join("    function b_%s_%s() external {\n        prep();\n        %s(%s);\n    }\n" % (f, pa.replace("[", "_").replace("]", "").replace(".", "_"), f, pa) for f, _p, pa, _t, _n, _z in BIND)
    T = "".join("        _run(\"%s\", abi.encodeWithSignature(\"%s\"));\n" % (k, sig) for k, sig in W)
    open(sys.argv[-1], "w", encoding="utf-8", newline="\n").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + OWN_SRC + """contract ZO is C {
    function hole() internal override {}
    function look() internal view override returns (uint256) {
        return 0;
    }
    function prep() internal {
        delete ps;
        delete hs;
        ps.push(P(9));
        hs.push();
        hs[0].inner.n = 9;
        pv.n = 9;
        qv.z = 9;
    }
""" + Z + """}
contract ZeroOwnTest {
    address constant CONSOLE = 0x000000000000000000636F6e736F6c652e6c6f67;
    function _log(string memory s, uint256 v) internal view {
        (bool ok, ) = CONSOLE.staticcall(abi.encodeWithSignature("log(string,uint256)", s, v));
        ok;
    }
    function _run(string memory k, bytes memory cd) internal {
        ZO z = new ZO();
        (bool ok, ) = address(z).call(cd);
        if (ok) _log(string(abi.encodePacked("ZOWN ", k)), z.out());
        else _log(string(abi.encodePacked("ZOWN_REVERT ", k)), 0);
    }
    function test_own() public {
""" + T + "    }\n}\n")
elif "--forge" in sys.argv:
    L = "".join("        run(address(new N()), %d, %d, %d, %s);\n" % (k, k, i, c) for k in range(len(NAMED)) for i in (0, 1) for c in ("false", "true"))
    M = "    }\n".join("    function test_push_%d() public {\n" % g + "".join("        run(address(new C()), %d, %d, %d, %s);\n" % (100 + k, k, i, c) for k in range(g, min(g + 15, len(PUSH))) for i in (0, 1) for c in ("false", "true")) for g in range(0, len(PUSH), 15))
    open(sys.argv[-1], "w", encoding="utf-8", newline="\n").write("// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n" + named_src(range(len(NAMED))).replace("contract C {", "contract N {").replace('(C t)', '(N t)') + push_src(range(len(PUSH))) + """interface Out {
    function out() external returns (uint256);
}
contract ZeroTest {
    event OK(uint256 k, uint256 i, bool cc, uint256 v);
    event REVERT(uint256 k, uint256 i, bool cc);
    function run(address c, uint256 k, uint256 f, uint256 i, bool cc) internal {
        string memory n = f < 10 ? string(abi.encodePacked(bytes1(uint8(48 + f)))) : string(abi.encodePacked(bytes1(uint8(48 + f / 10)), bytes1(uint8(48 + f % 10))));
        (bool ok, ) = c.call(abi.encodeWithSignature(string(abi.encodePacked("f", n, "(uint256,bool)")), i, cc));
        if (ok) emit OK(k, i, cc, Out(c).out());
        else emit REVERT(k, i, cc);
    }
    function test_named() public {
""" + L + "    }\n" + M + "    }\n}\n")
else:
    main()
