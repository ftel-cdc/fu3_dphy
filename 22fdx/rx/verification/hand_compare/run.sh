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
# Description     : Runner of the differential comparison of S5 (verification/PLAN_CFG_STATUS.md section 9):
#                   the hand side prepared in work/, the controls of rule Q5, the run on the hand version
#                   (only once expected_diff.json is frozen, rule Q2), the manifest (rule Q7).
#-------------------------------------------------------------------------------
# Usage: run.sh <step>...
#   prepare       L0 check of the import before; the hand-written Block No. 8 copied with the module names of
#                 this compile (prep.py hand: proof that the rename is mechanical); the package hunks of the S2
#                 patch applied to a copy of the package (prep.py pkg); the three inputs of the blind
#                 classification rebuilt from git (compare.py inputs)
#   selftest      compare.py selftest and prep.py selftest
#   control       side B = the unit itself at 4,8 2,3 1,1, every seed: 0 differences, every coverage bin hit
#   mutant        side B = each mutant that Gate 5 killed, at 4,8: each gives a difference (seeds in order,
#                 up to the first that shows one)
#   hand-compile  the hand side compiled at the three configurations, no simulation (allowed before Gate S5-A)
#   hand          side B = the hand version: refused unless expected_diff.sha256 matches; then classified
#   check-after   L0 check of the import after, and no change of digital/logical in git
#   all           prepare selftest control mutant check-after (never hand)
# Environment: SEEDS (default "1 2 3 4 5 6 7 8 9 10"), OPS (default 5000), VCS (default the X-2025.06 install with
#   -full64, run through a login shell for its license), FTEL_RTL_WORK (else verification/.env): the
#   hand-written files (_handwritten/) and the mutation records of the unit (cfg_status/work/mutation/).
# Output: verification/work/hand_compare/: manifest.json, summary_<mode>.md and .json, one folder per build.
# Exit status: 0 = every step passes, 1 = a step fails, 2 = an input is missing or the list is not frozen.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VER="$(cd "$HERE/.." && pwd)"
RX="$(cd "$VER/.." && pwd)"
LOGICAL="$RX/digital/logical"
OUT="$VER/work/hand_compare"
envval() { [ -f "$VER/.env" ] && grep -E "^$1=" "$VER/.env" | tail -1 | cut -d= -f2-; }
FTEL_RTL_WORK="${FTEL_RTL_WORK:-$(envval FTEL_RTL_WORK)}"
export FTEL_RTL_WORK
HAND_SRC="$FTEL_RTL_WORK/_handwritten/m_fpt_dphy_rx_cfg_status.sv"
HAND_PATCH="$FTEL_RTL_WORK/_handwritten/s2_pkg_filelist_rule.patch"
MUT_REC="$FTEL_RTL_WORK/cfg_status/work/mutation/results.json"
FLOW_SRC="$FTEL_RTL_WORK/cfg_status/src/rtl"
VCS="${VCS:-/opt/synopsys/vcs/X-2025.06/bin/vcs -full64}"
SEEDS="${SEEDS:-1 2 3 4 5 6 7 8 9 10}"
OPS="${OPS:-5000}"
CONFIGS="4,8 2,3 1,1"
PY=python3
MANIFEST="$OUT/manifest.json"

say() { echo "run.sh: $*"; }
for f in "$HAND_SRC" "$HAND_PATCH" "$MUT_REC" "$FLOW_SRC/m_ftel_dphy_rx_cfg_status.sv" "$VER/flow/import.json" "$LOGICAL/filelist_cfg_status.f"; do
  [ -f "$f" ] || { say "missing $f"; exit 2; }
done
mkdir -p "$OUT"

# side A: the cells that the import record of cfg_status names, then filelist_cfg_status.f (as probe/fatal_read.sh)
A_FILES=()
mapfile -t CELLS < <($PY -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["cfg_status"]["reuse"]))' \
                     "$VER/flow/import.json")
for c in "${CELLS[@]}"; do A_FILES+=("$LOGICAL/$c.sv"); done
while read -r f; do A_FILES+=("$f"); done < <(grep -v '^\s*//' "$LOGICAL/filelist_cfg_status.f" | grep '\.sv\s*$' \
                                            | sed "s#\$DPHY_RX_PATH#$RX/digital#")
