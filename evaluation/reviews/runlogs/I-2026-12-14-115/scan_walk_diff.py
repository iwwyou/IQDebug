"""(LOG_impl I-115) d2-b.12 정적 꼴 집계 — 엔진 없음, AST 걸음만. 옛 ast_conds(before/)와 새 ast_conds 로 같은 함수를 걸어 수정 꼴별로 센다.
값이 아니라 꼴의 수다(값이 바뀌는지는 칸 집합·기준점이 있어야 해서 t1b·파일럿 실생성으로 잰다).
사용: scan_walk_diff.py <묶음 번호> <묶음 크기(타깃 수)> → parts/walk_<i>.json"""
import importlib.util, json, pathlib, re, sys
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
import ast_conds as NEW, storage_paths as SP, f0_measure as F, z3_ast as ZA, make_cases as MC
spec = importlib.util.spec_from_file_location("ast_conds_old", str(D / "before" / "ast_conds.py"))
OLD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(OLD)

IDX, SIZE = int(sys.argv[1]), int(sys.argv[2])
man_all = json.loads((SP.NORM / "manifest.json").read_text(encoding="utf-8"))["targets"]
files = list(F.selected_files())[IDX * SIZE:(IDX + 1) * SIZE]


def sides(w, mod):
    """검사마다 (자리, 갈래, 원자 쪽 render 키들)."""
    out = []
    for c in w.checks:
        acc = []
        stack = [c["cond"]]
        while stack:
            x = stack.pop()
            if not isinstance(x, dict):
                continue
            t = x.get("nodeType")
            if t == "BinaryOperation" and x.get("operator") in ("&&", "||"):
                stack += [x.get("leftExpression"), x.get("rightExpression")]
            elif t == "UnaryOperation" and x.get("operator") == "!":
                stack.append(x.get("subExpression"))
            elif t == "TupleExpression" and len(x.get("components") or []) == 1:
                stack.append(x["components"][0])
            elif t == "BinaryOperation":
                acc.append((w.render(x.get("leftExpression") or {}, c["subst"]), w.render(x.get("rightExpression") or {}, c["subst"]),
                            x.get("operator"), w.const(x.get("leftExpression") or {}, c["subst"]), w.const(x.get("rightExpression") or {}, c["subst"])))
            else:
                acc.append((w.render(x, c["subst"]), None, None, None, None))
        out.append((json.dumps(c["where"], sort_keys=True), c["branch"], c["kind"], acc))
    return out


import contextlib


@contextlib.contextmanager
def _null():
    yield


def _state_root(w, a):
    """원자 안에 상태변수를 뿌리로 하는 index 경로가 있는가."""
    stack = [a]
    while stack:
        x = stack.pop()
        if not isinstance(x, dict):
            continue
        if x.get("nodeType") == "IndexAccess":
            b = x
            while isinstance(b, dict) and b.get("nodeType") in ("IndexAccess", "MemberAccess"):
                b = b.get("baseExpression") if b["nodeType"] == "IndexAccess" else b.get("expression")
            d = w.ast.nodes.get((b or {}).get("referencedDeclaration"))
            if d is not None and d.get("stateVariable"):
                return True
        stack += [v for v in x.values() if isinstance(v, (dict, list))]
        stack = [y for z in stack for y in (z if isinstance(z, list) else [z])]
    return False


