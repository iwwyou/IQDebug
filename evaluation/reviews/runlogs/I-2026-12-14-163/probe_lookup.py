"""(LOG_impl I-163) 칸 도출의 callee 후보(find_function_overloads_in_hierarchy) 대 해석기 dispatch(C3 선형화). 엔진 1 프로세스."""
import os, sys
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe_asset.py"), encoding="utf-8").read().split("mode = sys.argv")[0]
exec(compile(_src, "probe_asset_head", "exec"))
an = s._ca
ev_ = an.evaluator
ccf = an.contract_cfgs["Asset"]
print("parents(Asset):", getattr(ccf, "parent_contracts", None))
ov = ev_.find_function_overloads_in_hierarchy(ccf, "ownerOf") or {}
for sig, g in ov.items():
    print("derivation cand:", sig, "contract=", getattr(g, "contract_name", None), "has_body=", getattr(g, "has_body", None),
          "return_vars=", [getattr(v, "identifier", None) for v in (getattr(g, "return_vars", None) or [])],
          "graph_nodes=", len(g.graph.nodes()) if getattr(g, "graph", None) is not None else None)
L = ev_.linearize(ccf)
print("C3:", [getattr(c, "contract_name", None) for c in L])
for sig, fs in ev_._functions_named(L, "ownerOf").items():
    print("dispatch order:", sig, [(getattr(g, "contract_name", None), getattr(g, "has_body", None)) for g in fs])
for sig, g in ov.items():
    for n in g.graph.nodes():
        print(" node", getattr(n, "name", n), [(getattr(st, "statement_type", None), str(getattr(st, "expr", None) or getattr(st, "return_value", None) or "")[:80]) for st in (getattr(n, "statements", None) or [])],
              "ret_val=", str(getattr(n, "return_vals", None) or getattr(n, "return_val", None))[:80])
    print(" related_variables:", list((getattr(g, "related_variables", None) or {}).keys()), "parameters:", getattr(g, "parameters", None))
    print(" attrs:", {k: (str(v)[:60]) for k, v in vars(g).items() if "ret" in k.lower()})
