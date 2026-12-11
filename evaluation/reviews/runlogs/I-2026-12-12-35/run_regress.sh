#!/bin/sh
# I-35 회귀 — 저장소 루트에서 sh evaluation/reviews/runlogs/I-2026-12-12-35/run_regress.sh
D=evaluation/reviews/runlogs/I-2026-12-12-35
: > $D/summary.txt
for t in $(sed -n 's/^\([a-z_0-9]*\) rc=.*/\1/p' evaluation/reviews/runlogs/I-2026-12-12-33/summary.txt); do
  PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/$t.py > $D/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/summary.txt
done
echo done >> $D/summary.txt
