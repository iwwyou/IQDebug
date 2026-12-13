"""(I-71, VERIFY_I-2026-12-12-70 §3 (나)) 케이스 폴더의 `rule_a.index_vars`(키 정렬)·`rule_a.unknown`(정렬)만 제자리에서 다시 쓴다 — 값은 바꾸지 않는다.
쓰기 형식은 gen_cases 와 같다(Path.write_text(json.dumps(case, ensure_ascii=False, indent=1), encoding="utf-8")).
먼저 모든 파일이 "읽고 그대로 다시 쓴 바이트 = 원본" 인지 확인하고(형식 재현), 하나라도 아니면 아무것도 쓰지 않는다.
사용: sort_rule_a_inplace.py <케이스 폴더>   (manifest.json·_validate·_export 는 건드리지 않는다)"""
import json, pathlib, sys, tempfile

root = pathlib.Path(sys.argv[1])
files = sorted(p for p in root.rglob("*.json")
               if p.relative_to(root).parts[0] not in ("_validate", "_export") and p.name != "manifest.json")


def dump_bytes(obj):
    with tempfile.TemporaryDirectory() as td:
        t = pathlib.Path(td) / "x.json"
        t.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        return t.read_bytes()


bad = [p for p in files if dump_bytes(json.loads(p.read_bytes())) != p.read_bytes()]
print("파일", len(files), "형식 재현 안 되는 파일", len(bad), [str(p.relative_to(root)) for p in bad[:5]])
if bad:
    sys.exit(1)
changed = 0
for p in files:
    c = json.loads(p.read_bytes())
    ra = c.get("rule_a")
    if not isinstance(ra, dict):
        continue
    new = {**ra, "index_vars": dict(sorted((ra.get("index_vars") or {}).items())), "unknown": sorted(ra.get("unknown") or [])}
    if list(new["index_vars"]) == list(ra.get("index_vars") or {}) and new["unknown"] == list(ra.get("unknown") or []):
        continue
    c2 = {k: (new if k == "rule_a" else v) for k, v in c.items()}
    assert json.loads(json.dumps(c2)) == json.loads(json.dumps(c))     # 값 불변(키 순서 무시 비교)
    p.write_text(json.dumps(c2, ensure_ascii=False, indent=1), encoding="utf-8")
    changed += 1
print("다시 쓴 파일", changed)
