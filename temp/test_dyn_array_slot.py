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
}
"""
iv = lambda x: {"t": "interval", "lo": str(x), "hi": str(x)}
PARAMS = {"a4": ["uint256", "uint256"], "two": ["uint256"], "st": ["uint256"], "stArr": ["uint256", "uint256"],
          "ml": ["uint256"], "fx": ["uint256"], "ne": ["uint256", "uint256"], "neLit": ["uint256"], "neW": ["uint256", "uint256"],
          "pl": ["uint256[]"], "qR": ["uint256", "uint256"], "qW": ["uint256", "uint256", "uint256"],
          "luW": ["uint256", "uint256"], "mvW": ["uint256", "uint256"], "sR": ["uint256"], "sW": ["uint256", "uint256"],
          "sM": ["uint256", "uint256"], "rw": ["uint256", "uint256"], "stIdx": []}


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
    q = sl.get("qs")
    check("qW (callee 지역 qs[jj].m[k] = v): 전체 칸 qs, 원소 형식 없음", q is not None and getattr(q, "arrayElements", None) is None
          and "배열 원소 안에 mapping" in (q.varModeReason or ""), (sorted(sl), getattr(q, "varModeReason", None)))
    sl = slots("luW")
    check("luW (lu[c][0] = v, c = callee 지역 — 앞부분 못 옮김): 전체 칸 lu", "lu" in sl and sl["lu"].valueKind == "array", sorted(sl))
    sl = slots("mvW")
    check("mvW (mv[c] = v — mapping 만): 칸 없음(기존 값을 읽지 않는다)", not any(k.startswith("mv") for k in sl), sorted(sl))
    sl = slots("rw")
    check("rw (lu[c][0] = v, c = k + 1 — 앞부분을 진입 시점 식으로 바꿔 적을 수 있음): 동등 라벨의 배열 칸 lu[k + 1], 전체 칸 lu 없음",
          any(k.replace(" ", "") == "lu[k+1]" and v.valueKind == "array" for k, v in sl.items()) and "lu" not in sl, sorted(sl))
    print("[옮길 수 없는 위치에 묶인 storage 파라미터(I-29)]")
    sl = slots("sR")
    check("sR (_sh(lu[c]) 가 arr[0] 을 읽음, c = callee 지역): 전체 칸 lu", "lu" in sl and sl["lu"].valueKind == "array", sorted(sl))
    sl = slots("sW")
    check("sW (_shw(lu[c], v) 가 arr[0] = v — 동적 배열을 지나는 순수 대입): 전체 칸 lu", "lu" in sl, sorted(sl))
    sl = slots("sM")
    check("sM (_shm(mm[c], v) 가 m[5] = v — mapping 만 지나는 순수 대입): 칸 없음", not any(k.startswith("mm") for k in sl), sorted(sl))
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
    c = gen_c0("qW")
    check("qW: 전체 칸 qs 는 unfilled(elem_inner_mapping, tool)", any(u["slot"] == "qs" and u.get("code") == "elem_inner_mapping"
                                                                     and u.get("by") == "tool" for u in c["unfilled"]), c["unfilled"])
    c = gen_c0("luW")
    check("luW: 전체 칸 lu 는 unfilled(whole_mapping)", any(u["slot"] == "lu" and u.get("code") == "whole_mapping" for u in c["unfilled"]), c["unfilled"])
    c = gen_c0("stIdx")
    check("stIdx (count++ 뒤 ids[count] 읽기 — 27-22): 전체 칸 ids 의 빈칸 사유 entry_index_written(whole_mapping 과 구별)",
          any(u["slot"] == "ids" and u.get("code") == "entry_index_written" and u.get("by") == "generator" for u in c["unfilled"]), c["unfilled"])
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