rows = []
for r in files:
    t = r["target"]; man = man_all.get(t); u = SP.unit_of(t)
    if u.out is None or man is None:
        continue
    root = SP.NORM / man["id"]
    srcs = {rel: (root / rel).read_bytes() for rel in man["files"]}
    a_new, a_old = NEW.Ast(u.out, srcs), OLD.Ast(u.out, srcs)
    rel_of = {orig: rel for rel, orig in man["files"].items()}
    for f in r["functions"]:
        if not f["selected"]:
            continue
        did = f["definition_id"]
        try:
            wn = NEW.function_walk(a_new, did, rel_of)
            wo = OLD.function_walk(a_old, did, rel_of)
        except Exception as e:                      # noqa: BLE001
            rows.append({"definition_id": did, "error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            continue
        if wn is None or wo is None:
            rows.append({"definition_id": did, "no_walk": True})
            continue
        sn, so = sides(wn, NEW), sides(wo, OLD)
        row = {"definition_id": did}
        # (가) 갈래 return → check
        bo = {(wh, k) for wh, br, k, _a in so if br == "return"}
        ga = [(wh, acc) for wh, br, k, acc in sn if br == "check" and (wh, k) in bo]
        if ga:
            row["ga_return_to_check"] = len(ga)
            # 기준점(B0)이 정할 수 있는 꼴: 원자가 하나이고 그 쪽이 칸 키로 풀리는(bool 단독·칸 대 상수) 것. 나머지는 z3 쪽만
            row["ga_b0_direct"] = sum(1 for _wh, acc in ga if len(acc) == 1 and acc[0][0] is not None
                                     and (acc[0][2] is None or acc[0][3] is not None or acc[0][4] is not None))
        # (나) 새로 풀린 원자 쪽(render) — 직선 callee·payable
        new_keys = set()
        for (wh, _b, _k, an), (_wh2, _b2, _k2, ao) in zip(sn, so):
            for x, y in zip(an, ao):
                for i in (0, 1):
                    if x[i] is not None and y[i] is None:
                        new_keys.add(x[i])
                    elif x[i] is not None and y[i] is not None and x[i] != y[i]:
                        new_keys.add(x[i])
        if new_keys:
            row["na_new_render"] = sorted(new_keys)[:8]
            row["na_new_render_n"] = len(new_keys)
            # 검사 원자 맨 위의 직선 callee 는 기준점(_expand)·z3(_call_ret)가 이미 펼쳤다 — 키 안(index)·payable 이름이 바뀐 것만 새 효과
            nk = sorted(k for k in new_keys if "[" in k or "payable(" in k)
            if nk:
                row["na_key_effect"] = nk[:8]
        # 걸음 기록 쪽 차이(폭 0 고정 칸·외부 호출 인자 꼴·키 풀이) — render 가 넓어지며 생길 수 있는 곁효과
        fo = {k: sorted(v) for k, v in wo.fixed_keys.items()}
        fn_ = {k: sorted(v) for k, v in wn.fixed_keys.items()}
        if fo != fn_:
            row["fk_diff"] = {"added": sorted(set(fn_) - set(fo))[:8], "removed": sorted(set(fo) - set(fn_))[:8],
                              "kind_changed": sorted(k for k in set(fo) & set(fn_) if fo[k] != fn_[k])[:8]}
        if json.dumps(sorted((k, sorted(map(str, v))) for k, v in wo.iface_args().items())) != \
                json.dumps(sorted((k, sorted(map(str, v))) for k, v in wn.iface_args().items())):
            row["iface_args_diff"] = True
        if wo.varying_iface_keys() != wn.varying_iface_keys():
            row["varying_iface_diff"] = [sorted(wo.varying_iface_keys() - wn.varying_iface_keys()), sorted(wn.varying_iface_keys() - wo.varying_iface_keys())]
        if {k: sorted(v) for k, v in wo.key_resolved.items()} != {k: sorted(v) for k, v in wn.key_resolved.items()}:
            row["key_resolved_diff"] = True
        if sorted(wo.array_index_direct) != sorted(wn.array_index_direct) or sorted(wo.enum_casts) != sorted(wn.enum_casts):
            row["idx_enum_diff"] = [sorted(set(wn.array_index_direct) ^ set(wo.array_index_direct)), sorted(set(wn.enum_casts) ^ set(wo.enum_casts))]
        # (다) 반복 상한에서 빠진 칸
        lo = {k for k, ks in wo.fixed_keys.items() if "loop_bound" in ks}
        ln = {k for k, ks in wn.fixed_keys.items() if "loop_bound" in ks}
        if lo - ln:
            row["da_loop_start_dropped"] = sorted(lo - ln)
        if ln - lo:
            row["da_loop_bound_added"] = sorted(ln - lo)
        # (라) enum 같음 검사(칸 대 enum 멤버)
        en = [1 for _wh, br, _k, acc in sn for x in acc
              if x[2] in ("==", "!=") and br in ("check", "revert") and ((x[3] or ("",))[0] == "enum" or (x[4] or ("",))[0] == "enum")
              and (x[0] is not None or x[1] is not None)]
        if en:
            row["ra_enum_eq"] = len(en)
        # (마) 묶인 index 로 원소 칸을 찾을 수 있는 꼴(동적 배열 원소 필드) — 칸 집합이 없어 index 이름이 묶인 칸인지만 본다
        pin = ({k for k, ks in wn.fixed_keys.items() if set(ks) - {"mapping_key"}} | set(wn.array_index_keys) | set(wn.array_index_direct))
        ma = set()
        for _wh, br, _k, acc in sn:
            for x in acc:
                for k in (x[0], x[1]):
                    for m in re.finditer(r"\[([^\[\]]+)\]", k or ""):
                        if m.group(1) in pin:
                            ma.add(k)
        if ma:
            row["ma_pinned_index_keys"] = sorted(ma)[:8]
            row["ma_n"] = len(ma)
        # (바) this.f() 본문에서 새로 잡힌 빈칸 사유·외부 호출
        eo = {(x["code"], x["text"]) for x in wo.env_reads}
        en_ = {(x["code"], x["text"]) for x in wn.env_reads}
        if en_ - eo:
            row["ba_env_new"] = sorted("%s:%s" % c for c in en_ - eo)[:8]
        co = {x["text"] for x in wo.contract_calls} | {x["text"] for x in wo.iface_calls}
        cn = {x["text"] for x in wn.contract_calls} | {x["text"] for x in wn.iface_calls}
        if cn - co:
            row["ba_calls_new"] = sorted(cn - co)[:8]
        if len(wn.value_transfers) != len(wo.value_transfers):
            row["ba_value_transfers"] = [len(wo.value_transfers), len(wn.value_transfers)]
        # (사) 수신자를 새로 푼 외부 호출 지점
        ro = {(x["text"], json.dumps(x["where"], sort_keys=True)): x["recv"] for x in wo.iface_calls}
        sa = [x["text"] for x in wn.iface_calls if x["recv"] and not ro.get((x["text"], json.dumps(x["where"], sort_keys=True)))]
        if sa:
            row["sa_recv_new"] = sorted(set(sa))[:8]
            row["sa_n"] = len(sa)
        row["sa_recv_none"] = sum(1 for x in wn.iface_calls if not x["recv"])
        # (판단 2 규모) `&&`·`||` 검사 중 한쪽이 opaque 라 StrictPlan 이 옮기지 않는 것 — opaque 원자의 까닭으로 나눈다(근사: 칸 집합 없이
        #   진입 이름 전부를 변수로 본다). storage = 원자가 상태변수 경로인데 index 를 진입 이름으로 풀지 못함(path_unresolved — whole_mapping 류
        #   생성기 빈칸 후보, baseline 값 0), other = 외부·갈래 호출·지역 등(tool 빈칸이거나 빈칸 아님)
        fx = {k: v for k, v in MC.CONTEXT.items() if isinstance(v, int)}
        fx.update({"msg.sender": 1, "tx.origin": 1, "this": 2})
        tr = ZA.Tr(wn, lambda k: True, set(fx))
        st_only, other = 0, 0
        for c in wn.checks:
            if c["branch"] not in ("check", "revert", "return"):
                continue                                  # 부드러운 제약이 되는 검사만(plain if·반복 조건 제외)
            whys0 = []
            try:
                with ZA._at(wn, c["snap"]):
                    tree = tr.tree(c["cond"], c["subst"], c["snap"], c["written"], whys0)
            except Exception:                       # noqa: BLE001
                continue
            while isinstance(tree, dict) and tree.get("t") == "not":
                tree = tree.get("a")
            if not (isinstance(tree, dict) and tree.get("t") == "bin" and tree.get("op") in ("&&", "||")):
                continue
            atoms, stack = [], [tree]
            while stack:
                x = stack.pop()
                if isinstance(x, dict) and x.get("t") == "bin" and x.get("op") in ("&&", "||"):
                    stack += [x.get("l"), x.get("r")]
                else:
                    atoms.append(x)
            kinds = []
            for a in atoms:
                ws, st2 = [], [a]
                while st2:
                    y = st2.pop()
                    if isinstance(y, dict):
                        if y.get("t") == "opaque":
                            ws.append(y.get("why"))
                        st2 += [v for v in y.values() if isinstance(v, dict)]
                kinds.append("ok" if not ws else "storage" if set(ws) <= {"path_unresolved"} else "other")
            if "ok" in kinds and len(set(kinds)) > 1:
                if set(kinds) == {"ok", "storage"}:
                    st_only += 1
                else:
                    other += 1
        if st_only:
            row["or_storage_only"] = st_only
        if other:
            row["or_other"] = other
        rows.append(row)
(D / "parts").mkdir(exist_ok=True)
(D / "parts" / ("walk_%03d.json" % IDX)).write_text(json.dumps({"idx": IDX, "rows": rows}, ensure_ascii=False), encoding="utf-8")
print(IDX, len(rows))
