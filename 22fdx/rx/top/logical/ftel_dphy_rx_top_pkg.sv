//------------------------------------------------------------------------------
// Copyright (c) 2026 FPT Telecom. All rights reserved.
//
// This RTL source code and the associated design are the proprietary
// and confidential information of FPT Telecom.
// Any unauthorized use, reproduction, or disclosure is strictly prohibited.
//------------------------------------------------------------------------------
// Author          : Ho Khanh Linh
// Email           : linhhk26@fpt.com
// Created Date    : 2026-12-09
// Module          : ftel_dphy_rx_top_pkg
// Description     : Constants shared by the blocks of the receiver macro ftel_dphy_rx_top: the
//                   widths of its APB (Blocks No. 3, 4 and 5) and of the lane pins of the GPIO
//                   output (Block No. 6, Table 5-1).
// Parent          : none
// HAS             : draft v0.5, §4.6, §5.1, Table 5-1, Table 6-1 (HAS of the macro)
// Clock domains   : none
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : none
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Draft against HAS of the macro v0.4; open items at their defaults.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
package ftel_dphy_rx_top_pkg;

  // APB of the macro (§4.6, Table 6-1): byte address inside the window of one subordinate, 32
  // words of 32 bits; the address decoder of Block No. 4 selects the window.
  localparam int C_APB_ADDR_W = 7;
  localparam int C_APB_DATA_W = 32;

  // Lane pins of the GPIO output (Table 5-1): 8 data pins and 3 code pins per lane.
  localparam int C_LANE_DATA_W = 8;
  localparam int C_LANE_CODE_W = 3;

endpackage
