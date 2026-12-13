"""B-142 하위 표지 단위 확인: SubtagProbe.sol 을 solc 0.8.13 으로 AST 만 만들고 survey shape_flags 를 함수마다 부른다(엔진·deps 안 씀)."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
EVAL = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(EVAL, "baselines", "survey"))
import shape_survey as S
SRC = "SubtagProbe.sol"
inp = {"language": "Solidity", "sources": {SRC: {"content": open(os.path.join(HERE, SRC), encoding="utf-8").read()}},
       "settings": {"outputSelection": {"*": {"": ["ast"]}}}}
p = subprocess.run([os.path.join(EVAL, "solc", "solc-0.8.13.exe"), "--standard-json"], input=json.dumps(inp),
                   capture_output=True, text=True, encoding="utf-8")
out = json.loads(p.stdout)
errs = [e for e in out.get("errors", []) if e["severity"] == "error"]
if errs:
    raise SystemExit("\n".join(e["formattedMessage"] for e in errs))
asts = {SRC: out["sources"][SRC]["ast"]}
idx = S.Index(asts)
cdef = next(x for x in S._walk(asts[SRC]) if x.get("nodeType") == "ContractDefinition")
sizes, links = {(SRC, cdef["name"]): 1000}, {(SRC, cdef["name"]): False}
# (함수, 모양, 있어야 할 하위 표지, 없어야 할 하위 표지). 모양 자체가 없어야 하면 있어야 할 = None.
EXPECT = [
    ("A20_mixed_pos", "A20_length_vs_constant", {"dynamic_array", "mixed_origin"}, set()),
    ("A20_mixed_neg", "A20_length_vs_constant", {"dynamic_array"}, {"mixed_origin"}),
    ("A20_elem_pos", "A20_length_vs_constant", {"elem_bytes_string"}, set()),
    ("A20_elem_neg", "A20_length_vs_constant", {"dynamic_array"}, {"elem_bytes_string"}),
    ("A20_gt8_pos", "A20_length_vs_constant", {"want_len_gt8"}, set()),
    ("A20_gt8_neg", "A20_length_vs_constant", {"dynamic_array"}, {"want_len_gt8"}),
    ("A20_written_pos", "A20_length_vs_constant", {"written_before"}, set()),
    ("A20_written_neg", "A20_length_vs_constant", {"dynamic_array"}, {"written_before"}),
    ("A20_copy_pos", "A20_length_vs_constant", {"dynamic_bytes"}, set()),
    ("A20_copycd_pos", "A20_length_vs_constant", {"dynamic_bytes"}, set()),
    ("A20_copy_neg", "A20_length_vs_constant", None, set()),
    ("A21_elem_pos", "A21_length_arity", {"elem_bytes_string"}, set()),
    ("A21_elem_neg", "A21_length_arity", set(), {"elem_bytes_string"}),
    ("A21_mixed_pos", "A21_length_arity", {"mixed_origin"}, set()),
    ("A21_mixed_neg", "A21_length_arity", set(), {"mixed_origin"}),
    ("A28_res_pos", "A28_memory_copy_key", {"resolvable"}, {"unresolvable", "struct_ctor"}),
    ("A28_res_neg", "A28_memory_copy_key", {"unresolvable"}, {"resolvable"}),
    ("A28_loop_pos", "A28_memory_copy_key", {"loop_index"}, set()),
    ("A28_loop_neg", "A28_memory_copy_key", {"resolvable"}, {"loop_index"}),
    ("A28_ctor_pos", "A28_memory_copy_key", {"struct_ctor", "resolvable"}, set()),
    ("A28_ctor_neg", "A28_memory_copy_key", None, set()),
    ("A28_ctornamed_pos", "A28_memory_copy_key", {"struct_ctor", "resolvable"}, set()),
    ("A28_ctordeep_neg", "A28_memory_copy_key", None, set()),
    ("A28_otherwrite_pos", "A28_memory_copy_key", {"resolvable"}, {"unresolvable"}),
    ("A28_samewrite_pos", "A28_memory_copy_key", {"resolvable"}, {"unresolvable"}),
    ("A28_samewrite_neg", "A28_memory_copy_key", {"unresolvable"}, {"resolvable"}),
    ("A28_compound_neg", "A28_memory_copy_key", {"unresolvable"}, {"resolvable"}),
    ("A28_whole_neg", "A28_memory_copy_key", {"unresolvable"}, {"resolvable"}),
    ("A28_after_pos", "A28_memory_copy_key", {"resolvable"}, {"unresolvable"}),
    ("A28_mixed_pos", "A28_memory_copy_key", {"mixed_origin", "resolvable"}, set()),
    ("A28_mixed_neg", "A28_memory_copy_key", {"resolvable"}, {"mixed_origin"}),
    ("A28_cap_pos", "A28_memory_copy_key", {"chain_cap"}, set()),
    ("A28_cap_neg", "A28_memory_copy_key", {"resolvable"}, {"chain_cap"}),
]
fns = {x["name"]: x for x in S._walk(cdef) if x.get("nodeType") == "FunctionDefinition"}
fail = 0
for name, shape, must, mustnot in EXPECT:
    fl = S.shape_flags(idx, fns[name], cdef, sizes, links, SRC, solc08=True)
    v = fl.get(shape)
    subs = set((v or {}).get("sub") or []) if isinstance(v, dict) else set()
    if must is None:
        ok = v is None
    else:
        ok = v is not None and must <= subs and not (mustnot & subs)
    fail += not ok
    print(f"{'OK  ' if ok else 'FAIL'} {name:22s} {shape:24s} {'없음' if v is None else sorted(subs)}")
print(f"검사 {len(EXPECT)}, 실패 {fail}")
sys.exit(1 if fail else 0)
