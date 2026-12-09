#!/usr/bin/env bash
#-------------------------------------------------------------------------------
# Bench of the DPHY-RX macro: regression, one VCS job at a time (shared machine).
#
#   regress.sh [seed] [test ...]
#
# MODE=rtl|standin as for run.sh. Without tests: the list below (priority order of the bench task).
# Summary: work/<mode>/regress_<date-time>.txt, one line per test, and a total.
#-------------------------------------------------------------------------------
set -u
TB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
seed=${1:-1}
shift || true
if [ $# -gt 0 ]; then
  tests="$*"
else
  tests="smoke_orig v3 v1 v2 v7 v4_400_4 v4_200_4 v4_80_4 v4_400_2 v4_400_1 v4_200_2 v4_200_1 v4_80_2 v4_80_1 v6 v5 ev v4map_400_4 v4map_80_2"
fi
if [ -z "${MODE:-}" ]; then
  if [ -f "$TB/../logical/filelist_sim.f" ]; then MODE=rtl; else MODE=standin; fi
fi
export MODE
mkdir -p "$TB/work/$MODE"
sum=$TB/work/$MODE/regress_$(date +%Y%m%d-%H%M%S).txt
pass=0; fail=0
echo "regression $MODE seed $seed: $tests" | tee "$sum"
for t in $tests; do
  start=$(date +%s)
  line=$("$TB/run.sh" "$t" "$seed")
  rc=$?
  end=$(date +%s)
  echo "$line ($((end - start)) s)" | tee -a "$sum"
  if [ $rc = 0 ]; then pass=$((pass + 1)); else fail=$((fail + 1)); fi
  [ $rc = 2 ] && [ "$t" != smoke_orig ] && { echo "build error: stop" | tee -a "$sum"; break; }
done
echo "TOTAL $MODE: $pass PASS, $fail FAIL" | tee -a "$sum"
[ $fail = 0 ]
