"""(LOG_impl I-134) before·after full 결과를 노드 uid 정규화 뒤 비교한다.
노드 uid 는 세션마다 새로 만들어져(무작위) 프로세스가 다르면 같은 분석도 uid 가 다르다 — c3_replay 의 sha256 은 그대로는 비교할 수 없다.
정규화: 노드 목록(cfg.nodes·callees[*].nodes)의 순서대로 uid → N0, N1 … 로 바꾼 뒤(문자열 안의 uid 포함), 키 정렬 JSON 의 sha256.
사용: c3_canon_cmp.py <before 출력> <after 출력>"""
import collections, gzip, hashlib, json, pathlib, re, sys
UID = re.compile(r"\b[0-9a-f]{12}\b")


HEAP = re.compile(r"(@heap[^@\"]*@)([0-9a-f]{8,16})\b")


def canon(d):
    """1) 노드 목록 순서대로 노드 id 안의 12 자리 hex(uid) → N<i>. 2) 남은 12 자리 hex 와 heap 객체 꼬리(@heap…@<id()>)는
    정규화한 텍스트에서 처음 나오는 순서대로 H<i>·O<i>. 3) 키 정렬로 다시 직렬화. 2) 를 한 번 더 해 순서를 안정시킨다."""
    # 대상 CFG 의 노드 순서에서 시작해, 노드의 callees 참조(목록 순서)를 따라 callee CFG 를 너비 우선으로 방문한다.
    #   callee dict 의 키에는 uid 가 들어 있어 키 정렬 순서는 실행마다 다르므로 쓰지 않는다.
    order, seen, queue = [], set(), [(d.get("cfg") or {})]
    calls = d.get("callees") or {}
    while queue:
        g = queue.pop(0)
        for n in g.get("nodes") or []:
            order += UID.findall(n["id"])
            for r in n.get("callees") or []:
                k = r.get("key")
                if k in calls and k not in seen:
                    seen.add(k)
                    queue.append(calls[k])
    for k in calls:                      # 참조로 닿지 않은 callee(있으면) — 남은 것은 아래 2) 단계가 처리한다
        if k not in seen:
            order += []
    m = {u: "N%d" % i for i, u in enumerate(dict.fromkeys(order))}
    t = json.dumps(d, ensure_ascii=False, sort_keys=True)
    t = UID.sub(lambda x: m.get(x.group(0), x.group(0)), t)
    t = json.dumps(json.loads(t), ensure_ascii=False, sort_keys=True)
    unk = 0
    for _ in range(2):
        rest = list(dict.fromkeys(UID.findall(t)))
        heap = list(dict.fromkeys(h for _, h in HEAP.findall(t)))
        unk = len(rest) + len(heap)
        mr = {u: "H%d" % i for i, u in enumerate(rest)}
        mh = {u: "O%d" % i for i, u in enumerate(heap)}
        t = UID.sub(lambda x: mr.get(x.group(0), x.group(0)), t)
        t = HEAP.sub(lambda x: x.group(1) + mh.get(x.group(2), x.group(2)), t)
        t = json.dumps(json.loads(t), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(t.encode("utf-8")).hexdigest(), unk, t


ERASE = re.compile(r"(?:(?<=\\u001e)|(?<![0-9A-Za-z]))(?:[0-9a-f]{9,16}|[HNO][0-9]+)(?![0-9A-Za-z])")  # JSON 안의 \x1e 는 \\u001e 로 적힌다


def erased(text):
    """정규화 텍스트에서 식별자 꼴(9–16 자리 hex, H·N·O 번호)을 모두 '#' 로 지우고, 객체를 (키, 값) 쌍의 정렬된 목록으로 바꾼다.
    지운 뒤 같은 이름이 된 키가 하나로 합쳐지지 않도록 쌍을 모두 남긴다(object_pairs_hook)."""
    def hook(pairs):
        return sorted(([k, v] for k, v in pairs), key=lambda kv: (kv[0], json.dumps(kv[1], ensure_ascii=False, sort_keys=True)))
    def norm(x):
        if isinstance(x, list):
            items = [norm(v) for v in x]
            return items
        return x
    obj = json.loads(ERASE.sub("#", text), object_pairs_hook=hook)
    return hashlib.sha256(json.dumps(norm(obj), ensure_ascii=False).encode("utf-8")).hexdigest()


def rows(p):
    return {r["case_id"]: r for r in (json.loads(l) for l in open(pathlib.Path(p) / "rows.jsonl", encoding="utf-8")) if "case_id" in r}


A, B = sys.argv[1], sys.argv[2]
ra, rb = rows(A), rows(B)
c = collections.Counter()
diff, unk_cases = [], 0
for k in sorted(set(ra) & set(rb)):
    if ra[k].get("status") != "ok" or rb[k].get("status") != "ok":
        continue
    n = hashlib.sha1(k.encode("utf-8")).hexdigest()[:16]
    da = json.loads(gzip.open(pathlib.Path(A) / "full" / (n + ".json.gz"), "rt", encoding="utf-8").read())
    db = json.loads(gzip.open(pathlib.Path(B) / "full" / (n + ".json.gz"), "rt", encoding="utf-8").read())
    ha, ua, xa = canon(da)
    hb, ub, xb = canon(db)
    unk_cases += bool(ua or ub)
    c["same" if ha == hb else "diff"] += 1
    ea, eb = erased(xa), erased(xb)
    c["erased_same" if ea == eb else "erased_diff"] += 1
    if ea != eb:
        diff.append(k)
print(json.dumps({"ok_compared": c["same"] + c["diff"], "canon": dict(c), "cases_with_residual_ids": unk_cases, "diff_cases": diff[:40]},
                 ensure_ascii=False, indent=1))
