# -*- coding: utf-8 -*-
"""(2026-12-24, 검증 VERIFY_I 62 절 2·3 — LOG_impl I-218 이어서 99·100) 이름 없는 외부 반환 지점의 펼친 칸도 이름 없음.

엔진은 struct 반환을 필드 칸으로, 튜플 반환을 원소 칸([k])으로 펼친다(engine_api add_ireturn·arity 갈래). 이름 없음 표시를 칸 글로만 맞추던 판은
펼친 칸에 표시가 이어지지 않아, 해석이 읽지 않는 지점(Evaluation _ireturn_lookup_v23: 키 None → _NO_IRETURN)의 칸이 이름 있는 입력 칸으로 나왔다
(선정 2,653 함수 sweep 에서 152 칸). 고친 판: ireturnCall(호출 부분)이 이름 없는 틀 모음에 있으면 이름 없음.
꼴(이름 없는 지점 = 반복마다 바뀌는 인자 ks[i]):
  F1 struct 통째로 받음(memory 변수) — 필드 칸 .a·.b 모두 이름 없음(sweep 의 struct 필드 30 칸 꼴).
  F2 튜플 원소 — [0]·[1] 모두 이름 없음(sweep 의 튜플 원소 113 칸 꼴).
  F3 필드 하나만 읽음 — 읽는 .a 와 펼친 .b 모두 이름 없음(RewardsManager 꼴 9 칸: 예전엔 .a 만 이름 없음).
  F4 섞인 호출 글 — 한 modifier 를 다른 인자로 두 번 붙여 한 지점에 두 이름이 부딪히면 그 지점은 이름 없음(StartFlow ireturn_table 의 합침),
     그 틀이 본문의 다른 지점(이름 있음)과 같은 글이면 그 호출 글의 칸도 이름 없음(검증 62 절 2 — 이름 없는 자리에서 다른 도구만 값을 받지 않게).
     fcfg._v23_ireturn_mixed 에 그 글이 남는다(셈). 본문이 두 글을 다 읽어, 합친 틀이 어느 글을 따르든 섞인다.
  C  대조 — 이름 있는 지점의 struct·튜플 칸은 그대로 이름 있음이고 입력이 실행에 닿는다(y = 5).
불변: 이름 있는 IReturn 칸의 키에 이름 없는 자리 표시 `<?>` 가 없다.
  I  입력 쪽(이어서 101, 검증 63 절 2): 이름 없는 칸(f3)과 이름 없는 배열 칸의 원소(f5, _ireturn_element_slot)의 열쇠는 키 단위 입력 오류,
     빈 값은 입력 안 함, 상수를 넣은 열쇠(`s.info(7).a`)는 이름 없는 칸 거부가 아니다((+) 항목은 미구현이라 칸이 아님 오류 그대로).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_unnamed_expand.py"""
import contextlib, io, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


