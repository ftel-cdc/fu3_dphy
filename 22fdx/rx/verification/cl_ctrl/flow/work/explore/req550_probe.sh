#!/bin/bash
# Probe of Phase 5 of cl_ctrl for REQ-550 (condition of the Gate 3a delta approved on 2026-12-07): the 13 tests
# at the seeds of the coverage of unit.json (1, 2, 3) on the RTL, adapter, checker and bench of the root, with a
# counter (written below into work/explore/req550/req550_cnt.sv) bound to the adapter. Nothing of src/ is touched;
# the build goes to work/explore/req550/. Prints, per state code of Table 6-3, the edges sampled with en Low and
# LP-11, summed over the tests and the seeds, and the tests that reach each state, then the test results.
# req550_probe.log is the run on the bench before the REQ-550 part of TC-003 (contract revision 0.3, second
# delta of 2026-12-07), req550_probe_after.log the run after it. Run from the design root:
#   bash work/explore/req550_probe.sh > work/explore/req550_probe_after.log 2>&1
set -u
D=work/explore/req550
VCS="${VCS_HOME:-/opt/synopsys/vcs/X-2025.06}/bin/vcs -full64"
TCS="tc_001 tc_002 tc_003 tc_004 tc_005 tc_006 tc_007 tc_008 tc_009 tc_010 tc_011 tc_012 tc_013"
rm -rf "$D" && mkdir -p "$D"
cat > "$D/req550_cnt.sv" <<'SV'
// Probe of Phase 5 of cl_ctrl, REQ-550 (HAS v0.23 §4.4: the hold of a disabled clock lane in CL_INIT takes
// precedence over LP-11), condition of the Gate 3a delta approved on 2026-12-07: measure, without a change of the
// oracle, in which states the tests sample en Low together with LP-11. It is bound to the adapter cl_ctrl_dut and
// reads only its ports. At every rising edge of core_clk out of reset, a sample with en Low and lp_state LP-11 is
// counted in the bin of the state the lane is in (o_sts_state, codes of Table 6-3). The bin of a state other than
// CL_INIT counts the edges where the precedence decides the next state; SVA-005 checks the next state at each.
// Written by work/explore/req550_probe.sh into its build folder; not a file of the flow.
module req550_cnt (
  input logic       i_core_clk,
  input logic       i_core_rst_n,
  input logic       i_en,
  input logic [1:0] i_lp_state,
  input logic [3:0] o_sts_state
);
  int unsigned cnt_both [16];   // en Low and LP-11, per state code
  int unsigned cnt_enlow[16];   // en Low, any line state, per state code (context)
  int unsigned cnt_lp11 [16];   // LP-11 with en High, per state code (context)

  always @(posedge i_core_clk) begin
    if (i_core_rst_n) begin
      if (!i_en && i_lp_state == 2'b11) cnt_both[o_sts_state]++;
      if (!i_en)                         cnt_enlow[o_sts_state]++;
      if ( i_en && i_lp_state == 2'b11) cnt_lp11[o_sts_state]++;
    end
  end

  final begin
    for (int s = 0; s <= 10; s++)
      $display("REQ550 state %0d both %0d enlow %0d lp11_en_high %0d", s, cnt_both[s], cnt_enlow[s], cnt_lp11[s]);
  end
endmodule

bind cl_ctrl_dut req550_cnt u_req550_cnt (.*);
SV
echo "RTL of the root: sha256 $(sha256sum < src/rtl/m_ftel_dphy_rx_cl_ctrl.sv | cut -c1-16)"
$VCS -sverilog -timescale=1ns/1ps -assert enable_diag +lint=TFIPC-L -noIncrComp -f src/rtl/filelist.f \
    -f src/verification/filelist_adapter.f -f src/sva/filelist_sva.f -f src/tb/filelist_tb.f \
    "$D/req550_cnt.sv" -top tb_cl_ctrl -Mdir="$D/csrc" -o "$D/simv" -l "$D/compile.log" > /dev/null 2>&1
echo "compile exit $?, Error lines $(grep -c '^Error-' $D/compile.log)"
for s in 1 2 3 ; do
    for t in $TCS ; do
        "$D/simv" +TC=$t +VEC=work/vectors +ntb_random_seed=$s -l "$D/${t}_s$s.log" > /dev/null 2>&1
        echo "$t seed $s $(grep -E '^RESULT' $D/${t}_s$s.log | head -1)"
    done
done
NAMES=(CL_INIT CL_STOP CL_HS_RQST CL_HS_PRPR CL_HS_TERM CL_HS_CLK CL_HS_END CL_ULPS_RQST CL_ULPS CL_ULPS_EXIT CL_WAIT)
echo
echo "edges with en Low and LP-11, per state (sum of 13 tests x 3 seeds); tests that reach the state"
for st in 0 1 2 3 4 5 6 7 8 9 10 ; do
    sum=$(grep -h "^REQ550 state $st both" $D/*_s?.log | awk '{s+=$5} END {print s+0}')
    who=$(grep -l "^REQ550 state $st both [1-9]" $D/*_s?.log | xargs -r -n1 basename | sed 's/\.log//' | tr '\n' ' ')
    printf "%2d %-13s %8d  %s\n" "$st" "${NAMES[$st]}" "$sum" "$who"
done
