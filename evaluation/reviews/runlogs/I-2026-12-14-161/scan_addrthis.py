"""(LOG_impl I-161) tv8 회귀(I-157 자기 캐스트 판정이 address(this) 를 자기 캐스트로 봄)의 정적 규모 — 엔진 없음, solc AST 걸음(ast_conds.Walk d2-b.18)만,
선정 2,653 함수(27-45 (가)와 같은 방식). Walk._walk 를 가로채(원래 동작 그대로) 걸음이 지나는 MemberAccess 를 본다. 대상·modifier·callee 폐포(this 문맥 포함).
꼴: 멤버 접근의 바탕 식이 형변환·괄호를 벗기면 `this` 이고, 바깥(첫) 형변환이 interface·contract 타입이 아닌 것(address(this), payable(address(this)) …).
  lowlevel = 멤버가 주소 내장(call·staticcall·delegatecall·transfer·send·balance·code·codehash).
  usingfor = 멤버가 using-for 라이브러리 함수(`address(this).functionCall(…)` 꼴 — referencedDeclaration 이 라이브러리 함수).
  selfiface = 비교용: 바깥 형변환이 interface·contract 인 자기 캐스트(I-157 이 다루려던 꼴).
사용: scan_addrthis.py <묶음 번호> <묶음 크기(타깃 수)> → parts/at_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
LOW = {"call", "staticcall", "delegatecall", "transfer", "send", "balance", "code", "codehash"}
_orig = AC.Walk._walk


def strip(n):
    """(바깥 형변환 노드 | None, 벗긴 뒤 노드)."""
    outer = None
    while isinstance(n, dict):
        if n.get("nodeType") == "TupleExpression" and len(n.get("components") or []) == 1:
            n = n["components"][0]
        elif n.get("nodeType") == "FunctionCall" and n.get("kind") == "typeConversion" and len(n.get("arguments") or []) == 1:
            outer = outer or n
            n = n["arguments"][0]
        else:
            break
    return outer, n


def _hook(self, n, subst, depth, via, ctx_fn):
    if isinstance(n, dict) and n.get("nodeType") == "MemberAccess":
        outer, inner = strip(n.get("expression") or {})
        if outer is not None and isinstance(inner, dict) and inner.get("nodeType") == "Identifier" and inner.get("name") == "this":
            ts = str((outer.get("typeDescriptions") or {}).get("typeString") or "")
            d = self.ast.nodes.get(n.get("referencedDeclaration"))
            dc = self.ast.contract_of(d) if d is not None else None
            if ts.startswith("contract "):
                kind = "selfiface"
            elif n.get("memberName") in LOW:
                kind = "lowlevel"
            elif dc is not None and dc.get("contractKind") == "library":
                kind = "usingfor"
            else:
                kind = "other"
            self._at.append({"kind": kind, "member": n.get("memberName"), "outer": ts, "this_ctx": bool(self._this_ctx),
                             "where": self.ast.where(n)})
    return _orig(self, n, subst, depth, via, ctx_fn)


AC.Walk._walk = _hook
_init = AC.Walk.__init__


def _init_hook(self, *a, **k):
    self._at = []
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
        rows.append({"definition_id": did, "sites": getattr(w, "_at", [])})
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("at_%d.json" % IDX)).write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
