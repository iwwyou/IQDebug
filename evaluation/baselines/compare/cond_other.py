# -*- coding: utf-8 -*-
"""까닭 "조건이 다른 변수를 읽음" — 문장마다의 표의 판 b(STATEMENT_VALUES_DESIGN.md·CALLEE_VALUES_DESIGN.md 의 까닭 칸만 바꾼다). 엔진 없음.
판 a(stmt_metrics.table)는 조건이 읽는 이름과 넓어진 값의 뿌리 이름이 같을 때만 "조건으로 좁히지 못함" 의 자리를 남긴다. 그래서
조건이 그 값과 관련된 다른 변수를 읽으면, 값이 넓어졌는데도 자리도 까닭도 남지 않았다(검증 세션의 소스 확인, B-264 회신).
판 b 는 판 a 의 자리를 그대로 두고, 아래 자리를 더한다:
  지점의 앞 지점이 하나이고 그 사이에 반복문이 없으며, 지점이 조건을 지난 첫 문장이고(gov), 앞 지점에서 1 배였던 값이 1 배가 아니며, 판 a 가 그 (지점, 값)에 자리를 남기지 않음.
까닭은 "조건이 다른 변수를 읽음: " 뒤에, 조건의 식(소스의 AST)을 보고 차례대로:
  부른 함수의 결과   조건 안에 함수 호출(형 변환·struct 만들기는 빼고)이 있음. 함수가 읽은 칸은 조건의 결과로 좁힐 수 없다.
  같은 칸의 다른 이름  조건이 읽는 변수나 넓어진 값의 뿌리가 storage 참조인 지역변수·파라미터(별칭).
  복사·계산된 값     그 밖(상태를 지역에 복사한 값, 다른 변수로 계산한 값, 부른 함수가 낸 다른 값 등).
  조건을 찾지 못함   그 지점을 지배하는 조건의 식을 AST 에서 찾지 못함(있으면 안 된다. 수를 따로 낸다).
1 배의 비율·틀린 답·다른 수는 판 a 와 같아야 하고, 판 b 의 도구가 그것을 확인하는 줄을 찍는다."""
import collections, copy, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import stmt_compare as M, stmt_metrics as X      # noqa: E402
V, C = M.V, collections.Counter
CALLS = "부른 함수의 결과"; ALIAS = "같은 칸의 다른 이름"; COPY = "복사·계산된 값"; NONE = "조건을 찾지 못함"
TAG = "조건이 다른 변수를 읽음: "


def conds(stmts, out):
    """조건을 지난 첫 문장의 id → 그 조건의 식들(stmt_compare.governed 와 같은 자리, 이름 대신 식)."""
    first = lambda b: (next(iter(b["statements"]), None) if b["nodeType"] in ("Block", "UncheckedBlock") else b) if b else None
    for i, s in enumerate(stmts):
        f = ((s.get("expression") or {}).get("expression") or {}).get("name") if s["nodeType"] == "ExpressionStatement" else None
        if f in ("require", "assert") and i + 1 < len(stmts): out.setdefault(stmts[i + 1]["id"], []).append(s["expression"]["arguments"][0])
        if s["nodeType"] == "IfStatement":
            for b in (s["trueBody"], s.get("falseBody")):
                if (q := first(b)): out.setdefault(q["id"], []).append(s["condition"])
                if b: conds(b["statements"] if b["nodeType"] in ("Block", "UncheckedBlock") else [b], out)
        elif s["nodeType"] in ("Block", "UncheckedBlock"): conds(s["statements"], out)
    return out


