"""(LOG_impl I-163) tv9 Asset.markAsRedeemed 진단의 정적 규모 — 엔진 없음, solc AST 걸음(ast_conds.Walk d2-b.19)만, 선정 2,653 함수.
(B) 이름 호출 callee 후보 어긋남: 칸 도출(engine_api candidates)은 이름 호출 `f(…)`·`this.f(…)` 의 callee 를
    Evaluation.find_function_overloads_in_hierarchy 로 찾는다 — 대상 컨트랙트 자신, 그다음 부모를 **선언 순서로 깊이 우선** 내려가 그 이름의 함수를
    (본문 없는 interface·abstract 선언이라도) 처음 가진 컨트랙트의 overload 집합. 해석기는 C3 선형화에서 본문 있는 첫 정의로 보낸다.
    걸음이 지나는 이름 호출마다 두 규칙의 컨트랙트를 비교한다: dfs(첫 보유 컨트랙트, 그 함수의 본문 유무) 대 c3(본문 있는 첫 컨트랙트).
(A) 글자 참조 칸: 칸 도출의 상태변수 스칼라 규칙은 footprint 참조 ∪ "대상 함수 소스 글자에 단어로 나옴"(_referenced). 글자가 문자열 리터럴에만
    있으면(A1) 또는 코드 글자에는 있으나 footprint 어디서도 그 상태변수를 참조하지 않으면(A2 — 지역 변수·멤버 이름·함수 이름 등 같은 글자) 쓸모없는 칸이 생긴다.
    (엔진 소스는 정규화로 주석이 없다.) footprint 참조 = 걸음이 지나는 Identifier·MemberAccess 의 referencedDeclaration 이 상태변수.
사용: scan_i163.py <묶음 번호> <묶음 크기> → parts/s_<i>.json"""
import json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
_orig = AC.Walk._walk
STR = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def fdefs(c, name):
    return [n for n in (c.get("nodes") or []) if n.get("nodeType") == "FunctionDefinition" and n.get("name") == name
            and n.get("kind") in ("function", None)]


def dfs_owner(ast, c, name, seen=None):
    seen = seen if seen is not None else set()
    if c["id"] in seen:
        return None
    seen.add(c["id"])
    if fdefs(c, name):
        return c
    for b in c.get("baseContracts") or []:
        p = ast.nodes.get(((b.get("baseName") or {}).get("referencedDeclaration")))
        if p is not None:
            r = dfs_owner(ast, p, name, seen)
            if r is not None:
                return r
    return None


def _hook(self, n, subst, depth, via, ctx_fn):
    if isinstance(n, dict):
        rd = n.get("referencedDeclaration")
        if rd is not None and n.get("nodeType") in ("Identifier", "MemberAccess"):
            d = self.ast.nodes.get(rd)
            if d is not None and d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable"):
                self._sv_ref.add(d.get("name"))
        if n.get("nodeType") == "FunctionCall" and n.get("kind") == "functionCall":
            e = n.get("expression") or {}
            name = None
            if e.get("nodeType") == "Identifier":
                name = e.get("name")
            elif e.get("nodeType") == "MemberAccess" and (e.get("expression") or {}).get("nodeType") == "Identifier" \
                    and (e.get("expression") or {}).get("name") == "this":
                name = e.get("memberName")
            d = self.ast.nodes.get(e.get("referencedDeclaration")) if name else None
            dc = self.ast.contract_of(d) if d is not None and d.get("nodeType") == "FunctionDefinition" else None
            if dc is not None and dc.get("contractKind") != "library":
                own = dfs_owner(self.ast, self.tc, name)
                c3 = next((c for c in self.lin if any(f.get("implemented") for f in fdefs(c, name))), None)
                if own is not None and (c3 is None or own["id"] != c3["id"]):
                    self._b.append({"name": name, "dfs": own.get("name"), "dfs_kind": own.get("contractKind"),
                                    "dfs_impl": any(f.get("implemented") for f in fdefs(own, name)),
                                    "c3": c3.get("name") if c3 else None, "where": self.ast.where(n)})
    return _orig(self, n, subst, depth, via, ctx_fn)


AC.Walk._walk = _hook
_init = AC.Walk.__init__


def _init_hook(self, *a, **k):
    self._b, self._sv_ref = [], set()
    _init(self, *a, **k)


AC.Walk.__init__ = _init_hook
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    texts = {rel: (root / rel).read_bytes() for rel in man["files"]}
    a = AC.Ast(u.out, texts)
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
        st, ln, fi = (int(x) for x in w.fn["src"].split(":"))
        txt = texts.get(a.src_file.get(fi), b"")[st:st + ln].decode("utf-8", "replace")
        code = STR.sub('""', txt)
        svs = {d.get("name") for c in w.lin for d in (c.get("nodes") or [])
               if d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable") and d.get("mutability") != "constant"
               and d.get("constant") is not True}
        a1, a2 = [], []
        for nm in sorted(svs):
            if nm in w._sv_ref or not re.search(r"\b" + re.escape(nm) + r"\b", txt):
                continue
            (a2 if re.search(r"\b" + re.escape(nm) + r"\b", code) else a1).append(nm)
        rows.append({"definition_id": did, "b": w._b, "a1": a1, "a2": a2})
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("s_%d.json" % IDX)).write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
