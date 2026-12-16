"""생성 뒤 점검: manifest summary 의 slot_check_ast_only 와 _validate/rows.jsonl 의 행별 slot_check.ast_only 를 맞춰 보고,
0 이 아닌 행을 계약.함수 이름과 뿌리 이름만으로 적는다(정의 id 는 쓰지 않는다). 엔진 실행 없음.
행마다 이유는 사람이 붙인다 — 설명되지 않는 행은 결함 후보로 올린다(검증 세션 요청, B-2026-12-15-60), B-2026-12-15-61 에서 runlog 로 복사.

사용: python slot_check_report.py <cases 폴더>
"""
import json
import pathlib
import sys

d = pathlib.Path(sys.argv[1])
man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
summ = man.get("summary", man)
n_man = summ.get("slot_check_ast_only")
rows = [json.loads(l) for l in (d / "_validate" / "rows.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
hit = []
for r in rows:
    sc = r.get("slot_check") or {}
    if sc.get("ast_only"):
        hit.append({"fn": f"{r.get('contract')}.{r.get('name')}", "ast_only": sc["ast_only"], "slot_only": sc.get("slot_only", [])})
rep = {"manifest_slot_check_ast_only": n_man, "rows": len(rows), "rows_ast_only": len(hit), "hits": hit,
       "errors": [] if n_man == len(hit) else [f"manifest {n_man} != rows {len(hit)}"]}
print(json.dumps(rep, ensure_ascii=False, indent=1))
sys.exit(1 if rep["errors"] else 0)
