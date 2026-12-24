# -*- coding: utf-8 -*-
"""(2026-12-11, LOG_impl I-25·I-27) 동적 배열 = 배열 칸 하나(DECISIONS 27-23 — + 로 원소, 길이 = 넣은 원소 수) — 회귀.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/test_dyn_array_slot.py
- 원소 index(`values[i]`·`values[j]`)마다 칸을 내지 않고 배열 칸 `values` 하나(원소 입력 형식 arrayElements)
- callee 지역 키의 순수 대입 `values[j] = v` 도 배열 칸(solc 가 경계 검사로 길이를 읽는다)
- 리터럴 index 접근 `values[5]` → minLength 6, 파라미터 배열 `p[5]` 도(I-27)
- 원소 안 배열(`nested[i][k]`, `ps[i].arr[k]`)도 원소 목록 — 바깥 배열 칸의 subArrays(I-27), 안쪽 리터럴 index → 안쪽 minLength
- 원소 안 mapping(`qs[i].m[k]`)은 예전 원소 칸. 그 접근을 옮길 수 없으면(순수 대입 포함) 전체 칸에 형식 없음 → unfilled(I-27)
- 배열 앞부분을 옮길 수 없는 동적 배열 순수 대입(`lu[c][0] = v`)은 읽기와 같이 전체 칸(I-27). mapping 만 지나는 순수 대입은 칸 없음
- 정적 배열은 그대로
- 생성기: 원소 수 = max(3, minLength), 안쪽 배열도 원소 3 개 + 안쪽 길이 행, 배열마다 길이 행 하나
- 실행: 원소 목록 입력으로 범위 안·밖 쓰기, 빈 배열, 안쪽 배열 원소 키
"""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import engine_api  # noqa
import make_cases as MC  # noqa
import gen_cases as G  # noqa
import storage_paths as SP  # noqa
import ast_conds as AC  # noqa
from Dependencies.main import slice_solidity  # noqa

