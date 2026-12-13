"""D2-44 영향 범위(엔진 없이 solc AST) — 선정 2,653 함수 중 "memory 복합 지역변수를 만드는 내부 함수가 호출 트리에서 두 번 이상 불리는" 함수 수.

정의(정적 근사):
  - 할당 함수 g: 본문(또는 이름 있는 반환)에 데이터 위치가 memory 인 struct·배열(bytes·string 제외) 변수 선언이 있다
    (엔진이 그 선언마다 할당 지점 하나로 heap 객체를 만든다 — 같은 지점에서 다시 할당하면 예전엔 다중 객체).
  - 호출 횟수: 타깃 함수에서 내부 호출(FunctionCall 의 대상이 FunctionDefinition — 같은 컨트랙트·상속·라이브러리 internal)을
    따라 내려가며(깊이 8, 재귀 끊음) 호출 지점마다 1, 루프(for·while·do) 안이면 2 로 센다. 경로마다 곱한다.
  - 영향: 어떤 할당 함수 g 의 누적 호출 수가 2 이상(같은 g 를 두 번 이상 부름 — 예전엔 두 번째부터 다중 객체·weak).
  - 가상 함수 재정의 해석은 하지 않는다(referencedDeclaration 대로) — 근사.
출력: 요약 + 함수별 목록(jsonl).
"""
import collections, json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, gen_cases as G

OUT = os.path.join(ROOT, "evaluation", "reviews", "runlogs", "I-2026-12-12-66")
LOOPS = ("ForStatement", "WhileStatement", "DoWhileStatement")


def is_mem_composite(vd):
    if vd.get("storageLocation") != "memory":
        return False
    ts = (vd.get("typeDescriptions") or {}).get("typeString") or ""
    if ts.startswith(("bytes ", "bytes", "string")) and "[" not in ts and "struct" not in ts:
        return False
    return "struct " in ts or "[" in ts


def allocates(fd):
    body = fd.get("body")
    rets = (fd.get("returnParameters") or {}).get("parameters") or []
    if any(is_mem_composite(p) for p in rets):
        return True
    stack = [body] if body else []
    while stack:
        n = stack.pop()
        if isinstance(n, dict):
            if n.get("nodeType") == "VariableDeclaration" and is_mem_composite(n):
                return True
            stack.extend(n.values())
        elif isinstance(n, list):
            stack.extend(n)
    return False


def calls_in(ast, fd):
    """fd 본문(과 modifier 호출 인자는 무시)의 내부 호출: [(callee FunctionDefinition, in_loop)]."""
    out = []

    def visit(n, loop):
        if isinstance(n, dict):
            nt = n.get("nodeType")
            if nt in LOOPS:
                loop = True
            if nt == "FunctionCall" and n.get("kind") == "functionCall":
                e = n.get("expression") or {}
                rid = e.get("referencedDeclaration")
                tgt = ast.nodes.get(rid) if rid is not None else None
                fts = (e.get("typeDescriptions") or {}).get("typeString") or ""
                # 내부 호출 = 함수 타입이 external 이 아닌 호출(같은 컨트랙트·상속·super·internal 라이브러리) — 외부 호출은 다른 프레임
                if tgt is not None and tgt.get("nodeType") == "FunctionDefinition" and tgt.get("body") is not None \
                        and "external" not in fts:
                    out.append((tgt, loop))
            for v in n.values():
                visit(v, loop)
        elif isinstance(n, list):
            for v in n:
                visit(v, loop)
    visit(fd.get("body"), False)
    for m in fd.get("modifiers") or []:                       # modifier 본문도 호출 트리에 있다
        rid = (m.get("modifierName") or {}).get("referencedDeclaration")
        md = ast.nodes.get(rid) if rid is not None else None
        if md is not None and md.get("nodeType") == "ModifierDefinition":
            visit(md.get("body"), False)
    return out


def counts(ast, fd, depth=0, mult=1, acc=None, path=()):
    acc = acc if acc is not None else collections.Counter()
    if depth > 8:
        return acc
    for g, loop in calls_in(ast, fd):
        if g["id"] in path:
            continue
        w = mult * (2 if loop else 1)
        acc[g["id"]] += w
        counts(ast, g, depth + 1, w, acc, path + (g["id"],))
    return acc


def main():
    res, n_fn, err = [], 0, collections.Counter()
    for r in F.selected_files():
        man = json.loads((F.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"].get(r["target"])
        try:
            ast, rel_of = G._ast_for(r["target"], man)
        except Exception as e:                             # noqa: BLE001
            ast, rel_of = None, None
            err["compile:" + type(e).__name__] += 1
        for f in [f for f in r["functions"] if f["selected"]]:
            n_fn += 1
            if ast is None:
                err["no_ast"] += 1
                continue
            parts = f["definition_id"].split("|")
            st, ln, _ = (int(x) for x in parts[-1].split(":"))
            fd = ast.find_function(rel_of.get(parts[-3]), st, ln)
            if fd is None:
                err["fn_not_found"] += 1
                continue
            c = counts(ast, fd)
            hit = sorted(((ast.nodes[g]["name"], k) for g, k in c.items() if k >= 2 and allocates(ast.nodes[g])),
                         key=lambda x: -x[1])
            own = allocates(fd)
            res.append({"definition_id": f["definition_id"], "name": f["name"], "affected": bool(hit), "repeat_alloc_callees": hit,
                        "target_allocates": own})
    aff = [x for x in res if x["affected"]]
    summ = {"functions": n_fn, "analyzed": len(res), "affected": len(aff), "errors": dict(err)}
    with open(os.path.join(OUT, "count_repeat_alloc.jsonl"), "w", encoding="utf-8") as fh:
        for x in res:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, "pilot_defs_affected.txt"), "w", encoding="utf-8") as fh:
        pilot = {l.strip() for l in open(os.path.join(DS, "pilot_defs.txt"), encoding="utf-8") if l.strip()}
        pa = [x["definition_id"] for x in aff if x["definition_id"] in pilot]
        summ["pilot_affected"] = len(pa)
        fh.write("\n".join(pa) + "\n")
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main()
