#!/bin/sh
# I-120 — d2-b.14 확인(calldata_read·(A) 호출 자리 치환·(B) bool 조건 사슬 callee): 회귀 → 돌연변이 → t1b 150·파일럿 100·tuning_v2 150 새 판 생성(옛 = I-116 cases_t1b_b13·cases_pilot_b13, baseline tuning/cases_tuning_v2) → 비교.
# 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-14-120
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
.venv/Scripts/python.exe temp/test_gen_cases.py > $D/test_gen_cases_1.log 2>&1; echo "test_gen_cases rc=$?" > $D/run_all.status
for t in test_gen_cap test_key_rewrite test_slot_audit test_dataset_regressions; do
  .venv/Scripts/python.exe temp/$t.py > $D/regress/$t.log 2>&1; echo "$t rc=$? FAIL=$(grep -c 'FAIL' $D/regress/$t.log)" >> $D/run_all.status
done
for m in final novis nothis noyul nosig finalAB noA noB noBskip; do .venv/Scripts/python.exe $D/mut120.py $m >> $D/mut120.log 2>&1; done; echo "mut done" >> $D/run_all.status
C="$(git rev-parse HEAD)+dirty"
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_t1b.txt --out $D/cases_t1b_b14 --commit "$C" > $D/gen_t1b_b14.log 2>&1; echo "t1b rc=$?" >> $D/run_all.status
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out $D/cases_pilot_b14 --commit "$C" > $D/gen_pilot_b14.log 2>&1; echo "pilot rc=$?" >> $D/run_all.status
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_tuning_v2.txt --out $D/cases_tuning_v2_b14 --commit "$C" > $D/gen_tuning_v2_b14.log 2>&1; echo "tuning_v2 rc=$?" >> $D/run_all.status
.venv/Scripts/python.exe $D/compare_gen.py > $D/compare_gen.out 2>&1; echo "compare rc=$?" >> $D/run_all.status
echo all_done >> $D/run_all.status
