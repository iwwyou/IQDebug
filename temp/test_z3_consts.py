# -*- coding: utf-8 -*-
"""(baseline B-2026-12-15-513, 검증 회신 54be16014a1f 2 (3)) 기준점 z3 의 상수 잎 — 소스로 값이 정해지는 이름·식은 칸이 아니라 상수다.

기대값의 근거(원문):
  DECISIONS 27-16: "값 = solc AST·타입·EVM: constant 상태변수 값도 solc AST 초기식을 Solidity·EVM 규칙(형변환 폭, keccak256, abi.encodePacked)으로 계산한다"
    → L.LIMIT = 10 * 100 = 1000, HALF_C = 1e3 / 2 = 500, MINV = -0x8000…(128 비트) = -2^127.
  DECISIONS 27-31 (가): "기준점(폭 0)은 AST 만으로 정한다 — 검사를 통과하는 쪽(`if (c) revert` = `require(!c)`, 주소 포함), 정수는 첫 직접 비교 상수의 경계 바로 옆."
    → require(v > 1000) 의 v = 1001, require(v > 500) 의 v = 501, 직선 pure 함수가 돌려준 5000·4000 과 struct 필드 L.LIMIT 도 같은 규칙.
  selector: solc 가 AST 에 적은 functionSelector 와 keccak256("isValid(uint256)") 앞 4 바이트(Utils.Keccak — 엔진과 같은 구현)가 같아야 한다.
  검증 회신 54be16014a1f 2: 실행 환경 값(code.length)은 엔진에 칸이 없으면 뜻이 드러나는 사유 — env_code_length.
  엔진과 같은 상수 값: 엔진이 읽은 상수(MC._constants — 엔진 평가값)와 생성기 contract_constants(27-16 계산기 const_value)가 같아야 한다.
  (B-2026-12-15-516, 검증 회신 B-515) (나) 고정 문맥값의 형변환(uint32(block.timestamp)·uint64(block.number))을 struct 필드·직선 callee 로 거쳐도
    z3 가 구조대로 번역한다 — block.timestamp·block.number 는 케이스 고정값 MC.CONTEXT. 기준점은 검사를 통과하는 쪽(27-31 (가)).
    (가) 동적 bytes·string 길이는 사유 dynamic_length. (다) 칸은 있으나 z3 가 다루지 않는 종류는 사유 z3_kind_<종류>(enum·문맥 전역 address(this).balance).
  (B-2026-12-15-521, 검증 회신 B-520) memory struct 필드의 자기 재대입(`v.s = v.s + a`)을 거친 조건은 별칭을 끝없이 따라가지 않고 사유 alias_self_reassign
    (번역 깊이 상한 depth 가 아님).
  (B-2026-12-15-521, 검증 회신) 같은 라이브러리 함수를 인자 자리에 겹겹이 부른 깊은 식(깊이 30 쯤)은 상한 48 안이라 번역된다 — depth 사유 없음,
    기준점은 검사 통과 쪽(27-31 (가)): add1 을 열 번 겹친 v + 10 > 100 → v ≥ 91.
엔진: IQ_ENGINE_ROOT(기본 ../IQDebug_w24). 실행: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=… .venv/Scripts/python.exe evaluation/baselines/gen24/tests/test_z3_consts.py"""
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
from Utils.Keccak import keccak256  # noqa: E402
_GG.check_generator(GEN)

SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library L {
    uint256 constant RAY = 1e27;
    uint256 constant HALF = RAY / 2;
    uint256 constant LIMIT = 10 * 100;
}
interface Z {
    function isValid(uint256 x) external view returns (bytes4);
}
contract C {
    struct Exp {
        uint256 mantissa;
    }
    uint256 constant HALF_C = 1e3 / 2;
    int128 constant MINV = -0x80000000000000000000000000000000;
    Z z;
    function libConst(uint256 v) public pure returns (uint256) {
        require(v > L.LIMIT);
        return v;
    }
    function contConst(uint256 v) public pure returns (uint256) {
        require(v > HALF_C);
        return v;
    }
    function delay() public pure returns (uint256) {
        return 5000;
    }
    function chk(uint256 a, uint256 b) internal pure {
        require(a > b);
    }
    function straight(uint256 v) public pure returns (uint256) {
        chk(v, delay());
        return v;
    }
    function base() internal pure returns (uint256) {
        uint256 x = 4000;
        return x;
    }
    function localAlias(uint256 v) public pure returns (uint256) {
        require(v > base());
        return v;
    }
    function mant(Exp memory e) internal pure returns (uint256) {
        return e.mantissa;
    }
    function structField(uint256 v) public pure returns (uint256) {
        require(v > mant(Exp({mantissa: L.LIMIT})));
        return v;
    }
    function sel(uint256 x) public view returns (bool) {
        return z.isValid(x) == Z.isValid.selector;
    }
    function codeLen(address a) public view returns (uint256) {
        require(a.code.length > 0);
        return 1;
    }
    struct Cal {
        uint32 last;
        uint32 maturity;
    }
    struct Blk {
        uint64 n;
    }
    enum S {
        A,
        B
    }
    S st;
    function bt() internal view returns (uint32 t) {
        t = uint32(block.timestamp);
    }
    function bn() internal view returns (uint64) {
        return uint64(block.number);
    }
    function calib(uint32 m) public view returns (uint256) {
        Cal memory c = Cal({last: bt(), maturity: m});
        if (c.last > c.maturity) {
            revert();
        }
        return 1;
    }
    function blk(uint64 m) public view returns (uint256) {
        Blk memory x = Blk({n: bn()});
        require(m > x.n);
        return 1;
    }
    function dynLen(bytes calldata p) public pure returns (uint256) {
        require(p.length == 48);
        return 1;
    }
    function en() public view returns (uint256) {
        require(st == S.B);
        return 1;
    }
    function bal(uint256 a) public view returns (uint256) {
        require(address(this).balance >= a);
        return 1;
    }
    struct Acc {
        uint256 s;
    }
    function add1(uint256 x) internal pure returns (uint256) {
        return x + 1;
    }
    function deepNest(uint256 v) public pure returns (uint256) {
        require(add1(add1(add1(add1(add1(add1(add1(add1(add1(add1(v)))))))))) > 100);
        return v;
    }
    function selfRe(uint256 a) public pure returns (uint256) {
        Acc memory v = Acc({s: a});
        v.s = v.s + a;
        require(v.s > 10);
        return v.s;
    }
}
"""
PARAMS = {"libConst": [{"name": "v", "type": "uint256"}], "contConst": [{"name": "v", "type": "uint256"}],
          "straight": [{"name": "v", "type": "uint256"}], "localAlias": [{"name": "v", "type": "uint256"}],
          "structField": [{"name": "v", "type": "uint256"}], "sel": [{"name": "x", "type": "uint256"}],
          "codeLen": [{"name": "a", "type": "address"}], "calib": [{"name": "m", "type": "uint32"}], "blk": [{"name": "m", "type": "uint64"}],
          "dynLen": [{"name": "p", "type": "bytes"}], "en": [], "bal": [{"name": "a", "type": "uint256"}],
          "selfRe": [{"name": "a", "type": "uint256"}], "deepNest": [{"name": "v", "type": "uint256"}]}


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
    return s, st, body, w, ast


def whys(body):
    z = (body.get("base_point") or {}).get("z3") or {}
    return [x for u in z.get("untranslated") or [] for x in (u.get("why") if isinstance(u.get("why"), list) else [u.get("why")])]


def main():
    for fn, want in (("libConst", 1001), ("contConst", 501), ("straight", 5001), ("localAlias", 4001), ("structField", 1001)):
        _s, _st, body, _w, _a = b0_of(fn)
        v = (body.get("iqdebug") or {}).get("v") or {}
        ws = whys(body)
        check("%s: 기준점 v = %d(검사 통과 쪽 경계 바로 옆, 상수 = 27-16 값)" % (fn, want),
              v.get("t") == "interval" and int(v.get("lo")) == want and int(v.get("hi")) == want, (v, body.get("base_point", {}).get("z3")))
        check("%s: z3 불투명 사유에 not_slot 없음(상수 잎)" % fn, "not_slot" not in ws, ws)

    s, _st, body, w, ast = b0_of("sel")
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == "isValid")
    sel_node = next(n for n in ast.nodes.values() if n.get("nodeType") == "MemberAccess" and n.get("memberName") == "selector")
    kk = int.from_bytes(keccak256(b"isValid(uint256)")[:4], "big")
    check("sel: solc functionSelector = keccak256(\"isValid(uint256)\") 앞 4 바이트", int(fd.get("functionSelector"), 16) == kk,
          (fd.get("functionSelector"), "%08x" % kk))
    check("sel: Walk.const(Z.isValid.selector) = 그 값", w.const(sel_node, {}) == ("int", kk), w.const(sel_node, {}))
    check("sel: z3 불투명 사유에 not_slot 없음", "not_slot" not in whys(body), whys(body))

    _s, _st, body, _w, _a = b0_of("codeLen")
    ws = whys(body)
    check("codeLen: a.code.length 는 엔진 칸이 없다 — 사유 env_code_length(not_slot 아님)", "env_code_length" in ws and "not_slot" not in ws, ws)

    s, _st, _b, _w, ast = b0_of("contConst")
    eng = MC._constants(s, "C")
    gen = AC.contract_constants(ast, ast.contracts["C"][0])
    check("엔진 상수 값 = 생성기 27-16 계산기: HALF_C 500·MINV -2^127",
          gen.get("HALF_C") == 500 and gen.get("MINV") == -(1 << 127) and str(eng.get("HALF_C")) == "500" and str(eng.get("MINV")) == str(-(1 << 127)),
          (eng.get("HALF_C"), eng.get("MINV"), gen.get("HALF_C"), gen.get("MINV")))

    TS, BN = MC.CONTEXT["block.timestamp"], MC.CONTEXT["block.number"]
    _s, _st, body, _w, _a = b0_of("calib")
    v = (body.get("iqdebug") or {}).get("m") or {}
    ws = whys(body)
    check("calib: c.last = uint32(block.timestamp)(struct 필드·직선 callee) — 통과 쪽 m ≥ uint32(TS), not_slot 없음",
          v.get("t") == "interval" and int(v["lo"]) >= TS % (1 << 32) and "not_slot" not in ws, (v, ws, TS))
    _s, _st, body, _w, _a = b0_of("blk")
    v = (body.get("iqdebug") or {}).get("m") or {}
    ws = whys(body)
    check("blk: x.n = uint64(block.number) — 통과 쪽 m > uint64(BN), not_slot 없음",
          v.get("t") == "interval" and int(v["lo"]) > BN % (1 << 64) and "not_slot" not in ws, (v, ws, BN))
    _s, _st, body, _w, _a = b0_of("dynLen")
    ws = whys(body)
    check("dynLen: p.length(동적 bytes) — 사유 dynamic_length(not_slot 아님)", "dynamic_length" in ws and "not_slot" not in ws, ws)
    _s, _st, body, _w, _a = b0_of("en")
    ws = whys(body)
    check("en: enum 칸 st — z3 가 다루지 않는 종류의 사유 z3_kind_enum(not_slot 아님)", "z3_kind_enum" in ws and "not_slot" not in ws, ws)
    _s, _st, body, _w, _a = b0_of("bal")
    ws = whys(body)
    check("bal: address(this).balance(문맥 전역 칸) — 사유 z3_kind_globalvar(not_slot 아님)", "z3_kind_globalvar" in ws and "not_slot" not in ws, ws)

    _s, _st, body, _w, _a = b0_of("selfRe")
    ws = whys(body)
    check("selfRe: v.s = v.s + a(필드 자기 재대입) — 사유 alias_self_reassign, depth 아님", "alias_self_reassign" in ws and "depth" not in ws, ws)

    _s, _st, body, w, _a = b0_of("deepNest")
    ws = whys(body)
    v = (body.get("iqdebug") or {}).get("v") or {}
    import z3_ast as _Z
    _tr = _Z.Tr(w, lambda k: True, set(_Z.CTX))
    _md = [0]
    _o = _tr._tree
    def _spy(n, sub, snap, written, whys_, depth=0):
        _md[0] = max(_md[0], depth)
        return _o(n, sub, snap, written, whys_, depth)
    _tr._tree = _spy
    for ch in w.checks:
        with _Z._at(w, ch["snap"]):
            _tr.tree(ch["cond"], ch["subst"], ch["snap"], ch["written"], [])
    check("deepNest: add1 열 겹 — 번역 깊이 %d(24 를 넘고 48 안)·depth 사유 없음·기준점 v ≥ 91" % _md[0],
          24 < _md[0] <= 48 and "depth" not in ws and v.get("t") == "interval" and int(v["lo"]) >= 91, (_md[0], ws, v))

    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
