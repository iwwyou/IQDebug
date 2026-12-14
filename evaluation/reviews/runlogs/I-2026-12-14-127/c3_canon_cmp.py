"""(LOG_impl I-134, I-135 고침) before·after full 결과를 실행마다 바뀌는 식별자만 정규화한 뒤 비교한다.
식별자 꼴(문맥으로만 찾는다 — 숫자 값은 건드리지 않는다, VERIFY_I-2026-12-14-134 보정 1):
  (u) 노드 uid: 노드 목록의 id 에 든 12 자리 hex. 대상 노드 순서에서 시작해 callee 참조를 너비 우선으로 따라 N<i>.
      그 문자열과 정확히 같은 토큰만 바꾼다. modifier 노드 id "<이름>#<n>:<uid>" 의 uid 도 같은 방식이다.
  (m) 노드 목록에 없는 modifier 자리 uid: "#<n>:<12 hex>" 꼴.
  (r) 키 변수 꼬리: <RS(0x1e)><id()>, JSON 에서는 "\\u001e<hex>".
  (h) heap 객체 꼬리: "@heap…@<id()>". (s) "symbolic_new_<id()>". (k) callee 키의 호출 자리 uid "<uid>#<n>#" (노드 목록에 없는 자리).
엄격: (m)(r)(h)(s)(k) 를 텍스트에 처음 나오는 순서대로 번호를 매긴다(두 번 돌려 안정화). 지움: (u)(m)(r)(h)(s)(k) 자리를 "#" 로 지우고,
객체를 (키, 값) 쌍의 정렬된 목록으로 바꿔 이름이 같아진 키가 합쳐지지 않게 한다.
--selftest: 음성 대조 — 숫자 값 하나를 바꾸면 엄격·지움 모두 "다름" 이어야 한다.
사용: c3_canon_cmp.py <before 출력> <after 출력> [--selftest]"""
import collections, gzip, hashlib, json, pathlib, re, sys
UID = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{12}(?![0-9A-Za-z])")
CTX = [re.compile(r"(#\d+:)([0-9a-f]{12})(?![0-9A-Za-z])"),          # (m)
       re.compile(r"(\\u001e)([0-9a-f]{8,16})(?![0-9A-Za-z])"),        # (r)
       re.compile(r"(@heap[^@\"]*@)([0-9a-f]{8,16})(?![0-9A-Za-z])"),  # (h)
       re.compile(r"(symbolic_new_)([0-9a-f]{8,16})(?![0-9A-Za-z])"),  # (s)
       re.compile(r"((?<![0-9A-Za-z]))([0-9a-f]{12})(?=#\d+#)")]       # (k) callee 키의 호출 자리 uid "<uid>#<n>#이름"
PFX = "MRHSK"


def _node_uids(d):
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
    for k in calls:          # 참조로 닿지 않은 callee — 키 이름 순은 uid 에 달려 있으므로 노드 수·이름으로만 순서를 준다
        if k not in seen:
            for n in calls[k].get("nodes") or []:
                order += UID.findall(n["id"])
    return list(dict.fromkeys(order))


def _sub_uids(t, m):
    return UID.sub(lambda x: m.get(x.group(0), x.group(0)), t)


