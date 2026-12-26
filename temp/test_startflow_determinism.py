# -*- coding: utf-8 -*-
"""(2026-12-24, 결정성 결함 — DECISIONS D2-42, 검증 44 절, LOG_impl 이어서 80·81) 칸 도출(StartFlow·StartNames)은 해시 시드와 무관해야 한다.
같은 입력이면 PYTHONHASHSEED 가 달라도 (1) Γ 읽기 값, (2) StartFlow 작업량(enter 수·노드 방문 수), (3) 대상 문맥이 나갈 때의 Γ 와 칸이 같다.
예전엔 Gamma._read 가 같은 뿌리의 약한 쓰기 기록(frozenset — 문자열 해시 차례)을 돌며 vjoin(= fold(a ∪ b))을 잇따라 했고, fold 는 결합 법칙이
서지 않아(큰 모음으로 접힌 뒤 작은 모음을 더하면 접히지 않음) 값과 고정점 바퀴 수가 시드에 따라 달랐다(FlashLoanLogic.executeFlashLoan 의 enter
5,310–6,929). 시드마다 별도 프로세스(test_determinism 과 같은 방식).
  A. Gamma 단위: 한 mapping 에 열쇠가 다른 쓰기 10 번 뒤 다른 열쇠 읽기 — 값이 시드마다 같다. `old <StartNames.py>` 를 주면 그 판으로도 돌려
     시험이 결함을 잡는지 본다(앞 판은 시드마다 달라야 한다).
  B. 작은 계약: 반복문 안의 약한 쓰기와 읽기, 내부 호출 — enter·노드 방문·나가는 Γ·칸이 시드마다 같다.
  C. (데이터셋 deps 가 이 엔진 지문으로 빌드돼 있을 때만) FlashLoanLogic.executeFlashLoan — enter·노드 방문·칸이 시드마다 같다. 없으면 SKIP.
실행: `python temp/test_startflow_determinism.py [old <StartNames.py 경로>]` — C 가 돌면 시드마다 약 40 초."""
import hashlib, json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SEEDS = [0, 1, 2, 3, 4, 5]
FAILS = []


def check(name, ok, detail=""):
    print(("  ok  " if ok else "  FAIL ") + name)
    if not ok:
        FAILS.append(name)
        print("        %s" % (detail,))


# ── 자식 프로세스 ────────────────────────────────────────────────────
def child_gamma(sn_path):
    import importlib.util
    sys.path.insert(0, str(ROOT))
    if sn_path:
        spec = importlib.util.spec_from_file_location("Analyzer.StartNames", sn_path)
        SN = importlib.util.module_from_spec(spec)
        sys.modules["Analyzer.StartNames"] = SN
        spec.loader.exec_module(SN)
    else:
        from Analyzer import StartNames as SN
    g = SN.Gamma()
    for i in range(10):                         # m[k0] … m[k9] = v0 … v9 — 서로 겹칠 수 있는 열쇠(약한 쓰기 기록이 남는다)
        g.write(("m", ("k", "k%d" % i)), frozenset({"v%d" % i}))
    v = g.read(("m", ("k", "x")))
    return {"read": "T" if v is SN.TOP else sorted(v)}


