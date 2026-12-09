#!/usr/bin/env bash
# SpyGlass runs of the DPHY-RX macro: lint (lint/lint_rtl), CDC (setup check, verify_struct, verify), RDC (verify_struct).
#   run_spyglass.sh lint|cdc|rdc
# The committed files of lint/, cdc/ and rdc/ hold the placeholders @TOP@ (this folder), @CORE@ (the receiver
# core, 22fdx/rx/digital) and @WORK@ (the run folder <tool>/work/); this script writes the expanded copies into
# <tool>/work/ and runs sg_shell there. Reports: <tool>/work/*.rpt. One SpyGlass job at a time.
set -euo pipefail
tool=${1:?usage: run_spyglass.sh lint|cdc|rdc}
TOP="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
CORE="$(cd "$TOP/../digital" && pwd -P)"
export DPHY_RX_TOP_PATH="$TOP" DPHY_RX_PATH="$CORE"
SRC="$TOP/$tool"; WORK="$SRC/work"
[ -d "$SRC" ] || { echo "run_spyglass.sh: no folder $SRC" >&2; exit 2; }
command -v sg_shell > /dev/null || { echo "run_spyglass.sh: sg_shell not on PATH" >&2; exit 3; }
mkdir -p "$WORK"
for f in "$SRC"/*.sgdc "$SRC"/*.tcl "$SRC"/*.in; do
  [ -e "$f" ] || continue
  b=$(basename "$f" .in)
  sed -e "s#@TOP@#$TOP#g" -e "s#@CORE@#$CORE#g" -e "s#@WORK@#$WORK#g" "$f" > "$WORK/$b"
done
case "$tool" in
  lint) runs="run_lint.tcl" ;;
  cdc)  runs="run_cdc.tcl" ;;
  rdc)  runs="run_rdc.tcl" ;;
  *) echo "run_spyglass.sh: unknown tool $tool" >&2; exit 2 ;;
esac
cd "$WORK"
for r in $runs; do
  sg_shell -tcl "$WORK/$r" > "$WORK/sg_$tool.log" 2>&1 || { echo "run_spyglass.sh: sg_shell failed, see $WORK/sg_$tool.log"; exit 1; }
done
for rpt in "$WORK"/*.rpt; do
  echo "== $(basename "$rpt"): $(grep -m1 -E 'Reported Messages' "$rpt" || echo 'no summary line')"
done
