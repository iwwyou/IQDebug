"""저장돼 있던 I-137 재실행 결과(실제 엔진 출력 223 건, 새 필드는 rows 에 따로)를 run_iq.py record 형식으로 바꾼다 — 집계·탐색 스크립트 시험용.
반환값과 ⊤ 표시는 옛 저장본에 없어 빈 값이다. 사용: adapt_replay.py <replay DIR> <out DIR>"""
import gzip, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "measure"))
import common as M
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
(out / "full").mkdir(parents=True, exist_ok=True)
with open(out / "rows.jsonl", "w", encoding="utf-8") as log:
    for r in map(json.loads, open(src / "rows.jsonl", encoding="utf-8")):
        row = {"case_id": r["case_id"], "file": r["file"].replace("\\", "/"), "w": 0, "mode": "record", "status": r["status"]}
        log.write(json.dumps(row, ensure_ascii=False) + "\n")
        if r["status"] != "ok":
            continue
        n = hashlib.sha1(r["case_id"].encode("utf-8")).hexdigest()[:16]
        d = json.load(gzip.open(src / "full" / (n + ".json.gz"), "rt", encoding="utf-8"))
        d["termination"] = r["new_fields"]["termination"]
        for x in d["cfg"]["nodes"]:
            x["may_fail"] = r["new_fields"]["may_fail"].get(x["id"])
        with gzip.open(out / "full" / M.out_name(r["case_id"], 0), "wt", encoding="utf-8") as g:
            json.dump({"case_id": r["case_id"], "file": row["file"], "w": 0, "result": d, "ret": {}, "tops": {}}, g, ensure_ascii=False)
