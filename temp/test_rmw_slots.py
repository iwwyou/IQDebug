# -*- coding: utf-8 -*-
"""(2026-12-25, LOG_impl I-2026-12-24-218 이어서 165– · 검증 VERIFY_I §132·§133) 식 안의 쓰기(후위·전위 ++·--, `(n += 2)`) × 읽는 자리 22 곳.
대상 temp/rmw/RMW.sol(gen_rmw.py 가 만든다), 기대값 temp/rmw/rmw_evm.json(forge 실측 — 함수마다 새 배포·같은 상태, IQDebug_w23_aux/pending/rmw/forge_rmw).
상태: n = 5, m[k] = 10k+1, mv[k] = 10k+2, mm[i][j] = 100i+j+3, sm[i].w[j] = 100i+j+7, h.n = 5, ext.get(x) = x+100.
(이어서 167, 검증 §135 4) 호출 꼴 묶음 f_*_call — 상태를 바꾸는 내부 호출·자기 호출·storage 참조 인자·view 호출이 이항·사슬·열쇠·멤버 앞부분에.
  사슬 `mm[n][n++]`(f_chain1_*)도 이름 단언을 통과해야 한다(해석은 SideEffectUnsupported 로 멈춤).
(이어서 169, 검증 §138) 이름 있는 반환 꼴 f_*_nr — callee 의 이름 있는 반환 값 2·3 개(서로 다른 상태)를 부르는 쪽이 열쇠 이름에 쓴다(값이 서로
  섞이면 이름·출구 단언이 틀린다). 사슬 바탕 삼항 꼴 f_tb*_tb — 원소 칸 = 두 갈래의 원소, 바탕 컨테이너는 칸이 아니다.
단언(함수마다):
  1. 칸 n 이 있다 — 쓰기 식이 읽는 n(예전엔 StartFlow val 이 쓰기 식 안으로 다시 들어가 쓰기 뒤의 Γ 로 그 읽기를 덮어 빠졌다).
  2. 이름: 값을 열쇠로 쓰는 칸(mv[a]·m[쓰기]·mm[..][..]·ext.get(쓰기))의 열쇠 식을 시작 상태(n = 5)로 셈하면 forge 의 그 열쇠 값과 같다.
  3. 값: 칸에 위 상태를 넣고 evaluate 하면 출구의 a·r·n 이 forge 값이다(반복 꼴은 담는다, keccak 꼴의 a 는 보지 않음).
실행: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe temp/test_rmw_slots.py [이름 부분 글…]  (110 함수, 몇 분)"""
import contextlib, io, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import engine_api
from Dependencies.main import slice_solidity

SRC = open(os.path.join(ROOT, "temp", "rmw", "RMW.sol"), encoding="utf-8").read()
EVM = json.load(open(os.path.join(ROOT, "temp", "rmw", "rmw_evm.json"), encoding="utf-8"))
FAILS = []
IV = lambda v: {"t": "interval", "lo": str(v), "hi": str(v)}


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  — {info}"))
    if not cond:
        FAILS.append(name)


def ev_text(t):
    """열쇠 식 글을 n = 5 로 셈한다(형변환은 값이 작아 지운다). 셈할 수 없으면 None."""
    t = re.sub(r"\buint\d*\(", "(", t.strip()).replace("h.n", "(5)")
    t = re.sub(r"(?<![A-Za-z_.\]])m\[(\d+)\]", lambda g: "(%d)" % (10 * int(g.group(1)) + 1), t)   # (이어서 169) 상수 열쇠 m[k] = 10k+1
    if not re.fullmatch(r"[n0-9+\-*/%~()<>=?: ]+", t):
        return None
    m = re.fullmatch(r"([^?:]+)\?([^?:]+):([^?:]+)", t)     # 삼항 한 겹 `c ? x : y`
    if m:
        t = "(%s) if (%s) else (%s)" % (m.group(2), m.group(1), m.group(3))
    try:
        return int(eval(t.replace("/", "//"), {"__builtins__": {}}, {"n": 5}))
    except Exception:                                       # noqa: BLE001
        return None


def split_keys(k, base):
    """`mm[a][b]` -> ['a', 'b'] (base 로 시작하는 칸만)."""
    if not k.startswith(base + "["):
        return None
    out, depth, cur = [], 0, ""
    for ch in k[len(base):]:
        if ch == "[":
            depth += 1
            if depth == 1:
                cur = ""
                continue
        elif ch == "]":
            depth -= 1
            if depth == 0:
                out.append(cur)
                continue
        cur += ch
    return out


