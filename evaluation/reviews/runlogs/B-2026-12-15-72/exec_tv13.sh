#!/usr/bin/env bash
# B-2026-12-15-72 tuning_v13 2 단계: 하네스 실행(gen_tv13.sh 끝·slot_check 보고를 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-72/exec_tv13.sh
# run_tv9.sh(B-2026-12-15-55)의 실행 부분과 같은 꼴.
set -euo pipefail
PY="$PWD/.venv/Scripts/python.exe"
[ -e evaluation/baselines/tuning/cases_tuning_v13/manifest.json ] || { echo "생성 결과가 없다"; exit 1; }
[ -e evaluation/baselines/harness/results/exec/tv13.jsonl ] && { echo "tv13.jsonl 이 이미 있다"; exit 1; }
cd evaluation/baselines/harness
date '+%H:%M:%S' > "../../reviews/runlogs/B-2026-12-15-72/exec.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=../../solc "$PY" run_exec_v2.py --sample ../tuning/tuning_v13.json --cases ../tuning/cases_tuning_v13 \
  --first 150 --no-perturb --out tv13 > results/exec/tv13.log 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "../../reviews/runlogs/B-2026-12-15-72/exec.end"
exit $rc
