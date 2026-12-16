#!/bin/sh
# 짧은 차례(LOG_impl I-176) — 고친 엔진을 사본에서만 돌린다. 이 폴더에서는 .venv 와 evaluation/solc 를 읽기만 한다. 직렬.
# 사용: run_turn.sh <사본> <forge.exe> <결과 폴더> [rest]   rest 를 주면 의존성 빌드가 필요 없는 temp/test_*.py 까지
W=$1; FORGE=$2; OUT=$3; R=C:/Users/isjeon/PycharmProjects/pythonProject/IQDebug; PY=$R/.venv/Scripts/python.exe
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 IQDEBUG_SOLC_DIR=$R/evaluation/solc IQDEBUG_ROOT=$W
mkdir -p $OUT; cd $W || exit 1
$PY -c "import sys; sys.path.insert(0,'.'); from Dependencies.registry import engine_fingerprint as f; import engine_api; print(f()[:12], engine_api.__file__)" | tee $OUT/which.txt
for t in test_cond_calls test_callee_paths; do timeout 300 $PY temp/$t.py > $OUT/$t.out 2>&1; echo "$t rc=$? $(tail -1 $OUT/$t.out)"; done
if [ -x "$FORGE" ]; then
  rm -rf $OUT/forge; mkdir -p $OUT/forge; $PY temp/test_cond_calls.py --forge $OUT/forge
  printf '[profile.default]\nsrc = "src"\ntest = "test"\nsolc = "%s"\nevm_version = "cancun"\n' "$R/evaluation/solc/solc-0.8.38.exe" > $OUT/forge/foundry.toml
  (cd $OUT/forge && timeout 300 $FORGE test -vv > ../forge.out 2>&1); echo "forge rc=$?"
  timeout 300 $PY temp/test_cond_calls.py --evm $OUT/forge.out > $OUT/test_cond_calls_evm.out 2>&1; echo "evm rc=$? $(tail -1 $OUT/test_cond_calls_evm.out)"
fi
[ "$4" = rest ] || exit 0
for f in temp/test_*.py; do n=$(basename $f .py)
  case $n in test_cond_calls|test_callee_paths|test_http|test_vault|test_slot_roundtrip) continue;; esac
  if grep -qE "evaluation/Dataset|f0_measure|gen_cases|\"evaluation\"|'evaluation'" $f; then echo "$n SKIP(데이터셋·빌드 필요)"; continue; fi
  timeout 240 $PY $f > $OUT/$n.out 2>&1; echo "$n rc=$?"
done | tee $OUT/_rest.txt
