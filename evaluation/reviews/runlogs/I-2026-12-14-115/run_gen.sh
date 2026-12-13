#!/bin/sh
# I-115 — d2-b.12 실측 범위: t1b 150·파일럿 100 을 새 판으로 생성(옛 판 = cases_tuning_v1b·Dataset/cases_b11). 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-14-115
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
C="$(git rev-parse HEAD)+dirty"
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_t1b.txt --out $D/cases_t1b_b12 --commit "$C" > $D/gen_t1b_b12.log 2>&1; echo "t1b rc=$?" > $D/run_gen.status
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out $D/cases_pilot_b12 --commit "$C" > $D/gen_pilot_b12.log 2>&1; echo "pilot rc=$?" >> $D/run_gen.status
echo done >> $D/run_gen.status