class Fn:
    """한 함수(또는 modifier)의 AST: 지점의 자리 → 문장, 문장 → 조건, 이름 → 선언."""
    def __init__(self, fd, by):
        self.by = by; self.cond = conds((fd.get("body") or {}).get("statements") or [], {}); self.at = {}
        for n in M.walk(fd.get("body") or {}):                      # 조건을 지난 첫 문장만(Return 처럼 이름이 Statement 로 끝나지 않는 문장도 있다)
            if "src" in n and n.get("id") in self.cond: self.at.setdefault(":".join(n["src"].split(":")[:2]), n)
        self.decl = {d["name"]: d for d in M.walk(fd) if d.get("nodeType") == "VariableDeclaration" and not d.get("stateVariable")}

    def kind(self, at, q):
        st = self.at.get(":".join(at.rsplit(":", 2)[1:]))
        E = self.cond.get(st["id"]) if st else None
        if not E: return NONE
        alias = lambda d: (d or {}).get("storageLocation") == "storage" and not d.get("stateVariable")
        for e in E:
            if any(n["nodeType"] == "FunctionCall" and n.get("kind") == "functionCall" for n in M.walk(e)): return CALLS
        for e in E:
            if any(n["nodeType"] == "Identifier" and alias(self.by.get(n.get("referencedDeclaration"))) for n in M.walk(e)): return ALIAS
        if alias(self.decl.get(X.root(q))): return ALIAS
        return COPY


def rises(r, w):
    """[앞, 자리, 값]: 판 b 가 더할 수 있는 자리의 꼴(판 a 와 겹치는지는 부르는 쪽이 본다)."""
    Q = {p["at"]: p for p in r["points"] if w in p["w"] and not p["w"][w]["dead"]}; out = []
    for p in Q.values():
        pv = [Q[a] for a in p["prev"] if a in Q]
        if len(pv) != 1 or p["gap"] or not p["gov"]: continue
        for q, j in p["w"][w]["in"].items():
            b = pv[0]["w"][w]["in"].get(q)
            if X.loose(j) and b is not None and X.tight(b): out.append((p["before"], p["at"], q))
    return out


def redo(out, hits, R, w, fn_of):
    """판 a 의 표 한 폭(out)과 자리(hits) → 판 b 의 (표, 자리, 더한 자리의 까닭별 수). 까닭의 두 칸만 다시 낸다."""
    have = {(h[0], h[3], h[4]) for h in hits}; extra = []
    for r in R:
        F = None
        for before, at, q in rises(r, w):
            if (r["case_id"], at, q) in have: continue
            F = F or fn_of(r); extra.append([r["case_id"], before, TAG + (F.kind(at, q) if F else NONE), at, q])
    allh = hits + extra; by = collections.defaultdict(list)
    for h in allh: by[h[0]].append(h[1:])
    first = {}
    for c, got in by.items():
        own = sorted(x for x in got if x[1] != "물려받음")
        first[c] = own[0][1] if own else "물려받음만(견주지 못한 자리에서 넓어짐)"
    new = copy.deepcopy(out)
    new["넓어진 자리의 까닭(모든 자리)"] = dict(C(h[2] for h in allh).most_common()); new["함수마다 처음 넓어진 자리의 까닭"] = dict(C(first.values()).most_common())
    return new, allh, C(h[2] for h in extra)


def same_but_causes(a, b):
    """판 a 와 판 b 의 표가 까닭의 두 칸 말고 같은가 → 다른 칸의 목록."""
    skip = ("넓어진 자리의 까닭(모든 자리)", "함수마다 처음 넓어진 자리의 까닭")
    def flat(x, p=""):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in skip: yield from flat(v, p + "/" + str(k))
        else: yield p, x
    A, B = dict(flat(a)), dict(flat(b)); return sorted(k for k in A.keys() | B.keys() if A.get(k) != B.get(k))


def host_fn(each):
    """대상 함수의 id → Fn."""
    memo = {}
    def get(r):
        if r["case_id"] not in memo:
            case = each[r["case_id"]]; fd, _ = V.function_of(case); by = {n["id"]: n for q in V.unit(case["target"])[0].out["sources"].values() for n in M.walk(q["ast"]) if "id" in n}
            memo[r["case_id"]] = Fn(fd, by)
        return memo[r["case_id"]]
    return get
