"""BSB holders._inner._indexes 전체 칸 진단 (LOG_impl I-2026-12-12-64)."""
import contextlib, io, json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, engine_api
for rec in F.selected_files():
    if "BSB_Staking" not in rec["target"]:
        continue
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    for f in rec["functions"]:
        if not f["selected"] or f["name"] not in ("claimDivs", "updateAccount"):
            continue
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
            s.analyze_source(source)
            s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
            st = s.structure(contract=f["contract"], func=f["name"])
        print("==", rec["target"], f["contract"], f["name"])
        for sl in st.debug_slots:
            if "holders" in sl.key:
                print("  slot", sl.key, sl.valueKind, {k: getattr(sl, k, None) for k in ("requiresIndex", "entryKey", "varMode", "wholeMapping")})
        for r in s.slot_audit():
            if "holders" in json.dumps(r, ensure_ascii=False):
                print("  audit", json.dumps(r, ensure_ascii=False)[:400])
