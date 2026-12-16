#!/usr/bin/env bash
# B-2026-12-15-50 tuning_v8 생성 → 실행(엔진 차례 알림을 받은 뒤에만). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-50/run_tv8.sh <HEAD 전체>
# 생성 명령은 B-2026-12-15-12 4 와 같은 꼴(목록만 v6, --commit 만 다름). 실행 명령은 B-2026-12-15-17 3 의 tv4hf 와 같은 꼴.
set -euo pipefail
COMMIT="$1"
RL=evaluation/reviews/runlogs/B-2026-12-15-50
PY="$PWD/.venv/Scripts/python.exe"
T=evaluation/baselines/tuning
[ -e evaluation/baselines/harness/results/exec/tv8.jsonl ] && { echo "tv8.jsonl 이 이미 있다"; exit 1; }
PYTHONIOENCODING=utf-8 "$PY" "$RL/pre_gen.py" --commit "$COMMIT" > "$RL/pre_gen.out"
sha256sum evaluation/baselines/harness/{case_v2.py,common.py,exec_record.py,inject_v2.py,run_exec_v2.py,stop_causes.py} > "$RL/harness.sha256"
# 1) 생성
date '+%H:%M:%S' > "$T/cases_tuning_v8.gen.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc IQDEBUG_GEN_FUNC_TIMEOUT=1200 "$PY" evaluation/Dataset/gen_cases.py --boundary \
  --defs "$T/tuning_v8.defs.txt" --out "$T/cases_tuning_v8" --commit "$COMMIT" --timeout 1800 > "$T/cases_tuning_v8.gen.log" 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "$T/cases_tuning_v8.gen.end"
[ $rc -eq 0 ] || { echo "생성 실패 exit $rc"; exit $rc; }
sha256sum "$T/cases_tuning_v8/manifest.json" > "$RL/manifest.sha256"
# 2) 실행
cd evaluation/baselines/harness
date '+%H:%M:%S' > "../../reviews/runlogs/B-2026-12-15-50/exec.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=../../solc "$PY" run_exec_v2.py --sample ../tuning/tuning_v8.json --cases ../tuning/cases_tuning_v8 \
  --first 150 --no-perturb --out tv8 > results/exec/tv8.log 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "../../reviews/runlogs/B-2026-12-15-50/exec.end"
exit $rc