UNIT_FILES=()
for f in "${A_FILES[@]}"; do case "$(basename "$f")" in m_ftel_dphy_rx_cfg_status*.sv) UNIT_FILES+=("$f") ;; esac; done
HAND_COPY="$OUT/hand_src/m_hand_dphy_rx_cfg_status.sv"
PKG_COPY="$OUT/hand_src/ftel_dphy_rx_pkg.sv"
B_HAND=("$LOGICAL/ftel_dphy_rx_config_pkg.sv" "$PKG_COPY" "$HAND_COPY" "$HERE/hand_adapter.sv")
TB="$HERE/tb_hand_compare.sv"

note() {   # step status [k=v]...: record in the manifest with the sha256 of every input
  local step=$1 status=$2; shift 2
  local sets=()
  for kv in "$@"; do sets+=(--set "$kv"); done
  $PY "$HERE/prep.py" manifest --out "$MANIFEST" --step "$step" --status "$status" "${sets[@]}" \
    --set "seeds=$SEEDS" --set "ops=$OPS" --set "vcs=$VCS" \
    --set "vcs_version=$(cat "$OUT/vcs_version.txt" 2> /dev/null)" \
    "$HERE"/*.sv "$HERE"/*.py "$HERE/run.sh" "$HERE"/expected_diff.* "$HERE/EXPECTED_DIFF.md" "${A_FILES[@]}" \
    "$LOGICAL/ftel_dphy_rx_config_pkg.sv" "$HAND_SRC" "$HAND_PATCH" "$HAND_COPY" "$PKG_COPY" "$MUT_REC" \
    "$FLOW_SRC"/*.sv \
    "$OUT"/inputs/*
}

# compile <dir> <N> <W> [define...] -- <file>...: fails on any warning, lint message or error of the compile
compile() {
  local dir=$1 n=$2 w=$3; shift 3
  local defs=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do defs+=("$1"); shift; done
  shift
  rm -rf "$dir"; mkdir -p "$dir"
  ( cd "$dir" && bash -lc "$VCS -sverilog +lint=PCWM +define+HC_N=$n +define+HC_W=$w ${defs[*]} $* \
                           -top tb_hand_compare -o simv -l compile.log" > compile.out 2>&1 )
  local rc=$?
  if [ $rc -ne 0 ] || [ ! -x "$dir/simv" ]; then
    say "compile failed in $dir (exit $rc)"; tail -5 "$dir/compile.log"; return 1
  fi
  if grep -q -E '^(Warning|Error|Lint)-\[' "$dir/compile.log"; then
    say "compile messages in $dir (a port-width message means the adapter converts):"
    grep -E '^(Warning|Error|Lint)-\[' "$dir/compile.log" | sort | uniq -c
    return 1
  fi
  grep -m1 -o 'Version [^ ]*' "$dir/compile.log" > "$OUT/vcs_version.txt" || true
  return 0
}

# sim <dir> <seed> <tag>: one run, log run_s<seed>.log
sim() { ( cd "$1" && ./simv +seed="$2" +ops="$OPS" +tag="$3" -l "run_s$2.log" > /dev/null 2>&1 ); }

step_prepare() {
  ( cd "$VER" && $PY flow/flow_import.py cfg_status --check ) > "$OUT/import_check_before.log" 2>&1 \
    || { say "L0 check of the import FAILS before the run"; tail -3 "$OUT/import_check_before.log"; return 1; }
  $PY "$HERE/prep.py" hand --src "$HAND_SRC" --out "$HAND_COPY" || return 1
  $PY "$HERE/prep.py" pkg --patch "$HAND_PATCH" --pkg "$LOGICAL/ftel_dphy_rx_pkg.sv" --out "$PKG_COPY" || return 1
  $PY "$HERE/compare.py" inputs --out "$OUT/inputs" || return 1
  note prepare PASS
}

step_selftest() {
  $PY "$HERE/compare.py" selftest > "$OUT/selftest_compare.log" 2>&1; local a=$?
  $PY "$HERE/prep.py" selftest > "$OUT/selftest_prep.log" 2>&1; local b=$?
  tail -1 "$OUT/selftest_compare.log"; tail -1 "$OUT/selftest_prep.log"
  [ $a -eq 0 ] && [ $b -eq 0 ] && note selftest PASS && return 0
  note selftest FAIL; return 1
}

step_control() {
  local cfg n w d
  for cfg in $CONFIGS; do
    n=${cfg%,*}; w=${cfg#*,}; d="$OUT/control/${n}_${w}"
    compile "$d" "$n" "$w" -- "${A_FILES[@]}" "$HERE/b_unit.sv" "$TB" || return 1
    for s in $SEEDS; do sim "$d" "$s" unit; done
  done
  $PY "$HERE/compare.py" classify --mode control --out "$OUT" "$OUT"/control/*/run_s*.log; local rc=$?
  note control "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"
  return $rc
}

