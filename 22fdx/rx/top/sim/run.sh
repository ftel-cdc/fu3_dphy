#!/usr/bin/env bash
#-------------------------------------------------------------------------------
# Bench of the DPHY-RX macro m_ftel_dphy_rx_top_wrap (HAS top v0.5): compile and run one test on VCS.
#
#   run.sh <test> [seed]
#
# Tests: v1 v2 v3 v5 v6 v7 ev (400 Mb/s, 4 lanes), v4_<rate>_<lanes> (e.g. v4_400_4, v4_80_1),
# v4map_<rate>_<lanes> (V4 with a reversed lane map), smoke_orig
# (the original TN1 line generator and AFE model alone, no design).
# Environment:
#   MODE=rtl|standin   rtl: the design through top/logical/filelist_sim.f (default when it exists);
#                      standin: the bench's own stand-in of the macro (sim/standin) around the receiver core
#   PLUS="+X=1 ..."    extra plusargs (e.g. +VERBOSE=1 +LENS=1,2,3)
#   RECOMPILE=1        compile even if the build is up to date
#   WAVES=1            build with debug access and dump a VPD of the run (work/<mode>/<test>_s<seed>.vpd)
#   BUILD_TAG=<tag> VCS_EXTRA="<vcs options>"   a separate build work/<mode>_<tag> (bench self-tests on the
#                      stand-in, e.g. VCS_EXTRA="-pvalue+tb_top.u_dut.u_top_regs.PARA_PHY_RST_CYCLES=32")
# Logs: work/<mode>/compile.log, work/<mode>/<test>_s<seed>.log; the last line of a run log is
# "TB RESULT <test> PASS|FAIL (...)". Exit code 0 only on PASS.
#-------------------------------------------------------------------------------
set -u
TB="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# the macro folder (22fdx/rx/top) and the receiver core (22fdx/rx/digital), from this folder
export DPHY_RX_TOP_PATH="${DPHY_RX_TOP_PATH:-$(cd "$TB/.." && pwd -P)}"
export DPHY_RX_PATH="${DPHY_RX_PATH:-$(cd "$DPHY_RX_TOP_PATH/../digital" && pwd -P)}"
RTL=$DPHY_RX_TOP_PATH/logical
EXP1=$DPHY_RX_PATH/fpga/exp1

test=${1:?usage: run.sh <test> [seed]}
seed=${2:-1}
if [ -z "${MODE:-}" ]; then
  if [ -f "$RTL/filelist_sim.f" ]; then MODE=rtl; else MODE=standin; fi
fi
W=$TB/work/$MODE${BUILD_TAG:+_$BUILD_TAG}
mkdir -p "$W"

TBFILES="$TB/afe_core_model.sv $TB/dphy_line_gen.sv $TB/spi_bfm.sv $TB/gpio_dec.sv $TB/tb_top.sv"
VCSOPT="-full64 -sverilog -timescale=1ns/1ps +lint=TFIPC-L -Mdir=$W/csrc -o $W/simv -l $W/compile.log"
[ "${WAVES:-0}" = 1 ] && VCSOPT="$VCSOPT -debug_access+all"
# VCS_EXTRA (with BUILD_TAG, a build of its own): e.g. a parameter of the stand-in for a bench self-test
VCSOPT="$VCSOPT ${VCS_EXTRA:-}"

if [ "$test" = smoke_orig ]; then
  mkdir -p "$TB/work/orig_smoke"
  cd "$TB/work/orig_smoke" || exit 2
  vcs -full64 -sverilog -timescale=1ns/1ps -l compile.log -o simv -Mdir=csrc \
      "$EXP1/dphy_line_gen.sv" "$EXP1/afe_model.sv" "$TB/tb_orig_smoke.sv" -top tb_orig_smoke > /dev/null 2>&1 \
    || { echo "smoke_orig: compile FAILED, see $TB/work/orig_smoke/compile.log"; exit 2; }
  ./simv -l "s$seed.log" +ntb_random_seed=$seed +vcs+lic+wait > /dev/null 2>&1
  r=$(grep -E "^SMOKE (PASS|FAIL)" "s$seed.log" | tail -1)
  echo "TB RESULT smoke_orig ${r#SMOKE } (log $TB/work/orig_smoke/s$seed.log)"
  [ "$r" = "SMOKE PASS" ]
  exit $?
