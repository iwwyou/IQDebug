"""B-2026-12-15-88 측정 하네스 시험용 10 함수 — points.jsonl(single_rule_count.py 출력)에서 조건마다 하나씩. 조건을 차례로 보며, 이미 뽑은 것과 같은 타깃 파일은 피하고
sha256(definition_id) 가 가장 작은 것을 고른다(사람이 고르지 않는다). 화면에는 조건과 종류만 내고 목록은 trial10.jsonl 에 쓴다."""
import hashlib, json, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")
H = pathlib.Path(__file__).resolve().parent
P = [json.loads(l) for l in open(H / "points.jsonl", encoding="utf-8")]
ok = lambda x: x["completeness"] != "unsupported"
C = [("값 타입만 읽는 return, 정상", lambda x: x["kind"] == "return" and not x["ref_only"] and x["exit"] == "normal"),
     ("상태를 쓴 뒤의 emit", lambda x: x["kind"] == "emit"), ("멈춘 함수, 멈춘 문장 자신", lambda x: x["stop_in_body"] is True and x["kind"].startswith("require")),
     ("멈춘 함수, 멈춘 자리는 modifier·callee 안", lambda x: x["stop_in_body"] is False), ("else if 조건(앞에 바로 넣을 수 없음)", lambda x: not x["block_parent"]),
     ("참조 변수뿐", lambda x: x["ref_only"] and x["kind"] == "return"), ("여러 줄에 걸친 문장", lambda x: x["end_line"] > x["line"]),
     ("라이브러리 pure 함수", lambda x: x["library"] and x["mutability"] == "pure"), ("감싼 내부 함수", lambda x: x["visibility"] in ("internal", "private") and not x["library"]),
     ("T2, 기준 실행이 가장 오래 걸린 쪽", lambda x: x["tier"] == "T2" and x["sec_function"] > 15)]
used, out = set(), []
for name, f in C:
    q = sorted((x for x in P if ok(x) and f(x) and x["definition_id"].split("|")[1] not in used), key=lambda x: hashlib.sha256(x["definition_id"].encode()).hexdigest())
    if not q:
        print("없음:", name); continue
    x = q[0]; used.add(x["definition_id"].split("|")[1]); out.append({"cond": name, "pool": len(q), **x})
    print(f"{name}: 후보 {len(q)} → {x['run']} {x['tier']} {x['completeness']} {x['kind']} {x['exit']} 기준 실행 {x['sec_function']:.1f} s")
(H / "trial10.jsonl").write_bytes("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out).encode())
