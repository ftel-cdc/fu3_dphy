#!/usr/bin/env bash
#-------------------------------------------------------------------------------
# Bench of the DPHY-RX macro: self-test of the checks. Each line builds the STAND-IN (never the design)
# with one fault, runs the test that should see it, and expects FAIL. Prints one line per fault and a total;
# exit 0 when every fault is caught. One VCS job at a time.
#-------------------------------------------------------------------------------
set -u
TB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
caught=0; missed=0
run_mut() {   # <tag> <vcs option> <test> <what>
  local tag=$1 opt=$2 tst=$3 what=$4 line
  line=$(MODE=standin BUILD_TAG=mut_$tag VCS_EXTRA="$opt" "$TB/run.sh" "$tst" 1)
  case "$line" in
    *" FAIL "*) caught=$((caught + 1)); echo "CAUGHT  $tag ($what) by $tst" ;;
    *)          missed=$((missed + 1)); echo "MISSED  $tag ($what) by $tst: $line" ;;
  esac
}
run_mut code      "+define+SB_MUT_CODE"          v4_400_4 "code 101 given as 100 (Table 4-3)"
run_mut lpbit     "+define+SB_MUT_LPBIT"         v3       "trigger bits 0/1 swapped on the data pins (Table 4-4)"
run_mut data      "+define+SB_MUT_DATA"          v4_80_4  "byte bit-reversed on lane 2"
run_mut stop      "+define+SB_MUT_STOP"          v4_400_4 "Stop pin inverted"
run_mut w1c       "+define+SB_MUT_W1C"           v1       "RW1C clears every flag"
run_mut unmapped  "+define+SB_MUT_UNMAPPED"      v1       "address without a register reads non-zero"
run_mut cut       "+define+SB_MUT_CUT"           v2       "write issued after 39 bits"
run_mut miso      "+define+SB_MUT_MISO"          v2       "MISO one bit late"
run_mut oe        "+define+SB_MUT_OE"            v2       "MISO_OE 4 core_clk cycles late"
run_mut gate_en   "+define+SB_MUT_GATE_EN"       v7       "forwarded clock not stopped by gpio_out_en"
run_mut glitch    "+define+SB_MUT_GATE_GLITCH"   v7       "clock gate without latch"
run_mut evt       "+define+SB_MUT_EVT"           v5       "SoT sync error of lane 1 not counted"
run_mut phyrstcfg "+define+SB_MUT_PHYRST_CFG"    v6       "PHY reset clears the configuration"
run_mut rst32     "-pvalue+tb_top.u_dut.u_top_regs.PARA_PHY_RST_CYCLES=32"  v6 "PHY reset of 32 cycles"
run_mut rst128    "-pvalue+tb_top.u_dut.u_top_regs.PARA_PHY_RST_CYCLES=128" v6 "PHY reset of 128 cycles"
echo "SELFTEST: $caught caught, $missed missed"
[ $missed = 0 ]
