//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Description     : Filelist of the PD flow for synthesis and LEC of the receiver macro
//                   (define FTEL_SIGNOFF): the local definition of the analog pad cell, the AFE
//                   placeholder, the compile order of filelist_rtl.f and the library of the SoC.
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Initial creation.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
// Filelist of the PD flow (HAS of the macro §4.3, Appendix A, P2, P4): synthesis and LEC read this
// file with the define FTEL_SIGNOFF.
// - local/ftel_pad_cell.vh defines FTEL_PAD_ANA_CELL, the analog IO pad cell of the AFE pairs. It is
//   made from the local environment by local/gen_pad_cell.sh and is never in the repository: no
//   library or cell name appears in the design sources (HAS §4.3). The cell itself comes from the
//   link library of the PD flow, not from a Verilog model.
// - m_ftel_dphy_rx_top_afe_core.sv is the AFE placeholder, a black box with no logic (HAS §4.3); it is
//   listed here only, simulation takes the behavioural model of the bench.
// - The clock cells of the receiver core instantiate the cells of the SoC library in $LIB_PATH/gate.
+libext+.v+.sv
-y $LIB_PATH/gate
$DPHY_RX_TOP_PATH/local/ftel_pad_cell.vh
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_afe_core.sv
-f $DPHY_RX_TOP_PATH/logical/filelist_rtl.f
