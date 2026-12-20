# -*- coding: utf-8 -*-
"""부른 함수의 활성(실제)과 엔진의 부른 길을 맞춘다. 정의 baselines/CALLEE_VALUES_DESIGN.md 1 절. **값은 쓰지 않는다**(수와 소스만).
pairs(case, head, rows, result) → ({활성 줄의 지문: {활성 번호: 엔진의 열쇠}}, [(까닭, 자세한 것) …])
한 길(acts 의 꼴)마다 한 번 정한다. usage(저장소 뿌리): callee_pair.py survey   수만 낸다"""
import collections, gzip, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import stmt_compare as M      # noqa: E402
V, S, C = M.V, M.S, collections.Counter


def called(e):
    """부름의 이름."""
    e = e["expression"]; e = e.get("expression", e) if e["nodeType"] == "FunctionCallOptions" else e; return e.get("memberName") or e.get("name")


def calls(n, skip=False):
    """문장 자신의 식 안의 함수 부름 → [(마디, 건너뛸 수 있는 자리인가)]: 삼항의 두 쪽, && 와 || 의 오른쪽."""
    out = []
    if isinstance(n, list): return [x for v in n for x in calls(v, skip)]
    if not isinstance(n, dict): return out
    t = n.get("nodeType")
    if t == "FunctionCall" and n.get("kind") == "functionCall": out.append((n, skip))
    for k, v in n.items():
        if k == "typeDescriptions" or not isinstance(v, (dict, list)): continue
        out += calls(v, skip or t == "Conditional" and k in ("trueExpression", "falseExpression") or t == "BinaryOperation" and n["operator"] in ("&&", "||") and k == "rightExpression")
    return out


class Unit:
    """한 타깃의 소스: 자리 → 마디, 함수, 줄."""
    def __init__(self, target):
        self.u = V.unit(target); self.node, self.defs, self.text = {}, {}, {}; self.ids = {}
        for src in self.u[0].out["sources"].values():
            for x in M.walk(src["ast"]):
                if "src" not in x: continue
                w = self.u[1].where(x); a = w["src"]; self.ids[x.get("id")] = x
                if x["nodeType"] in ("FunctionDefinition", "ModifierDefinition"): self.defs[a] = x
                if x["nodeType"].endswith("Statement") or x["nodeType"] == "Return": self.node[a] = x

    def lines(self, a):
        rel, s, l = a.rsplit(":", 2)
        if rel not in self.text: self.text[rel] = self.u[1].texts.get(rel)
        t = self.text[rel]; return (t[:int(s)].count(b"\n") + 1, t[:int(s) + int(l)].count(b"\n") + 1) if t is not None else None


_U = {}


def unit(target):
    if target not in _U: _U.clear(); _U[target] = Unit(target)
    return _U[target]


def holder(u, a):
    """지점을 담은 함수나 modifier 의 (자리, 마디)."""
    rel, s, l = a.rsplit(":", 2); s = int(s); best = None
    for k, d in u.defs.items():
        r, p, q = k.rsplit(":", 2)
        if r == rel and int(p) <= s < int(p) + int(q) and (best is None or int(q) < best[0]): best = (int(q), k, d)
    return best and best[1:]


def same(u, cfg, a, key, r, info):
    """엔진의 부른 CFG 가 실제로 불린 그 함수인가: 줄이 본문의 범위 안이고 파라미터의 이름이 모두 있다. a = 그 함수의 지점 하나."""
    if a is None: return r + ", 함수의 점검 못 함(견줄 지점 없음)", key
    fa, d = holder(u, a); fl = u.lines(fa); names = {p["name"] for p in d["parameters"]["parameters"] if p["name"]}; bad = [q["display_line"] for q in cfg["nodes"] if q.get("origin") is None and not q["name"].endswith("::ARGS") and q["display_line"] > 0 and not fl[0] <= q["display_line"] <= fl[1]]
    ent = next(q for q in cfg["nodes"] if q["id"] == cfg["entry"]); have = {z[0] for q in (ent["state"] or {}) if (z := M.re.match(r"[\w$]+", q))}
    if bad or not names <= have: info += [bad[:4], sorted(names - have), fl]; return "함수가 다름(줄이나 파라미터)", None
    return r, key