SRC_B = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;
contract C {
    mapping(uint256 => uint256) m;
    uint256[] arr;
    uint256 s;
    function g(uint256 a, uint256 b) internal pure returns (uint256) {
        return a * b + 1;
    }
    function f(uint256 n, uint256 k0, uint256 k1, uint256 k2, uint256 k3, uint256 k4, uint256 k5, uint256 k6, uint256 k7, uint256 k8, uint256 k9, uint256 x) public {
        m[k0] = 10;
        m[k1] = 11;
        m[k2] = 12;
        m[k3] = 13;
        m[k4] = 14;
        m[k5] = 15;
        m[k6] = 16;
        m[k7] = 17;
        m[k8] = 18;
        m[k9] = 19;
        for (uint256 i = 0; i < n; i++) {
            m[arr[i]] = m[x] + g(i, s);
            s = s + m[x];
        }
    }
}
"""


def canon(g, SN):
    def fz(v):
        return ["T"] if v is SN.TOP else sorted(map(str, v))
    return json.dumps({"vals": sorted([[list(map(str, k)), fz(v)] for k, v in g.vals.items()]),
                       "weak": sorted([[r, sorted([[list(map(str, p)), fz(v)] for p, v in s])] for r, s in g.weak.items()]),
                       "top": g.all_state_top}, ensure_ascii=False, sort_keys=True)


def _count_run(SF, SN, go):
    """go() 를 돌리는 동안 StartFlow.enter 수·노드 방문 수와 대상 문맥이 나갈 때의 Γ 를 센다(이 프로세스 안에서만 감쌈)."""
    st = {"enter": 0, "visits": 0, "exit": None}
    oe, orun = SF.StartFlow.enter, SF._run

    def enter(self, fn, g, binds, kind, ext=None, caller=None, **kw):    # (이어서 189) kw = site(부르는 자리, StartFlow 사슬) 등 — 그대로 넘긴다(site 가 없는 앞 판 엔진에서도 돈다)
        st["enter"] += 1
        out = oe(self, fn, g, binds, kind, ext, caller, **kw)
        if kind == "target":
            ctx = out[0] if isinstance(out, tuple) else out
            st["exit"] = hashlib.sha256(canon(ctx.exit, SN).encode("utf-8")).hexdigest()
        return out

    def run_(G, entry, g, transfer, **kw):
        nf = kw.get("node_fn")
        if nf is not None:
            def nf2(n, gi, before, _nf=nf):
                st["visits"] += 1
                return _nf(n, gi, before)
            kw["node_fn"] = nf2
        return orun(G, entry, g, transfer, **kw)
    SF.StartFlow.enter, SF._run = enter, run_
    try:
        slots = go()
    finally:
        SF.StartFlow.enter, SF._run = oe, orun
    st["slots"] = slots
    return st


def child_contract():
    # (이어서 189) SRC_B 는 예전에 한 줄에 대입 다섯을 두어 slice_solidity 가 입력 전제 위반(SourceError — 한 줄 다중 문장 거부, Dependencies/main.py slice_solidity)으로 멈췄다 —
    #   빈 stdout 을 {} 로 읽던 spawn 탓에 [B] 가 시드끼리 '같다' 로 통과해 왔다. 문장마다 한 줄로 고쳤다(뜻은 같음).
    import contextlib, io
    sys.path.insert(0, str(ROOT))
    import engine_api
    from Analyzer import StartFlow as SF, StartNames as SN
    from Dependencies.main import slice_solidity

    def go():
        with contextlib.redirect_stdout(io.StringIO()):
            s = engine_api.EngineSession()
            s.analyze(slice_solidity(SRC_B), contract="C", func="f")
            st = s.structure(contract="C", func="f")
        return sorted((d.kind, d.key) for d in st.debug_slots)
    return _count_run(SF, SN, go)


def child_flash():
    import contextlib, io
    sys.path[:0] = [str(ROOT), str(ROOT / "evaluation/Dataset")]
    import engine_api as E
    import f0_measure as F
    from Analyzer import StartFlow as SF, StartNames as SN
    from Dependencies import registry as reg
    tp = F.DEPS / "targets.json"
    if not tp.exists():
        return {"skip": "deps 없음"}
    T = json.loads(tp.read_text(encoding="utf-8"))["targets"]
    tkey = next((k for k, v in T.items() if v["deps"] == "FlashLoanLogic_cbeffac2"), None)
    if tkey is None:
        return {"skip": "타깃 없음"}
    info = T[tkey]
    root = F.DEPS / info["deps"]
    try:
        reg.current_build(root)
    except Exception as e:                      # noqa: BLE001 — StaleBuild 등
        return {"skip": "%s" % type(e).__name__}
    r = next(r for r in F.selected_files() if r["target"] == tkey)
    f = next(f for f in r["functions"] if f["selected"] and f["contract"] + "." + f["name"] == "FlashLoanLogic.executeFlashLoan")
    src = (root / "sources" / (info["unit"] + ".sol")).read_text(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        s = E.EngineSession(str(root), tuple(info["exclude"]))
        s.analyze_source(src)

    def go():
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            s.set_target_param_types([F.engine_param_type(p["type"]) for p in f["params"]])
            st = s.structure(contract=f["contract"], func=f["name"])
        return sorted((d.kind, d.key) for d in st.debug_slots)
    return _count_run(SF, SN, go)


# ── 어버이 ──────────────────────────────────────────────────────────
def spawn(kind, seed, extra=()):
    env = dict(os.environ, PYTHONHASHSEED=str(seed), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), "child", kind] + list(extra), cwd=str(ROOT), env=env,
                         stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
    # (이어서 189) rc·마지막 줄을 본다 — 예전엔 자식이 예외로 죽으면 빈 stdout 을 "{}" 로 읽어 {} 가 되어 시드끼리 '같다' 로 통과했다
    lines = out.stdout.strip().splitlines()
    if out.returncode != 0 or not lines:
        return {"error": "rc=%s %s" % (out.returncode, out.stderr[-600:])}
    try:
        r = json.loads(lines[-1])
    except Exception:                           # noqa: BLE001
        return {"error": "rc=%s stdout 마지막 줄이 json 이 아님: %s" % (out.returncode, lines[-1][-300:])}
    return r if isinstance(r, dict) else {"error": "rc=%s json 이 dict 가 아님" % out.returncode}


def same_across(kind, extra=()):
    res = {sd: spawn(kind, sd, extra) for sd in SEEDS}
    errs = {sd: v["error"] for sd, v in res.items() if "error" in v}
    check("%s: 자식 프로세스가 모두 정상으로 끝난다(rc 0·json 한 줄)" % kind, not errs, errs)
    return res, not errs and len({json.dumps(v, sort_keys=True) for v in res.values()}) == 1


def main():
    a = sys.argv[1:]
    if a and a[0] == "child":
        kind = a[1]
        r = child_gamma(a[2] if len(a) > 2 else None) if kind == "gamma" else child_contract() if kind == "contract" else child_flash()
        print(json.dumps(r, ensure_ascii=False, sort_keys=True))
        return
    print("[A] Gamma 단위 — 겹칠 수 있는 쓰기 10 번 뒤 읽기")
    res, ok = same_across("gamma")
    check("A: 읽은 값이 시드 0–5 에서 같다", ok, res)
    v = next(iter(res.values())).get("read")
    check("A: 값 = 합집합을 한 번 접은 것({★, m[x]})", v == sorted(["★", "m[x]"]), v)
    if len(a) >= 2 and a[0] == "old":
        resn, okn = same_across("gamma", [a[1]])
        check("A(앞 판 %s): 시험이 결함을 잡는다 — 시드에 따라 값이 다르다" % pathlib.Path(a[1]).name,
              not okn and not any("error" in v_ for v_ in resn.values()), {k: v_.get("read") or v_.get("error") for k, v_ in resn.items()})
    print("[B] 작은 계약 — 반복문 안의 약한 쓰기·읽기·내부 호출")
    res, ok = same_across("contract")
    check("B: enter·노드 방문·나가는 Γ·칸이 시드 0–5 에서 같다", ok,
          {k: (v_.get("enter"), v_.get("visits"), str(v_.get("exit"))[:12]) for k, v_ in res.items()})
    print("[C] FlashLoanLogic.executeFlashLoan (deps 가 이 엔진 지문일 때만)")
    r0 = spawn("flash", SEEDS[0])
    if "skip" in r0:
        print("  SKIP", r0.get("skip"))
    elif "error" in r0:
        # (이어서 189) 예전엔 error 도 SKIP 이었다 — 칸 도출이 예외(고정점 실패 등)로 멈추면 그것이 결함이다
        check("C: 자식 프로세스가 정상으로 끝난다(시드 %s)" % SEEDS[0], False, r0["error"])
    else:
        res = {SEEDS[0]: r0}
        res.update({sd: spawn("flash", sd) for sd in SEEDS[1:]})
        errs = {sd: v_.get("error") or "skip " + str(v_["skip"]) for sd, v_ in res.items() if "error" in v_ or "skip" in v_}
        check("C: 자식 프로세스가 모두 정상으로 끝난다(rc 0·json 한 줄)", not errs, errs)
        ok = not errs and len({json.dumps(v_, sort_keys=True) for v_ in res.values()}) == 1
        check("C: enter·노드 방문·나가는 Γ·칸이 시드 0–5 에서 같다", ok,
              {k: (v_.get("enter"), v_.get("visits"), str(v_.get("exit"))[:12]) for k, v_ in res.items()})
    print("ALL PASSED" if not FAILS else "FAILED %d" % len(FAILS))
    sys.exit(bool(FAILS))


if __name__ == "__main__":
    main()
