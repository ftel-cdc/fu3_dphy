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
# Created Date    : 2026-10-03
# Description     : VCS lint of the ftel_dphy_rx RTL (doc/rtl_rule.md L1), in the form of
#                   ftel_intctl/sim/compile_rtl.sh.
#
# Evolution History:
# ------------------------------------------------------------------------------
# Date         Version    Author        Description
# 2026-10-03   0.1        Ho Khanh Linh Initial creation.
#
# This section is not intended for routine updates or minor design changes.
# A new version is strictly reserved for major architectural shifts
# that require software modifications across different chip generations.
#-------------------------------------------------------------------------------
# ============================================================================
# VCS lint of the ftel_dphy_rx RTL (doc/rtl_rule.md L1), in the form of ftel_intctl/sim/compile_rtl.sh.
#
#   vcs_lint.sh                    wrapper m_ftel_dphy_rx_wrap with PARA_NUM_LANES = 1, 2 and 4, and with
#                                  PARA_STOP_DRAIN_EN = 1 (4 lanes); once Block No. 8 is imported
#                                  (logical/filelist_cfg_status.f), m_ftel_dphy_rx_cfg_status at (lanes,
#                                  counter width) = (4, 8), (2, 3), (1, 1);
#                                  writes sim/vcs_lint/manifest.json (sha256 of the RTL linted, counts per run)
#   vcs_lint.sh --module <name>    one module or package: the files of logical/filelist_rtl.f up to its own
#                                  (compile order), top = <name>; writes sim/vcs_lint/module_<name>.json
#
# Compile order comes from logical/filelist_rtl.f. Pass criterion: exit 0 and no Error-, Warning- or Lint-
# message. Output stays in sim/vcs_lint/ (gitignored).
# ============================================================================
set -o pipefail

export VCS_HOME="${VCS_HOME:-/opt/synopsys/vcs/X-2025.06}"
export PATH="$VCS_HOME/bin:$PATH"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IP="$(cd "$HERE/.." && pwd)"
OUT="$HERE/vcs_lint"
export DPHY_RX_PATH="$IP"
mkdir -p "$OUT"

# RTL files in compile order: the source lines of logical/filelist_rtl.f, ${DPHY_RX_PATH} expanded
mapfile -t FILES < <(grep -v '^\s*//' "$IP/logical/filelist_rtl.f" | grep '\.sv\s*$' \
                     | sed "s#\${DPHY_RX_PATH}#$IP#; s#\$DPHY_RX_PATH#$IP#" | tr -d ' ')

# run <name> <top or -> [extra vcs options...]: compile into $OUT/<name>, log to $OUT/<name>.log
run() {
  local name="$1" top="$2"; shift 2
  local dir="$OUT/$name" log="$OUT/$name.log"
  rm -rf "$dir"; mkdir -p "$dir"
  local topopt=(); [ "$top" != "-" ] && topopt=(-top "$top")
  ( cd "$dir" && vcs -full64 -sverilog -q -noIncrComp +lint=all,noVCDE "${topopt[@]}" "$@" "${SRC[@]}" \
      -Mdir="$dir/csrc" -o "$dir/simv" ) > "$log" 2>&1
  local rc=$?
  local e w l
  e=$(grep -c '^Error-\[' "$log"); w=$(grep -c '^Warning-\[' "$log"); l=$(grep -c '^Lint-\[' "$log")
  echo "$name rc=$rc errors=$e warnings=$w lint=$l"
  RESULTS+=("$name|$top|$*|$rc|$e|$w|$l|$log")
  [ "$rc" -eq 0 ] && [ "$e" -eq 0 ] && [ "$w" -eq 0 ] && [ "$l" -eq 0 ]
}

