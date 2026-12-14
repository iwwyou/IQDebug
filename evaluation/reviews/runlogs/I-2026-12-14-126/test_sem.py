"""(LOG_impl I-126) scan_sem.tags_for 손 예제 — 태그마다 양성(걸려야 함)·음성(걸리면 안 됨). 엔진 없음, solc 만.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe evaluation/reviews/runlogs/I-2026-12-14-126/test_sem.py"""
import pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(D), str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP  # noqa: E402
import scan_sem as S  # noqa: E402

SRC = r"""
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.13;
type Price is uint256;
interface IT { function f() external returns (uint256); function v() external view returns (uint256); }
library L {
    function pubLib(uint256 x) public pure returns (uint256) { return x + 1; }
    function intLib(uint256 x) internal pure returns (uint256) { return x + 2; }
}
contract K { uint256 public z; function g() external returns (uint256) { z = 1; return z; } }
contract C {
    uint256 s; uint256[] arr; IT it; K kk;
    modifier twice() { _; _; }
    modifier once() { require(s > 0); _; }
    // ── 양성 ──
    function pNew() external returns (uint256) { K k = new K(); return k.g(); }
    function pNewSalt() external { new K{salt: bytes32(0)}(); }
    function pTry() external { try it.f() returns (uint256) { s = 1; } catch Error(string memory) { s = 2; } }
    function pTryAll() external { try it.v() returns (uint256) { s = 1; } catch { s = 2; } }
    function pLow(address a) external { (bool ok, ) = a.delegatecall(""); (ok, ) = a.staticcall(""); (ok, ) = a.call(""); require(ok); }
    function pCode(address a) external view returns (bytes32, uint256, uint256) { return (a.codehash, a.code.length, a.balance + address(this).balance); }
    function pDecode(bytes memory b) external pure returns (uint256) { return abi.decode(b, (uint256)); }
    function pHash(bytes32 h, uint8 v) external view returns (address, bytes32) { return (ecrecover(h, v, h, h), keccak256(abi.encodePacked(blockhash(1)))); }
    function pFp(function(uint256) pure returns (uint256) f) internal pure returns (uint256) { return f(1); }
    function pUdvt(uint256 x) external pure returns (uint256) { return Price.unwrap(Price.wrap(x)); }
    function pConcat(string memory a) external pure returns (string memory) { return string.concat(a, a); }
    function pType() external pure returns (bytes4) { return type(IT).interfaceId; }
    function pUnchecked(uint256 a) external pure returns (uint256) { unchecked { return a - 1; } }
    function pLoopRet(uint256 n) external pure returns (uint256) { for (uint256 i = 0; i < n; i++) { if (i == 3) return i; } return 0; }
    function pLoopBreak(uint256 n) external pure returns (uint256 r) { while (r < n) { r++; if (r == 5) break; } }
    function pNested(uint256 n) external pure returns (uint256 r) { for (uint256 i; i < n; i++) { for (uint256 j; j < n; j++) { r++; } } }
    function pSide(uint256 a) external returns (uint256) { return (s = a) + s++; }
    function pRec(uint256 n) public returns (uint256) { if (n == 0) return 0; return _rec(n - 1); }
    function _rec(uint256 n) internal returns (uint256) { if (n == 0) { s = 1; return 0; } return _rec(n - 1); }
    function pTwice() external twice { s += 1; }
    function pMixed() external pure returns (uint256 a, uint256) { a = 1; return (a, 2); }
    function pLibExt(uint256 x) external pure returns (uint256) { return L.pubLib(x); }
    function pCustom() external pure { revert Bad(); }
    error Bad();
    function pMsgData() external pure returns (uint256) { return msg.data.length; }
    function pSelf() external returns (uint256) { return IT(address(this)).f(); }
    function pCallee(uint256 n) external pure returns (uint256) { return _loopy(n); }
    function _loopy(uint256 n) internal pure returns (uint256) { for (uint256 i; i < n; i++) { if (i == 2) return i; } return 0; }
    function pContract() external returns (uint256) { return kk.g(); }
    function pYul() external view returns (uint256 r) { assembly { r := sload(0) } }
    function pEth(address payable a) external { a.transfer(1); }
    // ── 음성 ──
    function nPlain(uint256 a) external returns (uint256) { s = a + 1; arr.push(a); return L.intLib(s); }
    function nTryOk() external { try it.v() returns (uint256 x) { s = x; } catch { } }
    function nLoopNoRet(uint256 n) external pure returns (uint256 r) { for (uint256 i; i < n; i++) { r += i; } return r; }
    function nOnce() external once { s = 2; }
    function nAddr(address a) external pure returns (address) { return a; }
    function nNewArr(uint256 n) external pure returns (uint256) { uint256[] memory m = new uint256[](n); return m.length; }
}
"""

ok = fails = 0


def check(name, cond, info=""):
    global ok, fails
    if cond:
        ok += 1
    else:
        fails += 1
        print("FAIL", name, info)


