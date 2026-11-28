#!/usr/bin/env bash
#-------------------------------------------------------------------------------
# Copyright (c) 2026 FPT Telecom. All rights reserved.
#
# This source code and the associated design are the proprietary
# and confidential information of FPT Telecom.
# Any unauthorized use, reproduction, or disclosure is strictly prohibited.
#-------------------------------------------------------------------------------
# Author          : Ho Khanh Linh
# Email           : linhhk26@fpt.com
# Created Date    : 2026-11-27
# Description     : Synthesis and equivalence check of ftel_dphy_rx in the PD flow of the SoC workspace, as
#                   the PD team runs it (tests L0-pd-dc and L0-pd-lec of testlist.yaml).
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-11-27   0.1        Ho Khanh Linh Initial creation (PLAN_RENAME_FTEL.md §2).
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
# The PD flow of the SoC workspace ($FU3_WORKSPACE, from verification/.env) as it is: its two launchers
# (hw/asic/fe_work/syn/run.csh for DC, hw/asic/fe_work/lec/run.csh for Formality) copy hw/asic/flow/dc or
# hw/asic/flow/fm into a run folder and start the tool. This script copies those two flow folders into
# verification/work/pd/<stamp>/flow, adds the row of this IP to the table of IPs of each copy (DC
# scripts/user_setup.tcl, LEC scripts/user.tcl) unless the PD flow has one, and runs copies of the two
# launchers pointed at that flow folder. Nothing is written in the SoC workspace. The top is top_module of
# digital/ip_config.yaml.
#
#   run_pd.sh dc     DC with the defaults of the launcher (-no_dft); writes work/pd/latest
#   run_pd.sh lec    Formality rtl_w_preDFT: the RTL read with the sign-off define against the netlist and
#                    the SVF of work/pd/latest
#   run_pd.sh all    both
#
# Pass: DC leaves no unmapped cell (no LINT-61 message, no generic cell in the netlist); Formality reports
# "Verification SUCCEEDED". Exit 0 pass, 1 fail, 3 when the workspace or a tool is missing (N/A).
set -u
mode="${1:-all}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VER="$(dirname "$HERE")"
DIG="$(dirname "$VER")/digital"
WORKPD="$VER/work/pd"

if [[ -z "${FU3_WORKSPACE:-}" && -f "$VER/.env" ]]; then
  FU3_WORKSPACE="$(sed -n 's/^FU3_WORKSPACE=//p' "$VER/.env" | tail -1)"
  FU3_WORKSPACE="${FU3_WORKSPACE/#\~/$HOME}"
fi
if [[ -z "${FU3_WORKSPACE:-}" || ! -d "${FU3_WORKSPACE}/hw/asic/flow/dc" ]]; then
  echo "run_pd: N/A, no SoC workspace (FU3_WORKSPACE in verification/.env)"; exit 3
fi
for t in dc_shell fm_shell csh python3; do
  command -v "$t" > /dev/null || { echo "run_pd: N/A, $t not on PATH"; exit 3; }
done

# Environment of the SoC workspace, then of this IP (DPHY_RX_PATH)
cd "$FU3_WORKSPACE" || exit 3
# shellcheck disable=SC1091
source ./set_env.sh > /dev/null 2>&1
# shellcheck disable=SC1091
source "$DIG/set_env.sh" > /dev/null || { echo "run_pd: digital/set_env.sh failed"; exit 1; }
top="$(sed -n 's/^top_module: *//p' "$DIG/ip_config.yaml")"
soc="$(git -C "$FU3_WORKSPACE" log -1 --format='%h %ad' --date=short 2>/dev/null)"
[[ -n "$top" ]] || { echo "run_pd: no top_module in digital/ip_config.yaml"; exit 1; }

# add_row <table file>: the row of this IP after the last row of the table, unless the table has one
add_row() {
  python3 - "$1" "$top" << 'EOF'
import re, sys
path, top = sys.argv[1], sys.argv[2]
lines = open(path).read().split('\n')
row = re.compile(r'^set +[A-Z0-9_]+_PATH .*\(module_name\)')
if any(re.match(r'^set +DPHY_RX_PATH ', l) for l in lines):
    print(f'table row of DPHY_RX_PATH already in {path.split("/flow/")[-1]}')
    sys.exit(0)
last = max((i for i, l in enumerate(lines) if row.match(l)), default=None)
if last is None:
    sys.exit(f'no table of IPs in {path}')
lines.insert(last + 1, f'set DPHY_RX_PATH            $env(DPHY_RX_PATH)       ; set DPHY_RX(module_name)  "{top}"')
open(path, 'w').write('\n'.join(lines))
EOF
}

# launcher <fu3 launcher> <flow sub folder> <copy>: the launcher, its copy step pointed at our flow copy
launcher() {
  local src="$1" sub="$2" dst="$3" flow="$4"
  sed "s#cp -rf \$WORK_SPACE/hw/asic/flow/$sub/\*#cp -rf $flow/$sub/*#" "$src" > "$dst"
  if [[ "$(grep -c "cp -rf $flow/$sub/\*" "$dst")" != 1 ]]; then
    echo "run_pd: the copy step of $(basename "$(dirname "$src")")/run.csh changed; update run_pd.sh"; exit 1
  fi
}

