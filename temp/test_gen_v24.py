# -*- coding: utf-8 -*-
"""(v24 생성기, baseline B-2026-12-15-449 — DECISIONS D2-73·C-51·27-70·27-71, CASE_SCHEMA v24 (1)–(4), IRETURN_WHOLE_HARNESS 2 판 3 절)
생성기 gen24(make_cases·gen_cases·base_point 사본)를 w24 엔진으로 돌려 케이스 몸통을 단언한다. 엔진 칸 이름 글(특히 자리 번호 이름 `글#k`)은
엔진에서 받으므로 글을 박아 두지 않고 칸 메타(siteNamed·ireturnCall·ireturnCanon)로 견준다.
  E1 실행 환경 행: 받는 쪽만인 상태변수 t → state 행 env receiver(새 별칭), 인자만인 파라미터 x → params env arg(0 아닌 정수), 둘 다 iqdebug 에 없음.
     행 인자 값 = x − 1, 받는 주소 = t 의 별칭, call.sig·selector·canonical·tail·returns.
  E2 두 받는 쪽 t·u 의 별칭은 서로 다르다(같은 selector·인자가 한 주소로 모이지 않게).
  E3 한 자리 두 이름(내부 함수를 다른 인자로 두 번): 두 행의 sites 가 같고 canonical 이 다르며 둘 다 값·인자 값이 있다(비우지 않음).
  E4 자리 번호 이름(반복 안 `t.v(nums[i])`): 행 site_named 참·값 있음·iqdebug 에 있음·sites 하나·call 에 receiver·args 없음.
  E5 자리 번호 이름이 이름 있는 행과 자리를 나눔 → 자리 번호 이름 행만 값 없는 행(ireturn_site_named_shared), 이름 있는 행은 값.
  E6 같은 호출(require(a == b) 의 t.v(a)·t.v(b)) → 같은 값, ext_same_call_unified ≥ 1(짝: a = b 인 케이스가 있다).
  E7 기준점 길(base_point.build_case)도 같은 꼴(sites·site_named·env·ireturn_summary)을 낸다.
  E8 (B-456) 받는 쪽 안의 조회 `I(reg.get(k)).v(x)`: 엔진 칸은 바깥 하나(형변환 벗김), 안쪽 reg.get(k) 는 외부 반환 행 + env receiver(새 별칭),
     바깥 받는 주소 = 그 별칭, reg 는 env receiver(안쪽 조회의 받는 쪽), AST 글 = 엔진 글.
  E9 (B-456) 인자 안의 조회 `t.v(u.w(x))`: 안쪽 u.w(x) 는 외부 반환 행 + env arg(0 아닌 정수), 바깥 인자 값 = 그 값, u 는 env receiver.
  (DECISIONS 27-70·27-72) storage 참조 파라미터 — 가리킬 곳을 고르지 않는다(값·빈칸 행 없음). 대상 자신의 것을 거치는 접근이 있으면 unsupported storage_param_unbound.
  S1 라이브러리 밖 배열 파라미터 a(후보 arr) · S2 라이브러리 밖 struct 파라미터 p(후보 s0) · S5 라이브러리 self.heap — 소스 판정 = 그 파라미터, 사유 목록,
     케이스에 가리킬 곳 값·storage_param_fresh·storage_ref 빈칸 없음(C0·B0 둘 다).
  S3 대상이 부른 callee 의 storage 파라미터 → 영향 없음. S4 쓰지 않는 storage 파라미터 → 접근 없음. S6 MinHeap.popFromHeap(데이터셋 꼴) → [self].
  S7 엔진 상태가 storage_param_unbound 면 사유가 남는다. S8 엔진 evaluate → StorageParamUnbound(params [a]), 생성기 분류기가 잡는다.
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=<w24>/evaluation/solc .venv/Scripts/python.exe evaluation/baselines/gen24/tests/test_gen_v24.py
엔진 폴더: 환경변수 IQ_ENGINE_ROOT(기본 ../IQDebug_w24)."""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
# (baseline B-2026-12-15-506, MERGE_LIST_9) 본 폴더 자리: 생성기 GEN = <저장소 뿌리>/evaluation/Dataset, 엔진 기본 = 저장소 뿌리(IQ_ENGINE_ROOT 로 덮을 수 있음)
GEN = os.path.join(os.path.dirname(HERE), "evaluation", "Dataset")
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402  (baseline B-2026-12-15-504) 엔진 폴더 글 정규화·생성기 위치 단언
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import gen_cases as G  # noqa: E402
import make_cases as MC  # noqa: E402
import base_point as BP  # noqa: E402
import json  # noqa: E402
from engine_values import for_engine  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤

assert os.path.dirname(os.path.abspath(MC.__file__)) == GEN and os.path.dirname(os.path.abspath(BP.__file__)) == GEN, (MC.__file__, BP.__file__)
assert os.path.abspath(engine_api.__file__).startswith(os.path.abspath(ROOT)), engine_api.__file__
SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (str(detail)[:700],))


SRC_W = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface I {
    function v(uint256 a) external view returns (uint256);
    function w(uint256 a) external view returns (uint256);
}
interface IR {
    function get(uint256 k) external view returns (address);
}
contract W {
    I t;
    I u;
    IR reg;
    uint256[] nums;
    function recvIn(uint256 k, uint256 x) public view returns (uint256) {
        return I(reg.get(k)).v(x);
    }
    function argIn(uint256 x) public view returns (uint256) {
        return t.v(u.w(x));
    }
    function env1(uint256 x) public view returns (uint256) {
        return t.v(x - 1);
    }
    function two(uint256 x) public view returns (uint256) {
        return t.v(x) + u.v(x);
    }
    function _g(uint256 y) internal view returns (uint256) {
        return t.v(y);
    }
    function shared(uint256 a, uint256 b) public view returns (uint256) {
        return _g(a) + _g(b);
    }
    function loopSN() public view returns (uint256 s) {
        for (uint256 i = 0; i < nums.length; i++) {
            s += t.v(nums[i]);
        }
    }
    function mix(uint256 a) public view returns (uint256 s) {
        s = _g(a);
        for (uint256 i = 0; i < nums.length; i++) {
            s += _g(nums[i]);
        }
    }
    function sameCall(uint256 a, uint256 b) public view returns (uint256) {
        require(a == b);
        return t.v(a) + t.v(b);
    }
}
"""
SRC_K = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K {
    struct S {
        uint256 x;
    }
    uint64[] arr;
    S s0;
    function h(uint64[] storage a, uint256 i) internal view returns (uint64) {
        uint64 v = a[i];
        return v;
    }
    function k(S storage p) internal view returns (uint256) {
        uint256 v = p.x;
        return v;
    }
}
"""
SRC_L = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library L {
    struct D {
        uint64[] heap;
        uint32 n;
    }
    function g(D storage self, uint256 i) internal view returns (uint64) {
        uint64 v = self.heap[i];
        return v;
    }
}
"""
SRC_K2 = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K2 {
    struct S {
        uint256 x;
    }
    S s0;
    function _k(S storage p) internal view returns (uint256) {
        return p.x;
    }
    function f() public view returns (uint256) {
        return _k(s0);
    }
    function unused(S storage p, uint256 x) internal pure returns (uint256) {
        return x;
    }
}
"""
MINHEAP = os.path.join(ROOT, "temp", "param_dyn_array", "MinHeapCopy.sol")


def prepare(src, contract, fn):
    u = SP.compile_unit({"T.sol": src}, SOLC)
    assert u.out is not None, u.err
    ast = AC.Ast(u.out, {"T.sol": src.encode()})
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == contract)
    w = AC.Walk(ast, fd, ast.contracts[contract][0])
    ps = (fd.get("parameters") or {}).get("parameters") or []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        st = s.structure(contract=contract, func=fn)
    finfo = {"params": [{"name": p.get("name"), "type": MC.Builder._strip_loc((p.get("typeDescriptions") or {}).get("typeString"))} for p in ps],
             "contract": contract, "name": fn, "sig": fn}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, contract)}
    return s, st, w, finfo, kw