SRC = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;
interface IS {
    struct P {
        uint256 a;
        uint256 b;
    }
    function info(uint256 k) external view returns (P memory);
    function pair(uint256 k) external view returns (uint256, uint256);
    function arr(uint256 k) external view returns (uint256[] memory);
}
contract C {
    IS s;
    uint256[] ks;
    modifier pos(uint256 k) {
        require(s.info(k).a > 0);
        _;
    }
    function f1() external view returns (uint256 y) {
        for (uint256 i = 0; i < ks.length; i++) {
            IS.P memory p = s.info(ks[i]);
            y += p.a;
        }
    }
    function f2() external view returns (uint256 y) {
        for (uint256 i = 0; i < ks.length; i++) {
            (uint256 u, ) = s.pair(ks[i]);
            y += u;
        }
    }
    function f3() external view returns (uint256 y) {
        for (uint256 i = 0; i < ks.length; i++) {
            y += s.info(ks[i]).a;
        }
    }
    function f4(uint256 a, uint256 b) external view pos(a) pos(b) returns (uint256 y) {
        y = s.info(a).a + s.info(b).a;
    }
    function f5() external view returns (uint256 y) {
        for (uint256 i = 0; i < ks.length; i++) {
            uint256[] memory r = s.arr(ks[i]);
            y += r[0];
        }
    }
    function c1(uint256 k) external view returns (uint256 y) {
        IS.P memory p = s.info(k);
        (uint256 u, ) = s.pair(k);
        y = p.a + u;
    }
}
"""


def derive(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="C", func=fn)
        st = s.structure(contract="C", func=fn)
    fs = s._ca.contract_cfgs["C"].functions.get(fn)
    fc = next(iter(fs.values())) if isinstance(fs, dict) else fs
    irs = [d for d in st.debug_slots if d.kind == "IReturn"]
    return s, irs, fc


def named_q(irs):
    return [d.key for d in irs if not d.unnamed and "<?>" in d.key]


def main():
    print("[F1·F2·F3] 반복마다 바뀌는 인자 — 펼친 칸 모두 이름 없음")
    for fn, want in (("f1", {".a", ".b"}), ("f2", {"[0]", "[1]"}), ("f3", {".a", ".b"})):
        _s, irs, _fc = derive(fn)
        got = {(d.ireturnTail, bool(d.unnamed)) for d in irs}
        check("%s: IReturn 칸 꼬리 %s 가 모두 이름 없음" % (fn, sorted(want)), got == {(t, True) for t in want}, sorted(got))
        check("%s: 이름 있는 칸 키에 <?> 없음" % fn, not named_q(irs), named_q(irs))
    print("[F4] 섞인 호출 글 — 한 지점에서 두 이름이 부딪혀 이름 없는 틀이, 다른 지점의 이름 있는 키와 같은 글")
    _s, irs, fc = derive("f4")
    mixed = list(getattr(fc, "_v23_ireturn_mixed", None) or [])
    # 합친 지점의 틀 글은 부딪힌 두 기록 가운데 나중 것을 따른다(StartFlow ireturn_table) — 본문이 두 글을 다 읽게 해 어느 쪽이어도 섞이게 한다
    check("f4: 섞인 호출 글 하나가 셈에 남는다(_v23_ireturn_mixed)", len(mixed) == 1 and mixed[0] in ("s.info(a)", "s.info(b)"), mixed)
    if len(mixed) == 1:
        other = "s.info(b)" if mixed[0] == "s.info(a)" else "s.info(a)"
        sib = [(d.key, bool(d.unnamed)) for d in irs if d.ireturnCall == mixed[0]]
        check("f4: 섞인 호출 글(%s)의 칸(.a·.b)은 이름 없음" % mixed[0], len(sib) == 2 and all(u for _k, u in sib), sib)
        oth = [(d.key, bool(d.unnamed)) for d in irs if d.ireturnCall == other]
        check("f4: 섞이지 않은 호출 글(%s)의 칸은 이름 있음" % other, len(oth) == 2 and not any(u for _k, u in oth), oth)
    print("[C] 대조 — 이름 있는 지점은 그대로, 입력이 실행에 닿는다")
    s, irs, _fc = derive("c1")
    got = sorted((d.key, bool(d.unnamed)) for d in irs)
    check("c1: struct 필드·튜플 원소 칸이 이름 있음", got == [("s.info(k).a", False), ("s.info(k).b", False),
                                                     ("s.pair(k)[0]", False), ("s.pair(k)[1]", False)], got)
    vals = {d.key: {"t": "interval", "lo": "2", "hi": "2"} if d.key in ("s.info(k).a",) else {"t": "interval", "lo": "3", "hi": "3"}
            for d in irs}
    vals["k"] = {"t": "interval", "lo": "1", "hi": "1"}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        ev = s.evaluate(vals, contract="C", func="c1")
    ex = next(n for n in ev.cfg.nodes if n.id == ev.cfg.exit).state or {}
    errs = [d.message[:160] for d in (ev.diagnostics or []) if d.severity == "error"]
    check("c1: .a = 2, [0] = 3 → y = 5", str(ex.get("y")) == "[5,5]" and not errs, (ex.get("y"), errs))
    print("[I] 입력 쪽 — 이름 없는 칸의 열쇠는 키 단위 입력 오류(설계 3 절 3, 검증 63 절 2), 빈 값은 입력 안 함, 다른 열쇠는 예전 그대로")
    UN = "이름 없는 외부 반환값 지점이라 입력 칸이 아니다"

    def errs_of(fn, vals):
        s_, _irs, _fc = derive(fn)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ev_ = s_.evaluate(vals, contract="C", func=fn)
        return [str(d.message) for d in (ev_.diagnostics or []) if d.severity == "error"]

    _s, irs3, _fc = derive("f3")
    k3 = next((d.key for d in irs3 if d.ireturnTail == ".a"), None)
    e = errs_of("f3", {k3: {"t": "interval", "lo": "5", "hi": "5"}}) if k3 else ["칸 없음"]
    check("f3: 이름 없는 칸 %s = 5 → 입력 오류(이름 없는 지점)" % k3, any(k3 in m and UN in m for m in e), e)
    e = errs_of("f3", {k3: {"t": "interval", "lo": "", "hi": ""}}) if k3 else ["칸 없음"]
    check("f3: 같은 칸의 빈 값 → 오류 없음(입력 안 함)", not any(UN in m for m in e), e)
    e = errs_of("f3", {"s.info(7).a": {"t": "interval", "lo": "5", "hi": "5"}})
    check("f3: 상수를 넣은 열쇠 s.info(7).a 는 이름 없는 칸 거부가 아니다((+) 항목은 미구현 — 칸이 아님 오류 그대로)",
          any("s.info(7).a" in m for m in e) and not any(UN in m for m in e), e)
    _s, irs5, _fc = derive("f5")
    box = next((d for d in irs5 if getattr(d, "arrayElements", None)), None)
    check("f5: 이름 없는 IReturn 배열 칸(원소 목록 입력)이 있다", box is not None and box.unnamed, [(d.key, d.unnamed, bool(d.arrayElements)) for d in irs5])
    if box is not None:
        ek = box.key + "[1]"
        e = errs_of("f5", {ek: {"t": "interval", "lo": "5", "hi": "5"}})
        check("f5: 그 원소 열쇠 %s = 5 → 입력 오류(이름 없는 지점, _ireturn_element_slot)" % ek, any(ek in m and UN in m for m in e), e)
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
