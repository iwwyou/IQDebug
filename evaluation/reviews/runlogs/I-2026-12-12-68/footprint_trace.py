"""칸 도출 footprint 가 방문한 함수 목록 (I-68). 사용: footprint_trace.py <definition_id 일부> [...]"""
import contextlib, io, json, os, sys
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset"); sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, engine_api
seen = []
_orig = engine_api._yul_footprint_items
def wrap(f):
    seen.append("%s.%s" % (getattr(getattr(f, "contract", None), "name", None) or getattr(f, "contract_name", "?"), getattr(f, "function_name", None) or getattr(f, "name", "?")))
    return _orig(f)
engine_api._yul_footprint_items = wrap
for frag in sys.argv[1:]:
    rec, f = next((r, f) for r in F.selected_files() for f in r["functions"] if frag in f["definition_id"])
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
    root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    seen.clear()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
        s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
        s.structure(contract=f["contract"], func=f["name"])
    print("==", f["contract"], f["name"], "footprint:", seen)
    print("   yul_static:", [(x["fn"], x["kind"]) for x in s.yul_static()])