def canon(d):
    m = {u: "N%d" % i for i, u in enumerate(_node_uids(d))}
    t = json.dumps(d, ensure_ascii=False, sort_keys=True)
    t = _sub_uids(t, m)                         # 노드 uid 와 정확히 같은 토큰만
    t = json.dumps(json.loads(t), ensure_ascii=False, sort_keys=True)
    for _ in range(2):
        for p, rx in zip(PFX, CTX):
            ids = list(dict.fromkeys(g for _, g in rx.findall(t)))
            mp = {u: "%s%d" % (p, i) for i, u in enumerate(ids)}
            t = rx.sub(lambda x: x.group(1) + mp.get(x.group(2), x.group(2)), t)
        t = json.dumps(json.loads(t), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(t.encode("utf-8")).hexdigest(), t


ERASE_NODE = re.compile(r"(?<![0-9A-Za-z])N\d+(?![0-9A-Za-z])")


def erased(text):
    """canon 이 붙인 번호(N·M·R·H·S)만 '#' 로 지운다. N 은 노드 uid 자리(정확한 토큰), 나머지는 문맥 꼴 안의 번호뿐이다."""
    t = ERASE_NODE.sub("#", text)
    for p, rx in zip(PFX, CTX):
        t = re.sub(rx.pattern.replace("[0-9a-f]{12}", p + r"\d+").replace("[0-9a-f]{8,16}", p + r"\d+"),
                   lambda x: x.group(1) + "#", t)

    def hook(pairs):
        return sorted(([k, v] for k, v in pairs), key=lambda kv: (kv[0], json.dumps(kv[1], ensure_ascii=False, sort_keys=True)))
    obj = json.loads(t, object_pairs_hook=hook)
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False).encode("utf-8")).hexdigest()


def rows(p):
    return {r["case_id"]: r for r in (json.loads(l) for l in open(pathlib.Path(p) / "rows.jsonl", encoding="utf-8")) if "case_id" in r}


def full(p, k):
    n = hashlib.sha1(k.encode("utf-8")).hexdigest()[:16]
    return json.loads(gzip.open(pathlib.Path(p) / "full" / (n + ".json.gz"), "rt", encoding="utf-8").read())


def compare(da, db):
    ha, xa = canon(da)
    hb, xb = canon(db)
    return ha == hb, erased(xa) == erased(xb)


if __name__ == "__main__":
    A, B = sys.argv[1], sys.argv[2]
    ra, rb = rows(A), rows(B)
    if "--selftest" in sys.argv:
        # 음성 대조: before 에서 9 자리 이상 10 진수 값이 든 상태 값 하나를 +1 한 사본은 엄격·지움 모두 달라야 한다.
        import copy
        res = collections.Counter()
        num = re.compile(r"(?<![0-9])([0-9]{9,16})(?![0-9])")
        for k in sorted(ra):
            if ra[k].get("status") != "ok":
                continue
            da = full(A, k)
            done = False
            for n in (da.get("cfg") or {}).get("nodes") or []:
                for sk, sv in (n.get("state") or {}).items():
                    # 식별자 꼴 안의 숫자(symbolic_new_<id()> 등)는 바꿔도 같다고 나와야 맞으므로 음성 대조에서 뺀다
                    if isinstance(sv, str) and num.search(sv) and not any(x in sv for x in ("symbolic_new_", "@heap", "\x1e")):
                        db = copy.deepcopy(da)
                        dn = next(x for x in db["cfg"]["nodes"] if x["id"] == n["id"])
                        dn["state"][sk] = num.sub(lambda x: str(int(x.group(1)) + 1), sv, count=1)
                        s, e = compare(da, db)
                        res["mut_strict_%s" % ("same" if s else "diff")] += 1
                        res["mut_erased_%s" % ("same" if e else "diff")] += 1
                        if s or e:
                            print("selftest miss", k, n["id"], sk, sv[:80])
                        s2, e2 = compare(da, copy.deepcopy(da))
                        res["self_strict_%s" % ("same" if s2 else "diff")] += 1
                        res["self_erased_%s" % ("same" if e2 else "diff")] += 1
                        done = True
                        break
                if done:
                    break
        print(json.dumps({"selftest": dict(res)}, ensure_ascii=False))
    c = collections.Counter()
    diff = []
    for k in sorted(set(ra) & set(rb)):
        if ra[k].get("status") != "ok" or rb[k].get("status") != "ok":
            continue
        s, e = compare(full(A, k), full(B, k))
        c["strict_same" if s else "strict_diff"] += 1
        c["erased_same" if e else "erased_diff"] += 1
        if not e:
            diff.append(k)
    print(json.dumps({"ok_compared": c["strict_same"] + c["strict_diff"], "canon": dict(c), "erased_diff_cases": diff[:40]},
                     ensure_ascii=False, indent=1))
