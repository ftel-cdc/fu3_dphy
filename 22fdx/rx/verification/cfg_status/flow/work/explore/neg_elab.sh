#!/usr/bin/env bash
# Negative elaboration of Phase 5 (contract disposition of REQ-030, REQ-393, REQ-419): an illegal value of
# PARA_NUM_LANES, PARA_CNT_WIDTH or PARA_LANE_SEL_W must make elaboration fail. The RTL is elaborated through
# the adapter cfg_status_dut as the top, the parameters set with -pvalue. Three legal sets are the controls:
# they must elaborate, so a failure of the illegal sets is not a failure of the script itself.
# Usage (from the design root, after source work/flow_env.sh): bash work/explore/neg_elab.sh
# Output: work/explore/neg_elab/<set>.log and work/explore/neg_elab/summary.txt; exit 0 when every set is
# as expected.
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$ROOT/work/explore/neg_elab
VCS=${VCS:-vcs}
mkdir -p "$OUT"
# set name, expected result, REQ, N, W, SEL_W
SETS="
OK_4_8_2   pass -       4 8 2
OK_2_3_1   pass -       2 3 1
OK_1_1_1   pass -       1 1 1
BAD_N3     fail REQ-030 3 8 2
BAD_N8     fail REQ-030 8 8 2
BAD_W0     fail REQ-393 4 0 2
BAD_W9     fail REQ-393 4 9 2
BAD_SEL4_1 fail REQ-419 4 8 1
BAD_SEL2_2 fail REQ-419 2 8 2
BAD_SEL1_2 fail REQ-419 1 8 2
"
bad=0
printf "%-11s %-6s %-8s %3s %4s %6s %8s %s\n" set expect req rc fatal Error- result first_message > "$OUT/summary.txt"
while read -r name expect req n w s; do
    [ -z "$name" ] && continue
    cd "$ROOT" && $VCS -sverilog -timescale=1ns/1ps -noIncrComp -f src/rtl/filelist.f \
        -f src/verification/filelist_adapter.f -top cfg_status_dut \
        -pvalue+cfg_status_dut.PARA_NUM_LANES=$n -pvalue+cfg_status_dut.PARA_CNT_WIDTH=$w \
        -pvalue+cfg_status_dut.PARA_LANE_SEL_W=$s \
        -Mdir="$OUT/$name.csrc" -o "$OUT/$name.simv" -l "$OUT/$name.log" > /dev/null 2>&1
    rc=$?
    nf=$(grep -c 'Error-\[FEST\]' "$OUT/$name.log")    # $fatal elaboration system task
    ne=$(grep -c 'Error-\[' "$OUT/$name.log")
    msg=$(grep -m1 -A2 -E 'Fatal|Error-\[' "$OUT/$name.log" | tr -s ' \n' ' ' | cut -c1-120)
    if [ "$expect" = pass ]; then ok=$([ $rc -eq 0 ] && [ $ne -eq 0 ] && echo PASS || echo FAIL)
    else ok=$([ $rc -ne 0 ] && echo PASS || echo FAIL); fi
    [ "$ok" = PASS ] || bad=1
    printf "%-11s %-6s %-8s %3s %4s %6s %8s %s\n" "$name" "$expect" "$req" "$rc" "$nf" "$ne" "$ok" "$msg" >> "$OUT/summary.txt"
    rm -rf "$OUT/$name.csrc" "$OUT/$name.simv" "$OUT/$name.simv.daidir"
done <<< "$SETS"
cat "$OUT/summary.txt"
exit $bad