run_dc() {
  local W; W="$WORKPD/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$W/flow" "$W/syn" || exit 1
  cp -r "$FU3_WORKSPACE/hw/asic/flow/dc" "$FU3_WORKSPACE/hw/asic/flow/fm" "$W/flow/"
  add_row "$W/flow/dc/scripts/user_setup.tcl" || exit 1
  add_row "$W/flow/fm/scripts/user.tcl" || exit 1
  launcher "$FU3_WORKSPACE/hw/asic/fe_work/syn/run.csh" dc "$W/run_dc.csh" "$W/flow"
  launcher "$FU3_WORKSPACE/hw/asic/fe_work/lec/run.csh" fm "$W/run_lec.csh" "$W/flow"
  echo "PD: SoC workspace $soc, top $top, run $W"
  ( cd "$W/syn" && csh -f "$W/run_dc.csh" DPHY_RX_PATH -no_dft > "$W/dc.out" 2>&1 )
  local rc=$?
  ln -sfn "$W" "$WORKPD/latest"
  local R="$W/syn/DPHY_RX_PATH/latest"
  local net="$R/outputs/$top.function.sv"
  local lint gen area
  lint="$(cat "$R"/runtime.log "$R"/logs/*.log 2>/dev/null | grep -c 'LINT-61')"
  if [[ -f "$net" ]]; then
    # generic cells left by DC: GTECH gates, **SEQGEN** registers and latches, *_OP operators (SELECT_OP, ...)
    gen="$(grep -cE '\bGTECH_|\*\*SEQGEN\*\*|\b[A-Z]+(_[A-Z]+)*_OP\b' "$net")"
  else
    gen="no netlist"
  fi
  local fin="$R/reports/FINAL_PHASE.$top.function"
  area="$(grep -h -m1 'Total cell area' "$fin.qor_area.rpt" "$fin.qor.rpt" 2>/dev/null | awk '{print $NF}' | head -1)"
  echo "PD-DC: exit $rc, LINT-61 $lint, generic cells in the netlist $gen, total cell area ${area:-?}"
  [[ -f "$fin.qor.rpt" ]] && awk '/Timing Path Group/{g=$4} /Critical Path Slack:/{print "PD-DC: slack " g " " $NF}' "$fin.qor.rpt"
  if [[ "$rc" == 0 && "$lint" == 0 && "$gen" == 0 ]]; then
    echo "PD-DC: PASS"; return 0
  fi
  echo "PD-DC: FAIL (log: $W/dc.out, run: $R)"; return 1
}

run_lec() {
  local W; W="$(readlink -f "$WORKPD/latest")"
  local R="$W/syn/DPHY_RX_PATH/latest"
  local net="$R/outputs/$top.function.sv" svf="$R/outputs/$top.function.svf"
  if [[ ! -f "$net" || ! -f "$svf" ]]; then
    echo "PD-LEC: FAIL, no netlist or SVF of top $top in $R (run_pd.sh dc first)"; return 1
  fi
  mkdir -p "$W/lec"
  ( cd "$W/lec" && csh -f "$W/run_lec.csh" DPHY_RX_PATH -phase rtl_w_preDFT -netlist_preDFT "$net" \
      -svf_file "$svf" > "$W/lec.out" 2>&1 )
  local rc=$?
  local log; log="$(ls -t "$W"/lec/DPHY_RX_PATH/*/runtime.log 2>/dev/null | head -1)"
  local verdict="none"
  if [[ -n "$log" ]]; then
    grep -q 'Verification SUCCEEDED' "$log" && verdict="SUCCEEDED"
    grep -qE 'Verification (FAILED|INCONCLUSIVE)' "$log" && verdict="$(grep -oE 'Verification (FAILED|INCONCLUSIVE)' "$log" | head -1 | cut -d' ' -f2)"
  fi
  local pts; pts="$(grep -m1 -E '^ *Passing \(equivalent\)' "$log" 2>/dev/null | awk '{print $NF}')"
  local bad; bad="$(grep -m1 -E '^ *Failing \(not equivalent\)' "$log" 2>/dev/null | awk '{print $NF}')"
  echo "PD-LEC: exit $rc, verification $verdict, passing points ${pts:-?}, failing points ${bad:-?}"
  if [[ "$verdict" == SUCCEEDED ]]; then
    echo "PD-LEC: PASS"; return 0
  fi
  echo "PD-LEC: FAIL (log: ${log:-$W/lec.out})"; return 1
}

case "$mode" in
  dc)  run_dc ;;
  lec) run_lec ;;
  all) run_dc; a=$?; run_lec; b=$?; [[ $a == 0 && $b == 0 ]] ;;
  *)   sed -n '24,40p' "$0"; exit 2 ;;
esac
