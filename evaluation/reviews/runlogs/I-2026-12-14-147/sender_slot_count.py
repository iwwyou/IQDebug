"""(LOG_impl I-147, 사용자 결정 2026-12-15 "A 지금 + B 영향 조사") msg.sender·tx.origin 칸이 있는데 케이스가 값을 주지 않은 수 — 칸 목록 기준.
볼 수 있는 묶음만(파일럿 d2-b.16·t1b d2-b.16·tuning_v4_b14·tuning_v4). sealed 는 읽지 않는다.
케이스마다 생성기와 같은 방식으로 새 세션을 만들어(analyze_source → set_target_param_types → structure) 지금 엔진의 칸 목록을 얻고,
그 칸 목록의 msg.sender·tx.origin 과 케이스 iqdebug 를 맞춘다. 함수(definition_id)마다 한 번만 돌리고 묶음 사이에 나눠 쓴다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe <이 파일> > sender_slot_count.jsonl"""
import contextlib, glob, io, json, os, sys, time
ROOT = os.getcwd()
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
import f0_measure as F  # noqa: E402
import engine_api  # noqa: E402

B = {
    "pilot_b16": "evaluation/reviews/runlogs/I-2026-12-14-144/cases_pilot_b16",
    "t1b_b16": "evaluation/reviews/runlogs/I-2026-12-14-144/cases_t1b_b16",
    "tuning_v4_b14": "evaluation/baselines/tuning/cases_tuning_v4_b14",
    "tuning_v4": "evaluation/baselines/tuning/cases_tuning_v4",
}
G = ("msg.sender", "tx.origin")
targets = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]

cases = []
for bname, d in B.items():
    for f in sorted(glob.glob(os.path.join(d, "*", "*.json"))):
        if os.path.basename(f) == "manifest.json":
            continue
        x = json.load(open(f, encoding="utf-8"))
        if "iqdebug" not in x:
            continue
        cases.append((bname, os.path.relpath(f, d), x))

slots_of = {}
for _b, _f, x in cases:
    did = x["definition_id"]
    if did in slots_of:
        continue
    t0 = time.time()
    info = targets[x["target"]]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
            s.analyze_source(source)
            s.set_target_param_types([F.engine_param_type(p["type"]) for p in x.get("params") or []])
            st = s.structure(contract=x["contract"], func=x["function"])
        keys = [d.key for d in st.debug_slots if d.kind == "GlobalVar" and d.key in G]
        slots_of[did] = {"globals": keys, "n_slots": len(st.debug_slots), "err": None, "s": round(time.time() - t0, 2)}
    except Exception as e:  # noqa: BLE001
        slots_of[did] = {"globals": None, "err": f"{type(e).__name__}: {str(e)[:160]}", "s": round(time.time() - t0, 2)}
    print(json.dumps({"fn": did, **slots_of[did]}, ensure_ascii=False), file=sys.stderr, flush=True)

summary = {}
for bname, rel, x in cases:
    sl = slots_of[x["definition_id"]]
    iq = x.get("iqdebug") or {}
    row = {"bundle": bname, "case": rel, "completeness": x.get("completeness"), "err": sl["err"]}
    for g in G:
        has = None if sl["globals"] is None else (g in sl["globals"])
        given = g in iq
        row[g] = {"slot": has, "given": given}
    print(json.dumps(row, ensure_ascii=False))
    c = summary.setdefault(bname, {"cases": 0, "engine_error": 0})
    c["cases"] += 1
    if sl["err"]:
        c["engine_error"] += 1
        continue
    for g in G:
        k = f"{g}:" + ("slot" if row[g]["slot"] else "noslot") + "+" + ("given" if row[g]["given"] else "notgiven")
        c[k] = c.get(k, 0) + 1
print(json.dumps({"summary": summary, "functions": len(slots_of)}, ensure_ascii=False))
