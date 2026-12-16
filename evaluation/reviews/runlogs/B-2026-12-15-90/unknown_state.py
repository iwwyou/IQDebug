"""B-2026-12-15-90 SolDB 는 그 실행에서 아직 읽거나 쓰지 않은 슬롯을 <unknown> 으로 보인다(EXPERIMENT_PLAN 483행). 정해진 첫 관찰 지점(문장 직전)에서
볼 변수인 상태변수의 값이 안 보일 함수 수를 기준 실행 기록으로 어림한다. usage(저장소 뿌리): python <이 파일> tv11 tv12 tv13 . 엔진·anvil·forge 없음.
- 안 보임 = 지점 문장 안에서 처음 읽히는 슬롯이 있다(그 전에 SLOAD·SSTORE 없음). SSTORE 는 기록에 문장이 없으므로 sload.written_before 로만 본다.
- 문장이 쓰기만 하고 읽지 않는 상태변수(m[k] = v)는 sloads 에 안 나온다 — "상태변수가 있으나 지점 문장에서 읽지 않음" 으로 따로 센다(대부분 안 보이거나 mapping)."""
import collections, json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parents[3] / "baselines"
sys.path.insert(0, str(ROOT / "timing"))
import time_points as T
V, X = T.V, T.X
P = {}
for l in open(pathlib.Path(__file__).resolve().parents[1] / "B-2026-12-15-88" / "points.jsonl", encoding="utf-8"):
    x = json.loads(l); P[(x["run"], x["case_id"])] = x
C, K = collections.Counter(), collections.Counter()
for run in sys.argv[1:]:
    for l in open(ROOT / "harness" / "results" / "exec" / f"{run}.jsonl", encoding="utf-8"):
        r = json.loads(l); p = P.get((run, r["case_id"]))
        if not p:
            continue
        idx = X.AstIndex({"asts": T.asts(r["build_key"])})
        f, s, n = p["stmt"].rsplit(":", 2)
        st = next(n_ for a, t in idx.b["asts"].items() if a in ("src/" + f, f) for n_, _, _ in T.walk(t) if n_.get("src", "").startswith(f"{s}:{n}:") and n_.get("nodeType") in X.STMT_TYPES)
        part = st.get("condition") if st["nodeType"] == "IfStatement" else st.get("externalCall") if st["nodeType"] == "TryStatement" else st
        sv = {d["id"]: d for n_, _, _ in T.walk(part) if n_.get("nodeType") == "Identifier" for d in [idx.by_id.get(n_.get("referencedDeclaration")) or {}]
              if d.get("nodeType") == "VariableDeclaration" and d.get("stateVariable") and d.get("mutability") == "mutable"}
        C["지점"] += 1
        if not sv:
            C["상태변수 없음"] += 1; continue
        C["상태변수 있음"] += 1
        before, here, first = set(), [], False
        for q in r["sloads"]:
            k = (q["address"], q["slot"])
            if (q["stmt"] or {}).get("id") == p["stmt"]:
                here.append(q); first |= k not in before and not q["written_before"]
            before.add(k)
        kind = "지점 문장에서 처음 읽음(직전에는 안 보임)" if first else "지점 문장에서 읽지만 앞에서 이미 읽거나 씀(보임)" if here else "지점 문장에서 읽지 않음(호출 인자·쓰기만·callee 가 읽음)"
        C[kind] += 1; K[(kind, p["kind"])] += 1
print(json.dumps({"수": dict(C), "문장 종류별": {f"{a} / {b}": v for (a, b), v in K.most_common()}}, ensure_ascii=False, indent=1))
