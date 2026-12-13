#!/bin/sh
# I-64 회귀 54 — 저장소 루트에서 sh evaluation/reviews/runlogs/I-2026-12-12-64/run_regress.sh
D=evaluation/reviews/runlogs/I-2026-12-12-64
: > $D/summary.txt
for t in $(sed -n 's/^\([a-z_0-9]*\) rc=.*/\1/p' evaluation/reviews/runlogs/I-2026-12-12-33/summary.txt) test_yul_static; do
  PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/summary.txt
done
echo done >> $D/summary.txt
