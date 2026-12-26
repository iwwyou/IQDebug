# -*- coding: utf-8 -*-
"""(2026-12-24, ④ D-1 — 검증 61 절 2·62 절, LOG_impl I-218 이어서 95) 외부 반환 칸 ↔ AST 호출 자리 짝 맞추기.
엔진 IReturn 자리 표(EngineSession.ireturn_sites)와 생성기 AST 걸음(ast_conds.Walk 의 iface_calls site·chain)이 같은 서명 정의를 쓰는가:
  서명 = [함수 이름, 문장 시작 줄, 부르는 이름, 같은 함수·같은 줄의 같은 이름 호출 가운데 차례], 사슬 = 들어간 내부 호출 자리마다 서명 + callee 이름.
[A] 이름 있는 엔진 자리마다 서명·사슬이 같은 AST 기록이 꼭 하나 — 여러 줄 문장(줄 = 문장 시작 줄), 한 줄 같은 이름 둘, 같은 callee 를 두 자리에서(사슬 둘),
    modifier 안 호출, for 조건·do-while 조건 안 호출, 쓰기 뒤 받는 쪽(엔진 이름 ≠ AST 원문).
[B] 엔진 서명의 줄 = 소스에서 그 문장이 시작하는 줄(글로 확인).
[C] 생성기: 짝 맞추기 실패가 없고(ireturn_site_*) 옛 글자 맞추기를 쓰지 않는다. 명시 실패 셋 — 표 없음(ireturn_site_table_missing),
    못 맞음(ireturn_site_unmatched), 겹침·차례 모름(ireturn_site_ambiguous).
실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=… .venv/Scripts/python.exe temp/test_ireturn_site_sig.py"""
import contextlib, io, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
# (baseline B-2026-12-15-449) gen24 사본 — 생성기는 gen24(이 파일의 윗 폴더), 엔진은 IQ_ENGINE_ROOT(기본 ../IQDebug_w24)
# (baseline B-2026-12-15-506, MERGE_LIST_9) 본 폴더 자리: 생성기 GEN = <저장소 뿌리>/evaluation/Dataset, 엔진 기본 = 저장소 뿌리(IQ_ENGINE_ROOT 로 덮을 수 있음)
GEN = os.path.join(os.path.dirname(HERE), "evaluation", "Dataset")
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402  (baseline B-2026-12-15-504) 엔진 폴더 글 정규화·생성기 위치 단언
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import gen_cases as G  # noqa: E402
import make_cases as MC  # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)[:600]))
    fails += 0 if ok else 1


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IO {
    function price(address a) external view returns (uint256);
    function latest() external view returns (uint256);
}
contract S {
    IO oracle;
    IO other;
    uint256 z;
    modifier fresh() {
        require(oracle.latest() > 0);
        _;
    }
    function _g(address x) internal view returns (uint256) {
        return oracle.price(x);
    }
    function multiLine(address a, address b) public {
        uint256 t = oracle.price(
            a) + oracle.price(b);
        z = t;
    }
    function twoChains(address a, address b) public {
        z = _g(a);
        z = z + _g(b);
    }
    function inMod() public fresh {
        z = 1;
    }
    function inFor(address a) public {
        for (uint256 i = 0; i < oracle.price(a); i++) {
            z = z + 1;
        }
    }
    function inDoWhile(address a) public {
        uint256 i = 0;
        do {
            i++;
        } while (i < oracle.price(a));
        z = i;
    }
    function wrote(address a) public {
        oracle = other;
        z = oracle.price(a);
    }
}
"""
PARAMS = {"multiLine": ["address", "address"], "twoChains": ["address", "address"], "inMod": [], "inFor": ["address"],
          "inDoWhile": ["address"], "wrote": ["address"]}
_AST = None


def prepare(fn):
    global _AST
    if _AST is None:
        u = SP.compile_unit({"T.sol": SRC}, SP.SOLC_DIR / "solc-0.8.9.exe")
        assert u.out is not None, u.err
        _AST = AC.Ast(u.out, {"T.sol": SRC.encode()})
    fd = next(n for n in _AST.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn)
    w = AC.Walk(_AST, fd, _AST.contracts["S"][0])
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="S", func=fn)
        s.set_target_param_types(PARAMS[fn])
        st = s.structure(contract="S", func=fn)
    names = [p.get("name") for p in fd.get("parameters", {}).get("parameters", [])]
    finfo = {"params": [{"name": n, "type": t} for n, t in zip(names, PARAMS[fn])], "contract": "S", "name": fn,
             "sig": "%s(%s)" % (fn, ",".join(PARAMS[fn]))}
    return s, st, w, finfo


def gen(s, st, w, finfo, **extra):
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "S"), **extra}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    b = cases[0][1]
    MC.annotate_unfilled(b)
    return b


LINES = SRC.split("\n")


def main():
    print("[A·B] 엔진 자리 ↔ AST 기록 — 이름 있는 자리마다 꼭 하나, 줄 = 문장 시작 줄")
    want = {"multiLine": ("uint256 t = oracle.price(", 2, 0), "twoChains": ("return oracle.price(x);", 2, 2), "inMod": ("require(oracle.latest() > 0);", 1, 0),
            "inFor": ("for (uint256 i = 0; i < oracle.price(a); i++) {", 1, 0), "inDoWhile": ("} while (i < oracle.price(a));", 1, 0),
            "wrote": ("z = oracle.price(a);", 1, 0)}
    for fn in PARAMS:
        s, st, w, finfo = prepare(fn)
        rows = [r for r in (s.ireturn_sites() or []) if r.get("key")]
        stext, nsites, nchain = want[fn]
        ok_match = True
        info = []
        for r in rows:
            m = [c for c in w.iface_calls if c.get("site") == r["site"] and c.get("chain") == r["chain"]]
            info.append((r["key"], r["site"], r["chain"], len({id(c["node"]) for c in m})))
            ok_match &= len({id(c["node"]) for c in m}) == 1
        check("%s: 이름 있는 엔진 자리 %d 개가 서명·사슬이 같은 AST 기록과 하나씩 짝" % (fn, nsites), len(rows) == nsites and ok_match, info)
        check("%s: 사슬 길이 %d 인 자리가 %d 개(같은 callee 를 두 자리에서 = 사슬 둘)" % (fn, 1 if nchain else 0, nchain or len(rows)),
              sum(1 for r in rows if len(r["chain"]) == (1 if nchain else 0)) == (nchain or len(rows)), info)
        lines = {r["site"][1] for r in rows}
        check("%s: 엔진 서명의 줄 = 문장 시작 줄 `%s`" % (fn, stext),
              all(LINES[ln - 1].strip() == stext for ln in lines), [(ln, LINES[ln - 1].strip()) for ln in lines])
    s, st, w, finfo = prepare("multiLine")
    rows = sorted(r["site"][3] for r in (s.ireturn_sites() or []) if r.get("key"))
    check("multiLine: 같은 줄 같은 이름 호출 둘의 차례 0·1(두 번째 호출은 다음 줄에 있어도 문장 시작 줄로 센다)", rows == [0, 1], rows)
    s, st, w, finfo = prepare("wrote")
    keys = [r["key"] for r in (s.ireturn_sites() or []) if r.get("key")]
    check("wrote: 쓰기 뒤 받는 쪽 — 엔진 키 other.price(a)(AST 원문 oracle.price(a) 와 다름)에도 짝", keys == ["other.price(a)"], keys)
    print("[C] 생성기 — 짝 맞추기 실패 없음, 옛 글자 맞추기 안 씀, 명시 실패 셋")
    for fn in PARAMS:
        s, st, w, finfo = prepare(fn)
        b = gen(s, st, w, finfo)
        bad = [u for u in b["unfilled"] if str(u.get("code", "")).startswith("ireturn_site") or u.get("code") == "ireturn_ast_unmatched"]
        lg = (b.get("ireturn_cross") or {}).get("legacy_site_match", 0)
        check("%s: 외부 반환 칸 모두 짝 — 짝 실패 빈칸 없음, 옛 글자 맞추기 0" % fn, not bad and not lg and b["externals"], (bad, lg, b["externals"]))
    s, st, w, finfo = prepare("wrote")
    b = gen(s, st, w, finfo, ireturn_sites=None)
    check("wrote: 표를 넘기지 않아도 elem_slot 의 세션에서 얻는다(빈칸 없음)",
          not [u for u in b["unfilled"] if str(u.get("code", "")).startswith("ireturn_site")], b["unfilled"])

    class NoTable:
        def match_slot(self, key):
            return s.match_slot(key)

        def ireturn_sites(self):
            return None
    b = gen(s, st, w, finfo, elem_slot=NoTable().match_slot)
    check("표 없음 → 명시 실패 ireturn_site_table_missing(옛 글자 맞추기로 대신하지 않음)",
          [u["code"] for u in b["unfilled"] if u["slot"] == "other.price(a)"] == ["ireturn_site_table_missing"], b["unfilled"])
    real = s.ireturn_sites()
    b = gen(s, st, w, finfo, ireturn_sites=[{**r, "site": [r["site"][0], r["site"][1] + 1] + r["site"][2:]} for r in real])
    check("서명이 어긋난 표 → 명시 실패 ireturn_site_unmatched",
          [u["code"] for u in b["unfilled"] if u["slot"] == "other.price(a)"] == ["ireturn_site_unmatched"], b["unfilled"])
    b = gen(s, st, w, finfo, ireturn_sites=[{**r, "site": r["site"][:3] + [None]} for r in real])
    check("차례를 정하지 못한 엔진 자리 → 명시 실패 ireturn_site_ambiguous",
          [u["code"] for u in b["unfilled"] if u["slot"] == "other.price(a)"] == ["ireturn_site_ambiguous"], b["unfilled"])
    b = gen(s, st, w, finfo, legacy_site_match=True)
    check("옛 글자 맞추기(시험 전용 끄개)를 켜면 쓴 수가 ireturn_cross.legacy_site_match 에 남는다",
          (b.get("ireturn_cross") or {}).get("legacy_site_match", 0) >= 1, b.get("ireturn_cross"))
    print("ALL PASSED" if fails == 0 else "FAILED %d" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
