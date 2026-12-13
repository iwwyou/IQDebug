#!/bin/sh
# I-106 — d2-b.10(z3 단계, 결정적 상한 rlimit 2e7·호출 4000·z3 메모리 2048 MB, 함수마다 새 z3 문맥, 미구현 internal 호출 빈칸 사유):
#   정적 집계(run_scan.py — 타깃 40 개 묶음 하위 프로세스 직렬, 정순·역순) → 생성기 관련 회귀 5 → 낡은 Dataset/cases_b10 지우고 파일럿 100 생성
#   → 같은 코드로 z3 끄고(IQDEBUG_BP_Z3=0) 다시 생성(runlog) → 요약. 저장소 루트에서 sh 로.
D=evaluation/reviews/runlogs/I-2026-12-13-106
export PYTHONIOENCODING=utf-8 IQDEBUG_SOLC_DIR=evaluation/solc
: > $D/regress/summary.txt
.venv/Scripts/python.exe $D/run_scan.py > $D/run_scan.out 2>&1; echo "scan rc=$?" >> $D/regress/summary.txt
for t in $(cat $D/regress/tests.txt); do
  .venv/Scripts/python.exe temp/$t.py < /dev/null > $D/regress/$t.log 2>&1
  rc=$?
  n=$(grep -c "FAIL" $D/regress/$t.log)
  echo "$t rc=$rc fail_lines=$n" >> $D/regress/summary.txt
done
C="$(git rev-parse HEAD)+dirty"
rm -rf evaluation/Dataset/cases_b10
.venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out evaluation/Dataset/cases_b10 --commit "$C" > $D/gen_pilot100.log 2>&1; echo "gen100 rc=$?" >> $D/regress/summary.txt
rm -rf $D/cases_b10_noz3
IQDEBUG_BP_Z3=0 .venv/Scripts/python.exe evaluation/Dataset/gen_cases.py --boundary --defs $D/defs_pilot100.txt --out $D/cases_b10_noz3 --commit "$C" > $D/gen_pilot100_noz3.log 2>&1; echo "gen100_noz3 rc=$?" >> $D/regress/summary.txt
.venv/Scripts/python.exe $D/summarize_z3.py > $D/summarize_z3.log 2>&1; echo "summary rc=$?" >> $D/regress/summary.txt
echo done >> $D/regress/summary.txt
