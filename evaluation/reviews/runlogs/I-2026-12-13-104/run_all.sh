#!/bin/sh
# I-104 — d2-b.9 마지막 코드로: 생성기 관련 회귀 5 → 파일럿 100(Dataset/cases_b9)·35·14 재생성 → 35 기준 실행(baseline 하네스, 작업 폴더 = 이 runlog). 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-13-104
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
: > $D/regress/summary.txt
for t in $(cat $D/regress/tests.txt); do
  .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/regress/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/regress/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/regress/summary.txt
done
C="$(git rev-parse HEAD)+dirty"
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out evaluation/Dataset/cases_b9 --commit "$C" > $D/gen_pilot100.log 2>&1; echo "gen100 rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs35.txt --out $D/cases_b35 --commit "$C" > $D/gen35.log 2>&1; echo "gen35 rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs evaluation/reviews/runlogs/I-2026-12-13-103/defs14.txt --out $D/cases_b14 --commit "$C" > $D/gen14.log 2>&1; echo "gen14 rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe $D/exec/run_base_exec.py $D/cases_b35 $D/defs35.txt $D/exec/new35_I104.jsonl > $D/exec/new35.log 2>&1; echo "exec35 rc=$?" >> $D/regress/summary.txt
echo done >> $D/regress/summary.txt