def pairs(case, head, rows, res):
    V.function_of(case); u = unit(case["target"]); at = {int(k.split("#")[0]): v for k, v in head["tab"].items()}; cal = res["callees"]; shapes = {}; out, why = {}, []; body = {}      # body: 실제 함수 번호 → 그 함수의 지점들
    for x in rows:
        if "na" not in x: shapes.setdefault(json.dumps([x["acts"], x["exit"]["kind"] == "normal"]), x)
    for v in head["tab"].values(): body.setdefault(v["fn"], v["at"])
    real = collections.defaultdict(set)                # (부른 길, 문장, 함수) → 한 조합에서 불린 수들
    def run(final):
        for sig, x in shapes.items():
            top = next((i for i, q in enumerate(x["acts"]) if q[0] == head["fd"]), None)
            if top is None: continue
            path, k = {top: ""}, C(); went = set()
            for i, (f, up, st) in enumerate(x["acts"]):
                if i <= top: continue
                nm = head["names"].get(str(f)); info = [head["case_id"], nm, at.get(st, {}).get("at")]; key = None
                if up not in path: r = "부른 쪽이 짝지어지지 않음"
                elif st is None or st in at and (s := u.node.get(at[st]["at"])) is not None and nm not in {called(c) for c, _ in calls(M.own(s))}:
                    # 부른 문장의 소스에 그 이름의 부름이 없다: 기록이 앞 문장에 머문 채 함수에 들어와 modifier 의 인자를 계산하는 중이다. 엔진은 "이름::ARGS" 노드에 적는다
                    cfg = res["cfg"] if path[up] == "" else cal[path[up]]; keys = list(dict.fromkeys(e["key"] for q in cfg["nodes"] if q["name"].endswith("::ARGS") for e in q.get("callees") or [] if e["name"] == nm and e["enterable"])); r = "modifier 의 인자에서 " + ("부름이 엔진에 없음" if not keys else "부른 길이 여럿" if len(keys) > 1 else "짝지음")
                    if len(keys) == 1 and keys[0] in cal: r, key = same(u, cal[keys[0]], body.get(f), keys[0], r, info)
                    if key: path[i] = key
                elif st not in at: r = "부른 문장이 반복문이나 어셈블리에 있음"
                else:
                    a = at[st]["at"]; ln = u.lines(a); h = holder(u, a); mod = h and h[1]["nodeType"] == "ModifierDefinition"; cfg = res["cfg"] if path[up] == "" else cal[path[up]]
                    hit = [(q, e) for q in cfg["nodes"] if ln and q["display_line"] >= ln[0] and q["display_line"] <= ln[1] and not q["name"].endswith("_peel") for e in q.get("callees") or [] if e["name"] == nm]; first = [(q, e) for q, e in hit if q["display_line"] == ln[0]]; hit = first or hit
                    keys = list(dict.fromkeys(e["key"] for _, e in hit if e["enterable"])); j = k[up, st, f]; k[up, st, f] += 1; s = u.node.get(a); cs = [c for c in calls(M.own(s)) if called(c[0]) == nm] if s else []; tag = "modifier 의 문장에서 " if mod else ""
                    if not final: real[path[up], st, f].add((i, sig))
                    if s is None: r = "문장을 소스에서 찾지 못함"
                    elif not hit: r = tag + "엔진에 그 줄의 부름이 없음"; info.append([(e["name"], e["enterable"], e["reason"]) for q in cfg["nodes"] if ln and ln[0] <= q["display_line"] <= ln[1] for e in q.get("callees") or []])
                    elif not keys: r = tag + "엔진이 들어가지 않은 부름"; info.append([e["reason"] for _, e in hit])
                    elif mod and len(keys) > 1: r = "modifier 의 문장에서 부른 길이 여럿"
                    elif any(z for _, z in cs) and final and COUNT.get((path[up], st, f)) != {len(keys)}: r = "건너뛸 수 있는 자리의 부름(수가 조합마다 다르거나 엔진과 다름)"
                    elif j >= len(keys): r = tag + "엔진보다 여러 번 불림"
                    elif keys[j] not in cal: r = tag + "엔진의 기록이 없음"
                    else:
                        r = tag + ("짝지음" if len(keys) == 1 else "짝지음(차례로)") + (", 건너뛸 수 있는 자리" if any(z for _, z in cs) else ""); r, key = same(u, cal[keys[j]], body.get(f), keys[j], r, info)
                        if key: path[i] = key
                if final: why.append((r, info))
            if final: out[sig] = {i: q for i, q in path.items() if i != top}
    COUNT.clear(); run(False)
    for q, s in real.items(): COUNT[q] = {sum(1 for _, g in s if g == sig) for sig in {g for _, g in s}}
    run(True); return out, why


COUNT = {}


def each():
    R = M.R; fix = {l.strip() for l in open(S / "stmt_src/fix.txt", encoding="utf-8")}
    for t in json.loads(R.TARGETS.read_text(encoding="utf-8")):
        fp = S / "range_exec" / ("stmt_fix" if t["case_id"] in fix else "stmt_main") / (hashlib.sha1(t["case_id"].encode()).hexdigest()[:16] + ".jsonl.gz")
        with gzip.open(fp, "rt", encoding="utf-8") as z: h, _, *rows = map(json.loads, z)
        yield t, json.loads((M.B / t["file"]).read_bytes()), h, rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); R = M.R; F = R.engine_records(sorted((S / "range_iq").glob("c[0-9][0-9]")), 2)[1]; n, fn, ex = C(), collections.defaultdict(set), collections.defaultdict(list)
    for t, case, h, rows in each():
        for r, info in pairs(case, h, rows, R.load(F, t["case_id"])[0]["result"])[1]: n[r] += 1; fn[r].add(t["case_id"]); ex[r].append(info)
    print("활성(길마다 한 번)", sum(n.values()))
    for k, v in n.most_common(): print(v, len(fn[k]), k)
    for k in n:
        if not k.startswith(("짝지음", "modifier 의 문장에서 짝지음")) or "못 함" in k or "건너뛸" in k:
            for i in {json.dumps(q, ensure_ascii=False): q for q in ex[k]}.values(): print("  ", k, "|", json.dumps(i, ensure_ascii=False)[:420])