def inputs_for(keys):
    """칸마다 시작 상태의 값. 셈할 수 없는 열쇠면 넣지 않는다(그 칸은 ⊤)."""
    inp, bad = {}, []
    for k in keys:
        if k == "n":
            inp[k] = IV(5)
            continue
        for base, f in (("mv", lambda a: 10 * a + 2), ("m", lambda a: 10 * a + 1)):
            ks = split_keys(k, base)
            if ks is not None and len(ks) == 1:
                v = ev_text(ks[0])
                if v is None:
                    bad.append(k)
                else:
                    inp[k] = IV(f(v))
        ks = split_keys(k, "mm")
        if ks is not None and len(ks) == 2:
            a, b = ev_text(ks[0]), ev_text(ks[1])
            if a is None or b is None:
                bad.append(k)
            else:
                inp[k] = IV(100 * a + b + 3)
        if k == "h.n":
            inp[k] = IV(5)
            continue
        ks = split_keys(k, "sm")
        if ks is not None and len(ks) == 2 and k.startswith("sm[") and "].w[" in k:
            a, b = ev_text(ks[0]), ev_text(ks[1])
            if a is None or b is None:
                bad.append(k)
            else:
                inp[k] = IV(100 * a + b + 7)
            continue
        mm_ = re.fullmatch(r"ext\.get\((.*)\)", k)
        if mm_:
            v = ev_text(mm_.group(1))
            if v is None:
                bad.append(k)
            else:
                inp[k] = IV(v + 100)
    return inp, bad


