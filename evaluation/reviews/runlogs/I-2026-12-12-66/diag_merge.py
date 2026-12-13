"""ve.merge 해석 시간 진단 (I-66). 엔진 코어는 고치지 않고 바깥에서 감싸 잰다.

사용: diag_merge.py <input> [prof]
  input = b2  : d2-b.2 케이스 입력(runlogs/I-2026-12-12-64/cases_b_d2b2 의 ve.merge B0)
          f0  : F0 기본 입력(f0_measure.default_values)
  prof  = cProfile 로 돌린다(계측 감싸기 없이). 원시 파일은 merge_<input>.prof.

계측 내용(루프 = Engine.fixpoint 호출 하나):
  - d(L)  : _estimate_loop_iterations 반환값(조건식으로 계산한 widening 지연).
  - 방문   : _fixpoint_impl 이 직접 부른 transfer_function 호출 — widening 단계/narrowing 단계 구분
            (_fixpoint_impl 프레임에 지역 'reachable' 이 생기면 narrowing 단계).
  - forced: 그 프레임의 지역 forced(W_MAX 강제 widening)를 방문마다 읽는다.
  - 방문당 시간·입력 환경 크기(잎 변수 수)를 방문 순번별로 남긴다(visits_<input>.jsonl).
"""
import contextlib, cProfile, dataclasses, glob, hashlib, io, json, os, sys, time
ROOT = os.getcwd(); DS = os.path.join(ROOT, "evaluation", "Dataset")
OUT = os.path.join(ROOT, "evaluation", "reviews", "runlogs", "I-2026-12-12-66")
sys.path.insert(0, ROOT); sys.path.insert(0, DS)
import f0_measure as F, engine_api
from Interpreter.Engine import Engine

mode = sys.argv[1]; prof = len(sys.argv) > 2 and sys.argv[2] == "prof"
did = open(os.path.join(ROOT, "evaluation/reviews/runlogs/I-2026-12-12-64/merge_def.txt"), encoding="utf-8").read().strip()
rec = next(r for r in F.selected_files() if any(f["definition_id"] == did for f in r["functions"]))
f = next(f for f in rec["functions"] if f["definition_id"] == did)
info = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"][rec["target"]]
root = F.DEPS / info["deps"]; source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
T = time.perf_counter
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    s = engine_api.EngineSession(str(root), tuple(info["exclude"])); s.analyze_source(source)
    s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
    st = s.structure(contract=f["contract"], func=f["name"])
if mode == "b2":
    case = next(json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(ROOT, "evaluation/reviews/runlogs/I-2026-12-12-64/cases_b_d2b2/*/ve.merge*.json")))
    vals = case["iqdebug"]
else:
    vals, _ = F.default_values(st.debug_slots)
print("input", mode, "keys", len(vals))


def leaves(v, seen=None):
    n = 1
    for attr in ("mapping", "elements", "members"):
        c = getattr(v, attr, None)
        if isinstance(c, dict):
            for x in c.values():
                if hasattr(x, "__dict__") and not isinstance(x, (int, str)):
                    n += leaves(x)
        elif isinstance(c, list):
            for x in c:
                if hasattr(x, "__dict__"):
                    n += leaves(x)
    return n


def env_size(env):
    return sum(leaves(v) for v in (env or {}).values())


FPS, STACK, VIS = [], [], []
o_fix, o_est, o_tf = Engine.fixpoint, Engine._estimate_loop_iterations, Engine.transfer_function


def fixpoint(self, head):
    fn = getattr(self.an.current_target_function_cfg, "function_name", "?")
    r = {"id": len(FPS), "head": head.name, "fn": fn, "parent": STACK[-1]["id"] if STACK else None,
         "d": None, "widen": 0, "narrow": 0, "forced": False, "max_visit": 0, "t_widen": 0.0, "t_narrow": 0.0}
    FPS.append(r); STACK.append(r); t = T()
    try:
        return o_fix(self, head)
    finally:
        r["time"] = T() - t; STACK.pop()


def est(self, head, env):
    v = o_est(self, head, env)
    if STACK:
        STACK[-1]["d"] = v
    return v


def tf(self, node, in_vars):
    fr = sys._getframe(1)
    if fr.f_code.co_name != "_fixpoint_impl" or not STACK:
        return o_tf(self, node, in_vars)
    L = fr.f_locals; r = STACK[-1]
    phase = "narrow" if "reachable" in L else "widen"
    is_join = bool(getattr(node, "fixpoint_evaluation_node", False))
    if phase == "widen":
        vc = L["visit_cnt"][node]; r["forced"] = r["forced"] or bool(L["forced"])
        r["max_visit"] = max(r["max_visit"], vc)
    else:
        r.setdefault("_nv", {}); vc = r["_nv"][node.name] = r["_nv"].get(node.name, 0) + 1
    size = env_size(in_vars) if is_join else None
    t = T(); out = o_tf(self, node, in_vars); dt = T() - t
    r[phase] += 1; r["t_" + phase] += dt
    VIS.append({"fp": r["id"], "phase": phase, "node": node.name, "join": is_join, "visit": vc,
                "forced": bool(L.get("forced")), "dt": round(dt, 5), "env_leaves": size, "n_vars": len(in_vars or {})})
    return out


if not prof:
    Engine.fixpoint, Engine._estimate_loop_iterations, Engine.transfer_function = fixpoint, est, tf
t = T()
pr = cProfile.Profile() if prof else None
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    if pr: pr.enable()
    res = s.evaluate(vals, contract=f["contract"], func=f["name"])
    if pr: pr.disable()
total = T() - t
print("evaluate %.1fs" % total)
blob = json.dumps(dataclasses.asdict(res), sort_keys=True, default=str, ensure_ascii=False)
print("result sha256", hashlib.sha256(blob.encode("utf-8")).hexdigest(), "len", len(blob))
with open(os.path.join(OUT, "result_%s%s.json" % (mode, "_prof" if prof else "")), "w", encoding="utf-8") as fh:
    fh.write(blob)
if pr:
    pr.dump_stats(os.path.join(OUT, "merge_%s.prof" % mode))
    import pstats
    pstats.Stats(pr, stream=sys.stdout).sort_stats("cumulative").print_stats(45)
    pstats.Stats(pr, stream=sys.stdout).sort_stats("tottime").print_stats(30)
    sys.exit(0)
for r in FPS:
    r.pop("_nv", None)
    print(json.dumps(r, ensure_ascii=False))
top = sum(r["time"] for r in FPS if r["parent"] is None)
print("top-level fixpoint time %.1fs / evaluate %.1fs (outside loops %.1fs)" % (top, total, total - top))
with open(os.path.join(OUT, "visits_%s.jsonl" % mode), "w", encoding="utf-8") as fh:
    for v in VIS:
        fh.write(json.dumps(v, ensure_ascii=False) + "\n")
with open(os.path.join(OUT, "fixpoints_%s.json" % mode), "w", encoding="utf-8") as fh:
    json.dump(FPS, fh, ensure_ascii=False, indent=1)
