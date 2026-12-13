"""sweep_v2 구현 세션용 보충(B-2026-12-14-08). 봉인 안 집계(sweep_v2_analysis.json)에서 실패·표시·변화 목록만 뽑아
보고 폴더에 쓰고, 그 함수들의 케이스 사본을 report 와 같은 상대 경로로 둔다. 성공 목록은 내지 않는다.

사용: python make_impl_supplement.py <baselines 폴더> <보고 폴더>
"""
import json
import pathlib
import shutil
import sys

B = pathlib.Path(sys.argv[1]).resolve()
DST = pathlib.Path(sys.argv[2]).resolve()
out = B / "sealed" / "sweep_v2"
ana = json.loads((B / "sealed" / "sweep_v2_analysis.json").read_text(encoding="utf-8"))
man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
by_def = {}
for cid, rel in man["cases"].items():
    c = json.loads((out / rel).read_text(encoding="utf-8"))
    by_def[c["definition_id"]] = (rel, c)

z3_partial = [{"definition_id": d, "z3": {k: v for k, v in by_def[d][1]["base_point"]["z3"].items() if k != "untranslated"}}
              for d, (_, c) in by_def.items() if c["base_point"]["z3"]["status"] in ("partial", "unknown")]
ui = [{"definition_id": d, "slots": [u["slot"] for u in c["unfilled"] if u.get("code") == "unimplemented_call"], "completeness": c["completeness"]}
      for d, (_, c) in by_def.items() if any(u.get("code") == "unimplemented_call" for u in c["unfilled"])]
sup = {"note": "sweep_v2 보충 목록(실패·표시·v1 대비 변화만). z3_partial_or_unknown 은 z3 status 가 partial·unknown 인 함수, "
               "engine_check_changed·completeness_changed 는 sweep_v1 대비 변화, unimplemented_call 은 그 빈칸이 있는 함수.",
       "z3_partial_or_unknown": z3_partial,
       "engine_check_changed": ana["engine_check_changed"],
       "completeness_changed": ana["completeness_changed"],
       "criterion_b_type_tautology": ana["criterion_b"]["type_tautology_list"],
       "unimplemented_call": ui}
(DST / "supplement.json").write_text(json.dumps(sup, ensure_ascii=False, indent=1), encoding="utf-8")
want = {x["definition_id"] for x in z3_partial} | {x["definition_id"] for x in ana["engine_check_changed"]} \
    | {x["definition_id"] for x in ana["completeness_changed"]}
copied = 0
for d in sorted(want):
    rel = pathlib.Path(by_def[d][0])
    tgt = DST / "cases" / rel
    if not tgt.exists():
        tgt.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out / rel, tgt)
        copied += 1
print(json.dumps({k: len(v) for k, v in sup.items() if isinstance(v, list)} | {"case_files_added": copied, "functions_wanted": len(want)}, ensure_ascii=False))
