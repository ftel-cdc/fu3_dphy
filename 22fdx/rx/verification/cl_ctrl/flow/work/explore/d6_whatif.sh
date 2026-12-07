#!/bin/bash
# Phase 5 of cl_ctrl, finding at decision D6 (which aborted requests invert sts_abort_tgl): a diagnostic,
# never a change of the RTL. A scratch copy of the RTL in work/explore/d6_whatif/ (not imported) has its one
# line that computes the abort event restricted to the aborted HS request (CL_HS_RQST left for CL_WAIT), the
# reading of D6; everything else (packages, adapter, checker, bench, tests, VCS options of verif.mk) is that of
# the root. If the 13 tests then pass with 0 scoreboard errors and 0 assertion failures, every failure of the
# regression on the real RTL comes from that one line. src/rtl/ is only read (its sha256 is printed before and
# after). Run from the design root:  bash work/explore/d6_whatif.sh > work/explore/d6_whatif.log 2>&1
# Ran on 2026-12-07 on the RTL before the fix (sha256 31dec311, see its log); since the fix of that day the line
# no longer exists and the script stops with exit 2. work/explore/d6_before.sh reproduces the failures from git.
set -u
ROOT=$(pwd)
D=$ROOT/work/explore/d6_whatif
RTL=src/rtl/m_ftel_dphy_rx_cl_ctrl.sv
OLD='  assign w_abort = (w_state_nxt == CL_WAIT) && (reg_state != CL_WAIT);'
NEW='  assign w_abort = (w_state_nxt == CL_WAIT) && (reg_state == CL_HS_RQST);'
VCS="${VCS_HOME:-/opt/synopsys/vcs/X-2025.06}/bin/vcs -full64"
rm -rf "$D" && mkdir -p "$D/rtl"
echo "sha256 before: $(sha256sum $RTL)"
n=$(grep -cxF "$OLD" $RTL)
echo "lines equal to the abort event of the RTL: $n (must be 1)"
[ "$n" = 1 ] || exit 2
python3 -c 'import sys; o, n, s, d = sys.argv[1:]; t = open(s).read(); open(d, "w").write(t.replace(o + "\n", n + "\n"))' \
    "$OLD" "$NEW" $RTL "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv"
echo "diff of the scratch copy against the RTL:"
diff $RTL "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv"
printf '%s\n' src/reuse/ftel_dphy_rx_config_pkg.sv src/reuse/ftel_dphy_rx_pkg.sv "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv" > "$D/filelist.f"
$VCS -sverilog -timescale=1ns/1ps -assert enable_diag +lint=TFIPC-L -noIncrComp -f "$D/filelist.f" \
    -f src/verification/filelist_adapter.f -f src/sva/filelist_sva.f -f src/tb/filelist_tb.f -top tb_cl_ctrl \
    -Mdir="$D/csrc" -o "$D/simv" -l "$D/compile.log" > /dev/null 2>&1
echo "compile exit $?, Error lines $(grep -c '^Error-' $D/compile.log)"
fail=0
for t in tc_001 tc_002 tc_003 tc_004 tc_005 tc_006 tc_007 tc_008 tc_009 tc_010 tc_011 tc_012 tc_013 ; do
    "$D/simv" +TC=$t +ntb_random_seed=1 -l "$D/$t.log" > /dev/null 2>&1 ; rc=$?
    r=$(grep -E '^RESULT' "$D/$t.log" | head -1)
    echo "$t exit $rc $r"
    case "$r" in "RESULT: ALL PASS"*) [ $rc = 0 ] || fail=1 ;; *) fail=1 ;; esac
done
echo "sha256 after:  $(sha256sum $RTL)"
echo "d6_whatif: $([ $fail = 0 ] && echo 'every test passes with the abort event of D6' || echo 'a test still fails')"
