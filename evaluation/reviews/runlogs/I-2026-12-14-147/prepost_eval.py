"""(LOG_impl I-147) 생성기 불변 근거: tuning_v4_b14 의 주소 입력 있는 케이스 5 개를 engine_api 고치기 전·후에 같은 방식으로 evaluate 해 결과를 대조한다.
세션은 생성기와 같다(analyze_source → set_target_param_types → evaluate(case.iqdebug)). 칸 목록·종료 양상·진단·입력 수·slotCells·모든 노드 상태(callee 포함)의 해시를 남긴다.
사용: PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe prepost_eval.py <tag>  > prepost_<tag>.json"""
import contextlib, hashlib, io, json, os, sys, time
from dataclasses import asdict
ROOT = os.getcwd()
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "evaluation", "Dataset"))
if os.environ.get("PREPOST_ENGINE_API_DIR"):              # 고치기 전 engine_api 사본 폴더(다른 엔진 코드는 저장소 그대로)
    sys.path.insert(0, os.environ["PREPOST_ENGINE_API_DIR"])
import f0_measure as F  # noqa: E402
import engine_api  # noqa: E402

D = "evaluation/baselines/tuning/cases_tuning_v4_b14"
CASES = ["ACLManager_0402c14f/ACLManager.addPoolAdmin__d6b98af2__B0.json",
         "AMPTChild_506988c1/AMPTChild.approve__49b85078__B0.json",
         "AOC_BEP_5f9c6dc0/AOC_BEP.unPauseContract__ccefd8c4__B0.json",
         "AToken_c4caaada/AToken.mint__baee001e__B0.json",
         "AccessControl_6fc33656/AccessControl.revokeRole__e9501409__B0.json"]
targets = json.loads((F.DEPS / "targets.json").read_text(encoding="utf-8"))["targets"]
import re  # noqa: E402
# 숨은 index 이름(storage 참조 이름 + 구분자 0x1e + 객체 주소 16진 + .kN)의 객체 주소는 실행마다 다르다(같은 판끼리도) — 대조에서 지운다
_HID = re.compile("[0-9a-f]+")
H = lambda o: hashlib.sha256(_HID.sub(chr(30) + "#", json.dumps(o, sort_keys=True, ensure_ascii=False, default=str)).encode("utf-8")).hexdigest()[:16]  # noqa: E731
out = {"tag": sys.argv[1], "engine_api": hashlib.sha256(open(engine_api.__file__, "rb").read()).hexdigest()[:12], "cases": {}}
for c in CASES:
    x = json.load(open(os.path.join(D, c), encoding="utf-8"))
    info = targets[x["target"]]
    root = F.DEPS / info["deps"]
    source = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = engine_api.EngineSession(str(root), tuple(info["exclude"]))
        s.analyze_source(source)
        s.set_target_param_types([F.engine_param_type(p["type"]) for p in x.get("params") or []])
        st = s.structure(contract=x["contract"], func=x["function"])
        ev = s.evaluate(x["iqdebug"], contract=x["contract"], func=x["function"])
    # 노드 uid 는 실행마다 새로 뽑히므로(무작위) 빼고, 순서·줄·조건 종류·상태로 대조한다. callee 키·top_vars 의 node 도 uid 라 뺀다.
    # 상태는 (이름, 값) 쌍을 숨은 이름 정규화 뒤 정렬한 목록으로 — 정규화로 이름이 겹쳐도 순서가 객체 주소를 따르지 않게
    def _st(d):
        return sorted([_HID.sub(chr(30) + "#", k), _HID.sub(chr(30) + "#", str(v))] for k, v in d.items())
    nodes = [[n.src_line, n.cond_type, _st(n.in_state), _st(n.state)] for n in ev.cfg.nodes]
    callees = sorted(json.dumps([[n.src_line, n.cond_type, _st(n.in_state), _st(n.state)] for n in cf.nodes], ensure_ascii=False) for cf in (ev.callees or {}).values())
    out["cases"][c] = {
        "address_inputs": {k: v["id"] for k, v in x["iqdebug"].items() if isinstance(v, dict) and v.get("t") == "address"},
        "slots": H(sorted((d.kind, d.key, d.valueKind) for d in st.debug_slots)),
        "n_slots": len(st.debug_slots),
        "termination": (ev.termination or {}).get("mode"),
        "termination_h": H(ev.termination),
        "diagnostics": [asdict(d) for d in ev.diagnostics],
        "appliedInputs": ev.appliedInputs,
        "slotCells": ev.slotCells,
        "nodes_h": H(nodes), "n_nodes": len(nodes),
        "callees_h": H(callees), "n_callees": len(callees),
        "top_vars_h": H(sorted(json.dumps({k: v for k, v in asdict(t).items() if k != "node"}, sort_keys=True, ensure_ascii=False) for t in ev.top_vars)),
        "s": round(time.time() - t0, 2),
    }
json.dump(out, sys.stdout, ensure_ascii=False, indent=1, default=str)
