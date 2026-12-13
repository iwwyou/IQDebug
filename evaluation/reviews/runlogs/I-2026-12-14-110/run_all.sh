#!/bin/sh
# I-110 — d2-b.11(z3 결함 수정 넷): 정적 집계(run_scan.py 묶음, 정순·역순) → 옛·새 비교 → 생성기 관련 회귀 5 → 파일럿 100(Dataset/cases_b11, cases_b10 은 남김) → 요약. 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-14-110
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
: > $D/regress/summary.txt
.venv/Scripts/python.exe $D/run_scan.py > $D/run_scan.out 2>&1; echo "scan rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe $D/compare_static.py > $D/compare_static.out 2>&1; echo "compare rc=$?" >> $D/regress/summary.txt
for t in $(cat $D/regress/tests.txt); do
  .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/regress/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/regress/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/regress/summary.txt
done
C="$(git rev-parse HEAD)+dirty"
rm -rf evaluation/Dataset/cases_b11
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out evaluation/Dataset/cases_b11 --commit "$C" > $D/gen_pilot100.log 2>&1; echo "gen100 rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe $D/summarize_z3.py > $D/summarize_z3.log 2>&1; echo "summary rc=$?" >> $D/regress/summary.txt
echo done >> $D/regress/summary.txt
