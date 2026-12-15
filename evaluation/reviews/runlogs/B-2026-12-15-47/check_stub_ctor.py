"""B-2026-12-15-47 (나) 확인 — anvil·forge·solc 실행 없음(이미 있는 빌드 산출물을 읽기만 한다).
1) 합성 AST 로 _unimplemented_stubs·_harness_ctor 를 고치기 전(before/case_v2.py)·뒤(harness/case_v2.py)에 돌려 비교한다.
   c1 Pausable 꼴(미구현 0, 기반 Owned 생성자 인자 없음), c2 기반 인자를 상속 지정자로 줌, c3 대상 자신 생성자만 인자 있음,
   c4 미구현 함수 + 기반 생성자 인자 없음, c5 기반 인자를 대상 생성자 modifier 자리로 줌.
2) 하네스 작업 폴더의 빌드 산출물(work/*/exec_v2/*/out/build-info/*.json) 전부에서, 모든 계약에 대해
   _harness_ctor 출력과(fullyImplemented = false 인 contract 는) _unimplemented_stubs 결과(예외 포함)를 고치기 전·뒤로 비교한다.
3) 지금까지 실행 기록(results/exec/*.jsonl)에서 H1_build stub_none_found 행을 센다.
출력에 정의 id 는 없다(계약 이름만, 다른 곳은 개수)."""
import glob, importlib.util, json, os, sys, types, collections
HERE = os.path.dirname(os.path.abspath(__file__))
HARN = os.path.abspath(os.path.join(HERE, "..", "..", "..", "baselines", "harness"))
sys.path.insert(0, HARN)
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
new = load(os.path.join(HARN, "case_v2.py"), "case_new")
old = load(os.path.join(HERE, "before", "case_v2.py"), "case_old")
def run(m, f, *a):
    try:
        return f"ok: {getattr(m, f)(*a).strip()!r}"
    except Exception as e:
        return f"{type(e).__name__}: {e.args}"
U = {"typeDescriptions": {"typeString": "address"}, "typeName": {"nodeType": "ElementaryTypeName", "name": "address"}, "name": "_o", "storageLocation": "default"}
def ctor(i, params, mods=()):
    return {"id": i, "nodeType": "FunctionDefinition", "kind": "constructor", "name": "", "implemented": True, "parameters": {"parameters": params},
            "returnParameters": {"parameters": []}, "modifiers": [{"modifierName": {"referencedDeclaration": r}} for r in mods]}
def fn(i, name, impl):
    return {"id": i, "nodeType": "FunctionDefinition", "kind": "function", "name": name, "implemented": impl, "functionSelector": "aa" + str(i),
            "visibility": "external", "stateMutability": "nonpayable", "baseFunctions": [], "parameters": {"parameters": []}, "returnParameters": {"parameters": []}}
def case(target_nodes, base_nodes, spec_args=False):
    T = {"id": 0, "name": "P", "contractKind": "contract", "nodes": target_nodes,
         "baseContracts": [{"baseName": {"referencedDeclaration": 1}, "arguments": [] if spec_args else None}], "linearizedBaseContracts": [0, 1]}
    O = {"id": 1, "name": "O", "contractKind": "contract", "nodes": base_nodes, "baseContracts": [], "linearizedBaseContracts": [1]}
    return types.SimpleNamespace(by_id={0: T, 1: O}), T
S = {
    "c1_pausable": case([ctor(10, []), fn(11, "setPaused", True)], [ctor(20, [U])]),
    "c2_spec_args": case([fn(11, "f", True)], [ctor(20, [U])], spec_args=True),
    "c3_own_ctor_only": case([ctor(10, [U]), fn(11, "f", True)], [ctor(20, [])]),
    "c4_unimpl_and_base_args": case([fn(11, "f", False)], [ctor(20, [U])]),
    "c5_modifier_args": case([ctor(10, [], mods=[1]), fn(11, "f", True)], [ctor(20, [U])]),
}
print("== 1) 합성 AST")
for k, (idx, T) in S.items():
    for f, a in (("_unimplemented_stubs", (idx, T, "0.8.2")), ("_harness_ctor", (idx, T))):
        b, n = run(old, f, *a), run(new, f, *a)
        print(f"{k} {f}\n  before: {b}\n  after : {n}")
print("== 2) 빌드 산출물")
cnt = collections.Counter(); changed = []
for bi in sorted(glob.glob(os.path.join(HARN, "work", "*", "exec_v2", "*", "out", "build-info", "*.json"))):
    cnt["build_info"] += 1
    d = json.load(open(bi, encoding="utf-8"))
    solc = d.get("solcVersion") or ""
    out = d.get("output", d)
    by_id = {}
    for src in out.get("sources", {}).values():
        for n in (src.get("ast") or {}).get("nodes", []):
            if n.get("nodeType") == "ContractDefinition":
                by_id[n["id"]] = n
    idx = types.SimpleNamespace(by_id=by_id)
    for c in by_id.values():
        cnt["contracts"] += 1
        b, n = run(old, "_harness_ctor", idx, c), run(new, "_harness_ctor", idx, c)
        cnt["ctor_same" if b == n else "ctor_diff"] += 1
        if b != n:
            changed.append(("ctor", c["name"]))
        if c.get("contractKind") == "contract" and not c.get("fullyImplemented", True):
            cnt["not_fully_impl"] += 1
            b, n = run(old, "_unimplemented_stubs", idx, c, solc), run(new, "_unimplemented_stubs", idx, c, solc)
            cnt["stubs_same" if b == n else "stubs_diff"] += 1
            if b != n:
                changed.append(("stubs", c["name"], b[:80], n[:80]))
    del d, out, by_id
print(dict(cnt))
print("바뀐 곳(계약 이름별 개수):", collections.Counter(changed).most_common())
print("== 3) 실행 기록의 stub_none_found")
rows = collections.Counter()
for jl in sorted(glob.glob(os.path.join(HARN, "results", "exec", "*.jsonl"))):
    for l in open(jl, encoding="utf-8"):
        if '"stub_none_found"' in l:
            rows[os.path.basename(jl)] += 1
print(dict(rows))
