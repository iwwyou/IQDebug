"""Solidity `new X(…)` 를 옵션별로 센다 — I-70 (27-46 덧붙임), VERIFY 조건 (c).
범위: 선정 타깃마다 그 컴파일 단위의 모든 소스(solc 출력 sources = import 폐포 전체 — 라이브러리·callee 가 있는 파일 포함).
    생성기 Walk 가 닿는 곳은 이 안에 있으므로 이 집계는 Walk 범위의 상한이다(엔진 없이 solc AST).
분류: 옵션 없음 / value / salt / salt+value (그 밖의 옵션 조합은 이름 그대로).
세는 단위: (1) 자리 = (타깃, 파일, 오프셋) — 같은 파일이 여러 타깃 폐포에 들어 있으면 타깃마다 센다.
          (2) 고유 자리 = (파일 바이트 sha256, 오프셋) — 내용이 같은 파일의 같은 자리는 한 번.
value 가 붙은 꼴은 value 인자가 리터럴 0 인지도 적는다(호출 경로 치환은 하지 않는 정적 상한 — 0 이 아닌 자리가 0 이면 판정 변화도 0)."""
import collections, hashlib, json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset"); sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, gen_cases as G

sites, uniq, hits = collections.Counter(), {}, []
n_targets, n_units = 0, 0
for r in F.selected_files():
    n_targets += 1
    man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"].get(r["target"])
    ast, _ = G._ast_for(r["target"], man)
    if ast is None:
        continue
    n_units += 1
    fsha = {rel: hashlib.sha256(b).hexdigest() for rel, b in ast.texts.items()}
    for n in ast.nodes.values():
        if n.get("nodeType") != "FunctionCall":
            continue
        e = n.get("expression") or {}
        opts = None
        if e.get("nodeType") == "FunctionCallOptions":
            opts, e = e, e.get("expression") or {}
        if e.get("nodeType") != "NewExpression":
            continue
        names = sorted((opts or {}).get("names") or [])
        kind = "none" if not names else "+".join(names)
        w = ast.where(n)
        sites[kind] += 1
        st, ln = n["src"].split(":")[:2]
        uk = (fsha.get(w["file"], w["file"]), st, ln)
        uniq.setdefault(uk, kind)
        if "value" in names:
            v = opts["options"][opts["names"].index("value")]
            zero = v.get("nodeType") == "Literal" and str(v.get("value")) in ("0", "0x0", "0x00")
            fn = ast.parent.get(n["id"])
            while fn is not None and fn.get("nodeType") not in ("FunctionDefinition", "ModifierDefinition"):
                fn = ast.parent.get(fn["id"])
            hits.append({"target": r["target"], "where": w, "function": (fn or {}).get("name"), "options": names,
                         "value_literal_zero": zero})
by_uniq = collections.Counter(uniq.values())
print(json.dumps({"targets": n_targets, "compiled_units": n_units,
                  "new_sites_by_options": dict(sites), "new_unique_sites_by_options": dict(by_uniq),
                  "value_sites": len(hits), "value_sites_nonzero": sum(1 for h in hits if not h["value_literal_zero"])},
                 ensure_ascii=False))
for h in hits:
    print(json.dumps(h, ensure_ascii=False))
