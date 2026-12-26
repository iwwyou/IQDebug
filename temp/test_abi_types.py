# -*- coding: utf-8 -*-
"""(B-2026-12-15-363) 외부 호출 인자 type 의 ABI 글 시험 — 순수 python(solc 는 미리 뽑은 AST 파일 AbiTypes.ast.txt 만 읽는다. 엔진·생성기 실행·anvil·forge 없음).
usage: .venv/Scripts/python.exe temp/test_abi_types.py — 본 폴더 evaluation/Dataset 의 생성기 판(AST 파일은 temp/abi_types/AbiTypes.ast.txt). (B-2026-12-15-400 에서 runlogs 로부터 temp/ 로 옮김 — 본 폴더 판만 시험한다. 옛 new|old 인자와 before/ 견줌은 runlogs 의 원본에 남는다.)
기준: solc 가 정한 functionSelector. 각 함수의 파라미터마다 적은 타입 글로 `이름(타입,…)` 을 만들어 keccak256 앞 4 바이트가 solc 의 selector 와 같아야 한다
(잎·enum·contract·UDVT·struct·중첩 struct·동적/정적/중첩 배열·struct 배열·enum 배열·외부 함수 타입). 화면에는 ok/FAIL 과 합만."""
import importlib.util, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))                                 # 저장소 뿌리(IQDebug)
NEW = True
SRC = os.path.join(ROOT, "evaluation", "Dataset")
sys.path[:0] = [ROOT]
from Utils.Keccak import keccak256  # noqa: E402


def load(name, fp):
    spec = importlib.util.spec_from_file_location(name, fp)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


EX = load("ext_expr_t", os.path.join(SRC, "ext_expr.py"))
MC_SRC = open(os.path.join(SRC, "make_cases.py"), encoding="utf-8").read()
HARNESS_SRC = open(os.path.join(ROOT, "evaluation", "baselines", "harness", "case_v2.py"), encoding="utf-8").read()
ok = []


def check(name, cond):
    ok.append(bool(cond))
    print("ok  " if cond else "FAIL", name)


txt = open(os.path.join(HERE, "abi_types", "AbiTypes.ast.txt"), encoding="utf-8").read()
ast = json.loads(txt[txt.index("{"):])
nodes, fns = {}, []


def walk(n):
    if isinstance(n, dict):
        if "id" in n and "nodeType" in n:
            nodes[n["id"]] = n
            if n["nodeType"] == "FunctionDefinition" and n.get("functionSelector"):
                fns.append(n)
        for v in n.values():
            walk(v)
    elif isinstance(n, list):
        for v in n:
            walk(v)


walk(ast)
if hasattr(EX, "param_abi_type"):
    ptype = lambda p: EX.param_abi_type(p, nodes) or EX.arg_abi_type((p.get("typeDescriptions") or {}).get("typeString"))
else:                                                       # 고치기 전 make_cases 의 길
    ptype = lambda p: EX.arg_abi_type((p.get("typeDescriptions") or {}).get("typeString"))
check("solc AST 에서 selector 있는 함수 10 개", len(fns) == 10)
want = {
    "leafs": "uint256,int8,address,bool,bytes32,bytes,string",
    "enums": "uint8,uint8",
    "contracts": "address,address",
    "udvt": "uint128,bool",
    "arrays": "uint256[],address[3],uint8[2][],bytes[]",
    "structs": "(uint256,address,uint8,(uint8,bytes32)),((uint256,address,uint8,(uint8,bytes32))[],uint16[3],string)",
    "structArrays": "(uint256,address,uint8,(uint8,bytes32))[],(uint8,bytes32)[2]",
    "enumArrays": "uint8[],uint128[4],address[]",
    "fnType": "function",
}
for f in sorted(fns, key=lambda f: f["name"]):
    ts = [ptype(p) for p in f["parameters"]["parameters"]]
    sig = "%s(%s)" % (f["name"], ",".join("?" if t is None else t for t in ts))
    sel = keccak256(sig.encode()).hex()[:8]
    if f["name"] in want:
        check("%s 의 타입 글 = %s" % (f["name"], want[f["name"]]), ",".join(str(t) for t in ts) == want[f["name"]])
    check("%s: keccak(%s)[:4] = solc selector %s" % (f["name"], sig[:70], f["functionSelector"]), None not in ts and sel == f["functionSelector"])
check("make_cases 가 param_abi_type 으로 적고 expr 문맥 타입은 잎만", "pt = param_abi_type(p, self.walk.ast.nodes)" in MC_SRC
      and "want = pt if pt is not None and ARG_LEAF.fullmatch(pt) else None" in MC_SRC)
m = re.search(r'ARG_LEAF = re\.compile\(r"([^"]+)"\)', HARNESS_SRC)
check("생성기 ARG_LEAF 글 = 하네스 ARG_LEAF 글", m is not None and getattr(EX, "ARG_LEAF", None) is not None and EX.ARG_LEAF.pattern == m.group(1))
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
