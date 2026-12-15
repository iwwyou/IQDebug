#!/usr/bin/env bash
# B-2026-12-15-21 정적 슬롯 점검 재sweep 실행(신호를 받은 뒤에만). 명령은 B-2026-12-14-49 3 과 같고 출력 이름만 새로 준다.
# usage (저장소 뿌리에서): bash evaluation/reviews/runlogs/B-2026-12-15-21/run_sweep.sh <AUDIT판(예 v7)> <HEAD 앞자리> <기록 폴더(예 evaluation/reviews/runlogs/B-2026-12-15-NN)>
# (B-2026-12-15-23) 넷째 인자 <이름 꼬리>(선택): AUDIT 판이 그대로일 때 옛 출력과 이름이 겹치지 않게 한다. 예 v6 + _b16 → slot_audit_v6_b16_sweep.json
set -euo pipefail
VER="$1"; COMMIT="$2"; RL="$3"; TAG="${4:-}"
OUT="evaluation/baselines/sealed/slot_audit_${VER}${TAG}_sweep.json"
PY=.venv/Scripts/python.exe
mkdir -p "$RL"
# 1) 사전 점검: 실패하면 여기서 멈춘다(set -e)
PYTHONIOENCODING=utf-8 "$PY" evaluation/reviews/runlogs/B-2026-12-15-21/pre_check.py --out "$OUT" --commit "$COMMIT" > "$RL/pre_check.out"
# 2) slot_audit.py 의 AUDIT_VERSION 이 인자와 같아야 한다
grep -q "\"audit_version\": \"$VER\"" "$RL/pre_check.out" || { echo "AUDIT_VERSION 이 $VER 가 아니다"; exit 1; }
# 3) 실행(B-2026-12-14-49 와 같은 명령)
date '+%H:%M:%S' > "$RL/run_slot_audit.start"
set +e
PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc "$PY" evaluation/Dataset/slot_audit.py \
  --defs evaluation/baselines/sealed/sweep_defs_v1.txt --out "$OUT" > "$RL/run_slot_audit.stdout" 2>&1
rc=$?
set -e
echo "exit $rc" >> "$RL/run_slot_audit.stdout"
date '+%H:%M:%S' > "$RL/run_slot_audit.end"
[ $rc -eq 0 ] && sha256sum "$OUT" > "$RL/out.sha256"
exit $rc
