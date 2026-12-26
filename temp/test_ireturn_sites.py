# -*- coding: utf-8 -*-
"""(v23 IReturn, 2026-12-23 검증 요청 — VERIFY_I-2026-12-22-218 13 절) 외부 호출 지점의 꼴 행렬.
(2026-12-26 통째 고침 — 사용자 결정 "응 모두 제안한대로", IQDebug_w23_aux/IRETURN_WHOLE_DESIGN.md·IRETURN_NAME_DEFECT.md 2 판, LOG_impl I-218 이어서 181–)
기대 바뀜 셋: (가) 받는 쪽 캐스트 `I(a)` 는 칸 글에서 지운다 — 키 `a.m(…)`(호출의 정체 = 받는 주소·서명·인자). (나) 이름 없는 지점(반복 조건의 삼항
받는 쪽, fl)은 자리 번호 이름 `글#1`(호출식의 정규 글 + 자리 번호, DebugSlot.siteNamed — 이어서 186)이고 표 키도 그 글이며 값을 받는다(I127 해결). (다) 8 의 모든 칸 입력에 자리 번호 칸도 넣는다.

칸 도출(StartFlow.ireturn_table)과 해석기가 "IReturn 지점인가" 를 따로 정하므로, 두 판정이 모든 꼴에서 같은지 본다.
축: 받는 쪽 6(상태변수·캐스트·내부 함수 반환·struct 멤버·배열 원소·삼항) × 옵션 2 × 이름 붙인 인자 2 × 멤버 이름 11(m 과 주소 내장 이름과
겹치는 transfer·send·call·push·pop·balance·delegatecall·staticcall·code·codehash) × 자리 11(문장·대입·열쇠·require·if·return·반복 조건·modifier 인자·try·
단락 오른쪽·삼항 갈래) × 함수 종류 3(view·비-view(payable)·반환 없음 — 반환 없음은 값 자리에 못 쓰므로 문장·try 만).
수 = 6·2·2·11 = 264 꼴 × (view 11 + 비-view 11 + 반환 없음 2) = 6,336 함수(자리 11: 위 10 에 열쇠 자리 y = mp[E] 를 더함). 그 밖에 비-view 결과의 이름 2 줄, 주소 내장 대조 8 줄, 반복 인자 4 줄.
단언(함수마다):
  1. 표 지점은 하나이고 해석기가 그 지점을 물었다 — 묻지 않음(unasked)·평가하지 않음(unseen) 0, 표에 없는 지점 오류 없음.
  2. 표의 키 = 기대 글(받는 쪽 시작 식 + 인자 선언 차례, 반복 조건의 삼항 받는 쪽은 None = 이름 없는 지점).
  3. IReturn 칸: view 만 하나(이름 = 키, 키가 None 이면 이름 없는 칸), 비-view·반환 없음은 없다(ireturn_rejected, M5). 오류 진단 없음.
  4. 옛 스캔(칸 메타·반환 접근 꼬리)과 StartFlow 의 지점이 같다 — fcfg._v23_ireturn_unmatched 가 빈 목록.
  6. 열쇠 자리(y = mp[E]): view 결과는 이름 있는 칸 mp[키], 비-view 결과는 이름이 없어 전체 칸 mp(같은 글이어도 같은 값이 아니다).
  7. 열쇠 자리 실행(검증 2026-12-23 20 절 (1), 이어서 60 의 5 (ii)로 고침): mp[키] 칸은 열쇠가 외부 반환값이라 varMode = False(구체 키로 입력,
     IReturn 은 범위 허용 — INPUT_KEY_MODEL_DESIGN §3.1). view·이름 있는 키면 IReturn 키 = 5, mp[5] = 7 → y = [7,7]. 짝: IReturn = [4,5], mp[5] = 7
     → y 는 7 을 포함하되 7 하나가 아니다(mp[4] 는 모름 — 선택자 칸). match_slot 이 m[5] 를 v23 키 글 칸의 구체 칸으로 받는지까지 본다.
  8. 모든 칸 입력(검증 이어서 60 보완 4): 도출된 이름 있는 칸마다 값을 넣으면 입력 오류가 없다. varMode = False 이고 열쇠에 IReturn 이 든 칸
     (indexIReturns)은 그 IReturn 값(5)으로 구체 키를 만들어 넣는다. 그 밖의 varMode = False 칸은 넣지 않고 센다(skipvm).
  5. 대입 자리(y = E): 입력 없는 결과는 선언 반환 타입의 모름(uint8 전체 [0,255]) — 주소 내장으로 읽으면 다른 값이 된다(반환 타입을 uint8 로
     둔 까닭: 내장 balance 의 값이 uint256 ⊤ 라 반환이 uint256 이면 이 단언이 빈 통과가 된다 — 검증 2026-12-23).
셈(끝에 찍음, 꼴마다 0 이 아닌 경우 수): missing = 물었는데 표에 없음, unasked = 평가했는데 IReturn 으로 묻지 않음, unseen = 표에 있는데 평가하지 않음
(Engine.iq_check — 정의는 Engine.interpret_function_cfg_for_debug 의 finally).
실행: `python temp/test_ireturn_sites.py [K N]` — 묶음 N 개 가운데 K 번째(0 부터)만."""
import contextlib, io, itertools, os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import engine_api
from Dependencies.main import slice_solidity

