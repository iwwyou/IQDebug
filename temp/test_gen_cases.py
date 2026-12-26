# -*- coding: utf-8 -*-
"""입력 생성기 2 판(evaluation/Dataset/gen_cases.py · ast_conds.py) 회귀 — DECISIONS 27-15 (2026-12-07).

solc AST 순회(modifier → 본문, 내부·라이브러리·using-for·virtual·super 호출 펼치기, 파라미터 치환), 직접/간접 비교, 상수(리터럴·
단위·constant 변수), C0 기본값·C2(비교마다 c 하나, 최대 2)·C3(주소 같은 별칭)·CR(--irel), 칸 집합 완전성, 결정성.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_gen_cases.py
"""
import contextlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# (baseline B-2026-12-15-461) gen24 사본 — 생성기는 gen24(이 파일의 윗 폴더), 엔진은 IQ_ENGINE_ROOT(기본 ../IQDebug_w24). 원본 w24 temp/test_gen_cases.py 8f7e24e76588
# (baseline B-2026-12-15-506, MERGE_LIST_9) 본 폴더 자리: 생성기 GEN = <저장소 뿌리>/evaluation/Dataset, 엔진 기본 = 저장소 뿌리(IQ_ENGINE_ROOT 로 덮을 수 있음)
GEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evaluation", "Dataset")
sys.path.insert(0, GEN)
import gen_guard as _GG  # noqa: E402  (baseline B-2026-12-15-504) 엔진 폴더 글 정규화·생성기 위치 단언
ROOT = _GG.engine_root(os.path.abspath(os.path.join(GEN, "..", "..")))
sys.path[:0] = [GEN, os.path.join(ROOT, "evaluation", "Dataset"), ROOT]
import engine_api  # noqa: E402
import storage_paths as SP  # noqa: E402
import ast_conds as AC  # noqa: E402
import gen_cases as G  # noqa: E402
import make_cases as MC  # noqa: E402
from Dependencies.main import slice_solidity  # noqa: E402
_GG.check_generator(GEN)  # (baseline B-2026-12-15-504) 생성기 다섯이 GEN 에서 왔는지 — 아니면 바로 멈춤

SOLC = SP.SOLC_DIR / "solc-0.8.9.exe"

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library SafeM {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        require(b <= a, "sub");
        return a - b;
    }
}
contract Base {
    uint256 constant LIMIT = 1000;
    address owner;
    uint256 fee;
    function check(uint256 x) internal view virtual {
        require(x >= 1, "base");
    }
}
contract C is Base {
    using SafeM for uint256;
    mapping(address => uint256) balances;
    bool paused;
    uint256 total;
    modifier onlyOwner() {
        require(msg.sender == owner, "owner");
        _;
    }
    function check(uint256 x) internal view override {
        require(x <= LIMIT, "limit");
        super.check(x);
    }
    function f(uint256 amount, uint256 cap) public onlyOwner {
        require(!paused, "paused");
        check(amount);
        require(balances[msg.sender] >= amount, "bal");
        uint256 t = amount + fee;
        require(t < 5 ether, "local");
        total = total.sub(amount);
        if (cap == 7) {
            total = 0;
        }
    }
}
"""

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def walk_of(src, contract, fn):
    u = SP.compile_unit({"T.sol": src}, SOLC)
    assert u.out is not None, u.err
    ast = AC.Ast(u.out, {"T.sol": src.encode()})
    fd = next(n for n in ast.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and ast.contract_of(n)["name"] == contract)
    return AC.Walk(ast, fd, ast.contracts[contract][0])


def ast_part():
    print("[AST 순회]")
    w = walk_of(SRC, "C", "f")
    ren = [(w.render(*c["l"]), c["op"], w.render(*c["r"]), w.const(*c["l"]), w.const(*c["r"]), c["via"][-1]) for c in w.comparisons]
    texts = [(a, op, b) for a, op, b, _x, _y, _v in ren]
    # (2026-12-24, 상수식 접기 VERIFY_I §81) `5 ether` 의 render = 엔진 칸 글과 같은 10진(Utils/ConstFold) — 예전 "5" 는 단위를 잃은 글(B-373 4)
    check("순서: modifier → 본문, 호출 자리에서 callee(override → super → 라이브러리)",
          texts == [("msg.sender", "==", "owner"), ("amount", "<=", "LIMIT"), ("amount", ">=", "1"),
                    ("balances[msg.sender]", ">=", "amount"), (None, "<", "5000000000000000000"), ("amount", "<=", "total"),
                    ("cap", "==", "7")], texts)
    check("constant 변수 LIMIT = 1000", ren[1][4] == ("int", 1000), ren[1])
    check("단위 5 ether = int_const", ren[4][4] == ("int", 5 * 10 ** 18), ren[4])
    check("지역변수 t 는 칸이 아니다(None)", ren[4][0] is None, ren[4])
    check("using-for: SafeM.sub(total, amount) 의 b <= a → amount <= total(파라미터 치환)", ren[5][:3] == ("amount", "<=", "total"), ren[5])
    check("!paused 는 비교가 아니다(비교 목록에 없음)", all("paused" not in str(t) for t in texts))
    check("읽는 뿌리: owner·paused·balances·fee·total·amount·cap·msg.sender",
          {"owner", "paused", "balances", "fee", "total", "amount", "cap", "msg.sender"} <= w.reads, sorted(w.reads))
    w2 = walk_of(SRC, "C", "f")
    check("결정성: 같은 입력 → 같은 비교 목록", [c["where"] for c in w.comparisons] == [c["where"] for c in w2.comparisons])
    check("위치: 파일·줄", w.comparisons[0]["where"]["file"] == "T.sol" and w.comparisons[0]["where"]["line"] == 23,
          w.comparisons[0]["where"])


def gen_part():
    print("[C0·C2·C3·CR — 엔진 슬롯 위에서]")
    params = [{"name": "amount", "type": "uint256"}, {"name": "cap", "type": "uint256"}]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SRC), contract="C", func="f")
        s.set_target_param_types([p["type"] for p in params])
        st = s.structure(contract="C", func="f")
    finfo = {"params": params, "contract": "C", "name": "f", "sig": "f(uint256,uint256)"}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "C")}
    w = walk_of(SRC, "C", "f")
    cases, stats = G.build_cases(finfo, st.debug_slots, kw, w, irel=True)
    kinds = [k for k, _b, _v in cases]
    check("케이스 종류: C0, C2a, C2b, C3, CR", kinds == ["C0", "C2a", "C2b", "C3", "CR"], kinds)
    c0 = cases[0][1]["iqdebug"]
    check("C0: 정수는 서로 다른 작은 값(경계 계획 없음)", c0["amount"]["lo"] != c0["cap"]["lo"] and int(c0["amount"]["lo"]) < 1000, c0)
    check("C0: boundary 블록 없음", "boundary" not in cases[0][1])
    v = {k: var for k, _b, var in cases[1:]}
    check("C2a = amount ← LIMIT(1000) (첫 직접 상수 비교)", v["C2a"]["slot"] == "amount" and v["C2a"]["to"] == 1000, v["C2a"])
    check("C2b = amount ← 1 (다음 비교의 c)", v["C2b"]["slot"] == "amount" and v["C2b"]["to"] == 1, v["C2b"])
    check("C2 는 그 칸만 바꾼다", all(cases[1][1]["iqdebug"][k] == c0[k] for k in c0 if k != "amount"))
    c3 = cases[3][1]["iqdebug"]
    check("C3: owner = msg.sender 와 같은 별칭(sender)", v["C3"]["slot"] == "owner" and c3["owner"]["id"] == c0["msg.sender"]["id"]
          if "msg.sender" in c0 else c3["owner"]["id"] == MC.SENDER_ID, (v["C3"], c3.get("owner")))
    check("C3: owner 가 키인 경로도 다시 풀린다(balances[msg.sender] 경로 불변, owner 칸 = sender)",
          any(x.get("slot") == "owner" and x.get("value") == "sender" for x in cases[3][1]["state"]), cases[3][1]["state"])
    check("CR: balances[msg.sender] >= amount → amount = balances[msg.sender] 값",
          v["CR"]["slot"] == "amount" and str(v["CR"]["to"]) == c0["balances[msg.sender]"]["lo"], (v["CR"], c0.get("balances[msg.sender]")))
    check("비교 통계: 직접·간접", stats["direct"] >= 6 and stats["indirect"] == 1, stats)
    sc = G.slot_check(st.debug_slots, w)
    check("완전성: AST 만 읽는 뿌리 없음", not sc["ast_only"], sc)
    check("C3: msg.sender 칸은 바꾸지 않는다", all(b["iqdebug"].get("msg.sender") == c0.get("msg.sender") for _k, b, _v in cases))
    cases2, _ = G.build_cases(finfo, st.debug_slots, kw, w, irel=True)
    check("결정성: 같은 입력 → 같은 케이스", json.dumps([b for _k, b, _v in cases], sort_keys=True, default=str)
          == json.dumps([b for _k, b, _v in cases2], sort_keys=True, default=str))
    cases3, _ = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    check("--irel 없으면 CR 없음", [k for k, _b, _v in cases3] == ["C0", "C2a", "C2b", "C3"], [k for k, _b, _v in cases3])
    for k, b, _v in cases:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ev = s.evaluate(b["iqdebug"], contract="C", func="f")
        errs = [str(d.message) for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        check("%s: 엔진이 입력을 받는다(입력 오류 없음)" % k, not errs, errs)


POOL_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
library G {
    struct V {
        uint256 i;
        address cur;
        uint256 acc;
    }
    struct Cfg {
        uint256 data;
    }
    struct Res {
        Cfg cfg;
        uint256 rate;
    }
    function sumCfg(mapping(address => Res) storage rs, mapping(uint256 => address) storage list, uint256 n)
        internal view returns (uint256)
    {
        V memory vars;
        while (vars.i < n) {
            vars.cur = list[vars.i];
            Res storage c = rs[vars.cur];
            vars.acc += cfgData(c.cfg) + c.rate;
            ++vars.i;
        }
        return vars.acc;
    }
    function cfgData(Cfg memory self) internal pure returns (uint256) {
        return self.data;
    }
}
contract P {
    mapping(address => G.Res) res3;
    mapping(uint256 => address) list3;
    uint256 cnt3;
    uint256 z;
    function poolCfg() public {
        z = G.sumCfg(res3, list3, cnt3);
    }
}
"""


def loop_key_part():
    """(2026-12-12, LOG_impl I-35 — 검증 세션 의견 6) 검출 단언: 생성기가 엔진에 넘기는 케이스 키에 진입 시점에 없는 이름(callee 지역
    반복 자리표시자 `vars.i`)이 남지 않고, 엔진이 모든 케이스 입력을 받는다. d2-a.14 첫 생성에서 Pool 두 케이스가 이 꼴로 engine_error 였다
    (struct 멤버 칸이 loopIndex 를 물려받지 못함). 폴백이 아니라 검출이다 — 생성기 동작은 바꾸지 않는다."""
    print("[반복 자리표시자 키 — 케이스 키에 callee 지역 이름 없음·엔진이 입력을 받는다]")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(POOL_SRC), contract="P", func="poolCfg")
        s.set_target_param_types([])
        st = s.structure(contract="P", func="poolCfg")
    finfo = {"params": [], "contract": "P", "name": "poolCfg", "sig": "poolCfg()"}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "P")}
    cases, _st = G.build_cases(finfo, st.debug_slots, kw, walk_of(POOL_SRC, "P", "poolCfg"), irel=False)
    bad = sorted({k for _k, b, _v in cases for k in b["iqdebug"] if "vars." in k})
    check("케이스 키에 반복 자리표시자(vars.*)가 남지 않는다", not bad, bad)
    uf = cases[0][1].get("unfilled") or []
    um = sorted((u["slot"].replace(".cfg.data", ".*"), u["reason"]) for u in uf if u["slot"].endswith(".cfg.data"))
    ur = sorted((u["slot"].replace(".rate", ".*"), u["reason"]) for u in uf if u["slot"].endswith(".rate"))
    check("struct 멤버 통째로 넘긴 칸(.cfg.data)이 형제 칸(.rate)과 같은 반복 키 처리(빈칸 행·사유가 같다)", um and um == ur, (um, ur))
    for k, b, _v in cases:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(b["iqdebug"], contract="P", func="poolCfg")
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        except Exception as e:                  # noqa: BLE001 — 엔진이 입력을 거부(UnresolvedName 등)하면 실패로 센다
            errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
        check("%s: 엔진이 입력을 받는다(오류 없음)" % k, not errs, errs)


DIST_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function balanceOf(address a) external view returns (uint256);
}
contract D {
    address[] arr;
    mapping(uint256 => address) list;
    mapping(address => uint256) bal;
    uint256 cnt;
    address ta;
    address tb;
    uint256 z;
    function pick(uint256 i) public {
        z = bal[arr[i]];
    }
    function loopSum() public {
        for (uint256 i = 0; i < cnt; i++) {
            z += bal[list[i]];
        }
    }
    function ext(address u) public view returns (uint256) {
        return IT(ta).balanceOf(u) + IT(tb).balanceOf(u);
    }
}
library EM {
    struct MapEntry {
        bytes32 _key;
        bytes32 _value;
    }
    struct Map {
        MapEntry[] _entries;
        mapping(bytes32 => uint256) _indexes;
    }
    function _get(Map storage map, bytes32 key) internal view returns (bytes32) {
        uint256 keyIndex = map._indexes[key];
        require(keyIndex != 0, "x");
        return map._entries[keyIndex - 1]._value;
    }
}
"""


def _cases_of(src, contract, fn, params):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(src), contract=contract, func=fn)
        s.set_target_param_types([p["type"] for p in params])
        st = s.structure(contract=contract, func=fn)
    finfo = {"params": params, "contract": contract, "name": fn, "sig": fn}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, contract)}
    cases, _st = G.build_cases(finfo, st.debug_slots, kw, walk_of(src, contract, fn), irel=False)
    return s, cases


def distinct_key_part():
    """(2026-12-12 사용자 승인, LOG_impl I-39) 같은 칸 겹침(same_cell)의 생성기 원인 — 구체 키마다 다른 주소(배열 펼침·반복 펼침),
    이미 채운 구체 키 경로 수용, 외부 반환은 수신자 주소가 같을 때만 같은 칸, 같은 구체 키는 값 하나(baseline·IQDebug 같은 값)."""
    print("[같은 칸 겹침 원인 — 구체 키마다 다른 주소·키 경로 수용·외부 반환 수신자·같은 키 값 하나]")
    s, cases = _cases_of(DIST_SRC, "D", "pick", [{"name": "i", "type": "uint256"}])
    iq = cases[0][1]["iqdebug"]
    ids = [iq[k]["id"] for k in sorted(iq) if k.startswith("arr[")]
    check("pick: 배열 펼침 arr[0..] 의 주소가 서로 다르다(틀 단위 별칭 아님)", len(ids) >= 2 and len(set(ids)) == len(ids), iq)
    check("pick: same_cell 없음", not cases[0][1].get("same_cell"), cases[0][1].get("same_cell"))
    s, cases = _cases_of(DIST_SRC, "D", "loopSum", [])
    b = cases[0][1]
    ids = [b["iqdebug"][k]["id"] for k in sorted(b["iqdebug"]) if k.startswith("list[")]
    check("loopSum: 반복 펼침 list[0..] 의 주소가 서로 다르다", len(ids) >= 2 and len(set(ids)) == len(ids), b["iqdebug"])
    nk = [u for u in b.get("unfilled") or [] if u["reason"].startswith("반복 키의 index 가 이 케이스의 칸이 아니다")]
    check("loopSum: 이미 채운 구체 키(list[0]) 경로를 받는다 — loop_key_not_case_slot 없음, bal[list[k]] 칸 채움",
          not nk and any(k.startswith("bal[") for k in b["iqdebug"]), (nk, sorted(b["iqdebug"])))
    check("loopSum: same_cell 없음", not b.get("same_cell"), b.get("same_cell"))
    for k, bb, _v in cases:
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(bb["iqdebug"], contract="D", func="loopSum")
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        except Exception as e:                  # noqa: BLE001
            errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
        check("loopSum %s: 엔진이 입력을 받는다(오류 없음)" % k, not errs, errs)
    s, cases = _cases_of(DIST_SRC, "D", "ext", [{"name": "u", "type": "address"}])
    iq = cases[0][1]["iqdebug"]
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 외부 반환 키는 인자를 시작 식으로 적는다 — 옛 키 IT(ta).balanceOf()
    # (gen24 B-2026-12-15-475) v24 기대값 — 키 글은 받는 쪽 형변환을 지운 주소의 시작 식이고 interface 이름을 넣지 않는다:
    #   IRETURN_WHOLE_DESIGN 2.4 첫 꼭지("받는 쪽은 형변환을 지운 주소의 시작 식이고, interface 이름은 글에 넣지 않는다"),
    #   IRETURN_NAME_DEFECT 2 판 §4-1(s = 값을 바꾸지 않는 형변환을 모두 지운 시작 식)·§4 키 글("interface 이름을 넣지 않는다"), DECISIONS 73 (1)(이름 = 호출 대상과 인자를 slot 식으로).
    #   ta·tb 는 address 라 IT(ta)·IT(tb) 는 주소 꼴 형변환 → ta.balanceOf(u)·tb.balanceOf(u). 받는 쪽이 다르면 다른 칸(73 (1))이라 값이 다르고 겹침이 없다(옛 뜻 그대로)
    check("ext: 수신자가 다른 외부 반환(IT(ta)·IT(tb) balanceOf(u))은 다른 칸 ta.balanceOf(u)·tb.balanceOf(u) — 값이 다르고 same_cell 없음",
          iq.get("ta.balanceOf(u)") is not None and iq.get("tb.balanceOf(u)") is not None
          and not any(k.startswith("IT(") for k in iq)
          and iq["ta.balanceOf(u)"] != iq["tb.balanceOf(u)"] and not cases[0][1].get("same_cell"), (iq, cases[0][1].get("same_cell")))
    s, cases = _cases_of(DIST_SRC, "EM", "_get", [{"name": "map", "type": "struct EM.Map"}, {"name": "key", "type": "bytes32"}])
    b = cases[0][1]
    fields = {f["path"]: f.get("value") for p in b["params"] for f in p.get("fields") or []}
    vk = sorted(k for k in b["iqdebug"] if k.endswith("._value"))
    check("EM._get: 같은 구체 키를 두 번 놓지 않는다 — 자기 자신과의 same_cell 없음", not b.get("same_cell"), b.get("same_cell"))
    check("EM._get: baseline 값(params.fields)과 IQDebug 입력 값이 같다(a14 는 0x12 대 0x18 로 달랐다)",
          vk and all(fields.get(k) == b["iqdebug"][k]["hex"] for k in vk), [(k, fields.get(k), b["iqdebug"][k]) for k in vk])


EXT_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IO {
    function price(address a) external view returns (uint256);
    function latest() external view returns (uint256);
}
contract K {
    uint256 public s;
    function get() external view returns (uint256) {
        return s;
    }
}
contract E {
    struct Cache {
        address tok;
        uint256 x;
    }
    IO constant CO = IO(0x0000000000000000000000000000000000001234);
    IO oracle;
    K k;
    address[] assets;
    uint256 z;
    address tokAddr;
    IO[] toks;
    function _cacheOf() internal view returns (Cache memory) {
        Cache memory c;
        c.tok = tokAddr;
        return c;
    }
    function cacheAlias() public {
        Cache memory c = _cacheOf();
        z = IO(c.tok).latest();
    }
    struct S2 {
        address tok;
    }
    mapping(uint256 => S2) sm;
    function _cacheFrom(S2 storage r) internal view returns (Cache memory) {
        Cache memory c;
        c.tok = r.tok;
        return c;
    }
    function _viaPtr(uint256 key) internal view returns (uint256) {
        S2 storage r = sm[key];
        Cache memory c = _cacheFrom(r);
        return IO(c.tok).latest();
    }
    function ptrAlias(uint256 key) public {
        z = _viaPtr(key);
    }
    function constRecv() public {
        z = CO.latest();
    }
    function recvLoop() public {
        for (uint256 i = 0; i < toks.length; i++) {
            IO t = toks[i];
            z += t.latest();
        }
    }
    function loopVary() public {
        for (uint256 i = 0; i < assets.length; i++) {
            z += oracle.price(assets[i]);
        }
    }
    function loopSame() public {
        for (uint256 i = 0; i < assets.length; i++) {
            z += oracle.latest();
        }
    }
    function twoArgs(address a, address b) public {
        z = oracle.price(a) + oracle.price(b);
    }
    function sameArgs(address a) public {
        z = oracle.price(a) + oracle.price(a);
    }
    function viaContract() public {
        z = k.get();
    }
    function viaGetter() public {
        z = k.s();
    }
    function crossArgs(address a, address b) public {
        z = oracle.price(a) + IO(address(oracle)).price(b);
    }
    function crossSame(address a) public {
        z = oracle.price(a) + IO(address(oracle)).price(a);
    }
}
"""


