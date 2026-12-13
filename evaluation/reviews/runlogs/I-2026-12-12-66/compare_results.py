"""ve.merge evaluate 결과(CfgWithStates JSON) 수정 전후 비교 (I-66).
사용: compare_results.py <before.json> <after.json>
타깃 CFG 와 callee CFG(키에서 호출 순번 해시를 떼고 `#순번#함수` 와 노드 순서로 맞춘다)의 노드별 state 를 변수 단위로 비교한다.
heap 내부 이름(@heap…)은 사람 읽기 어려워 따로 센다."""
import collections, json, sys


def load(p):
    """callee CFG 이름 = 호출 경로(부른 노드의 줄·이름, 그 노드 안 순번) — 실행마다 바뀌는 키 해시 대신."""
    d = json.load(open(p, encoding="utf-8"))
    cfgs = {"<target>": d["cfg"]}

    def walk(g, prefix):
        for n in sorted(g["nodes"], key=lambda n: (n.get("src_line") or -1, n.get("name") or "")):
            for i, c in enumerate(n.get("callees") or []):
                sub = d["callees"].get(c["key"])
                if sub is None:
                    continue
                label = "%s>%s:%s#%d" % (prefix, n.get("src_line"), c["label"], i)
                if label not in cfgs:
                    cfgs[label] = sub
                    walk(sub, label)
    walk(d["cfg"], "")
    return d, cfgs


def nodes(g):
    return {(n.get("name"), n.get("src_line")): n for n in g["nodes"]}


b, cb = load(sys.argv[1])
a, ca = load(sys.argv[2])
print("callee CFG(호출 경로):", sorted(cb) == sorted(ca), len(cb), len(ca), "callees 원본", len(b["callees"]), len(a["callees"]))
diff = collections.defaultdict(list)
heap_diff = collections.Counter()
for cname in sorted(set(cb) | set(ca)):
    nb, na = nodes(cb.get(cname, {"nodes": []})), nodes(ca.get(cname, {"nodes": []}))
    for key in sorted(set(nb) | set(na), key=str):
        sb = (nb.get(key) or {}).get("state") or {}
        sa = (na.get(key) or {}).get("state") or {}
        for v in sorted(set(sb) | set(sa)):
            if sb.get(v) != sa.get(v):
                if v.startswith("@heap"):
                    heap_diff[cname] += 1
                    continue
                diff[(cname, v)].append((key, sb.get(v), sa.get(v)))
print("top_vars", b.get("top_vars") == a.get("top_vars"), "diagnostics", b.get("diagnostics") == a.get("diagnostics"))
print("바뀐 (CFG, 변수) 수:", len(diff), " heap 내부 칸 차이:", dict(heap_diff))
exit_b = next(n for n in b["cfg"]["nodes"] if n["id"] == b["cfg"]["exit"])["state"]
exit_a = next(n for n in a["cfg"]["nodes"] if n["id"] == a["cfg"]["exit"])["state"]
print("\n== 타깃 출구 상태 차이")
for v in sorted(set(exit_b) | set(exit_a)):
    if exit_b.get(v) != exit_a.get(v) and not v.startswith("@heap"):
        print("  %s: %s → %s" % (v, exit_b.get(v), exit_a.get(v)))
print("\n== CFG 별 바뀐 변수(처음 노드의 값)")
for (cname, v), xs in sorted(diff.items()):
    k, vb, va = xs[0]
    print("  [%s] %s  %d 노드  예: %s: %s → %s" % (cname, v, len(xs), k[0], vb, va))
