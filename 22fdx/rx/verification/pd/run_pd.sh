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
# Other IP roots (the RX macro, 2026-12-09): PD_IP_VAR (default DPHY_RX_PATH) names the variable of the IP in the
# tables and the run folders, PD_IP_DIR (default digital/) its root with logical/filelist.f, sdc/constraint.sdc and
# ip_config.yaml, PD_TOP overrides top_module, PD_ENV_FILE is sourced (set -a) for local names that never enter the
# repository, PD_EXTRA_DB appends .db files to the link library of the DC copy, PD_WORK replaces verification/work/pd.
#
# Pass: DC leaves no unmapped cell (no LINT-61 message, no generic cell in the netlist); Formality reports
# "Verification SUCCEEDED". Exit 0 pass, 1 fail, 3 when the workspace or a tool is missing (N/A).
set -u
mode="${1:-all}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VER="$(dirname "$HERE")"
DIG="$(dirname "$VER")/digital"
WORKPD="${PD_WORK:-$VER/work/pd}"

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
IPVAR="${PD_IP_VAR:-DPHY_RX_PATH}"
IPDIR="${PD_IP_DIR:-$DIG}"
if [[ -n "${PD_ENV_FILE:-}" ]]; then set -a; source "$PD_ENV_FILE"; set +a; fi
[[ "$IPVAR" == DPHY_RX_PATH ]] || export "$IPVAR=$IPDIR"
top="${PD_TOP:-$(sed -n 's/^top_module: *//p' "$IPDIR/ip_config.yaml" 2>/dev/null)}"
soc="$(git -C "$FU3_WORKSPACE" log -1 --format='%h %ad' --date=short 2>/dev/null)"
[[ -n "$top" ]] || { echo "run_pd: no top_module in digital/ip_config.yaml"; exit 1; }

# add_row <table file>: the row of this IP after the last row of the table, unless the table has one
add_row() {
  python3 - "$1" "$top" "$IPVAR" << 'EOF'
import re, sys
path, top, var = sys.argv[1], sys.argv[2], sys.argv[3]
ip = var[:-len('_PATH')]
lines = open(path).read().split('\n')
row = re.compile(r'^set +[A-Z0-9_]+_PATH .*\(module_name\)')
if any(re.match(rf'^set +{var} ', l) for l in lines):
    print(f'table row of {var} already in {path.split("/flow/")[-1]}')
    sys.exit(0)
last = max((i for i, l in enumerate(lines) if row.match(l)), default=None)
if last is None:
    sys.exit(f'no table of IPs in {path}')
lines.insert(last + 1, f'set {var}            $env({var})       ; set {ip}(module_name)  "{top}"')
open(path, 'w').write('\n'.join(lines))
EOF
}

# add_dep <table file>: for an IP root other than the core (PD_IP_VAR), the variable of the core too
# (DPHY_RX_PATH), as a plain Tcl variable like LIB_PATH: the filelists of that root include the core files
# through it, and the flow substitutes only the Tcl variables of user_setup.tcl / user.tcl.
add_dep() {
  [[ "$IPVAR" == DPHY_RX_PATH ]] && return 0
  python3 - "$1" << 'EOF'
import re, sys
path = sys.argv[1]
lines = open(path).read().split('\n')
if any(re.match(r'^set +DPHY_RX_PATH ', l) for l in lines):
    sys.exit(0)
row = re.compile(r'^set +[A-Z0-9_]+_PATH .*\(module_name\)')
last = max((i for i, l in enumerate(lines) if row.match(l)), default=None)
if last is None:
    sys.exit(f'no table of IPs in {path}')
lines.insert(last + 1, 'set DPHY_RX_PATH            $env(DPHY_RX_PATH)       ;')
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
  add_dep "$W/flow/dc/scripts/user_setup.tcl" || exit 1
  add_dep "$W/flow/fm/scripts/user.tcl" || exit 1
  launcher "$FU3_WORKSPACE/hw/asic/fe_work/syn/run.csh" dc "$W/run_dc.csh" "$W/flow"
  launcher "$FU3_WORKSPACE/hw/asic/fe_work/lec/run.csh" fm "$W/run_lec.csh" "$W/flow"
  if [[ -n "${PD_EXTRA_DB:-}" ]]; then
    printf '\n# added by run_pd.sh (PD_EXTRA_DB)\nset link_library [concat $link_library {%s}]\n' "$PD_EXTRA_DB" >> "$W/flow/dc/scripts/setup_lib.tcl"
  fi
  echo "PD: SoC workspace $soc, top $top, run $W"
  ( cd "$W/syn" && csh -f "$W/run_dc.csh" "$IPVAR" -no_dft > "$W/dc.out" 2>&1 )
  local rc=$?
  ln -sfn "$W" "$WORKPD/latest"
  local R="$W/syn/$IPVAR/latest"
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
  local R="$W/syn/$IPVAR/latest"
  local net="$R/outputs/$top.function.sv" svf="$R/outputs/$top.function.svf"
  if [[ ! -f "$net" || ! -f "$svf" ]]; then
    echo "PD-LEC: FAIL, no netlist or SVF of top $top in $R (run_pd.sh dc first)"; return 1
  fi
  mkdir -p "$W/lec"
  ( cd "$W/lec" && csh -f "$W/run_lec.csh" "$IPVAR" -phase rtl_w_preDFT -netlist_preDFT "$net" \
      -svf_file "$svf" > "$W/lec.out" 2>&1 )
  local rc=$?
  local log; log="$(ls -t "$W"/lec/"$IPVAR"/*/runtime.log 2>/dev/null | head -1)"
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
