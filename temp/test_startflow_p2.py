# -*- coding: utf-8 -*-
"""(2026-12-24, v23 결함 P2 — 검증 46 절, LOG_impl 이어서 82·83) StartFlow memo 열쇠의 상태 부분을 callee 의 상태 발자국 F 로 좁힌 고침의 단위 시험.
callee 가 상태를 읽는 길마다 대상 함수 둘을 둔다 — o 판은 두 호출 사이에 F 밖 상태(b)만, i 판은 F 안 상태를 바꾼다.
  1. o 판: P2 를 켜면 둘째 호출에서 memo 가 맞고(1), 끄면 맞지 않는다(0). i 판: 켜도 꺼도 맞지 않는다(0).
  2. 모든 경우: 켠 판과 끈 판의 칸(DebugSlot 전부)과 대상 문맥이 나갈 때의 Γ 가 같다.
  3. 켠 판의 안전 그물 셈(F 밖 상태에 닿음·F 밖 상태가 바뀜)이 0 이다.
  4. 깃발: Yul sstore·delegatecall·본문 없는 내부 함수가 닿으면 대상이 나갈 때 all_state_top 이 서 있다(켜도 꺼도).
읽는 길: g1 이름 / g2 다른 함수가 돌려준 storage 참조 / g3 modifier 안 / g4 modifier 인자 안의 호출 / g5 this.a() public getter(멤버 이름) /
g6 library storage 파라미터(L.rd(ls) 를 감싼 함수 — 인자 식이 부른 곳마다 달라 그 자체로는 맞을 수 없으므로 인자 없는 감싸개로 부른다) /
g7 require 의 오류 문구 식에만 나오는 상태 이름(sname — 노드 필드 message_expr, P2' 가 고친 구멍: 고치기 전에는 그물 1 이 걸리고 o7 이 맞지 않는다)."""
import contextlib, dataclasses, io, json, os, re, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api
from Analyzer import StartFlow as SF
from Analyzer import StartNames as SN
from Dependencies.main import slice_solidity

FAILS = []
XFAIL = set()       # (검증 47 절 2) 알려진 실패 표시 — B1(본문 없는 함수의 후보를 graph 유무로 거름)은 3 차 묶음(LOG_impl 이어서 87)에서 고쳐 지웠다


def xcheck(key, name, ok, detail=""):
    """기대 실패: 실패하면 xfail(세지 않음), 통과하면 XPASS — 표시를 지우라는 뜻으로 실패로 센다."""
    if key not in XFAIL:
        return check(name, ok, detail)
    if ok:
        print("  XPASS " + name + " — 기대 실패 표시(XFAIL)를 지울 것")
        FAILS.append(name)
    else:
        print("  xfail " + name)
        print("        %s" % (detail,))


