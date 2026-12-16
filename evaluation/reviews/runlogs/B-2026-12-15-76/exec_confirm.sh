#!/usr/bin/env bash
# B-2026-12-15-76 확인 묶음 confirm_v1 2 단계: 하네스 실행(gen_confirm.sh 끝·slot_check 보고를 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-76/exec_confirm.sh
# exec_tv13.sh(B-2026-12-15-72)와 같은 꼴 — 목록은 봉인 파일 sealed/confirm_v1.json 을 그대로 --sample 로 넘긴다.
set -euo pipefail
PY="$PWD/.venv/Scripts/python.exe"
[ -e evaluation/baselines/confirm/cases_confirm_v1/manifest.json ] || { echo "생성 결과가 없다"; exit 1; }
[ -e evaluation/baselines/harness/results/exec/confirm_v1.jsonl ] && { echo "confirm_v1.jsonl 이 이미 있다"; exit 1; }
cd evaluation/baselines/harness
date '+%H:%M:%S' > "../../reviews/runlogs/B-2026-12-15-76/exec.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=../../solc "$PY" run_exec_v2.py --sample ../sealed/confirm_v1.json --cases ../confirm/cases_confirm_v1 \
  --first 150 --no-perturb --out confirm_v1 > results/exec/confirm_v1.log 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "../../reviews/runlogs/B-2026-12-15-76/exec.end"
exit $rc
