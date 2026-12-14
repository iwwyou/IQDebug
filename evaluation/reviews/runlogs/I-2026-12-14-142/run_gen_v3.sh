#!/bin/sh
# (LOG_impl I-142) v3: t1b 150·파일럿 100·CErc20.initialize 를 직렬 재생성
D=evaluation/reviews/runlogs/I-2026-12-14-142
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
for n in t1b pilot cerc20; do
  date "+$n start %H:%M:%S" >> $D/gen_v3.time
  .venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_$n.txt --out $D/cases_${n}_b15v3 > $D/gen_${n}_v3.log 2>&1
  echo "$n rc=$?" >> $D/gen_v3.time
  date "+$n end %H:%M:%S" >> $D/gen_v3.time
done