def check(name, ok, detail=""):
    print(("  ok  " if ok else "  FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library L {
    struct S {
        uint256 x;
    }
    function rd(S storage s) internal view returns (uint256) {
        return s.x;
    }
}
library LT {
    struct S {
        uint256 x;
    }
    function rd(S storage s) internal view returns (uint256) {
        return s.x;
    }
    function w2(S storage s) internal view returns (uint256) {
        return rd(s);
    }
    function to(S storage s, S storage s2) public returns (uint256 y) {
        y = w2(s);
        s2.x = 1;
        y = w2(s);
    }
    function ti(S storage s) public returns (uint256 y) {
        y = w2(s);
        s.x = 1;
        y = w2(s);
    }
}
abstract contract C {
    struct T {
        uint256 x;
    }
    uint256 public a;
    uint256 b;
    uint256 y;
    T t;
    L.S ls;
    string sname;
    modifier pos() {
        require(a > 0);
        _;
    }
    modifier atLeast(uint256 v) {
        require(v > 0);
        _;
    }
    function g1() internal view returns (uint256) {
        return a;
    }
    function sp() internal view returns (T storage) {
        return t;
    }
    function g2() internal view returns (uint256) {
        return sp().x;
    }
    function g3() internal view pos returns (uint256) {
        return 1;
    }
    function h() internal view returns (uint256) {
        return a;
    }
    function g4() internal view atLeast(h()) returns (uint256) {
        return 1;
    }
    function g5() internal view returns (uint256) {
        return this.a();
    }
    function g6() internal view returns (uint256) {
        return L.rd(ls);
    }
    function g7() internal view returns (uint256) {
        require(a > 0, string(abi.encodePacked("m", sname)));
        return 1;
    }
    function wm() internal view returns (uint256) {
        T memory p = T(a);
        return p.x;
    }
    function gm(T memory m) internal pure returns (uint256) {
        return m.x;
    }
    function ym() internal pure returns (uint256 r) {
        assembly {
            r := mload(0x40)
        }
    }
    function mk() internal view returns (T memory) {
        T[] memory ts = new T[](1);
        ts[0] = T(a);
        return ts[0];
    }
    function tw() internal view returns (uint256) {
        T memory j = mk();
        j.x = 3;
        return j.x;
    }
    function gs() internal view returns (uint256) {
        return uint256(uint160(msg.sender));
    }
    function yt() internal view returns (uint256 r) {
        assembly {
            r := timestamp()
        }
    }
    function sw(uint256[] memory arr) internal pure returns (uint256) {
        return arr[0];
    }
    function tm(uint256[] memory array) public {
        y = sw(array);
        b = 1;
        y = sw(array);
    }
    function om() public {
        T memory q = T(1);
        y = wm();
        q.x = 2;
        y = wm();
        b = q.x;
    }
    function lo(uint256 n) public {
        T memory p = T(1);
        T memory q = T(2);
        for (uint256 i = 0; i < n; i++) {
            y = gm(p);
            q.x = i;
        }
        b = q.x;
    }
    function li(uint256 n) public {
        T memory q = T(2);
        for (uint256 i = 0; i < n; i++) {
            y = gm(q);
            q.x = i;
        }
    }
    function oy() public {
        T memory q = T(1);
        y = ym();
        q.x = 2;
        y = ym();
        b = q.x;
    }
    function ot() public {
        T memory q = T(1);
        y = tw();
        q.x = 2;
        y = tw();
        b = q.x;
    }
    function og() public {
        y = gs();
        b = 1;
        y = gs();
    }
    function oyt() public {
        w();
        y = yt();
        b = 1;
        y = yt();
    }
    function w() internal {
        assembly {
            sstore(0, 1)
        }
    }
    function dc(address q) internal {
        (bool ok, ) = q.delegatecall("");
        require(ok);
    }
    function z() internal virtual;
    function o1() public {
        y = g1();
        b = 1;
        y = g1();
    }
    function i1() public {
        y = g1();
        a = 1;
        y = g1();
    }
    function o2() public {
        y = g2();
        b = 1;
        y = g2();
    }
    function i2() public {
        y = g2();
        t.x = 1;
        y = g2();
    }
    function o3() public {
        y = g3();
        b = 1;
        y = g3();
    }
    function i3() public {
        y = g3();
        a = 1;
        y = g3();
    }
    function o4() public {
        y = g4();
        b = 1;
        y = g4();
    }
    function i4() public {
        y = g4();
        a = 1;
        y = g4();
    }
    function o5() public {
        y = g5();
        b = 1;
        y = g5();
    }
    function i5() public {
        y = g5();
        a = 1;
        y = g5();
    }
    function o6() public {
        y = g6();
        b = 1;
        y = g6();
    }
    function i6() public {
        y = g6();
        ls.x = 1;
        y = g6();
    }
    function o7() public {
        y = g7();
        b = 1;
        y = g7();
    }
    function i7() public {
        y = g7();
        sname = "z";
        y = g7();
    }
    function f7() public {
        w();
        y = a;
    }
    function f8(address q) public {
        dc(q);
        y = a;
    }
    function f9() public {
        z();
        y = a;
    }
}
"""
CASES = [("o1", "i1", "g1"), ("o2", "i2", "g2"), ("o3", "i3", "g3"), ("o4", "i4", "g4"), ("o5", "i5", "g5"), ("o6", "i6", "g6"),
         ("o7", "i7", "g7")]
FLAGS = ["f7", "f8", "f9"]

_LAST = []
_init = SF.StartFlow.__init__


def _capture(self, *a, **k):
    _init(self, *a, **k)
    _LAST.append(self)


SF.StartFlow.__init__ = _capture


def canon(g):
    def fz(v):
        return ["T"] if v is SN.TOP else sorted(map(str, v))
    txt = json.dumps({"vals": sorted([[list(map(str, k)), fz(v)] for k, v in g.vals.items()]),
                      "weak": sorted([[r, sorted([[list(map(str, p)), fz(v)] for p, v in s])] for r, s in g.weak.items()]),
                      "top": g.all_state_top}, ensure_ascii=False, sort_keys=True)
    # 문맥 번호를 고정 글로 — json 은 \x03 을 \u0003 으로 적는다(예전 정규식은 날 글자만 보아 번호가 그대로 남았다)
    return re.sub(r"\\u0003\d+:", r"\\u0003#:", txt)


def run(s, fn, p2, contract="C"):
    SF.P2 = p2
    _LAST.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        st = s.structure(contract=contract, func=fn)
    sf = _LAST[-1]
    errs = [str(d.message)[:160] for d in (st.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return {"slots": json.dumps([dataclasses.asdict(d) for d in st.debug_slots], ensure_ascii=False, sort_keys=True),
            "exit": canon(sf.root_ctx.exit), "top": sf.root_ctx.exit.all_state_top, "hits": dict(sf.hits),
            "net": dict(sf.p2_net), "errs": errs}


NETS = ("touch", "exit", "glob", "mem", "mem_exit")


def net0(r, allow=()):
    return all((r["net"].get(k) or 0) == 0 for k in NETS if k not in allow)


def main():
    # (P4, 검증 53 절) StartFlow 걸음 내내 Γ.vals 의 뿌리별 색인을 바뀔 때마다 항목과 대조한다(어긋나면 AssertionError → 오류로 드러남)
    SN.CHECK_INDEX = True
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st0 = s.analyze(slice_solidity(SRC), contract="C", func="o1")
    errs0 = [d.message for d in (st0.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    check("소스가 분석된다", not errs0, errs0[:3])
    try:
        for o, i, g in CASES:
            print("[%s — %s]" % (g, {"g1": "이름", "g2": "돌려준 storage 참조", "g3": "modifier 안", "g4": "modifier 인자 안의 호출",
                                    "g5": "this.a() getter", "g6": "library storage 파라미터",
                                    "g7": "require 문구 식에만 나오는 이름(P2')"}[g]))
            ro_on, ro_off, ri_on, ri_off = run(s, o, True), run(s, o, False), run(s, i, True), run(s, i, False)
            check("%s: F 밖만 바뀌면 켠 판은 맞음 1, 끈 판은 0" % o,
                  ro_on["hits"].get(g, 0) == 1 and ro_off["hits"].get(g, 0) == 0, (ro_on["hits"], ro_off["hits"]))
            check("%s: F 안이 바뀌면 켜도 꺼도 맞음 0" % i,
                  ri_on["hits"].get(g, 0) == 0 and ri_off["hits"].get(g, 0) == 0, (ri_on["hits"], ri_off["hits"]))
            for nm, on, off in ((o, ro_on, ro_off), (i, ri_on, ri_off)):
                check("%s: 칸·나가는 Γ 가 끈 판과 같고 오류 없음" % nm,
                      on["slots"] == off["slots"] and on["exit"] == off["exit"] and not on["errs"] and not off["errs"],
                      (on["errs"], off["errs"], on["slots"] == off["slots"], on["exit"] == off["exit"]))
                check("%s: 그물 셈 다섯 모두 0" % nm, net0(on), on["net"])
        print("[깃발 — Yul sstore·delegatecall·본문 없는 내부 함수]")
        for fn in FLAGS:
            on, off = run(s, fn, True), run(s, fn, False)
            check("%s: 칸·나가는 Γ 가 끈 판과 같고, 그물 0, 오류 없음" % fn,
                  on["slots"] == off["slots"] and on["exit"] == off["exit"]
                  and net0(on) and not on["errs"],
                  (on["slots"] == off["slots"], on["exit"] == off["exit"], on["net"], on["errs"]))
            # (2026-12-24, 이 시험이 찾음 — LOG_impl 이어서 83) f9: 본문 없는 비-view 내부 함수 z() 를 해석기는 상태를 바꿀 수 있는 것으로 요약한다
            #   (Evaluation _unimplemented_call_summary — a 에 5 를 넣어도 y 가 ⊤). 칸 도출은 후보를 graph 유무로 갈라 빈 본문을 걸어 깃발이 서지 않고
            #   a 를 입력 칸으로 낸다. 고치기 전에는 f9 의 이 줄이 실패한다(P2 와 무관 — 켠 판·끈 판이 같다)
            xcheck(fn, "%s: 나갈 때 all_state_top(켜도 꺼도) — 해석기와 같게" % fn, on["top"] and off["top"], (on["top"], off["top"]))
        print("[P3 — memory·전역·library 대상 storage 파라미터]")

        def same(nm, on, off, allow=()):
            check("%s: 칸·나가는 Γ 가 끈 판과 같고 오류 없음, 그물 0%s" % (nm, (" (" + ",".join(allow) + " 제외)") if allow else ""),
                  on["slots"] == off["slots"] and on["exit"] == off["exit"] and not on["errs"] and not off["errs"] and net0(on, allow),
                  (on["slots"] == off["slots"], on["exit"] == off["exit"], on["errs"], off["errs"], on["net"]))
        on, off = run(s, "om", True), run(s, "om", False)
        check("om: 부르는 쪽 memory(M 밖)만 바뀌면 켠 판 wm 맞음 1, 끈 판 0", on["hits"].get("wm", 0) == 1 and off["hits"].get("wm", 0) == 0,
              (on["hits"], off["hits"]))
        same("om", on, off)
        lo_on, lo_off, li_on, li_off = run(s, "lo", True), run(s, "lo", False), run(s, "li", True), run(s, "li", False)
        check("lo/li: 반복문 한 자리 gm — 넘긴 객체(M 안)가 바뀌는 li 는 바깥 객체만 바뀌는 lo 보다 덜 맞고, lo 는 켠 판이 끈 판보다 더 맞는다",
              li_on["hits"].get("gm", 0) < lo_on["hits"].get("gm", 0) and lo_off["hits"].get("gm", 0) < lo_on["hits"].get("gm", 0),
              (lo_on["hits"], lo_off["hits"], li_on["hits"], li_off["hits"]))
        same("lo", lo_on, lo_off)
        same("li", li_on, li_off)
        on, off = run(s, "oy", True), run(s, "oy", False)
        check("oy: Yul 이 닿는 ym 은 M = 전체 — 부르는 쪽 memory 만 바뀌어도 맞음 0", on["hits"].get("ym", 0) == 0, on["hits"])
        same("oy", on, off)
        # ((라) 2026-12-24 — LOG_impl I-218 이어서 114) 예전 mk 는 `return T(a)` 였는데 (라) 뒤에는 새 객체라 별칭을 안다(TOP 이 생기지 않고 tw 가
        #   두 번째에 맞는다). 걸음 안에서 TOP 별칭이 생기는 꼴을 그대로 시험하려고 배열 원소를 돌려주게 바꿨다((라)의 (다) — callee 안에서도 모름)
        on, off = run(s, "ot", True), run(s, "ot", False)
        check("ot: 걸음 안에서 TOP 별칭(함수가 돌려준 memory)이 생겨 쓰는 tw — 설계된 꼴로 mem_top 이 잡아 맞음 0, 구멍 그물(mem·mem_exit)은 0",
              on["hits"].get("tw", 0) == 0 and (on["net"].get("mem_top") or 0) >= 1, (on["hits"], on["net"]))
        same("ot", on, off)
        on, off = run(s, "tm", True), run(s, "tm", False)
        # (이어서 85 — sweep 그물이 찾음) 대상의 memory 파라미터 array 는 이름 그대로의 뿌리이면서 memory 객체 — M(별칭)으로 다뤄 그물이 걸리지 않아야 한다
        same("tm(대상 memory 파라미터를 callee 가 별칭으로 받음)", on, off)
        on, off = run(s, "og", True), run(s, "og", False)
        check("og: msg.sender 를 읽는 gs — F·G 밖(b)만 바뀌면 켠 판 맞음 1, 끈 판 0", on["hits"].get("gs", 0) == 1 and off["hits"].get("gs", 0) == 0,
              (on["hits"], off["hits"]))
        same("og", on, off)
        on, off = run(s, "oyt", True), run(s, "oyt", False)
        check("oyt: Yul timestamp() 를 읽는 yt(앞의 w() 가 깃발을 세워 두 호출의 깃발이 같다) — G = 전체여도 상태 b 는 밖이라 켠 판 맞음 1, 끈 판 0",
              on["hits"].get("yt", 0) == 1 and off["hits"].get("yt", 0) == 0, (on["hits"], off["hits"]))
        same("oyt", on, off)
        on, off = run(s, "to", True, "LT"), run(s, "to", False, "LT")
        check("LT.to: library 대상의 storage 파라미터 — s2(P 밖)만 바뀌면 켠 판 rd 맞음 1, 끈 판 0",
              on["hits"].get("rd", 0) == 1 and off["hits"].get("rd", 0) == 0, (on["hits"], off["hits"]))
        same("LT.to", on, off)
        on, off = run(s, "ti", True, "LT"), run(s, "ti", False, "LT")
        check("LT.ti: s(P 안)가 바뀌면 켜도 꺼도 rd 맞음 0", on["hits"].get("rd", 0) == 0 and off["hits"].get("rd", 0) == 0,
              (on["hits"], off["hits"]))
        same("LT.ti", on, off)
    finally:
        SF.P2 = True
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
