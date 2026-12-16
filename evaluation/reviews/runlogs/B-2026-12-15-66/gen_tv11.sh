#!/usr/bin/env bash
# B-2026-12-15-66 tuning_v11 1 단계: 생성 → slot_check 보고. 실행은 exec_tv11.sh(보고를 검증 세션에 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-66/gen_tv11.sh <HEAD 전체>
# run_tv9.sh(B-2026-12-15-55)의 생성 부분과 같은 꼴(목록만 v11, --commit 만 다름). 끝에 slot_check_report.py 를 더함(B-2026-12-15-60).
set -euo pipefail
COMMIT="$1"
RL=evaluation/reviews/runlogs/B-2026-12-15-66
PY="$PWD/.venv/Scripts/python.exe"
T=evaluation/baselines/tuning
[ -e evaluation/baselines/harness/results/exec/tv11.jsonl ] && { echo "tv11.jsonl 이 이미 있다"; exit 1; }
PYTHONIOENCODING=utf-8 "$PY" "$RL/pre_gen.py" --commit "$COMMIT" > "$RL/pre_gen.out"
sha256sum evaluation/baselines/harness/{case_v2.py,common.py,exec_record.py,inject_v2.py,run_exec_v2.py,stop_causes.py} > "$RL/harness.sha256"
date '+%H:%M:%S' > "$T/cases_tuning_v11.gen.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc IQDEBUG_GEN_FUNC_TIMEOUT=1200 "$PY" evaluation/Dataset/gen_cases.py --boundary \
  --defs "$T/tuning_v11.defs.txt" --out "$T/cases_tuning_v11" --commit "$COMMIT" --timeout 1800 > "$T/cases_tuning_v11.gen.log" 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "$T/cases_tuning_v11.gen.end"
[ $rc -eq 0 ] || { echo "생성 실패 exit $rc"; exit $rc; }
sha256sum "$T/cases_tuning_v11/manifest.json" > "$RL/manifest.sha256"
PYTHONIOENCODING=utf-8 "$PY" "$RL/slot_check_report.py" "$T/cases_tuning_v11" > "$RL/slot_check.out"
