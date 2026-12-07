#!/bin/bash
# Phase 5 of cl_ctrl, finding at decision D6 (item E1 of work/gate5_evidence.md): the 13 tests on the RTL of
# Block No. 2 as it was before the fix of 2026-12-07, taken from git (commit c957718 of the repository of the IP,
# $DPHY_RX_ROOT) into the scratch folder work/explore/d6_before/ (not imported); packages, adapter, checker,
# bench and VCS options are those of the root. Expected: 6 tests fail (tc_001, 002, 003, 009, 011, 013), and in
# every test only SVA-008 and SVA-009 count failures. src/rtl/ is not touched.
# Run from the design root:  bash work/explore/d6_before.sh > work/explore/d6_before.log 2>&1
set -u
D=work/explore/d6_before
VCS="${VCS_HOME:-/opt/synopsys/vcs/X-2025.06}/bin/vcs -full64"
rm -rf "$D" && mkdir -p "$D/rtl"
git -C "$DPHY_RX_ROOT" show c957718:./digital/logical/m_ftel_dphy_rx_cl_ctrl.sv > "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv" || exit 2
echo "RTL before the fix: sha256 $(sha256sum < $D/rtl/m_ftel_dphy_rx_cl_ctrl.sv | cut -c1-64)"
echo "RTL of the root:    sha256 $(sha256sum < src/rtl/m_ftel_dphy_rx_cl_ctrl.sv | cut -c1-64)"
echo "difference:"
diff "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv" src/rtl/m_ftel_dphy_rx_cl_ctrl.sv
printf '%s\n' src/reuse/ftel_dphy_rx_config_pkg.sv src/reuse/ftel_dphy_rx_pkg.sv "$D/rtl/m_ftel_dphy_rx_cl_ctrl.sv" > "$D/filelist.f"
$VCS -sverilog -timescale=1ns/1ps -assert enable_diag +lint=TFIPC-L -noIncrComp -f "$D/filelist.f" \
    -f src/verification/filelist_adapter.f -f src/sva/filelist_sva.f -f src/tb/filelist_tb.f -top tb_cl_ctrl \
    -Mdir="$D/csrc" -o "$D/simv" -l "$D/compile.log" > /dev/null 2>&1
echo "compile exit $?, Error lines $(grep -c '^Error-' $D/compile.log)"
for t in tc_001 tc_002 tc_003 tc_004 tc_005 tc_006 tc_007 tc_008 tc_009 tc_010 tc_011 tc_012 tc_013 ; do
    "$D/simv" +TC=$t +ntb_random_seed=1 -l "$D/$t.log" > /dev/null 2>&1
    echo "$t $(grep -E '^RESULT' $D/$t.log | head -1)"
    echo "       properties with failures: $(grep -E '^SVA  SVA-0' $D/$t.log | awk '$(NF-2)=="fails" && $(NF-1)!="0" {print $2"="$(NF-1)} $NF!="0" && $(NF-1)=="fails" {print $2"="$NF}' | tr '\n' ' ')"
done
