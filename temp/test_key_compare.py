# -*- coding: utf-8 -*-
"""(B-2026-12-15-458, 검증 세션 요청) 엔진 칸 키 == 생성기 AST 글 대조(gen24/key_compare.py)를 합성 소스로 고정한다 — 목표 다름 0.
  K1 정규 렌더 15 갈래(엔진 test_ireturn_whole T13 과 같은 문장·같은 기대 글): 엔진 자리 표의 자리 번호 이름 키 == 생성기 `글#k`, 그리고 == T13 기대 글.
  K2 test_gen_ireturn 의 일곱 함수(이름 있는 조회 — 받는 쪽 형변환 벗김·이름 붙인 인자·payable 등)와 nested: 이름 있는 키 == 생성기 AST 키.
  K3 자리 번호 k 의 차례: 대상의 두 반복 자리(#1·#2) → callee 자리(#3) — 깊이 우선(대상 → modifier → callee). modifier 자리는 대상 자리 뒤·callee 앞.
엔진: IQ_ENGINE_ROOT(기본 ../IQDebug_w24). 실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=… .venv/Scripts/python.exe evaluation/baselines/gen24/tests/test_key_compare.py"""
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
sys.path[:0] = [GEN, HERE, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import key_compare as KC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤

assert os.path.dirname(os.path.abspath(KC.__file__)) == GEN and os.path.dirname(os.path.abspath(AC.__file__)) == GEN
SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (str(detail)[:900],))


HEAD = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function v(uint256 q) external view returns (uint256);
    function pair(uint256 q) external view returns (uint256, uint256);
    function a2(uint256[2] calldata a) external view returns (uint256);
    function b(bytes calldata d) external view returns (uint256);
    function bb(bool c) external view returns (uint256);
}
contract W {
    IT t;
    IT u2;
    uint[] list;
    address u;
    modifier mm(uint k) {
        uint z;
        for (uint i = 0; i < k; i++) {
            z += t.v(list[i]);
        }
        _;
    }
%s
    function _h(uint k) internal view returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
    }
    function kk(uint k) public view mm(k) returns (uint s) {
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
        s += _h(k);
        for (uint i = 0; i < k; i++) {
            s += t.v(list[i]);
        }
    }
}
"""
# 엔진 test_ireturn_whole T13(da3b70006b24) 의 표 — (이름, 문장, 기대 칸 키)
R = [
    ("pos", "(uint a, ) = t.pair(list[i]);\n            s += a;", "t.pair(list[i])#1[0]"),
    ("named", "s += t.v({q: list[i]});", "t.v({q:list[i]})#1"),
    ("opt", "s += t.v{gas: 5000}(list[i]);", "t.v{gas:5000}(list[i])#1"),
    ("cast", "s += t.v(uint256(uint8(list[i])));", "t.v(uint256(uint8(list[i])))#1"),
    ("recvcast", "s += IT(address(u)).v(list[i]);", "IT(address(u)).v(list[i])#1"),
    ("par1", "s += t.v((list[i] + 1) * 2);", "t.v((list[i] + 1) * 2)#1"),
    ("par2", "s += t.v(list[i] - (k - 1));", "t.v(list[i] - (k - 1))#1"),
    ("par3", "s += t.v(((list[i] - k)) - 1);", "t.v(list[i] - k - 1)#1"),
    ("unary", "s += t.v(~list[i]);", "t.v(~list[i])#1"),
    ("postfix", "s += t.v(j++);", "t.v(j++)#1"),
    ("not", "s += t.bb(!(list[i] > 2));", "t.bb(!(list[i] > 2))#1"),
    ("tern", "s += t.v(list[i] > 2 ? list[i] : 2);", "t.v(list[i] > 2 ? list[i] : 2)#1"),
    ("arrlit", "s += t.a2([list[i], 2]);", "t.a2([list[i],2])#1"),
    ("slice", "s += t.b(d[i:]);", "t.b(d[i:])#1"),
    ("new", "s += t.b(new bytes(i));", "t.b(new bytes(i))#1"),
]
BODIES = "\n".join("""    function r_%s(uint k, bytes calldata d) public view returns (uint s) {
        uint j = k;
        for (uint i = 0; i < k; i++) {
            %s
        }
    }""" % (nm, stmt) for nm, stmt, _k in R)
SRC = HEAD % BODIES
_AST = {}


def walk_of(src, contract, fn):
    if src not in _AST:
        u = SP.compile_unit({"T.sol": src}, SOLC)
        assert u.out is not None, u.err
        _AST[src] = AC.Ast(u.out, {"T.sol": src.encode()})
    ast = _AST[src]
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == contract)
    return AC.Walk(ast, fd, ast.contracts[contract][0])


def engine_rows(src, contract, fn):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        st = s.structure(contract=contract, func=fn)
    return s.ireturn_sites() or [], st


def main():
    print("[K1] 정규 렌더 15 갈래(T13)")
    for nm, _stmt, want in R:
        fn = "r_" + nm
        try:
            rows, _st = engine_rows(SRC, "W", fn)
            res = KC.compare_site_keys(rows, walk_of(SRC, "W", fn))
            sn = [x for x in res if x["kind"] == "site_named"]
            base = want.split("#")[0] + "#" + want.split("#")[1].split("[")[0]
            check("K1 %s: 다름 0·자리 번호 이름 행 있음" % nm, sn and all(x["same"] for x in res), res)
            check("K1 %s: 엔진 키 = T13 기대 글(%s)" % (nm, base), any(x["engine"] == base for x in sn), [x["engine"] for x in sn])
        except Exception as ex:  # noqa: BLE001
            check("K1 %s" % nm, False, "%s: %s" % (type(ex).__name__, ex))
    print("[K2] test_gen_ireturn 의 함수들(이름 있는 조회)")
    import test_gen_ireturn as TG
    for fn in ("two", "same", "loopArg", "nested", "exprArg", "eqAB", "forms"):
        rows, _st = engine_rows(TG.SRC, "G", fn)
        res = KC.compare_site_keys(rows, walk_of(TG.SRC, "G", fn))
        check("K2 %s: 다름 0(%d 자리)" % (fn, len(res)), res and all(x["same"] for x in res), [x for x in res if not x["same"]] or res)
    print("[K3] 자리 번호 k 의 차례 — 대상 → modifier → callee")
    rows, _st = engine_rows(SRC, "W", "kk")
    res = KC.compare_site_keys(rows, walk_of(SRC, "W", "kk"))
    eng = sorted({x["engine"] for x in res if x["kind"] == "site_named"})
    check("K3 kk: 엔진 자리 번호 이름 넷(대상 둘·modifier 하나·callee 하나 — t.v(list[i])#1–#4)", eng == ["t.v(list[i])#%d" % i for i in range(1, 5)], eng)
    check("K3 kk: 다름 0(차례까지 같음)", res and all(x["same"] for x in res), [x for x in res if not x["same"]] or res)
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
