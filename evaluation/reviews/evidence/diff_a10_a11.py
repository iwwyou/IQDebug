# -*- coding: utf-8 -*-
"""두 판의 케이스 비교(엔진 실행 없음). 사용: python diff_a10_a11.py <이전 폴더> <새 폴더>
(2026-12-11, VERIFY_I-2026-12-11-25 §5·§10-4) 요약 비교(state 행·unfilled·iqdebug 키)에 더해 **케이스 JSON 전체 비교**(generator 필드 제외)를
한다 — 겹친 행, 파라미터 원소 값, iqdebug 값, same_cell·baseline 블록의 변화까지 본다."""
import collections, glob, json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load(d):
    out = {}
    for f in glob.glob(os.path.join(d, "**", "*.json"), recursive=True):
        if "_validate" in f or "_export" in f or os.path.basename(f) == "manifest.json":
            continue
        c = json.load(open(f, encoding="utf-8"))
        out[c["case_id"]] = c
    return out


def rows(c):
    st = {}
    for r in c["state"]:
        st[(r["path"], "len" if "length" in r else "val")] = r.get("length", r.get("value"))
    for p in c["params"]:
        for fl in p.get("fields", []) or []:
            st[(p["name"] + ":" + fl["path"], "len")] = fl.get("length")
    return st


A, B = load(sys.argv[1]), load(sys.argv[2])
print("cases a10 %d a11 %d | only a10 %d only a11 %d" % (len(A), len(B), len(set(A) - set(B)), len(set(B) - set(A))))
for k in sorted(set(A) ^ set(B)):
    print("   only", "a10" if k in A else "a11", k)
comp = collections.Counter()
changed = collections.defaultdict(list)
for k in sorted(set(A) & set(B)):
    a, b = A[k], B[k]
    fn = a["contract"] + "." + a["function"]
    ca, cb = a["completeness"], b["completeness"]
    comp[(ca if isinstance(ca, str) else json.dumps(ca), cb if isinstance(cb, str) else json.dumps(cb))] += 1
    ra, rb = rows(a), rows(b)
    da = {x: ra[x] for x in ra if rb.get(x, "\0") != ra[x]}
    db = {x: rb[x] for x in rb if ra.get(x, "\0") != rb[x]}
    ua = sorted((u.get("slot"), u.get("code") or u.get("reason", "")[:30]) for u in a["unfilled"])
    ub = sorted((u.get("slot"), u.get("code") or u.get("reason", "")[:30]) for u in b["unfilled"])
    ia, ib = set(a.get("iqdebug", {}) or {}), set(b.get("iqdebug", {}) or {})
    ex_a, ex_b = (a.get("engine_check") or {}).get("status"), (b.get("engine_check") or {}).get("status")
    if da or db or ua != ub or ia != ib or ca != cb or ex_a != ex_b:
        changed[fn].append((k, ca, cb, da, db, sorted(set(ua) - set(ub)), sorted(set(ub) - set(ua)),
                            sorted(ia - ib), sorted(ib - ia), ex_a, ex_b))
print("completeness 전이:")
for (x, y), n in sorted(comp.items()):
    print("   %s -> %s : %d" % (x, y, n))
print("바뀐 함수 %d, 바뀐 케이스 %d" % (len(changed), sum(len(v) for v in changed.values())))
for fn, lst in changed.items():
    print("\n## " + fn)
    for k, ca, cb, da, db, u_rm, u_add, i_rm, i_add, ea, eb in lst:
        print("  - %s  completeness %s -> %s  engine_check %s -> %s" % (k.split("__")[-1] if "__" in k else k, ca, cb, ea, eb))
        if da: print("      state -a10:", dict(list(da.items())[:8]), "…" if len(da) > 8 else "")
        if db: print("      state +a11:", dict(list(db.items())[:8]), "…" if len(db) > 8 else "")
        if u_rm: print("      unfilled -:", u_rm[:6])
        if u_add: print("      unfilled +:", u_add[:6])
        if i_rm: print("      iq keys -:", i_rm[:8], "…" if len(i_rm) > 8 else "")
        if i_add: print("      iq keys +:", i_add[:8], "…" if len(i_add) > 8 else "")


def _flat(x, pre=""):
    """JSON → {경로: 값}(리스트는 index, 순서 그대로)."""
    out = {}
    if isinstance(x, dict):
        for k, v in x.items():
            out.update(_flat(v, f"{pre}.{k}" if pre else str(k)))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            out.update(_flat(v, f"{pre}[{i}]"))
    else:
        out[pre] = x
    return out


deep = collections.OrderedDict()
for k in sorted(set(A) & set(B)):
    a = {x: y for x, y in A[k].items() if x != "generator"}
    b = {x: y for x, y in B[k].items() if x != "generator"}
    if a != b:
        fa, fb = _flat(a), _flat(b)
        keys = sorted({p.split(".")[0].split("[")[0] for p in set(fa) ^ set(fb)} |
                      {p.split(".")[0].split("[")[0] for p in set(fa) & set(fb) if fa[p] != fb[p]})
        deep[k] = keys
print()
print("[JSON 전체 비교(generator 제외)] 바뀐 케이스 %d" % len(deep))
for k, keys in deep.items():
    print("  - %s : %s" % (k, ", ".join(keys)))