step_mutant() {
  local d id s
  rm -rf "$OUT/mutant"
  $PY "$HERE/prep.py" mutants --results "$MUT_REC" --flow-src "$FLOW_SRC" --out "$OUT/mutant/rtl" \
    "${UNIT_FILES[@]}" || return 1
  local exp=()
  [ -f "$HERE/expected_diff.json" ] && exp=(--expected "$HERE/expected_diff.json")
  while read -r id; do
    d="$OUT/mutant/$id"
    compile "$d" 4 8 +define+HC_B_TOP=m_mut_dphy_rx_cfg_status -- "${A_FILES[@]}" "$OUT"/mutant/rtl/"$id"/*.sv \
            "$HERE/b_unit.sv" "$TB" || return 1
    for s in $SEEDS; do
      sim "$d" "$s" "mut$id"
      grep -q -E 'HC DONE ops=[0-9]+ mismatches=0 errors=0' "$d/run_s$s.log" || break
    done
  done < "$OUT/mutant/rtl/ids.txt"
  $PY "$HERE/compare.py" classify --mode mutant --mutants "$OUT/mutant/rtl/ids.txt" "${exp[@]}" --out "$OUT" \
      "$OUT"/mutant/*/run_s*.log; local rc=$?
  note mutant "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"
  return $rc
}

step_hand_compile() {
  [ -f "$HAND_COPY" ] && [ -f "$PKG_COPY" ] || { say "run.sh prepare first"; return 2; }
  local cfg n w
  for cfg in $CONFIGS; do
    n=${cfg%,*}; w=${cfg#*,}
    compile "$OUT/hand/${n}_${w}" "$n" "$w" -- "${B_HAND[@]:0:2}" "${A_FILES[@]}" "${B_HAND[@]:2}" "$TB" || return 1
  done
  note hand-compile PASS
}

step_hand() {
  ( cd "$HERE" && sha256sum -c --status expected_diff.sha256 2> /dev/null ) \
    || { say "expected_diff.json is not frozen or differs from expected_diff.sha256: Gate S5-A first (rule Q2)"
         return 2; }
  step_hand_compile || return $?
  local cfg n w
  for cfg in $CONFIGS; do
    n=${cfg%,*}; w=${cfg#*,}
    for s in $SEEDS; do sim "$OUT/hand/${n}_${w}" "$s" hand; done
  done
  $PY "$HERE/compare.py" classify --mode hand --expected "$HERE/expected_diff.json" --out "$OUT" \
      "$OUT"/hand/*/run_s*.log; local rc=$?
  note hand "$([ $rc -eq 0 ] && echo CLEAN || echo FINDINGS)"
  return $rc
}

step_check_after() {
  ( cd "$VER" && $PY flow/flow_import.py cfg_status --check ) > "$OUT/import_check_after.log" 2>&1 \
    || { say "L0 check of the import FAILS after the run"; return 1; }
  local dirty
  dirty=$(git -C "$RX" status --porcelain -- digital/logical verification/cfg_status)
  [ -z "$dirty" ] || { say "digital/logical or verification/cfg_status changed: $dirty"; return 1; }
  note check-after PASS
}

[ $# -gt 0 ] || { sed -n '16,31p' "$0"; exit 2; }
steps=("$@")
[ "${steps[*]}" = all ] && steps=(prepare selftest control mutant check-after)
rc=0
for st in "${steps[@]}"; do
  case "$st" in
    prepare|selftest|control|mutant|hand|check-after) fn="step_${st//-/_}" ;;
    hand-compile) fn=step_hand_compile ;;
    *) say "unknown step $st"; exit 2 ;;
  esac
  say "== $st"
  $fn; r=$?
  say "== $st: $([ $r -eq 0 ] && echo PASS || echo "FAIL ($r)")"
  if [ $r -ne 0 ]; then rc=$r; break; fi
done
exit $rc
