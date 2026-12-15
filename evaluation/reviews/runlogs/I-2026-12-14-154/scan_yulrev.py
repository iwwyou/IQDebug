"""(LOG_impl I-154) 엔진 없음, solc AST 걸음(ast_conds.Walk), 선정 2,653 함수(27-45 (가)와 같은 방식). 두 가지를 센다.
A. I-153 (다) 꼴의 정정판 — 사슬의 모든 고리에서 참 갈래가 늘 revert 하지 않아야 한다(_always_revert 거짓). I-153 은 Address.sol 의
   "되돌림 사유 전달" if(참 갈래 = assembly revert, 거짓 갈래 = revert)를 꼴로 잘못 셌다(VERIFY_I-2026-12-14-153).
B. 참 갈래가 늘 revert 하는데(_always_revert 참 — Yul revert 로 끝나는 assembly, 두 갈래 모두 revert 인 안쪽 if 포함) Walk 가 plain 으로 적은 if 자리.
   ast_conds._exit_kind 가 Yul revert 를 탈출로 보지 않아서다. 거짓 갈래로 나눈다:
   none = 거짓 갈래 없음(if (c) { assembly { … revert(…) } } — 27-31 의 if-revert 꼴인데 검사로 안 적힘),
   cont = 거짓 갈래가 있고 늘 revert 하지 않음(역시 검사 꼴, 통과 쪽 = 조건 거짓),
   both = 거짓 갈래도 늘 revert(두 갈래 모두 revert — 검사가 아님).
풀림 근사: I-153 과 같다(진입 이름 전부를 변수로 본 z3_ast.Tr 번역에서 opaque 없음 + 고정값 아닌 진입 이름 사용, 위쪽 근사).
사용: scan_yulrev.py <묶음 번호> <묶음 크기(타깃 수)> → parts/yr_<i>.json"""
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


def _plain_link(n):
    return AC._body_exit(n.get("trueBody")) is None and not AC._always_revert(n.get("trueBody"))


def chain(n):
    if not _plain_link(n):
        return None
    links, cur = [n], n
    while True:
        fb = cur.get("falseBody")
        if fb is None:
            return None
        if fb.get("nodeType") == "IfStatement" and _plain_link(fb):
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


def resolve(w, tr, c, conds):
    ok, used, whys = True, set(), []
    for cond in conds:
        wy = []
        with ZA._at(w, c["snap"]):
            tt = tr.tree(cond, c["subst"], c["snap"], c["written"], wy)
        if ZA._has_opaque(tt):
            ok = False; whys += wy
        used |= {x for x in refs(tt, set()) if x not in FIX}
    return ok and bool(used), (sorted(set(whys)) if not ok else ([] if used else ["no_entry_name"]))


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
        tr = ZA.Tr(w, lambda k: True, set(FIX))
        er, yr = {}, {}
        for c in ifs:
            n = c["_node"]; src = c["where"]["src"]
            if c["branch"] == "plain" and AC._always_revert(n.get("trueBody")):
                fb = n.get("falseBody")
                sub = "none" if fb is None else ("both" if AC._always_revert(fb) else "cont")
                ok, why = resolve(w, tr, c, [n.get("condition")])
                h = yr.setdefault(src, {"where": c["where"], "sub": sub, "resolved": False, "whys": set()})
                h["resolved"] = h["resolved"] or ok
                h["whys"] |= set(why) if not ok else set()
            if id(n) in false_ids:
                continue
            links = chain(n)
            if links is None:
                continue
            ok, why = resolve(w, tr, c, [ln.get("condition") for ln in links])
            h = er.setdefault(src, {"where": c["where"], "links": len(links), "resolved": False, "whys": set()})
            h["resolved"] = h["resolved"] or ok
            h["whys"] |= set(why) if not ok else set()
        row = {"definition_id": did}
        def dump(d, extra):
            return [{"src": k, "file": v["where"].get("file"), "line": v["where"].get("line"), extra: v[extra],
                     "resolved": v["resolved"], "whys": sorted(v["whys"])} for k, v in sorted(d.items())]
        if er:
            row["elserev"] = dump(er, "links")
        if yr:
            row["yulrev_plain"] = dump(yr, "sub")
        if er or yr:
            row["yul_ast"] = sorted({y["kind"] for y in w.yul_ast})
            row["eth"] = sorted({v["kind"] for v in w.value_transfers})
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("yr_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
