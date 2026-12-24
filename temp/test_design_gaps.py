# -*- coding: utf-8 -*-
"""(2026-12-24, 검증 VERIFY_I 65 절 — v23 설계와 구현의 차이 A 묶음, IQDebug_w23_aux/DESIGN_GAP_v23.md, LOG_impl I-218 이어서 103 이후)
설계 SLOT_START_NAME_DESIGN 과 어긋났던 칸 도출 규칙을 고친 것의 회귀. 칸 이름(structure())만 본다 — 해석 값의 기대는 forge 실측을 쓰는 꼴만.
[A7] Yul builtin 의 Γ 효과(설계 2 절 9): 상태 전체 ★ 는 sstore·tstore·delegatecall·callcode 만, memory 를 쓰는 것(mstore 류, 반환 데이터를
     memory 에 쓰는 call·staticcall·delegatecall·callcode)은 memory 뿌리마다 ★ 를 약하게, 보통의 call·staticcall 은 상태를 바꾸지 않는다(C-3).
     관찰: 상태변수 열쇠 `m[k]` 의 k 가 ★ 를 받으면 열쇠에 이름이 없어 뿌리 전체 칸 `m`(설계 12 절 1), memory 파라미터 열쇠 `m[p.a]` 도 같다.
[A3] struct 파라미터도 읽은 멤버만 칸(설계 11 절 1·12 절 3): 멤버 하나 읽기·calldata·괄호는 읽은 멤버만, 통째 사용(storage 복사·다른 함수 인자·
     abi.encode·memory 복사·return·emit·외부 호출 인자 — 검증 66 절 3, 하네스는 칸 행 없는 멤버를 0 으로 채움)은 모든 멤버, 대조 상태변수.
[A3b] 통째 사용 덧붙임(검증 67 절): using-for 멤버 호출 q.f()(들어가는·public 라이브러리 함수) = 모든 멤버, abi.encode(q.inner) = 안쪽 leaf 모두.
[A6] 길이 읽기의 시작 값 판정(설계 8 절 3): push 는 시작 길이를 읽어 배열 칸, delete 뒤 push·delete·push 뒤 원소 쓰기의 경계 검사 길이는 입력이 아니라 칸 없음.
     memory 별칭으로 대상 파라미터를 읽는 자리의 판정(A6 (3))은 칸 출력으로 보이지 않는다 — 별칭을 만들려면 대상 본문이 그 이름을 통째로 써서 A3 규칙이 모든 멤버를 낸다.
[A1] 복합 타입 delete(설계 2 절 10): 칸 이름(안의 mapping 은 칸으로 남고, 값 멤버·길이·정적 배열 원소는 0 이라 열쇠 이름 0)과 실행 값 y.
     y 의 기대는 forge 실측(IQDebug_w23_aux/forge_a1/test/A1.t.sol — 저녁 실행 맨 앞에 돌려 맞춘다).
[A2] 모르는 memory 별칭(내부 함수가 돌려준 memory struct — (라) 뒤에는 callee 안에서도 별칭을 모를 때: 다른 memory 객체 안의 struct·배열 원소)에 쓰면 그 타입 경로(다른 타입 뿌리 안의 T 필드·배열 원소의 T)만 이름 없음,
     T 를 품지 않는 뿌리는 그대로. 깊이 5 를 넘는 곳에 T 가 있을 수 있으면 그 뿌리 전체(깊이 6 꼴).
     same_type 은 타입 글을 모르면 같다고 본다(만들기 어려워 시험 없음 — 코드 주석, 검증 70 절 2 (2)). 실행 값은 forge 실측(IQDebug_w23_aux/forge_a2/test/A2.t.sol).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_design_gaps.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


def slots_of(src, contract, fn, ptypes):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        if ptypes is not None:              # 오버로드가 없는 시험 함수는 None(타입 글 맞춤에 기대지 않음)
            s.set_target_param_types(ptypes)
        st = s.structure(contract=contract, func=fn)
    return st


def keys(st, kind=None):
    return sorted(d.key for d in st.debug_slots if kind is None or d.kind == kind)


HEAD = "// SPDX-License-Identifier: MIT\npragma solidity 0.8.38;\n"

A7 = HEAD + """contract Y {
    struct P {
        uint256 a;
    }
    mapping(uint256 => uint256) m;
    uint256 k;
    function yCall(address t) public returns (uint256 y) {
        assembly {
            pop(call(gas(), t, 0, 0, 0, 0, 0))
        }
        y = m[k];
    }
    function yStatic(address t) public view returns (uint256 y) {
        assembly {
            pop(staticcall(gas(), t, 0, 0, 0, 0))
        }
        y = m[k];
    }
    function yMstore(uint256 v) public returns (uint256 y) {
        assembly {
            mstore(0x80, v)
        }
        y = m[k];
    }
    function ySstore(uint256 v) public returns (uint256 y) {
        assembly {
            sstore(0, v)
        }
        y = m[k];
    }
    function yMemKeySstore(P memory p, uint256 v) public returns (uint256 y) {
        assembly {
            sstore(0, v)
        }
        y = m[p.a];
    }
    function yMemKeyMstore(P memory p, uint256 v) public returns (uint256 y) {
        assembly {
            mstore(0x80, v)
        }
        y = m[p.a];
    }
    function yMemKeyCall(P memory p, address t) public returns (uint256 y) {
        assembly {
            pop(call(gas(), t, 0, 0, 0, 0, 0))
        }
        y = m[p.a];
    }
}
"""


def part_a7():
    print("[A7] Yul builtin 의 Γ 효과 — 설계 2 절 9")
    # (함수, 파라미터 타입, 기대 StateVar 칸, 까닭)
    rows = [("yCall", None, ["k", "m[k]"], "call 은 상태를 바꾸지 않는다(C-3) — k 그대로, m[k] 이름 있음"),
            ("yStatic", None, ["k", "m[k]"], "staticcall 도 같다(예전엔 식 갈래만 상태 전체였다)"),
            ("yMstore", None, ["k", "m[k]"], "mstore 는 memory 만 — 상태 열쇠 k 그대로"),
            ("ySstore", None, ["k", "m"], "sstore 는 상태 전체 ★ — 열쇠 k 이름 없음 → 뿌리 전체 칸 m"),
            ("yMemKeySstore", None, ["m[p.a]"], "sstore 는 memory 를 건드리지 않는다 — memory 열쇠 p.a 그대로"),
            ("yMemKeyMstore", None, ["m"], "mstore 는 memory 뿌리마다 ★ — 열쇠 p.a 이름 없음 → m"),
            ("yMemKeyCall", None, ["m"], "call 은 반환 데이터를 memory 에 쓴다 — memory 열쇠 이름 없음 → m")]
    for fn, pt, want, why in rows:
        try:
            got = keys(slots_of(A7, "Y", fn, pt), "StateVar")
        except Exception as e:      # noqa: BLE001
            got = "%s: %s" % (type(e).__name__, str(e)[:200])
        check("%s: StateVar 칸 = %s — %s" % (fn, want, why), got == want, got)


A3 = HEAD + """struct Q {
    uint256 a;
    uint256 b;
    uint256 c;
}
interface IT {
    function take(Q calldata q) external;
}
contract S3 {
    event E(Q q);
    Q st;
    IT it;
    function pm(Q memory q) public pure returns (uint256) {
        return q.a;
    }
    function pcd(Q calldata q) external pure returns (uint256) {
        return q.b + q.c;
    }
    function pWhole(Q memory q) public returns (uint256) {
        st = q;
        return 1;
    }
    function _g(Q memory r) internal pure returns (uint256) {
        return r.b;
    }
    function pArg(Q memory q) public pure returns (uint256) {
        return _g(q);
    }
    function pEnc(Q memory q) public pure returns (bytes32) {
        return keccak256(abi.encode(q));
    }
    function pCopy(Q memory q) public pure returns (uint256) {
        Q memory r = q;
        return r.b;
    }
    function pRet(Q memory q) public pure returns (Q memory) {
        return q;
    }
    function pEmit(Q memory q) public {
        emit E(q);
    }
    function pExt(Q memory q) public {
        it.take(q);
    }
    function pParen(Q memory q) public pure returns (uint256) {
        return (q).c;
    }
    function sv() public view returns (uint256) {
        return st.a;
    }
}
"""


def part_a3():
    print("[A3] struct 파라미터도 읽은 멤버만 칸 — 설계 11 절 1(사용자 결정 (1))·12 절 3")
    ALL = ["q.a", "q.b", "q.c"]
    rows = [("pm", "Param", ["q.a"], "멤버 하나만 읽음(예전엔 q.a·q.b·q.c 모두)"),
            ("pcd", "Param", ["q.b", "q.c"], "calldata 도 같다"),
            ("pParen", "Param", ["q.c"], "괄호 (q).c 도 멤버 읽기"),
            ("pWhole", "Param", ALL, "통째 사용 — storage 로 복사"),
            ("pArg", "Param", ALL, "통째 사용 — 다른 함수 인자로 넘김(검증 66 절 3)"),
            ("pEnc", "Param", ALL, "통째 사용 — keccak256(abi.encode(q))"),
            ("pCopy", "Param", ALL, "통째 사용 — memory 복사·별칭 Q memory r = q"),
            ("pRet", "Param", ALL, "통째 사용 — return q"),
            ("pEmit", "Param", ALL, "통째 사용 — emit 인자"),
            ("pExt", "Param", ALL, "통째 사용 — 외부 호출 인자"),
            ("sv", "StateVar", ["st.a"], "대조 — 상태변수 struct 는 예전부터 읽은 멤버만")]
    for fn, kind, want, why in rows:
        try:
            got = keys(slots_of(A3, "S3", fn, None), kind)
        except Exception as e:      # noqa: BLE001
            got = "%s: %s" % (type(e).__name__, str(e)[:200])
        check("%s: %s 칸 = %s — %s" % (fn, kind, want, why), got == want, got)


A6 = HEAD + """contract S6 {
    uint256[] arr;
    function lenPush(uint256 x) public {
        arr.push(x);
    }
    function lenAfterDelete(uint256 x) public {
        delete arr;
        arr.push(x);
    }
    function wrPlain(uint256 i) public {
        arr[i] = 1;
    }
    function wrAfterDelete(uint256 x) public {
        delete arr;
        arr.push(1);
        arr[0] = x;
    }
    function popAfterPush(uint256 x) public {
        arr.push(x);
        arr.pop();
    }
}
"""


def part_a6():
    print("[A6] 길이 읽기도 시작 값 판정 — 설계 8 절 3(push·pop 의 길이, 동적 배열 쓰기의 경계 검사)")
    rows = [("lenPush", True, "push 는 시작 길이를 읽는다 — 배열 칸 arr"),
            ("lenAfterDelete", False, "delete 뒤 push 의 길이는 시작 값이 아니다 — 배열 칸 없음(예전엔 있었다)"),
            ("wrPlain", True, "arr[i] = 1 의 경계 검사는 시작 길이를 읽는다 — 배열 칸 arr"),
            ("wrAfterDelete", False, "delete·push 뒤 arr[0] = x 의 경계 검사 길이도 시작 값이 아니다 — 배열 칸 없음"),
            ("popAfterPush", True, "첫 push 가 시작 길이를 읽는다 — 배열 칸 arr(pop 의 길이는 시작 값이 아니지만 칸은 push 로 이미 있다)")]
    for fn, want, why in rows:
        try:
            got = "arr" in keys(slots_of(A6, "S6", fn, None), "StateVar")
        except Exception as e:      # noqa: BLE001
            got = "%s: %s" % (type(e).__name__, str(e)[:200])
        check("%s: 배열 칸 arr %s — %s" % (fn, "있음" if want else "없음", why), got is want, got)


A3B = HEAD + """struct Q {
    uint256 a;
    uint256 b;
    uint256 c;
}
struct In {
    uint256 x;
    uint256 y;
}
struct Q2 {
    uint256 a;
    In inner;
}
library L {
    function sumA(Q memory self) internal pure returns (uint256) {
        return self.a;
    }
}
library LX {
    function pick(Q memory self) public pure returns (uint256) {
        return self.c;
    }
}
contract S3b {
    using L for Q;
    using LX for Q;
    function pUse(Q memory q) public pure returns (uint256) {
        return q.sumA();
    }
    function pUseExt(Q memory q) public pure returns (uint256) {
        return q.pick();
    }
    function pInner(Q2 memory q) public pure returns (bytes32) {
        return keccak256(abi.encode(q.inner));
    }
    function pInnerMember(Q2 memory q) public pure returns (uint256) {
        return q.inner.x;
    }
}
"""


def part_a3b():
    print("[A3b] 통째 사용의 덧붙인 꼴 — using-for 멤버 호출(검증 67 절 2), 안쪽 struct 통째 사용(67 절 3)")
    ALL = ["q.a", "q.b", "q.c"]
    rows = [("pUse", ALL, "using-for q.sumA() — 들어가는 라이브러리 함수여도 통째로 넘김"),
            ("pUseExt", ALL, "using-for q.pick() — public 라이브러리 함수(들어가지 않을 수 있음)"),
            ("pInner", ["q.inner.x", "q.inner.y"], "abi.encode(q.inner) — 안쪽 struct 의 leaf 모두, q.a 는 아님"),
            ("pInnerMember", ["q.inner.x"], "대조 — 안쪽 struct 의 멤버 하나만 읽음")]
    for fn, want, why in rows:
        try:
            got = keys(slots_of(A3B, "S3b", fn, None), "Param")
        except Exception as e:      # noqa: BLE001
            got = "%s: %s" % (type(e).__name__, str(e)[:200])
        check("%s: Param 칸 = %s — %s" % (fn, want, why), got == want, got)


A1 = HEAD + """contract S1 {
    struct T {
        uint256 a;
        uint256[] arr;
        mapping(uint256 => uint256) m;
        uint256[2] fix;
    }
    struct T2 {
        uint256 a;
        mapping(uint256 => uint256) mm;
    }
    T t;
    mapping(uint256 => uint256) g;
    uint256[] darr;
    mapping(uint256 => T2) ms;
    uint256 constant N = 2;
    T2[2] wa;
    T2[N] wn;
    T2[33] wb;
    function dStructMap(uint256 k) public returns (uint256 y) {
        delete t;
        y = t.m[k];
    }
    function dStructVal() public returns (uint256 y) {
        delete t;
        y = g[t.a];
    }
    function dFix() public returns (uint256 y) {
        delete t;
        y = g[t.fix[1]];
    }
    function dStructArrLen() public returns (uint256 y) {
        delete t;
        y = g[t.arr.length];
    }
    function dArrLenKey() public returns (uint256 y) {
        delete darr;
        y = g[darr.length];
    }
    function dEntryMap(uint256 k, uint256 j) public returns (uint256 y) {
        delete ms[k];
        y = ms[k].mm[j];
    }
    function dEntryVal(uint256 k) public returns (uint256 y) {
        delete ms[k];
        y = g[ms[k].a];
    }
    function dWaVal() public returns (uint256 y) {
        delete wa;
        y = g[wa[1].a];
    }
    function dWaMap(uint256 k) public returns (uint256 y) {
        delete wa;
        y = wa[1].mm[k];
    }
    function dWnVal() public returns (uint256 y) {
        delete wn;
        y = g[wn[1].a];
    }
    function dWbVal() public returns (uint256 y) {
        delete wb;
        y = g[wb[1].a];
    }
}
"""


def _iv(v):
    return {"t": "interval", "lo": str(v), "hi": str(v)}


def part_a1():
    print("[A1] 복합 타입 delete — 설계 2 절 10(struct 안 mapping 그대로·값 멤버 0·동적 배열 길이 0·정적 배열 원소 0, delete m[k] 도 같은 규칙)")
    # (함수, 있어야 할 StateVar 칸, 없어야 할 칸, 입력, 기대 y — forge 실측 aux/forge_a1/test/A1.t.sol 과 같은 값)
    rows = [("dStructMap", "t.m[k]", None, {"k": _iv(1), "t.m[k]": _iv(7)}, "[7,7]", "delete t 뒤 t.m[k] 는 시작 값 — 칸 있음"),
            ("dStructVal", "g[0]", "g", {"g[0]": _iv(9)}, "[9,9]", "delete t 뒤 t.a = 0 — 열쇠 이름 0"),
            ("dFix", "g[0]", "g", {"g[0]": _iv(4)}, "[4,4]", "정적 배열 원소 t.fix[1] = 0"),
            ("dStructArrLen", "g[0]", "g", {"g[0]": _iv(2)}, "[2,2]", "struct 안 동적 배열 길이 0"),
            ("dArrLenKey", "g[0]", "g", {"g[0]": _iv(3)}, "[3,3]", "delete darr 뒤 길이 0"),
            ("dEntryMap", "ms[k].mm[j]", None, {"k": _iv(1), "j": _iv(2), "ms[k].mm[j]": _iv(6)}, "[6,6]", "delete ms[k] 뒤 안의 mapping 그대로"),
            ("dEntryVal", "g[0]", "g", {"k": _iv(1), "g[0]": _iv(8)}, "[8,8]", "delete ms[k] 뒤 ms[k].a = 0"),
            ("dWaVal", "g[0]", "g", {"g[0]": _iv(4)}, "[4,4]", "mapping 이 든 struct 의 정적 배열(길이 2) — 원소마다 펼침, wa[1].a = 0"),
            ("dWaMap", "wa[1].mm[k]", None, {"k": _iv(3), "wa[1].mm[3]": _iv(6)}, "[6,6]", "같은 꼴 — 원소 안 mapping 은 시작 값 그대로(검증 69 절 2), 정적 배열 안 칸이라 구체 열쇠 wa[1].mm[3] 로 입력"),
            ("dWnVal", "g[0]", "g", {"g[0]": _iv(5)}, "[5,5]", "상수 이름 길이 T2[N](N = 2) — visitor 가 상수 표로 푼 길이로 펼침")]
    # (검증 69 절 2) 길이 33 이상 — 원소마다 쓰지 않고 통째 ★: 열쇠 wb[1].a 이름 없음 → 전체 칸 g(건전, 예전 판은 아무것도 쓰지 않아 g[wb[1].a] 가 시작 값을 가리켰다)
    try:
        ks = keys(slots_of(A1, "S1", "dWbVal", None), "StateVar")
    except Exception as e:      # noqa: BLE001
        ks = "%s: %s" % (type(e).__name__, str(e)[:200])
    check("dWbVal: 길이 33 의 정적 배열 delete 는 통째 ★ — 전체 칸 g 있음, g[wb[1].a] 없음", isinstance(ks, list) and "g" in ks and "g[wb[1].a]" not in ks, ks)
    for fn, must, mustnot, vals, want_y, why in rows:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                s = engine_api.EngineSession()
                s.analyze(slice_solidity(A1), contract="S1", func=fn)
                st = s.structure(contract="S1", func=fn)
            ks = keys(st, "StateVar")
            check("%s: 칸 %s 있음%s — %s" % (fn, must, "" if mustnot is None else ", 전체 칸 %s 없음" % mustnot, why),
                  must in ks and (mustnot is None or mustnot not in ks), ks)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(vals, contract="S1", func=fn)
            ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
            errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
            check("%s: 실행 y = %s(forge 실측 기대)" % (fn, want_y), str(ex.get("y")) == want_y and not errs, (ex.get("y"), errs))
        except Exception as e:      # noqa: BLE001
            check("%s: 예외 없음" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))


A2 = HEAD + """struct T {
    uint256 a;
}
struct S {
    T t;
    uint256 b;
}
struct U {
    uint256 z;
}
contract S2 {
    mapping(uint256 => uint256) g;
    function _id(T memory x) internal pure returns (T memory) {
        return x;
    }
    function aliasT(S memory s, U memory u, T[] memory arr) public view returns (uint256 y, uint256 z, uint256 w) {
        T memory r = _id(s.t);
        r.a = 5;
        y = g[s.t.a];
        z = g[u.z];
        w = g[arr[0].a];
    }
}
"""


def part_a2():
    print("[A2] 모르는 memory 별칭의 ★ 는 그 타입 경로에만 — 설계 2 절 7, 검증 65 절 3(어느 뿌리든 그 안의 T 타입 경로)")
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(A2), contract="S2", func="aliasT")
            st = s.structure(contract="S2", func="aliasT")
        ks = keys(st, "StateVar")
        check("aliasT: 다른 타입 뿌리 s 안의 T 필드 s.t.a 는 이름 없음(r.a 쓰기가 닿을 수 있다) — g[s.t.a] 없음, 전체 칸 g 있음",
              "g[s.t.a]" not in ks and "g" in ks, ks)
        check("aliasT: 배열 원소로 T 를 품는 뿌리 arr 의 arr[0].a 도 이름 없음 — g[arr[0].a] 없음", "g[arr[0].a]" not in ks, ks)
        check("aliasT: T 를 품지 않는 뿌리 u 의 u.z 는 이름 그대로 — g[u.z] 있음(예전엔 모든 memory 뿌리에 ★ 라 없었다)", "g[u.z]" in ks, ks)
        vals = {"s.t.a": _iv(1), "s.b": _iv(0), "u.z": _iv(2), "arr[0].a": _iv(3),
                "g[5]": _iv(7), "g[2]": _iv(8), "g[3]": _iv(6)}
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ev = s.evaluate(vals, contract="S2", func="aliasT")
        ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
        errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
        got = (str(ex.get("y")), str(ex.get("z")), str(ex.get("w")))
        check("aliasT: 실행 (y, z, w) = (7, 8, 6)(forge 실측 기대 — s.t.a 는 별칭으로 5)", got == ("[7,7]", "[8,8]", "[6,6]") and not errs, (got, errs))
    except Exception as e:      # noqa: BLE001
        check("aliasT: 예외 없음", False, "%s: %s" % (type(e).__name__, str(e)[:200]))


A2D = HEAD + """struct T {
    uint256 a;
}
struct D5 {
    T t;
}
struct D4 {
    D5 x;
}
struct D3 {
    D4 x;
}
struct D2 {
    D3 x;
}
struct D1 {
    D2 x;
}
struct D0 {
    D1 x;
}
contract S2d {
    mapping(uint256 => uint256) g;
    function _id(T memory x) internal pure returns (T memory) {
        return x;
    }
    function deep(D0 memory s, T[] memory ts) public view returns (uint256 y) {
        T memory r = _id(ts[0]);
        r.a = 5;
        y = g[s.x.x.x.x.x.t.a];
    }
}
"""


def part_a2_deep():
    # ((라) 2026-12-24 — LOG_impl I-218 이어서 114) 예전 글 `_id(t0)`(t0 은 대상 memory 파라미터)은 (라) 뒤 t0 의 별칭이 되어 모르는 별칭이 아니다 —
    #   배열 원소 `_id(ts[0])` 로 바꿨다(callee 안에서도 별칭 TOP, (다))
    print("[A2] 깊이 — 깊이 5 를 넘는 곳의 T 경로는 찾지 않고 그 뿌리 전체를 모름으로(검증 70 절 2 (1))")
    try:
        ks = keys(slots_of(A2D, "S2d", "deep", None), "StateVar")
    except Exception as e:      # noqa: BLE001
        ks = "%s: %s" % (type(e).__name__, str(e)[:200])
    check("deep: 깊이 6 의 T 필드 s.x.x.x.x.x.t.a 는 이름 없음 — g[s.x.x.x.x.x.t.a] 없음(예전 판은 깊이에서 잘려 이름이 남았다)",
          isinstance(ks, list) and "g[s.x.x.x.x.x.t.a]" not in ks and "g" in ks, ks)


def main():
    part_a7()
    part_a3()
    part_a3b()
    part_a6()
    part_a1()
    part_a2()
    part_a2_deep()
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