def gen(src, contract, fn, boundary=False, with_walk=False):
    s, st, w, finfo, kw = prepare(src, contract, fn)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        if boundary:
            body, _inv = BP.build_case(finfo, st.debug_slots, kw, w)
            cases = [("B0", body, None)]
        else:
            cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    for _k, b, _v in cases:
        MC.annotate_unfilled(b)
    return (st, cases, w) if with_walk else (st, cases)


def ext(b):
    return {x["slot"]: x for x in b.get("externals") or []}


def env_state(b):
    return {x["slot"]: x for x in b.get("state") or [] if x.get("env")}


def env_params(b):
    out = {}
    for p in b.get("params") or []:
        if p.get("env"):
            out[p["name"]] = p
        for f in p.get("fields") or []:
            if f.get("env"):
                out[f["slot"]] = f
    return out


def ir_slots(st):
    return {d.key: d for d in st.debug_slots if d.kind == "IReturn"}


def main():
    print("[E] 외부 반환 행·실행 환경 행")
    st, cases = gen(SRC_W, "W", "env1")
    b = cases[0][1]
    irs = ir_slots(st)
    check("E1 엔진 칸 하나(t.v(x - 1) 꼴)", len(irs) == 1, sorted(irs))
    key = next(iter(irs), None)
    r = ext(b).get(key) or {}
    es, ep = env_state(b), env_params(b)
    check("E1 t 는 state env receiver(별칭)·iqdebug 아님", (es.get("t") or {}).get("env") == "receiver"
          and (es.get("t") or {}).get("value") in b["addresses"] and "t" not in b["iqdebug"], (es, sorted(b["iqdebug"])))
    xv = (ep.get("x") or {}).get("value")
    check("E1 x 는 params env arg(0 아닌 정수)·iqdebug 아님", (ep.get("x") or {}).get("env") == "arg" and isinstance(xv, int) and xv > 0
          and "x" not in b["iqdebug"], (ep, sorted(b["iqdebug"])))
    call = r.get("call") or {}
    check("E1 행 인자 값 = x − 1, 받는 주소 = t 별칭", [a.get("value") for a in call.get("args") or []] == [str(xv - 1) if isinstance(xv, int) else None]
          and call.get("receiver_address") == (es.get("t") or {}).get("value"), call)
    check("E1 call: sig v(uint256)·selector·canonical = ireturnCanon·tail 없음·returns [uint256]",
          call.get("sig") == "v(uint256)" and str(call.get("selector") or "").startswith("0x") and key in irs
          and call.get("canonical") == irs[key].ireturnCanon and call.get("tail") is None and call.get("returns") == ["uint256"], call)
    check("E1 행: site_named 거짓·sites 하나(file T.sol, src 시작:길이)·값 있음",
          r.get("site_named") is False and len(r.get("sites") or []) == 1 and r["sites"][0].get("file") == "T.sol"
          and len(str(r["sites"][0].get("src")).split(":")) == 2 and r.get("value") is not None, r)
    sm = b.get("ireturn_summary") or {}
    check("E1 ireturn_summary: rows 1·env receiver 1·arg 1", sm.get("rows") == 1 and (sm.get("env_rows") or {}).get("receiver") == 1
          and (sm.get("env_rows") or {}).get("arg") == 1, sm)

    st, cases = gen(SRC_W, "W", "two")
    b = cases[0][1]
    es = env_state(b)
    check("E2 받는 쪽 t·u 별칭이 서로 다름", es.get("t") and es.get("u") and es["t"]["value"] != es["u"]["value"]
          and es["t"]["env"] == es["u"]["env"] == "receiver", es)

    st, cases = gen(SRC_W, "W", "shared")
    b = cases[0][1]
    rows = ext(b)
    check("E3 이름 둘(t.v(a)·t.v(b))", len(rows) == 2, sorted(rows))
    rs = list(rows.values())
    check("E3 두 행의 sites 같음·canonical 다름·둘 다 값·인자 값", len(rs) == 2 and rs[0]["sites"] == rs[1]["sites"]
          and rs[0]["call"]["canonical"] != rs[1]["call"]["canonical"] and all(x.get("value") is not None for x in rs)
          and all(a.get("value") is not None for x in rs for a in x["call"].get("args") or []), rs)
    check("E3 인자 값이 서로 다름(하네스가 calldata 로 가른다)", len({json_args(x) for x in rs}) == 2, [json_args(x) for x in rs])

    st, cases = gen(SRC_W, "W", "loopSN")
    b = cases[0][1]
    irs = ir_slots(st)
    sn = [k for k, d in irs.items() if d.siteNamed]
    check("E4 엔진 자리 번호 이름 칸 하나", len(sn) == 1, [(k, d.siteNamed) for k, d in irs.items()])
    r = ext(b).get(sn[0] if sn else "") or {}
    check("E4 행 site_named·값 있음·iqdebug 에 있음·sites 하나·receiver·args 없음",
          r.get("site_named") is True and r.get("value") is not None and (sn and sn[0] in b["iqdebug"]) and len(r.get("sites") or []) == 1
          and "receiver" not in (r.get("call") or {}) and "args" not in (r.get("call") or {}), r)
    check("E4 빈칸 사유에 ireturn_unnamed 없음", not [u for u in b["unfilled"] if u.get("code") == "ireturn_unnamed"], b["unfilled"])

    st, cases = gen(SRC_W, "W", "mix")
    b = cases[0][1]
    irs = ir_slots(st)
    rows = ext(b)
    sn = [k for k, d in irs.items() if d.siteNamed]
    nm = [k for k, d in irs.items() if not d.siteNamed]
    check("E5 이름 있는 칸·자리 번호 이름 칸이 하나씩", len(sn) == 1 and len(nm) == 1, [(k, d.siteNamed) for k, d in irs.items()])
    if sn and nm:
        a, z = rows.get(nm[0]) or {}, rows.get(sn[0]) or {}
        check("E5 같은 자리", a.get("sites") and a.get("sites") == z.get("sites"), (a.get("sites"), z.get("sites")))
        check("E5 자리 번호 이름 행만 값 없음(ireturn_site_named_shared)·이름 있는 행은 값",
              z.get("value") is None and a.get("value") is not None and sn[0] not in b["iqdebug"]
              and [u.get("code") for u in b["unfilled"] if u.get("slot") == sn[0]] == ["ireturn_site_named_shared"], (a, z, b["unfilled"]))
        check("E5 ireturn_summary.blank 1", (b.get("ireturn_summary") or {}).get("blank") == 1, b.get("ireturn_summary"))

    # (B-455) 기준점 길(B0)로 — 기준점 없는 C0 는 require(a == b) 를 풀지 않아 a = b 인 케이스가 없다(첫 실행 E6 실패의 까닭, 시험 결함)
    st, cases = gen(SRC_W, "W", "sameCall", boundary=True)
    same = [(k, bb) for k, bb, _v in cases if bb["iqdebug"].get("a") is not None and bb["iqdebug"].get("a") == bb["iqdebug"].get("b")]
    check("E6 a = b 인 케이스가 하나 이상(짝 단언)", len(same) >= 1, [(k, bb["iqdebug"].get("a"), bb["iqdebug"].get("b")) for k, bb, _v in cases])
    for k_, bb in same:
        iq = bb["iqdebug"]
        ks = sorted(ir_slots(st))
        check("E6 %s: 두 칸 같은 값·ext_same_call_unified ≥ 1" % k_, len(ks) == 2 and iq.get(ks[0]) == iq.get(ks[1]) and iq.get(ks[0]) is not None
              and (bb.get("ireturn_summary") or {}).get("ext_same_call_unified", 0) >= 1, (ks, [iq.get(x) for x in ks], bb.get("ireturn_summary")))

    st, cases = gen(SRC_W, "W", "env1", boundary=True)
    b = cases[0][1]
    r = next(iter(ext(b).values()), {})
    check("E7 기준점 길: sites·site_named·canonical·env 행·요약", r.get("sites") and r.get("site_named") is False and (r.get("call") or {}).get("canonical")
          and env_state(b).get("t") and env_params(b).get("x") and "ireturn_summary" in b, (r, env_state(b), env_params(b)))
    check("E7 기준점 판 d2-b.23", BP.VERSION == "d2-b.23", BP.VERSION)

    st, cases = gen(SRC_W, "W", "recvIn", boundary=True)
    b = cases[0][1]
    irs = ir_slots(st)
    rows = ext(b)
    inner = rows.get("reg.get(k)") or {}
    outer = rows.get("reg.get(k).v(x)") or {}
    check("E8 엔진 칸 = 바깥 하나 reg.get(k).v(x)(형변환 벗김, 안쪽은 arg_only)", sorted(irs) == ["reg.get(k).v(x)"], sorted(irs))
    check("E8 안쪽 reg.get(k) = 외부 반환 행 + env receiver(별칭)·iqdebug 아님·sites 하나·canonical",
          inner.get("env") == "receiver" and inner.get("value") in b["addresses"] and "reg.get(k)" not in b["iqdebug"]
          and len(inner.get("sites") or []) == 1 and (inner.get("call") or {}).get("canonical") == "reg.get(k)", inner)
    check("E8 바깥 받는 주소 = 안쪽 별칭", (outer.get("call") or {}).get("receiver_address") == inner.get("value") and inner.get("value"), outer.get("call"))
    check("E8 reg = env receiver(안쪽 조회의 받는 쪽)", (env_state(b).get("reg") or {}).get("env") == "receiver", env_state(b))
    check("E8 AST 글 = 엔진 글(ast_key_not_slot 없음)·요약 env lookup 1", not (b.get("ireturn_cross") or {}).get("ast_key_not_slot")
          and ((b.get("ireturn_summary") or {}).get("env_rows") or {}).get("lookup") == 1, (b.get("ireturn_cross"), b.get("ireturn_summary")))

    st, cases = gen(SRC_W, "W", "argIn", boundary=True)
    b = cases[0][1]
    rows = ext(b)
    inner = rows.get("u.w(x)") or {}
    outer = next((x for k, x in rows.items() if k.startswith("t.v(")), {})
    check("E9 엔진 칸 = 바깥 하나(t.v(u.w(x)))", sorted(ir_slots(st)) == ["t.v(u.w(x))"], sorted(ir_slots(st)))
    check("E9 안쪽 u.w(x) = 외부 반환 행 + env arg(0 아닌 정수)", inner.get("env") == "arg" and isinstance(inner.get("value"), int) and inner["value"] > 0
          and "u.w(x)" not in b["iqdebug"], inner)
    check("E9 바깥 인자 값 = 안쪽 값", [a.get("value") for a in (outer.get("call") or {}).get("args") or []] == [str(inner.get("value"))], outer.get("call"))
    check("E9 u = env receiver·t = env receiver", (env_state(b).get("u") or {}).get("env") == "receiver" and (env_state(b).get("t") or {}).get("env") == "receiver",
          env_state(b))

    print("[S] storage 참조 파라미터 — 가리킬 곳을 고르지 않음(27-70), 대상 자신의 것이면 unsupported storage_param_unbound(27-72)")
    nonlib = {"contract_kind": "contract", "requires_storage_binding": True}
    lib = {"contract_kind": "library", "requires_storage_binding": True}
    for boundary in (False, True):
        tag = "B0" if boundary else "C0"
        for src, con, fn, want, fk, nm in ((SRC_K, "K", "h", ["a"], nonlib, "S1 라이브러리 밖 배열 파라미터 a(후보 arr)"),
                                           (SRC_K, "K", "k", ["p"], nonlib, "S2 라이브러리 밖 struct 파라미터 p(후보 s0)"),
                                           (SRC_L, "L", "g", ["self"], lib, "S5 라이브러리 self.heap")):
            st, cases, w = gen(src, con, fn, boundary, with_walk=True)
            b = cases[0][1]
            sp = G.storage_param_accessed(w)
            rs = G.unsupported_reasons(fk, "ok", False, False, sp)
            check("%s %s: 접근 있는 storage 파라미터 = %s" % (nm, tag, want), sp == want, sp)
            check("%s %s: unsupported 사유에 storage_param_unbound%s" % (nm, tag, "(라이브러리는 library_storage_param 다음)" if fk is lib else "(첫째)"),
                  rs == (["library_storage_param", "storage_param_unbound"] if fk is lib else ["storage_param_unbound"]), rs)
            check("%s %s: 케이스에 가리킬 곳 값·storage_param_fresh·storage_ref 빈칸 없음, 파라미터 자체는 iqdebug 에 없음" % (nm, tag),
                  '"location"' not in json.dumps(b) and "storage_param_fresh" not in b and want[0] not in b["iqdebug"]
                  and not [u for u in b["unfilled"] if str(u.get("code")).startswith("storage_ref") or u.get("slot") == want[0]],
                  (sorted(b["iqdebug"]), b["unfilled"]))
    st, cases, w = gen(SRC_K2, "K2", "f", False, with_walk=True)
    check("S3 대상이 부른 callee 의 storage 파라미터 → 영향 없음(사유 없음)", G.storage_param_accessed(w) == []
          and G.unsupported_reasons(nonlib | {"requires_storage_binding": False}, "ok", False, False, G.storage_param_accessed(w)) == [], G.storage_param_accessed(w))
    st, cases, w = gen(SRC_K2, "K2", "unused", False, with_walk=True)
    check("S4 쓰지 않는 storage 파라미터 → 접근 없음(엔진도 멈추지 않는다)", G.storage_param_accessed(w) == [], G.storage_param_accessed(w))
    check("S7 엔진이 그 까닭으로 멈춘 상태(storage_param_unbound)면 소스 판정이 비어도 사유가 남는다",
          G.unsupported_reasons(nonlib, "storage_param_unbound", False, False, []) == ["storage_param_unbound"])
    mh = open(MINHEAP, encoding="utf-8").read()
    st, cases, w = gen(mh, "MinHeap", "popFromHeap", True, with_walk=True)
    b = cases[0][1]
    check("S6 MinHeap.popFromHeap: 접근 있는 storage 파라미터 [self]·가리킬 곳 값 없음", G.storage_param_accessed(w) == ["self"]
          and '"location"' not in json.dumps(b) and "self" not in b["iqdebug"], (G.storage_param_accessed(w), sorted(b["iqdebug"])))
    # S8 엔진 쪽: 가리킬 곳을 고르지 않은 케이스 입력으로 evaluate 하면 StorageParamUnbound(가리킬 곳 없는 파라미터 [a]) — 생성기 분류기가 잡는다
    s, st, w, finfo, kw = prepare(SRC_K, "K", "h")
    st2, cases = gen(SRC_K, "K", "h", True)
    err = None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s.evaluate(for_engine(cases[0][1]["iqdebug"]), contract="K", func="h")
    except Exception as e:                       # noqa: BLE001
        err = e
    su = G._storage_param_unbound(err)
    check("S8 엔진 evaluate → StorageParamUnbound(params [a]) — 생성기 분류기가 잡는다", su is not None and list(getattr(su, "params", []) or []) == ["a"],
          repr(err)[:300])

    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


def json_args(x):
    import json
    return json.dumps([a.get("value") for a in (x.get("call") or {}).get("args") or []])


if __name__ == "__main__":
    main()