def iv(text):
    m = re.fullmatch(r"\[(-?\d+),(-?\d+)\]", str(text or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


# 해석기가 일부러 멈추는 꼴(Interpreter/Semantics/SideEffects.py — 한 문장 안에서 바꾼 변수를 다른 곳에서도 읽음). 칸·이름만 보고,
#   evaluate 는 SideEffectUnsupported 로 멈추는지만 본다(값은 보지 않는다).
STOP_SITES = {"sibr", "sibl", "andc", "chain1", "chain2", "tern", "ret", "tuple", "tbs"}

# (이어서 169, 검증 §138 2) 사슬 바탕이 삼항인 꼴: 원소 칸 = 두 갈래의 원소(열쇠를 n=5 로 셈한 값), 바탕 컨테이너는 칸이 아니다.
#   forge 가 실제로 읽은 원소는 그 가운데 하나다. 조건 읽기 = 칸 n(아래 공통 단언).
TB_WANT = {"tbm": {("m", (0,)), ("mv", (0,))}, "tbs": {("sm", (5, 5)), ("sm", (1, 5))}}
TB_TAKEN = {"tbm": ("mv", (0,)), "tbs": ("sm", (1, 5))}

# (이어서 169, 검증 §141 — 사용자 결정 "데이터셋에 없으니 한계로 두고 학위논문에서 고치자") 알려진 한계 C1(KNOWN_ISSUES): 컨테이너를 고르는
#   삼항 바탕 뒤에 상태를 바꾸는 호출이 오면 해석기는 조건을 호출 뒤의 값으로 센다(CallOnce._hold 가 삼항의 조건 값을 떠 두지 않음).
#   f_tbm_tb `a = (n > 5 ? m : mv)[inc()]`: forge a = 2(n = 5 로 mv 를 고름), 해석기 a = 1(n = 6 으로 m 을 고름). 지금 값을 기대값으로 둔다 —
#   고치면 이 단언이 뒤집혀 드러난다(test_message_calls 와 같은 방식). 칸 이름 단언은 forge 기준 그대로다.
KNOWN_C1 = {("f_tbm_tb", "a"): 1}


def tb_elems(keys):
    """m[..]·mv[..]·sm[..].w[..] 칸 -> (뿌리, 열쇠 값들). 바탕만 있는 칸(m·mv·sm·sm[..])은 따로 돌려준다."""
    el, cont = set(), []
    for k in keys:
        if k in ("m", "mv", "sm") or (k.startswith("sm[") and ".w[" not in k):
            cont.append(k)
            continue
        for base in ("mv", "m"):
            ks = split_keys(k, base)
            if ks is not None and len(ks) == 1:
                el.add((base, (ev_text(ks[0]),)))
                break
        if k.startswith("sm[") and ".w[" in k:
            ks = split_keys(k, "sm")
            el.add(("sm", tuple(ev_text(x) for x in ks)))
    return el, cont


def run(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="RMW", func=fn)
        st = s.structure(contract="RMW", func=fn)
        keys = sorted({d.key for d in st.debug_slots})
        inp, bad = inputs_for(keys)
        inp = {k: v for k, v in inp.items() if s.match_slot(k) is not None}
        try:
            ev = s.evaluate(inp, contract="RMW", func=fn)
        except Exception as e:                              # noqa: BLE001 — 해석의 멈춤은 따로 돌려준다
            return keys, inp, bad, None, [], e
    errs = [d.message for d in (ev.diagnostics or []) if d.severity == "error"]
    ex = {}
    for node in ev.cfg.nodes:
        if node.id == ev.cfg.exit:
            ex = node.state or {}
    return keys, inp, bad, ex, errs, None


def name_ok(fn, keys, want):
    """값을 열쇠로 쓰는 칸의 열쇠 식이 forge 열쇠 값과 같은가. 그 꼴의 칸이 없으면 None(볼 것 없음)."""
    sk = fn.split("_")[1]
    a = want["a"]
    if sk in ("binl", "binr", "sibr", "sibl", "tern", "neg", "cast", "icall", "cbinl", "cbinr", "cview2", "cthis", "cref"):
        ks = [split_keys(k, "mv") for k in keys if k.startswith("mv[")]
        return [ev_text(x[0]) for x in ks] == [a], ks
    if sk in ("ckeybin", "cview"):
        ks = [split_keys(k, "mv") for k in keys if k.startswith("mv[")]
        return [ev_text(x[0]) for x in ks] == [(a - 2) // 10], ks
    if sk == "cmember":
        ks = [split_keys(k, "sm") for k in keys if k.startswith("sm[")]
        return [(ev_text(x[0]), ev_text(x[1])) for x in ks] == [divmod(a - 7, 100)], ks
    if sk == "keyr":
        ks = [split_keys(k, "m") for k in keys if k.startswith("m[")]
        return [ev_text(x[0]) for x in ks] == [(a - 1) // 10], ks
    if sk in ("chain1", "chain2", "cchain1", "cchain2", "nr2a", "nr2f", "nr3a", "nr3f"):
        ks = [split_keys(k, "mm") for k in keys if k.startswith("mm[")]
        return [(ev_text(x[0]), ev_text(x[1])) for x in ks] == [divmod(a - 3, 100)], ks
    if sk == "ecall":
        ks = [re.fullmatch(r"ext\.get\((.*)\)", k).group(1) for k in keys if k.startswith("ext.get(")]
        return [ev_text(x) for x in ks] == [a - 100], ks
    return None, None


sel = sys.argv[1:]
for fn in sorted(EVM):
    if sel and not any(x in fn for x in sel):
        continue
    want = EVM[fn]
    sk = fn.split("_")[1]
    try:
        keys, inp, bad, ex, errs, stop = run(fn)
    except Exception as e:                                  # noqa: BLE001 — 칸 도출의 멈춤도 실패 한 줄로
        check(f"{fn}: 칸 도출", False, "%s: %s" % (type(e).__name__, str(e)[:200]))
        continue
    need = "h.n" if sk == "cref" else "n"          # storage 참조 인자 꼴은 h.n 을 읽는다
    check(f"{fn}: 칸 {need}", need in keys, keys)
    ok, ks = name_ok(fn, keys, want)
    if ok is not None:
        check(f"{fn}: 이름 — 열쇠 식을 n=5 로 셈하면 forge 열쇠", ok, (ks, want))
    check(f"{fn}: 셈할 수 없는 열쇠 칸 없음", not bad, bad)
    if sk in TB_WANT:
        el, cont = tb_elems(keys)
        check(f"{fn}: 원소 칸 = 두 갈래의 원소", el == TB_WANT[sk], (sorted(el, key=str), keys))
        check(f"{fn}: forge 가 읽은 원소가 칸에 있다", TB_TAKEN[sk] in el, (TB_TAKEN[sk], keys))
        check(f"{fn}: 바탕 컨테이너 칸 없음", not cont, cont)
    if sk in STOP_SITES:
        check(f"{fn}: 해석은 명시적으로 멈춘다(SideEffectUnsupported)", type(stop).__name__ == "SideEffectUnsupported",
              "%s: %s" % (type(stop).__name__, str(stop)[:160]))
        continue
    if stop is not None:
        check(f"{fn}: 해석", False, "%s: %s" % (type(stop).__name__, str(stop)[:200]))
        continue
    check(f"{fn}: 진단 오류 없음", not errs, errs[:3])
    loop = sk == "loop"
    for v in ("a", "r", "n"):
        if v == "a" and sk == "keccak":
            continue
        if v == "n" and sk == "cref":
            continue                                    # n 을 읽지 않는 꼴 — n 은 칸이 아니라 출구에서 모름이 맞다(h.n 은 r 에 담김)
        got = iv(ex.get(v))
        if (fn, v) in KNOWN_C1:
            kv = KNOWN_C1[(fn, v)]
            check(f"{fn}: 출구 {v} = {kv} (알려진 한계 C1 — forge 는 {want[v]})", got == (kv, kv), (ex.get(v), keys))
            continue
        if loop:
            okv = got is not None and got[0] <= want[v] <= got[1]
        else:
            okv = got == (want[v], want[v])
        check(f"{fn}: 출구 {v} = {want[v]} (forge){' 를 담는다' if loop else ''}", okv, (ex.get(v), keys))

print("FAILS", len(FAILS), FAILS)
sys.exit(1 if FAILS else 0)
