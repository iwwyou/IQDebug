#!/bin/sh
# (LOG_impl I-164) 칸 도출 callee 후보 = 해석기 디스패치·문자열 리터럴 고침 뒤: t1b 150·파일럿 100 을 직렬 재생성 (I-142 v3 와 같은 defs·명령)
D=evaluation/reviews/runlogs/I-2026-12-14-164
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
for n in t1b pilot; do
  date "+$n start %H:%M:%S" >> $D/gen.time
  .venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_$n.txt --out $D/cases_${n}_b164 > $D/gen_${n}.log 2>&1
  echo "$n rc=$?" >> $D/gen.time
  date "+$n end %H:%M:%S" >> $D/gen.time
done
