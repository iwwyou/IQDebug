"""(LOG_impl I-100) 엔진 오류 두 꼴이 선정 415 타깃에 몇 번 나오는지 정적으로 센다(solc AST, 엔진 실행 없음).
(1) paren_call_member: `(recv.f(..)).g(..)` — 괄호 하나로 싼 외부 호출(수신자 타입이 contract/interface) 결과에 멤버 호출.
(2) delete_via_storage_ref: `delete p.<..>[i]` — 뿌리가 storage 포인터(파라미터·지역)이고 index 접근을 지나는 delete."""
import json, sys, pathlib
REPO = pathlib.Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
hits = {"paren_call_member": [], "delete_via_storage_ref": []}
seen_src = set()
for r in F.selected_files():
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    ast = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    for n in ast.nodes.values():
        nt = n.get("nodeType")
        if nt == "FunctionCall" and (n.get("expression") or {}).get("nodeType") == "MemberAccess":
            b = n["expression"].get("expression") or {}
            if b.get("nodeType") == "TupleExpression" and len(b.get("components") or []) == 1:
                c = b["components"][0] or {}
                if c.get("nodeType") == "FunctionCall" and (c.get("expression") or {}).get("nodeType") == "MemberAccess":
                    rt = AC._type_string((c["expression"].get("expression") or {}))
                    if rt.startswith("contract ") or rt.startswith("interface "):
                        hits["paren_call_member"].append({"target": t, "src": n["src"], "member": n["expression"].get("memberName")})
        if nt == "UnaryOperation" and n.get("operator") == "delete":
            e, via_index = n.get("subExpression") or {}, False
            while e.get("nodeType") in ("IndexAccess", "MemberAccess"):
                via_index |= e["nodeType"] == "IndexAccess"
                e = e.get("baseExpression") or e.get("expression") or {}
            d = ast.nodes.get(e.get("referencedDeclaration")) if e.get("nodeType") == "Identifier" else None
            if via_index and d is not None and not d.get("stateVariable") and d.get("storageLocation") == "storage":
                hits["delete_via_storage_ref"].append({"target": t, "src": n["src"], "var": d.get("name")})
for k, v in hits.items():
    print(k, len(v), "targets", len({h["target"] for h in v}))
pathlib.Path(__file__).with_name("engine_pattern_hits.json").write_text(json.dumps(hits, ensure_ascii=False, indent=1), encoding="utf-8")
