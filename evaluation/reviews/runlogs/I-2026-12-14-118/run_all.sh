#!/bin/sh
# I-118: 회귀 → 0 대안을 쓴 5 케이스 다시 생성(I-116 b13 과 같은지) → 정적 꼴 수. 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-14-118
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
.venv/Scripts/python.exe temp/test_gen_cases.py > $D/test_gen_cases_1.log 2>&1; echo "test_gen_cases rc=$?" > $D/run_all.status
for t in test_gen_cap test_key_rewrite test_slot_audit test_dataset_regressions; do
  .venv/Scripts/python.exe temp/$t.py > $D/regress/$t.log 2>&1; echo "$t rc=$? FAIL=$(grep -c 'FAIL' $D/regress/$t.log)" >> $D/run_all.status
done
C="$(git rev-parse HEAD)+dirty"
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_zero5.txt --out $D/cases_zero5 --commit "$C" > $D/gen_zero5.log 2>&1; echo "gen_zero5 rc=$?" >> $D/run_all.status
.venv/Scripts/python.exe $D/run_zero.py > $D/run_zero.out 2>&1; echo "static rc=$?" >> $D/run_all.status
echo all_done >> $D/run_all.status
