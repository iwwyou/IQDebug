"""시범 함수의 칸 키 집합 (LOG_impl I-64 — 칸 도출 수정 전후 비교). 사용: slot_keys.py <engine_api 파일> <출력 jsonl>
타깃마다 하위 프로세스(메모리), 함수 하나의 실패는 그 행에."""
import contextlib, importlib.util, io, json, os, subprocess, sys, time
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F

def worker(engine_file, target, defs):
    spec = importlib.util.spec_from_file_location("engine_api", engine_file)
    m = importlib.util.module_from_spec(spec); sys.modules["engine_api"] = m; spec.loader.exec_module(m)
    rec = next(r for r in F.selected_files() if r["target"] == target)
    info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][target]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    for f in rec["functions"]:
        if not f["selected"] or f["definition_id"] not in defs:
            continue
        row = {"definition_id": f["definition_id"], "fn": "%s.%s" % (f["contract"], f["name"])}
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                s = m.EngineSession(str(root), tuple(info["exclude"]))
                s.analyze_source(source)
                s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
                st = s.structure(contract=f["contract"], func=f["name"])
            row["keys"] = sorted("%s|%s|%s" % (x.kind, x.key, x.valueKind) for x in st.debug_slots)
        except Exception as e:                  # noqa: BLE001
            row["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        print("ROW " + json.dumps(row, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3], {l.strip() for l in open(sys.argv[4], encoding="utf-8") if l.strip()})
        sys.exit(0)
    engine_file, out = sys.argv[1], sys.argv[2]
    dfile = os.path.join(DS, "pilot_defs.txt")
    defs = {l.strip() for l in open(dfile, encoding="utf-8") if l.strip()}
    t0 = time.time()
    with open(out, "w", encoding="utf-8") as fo:
        for r in F.selected_files():
            if not any(f["definition_id"] in defs for f in r["functions"]):
                continue
            try:
                p = subprocess.run([sys.executable, __file__, "--worker", engine_file, r["target"], dfile], capture_output=True,
                                   text=True, encoding="utf-8", timeout=1800, stdin=subprocess.DEVNULL)
                rows = [l[4:] for l in p.stdout.splitlines() if l.startswith("ROW ")]
                if p.returncode != 0 and not rows:
                    rows = [json.dumps({"target": r["target"], "error": "worker rc=%s %s" % (p.returncode, p.stderr[-300:])}, ensure_ascii=False)]
            except subprocess.TimeoutExpired:
                rows = [json.dumps({"target": r["target"], "error": "timeout"}, ensure_ascii=False)]
            for l in rows:
                fo.write(l + "\n")
            fo.flush()
    print("done %ds" % (time.time() - t0))