fi

case "$MODE" in
  standin) DESIGN="-f $DPHY_RX_PATH/logical/filelist_rtl.f $TB/standin/standin_top.sv" ;;
  rtl)
    [ -f "$RTL/filelist_sim.f" ] || { echo "no $RTL/filelist_sim.f yet: use MODE=standin"; exit 2; }
    DESIGN="-f $RTL/filelist_sim.f"
    ;;
  *) echo "MODE=$MODE: expected rtl or standin"; exit 2 ;;
esac

need=0
[ -x "$W/simv" ] || need=1
[ "${RECOMPILE:-0}" = 1 ] && need=1
if [ $need = 0 ]; then
  for f in $TBFILES $TB/standin/standin_top.sv $RTL/filelist_sim.f; do
    [ -f "$f" ] && [ "$f" -nt "$W/simv" ] && need=1
  done
  if [ "$MODE" = rtl ]; then
    # files of the design file list (paths only; with $VAR expanded)
    for f in $(grep -vE '^\s*(//|#|\+|-)' "$RTL/filelist_sim.f" | envsubst 2>/dev/null); do
      [ -f "$f" ] && [ "$f" -nt "$W/simv" ] && need=1
    done
  fi
fi
if [ $need = 1 ]; then
  echo "compile ($MODE) ..."
  # shellcheck disable=SC2086
  if ! vcs $VCSOPT $DESIGN $TBFILES -top tb_top > /dev/null 2>&1; then
    # the design file list may not pull in the receiver core: add its file list once (task rule)
    if [ "$MODE" = rtl ] && grep -q "m_ftel_dphy_rx_wrap" "$W/compile.log" && grep -qE "Error-\[(URMI|UMD)\]|undefined|not defined" "$W/compile.log"; then
      echo "compile again with -f \$DPHY_RX_PATH/logical/filelist_rtl.f (receiver core) ..."
      DESIGN="$DESIGN -f $DPHY_RX_PATH/logical/filelist_rtl.f"
      echo "$DESIGN" > "$W/design_args.txt"
      vcs $VCSOPT $DESIGN $TBFILES -top tb_top > /dev/null 2>&1
    fi
    if ! grep -q "^CPU time" "$W/compile.log" || [ ! -x "$W/simv" ]; then
      echo "compile FAILED: $W/compile.log"
      grep -E "^(Error|Warning)-" -A3 "$W/compile.log" | head -40
      exit 2
    fi
  fi
fi

args="+TEST=${test%%_*}"
rate=400; lanes=4
case "$test" in
  v4_*)    rate=$(echo "$test" | cut -d_ -f2); lanes=$(echo "$test" | cut -d_ -f3); args="+TEST=v4" ;;
  v4map_*) rate=$(echo "$test" | cut -d_ -f2); lanes=$(echo "$test" | cut -d_ -f3); args="+TEST=v4 +MAP=1" ;;
esac
cfg=$(cd "$EXP1" && python3 cfg_for_rate.py "$rate") || { echo "cfg_for_rate.py $rate failed"; exit 2; }
args="$args +RATE=$rate +LANES=$lanes $cfg"
log=$W/${test}_s$seed.log
WV=""
if [ "${WAVES:-0}" = 1 ]; then
  echo "dump -file $W/${test}_s$seed.vpd -type VPD; dump -add tb_top -depth 0; run; quit" > "$W/waves.tcl"
  WV="-ucli -do $W/waves.tcl"
fi
# shellcheck disable=SC2086
# +vcs+lic+wait: on a shared machine simv queues for its runtime license instead of exiting 255 (2026-12-09)
"$W/simv" $args +ntb_random_seed=$seed +vcs+lic+wait ${PLUS:-} $WV -l "$log" > /dev/null 2>&1
r=$(grep -E "^TB RESULT" "$log" | tail -1)
[ -z "$r" ] && r="TB RESULT $test FAIL (no result line: crash or fatal, see log)"
echo "$r [$MODE, seed $seed, $args] $log"
case "$r" in *" PASS "*) exit 0 ;; *) exit 1 ;; esac
