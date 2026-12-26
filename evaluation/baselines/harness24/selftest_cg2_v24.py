# -*- coding: utf-8 -*-
"""(B-2026-12-15-434) v24 interface 조회 자리 묶기(case_v2.cg2_calls·run_case, DECISIONS D2-73·C-51, CASE_SCHEMA 다음 판)를 합성 계약으로 시험한다.
norm_sources 는 건드리지 않는다 — 합성 타깃을 harness24/work/_synth_norm 에 만들고 case_v2.NORM 을 그곳으로 돌린다. anvil·forge 를 쓴다(엔진 없음).
사용(저장소 뿌리): .venv/Scripts/python.exe evaluation/baselines/harness24/selftest_cg2_v24.py [출력 json]
판단은 화면에, 기록 전체는 출력 json 에."""
import copy
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import case_v2 as V      # noqa: E402

TID = "W24synth_00000000"
FILE = "W.sol"
SRC = """// SPDX-License-Identifier: MIT
pragma solidity 0.8.38;

interface I {
    function v(uint256 x) external view returns (uint256);
    function pair(uint256 x) external view returns (uint256 a, uint256 b);
}

contract W {
    uint256 public out;

    function f1(I t, uint256 a, uint256 b) external returns (uint256) {
        uint256 r = t.v(a) + t.v(b) * 1000;
        out = r;
        return r;
    }

    function f2(I t) external returns (uint256 s) {
        for (uint256 i = 0; i < 3; i++) {
            s += t.v(i);
        }
        out = s;
    }

    function g(I t, uint256 x) internal view returns (uint256) {
        return t.u(x);
    }

    function f3(I t, uint256 a, uint256 b) external returns (uint256) {
        uint256 r = g(t, a) + g(t, b) * 1000;
        out = r;
        return r;
    }

    function f5(I p, I q) external returns (uint256) {
        uint256 r = p.v(7) + q.v(7) * 1000;
        out = r;
        return r;
    }

    function f6(I t) external returns (uint256) {
        (uint256 a, uint256 b) = t.pair(1);
        out = a * 1000 + b;
        return out;
    }
}
""".replace("t.u(x)", "t.v(x)")
RAW = SRC.encode("utf-8")


def src_of(text, nth=1):
    """원문 호출식 text 의 nth 번째 자리 → "시작:길이"(바이트)."""
    i = -1
    for _ in range(nth):
        i = RAW.index(text.encode("utf-8"), i + 1)
    return f"{i}:{len(text.encode('utf-8'))}"


ADDR = {"sender": {"hex": "0xf39fd6e51aad88f6f4ce6ab8827279cfffb92266", "id": 1390849295786071768276380950238675083608645509734},
        "self": {"hex": "deployed", "id": 1}, "zero": {"hex": "0x" + "00" * 20, "id": 0},
        "a1": {"hex": "0x0000000000000000000000000000000000010001", "id": 65537},
        "a2": {"hex": "0x0000000000000000000000000000000000010002", "id": 65538},
        "pc1": {"hex": "0x0000000000000000000000000000000000000001", "id": 1}}


def case(fn, sig, params, ext, kind="T"):
    return {"case_id": f"{TID}::W.{sig}#{kind}", "case_kind": kind, "definition_id": "synth", "target": "synth", "file": f"norm_sources/{TID}/{FILE}",
            "contract": "W", "function": fn, "sig": sig, "tier": "T1", "visibility": "external", "mutability": "nonpayable",
            "addresses": copy.deepcopy(ADDR), "sender": "sender", "value": 0, "context": {},
            "params": [{"name": n, "type": t, "value": v} for n, t, v in params], "state": [], "externals": ext,
            "unfilled": [], "entry_keyed": [], "completeness": "full", "baseline": {"ready": True}, "engine_check": {"status": "ok"}}


def row(slot, value, canonical, sites, sel, sig="v(uint256)", tail=None, site_named=False, args=None, recv=None):
    call = {"function": sig.split("(")[0], "sig": sig, "selector": sel, "canonical": canonical, "tail": tail, "returns": ["uint256"]}
    if not site_named or args is not None:
        call.update({"receiver": recv, "receiver_address": None, "args": args})
    r = {"group": "CG2", "slot": slot, "type": "uint256", "site_named": site_named,
         "sites": [{"file": FILE, "src": s, "line": None} for s in sites], "call": call}
    if value is not None:
        r["value"] = value
    return r


