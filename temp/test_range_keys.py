# -*- coding: utf-8 -*-
"""(baseline B-2026-12-15-532) 생성기 출력의 칸 열쇠가 iqdebug 열쇠와 같고, 튜플 대입이 옛 별칭을 남기지 않는다.

기대값의 근거(원문):
  CASE_SCHEMA "range": {"vars": [{"slot": …}], "index_fixed": [{"slot": …}]} 와 iqdebug — run_iq(evaluation/measure/common.values)는
    range.vars 의 slot 을 iqdebug 열쇠로 찾고 없으면 KeyError("range slot not in iqdebug input"), 하네스 range_exec.cells_of 는 같은 slot 의
    state·params 행을 하나 찾는다. 그래서 세 곳(iqdebug 열쇠·range.vars slot·state 행 slot)이 같은 글이어야 한다.
  make_cases emit "mapping 한 개에 한 방식 — 변수 방식 슬롯을 값 방식 키로": 같은 mapping 에 리터럴 index 칸(m[5])이 있으면 변수 방식 칸
    m[i] 의 iqdebug 열쇠는 index 를 구체값으로 바꾼 글(_iq_value_key, 정수는 십진수)이다.
  검증 전달(LOG_impl 이어서 215): v23 2,653 중 8 케이스에서 range.vars slot 이 바꾸기 전 열쇠라 iqdebug 에 없었다.
  iqdebug_values: 폭 w 의 범위 칸은 iqdebug 열쇠에 있어야 한다 — 없으면 오류(예전엔 말없이 폭 0).
  튜플 대입(검증 메모 1): `(p, z) = mk(w)` 뒤의 p.a 는 mk 가 돌려준 값이지 p 의 옛 생성식 필드(v)가 아니다 — 옛 별칭으로 v > 10 을
    맞추면 틀린 기준점이다. 대입된 지역은 진입 값 식이 아니므로 그 검사는 번역되지 않아야 한다(사유가 남음).
엔진: IQ_ENGINE_ROOT(기본 ../IQDebug_w24). 실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=… .venv/Scripts/python.exe evaluation/baselines/gen25/tests/test_range_keys.py"""
import contextlib
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
# (baseline B-2026-12-15-506, MERGE_LIST_9) 본 폴더 자리: 생성기 GEN = <저장소 뿌리>/evaluation/Dataset, 엔진 기본 = 저장소 뿌리(IQ_ENGINE_ROOT 로 덮을 수 있음)
GEN = os.path.join(os.path.dirname(HERE), "evaluation", "Dataset")
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import make_cases as MC  # noqa: E402
import base_point as BPm  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
_GG.check_generator(GEN)
import z3_ast as _Z3A_  # noqa: E402
import z3_plan as _ZP_  # noqa: E402
print("modules:", {m.__name__: m.__file__ for m in (_Z3A_, _ZP_, BPm, MC)})

SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    mapping(uint256 => uint256) m;
    struct P {
        uint256 a;
    }
    function mixed(uint256 i) public view returns (uint256) {
        require(m[5] > 0);
        require(m[i] < 100);
        return m[i];
    }
    function collide(uint256 i) public view returns (uint256) {
        require(m[5] > 0);
        require(i == 5);
        require(m[i] < 100);
        return m[i];
    }
    function mk(uint256 x) internal pure returns (P memory, uint256) {
        return (P({a: x}), 1);
    }
    function tupAsg(uint256 v, uint256 w) public pure returns (uint256) {
        P memory p = P({a: v});
        uint256 z;
        (p, z) = mk(w);
        require(p.a > 10);
        return z;
    }
}
"""
PARAMS = {"mixed": [{"name": "i", "type": "uint256"}], "collide": [{"name": "i", "type": "uint256"}],
          "tupAsg": [{"name": "v", "type": "uint256"}, {"name": "w", "type": "uint256"}]}


def b0_of(fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="C", func=fn)
        s.set_target_param_types([p["type"] for p in PARAMS[fn]])
        st = s.structure(contract="C", func=fn)
    u = SP.compile_unit({"T.sol": SRC}, SOLC)
    assert u.out is not None, u.err
    ast = AC.Ast(u.out, {"T.sol": SRC.encode()})
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == "C")
    w = AC.Walk(ast, fd, ast.contracts["C"][0], engine_sites=s.ireturn_sites())
    finfo = {"params": PARAMS[fn], "contract": "C", "name": fn, "sig": fn}
    kw = {"elem_slot": s.match_slot, "constants": AC.contract_constants(ast, ast.contracts["C"][0]), "index_kind": s._index_kind_of,
          "contract_calls": w.contract_calls, "env_reads": w.env_reads, "value_transfers": w.value_transfers,
          "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
    body, _inv = BPm.build_case(finfo, st.debug_slots, kw, w)
    return body


def main():
    body = b0_of("mixed")
    iq = body.get("iqdebug") or {}
    rv = (body.get("range") or {}).get("vars") or []
    ix = (body.get("range") or {}).get("index_fixed") or []
    st = [r for r in body.get("state") or [] if "length" not in r]
    print("   mixed iqdebug:", sorted(iq), "range:", [r["slot"] for r in rv], "index_fixed:", ix, "state:", [r.get("slot") for r in st])
    iv = int((iq.get("i") or {}).get("lo", -1))
    want = "m[%d]" % iv
    check("mixed: 같은 mapping 에 m[5](값 방식)가 있어 m[i] 의 iqdebug 열쇠 = m[<i 값>]", want in iq and "m[i]" not in iq, (sorted(iq), want))
    check("mixed: range.vars 의 slot 이 모두 iqdebug 열쇠(예전엔 m[i])", rv and all(r["slot"] in iq for r in rv) and any(r["slot"] == want for r in rv),
          [r["slot"] for r in rv])
    check("mixed: state 행 slot 도 같은 열쇠 — range_exec.cells_of 가 그 행 하나를 찾는다",
          all(sum(1 for r in st if r.get("slot") == v["slot"]) + sum(1 for p in body.get("params") or [] if p.get("name") == v["slot"]) == 1 for v in rv),
          ([r.get("slot") for r in st], [v["slot"] for v in rv]))
    check("mixed: index_fixed 의 slot 도 iqdebug 열쇠(i 는 규칙 A 폭 0)", all(r["slot"] in iq for r in ix) and any(r["slot"] == "i" for r in ix), ix)
    case = {"iqdebug": iq, "range": {"vars": rv}}
    out = MC.iqdebug_values(case, 3)
    check("mixed: iqdebug_values 폭 3 이 m[<i 값>] 칸에 들어감", (out.get(want) or {}).get("lo") != (out.get(want) or {}).get("hi"), out.get(want))
    bad = {"iqdebug": dict(iq), "range": {"vars": [dict(rv[0], slot="m[i]")]}}
    try:
        MC.iqdebug_values(bad, 3)
        ok = False
    except KeyError:
        ok = True
    check("iqdebug_values: iqdebug 에 없는 범위 칸은 오류(예전엔 말없이 폭 0)", ok)

    # (검증 회신 21:07 2) 바꾼 열쇠가 이미 있는 열쇠와 같은 칸(require(i == 5) 로 i = 5 — m[i] 와 m[5])이면 말없이 덮지 않는다:
    #   같은 칸 맞추기가 값을 같게 했으므로 뒤 칸을 앞 칸에 합치고, 같은 칸 기록(same_cell, 27-33)에 남는다. state 행·range.vars 의 slot 은 겹치지 않는다
    body = b0_of("collide")
    iq = body.get("iqdebug") or {}
    st = [r.get("slot") for r in body.get("state") or [] if "length" not in r]
    rv = [r["slot"] for r in (body.get("range") or {}).get("vars") or []]
    sc = [(r.get("slot"), r.get("same_cell_as")) for r in body.get("same_cell") or []]
    print("   collide iqdebug:", sorted(iq), "state:", st, "range:", rv, "same_cell:", body.get("same_cell"))
    check("collide: m[i](i = 5) 를 m[5] 에 합침 — state·range slot 겹침 없음, 모두 iqdebug 열쇠, same_cell 에 (m[i], m[5])",
          len(st) == len(set(st)) and len(rv) == len(set(rv)) and all(k in iq for k in st + rv) and ("m[i]", "m[5]") in sc, (st, rv, sc))

    body = b0_of("tupAsg")
    z = (body.get("base_point") or {}).get("z3") or {}
    whys = [x for u in z.get("untranslated") or [] for x in (u.get("why") if isinstance(u.get("why"), list) else [u.get("why")])]
    v = (body.get("iqdebug") or {}).get("v") or {}
    check("tupAsg: (p, z) = mk(w) 뒤 p.a > 10 — 옛 별칭(P({a: v}).a)으로 번역하지 않음(사유가 남고 v 를 10 넘게 맞추지 않음)",
          whys and not (v.get("t") == "interval" and int(v["lo"]) > 10 and any(c.get("slot") == "v" for c in z.get("changed") or [])), (whys, v, z))

    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
