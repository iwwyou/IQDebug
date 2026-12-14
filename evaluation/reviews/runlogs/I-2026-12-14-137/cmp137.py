"""(LOG_impl I-137) C3 replay 250: I-134 after(고치기 전 엔진) ↔ 루프 return 수정 뒤. 상태(정규화 엄격·지움)·termination·may_fail 값 묶음을
케이스마다 비교하고, 바뀐 케이스의 함수가 ST 태그 loop_body_return(callee·own)을 갖는지 본다.
사용: cmp137.py <before 출력> <after 출력> <sem_tags.jsonl>"""
import collections, json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "I-2026-12-14-127"))
import c3_canon_cmp as CC

A, B, TAGS = sys.argv[1], sys.argv[2], sys.argv[3]
ra, rb = CC.rows(A), CC.rows(B)
tags = {}
for l in open(TAGS, encoding="utf-8"):
    r = json.loads(l)
    tags[r["definition_id"]] = r.get("tags", {}).get("loop_body_return", [])
res = collections.Counter()
changed = []
for k in sorted(set(ra) | set(rb)):
    a, b = ra.get(k), rb.get(k)
    if a is None or b is None:
        res["missing_" + ("before" if a is None else "after")] += 1
        continue
    sa, sb = a.get("status"), b.get("status")
    res["status_%s_%s" % (sa, sb)] += 1
    if sa != "ok" or sb != "ok":
        if sa == sb == "error" and a.get("error") != b.get("error"):
            res["error_text_diff"] += 1
        continue
    strict, er = CC.compare(CC.full(A, k), CC.full(B, k))
    ta, tb = a["new_fields"]["termination"], b["new_fields"]["termination"]
    ma = sorted(a["new_fields"]["may_fail"].values())
    mb = sorted(b["new_fields"]["may_fail"].values())
    cut = lambda t: {x: t.get(x) for x in ("mode", "normal_exit", "revert_reach", "unknown", "tags")}
    term_same = cut(ta) == cut(tb)
    src_same = len(ta.get("sources") or []) == len(tb.get("sources") or [])
    mf_same = ma == mb
    res["erased_same" if er else "erased_diff"] += 1
    res["strict_same" if strict else "strict_diff"] += 1
    res["term_same" if term_same else "term_diff"] += 1
    res["mayfail_multiset_same" if mf_same else "mayfail_multiset_diff"] += 1
    if not (er and term_same and mf_same and src_same):
        did = json.loads(pathlib.Path(b["file"]).read_text(encoding="utf-8"))["definition_id"]
        changed.append({"case_id": k, "erased_same": er, "term": [ta.get("mode"), tb.get("mode")],
                        "may_fail": [dict(collections.Counter(ma)), dict(collections.Counter(mb))],
                        "sources_n": [len(ta.get("sources") or []), len(tb.get("sources") or [])],
                        "loop_body_return": tags.get(did, "NO_ROW")})
print(json.dumps({"counts": dict(sorted(res.items())), "changed_n": len(changed),
                  "changed_by_lbr": dict(collections.Counter(",".join(c["loop_body_return"]) if isinstance(c["loop_body_return"], list) else c["loop_body_return"] for c in changed)),
                  "changed": changed}, ensure_ascii=False, indent=1))
