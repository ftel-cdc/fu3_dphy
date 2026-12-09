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
// Module          : m_ftel_dphy_rx_top_afe_core
// Description     : AFE placeholder of one lane (mockup of release R1): the ports of Table 5-2 and
//                   the two analog lines, no logic. Synthesis keeps it as a black box and PD gives
//                   it the area of the AFE cell (OPEN T2). Listed in the PD filelist only:
//                   simulation takes the behavioural model of the bench under the same module name.
// Parent          : m_ftel_dphy_rx_top_afe_pair
// HAS             : draft v0.5, §4.3, §5.3, Table 5-2 (HAS of the macro)
// Clock domains   : none (outputs: async LP-RX levels, the DDR clock or the HS bits)
// REQ-IDs         : none (the HAS of the macro gives no REQ-IDs)
// OPEN            : T2
//
// Evolution History:
// -----------------------------------------------------------------------------
// Date         Version    Author        Description
// 2026-12-09   0.1        Ho Khanh Linh Draft against HAS of the macro v0.5; open items at their defaults.
//
// This section is not intended for routine updates or minor design changes.
// A new version is strictly reserved for major architectural shifts
// that require software modifications across different chip generations.
//------------------------------------------------------------------------------
`timescale 1ns/1ps
module m_ftel_dphy_rx_top_afe_core #(
  // 1: clock lane (o_hs is afe_cl_hs_clk); 0: data lane (o_hs is afe_hs_bit_x)
  parameter int PARA_CLOCK_LANE = 0
) (
  // ---- analog lines from the pads (a logic level in simulation) ----
  input  wire  i_ana_p,
  input  wire  i_ana_n,
  // ---- control, from the receiver core (Table 5-2) ----
  input  logic i_hs_en,
  input  logic i_term_en,
  input  logic i_dly_tap,
  // ---- outputs to the receiver core (Table 5-2) ----
  output logic o_lp_dp,
  output logic o_lp_dn,
  output logic o_hs
);

  // HAS §4.3: the placeholder has no logic. Its outputs stay undriven on purpose, so that
  // synthesis sees a black box whose pins carry the DDR clock and the HS data arrivals of the
  // constraint file; the AFE cell of the AFE team replaces it in release R2 (OPEN T2).

endmodule