manifest() {  # manifest <json path>
  python3 - "$1" "$IP" "${RESULTS[@]}" <<'EOF'
import datetime, hashlib, json, os, sys
out, ip, rows = sys.argv[1], sys.argv[2], sys.argv[3:]
runs = []
for r in rows:
    name, top, opts, rc, e, w, l, log = r.split("|")
    runs.append({"name": name, "top": top, "options": opts, "rc": int(rc), "errors": int(e),
                 "warnings": int(w), "lint": int(l), "log": os.path.relpath(log, ip)})
rtl = {}
for f in sorted(os.listdir(os.path.join(ip, "logical"))):
    if f.endswith(".sv"):
        rtl["logical/" + f] = hashlib.sha256(open(os.path.join(ip, "logical", f), "rb").read()).hexdigest()
ver = os.popen("vcs -ID 2>/dev/null | grep -m1 -o 'Compiler version [^;]*'").read().strip()
json.dump({"tool": "vcs", "version": ver, "options": "+lint=all,noVCDE",
           "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "pass": all(x["rc"] == 0 and x["errors"] + x["warnings"] + x["lint"] == 0 for x in runs),
           "runs": runs, "rtl": rtl}, open(out, "w"), indent=1)
EOF
}

RESULTS=()
if [ "$1" = "--module" ]; then
  mod="$2"
  SRC=()
  for f in "${FILES[@]}"; do
    [ -f "$f" ] && SRC+=("$f")
    [ "$(basename "$f" .sv)" = "$mod" ] && break
  done
  [ "$(basename "${SRC[-1]}" .sv)" = "$mod" ] || { echo "module $mod not found in logical/filelist_rtl.f"; exit 2; }
  top="$mod"; case "$mod" in *_pkg) top="-";; esac
  run "module_$mod" "$top"; rc=$?
  manifest "$OUT/module_$mod.json"
  exit $rc
fi

SRC=("${FILES[@]}")
status=0
for n in 1 2 4; do
  run "wrap_lanes$n" m_ftel_dphy_rx_wrap "-pvalue+m_ftel_dphy_rx_wrap.PARA_NUM_LANES=$n" || status=1
done
# stopstate_x after the drain of the delay line (PARA_STOP_DRAIN_EN = 1, HAS Table 3-1)
run "wrap_lanes4_drain" m_ftel_dphy_rx_wrap "-pvalue+m_ftel_dphy_rx_wrap.PARA_STOP_DRAIN_EN=1" || status=1
# Block No. 8 (cfg_status), imported from the in-house RTL flow: outside filelist_rtl.f until the RX top takes it
# in, so linted here on its own, at the three configurations of its verification (lanes, counter width, lane-select
# width). Sources: the cells of the IP it instantiates ("reuse" of its record in verification/flow/import.json),
# from filelist_rtl.f, then logical/filelist_cfg_status.f. Without that filelist (not imported) nothing more runs.
CFS_LIST="$IP/logical/filelist_cfg_status.f"
if [ -f "$CFS_LIST" ]; then
  mapfile -t CELLS < <(python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["cfg_status"]["reuse"]))' \
                       "$IP/../verification/flow/import.json")
  [ "${#CELLS[@]}" -gt 0 ] || { echo "no cells of cfg_status in verification/flow/import.json"; exit 2; }
  SRC=()
  for c in "${CELLS[@]}"; do
    hit=""; for f in "${FILES[@]}"; do [ "$(basename "$f" .sv)" = "$c" ] && hit="$f"; done
    [ -n "$hit" ] || { echo "cell $c of cfg_status not in logical/filelist_rtl.f"; exit 2; }
    SRC+=("$hit")
  done
  mapfile -t -O "${#SRC[@]}" SRC < <(grep -v '^\s*//' "$CFS_LIST" | grep '\.sv\s*$' \
                                     | sed "s#\${DPHY_RX_PATH}#$IP#; s#\$DPHY_RX_PATH#$IP#" | tr -d ' ')
  T=m_ftel_dphy_rx_cfg_status
  for cfg in "4 8 2" "2 3 1" "1 1 1"; do
    read -r n w s <<< "$cfg"
    run "cfg_status_n${n}_w${w}" "$T" "-pvalue+$T.PARA_NUM_LANES=$n" "-pvalue+$T.PARA_CNT_WIDTH=$w" \
        "-pvalue+$T.PARA_LANE_SEL_W=$s" || status=1
  done
fi
manifest "$OUT/manifest.json"
echo "=== VCS lint: $([ $status -eq 0 ] && echo PASS || echo FAIL) (manifest: sim/vcs_lint/manifest.json) ==="
exit $status
