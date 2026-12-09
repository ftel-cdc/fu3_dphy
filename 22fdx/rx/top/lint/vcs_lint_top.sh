#!/usr/bin/env bash
# VCS lint of the macro top (rtl_rule L1 form, as 22fdx/rx/digital/sim/vcs_lint.sh).
# run <name> <top> [vcs options...]; one VCS job at a time.
set -o pipefail
command -v vcs > /dev/null || { echo "vcs_lint_top.sh: vcs not on PATH" >&2; exit 3; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
export DPHY_RX_TOP_PATH="${DPHY_RX_TOP_PATH:-$(cd "$HERE/.." && pwd -P)}"
export DPHY_RX_PATH="${DPHY_RX_PATH:-$(cd "$DPHY_RX_TOP_PATH/../digital" && pwd -P)}"
[ -f "$DPHY_RX_TOP_PATH/.env" ] && { set -a; . "$DPHY_RX_TOP_PATH/.env"; set +a; }
bash "$DPHY_RX_TOP_PATH/local/gen_pad_cell.sh" > /dev/null 2>&1 || true
OUT="$HERE/work"
mkdir -p "$OUT"
L="$DPHY_RX_TOP_PATH/logical"
run() {
  local name="$1" top="$2"; shift 2
  local dir="$OUT/$name" log="$OUT/$name.log"
  rm -rf "$dir"; mkdir -p "$dir"
  ( cd "$dir" && vcs -full64 -sverilog -q -noIncrComp +lint=all,noVCDE -top "$top" "$@" \
      -Mdir="$dir/csrc" -o "$dir/simv" ) > "$log" 2>&1
  local rc=$?
  local e w l
  e=$(grep -c '^Error-\[' "$log"); w=$(grep -c '^Warning-\[' "$log"); l=$(grep -c '^Lint-\[' "$log")
  echo "$name rc=$rc errors=$e warnings=$w lint=$l"
}
CORE_SRC=(-f "$DPHY_RX_PATH/logical/filelist_rtl.f" -f "$DPHY_RX_PATH/logical/filelist_cfg_status.f" "$L/ftel_dphy_rx_top_pkg.sv")
case "${1:-all}" in
  modules)
    run mod_top_pkg   ftel_dphy_rx_top_pkg         "$L/ftel_dphy_rx_top_pkg.sv"
    run mod_clk_div   m_ftel_dphy_rx_top_clk_div   "${CORE_SRC[@]}" "$L/m_ftel_dphy_rx_top_clk_div.sv"
    run mod_afe_pair  m_ftel_dphy_rx_top_afe_pair  "$L/m_ftel_dphy_rx_top_afe_core.sv" "$L/m_ftel_dphy_rx_top_afe_pair.sv"
    run mod_spi       m_ftel_dphy_rx_top_spi       "${CORE_SRC[@]}" "$L/m_ftel_dphy_rx_top_spi.sv"
    run mod_regs      m_ftel_dphy_rx_top_regs      "${CORE_SRC[@]}" "$L/m_ftel_dphy_rx_top_regs.sv"
    run mod_gpio_out  m_ftel_dphy_rx_top_gpio_out  "${CORE_SRC[@]}" "$L/m_ftel_dphy_rx_top_gpio_out.sv"
    ;;
  sim)
    # simulation and lint view: filelist_sim.f plus the placeholder as the stand-in of the bench model
    run wrap_sim m_ftel_dphy_rx_top_wrap "$L/m_ftel_dphy_rx_top_afe_core.sv" -f "$L/filelist_sim.f"
    ;;
  sim_notice)
    run wrap_sim_notice m_ftel_dphy_rx_top_wrap -notice "$L/m_ftel_dphy_rx_top_afe_core.sv" -f "$L/filelist_sim.f"
    ;;
  signoff_model)
    # sign-off view through the PD filelist; pad cell from its Verilog model (lint only), SoC clock
    # cell from a scratch stub library
    LIB_PATH="$HERE/stub_lib" run wrap_signoff_model m_ftel_dphy_rx_top_wrap +define+FTEL_SIGNOFF \
      -v "$FTEL_PAD_ANA_MODEL" -f "$L/filelist.f"
    ;;
  signoff_stub)
    LIB_PATH="$HERE/stub_lib" run wrap_signoff_stub m_ftel_dphy_rx_top_wrap +define+FTEL_SIGNOFF \
      -f "$L/filelist.f" "$HERE/stub_pad/pad_stub.sv"
    ;;
esac