SRC = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract X {
    struct P {
        uint256 a;
        address b;
        uint256[] arr;
    }
    struct Q {
        uint256 a;
        mapping(uint256 => uint256) m;
    }
    uint256[] values;
    P[] ps;
    Q[] qs;
    mapping(address => uint256[]) lists;
    mapping(uint256 => uint256[]) lu;
    mapping(uint256 => uint256) mv;
    mapping(uint256 => mapping(uint256 => uint256)) mm;
    mapping(uint256 => uint256) ids;
    uint256[3] fixedv;
    uint256[][] nested;
    uint256 count;
    function a4(uint256 k, uint256 v) external {
        _set(k, v);
    }
    function _set(uint256 k, uint256 v) internal {
        uint256 j = k;
        j += 1;
        values[j] = v;
    }
    function two(uint256 i) external view returns (uint256) {
        uint256 j = i + 1;
        return values[i] + values[j];
    }
    function lit() external view returns (uint256) {
        return values[5];
    }
    function st(uint256 i) external view returns (uint256) {
        return ps[i].a;
    }
    function stArr(uint256 i, uint256 k) external view returns (uint256) {
        return ps[i].arr[k];
    }
    function ml(uint256 i) external view returns (uint256) {
        return lists[msg.sender][i];
    }
    function fx(uint256 i) external view returns (uint256) {
        return fixedv[i];
    }
    function ne(uint256 i, uint256 k) external view returns (uint256) {
        return nested[i][k];
    }
    function neLit(uint256 i) external view returns (uint256) {
        return nested[i][5];
    }
    function neW(uint256 i, uint256 k) external {
        nested[i][k] = 1;
    }
    function stale() external {
        count++;
        values[count] = 1;
    }
    function pl(uint256[] memory p) external pure returns (uint256) {
        return p[5];
    }
    function qR(uint256 i, uint256 k) external view returns (uint256) {
        return qs[i].m[k];
    }
    function qW(uint256 j, uint256 k, uint256 v) external {
        _qw(j, k, v);
    }
    function _qw(uint256 j, uint256 k, uint256 v) internal {
        uint256 jj = j;
        jj += 1;
        qs[jj].m[k] = v;
    }
    function luW(uint256 c0, uint256 v) external {
        _lw(c0, v);
    }
    function _lw(uint256 c0, uint256 v) internal {
        uint256 c = c0;
        c += 1;
        lu[c][0] = v;
    }
    function sR(uint256 k) external view returns (uint256) {
        return _sg(k);
    }
    function _sg(uint256 k) internal view returns (uint256) {
        uint256 c = k;
        c += 1;
        return _sh(lu[c]);
    }
    function _sh(uint256[] storage arr) internal view returns (uint256) {
        return arr[0];
    }
    function sW(uint256 k, uint256 v) external {
        _sgw(k, v);
    }
    function _sgw(uint256 k, uint256 v) internal {
        uint256 c = k;
        c += 1;
        _shw(lu[c], v);
    }
    function _shw(uint256[] storage arr, uint256 v) internal {
        arr[0] = v;
    }
    function sM(uint256 k, uint256 v) external {
        _sgm(k, v);
    }
    function _sgm(uint256 k, uint256 v) internal {
        uint256 c = k;
        c += 1;
        _shm(mm[c], v);
    }
    function _shm(mapping(uint256 => uint256) storage m, uint256 v) internal {
        m[5] = v;
    }
    function rw(uint256 k, uint256 v) external {
        _rw(k, v);
    }
    function _rw(uint256 k, uint256 v) internal {
        uint256 c = k + 1;
        lu[c][0] = v;
    }
    function stIdx() external {
        count++;
        require(ids[count] == 0);
    }
    function mvW(uint256 c0, uint256 v) external {
        _mw(c0, v);
    }
    function _mw(uint256 c0, uint256 v) internal {
        uint256 c = c0;
        c += 1;
        mv[c] = v;
    }
    function qD(uint256 j, uint256 k, uint256 v) external {
        qs[j + 1].m[k] = v;
    }
    function qDm(uint256 j, uint256 v) external {
        values[j - 1] = v;
    }
}
"""
iv = lambda x: {"t": "interval", "lo": str(x), "hi": str(x)}
PARAMS = {"a4": ["uint256", "uint256"], "two": ["uint256"], "st": ["uint256"], "stArr": ["uint256", "uint256"],
          "ml": ["uint256"], "fx": ["uint256"], "ne": ["uint256", "uint256"], "neLit": ["uint256"], "neW": ["uint256", "uint256"],
          "pl": ["uint256[]"], "qR": ["uint256", "uint256"], "qW": ["uint256", "uint256", "uint256"],
          "luW": ["uint256", "uint256"], "mvW": ["uint256", "uint256"], "sR": ["uint256"], "sW": ["uint256", "uint256"],
          "sM": ["uint256", "uint256"], "rw": ["uint256", "uint256"], "stIdx": [],
          "qD": ["uint256", "uint256", "uint256"], "qDm": ["uint256", "uint256"]}


def session(func):
    s = engine_api.EngineSession()
    s.analyze(slice_solidity(SRC), contract="X", func=func)
    s.set_target_param_types(PARAMS.get(func, []))
    return s


def slots(func):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        st = session(func).structure(contract="X", func=func)
    return {x.key: x for x in st.debug_slots}


def run(func, iq):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = session(func)
        s.structure(contract="X", func=func)
        ev = s.evaluate(iq, contract="X", func=func)
    errs = [str(d.message)[:160] for d in (ev.diagnostics or []) if getattr(d, "severity", "error") == "error"]
    return MC._exit_kind(ev.cfg), errs


_AST = None


def gen_b0(func):
    """(④, LOG_impl I-218 이어서 95) 생성기 기준점 B0 케이스(base_point.build_case) — 엔진 슬롯·AST 걸음 위에서. 반환 (몸통, invalid)."""
    import base_point as BPm
    gen_c0(func)
    fd = next(n for n in _AST.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == func)
    w = AC.Walk(_AST, fd, _AST.contracts["X"][0])
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = session(func)
        st = s.structure(contract="X", func=func)
    names = [p.get("name") for p in fd.get("parameters", {}).get("parameters", [])]
    finfo = {"params": [{"name": n, "type": t} for n, t in zip(names, PARAMS.get(func, []))],
             "contract": "X", "name": func, "sig": "%s(%s)" % (func, ",".join(PARAMS.get(func, [])))}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "X"), "index_kind": s._index_kind_of,
          "env_reads": w.env_reads, "value_transfers": w.value_transfers,
          "write_paths": (w.pure_write_paths, w.read_paths), "key_resolved": w.key_resolved}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return BPm.build_case(finfo, st.debug_slots, kw, w)


def gen_c0(func):
    """생성기 C0 케이스(state 행·unfilled) — gen_cases.build_cases 를 엔진 슬롯 위에서."""
    global _AST
    if _AST is None:
        u = SP.compile_unit({"T.sol": SRC}, SP.SOLC_DIR / "solc-0.8.9.exe")
        assert u.out is not None, u.err
        _AST = AC.Ast(u.out, {"T.sol": SRC.encode()})
    fd = next(n for n in _AST.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == func)
    w = AC.Walk(_AST, fd, _AST.contracts["X"][0])
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = session(func)
        st = s.structure(contract="X", func=func)
    names = [p.get("name") for p in fd.get("parameters", {}).get("parameters", [])]
    finfo = {"params": [{"name": n, "type": t} for n, t in zip(names, PARAMS.get(func, []))],
             "contract": "X", "name": func, "sig": "%s(%s)" % (func, ",".join(PARAMS.get(func, [])))}
    kw = {"elem_slot": s.match_slot, "constants": MC._constants(s, "X")}
    cases, _st = G.build_cases(finfo, st.debug_slots, kw, w, irel=False)
    return MC.annotate_unfilled(cases[0][1])      # 빈 칸 code·by(생성기 마지막 단계와 같다)


fails = 0


def check(name, ok, extra=""):
    global fails
    print(("  ok  " if ok else "  FAIL ") + name + ("" if ok else "\n        " + str(extra)))
    fails += 0 if ok else 1


def ae_of(sl, key):
    s = sl.get(key)
    return getattr(s, "arrayElements", None) if s is not None and s.valueKind == "array" else None


def lengths(case):
    out = {r["path"]: r["length"] for r in case["state"] if "length" in r}
    for p in case["params"]:
        for f in p.get("fields", []) or []:
            if "length" in f:
                out[p["name"] + ":" + f["path"]] = f["length"]
    return out


if __name__ == "__main__":
    print("[동적 배열 = 배열 칸 하나]")
    sl = slots("a4")
    check("a4 (callee 지역 키 순수 대입 values[j] = v): 배열 칸 values", (ae_of(sl, "values") or {}).get("leaves") == [""], sorted(sl))
    sl = slots("two")
    check("two (values[i] + values[j]): 배열 칸 values 하나, 원소 칸 없음",
          ae_of(sl, "values") and not any(k.startswith("values[") for k in sl), sorted(sl))
    sl = slots("lit")
    check("lit (values[5]): minLength 6", (ae_of(sl, "values") or {}).get("minLength") == 6, ae_of(sl, "values"))
    sl = slots("st")
    ae = ae_of(sl, "ps") or {}
    check("st (ps[i].a): 배열 칸 ps — 값 칸 .a·.b, 원소 안 배열 .arr", ae.get("leaves") == [".a", ".b"]
          and ".arr" in (ae.get("subArrays") or {}) and ae["leafKinds"][".b"]["valueKind"] == "address", ae)
    sl = slots("ml")
    check("ml (lists[msg.sender][i]): 배열 칸 lists[msg.sender]", ae_of(sl, "lists[msg.sender]") is not None, sorted(sl))
    sl = slots("stale")
    check("stale (count++ 뒤 values[count] = 1): 배열 칸 values", ae_of(sl, "values") is not None and "count" in sl, sorted(sl))
    sl = slots("pl")
    check("pl (파라미터 p[5]): 배열 칸 p 에 minLength 6, 원소 칸 p[5] 없음",
          (ae_of(sl, "p") or {}).get("minLength") == 6 and "p[5]" not in sl, {k: getattr(v, "arrayElements", None) for k, v in sl.items()})
    print("[원소 안 배열 = 원소 목록(I-27)]")
    sl = slots("stArr")
    check("stArr (ps[i].arr[k]): 배열 칸 ps 하나, 원소 칸 없음", ae_of(sl, "ps") is not None and not any(k.startswith("ps[") for k in sl), sorted(sl))
    sl = slots("ne")
    ae = ae_of(sl, "nested") or {}
    check("ne (nested[i][k]): 배열 칸 nested — 원소 = 배열(subArrays[''])", "" in (ae.get("subArrays") or {})
          and not any(k.startswith("nested[") for k in sl), ae)
    sl = slots("neLit")
    ae = ae_of(sl, "nested") or {}
    check("neLit (nested[i][5]): 안쪽 minLength 6", ((ae.get("subArrays") or {}).get("") or {}).get("minLength") == 6, ae)
    print("[원소 안 mapping·옮길 수 없는 순수 대입(I-27)]")
    sl = slots("qR")
    check("qR (qs[i].m[k] — 원소 안 mapping, 옮길 수 있음): 예전 원소 칸", "qs[i].m[k]" in sl and sl["qs[i].m[k]"].containerKind == "array", sorted(sl))
    sl = slots("qW")
    # (v23 사본, 검증 승인 2026-12-23, V23F_CLASSIFY 나 18) 바뀐 이름을 따라 적는다(DECISIONS 55 1층) — 옛 판은 jj 를 옮기지 못해 전체 칸 qs 였다
    check("qW (callee 지역 jj = j + 1 로 qs[jj].m[k] = v): 원소 칸 qs[j + 1].m[k], 전체 칸 qs 없음",
          "qs[j + 1].m[k]" in sl and sl["qs[j + 1].m[k]"].containerKind == "array" and "qs" not in sl, sorted(sl))
    sl = slots("luW")
    # (v23 사본, 검증 승인 2026-12-23) c = c0 + 1 을 따라 배열 칸 lu[c0 + 1](DECISIONS 55 1층) — 옛 판은 전체 칸 lu
    check("luW (lu[c][0] = v, c = callee 지역 c0 + 1): 배열 칸 lu[c0 + 1], 전체 칸 lu 없음",
          "lu[c0 + 1]" in sl and sl["lu[c0 + 1]"].valueKind == "array" and "lu" not in sl, sorted(sl))
    sl = slots("mvW")
    check("mvW (mv[c] = v — mapping 만): 칸 없음(기존 값을 읽지 않는다)", not any(k.startswith("mv") for k in sl) and "c0" in sl and "v" in sl, sorted(sl))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    sl = slots("rw")
    check("rw (lu[c][0] = v, c = k + 1 — 앞부분을 진입 시점 식으로 바꿔 적을 수 있음): 동등 라벨의 배열 칸 lu[k + 1], 전체 칸 lu 없음",
          any(k.replace(" ", "") == "lu[k+1]" and v.valueKind == "array" for k, v in sl.items()) and "lu" not in sl, sorted(sl))
    print("[옮길 수 없는 위치에 묶인 storage 파라미터(I-29)]")
    sl = slots("sR")
    # (v23 사본, 검증 승인 2026-12-23) c = k + 1 을 따라 배열 칸 lu[k + 1](DECISIONS 55 1층) — 옛 판은 전체 칸 lu
    check("sR (_sh(lu[c]) 가 arr[0] 을 읽음, c = callee 지역 k + 1): 배열 칸 lu[k + 1], 전체 칸 lu 없음",
          "lu[k + 1]" in sl and sl["lu[k + 1]"].valueKind == "array" and "lu" not in sl, sorted(sl))
    sl = slots("sW")
    # (v23 사본, 검증 승인 2026-12-23) 동적 배열을 지나는 순수 대입은 길이를 읽는다 — 그 배열 칸이 lu[k + 1](DECISIONS 55 1층)
    check("sW (_shw(lu[c], v) 가 arr[0] = v — 동적 배열을 지나는 순수 대입, c = k + 1): 배열 칸 lu[k + 1], 전체 칸 lu 없음",
          "lu[k + 1]" in sl and "lu" not in sl, sorted(sl))
    sl = slots("sM")
    check("sM (_shm(mm[c], v) 가 m[5] = v — mapping 만 지나는 순수 대입): 칸 없음", not any(k.startswith("mm") for k in sl) and "v" in sl, sorted(sl))   # (v23 사본, 검증 요청 2026-12-23) 모음이 비어도 통과하지 않게 있음 단언을 함께 둔다
    print("[그대로인 것]")
    sl = slots("fx")
    check("fx (정적 배열 fixedv[i]): 예전 원소 칸", "fixedv[i]" in sl and sl["fixedv[i]"].containerKind == "static-array", sorted(sl))
    print("[생성기 C0 — 원소 수·길이 행]")
    c = gen_c0("lit")
    check("lit: values 원소 6 개(0..5) + 길이 행 6", lengths(c).get("values") == 6
          and all(any(r["path"] == "values[%d]" % i for r in c["state"]) for i in range(6)), (lengths(c), [r["path"] for r in c["state"]]))
    c = gen_c0("ne")
    L = lengths(c)
    check("ne: 바깥 nested 길이 3, 안쪽 nested[0..2] 길이 각 3", L.get("nested") == 3 and all(L.get("nested[%d]" % i) == 3 for i in range(3)), L)
    c = gen_c0("neLit")
    L = lengths(c)
    check("neLit: 안쪽 길이 6(리터럴 index 5)", all(L.get("nested[%d]" % i) == 6 for i in range(3)), L)
    c = gen_c0("pl")
    L = lengths(c)
    check("pl: 파라미터 p 길이 6", L.get("p:p") == 6, (L, c["params"]))
    # (v23 사본, 검증 61 절 2 — LOG_impl I-218 이어서 94) DECISIONS 55 1층: 전체 칸 qs·lu·ids 가 없어지고 시작 식 칸(qs[j + 1].m[k]·lu[c0 + 1]·ids[count + 1])이 생긴다 — 전체 칸의 빈칸 행을 보던
    #   옛 기대(elem_inner_mapping·whole_mapping·entry_index_written)는 사라진다. 새 기대: 생성기가 그 칸을 구체 경로로 채우고 실행이 길이 안의 원소를 읽는다.
    #   (검증 63 절 3) qW 는 index 가 다시 쓰인 지역(`jj = j; jj += 1; qs[jj]`)이라 AST 가 따라가지 않는다(27-58·59 — 한계) — 생성기는 j 를 고르지 않고,
    #   기준점 B0 가 엔진 칸 키 qs[j + 1] 의 index 로 길이 밖을 찾아 conflicts 에 까닭(array_index_out_of_range, source slot_key)을 남긴다(찾기만)
    b0, _inv = gen_b0("qW")
    cf = [x for x in b0["base_point"]["conflicts"] if x.get("why") == "array_index_out_of_range" and x.get("source") == "slot_key"]
    check("qW(B0): 다시 쓰인 지역 index — 길이 밖을 까닭으로 남긴다(array_index_out_of_range, source slot_key, 칸 키 qs[j + 1].m[k])",
          len(cf) == 1 and cf[0]["slot"] == "j" and cf[0]["key"] == "qs[j + 1].m[k]" and cf[0]["index"] == cf[0]["kept"] + 1
          and not (0 <= cf[0]["index"] < cf[0]["length"]), b0["base_point"]["conflicts"])
    # (④ D-3, 검증 61 절 2) AST 가 바로 쓴 꼴 `qs[j + 1]`·`values[j - 1]` 은 B0 의 index 고정을 받는다 — j = index 가 0 이상인 가장 작은 값(+1 → 0, −1 → 1),
    #   길이 안, conflicts 없음, 실행 정상(옛 판: j = 10 으로 길이 밖 — 고치기 전 실패)
    for fn_, want_j in (("qD", 0), ("qDm", 1)):
        b0, _inv = gen_b0(fn_)
        jv = int(b0["iqdebug"]["j"]["lo"])
        check("%s(B0): index 식 j %s — j = %d, 길이 안, conflicts 없음, 실행 정상" % (fn_, "+ 1" if fn_ == "qD" else "- 1", want_j),
              jv == want_j and not b0["base_point"]["conflicts"] and run(fn_, b0["iqdebug"]) == ("normal_exit_may_reach", []),
              (jv, b0["base_point"]["conflicts"], b0["base_point"].get("array_index")))
    c = gen_c0("luW")
    L = lengths(c)
    cv = int(c["iqdebug"]["c0"]["lo"])
    check("luW: 칸 lu[c0 + 1] 을 원소 목록으로 채운다 — 길이 행 lu[c0 + 1 의 값], 빈칸 없음, 실행 정상",
          not c["unfilled"] and L.get("lu[%d]" % (cv + 1)) is not None and run("luW", c["iqdebug"]) == ("normal_exit_may_reach", []),
          (c["unfilled"], L))
    c = gen_c0("stIdx")
    cn = int(c["iqdebug"]["count"]["lo"])
    check("stIdx (count++ 뒤 ids[count] 읽기): 칸 ids[count + 1] 을 구체 키 ids[count 값 + 1] 로 채운다(빈칸 없음)",
          not c["unfilled"] and "ids[count + 1]" in c["iqdebug"]
          and any(r.get("slot") == "ids[count + 1]" and r["path"] == "ids[%d]" % (cn + 1) for r in c["state"]), (c["unfilled"], c["state"]))
    # (검증 63 절 2, DECISIONS 59) 검사 앞에서 쓴 count 가 든 require(ids[count] == 0)는 번역하지 않고 까닭 written_before 로 남긴다 — 열쇠 안 이름이 쓰인 꼴도
    #   written_before(예전엔 뿌리만 보아 not_slot — 고치기 전 실패)
    b0, _inv = gen_b0("stIdx")
    ut = (b0["base_point"].get("z3") or {}).get("untranslated") or []
    check("stIdx(B0): require(ids[count] == 0) 는 번역하지 않고 까닭 written_before(59)",
          [x.get("why") for x in ut if x.get("kind") == "require"] == [["written_before"]], ut)
    print("[실행 — 원소 목록 입력]")
    el = {"values[0]": iv(1), "values[1]": iv(2), "values[2]": iv(3)}
    r = run("a4", {"k": iv(1), "v": iv(9), **el})
    check("a4 원소 3 개, j = 2(범위 안) → %s" % (r,), r == ("normal_exit_may_reach", []), r)
    r = run("a4", {"k": iv(2), "v": iv(9), **el})
    check("a4 원소 3 개, j = 3(범위 밖) → %s" % (r,), r == ("normal_exit_unreachable", []), r)
    r = run("a4", {"k": iv(0), "v": iv(9), "values.length": iv(0)})
    check("a4 빈 배열(values.length = 0) → %s" % (r,), r == ("normal_exit_unreachable", []), r)
    r = run("two", {"i": iv(0), "values[i]": iv(4)})
    check("two 원소 칸 키(values[i])는 받지 않는다 → 오류", any("values[i]" in e for e in r[1]), r)
    r = run("ml", {"i": iv(1), "msg.sender": {"t": "address", "id": 7},
                   "lists[msg.sender][0]": iv(4), "lists[msg.sender][1]": iv(5)})
    check("ml 원소 입력(lists[msg.sender][0..1]) 받음 → %s" % (r,), r == ("normal_exit_may_reach", []), r)
    inner = {"nested[0][0]": iv(1), "nested[0][1]": iv(2)}
    r = run("neW", {"i": iv(0), "k": iv(1), **inner})
    check("neW 안쪽 원소 2 개, k = 1(범위 안) → %s" % (r,), r == ("normal_exit_may_reach", []), r)
    r = run("neW", {"i": iv(0), "k": iv(2), **inner})
    check("neW 안쪽 원소 2 개, k = 2(범위 밖) → %s" % (r,), r == ("normal_exit_unreachable", []), r)
    print("FAILED %d" % fails if fails else "ALL PASSED")
    sys.exit(1 if fails else 0)
