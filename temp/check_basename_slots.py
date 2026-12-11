# -*- coding: utf-8 -*-
"""(2026-12-07) 기반 이름 내부 호출(`B.f()`, 데이터셋 calls 의 CG1:base_name) 함수들의 슬롯 키 목록을 덤프 — 슬롯 도출 수정 전후 대조용.

  python temp/check_basename_slots.py before|after      → temp/basename_slots_<tag>.json
  python temp/check_basename_slots.py diff              → 함수별 늘어난·줄어든 키
"""
import contextlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation" / "Dataset"))
OUT = ROOT / "temp"


def dump(tag):
    import engine_api
    import f0_measure as F
    tj = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
    res = {}
    for r in F.selected_files():
        fs = [f for f in r["functions"] if f["selected"] and "CG1:base_name" in (f.get("calls") or {})]
        if not fs:
            continue
        info = tj[r["target"]]
        root = F.DEPS / info["deps"]
        source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
        for f in fs:
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                    s.analyze_source(source)
                    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                    st = s.structure(contract=f["contract"], func=f["name"])
                res[f["definition_id"]] = sorted(x.key for x in st.debug_slots)
            except Exception as e:                       # noqa: BLE001
                res[f["definition_id"]] = {"error": "%s: %s" % (type(e).__name__, str(e)[:200])}
    (OUT / ("basename_slots_%s.json" % tag)).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(tag, len(res), "functions")


def diff():
    b = json.loads((OUT / "basename_slots_before.json").read_text(encoding="utf-8"))
    a = json.loads((OUT / "basename_slots_after.json").read_text(encoding="utf-8"))
    grew = lost = same = 0
    for k in sorted(b):
        if isinstance(b[k], dict) or isinstance(a.get(k), dict):
            print("ERROR", k.split("|")[-2], b[k] if isinstance(b[k], dict) else "", a.get(k) if isinstance(a.get(k), dict) else "")
            continue
        add, rem = sorted(set(a[k]) - set(b[k])), sorted(set(b[k]) - set(a[k]))
        if rem:
            lost += 1
            print("LOST", k.split("|")[-2], k.split("|")[-1], rem)
        if add:
            grew += 1
            print("GREW", k.split("|")[-2], k.split("|")[-1], add)
        if not add and not rem:
            same += 1
    print("functions %d · grew %d · lost %d · same %d" % (len(b), grew, lost, same))


if __name__ == "__main__":
    diff() if sys.argv[1] == "diff" else dump(sys.argv[1])
