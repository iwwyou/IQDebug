"""(LOG_impl I-168) 호출 경로 정적 집계 — 엔진 없음, solc AST 만. 선정 2,653 함수마다 대상에서 시작하는 내부 호출 경로를 센다.
호출 자리 = (호출식 노드, callee). modifier 본문의 자리는 modifier 적용마다 따로 센다(엔진 uid 가 적용 회차별로 다르다).
callee 해석은 ast_conds.Walk 의 _callee·_this_callee(C3 선형화, super, 라이브러리, this.f, 자기 캐스트). 경로 위에 이미 있는 함수는 들어가지 않는다(엔진 재귀 요약).
  keys  = 지금 엔진 저장 키 수(서로 다른 호출 자리),  paths = 호출 경로 수(제안 키 수)
  clash = 경로가 둘 이상인 호출 자리(지금 덮이는 자리)
정적 상한이다 — 도달 불가 호출도 센다. 사용: scan_paths.py <묶음 번호> <묶음 크기>"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F
IDX, SIZE, CAP = int(sys.argv[1]), int(sys.argv[2]), 200000
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
SKIP = ("typeDescriptions", "documentation", "overrides")


def descend(n, pred, out):
    if isinstance(n, dict):
        if "nodeType" in n and pred(n):
            out.append(n)
        for k, v in n.items():
            if k not in SKIP and isinstance(v, (dict, list)):
                descend(v, pred, out)
    elif isinstance(n, list):
        for v in n:
            descend(v, pred, out)
    return out


is_call = lambda n: n["nodeType"] == "FunctionCall"
is_loop = lambda n: n["nodeType"] in ("ForStatement", "WhileStatement", "DoWhileStatement")


class R(AC.Walk):
    def __init__(self, ast, fn, tc):                 # 걷지 않는다 — 호출 해석만 빌린다
        self.ast, self.fn, self.tc = ast, fn, tc
        self.lin = [ast.nodes[i] for i in (tc.get("linearizedBaseContracts") or []) if i in ast.nodes]
        self.memo = {}

    def target(self, call, ctx):
        r = self._callee(call, ctx)
        if r is not None:
            return r[0]
        return self._this_callee(call)

    def sites(self, fd):
        if fd["id"] in self.memo:
            return self.memo[fd["id"]]
        res, loop, fail, parts = [], False, False, [(fd.get("body"), fd, "")]
        for i, mi in enumerate(fd.get("modifiers") or []):
            md = self.ast.nodes.get((mi.get("modifierName") or {}).get("referencedDeclaration"))
            if md is None or md.get("nodeType") != "ModifierDefinition":
                continue
            parts += [(mi.get("arguments") or [], fd, "a%d" % i), (md.get("body"), md, "m%d" % i)]
        for body, ctx, tag in parts:
            loop = loop or bool(descend(body, is_loop, []))
            for c in descend(body, is_call, []):
                e = c.get("expression") or {}
                if e.get("nodeType") == "Identifier" and e.get("name") in ("require", "assert", "revert"):
                    fail = True
                t = self.target(c, ctx)
                if t is not None:
                    res.append(((tag, c["id"], t["id"]), t))
            fail = fail or bool(descend(body, lambda n: n["nodeType"] == "RevertStatement", []))
        own = self.ast.contract_of(fd)
        over = sum(1 for m in (own.get("nodes") or []) if m.get("nodeType") == "FunctionDefinition"
                   and m.get("name") == fd.get("name")) > 1 if own else False
        self.memo[fd["id"]] = (res, {"loop": loop, "fail": fail, "over": over, "mod": len(parts) > 1})
        return self.memo[fd["id"]]


def count(r, fn):
    keys, fns, paths, depth, capped = {}, {}, 0, 0, False
    stack = [(fn, (fn["id"],))]
    while stack:
        f, on = stack.pop()
        for k, t in r.sites(f)[0]:
            if t["id"] in on:
                continue
            paths += 1
            keys[k] = keys.get(k, 0) + 1
            fns[t["id"]] = fns.get(t["id"], 0) + 1
            depth = max(depth, len(on))
            if paths >= CAP:
                return keys, fns, paths, depth, True
            stack.append((t, on + (t["id"],)))
    return keys, fns, paths, depth, capped


rows = []
for rec in list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]:
    t = rec["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        rows += [{"definition_id": f["definition_id"], "error": "no unit"} for f in rec["functions"] if f["selected"]]
        continue
    root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in rec["functions"]:
        if not f["selected"]:
            continue
        did = f["definition_id"]
        p = did.split("|")
        st, ln, _ = (int(x) for x in p[-1].split(":"))
        rel = rel_of.get(p[-3]); fd = a.find_function(rel, st, ln) if rel else None
        tc = next((c for c in a.contracts.get(p[-2], []) if a.src_file.get(int(c["src"].split(":")[-1])) == rel), None)
        if fd is None or tc is None:
            rows.append({"definition_id": did, "error": "not found"}); continue
        r = R(a, fd, tc)
        keys, fns, paths, depth, capped = count(r, fd)
        clash = [k for k, n in keys.items() if n > 1]
        info = {i: r.memo[i][1] if i in r.memo else r.sites(a.nodes[i])[1] for i in fns}
        rows.append({"definition_id": did, "keys": len(keys), "paths": paths, "depth": depth, "capped": capped,
                     "clash": len(clash), "clash_fail": sum(1 for k in clash if info[k[2]]["fail"]),
                     "same_fn2": any(n > 1 for n in fns.values()),
                     "loop2": any(n > 1 and info[i]["loop"] for i, n in fns.items()),
                     "over": any(info[i]["over"] for i in fns), "mod": any(info[i]["mod"] for i in fns)})
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("p_%02d.json" % IDX)).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
