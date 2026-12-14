"""(LOG_impl I-137) erased 가 다른 케이스의 상태 차이를 노드·변수 단위로 보인다(정규화 뒤 텍스트에서)."""
import json, pathlib, sys
D = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "I-2026-12-14-127"))
import c3_canon_cmp as CC
A, B = sys.argv[1], sys.argv[2]
rb = CC.rows(B)
ra = CC.rows(A)
for k in sys.argv[3:]:
    _, ta = CC.canon(CC.full(A, k)); _, tb = CC.canon(CC.full(B, k))
    da, db = json.loads(ta), json.loads(tb)
    print("==", k)
    print("  termination before:", json.dumps(ra[k]["new_fields"]["termination"], ensure_ascii=False)[:600])
    print("  termination after :", json.dumps(rb[k]["new_fields"]["termination"], ensure_ascii=False)[:600])
    na = {n["id"]: n for n in da["cfg"]["nodes"]}; nb = {n["id"]: n for n in db["cfg"]["nodes"]}
    shown = 0
    for nid in sorted(set(na) | set(nb)):
        sa = (na.get(nid) or {}).get("state") or {}; sb = (nb.get(nid) or {}).get("state") or {}
        for v in sorted(set(sa) | set(sb)):
            if sa.get(v) != sb.get(v) and shown < 12:
                print("  node", nid, "line", (nb.get(nid) or na.get(nid)).get("src_line"), v, ":", str(sa.get(v))[:70], "->", str(sb.get(v))[:70])
                shown += 1
    ca, cb = da.get("callees") or {}, db.get("callees") or {}
    print("  callee keys before/after:", len(ca), len(cb), "| top-level keys differing:", sorted(x for x in set(da) | set(db) if da.get(x) != db.get(x)))
