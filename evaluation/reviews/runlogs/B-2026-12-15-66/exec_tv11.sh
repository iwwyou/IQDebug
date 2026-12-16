#!/usr/bin/env bash
# B-2026-12-15-66 tuning_v11 2 단계: 하네스 실행(gen_tv11.sh 끝·slot_check 보고를 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-66/exec_tv11.sh
# run_tv9.sh(B-2026-12-15-55)의 실행 부분과 같은 꼴.
set -euo pipefail
PY="$PWD/.venv/Scripts/python.exe"
[ -e evaluation/baselines/tuning/cases_tuning_v11/manifest.json ] || { echo "생성 결과가 없다"; exit 1; }
[ -e evaluation/baselines/harness/results/exec/tv11.jsonl ] && { echo "tv11.jsonl 이 이미 있다"; exit 1; }
cd evaluation/baselines/harness
date '+%H:%M:%S' > "../../reviews/runlogs/B-2026-12-15-66/exec.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=../../solc "$PY" run_exec_v2.py --sample ../tuning/tuning_v11.json --cases ../tuning/cases_tuning_v11 \
  --first 150 --no-perturb --out tv11 > results/exec/tv11.log 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "../../reviews/runlogs/B-2026-12-15-66/exec.end"
exit $rc
