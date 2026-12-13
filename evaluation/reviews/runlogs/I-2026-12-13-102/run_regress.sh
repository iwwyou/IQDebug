#!/bin/sh
# I-102 — 엔진 수정 2 건(engine_api ireturn_sites 괄호·Engine delete ⊥) 뒤 deps 재빌드(build_deps.log) 다음 회귀 전체(I-75 목록). 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-13-102
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
: > $D/regress/summary.txt
for t in $(cat $D/regress/tests.txt); do
  .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/regress/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/regress/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/regress/summary.txt
done
echo done >> $D/regress/summary.txt
