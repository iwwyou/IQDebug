"""B-2026-12-13-161 하네스 두 수정(staged) 오프라인 단위 확인 — forge·anvil 없이 기존 빌드 산출물(out/ AST, build-info)만 읽는다.
1) CToken(미구현 3) 하네스 소스의 stub 서명  2) dyn_default_returns 의 swapExactTokensForTokens word  3) 합성 AST 로 _dyn_kind 경우들."""
import json, os, sys, glob
ST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "baselines", "harness_staged"))
sys.path.insert(0, ST)
import case_v2 as V      # noqa: E402
import exec_record as X  # noqa: E402
W = os.path.join(os.path.dirname(ST), "harness", "work")
fails = []


def check(name, cond, info=""):
    print(("ok   " if cond else "FAIL ") + name + (f"  {info}" if info else ""))
    if not cond:
        fails.append(name)


def load(d):
    bi = glob.glob(os.path.join(d, "out", "build-info", "*.json"))[0]
    j = json.load(open(bi, encoding="utf-8"))
    id2path = {int(k): v for k, v in j.get("source_id_to_path", {}).items()}
    srcs = {p: e["content"].encode() for p, e in j["input"]["sources"].items() if "content" in e}
    asts = {}
    for root, _, fs in os.walk(os.path.join(d, "out")):
        if "build-info" in root:
            continue
        for f in fs:
            if f.endswith(".json"):
                a = json.load(open(os.path.join(root, f), encoding="utf-8")).get("ast")
                if a:
                    asts[a["absolutePath"]] = a
    return {"ok": True, "dir": d, "id2path": id2path, "arts": {}, "asts": asts, "srcs": srcs}


# 1) CToken
d = glob.glob(os.path.join(W, "CToken_1ad2fa00", "exec_v2", "*"))[0]
b = load(d)
idx = X.AstIndex(b)
cdef = next(n for n in idx.by_id.values() if n.get("nodeType") == "ContractDefinition" and n.get("name") == "CToken")
fd = next(n for n in cdef["nodes"] if n.get("nodeType") == "FunctionDefinition" and n.get("name") == "seizeInternal")
check("CToken fullyImplemented false", cdef.get("fullyImplemented") is False)
src, srefs = V.harness_for(idx, cdef, fd, "0.8.10", "CToken.sol", payable=False)
print(src)
for want in ['function getCashPrior() internal view override returns (uint256) { revert("__harness_unimplemented:getCashPrior"); }',
             'function doTransferIn(address p0, uint256 p1) internal override returns (uint256) { revert("__harness_unimplemented:doTransferIn"); }',
             'function doTransferOut(address payable p0, uint256 p1) internal override { revert("__harness_unimplemented:doTransferOut"); }']:
    check("stub " + want.split("(")[0][9:], want in src)
check("stub 수 3", src.count("__harness_unimplemented:") == 3)
# unimplemented_reached: 하네스 소스를 b.srcs 에 넣고 stub revert 문장 id 를 흉내 낸다
hb = src.encode()
b2 = dict(b, srcs={**b["srcs"], "src/__harness__/H.sol": hb})
p = hb.index(b'revert("__harness_unimplemented:getCashPrior")')
check("reached 표지 찾음", V.unimplemented_reached(b2, [{"id": f"__harness__/H.sol:{p}:46"}]) == ["getCashPrior"])
check("다른 하네스 문장은 안 셈", V.unimplemented_reached(b2, [{"id": "__harness__/H.sol:0:5"}]) == [])
check("하네스 밖 문장은 안 셈", V.unimplemented_reached(b2, [{"id": f"CToken.sol:{p}:46"}]) == [])
# 2) ArthPoolRouter
d = glob.glob(os.path.join(W, "ArthPoolRouter_cc6088ae", "exec_v2", "*mintFractionalARTHAndStakeWithETH*"))[0]
idx2 = X.AstIndex(load(d))
dyn, skipped = V.dyn_default_returns(idx2)
check("swapExactTokensForTokens(0x38ed1739) = [32, 0]", dyn.get("0x38ed1739") == [32, 0], str(dyn.get("0x38ed1739")))
print("  dyn selectors", len(dyn), "skipped", skipped[:5])
# 3) 합성 typeName
E = lambda n: {"nodeType": "ElementaryTypeName", "name": n, "typeDescriptions": {"typeString": n}}
check("bytes dyn", V._dyn_kind(idx2, E("bytes")) == ("dyn",))
check("uint static 1", V._dyn_kind(idx2, E("uint256")) == ("static", 1))
check("uint[] dyn", V._dyn_kind(idx2, {"nodeType": "ArrayTypeName", "length": None, "baseType": E("uint256")}) == ("dyn",))
check("uint[3] static 3", V._dyn_kind(idx2, {"nodeType": "ArrayTypeName", "length": {"nodeType": "Literal", "value": "3"}, "baseType": E("uint256")}) == ("static", 3))
check("string[2] unenc", V._dyn_kind(idx2, {"nodeType": "ArrayTypeName", "length": {"nodeType": "Literal", "value": "2"}, "baseType": E("string")})[0] == "unenc")
print("FAILS", len(fails), fails)
