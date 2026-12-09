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
// Description     : RTL of the receiver macro ftel_dphy_rx_top in compile order: the
//                   receiver core and its cells (filelist of the core), Block No. 3, then the
//                   blocks of the macro and its wrapper.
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
// $DPHY_RX_PATH is the folder of the receiver core (22fdx/rx/digital), $DPHY_RX_TOP_PATH the
// folder of the macro (HAS of the macro, Appendix A, P2). Paths are written $VAR, without braces:
// analyze -vcs of Design Compiler does not expand ${...}. Every flow reads the compile order from
// this file; filelist.f (PD) and filelist_sim.f include it.
-f $DPHY_RX_PATH/logical/filelist_rtl.f
-f $DPHY_RX_PATH/logical/filelist_cfg_status.f
$DPHY_RX_TOP_PATH/logical/ftel_dphy_rx_top_pkg.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_clk_div.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_afe_pair.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_spi.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_regs.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_gpio_out.sv
$DPHY_RX_TOP_PATH/logical/m_ftel_dphy_rx_top_wrap.sv