SEL_V, SEL_PAIR = "0x1d9ee5e6", "0x645751af"     # v(uint256), pair(uint256) — main 에서 cast sig 로 다시 확인한다
U = lambda n, v: {"text": n, "type": "uint256", "value": str(v), "expr": None}


def build_cases():
    s1a, s1b, s2, s3, s5p, s5q, s6 = (src_of("t.v(a)"), src_of("t.v(b)"), src_of("t.v(i)"), src_of("t.v(x)"),
                                      src_of("p.v(7)"), src_of("q.v(7)"), src_of("t.pair(1)"))
    F1 = ("f1", "f1(address,uint256,uint256)")
    F3 = ("f3", "f3(address,uint256,uint256)")
    F5 = ("f5", "f5(address,address)")
    F6 = ("f6", "f6(address)")
    p1 = [("t", "I", "a1"), ("a", "uint256", 1), ("b", "uint256", 2)]
    r1 = [row("t.v(a)", 5, "t.v{v(uint256)}(a)", [s1a], SEL_V, args=[U("a", 1)], recv="t"),
          row("t.v(b)", 7, "t.v{v(uint256)}(b)", [s1b], SEL_V, args=[U("b", 2)], recv="t")]
    r3 = [row("t.v(a)", 5, "t.v{v(uint256)}(a)", [s3], SEL_V, args=[U("a", 1)], recv="t"),
          row("t.v(b)", 7, "t.v{v(uint256)}(b)", [s3], SEL_V, args=[U("b", 2)], recv="t")]
    r5 = lambda vq: [row("p.v(7)", 7, "p.v{v(uint256)}(7)", [s5p], SEL_V, args=[], recv="p"),
                     row("q.v(7)", vq, "q.v{v(uint256)}(7)", [s5q], SEL_V, args=[], recv="q")]
    r6 = [row("t.pair(1)[0]", 3, "t.pair{pair(uint256)}(1)", [s6], SEL_PAIR, sig="pair(uint256)", tail="[0]", args=[], recv="t"),
          row("t.pair(1)[1]", 4, "t.pair{pair(uint256)}(1)", [s6], SEL_PAIR, sig="pair(uint256)", tail="[1]", args=[], recv="t")]
    old = copy.deepcopy(r1[0])
    del old["sites"], old["site_named"]
    bad_src = copy.deepcopy(r1)
    bad_src[0]["sites"][0]["src"] = "1:5"
    wrong_arg = copy.deepcopy(r3)
    wrong_arg[1]["call"]["args"] = [U("b", 9)]
    return [  # (이름, 함수, 케이스, 기대 — {"reason": …} 또는 {"ret": …, "answers": {…}})
        ("T1 이름 둘(인자가 다름), 자리 둘", F1, case(*F1, p1, r1), {"ret": 7005, "answers": {"site_value": 2}}),
        ("T2 반복 안 자리: 바퀴마다 인자가 달라도 같은 값", ("f2", "f2(address)"),
         case("f2", "f2(address)", [("t", "I", "a1")], [row("t.v(i)#1", 4, "t.v(i){v(uint256)}#1", [s2], SEL_V, site_named=True)]),
         {"ret": 12, "answers": {"site_value": 3}}),
        ("T3 한 자리에 이름 둘(내부 함수를 다른 인자로) — calldata 로 고름", F3, case(*F3, p1, r3), {"ret": 7005, "answers": {"site_value": 2}, "shared": True}),
        ("T4 한 자리에 이름 둘, 행의 인자 값이 실행과 다름 = cg2_args_mismatch", F3, case(*F3, p1, wrong_arg), {"reason": "cg2_args_mismatch"}),
        ("T5 같은 (주소, calldata)에 다른 값 = cg2_site_collision", F5, case(*F5, [("p", "I", "a1"), ("q", "I", "a1")], r5(8)),
         {"reason": "cg2_site_collision"}),
        ("T6 같은 (주소, calldata)에 같은 값 = 멈추지 않음", F5, case(*F5, [("p", "I", "a1"), ("q", "I", "a1")], r5(7)),
         {"ret": 7007, "answers": {"site_value": 2}}),
        ("T7 같은 호출의 반환 접근 둘(튜플 [0]·[1])", F6, case(*F6, [("t", "I", "a2")], r6), {"ret": 3004, "answers": {"site_value": 1}}),
        ("T8 받는 주소 0 — 자리 값으로 답하고 따로 셈", F6, case(*F6, [("t", "I", "zero")], r6),
         {"ret": 3004, "answers": {"site_value": 1, "site_zero_address": 1}}),
        ("T9 받는 주소가 프리컴파일 = cg2_receiver_precompile", F1, case(*F1, [("t", "I", "pc1"), ("a", "uint256", 1), ("b", "uint256", 2)], r1),
         {"reason": "cg2_receiver_precompile"}),
        ("T10 옛 꼴 행 = old_case_form", F1, case(*F1, p1, [old]), {"reason": "old_case_form"}),
        ("T11 자리 src 가 빌드와 맞지 않음 = cg2_site_unresolved", F1, case(*F1, p1, bad_src), {"reason": "cg2_site_unresolved"}),
        ("T12 생성기가 비운 행(값 없음): 놓지 않고 기본 응답(1)으로 셈", ("f2", "f2(address)"),
         case("f2", "f2(address)", [("t", "I", "a1")], [row("t.v(i)#1", None, "t.v(i){v(uint256)}#1", [s2], SEL_V, site_named=True)]),
         {"ret": 3, "answers": {"blank_default": 3}}),
    ]


