"""(2026-12-12 사용자 결정, DECISIONS 27-47) 생성 중 시간 상한에 걸린 함수도 케이스가 생기고 generation_cap 표시가 붙는다.

같은 타깃(AOC_BEP)의 파일럿 함수 둘을 `--boundary --defs` 로 만든다. 그중 updateUserInfo 의 evaluate 에서만
IQDEBUG_GEN_TEST_EVAL_SLEEP 로 멈춰 함수 시간 상한(IQDEBUG_GEN_FUNC_TIMEOUT)이 걸리게 한다.
기대:
  - 두 함수 모두 케이스가 있다(functions_without_case = []).
  - 상한에 걸린 함수: generation_cap.kind = func_timeout, engine_check.status = func_timeout,
    filled_by = static_before_evaluate, rows 의 stage = func_timeout.
  - 다른 함수: generation_cap 이 없고 engine_check.status = ok.
  - 요약: generation_cap_cases = {func_timeout: 1}.
  - 상한에 걸린 케이스의 iqdebug 값은 상한 없이 만든 같은 함수 케이스와 같다(정적으로 정한 값).
타깃 상한(--timeout) 경우: 먼저 도는 transferFrom 의 evaluate 에서 멈춰 타깃 상한에 걸리게 한다(함수 상한은 넉넉히).
  - 진전 없이 걸려도 그 함수는 target_timeout 표시 케이스, 뒤 함수(updateUserInfo)는 정상 케이스 — 케이스 없는 함수 0.
dataset deps 가 필요하다. 약 2–3 분."""
import json, os, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
TGT = "Cystack-AOC BEP-20 - v1.3/AOC_BEP0x53cB59f3Ee1035daD6b63F88d9150EA70a1f2605"
DEFS = [TGT + "|" + TGT + "/contracts/AOC_BEP.sol|AOC_BEP|4087:430:11",      # transferFrom
        TGT + "|" + TGT + "/contracts/AOC_BEP.sol|AOC_BEP|10087:552:11"]     # updateUserInfo (상한 대상)
CAPPED = "updateUserInfo"

tmp = pathlib.Path(tempfile.mkdtemp(prefix="gen_cap_"))
(tmp / "defs.txt").write_text("\n".join(DEFS) + "\n", encoding="utf-8")


