"""(LOG_impl I-120) d2-b.14 (A)·(B) 정적 꼴 수 — 엔진 없음, AST 걸음(ast_conds.Walk)만. 2,653 함수.
(A) 같은 직선 callee 호출 노드를 서로 다른 인자 풀이(호출 쪽 치환으로 render 한 인자)로 두 번 이상 걸은 경우 — 예전엔 마지막 치환만 남았다.
    a_any = 그런 노드가 있는 함수, a_check = 그 노드가 검사 조건(require·assert·if 등 checks 의 cond) 안에 있는 함수.
(B) bool 조건 사슬 callee(_bool_selector) 호출. b_any = 부르는 함수, b_check = 그 호출이 검사 조건 안에 있는 함수(require·if-revert·if-return·
    assert·조건식 — 반환값을 검사), b_skipped = 그 callee 의 if 를 더는 검사로 적지 않는 수(예전 조기 return 회피 자리).
사용: scan_ab.py <묶음 번호> <묶음 크기(타깃 수)> → parts/ab_<i>.json"""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as AC, storage_paths as SP, f0_measure as F

_orig_desc = AC.Walk._descend


def _descend(self, n, subst, depth, via, ctx_fn):
    r = self._callee(n, ctx_fn)
    if r is not None and r[0] is not None:
        try:
            args = tuple(self.render(a, subst) or ("?%s" % AC._raw(a)) for a in (n.get("arguments") or []))
        except Exception:                            # noqa: BLE001
            args = ("err",)
        self._dbg_args.setdefault(id(n), set()).add(args)
        sel = AC._bool_selector(r[0])
        if sel is not None:
            self._dbg_sel.add(id(n))
    return _orig_desc(self, n, subst, depth, via, ctx_fn)


AC.Walk._descend = _descend
_orig_init = AC.Walk.__init__


def _init(self, *a, **k):
    self._dbg_args, self._dbg_sel = {}, set()
    _orig_init(self, *a, **k)


AC.Walk.__init__ = _init
_orig_note = AC.Walk._note_check
_skipped = [0]


def _ids(x, out):
    st = [x]
    while st:
        y = st.pop()
        if isinstance(y, dict):
            if y.get("nodeType") == "FunctionCall":
                out.add(id(y))
            st.extend(v for v in y.values() if isinstance(v, (dict, list)))
        elif isinstance(y, list):
            st.extend(y)


IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]
rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}
    a = AC.Ast(u.out, srcs)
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
        in_check = set()
        for ch in w.checks:
            _ids(ch["cond"], in_check)
        multi = {k for k, v in w._dbg_args.items() if len(v) > 1 and k in w._call_straight}
        row = {"definition_id": did}
        if multi:
            row["a_any"] = len(multi)
            row["a_check"] = len(multi & in_check)
        if w._dbg_sel:
            row["b_any"] = len(w._dbg_sel)
            row["b_check"] = len(w._dbg_sel & in_check)
            # 예전 꼴: 사슬 if 가 검사(branch return 등)로 적혔을 자리 수 = 이번 걸음에서 건너뛴 사슬 if 를 지난 횟수의 근사(사슬 if id 수)
            row["b_sel_ifs"] = len(w._sel_ifs)
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("ab_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
