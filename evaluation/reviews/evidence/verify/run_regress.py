"""검증 세션 회귀 일괄 실행 — temp/test_*.py 전부(test_slot_roundtrip 제외) + smoke_engine_api 를 직렬로 돌린다.
사용: .venv/Scripts/python.exe evaluation/reviews/evidence/verify/run_regress.py <출력 폴더>
출력: <출력 폴더>/<테스트>.log, summary.json(테스트별 rc·초). 마지막 줄 "DONE 통과/전체".
재현 목록: evaluation/repro/REPRO_verify.csv. 제출 시 삭제 가능(검증용, 논문 수치 아님).
(2026-12-13 스크래치 run_regress_I68.py 를 출력 폴더 인자로 일반화해 옮김 — 실행 내용은 같다.)"""
import glob, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
OUT = os.path.abspath(sys.argv[1])
os.makedirs(OUT, exist_ok=True)
SKIP = {"test_slot_roundtrip.py"}          # 옛 48 케이스에 묶여 있다(CLAUDE.md)
tests = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "temp", "test_*.py")))
tests = [t for t in tests if t not in SKIP] + ["smoke_engine_api.py"]
env = dict(os.environ, PYTHONIOENCODING="utf-8", IQDEBUG_SOLC_DIR=os.path.join(ROOT, "evaluation", "solc"))
res = []
for t in tests:                            # 직렬 — 엔진 작업은 한 번에 하나
    t0 = time.time()
    try:
        p = subprocess.run([PY, os.path.join("temp", t)], cwd=ROOT, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=900)
        rc, out = p.returncode, p.stdout + "\n--- stderr ---\n" + p.stderr
    except subprocess.TimeoutExpired as e:
        rc, out = "timeout", str(e)
    with open(os.path.join(OUT, t + ".log"), "w", encoding="utf-8") as f:
        f.write(out)
    res.append({"test": t, "rc": rc, "sec": round(time.time() - t0, 1)})
    print(t, rc, res[-1]["sec"], flush=True)
with open(os.path.join(OUT, "summary.json"), "w") as f:
    json.dump(res, f, indent=1)
print("DONE", sum(1 for r in res if r["rc"] == 0), "/", len(res))
