#!/usr/bin/env bash
# B-2026-12-15-76 확인 묶음 confirm_v1 1 단계: 생성 → slot_check 보고. 실행은 exec_confirm.sh(보고를 검증 세션에 보낸 뒤). 한 프로세스씩 직렬.
# usage(저장소 뿌리): bash evaluation/reviews/runlogs/B-2026-12-15-76/gen_confirm.sh <HEAD 전체>
# gen_tv13.sh(B-2026-12-15-72)와 같은 꼴 — 목록만 sealed/confirm_v1.defs.txt, 출력은 baselines/confirm/cases_confirm_v1, 고정 판 점검은 pre_gen_confirm.py.
set -euo pipefail
COMMIT="$1"
RL=evaluation/reviews/runlogs/B-2026-12-15-76
PY="$PWD/.venv/Scripts/python.exe"
C=evaluation/baselines/confirm
[ -e evaluation/baselines/harness/results/exec/confirm_v1.jsonl ] && { echo "confirm_v1.jsonl 이 이미 있다"; exit 1; }
PYTHONIOENCODING=utf-8 "$PY" "$RL/pre_gen_confirm.py" --commit "$COMMIT" > "$RL/pre_gen.out"
sha256sum evaluation/baselines/harness/{case_v2.py,common.py,exec_record.py,inject_v2.py,run_exec_v2.py,stop_causes.py} > "$RL/harness.sha256"
mkdir -p "$C"
date '+%H:%M:%S' > "$C/cases_confirm_v1.gen.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc IQDEBUG_GEN_FUNC_TIMEOUT=1200 "$PY" evaluation/Dataset/gen_cases.py --boundary \
  --defs evaluation/baselines/sealed/confirm_v1.defs.txt --out "$C/cases_confirm_v1" --commit "$COMMIT" --timeout 1800 > "$C/cases_confirm_v1.gen.log" 2>&1
rc=$?
set -e
{ echo "exit $rc"; date '+%H:%M:%S'; } > "$C/cases_confirm_v1.gen.end"
[ $rc -eq 0 ] || { echo "생성 실패 exit $rc"; exit $rc; }
sha256sum "$C/cases_confirm_v1/manifest.json" > "$RL/manifest.sha256"
PYTHONIOENCODING=utf-8 "$PY" "$RL/slot_check_report.py" "$C/cases_confirm_v1" > "$RL/slot_check.out"