FAILS = []
BY_NAME = {}
TALLY = dict.fromkeys(["ran", "exception", "table!=1", "asked!=1", "missing", "unasked", "unseen", "key", "value", "keyslot", "keyval", "keyrange",
                       "inputerr", "skipvm", "slots", "errs", "unmatched", "idxir"], 0)
IDXIR_DIFF = []      # (v23 ②) 출처와 옛 글 찾기의 모음만 다른 칸 — 실패가 아니라 목록(판정이 다르면 idxir 로 실패)


def _iv(lo, hi=None):
    return {"t": "interval", "lo": str(lo), "hi": str(lo if hi is None else hi)}


def _y_of(ev):
    ex = next((n for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
    return str(((ex.state or {}) if ex is not None else {}).get("y"))


def _ival(t):
    """'[lo,hi]' → (lo, hi) | None."""
    import re as _r
    m = _r.fullmatch(r"\[(-?\d+),(-?\d+)\]", t or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def all_inputs(slots):
    """8. 이름 있는 칸마다 값 — IReturn 은 5(값 하나), 그 밖은 종류대로. varMode = False 칸: 열쇠에 IReturn 이 들면 그 값으로 구체 키, 아니면 뺀다."""
    out, skipped, irv = {}, 0, {}
    for d in slots:
        if d.kind == "IReturn" and getattr(d, "valueKind", None) == "interval":
            irv[getattr(d, "ireturnCall", None) or d.key] = "5"
    for d in slots:
        vk = getattr(d, "valueKind", None)
        v = (_iv(5) if d.kind == "IReturn" else _iv(3)) if vk == "interval" else {"t": "bool", "v": "true"} if vk == "bool" else \
            {"t": "address", "id": "0xA1"} if vk == "address" else None
        if v is None:
            continue
        k = d.key
        if getattr(d, "container", None) and getattr(d, "varMode", None) is False:
            irs = getattr(d, "indexIReturns", None) or []
            if not irs or any(x not in irv for x in irs):
                skipped += 1
                continue
            for x in sorted(irs, key=len, reverse=True):
                k = k.replace(x, irv[x])
        out[k] = v
    return out, skipped


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


NAMES = ["m", "transfer", "send", "call", "push", "pop", "balance", "delegatecall", "staticcall", "code", "codehash"]
# (2026-12-23 검증 요청) 반환 타입은 uint8 — 주소 내장 길의 값(transfer 없음·send bool·call 튜플·balance uint256 ⊤·code bytes·codehash bytes32)이
#   모두 기대값(uint8 의 모름 [0,255])과 달라야 대입 자리 값 단언이 빈 통과가 되지 않는다
KINDS = {"V": "view returns (uint8)", "N": "payable returns (uint8)", "R": ""}
OPTS = {"V": "{gas: 5}", "N": "{value: 1, gas: 5}", "R": "{gas: 5}"}
RECVS = ["sv", "cast", "getter", "struct", "elem", "tern",
         # (2026-12-23 검증 — 결함 A 의 시험 빈틈) 받는 쪽이 지역·파라미터·이름 있는 반환·지역 storage 포인터·callee 지역
         "loc", "par", "nret", "sptr", "cloc"]
POS_VAL = ["stmt", "assign", "key", "req", "if", "ret", "loop", "mod", "try", "short", "tbranch"]
U8 = "[0,255]"
POS_NORET = ["stmt", "try"]


def recv_text(r, k):
    return {"sv": "t" + k, "cast": "I%s(a)" % k, "getter": "g%s()" % k, "struct": "s%s.t" % k, "elem": "ar%s[1]" % k,
            "tern": "(y > 0 ? t%s : u%s)" % (k, k), "loc": "l" + k, "par": "p" + k, "nret": "rr", "sptr": "pt%s.t" % k, "cloc": "l" + k}[r]


def allowed(r, pos):
    """받는 쪽 r 이 자리 pos 에 올 수 있는가 — 본문 지역·이름 있는 반환은 modifier 인자에서 보이지 않는다, 이름 있는 반환을 둘 두면
    return 자리가 튜플이 된다, callee 지역의 호출은 내부 호출이라 try 에 못 쓴다."""
    if pos == "mod" and r in ("loc", "nret", "sptr"):
        return False
    if pos == "ret" and r == "nret":
        return False
    if pos == "try" and r == "cloc":
        return False
    return True


def recv_name(r, k, pos):
    """받는 쪽의 시작 식(설계 3 절 1). 삼항은 시작 식들로만 된 식이라 그 자체가 이름이다(dG[i > 2 ? msg.sender : address(this)] 와 같은 규칙).
    다만 반복 조건 자리에서는 본문이 y 를 바꾸므로 바퀴마다 받는 쪽이 달라 이름이 없다(None = 이름 없는 지점)."""
    if r == "tern":
        return None if pos == "loop" else "(y > 0 ? t%s : u%s)" % (k, k)
    return {"sv": "t" + k, "cast": "a", "getter": "t" + k, "struct": "s%s.t" % k, "elem": "ar%s[1]" % k,
            "loc": "t" + k, "par": "p" + k, "nret": "t" + k, "sptr": "s%s.t" % k, "cloc": "t" + k}[r]       # (통째 (가)) 캐스트를 지운 받는 주소


def body_of(pos, k, call):
    """(함수 머리의 modifier, 본문)."""
    if pos == "stmt":
        return "", "        %s;" % call
    if pos == "req":
        return "", "        require(%s > 0);" % call
    if pos == "if":
        return "", "        if (%s > 0) {\n            y = 1;\n        }" % call
    if pos == "ret":
        return "", "        return %s;" % call
    if pos == "loop":
        return "", "        while (%s > y) {\n            y += 1;\n        }" % call
    if pos == "mod":
        return " md(%s)" % call, "        y = 1;"
    if pos == "try":
        if k == "R":
            return "", "        try %s {\n            y = 1;\n        } catch {\n            y = 0;\n        }" % call
        return "", "        try %s returns (uint8 v) {\n            y = v;\n        } catch {\n            y = 0;\n        }" % call
    if pos == "short":
        return "", "        o = y == 0 && %s > 0;" % call
    if pos == "assign":
        return "", "        y = %s;" % call
    if pos == "key":
        return "", "        y = mp[%s];" % call
    if pos == "tbranch":
        return "", "        y = y > 3 ? %s : 0;" % call
    raise ValueError(pos)


def cases():
    out = []
    for k in KINDS:
        for pos in (POS_VAL if k != "R" else POS_NORET):
            for r, opt, named, nm in itertools.product(RECVS, (False, True), (False, True), NAMES):
                if not allowed(r, pos):
                    continue
                call = "%s.%s%s(%s)" % (recv_text(r, k), nm, OPTS[k] if opt else "", "{b: x, a: 2}" if named else "2, x")
                rn = recv_name(r, k, pos)
                key = None if rn is None else "%s.%s(2,x)" % (rn, nm)
                out.append(dict(k=k, pos=pos, r=r, opt=opt, named=named, nm=nm, call=call, key=key))
    return out


def header(k):
    fns = "\n".join("    function %s(uint256 a, uint256 b) external %s;" % (n, KINDS[k]) for n in NAMES)
    return "interface I%s {\n%s\n}\n" % (k, fns)


def source(group):
    parts = ["// SPDX-License-Identifier: MIT\npragma solidity ^0.8.0;\n"] + [header(k) for k in KINDS]
    st = []
    for k in KINDS:
        st.append("    struct S%s {\n        I%s t;\n    }\n    I%s t%s;\n    I%s u%s;\n    S%s s%s;\n    I%s[3] ar%s;\n"
                  "    function g%s() internal view returns (I%s) {\n        return t%s;\n    }\n" % ((k,) * 13))
    fns = []
    for i, c in group:
        k, r = c["k"], c["r"]
        place = "cl%d()" % i if r == "cloc" else c["call"]
        mod, body = body_of(c["pos"], k, place)
        pre, params, rets = "", "", "uint256"
        if r == "loc":
            pre = "        I%s l%s = t%s;\n" % (k, k, k)
        elif r == "par":
            params = "I%s p%s" % (k, k)
        elif r == "nret":
            pre, rets = "        rr = t%s;\n" % k, "uint256 o0, I%s rr" % k
        elif r == "sptr":
            pre = "        S%s storage pt%s = s%s;\n" % (k, k, k)
        elif r == "cloc":
            # callee 지역: 호출은 callee 안에서 — 받는 쪽 이름은 시작 식(t…)
            if k == "R":
                fns.append("    function cl%d() internal {\n        I%s l%s = t%s;\n        %s;\n    }\n" % (i, k, k, k, c["call"]))
            else:
                fns.append("    function cl%d() internal returns (uint8) {\n        I%s l%s = t%s;\n        return %s;\n    }\n"
                           % (i, k, k, k, c["call"]))
        fns.append("    function f%d(%s) public%s returns (%s) {\n%s%s\n    }\n" % (i, params, mod, rets, pre, body))
    return "".join(parts) + "contract C {\n    uint256 x;\n    uint256 y;\n    bool o;\n    address a;\n    mapping(uint256 => uint256) mp;\n" + "".join(st) + \
        "    modifier md(uint256 v) {\n        y = v;\n        _;\n    }\n" + "".join(fns) + "}\n"


def run_group(group):
    src = source(group)
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        st0 = s.analyze(slice_solidity(src), contract="C", func="f%d" % group[0][0])
    errs0 = [d.message for d in (st0.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    if errs0:
        check("소스가 분석된다(묶음 첫 f%d)" % group[0][0], False, errs0[:3])
        return
    for i, c in group:
        name = "f%d %s %s %s%s%s %s" % (i, c["k"], c["pos"], c["r"], " opt" if c["opt"] else "", " named" if c["named"] else "", c["nm"])
        exc, st, errs, yv = None, None, [], None
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                st = s.structure(contract="C", func="f%d" % i)
                ev = s.evaluate({}, contract="C", func="f%d" % i)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
            ex = next((n for n in ev.cfg.nodes if n.id == ev.cfg.exit), None)
            yv = str(((ex.state or {}) if ex is not None else {}).get("y"))
        except Exception as e:                  # noqa: BLE001 — 한 경우가 뒤를 가리지 않게(검증 요청) 예외도 FAIL 로 센다
            exc = "%s: %s" % (type(e).__name__, str(e)[:200])
        chk = getattr(s._ca.engine, "iq_check", None) or {}     # 예외가 나도 실행 끝(finally)에서 셈을 남긴다
        fs = s._ca.contract_cfgs["C"].functions.get("f%d" % i)
        fc = next(iter(fs.values())) if isinstance(fs, dict) else fs
        unm = getattr(fc, "_v23_ireturn_unmatched", None)
        irs = [(d.key, bool(getattr(d, "siteNamed", False))) for d in (st.debug_slots if st is not None else []) if d.kind == "IReturn"]
        sk = {d.key for d in (st.debug_slots if st is not None else [])}
        kv = kr = None                          # 7. 열쇠 자리 실행 — 셈(chk)을 읽은 뒤 다시 실행한다
        ie, skipvm = None, 0                    # 8. 모든 칸 입력
        if exc is None and st is not None:
            try:
                ins, skipvm = all_inputs(st.debug_slots)
                with contextlib.redirect_stdout(io.StringIO()):
                    ev4 = s.evaluate(ins, contract="C", func="f%d" % i)
                ie = [str(d.message)[:160] for d in (ev4.diagnostics or []) if getattr(d, "severity", "error") == "error"]
            except Exception as e:              # noqa: BLE001
                ie = ["예외 %s: %s" % (type(e).__name__, str(e)[:160])]
        if c["pos"] == "key" and c["k"] == "V" and c["key"] is not None and exc is None:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    ev2 = s.evaluate({c["key"]: _iv(5), "mp[5]": _iv(7)}, contract="C", func="f%d" % i)
                e2 = [str(d.message)[:120] for d in (ev2.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                kv = _y_of(ev2) if not e2 else "오류 %s" % e2
                with contextlib.redirect_stdout(io.StringIO()):
                    ev3 = s.evaluate({c["key"]: _iv(4, 5), "mp[5]": _iv(7)}, contract="C", func="f%d" % i)
                e3 = [str(d.message)[:120] for d in (ev3.diagnostics or []) if getattr(d, "severity", "error") == "error"]
                kr = _y_of(ev3) if not e3 else "오류 %s" % e3
            except Exception as e:              # noqa: BLE001
                kv = kr = "예외 %s: %s" % (type(e).__name__, str(e)[:160])
        if c["k"] != "V":
            want_slots = []
        elif c["key"] is None:
            want_slots = "unnamed"
        else:
            want_slots = [(c["key"], False)]
        # (통째 (나)) 이름 없는 지점 = 자리 번호 칸 하나(siteNamed, `글#1` — 호출식의 정규 글 + 자리 번호), 표 키 = 그 글
        slots_ok = (len(irs) == 1 and irs[0][1] and irs[0][0].endswith("#1")) if want_slots == "unnamed" else irs == want_slots
        want_tkey = (irs[0][0] if irs else "칸 없음") if (want_slots == "unnamed") else c["key"]
        flags = {"exception": exc is not None, "table!=1": chk.get("table") != 1, "asked!=1": chk.get("asked") != 1,
                 "missing": bool(chk.get("missing")), "unasked": bool(chk.get("unasked")), "unseen": bool(chk.get("unseen")),
                 "key": chk.get("keys") != [want_tkey],
                 # (2026-12-23) 값 자리: 입력 없는 외부 호출의 결과는 선언 반환 타입의 모름(uint8 전체) — 주소 내장으로 읽으면 다른 값
                 "value": c["pos"] == "assign" and exc is None and yv != U8,
                 # (2026-12-23 검증 ① 조건 (1)) 열쇠 자리: view 결과는 이름 있는 칸 mp[키], 비-view 결과는 이름이 없어 전체 칸 mp(고침 7)
                 "keyslot": c["pos"] == "key" and st is not None and not (
                     (("mp[%s]" % c["key"]) in sk and "mp" not in sk) if c["k"] == "V" and c["key"] is not None
                     else ("mp" in sk and not any(x.startswith("mp[") for x in sk))),
                 "keyval": kv is not None and kv != "[7,7]",
                 "keyrange": kr is not None and not (_ival(kr) is not None and _ival(kr)[0] <= 7 <= _ival(kr)[1] and _ival(kr) != (7, 7)),
                 "inputerr": bool(ie), "slots": not slots_ok, "errs": bool(errs), "unmatched": unm != [],
                 # (v23 ②, 검증 25 절 (2)) indexIReturns 판정: 출처 표와 옛 글 찾기의 있음/없음이 같다(idxir_mismatch 0)
                 "idxir": bool(chk.get("idxir_mismatch"))}
        for x_ in chk.get("idxir_diff") or []:
            IDXIR_DIFF.append((name, x_.get("key"), sorted(x_.get("prov") or []), sorted(x_.get("text") or [])))
        TALLY["ran"] += 1
        TALLY["skipvm"] += skipvm
        if any(flags.values()):
            BY_NAME[c["nm"]] = BY_NAME.get(c["nm"], 0) + 1
        for f_, v_ in flags.items():
            TALLY[f_] += int(v_)
        check(name, not any(flags.values()), dict(call=c["call"], exc=exc, y=yv, y7=kv, y45=kr, inerr=ie, check=chk, slots=irs, want=want_slots, errs=errs, unmatched=unm))


NV_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function v(uint256 a) external view returns (uint256);
    function n(uint256 a) external returns (uint256);
}
contract C {
    IT t;
    uint256 y;
    mapping(uint256 => uint256) mp;
    function fv() public {
        y = mp[t.v(1)] + mp[t.v(1)];
    }
    function fn_() public {
        y = mp[t.n(1)] + mp[t.n(1)];
    }
}
"""


def nonview_names():
    """(2026-12-23) 비-view 함수의 결과에는 이름이 없다 — 부를 때마다 다를 수 있고 칸도 아니다(M5). view 는 같은 서명 = 같은 값(설계 3 절)."""
    print("[비-view 결과의 이름]")
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(NV_SRC), contract="C", func="fv")
    out = {}
    for fn in ("fv", "fn_"):
        with contextlib.redirect_stdout(io.StringIO()):
            st = s.structure(contract="C", func=fn)
            ev = s.evaluate({}, contract="C", func=fn)
        out[fn] = sorted(d.key for d in st.debug_slots)
    check("view: 같은 서명의 두 결과는 같은 이름 — 칸 mp[t.v(1)] 하나(전체 칸 mp 없음)",
          "mp[t.v(1)]" in out["fv"] and "mp" not in out["fv"], out["fv"])
    check("비-view: 결과에 이름이 없다 — t.n(1) 이 든 칸이 없고 열쇠를 모르는 읽기라 전체 칸 mp",
          not any("t.n(" in k for k in out["fn_"]) and "mp" in out["fn_"], out["fn_"])


BI_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    address a;
    uint256 y;
    bool o;
    bytes32 h;
    bytes r;
    function fbal() public {
        y = address(a).balance;
    }
    function fcode() public {
        y = address(a).code.length;
    }
    function fhash() public {
        h = address(a).codehash;
    }
    function ftransfer() public {
        payable(a).transfer(y);
    }
    function fsend() public {
        o = payable(a).send(y);
    }
    function fcall() public {
        (o, r) = a.call("");
    }
    function fstatic() public {
        (o, r) = a.staticcall("");
    }
    function fdelegate() public {
        (o, r) = a.delegatecall("");
    }
}
"""


def builtin_control():
    """(2026-12-23 검증 요청) 대조: 주소의 내장 멤버(같은 이름)는 IReturn 지점이 아니다 — 표 0, 물음 0, 칸 없음, 오류 없음."""
    print("[주소 내장 대조]")
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(BI_SRC), contract="C", func="fbal")
    for fn in ("fbal", "fcode", "fhash", "ftransfer", "fsend", "fcall", "fstatic", "fdelegate"):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                st = s.structure(contract="C", func=fn)
                ev = s.evaluate({}, contract="C", func=fn)
            chk = getattr(s._ca.engine, "iq_check", None) or {}
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
            irs = [d.key for d in st.debug_slots if d.kind == "IReturn"]
            check("%s: 주소 내장 — 표 0·물음 0·IReturn 칸 없음·오류 없음" % fn,
                  chk.get("table") == 0 and chk.get("asked") == 0 and not irs and not errs, (chk, irs, errs))
        except Exception as e:                  # noqa: BLE001
            check("%s: 주소 내장" % fn, False, "%s: %s" % (type(e).__name__, str(e)[:200]))


LOOP_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function m(address a, uint256 b) external view returns (uint256);
}
contract C {
    IT tV;
    address[] list;
    uint256 y;
    mapping(uint256 => uint256) mp;
    function fl() public {
        for (uint256 i = 0; i < list.length; i++) {
            y += tV.m(list[i], 2);
        }
    }
    function fk() public {
        for (uint256 i = 0; i < list.length; i++) {
            y += mp[tV.m(list[i], 2)];
        }
    }
    function f0() public {
        y = tV.m(list[0], 2);
    }
}
"""


def loop_args():
    """(2026-12-23, test_gen_ireturn 이 찾음) 반복 변수 자리표시자가 IReturn 칸 이름에 새어 나오지 않는다 — 바퀴마다 다른 인자는 이름 없는 지점."""
    print("[반복 인자]")
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(LOOP_SRC), contract="C", func="fl")
    out = {}
    for fn in ("fl", "fk", "f0"):
        with contextlib.redirect_stdout(io.StringIO()):
            st = s.structure(contract="C", func=fn)
            ev = s.evaluate({}, contract="C", func=fn)
        out[fn] = ([(d.key, d.kind, bool(getattr(d, "siteNamed", False))) for d in st.debug_slots],
                   getattr(s._ca.engine, "iq_check", None) or {},
                   [str(d.message)[:120] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"])
    bad = [k for sl, _c, _e in out.values() for k, _kd, _u in sl if any(ch in k for ch in "\x00\x01\x02\x03\x05")]
    check("어느 칸 이름에도 내부 표시 글자(\\x00–\\x03, 2.3-3 자리표시 \\x05)가 없다", not bad, bad)
    sl, chk, errs = out["fl"]
    irs = [(k, u) for k, kd, u in sl if kd == "IReturn"]
    check("fl: tV.m(list[i], 2) = 자리 번호 칸 하나 tV.m(list[i],2)#1(siteNamed, 소스 글#k), 표 키도 그 글, 셈 0",
          irs == [("tV.m(list[i],2)#1", True)] and chk.get("keys") == ["tV.m(list[i],2)#1"] and not chk.get("missing") and not chk.get("unasked") and not errs,
          (irs, chk, errs))
    sl, chk, errs = out["fk"]
    # (2026-12-26 이어서 189) 설계 2.3-3·DECISIONS 9: 조회 결과가 mapping 열쇠로 흘러가면 선택자 칸 — 그 조회 자리의 칸 키(자리 번호 글#k)를 넣은 이름.
    #   예전 기대(전체 칸 mp)는 2.3-3 이전 "이름 없는 지점" 규칙이었다.
    mps = [(k, kd, u) for k, kd, u in sl if k == "mp" or k.startswith("mp[")]
    check("fk: 자리 번호 조회 결과를 열쇠로 읽으면 선택자 칸 mp[tV.m(list[i],2)#1] 하나(전체 칸 mp 없음)와 자리 번호 IReturn 칸",
          mps == [("mp[tV.m(list[i],2)#1]", "StateVar", False)] and ("tV.m(list[i],2)#1", "IReturn", True) in sl and not errs, (sl, errs))
    sl, chk, errs = out["f0"]
    check("f0: 반복 밖 tV.m(list[0], 2) 는 이름 있는 칸", ("tV.m(list[0],2)", "IReturn", False) in sl and not errs, (sl, errs))


MP_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IV {
    function m(uint256 a, uint256 b) external view returns (uint8);
}
interface IN {
    function m(uint256 a, uint256 b) external payable returns (uint8);
}
contract C {
    IV tV;
    IN tN;
    uint256 x;
    uint256 y;
    modifier mq(IV q) {
        y = q.m(2, x);
        _;
    }
    modifier mn(IN q) {
        y = q.m(2, x);
        _;
    }
    modifier mloc() {
        IV l = tV;
        y = l.m(2, x);
        _;
    }
    function fq() public mq(tV) {
        x = 1;
    }
    function fn_() public mn(tN) {
        x = 1;
    }
    function floc() public mloc {
        x = 1;
    }
}
"""


def mod_params():
    """(2026-12-23 검증 — 받는 쪽 축) modifier 파라미터·modifier 지역이 받는 쪽인 외부 호출: 칸 이름 = 시작 식(tV.m(2,x)), 비-view 는 칸 없음,
    셈 0, 모든 칸 입력 오류 없음."""
    print("[modifier 파라미터·지역 받는 쪽]")
    with contextlib.redirect_stdout(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(MP_SRC), contract="C", func="fq")
    for fn, want in (("fq", [("tV.m(2,x)", False)]), ("fn_", []), ("floc", [("tV.m(2,x)", False)])):
        with contextlib.redirect_stdout(io.StringIO()):
            st = s.structure(contract="C", func=fn)
            ev = s.evaluate({}, contract="C", func=fn)
        chk = getattr(s._ca.engine, "iq_check", None) or {}
        irs = [(d.key, bool(getattr(d, "siteNamed", False))) for d in st.debug_slots if d.kind == "IReturn"]
        errs = [str(d.message)[:120] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        ins, _sk = all_inputs(st.debug_slots)
        with contextlib.redirect_stdout(io.StringIO()):
            ev4 = s.evaluate(ins, contract="C", func=fn)
        ie = [str(d.message)[:120] for d in (ev4.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        check("%s: IReturn 칸 %s, 셈 0, 오류 없음, 모든 칸 입력 오류 없음" % (fn, want),
              irs == want and chk.get("table") == 1 and chk.get("asked") == 1 and not chk.get("missing") and not chk.get("unasked")
              and not chk.get("unseen") and not errs and not ie, (irs, chk, errs, ie))


def main():
    allc = list(enumerate(cases()))
    k_, n_ = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
    mine = [x for j, x in enumerate(allc) if j % n_ == k_]
    print("경우 %d 가운데 %d (묶음 %d/%d)" % (len(allc), len(mine), k_, n_))
    for j in range(0, len(mine), 24):
        run_group(mine[j:j + 24])
    print("셈(0 이 아닌 경우 수): %s" % TALLY)
    print("이름별 실패 수: %s" % {n: BY_NAME.get(n, 0) for n in NAMES})
    print("idxir_diff(모음만 다른 칸, 실패 아님) %d 줄" % len(IDXIR_DIFF))
    for d_ in IDXIR_DIFF:
        print("    idxir_diff %s | %s | 출처 %s | 글 %s" % d_)
    if k_ == 0:
        nonview_names()
        builtin_control()
        loop_args()
        mod_params()
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
