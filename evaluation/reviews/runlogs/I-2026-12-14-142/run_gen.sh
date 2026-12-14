#!/bin/sh
# (LOG_impl I-142) t1b 150·파일럿 100 을 d2-b.15 로 직렬 재생성
D=evaluation/reviews/runlogs/I-2026-12-14-142
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
for n in t1b pilot; do
  date "+$n start %H:%M:%S" >> $D/gen.time
  .venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_$n.txt --out $D/cases_${n}_b15 > $D/gen_$n.log 2>&1
  echo "$n rc=$?" >> $D/gen.time
  date "+$n end %H:%M:%S" >> $D/gen.time
done
