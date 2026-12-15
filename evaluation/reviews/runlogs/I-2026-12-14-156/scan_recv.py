"""(LOG_impl I-156) tv6 진단 두 꼴의 정적 규모 — 엔진 없음, solc AST 걸음(ast_conds.Walk)만, 선정 2,653 함수(27-45 (가)와 같은 방식).
걸음이 외부 호출마다 부르는 Walk._note_external 을 가로채(원래 동작은 그대로) 호출 노드를 본다. 대상·modifier·callee 폐포.
(가) callrecv: 수신자 식 안에 형변환이 아닌 호출이 있는 interface 함수 호출(엔진 IReturn 키가 `IFace().f()` 로 묶이는 꼴, IReturnKey.receiver_key).
    loop = 걸음이 반복 안에 있을 때(Walk._loops 비지 않음 — 반복마다 수신자가 바뀔 수 있는 자리의 위쪽 근사).
    merge = 한 함수 안에서 원문이 다른 둘 이상의 지점이 같은 `IFace().f()` 키로 묶임.
(나) selfiface: 수신자가 형변환을 벗기면 `this` 인 interface 함수 호출(`I(address(this)).f()`). 비교용 selfcontract: 같은 꼴의 contract 타입 호출.
    mut = 호출한 함수 선언의 stateMutability(인터페이스 선언), used = 결과를 쓰는가(부모가 ExpressionStatement 가 아님).
사용: scan_recv.py <묶음 번호> <묶음 크기(타깃 수)> → parts/rv_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
_orig = AC.Walk._note_external


def is_cast(n):
    return isinstance(n, dict) and n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion"


def has_call(n):
    if isinstance(n, dict):
        if n.get("nodeType") == "FunctionCall" and n.get("kind") != "typeConversion":
            return True
        return any(has_call(v) for v in n.values() if isinstance(v, (dict, list)))
    if isinstance(n, list):
        return any(has_call(v) for v in n)
    return False


def strip_casts(n):
    while is_cast(n) and len(n.get("arguments") or []) == 1:
        n = n["arguments"][0]
    return n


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
    kind = dc.get("contractKind") if dc is not None else None
    if kind not in ("interface", "contract"):
        return
    base = e.get("expression") or {}
    par = self.ast.parent.get(call.get("id"))
    used = (par or {}).get("nodeType") != "ExpressionStatement"
    row = {"mut": d.get("stateMutability"), "used": used, "loop": bool(self._loops), "this_ctx": bool(self._this_ctx),
           "where": self.ast.where(call), "member": e.get("memberName"), "iface": dc.get("name")}
    sb = strip_casts(base)
    if sb is not base and sb.get("nodeType") == "Identifier" and sb.get("name") == "this":
        self._rv.append(dict(row, kind="selfiface" if kind == "interface" else "selfcontract"))
    elif kind == "interface" and has_call(base):
        self._rv.append(dict(row, kind="callrecv", text=AC._raw(base) + "." + str(e.get("memberName")) + "()"))


AC.Walk._note_external = _hook
_init = AC.Walk.__init__


def _init_hook(self, *a, **k):
    self._rv = []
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
        rows.append({"definition_id": did, "sites": getattr(w, "_rv", [])})
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("rv_%d.json" % IDX)).write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