def tags(fn):
    u = SP.compile_unit({"T.sol": SRC}, SP.SOLC_DIR / "solc-0.8.13.exe")
    assert u.out is not None, u.err
    a = AC.Ast(u.out, {"T.sol": SRC.encode()})
    fd = next(n for n in a.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn
              and a.contract_of(n)["name"] == "C")
    w = S.SWalk(a, fd, a.contracts["C"][0])
    return S.tags_for(w)[0]


POS = {
    "pNew": {"new_contract": "own", "new_contract_called": "closure", "contract_receiver_call": "closure"},
    "pNewSalt": {"new_contract": "own", "new_contract_salt": "own"},
    "pTry": {"try_catch": "own", "try_nonview_call": "own", "try_no_catchall": "own"},
    "pTryAll": {"try_catch": "own"},
    "pLow": {"lowlevel_delegatecall": "own", "lowlevel_staticcall": "own", "lowlevel_call": "own"},
    "pCode": {"address_codehash": "own", "address_code": "own", "balance_other": "own", "balance_this": "own"},
    "pDecode": {"abi_decode": "own"},
    "pHash": {"ecrecover": "own", "hash": "own", "blockhash": "own", "abi_encode": "own"},
    "pFp": {"function_pointer_call": "own"},
    "pUdvt": {"udvt": "own"},
    "pConcat": {"bytes_string_concat": "own"},
    "pType": {"type_meta": "own"},
    "pUnchecked": {"unchecked": "own"},
    "pLoopRet": {"loop": "own", "loop_body_return": "own"},
    "pLoopBreak": {"loop": "own", "loop_body_break": "own"},
    "pNested": {"loop_nested": "own"},
    "pSide": {"side_effect_nested": "own"},
    "pRec": {"recursion": "closure"},
    "pTwice": {"modifier_multi_placeholder": "modifier"},
    "pMixed": {"mixed_named_returns": "closure"},
    "pLibExt": {"library_external_call": "own"},
    "pCustom": {"custom_error_revert": "own", "revert_any": "own"},
    "pMsgData": {"msg_data": "own"},
    "pSelf": {"self_cast_call": "closure", "interface_call": "closure"},
    "pCallee": {"loop_body_return": "callee"},
    "pContract": {"contract_receiver_call": "closure"},
    "pYul": {"yul_any": "own", "yul_unsupported_state_op": "closure"},
    "pEth": {"eth_transfer": "closure"},
}
for fn, want in POS.items():
    tg = tags(fn)
    for tag, lab in want.items():
        check("%s 양성 %s@%s" % (fn, tag, lab), lab in tg.get(tag, []), tg)
# 대상 자신의 본문 기준(논문 세션 정의): callee 의 루프 return 은 own 이 아니다
check("pCallee 의 loop_body_return 은 own 이 아님", "own" not in tags("pCallee").get("loop_body_return", []))

NEG = {
    "nPlain": ["library_external_call", "side_effect_nested", "new_contract", "loop", "revert_any"],
    "nTryOk": ["try_nonview_call", "try_no_catchall"],
    "nLoopNoRet": ["loop_body_return", "loop_body_break", "loop_nested"],
    "nOnce": ["modifier_multi_placeholder"],
    "nAddr": ["balance_this", "balance_other", "address_code", "lowlevel_call"],
    "nNewArr": ["new_contract"],
    "pTryAll": ["try_no_catchall", "try_nonview_call"],
    "pNew": ["new_contract_salt"],
}
for fn, bad in NEG.items():
    tg = tags(fn)
    for tag in bad:
        check("%s 음성 %s" % (fn, tag), tag not in tg, tg)

# 0.8.13 밖 꼴(데이터셋 pragma 는 0.8.13 이하라 구조상 0): 연산자 오버로드·transient — 0.8.38 로 판정식만 확인
SRC2 = r"""
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
type U is uint256;
using {add as +} for U global;
function add(U a, U b) pure returns (U) { return U.wrap(U.unwrap(a) + U.unwrap(b)); }
contract Q { uint256 transient t;
  function op(U a) external pure returns (U) { return a + a; }
  function tr() external returns (uint256) { t = 1; return t; } }
"""
u = SP.compile_unit({"T.sol": SRC2}, SP.SOLC_DIR / "solc-0.8.38.exe")
assert u.out is not None, u.err
a = AC.Ast(u.out, {"T.sol": SRC2.encode()})
for fn, tag in (("op", "operator_user"), ("tr", "transient_storage")):
    fd = next(n for n in a.nodes.values() if n.get("nodeType") == "FunctionDefinition" and n.get("name") == fn)
    tg = S.tags_for(S.SWalk(a, fd, a.contracts["Q"][0]))[0]
    check("0.8.38 %s 양성 %s" % (fn, tag), tag in tg, tg)

n_al, n_f = S.import_aliases(u.out)
check("import 별칭 없음", n_al == 0 and n_f == 1, (n_al, n_f))
print("ok %d, FAIL %d" % (ok, fails))
print("PASSED" if fails == 0 else "FAILED")