def run(out, sleep, fn=CAPPED, func_timeout="25", target_timeout=None):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "IQDEBUG_SOLC_DIR": str(ROOT / "evaluation" / "solc")}
    for k in ("IQDEBUG_GEN_TEST_EVAL_SLEEP", "IQDEBUG_GEN_TEST_EVAL_SLEEP_FN", "IQDEBUG_GEN_FUNC_TIMEOUT"):
        env.pop(k, None)
    if sleep:
        env.update({"IQDEBUG_GEN_TEST_EVAL_SLEEP": "120", "IQDEBUG_GEN_TEST_EVAL_SLEEP_FN": fn,
                    "IQDEBUG_GEN_FUNC_TIMEOUT": func_timeout})
    p = subprocess.run([PY, str(ROOT / "evaluation" / "Dataset" / "gen_cases.py"), "--boundary", "--defs", str(tmp / "defs.txt"),
                        "--out", str(out)] + (["--timeout", str(target_timeout)] if target_timeout else []),
                       cwd=str(ROOT), env=env, capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        print(p.stdout.decode("utf-8", "replace")[-2000:], p.stderr.decode("utf-8", "replace")[-2000:])
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    cases = {}
    for cid, rel in man["cases"].items():
        c = json.loads((out / rel).read_text(encoding="utf-8"))
        cases[c["function"]] = c
    rows = {json.loads(l)["name"]: json.loads(l) for l in (out / "_validate" / "rows.jsonl").read_text(encoding="utf-8").splitlines()}
    return man["summary"], cases, rows


bad = 0


def check(name, cond, detail=""):
    global bad
    bad += not cond
    print(("ok   " if cond else "FAIL ") + name + (("  " + str(detail)) if not cond else ""))


try:
    s0, c0, r0 = run(tmp / "plain", False)
    s1, c1, r1 = run(tmp / "capped", True)
    check("상한 없음: 두 함수 케이스", set(c0) == {"transferFrom", CAPPED}, sorted(c0))
    check("상한 없음: generation_cap 없음", not any("generation_cap" in c for c in c0.values()))
    check("상한: 두 함수 모두 케이스", set(c1) == {"transferFrom", CAPPED}, sorted(c1))
    check("상한: functions_without_case = []", s1.get("functions_without_case") == [], s1.get("functions_without_case"))
    check("상한: generation_cap_cases = {func_timeout: 1}", s1.get("generation_cap_cases") == {"func_timeout": 1},
          s1.get("generation_cap_cases"))
    check("상한: completeness 분리 집계(엔진 확인 1 · 상한 1)",
          sum((s1.get("completeness_engine_checked") or {}).values()) == 1
          and sum((s1.get("completeness_generation_cap") or {}).values()) == 1,
          (s1.get("completeness_engine_checked"), s1.get("completeness_generation_cap")))
    cc = c1.get(CAPPED) or {}
    gc = cc.get("generation_cap") or {}
    check("상한 케이스 표시 kind", gc.get("kind") == "func_timeout", gc)
    check("상한 케이스 표시 filled_by", gc.get("filled_by") == "static_before_evaluate" and gc.get("engine_checked") is False, gc)
    check("상한 케이스 표시 limit", gc.get("limit") == 25, gc)
    check("상한 케이스 engine_check", (cc.get("engine_check") or {}).get("status") == "func_timeout", cc.get("engine_check"))
    check("상한 함수 row stage", (r1.get(CAPPED) or {}).get("stage") == "func_timeout", (r1.get(CAPPED) or {}).get("stage"))
    check("상한 케이스 값 = 상한 없는 케이스 값", cc.get("iqdebug") == (c0.get(CAPPED) or {}).get("iqdebug"))
    other = c1.get("transferFrom") or {}
    check("다른 함수: 표시 없음·ok", "generation_cap" not in other and (other.get("engine_check") or {}).get("status") == "ok",
          other.get("engine_check"))
    check("요약 evaluate_time_s 기록", (s0.get("evaluate_time_s") or {}).get("n") == 2, s0.get("evaluate_time_s"))
    check("row time_s 기록", all("analyze" in (r.get("time_s") or {}) for r in r0.values()), [r.get("time_s") for r in r0.values()])
    # 타깃 상한: 먼저 도는 transferFrom 이 걸린다(진전 없음). 함수 상한 600 s 는 닿지 않는다.
    s2, c2, r2 = run(tmp / "target", True, fn="transferFrom", func_timeout="600", target_timeout=45)
    check("타깃 상한: 두 함수 모두 케이스", set(c2) == {"transferFrom", CAPPED}, sorted(c2))
    check("타깃 상한: functions_without_case = []", s2.get("functions_without_case") == [], s2.get("functions_without_case"))
    g2 = (c2.get("transferFrom") or {}).get("generation_cap") or {}
    check("타깃 상한 표시 kind·limit", g2.get("kind") == "target_timeout" and g2.get("limit") == 45, g2)
    check("타깃 상한 함수 row stage", (r2.get("transferFrom") or {}).get("stage") == "target_timeout",
          (r2.get("transferFrom") or {}).get("stage"))
    check("타깃 상한 뒤 함수 정상", "generation_cap" not in (c2.get(CAPPED) or {}) and
          ((c2.get(CAPPED) or {}).get("engine_check") or {}).get("status") == "ok", (c2.get(CAPPED) or {}).get("engine_check"))
    check("타깃 상한 케이스 값 = 상한 없는 값", (c2.get("transferFrom") or {}).get("iqdebug") == (c0.get("transferFrom") or {}).get("iqdebug"))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("FAILED" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)
