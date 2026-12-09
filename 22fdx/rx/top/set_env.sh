#!/bin/bash
# Environment of 22fdx/rx/top, the DPHY-RX macro. Source it: . 22fdx/rx/top/set_env.sh
# Exports DPHY_RX_TOP_PATH = the folder of this script and DPHY_RX_PATH = the receiver core (../digital), which the
# filelists of the macro read; writes local/ftel_pad_cell.vh from .env when .env exists (sign-off view only).
_dphy_rx_top_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)" || return 1
for _f in logical/filelist.f logical/filelist_rtl.f logical/filelist_sim.f logical/m_ftel_dphy_rx_top_wrap.sv sdc/constraint.sdc; do
  [[ -e "$_dphy_rx_top_dir/$_f" ]] || { echo "set_env.sh: $_dphy_rx_top_dir/$_f not found" >&2; unset _f _dphy_rx_top_dir; return 1; }
done
export DPHY_RX_TOP_PATH="$_dphy_rx_top_dir"
export DPHY_RX_PATH="$(cd "$_dphy_rx_top_dir/../digital" && pwd -P)"
if [[ -f "$DPHY_RX_TOP_PATH/.env" ]]; then
  bash "$DPHY_RX_TOP_PATH/local/gen_pad_cell.sh" > /dev/null || echo "set_env.sh: WARNING: local/gen_pad_cell.sh failed" >&2
else
  echo "set_env.sh: WARNING: no .env (copy .env.example): the sign-off view (FTEL_SIGNOFF) has no pad cell name" >&2
fi
echo "DPHY_RX_TOP_PATH  = $DPHY_RX_TOP_PATH"
echo "DPHY_RX_PATH      = $DPHY_RX_PATH"
unset _f _dphy_rx_top_dir
