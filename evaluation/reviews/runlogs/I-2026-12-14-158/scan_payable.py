"""(LOG_impl I-158) 엔진 IReturn 키 규칙이 payable(x) 를 호출로 보아 키가 IFace().f() 로 묶이는 꼴의 정적 규모 — 엔진 없음, solc AST 걸음(ast_conds.Walk, d2-b.17)만,
선정 2,653 함수(27-45 (가)와 같은 방식). Walk._note_external 을 가로채(원래 동작 그대로) interface 함수 호출을 본다. 대상·modifier·callee 폐포(this 문맥 포함, this_ctx 표시).
꼴: 수신자 식에 payable 형변환이 있고(has_payable), payable 을 빼면 형변환 아닌 호출이 없다(payable_only) — 엔진 키가 payable 때문에만 IFace().f() 가 되는 자리.
candidate = view·pure 이고 결과를 씀(엔진 IReturn 칸 후보). 셀 것(검증 세션 요청):
  (1) payable_only 후보 자리가 있는 함수 수.
  (2) 한 함수 안에서 같은 IFace().f() 키(인터페이스 정적 타입·함수)로 묶이는 후보 자리의 수신자 원문이 둘 이상이고 그중 payable_only 가 있는 함수 수.
  (3) 하네스 짝짓기(cg2_callsite — 칸 이름의 수신자 글을 원문 호출식과 짝지음)에 닿을 수 있는 함수 수 = 대상 문맥(this 문맥 밖)의 payable_only 후보가 있는 함수 수(위쪽 근사).
사용: scan_payable.py <묶음 번호> <묶음 크기(타깃 수)> → parts/pp_<i>.json"""
import json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
_orig = AC.Walk._note_external


def is_payable(n):
    return isinstance(n, dict) and n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion" \
        and AC._conv_name(n.get("expression") or {}) == "payable"


def walk(n, pred):
    if isinstance(n, dict):
        if pred(n):
            return True
        return any(walk(v, pred) for k, v in n.items() if isinstance(v, (dict, list)) and k != "typeName")
    if isinstance(n, list):
        return any(walk(v, pred) for v in n)
    return False


def _hook(self, call, subst):
    _orig(self, call, subst)
    if call.get("kind") not in (None, "functionCall"):
        return
    e = call.get("expression") or {}
    if e.get("nodeType") != "MemberAccess":
        return
    d = self.ast.nodes.get(e.get("referencedDeclaration"))
    if d is None or d.get("nodeType") != "FunctionDefinition":
        return
    dc = self.ast.contract_of(d)
    if dc is None or dc.get("contractKind") != "interface":
        return
    base = e.get("expression") or {}
    if AC._self_cast(base):
        return
    has_pay = walk(base, is_payable)
    other_call = walk(base, lambda x: x.get("nodeType") == "FunctionCall" and x.get("kind") != "typeConversion")
    if not (has_pay or other_call):
        return
    par = self.ast.parent.get(call.get("id"))
    ts = str((base.get("typeDescriptions") or {}).get("typeString") or "")
    m = re.fullmatch(r"contract (\S+)", ts)
    self._pp.append({"key": "%s().%s()" % (m.group(1) if m else "?", e.get("memberName")), "raw": AC._raw(base),
                     "payable_only": has_pay and not other_call, "has_payable": has_pay,
                     "cand": d.get("stateMutability") in ("view", "pure") and (par or {}).get("nodeType") != "ExpressionStatement",
                     "this_ctx": bool(self._this_ctx), "where": self.ast.where(call)})


AC.Walk._note_external = _hook
_init = AC.Walk.__init__


def _init_hook(self, *a, **k):
    self._pp = []
    _init(self, *a, **k)


AC.Walk.__init__ = _init_hook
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
        rows.append({"definition_id": did, "sites": getattr(w, "_pp", [])})
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("pp_%d.json" % IDX)).write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
