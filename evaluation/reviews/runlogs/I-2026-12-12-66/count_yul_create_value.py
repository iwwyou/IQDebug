"""Yul `create(v, …)`·`create2(v, …)` 중 v 가 리터럴 0 이 아닌 것 — 선정 타깃 컴파일 단위 전체(엔진 없이 solc AST). VERIFY_I-66 요청 (2)."""
import json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset"); sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, gen_cases as G
hits, seen_files, n_create = [], set(), 0
for r in F.selected_files():
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"].get(r["target"])
    ast, _ = G._ast_for(r["target"], man)
    if ast is None:
        continue
    for n in ast.nodes.values():
        if n.get("nodeType") != "InlineAssembly":
            continue
        stack = [n.get("AST")]
        while stack:
            y = stack.pop()
            if isinstance(y, dict):
                if y.get("nodeType") == "YulFunctionCall" and (y.get("functionName") or {}).get("name") in ("create", "create2"):
                    n_create += 1
                    a0 = (y.get("arguments") or [None])[0] or {}
                    zero = a0.get("nodeType") == "YulLiteral" and str(a0.get("value")) in ("0", "0x0", "0x00")
                    if not zero:
                        fn = ast.parent.get(n["id"])
                        while fn is not None and fn.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
                            fn = ast.parent.get(fn["id"])
                        key = (ast.where(n)["src"], (fn or {}).get("name"))
                        if key not in seen_files:
                            seen_files.add(key)
                            hits.append({"target": r["target"], "where": ast.where(n), "function": (fn or {}).get("name"),
                                         "fn": y["functionName"]["name"], "value_arg": a0.get("nodeType"), "value": a0.get("value") or a0.get("name")})
                stack.extend(y.values())
            elif isinstance(y, list):
                stack.extend(y)
print(json.dumps({"yul_create_calls": n_create, "nonzero_value_sites": len(hits)}, ensure_ascii=False))
for h in hits:
    print(json.dumps(h, ensure_ascii=False))
