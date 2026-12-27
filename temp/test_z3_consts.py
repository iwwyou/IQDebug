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
  (B-2026-12-15-532, 사용자 결정(검증 전달) "1. 라랑 다-작음 정도 하고 다-중간, 다-큼은 별도로 인지해야될 이슈로 적어줘") z3 단계가 새로 옮기는 꼴 —
    기대값은 Solidity 0.8 규칙(검증 회신 20:03 3 항)에서: enum = 선언 차례 0..n−1·정수 → enum 형변환은 n 이상이면 되돌림(Panic 0x21) ·
    bytesN = 8N 비트 부호 없는 정수(hex 왼쪽 정렬), bytesN ← bytesM 은 작으면 오른쪽 0 채움·크면 높은 쪽 N 바이트, uint ↔ bytesN 은 같은 크기끼리 ·
    삼항 = If(c, a, b)·고르지 않은 쪽은 계산하지 않음 · 식 안 대입의 값 = 대입한 값, `x++` 의 값 = 읽은 값·`++x` = 바뀐 값(checked) ·
    대상 잔고 address(this).balance = 하네스가 케이스 context 값 B 를 두고 호출 전 잔고를 B − msg.value 로 놓는다(DECISIONS C7) → B ≥ msg.value.
    예전 기대(en: z3_kind_enum, bal: z3_kind_globalvar)는 이 결정으로 바뀜(분류 (가)).
    규칙 글의 forge 실측: runlogs/B-2026-12-15-532/forge_z3(test/Z3Rules.t.sol, solc 0.8.13 — enum Panic 0x21·bytes 좁히기/넓히기·
    uint↔bytesN·x++/++x/x--/--x 값과 뒤 값·checked Panic 0x11·대입식 값·삼항 고르지 않은 쪽·nonces[s]++, 6 passed, forge_z3.out).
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
import z3_ast as _Z3A_  # noqa: E402
import z3_plan as _ZP_  # noqa: E402
# (B-2026-12-15-532, 검증 확인 2) 불러온 판 — z3_ast·base_point·make_cases 는 GEN, z3_plan 은 엔진 쪽 Dataset(고치지 않음)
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
    function balPay() public payable returns (uint256) {
        require(msg.value > 100);
        require(address(this).balance < 50);
        return 1;
    }
    function tern(uint256 a) public pure returns (uint256) {
        require((a > 5 ? a : 10) > 7);
        return a;
    }
    function ternDiv(uint256 a) public pure returns (uint256) {
        require((a > 0 ? 100 / a : 0) > 3);
        return a;
    }
    function asg(uint256 a) public pure returns (uint256) {
        uint256 x;
        require((x = a + 1) > 10);
        return x;
    }
    function asgClash(uint256 a) public pure returns (uint256) {
        uint256 x;
        require((x = a) > 0 && x < 5);
        return x;
    }
    uint256 cnt;
    mapping(address => uint256) nonces;
    function preInc() public returns (uint256) {
        require(++cnt > 3);
        return cnt;
    }
    function postInc(address s, uint256 n) public returns (uint256) {
        require(n == nonces[s]++);
        return n;
    }
    function ecast(uint8 k) public pure returns (uint256) {
        require(S(k) == S.B);
        return 1;
    }
    bytes32 root;
    function bEq(bytes32 r) public view returns (uint256) {
        require(r == root);
        return 1;
    }
    function bCast(uint256 x, bytes32 h) public pure returns (uint256) {
        require(bytes32(x) == h);
        return 1;
    }
    function bTrunc(bytes32 h) public pure returns (uint256) {
        require(bytes16(h) == bytes16(uint128(5)));
        return 1;
    }
    function bPad(bytes16 a, bytes32 h) public pure returns (uint256) {
        require(bytes32(a) == h);
        return 1;
    }
    function gv(uint256 t) internal pure returns (uint256, uint256) {
        return (t * 2, t + 1);
    }
    function tup1(uint256 t) public pure returns (uint256) {
        (uint256 r, ) = gv(t);
        require(r > 10);
        return r;
    }
    function tup2(uint256 t) public pure returns (uint256) {
        (uint256 r, uint256 q) = gv(t);
        require(q > 20);
        return r;
    }
}
"""
PARAMS = {"libConst": [{"name": "v", "type": "uint256"}], "contConst": [{"name": "v", "type": "uint256"}],
          "straight": [{"name": "v", "type": "uint256"}], "localAlias": [{"name": "v", "type": "uint256"}],
          "structField": [{"name": "v", "type": "uint256"}], "sel": [{"name": "x", "type": "uint256"}],
          "codeLen": [{"name": "a", "type": "address"}], "calib": [{"name": "m", "type": "uint32"}], "blk": [{"name": "m", "type": "uint64"}],
          "dynLen": [{"name": "p", "type": "bytes"}], "en": [], "bal": [{"name": "a", "type": "uint256"}],
          "selfRe": [{"name": "a", "type": "uint256"}], "deepNest": [{"name": "v", "type": "uint256"}],
          "balPay": [], "tern": [{"name": "a", "type": "uint256"}], "ternDiv": [{"name": "a", "type": "uint256"}],
          "asg": [{"name": "a", "type": "uint256"}], "asgClash": [{"name": "a", "type": "uint256"}], "preInc": [],
          "postInc": [{"name": "s", "type": "address"}, {"name": "n", "type": "uint256"}], "ecast": [{"name": "k", "type": "uint8"}],
          "bEq": [{"name": "r", "type": "bytes32"}], "bCast": [{"name": "x", "type": "uint256"}, {"name": "h", "type": "bytes32"}],
          "bTrunc": [{"name": "h", "type": "bytes32"}], "bPad": [{"name": "a", "type": "bytes16"}, {"name": "h", "type": "bytes32"}],
          "tup1": [{"name": "t", "type": "uint256"}], "tup2": [{"name": "t", "type": "uint256"}]}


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
    ws, iq = whys(body), body.get("iqdebug") or {}
    check("en: enum 칸 st 는 z3 변수(순번 0..n−1) — st == S.B 를 맞춰 st = B, 사유 없음",
          iq.get("st") == {"t": "enum", "v": "B"} and not ws, (iq.get("st"), ws, (body.get("base_point") or {}).get("z3")))
    _s, _st, body, _w, _a = b0_of("bal")
    ws, iq = whys(body), body.get("iqdebug") or {}
    b_, a_ = iq.get("address(this).balance") or {}, iq.get("a") or {}
    check("bal: 대상 잔고 B 는 z3 변수 — B ≥ a 를 맞춤, context 에도 같은 B, 사유 없음",
          b_.get("t") == "interval" and a_.get("t") == "interval" and int(b_["lo"]) >= int(a_["lo"]) and not ws
          and (body.get("context") or {}).get("address(this).balance") == int(b_["lo"]), (b_, a_, ws, body.get("context")))
    _s, _st, body, _w, _a = b0_of("balPay")
    iq, ctx = body.get("iqdebug") or {}, body.get("context") or {}
    z = (body.get("base_point") or {}).get("z3") or {}
    B, V = ctx.get("address(this).balance"), body.get("value")
    check("balPay: payable — 곁조건 B ≥ msg.value(C7) 를 늘 지킴: msg.value > 100 을 받고 B < 50 은 함께 못 맞춰 unsat 로 남음",
          isinstance(B, int) and isinstance(V, int) and V > 100 and B >= V and z.get("status") == "partial" and not whys(body), (B, V, z))

    def ival(body, k):
        v = (body.get("iqdebug") or {}).get(k) or {}
        return int(v["lo"]) if v.get("t") == "interval" and v.get("lo") == v.get("hi") else None

    _s, _st, body, _w, _a = b0_of("tern")
    a = ival(body, "a")
    check("tern: 삼항 (a > 5 ? a : 10) > 7 — 값이 규칙을 맞춤, 사유 ternary 없음",
          a is not None and ((a if a > 5 else 10) > 7) and "ternary" not in whys(body), (a, whys(body), (body.get("base_point") or {}).get("z3")))
    _s, _st, body, _w, _a = b0_of("ternDiv")
    a = ival(body, "a")
    check("ternDiv: (a > 0 ? 100 / a : 0) > 3 — 고른 쪽만 계산(나눗셈 곁조건은 a > 0 일 때만) → 1 ≤ a ≤ 33",
          a is not None and 1 <= a <= 33 and not whys(body), (a, whys(body)))
    _s, _st, body, _w, _a = b0_of("asg")
    a = ival(body, "a")
    check("asg: (x = a + 1) > 10 — 대입식 값 = a + 1 → a ≥ 10, 사유 없음", a is not None and a + 1 > 10 and not whys(body), (a, whys(body)))
    _s, _st, body, _w, _a = b0_of("asgClash")
    check("asgClash: (x = a) > 0 && x < 5 — 대상 x 를 같은 식이 또 읽음(읽기 순서) → 번역하지 않고 사유 assign_in_expr",
          "assign_in_expr" in whys(body), whys(body))
    _s, _st, body, _w, _a = b0_of("preInc")
    c = ival(body, "cnt")
    check("preInc: ++cnt > 3 — 앞 증감 값 = cnt + 1 → cnt ≥ 3, 사유 없음", c is not None and c + 1 > 3 and not whys(body), (c, whys(body)))
    _s, _st, body, _w, _a = b0_of("postInc")
    iq = body.get("iqdebug") or {}
    nk = [k for k in iq if k.startswith("nonces[")]
    nv = ival(body, nk[0]) if len(nk) == 1 else None
    check("postInc: n == nonces[s]++ — 뒤 증감 값 = 읽은 값 → n = nonces[s], 사유 side_effect 없음",
          nv is not None and ival(body, "n") == nv and not whys(body), (nk, nv, ival(body, "n"), whys(body)))
    _s, _st, body, _w, _a = b0_of("ecast")
    z = (body.get("base_point") or {}).get("z3") or {}
    check("ecast: S(k) == S.B — enum 형변환을 옮김(사유 cast:enum 없음, 순번 곁조건 0 ≤ k < 2); k 는 enum 형변환 칸이라 0 으로 묶여(I-104 (다)) unsat 로 남음",
          "cast:enum" not in whys(body) and not whys(body) and z.get("status") == "partial", (whys(body), z))
    _s, _st, body, _w, _a = b0_of("bEq")
    iq = body.get("iqdebug") or {}
    r_, t_ = iq.get("r") or {}, iq.get("root") or {}
    check("bEq: bytes32 칸 둘 r == root — 8N 비트 변수, 같은 hex(64 자리)로 맞춤, 사유 z3_kind_bytes 없음",
          r_.get("t") == "bytes" and t_.get("t") == "bytes" and r_.get("hex") == t_.get("hex") and len(r_["hex"]) == 66 and not whys(body),
          (r_, t_, whys(body)))
    _s, _st, body, _w, _a = b0_of("bCast")
    iq = body.get("iqdebug") or {}
    x, h = ival(body, "x"), (iq.get("h") or {}).get("hex")
    check("bCast: bytes32(x) == h — uint256 ↔ bytes32 같은 비트, 사유 없음", x is not None and h is not None and int(h, 16) == x and not whys(body),
          (x, h, whys(body)))
    _s, _st, body, _w, _a = b0_of("bTrunc")
    h = ((body.get("iqdebug") or {}).get("h") or {}).get("hex")
    check("bTrunc: bytes16(h) == bytes16(uint128(5)) — 높은 쪽 16 바이트 = 5, 사유 cast:bytes16 없음",
          h is not None and (int(h, 16) >> 128) == 5 and not whys(body), (h, whys(body)))
    _s, _st, body, _w, _a = b0_of("bPad")
    iq = body.get("iqdebug") or {}
    a16, h = (iq.get("a") or {}).get("hex"), (iq.get("h") or {}).get("hex")
    check("bPad: bytes32(a) == h(a 는 bytes16) — 오른쪽 0 채움: h = a << 128, a 는 32 자리 hex",
          a16 is not None and h is not None and len(a16) == 34 and int(h, 16) == int(a16, 16) << 128 and not whys(body), (a16, h, whys(body)))
    _s, _st, body, _w, _a = b0_of("tup1")
    t = ival(body, "t")
    check("tup1: (uint256 r, ) = gv(t) — r 은 반환 튜플의 첫 원소 t * 2(예전엔 튜플 전체) → t * 2 > 10, 사유 없음",
          t is not None and t * 2 > 10 and not whys(body), (t, whys(body)))
    _s, _st, body, _w, _a = b0_of("tup2")
    t = ival(body, "t")
    check("tup2: (uint256 r, uint256 q) = gv(t) — q 는 둘째 원소 t + 1 → t + 1 > 20, 사유 없음(예전 local_no_init)",
          t is not None and t + 1 > 20 and not whys(body), (t, whys(body)))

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
