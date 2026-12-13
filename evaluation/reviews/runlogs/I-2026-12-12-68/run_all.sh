#!/bin/sh
# I-68 — deps 재빌드 → 회귀 56 → footprint 재확인 → 지문 → 파일럿 재생성(별도 폴더). 저장소 루트에서 sh evaluation/reviews/runlogs/I-2026-12-12-68/run_all.sh
D=evaluation/reviews/runlogs/I-2026-12-12-68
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
.venv/Scripts/python.exe $D/footprint_trace.py "Payment.sol|Payment|663:289:6" "LockingVault.sol|LockingVault|2649:524:4" < /dev/null > $D/footprint_after.log 2>&1
.venv/Scripts/python.exe evaluation/reviews/runlogs/I-2026-12-12-66/check_fingerprint.py < /dev/null > $D/check_fingerprint.log 2>&1
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs evaluation/Dataset/pilot_defs.txt --out evaluation/reviews/runlogs/I-2026-12-12-68/cases_b_new < /dev/null > $D/gen.log 2>&1
echo "gen rc=$?" >> $D/regress/summary.txt
