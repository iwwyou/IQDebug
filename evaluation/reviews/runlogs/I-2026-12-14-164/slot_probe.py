"""(LOG_impl I-164) 목표 함수(target_ids.json)의 칸 키·규칙 A 를 뽑는다. 인자 before = 수정 전 engine_api·IndexDeps(before/)를 sys.modules 에 올려서.
엔진 1 프로세스, 함수마다 새 세션(gen_cases 와 같은 준비). 출력: slots_<mode>.json"""
import contextlib, importlib.util, io, json, pathlib, sys, time
D = pathlib.Path(__file__).resolve().parent
REPO = D.parents[3]
sys.path[:0] = [str(REPO), str(REPO / "evaluation" / "Dataset")]
MODE = sys.argv[1]
if MODE == "before":
    import Analyzer
    for mod, fn in (("Analyzer.IndexDeps", "IndexDeps.py"), ("engine_api", "engine_api.py")):
        spec = importlib.util.spec_from_file_location(mod, D / "before" / fn)
        m = importlib.util.module_from_spec(spec); sys.modules[mod] = m
        if mod.startswith("Analyzer."):
            setattr(Analyzer, "IndexDeps", m)
        spec.loader.exec_module(m)
import engine_api, f0_measure as F
ids = json.loads((D / "target_ids.json").read_text(encoding="utf-8"))
targets = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
out = {}
for r in F.selected_files():
    fs = [f for f in r["functions"] if f["definition_id"] in ids]
    if not fs:
        continue
    info = targets[r["target"]]
    root = F.DEPS / info["deps"]
    src = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    for f in fs:
        t0 = time.time()
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(src)
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                st = s.structure(contract=f["contract"], func=f["name"])
                ia = s.index_vars_info()
            out[f["definition_id"]] = {"tags": ids[f["definition_id"]], "slots": sorted(d.key for d in st.debug_slots),
                                       "rule_a": dict(sorted((ia.get("vars") or {}).items())), "unknown": sorted(ia.get("unknown") or []),
                                       "audit_dropped": sorted({x["text"] for x in s.slot_audit() if x["kind"].startswith("dropped")}),
                                       "s": round(time.time() - t0, 1)}
        except Exception as e:                      # noqa: BLE001
            out[f["definition_id"]] = {"tags": ids[f["definition_id"]], "error": "%s: %s" % (type(e).__name__, str(e)[:300])}
        print(len(out), f["contract"], f["name"], out[f["definition_id"]].get("s"), flush=True)
(D / ("slots_%s.json" % MODE)).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