def main(out_fp):
    norm = os.path.join(V.C.WORK, "_synth_norm")
    shutil.rmtree(norm, ignore_errors=True)
    os.makedirs(os.path.join(norm, TID))
    with open(os.path.join(norm, TID, FILE), "wb") as f:
        f.write(RAW)
    with open(os.path.join(norm, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"targets": {"synth": {"id": TID, "solc": "0.8.38"}}}, f)
    V.NORM, V._manifest = norm, None
    rc, outv, _ = V.C.run([V.C.CAST, "sig", "v(uint256)"])
    rc2, outp, _ = V.C.run([V.C.CAST, "sig", "pair(uint256)"])
    sels_ok = outv.strip().splitlines()[-1] == SEL_V and outp.strip().splitlines()[-1] == SEL_PAIR
    print(("맞음 " if sels_ok else "틀림 ") + "selector 상수가 cast sig 와 같음")
    res, n_ok = {}, int(sels_ok)
    tests = build_cases()
    for i, (name, fn, c, want) in enumerate(tests):
        r = V.run_function(TID, [c], f"selftest_cg2_v24_{i}")[0]
        res[name] = r
        bad = next(((k, v.get("reason")) for k, v in r["H"].items() if not v.get("ok") and k != "H4_observe"), None)
        m = r.get("materialize") or {}
        ex = r.get("exit") or {}
        if "reason" in want:
            ok = bad is not None and bad[1] == want["reason"]
            got = bad
        else:
            rd = ex.get("return_data") or ""
            ret = int(rd[2:66], 16) if isinstance(rd, str) and len(rd) >= 66 else None
            ans = m.get("cg2_answers") or {}
            ok = bad is None and ex.get("kind") == "normal" and ret == want["ret"] and all(ans.get(k) == v for k, v in want["answers"].items())
            if want.get("shared"):
                ok = ok and all(c_["shared"] for c_ in m.get("cg2_calls") or [{}])
            got = {"bad": bad, "exit": ex.get("kind"), "ret": ret, "answers": ans}
        n_ok += ok
        print(("맞음 " if ok else "틀림 ") + name + ("" if ok else f"  | 받은 것 {got}"), flush=True)
    with open(out_fp, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, default=str, indent=1)
    print("맞음", n_ok, "/", len(tests) + 1)
    return n_ok == len(tests) + 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(not main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "work", "selftest_cg2_v24.json")))
