#!/bin/sh
# I-116 세 번째 묶음(표지 떼기·묶기 키 수정 뒤): 회귀 → t1b·파일럿 생성 → 정적 꼴 수. 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-14-116
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
.venv/Scripts/python.exe temp/test_gen_cases.py > $D/test_gen_cases_4.log 2>&1; echo "test_gen_cases rc=$?" > $D/run_all.status
for t in test_gen_cap test_key_rewrite test_slot_audit test_dataset_regressions; do
  .venv/Scripts/python.exe temp/$t.py > $D/regress/$t.3.log 2>&1; echo "$t rc=$? FAIL=$(grep -c 'FAIL' $D/regress/$t.3.log)" >> $D/run_all.status
done
sh $D/run_gen.sh; cat $D/run_gen.status >> $D/run_all.status
.venv/Scripts/python.exe $D/run_zero.py > $D/run_zero.out 2>&1; echo "static rc=$?" >> $D/run_all.status
echo all_done >> $D/run_all.status
