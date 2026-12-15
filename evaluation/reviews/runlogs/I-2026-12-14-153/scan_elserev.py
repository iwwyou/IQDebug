"""(LOG_impl I-153) tv5 진단 (다) 꼴의 정적 규모 — 엔진 없음, solc AST 걸음(ast_conds.Walk)만, 선정 2,653 함수(27-45 (가)와 같은 방식).
꼴: IfStatement 의 참 갈래가 탈출문이 아니고(ast_conds._body_exit 가 None), else-if 사슬(거짓 갈래가 IfStatement 이고 그 참 갈래도 탈출이 아니면 이어감)의
끝 거짓 갈래가 늘 revert(ast_conds._always_revert)인 사슬. 사슬 머리만 센다(다른 if 의 거짓 갈래인 if 는 머리가 아니다).
걸음이 기록하는 검사 자리(Walk._note_check — 대상·modifier·callee 폐포, this.f() 본문 제외)를 가로채 노드를 함께 받는다.
번역 근사(셀 것 (3)): 칸 집합이 없으므로 진입 이름 전부를 변수로 보고(z3_ast.Tr is_var 참) 사슬의 모든 조건이 opaque 없이 번역되고
고정값(문맥 전역·msg.sender·tx.origin·this) 아닌 진입 이름을 하나 이상 쓰면 "풀림" 이다(다룰 경우 실제로 값을 정할 수 있는 자리의 위쪽 근사).
비교용 (4): 27-60 (가) 꼴(참 갈래 return + 거짓 갈래 늘 revert, _if_branch == check) 자리.
사용: scan_elserev.py <묶음 번호> <묶음 크기(타깃 수)> → parts/er_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
FIX = {k for k, v in MC.CONTEXT.items() if isinstance(v, int)} | {"msg.sender", "tx.origin", "this"} | set(ZA.CTX)

_orig = AC.Walk._note_check


def _hook(self, cond, subst, kind, branch, node):
    _orig(self, cond, subst, kind, branch, node)
    if self._this_ctx or kind != "IfStatement":
        return
    self.checks[-1]["_node"] = node


def chain(n):
    """머리 n 이 꼴이면 [사슬 노드들], 아니면 None."""
    if AC._body_exit(n.get("trueBody")) is not None:
        return None
    links, cur = [n], n
    while True:
        fb = cur.get("falseBody")
        if fb is None:
            return None
        if fb.get("nodeType") == "IfStatement" and AC._body_exit(fb.get("trueBody")) is None:
            links.append(fb); cur = fb
            continue
        return links if AC._always_revert(fb) else None


def refs(t, out):
    if isinstance(t, dict):
        if t.get("t") == "ref" and t.get("label"):
            out.add(t["label"])
        for v in t.values():
            if isinstance(v, (dict, list)):
                refs(v, out)
    elif isinstance(t, list):
        for v in t:
            refs(v, out)
    return out


AC.Walk._note_check = _hook
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    a = AC.Ast(u.out, {rel: (root / rel).read_bytes() for rel in man["files"]})
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        did = f["definition_id"]
        try:
            w = AC.function_walk(a, did, rel_of)
        except Exception as e:                      # noqa: BLE001
            rows.append({"definition_id": did, "error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            continue
        if w is None:
            rows.append({"definition_id": did, "no_walk": True})
            continue
        ifs = [c for c in w.checks if c.get("_node") is not None]
        false_ids = {id(c["_node"].get("falseBody")) for c in ifs if c["_node"].get("falseBody") is not None}
        by_node = {}
        for c in ifs:
            by_node.setdefault(id(c["_node"]), []).append(c)
        tr = ZA.Tr(w, lambda k: True, set(FIX))
        hits, chk60 = {}, set()
        for c in ifs:
            n = c["_node"]
            if c["branch"] == "check":
                chk60.add(c["where"]["src"])
            if id(n) in false_ids:
                continue                                   # else-if 고리 — 머리가 아니다
            links = chain(n)
            if links is None:
                continue
            src = c["where"]["src"]
            # 사슬 조건 번역(이 머리 자리의 치환·시점으로 모든 고리 조건을 번역 — 고리 사이에 쓰기가 없다고 보는 근사)
            ok, used, whys = True, set(), []
            for ln in links:
                wy = []
                with ZA._at(w, c["snap"]):
                    tt = tr.tree(ln.get("condition"), c["subst"], c["snap"], c["written"], wy)
                if ZA._has_opaque(tt):
                    ok = False; whys += wy
                used |= {x for x in refs(tt, set()) if x not in FIX}
            h = hits.setdefault(src, {"where": c["where"], "links": len(links), "resolved": False, "whys": set()})
            h["resolved"] = h["resolved"] or (ok and bool(used))
            if not ok:
                h["whys"] |= set(whys)
            elif not used:
                h["whys"].add("no_entry_name")
        row = {"definition_id": did}
        if hits:
            row["elserev"] = [{"src": k, "file": v["where"].get("file"), "line": v["where"].get("line"), "links": v["links"],
                               "resolved": v["resolved"], "whys": sorted(v["whys"])} for k, v in sorted(hits.items())]
            row["yul_ast"] = sorted({y["kind"] for y in w.yul_ast})
            row["eth"] = sorted({v["kind"] for v in w.value_transfers})
        if chk60:
            row["check60"] = len(chk60)
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("er_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
