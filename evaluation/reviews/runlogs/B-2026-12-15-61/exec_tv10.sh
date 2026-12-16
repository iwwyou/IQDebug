#!/usr/bin/env bash
# B-2026-12-15-61 tuning_v10 2 단계: 하네스 실행(gen_tv10.sh 끝·slot_check 보고를 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-61/exec_tv10.sh
# run_tv9.sh(B-2026-12-15-55)의 실행 부분과 같은 꼴.
set -euo pipefail
PY="$PWD/.venv/Scripts/python.exe"
[ -e evaluation/baselines/tuning/cases_tuning_v10/manifest.json ] || { echo "생성 결과가 없다"; exit 1; }
[ -e evaluation/baselines/harness/results/exec/tv10.jsonl ] && { echo "tv10.jsonl 이 이미 있다"; exit 1; }
cd evaluation/baselines/harness
date '+%H:%M:%S' > "../../reviews/runlogs/B-2026-12-15-61/exec.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=../../solc "$PY" run_exec_v2.py --sample ../tuning/tuning_v10.json --cases ../tuning/cases_tuning_v10 \
  --first 150 --no-perturb --out tv10 > results/exec/tv10.log 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "../../reviews/runlogs/B-2026-12-15-61/exec.end"
exit $rc
