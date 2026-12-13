#!/bin/sh
# I-66 — deps 재빌드 후 회귀 54 + 새 테스트(test_callee_heap·test_gen_cap). 저장소 루트에서 sh evaluation/reviews/runlogs/I-2026-12-12-66/run_regress.sh
D=evaluation/reviews/runlogs/I-2026-12-12-66
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
.venv/Scripts/python.exe evaluation/Dataset/build_deps.py --jobs 1 < /dev/null > $D/build_deps.log 2>&1
echo "build_deps rc=$?" > $D/regress/summary.txt
for t in $(sed -n 's/^\([a-z_0-9]*\) rc=.*/\1/p' evaluation/reviews/runlogs/I-2026-12-12-33/summary.txt) test_yul_static test_callee_heap test_gen_cap; do
  .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/regress/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/regress/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/regress/summary.txt
done
echo done >> $D/regress/summary.txt
