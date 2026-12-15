#!/bin/sh
# (LOG_impl I-137, I-144 에서 다시 씀) temp/test_*.py 전부와 smoke 를 직렬로. 사용: sh run_regress.sh <출력 폴더>
OUT=$1
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
: > $OUT/_summary.txt
date '+start %H:%M:%S' > $OUT/_time.txt
for f in temp/test_*.py temp/smoke_engine_api.py; do
  n=$(basename $f .py)
  s=$(date +%s)
  .venv/Scripts/python.exe $f > $OUT/$n.log 2>&1
  rc=$?
  e=$(date +%s)
  echo "$n rc=$rc $((e-s))s" >> $OUT/_summary.txt
done
date '+end %H:%M:%S' >> $OUT/_time.txt
