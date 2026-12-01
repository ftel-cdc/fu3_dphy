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
# Created Date    : 2026-12-01
# Description     : Probe of RULE_DELTA RD-19 (step S4.2 of verification/PLAN_CFG_STATUS.md): do the
#                   synthesis tools read the elaboration checks ($fatal in a generate block, outside any
#                   macro) of Block No. 8? It measures; it is not evidence of a gate.
#-------------------------------------------------------------------------------
# Each tool reads m_ftel_dphy_rx_cfg_status twice, one tool at a time:
#   OK_4_8_2   (PARA_NUM_LANES, PARA_CNT_WIDTH, PARA_LANE_SEL_W) = (4, 8, 2), legal: must elaborate
#   BAD_3_8_2  (3, 8, 2), PARA_NUM_LANES illegal (REQ-030): must stop, with the message of the check in the log
# Tools: Design Compiler, analyze and elaborate as syn/dc_syn.tcl does them (no library: elaboration to generic
# cells needs none); Vivado, synth_design -rtl (RTL elaboration) at the part of digital/fpga/.
#
# Usage: fatal_read.sh [--root DIR] [dc|vivado]...      (default: both tools)
#   sources, default: the cells of the IP that the record of cfg_status names (verification/flow/import.json,
#   "reuse", paths from digital/logical/filelist_rtl.f), then digital/logical/filelist_cfg_status.f (the import);
#   --root DIR: DIR/src/rtl/filelist.f of a design root (paths relative to DIR), before the import.
# Output: verification/work/fatal_read/<tool>_<set>/ (log) and verification/work/fatal_read/summary.txt.
# Exit status: 0 = every read as expected, 1 = not, 2 = a tool or an input is missing.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RX="$(cd "$HERE/../../.." && pwd)"
IP="$RX/digital"
OUT="$RX/verification/work/fatal_read"
TOP=m_ftel_dphy_rx_cfg_status
PART=xcvp1902-vsva6865-2MP-e-S
DC_SHELL="${DC_SHELL:-dc_shell}"
VIVADO="${VIVADO:-/opt/xilinx/2025.2/Vivado/bin/vivado}"
ROOT=""
TOOLS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --root) ROOT="$(cd "$2" && pwd)"; shift 2 ;;
    dc|vivado) TOOLS+=("$1"); shift ;;
    *) echo "usage: fatal_read.sh [--root DIR] [dc|vivado]..."; exit 2 ;;
  esac
done
[ ${#TOOLS[@]} -gt 0 ] || TOOLS=(dc vivado)

FILES=()
if [ -n "$ROOT" ]; then
  while read -r f; do FILES+=("$ROOT/$f"); done < <(grep -v '^\s*//' "$ROOT/src/rtl/filelist.f" | grep '\.sv\s*$')
else
  [ -f "$IP/logical/filelist_cfg_status.f" ] || { echo "no logical/filelist_cfg_status.f: give --root DIR"; exit 2; }
  mapfile -t CELLS < <(python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["cfg_status"]["reuse"]))' \
                       "$RX/verification/flow/import.json")
  for c in "${CELLS[@]}"; do FILES+=("$IP/logical/$c.sv"); done
  while read -r f; do FILES+=("$f"); done < <(grep -v '^\s*//' "$IP/logical/filelist_cfg_status.f" | grep '\.sv\s*$' \
                                              | sed "s#\$DPHY_RX_PATH#$IP#")
fi
for f in "${FILES[@]}"; do [ -f "$f" ] || { echo "missing $f"; exit 2; }; done
mkdir -p "$OUT"
SUMMARY="$OUT/summary.txt"
printf "%-7s %-10s %-6s %3s %-8s %-6s %s\n" tool set expect rc read message result > "$SUMMARY"

bad=0
for tool in "${TOOLS[@]}"; do
  for set in "OK_4_8_2 pass 4 8 2" "BAD_3_8_2 fail 3 8 2"; do
    read -r name expect n w s <<< "$set"
    dir="$OUT/${tool}_$name"; rm -rf "$dir"; mkdir -p "$dir"; log="$dir/run.log"
    if [ "$tool" = dc ]; then
      command -v "$DC_SHELL" > /dev/null || { echo "no dc_shell"; exit 2; }
      cat > "$dir/read.tcl" <<EOF
set_app_var search_path [list .]
set_app_var link_library [list *]
define_design_lib WORK -path ./WORK
if {![analyze -format sverilog {${FILES[*]}}]} { echo "PROBE: ANALYZE FAILED"; exit 1 }
if {![elaborate $TOP -parameters "PARA_NUM_LANES=$n,PARA_CNT_WIDTH=$w,PARA_LANE_SEL_W=$s"]} {
  echo "PROBE: ELABORATE FAILED"; exit 1
}
echo "PROBE: ELABORATE OK [get_object_name [current_design]]"
exit 0
EOF
      ( cd "$dir" && "$DC_SHELL" -f read.tcl -output_log_file dc.log > "$log" 2>&1 ); rc=$?
    else
      [ -x "$VIVADO" ] || { echo "no Vivado at $VIVADO"; exit 2; }
      cat > "$dir/read.tcl" <<EOF
read_verilog -sv {${FILES[*]}}
if {[catch {synth_design -rtl -top $TOP -part $PART -generic PARA_NUM_LANES=$n -generic PARA_CNT_WIDTH=$w \
            -generic PARA_LANE_SEL_W=$s} msg]} {
  puts "PROBE: ELABORATE FAILED: \$msg"; exit 1
}
puts "PROBE: ELABORATE OK [get_property TOP [current_design]]"
exit 0
EOF
      ( cd "$dir" && "$VIVADO" -mode batch -nojournal -log vivado.log -source read.tcl > "$log" 2>&1 ); rc=$?
    fi
    if grep -q "PROBE: ELABORATE OK" "$log"; then got=read; else got=stopped; fi
    if grep -q "PARA_NUM_LANES must be 1, 2 or 4" "$log"; then msg=yes; else msg=no; fi
    if [ "$expect" = pass ]; then ok=$([ $rc -eq 0 ] && [ $got = read ] && echo PASS || echo FAIL)
    else ok=$([ $rc -ne 0 ] && [ $got = stopped ] && [ $msg = yes ] && echo PASS || echo FAIL); fi
    [ "$ok" = PASS ] || bad=1
    printf "%-7s %-10s %-6s %3s %-8s %-6s %s\n" "$tool" "$name" "$expect" "$rc" "$got" "$msg" "$ok" >> "$SUMMARY"
  done
done
cat "$SUMMARY"
exit $bad
