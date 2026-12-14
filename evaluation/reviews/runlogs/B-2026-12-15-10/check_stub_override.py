"""B-2026-12-15-10 (A) 확인 — anvil·forge·solc 없음.
1) 합성 AST 로 _unimplemented_stubs 를 고치기 전(before/case_v2.py)·뒤(harness/case_v2.py)에 돌려 비교한다.
   o1 OracleAbstract 꼴(IOracle.read ← OracleAbstract.read 가 baseFunctions 로 덮음), o2 다이아몬드(B·C 가 따로 선언, 둘 다 살아 있음),
   o3 한 선언, o4 덮인 기반만 구현(구현 IBase.f ← 미구현 Mid.f).
2) 지금까지 하네스 작업 폴더의 H.sol 전부에서 stub 줄의 override 꼴을 센다(여러 소유 계약 목록을 쓴 파일 = 바뀔 수 있는 유일한 곳)."""
import glob, importlib.util, os, re, sys, types
HERE = os.path.dirname(os.path.abspath(__file__))
HARN = os.path.abspath(os.path.join(HERE, "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, HARN)
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
new = load(os.path.join(HARN, "case_v2.py"), "case_new")
old = load(os.path.join(HERE, "before", "case_v2.py"), "case_old")
def fn(i, name, impl, base=(), sel="aa"):
    return {"id": i, "nodeType": "FunctionDefinition", "kind": "function", "name": name, "implemented": impl, "functionSelector": sel,
            "visibility": "external", "stateMutability": "view", "baseFunctions": list(base),
            "parameters": {"parameters": []}, "returnParameters": {"parameters": [{"typeDescriptions": {"typeString": "uint256"}, "typeName": {"nodeType": "ElementaryTypeName", "name": "uint256"}}]}}
def idx_of(contracts):
    return types.SimpleNamespace(by_id={c["id"]: c for c in contracts})
cases = {
    "o1_oracle": ([{"id": 1, "name": "OracleAbstract", "nodes": [fn(11, "read", False, [21])]}, {"id": 2, "name": "IOracle", "nodes": [fn(21, "read", False)]}], [1, 2]),
    "o2_diamond": ([{"id": 1, "name": "B", "nodes": [fn(11, "f", False)]}, {"id": 2, "name": "C", "nodes": [fn(21, "f", False)]}], [1, 2]),
    "o3_single": ([{"id": 1, "name": "A", "nodes": [fn(11, "f", False)]}], [1]),
    "o4_impl_base_covered": ([{"id": 1, "name": "Mid", "nodes": [fn(11, "f", False, [21])]}, {"id": 2, "name": "IBase", "nodes": [fn(21, "f", True)]}], [1, 2]),
}
for name, (cs, lin) in cases.items():
    cdef = {"id": 0, "linearizedBaseContracts": [0] + lin}
    idx = idx_of(cs + [{"id": 0, "name": "T", "nodes": []}])
    res = []
    for m in (old, new):
        try:
            res.append(m._unimplemented_stubs(idx, cdef, "0.8.38").strip())
        except Exception as e:
            res.append(f"{type(e).__name__}: {getattr(e, 'args', '')}")
    print(f"{name}\n  before: {res[0]}\n  after : {res[1]}")
files = sorted(glob.glob(os.path.join(HARN, "work", "*", "exec_v2", "*", "src", "__harness__", "H.sol")))
n_stub, multi, single, none_ = 0, [], 0, 0
for p in files:
    s = open(p, encoding="utf-8").read()
    lines = [l for l in s.splitlines() if "__harness_unimplemented:" in l]
    if not lines:
        continue
    n_stub += 1
    for l in lines:
        if re.search(r"override\(", l):
            multi.append(os.path.relpath(p, HARN))
        elif " override" in l:
            single += 1
        else:
            none_ += 1
print(f"H.sol {len(files)}, stub 있는 파일 {n_stub}, stub 줄: 단일 override {single}, override 없음 {none_}, 목록 override 파일 {sorted(set(multi))}")