def ext_call_part():
    """(2026-12-12 사용자 결정, DECISIONS 27-34·27-35 — LOG_impl I-48) 외부 반환값: 인자가 달라질 수 있는 IReturn 칸은 비운다(⊤,
    ireturn_varying_args), 인자가 같은 호출만 덮는 칸은 값 하나, 컨트랙트 타입 수신자 호출은 칸 없이 빈칸 행(contract_receiver_return, partial)."""
    print("[외부 반환값 — 인자가 달라지는 IReturn 칸 비우기·컨트랙트 타입 수신자 빈칸 행]")

    def run(fn, params):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(EXT_SRC), contract="E", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="E", func=fn)
        w = walk_of(EXT_SRC, "E", fn)
        finfo = {"params": params, "contract": "E", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "E"),
              "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
              "recv_resolved": w.recv_resolved()}
        cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
        b = cases[0][1]
        codes = {u["slot"]: MC.classify_unfilled(u["reason"])[0] for u in b.get("unfilled") or []}
        errs = []
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(b["iqdebug"], contract="E", func=fn)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        except Exception as e:                  # noqa: BLE001
            errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
        return sorted(x.key for x in st.debug_slots), b, codes, errs

    sl, b, codes, errs = run("loopVary", [])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층·3 절 3: 반복마다 바뀌는 인자는 시작 식 하나가 아니다 — 엔진이 이름 없는 칸 oracle.price(<?>), 생성기 사유 ireturn_unnamed
    #   (옛 기대: 칸 oracle.price() 의 사유 ireturn_varying_args — 27-35). 비우는 뜻은 같다
    # (gen24 B-2026-12-15-475) v24 기대값 — 이름을 slot 식으로 적지 못하는 자리는 소스 자리마다 slot 하나, 이름 `<소스 호출 글>#<번호>`:
    #   DECISIONS 73 (1)·73 (7)(65 "이름 없는 지점에 slot 없음" 을 바꿈), IRETURN_WHOLE_DESIGN 2.3-1(이름 없는 지점은 소스 자리 하나마다 slot 하나)·
    #   2.3-2(반복 안의 자리는 모든 바퀴에 같은 값을 가정)·2.4(`<호출식의 정규 렌더>#<k>`, 같은 글의 자리가 하나면 #1).
    #   그래서 칸은 oracle.price(assets[i])#1 하나이고 생성기가 값을 채운다(빈칸 사유 없음). 옛 `<?>` 틀 글·ireturn_unnamed 는 없다
    check("loopVary: 반복마다 바뀌는 인자(assets[i])의 IReturn 칸은 자리 이름 oracle.price(assets[i])#1 하나 — 채운다(빈칸 사유 없음)",
          [k for k in sl if k.startswith("oracle.price(")] == ["oracle.price(assets[i])#1"] and not any("<?>" in k for k in sl)
          and "oracle.price(assets[i])#1" in b["iqdebug"] and "oracle.price(assets[i])#1" not in codes,
          (sl, codes, sorted(b["iqdebug"])))
    check("loopVary: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs = run("loopSame", [])
    check("loopSame: 반복 안이어도 인자가 없으면 값 하나(oracle.latest() 채움)",
          "oracle.latest()" in b["iqdebug"] and "oracle.latest()" not in codes, (sl, codes, sorted(b["iqdebug"])))
    sl, b, codes, errs = run("twoArgs", [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층(27-1·27-35 를 바꿈): 인자가 다르면 칸이 둘(oracle.price(a)·oracle.price(b))이고 둘 다 채운다. 하네스는
    #   (주소, calldata) 로 고르므로 a·b 의 값이 달라야 길이 갈린다(옛 기대: 칸 oracle.price() 하나를 비움 — ireturn_varying_args)
    # (gen24 B-2026-12-15-475) v24 기대값 — 인자가 다르면 다른 slot(DECISIONS 73 (1)), 조회의 호출 대상·인자 식 안의 읽기는 입력으로 세지 않는다(73 (2),
    #   55 의 받는 쪽·인자가 slot 이 되는 부분을 바꾼 73 (7), IRETURN_WHOLE_DESIGN 2.1 "받는 쪽 식과 인자 식의 부분식 가운데 **효과가 없는 부분식**은 이름(값 글)만 셈한다. 읽기로는 기록하지 않는다." — a·b 는 효과 없는 부분식·
    #   2.4 "이 글 안의 msg.sender·q 는 이제 slot 이 아니다"). 그래서 칸은 정확히 oracle.price(a)·oracle.price(b) 둘이고 a·b 는 칸이 아니다(iqdebug 에 없음).
    #   a·b 값은 실행 환경 행 — params 의 env "arg"(make_cases v24 (3), iqdebug 에는 넣지 않음) — 에 있고, 하네스가 (주소, calldata) 로 고르므로 서로 달라야 한다
    pv = {p["name"]: p for p in b.get("params") or []}
    check("twoArgs: 인자가 다른 두 자리는 칸 둘(oracle.price(a)·oracle.price(b))뿐 — 둘 다 채우고, a·b 는 칸이 아니며 env arg 행 값이 다르다",
          sl == ["oracle.price(a)", "oracle.price(b)"]
          and all(k in b["iqdebug"] and k not in codes for k in ("oracle.price(a)", "oracle.price(b)"))
          and "a" not in b["iqdebug"] and "b" not in b["iqdebug"]
          and all(pv.get(n, {}).get("env") == "arg" and pv[n].get("value") is not None for n in ("a", "b"))
          and pv["a"]["value"] != pv["b"]["value"],
          (sl, codes, sorted(b["iqdebug"]), {n: pv.get(n) for n in ("a", "b")}))
    sl, b, codes, errs = run("sameArgs", [{"name": "a", "type": "address"}])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 같은 인자의 두 자리는 칸 하나 oracle.price(a)(자리 2) — 옛 키 oracle.price()
    ex_ = {e["slot"]: e for e in b.get("externals") or []}
    # (gen24 B-2026-12-15-483) v24 행 꼴 — sites 는 수가 아니라 자리 목록: CASE_SCHEMA 13 행 "`sites` = 엔진 자리 표(`EngineSession.ireturn_sites`)의 그 키 행마다
    #   찾은 AST 호출 마디의 src 를 (file, src)로 묶은 것 — 서로 다른 호출식 수와 같다", IRETURN_WHOLE_HARNESS.md 104 행 `"sites": [{"file": <norm_sources 안 상대 경로>, "src": "<시작>:<길이>", "line": <줄, 화면 정보>}, ...]`.
    #   그래서 자리 2 = len(sites) == 2(탐침 B-482: 2)
    check("sameArgs: 같은 인자로 두 번 부르면 칸 하나 oracle.price(a)(자리 목록 2), 값 하나(채움)",
          "oracle.price(a)" in b["iqdebug"] and "oracle.price(a)" not in codes and len((ex_.get("oracle.price(a)") or {}).get("sites") or []) == 2,
          (sl, codes, sorted(b["iqdebug"])))
    sl, b, codes, errs = run("viaContract", [])
    check("viaContract: 컨트랙트 타입 수신자 k.get() — IReturn 칸 없음, 빈칸 행 contract_receiver_return(케이스 partial)",
          not any(k.startswith("k.get") for k in sl) and codes.get("k.get()") == "contract_receiver_return" and b.get("unfilled"),
          (sl, codes))
    check("viaContract: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs = run("viaGetter", [])
    check("viaGetter: 컨트랙트 타입 수신자의 public 상태변수 getter k.s() 도 빈칸 행 contract_receiver_return(VERIFY_I-48 (나))",
          codes.get("k.s()") == "contract_receiver_return" and b.get("unfilled"), (sl, codes))
    sl, b, codes, errs = run("cacheAlias", [])
    # ((라) 2026-12-24 — LOG_impl I-218 이어서 114) 칸 도출이 내부 함수가 돌려준 memory(_cacheOf 의 새 객체 c.tok = tokAddr)를 따라가 칸 이름이
    #   시작 식 IO(tokAddr).latest() 다(앞 판: 이름 없는 <?>.latest() — v23 사본 회귀의 FAILED 2). 옛 기대 칸 글은 IO(c.tok).latest()
    # (gen24 B-2026-12-15-483) v24 키 — IRETURN_WHOLE_DESIGN 2.4 "**풀 수 있으면 slot 식으로 푼 글을 쓴다**(확정). 다만 받는 쪽은 형변환을 지운 주소의 시작 식이고,
    #   interface 이름은 글에 넣지 않는다(`IRETURN_NAME_DEFECT.md` 4 절)." · IRETURN_NAME_DEFECT 2 판 §4-1 "**s**: 받는 쪽 식의 값에서 값을 바꾸지 않는 형변환을 모두 지운
    #   시작 식 글이다." → IO(tokAddr).latest() 가 tokAddr.latest(). 수신자 주소 뜻(27-37 (2))은 그대로 — 탐침 B-482: a1 = 65537 = tokAddr 칸 id
    ext = {e["slot"]: (e.get("call") or {}) for e in b.get("externals") or []}
    ra = (ext.get("tokAddr.latest()") or {}).get("receiver_address")
    check("cacheAlias: memory struct 필드 복사(c.tok = tokAddr)를 따라 수신자 주소를 푼다 — receiver_address = tokAddr 의 별칭(27-37 (2))",
          ra is not None and b["addresses"][ra]["id"] == b["iqdebug"]["tokAddr"]["id"], (sl, ext, b["iqdebug"].get("tokAddr")))
    check("cacheAlias: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs = run("ptrAlias", [{"name": "key", "type": "uint256"}])
    # ((라)) 같은 까닭으로 칸 이름 = IO(sm[key].tok).latest()(callee 의 storage 포인터 파라미터 r 을 지나 부르는 쪽 key 로)
    # (gen24 B-2026-12-15-483) 같은 까닭(설계 2.4·NAME_DEFECT §4-1, 위 cacheAlias)으로 키 sm[key].tok.latest(). 탐침 B-482: a1 = 65537 = sm[key].tok 칸 id
    ext = {e["slot"]: (e.get("call") or {}) for e in b.get("externals") or []}
    ra = (ext.get("sm[key].tok.latest()") or {}).get("receiver_address")
    tk = b["iqdebug"].get("sm[key].tok")
    check("ptrAlias: callee 지역 storage 포인터(r = sm[k])를 지나 memory 복사된 수신자도 푼다 — receiver_address = sm[key].tok 의 별칭(27-37 (2))",
          ra is not None and tk is not None and b["addresses"][ra]["id"] == tk["id"], (sl, ext, tk))
    sl, b, codes, errs = run("constRecv", [])
    ext = {e["slot"]: (e.get("call") or {}) for e in b.get("externals") or []}
    ra = (ext.get("CO.latest()") or {}).get("receiver_address")
    check("constRecv: 상수 주소 수신자(IO constant CO = IO(0x…1234))는 리터럴 별칭으로 receiver_address(27-37 (2))",
          ra is not None and int(b["addresses"][ra]["hex"], 16) == 0x1234, (sl, ext))
    sl, b, codes, errs = run("recvLoop", [])
    tk = [k for k in sl if ".latest()" in k]
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층·3 절 3: 반복마다 바뀌는 수신자는 이름 없는 칸 <?>.latest() — 사유 ireturn_unnamed(옛 ireturn_varying_args, 27-37 (1))
    # (gen24 B-2026-12-15-483) v24 기대값 — DECISIONS 73 "이름을 slot 식으로 적지 못하면 소스 자리마다 slot 하나이고 이름은 `<소스 호출 글>#<번호>` 다."·73 (7)
    #   "65(이름 없는 지점에 slot 없음)를 바꾼다", IRETURN_WHOLE_DESIGN 2.3-2 "반복 안의 자리는 모든 바퀴에 같은 값을 가정한다.", 2.4 "같은 글의 자리가 하나면 `#1` 을
    #   그대로 붙인다." → 칸 t.latest()#1 하나, 생성기가 채움(빈칸 사유 없음). 자리 번호 행이라 수신자 주소는 없다 — IRETURN_WHOLE_HARNESS.md 106 행
    #   `"receiver"·"receiver_address"·"args"[{text, type, value, expr}]   ← 이름 있는 행만`, 42 행 "그 자리를 가진 행이 하나면 그 행이다. 반복 안의 자리, 자리 번호 이름의
    #   자리, 이름이 하나뿐인 자리가 여기에 든다."
    ex_ = {e["slot"]: e for e in b.get("externals") or []}
    check("recvLoop: 반복마다 바뀌는 수신자(t = toks[i])의 IReturn 칸은 자리 이름 t.latest()#1 하나 — 채운다, 수신자 주소 없음",
          tk == ["t.latest()#1"] and "t.latest()#1" in b["iqdebug"] and "t.latest()#1" not in codes
          and (ex_.get("t.latest()#1") or {}).get("site_named") is True
          and "receiver_address" not in ((ex_.get("t.latest()#1") or {}).get("call") or {}), (sl, codes, ex_.get("t.latest()#1")))
    check("recvLoop: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs = run("crossArgs", [{"name": "a", "type": "address"}, {"name": "b", "type": "address"}])
    print("    crossArgs 칸:", sl, "빈칸:", codes, "same_cell:", b.get("same_cell"))
    irs = [k for k in sl if ".price(" in k]
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층 + 설계 13 절(값을 바꾸지 않는 캐스트 IO(address(oracle)) → oracle): 원문이 다른 두 자리도 같은 받는 쪽이고 인자가
    #   다르면 칸 둘(oracle.price(a)·oracle.price(b)) — 둘 다 채운다(옛 기대: 둘 다 비움, 27-35)
    check("crossArgs: 원문이 다른 두 자리(oracle.price(a)·IO(address(oracle)).price(b))는 칸 둘 oracle.price(a)·oracle.price(b) — 둘 다 채움, same_cell 없음",
          sorted(irs) == ["oracle.price(a)", "oracle.price(b)"] and all(k in b["iqdebug"] and k not in codes for k in irs)
          and not b.get("same_cell"), (sl, codes, b.get("same_cell")))
    check("crossArgs: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs = run("crossSame", [{"name": "a", "type": "address"}])
    irs = [k for k in sl if ".price(" in k]
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층 + 설계 13 절: 같은 받는 쪽·같은 인자의 두 자리는 칸 하나 oracle.price(a)(자리 2) — 채움, same_cell 없음
    #   (옛 기대: 원문마다 칸 둘을 same_cell 한 행으로 묶음)
    ex_ = {e["slot"]: e for e in b.get("externals") or []}
    # (gen24 B-2026-12-15-483) sites 는 자리 목록(CASE_SCHEMA 13 행 — 위 sameArgs 와 같은 인용) → len(sites) == 2(탐침 B-482: 2)
    check("crossSame: 같은 인자면 칸 하나 oracle.price(a)(자리 목록 2) — 값 하나, same_cell 없음",
          irs == ["oracle.price(a)"] and "oracle.price(a)" in b["iqdebug"] and len((ex_.get("oracle.price(a)") or {}).get("sites") or []) == 2
          and not b.get("same_cell"), (sl, codes, b.get("same_cell")))


NEWV_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract Kid {
    constructor() payable {}
}
contract NK {
    function mk(uint256 v) public {
        new Kid{value: v}();
    }
    function mkSalt(uint256 v, bytes32 s) public {
        new Kid{salt: s, value: v}();
    }
    function mkZero() public {
        new Kid{value: 0}();
    }
    function _mk(uint256 v) internal {
        new Kid{value: v}();
    }
    function mkZeroVia() public {
        _mk(0);
    }
    function mkVia(uint256 a) public {
        _mk(a);
    }
    function mkSaltOnly(bytes32 s) public {
        new Kid{salt: s}();
    }
}
"""

IMM_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract IM {
    uint256 public immutable fixedRate = 7 * 3;
    address private immutable selfAddr = address(this);
    address public immutable owner_;
    uint256 public immutable a1;
    uint256 public immutable b1;
    uint256 z;
    constructor(address o) {
        owner_ = o;
        (a1, b1) = (1, 2);
    }
    function useSelf() public {
        require(address(this) != selfAddr);
        z = 1;
    }
    function useRate(uint256 x) public {
        z = x * fixedRate;
    }
}
"""


def immutable_part():
    """(2026-12-13, LOG_impl I-75 — 기준 실행이 생성자를 건너뛴다) 값이 소스로 정해지는 immutable: 상수식 → const_expr(엔진 constant, 입력 칸 아님),
    `address(this)` → self(엔진 입력 칸 — 값 self), 생성자 대입(단일·튜플)은 들지 않는다. 케이스 `immutable_fixed`·self 칸 값."""
    import base_point as BPm
    print("[값이 소스로 정해지는 immutable — I-75]")
    w = walk_of(IMM_SRC, "IM", "useSelf")
    fx = {x["name"]: x for x in AC.fixed_immutables(w.ast, w.tc)}
    check("상수식 immutable fixedRate = 21 (const_expr)", fx.get("fixedRate", {}).get("init") == "const_expr" and fx["fixedRate"]["value"] == 21, fx.get("fixedRate"))
    check("address(this) immutable selfAddr → self", fx.get("selfAddr", {}).get("init") == "self" and fx["selfAddr"]["value"] == "self", fx.get("selfAddr"))
    check("생성자 대입(단일·튜플) immutable 은 들지 않는다", not ({"owner_", "a1", "b1"} & set(fx)), sorted(fx))

    def run(fn, params):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(IMM_SRC), contract="IM", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="IM", func=fn)
        wf = walk_of(IMM_SRC, "IM", fn)
        fxl = AC.fixed_immutables(wf.ast, wf.tc)
        finfo = {"params": params, "contract": "IM", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": AC.contract_constants(wf.ast, wf.tc), "index_kind": s._index_kind_of,
              "ireturn_varying": wf.varying_iface_keys(), "contract_calls": wf.contract_calls, "iface_args": wf.iface_args(),
              "recv_resolved": wf.recv_resolved(), "env_reads": wf.env_reads, "value_transfers": wf.value_transfers,
              "write_paths": (wf.pure_write_paths, wf.read_paths), "key_resolved": wf.key_resolved,
              "self_immutables": {x["name"] for x in fxl if x["init"] == "self"}}
        body, _inv = BPm.build_case(finfo, st.debug_slots, kw, wf)
        return [x.key for x in st.debug_slots], body
    keys, body = run("useSelf", [])
    check("useSelf: selfAddr 는 엔진 입력 칸(상수식 아님)", "selfAddr" in keys, keys)
    st = {r.get("path"): r for r in body.get("state") or []}
    check("useSelf: selfAddr 칸 값 = self(배포 주소), IQDebug id 1", st.get("selfAddr", {}).get("value") == "self"
          and body["iqdebug"].get("selfAddr", {}).get("id") == 1, (st.get("selfAddr"), body["iqdebug"].get("selfAddr")))
    keys, body = run("useRate", [{"name": "x", "type": "uint256"}])
    check("useRate: 상수식 immutable fixedRate 는 엔진 입력 칸이 아니다(constant)", "fixedRate" not in keys, keys)


SEED_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract SD {
    mapping(uint256 => uint256) ma;
    mapping(uint256 => uint256) mb;
    mapping(uint256 => uint256) mc;
    mapping(address => mapping(uint256 => uint256)) md;
    uint256[] arr;
    uint256 z;
    function f(uint256 i, uint256 j, uint256 k, uint256 q, address who) public {
        require(ma[i] > 3);
        z = mb[j] + mc[k] + arr[q] + md[who][i];
    }
}
"""
SEED_PARAMS = [{"name": n, "type": t} for n, t in (("i", "uint256"), ("j", "uint256"), ("k", "uint256"), ("q", "uint256"), ("who", "address"))]


def seed_child():
    """(I-71) 해시 시드 하나로 B0 케이스 몸통 + rule_a(gen_cases._rule_a)를 만들어 JSON 바이트로 찍는다."""
    import base_point as BPm
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SEED_SRC), contract="SD", func="f")
        s.set_target_param_types([p["type"] for p in SEED_PARAMS])
        st = s.structure(contract="SD", func="f")
        ia = s.index_vars_info()
    w = walk_of(SEED_SRC, "SD", "f")
    finfo = {"params": SEED_PARAMS, "contract": "SD", "name": "f", "sig": "f"}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "SD"), "index_kind": s._index_kind_of,
          "rule_a_unknown": ia["unknown"], "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls,
          "iface_args": w.iface_args(), "recv_resolved": w.recv_resolved(), "env_reads": w.env_reads,
          "value_transfers": w.value_transfers, "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
    body, _inv = BPm.build_case(finfo, st.debug_slots, kw, w)
    body["rule_a"] = G._rule_a(ia)
    sys.stdout.write(json.dumps({"engine_vars": list(ia["vars"]), "body": body}, ensure_ascii=False, indent=1))


UNIMPL_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
abstract contract AU {
    uint256 resU;
    function _cash() internal view virtual returns (uint256);
    function _hook(uint256 a) internal virtual;
    function useCash(uint256 a) external {
        require(a <= _cash(), "cash");
        resU = a;
    }
    function useHook(uint256 a) external {
        _hook(a);
        resU = a;
    }
    function useThis(uint256 a) external {
        resU = this.extCash() + a;
    }
    function extCash() external view virtual returns (uint256);
    function pubCash() public view returns (uint256) {
        return _cash() + 1;
    }
    function viaThisImpl(uint256 a) external {
        resU = this.pubCash() + a;
    }
    function plain(uint256 a) external {
        resU = a;
    }
}
"""


def unimpl_part():
    """(2026-12-13, LOG_impl I-106 — 판정 결함 수정) 구현 없는 internal 호출(abstract 미구현 virtual)·this 로 부른 미구현 함수는 엔진 미구현 요약
    (D2-37, 반환 ⊤·상태 ⊤)이라 입력 칸이 없다 — 빈칸 사유 unimplemented_call(by tool)로 남아 full 로 판정되지 않는다."""
    import base_point as BPm
    print("[미구현 internal 호출 = 빈칸 사유 — I-106]")

    def run(fn, params):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(UNIMPL_SRC), contract="AU", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="AU", func=fn)
        wf = walk_of(UNIMPL_SRC, "AU", fn)
        finfo = {"params": params, "contract": "AU", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": AC.contract_constants(wf.ast, wf.tc), "index_kind": s._index_kind_of,
              "ireturn_varying": wf.varying_iface_keys(), "contract_calls": wf.contract_calls, "iface_args": wf.iface_args(),
              "recv_resolved": wf.recv_resolved(), "env_reads": wf.env_reads, "value_transfers": wf.value_transfers,
              "write_paths": (wf.pure_write_paths, wf.read_paths), "key_resolved": wf.key_resolved}
        body, _inv = BPm.build_case(finfo, st.debug_slots, kw, wf)
        MC.annotate_unfilled(body)
        return body
    for fn, name in (("useCash", "_cash()"), ("useHook", "_hook()"), ("useThis", "this.extCash()")):
        body = run(fn, [{"name": "a", "type": "uint256"}])
        rows = [u for u in body["unfilled"] if u.get("code") == "unimplemented_call"]
        check("%s: 미구현 %s → 빈칸 사유 unimplemented_call(by tool), 쓰기 전용 아님" % (fn, name),
              [u["slot"] for u in rows] == [name] and rows[0]["by"] == "tool" and not rows[0].get("write_only"), body["unfilled"])
    # (2026-12-14, LOG_impl I-115 (바), VERIFY t1b Rewards.getTotalSupplyReward) 구현 있는 this.f() 안의 미구현 호출도 빈칸 — 예전엔 본문을 걷지 않아 full
    body = run("viaThisImpl", [{"name": "a", "type": "uint256"}])
    rows = [u for u in body["unfilled"] if u.get("code") == "unimplemented_call"]
    check("viaThisImpl: this.pubCash() 안의 미구현 _cash() → 빈칸 사유 unimplemented_call", [u["slot"] for u in rows] == ["_cash()"], body["unfilled"])
    body = run("plain", [{"name": "a", "type": "uint256"}])
    check("plain: 미구현 호출이 없으면 그 사유가 없다", not [u for u in body["unfilled"] if u.get("code") == "unimplemented_call"],
          body["unfilled"])


CD_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract CD {
    uint256 resC;
    function _offs(uint256 a) internal {
        uint256 v;
        assembly {
            v := calldataload(0x04)
        }
        require(v == 0x20, "offs");
        resC = a;
    }
    function extOffs(uint256 a) external {
        uint256 v;
        assembly {
            v := calldataload(0x04)
        }
        require(v == 0x20, "offs");
        resC = a;
    }
    function _size() internal view returns (uint256 n) {
        assembly {
            n := calldatasize()
        }
    }
    function _viaHelper(uint256 a) private {
        resC = _size() + a;
    }
    function _sigOf(uint256 a) internal {
        require(msg.sig != bytes4(0), "sig");
        resC = a;
    }
    function _viaThis(uint256 a) internal {
        this.extOffs(a);
        resC = a;
    }
    function pubCallsInternal(uint256 a) public {
        _offs(a);
    }
}
"""


def calldata_part():
    """(2026-12-14 사용자 결정 "제안한대로 해줘", DECISIONS 27-62 — LOG_impl I-120, d2-b.14) internal·private 대상이 같은 실행 맥락(본문·내부 호출)에서
    Yul calldataload·calldatasize 나 msg.sig 를 읽으면 빈칸 사유 calldata_read(by tool, 케이스 partial). 하네스가 감싸개로 불러 calldata 가 원래 입구와
    다르기 때문 — external·public 대상과 this.f() 본문 안은 빈칸이 아니다."""
    import base_point as BPm
    print("[internal 대상의 calldata 직접 읽기 = 빈칸 사유 — I-120]")

    def run(fn):
        params = [{"name": "a", "type": "uint256"}]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(CD_SRC), contract="CD", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="CD", func=fn)
        wf = walk_of(CD_SRC, "CD", fn)
        finfo = {"params": params, "contract": "CD", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": AC.contract_constants(wf.ast, wf.tc), "index_kind": s._index_kind_of,
              "ireturn_varying": wf.varying_iface_keys(), "contract_calls": wf.contract_calls, "iface_args": wf.iface_args(),
              "recv_resolved": wf.recv_resolved(), "env_reads": wf.env_reads, "value_transfers": wf.value_transfers,
              "write_paths": (wf.pure_write_paths, wf.read_paths), "key_resolved": wf.key_resolved}
        body, _inv = BPm.build_case(finfo, st.debug_slots, kw, wf)
        MC.annotate_unfilled(body)
        return body

    def cd_rows(body):
        return [u for u in body["unfilled"] if u.get("code") == "calldata_read"]
    for fn, want, why in (("_offs", ["calldataload() in _offs"], "internal 대상 본문의 Yul calldataload"),
                          ("_viaHelper", ["calldatasize() in _size"], "private 대상이 부르는 내부 함수의 Yul calldatasize"),
                          ("_sigOf", ["msg.sig"], "internal 대상의 msg.sig")):
        body = run(fn)
        rows = cd_rows(body)
        counted = [u for u in body["unfilled"] if not u.get("write_only")]
        check("%s: %s → 빈칸 사유 calldata_read(by tool), 쓰기 전용 아님 — 케이스 partial" % (fn, why),
              [u["slot"] for u in rows] == want and all(u["by"] == "tool" and not u.get("write_only") for u in rows) and counted,
              body["unfilled"])
    for fn, why in (("extOffs", "external 대상은 calldata 가 파라미터로 정해진다"),
                    ("pubCallsInternal", "public 대상이 부르는 internal 함수의 calldataload 도 대상의 calldata"),
                    ("_viaThis", "this.f() 본문의 calldata 는 그 호출이 만든 것(다른 실행 맥락)")):
        body = run(fn)
        check("%s: %s — calldata_read 빈칸이 없다" % (fn, why), not cd_rows(body), body["unfilled"])


CS_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract CS {
    mapping(address => bool) bl;
    mapping(uint256 => uint256) proj;
    mapping(uint256 => uint256) endT;
    mapping(uint256 => uint256) idxOf;
    uint256 res;
    modifier onlyNB(address who) {
        require(!isBl(who), "bl");
        _;
    }
    function isBl(address who) public view returns (bool) {
        return bl[who];
    }
    function _msgSender() internal view returns (address) {
        return msg.sender;
    }
    function _burn(address account, uint256 amount) internal onlyNB(account) {
        res = amount;
    }
    function burnFrom(address who, uint256 amount) external onlyNB(_msgSender()) {
        _burn(who, amount);
    }
    function burnSelf(address who, uint256 amount) external {
        _burn(who, amount);
    }
    function _exists(uint256 id) internal view returns (bool) {
        if (proj[id] > 0) {
            return true;
        }
        return false;
    }
    function _closed(uint256 id) internal view returns (bool) {
        if (endT[id] > 5) {
            return false;
        }
        return true;
    }
    function _withLocal(uint256 id) internal view returns (bool) {
        uint256 k = idxOf[id];
        if (k > 3) {
            return true;
        }
        return false;
    }
    function draw(uint256 id) external {
        require(_exists(id), "no");
        res = id;
    }
    function drawClosed(uint256 id) external {
        require(_closed(id), "open");
        res = id;
    }
    function drawRev(uint256 id) external {
        if (!_exists(id)) {
            revert("no");
        }
        res = id;
    }
    function peek(uint256 id) external view returns (bool) {
        return _exists(id);
    }
    function drawLocal(uint256 id) external {
        require(_withLocal(id), "no");
        res = id;
    }
}
"""


def callsite_part():
    """(d2-b.14 — LOG_impl I-120, VERIFY tv2 독립 판정) 생성기 결함 둘.
    (A) 같은 getter 호출 노드를 다른 치환으로 두 번 걸을 때(modifier onlyNB 를 `_msgSender()`·`account` 로) 반환식은 그 자리의 치환으로 푼다
        — 예전엔 노드마다 마지막 치환이 남아 `bl[msg.sender]` 검사가 `bl[who]` 로 바뀌었다(ARTHStablecoin.poolBurnFrom).
    (B) bool 조건 사슬 callee(`if (C) return true; return false;`)를 호출 쪽이 require·if-revert 로 검사하면 C 를 통과 쪽으로 — 예전엔 callee 의
        if 를 조기 return 회피로 보아 C 를 거짓으로 두었다(AniaLottery.lotteryDraw)."""
    import base_point as BPm
    print("[호출 자리 치환·bool 조건 사슬 callee — I-120]")

    def run(fn, params):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(CS_SRC), contract="CS", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="CS", func=fn)
        wf = walk_of(CS_SRC, "CS", fn)
        finfo = {"params": params, "contract": "CS", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": AC.contract_constants(wf.ast, wf.tc), "index_kind": s._index_kind_of,
              "ireturn_varying": wf.varying_iface_keys(), "contract_calls": wf.contract_calls, "iface_args": wf.iface_args(),
              "recv_resolved": wf.recv_resolved(), "env_reads": wf.env_reads, "value_transfers": wf.value_transfers,
              "write_paths": (wf.pure_write_paths, wf.read_paths), "key_resolved": wf.key_resolved}
        body, _inv = BPm.build_case(finfo, st.debug_slots, kw, wf)
        MC.annotate_unfilled(body)
        return body

    def st_of(body):
        return {x["path"]: x.get("value") for x in body.get("state") or []}
    pa = [{"name": "who", "type": "address"}, {"name": "amount", "type": "uint256"}]
    b = run("burnFrom", pa)
    c = b["base_point"]["centers"]
    check("(A) burnFrom: onlyNB(_msgSender()) 의 검사 = bl[msg.sender] 기준점(거짓), onlyNB(account) 의 검사 = bl[who] — 둘 다",
          (c.get("bl[msg.sender]") or {}).get("truth") is False and (c.get("bl[who]") or {}).get("truth") is False, c)
    check("(A) burnFrom: 케이스 bl[sender] = false·bl[a1] = false(둘 다 검사 통과 쪽)",
          st_of(b).get("bl[sender]") is False and st_of(b).get("bl[%s]" % b["params"][0]["value"]) is False, st_of(b))
    b = run("burnSelf", pa)
    c = b["base_point"]["centers"]
    check("(A) burnSelf(음성): 한 번만 부르면 그대로 bl[who] 하나 — bl[msg.sender] 기준점이 없다",
          "bl[who]" in c and "bl[msg.sender]" not in c, c)
    pi = [{"name": "id", "type": "uint256"}]
    for fn, key, why in (("draw", "proj[id]", "require(_exists(id)) → proj[id] > 0 통과 쪽"),
                         ("drawRev", "proj[id]", "if (!_exists(id)) revert → proj[id] > 0 통과 쪽")):
        b = run(fn, pi)
        c = b["base_point"]["centers"].get(key) or {}
        v = st_of(b).get("proj[%s]" % b["params"][0]["value"])
        check("(B) %s: %s (값 %s)" % (fn, why, v), c.get("truth") is True and c.get("op") == ">" and isinstance(v, int) and v > 0,
              (b["base_point"]["centers"], st_of(b)))
        z = b["base_point"].get("z3") or {}
        check("(B) %s: z3 untranslated 에 branchy_call 이 없다" % fn,
              not [u for u in z.get("untranslated") or [] if "branchy_call" in u.get("why", [])], z.get("untranslated"))
    b = run("drawClosed", pi)
    v = st_of(b).get("endT[%s]" % b["params"][0]["value"])
    check("(B) drawClosed: require(_closed(id)) — `if (endT[id] > 5) return false; return true;` → endT[id] <= 5 (값 %s)" % v,
          isinstance(v, int) and v <= 5, (b["base_point"]["centers"], st_of(b)))
    b = run("peek", pi)
    check("(B) peek(음성): 반환값이 검사에 쓰이지 않으면(return _exists(id)) callee 의 if 는 기준점을 정하지 않는다(조기 return 회피 아님)",
          "proj[id]" not in b["base_point"]["centers"] and "id" in b["iqdebug"], b["base_point"]["centers"])   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    b = run("drawLocal", pi)
    c = b["base_point"]["centers"].get("idxOf[id]") or {}
    check("(B) drawLocal(음성): 지역 선언이 낀 callee 는 조건 사슬이 아니다 — 예전처럼 if-return 회피(진리 거짓)",
          c.get("branch") == "return" and c.get("truth") is False, b["base_point"]["centers"])


def seed_part():
    """(I-71, VERIFY_I-2026-12-12-70) 케이스 바이트가 해시 시드와 무관 — 시드 넷(별도 프로세스)으로 같은 바이트, index_vars 는 이름순."""
    import subprocess
    print("[해시 시드와 무관한 케이스 바이트 — I-71]")
    outs = {}
    for seed in ("1", "2", "3", "4242"):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONHASHSEED=seed)
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--seed-child"], capture_output=True, env=env,
                           stdin=subprocess.DEVNULL, timeout=300)
        outs[seed] = p.stdout
        if p.returncode != 0:
            check("seed %s 자식 프로세스 성공" % seed, False, p.stderr.decode("utf-8", "replace")[-400:])
    d = json.loads(outs["1"] or b"{}")
    iv = list(((d.get("body") or {}).get("rule_a") or {}).get("index_vars") or {})
    check("index 변수가 셋 이상(순서가 흔들릴 수 있는 예)", len(iv) >= 3, iv)
    check("케이스 rule_a.index_vars 키 = 이름순", iv == sorted(iv), iv)
    check("엔진 index_vars_info 키도 이름순(engine_api _mark_index_vars)", d.get("engine_vars") == sorted(d.get("engine_vars") or []), d.get("engine_vars"))
    check("시드 1·2·3·4242 의 케이스 바이트가 모두 같다", len(set(outs.values())) == 1 and outs["1"],
          {k: len(v) for k, v in outs.items()})


BP_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IM {
    function mint(address a) external returns (uint256);
}
interface IWT {
    function deposit() external payable;
}
library SafeM {
    function sub(uint256 a, uint256 b) internal pure returns (uint256) {
        assert(b <= a);
        return a - b;
    }
}
struct RDT {
    address tok;
    uint256 idx;
}
interface IPT {
    function rd(address a) external view returns (RDT memory);
}
interface IPV {
    function getPool() external view returns (address);
}
interface ITS {
    function totalSupply() external view returns (uint256);
}
interface INV {
    function go() external returns (bool);
}
contract BP {
    mapping(address => uint256) allowG;
    uint112 resG;
    function castMax(address a, uint256 v) external {
        if (allowG[a] != uint256(int256(-1))) {
            allowG[a] = allowG[a] - v;
        }
    }
    function castNarrow(uint256 b) external {
        require(b <= uint112(int112(-1)), "ovf");
        resG = uint112(b);
    }
    mapping(address => uint256) balL;
    function locConst(address a) external {
        uint256 x = balL[a];
        if (x == 0) {
            return;
        }
        resG = uint112(x);
    }
    function locMsg() external {
        uint256 x = balL[msg.sender];
        require(x > 100, "low");
        resG = 1;
    }
    function locPair(address a, uint256 amt) external {
        uint256 bal = balL[a];
        require(bal >= amt, "bal");
        balL[a] = bal - amt;
    }
    function locReassign(address a) external {
        uint256 x = balL[a];
        x = 5;
        require(x > 3, "x");
        resG = 2;
    }
    function locCompound(address a) external {
        uint256 x = balL[a];
        x += 1;
        require(x > 7, "x");
        resG = 3;
    }
    function locLoop(address a) external {
        uint256 x = balL[a];
        for (uint256 i = 0; i < 3; i++) {
            require(x > 2, "x");
            x--;
        }
        resG = 4;
    }
    function _getB(address a) internal view returns (uint256) {
        return balL[a];
    }
    function _getBr(address a) internal view returns (uint256) {
        if (a == address(0)) {
            return 0;
        }
        return balL[a];
    }
    function locStraight(address a) external {
        uint256 x = _getB(a);
        require(x > 50, "x");
        resG = 5;
    }
    function locBranchy(address a) external {
        uint256 x = _getBr(a);
        require(x > 50, "x");
        resG = 6;
    }
    function tauto(uint8 k) external {
        require(k <= 255);
        resG = k;
    }
    address[] addrA;
    mapping(address => uint256) idxA;
    uint256 posA;
    struct UsrS {
        uint256 at;
    }
    mapping(address => UsrS) usrS;
    function idxMap(address a) external {
        delete addrA[idxA[a]];
    }
    function idxState() external {
        addrA[posA] = msg.sender;
    }
    function idxStruct(address a) external {
        require(addrA[usrS[a].at] != address(0), "z");
        resG = 7;
    }
    function _clm(uint256 m) internal view returns (address) {
        return addrA[m];
    }
    function idxPtr() external {
        UsrS storage u = usrS[msg.sender];
        require(_clm(u.at) != address(0), "z");
        resG = 8;
    }
    function idxCheck(address a) external {
        require(idxA[a] == 2, "two");
        delete addrA[idxA[a]];
    }
    function idxCheckOob(address a) external {
        require(idxA[a] > 5, "big");
        delete addrA[idxA[a]];
    }
    function idxExpr(address a) external {
        delete addrA[idxA[a] - 1];
    }
    uint256 deadlineG;
    function ctxReq(uint256 deadline) external {
        require(deadline >= block.timestamp, "exp");
        resG = 9;
    }
    function ctxState() external {
        if (deadlineG > block.number) {
            return;
        }
        resG = 10;
    }
    function ctxExpr(uint256 d) external {
        require(deadlineG > block.timestamp + d, "x");
        resG = 11;
    }
    enum ModeE {
        A,
        B,
        C
    }
    ModeE modeG;
    mapping(address => uint256) modeOf;
    function enumMap(address a) external {
        modeG = ModeE(modeOf[a]);
    }
    function enumParam(uint256 m) external {
        modeG = ModeE(m);
    }
    function enumCheck(address a) external {
        require(modeOf[a] == 2, "m");
        modeG = ModeE(modeOf[a]);
    }
    function enumCheckOob(address a) external {
        require(modeOf[a] > 4, "m");
        modeG = ModeE(modeOf[a]);
    }
    function enumExpr(uint256 m) external {
        modeG = ModeE(m / 7);
    }
    using SafeM for uint256;
    uint256 claimTimeG;
    uint256 startG;
    mapping(address => uint256) lastG;
    function claimLike() external {
        require(lastG[msg.sender].sub(startG) > claimTimeG, "early");
        resG = 12;
    }
    uint32 maturityG;
    function _blockTs() internal view returns (uint32) {
        return uint32(block.timestamp);
    }
    function tsCast() external {
        require(_blockTs() < maturityG, "matured");
        resG = 13;
    }
    struct OrdP {
        uint256 startTime;
        uint256 endTime;
    }
    function _verifyTime(uint256 startTime, uint256 endTime) internal view {
        if (startTime > block.timestamp || endTime <= block.timestamp) {
            revert("time");
        }
    }
    function verifyT(OrdP memory p) external {
        _verifyTime(p.startTime, p.endTime);
        resG = 14;
    }
    uint256 totalG;
    mapping(address => uint256) stakeG;
    function unstakeLike(address a) external {
        uint256 amt = stakeG[a];
        totalG -= amt;
        stakeG[a] = 0;
    }
    function twoIn(address a, uint256 amt) external {
        require(balL[a] >= amt, "bal");
        balL[a] = balL[a] - amt;
    }
    uint256 wG;
    function tribeLike(uint256 v) external {
        require(v > 100, "a");
        require(v < 50 + wG, "b");
        resG = 15;
    }
    function z3Unsat(uint256 v) external {
        require(v > 100, "a");
        require(v < 50, "b");
        resG = 16;
    }
    function uncheckedSub(uint256 a, uint256 b) external {
        unchecked {
            resG = uint112(a - b);
        }
    }
    bytes32 hG;
    function hashReq(uint256 x) external {
        require(keccak256(abi.encode(x)) == hG, "h");
        resG = 17;
    }
    function _vt(uint256 s, bool rev) internal view returns (bool) {
        if (s > block.timestamp) {
            if (rev) {
                revert("t");
            }
            return false;
        }
        return true;
    }
    function nestedRev(uint256 s) external {
        _vt(s, true);
        resG = 18;
    }
    function plainRet(uint256 s) external {
        if (s > block.timestamp) {
            return;
        }
        resG = 19;
    }
    function nestedPlain(uint256 s, bool rev) external {
        if (s > block.timestamp) {
            if (rev) {
                revert("t");
            }
            resG = 20;
        }
    }
    mapping(address => uint256) latestG;
    uint256 initG;
    uint256 countG;
    mapping(uint256 => bool) canceledG;
    function govLike() external {
        require(initG > 50, "na");
        uint256 lp = latestG[msg.sender];
        require(countG >= lp && lp > initG, "bad");
        require(!canceledG[lp], "c");
        resG = 21;
    }
    function idxPin() external {
        uint256 p = posA;
        require(addrA[p] != address(0), "z");
        require(p + 1 > 7, "p");
        resG = 23;
    }
    struct BalS {
        uint256 amount;
        uint256 end;
    }
    mapping(address => BalS) lockedG;
    uint256 supplyG;
    function withdrawLike() external {
        BalS storage l = lockedG[msg.sender];
        uint256 v = l.amount;
        supplyG -= v;
        l.amount = 0;
    }
    function afterWrite(uint256 x) external {
        BalS storage l = lockedG[msg.sender];
        l.amount = 0;
        require(l.amount + x > 5, "aw");
        resG = 24;
    }
    function memTiming(uint256 a, uint256 b) external {
        BalS memory m = BalS(a, 0);
        require(m.amount > 100, "m");
        m.amount = b;
        resG = uint112(m.amount);
    }
    function _ts2() internal view returns (uint32 t) {
        t = uint32(block.timestamp);
    }
    function namedRet() external {
        require(_ts2() < maturityG, "m");
        resG = 22;
    }
    function _ts3(bool f) internal view returns (uint32 t) {
        if (f) {
            t = 1;
        } else {
            t = uint32(block.timestamp);
        }
    }
    function namedBranchy(bool f) external {
        require(_ts3(f) < maturityG, "m");
        resG = 25;
    }
    bool pausedG;
    mapping(uint256 => address) ownersG;
    function isPausedG() public view returns (bool) {
        return pausedG;
    }
    function thresholdG() public pure returns (uint256) {
        return 100;
    }
    function ownerOfG(uint256 id) public view returns (address) {
        address o = ownersG[id];
        require(o != address(0));
        return o;
    }
    function branchyG() public view returns (uint256) {
        if (z > 1) {
            return 1;
        }
        return 2;
    }
    function gp(uint256 amt, uint256 tid) public {
        require(!isPausedG());
        require(amt > thresholdG());
        require(ownerOfG(tid) == msg.sender);
        z = amt;
    }
    function gb(uint256 amt) public {
        require(amt > branchyG());
        z = amt;
    }
    function arity(uint256[] memory xs, uint256[] memory ys) public {
        require(xs.length == ys.length);
        require(xs.length != 0);
        z = xs[0] + ys[0];
    }
    address public constant OWNER_C = 0x0000000000000000000000000000000000001234;
    uint256[] vals;
    IWT wt;
    function feeOnly() public {
        require(OWNER_C == msg.sender);
        z = 1;
    }
    function lenChk() public {
        require(vals.length > 4);
        z = vals[0];
    }
    function dep(uint256 amt) public {
        wt.deposit{value: amt}();
    }
    function _sendV(address payable to, uint256 v) internal {
        (bool ok, ) = to.call{value: v}("");
        require(ok);
    }
    function zeroSend(address payable to) public {
        _sendV(to, 0);
    }
    function nzSend(address payable to, uint256 a) public {
        _sendV(to, a);
    }
    function yulSend(address to, uint256 a) public {
        assembly {
            let ok := call(gas(), to, a, 0, 0, 0, 0)
        }
    }
    function yulZero(address to) public {
        assembly {
            let ok := call(gas(), to, 0, 0, 0, 0, 0)
        }
    }
    function kill(address payable to) public {
        selfdestruct(to);
    }
    IM minter;
    mapping(uint256 => uint256) wo;
    struct L {
        uint256 e;
    }
    mapping(uint256 => L) lk2;
    mapping(uint256 => uint256) sc;
    function nv(address a) public {
        z = minter.mint(a);
    }
    function ll(address payable to) public {
        (bool ok, ) = to.call{value: 1}("");
        require(ok);
    }
    function gl() public {
        z = gasleft();
    }
    function wonly(uint256 k) public {
        uint256 t = k;
        if (k > 5) {
            t = k + 1;
        }
        z = wo[k];
        wo[t] = 5;
    }
    function selfBal() public view returns (uint256) {
        return address(this).balance;
    }
    function mcopy(uint256 id) public view returns (uint256) {
        L memory l = lk2[id];
        return sc[l.e];
    }
    address owner;
    mapping(address => uint256) bal;
    bool paused;
    uint256[] arr;
    uint256 z;
    function f(uint256 amount, address to) public payable {
        require(msg.sender == owner);
        require(!paused);
        if (amount == 0) {
            return;
        }
        require(amount < 100);
        if (to == address(0)) {
            revert();
        }
        require(msg.value > 0);
        bal[owner] += amount;
        bal[msg.sender] += 1;
    }
    function g(uint256 n) public {
        for (uint256 i = 0; i < n; i++) {
            z += i;
        }
    }
    function h(uint256 i) public view returns (uint256) {
        return arr[i];
    }
    function cap(uint256 x) public {
        require(x > 1000);
        z = x;
    }
    mapping(uint256 => uint256) lk;
    struct P {
        uint256 n;
    }
    uint256 cnt;
    uint256[] own;
    mapping(address => uint256) catOf;
    mapping(uint256 => uint256) byCat;
    function _loopP(P memory q) internal {
        for (uint256 j = 0; j < q.n; j++) {
            z += j;
        }
    }
    function loopStruct() public {
        _loopP(P({n: cnt}));
    }
    function arrExpr(uint256 m) public view returns (uint256) {
        uint256 last = m - 1;
        return own[last];
    }
    mapping(address => uint256) bals;
    mapping(address => mapping(uint256 => uint256)) owned;
    function _balOf(address o) internal view returns (uint256) {
        return bals[o];
    }
    function addTok(address to, uint256 tid) public {
        uint256 length = _balOf(to);
        owned[to][length] = tid;
    }
    function remTok(address from) public view returns (uint256) {
        uint256 last = _balOf(from) - 1;
        return owned[from][last];
    }
    function _byCat(uint256 cid) internal view returns (uint256) {
        return byCat[cid];
    }
    function mkey(address u) public view returns (uint256) {
        return _byCat(catOf[u]);
    }
    function _chk(uint256 t) internal {
        if (t != 0) {
            z += 1;
        }
    }
    function mg(uint256 a, uint256 c) public {
        _chk(a);
        _chk(c);
        lk[a] += lk[c];
    }
    function wb(uint256 x) public {
        x = x + 5;
        require(x < 10);
        z = x;
    }
    function _vcr(bool ok, bytes memory rd) internal pure returns (bytes memory) {
        if (ok) {
            return rd;
        } else {
            if (rd.length > 0) {
                assembly {
                    let sz := mload(rd)
                    revert(add(32, rd), sz)
                }
            } else {
                revert("call failed");
            }
        }
    }
    function vcrLike(bool ok) external {
        bytes memory rd;
        _vcr(ok, rd);
        resG = 26;
    }
    function retElsePlain(bool ok) external {
        if (ok) {
            return;
        } else {
            resG = 27;
        }
    }
    address[] cbG;
    address aG;
    function removeAt(uint256 at) external {
        uint256 n = cbG.length;
        require(at < n, "r");
        aG = cbG[at];
        for (uint256 i = at; i < n - 1; i++) {
            cbG[i] = cbG[i + 1];
        }
        cbG.pop();
    }
    function countDown(uint256 k) external {
        uint256 j = k;
        while (j > 0) {
            j--;
        }
        resG = 28;
    }
    mapping(address => bool) blackG;
    function _msgS() internal view returns (address payable) {
        return payable(msg.sender);
    }
    function approveLike() external {
        require(!blackG[_msgS()], "b");
        resG = 29;
    }
    enum StG {
        NotInit,
        Pre,
        Post
    }
    StG stG;
    function depLike() external {
        require(stG == StG.Pre, "s");
        resG = 30;
    }
    function notPost() external {
        require(stG != StG.NotInit, "n");
        resG = 31;
    }
    struct LineG {
        bool closed;
        uint256 p;
    }
    LineG[] linesG;
    function closeLike(uint256 id) external {
        require(linesG[id].closed == false, "c");
        resG = 32;
    }
    IPV provG;
    function rdLike(address a) external {
        RDT memory r = IPT(provG.getPool()).rd(a);
        resG = uint112(ITS(r.tok).totalSupply() + ITS(address(provG)).totalSupply());
    }
    function ambLike(uint256 i) external {
        address t = address(provG);
        if (i > 3) {
            t = msg.sender;
        }
        resG = uint112(ITS(t).totalSupply() + ITS(address(provG)).totalSupply());
    }
    function amb2Like(uint256 i) external {
        address t = address(provG);
        address u = address(provG);
        if (i > 3) {
            t = msg.sender;
        }
        if (i > 5) {
            u = msg.sender;
        }
        resG = uint112(ITS(t).totalSupply() + ITS(u).totalSupply() + ITS(address(provG)).totalSupply());
    }
    mapping(uint256 => address) ownG;
    mapping(uint256 => address) apprG;
    mapping(address => mapping(address => bool)) opG;
    function ownerOfX(uint256 id) public view returns (address) {
        address o = ownG[id];
        require(o != address(0), "o");
        return o;
    }
    function isAllG(address o, address op) public view returns (bool) {
        return opG[o][op];
    }
    function _isAppG(address sp, uint256 id) internal view returns (bool) {
        address o = BP.ownerOfX(id);
        return (sp == o || apprG[id] == sp || isAllG(o, sp));
    }
    function xferLike(uint256 id) external {
        require(_isAppG(msg.sender, id), "a");
        resG = 33;
    }
    function soloLike(uint256 id) external {
        address o = BP.ownerOfX(id);
        require(isAllG(o, msg.sender), "s");
        resG = 34;
    }
    mapping(address => uint256) dG;
    function _pickG(uint256 i) internal view returns (address) {
        return i > 2 ? msg.sender : address(this);
    }
    function callIdx(uint256 v, uint256 i) external {
        require(v == 7 || dG[_pickG(i)] > 0, "l");
        resG = 36;
    }
    function _pickU(uint256 i) internal view returns (uint256) {
        return i > 1 ? i : block.number;
    }
    mapping(uint256 => bool) usedG;
    function loopUse(uint256 v) external {
        for (uint256 i = 0; i < 3; i++) {
            require(v == 7 || !usedG[_pickU(i)], "u");
            usedG[_pickU(i)] = true;
        }
    }
    mapping(uint256 => bool) wbG;
    function wroteBefore(uint256 v, uint256 i) external {
        wbG[_pickU(i)] = true;
        require(v == 7 || wbG[_pickU(i)], "w");
    }
    mapping(uint256 => uint256) plG;
    function placedRoot(uint256 v, uint256 i) external {
        require(plG[3] > 0, "p");
        require(v == 7 || plG[_pickU(i)] > 0, "q");
    }
    mapping(uint256 => bool[]) dmG;
    function dynArr(uint256 v, uint256 i) external {
        require(v == 7 || dmG[_pickU(i)][0], "d");
    }
    struct SG {
        uint256 a;
        string s;
    }
    mapping(uint256 => SG) sG;
    function toolRow(uint256 v, uint256 i) external {
        resG = uint112(bytes(sG[1].s).length);
        require(v == 7 || sG[_pickU(i)].a > 0, "t");
    }
    struct PG {
        bool u;
    }
    mapping(uint256 => PG) pgG;
    function loopPtr(uint256 v) external {
        for (uint256 i = 0; i < 3; i++) {
            require(v == 7 || !pgG[_pickU(i)].u, "p");
            PG storage p = pgG[_pickU(i)];
            p.u = true;
        }
    }
    mapping(uint256 => bool) cgG;
    function _markG(uint256 k) internal {
        cgG[k] = true;
    }
    function loopCall(uint256 v) external {
        for (uint256 i = 0; i < 3; i++) {
            require(v == 7 || !cgG[_pickU(i)], "c");
            _markG(_pickU(i));
        }
    }
    function mockOr(uint256 v) external {
        require(v == 7 || INV(address(provG)).go(), "m");
        resG = 35;
    }
    address tokW;
    function _setTokW(address a) internal {
        tokW = a;
    }
    function wroteRecv(address nt) external {
        tokW = nt;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function readRecv(address nt) external {
        resG = uint112(ITS(tokW).totalSupply());
        tokW = nt;
    }
    function wroteViaCallee(address nt) external {
        _setTokW(nt);
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteUnres(address nt, uint256 k) external {
        tokW = k > 3 ? nt : msg.sender;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteInBranch(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
        }
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteThenElse(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
        } else {
            resG = uint112(ITS(tokW).totalSupply());
        }
    }
    function wroteInLoop(address nt, uint256 k) external {
        for (uint256 i = 0; i < k; i++) {
            tokW = nt;
        }
        resG = uint112(ITS(tokW).totalSupply());
    }
    address cfgW;
    function wroteChain(address nt) external {
        cfgW = nt;
        tokW = cfgW;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteStale(address nt) external {
        tokW = cfgW;
        cfgW = nt;
        resG = uint112(ITS(tokW).totalSupply());
    }
    function wroteInBranchUse(address nt, uint256 k) external {
        if (k > 3) {
            tokW = nt;
            resG = uint112(ITS(tokW).totalSupply());
        }
    }
}
"""


def boundary_part():
    """(2026-12-12 사용자 결정, DECISIONS 27-31·27-32·27-33·27-38 — LOG_impl I-54) 경계 중심 정본 케이스(B0): 검사 통과 쪽 기준점·조기 return 회피·
    검사로 강제된 주소 같음(guard_equal same_cell)·bool·payable msg.value·폭 [v−w, v+w] 밀기·폭 0 고정(반복 상한·배열 index)·판단 기준 B·조건 앞 쓰기."""
    import base_point as BPm
    print("[경계 중심 기준점 B0 — d2-b]")

    def run(fn, params):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(BP_SRC), contract="BP", func=fn)
            s.set_target_param_types([p["type"] for p in params])
            st = s.structure(contract="BP", func=fn)
        w = walk_of(BP_SRC, "BP", fn)
        finfo = {"params": params, "contract": "BP", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "BP"), "index_kind": s._index_kind_of,
              "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
              "recv_resolved": w.recv_resolved(), "recv_written": w.recv_written(),
              "env_reads": w.env_reads, "value_transfers": w.value_transfers,
              "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
        body, invalid = BPm.build_case(finfo, st.debug_slots, kw, w)
        errs = []
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(body["iqdebug"], contract="BP", func=fn)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        except Exception as e:                  # noqa: BLE001
            errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
        return body, invalid, errs

    b, inv, errs = run("f", [{"name": "amount", "type": "uint256"}, {"name": "to", "type": "address"}])
    iq = b["iqdebug"]
    check("f: require(msg.sender == owner) → owner = sender(검사가 강제한 주소 같음)", iq["owner"]["id"] == iq["msg.sender"]["id"], iq.get("owner"))
    check("f: require(!paused) → paused = false(bool 직접 검사 통과 쪽)", iq["paused"] == {"t": "bool", "v": "false"}, iq.get("paused"))
    check("f: if (amount == 0) return → 조기 return 을 피하는 쪽 경계 옆 1(첫 비교가 정함)", iq["amount"]["lo"] == "1", iq.get("amount"))
    check("f: if (to == address(0)) revert → to ≠ 0(기본 별칭 그대로)", iq["to"]["id"] != 0, iq.get("to"))
    check("f: payable require(msg.value > 0) → msg.value = 1, 케이스 value 와 같다",
          iq.get("msg.value", {}).get("lo") == "1" and b["value"] == 1 and b["context"].get("msg.value") == 1, (iq.get("msg.value"), b["value"]))
    rv = {v["slot"]: v for v in b["range"]["vars"]}
    check("f: amount 폭 [v−w, v+w] 밀기 — w1 [0,2], w2 [0,4](uint 아래로 넘지 않음)",
          rv["amount"]["bounds"]["1"] == [0, 2] and rv["amount"]["bounds"]["2"] == [0, 4], rv.get("amount"))
    check("f: 판단 기준 B — amount 의 기준 비교(== 0)를 w1 이 걸친다, 위반 0",
          rv["amount"]["boundary"]["crosses_w1"] and not b["range"]["criterion_b"]["violations"], b["range"]["criterion_b"])
    sc = b.get("same_cell") or []
    check("f: bal[owner]·bal[msg.sender] 는 같은 칸 — 사유 guard_equal, 케이스는 유효",
          inv is None and sc and all(r.get("reason") == "guard_equal" for r in sc), (inv, sc))
    check("f: 엔진이 입력을 받는다", not errs, errs)
    # (2026-12-13, LOG_impl I-100) 정수 형변환 상수는 폭으로 자른다 — sweep_v1 의 c = −1(기준 B 위반 1·unsatisfiable 5)
    b, inv, errs = run("castMax", [{"name": "a", "type": "address"}, {"name": "v", "type": "uint256"}])
    c = b["base_point"]["centers"].get("allowG[a]") or {}
    check("castMax: `!= uint256(int256(-1))` 의 c = 2^256−1, 기준점 2^256−2, 기준 B 위반 0",
          c.get("c") == (1 << 256) - 1 and b["iqdebug"]["allowG[a]"]["lo"] == str((1 << 256) - 2)
          and not b["range"]["criterion_b"]["violations"], (c, b["iqdebug"].get("allowG[a]"), b["range"]["criterion_b"]))
    b, inv, errs = run("castNarrow", [{"name": "b", "type": "uint256"}])
    c = b["base_point"]["centers"].get("b") or {}
    check("castNarrow: `<= uint112(int112(-1))` 의 c = 2^112−1(만족 불가 아님), 기준점 = c",
          c.get("c") == (1 << 112) - 1 and b["iqdebug"]["b"]["lo"] == str((1 << 112) - 1)
          and not [x for x in b["base_point"]["conflicts"] if x.get("why") == "unsatisfiable"], (c, b["base_point"]["conflicts"]))
    b, inv, errs = run("tauto", [{"name": "k", "type": "uint8"}])
    cb = b["range"]["criterion_b"]
    check("tauto: uint8 칸 `<= 255` 는 타입 안에서 갈리지 않는다 — 위반이 아니라 type_tautology",
          not cb["violations"] and [x["slot"] for x in cb.get("type_tautology") or []] == ["k"], cb)
    # (2026-12-13 사용자 결정 "고친다", LOG_impl I-104) 배열 index 칸 = 0 — 양성(mapping 값·상태변수·struct 필드·포인터 필드를 callee 파라미터로)·
    #   음성(검사가 정한 값 유지, 배열 밖이면 conflicts, index 가 식이면 넣지 않음)
    def ai_rows(b):
        return {x["slot"]: x for x in b["base_point"].get("array_index") or []}
    def oob(b):
        return [x for x in b["base_point"]["conflicts"] if x.get("why") == "array_index_out_of_range"]
    for fn, params, key in (("idxMap", [{"name": "a", "type": "address"}], "idxA[a]"),
                            ("idxState", [], "posA"),
                            ("idxStruct", [{"name": "a", "type": "address"}], "usrS[a].at"),
                            ("idxPtr", [], "usrS[msg.sender].at")):
        b, inv, errs = run(fn, params)
        r = ai_rows(b).get(key) or {}
        check("%s: 배열 index 칸 %s = 0(source zero), 원소 수 3 안, conflicts 없음" % (fn, key),
              b["iqdebug"].get(key, {}).get("lo") == "0" and r.get("source") == "zero"
              and [a["length"] for a in r.get("arrays") or []] == [3] and not oob(b) and not errs,
              (b["iqdebug"].get(key), r, oob(b), errs))
    b, inv, errs = run("idxCheck", [{"name": "a", "type": "address"}])
    r = ai_rows(b).get("idxA[a]") or {}
    check("idxCheck: require(idxA[a] == 2) 가 정한 값 2 를 따른다(source check), 원소 수 3 안이라 conflicts 없음",
          b["iqdebug"]["idxA[a]"]["lo"] == "2" and r.get("source") == "check" and not oob(b), (b["iqdebug"].get("idxA[a]"), r, oob(b)))
    b, inv, errs = run("idxCheckOob", [{"name": "a", "type": "address"}])
    o = oob(b)
    check("idxCheckOob: require(idxA[a] > 5) 의 기준점 6 을 따르고 배열 밖(원소 3)을 conflicts 에 남긴다",
          b["iqdebug"]["idxA[a]"]["lo"] == "6" and len(o) == 1 and o[0]["slot"] == "idxA[a]" and o[0]["length"] == 3
          and o[0]["source"] == "check", (b["iqdebug"].get("idxA[a]"), o))
    b, inv, errs = run("idxExpr", [{"name": "a", "type": "address"}])
    # (v23 사본, 검증 61 절 2 — ④ D-3, LOG_impl I-218 이어서 95) index 식이 "진입 칸 ± 상수"(`addrA[idxA[a] - 1]`)이면 그 칸을 index 가 0 이상인 가장 작은
    #   값으로 정한다 — idxA[a] = 1(index 0), array_index 행에 offset −1·index 0, 범위 안. 옛 기대(I-104: 식이면 0 을 넣지 않고 행 없음, 값은 예전 규칙 10 —
    #   index 9 로 길이 밖)를 D-3 이 넓혔다
    r_ = ai_rows(b).get("idxA[a]") or {}
    check("idxExpr: index 식 idxA[a] - 1 — idxA[a] = 1(index 0), array_index 행 offset −1·index 0, conflicts 없음",
          b["iqdebug"]["idxA[a]"]["lo"] == "1" and [(x.get("offset"), x.get("index")) for x in r_.get("arrays") or []] == [(-1, 0)]
          and not oob(b), (ai_rows(b), b["iqdebug"].get("idxA[a]"), oob(b)))
    # (2026-12-13 사용자 결정 "그렇게하자", LOG_impl I-104 (나)) 문맥 전역 block.timestamp·block.number 는 기준점 비교에서 상수(케이스 고정값)
    b, inv, errs = run("ctxReq", [{"name": "deadline", "type": "uint256"}])
    c = b["base_point"]["centers"].get("deadline") or {}
    check("ctxReq: require(deadline >= block.timestamp) → deadline = 1700000000(경계 옆, context_const), 기준 B 위반 0",
          b["iqdebug"]["deadline"]["lo"] == str(MC.CONTEXT["block.timestamp"]) and c.get("context_const") == "block.timestamp"
          and c.get("c") == MC.CONTEXT["block.timestamp"] and not b["range"]["criterion_b"]["violations"] and not errs,
          (b["iqdebug"].get("deadline"), c, b["range"]["criterion_b"], errs))
    b, inv, errs = run("ctxState", [])
    c = b["base_point"]["centers"].get("deadlineG") or {}
    check("ctxState: if (deadlineG > block.number) return → deadlineG = 18000000(조기 return 회피, 오른쪽 상수)",
          b["iqdebug"]["deadlineG"]["lo"] == str(MC.CONTEXT["block.number"]) and c.get("context_const") == "block.number",
          (b["iqdebug"].get("deadlineG"), c))
    b, inv, errs = run("ctxExpr", [{"name": "d", "type": "uint256"}])
    uw = b["base_point"]["unmatched_why"]
    check("ctxExpr: deadlineG > block.timestamp + d — 식인 쪽은 정하지 않고 사유 context_expr",
          "deadlineG" not in b["base_point"]["centers"] and uw.get("context_expr") and not uw.get("not_direct"), (uw, b["base_point"]["centers"]))
    # (2026-12-13 사용자 결정 "그렇게하자", LOG_impl I-104 (다)) 정수 칸 → enum 형변환은 0(첫 멤버), 검사가 정한 값은 따르고 멤버 밖이면 conflicts
    def ec_rows(b):
        return {x["slot"]: x for x in b["base_point"].get("enum_cast") or []}
    def ec_oob(b):
        return [x for x in b["base_point"]["conflicts"] if x.get("why") == "enum_cast_out_of_range"]
    for fn, params, key in (("enumMap", [{"name": "a", "type": "address"}], "modeOf[a]"),
                            ("enumParam", [{"name": "m", "type": "uint256"}], "m")):
        b, inv, errs = run(fn, params)
        r = ec_rows(b).get(key) or {}
        check("%s: ModeE(%s) → %s = 0(source zero, 멤버 3), conflicts 없음, 엔진이 받는다" % (fn, key, key),
              b["iqdebug"][key]["lo"] == "0" and r.get("source") == "zero" and [e["members"] for e in r.get("enums") or []] == [3]
              and not ec_oob(b) and not errs, (b["iqdebug"].get(key), r, ec_oob(b), errs))
    b, inv, errs = run("enumCheck", [{"name": "a", "type": "address"}])
    r = ec_rows(b).get("modeOf[a]") or {}
    check("enumCheck: require(modeOf[a] == 2) 가 정한 2 를 따른다(source check), 멤버 안이라 conflicts 없음",
          b["iqdebug"]["modeOf[a]"]["lo"] == "2" and r.get("source") == "check" and not ec_oob(b), (b["iqdebug"].get("modeOf[a]"), r))
    b, inv, errs = run("enumCheckOob", [{"name": "a", "type": "address"}])
    o = ec_oob(b)
    check("enumCheckOob: require(modeOf[a] > 4) 의 5 를 따르고 멤버 3 밖을 conflicts 에 남긴다",
          b["iqdebug"]["modeOf[a]"]["lo"] == "5" and len(o) == 1 and o[0]["members"] == 3 and o[0]["source"] == "check", (b["iqdebug"].get("modeOf[a]"), o))
    b, inv, errs = run("enumExpr", [{"name": "m", "type": "uint256"}])
    check("enumExpr: ModeE(m / 7) — 식이면 0 을 넣지 않는다(enum_cast 행 없음)",
          "m" not in ec_rows(b) and b["iqdebug"]["m"]["lo"] != "0", (ec_rows(b), b["iqdebug"].get("m")))
    # (2026-12-13 사용자 결정 "z3 단계 넣자 제안한 대로 진행해줘", LOG_impl I-106, DECISIONS 27-55) AST 기반 z3 단계 — b9 파일럿에서 드러난 꼴
    def ival(b, k):
        x = b["iqdebug"].get(k) or {}
        return int(x["lo"]) if x.get("t") == "interval" else None
    def zr(b):
        return b["base_point"].get("z3") or {}
    TS, BN = MC.CONTEXT["block.timestamp"], MC.CONTEXT["block.number"]
    b, inv, errs = run("claimLike", [])
    L, S, C = ival(b, "lastG[msg.sender]"), ival(b, "startG"), ival(b, "claimTimeG")
    check("claimLike: SafeMath assert(b <= a) 와 바깥 `sub(..) > claimTimeG` 를 함께 푼다(startG ≤ lastG, lastG − startG > claimTimeG)",
          None not in (L, S, C) and S <= L and L - S > C and zr(b).get("status") == "changed"
          and zr(b).get("soft_sat") == zr(b).get("soft_total") and not errs, (L, S, C, zr(b), errs))
    b, inv, errs = run("tsCast", [])
    check("tsCast: `uint32(block.timestamp)` getter 와 비교 — maturityG = 1700000001(z3 changed, 기준점은 못 정한 꼴)",
          ival(b, "maturityG") == TS + 1 and zr(b).get("status") == "changed", (b["iqdebug"].get("maturityG"), zr(b)))
    b, inv, errs = run("verifyT", [{"name": "p", "type": "tuple", "components": [{"name": "startTime", "type": "uint256"},
                                                                                 {"name": "endTime", "type": "uint256"}]}])
    st, en = ival(b, "p.startTime"), ival(b, "p.endTime")
    check("verifyT: callee 파라미터를 거친 시각 비교(if (start > now || end <= now) revert) — start ≤ TS < end",
          st is not None and en is not None and st <= TS < en and not errs, (st, en, zr(b), errs))
    b, inv, errs = run("unstakeLike", [{"name": "a", "type": "address"}])
    T_, A_ = ival(b, "totalG"), ival(b, "stakeG[a]")
    check("unstakeLike: `totalG -= amt`(amt = stakeG[a]) 암묵 검사 — totalG ≥ stakeG[a], 산술 자리 1 이상",
          None not in (T_, A_) and T_ >= A_ and zr(b).get("arith", {}).get("total", 0) >= 1, (T_, A_, zr(b)))
    b, inv, errs = run("twoIn", [{"name": "a", "type": "address"}, {"name": "amt", "type": "uint256"}])
    B_, M_ = ival(b, "balL[a]"), ival(b, "amt")
    check("twoIn: 두 입력 require(balL[a] >= amt) — 기준점은 정하지 않던 칸 대 칸을 z3 가 맞춘다",
          None not in (B_, M_) and B_ >= M_ and zr(b).get("soft_sat") == zr(b).get("soft_total"), (B_, M_, zr(b)))
    b, inv, errs = run("tribeLike", [{"name": "v", "type": "uint256"}])
    cb = b["range"]["criterion_b"]
    check("tribeLike: 기준점 v = 101 과 `v < 50 + wG` 가 부딪침 — v 를 지키고 wG 를 가장 가까운 52 로(z3 changed, 기준 B 위반 0)",
          ival(b, "v") == 101 and ival(b, "wG") == 52 and zr(b).get("status") == "changed" and not cb["violations"],
          (ival(b, "v"), ival(b, "wG"), zr(b), cb))
    b, inv, errs = run("z3Unsat", [{"name": "v", "type": "uint256"}])
    z = zr(b)
    check("z3Unsat: v > 100 과 v < 50 — 앞 검사를 받고 뒤 검사는 unsat(partial, soft 1/2), 값은 선호값 101 그대로",
          z.get("status") == "partial" and z.get("soft_total") == 2 and z.get("soft_sat") == 1 and not z.get("changed")
          and ival(b, "v") == 101 and len(z.get("unsat") or []) == 1, z)
    b, inv, errs = run("uncheckedSub", [{"name": "a", "type": "uint256"}, {"name": "b", "type": "uint256"}])
    z = zr(b)
    check("uncheckedSub: unchecked 블록의 a − b 는 암묵 검사가 아니다(산술 자리 0, 값 그대로)",
          z.get("arith", {}).get("total") == 0 and not z.get("changed"), z)
    b, inv, errs = run("hashReq", [{"name": "x", "type": "uint256"}])
    z = zr(b)
    check("hashReq: keccak256 비교는 번역하지 않고 untranslated(why hash)로 남긴다",
          any("hash" in u["why"] for u in z.get("untranslated") or []) and not z.get("changed"), z)
    # (2026-12-14 사용자 결정 "응 그렇게 고치고 자료흐름은 한계로 두자", LOG_impl I-110, DECISIONS 27-57) z3 단계 결함 수정 넷 — 양성·음성
    U = lambda n: {"name": n, "type": "uint256"}
    w_ = walk_of(BP_SRC, "BP", "nestedRev")
    outer = [c for c in w_.checks if c["kind"] == "IfStatement" and AC._raw(c["cond"].get("leftExpression") or {}) == "s"]
    b, inv, errs = run("nestedRev", [U("s")])
    bp_, _i, _e = run("plainRet", [U("s")])
    check("(가) `{ if (rev) revert; return false; }` 몸 = 탈출 갈래(return) — 바깥 조건을 피하는 값이 if-return 과 같다(s ≤ TS)",
          [c["branch"] for c in outer] == ["return"] and ival(b, "s") == ival(bp_, "s") and ival(b, "s") is not None and ival(b, "s") <= TS
          and not errs, ([c["branch"] for c in outer], ival(b, "s"), ival(bp_, "s"), errs))
    w_ = walk_of(BP_SRC, "BP", "nestedPlain")
    outer = [c for c in w_.checks if c["kind"] == "IfStatement" and AC._raw(c["cond"].get("leftExpression") or {}) == "s"]
    b, inv, errs = run("nestedPlain", [U("s"), {"name": "rev", "type": "bool"}])
    check("(가) 음성: 몸이 탈출로 끝나지 않으면(`{ if (rev) revert; resG = 20; }`) plain — 피하는 쪽이 아니라 plain if 의 참 쪽(s = TS + 1, 27-31)",
          [c["branch"] for c in outer] == ["plain"] and b["base_point"]["centers"].get("s", {}).get("branch") == "plain" and ival(b, "s") == TS + 1,
          ([c["branch"] for c in outer], ival(b, "s"), b["base_point"]["centers"].get("s")))
    b, inv, errs = run("govLike", [])
    L, I_, C_ = ival(b, "latestG[msg.sender]"), ival(b, "initG"), ival(b, "countG")
    check("(나) 정수 mapping 키로만 쓰이는 칸(latestG[msg.sender] — canceledG[lp] 의 키)은 묶지 않는다 — z3 가 C ≥ L > I 로 맞춘다",
          None not in (L, I_, C_) and C_ >= L > I_ and zr(b).get("status") == "changed" and not errs, (L, I_, C_, zr(b), errs))
    b, inv, errs = run("idxPin", [])
    check("(나) 음성: 배열 index 칸(posA)은 계속 묶는다 — `p + 1 > 7` 은 unsat(partial), posA = 0 그대로",
          ival(b, "posA") == 0 and zr(b).get("status") == "partial", (ival(b, "posA"), zr(b)))
    b, inv, errs = run("withdrawLike", [])
    S_, A_ = ival(b, "supplyG"), ival(b, "lockedG[msg.sender].amount")
    check("(다) storage 포인터의 나중 쓰기(`l.amount = 0`)가 앞 읽기(`v = l.amount`)에 끼지 않는다 — supplyG ≥ lockedG[msg.sender].amount",
          None not in (S_, A_) and S_ >= A_ and zr(b).get("soft_sat") == zr(b).get("soft_total") and zr(b).get("soft_total", 0) >= 1,
          (S_, A_, zr(b)))
    b, inv, errs = run("afterWrite", [U("x")])
    z = zr(b)
    check("(다) 음성: storage 포인터로 쓴 뒤 읽기(`l.amount = 0; require(l.amount + x > 5)`)는 진입 값이 아니다 — written_before 로 번역하지 않는다",
          any("written_before" in u["why"] for u in z.get("untranslated") or []) and not z.get("changed"), z)
    b, inv, errs = run("memTiming", [U("a"), U("b")])
    z = zr(b)
    check("(다) memory 필드 별칭도 검사 시점으로 — `require(m.amount > 100)` 은 a 로 푼다(나중 `m.amount = b` 가 아니라), 값을 바꾸지 않는다",
          ival(b, "a") == 101 and z.get("status") == "kept" and not z.get("changed"), (ival(b, "a"), ival(b, "b"), z))
    b, inv, errs = run("namedRet", [])
    check("(라) 이름 있는 반환 변수 직선 대입(`t = uint32(block.timestamp)`)을 반환식으로 — maturityG = TS + 1",
          ival(b, "maturityG") == TS + 1 and zr(b).get("status") == "changed" and not errs, (ival(b, "maturityG"), zr(b), errs))
    b, inv, errs = run("namedBranchy", [{"name": "f", "type": "bool"}])
    check("(라) 음성: 갈래 있는 이름 있는 반환(`if (f) t = 1; else t = …`)은 풀지 않는다 — maturityG 를 바꾸지 않는다",
          ival(b, "maturityG") != TS + 1 and not zr(b).get("changed"), (ival(b, "maturityG"), zr(b)))
    # (2026-12-14, LOG_impl I-115 — d2-b.12) 생성기 결함 수정 — 양성·음성
    bv = lambda b, k: (b["iqdebug"].get(k) or {}).get("v")
    w_ = walk_of(BP_SRC, "BP", "vcrLike")
    brs = [c["branch"] for c in w_.checks if c["kind"] == "IfStatement" and (c["cond"] or {}).get("name") == "ok"]
    b, inv, errs = run("vcrLike", [{"name": "ok", "type": "bool"}])
    check("(가) `if (ok) return …; else {늘 revert(assembly revert·revert(..))}` = 검사(check) — 통과 쪽 ok = true, z3 가 옮기지 않는다",
          brs == ["check"] and bv(b, "ok") == "true" and not zr(b).get("changed") and not errs, (brs, bv(b, "ok"), zr(b), errs))
    w_ = walk_of(BP_SRC, "BP", "retElsePlain")
    brs = [c["branch"] for c in w_.checks if c["kind"] == "IfStatement"]
    b, inv, errs = run("retElsePlain", [{"name": "ok", "type": "bool"}])
    check("(가) 음성: else 가 revert 로 끝나지 않으면 그대로 if-return 회피(return) — ok = false",
          brs == ["return"] and bv(b, "ok") == "false", (brs, bv(b, "ok")))
    w_ = walk_of(BP_SRC, "BP", "removeAt")
    b, inv, errs = run("removeAt", [U("at")])
    check("(다) 반복 시작 칸(`for (i = at; i < n - 1; i++)` 의 at)은 반복 상한이 아니다 — loop_bound 없음, 배열 index 규칙으로 at = 0",
          "loop_bound" not in (w_.fixed_keys.get("at") or []) and ival(b, "at") == 0 and "at" not in (b["base_point"].get("loop_bound_value") or {})
          and not errs, (w_.fixed_keys.get("at"), ival(b, "at"), b["base_point"].get("loop_bound_value"), errs))
    w_ = walk_of(BP_SRC, "BP", "countDown")
    b, inv, errs = run("countDown", [U("k")])
    check("(다) 음성: 반복 변수 초기값 말고 조건에 남는 칸이 없으면(`j = k; while (j > 0) j--;`) k 는 그대로 반복 상한(폭 0, 상한 값)",
          "loop_bound" in (w_.fixed_keys.get("k") or []) and ival(b, "k") == BPm.LOOP_BOUND_VALUE, (w_.fixed_keys.get("k"), ival(b, "k")))
    b, inv, errs = run("approveLike", [])
    bk = [k for k in b["iqdebug"] if k.startswith("blackG[")]
    check("(나) 키 안의 직선 callee(`blackG[_msgS()]`, 반환 `payable(msg.sender)`)를 엔진 키로 풀어 검사 통과 쪽 false",
          bk == ["blackG[msg.sender]"] and bv(b, bk[0]) == "false" and not errs, (bk, [bv(b, k) for k in bk], errs))
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 설계 13 절: 값을 바꾸지 않는 형변환 사슬(payable)은 칸 이름에서 뺀다 — 옛 기대 blackG[payable(msg.sender)]
    b, inv, errs = run("depLike", [])
    check("(라) enum 상태 변수 같음 검사(`stG == StG.Pre`) — stG = Pre",
          bv(b, "stG") == "Pre" and b["base_point"]["centers"].get("stG", {}).get("member") == "Pre" and not errs,
          (b["iqdebug"].get("stG"), b["base_point"]["centers"].get("stG"), errs))
    b, inv, errs = run("notPost", [])
    check("(라) enum 다름 검사(`stG != StG.NotInit`) — 그 멤버가 아닌 첫 멤버(Pre)",
          bv(b, "stG") == "Pre", b["iqdebug"].get("stG"))
    b, inv, errs = run("rdLike", [{"name": "a", "type": "address"}])
    ex = {x["slot"]: x for x in b["externals"]}
    ra = lambda k: ((ex.get(k) or {}).get("call") or {}).get("receiver_address")
    tk = [k for k in ex if k.endswith(".totalSupply()")]
    rdk = [k for k in ex if k.endswith(".rd(a).tok")]
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층·설계 7 절(외부 view 가 돌려준 memory 의 이름 = 그 지점의 칸 이름): 받는 쪽 r.tok 의 이름 = IPT(provG.getPool()).rd(a).tok,
    #   칸 ITS(IPT(provG.getPool()).rd(a).tok).totalSupply()(옛 키 ITS(r.tok).totalSupply()·…rd().tok). D-1(엔진 IReturn 표로 AST 자리 짝) 뒤 통과
    check("(사) 외부 반환을 거친 수신자 — `IPT(provG.getPool()).rd(a)` 의 수신자 = getPool() 칸 값, `ITS(r.tok)` 의 수신자 = rd(a).tok 칸 값",
          len(tk) == 2 and None not in [ra(k) for k in tk] and len({ra(k) for k in tk}) == 2 and rdk
          and ra(rdk[0]) == (ex.get("provG.getPool()") or {}).get("value")
          # (gen24 B-2026-12-15-483) 키 provG.getPool().rd(a).tok.totalSupply() — IRETURN_WHOLE_DESIGN 2.4 "다만 받는 쪽은 형변환을 지운 주소의 시작 식이고, interface 이름은
          #   글에 넣지 않는다", NAME_DEFECT §4-1(s). 주소 사슬 뜻은 그대로(B-480 상세: getPool() 값 a4 = rd 행 주소, rd(a).tok 값 a1 = totalSupply 행 주소)
          and ra("provG.getPool().rd(a).tok.totalSupply()") == (ex.get(rdk[0]) or {}).get("value") and not errs,
          ({k: (x.get("value"), ra(k)) for k, x in ex.items()}, errs))
    b, inv, errs = run("ambLike", [U("i")])
    ex = {x["slot"]: x for x in b["externals"]}
    rows = [u for u in b["unfilled"] if u.get("slot") == "<?>.totalSupply()"]
    MC.annotate_unfilled(b)
    # (I-116 (나), VERIFY_I-2026-12-14-115 보정 1) 값 수는 주소 없는 행끼리만 센다 — 못 푼 행 하나·푼 행 하나면 하네스가 길을 정하므로 남긴다
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 다시 쓰인 지역 t 의 받는 쪽은 이름 없음 — 칸 <?>.totalSupply()(값 없는 행, ireturn_unnamed). 값 있는 못 푼 행이 없으므로
    #   receiver_unresolved 비우기가 일어날 자리가 없다(옛 기대: 칸 ITS(t).totalSupply() 를 값과 함께 남김). 푼 행 ITS(provG) 는 남는다
    # (gen24 B-2026-12-15-483) v24 기대값 — 다시 쓰인 지역 t 의 받는 쪽은 slot 식으로 적지 못하므로 자리 칸: DECISIONS 73 "이름을 slot 식으로 적지 못하면 소스 자리마다
    #   slot 하나이고 이름은 `<소스 호출 글>#<번호>` 다."·73 (7). 자리 글은 정규 렌더라 받는 쪽 형변환이 남는다 — IRETURN_WHOLE_DESIGN 2.4 "형변환 `T(x)`(받는 쪽 형변환도
    #   글에는 남는다)" → ITS(t).totalSupply()#1, 값을 받는다(CASE_SCHEMA 12 행 "이 칸도 값을 받는다(I127 해결)"). 자리 번호 행이라 수신자 주소 없음(IRETURN_WHOLE_HARNESS.md
    #   106 행 "← 이름 있는 행만"·111 행 "자리 번호 이름의 행(지금 `unnamed`)은 `call` 에 function·selector·returns 만 둔다."). 푼 행 키는 provG.totalSupply()(설계 2.4
    #   "받는 쪽은 형변환을 지운 주소의 시작 식"). receiver_unresolved 없음은 그대로. 탐침·B-480 상세: ITS(t).totalSupply()#1 값 10 주소 없음, provG.totalSupply() a1
    sn = ex.get("ITS(t).totalSupply()#1") or {}
    check("(I-116 나) 다시 쓰인 지역 받는 쪽은 자리 칸 ITS(t).totalSupply()#1(값 있음·주소 없음) — receiver_unresolved 없음, 푼 행 provG.totalSupply() 는 남음",
          sn.get("site_named") is True and sn.get("value") is not None and "receiver_address" not in (sn.get("call") or {})
          and not any("<?>" in k for k in ex) and ra("provG.totalSupply()") is not None
          and not [u for u in b["unfilled"] if u.get("code") == "receiver_unresolved"],
          ({k: (x.get("value"), ra(k)) for k, x in ex.items()}, rows))
    # (d2-b.15, DECISIONS 27-63 — LOG_impl I-140, tuning_v4 CErc20.initialize) 수신자 뿌리 상태 변수가 호출 전에 다시 쓰이면 진입 저장값으로 풀지 않는다
    A = lambda n: {"name": n, "type": "address"}
    def recv_of(b, key):
        x = {e["slot"]: e for e in b["externals"]}.get(key) or {}
        return (x.get("call") or {}).get("receiver_address")
    def alias_id(b, a):
        return None if a is None else b["addresses"][a]["id"]
    def env_row(b, n):
        return next((x for x in b.get("state") or [] if x.get("slot") == n and x.get("env")), None)
    def env_id(b, n):
        x = env_row(b, n)
        return None if x is None else alias_id(b, x.get("value"))
    # (gen24 B-2026-12-15-483) v24 키 — IRETURN_WHOLE_DESIGN 2.4 "다만 받는 쪽은 형변환을 지운 주소의 시작 식이고, interface 이름은 글에 넣지 않는다"·
    #   NAME_DEFECT 2 판 §4-1 "**s**: 받는 쪽 식의 값에서 값을 바꾸지 않는 형변환을 모두 지운 시작 식 글이다." — tokW 는 address 라 ITS(…) 는 지운다.
    #   27-63 의 수신자 주소 뜻은 그대로(DECISIONS 73 (7) 은 55·65 만 바꾼다). 받는 쪽에만 쓰인 뿌리는 칸이 아니라 실행 환경 행(DECISIONS 73 (2),
    #   CASE_SCHEMA 16 행 (3) "받는 쪽 뿌리 = 뿌리마다 서로 다른 새 주소 별칭") — 그 값은 env_id 로 본다. 기대 주소는 탐침 B-482 와 같다
    b, inv, errs = run("wroteRecv", [A("nt")])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 쓰기 뒤 받는 쪽의 이름 = 쓴 값의 시작 식 — 칸 ITS(nt).totalSupply()(옛 키 ITS(tokW)…, 별칭으로 nt 를 풂 — 27-63).
    #   D-1(엔진 IReturn 표로 AST 자리 짝) 뒤 통과. 아래 wroteViaCallee·wroteChain·wroteInBranchUse 도 같다
    ra_ = recv_of(b, "nt.totalSupply()")
    check("(27-63) 쓰고 나서 부르는 수신자 `tokW = nt; ITS(tokW).f()` — 수신자 주소 = 파라미터 nt(진입 저장값 tokW 아님)",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"]
          and alias_id(b, ra_) != (b["iqdebug"].get("tokW") or {}).get("id") and not errs,
          (ra_, b["iqdebug"].get("nt"), b["iqdebug"].get("tokW"), errs))
    b, inv, errs = run("readRecv", [A("nt")])
    ra_ = recv_of(b, "tokW.totalSupply()")
    # (gen24 B-2026-12-15-483) tokW 는 받는 쪽에만 읽혀 칸이 아니다(73 (2)) — 진입 저장값은 실행 환경 행(env receiver)의 별칭(탐침: a2 = 65538)
    check("(27-63) 음성: 부른 뒤에 쓰면 예전대로 진입 저장값 tokW(실행 환경 행 env receiver)",
          ra_ is not None and env_id(b, "tokW") is not None and alias_id(b, ra_) == env_id(b, "tokW")
          and (env_row(b, "tokW") or {}).get("env") == "receiver" and "tokW" not in b["iqdebug"] and not errs,
          (ra_, b["iqdebug"].get("nt"), env_row(b, "tokW"), errs))
    b, inv, errs = run("wroteViaCallee", [A("nt")])
    ra_ = recv_of(b, "nt.totalSupply()")
    check("(27-63) callee 안에서 쓴 뒤 부르는 수신자 `_setTokW(nt)` — 수신자 주소 = nt(callee 파라미터 치환을 따라감)",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"] and not errs,
          (ra_, b["iqdebug"].get("nt"), b["iqdebug"].get("tokW"), errs))
    b, inv, errs = run("wroteUnres", [A("nt"), U("k")])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 삼항으로 쓴 받는 쪽도 시작 식 하나라 이름이 있다 — 칸 ITS(k > 3 ? nt : msg.sender).totalSupply().
    #   값은 AST 규칙에서 내므로(27-15, 검증 61 절 2) 쓰인 tokW 는 풀지 않는다 — 주소 없음(DECISIONS 59 한계, 옛 기대와 같은 뜻: 진입 저장값 tokW 로
    #   풀지 않는다). 칸 키만 바뀐다(옛 키 ITS(tokW)…). D-1 뒤 통과
    # (gen24 B-2026-12-15-483) 키 글만 바뀜(설계 2.4·NAME_DEFECT §4-1) — 주소 없음(DECISIONS 59)은 그대로
    k_ = "(k > 3 ? nt : msg.sender).totalSupply()"
    x_ = {e["slot"]: e for e in b["externals"]}.get(k_) or {}
    ra_ = recv_of(b, k_)
    check("(27-63) 쓴 값이 삼항이면 칸 (k > 3 ? nt : msg.sender).totalSupply() — 행이 있고 수신자 주소는 없다(진입 tokW 로 풀지 않음)",
          ra_ is None and x_.get("slot") == k_ and not errs, (ra_, [e["slot"] for e in b["externals"]], errs))
    # (27-63 보정, VERIFY_I-2026-12-14-140) 갈래·반복 안의 쓰기는 별칭으로 남지 않는다 — 그 뒤(밖)·다른 갈래의 호출은 주소 없음
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층·4층: 갈래·반복 안의 쓰기 뒤(밖)는 합류에서 {tokW, nt} 라 이름 없음 — 칸 <?>.totalSupply()(ireturn_unnamed, 주소 없음).
    #   쓰기가 없는 다른 갈래(wroteThenElse 의 else)의 호출은 엔진 칸 ITS(tokW)…(그 길의 tokW = 진입 값). 수신자 주소는 생성기 AST 규칙(27-15·27-63 보정
    #   "다른 갈래의 호출은 주소 없음")이라 정하지 않는다 — 옛 기대 그대로(엔진 이름은 더 정밀하지만 값은 AST 규칙, 검증 61 절 2)
    for fn in ("wroteInBranch", "wroteInLoop"):
        b, inv, errs = run(fn, [A("nt"), U("k")])
        # (gen24 B-2026-12-15-483) v24 — 합류에서 {tokW, nt} 라 slot 식으로 적지 못함 → 자리 칸(DECISIONS 73 "이름을 slot 식으로 적지 못하면 소스 자리마다 slot
        #   하나이고 이름은 `<소스 호출 글>#<번호>` 다.", 73 (7)). 자리 글은 받는 쪽 형변환이 남는다(IRETURN_WHOLE_DESIGN 2.4 "형변환 `T(x)`(받는 쪽 형변환도 글에는
        #   남는다)") → ITS(tokW).totalSupply()#1, 값을 받는다(CASE_SCHEMA 12 행 "이 칸도 값을 받는다(I127 해결)"). 주소 없음 — IRETURN_WHOLE_HARNESS.md 106 행
        #   "← 이름 있는 행만", 111 행 "자리 번호 이름의 행(지금 `unnamed`)은 `call` 에 function·selector·returns 만 둔다." (27-63 보정 "주소 없음" 과 같은 뜻).
        #   tokW 의 실행 환경 행은 받는 쪽 뿌리라 env receiver(B-2026-12-15-482 (나) 고침 — 예전엔 "arg")
        x_ = {e["slot"]: e for e in b["externals"]}.get("ITS(tokW).totalSupply()#1") or {}
        check("(27-63 보정) %s — 갈래·반복 안 쓰기 뒤(밖)의 호출은 자리 칸 ITS(tokW).totalSupply()#1 — 값 있음·주소 없음" % fn,
              x_.get("site_named") is True and x_.get("value") is not None and "receiver_address" not in (x_.get("call") or {})
              and not any("<?>" in e["slot"] for e in b["externals"]) and not errs,
              ([e["slot"] for e in b["externals"]], x_, errs))
        check("(B-482 나) %s — 받는 쪽 뿌리 tokW 의 실행 환경 행 역할 = receiver" % fn,
              (env_row(b, "tokW") or {}).get("env") == "receiver", env_row(b, "tokW"))
    b, inv, errs = run("wroteThenElse", [A("nt"), U("k")])
    # (gen24 B-2026-12-15-483) 키 tokW.totalSupply()(설계 2.4·NAME_DEFECT §4-1) — 주소 없음(27-63 보정)은 그대로. tokW 실행 환경 행 역할 = receiver(B-482 (나))
    ra_ = recv_of(b, "tokW.totalSupply()")
    check("(27-63 보정) wroteThenElse — 다른 갈래의 호출은 칸 tokW.totalSupply(), 수신자 주소 없음(nt·진입 tokW 어느 쪽으로도 풀지 않음)",
          ra_ is None and "tokW.totalSupply()" in {e["slot"] for e in b["externals"]} and not errs,
          (ra_, [e["slot"] for e in b["externals"]], errs))
    check("(B-482 나) wroteThenElse — 받는 쪽 뿌리 tokW 의 실행 환경 행 역할 = receiver",
          (env_row(b, "tokW") or {}).get("env") == "receiver", env_row(b, "tokW"))
    # (27-63 v3) 별칭은 만든 자리에서 오른쪽 값을 푼다 — 사슬(ArthController.setETHGMUOracle 꼴)과 그 뒤 오른쪽 변수 다시 쓰기
    b, inv, errs = run("wroteChain", [A("nt")])
    ra_ = recv_of(b, "nt.totalSupply()")
    check("(27-63 v3) 사슬 `cfgW = nt; tokW = cfgW; ITS(tokW).f()` — 수신자 주소 = nt(진입 cfgW·tokW 아님)",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"] and not errs, (ra_, b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("wroteStale", [A("nt")])
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 칸 ITS(cfgW).totalSupply()(옛 키 ITS(tokW)…) — 주소 = 진입 cfgW 는 그대로. D-1 뒤 통과
    # (gen24 B-2026-12-15-483) 키 cfgW.totalSupply()(설계 2.4·NAME_DEFECT §4-1) — 주소 = 진입 cfgW 그대로(탐침: a2 = 65538 = cfgW 칸)
    ra_ = recv_of(b, "cfgW.totalSupply()")
    check("(27-63 v3) `tokW = cfgW; cfgW = nt;` — 수신자 = 진입 cfgW(뒤의 cfgW 쓰기는 이미 정한 tokW 를 바꾸지 않는다)",
          ra_ is not None and alias_id(b, ra_) == (b["iqdebug"].get("cfgW") or {}).get("id") and not errs,
          (ra_, b["iqdebug"].get("cfgW"), b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("wroteInBranchUse", [A("nt"), U("k")])
    ra_ = recv_of(b, "nt.totalSupply()")
    check("(27-63 보정) 같은 갈래 안에서 쓰고 부르면 그 쓰기가 지배한다 — 수신자 주소 = nt",
          ra_ is not None and alias_id(b, ra_) == b["iqdebug"]["nt"]["id"] and not errs, (ra_, b["iqdebug"].get("nt"), errs))
    b, inv, errs = run("amb2Like", [U("i")])
    ex = {x["slot"]: x for x in b["externals"]}
    MC.annotate_unfilled(b)
    ru = sorted(u["slot"] for u in b["unfilled"] if u.get("code") == "receiver_unresolved")
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 다시 쓰인 지역 t·u 의 두 자리는 이름 없는 칸 하나 <?>.totalSupply()(자리 2, 값 없음 — ireturn_unnamed). 값 있는 못 푼
    #   행이 없으므로 receiver_unresolved 는 없다. 푼 행은 캐스트를 뺀 키 ITS(provG).totalSupply()(설계 13 절, 옛 키 ITS(address(provG))…)
    # (gen24 B-2026-12-15-483) v24 — 이름 없는 자리끼리는 합치지 않는다(IRETURN_WHOLE_DESIGN 2.3-1 "이름 없는 자리끼리는 글이 같아도 합치지 않는다.") → 자리 칸 둘
    #   ITS(t).totalSupply()#1·ITS(u).totalSupply()#1(글이 달라 둘 다 #1 — 2.4 "k 는 같은 글을 가진 이름 없는 자리(호출식) 가운데의 차례다"), 둘 다 값 있음·주소 없음
    #   (IRETURN_WHOLE_HARNESS.md 106·111 행). 푼 행 키는 provG.totalSupply()(설계 2.4). receiver_unresolved 없음은 그대로
    sn2 = [ex.get(k) or {} for k in ("ITS(t).totalSupply()#1", "ITS(u).totalSupply()#1")]
    check("(사) 음성: 다시 쓰인 지역 t·u 받는 쪽은 자리 칸 둘 ITS(t)…#1·ITS(u)…#1(값 있음·주소 없음) — receiver_unresolved 없음, 푼 행 provG.totalSupply() 는 남는다",
          not ru and all(x.get("site_named") is True and x.get("value") is not None and "receiver_address" not in (x.get("call") or {}) for x in sn2)
          and not any("<?>" in k for k in ex) and "provG.totalSupply()" in ex,
          ({k: (x.get("value"), ra(k)) for k, x in ex.items()}, ru))
    # (2026-12-14 사용자 결정 "A: 빈 저장 칸을 0으로 보고 맞춤 (Recommended)", LOG_impl I-116 (가), DECISIONS 27-55 (다) 예외)
    b, inv, errs = run("xferLike", [U("id")])
    MC.annotate_unfilled(b)
    z = zr(b)
    av = lambda k: (b["iqdebug"].get(k) or {}).get("id")
    snd = av("msg.sender")
    own = [k for k in b["iqdebug"] if k.startswith("ownG[")]
    app = [k for k in b["iqdebug"] if k.startswith("apprG[")]
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 1층(DECISIONS 55): opG[o][sp] 는 시작 이름 칸 opG[ownG[id]][msg.sender] 가 되어
    #   생성기 빈칸 행(opG whole_mapping)·unfilled_zero 가 없다. 옛 기대는 "빈칸 opG 를 false 로 번역해 z3 changed".
    check("(I-116 가) ERC721 _isApprovedOrOwner 꼴: `sp == o || apprG[id] == sp || opG[o][sp]` — opG 는 엔진 칸 opG[ownG[id]][msg.sender] "
          "(빈칸 행·unfilled_zero 없음), 세 원자 번역, 앞 두 원자 중 하나를 맞춘다",
          "opG[ownG[id]][msg.sender]" in b["iqdebug"] and not [u for u in b["unfilled"] if u.get("slot", "").startswith("opG")]
          and not z.get("unfilled_zero") and z.get("soft_total") == z.get("soft_sat") == 2
          and not [u for u in z.get("untranslated", []) if u["kind"] == "require"]
          and snd is not None and snd in [av(k) for k in own + app] and not errs,
          (z, {k: av(k) for k in own + app}, snd, sorted(b["iqdebug"]), errs))
    b, inv, errs = run("callIdx", [U("v"), U("i")])
    MC.annotate_unfilled(b)
    z = zr(b)
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 1층: index 안의 호출(`dG[_pickG(i)]`)은 시작 이름 칸 dG[i > 2 ? msg.sender : address(this)] 이 되어
    #   생성기 빈칸 행이 없다. 그 검사는 삼항 키라 z3_kind 로 남는다(27-55 (마)의 정한 사유). 옛 기대는 "빈칸 행 dG, unfilled_zero 뿌리 dG".
    check("(I-116 가) index 안에 호출이 있는 키(`dG[_pickG(i)]`)는 엔진 칸 dG[i > 2 ? msg.sender : address(this)] — 빈칸 행 없음, 검사는 z3_kind, v == 7 로 통과",
          "dG[i > 2 ? msg.sender : address(this)]" in b["iqdebug"] and not [u for u in b["unfilled"] if u.get("slot", "").startswith("dG")]
          and [w_ for u in z.get("untranslated", []) for w_ in u["why"]] == ["z3_kind"] and ival(b, "v") == 7 and not errs,
          (z, ival(b, "v"), sorted(b["iqdebug"]), [(u.get("slot"), u.get("code")) for u in b["unfilled"]], errs))
    b, inv, errs = run("soloLike", [U("id")])
    z = zr(b)
    check("(I-116 가) 음성: `&&`·`||` 밖의 같은 원자(require(isAllG(o, sender)) 하나)는 0 으로 바꾸지 않는다 — untranslated 로 남음",
          not z.get("unfilled_zero") and [u for u in z.get("untranslated", []) if u["kind"] == "require"], z)
    # (I-117, VERIFY_I-2026-12-14-116 보정) 27-61 조건마다 음성 하나 — 각자 그 조건만 끈 돌연변이에서 unfilled_zero 가 생긴다(runlogs/I-2026-12-14-117/mut117.py)
    def zneg(fn, params, root, extra, why):
        b, inv, errs = run(fn, params)
        MC.annotate_unfilled(b)
        z = zr(b)
        # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 1층: 반복마다 바뀌는 키는 시작 이름이 하나로 정해지지 않아 빈칸 행 이름이 뿌리(usedG·pgG·cgG)다
        gen = [u for u in b["unfilled"] if (u.get("slot", "") == root or u.get("slot", "").startswith(root + "[")) and u.get("by") == "generator"]
        check("(I-117) 음성: %s — 생성기 빈칸 행(%s)이 있어도 0 으로 보지 않는다(untranslated 로 남음)" % (why, root),
              gen and not z.get("unfilled_zero") and [u for u in z.get("untranslated", []) if u["kind"] == "require"] and extra(b) and not errs,
              (z, [(u.get("slot"), u.get("code"), u.get("by")) for u in b["unfilled"]], errs))
    zneg("loopUse", [U("v")], "usedG", lambda b: True, "① 둘러싼 반복 안에서 같은 뿌리를 쓴다(`require(v == 7 || !usedG[k]); usedG[k] = true;`)")
    # (I-118, VERIFY_I-2026-12-14-117 보정) 반복 안 쓰기는 뿌리 수준 — 검사 뒤 storage 포인터·callee 안 쓰기도 둘째 회차에서는 "전"
    zneg("loopPtr", [U("v")], "pgG", lambda b: True, "①′ 둘러싼 반복 안, 검사 뒤 storage 포인터로 같은 뿌리를 쓴다(`PG storage p = pgG[k]; p.u = true;`)")
    zneg("loopCall", [U("v")], "cgG", lambda b: True, "①″ 둘러싼 반복 안, 검사 뒤 callee 가 같은 뿌리를 쓴다(`_markG(k)` → `cgG[k] = true`)")
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 3층: 앞에서 쓴 뒤 읽는 자리는 입력이 아니라 wbG 칸·빈칸 행이 없다 — 검사는 written_before 로 남는다(27-57 (다)).
    #   옛 기대는 "생성기 빈칸 행 wbG 가 있어도 0 으로 보지 않는다".
    b, inv, errs = run("wroteBefore", [U("v"), U("i")])
    MC.annotate_unfilled(b)
    z = zr(b)
    check("(I-117) 음성: ② 그 자리 전에 같은 뿌리를 쓴다(`wbG[_pickU(i)] = true`) — wbG 칸·빈칸 행 없음, 검사는 written_before, 0 으로 보지 않는다",
          not [k for k in b["iqdebug"] if k.startswith("wbG")] and not [u for u in b["unfilled"] if u.get("slot", "").startswith("wbG")]
          and not z.get("unfilled_zero") and [w_ for u in z.get("untranslated", []) for w_ in u["why"]] == ["written_before"] and not errs,
          (z, sorted(b["iqdebug"]), [(u.get("slot"), u.get("code")) for u in b["unfilled"]], errs))
    zneg("placedRoot", [U("v"), U("i")], "plG", lambda b: "plG[3]" in b["iqdebug"], "③ 같은 뿌리 아래 케이스에 놓인 칸(plG[3])이 있다")
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) 1층: 키 dmG[_pickU(i)] 는 시작 이름 배열 칸 dmG[i > 1 ? i : block.number] 이 되어 빈칸 행이 없다.
    #   검사는 삼항 키라 z3_kind 로 남는다(27-55 (마)). 옛 기대는 "생성기 빈칸 행 dmG 가 있어도 0 으로 보지 않는다".
    b, inv, errs = run("dynArr", [U("v"), U("i")])
    MC.annotate_unfilled(b)
    z = zr(b)
    check("(I-117) 음성: ④ 경로가 동적 배열 원소를 지난다(`dmG[k][0]`) — 엔진 배열 칸 dmG[i > 1 ? i : block.number], 빈칸 행 없음, 검사는 z3_kind, 0 으로 보지 않는다",
          [k for k in b["iqdebug"] if k.startswith("dmG[i > 1 ? i : block.number][")]
          and not [u for u in b["unfilled"] if u.get("slot", "").startswith("dmG")]
          and not z.get("unfilled_zero") and [w_ for u in z.get("untranslated", []) for w_ in u["why"]] == ["z3_kind"] and not errs,
          (z, sorted(b["iqdebug"]), [(u.get("slot"), u.get("code")) for u in b["unfilled"]], errs))
    zneg("toolRow", [U("v"), U("i")], "sG", lambda b: [u for u in b["unfilled"] if u.get("slot") == "sG[1].s" and u.get("by") == "tool"],
         "⑤ 같은 뿌리 아래 도구 빈칸 행(sG[1].s dynamic_bytes)이 있다")
    b, inv, errs = run("mockOr", [U("v")])
    MC.annotate_unfilled(b)
    z = zr(b)
    check("(I-116 가) 음성: mock 이 정하는 외부 반환 빈칸(`v == 7 || INV(p).go()`, 비-view 반환)은 0 으로 보지 않는다 — untranslated 로 남음",
          not z.get("unfilled_zero") and [u for u in z.get("untranslated", []) if u["kind"] == "require"]
          and [u.get("code") for u in b["unfilled"] if "go()" in u.get("slot", "")] == ["nonview_return"],
          (z, [(u.get("slot"), u.get("code")) for u in b["unfilled"]]))
    b, inv, errs = run("closeLike", [U("id")])
    ek = [k for k in b["iqdebug"] if k.startswith("linesG[") and k.endswith(".closed")]
    check("(마) 동적 배열 원소 필드(`linesG[id].closed == false`) — 묶인 index(id = 0)로 원소 칸 linesG[0].closed = false, 다른 원소는 그대로",
          ival(b, "id") == 0 and bv(b, "linesG[0].closed") == "false" and "linesG[0].closed" in b["base_point"]["centers"]
          and [k for k in ek if k != "linesG[0].closed" and bv(b, k) != "true"] == [] and not errs,
          (ival(b, "id"), {k: bv(b, k) for k in ek}, errs))
    b1, _i, _e = run("claimLike", [])
    b2, _i, _e = run("claimLike", [])
    strip = lambda z: {k: v for k, v in z.items() if k != "ms"}
    check("결정성: 같은 함수를 두 번 — z3 기록(ms 제외)·입력 값이 같다",
          strip(zr(b1)) == strip(zr(b2)) and b1["iqdebug"] == b2["iqdebug"], (zr(b1), zr(b2)))
    # (VERIFY 정정 (사)) 상한은 결정적(rlimit·호출 수)뿐이라 기계 부하와 무관해야 한다 — CPU 를 쓰는 다른 프로세스 둘을 띄운 채 다시
    import subprocess
    burn = [subprocess.Popen([sys.executable, "-c", "import time\nt = time.time()\nwhile time.time() - t < 90:\n    pass"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _i2 in range(2)]
    try:
        b3, _i, _e = run("claimLike", [])
        t3, _i, _e = run("tribeLike", [{"name": "v", "type": "uint256"}])
    finally:
        for x in burn:
            x.kill()
            x.wait()
    t1, _i, _e = run("tribeLike", [{"name": "v", "type": "uint256"}])
    check("결정성(부하 아래): 다른 프로세스 둘이 CPU 를 쓰는 동안에도 claimLike·tribeLike 의 z3 기록·입력 값이 같다",
          zr(b3) == zr(b1) and b3["iqdebug"] == b1["iqdebug"] and zr(t3) == zr(t1) and t3["iqdebug"] == t1["iqdebug"],
          (zr(b3), zr(t3)))
    # (2026-12-13 사용자 결정 "넓히자", LOG_impl I-103) 비교 쪽 지역 값 별칭 — 양성(상수·진입 이름끼리·msg.sender 키)·음성(비교 전 재대입·복합 대입)
    b, inv, errs = run("locConst", [{"name": "a", "type": "address"}])
    c = b["base_point"]["centers"].get("balL[a]") or {}
    check("locConst: uint x = balL[a]; if (x == 0) return → balL[a] = 1(조기 return 회피, via_local)",
          c.get("via_local") and b["iqdebug"]["balL[a]"]["lo"] == "1" and not errs, (c, b["iqdebug"].get("balL[a]"), errs))
    b, inv, errs = run("locMsg", [])
    c = b["base_point"]["centers"].get("balL[msg.sender]") or {}
    rv = {v["slot"]: v for v in b["range"]["vars"]}
    check("locMsg: require(x > 100), x = balL[msg.sender] → 101, 기준 B 가 걸침을 본다",
          c.get("via_local") and b["iqdebug"]["balL[msg.sender]"]["lo"] == "101"
          and (rv.get("balL[msg.sender]") or {}).get("boundary", {}).get("crosses_w1") and not b["range"]["criterion_b"]["violations"],
          (c, b["iqdebug"].get("balL[msg.sender]"), rv.get("balL[msg.sender]")))
    b, inv, errs = run("locPair", [{"name": "a", "type": "address"}, {"name": "amt", "type": "uint256"}])
    uw = b["base_point"]["unmatched_why"]
    check("locPair: require(bal >= amt) — 진입 이름끼리 비교로 풀린다(slot_vs_slot, not_direct 아님)",
          uw.get("slot_vs_slot") and not uw.get("not_direct"), uw)
    b, inv, errs = run("locStraight", [{"name": "a", "type": "address"}])
    c = b["base_point"]["centers"].get("balL[a]") or {}
    check("locStraight: x = _getB(a)(갈래 없는 getter) → balL[a] = 51, via_local",
          c.get("via_local") and b["iqdebug"]["balL[a]"]["lo"] == "51", (c, b["iqdebug"].get("balL[a]")))
    for fn, why in (("locReassign", "x = 5 재대입"), ("locCompound", "x += 1 복합 대입"), ("locLoop", "같은 반복 안의 x--(검사보다 뒤)"),
                    ("locBranchy", "갈래 있는 callee(_getBr)의 마지막 return 을 값 별칭으로 쓰는")):
        b, inv, errs = run(fn, [{"name": "a", "type": "address"}])
        check("%s: 비교 전 %s → 풀지 않는다(not_direct, balL[a] 기준점 없음)" % (fn, why),
              "balL[a]" not in b["base_point"]["centers"] and b["base_point"]["unmatched_why"].get("not_direct"), b["base_point"])
    b, inv, errs = run("g", [{"name": "n", "type": "uint256"}])
    fx = {x["slot"]: x["kind"] for x in b["range"].get("index_fixed") or []}
    check("g: 반복 상한 n 은 폭 0 고정(loop_bound)", fx.get("n") == "loop_bound" and "n" not in {v["slot"] for v in b["range"]["vars"]}, b["range"])
    b, inv, errs = run("h", [{"name": "i", "type": "uint256"}])
    fx = {x["slot"]: x["kind"] for x in b["range"].get("index_fixed") or []}
    check("h: 배열 index i 는 폭 0 고정(array_index)", fx.get("i") == "array_index", b["range"])
    b, inv, errs = run("cap", [{"name": "x", "type": "uint256"}])
    rv = {v["slot"]: v for v in b["range"]["vars"]}
    check("cap: require(x > 1000) → x = 1001, w1 [1000,1002] 가 경계를 걸침",
          b["iqdebug"]["x"]["lo"] == "1001" and rv["x"]["bounds"]["1"] == [1000, 1002] and rv["x"]["boundary"]["crosses_w1"], rv.get("x"))
    b, inv, errs = run("wb", [{"name": "x", "type": "uint256"}])
    check("wb: 조건 앞에서 쓰인 칸(x = x + 5)은 기준점을 정하지 않는다(written_before)",
          "x" not in b["base_point"]["centers"] and b["base_point"]["unmatched_why"].get("written_before"), b["base_point"])
    b, inv, errs = run("mg", [{"name": "a", "type": "uint256"}, {"name": "c", "type": "uint256"}])
    mv = b["base_point"].get("moved") or {}
    md = {x["slot"] for x in b["range"]["criterion_b"].get("moved_for_distinct") or []}
    check("mg: 같은 if (t != 0) 을 지나 둘 다 1 이 되던 a·c — 나중 칸 c 를 2 로 옮겨 lk[a]·lk[c] 가 다른 칸(27-39), 유효 케이스",
          inv is None and b["iqdebug"]["a"]["lo"] == "1" and b["iqdebug"]["c"]["lo"] == "2" and mv.get("c", {}).get("to") == 2
          and not b.get("same_cell"), (inv, b["iqdebug"].get("a"), b["iqdebug"].get("c"), mv, b.get("same_cell")))
    fxm = {x["slot"] for x in b["range"].get("index_fixed") or []}
    check("mg: 옮긴 칸은 판단 기준 B 위반이 아니다 — 범위 변수면 moved_for_distinct, 아니면 폭 0 고정(여기선 정수 mapping 키라 고정)",
          ("c" in md or "c" in fxm) and not b["range"]["criterion_b"]["violations"], (b["range"]["criterion_b"], sorted(fxm)))
    for fn, params, key, why in (("loopStruct", [], "cnt", "struct 생성식 P({n: cnt}) 을 지난 반복 상한"),
                                 ("arrExpr", [{"name": "m", "type": "uint256"}], "m", "지역 변수 식(last = m - 1)을 지난 배열 index"),
                                 ("mkey", [{"name": "u", "type": "address"}], "catOf[u]", "callee 파라미터를 지난 정수 mapping 키"),
                                 ("addTok", [{"name": "to", "type": "address"}, {"name": "tid", "type": "uint256"}], "bals[to]",
                                  "대입 왼쪽 index(owned[to][length] = …)와 호출 반환(length = _balOf(to))을 지난"),
                                 ("remTok", [{"name": "from", "type": "address"}], "bals[from]",
                                  "식 안의 호출(last = _balOf(from) - 1)을 지난")):
        b2, _inv, _e = run(fn, params)
        fx = {x["slot"]: x["kind"] for x in b2["range"].get("index_fixed") or []}
        check("%s: %s %s 는 폭 0 고정(VERIFY_I-54 지적, 27-31 (다))" % (fn, why, key),
              key in fx and key not in {v["slot"] for v in b2["range"]["vars"]}, b2["range"])
        rein = [x.get("path") for x in (b2.get("state") or []) + [f for pr in b2.get("params") or [] for f in pr.get("fields") or []]
                if x.get("reinstantiate")]
        check("%s: index 출처가 폭 0 이면 reinstantiate 행이 없다" % fn, not rein, rein)
    # (2026-12-12, DECISIONS 27-40 — LOG_impl I-61) completeness 판정 보강
    def codes_of(body):
        return {u["slot"]: (MC.classify_unfilled(u["reason"])[0], bool(u.get("write_only"))) for u in body.get("unfilled") or []}
    b3, _i, _e = run("nv", [{"name": "a", "type": "address"}])
    check("nv: 결과를 쓰는 비-view 외부 호출 minter.mint() → 빈칸 nonview_return", codes_of(b3).get("minter.mint()", ("",))[0] == "nonview_return",
          codes_of(b3))
    b3, _i, _e = run("ll", [{"name": "to", "type": "address"}])
    cs3 = {c for c, _w in codes_of(b3).values()}
    check("ll: 결과를 쓰는 저수준 call → lowlevel_result(빈칸), value 전송은 빈칸 행이 아니다(27-46 — 케이스 unsupported eth_transfer)",
          "lowlevel_result" in cs3 and "value_transfer_balance" not in cs3, codes_of(b3))
    eth = lambda fn: sorted(x["kind"] for x in walk_of(BP_SRC, "BP", fn).value_transfers)
    check("ll: Walk 가 ETH 전송 call{value: 1} 을 기록(eth_transfer)", eth("ll") == ["call_value"], eth("ll"))
    b3, _i, _e = run("gl", [])
    check("gl: gasleft() → 빈칸 gasleft", any(c == "gasleft" for c, _w in codes_of(b3).values()), codes_of(b3))
    b3, _i, _e = run("wonly", [{"name": "k", "type": "uint256"}])
    wo_rows = [k for k, (c, w) in codes_of(b3).items() if w]
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) DECISIONS 56: 쓰기만 하는 변수의 시작값은 모름(⊤) — 입력이 아니므로 wo[t] 는 칸도 빈칸 행도 없다.
    #   옛 기대는 "wo[t] 빈칸 행이 write_only". 읽는 wo[k] 는 칸이다.
    check("wonly: 쓰기만 하는 wo[t] 는 칸·빈칸 행이 없다(DECISIONS 56), 읽는 wo[k] 는 칸",
          not wo_rows and "wo[t]" not in codes_of(b3) and "wo[t]" not in b3["iqdebug"] and "wo[k]" in b3["iqdebug"], (codes_of(b3), sorted(b3["iqdebug"])))
    b3, _i, _e = run("selfBal", [])
    check("selfBal: address(this).balance 칸 값이 context 에도 실린다(하네스가 대상 잔고를 놓는다)",
          "address(this).balance" in b3["iqdebug"] and "address(this).balance" in b3["context"], (sorted(b3["iqdebug"]), b3["context"]))
    b3, _i, errs3 = run("mcopy", [{"name": "id", "type": "uint256"}])
    ek = [x["entry_key"] for x in b3.get("entry_keyed") or [] if x["slot"].startswith("sc[")]
    # (v23 사본, 검증 승인 2026-12-23, LOG_impl I-218 이어서 45 6 절) StartFlow 가 memory 복사본 키를 시작 이름으로 적어(mem_copy_keys) 칸 이름 자체가 sc[lk2[id].e] 다 —
    #   진입 키 채움(entry_keyed)이 필요 없다. 옛 기대는 "entry_keyed 의 진입 키 sc[lk2[id].e]".
    check("mcopy: memory 복사본 index(sc[l.e])는 엔진 칸 sc[lk2[id].e] 그대로(entry_keyed 없음, 27-40 (마)의 목적)",
          not ek and "sc[lk2[id].e]" in b3["iqdebug"], (ek, sorted(b3["iqdebug"]), codes_of(b3)))
    check("mcopy: 엔진이 그 키 입력을 받는다", not errs3, errs3)
    b3, _i, _e = run("g", [{"name": "n", "type": "uint256"}])
    fx3 = {x["slot"]: x for x in b3["range"].get("index_fixed") or []}
    check("g: 반복 상한 n 의 값은 3(27-40 (바)), 사유는 목록(kinds)",
          b3["iqdebug"]["n"]["lo"] == "3" and "loop_bound" in (fx3.get("n") or {}).get("kinds", [(fx3.get("n") or {}).get("kind")]),
          (b3["iqdebug"].get("n"), fx3.get("n")))
    # (2026-12-12, DECISIONS 27-43 — VERIFY_B-38)
    b4, _i, errs4 = run("feeOnly", [])
    sa = b4.get("sender")
    check("feeOnly: require(OWNER_C == msg.sender)(상수 주소) → sender 를 그 주소로(케이스 sender 별칭·IQDebug msg.sender 같은 id)",
          sa and int(b4["addresses"][sa]["hex"], 16) == 0x1234 and b4["iqdebug"]["msg.sender"]["id"] == 0x1234, (sa, b4["iqdebug"].get("msg.sender")))
    check("feeOnly: 엔진이 입력을 받는다", not errs4, errs4)
    b4, _i, errs4 = run("lenChk", [])
    ks = sorted(k for k in b4["iqdebug"] if k.startswith("vals["))
    check("lenChk: require(vals.length > 4) → 원소 5 개(길이 기준점 5)", len(ks) == 5 and b4["base_point"]["array_len"].get("vals") == 5, (ks, b4["base_point"].get("array_len")))
    check("lenChk: 엔진이 입력을 받는다", not errs4, errs4)
    check("dep: 고수준 외부 호출의 value 옵션(wt.deposit{value: amt}) → ETH 전송 opt_value", eth("dep") == ["opt_value"], eth("dep"))
    check("zeroSend: callee 파라미터 v 가 이 호출 지점에서 리터럴 0 → ETH 전송 아님", eth("zeroSend") == [], eth("zeroSend"))
    check("nzSend: 같은 callee, v = 파라미터 a → ETH 전송", eth("nzSend") == ["call_value"], eth("nzSend"))
    check("yulSend: Yul call(gas(), to, a, …) → yul_call", eth("yulSend") == ["yul_call"], eth("yulSend"))
    check("yulZero: Yul call 의 value 리터럴 0 → 아님", eth("yulZero") == [], eth("yulZero"))
    check("kill: selfdestruct(to) → selfdestruct", eth("kill") == ["selfdestruct"], eth("kill"))
    # (2026-12-12 사용자 결정, 27-46 덧붙임) new C{value: v}() · new C{salt: s, value: v}() = ETH 전송 new_value
    ethn = lambda fn: sorted(x["kind"] for x in walk_of(NEWV_SRC, "NK", fn).value_transfers)
    check("mk: new Kid{value: v}() → new_value", ethn("mk") == ["new_value"], ethn("mk"))
    check("mkSalt: new Kid{salt: s, value: v}() → new_value", ethn("mkSalt") == ["new_value"], ethn("mkSalt"))
    check("mkZero: new Kid{value: 0}() → 아님", ethn("mkZero") == [], ethn("mkZero"))
    check("mkZeroVia: callee 파라미터 v 가 이 호출 지점에서 리터럴 0 → 아님", ethn("mkZeroVia") == [], ethn("mkZeroVia"))
    check("mkVia: 같은 callee, v = 파라미터 a → new_value", ethn("mkVia") == ["new_value"], ethn("mkVia"))
    check("mkSaltOnly: new Kid{salt: s}() (value 없음) → 아님", ethn("mkSaltOnly") == [], ethn("mkSaltOnly"))
    # (2026-12-12, D10 getter 펼치기·VERIFY_B-38 길이 묶음)
    b5, _i, errs5 = run("gp", [{"name": "amt", "type": "uint256"}, {"name": "tid", "type": "uint256"}])
    iq5 = b5["iqdebug"]
    check("gp: 직선 getter 펼치기 — !isPausedG() → pausedG=false, amt > thresholdG()(pure 100) → amt=101, ownerOfG(tid)(지역 반환) == msg.sender → ownersG[tid] = sender",
          iq5.get("pausedG", {}).get("v") == "false" and iq5["amt"]["lo"] == "101"
          and iq5.get("ownersG[tid]", {}).get("id") == iq5["msg.sender"]["id"],
          (iq5.get("pausedG"), iq5.get("amt"), iq5.get("ownersG[tid]"), iq5.get("msg.sender")))
    check("gp: 엔진이 입력을 받는다", not errs5, errs5)
    b5, _i, _e = run("gb", [{"name": "amt", "type": "uint256"}])
    check("gb: 분기 있는 getter(branchyG)는 펼치지 않는다 — amt 는 기준점 없음",
          "amt" not in b5["base_point"]["centers"] and "amt" in b5["iqdebug"], b5["base_point"]["centers"].get("amt"))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    b5, _i, errs5 = run("arity", [{"name": "xs", "type": "uint256[]"}, {"name": "ys", "type": "uint256[]"}])
    nx = len([k for k in b5["iqdebug"] if k.startswith("xs[")])
    ny = len([k for k in b5["iqdebug"] if k.startswith("ys[")])
    check("arity: xs.length == ys.length 로 묶인 배열은 같은 길이 — xs.length != 0 → 둘 다 원소 1 개",
          nx == ny == 1 and b5["base_point"]["array_len"] == {"xs": 1, "ys": 1}, (nx, ny, b5["base_point"]["array_len"]))
    check("arity: 엔진이 입력을 받는다", not errs5, errs5)
    check("B0: case 하나·variant 없음 형식(build_case 반환이 몸통 하나)", isinstance(b, dict) and "variant" not in b, sorted(b)[:5])


KR_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract KR {
    struct V {
        uint256 a;
        uint256 e;
    }
    mapping(uint256 => uint256) pts;
    mapping(uint256 => V) vs;
    uint256 epoch;
    uint256 out;
    function plain() external {
        V memory v = V(0, epoch);
        out = pts[v.e];
    }
    function afterInc() external {
        V memory v = V(0, epoch);
        v.e += 1;
        out = pts[v.e];
    }
    function afterPP() external {
        V memory v = V(0, epoch);
        v.e++;
        out = pts[v.e];
    }
    function copyInc(uint256 id) external {
        V memory v = vs[id];
        out = pts[v.a];
        v.a += 1;
        out = pts[v.e] + pts[v.a];
    }
}"""


def alias_write_part():
    """(2026-12-13, LOG_impl I-101, VERIFY_B-2026-12-13-138 §2-4) memory 필드를 `+=`·`++` 로 바꾼 뒤의 키는 옛 별칭으로 풀지 않는다(27-40 (마))."""
    print("[memory 필드 별칭 — 쓰기 뒤 끊기]")
    kr = {fn: walk_of(KR_SRC, "KR", fn) for fn in ("plain", "afterInc", "afterPP", "copyInc")}
    check("plain: struct 생성식 V(0, epoch) 의 필드 — pts[v.e] → pts[epoch]",
          kr["plain"].key_resolved.get("pts[v.e]") == {"pts[epoch]"}, kr["plain"].key_resolved)
    check("afterInc: v.e += 1 뒤의 pts[v.e] 는 풀지 않는다", "pts[v.e]" not in kr["afterInc"].key_resolved and "pts[v.e]" in kr["afterInc"].read_paths, kr["afterInc"].key_resolved)   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    check("afterPP: v.e++ 뒤의 pts[v.e] 는 풀지 않는다", "pts[v.e]" not in kr["afterPP"].key_resolved and "pts[v.e]" in kr["afterPP"].read_paths, kr["afterPP"].key_resolved)   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    check("copyInc: 쓰기 전 pts[v.a] 는 vs[id].a, 다른 필드 pts[v.e] 는 그대로 vs[id].e",
          kr["copyInc"].key_resolved.get("pts[v.a]") == {"pts[vs[id].a]"} and kr["copyInc"].key_resolved.get("pts[v.e]") == {"pts[vs[id].e]"},
          kr["copyInc"].key_resolved)


def by_part():
    """(2026-12-10, d2-a.6) 빈 칸 사유 → code·by 분류표 — 생성기·엔진이 내는 사유 문구가 모두 표에 있다."""
    print("[빈 칸 code·by 분류]")
    samples = {
        "동적 bytes·string 은 IQDebug 입력 형식이 없다(이번 판 범위 밖)": ("dynamic_bytes", "tool"),
        "storage 참조 파라미터의 후보 위치가 없다": ("storage_ref_no_location", "tool"),
        "엔진이 입력을 거부(index_var_range): 디버그 입력 `x`": ("engine_rejected", "tool"),
        "location 값은 IQDebug 입력 형식이 없다": ("no_input_format", "tool"),
        "index 가 함수 지역변수라 진입 시점 값이 없다": ("local_index", "generator"),
        "index 에 함수 호출이 있어 진입 시점에 칸을 정할 수 없다": ("call_index", "generator"),
        "index 가 반복 변수다 — 반복 값마다 구체 키로 입력한다(loopIndex)": ("loop_index", "generator"),
        "mapping 전체 슬롯 — 어떤 키를 쓸지 진입 시점에 알 수 없다": ("whole_mapping", "generator"),
        "반복 끝 값(n)을 이 케이스 입력으로 정할 수 없다": ("loop_bound_unknown", "generator"),
        "반복 키 12 개 중 앞 8 개만 채운다": ("loop_cap", "generator"),
        "반복 키의 index 가 이 케이스의 칸이 아니다": ("loop_key_not_case_slot", "generator"),
        "외부 반환값 칸이 서로 다른 인자의 호출을 덮는다 — 값 하나로 줄 수 없어 비운다(⊤)": ("ireturn_varying_args", "tool"),
        "컨트랙트 타입 수신자의 외부 호출 — 그 인스턴스 상태·반환은 입력 칸이 없다(⊤, K.get view)": ("contract_receiver_return", "tool"),
        "정적 배열 원소 10 개 중 앞 8 개만 채운다": ("static_array_cap", "generator"),
        "internal 대상의 calldata 직접 읽기 — 감싸개 호출의 calldata 는 원래 외부 입구와 달라 입력 칸이 없다(⊤, 27-62)": ("calldata_read", "tool"),
    }
    for r, want in samples.items():
        got = MC.classify_unfilled(r)
        check("%s → %s" % (r[:30], want), got == want, got)
    check("모르는 사유 → (unknown, None)", MC.classify_unfilled("새 사유") == ("unknown", None))


SELF_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
interface IT {
    function decimals() external view returns (uint8);
}
interface IU {
    function underlying() external view returns (address);
}
interface IP {
    function pay(uint256 a) external returns (uint256);
}
contract S {
    uint256 public bal;
    uint256 public t1;
    IU[] public us;
    function pay(uint256 a) public returns (uint256) {
        require(bal >= a, "low");
        bal -= a;
        return a;
    }
    function meta(IU u) internal view returns (uint8) {
        IU v = u;
        return IT(v.underlying()).decimals();
    }
    function loopCallRecv() public view returns (uint256 s) {
        for (uint256 i = 0; i < us.length; i++) {
            s += meta(us[i]);
        }
    }
    function oneCallRecv() public view returns (uint8) {
        return IT(us[0].underlying()).decimals();
    }
    function selfPay() public {
        IP(address(this)).pay(5);
        t1 = 1;
    }
}
"""


def selfcast_part():
    """(2026-12-16 사용자 결정 "생성기 고침"·"엔진 고침", DECISIONS 27-66·D2-47 — LOG_impl I-157, d2-b.17) (가) 외부 호출 키 = 엔진 IReturn 키 규칙
    (수신자에 형변환 아닌 호출 → IFace().f()), 반복 판정이 지역 값 별칭·callee 파라미터를 따라간다(tv6 CompoundLens.cTokenMetadataAll 꼴).
    (나) 자기 캐스트 `I(address(this)).f()` = this.f() — 외부 호출 기록 없음, 본문의 상태 읽기가 칸(tv6 TimeLock.release 꼴)."""
    print("[d2-b.17 — IFace() 키 맞추기·반복 판정 별칭·자기 캐스트 호출]")

    def run(fn):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SELF_SRC), contract="S", func=fn)
            s.set_target_param_types([])
            st = s.structure(contract="S", func=fn)
        w = walk_of(SELF_SRC, "S", fn)
        finfo = {"params": [], "contract": "S", "name": fn, "sig": fn}
        kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "S"),
              "ireturn_varying": w.varying_iface_keys(), "contract_calls": w.contract_calls, "iface_args": w.iface_args(),
              "recv_resolved": w.recv_resolved()}
        cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
        b = cases[0][1]
        codes = {u["slot"]: MC.classify_unfilled(u["reason"])[0] for u in b.get("unfilled") or []}
        errs = []
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                ev = s.evaluate(b["iqdebug"], contract="S", func=fn)
            errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
        except Exception as e:                  # noqa: BLE001
            errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
        return {x.key: x.kind for x in st.debug_slots}, b, codes, errs, w

    sl, b, codes, errs, w = run("loopCallRecv")
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층·3 절 3(27-66 (가)의 자리 글 IT().decimals() 를 바꿈): 반복 안 callee 지역 별칭(v = u, u = us[i])의 받는 쪽은 바퀴마다 다르다 —
    #   엔진 칸은 이름 없음 <?>.decimals()·<?>.underlying()(생성기 사유 ireturn_unnamed, 옛 ireturn_varying_args). 비우는 뜻은 같다
    # (gen24 B-2026-12-15-483) v24 기대값 — 바퀴마다 다른 받는 쪽은 slot 식으로 적지 못해 자리 칸 하나(DECISIONS 73 "이름을 slot 식으로 적지 못하면 소스 자리마다
    #   slot 하나이고 이름은 `<소스 호출 글>#<번호>` 다."·73 (7)), 자리 글은 받는 쪽 형변환을 남김(IRETURN_WHOLE_DESIGN 2.4 "형변환 `T(x)`(받는 쪽 형변환도 글에는
    #   남는다)") → IT(v.underlying()).decimals()#1, 값을 받는다(CASE_SCHEMA 12 행 "이 칸도 값을 받는다(I127 해결)"). 받는 쪽 안의 v.underlying() 은 칸이 아니다 —
    #   DECISIONS 73 "조회의 호출 대상·인자 식 안의 읽기는 입력으로 세지 않는다.", 설계 2.1 "받는 쪽 식과 인자 식의 부분식 가운데 **효과가 없는 부분식**은 이름(값 글)만
    #   셈한다. 읽기로는 기록하지 않는다."·"다만 **slot 을 내지 않는다.**"(안쪽 조회 — 표의 arg_only)
    irk = sorted(k for k, v in sl.items() if v == "IReturn")
    check("(27-66 가·나) 반복 안 callee 지역 별칭의 받는 쪽 — 엔진 칸은 자리 칸 IT(v.underlying()).decimals()#1 하나(안쪽 underlying 칸 없음), 생성기가 채움",
          irk == ["IT(v.underlying()).decimals()#1"] and "IT(v.underlying()).decimals()#1" in b["iqdebug"]
          and "IT(v.underlying()).decimals()#1" not in codes and not any("<?>" in k for k in sl), (codes, sl, sorted(b["iqdebug"])))
    check("(27-66) loopCallRecv: 엔진이 입력을 받는다", not errs, errs)
    sl, b, codes, errs, w = run("oneCallRecv")
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 받는 쪽이 외부 반환이면 그 칸 이름을 품는다 — IT(us[0].underlying()).decimals()(옛 자리 글 IT().decimals(), 27-66 (가)).
    #   생성기 AST 키(_render_ireturn)가 엔진 칸 키와 같고, 채운다
    # (gen24 B-2026-12-15-483) v24 키 — IRETURN_WHOLE_DESIGN 2.4 "다만 받는 쪽은 형변환을 지운 주소의 시작 식이고, interface 이름은 글에 넣지 않는다", NAME_DEFECT §4-1(s)
    #   → us[0].underlying().decimals()(엔진 칸·생성기 AST 키 같음 — 27-66 (가) "AST 쪽 외부 호출 기록(iface_calls → varying_iface_keys·iface_args·recv_resolved·recv_written)의 키는 엔진 칸 키와 같은 규칙으로 만든다" 는 그대로). 받는 쪽 안의
    #   us[0].underlying() 은 칸이 아니다(DECISIONS 73 "조회의 호출 대상·인자 식 안의 읽기는 입력으로 세지 않는다.", 설계 2.1 "다만 **slot 을 내지 않는다.**")
    ok_ = "us[0].underlying().decimals()"
    check("(27-66 가) 음성: 반복 밖 받는 쪽 = 외부 반환 — 엔진 칸·생성기 AST 키 모두 us[0].underlying().decimals(), 값 하나(채움), 안쪽 칸 없음",
          sl.get(ok_) == "IReturn" and [c["key"] for c in w.iface_calls if "decimals" in c["text"]] == [ok_]
          and "us[0].underlying()" not in sl
          and ok_ in b["iqdebug"] and ok_ not in codes, (codes, sl, [c["key"] for c in w.iface_calls], sorted(b["iqdebug"])))
    sl, b, codes, errs, w = run("selfPay")
    check("(D2-47·27-66 다) 자기 캐스트 IP(address(this)).pay(5) — IReturn 칸·외부 호출 기록 없음, 본문이 읽는 bal 이 칸",
          "IReturn" not in sl.values() and sl.get("bal") == "StateVar" and not w.iface_calls and not w.contract_calls
          and "bal" in w.reads and "bal" in b["iqdebug"], (sl, [c["text"] for c in w.iface_calls], sorted(w.reads), sorted(b["iqdebug"])))
    check("(D2-47) selfPay: 엔진이 입력을 받는다", not errs, errs)


UNNAMED_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract N {
    uint256 public t;
    function rate(uint256 a, uint256, bool, uint256) public returns (uint256) {
        t = a;
        return a;
    }
}
"""


def unnamed_part():
    """(d2-b.18, 2026-12-16 검증 세션 전달 tv7 LinearInterestModel.calculateInterestAmount — LOG_impl I-160) 케이스 params 는 위치로 싣는다:
    이름 없는 파라미터 둘 이상이 한 행으로 합쳐지지 않고, 시그니처와 같은 수·순서·타입이다. 이름 없는 파라미터는 칸·값이 없다."""
    print("[d2-b.18 — 이름 없는 파라미터는 위치로]")
    params = [{"name": "a", "type": "uint256"}, {"name": "", "type": "uint256"}, {"name": "", "type": "bool"},
              {"name": "", "type": "uint256"}]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(UNNAMED_SRC), contract="N", func="rate")
        s.set_target_param_types([p["type"] for p in params])
        st = s.structure(contract="N", func="rate")
    w = walk_of(UNNAMED_SRC, "N", "rate")
    finfo = {"params": params, "contract": "N", "name": "rate", "sig": "rate(uint256,uint256,bool,uint256)"}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "N"), "ireturn_varying": w.varying_iface_keys(),
          "contract_calls": w.contract_calls, "iface_args": w.iface_args(), "recv_resolved": w.recv_resolved()}
    cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    b = cases[0][1]
    ps = b["params"]
    check("(d2-b.18) params 4 행 = 시그니처의 수·순서·타입(이름 없는 셋이 합쳐지지 않음)",
          [(p["name"], p["type"]) for p in ps] == [(p["name"], p["type"]) for p in params], ps)
    check("(d2-b.18) 이름 있는 a 는 값이 있고, 이름 없는 셋은 값·fields 가 없다(타입 기본값)",
          "value" in ps[0] and all("value" not in p and "fields" not in p for p in ps[1:]), ps)
    errs = []
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ev = s.evaluate(b["iqdebug"], contract="N", func="rate")
        errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    except Exception as e:                      # noqa: BLE001
        errs = ["%s: %s" % (type(e).__name__, str(e)[:160])]
    check("(d2-b.18) 엔진이 입력을 받는다", not errs, errs)


SLOTCHECK_SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract K {
    uint256 public constant LIM = 7;
    address public immutable dead = 0x000000000000000000000000000000000000dEaD;
    address public immutable me = address(this);
    address public immutable boss;
    uint256 public t;
    constructor(address b) {
        boss = b;
    }
    function f(address a) external {
        require(a != dead && a != me && a != boss, "a");
        t = LIM;
    }
}
"""


def slotcheck_part():
    """(d2-b.20, 2026-12-16 검증 세션 제안 — LOG_impl I-164) 진단 slot_check 는 AST 읽기 뿌리에서 constant·상수식 immutable 을 뺀다(칸이 없는 게 맞다).
    address(this) immutable·생성자 대입 immutable 은 입력 칸이라 남는다 — 그 칸이 빠지면 ast_only 로 드러난다."""
    print("[d2-b.20 — slot_check 은 값이 정해진 상태변수를 빼고 센다]")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession()
        s.analyze(slice_solidity(SLOTCHECK_SRC), contract="K", func="f")
        s.set_target_param_types(["address"])
        st = s.structure(contract="K", func="f")
    w = walk_of(SLOTCHECK_SRC, "K", "f")
    keys = sorted(d.key for d in st.debug_slots)
    check("(d2-b.20) AST 는 상수식 immutable dead 를 읽는다(뺄 대상이 걸음에 있음 — constant LIM 은 걸음이 원래 읽기로 세지 않는다)",
          "dead" in w.reads and "LIM" not in w.reads, sorted(w.reads))
    sc = G.slot_check(st.debug_slots, w)
    check("(d2-b.20) 엔진 칸 그대로면 ast_only 없음 — constant LIM·상수식 immutable dead 는 빠진다", not sc["ast_only"], (sc, keys))
    for nm in ("me", "boss"):
        sc2 = G.slot_check([d for d in st.debug_slots if d.key != nm], w)
        check("(d2-b.20) 입력 칸인 immutable %s 칸을 빼면 ast_only 로 드러난다" % nm, sc2["ast_only"] == [nm], (sc2, keys))


if __name__ == "__main__":
    if "--seed-child" in sys.argv:
        seed_child()
        sys.exit(0)
    ast_part()
    gen_part()
    loop_key_part()
    distinct_key_part()
    ext_call_part()
    boundary_part()
    alias_write_part()
    by_part()
    seed_part()
    immutable_part()
    unimpl_part()
    calldata_part()
    callsite_part()
    selfcast_part()
    unnamed_part()
    slotcheck_part()
    print()
    if fails:
        print("FAILED - %d" % fails)
        sys.exit(1)
    print("PASSED")
